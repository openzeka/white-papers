---
title: Sekiz DGX Spark ile Switch Olmadan TP8 Çıkarım
parent: White Papers
nav_order: 18
lang: tr
page_id: dgx-spark-8node-switchless-ring-tensor-parallel
date: 2026-12-18
card_tag: "Teknik Rehber"
description: >-
  Doğrudan kablolarla halka şeklinde bağlanan sekiz DGX Spark, 1.1 trilyon parametreli bir modeli
  switch olmadan tensör paralelliğiyle sunuyor. Switch'e göre neden bir fark beklemediğimizi, bunu
  doğrulayan ölçümleri ve dört Spark'lık halkaya göre nelerin değiştiğini anlatıyoruz.
permalink: /papers/dgx-spark-8node-switchless-ring-tensor-parallel/
last_modified_date: 2026-12-21
toc: true
---

> **Yayın tarihi:** Aralık 2026
> **Kapsam:** Switch olmadan halka şeklinde bağlanan sekiz DGX Spark üzerinde tensör paralel (TP) çıkarım (inference). Bu çalışma, aşağıda "TP4 çalışması" olarak andığımız [Dört DGX Spark ile Switch Olmadan TP4 Çıkarım]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}) çalışmasının devamıdır. Teori, NCCL ayarları ve test yöntemi orada açıklanıyor; burada sekiz Spark ile nelerin değiştiğini ele alıyoruz.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Yönetici Özeti {#executive-summary}

- **Halka şeklinde bağlanan sekiz DGX Spark, TP8'i switch olmadan çalıştırıyor ve performansta anlamlı bir fark görmüyoruz.** 1.1 trilyon parametreli Amazon Ergo modelinde ilk token süresi (TTFT), 1K–32K token'lık prompt'larda switch'e göre en fazla %5, 8K ve üzerinde ise yaklaşık %1 farklıydı. Decode hızındaki fark %7'yi geçmedi ve iki yönde de görüldü.
- **Tasarım gereği bir fark da beklemiyoruz.** NCCL, büyük mesajlarda switch varken de halka all-reduce kullanır; yani her Spark zaten yalnızca mantıksal halkadaki komşularıyla haberleşir. Fiziksel halka, bu aktarımların her birine kendi kablosunu verir. Bu, dört Spark için olduğu gibi sekiz Spark için de geçerlidir.
- **Uzman paralelliği halkada çalışabilir.** TP4 çalışması, Spark'lar arasında uzman paralelliğini switch gerektiren iş yükleri arasında sayar. Orada kastedilen, all-to-all gerektiren türdür. Tek bir tensör paralel grubun içinde ise yalnızca all-reduce yeterlidir ve Ergo burada bu şekilde çalıştı (Bölüm 5).
- **NVIDIA'nın RoCEnante kütüphanesi, küçük mesajlarda bunu değiştiriyor.** Bu yeni kütüphane küçük mesajları NCCL'den devralır ve switch gerektirir. Tek bir istekte Ergo'nun üretim adımlarını %11 kısalttı, yaklaşık 120 token'a kadar olan prompt'larda ilk token daha erken geldi. Aynı anda dört istekte veya uzun prompt'ları okurken fark yaratmadı (Bölüm 4).
- **Switch, esneklik için hâlâ gereklidir:** dörder Spark üzerinde iki ayrı model, depolamaya 200 Gb/s erişim veya all-to-all iş yükleri.

---

## 1. Neden Bir Fark Beklemiyoruz? {#why-no-difference}

TP4 çalışması, dört Spark'lık halkada bir ağ darboğazı bulmamış, daha büyük halkaları ise test kapsamı dışında bırakmıştı. Oradaki açıklama (3. bölüm) Spark sayısına bağlı değildir. Tensör paralelliğinde Spark'lar kısmi sonuçlarını bir *all-reduce* işlemiyle toplar. Bu işlemi yapan NCCL kütüphanesinin **halka all-reduce** algoritması adım adım ilerler: her adımda her Spark, sıradaki Spark'a veri gönderir ve bir öncekinden veri alır. Başka hiçbir Spark'a ihtiyaç duymaz.

- **Prefill** sırasında büyük mesajlar taşınır. NCCL bunlar için switch varken de halka all-reduce kullanır: sekiz Spark'ta 32 KB ve üzerindeki her mesaj için halkayı seçtiğini gördük (Bölüm 4.2). Her Spark zaten yalnızca mantıksal komşularıyla haberleşir; switch de her aktarımı o komşuya iletmekle kalır. Switch'in yerine doğrudan kablo koyduğunuzda bayt sayısı, adım sayısı ve bağlantı hızı aynı kalır.
- **Decode** sırasında, iki topolojinin de taşıyabileceğinin çok altında kalan küçük mesajlar taşınır. Ergo'da bunlar tek istek için 96 ve 192 KB'tır; bu nedenle NCCL, switch olsun ya da olmasın, bunlar için de halkayı kullanır. Halkada her aktarım, arada switch olmadan tek bir kabloyla sıradaki Spark'a ulaşır.

**Bu nedenle fiziksel halka, tensör paralel çıkarımda ne prefill'de ne de decode'da yapısal bir darboğaz oluşturur.**

### Dört Spark'tan sekize geçince ne değişiyor? {#four-to-eight}

| | 4'lü halka | 8'li halka |
|---|---|---|
| Birleşik bellek (unified memory) | 512 GB | 1 TB |
| Kablo / alt ağ | 4 / 8 | 8 / 16 |
| Her Spark'ın kabloyla bağlı olduğu Spark'lar | 3'ün 2'si | 7'nin 2'si |
| Halka all-reduce adım sayısı, 2 × (N − 1) | 6 | 14 |
| Her Spark'ın gönderdiği veri, 2 × (N − 1) ÷ N | Mesajın 1.5 katı | Mesajın 1.75 katı |

Ek adımlar ve ek veri, switch'in olmamasından değil, Spark sayısının sekiz olmasından kaynaklanır: switch üzerinden çalışan halka all-reduce da aynı 14 adımı atar. Her Spark'ın artık bir değil beş Spark ile arasında kablo yoktur; halka all-reduce bunların hiçbirine ihtiyaç duymaz.

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/topology.png' | relative_url }}" alt="Halka şeklinde bağlanmış sekiz DGX Spark: her Spark'ın 0 numaralı portu sıradakinin 1 numaralı portuna gider, kablo başına iki alt ağ vardır; Spark 1 yalnızca Spark 2 ve Spark 8'e kabloyla bağlıdır" width="820"/></p>
<sub><i>Şekil 1: Sekiz Spark'lık halka. Solda: kablo sırası ve her kablonun iki alt ağı. Sağda: Spark 1 iki Spark'a kabloyla bağlıdır, diğer beşine bağlı değildir.</i></sub>

---

## 2. Test Tasarımı {#test-design}

Testlerde [TP4 çalışmasının]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#test-tools' | relative_url }}) yöntemini izledik: aynı uzun prompt planı, bir ısınma turu ve üç ölçüm turu. Aynı sekiz Spark'ı önce halka şeklinde, sonra bir switch'e bağladık. İmaj, model dosyaları ve motor ayarları aynı kaldı. Yalnızca kablolar, adresler ve NCCL ayarları değişti.

| Bileşen | Değer |
|---|---|
| Model | [Amazon Ergo](https://huggingface.co/Amazon-FMR/Ergo): 1.1 trilyon parametre, 55 milyar etkin, MXFP4, 626 GB |
| Motor | vLLM, `vllm/vllm-openai:amazon-fmr-ergo-arm64` imajı, [Lightfoundry/dgx8-ergo](https://github.com/Lightfoundry/dgx8-ergo) projesinin Spark'a özel çekirdekleriyle (kernel); NCCL 2.31.2 |
| Paralellik | TP8, TP grubunun içinde uzman paralelliğiyle |
| Spekülatif Kod Çözme (speculative decoding) | DSpark, 5 token |
| Halka | Sekiz doğrudan bağlantı kablosu, 0 numaralı port → sıradaki Spark'ın 1 numaralı portu; her birinde 196 Gb/s ölçüldü |
| Switch | MikroTik CRS804, Spark başına bir 200G port; Spark başına 196 Gb/s ölçüldü |

Bu çalışma için ölçülen her istek çıktısını eksiksiz tamamladı. Motorun sayaçlarına göre hiçbir istek ön-ek önbelleğinden (prefix cache) token almadı.

---

## 3. Sonuçlar {#results}

### 3.1. Uzun prompt'lar {#results-long}

| Üç turun medyanı | TTFT, halka (s) | TTFT, switch (s) | Decode, halka (token/s) | Decode, switch (token/s) |
|---|---|---|---|---|
| P1: 1K, 1 istek | 0.90 | 0.86 | 27.2 | 28.7 |
| P2: 8K, 1 istek | 4.30 | 4.27 | 27.4 | 27.3 |
| P3: 32K, 1 istek | 17.89 | 17.70 | 26.5 | 24.8 |
| P4: aynı anda 4 × 8K | 17.76 | 17.63 | 14.4 | 14.7 |

*İstek başına 1,024 çıktı token'ı. P4'te TTFT, dört isteğin sonuncusu ilk token'ını alana kadar geçen süredir; decode hızı istek başınadır.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/long-prompts.png' | relative_url }}" alt="P1–P4 testlerinde halka ve switch için ilk token süresi ve decode hızı" width="820"/></p>
<sub><i>Şekil 2: Halka ve switch için ilk token süresi ve decode hızı.</i></sub>

8K token'dan itibaren TTFT yaklaşık %1 içinde aynıdır; 1K'da fark 0.04 s'dir. Decode hızı en fazla %7 farklıdır ve iki topolojiden hiçbiri sürekli olarak daha hızlı değildir. Spekülatif kod çözmede bir isteğin hızı, tahmin edilen token'ların kaçının model tarafından kabul edildiğine bağlıdır; bu da metinden metne değişir. Buna bağlı olmayan decode adımı süresi de aynı tabloyu gösterir: tek istekli testlerde medyan iki topolojide de 90 ms; P4'te ise halkada 164 ms, switch üzerinden 156 ms.

### 3.2. Kısa prompt'lar {#results-short}

Kısa prompt'larda halkayı, aynı model, reçete ve sekiz Spark'ın switch üzerinden ölçülen ve yayımlanmış [LLM Çıkarım Benchmark Gezgini sonucuyla]({{ '/llm-inference-benchmarks/amazon-ergo/8x-dgx-spark/mxfp4-vllm-tp8-spec5/' | relative_url }}) karşılaştırdık. Bu sonuç 7 Aralık 2026'da aynı protokolle ölçüldü (128 çıktı token'ı, her düzeyde on tur, ortalama değerler).

| Eşzamanlı istekler | TTFT, halka (ms) | TTFT, switch (ms) | Hız, halka (token/s) | Hız, switch (token/s) |
|---|---|---|---|---|
| 1 | 497 | 485 | 32.4 | 34.9 |
| 2 | 645 | 703 | 26.7 | 23.8 |
| 4 | 807 | 807 | 19.0 | 18.9 |
| 8 | 989 | 996 | 13.8 | 14.0 |

*Hız: yayımlanan sonuçta olduğu gibi, ilk token süresi dahil isteğin tamamı boyunca istek başına saniyede üretilen çıktı token'ı.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/short-prompts.png' | relative_url }}" alt="1, 2, 4 ve 8 eşzamanlı kısa istekte halka ve switch için ilk token süresi ve hız" width="820"/></p>
<sub><i>Şekil 3: 1, 2, 4 ve 8 eşzamanlı istekte kısa prompt'lar, halka ve switch.</i></sub>

Tek istekte switch, iki istekte halka daha hızlıdır; dört ve sekiz istekte fark %2'yi geçmez. İki yönde de görülen bu tür farklar, iki koşu arasında normaldir.

### 3.3. Trafik {#results-traffic}

Sonuçların neden örtüştüğünü ilk Spark'ın ağ sayaçları gösteriyor: ağ, iki topolojide de aynı işi yaptı.

| | Halka | Switch |
|---|---|---|
| Prompt token'ı başına gönderilen veri, 8K ve 32K prompt'lar | 5.6–5.7 MB | 5.6–5.7 MB |
| 32K'lık bir prompt için aktarım süresi | 7.6 s | 7.6 s |
| Prefill sırasında en yüksek hız | 196 Gb/s | 195 Gb/s |

*Aktarım süresi: prefill sırasında gönderilen bitlerin 195 Gb/s'ye bölümü.*

Halkada bu prompt'lara ait baytların %99'u, sıradaki Spark'a giden 0 numaralı porttan çıktı. Bu aynı zamanda zorlu bir testtir: aktarımlar Ergo'nun prefill süresinin yaklaşık %43'ünü doldurur; TP4 çalışmasındaki modellerde bu oran %5–12'ydi. Daha yavaş bir yol, ilk token süresinde doğrudan görülürdü.

---

## 4. RoCEnante: Switch Ne Katabilir? {#rocenante}

**Buraya kadar ne yaptık?** Bu noktaya kadarki bütün sonuçlarda Spark'lar arasındaki trafiğin tamamını NVIDIA'nın iletişim kütüphanesi NCCL taşıdı. Bu, bu çalışmaya özel bir tercih değildir; bir modeli birden fazla Spark'ta çalıştırmanın olağan yolu budur. vLLM ve SGLang, aksi belirtilmedikçe all-reduce işlemlerini NCCL'e verir; TP4 çalışmasındaki iki model de böyle çalıştı. NCCL ile halka ve switch aynı performansı gösterir.

**Yeni olan ne?** Küçük mesajlar için artık tek seçenek NCCL değil. NVIDIA, Ekim 2026'da sekiz Spark'lık cluster desteğiyle birlikte **RoCEnante** ile elde ettiği sonuçları yayımladı ([Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)). RoCEnante, küçük all-reduce işlemlerini NCCL'den devralan bir kütüphanedir ve vLLM'in zaten kullandığı GPU çekirdek (kernel) kütüphanesi [FlashInfer](https://github.com/flashinfer-ai/flashinfer)'ın bir parçasıdır. NVIDIA, switch'e bağlı sekiz Spark'ta onunla %45 daha iyi decode ölçeklemesi bildiriyor. NVIDIA bu kütüphaneyi hâlâ değerlendiriyor ve onu "NCCL'in yerini almaz; desteklenen varsayılan seçenek NCCL'dir" diye tanımlıyor.

**Burada neden önemli?** RoCEnante, bütün Spark çiftleri arasında doğrudan bir yol ister. Switch bunu sağlar, sekiz Spark'lık halka sağlamaz. Her şeyi hızlandırsaydı switch, halkanın yetişemeyeceği bir üstünlük kazanır, Bölüm 3'teki sonuç da yalnızca onu kullanmayan cluster'lar için geçerli olurdu. Bu nedenle bu bölümde üç soruya yanıt arıyoruz:

1. RoCEnante, NCCL'den farklı olarak ne yapar (Bölüm 4.1)?
2. Hangi mesajlarda daha hızlıdır ve bir model böyle mesajları ne zaman gönderir (Bölüm 4.2)?
3. Ergo, halkaya ve şimdiye kadar ölçülen switch'li kuruluma göre ondan ne kadar kazanır (Bölüm 4.3)?

Bölüm 4.4 NVIDIA'nın sonuçlarını aynı bakışla ele alıyor, Bölüm 4.6 ise sonucu veriyor.

### 4.1. On dört adım yerine tek değişim {#one-shot}

Halka all-reduce'ta veri komşudan komşuya geçer. Ağaçta birkaç düzey yukarı ve aşağı taşınır. RoCEnante ikisini de yapmaz: her Spark girdisinin tamamını aynı anda diğerlerinin hepsine gönderir ve her biri aldıklarının tamamını kendisi toplar.

| Sekiz Spark arasında all-reduce | Halka (NCCL) | RoCEnante |
|---|---|---|
| Art arda adım sayısı | 14 | 1 değişim |
| Her Spark'ın gönderdiği veri | Mesajın 1.75 katı | Mesajın 7 katı |
| Erişmesi gereken | Sıradaki Spark | Diğer yedisinin tamamı |

Beklemeden kazandırır, bedelini veriyle öder. Mesaj küçük olduğu sürece buna değer. Sekiz Spark'lık halkada Spark'ların çoğu arasında doğrudan bir yol yoktur; bu nedenle RoCEnante bu hâliyle switch gerektirir.

### 4.2. Belirleyici olan mesajın boyutudur {#message-size}

Switch üzerinden sekiz Spark arasında tek bir all-reduce işlemini RoCEnante ve NCCL ile ölçtük:

| Mesaj | RoCEnante (µs) | NCCL (µs) | NCCL'in seçimi |
|---|---|---|---|
| 8 KB | 37 | 60 | ağaç |
| 16 KB | 37 | 86 | ağaç |
| 32 KB | 37 | 98 | halka |
| 96 KB | 56 | 107 | halka |
| 192 KB | 88 | 128 | halka |
| 384 KB | 159 | 163 | halka |
| 768 KB | 288 | 194 | halka |
| 2 MB | 725 | 304 | halka |

*İşlem başına ortalama süre, BF16, dört NCCL kanalı. NCCL'in seçimi kendi kaydından alınmıştır.*

RoCEnante küçük mesajlarda yaklaşık iki kat hızlıdır. İkisi yaklaşık 400 KB'ta eşitlenir, bunun üzerinde NCCL daha hızlıdır. Bu, Bölüm 4.1'deki değiş tokuşun kendisidir: küçük bir mesajda sürenin çoğu on dört adımı beklemekle geçer, RoCEnante ise yalnızca bir kez bekler. Büyük bir mesajda sürenin çoğu veriyi taşımakla geçer, RoCEnante ise dört kat fazla veri taşır.

**Önemli olan prompt'un uzunluğu değil, mesajın boyutudur.** Boyut, modelin aynı anda kaç token üzerinde çalıştığına bağlıdır. Model cevap üretirken her adımda yalnızca en yeni token'ları işler; bu nedenle mesajlar çok uzun bir prompt'tan sonra bile küçük kalır. Prompt'u okurken ise tamamını ya da binlerce token'ını aynı anda işler. Uzun bir prompt'ta mesajlar megabaytlarca büyüklüktedir; yalnızca çok kısa bir prompt'ta küçük kalırlar.

Tablo, switch'in tek başına NCCL'e ne kazandırdığını da gösteriyor: 16 KB'a kadar olan mesajlarda ağaç. Ergo'nun mesajları daha büyüktür, bu nedenle NCCL iki topolojide de aynı halkayı çalıştırır.

### 4.3. Ergo: Ne bekliyorduk, ne ölçtük? {#ergo-rocenante}

**RoCEnante nasıl açıldı?** NVIDIA'nın yazısı nasıl kullanılacağını anlatmıyor, standart vLLM de onu henüz çağırmıyor ([açık talep](https://github.com/vllm-project/vllm/issues/72483)). Kütüphanenin kendisi, FlashInfer'ın parçası olarak vLLM imajında zaten bulunuyor. Eksik olan bağlantıdır; bu çalışmada kullanılan reçete bunu birlikte getiriyor: Lightfoundry/dgx8-ergo projesindeki [`roce_comm.py`](https://github.com/Lightfoundry/dgx8-ergo/blob/main/patches/ergo_opt/roce_comm.py), vLLM başlarken yüklenen ve 4 MB'a kadar olan mesajları RoCEnante'ye veren bir Python dosyasıdır. Reçetedeki iki ayar onu açar: all-reduce için `ERGO_ROCE_AR=1`, all-gather için `ERGO_ROCE_AG=1`. Bu çalışmadaki diğer bütün sonuçlarda ikisi de 0'dır.

**Beklentiyi mesaj boyutları belirliyor.** Ergo, 64 katmanının her birinde iki all-reduce yapar. Attention bloğundan sonraki, token başına 16 KB taşır; uzmanlardan sonraki ise yönlendirilen ve paylaşılan uzmanları birlikte topladığı için token başına 32 KB taşır. DSpark ile her üretim adımında istek başına altı token işlenir: sonuncusu ve beş tahmin. Bölüm 4.2'deki sürelerle bundan şu çıkar:

| Ergo ne yapıyor? | Aynı anda işlenen token | Mesajlar | NCCL'e göre RoCEnante, mesaj başına | Beklentimiz |
|---|---|---|---|---|
| 1 istek için üretim | 6 | 96 ve 192 KB | 51 ve 40 µs daha hızlı | Adımlar yaklaşık 6 ms kısalır |
| 4 istek için üretim | 24 | 384 ve 768 KB | 4 µs daha hızlı ve 94 µs daha yavaş | Kazanç yok, adımlar en fazla 6 ms uzar |
| 1K veya daha uzun bir prompt'u okuma | 1,000–8,192 | 16 MB ve üzeri | Kullanılmaz | Değişmez |

*Adım başına: 64 katman × iki farkın toplamı. Reçete, 4 MB'a kadar olan mesajlarda RoCEnante'yi kullanır, daha büyüklerini NCCL'e bırakır.*

**Sonra ölçtük.** Uzun prompt testlerini switch üzerinden, RoCEnante açıkken ve başka hiçbir şeyi değiştirmeden tekrarladık:

| | TTFT, halka (s) | TTFT, switch (s) | TTFT, switch + RoCEnante (s) | Decode, halka (token/s) | Decode, switch (token/s) | Decode, switch + RoCEnante (token/s) |
|---|---|---|---|---|---|---|
| P1: 1K, 1 istek | 0.90 | 0.86 | 0.87 | 27.2 | 28.7 | 30.4 |
| P2: 8K, 1 istek | 4.30 | 4.27 | 4.27 | 27.4 | 27.3 | 29.5 |
| P3: 32K, 1 istek | 17.89 | 17.70 | 17.60 | 26.5 | 24.8 | 29.1 |
| P4: aynı anda 4 × 8K | 17.76 | 17.63 | 17.42 | 14.4 | 14.7 | 15.4 |

Sonuçlar üç durumda da beklentiyle örtüşüyor:

- **Prompt okuma: beklendiği gibi değişmedi.** İlk token süresi, NCCL kullanan switch'e göre yaklaşık %1 içinde kaldı. Bu mesajlar RoCEnante için fazla büyüktür; iki koşuda da onları NCCL taşır.
- **Tek istek için üretim: beklendiği gibi ve her prompt uzunluğunda hızlandı.** Decode adımı süresi 90 ms'den 80 ms'ye, yani %11 düştü (medyan). Halkada da 90 ms'dir. Uzun bir prompt'tan sonra da mesajlar kısa bir prompt'tan sonraki kadar küçük olduğundan kazanç üç testte de görülüyor: 1K'dan sonra 10 ms, 8K'dan sonra 11 ms, 32K'dan sonra 6 ms. Bu, tablodaki 6 ms kadar veya daha fazladır; tablo, RoCEnante'nin yine devraldığı all-gather işlemlerini içermez.
- **Dört istek için üretim: beklendiği gibi kazanç yok.** Bir adım 159 ms sürdü; NCCL ile 156 ms'ydi. Mesajlar, RoCEnante'nin daha hızlı olduğu sınırı aşmıştır.

Burada doğru ölçüt adım başına süredir. Saniyedeki token sayısı, modelin tahmin edilen token'ların kaçını kabul ettiğine de bağlıdır; bu metinden metne değişir ve hızın neden P1'de %6, P3'te %17 arttığını açıklar.

**Küçük mesajların görüldüğü diğer durum çok kısa prompt'lardır.** Bunları 8 ile 400 token arasındaki prompt'larla ve aynı anda tek istekle ayrıca test ettik:

| Prompt | TTFT, NCCL ile switch (ms) | TTFT, switch + RoCEnante (ms) | Fark |
|---|---|---|---|
| 8 token | 218 | 112 | −%49 |
| 32 token | 288 | 183 | −%36 |
| 64 token | 337 | 257 | −%24 |
| 120 token | 408 | 376 | −%8 |
| 200 token | 423 | 451 | +%7 |
| 256 token | 473 | 520 | +%10 |
| 300 token | 431 | 418 | −%3 |
| 400 token | 503 | 487 | −%3 |

*Her uzunluk için on bir isteğin medyanı.*

Yön yine beklendiği gibi: prompt ne kadar kısaysa kazanç o kadar büyük. 200 ve 256 token'da attention bloğundan sonraki mesajlar 3–4 MB'tır. Reçete bunları hâlâ RoCEnante'ye verir, oysa bu boyutta NCCL daha hızlıdır; bu nedenle prompt daha uzun sürer. 256 token'ın üzerinde mesajlar 4 MB sınırını aşar, işi NCCL devralır ve fark %3'ü geçmez. En kısa prompt'lardaki kazanç, Bölüm 4.2'deki sürelerin tek başına açıkladığından daha büyüktür; bir kısmı, motorun bu kadar küçük geçişleri çalıştırma biçiminden kaynaklanır.

**Değiş tokuşun kendisi ağ sayaçlarında görülüyor.** Ergo tek istek için üretim yaparken ilk Spark, RoCEnante ile yaklaşık 14 Gb/s, NCCL ile 7 Gb/s gönderdi: daha az beklemek için daha çok veri. Prompt okurken iki koşuda da aynı miktarda veri gönderdi.

### 4.4. NVIDIA'nın sonuçlarına bu açıdan bakış {#nvidia-results}

NVIDIA'nın ölçümlerinde Qwen3.8-27B (NVFP4) modeli, tek istek ve 8K'lık bir prompt kullanılıyor; spekülatif kod çözme kapalı. RoCEnante'nin en çok işe yaradığı durum budur: en küçük mesajlar ve aralarında az hesaplama.

| Sekiz Spark, tek Spark'a göre decode | Ölçekleme |
|---|---|
| Switch, RoCEnante olmadan | 3.05× |
| Halka | 3.38× |
| Switch, RoCEnante ile | 4.43× |

*NVIDIA'nın yazısındaki Şekil 1 ve Tablo 2'den.*

RoCEnante olmadan NVIDIA'nın halkası da switch'in gerisinde kalmıyor; bu, çok daha küçük bir modelle Bölüm 3'teki sonuçla örtüşüyor. RoCEnante ile switch, NVIDIA'nın testinde %45, Ergo'da ise adım başına yaklaşık %11 kazanıyor. Ergo'nun mesajları daha büyüktür ve mesajlar arasında daha uzun süre hesap yapar. NVIDIA, kendi modelinin kuantize edilmemiş sürümü için yaklaşık %18 bildiriyor.

### 4.5. Destek ve halkalar için gelecekte ne var? {#nvidia-support}

NVIDIA dört Spark için halka, sekiz Spark için ise switch öneriyor: cluster'ı bölebilmek, all-to-all iş yüklerini çalıştırmak ve RoCEnante'yi kullanmak için. Araçları da bu çizgiyi izliyor: [NVIDIA Sync](https://docs.nvidia.com/sync/latest/cluster-assistant.html)'in Cluster Assistant'ı switch üzerinden sekiz Spark'a kadar, halkada ise yalnızca dört Spark'a kadar kurulum yapıyor. Sekiz Spark'lık halka çalışır, ancak elle yapılandırılır.

Tek değişimle çalışan kolektif işlemler sonsuza dek switch'e bağlı değil. NVIDIA'nın açık kaynaklı çıkarım sunucusu araştırma prototipi [Hyperflare](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), paketleri aradaki Spark'lara ilettirerek RoCEnante'yi on altı Spark'a kadar fiziksel halkada çalıştırıyor. Belgelerinde şimdilik yalnızca dört Spark'lık halkalar test edilmiş olarak geçiyor.

### 4.6. Sonuç: RoCEnante ne zaman fark yaratır? {#rocenante-conclusion}

**Bir modeli çalıştırmanın olağan yolu olan NCCL ile sekiz Spark'lık halka ve switch aynı performansı gösterir. RoCEnante, model aynı anda az sayıda token üzerinde çalıştığında switch'e üstünlük sağlar: tek bir istek veya çok az istek için üretim yaparken ve çok kısa prompt'ları okurken.**

| Spark'lar ne yapıyor? | NCCL ile halka veya switch | RoCEnante ile switch |
|---|---|---|
| Tek istek için üretim | aynı | daha hızlı: Ergo'da adımlar %11 daha kısa, NVIDIA'nın daha küçük bir modelle yaptığı testte %45 daha iyi ölçekleme |
| Çok kısa bir prompt'u okuma | aynı | Ergo'da yaklaşık 120 token'a kadar daha hızlı |
| Aynı anda birkaç istek için üretim | aynı | Ergo'da dört istekten itibaren kazanç yok |
| 1K token veya daha uzun bir prompt'u okuma | aynı | kazanç yok: mesajlar fazla büyük |

RoCEnante switch'i genel olarak hızlandırmaz, halkayı da yavaşlatmaz. Cluster çoğunlukla aynı anda tek bir kullanıcıya hizmet veriyorsa veya çok kısa prompt'ları yanıtlıyorsa ve her an önemliyse switch seçmek için bir nedendir. Uzun prompt'larda veya aynı anda birden fazla kullanıcıda Bölüm 3'teki karşılaştırmayı değiştirmez.

---

## 5. Switch Olmadan Neler Yapılabilir, Neler Yapılamaz? {#without-a-switch}

[TP4 çalışmasının]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#still-need-a-switch' | relative_url }}) 10. bölümü, switch gerektiren iş yüklerini listeler. Bu liste sekiz Spark için de geçerlidir. Üç noktaya ekleme yapmak gerekir.

### 5.1. Uzman paralelliğinin iki türü {#expert-parallelism}

TP4 çalışması, Spark'lar arasında uzman paralelliğinin halkada çalışmadığını söyler. Oysa Ergo burada uzman paralelliğiyle çalışıyor. İkisi de doğrudur, çünkü bu ad iki farklı çalışma biçimini kapsar. İkisinde de her Spark, bir Mixture-of-Experts modelinin bazı uzmanlarını bütün olarak tutar. Aralarındaki fark, bir Spark'ta hangi token'ların bulunduğudur:

- **Her Spark farklı token'lar üzerinde çalışır** (veri paralelliğiyle birlikte uzman paralelliği). Bir token'ın, uzmanlarının bulunduğu Spark'lara gitmesi, sonuçların da geri dönmesi gerekir. Bu, bütün Spark çiftleri arasında bir all-to-all işlemidir. TP4 çalışmasında kastedilen tür budur ve **switch gerektirir**.
- **Bütün Spark'lar aynı token'lar üzerinde çalışır** (tek bir tensör paralel grubun içinde uzman paralelliği, veri paralelliği 1). Her Spark'ta zaten bütün token'lar vardır; her biri yalnızca kendi uzmanlarını hesaplar ve kısmi sonuçlar bir all-reduce ile toplanır. **Bu tür**, diğer tensör paralel hesaplar gibi **halkada çalışır**.

vLLM'de `--enable-expert-parallel` seçeneğini `--tensor-parallel-size 8` ile ve veri paralelliği olmadan kullandığınızda ikinci tür çalışır.

### 5.2. Batch-sharded sampling switch gerektirir {#batch-sharded-sampling}

vLLM'in `--enable-batch-sharded-sampling` seçeneği, bir sonraki token'ın seçimini all-to-all işlemiyle Spark'lara dağıtır. Halkada başlatma, `ibv_modify_qp failed with 110 Connection timed out` hatası ve ardından gelen `batch_shard.py` satırıyla başarısız olur. Seçeneği kaldırın; model onsuz çalışır.

### 5.3. Sekiz Spark tek bir gruptur {#one-group}

Sekiz Spark'lık bir halka, yeniden kablolamadan dörder Spark'lık iki halkaya bölünemez. Bu nedenle **sekiz Spark'ın tamamında tek bir model** veya komşu Spark çiftlerinde küçük modeller sunar. Switch'li kurulumda ise gruplar yalnızca bir yazılım ayarıdır. Sekiz Spark için switch seçmenin başlıca pratik nedeni budur.

---

## 6. Kurulum {#setup}

[DGX Spark 8-Node Switch'siz Halka Kurulum Rehberi]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }}), kablolardan çalışan bir modele kadar bütün adımları anlatır. Switch ile çalışan bir kurulumu halkaya taşımak için TP4 çalışmasının III. Kısmını izleyin. Yalnızca şu noktalar farklıdır:

- **Kablolar ve adresler:** tek bir halka oluşturan sekiz kablo ve kurulum komutunda kablo sırasıyla verilen sekiz adres. Kablolar takıldıktan sonra sekiz Spark'ın tamamını yeniden başlatın.
- **NCCL ayarları:** TP4 çalışmasının 8.1. bölümündeki blok, değişmeden. Cihaz adları Spark'tan Spark'a değişebilir. NCCL, bir Spark'ta bulunmayan adları yok saydığından tek bir reçetenin `NCCL_IB_HCA` ayarında iki ad grubu da yer alabilir: `rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1,mlx5_0,mlx5_1,mlx5_2,mlx5_3`.
- **Motor seçenekleri:** `--enable-batch-sharded-sampling` kullanılmaz. Lightfoundry/dgx8-ergo reçetesinde RoCEnante'yi de kapatmak gerekir (`ERGO_ROCE_AR=0`, `ERGO_ROCE_AG=0`), çünkü bütün Spark'lar arasında doğrudan bir yol ister.

İmajı yeniden derlemek veya NCCL'e yama uygulamak gerekmez.

**Destek:** NVIDIA, doğrudan kablolamayı en fazla dört Spark için destekler (Bölüm 4.5); bu nedenle sekiz Spark'lık halka elle yapılandırılır.

---

## 7. Sekiz Spark'lık Halkalar Üzerine Diğer Çalışmalar {#other-work}

NVIDIA dışında, sekiz Spark'lık bir halkada model çalıştıran bir proje biliyoruz:

- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)**, NCCL'in yerine, veriyi aradaki Spark'lar üzerinden iletebilen kendi kütüphanesini kullanıyor. 32K bağlamla, TP8'de DeepSeek-V4.1-Flash için 1 / 4 / 8 istekte toplam 74 / 174 / 259 token/s, GLM-5.3 için 46 / 94 / 129 token/s bildiriyor. Kardeş projesi [net-sircl](https://github.com/FujitsuPolycom/net-sircl) NCCL'i koruyup ona bir ağ eklentisi ekliyor; sekiz Spark'ta bir modelle değil, kolektif işlemlerle test edilmiş.

Dörtten büyük başka halkalar da var: burada kullanılan NCCL ayarlarından ikisine (`NCCL_IB_MERGE_NICS=0` ve `NCCL_IB_SUBNET_AWARE_ROUTING=1`) ihtiyaç duyan [altı Spark'lık bir halka](https://forums.developer.nvidia.com/t/377435) ve [beş Spark'lık bir halka](https://github.com/HawkBearPig/dgpp/issues/232).

Bu çalışma bunlara, aynı sekiz Spark üzerinde, standart NCCL ve sekiz Spark'ın tamamına ihtiyaç duyan bir modelle yapılmış bir halka–switch karşılaştırması ekliyor.

---

## 8. Sonuç {#conclusion}

Tensör paralelliğinde her Spark'ın yalnızca komşularına erişmesi yeterlidir ve bu, Spark sayısıyla değişmez. Halka şeklinde bağlanan sekiz DGX Spark, 1.1 trilyon parametreli bir modeli 200 Gb/s switch üzerinden olduğu gibi çalıştırır; ilk token süresinde ve decode hızında anlamlı bir fark yoktur. NCCL ikisinde de aynı halkayı çalıştırır.

**Tek bir büyük modeli sekiz DGX Spark üzerinde tensör paralelliğiyle sunmak için switch gerekmez.** Cluster birden fazla modele bölünecekse, hızlı depolamaya bağlanacaksa veya all-to-all iş yükleri için kullanılacaksa, ya da tek bir kullanıcının üretim hızı en önemli ölçütse ve RoCEnante'yi kullanmak istiyorsanız switch'i de planlayın.

---

## Ek: Tekrarlanabilirlik {#reproducibility}

| Bileşen | Değer |
|---|---|
| İmaj | `vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc` |
| vLLM, PyTorch, NCCL | 0.1.dev26190+g7fd7b0f93, 2.14.0, 2.31.2 (yüklenen sürüm) |
| Model | `Amazon-FMR/Ergo`, revizyon `6c3135eb`; taslak model `Amazon-FMR/Ergo-dspark`, revizyon `dd6ea892` |
| Reçete | Lightfoundry/dgx8-ergo, commit `4a58daf`, r22 yapılandırması; 256K bağlam, 12 istek, geçiş başına 8,192 token |
| NCCL | Halka: Bölüm 6; switch: 1 numaralı portun iki cihazı, algoritmayı NCCL seçer; ikisinde de dört kanal |
| Halka adresleri | eugr/spark-vllm-docker `setup-cluster.sh --topology ring`, commit `e8969e2`, MTU 9000 |
| Uzun prompt'lar | [netinfermon](https://github.com/openzeka/netinfermon) bağlantı hızı planı, seed 20261013 |
| RoCEnante | Reçetedeki gibi: `ERGO_ROCE_AR=1`, `ERGO_ROCE_AG=1`, 4 MB'a kadar; FlashInfer 0.7.4; 21 Aralık 2026'da ölçüldü |
| Kısa prompt'lar | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Sistemler | 8× DGX Spark, çekirdek 6.17.0-1029-nvidia, sürücü 580.173.02 |

## Kaynaklar {#resources}

- [Dört DGX Spark ile Switch Olmadan TP4 Çıkarım]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [DGX Spark'lar Üzerinde Tensör Paralel Çıkarım İçin Ağ Bağlantı Hızı (200G ve 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [DGX Spark 8-Node Switch'siz Halka Kurulum Rehberi]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/), NVIDIA, Ekim 2026
- [NVIDIA Sync: Cluster Assistant](https://docs.nvidia.com/sync/latest/cluster-assistant.html), desteklenen topolojiler, Aralık 2026
- [Hyperflare: multi-host serving](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA, halka ve zincir aktarımı
- [DGX Spark 8-Node AI Cluster Kurulum Rehberi]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (switch ile)
