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

- **Halka şeklinde bağlanan sekiz DGX Spark, TP8'i 200 Gb/s'lik bir switch kadar hızlı çalıştırıyor.** 1.1 trilyon parametreli Amazon Ergo modelinde ilk token süresi (TTFT), 128 ile 32K token arasında switch'e göre %5, 8K ve üzerinde yaklaşık %1 içinde kaldı. Bir decode adımı iki topolojide de 90 ms sürdü.
- **Tasarım gereği bir fark da beklemiyoruz.** NCCL, büyük mesajlarda switch varken de halka all-reduce kullanır; yani her Spark zaten yalnızca mantıksal halkadaki komşularıyla haberleşir. Fiziksel halka, bu aktarımların her birine kendi kablosunu verir. Bu, dört Spark için olduğu gibi sekiz Spark için de geçerlidir.
- **Uzman paralelliği halkada çalışabilir.** TP4 çalışması, Spark'lar arasında uzman paralelliğini switch gerektiren iş yükleri arasında sayar. Orada kastedilen, all-to-all gerektiren türdür. Tek bir tensör paralel grubun içinde ise yalnızca all-reduce yeterlidir ve Ergo burada bu şekilde çalıştı (Bölüm 5).
- **NVIDIA'nın yeni kütüphanesi RoCEnante, switch'i yalnızca küçük mesajlarda hızlandırıyor.** Switch gerektiriyor. Tek istekte Ergo'nun decode adımlarını %11 kısalttı, çok kısa prompt'larda da ilk token daha erken geldi. Birden fazla istekte veya 1K token ve daha uzun prompt'larda kazanç sağlamadı (Bölüm 4).
- **Switch, esneklik için hâlâ gereklidir:** dörder Spark üzerinde iki ayrı model, depolamaya 200 Gb/s erişim veya all-to-all iş yükleri.

---

## 1. Neden Bir Fark Beklemiyoruz? {#why-no-difference}

TP4 çalışması, dört Spark'lık halkada bir ağ darboğazı bulmamış, daha büyük halkaları ise test kapsamı dışında bırakmıştı. Oradaki açıklama (3. bölüm) Spark sayısına bağlı değildir. Tensör paralelliğinde Spark'lar kısmi sonuçlarını bir *all-reduce* işlemiyle toplar. Bu işlemi yapan NCCL kütüphanesinin **halka all-reduce** algoritması adım adım ilerler: her adımda her Spark, sıradaki Spark'a veri gönderir ve bir öncekinden veri alır. Başka hiçbir Spark'a ihtiyaç duymaz.

- **Prefill** sırasında büyük mesajlar taşınır. NCCL bunlar için switch varken de halka all-reduce kullanır: sekiz Spark'ta kaydı, 32 KB ve üzerindeki her mesaj için halkayı gösteriyor. Her Spark zaten yalnızca mantıksal komşularıyla haberleşir; switch de her aktarımı o komşuya iletmekle kalır. Switch'in yerine doğrudan kablo koyduğunuzda bayt sayısı, adım sayısı ve bağlantı hızı aynı kalır.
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

Testlerde [TP4 çalışmasının]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#test-tools' | relative_url }}) yöntemini izledik:

- **Kısa prompt'lar:** 128 token giriş ve 128 token çıkış; aynı anda 1, 2, 4 ve 8 istek, her düzeyde on tur.
- **Uzun prompt'lar:** tek istekle 1K, 8K ve 32K token ve aynı anda dört 8K prompt; 1,024 token çıkış, bir ısınma turu ve üç ölçüm turu.

Bütün sonuçlar medyan değerlerdir. Aynı sekiz Spark'ı önce halka şeklinde, sonra bir switch'e bağladık. İmaj, model dosyaları ve motor ayarları aynı kaldı. Yalnızca kablolar, adresler ve NCCL ayarları değişti.

| Bileşen | Değer |
|---|---|
| Model | [Amazon Ergo](https://huggingface.co/Amazon-FMR/Ergo): 1.1 trilyon parametre, 55 milyar etkin, MXFP4, 626 GB |
| Motor | vLLM, `vllm/vllm-openai:amazon-fmr-ergo-arm64` imajı, [Lightfoundry/dgx8-ergo](https://github.com/Lightfoundry/dgx8-ergo) projesinin Spark'a özel çekirdekleriyle (kernel); NCCL 2.31.2 |
| Paralellik | TP8, TP grubunun içinde uzman paralelliğiyle |
| Spekülatif Kod Çözme (speculative decoding) | DSpark, 5 token |
| Halka | Sekiz doğrudan bağlantı kablosu, 0 numaralı port → sıradaki Spark'ın 1 numaralı portu; her birinde 196 Gb/s ölçüldü |
| Switch | MikroTik CRS804, Spark başına bir 200G port; Spark başına 196 Gb/s ölçüldü |

Kısa prompt testi switch üzerinden iki kez yapıldı; iki koşu da sayılıyor, yalnızca ilkinin 8 istekli düzeyi hariç: o sırada bir Spark'ın yönetim bağlantısı 20 saniye koptu. Bu çalışma için ölçülen her istek çıktısını eksiksiz tamamladı. Motorun sayaçlarına göre hiçbir istek ön-ek önbelleğinden (prefix cache) token almadı.

---

## 3. Sonuçlar {#results}

### 3.1. Tek istek {#results-long}

| Prompt | TTFT, halka | TTFT, switch | Decode, halka (token/s) | Decode, switch (token/s) |
|---|---|---|---|---|
| 128 token | 0.51 s | 0.48 s | 36.0 | 34.9 |
| 1K | 0.90 s | 0.86 s | 27.2 | 28.7 |
| 8K | 4.30 s | 4.27 s | 27.4 | 27.3 |
| 32K | 17.89 s | 17.70 s | 26.5 | 24.8 |

*Medyan değerler. Çıktı: 128 token'lık prompt'tan sonra 128 token, diğerlerinden sonra 1,024 token.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/results-one-request.png' | relative_url }}" alt="128, 1K, 8K ve 32K token'da tek istekle ilk token süresi ve decode hızı, halka ve switch" width="820"/></p>
<sub><i>Şekil 2: Aynı anda tek istek, halka ve switch.</i></sub>

**İlk token süresi aynı.** Her prompt uzunluğunda %5 içinde, 8K ve üzerinde yaklaşık %1 içinde kalıyor. Ağ trafiğinin neredeyse tamamı prompt okunurken oluşur ve bu trafik iki topolojide de aynıydı (Bölüm 3.3).

**Decode adımı süresi de aynı: iki topolojide de medyan 90 ms.** Saniyedeki token cinsinden decode hızı ise spekülatif kod çözme yüzünden daha çok değişir. Bir adım, modelin beş tahmininden kabul ettiği kadar token üretir; bu sayı aynı metinde bile koşudan koşuya değişir. Switch üzerinden yapılan iki koşuda aynı kısa prompt saniyede 27 ve 44 token hızında çözüldü. Yalnızca 128 çıktı token'ında ilk satırı bu şans belirler. 1,024 çıktı token'ında fark dengelenir; halka ile switch arasındaki fark iki yönde de en fazla %7'dir.

### 3.2. Aynı anda birden fazla istek {#results-short}

| Aynı anda istek | TTFT, halka | TTFT, switch | Decode, halka (token/s) | Decode, switch (token/s) |
|---|---|---|---|---|
| 2 × 128 token | 0.63 s | 0.70 s | 31.0 | 23.8 |
| 4 × 128 token | 0.75 s | 0.81 s | 21.2 | 18.9 |
| 8 × 128 token | 0.89 s | 1.00 s | 15.0 | 14.0 |
| 4 × 8K | 17.76 s | 17.63 s | 14.4 | 14.7 |

*İstek başına medyan değerler. 4 × 8K için TTFT, dört istekten sonuncusu ilk token'ını alana kadar geçen süredir.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/results-concurrent.png' | relative_url }}" alt="128 token'lık 1, 2, 4 ve 8 eşzamanlı istekte ilk token süresi ve decode hızı, halka ve switch" width="820"/></p>
<sub><i>Şekil 3: 128 token'lık prompt'lar, aynı anda 1, 2, 4 ve 8 istek, halka ve switch.</i></sub>

Birden fazla kısa prompt'ta ilk token süresi halkada %7–11 daha kısa, decode ise %7–30 daha hızlı. Dört uzun prompt'ta ikisi %2 içinde kalıyor; bir decode adımı halkada 164 ms, switch üzerinden 156 ms sürdü.

### 3.3. Trafik {#results-traffic}

İlk Spark'ın ağ sayaçları sonuçların neden örtüştüğünü gösteriyor: iki topolojide de aynı işi yaptı. 8K ve 32K prompt'larda iki topolojide de prompt token'ı başına 5.6–5.7 MB gönderdi. 32K prompt, bağlantılarını iki topolojide de 7.6 s meşgul etti; tepe hız halkada 196 Gb/s, switch üzerinden 195 Gb/s oldu. Halkada bu baytların %99'u port 0'dan, yani sıradaki Spark'a doğru çıktı.

Bu aynı zamanda zorlu bir test. Aktarımlar Ergo'nun prefill süresinin yaklaşık %43'ünü dolduruyor; TP4 çalışmasındaki modellerde bu oran %5–12'ydi. Bu nedenle daha yavaş bir yol, doğrudan ilk token süresine yansırdı.

---

## 4. RoCEnante: Switch Ne Katabilir? {#rocenante}

Bölüm 3'teki her şeyde, vLLM ve SGLang'in aksi belirtilmedikçe Spark'lar arasındaki bütün trafik için kullandığı NCCL kullanıldı. NVIDIA, Ekim 2026'da küçük all-reduce işlemlerini NCCL'den devralan bir kütüphane olan **RoCEnante** ile sekiz Spark'lık sonuçlar yayımladı ([Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)). Kütüphane [FlashInfer](https://github.com/flashinfer-ai/flashinfer)'ın bir parçası; NVIDIA onu "NCCL'in yerini almaz; desteklenen varsayılan seçenek NCCL'dir" diye tanımlıyor. RoCEnante, bütün Spark çiftleri arasında doğrudan bir yol ister: switch'te bu yol vardır, sekiz Spark'lık halkada yoktur. Bu nedenle Ergo'yu switch üzerinden RoCEnante ile de çalıştırdık.

### 4.1. Küçük mesajlarda hızlı, büyüklerde yavaş {#one-shot}

Halka all-reduce'ta her Spark veriyi komşusuna aktarır; sekiz Spark'ta bu, art arda on dört kez olur. RoCEnante'de ise her Spark girdisinin tamamını aynı anda diğer yedisine gönderir ve her biri aldıklarını kendisi toplar. On dört adım yerine tek değişim olur, ancak her Spark mesajın 1.75 katı yerine 7 katını gönderir.

Bu nedenle RoCEnante, sürenin çoğu beklemeyle geçtiğinde, yani küçük mesajlarda kazanır; sürenin çoğu veriyi taşımakla geçtiğinde ise kaybeder. Sekiz Spark'ımızda switch üzerinden 96 KB'lık bir all-reduce, RoCEnante ile 56 µs, NCCL ile 107 µs sürdü. 768 KB'ta 288 µs'ye karşı 194 µs sürdü. İkisi yaklaşık 400 KB'ta eşitleniyor.

Ergo'nun mesajlarının boyutu, aynı anda kaç token işlediğine bağlıdır. 64 katmanının her biri, token başına 16 KB ve 32 KB'lık iki all-reduce yapar. **Tek istek için üretimde** her adım altı token işler: sonuncusu ve beş tahmin; bu nedenle mesajlar 96 ve 192 KB'tır. **Prompt okurken** ise prompt'un tamamı aynı anda işlenir; bu nedenle 1K'lık bir prompt bile 16 ve 32 MB gönderir.

**RoCEnante nasıl açıldı?** NVIDIA'nın yazısı RoCEnante'nin nasıl kullanılacağını anlatmıyor, standart vLLM de onu henüz çağırmıyor ([açık talep](https://github.com/vllm-project/vllm/issues/72483)). Bu çalışmada kullanılan reçete bağlantıyı birlikte getiriyor: Lightfoundry/dgx8-ergo projesindeki [`roce_comm.py`](https://github.com/Lightfoundry/dgx8-ergo/blob/main/patches/ergo_opt/roce_comm.py), vLLM başlarken yüklenir ve 4 MB'a kadar olan mesajları RoCEnante'ye verir. `ERGO_ROCE_AR=1` (all-reduce) ve `ERGO_ROCE_AG=1` (all-gather) ayarları onu açar. Bu çalışmadaki diğer bütün sonuçlarda ikisi de 0'dır.

### 4.2. Ergo ile sonuçlar {#ergo-rocenante}

Bütün testleri switch üzerinden, RoCEnante açıkken ve başka hiçbir şeyi değiştirmeden tekrarladık:

| Switch üzerinden | TTFT, NCCL | TTFT, RoCEnante | Decode, NCCL (token/s) | Decode, RoCEnante (token/s) |
|---|---|---|---|---|
| 128 token | 0.49 s | 0.46 s | 43.6 | 44.3 |
| 1K | 0.86 s | 0.87 s | 28.7 | 30.4 |
| 8K | 4.27 s | 4.27 s | 27.3 | 29.4 |
| 32K | 17.70 s | 17.60 s | 24.8 | 29.1 |
| 2 × 128 token | 0.61 s | 0.59 s | 31.3 | 31.0 |
| 4 × 128 token | 0.73 s | 0.75 s | 21.6 | 21.8 |
| 8 × 128 token | 0.86 s | 0.92 s | 16.4 | 15.0 |
| 4 × 8K | 17.63 s | 17.42 s | 14.7 | 15.4 |

*Bölüm 3'teki gibi medyan değerler. NCCL kullanan halka, NCCL kullanan switch gibi performans gösterir (Bölüm 3).*

Sonuçlar mesaj boyutlarını izliyor:

- **Tek istek için üretim hızlanıyor.** Bir decode adımı 90 ms yerine 80 ms sürdü (medyan); her prompt uzunluğundan sonra %11 daha kısa. Prompt ne kadar uzun olursa olsun mesajlar 96 ve 192 KB'tır; RoCEnante en hızlı burada.
- **Birden fazla istek için üretim hızlanmıyor.** Her istek bir adıma altı token ekler; bu nedenle dört istekte mesajlar 384 ve 768 KB'tır, yani ikisinin eşit olduğu noktanın çevresinde: bir adım NCCL ile 156 ms, RoCEnante ile 159 ms sürdü. Sekiz istekte mesajlar 768 KB ve 1.5 MB'tır; burada NCCL daha hızlıdır ve decode RoCEnante ile %9 daha yavaştı.
- **1K token ve daha uzun prompt'ları okuma değişmiyor**, fark yaklaşık %1 içinde. Bu mesajlar 4 MB sınırının çok üzerindedir; bu nedenle iki koşuda da onları NCCL taşır.

Değiş tokuşun kendisi ağ sayaçlarında görülüyor. Ergo tek istek için üretim yaparken ilk Spark RoCEnante ile yaklaşık 14 Gb/s, NCCL ile 7 Gb/s gönderdi: daha çok veri, daha az bekleme.

**Çok kısa prompt'larda ilk token daha erken geliyor.** Tek istekte ilk token, 8 token'lık bir prompt'tan sonra 106 ms daha erken (218 ms'ye karşı 112 ms), 120 token'dan sonra 32 ms daha erken geldi. 200 ile 256 token arasında %7–10 daha geç geldi; 300 token'dan itibaren ikisi %3 içinde:

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/rocenante-short-prompts.png' | relative_url }}" alt="8 ile 400 token arasındaki prompt'larda ilk token süresi, RoCEnante ile ve RoCEnante olmadan switch" width="560"/></p>
<sub><i>Şekil 4: Prompt uzunluğuna göre ilk token süresi, tek istek, on bir isteğin medyanı.</i></sub>

Yavaş kısım mesaj boyutlarını izliyor. 200 ile 256 token arasında attention bloğundan sonraki mesajlar 3–4 MB'tır: reçete bunları hâlâ RoCEnante'ye verir, oysa bu boyutta NCCL daha hızlıdır. 256 token'ın üzerinde 4 MB sınırını aşarlar ve işi NCCL devralır. 120 token'a kadarki kazanç, all-reduce sürelerinin açıkladığından daha büyük: bu süreler 8 token'da birkaç milisaniye verirken ölçülen fark 106 ms.

### 4.3. NVIDIA'nın sonuçları {#nvidia-results}

NVIDIA daha büyük bir kazanç ölçtü. Qwen3.8-27B (NVFP4), tek istek, 8K'lık bir prompt ve spekülatif kod çözme olmadan, sekiz Spark tek bir Spark'ın decode hızının switch üzerinden 3.05 katına, halkada 3.38 katına, RoCEnante ile switch üzerinden 4.43 katına ulaştı. RoCEnante olmadan halka orada da switch'in gerisinde kalmıyor; Bölüm 3'teki gibi.

Kazancın Ergo'daki %11'den büyük olmasının iki nedeni var. Spekülatif kod çözme olmadan her adım altı yerine tek token işler; bu nedenle mesajlar daha da küçüktür. 27B'lik bir model de mesajlar arasında daha az hesap yapar; bu nedenle all-reduce işlemleri her adımın daha büyük bir kısmını oluşturur. NVIDIA, modelinin kuantize edilmemiş sürümü için yaklaşık %18 bildiriyor.

### 4.4. Sonuç: RoCEnante ne zaman fark yaratır? {#rocenante-conclusion}

**NCCL ile sekiz Spark'lık halka ve switch aynı performansı gösterir. RoCEnante ile switch, yalnızca modelin küçük mesajlar gönderdiği durumlarda daha hızlıdır: tek istek için üretimde ve çok kısa prompt'larda. Birden fazla istekte veya uzun prompt'larda kazanç sağlamaz.**

Cluster çoğunlukla aynı anda tek bir kullanıcıya hizmet veriyorsa ve saniyedeki her token önemliyse, switch seçmek için bir nedendir. Aynı anda birden fazla kullanıcıda veya uzun prompt'larda Bölüm 3'teki karşılaştırmayı değiştirmez.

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

**Destek:** NVIDIA dört Spark için halka, sekiz Spark için switch öneriyor. [NVIDIA Sync](https://docs.nvidia.com/sync/latest/cluster-assistant.html)'in Cluster Assistant'ı switch üzerinden sekiz Spark'a kadar, halkada ise yalnızca dört Spark'a kadar kurulum yapıyor; bu nedenle sekiz Spark'lık halka elle yapılandırılır.

---

## 7. Sekiz Spark'lık Halkalar Üzerine Diğer Çalışmalar {#other-work}

NVIDIA dışında, sekiz Spark'lık bir halkada model çalıştıran bir proje biliyoruz:

- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)**, NCCL'in yerine, veriyi aradaki Spark'lar üzerinden iletebilen kendi kütüphanesini kullanıyor. 32K bağlamla, TP8'de DeepSeek-V4.1-Flash için 1 / 4 / 8 istekte toplam 74 / 174 / 259 token/s, GLM-5.3 için 46 / 94 / 129 token/s bildiriyor. Kardeş projesi [net-sircl](https://github.com/FujitsuPolycom/net-sircl) NCCL'i koruyup ona bir ağ eklentisi ekliyor; sekiz Spark'ta bir modelle değil, kolektif işlemlerle test edilmiş.

RoCEnante gibi tek değişimle çalışan kolektif işlemler sonsuza dek switch'e bağlı değil. NVIDIA'nın açık kaynaklı çıkarım sunucusu araştırma prototipi [Hyperflare](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), paketleri aradaki Spark'lara ilettirerek RoCEnante'yi on altı Spark'a kadar fiziksel halkada çalıştırıyor; belgelerinde şimdilik dört Spark'lık halkalar test edilmiş olarak geçiyor.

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
| Kısa prompt'lar | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark); Şekil 4'teki prompt uzunluğu testi: ham token prompt'ları, her uzunlukta on bir istek |
| Sistemler | 8× DGX Spark, çekirdek 6.17.0-1029-nvidia, sürücü 580.173.02 |

## Kaynaklar {#resources}

- [Dört DGX Spark ile Switch Olmadan TP4 Çıkarım]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [DGX Spark'lar Üzerinde Tensör Paralel Çıkarım İçin Ağ Bağlantı Hızı (200G ve 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [DGX Spark 8-Node Switch'siz Halka Kurulum Rehberi]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/), NVIDIA, Ekim 2026
- [NVIDIA Sync: Cluster Assistant](https://docs.nvidia.com/sync/latest/cluster-assistant.html), desteklenen topolojiler, Aralık 2026
- [Hyperflare: multi-host serving](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA, halka ve zincir aktarımı
- [DGX Spark 8-Node AI Cluster Kurulum Rehberi]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (switch ile)
