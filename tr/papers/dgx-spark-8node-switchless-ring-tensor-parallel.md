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
last_modified_date: 2026-12-18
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
- **Uzman paralelliği halkada çalışabilir.** TP4 çalışması, Spark'lar arasında uzman paralelliğini switch gerektiren iş yükleri arasında sayar. Orada kastedilen, all-to-all gerektiren türdür. Tek bir tensör paralel grubun içinde ise yalnızca all-reduce yeterlidir ve Ergo burada bu şekilde çalıştı (Bölüm 4).
- **Switch, esneklik için hâlâ gereklidir:** dörder Spark üzerinde iki ayrı model, depolamaya 200 Gb/s erişim veya all-to-all iş yükleri.

---

## 1. Neden Bir Fark Beklemiyoruz? {#why-no-difference}

TP4 çalışması, dört Spark'lık halkada bir ağ darboğazı bulmamış, daha büyük halkaları ise test kapsamı dışında bırakmıştı. Oradaki açıklama (3. bölüm) Spark sayısına bağlı değildir. Tensör paralelliğinde Spark'lar kısmi sonuçlarını bir *all-reduce* işlemiyle toplar. Bu işlemi yapan NCCL kütüphanesinin **halka all-reduce** algoritması adım adım ilerler: her adımda her Spark, sıradaki Spark'a veri gönderir ve bir öncekinden veri alır. Başka hiçbir Spark'a ihtiyaç duymaz.

- **Prefill** sırasında büyük mesajlar taşınır. NCCL bunlar için switch varken de halka all-reduce kullanır. Her Spark zaten yalnızca mantıksal komşularıyla haberleşir; switch de her aktarımı o komşuya iletmekle kalır. Switch'in yerine doğrudan kablo koyduğunuzda bayt sayısı, adım sayısı ve bağlantı hızı aynı kalır.
- **Decode** sırasında adım başına yalnızca birkaç kilobayt taşınır. Bu, iki topolojinin de taşıyabileceğinin çok altındadır. Halkada her aktarım, arada switch olmadan tek bir kabloyla sıradaki Spark'a ulaşır.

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

8K token'dan itibaren TTFT yaklaşık %1 içinde aynıdır; 1K'da fark 0.04 s'dir. Decode hızı en fazla %7 farklıdır ve iki topolojiden hiçbiri sürekli olarak daha hızlı değildir. Spekülatif kod çözmede bir isteğin hızı, tahmin edilen token'ların kaçının model tarafından kabul edildiğine bağlıdır; bu da metinden metne değişir. Buna bağlı olmayan decode adımı süresi de aynı tabloyu gösterir: tek istekli testlerde ortalama, halkada 97 ms, switch üzerinden 103 ms; P4'te ise 162 ms ve 155 ms.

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

## 4. Switch Olmadan Neler Yapılabilir, Neler Yapılamaz? {#without-a-switch}

[TP4 çalışmasının]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#still-need-a-switch' | relative_url }}) 10. bölümü, switch gerektiren iş yüklerini listeler. Bu liste sekiz Spark için de geçerlidir. Üç noktaya ekleme yapmak gerekir.

### 4.1. Uzman paralelliğinin iki türü {#expert-parallelism}

TP4 çalışması, Spark'lar arasında uzman paralelliğinin halkada çalışmadığını söyler. Oysa Ergo burada uzman paralelliğiyle çalışıyor. İkisi de doğrudur, çünkü bu ad iki farklı çalışma biçimini kapsar. İkisinde de her Spark, bir Mixture-of-Experts modelinin bazı uzmanlarını bütün olarak tutar. Aralarındaki fark, bir Spark'ta hangi token'ların bulunduğudur:

- **Her Spark farklı token'lar üzerinde çalışır** (veri paralelliğiyle birlikte uzman paralelliği). Bir token'ın, uzmanlarının bulunduğu Spark'lara gitmesi, sonuçların da geri dönmesi gerekir. Bu, bütün Spark çiftleri arasında bir all-to-all işlemidir. TP4 çalışmasında kastedilen tür budur ve **switch gerektirir**.
- **Bütün Spark'lar aynı token'lar üzerinde çalışır** (tek bir tensör paralel grubun içinde uzman paralelliği, veri paralelliği 1). Her Spark'ta zaten bütün token'lar vardır; her biri yalnızca kendi uzmanlarını hesaplar ve kısmi sonuçlar bir all-reduce ile toplanır. **Bu tür**, diğer tensör paralel hesaplar gibi **halkada çalışır**.

vLLM'de `--enable-expert-parallel` seçeneğini `--tensor-parallel-size 8` ile ve veri paralelliği olmadan kullandığınızda ikinci tür çalışır.

### 4.2. Batch-sharded sampling switch gerektirir {#batch-sharded-sampling}

vLLM'in `--enable-batch-sharded-sampling` seçeneği, bir sonraki token'ın seçimini all-to-all işlemiyle Spark'lara dağıtır. Halkada başlatma, `ibv_modify_qp failed with 110 Connection timed out` hatası ve ardından gelen `batch_shard.py` satırıyla başarısız olur. Seçeneği kaldırın; model onsuz çalışır.

### 4.3. Sekiz Spark tek bir gruptur {#one-group}

Sekiz Spark'lık bir halka, yeniden kablolamadan dörder Spark'lık iki halkaya bölünemez. Bu nedenle **sekiz Spark'ın tamamında tek bir model** veya komşu Spark çiftlerinde küçük modeller sunar. Switch'li kurulumda ise gruplar yalnızca bir yazılım ayarıdır. Sekiz Spark için switch seçmenin başlıca pratik nedeni budur.

---

## 5. Kurulum {#setup}

[DGX Spark 8-Node Switch'siz Halka Kurulum Rehberi]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }}), kablolardan çalışan bir modele kadar bütün adımları anlatır. Switch ile çalışan bir kurulumu halkaya taşımak için TP4 çalışmasının III. Kısmını izleyin. Yalnızca şu noktalar farklıdır:

- **Kablolar ve adresler:** tek bir halka oluşturan sekiz kablo ve kurulum komutunda kablo sırasıyla verilen sekiz adres. Kablolar takıldıktan sonra sekiz Spark'ın tamamını yeniden başlatın.
- **NCCL ayarları:** TP4 çalışmasının 8.1. bölümündeki blok, değişmeden. Cihaz adları Spark'tan Spark'a değişebilir. NCCL, bir Spark'ta bulunmayan adları yok saydığından tek bir reçetenin `NCCL_IB_HCA` ayarında iki ad grubu da yer alabilir: `rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1,mlx5_0,mlx5_1,mlx5_2,mlx5_3`.
- **Motor seçenekleri:** `--enable-batch-sharded-sampling` kullanılmaz. Lightfoundry/dgx8-ergo reçetesinin kendi RoCE kolektif işlemlerini de kapatmak gerekir (`ERGO_ROCE_AR=0`, `ERGO_ROCE_AG=0`), çünkü bunlar bütün Spark'lar arasında doğrudan bir yol ister.

İmajı yeniden derlemek veya NCCL'e yama uygulamak gerekmez.

**Destek:** NVIDIA, doğrudan kablolamayı en fazla dört Spark için destekler; beş ve daha fazlası için [cluster rehberi](https://docs.nvidia.com/sync/latest/cluster-assistant.html) switch kullanılmasını söyler. Sekiz Spark'lık halka elle yapılandırılır.

---

## 6. Sekiz Spark'lık Halkalar Üzerine Diğer Çalışmalar {#other-work}

- **[NVIDIA](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)**, Ekim 2026'da sekiz Spark'lık bir halkayı Qwen3.8-27B ve tek istekle ölçtü: tek Spark'ın decode hızının 3.38 katı. Switch üzerinden 3.05 kat, switch gerektiren ve küçük mesajlar için geliştirilmiş deneysel bir kütüphane olan RoCEnante ile 4.43 kat ölçtü. NVIDIA sekiz Spark için cluster'ı bölebilmek, all-to-all iş yüklerini çalıştırmak ve RoCEnante'yi kullanabilmek amacıyla switch öneriyor.
- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)**, NCCL yerine kendi iletişim kütüphanesini kullanarak sekiz Spark'lık bir halkada DeepSeek-V4.1-Flash ve GLM-5.3 modellerini TP8 ile sunuyor.

Bu çalışma bunlara, aynı sekiz Spark üzerinde, standart NCCL ve sekiz Spark'ın tamamına ihtiyaç duyan bir modelle yapılmış bir halka–switch karşılaştırması ekliyor.

---

## 7. Sonuç {#conclusion}

Tensör paralelliğinde her Spark'ın yalnızca komşularına erişmesi yeterlidir ve bu, Spark sayısıyla değişmez. Halka şeklinde bağlanan sekiz DGX Spark, 1.1 trilyon parametreli bir modeli 200 Gb/s switch üzerinden olduğu gibi çalıştırır; ilk token süresinde ve decode hızında anlamlı bir fark yoktur.

**Tek bir büyük modeli sekiz DGX Spark üzerinde tensör paralelliğiyle sunmak için switch gerekmez.** Cluster birden fazla modele bölünecekse, hızlı depolamaya bağlanacaksa veya all-to-all iş yükleri için kullanılacaksa switch'i de planlayın.

---

## Ek: Tekrarlanabilirlik {#reproducibility}

| Bileşen | Değer |
|---|---|
| İmaj | `vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc` |
| vLLM, PyTorch, NCCL | 0.1.dev26190+g7fd7b0f93, 2.14.0, 2.31.2 (yüklenen sürüm) |
| Model | `Amazon-FMR/Ergo`, revizyon `6c3135eb`; taslak model `Amazon-FMR/Ergo-dspark`, revizyon `dd6ea892` |
| Reçete | Lightfoundry/dgx8-ergo, commit `4a58daf`, r22 yapılandırması; 256K bağlam, 12 istek, geçiş başına 8,192 token |
| NCCL | Halka: Bölüm 5; switch: 1 numaralı portun iki cihazı, algoritmayı NCCL seçer; ikisinde de dört kanal |
| Halka adresleri | eugr/spark-vllm-docker `setup-cluster.sh --topology ring`, commit `e8969e2`, MTU 9000 |
| Uzun prompt'lar | [netinfermon](https://github.com/openzeka/netinfermon) bağlantı hızı planı, seed 20261013 |
| Kısa prompt'lar | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Sistemler | 8× DGX Spark, çekirdek 6.17.0-1029-nvidia, sürücü 580.173.02 |

## Kaynaklar {#resources}

- [Dört DGX Spark ile Switch Olmadan TP4 Çıkarım]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [DGX Spark'lar Üzerinde Tensör Paralel Çıkarım İçin Ağ Bağlantı Hızı (200G ve 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [DGX Spark 8-Node Switch'siz Halka Kurulum Rehberi]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [DGX Spark 8-Node AI Cluster Kurulum Rehberi]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (switch ile)
