---
title: Qwen3.8-Flash-Next NVFP4'ün NVIDIA Jetson AGX Thor Üzerinde Ölçeklendirilmesi
parent: White Papers
nav_order: 25
lang: tr
page_id: qwen3.8-flash-next-agx-thor-scaling
date: 2026-12-21
card_tag: "LLM Ölçekleme"
description: >-
  Qwen3.8-Flash-Next NVFP4'ün NVIDIA Jetson AGX Thor üzerinde ölçeklendirilmesi:
  tek cihaz NEXTN (MTP-3) ve DFlash2'nin 2×Thor TP=2, GPU belleğindeki PLE ve
  16 eşzamanlı kullanıcıya kadar kapasite planlamasıyla karşılaştırması.
permalink: /papers/qwen3.8-flash-next-agx-thor-scaling/
last_modified_date: 2026-12-21
toc: true
---

# Qwen3.8-Flash-Next NVFP4'ün NVIDIA Jetson AGX Thor Üzerinde Ölçeklendirilmesi

### Tek Cihaz NEXTN, Tek Cihaz DFlash2 ve 2×Thor TP=2 Karşılaştırmalı Performans Çalışması

> **Yayın tarihi:** Aralık 2026
> **Kapsam:** Qwen3.8-Flash-Next NVFP4'ün NVIDIA Jetson AGX Thor üzerindeki karşılaştırmalı performans çalışması: tek cihaz NEXTN (MTP-3), tek cihaz DFlash2 ve 2×Thor TP=2.
> **Not:** Ana metrikler sabit 128 giriş / 128 çıkış benchmark'ından gelir; Ek C'deki ad-hoc uzun çıktı gözlemleri ana tablolarla doğrudan kıyaslanmamalıdır.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Test platformu: 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110, 128 GB birleşik bellek), 4×25GbE doğrudan bağlantı · Model: Qwen3.8-Flash-Next-NVFP4 · Motor: SGLang 0.5.23 (`lmsysorg/sglang:latest`) · Rapor tarihi: Aralık 2026*

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Yönetici özeti {#executive-summary}

Büyük dil modellerini veri merkezi kabinleri yerine masaüstü veya uç (edge) ortamlarda çalıştırmak; veri gizliliği, düşük altyapı maliyeti ve yerel hız açısından giderek daha kritik hale gelmektedir. Bu whitepaper, toplam ~180B (6B aktif) parametreli **Qwen3.8-Flash-Next NVFP4** modelinin kompakt ancak yüksek kapasiteli **NVIDIA Jetson AGX Thor** platformunda nasıl ölçeklendiğini üç sistematik kurulum üzerinden inceler.

Tüm kurulumlar aynı 128 giriş / 128 çıkış benchmark'ı ile ölçülmüştür; A ve B $c = 1, 2, 4, 8$ seviyelerini, C ise ek olarak $c = 16$'yı kapsar:

| Kod | Kurulum | Temel fark |
|---|---|---|
| **A** | Tek cihaz (Node 0), TP=1, **NEXTN (MTP-3)**, PLE file-offload | Başlangıç tabanı (checkpoint-içi spekülatif decode) |
| **B** | Tek cihaz (Node 0), TP=1, **DFlash2** draft, PLE file-offload | A'dan tek farkı harici block-diffusion drafter |
| **C** | **2×Thor TP=2**, DFlash2, **PLE GPU'da**, MGBE coalescing | Multi-node ölçekleme + NVMe offload'un kaldırılması |

### Öne çıkan bulgular {#key-findings}

1. **Tek cihazda spekülatif hızlanma (A → B):** DFlash2'ye geçiş, tek Thor üzerinde kişi başına hızı tüm eşzamanlılık seviyelerinde **%19–23** artırdı ve token arası gecikmeyi (ITL) **%16–24** düşürdü. Ancak $c=8$ seviyesinde ortalama ilk token gecikmesi (TTFT) 680 ms'den **1302 ms**'ye (p90: **2227 ms**) sıçradı.
2. **Multi-node + PLE GPU kazancı (B → C):** İki Thor'u 25GbE üzerinden TP=2 ile birleştirip 47.7 GiB'lık PLE tablosunu NVMe'den GPU belleğine almak, $c=8$'de toplam çıktıyı **120.5 → 162.3 tok/s (+%34.7)** seviyesine taşıdı ve B'deki TTFT sıçramasını tamamen giderdi (**1302 → 569 ms**).
3. **İki katı eşzamanlılıkta korunan kullanıcı deneyimi:** Çalışma C, $c=16$ seviyesinde **219.2 tok/s** toplam çıktıya ulaşırken kişi başına **14.13 tok/s** hız (66.5 ms ITL) sundu. Bu, tek cihazın $c=8$'de sunduğu kullanıcı deneyiminin (13.33 tok/s) iki katı eşzamanlılıkta korunduğunu gösterir.
4. **İş yükü bağımlılığı:** DFlash2 kısa/standart isteklerde ve İngilizce kod üretiminde belirgin üstünlük sağlarken, uzun Türkçe metin üretiminde checkpoint-içi NEXTN daha yüksek kabul oranı ve hız göstermiştir (bkz. Ek C).

### Hızlı karar rehberi {#quick-decision-guide}

| Hedef senaryo | Önerilen kurulum | Ölçülen performans |
|---|---|---|
| Tek kullanıcı, en düşük gecikme | **C** (TP=2 + DFlash2) | $c=1$: 48.7 tok/s · 18.5 ms ITL |
| Etkileşimli ekip (kişi başına $\ge 20$ tok/s) | **C** ($c \approx 8$) | 21.1 tok/s · 44.0 ms ITL · 162.3 tok/s toplam |
| Maksimum kapasite (kişi başına $\ge 14$ tok/s) | **C** ($c \approx 16$) | 14.1 tok/s · 66.5 ms ITL · 219.2 tok/s toplam |
| Uzun Türkçe metin üretimi | İş yüküne göre **NEXTN** veya **DFlash2** | Bkz. Bölüm 8 ve Ek C |

---

## 1. Giriş: Neden Jetson AGX Thor ve multi-node? {#introduction}

Yeni nesil seyrek (sparse) büyük dil modelleri, toplam parametre sayıları yüz milyarları aşsa da token başına yalnızca birkaç milyar aktif parametre kullanarak yüksek kalite ve verimlilik dengesi sunmaktadır. **Qwen3.8-Flash-Next**, 125B gövde + 51B PLE (engram) tablosu + 4B MTP başlığından oluşan, **6B aktif parametreli**, 48 katmanlı (36 GDN + 12 QSA) ve 262,144 token bağlam destekli bir mimariye sahiptir. NVFP4 kuantizasyonlu checkpoint boyutu **135.2 GB**'tır.

Bu ölçekteki bir modeli geleneksel olarak çalıştırmak için çoklu veri merkezi GPU'ları gerekirken, **NVIDIA Jetson AGX Thor** kompakt bir form faktöründe 128 GB birleşik LPDDR5X bellek ve SM110 mimarisi sunarak bu sınırı masaüstü ve edge ortamlarına taşımaktadır. Ancak tek bir Thor düğümünde 135.2 GB'lık model belleğe tamamen sığmadığından PLE tablosunun NVMe diske offload edilmesi gerekir. İki Thor düğümünün doğrudan 25GbE bağlantıyla **Tensor Parallelism (TP=2)** altında birleştirilmesi, hem bu bellek duvarını aşmayı hem de kompakt bir 2 düğümlü küme (cluster) ile çok kullanıcılı üretim performansına ulaşmayı mümkün kılar.

Bu çalışma şu üç mühendislik sorusuna ölçüm temelli yanıt arar:

1. Tek Jetson AGX Thor üzerinde checkpoint-içi **NEXTN (MTP-3)** ile harici **DFlash2** draft modeli arasındaki performans farkı nedir? *(Çalışma A vs. B)*
2. PLE tablosunu NVMe'den okumak yerine iki Thor'a **TP=2** ile dağıtıp GPU belleğine almak ve 25GbE ağ gecikmesini optimize etmek ne kazandırır? *(Çalışma B vs. C)*
3. İki düğümlü kurulum artan eşzamanlılık ($c = 1 \dots 16$) altında nasıl ölçeklenir? *(Çalışma C)*

**Kapsam Dışı:** Ayrıntılı ağ donanımı/OS ayarları (ayrı ağ kurulum rehberinde ele alınmıştır), kapsamlı model kalite benchmark'ları (MMLU vb.), uzun bağlam (long-context) testleri ve güç tüketimi / watt başına token (tok/s/W) ölçümleri bu çalışmanın kapsamı dışındadır.

---

## 2. Mimari genel bakış ve test ortamı {#architecture}

### 2.1 Sistem topolojisi: Tek cihaz vs. 2×Thor TP=2 {#topology}

```text
[Study A & B: Single Device (TP=1)]             [Study C: 2×Thor Multi-Node (TP=2)]
┌────────────────────────────────┐            ┌──────────────────┐   4×25GbE (mgbe0_0)   ┌──────────────────┐
│  Node 0 (Jetson AGX Thor)      │            │  Node 0 (Rank 0) │ ◄═══════════════════► │  Node 1 (Rank 1) │
│  128 GB Unified Memory         │            │  API + TP Shard  │  RTT ~0.05 ms         │  TP Shard        │
│  ├─ Body Weights (~83 GB)      │            │  ├─ Body (1/2)   │  NCCL 5KB ~0.119 ms   │  ├─ Body (1/2)   │
│  ├─ Draft / MTP + KV Pool      │            │  ├─ PLE (~24 GB) │                       │  ├─ PLE (~24 GB) │
│  └─ PLE: NVMe File-Offload ◄───┼── NVMe I/O │  └─ KV (~1M tok) │                       │  └─ KV (~1M tok) │
│          (~47.7 GiB mmap)      │            └──────────────────┘                       └──────────────────┘
└────────────────────────────────┘            * PLE entirely in GPU memory, no NVMe I/O bottleneck.
```

### 2.2 Donanım ve yazılım özellikleri {#hardware}

| Bileşen | Özellik |
|---|---|
| Cihaz | 2 × NVIDIA Jetson AGX Thor Developer Kit (Jetson T5000) |
| GPU Mimarisi | NVIDIA Thor, **SM110** (Compute Capability 11.0) |
| Bellek | 128 GB Birleşik LPDDR5X, 256-bit, **273 GB/s** (~122 GiB OS kullanılabilir) |
| İşletim Sistemi | L4T R39.2.2, Ubuntu 24.04.5 |
| Ara Bağlantı | 4 × 25GbE MGBE portu, iki düğüm arası doğrudan kablo |
| Düğüm Rolleri | **Node 0 (Rank 0 + API)** ve **Node 1 (Rank 1)**; TP veri yolu `mgbe0_0` (`192.168.10.10` / `192.168.10.11`) |
| Konteyner / Motor | `lmsysorg/sglang:latest` (SGLang 0.5.23), `--runtime nvidia --gpus all --ipc host --network host --shm-size 16g` |

### 2.3 Ortak inference ayarları {#inference-settings}

Üç çalışmada da ortak kullanılan çekirdek SGLang parametreleri:

```bash
--quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass
--page-size 64 --chunked-prefill-size 4096 --context-length 262144
--mem-fraction-static 0.85
--reasoning-parser qwen3
-e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
```

* **NVFP4 Backend:** SM110 üzerinde FlashInfer CUTLASS MoE backend'i SGLang tarafından otomatik seçilir.
* **Bellek Güvenlik Sınırı:** `--mem-fraction-static 0.90` denemelerinde Thor'da GPU takılması (hang) gözlemlendiğinden tüm testlerde **0.85** kullanılmıştır.
* **Prefill CUDA Graph:** TP=2 kurulumunda prefill graph capture aşaması `num_tokens=4096` noktasında takılabildiğinden `--cuda-graph-backend-prefill disabled` kullanılır; decode CUDA graph'ları aktiftir.

### 2.4 PLE (engram) tablosu ve bellek bütçesi {#memory-budget}

Modelin PLE tablosu ~47.7 GiB boyutunda seyrek (sparse) bir FP8 yapısıdır (`ple_table_320001536x160_float8_e4m3fn_*.bin`).

* **Tek cihazda (Çalışma A ve B):** Gövde ağırlıkları (~83 GB) + PLE (~48 GB) toplamı 122 GiB kullanılabilir belleği aşar. Bu nedenle PLE, NVMe üzerinde dosya tabanlı offload (`--ple-offload-embedding --ple-offload-backend file`, `SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8`) ile çalıştırılır. Her başlatmada eski sparse dosyanın silinmesi gerekir (dolu dosyaya yazım ~17 MB/s, boş dosyaya yazım ise GB/s mertebesindedir). Bu kurulumda KV havuzu Çalışma A'da **201,536 token**, Çalışma B'de (bf16 mamba state ile) **357,824 token** olarak ayrılmıştır.
* **TP=2'de (Çalışma C):** PLE satırları iki düğüm arasında bölünerek (~24 GB/rank) tamamen GPU belleğinde tutulur. PLE dahil toplam yükleme ~75.2 GB/rank + ~0.7 GB draft düzeyindedir. NVMe I/O tamamen ortadan kalkar, açılış süresi yaklaşık yarıya iner ve KV havuzu **~1.0–1.08M token** seviyesinde kalır. *(Not: TP=2'de PLE file-offload kullanıldığında KV havuzu ~4.4M token'a kadar çıkabilse de, gecikme avantajı nedeniyle bu çalışmada PLE GPU'da tutulmuştur.)*

### 2.5 Spekülatif decoding bileşenleri {#speculative-decoding}

| Yöntem | Teknik özellik |
|---|---|
| **NEXTN (MTP-3)** | Checkpoint içindeki `mtp.*` (bf16, 31 tensor) başlığını kullanır; harici model gerektirmez. Ayarlar: `--speculative-num-steps 3 --speculative-eagle-topk 1 --speculative-num-draft-tokens 4`. |
| **DFlash2** | `incoai/Qwen3.8-Flash-Next-DFlash2` (1.21 GB / 603M parametre, Apache-2.0) block-diffusion drafter'dır. Hedef modelin `[5, 15, 25, 35, 45]` numaralı katmanlarından hyper-connection (hc) ortalaması alınmış hidden state'leri (12,800 feature) yakalar. |

DFlash2'nin SGLang 0.5.23 ile çalışması için `qwen4_exp.py` dosyasına 53 satırlık bir yama uygulanıp konteynere read-only bind-mount edilir (tam yama içeriği **Ek B**'de verilmiştir). Başlatma log'undaki `block_size mismatch: 4 vs 8` uyarısı zararsızdır (`set_block_size(4)` otomatik uygulanır).

### 2.6 Multi-node ağ ön koşulu {#network-prerequisite}

TP=2 performansı, 25GbE bağlantısındaki küçük mesaj (all-reduce) gecikmesine doğrudan bağlıdır. İki düğümde uygulanan ağ optimizasyonlarının (jumbo MTU 8966, threaded NAPI, IRQ affinity, DMA-FQ, `jetson_clocks` ve **MGBE interrupt coalescing:** `rx-usecs 16`, `tx-usecs 32`, `rx-frames 0`, `tx-frames 0`) ölçülen etkisi aşağıdadır:

| Ağ metriği | Optimizasyon öncesi | Optimizasyon sonrası |
|---|---:|---:|
| Ping RTT (doğrudan 25GbE) | ~0.84 ms | **~0.05 ms** |
| NCCL 5 KB All-Reduce | 0.843 ms | **0.119 ms** |
| 4 Port Paralel TCP (`iperf3`) | — | ~68–69 Gbps |

TP=2 sırasında NCCL, RDMA olmadan TCP soketi üzerinden çalışır (`NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1`, `GLOO_SOCKET_IFNAME=mgbe0_0`).

---

## 3. Benchmark metodolojisi {#methodology}

### 3.1 Ölçüm düzeneği {#measurement-setup}

| Parametre | Değer |
|---|---|
| Giriş / çıkış uzunluğu | ~128 giriş token (124–133 ort.) / **128 çıkış token** (`force_output_length: true`) |
| Rastgelelik / tekrar | Seed = 0 · 1 ısınma turu + **10 ölçüm turu** |
| Eşzamanlılık ($c$) | A ve B: $c \in \{1, 2, 4, 8\}$ · C: $c \in \{1, 2, 4, 8, 16\}$ |
| Hata oranı | Tüm seviyelerde **%0** (A: 150/150, B: 150/150, C: 310/310 geçerli istek) |

### 3.2 Metrik tanımları {#metric-definitions}

* **TTFT (ms):** İlk token'a kadar geçen süre (ortalama ve p90).
* **ITL (ms):** Ardışık tokenlar arası gecikme (ortalama).
* **Gecikme (s):** İstek başına toplam yanıt süresi (ortalama).
* **TPS (token/s):** İstek başına saniyede üretilen token (kişi başına hız).
* **Decode TPS (token/s):** İlk token sonrası saf üretim hızı.
* **Toplam TPS:** Ham istek loglarından (`requests.csv`) doğrudan duvar süresi (wall-clock span) baz alınarak hesaplanmıştır: $\text{Toplam TPS} = \frac{\sum \text{output\_tokens}}{t_{\text{son}} - t_{\text{ilk}}}$. Yaklaşık $\text{TPS} \times c$ formülü kullanılmamıştır.
* **Toplam RPS:** Aynı duvar süresi bazında saniyede tamamlanan istek sayısı: $\text{Toplam RPS} = \frac{\text{istek sayısı}}{t_{\text{son}} - t_{\text{ilk}}}$.

### 3.3 Deney tasarımı ve nedensellik {#experimental-design}

* **A → B (izole karşılaştırma):** Aynı cihaz, aynı PLE file-offload, aynı `max-running-requests=8`; tek değişken spekülatif yöntemdir (NEXTN → DFlash2).
* **B → C (paket kazancı):** TP=2, PLE'nin GPU'ya alınması, MGBE coalescing ve `max-running-requests` 8 → 24 değişikliklerini aynı anda içerir. Bu nedenle B → C farkı tek bir bileşenin değil, **ölçekleme paketinin toplam kazancı** olarak yorumlanmalıdır.
* **Temel doğrulama kontrolleri:** Üç kurulumda da Türkçe sohbet, matematik (`18×22=396`), `reasoning_content` ayrıştırması ve hem önerilen örnekleme (`temperature=0.7, top_p=0.8, presence_penalty=1.5`) hem greedy (`temperature=0`) ayarlarıyla çıktı kararlılığı doğrulanmıştır.

---

## 4. Çalışma A — Tek cihaz, NEXTN (MTP-3) {#study-a}

**Kurulum özeti:** Node 0 üzerinde `RadixArk/Qwen3.8-Flash-Next-NVFP4` modeli, NVMe üzerinde PLE file-offload, `--speculative-algorithm NEXTN` (MTP-3) ve `--max-running-requests 8 --max-mamba-cache-size 40` ile çalıştırıldı (tam komut Ek A.1'de).

**Açılış gözlemleri:** Ağırlık yükleme ~447 sn, toplam hazır olma süresi ~13–16 dk; KV havuzu **201,536 token**; servis sırasında bellek kullanımı 110–112 GiB / 122 GiB.

| $c$ | TPS (kişi başına) | Decode TPS | ITL ort. | TTFT ort. | TTFT p90 | Gecikme ort. | Toplam TPS | Toplam RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 35.58 | 38.48 | 26.18 ms | 288.6 ms | 308.8 ms | 3.62 s | 35.4 | 0.28 |
| 2 | 27.13 | 29.69 | 34.14 ms | 425.8 ms | 533.7 ms | 4.77 s | 53.1 | 0.42 |
| 4 | 18.95 | 20.36 | 49.77 ms | 511.3 ms | 590.1 ms | 6.84 s | 73.7 | 0.58 |
| 8 | 13.33 | 14.27 | 71.53 ms | 680.5 ms | 839.6 ms | 9.77 s | 102.1 | 0.80 |

---

## 5. Çalışma B — Tek cihaz, DFlash2 {#study-b}

**Kurulum özeti (A'dan farklar):** `qwen4_exp.py` yaması konteynere mount edildi, NEXTN flag'leri kaldırılarak `incoai/Qwen3.8-Flash-Next-DFlash2` draft modeli (`--linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16 --speculative-algorithm DFLASH --speculative-num-draft-tokens 4`) etkinleştirildi. PLE file-offload ve eşzamanlılık sınırları A ile aynı tutuldu (tam komut Ek A.2'de).

**Açılış gözlemleri:** Toplam açılış süresi ~14 dk; `DFlash2DraftModel` 1.17 GB yüklendi; bf16 mamba state sayesinde KV havuzu **357,824 token**'a yükseldi.

| $c$ | TPS (kişi başına) | Decode TPS | ITL ort. | TTFT ort. | TTFT p90 | Gecikme ort. | Toplam TPS | Toplam RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 42.45 | 46.01 | 21.89 ms | 252.3 ms | 275.8 ms | 3.04 s | 42.2 | 0.33 |
| 2 | 33.29 | 36.40 | 27.74 ms | 349.5 ms | 363.5 ms | 3.88 s | 65.0 | 0.51 |
| 4 | 22.86 | 24.89 | 40.65 ms | 487.0 ms | 584.3 ms | 5.66 s | 88.7 | 0.69 |
| 8 | 16.02 | 18.75 | 54.61 ms | **1302.3 ms** | **2226.8 ms** | 8.24 s | 120.5 | 0.94 |

**Gözlem:** $c=8$ seviyesinde ortalama TTFT 1302 ms'ye (p90: 2227 ms) sıçramaktadır. Bu davranış, tek cihazda DFlash2 draft modelinin prefill ile kaynak rekabetine ve PLE'nin NVMe file-offload I/O baskısına işaret ediyor olabilir; ancak kesin neden ayrı deneylerle izole edilmemiştir.

---

## 6. Çalışma C — 2×Thor TP=2 + DFlash2 + PLE GPU {#study-c}

**Kurulum özeti:** İki Thor düğümü 25GbE üzerinden `--tp-size 2 --nnodes 2` ile birleştirildi. PLE file-offload flag'leri kaldırılarak PLE tablosu iki GPU'ya dağıtıldı. Yüksek eşzamanlılık için `--max-running-requests 24 --max-mamba-cache-size 96 --mamba-radix-cache-strategy extra_buffer_lazy` ve `--cuda-graph-backend-prefill disabled` eklendi (tam komut Ek A.3'te).

**Açılış gözlemleri:** NVMe PLE yükünün kalkmasıyla servis ~390 sn'de (≈6.5 dk) `health=200` durumuna ulaştı. KV havuzu **~1.0–1.08M token** olarak ayrıldı.

| $c$ | TPS (kişi başına) | Decode TPS | ITL ort. | TTFT ort. | TTFT p90 | Gecikme ort. | Toplam TPS | Toplam RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 48.69 | 54.05 | 18.54 ms | 274.9 ms | 300.3 ms | 2.63 s | 48.6 | 0.38 |
| 2 | 37.05 | 40.84 | 24.75 ms | 340.1 ms | 358.3 ms | 3.49 s | 71.5 | 0.56 |
| 4 | 28.35 | 31.43 | 32.23 ms | 477.7 ms | 552.3 ms | 4.57 s | 110.8 | 0.87 |
| 8 | 21.07 | 23.18 | 44.01 ms | 568.6 ms | 820.1 ms | 6.16 s | 162.3 | 1.27 |
| 16 | 14.13 | 15.38 | 66.54 ms | 740.4 ms | 958.1 ms | 9.20 s | 219.2 | 1.71 |

---

## 7. Karşılaştırmalı sonuçlar ve ölçekleme analizi {#comparison}

### 7.1 Görsel karşılaştırma {#visual-comparison}

**TPS — Eşzamanlılık:** Sol panel kişi başına çıktı hızını, sağ panel duvar süresi bazlı toplam throughput'u gösterir.

![TPS karşılaştırması]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/comparison-charts/tps-vs-concurrency.png' | relative_url }})

**TTFT — Eşzamanlılık:** Çizgiler ortalama TTFT'yi, gölgeli alanlar ortalama $\rightarrow$ p90 aralığını gösterir.

![TTFT karşılaştırması]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/comparison-charts/ttft-vs-concurrency.png' | relative_url }})

### 7.2 Özet karşılaştırma tablosu {#summary-table}

| $c$ | A: TP1 + NEXTN | B: TP1 + DFlash2 | C: TP2 + DFlash2 |
|---:|---|---|---|
| 1 | 35.58 · 26.18 · 289 · **35.4** | 42.45 · 21.89 · 252 · **42.2** | **48.69 · 18.54 · 275 · 48.6** |
| 2 | 27.13 · 34.14 · 426 · 53.1 | 33.29 · 27.74 · 350 · 65.0 | **37.05 · 24.75 · 340 · 71.5** |
| 4 | 18.95 · 49.77 · 511 · 73.7 | 22.86 · 40.65 · 487 · 88.7 | **28.35 · 32.23 · 478 · 110.8** |
| 8 | 13.33 · 71.53 · 681 · 102.1 | 16.02 · 54.61 · **1302** · 120.5 | **21.07 · 44.01 · 569 · 162.3** |
| 16 | — | — | 14.13 · 66.54 · 740 · **219.2** |

*(Hücre biçimi: kişi başına TPS (tok/s) · ITL ort. (ms) · TTFT ort. (ms) · toplam çıktı TPS (tok/s).)*

### 7.3 Göreli değişimler {#relative-changes}

| Geçiş | $c=1$ (TPS / ITL / TTFT / Top.) | $c=4$ (TPS / ITL / TTFT / Top.) | $c=8$ (TPS / ITL / TTFT / Top.) |
|---|---|---|---|
| **A → B** *(DFlash2)* | +%19.3 / −%16.4 / −%12.6 / +%19.2 | +%20.7 / −%18.3 / −%4.8 / +%20.4 | +%20.2 / −%23.7 / **+%91.4** / +%18.1 |
| **B → C** *(TP=2 paketi)* | +%14.7 / −%15.3 / +%8.9 / +%15.2 | +%24.0 / −%20.7 / −%1.9 / +%24.9 | +%31.5 / −%19.4 / **−%56.3** / +%34.7 |
| **A → C** *(uçtan uca)* | **+%36.8** / −%29.2 / −%4.7 / +%37.4 | **+%49.6** / −%35.2 / −%6.6 / +%50.3 | **+%58.1** / −%38.5 / −%16.4 / **+%59.0** |

### 7.4 Kapasite planlama özeti (Çalışma C) {#capacity-planning}

| Eşzamanlılık ($c$) | Kişi başına TPS | ITL ort. | TTFT ort. / p90 | Toplam TPS | Uygun kullanım senaryosu |
|---:|---:|---:|---:|---:|---|
| 1 | 48.7 | 18.5 ms | 275 / 300 ms | 48.6 | Tek kullanıcı, anlık yanıt |
| 4 | 28.4 | 32.2 ms | 478 / 552 ms | 110.8 | Küçük ekip, yüksek akıcılık |
| 8 | 21.1 | 44.0 ms | 569 / 820 ms | 162.3 | Kişi başı $\ge 20$ tok/s SLA hedefi |
| 16 | 14.1 | 66.5 ms | 740 / 958 ms | 219.2 | Yüksek yoğunluk, maksimum toplam çıktı |

---

## 8. Tartışma ve sınırlılıklar {#discussion}

### 8.1 Sonuçların teknik yorumu {#interpretation}

* **Spekülatif yöntem ve dil/görev bağımlılığı:** Standart 128/128 testinde DFlash2, 5 katmanından yakaladığı hidden state'lerle kişi başına hızı ~%20 artırdı. Ancak uzun çıktılı ad-hoc testler (Ek C), bu kazancın iş yüküne bağlı olduğunu göstermektedir: İngilizce kod üretiminde DFlash2 çok güçlü (~45.9 tok/s, %85 kabul) iken, uzun Türkçe metin üretiminde checkpoint-içi NEXTN daha yüksek hız (25.5 vs. 17.0 tok/s) vermiştir. Bu nedenle DFlash2'yi her iş yükü için koşulsuz üstün saymamak gerekir.
* **TP=2 ve PLE GPU sinerjisi:** Tek cihazda 47.7 GiB'lık PLE tablosu NVMe'den okunurken, TP=2'de PLE'nin GPU'ya alınması ve 25GbE MGBE coalescing ile NCCL all-reduce gecikmesinin 0.84 ms'den 0.12 ms'ye inmesi, özellikle yüksek eşzamanlılıkta ($c=8$) hem toplam çıktıyı +%34.7 artırmış hem de TTFT kararlılığını (1302 → 569 ms) geri kazandırmıştır.
* **Kuyruk davranışı:** Çalışma C'de $c=8 \rightarrow 16$ geçişinde toplam çıktı +%35 artarken kişi başına hız %33 düşmektedir; `max-running-requests=24` bu aralıkta darboğaz oluşturmamıştır.

### 8.2 Sınırlılıklar {#limitations}

1. **Sentetik ve kısa iş yükü:** Ana karşılaştırma sabit 128/128 token (`force_output_length=true`) istekleriyle yapılmıştır. Uzun thinking, çok turlu ajan (agentic) veya uzun bağlam iş yüklerinde kabul oranları ve TTFT farklılaşabilir.
2. **B → C çok değişkenli geçiş:** TP=2, PLE GPU, coalescing ve `max-running-requests=24` birlikte değiştiği için her bir bileşenin tekil katkısı bu veri setiyle ayrıştırılamaz.
3. **B'nin $c=8$ TTFT sıçraması:** Gözlemseldir; tekrarlanabilirlik testi yapılmamıştır.
4. **Tek seed ve 10 tur:** Üst kuyruk dağılımı p90 ile raporlanmış olsa da daha uzun süreli yük testleri varyansı netleştirecektir.
5. **Data parallelism (2× tek cihaz replica) karşılaştırması:** İki bağımsız tek-cihaz DFlash2 sunucusunun bir router arkasında çalıştırılması (DP=2) bu çalışmada ölçülmemiştir. Kaba bir projeksiyonla $c=16$'da toplamda ~240 tok/s civarına yaklaşabilir; ancak tek kullanıcı gecikmesi C'nin (48.7 tok/s) altında kalacaktır.
6. **Güç tüketimi:** Watt başına token (tok/s/W) ve güç profili ölçümleri bu aşamada yapılmamıştır.

---

## 9. Sonuç, mimari öneriler ve yol haritası {#conclusion}

Bu çalışma, iki kompakt **NVIDIA Jetson AGX Thor** düğümünün 25GbE doğrudan bağlantıyla birleştirilerek ~180B parametreli bir NVFP4 modelini üretim ortamında kullanılabilecek düzeyde çalıştırabildiğini göstermektedir.

* **Üretim önerisi (genel ve çok kullanıcılı):** **Çalışma C (2×Thor TP=2 + DFlash2 + PLE GPU)**, hem en yüksek tek kullanıcı hızını ve en düşük ITL'yi (48.7 tok/s, 18.5 ms) hem de 16 eşzamanlı kullanıcıda 219 tok/s toplam kapasiteyi kararlı TTFT ile sunan en güçlü kurulumdur.
* **Türkçe uzun metin ağırlıklı iş yükleri:** DFlash2'nin Türkçe uzun metindeki kabul oranı düşüşü nedeniyle, bu profildeki üretim ortamlarında **TP=2 + NEXTN (MTP-3)** kombinasyonunun değerlendirilmesi önerilir.
* **Sonraki araştırma adımları:**
  1. TP=2 üzerinde DFlash kapalı (target-only) ve NEXTN koşularıyla bileşen katkılarını ayrıştırmak,
  2. Çalışma C'de $c=24$ ve $c=32$ ile kapasite tavanını ölçmek,
  3. İki bağımsız tek-cihaz replica (DP=2 + router) mimarisini aynı benchmark ile TP=2'ye karşı kıyaslamak,
  4. Uzun bağlam (32K–128K) ve watt başına token (tok/s/W) verimlilik testlerini eklemek.

---

## Ek A — Başlatma komutları ve kurulum farkları {#appendix-a}

Aşağıdaki komutlarda yerel dizinler için şu ortam değişkenleri varsayılmıştır:
`MODEL_DIR` (model klasörü), `DFLASH_DIR` (DFlash2 klasörü), `HF_CACHE` (Hugging Face önbelleği), `PLE_DIR` (NVMe PLE klasörü), `PATCH_FILE` (yamalanmış `qwen4_exp.py` yolu).

### A.1 Çalışma A — Tek cihaz NEXTN (MTP-3) {#appendix-a1}

```bash
# On Node 0
sudo docker rm -f q38next 2>/dev/null || true
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
mkdir -p "$PLE_DIR" && rm -f "$PLE_DIR"/ple_table_*.bin

sudo docker run -d --name q38next \
  --runtime nvidia --gpus all --ipc host --network host --shm-size 16g \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8 \
  -v "$HF_CACHE":/root/.cache/huggingface \
  -v "$PLE_DIR":/ple \
  lmsysorg/sglang:latest \
  sglang serve \
    --model-path RadixArk/Qwen3.8-Flash-Next-NVFP4 \
    --tp 1 \
    --quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass \
    --page-size 64 --chunked-prefill-size 4096 --context-length 262144 \
    --speculative-algorithm NEXTN \
    --speculative-num-steps 3 --speculative-eagle-topk 1 --speculative-num-draft-tokens 4 \
    --max-running-requests 8 --max-mamba-cache-size 40 \
    --reasoning-parser qwen3 \
    --ple-offload-embedding --ple-offload-backend file --ple-offload-dir /ple \
    --mem-fraction-static 0.85 \
    --host 0.0.0.0 --port 8000
```

### A.2 Çalışma B — Tek cihaz DFlash2 {#appendix-a2}

Çalışma A'dan farklar:

```bash
# Additional bind-mount (patched qwen4_exp.py):
  -v "$PATCH_FILE":/sgl-workspace/sglang/python/sglang/srt/models/qwen4_exp.py:ro \

# Instead of the NEXTN flags:
    --linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16 \
    --speculative-algorithm DFLASH \
    --speculative-draft-model-path incoai/Qwen3.8-Flash-Next-DFlash2 \
    --speculative-draft-model-quantization unquant \
    --speculative-num-draft-tokens 4 \
```

### A.3 Çalışma C — 2×Thor TP=2 + DFlash2 + PLE GPU {#appendix-a3}

```bash
ENVS=" -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e NCCL_IB_DISABLE=1 -e NCCL_SOCKET_IFNAME=mgbe0_0 -e NCCL_P2P_DISABLE=1 \
  -e NCCL_DEBUG=WARN -e GLOO_SOCKET_IFNAME=mgbe0_0"

FLAGS=" --model-path /models/qwen38-next \
  --served-model-name RadixArk/Qwen3.8-Flash-Next-NVFP4-DFlash2-TP2 \
  --tp-size 2 --nnodes 2 --dist-init-addr 192.168.10.10:20000 \
  --quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass \
  --page-size 64 --chunked-prefill-size 4096 --context-length 262144 \
  --linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16 \
  --speculative-algorithm DFLASH \
  --speculative-draft-model-path /models/qwen38-dflash2 \
  --speculative-draft-model-quantization unquant \
  --speculative-num-draft-tokens 4 \
  --max-running-requests 24 --max-mamba-cache-size 96 \
  --mamba-radix-cache-strategy extra_buffer_lazy \
  --reasoning-parser qwen3 --mem-fraction-static 0.85 \
  --cuda-graph-backend-prefill disabled --host 0.0.0.0 --port 8000"

MOUNTS=" -v $MODEL_DIR:/models/qwen38-next:ro \
  -v $DFLASH_DIR:/models/qwen38-dflash2:ro \
  -v $PATCH_FILE:/sgl-workspace/sglang/python/sglang/srt/models/qwen4_exp.py:ro"

DOCKER="docker run -d --name q38next --runtime nvidia --gpus all --ipc host --network host \
  --shm-size 16g --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined"

# Node 0 (Rank 0 / API) — mount HF_CACHE if the model uses a symlink:
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
sudo $DOCKER $ENVS $MOUNTS -v "$HF_CACHE":"$HF_CACHE":ro \
  lmsysorg/sglang:latest sglang serve $FLAGS --node-rank 0

# Node 1 (Rank 1):
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
sudo $DOCKER $ENVS $MOUNTS \
  lmsysorg/sglang:latest sglang serve $FLAGS --node-rank 1
```

---

## Ek B — DFlash2 hidden-state yakalama yaması (`qwen38-dflash2-capture.patch`) {#appendix-b}

SGLang 0.5.23 içindeki `python/sglang/srt/models/qwen4_exp.py` dosyasına uygulanan yama aşağıdadır. *(Not: Yama içindeki `assert not shards_rows` ifadesi TP=2'de de geçerlidir; çünkü bu katman çıkışlarında satır bölme yapılmadığından `shards_rows` değeri `False` kalır.)*

```diff
diff --git a/python/sglang/srt/models/qwen4_exp.py b/python/sglang/srt/models/qwen4_exp.py
index ab9fc38..695a41c 100644
--- a/python/sglang/srt/models/qwen4_exp.py
+++ b/python/sglang/srt/models/qwen4_exp.py
@@ -2106,6 +2106,14 @@ class Qwen4ExpModel(Qwen3_5ForCausalLM):
                 )
 
             normalized_input = norms.output
+            if i in getattr(self, "_dflash_completed_layer_ids", ()):
+                # DFlash2 was trained on completed, zero-based layer outputs,
+                # averaged over the four hyper-connection streams.
+                assert not shards_rows, "DFlash2 capture is validated for TP1/CP1"
+                assert hidden_states.shape[-1] == self.hc_count * self.hidden_size
+                aux_hidden_states.append(
+                    hidden_states.unflatten(-1, (self.hc_count, self.hidden_size)).mean(dim=-2)
+                )
 
         if breakable_ple:
             _breakable_commit_ple_batch(batch=ple_batch)
@@ -2135,6 +2143,8 @@ class Qwen4ExpModel(Qwen3_5ForCausalLM):
                 if capture is not None and capture.need_capture()
                 else None
             )
+        if getattr(self, "_dflash_completed_layer_ids", ()):
+            return hidden_states, aux_hidden_states
         if not forward_batch.forward_mode.is_idle():
             return hidden_states, hc_hidden_states
 
@@ -2179,6 +2189,8 @@ class Qwen4ExpVLModel(Qwen4ExpModel):
         )
         if isinstance(model_output, PPProxyTensors):
             return model_output
+        if getattr(self, "_dflash_completed_layer_ids", ()):
+            return model_output
         if isinstance(model_output, tuple):
             hidden_states, self.last_hc_hidden_states = model_output
             return hidden_states
@@ -2216,6 +2228,15 @@ class Qwen4ExpForConditionalGeneration(Qwen3VLForConditionalGeneration):
             self.visual.deepstack_visual_indexes if self.visual is not None else []
         )
 
+    def set_dflash_layers_to_capture(self, layer_ids):
+        assert self.pp_group.is_last_rank
+        assert list(layer_ids) == [5, 15, 25, 35, 45], layer_ids
+        self.capture_aux_hidden_states = True
+        self.model._dflash_completed_layer_ids = tuple(layer_ids)
+        for layer in self.model.layers:
+            layer._is_layer_to_capture = False
+        print("Q38_DFLASH_CAPTURE completed_layers=[5,15,25,35,45] hc_mean=True features=12800", flush=True)
+
     def get_embed_and_head(self):
         embed = self.model.embed_tokens.weight if self.pp_group.is_first_rank else None
         head = self.lm_head.weight if self.pp_group.is_last_rank else None
```

---

## Ek C — İş yükü bağımlılığı: Ad-hoc uzun çıktı gözlemleri {#appendix-c}

Aşağıdaki ölçümler ana 128/128 benchmark'ından farklı prompt ve çıktı uzunluklarıyla (136–400 token) yapılmıştır; **ana tablolarla doğrudan kıyaslanmamalı**, yalnızca dil ve görev tipine göre spekülatif kabul oranı değişimini göstermek için referans alınmalıdır.

### Tek cihaz: NEXTN vs. DFlash2 {#appendix-c-single}

| İş yükü | NEXTN (MTP-3) | DFlash2 |
|---|---|---|
| Türkçe uzun yazı (400 token) | **2.9 accept / 25.5 tok/s** | 1.38 accept / 17.0 tok/s |
| İngilizce kod (250 token) | ölçülmedi (~28 beklenir) | **3.55 (%85) / 45.9 tok/s** |
| Akıl yürütme (thinking) açıkken matematik (136 token) | — | 2.62 accept / ~35 tok/s |

### 2×Thor TP=2 + PLE GPU + DFlash2 (uzun çıktı gözlemleri) {#appendix-c-tp2}

| Senaryo | Ölçülen hız |
|---|---:|
| $c=1$ Türkçe uzun yazı (400 token) | 25.11 tok/s |
| $c=1$ İngilizce kod | 57.61 tok/s |
| $c=1$ Türkçe matematik (thinking) | 45.51 tok/s |
| $c=4$ / $c=8$ / $c=16$ toplam (karışık uzun) | 67.13 / 106.49 / 145.57 tok/s |

---

## Ek D — Flag ve ortam değişkenleri sözlüğü {#appendix-d}

| Parametre / Değişken | Açıklama |
|---|---|
| `--tp-size 2 --nnodes 2 --node-rank 0\|1` | 2 düğümlü Tensor Parallelism; `dist-init-addr` üzerinden 25GbE bootstrap |
| `--quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass` | NVFP4 ağırlıklar ve SM110 uyumlu FlashInfer CUTLASS MoE backend'i |
| `--page-size 64 --chunked-prefill-size 4096 --context-length 262144` | QSA sayfa boyutu, prefill chunk boyutu ve 256K bağlam |
| `--speculative-algorithm NEXTN` / `DFLASH` | Checkpoint-içi MTP-3 veya harici DFlash2 spekülatif decode |
| `--linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16` | DFlash2 doğrulamada GDN lineer dikkat ve bf16 mamba state |
| `--ple-offload-embedding --ple-offload-backend file --ple-offload-dir /ple` | Tek cihazda PLE/engram tablosunu NVMe'ye offload eder |
| `SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8` | PLE file-offload için host RSS bütçesi (8 GiB) |
| `--max-running-requests 8` / `24` | Eşzamanlı istek üst sınırı |
| `--max-mamba-cache-size 40` / `96` | GDN/mamba cache kapasitesi |
| `--mamba-radix-cache-strategy extra_buffer_lazy` | Yüksek eşzamanlılık için mamba/radix önbellek stratejisi |
| `--mem-fraction-static 0.85` | Statik GPU bellek oranı (0.90'da Thor'da takılma gözlendi) |
| `--reasoning-parser qwen3` | Thinking çıktısını `reasoning_content` alanına ayırır |
| `--cuda-graph-backend-prefill disabled` | Prefill graph capture takılmasını önler; decode graph'ları açık kalır |
| `NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1` | RDMA olmadan 25GbE TCP soketi üzerinden NCCL iletişimi |
| `GLOO_SOCKET_IFNAME=mgbe0_0` | Gloo kontrol düzlemini aynı 25GbE arayüzünden yönlendirir |
| `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` | Bellek parçalanmasını (fragmentation) azaltır |

---

## Kaynaklar {#references}

* Model Kartı: `RadixArk/Qwen3.8-Flash-Next-NVFP4`
* Draft Model: `incoai/Qwen3.8-Flash-Next-DFlash2`
* SGLang Qwen3.8-Flash-Next Cookbook: `docs.sglang.io/cookbook/autoregressive/Qwen/Qwen3.8-Flash-Next`
* Grafik Üretim Betiği: `whitepaper-assets/make_charts.edited.py`
