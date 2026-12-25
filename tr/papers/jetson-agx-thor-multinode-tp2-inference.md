---
title: Jetson AGX Thor'da Multi-Node LLM Çıkarımı
parent: White Papers
nav_order: 26
lang: tr
page_id: jetson-agx-thor-multinode-tp2-inference
date: 2026-12-24
card_tag: "LLM Dağıtımı"
description: >-
  İki Jetson AGX Thor modülü üzerinde 4×25GbE ile RDMA olmadan tensor
  paralelliği (TP=2) kullanarak DeepSeek-V4-Flash-Vision-Exp ve
  GLM-5.3-Flash çalıştırma: kurulum, SM110 yama yığını, ölçülen performans ve
  kapasite sınırları.
permalink: /papers/jetson-agx-thor-multinode-tp2-inference/
last_modified_date: 2026-12-25
toc: true
---

# Jetson AGX Thor'da Multi-Node LLM Çıkarımı

### 2× AGX Thor Üzerinde TP=2 ile DeepSeek-V4-Flash-Vision-Exp ve GLM-5.3-Flash — RDMA'sız Uygulamalı Kurulum ve Performans Whitepaper'ı

> **Yayın tarihi:** Aralık 2026
> **Platform:** 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110), 4×25GbE doğrudan bağlantı
> **İlgili çalışmalar:** [Jetson AGX Thor'da 4×25GbE Ağ ve NCCL Düşük Gecikme Optimizasyonu]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }}) · [Qwen3.8-Flash-Next NVFP4'ün Jetson AGX Thor Üzerinde Ölçeklendirilmesi]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/' | relative_url }})

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Sürüm: 2.1 · Test platformu: 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110), 4×25GbE doğrudan bağlantı · Rapor tarihi: Aralık 2026*

---

{:.no_toc}
## İçindekiler {#contents}

* TOC
{:toc}

---

> **Yönetici Özeti:** Önceki ağ optimizasyonu çalışmasında, iki Jetson AGX Thor arasındaki 4×25GbE bağlantıda MGBE interrupt coalescing ile küçük mesaj gecikmesi ~0,84 ms'den ~0,12 ms'ye (NCCL 5 KB all-reduce) indirilmişti; ancak Thor'da RDMA bulunmadığı için Tensor Parallelism (TP=2) yaklaşımının pratikte verimli olup olmayacağı açık bir soru olarak kalmıştı. Bu çalışma bu soruyu yanıtlamaktadır: tek bir Thor'a sığmayan iki büyük MoE modeli — **DeepSeek-V4-Flash-Vision-Exp** (156,3 GiB) ve **GLM-5.3-Flash** (164,6 GiB / 176,71 GB) — iki Thor üzerinde **saf TP=2** ile vLLM inference server olarak devreye alınmış ve OpenAI uyumlu API üzerinden ölçülmüştür.
>
> **Temel Bulgular:**
> - **RDMA olmadan TP=2 çalışır ve servis edilebilir:** OpenAI API benchmarkında DeepSeek-V4, C1'de kullanıcı başına **28,75 tok/s**, C8'de toplam **89,92 tok/s**; GLM-5.3-Flash ise C1'de **26,62 tok/s**, C8'de toplam **63,30 tok/s** hızlarına ulaşmıştır (GLM-5.3-Flash'ın sabit Türkçe promptlu laboratuvar ölçümünde C1 **29,1–29,9 tok/s**, C8 toplam **150,8–159,9 tok/s**).
> - **Ağda belirleyici olan bant genişliği değil gecikmedir:** Canlı TP=2 trafiği 4 eşzamanlı istekte yalnızca **~0,6 Gbps** (25 Gbps hattın ~%2,4'ü) kullanır. 4×25GbE'nin TP'ye asıl katkısı, interrupt coalescing ile ~0,12 ms'ye düşürülen küçük mesaj gecikmesidir.
> - **Asıl teknik eşik SM110 yazılım desteği ve bellek bütçesidir:** Her iki model de stok vLLM/SGLang imajlarıyla çalışmaz; DeepSeek topluluk runtime'ı, GLM ise 3 grupluk yerel yama yığını gerektirir. Düğüm başına 122,8 GiB kullanılabilir belleğin 87,4 GiB'ı (DeepSeek) ve 102,1 GiB'ı (GLM) ağırlık ve KV önbelleğine ayrılır; iki model aynı anda çalıştırılamaz.

### Inference Server Ölçüm Özeti (OpenAI API; 128 çıktı token, 10 tur + 1 ısınma, boşta sunucu) {#measurement-summary}

| Model | Kurulum | C1 kullanıcı (tok/s) | C1 toplam (tok/s) | C4 toplam (tok/s) | C8 toplam (tok/s) | C16 toplam (tok/s) |
|---|---|---:|---:|---:|---:|---:|
| **DeepSeek-V4-Flash-Vision-Exp** | TP=2 | **28,75** | 28,55 | 54,82 | **89,92** | — |
| **GLM-5.3-Flash** | TP=2 | **26,62** | 25,94 | 49,79 | **63,30** | — |
| Qwen3.8-Flash-Next (referans) | TP=2 | **48,69** | 48,60 | 110,78 | 162,32 | **219,17** |

> *Not:* GLM-5.3-Flash için farklı koşullarda (sabit 123 token Türkçe prompt, streaming) alınan laboratuvar ölçümleri C1'de **29,1–29,9 tok/s**, C8 toplamda **150,8–159,9 tok/s** vermektedir. İki ölçüm seti arasındaki koşul farkları §6.5 ve §7.4'te açıklanmıştır.

---

## 1. Giriş ve Kapsam {#introduction}

Ağ optimizasyonu çalışması başladığında, iki Jetson AGX Thor'u 4×25GbE ile bağlayıp RDMA olmadan TP=2 çalıştıran ölçülmüş bir referans bulunmuyordu; topluluk tartışmalarında RoCE/RDMA eksikliği nedeniyle yalnızca Data Parallelism (DP) veya Pipeline Parallelism (PP) yaklaşımlarının anlamlı olduğu değerlendiriliyordu. Ancak threaded NAPI, IRQ affinity, DMA-FQ, jumbo frame ve özellikle **MGBE interrupt coalescing (`rx-usecs 16 / tx-usecs 32`)** ayarlarıyla 5 KB NCCL all-reduce gecikmesi **0,843 ms'den 0,119 ms'ye** (~7× iyileşme) düşürüldü. Qwen3.8-Flash-Next ölçekleme çalışması ise bu ağ ayarlarıyla tek bir modelin 2×Thor TP=2 üzerinde servis edilebildiğini gösterdi. Bu whitepaper bu yaklaşımı tek bir Thor'a sığmayan iki büyük MoE modeline genişletir ve şu soruyu yanıtlar: **Bu iki düğümlü kümede bu modeller saf TP=2 ile servis edilebilir mi; nasıl kurulur, hangi hızlarda çalışır ve darboğazlar nerededir?**

**Katkılar:**
- **İki çalışan TP=2 kurulumu:** DeepSeek-V4-Flash-Vision-Exp (metin + görsel, 1M bağlam) ve GLM-5.3-Flash (metin, tool calling, 128K bağlam).
- **Uçtan uca kurulum rehberi:** Model yerleşimi (yerel kopya ve NFSv3), SM110 runtime/yama yığını, başlatma sırası, doğrulama ve hata giderme.
- **Standartlaştırılmış performans ölçümü:** İki modelin ve referans Qwen3.8-Flash-Next'in aynı açık kaynaklı [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) istemcisi ile C1–C16 ölçeklenme analizi.

**Kapsam dışı:** Düşük seviye ağ kurulum adımları (önceki ağ çalışmasına atıf), Pipeline Parallel (PP), Expert Parallel (EP), spekülatif çözümleme kıyaslamaları, ikiden fazla düğüm, eğitim ve model çıktı kalitesi değerlendirmesi.

### Kullanılan Ölçüm Kümeleri {#measurement-datasets}

| Kısaltma | Tanım |
|---|---|
| **API ölçümü** | OpenAI uyumlu API'ye aynı benchmark istemcisiyle gönderilen istekler: 1 ısınma + 10 ölçüm turu, `seed=0`, zorunlu 128 çıktı token, boşta sunucu (`papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/`). |
| **Lab notları** | Modellerin kendi geliştirme/test süreçlerindeki sabit promptlu, streaming ölçümleri. |
| **Ağ ölçümleri** | `iperf3`, `ping`, NCCL mikrobenchmark ve canlı arayüz sayaçları. |

---

## 2. Sistem, Ortam ve Ön Koşullar {#system-prerequisites}

### 2.1 Donanım ve Yazılım {#hardware-software}

| Bileşen | Değer |
|---|---|
| Düğümler | 2 × NVIDIA Jetson AGX Thor Developer Kit (compute capability **11.0 / SM110**) |
| CPU | 14 çekirdek; `performance` governor; `jetson_clocks` aktif |
| Bellek | 128 GB LPDDR5X; Linux/GPU'ya görünen **122,8 GiB**; ~273 GB/s bant genişliği |
| Depolama | 936 GB NVMe (düğüm başına) |
| OS / L4T | Ubuntu 24.04.5 LTS / L4T **R39.2.2**, kernel `6.8.12-1029-tegra` |
| Güç profili | **MAXN** (iki düğümde de) |
| Veri ağı | 4×25GbE MGBE (`mgbe0_0`–`mgbe3_0`), port-port doğrudan kablo, 25 Gbps link, MTU 8966 |
| Yönetim ağı | Wi-Fi / LAN (`192.168.1.0/24`); SSH, API erişimi ve benchmark istemcisi |
| CUDA / PyTorch | DeepSeek: CUDA 13.0 / PyTorch 2.13 · GLM: CUDA 13.2 / PyTorch 2.14 |

### 2.2 Topoloji: Veri Düzlemi ve Yönetim Düzlemi {#topology}

İki düğüm arasında dört bağımsız 25GbE hat bulunur. **Tensor parallel trafiğinin tamamı `mgbe0_0` üzerinden geçer**; `mgbe1_0`–`mgbe3_0` yalnızca toplu veri aktarımlarında (model kopyalama, imaj aktarımı) kullanılır. Yönetim trafiğinin (SSH, API, benchmark) ayrı ağda tutulması, veri arayüzlerindeki kesintilerin veya yapılandırma değişikliklerinin yönetim oturumunu etkilemesini önler.

![Topoloji]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/topology.png' | relative_url }})

*Şekil 1 — İki düğümlü TP=2 kurulumu: rank 0 API + TP shard 0, rank 1 headless TP shard 1. (SVG: `papers/jetson-agx-thor-multinode-tp2-inference/assets/topology.svg`)*

### 2.3 Ağ Ön Koşulu {#network-prerequisite}

Aşağıdaki değerler önceki ağ optimizasyonu çalışmasında ve canlı doğrulamada elde edilmiştir. **Bu ayarlar uygulanmadan TP=2 çalışsa dahi gecikme belirgin şekilde yükselir.**

| Ölçüt | Varsayılan (Ayarsız) | Optimize Edilmiş Değer |
|---|---|---|
| Interrupt coalescing (`mgbe0_0`) | rx-usecs 512 / tx-usecs 256 | **rx-usecs 16 / tx-usecs 32**, rx/tx-frames 0 |
| Ping RTT (doğrudan 25G) | ~0,84 ms | **0,084 ms** ort. (min 0,056 / max 0,113) |
| Jumbo ping (8938 B, `-M do`) | — | 0,135 ms, kayıpsız |
| NCCL 5 KB all-reduce | 0,843 ms | **~0,119 ms** |
| NCCL 256 MB all-reduce (tek arayüz) | — | ~165 ms (~1,6 GB/s ≈ 13 Gbps) |
| `iperf3` tek port (ayarlı, çok akışlı) | ~11,8 Gbps | **~14,3–16,9 Gbps** |
| `iperf3` 4 port paralel | — | **~68–69 Gbps** (~17 Gbps/port) |
| Canlı TP=2 trafiği (4 eşzamanlı istek) | — | **~0,6 Gbps rx / ~0,6 Gbps tx** |

Kalıcılık servisleri (`thor-net-tune.service` ve `thor-mgbe-coalesce.service`) her iki düğümde de etkin (`enabled`) olmalıdır.

### 2.4 Adres Planı ve Kabuk Değişkenleri {#addressing}

Aşağıdaki değerler bu çalışmadaki referans laboratuvar ortamına aittir; kendi ortamınıza göre uyarlayabilirsiniz (özet için bkz. Ek A).

```bash
# Management network (SSH and API access)
NODE0=192.168.1.111          # rank 0: API + TP0
NODE1=192.168.1.110          # rank 1: headless TP1
SSH_USER=openzeka

# 25G data path (TP traffic and master address)
DATA_IP0=192.168.10.10       # rank 0 mgbe0_0
DATA_IP1=192.168.10.11       # rank 1 mgbe0_0
DATA_IF=mgbe0_0
MASTER_PORT_DSV4=29679
MASTER_PORT_GLM=29501
API_PORT=8000
```

| Arayüz | rank 0 (`NODE0`) | rank 1 (`NODE1`) | Kullanım |
|---|---|---|---|
| `mgbe0_0` | `192.168.10.10/24` | `192.168.10.11/24` | TP all-reduce, Gloo, master |
| `mgbe1_0` | `192.168.20.10/24` | `192.168.20.11/24` | Toplu kopya |
| `mgbe2_0` | `192.168.30.10/24` | `192.168.30.11/24` | Toplu kopya |
| `mgbe3_0` | `192.168.40.10/24` | `192.168.40.11/24` | Toplu kopya |

> **Master IP seçimi:** `--master-addr`, NCCL/Gloo ve vLLM rendezvous trafiği mutlaka `mgbe0_0` veri yolu üzerinden akmalıdır. Yönetim ağının kullanılması gecikmeyi artırır ve NCCL'in yanlış arayüzü seçmesine yol açabilir.

---

## 3. TP=2 Mekaniği: Ağ Gecikmesi ve SM110 Eşiği {#tp2-mechanics}

### 3.1 Token Başına Senkronizasyon Maliyeti {#sync-cost}

Tensor parallelism'de her transformer katmanının ağırlıkları iki düğüme bölünür ve her ileri geçişte katman başına iki kez **all-reduce** yapılır. 43 katmanlı bir modelde ek senkronizasyonlarla birlikte bu, token başına **~90 küçük kolektif işlem** anlamına gelir. Thor'da RDMA bulunmadığı ve stok çekirdekte bonding modülü olmadığı için NCCL bu iletişimi TCP soketi üzerinden tek arayüzden (`mgbe0_0`) yürütür.

- **Coalescing öncesi:** 90 × 0,843 ms ≈ **75,9 ms/adım** yalnızca iletişim gecikmesi.
- **Coalescing sonrası:** 90 × 0,119 ms ≈ **10,7 ms/adım** (~7× iyileşme).

Buna karşın bant genişliği darboğaz oluşturmaz: canlı TP=2 trafiği yalnızca ~0,6 Gbps'tir. Dolayısıyla 4×25GbE donanımının TP'deki temel katkısı ham bant genişliği değil, düşük küçük-mesaj gecikmesidir.

### 3.2 Asıl Teknik Eşik: SM110 Kernel ve Backend Desteği {#sm110-support}

Her iki model de stok vLLM veya SGLang imajlarıyla çalışmaz. Temel engel yapılandırma değil, **SM110 (`sm_110a`) için derlenmiş attention ve MoE kernel'lerinin eksikliğidir**:

| Bileşen | Stok Durum (vLLM / SGLang) | Bu Çalışmadaki Çözüm |
|---|---|---|
| DeepSeek-V4 attention (FlashMLA sparse) | Yalnız SM90/SM100; SGLang 0.5.23 `flash_mla` cubin'lerinde `sm_110a` yok | Topluluk runtime'ı: SDPA/einsum tabanlı taşınabilir sparse-MLA fallback |
| DeepSeek-V4 MoE (MXFP4) | `flashinfer_mxfp4` SM110'da `NotImplementedError` | `--moe-backend marlin` |
| DeepSeek-V4 vision | Stok sürümde yalnız `model_type == "deepseek_v41"` destekli | `vl_model.py` + `--hf-overrides` ile `DeepseekV4ForConditionalGeneration` |
| GLM-5.3-Flash sparse MLA + DeepGEMM | SM110 kapıları kapalı | `_flashmla_C` (`sm_110a`) ve `deep_gemm` 2.8.1 (`sm110f`) derlendi; MQA-logits yolu açıldı |
| GLM-5.3-Flash ModelOpt mixed checkpoint | Upstream yükleme eksik | vLLM PR #68299 + #66882 yamaları |
| GLM-5.3-Flash karışık formatlı attention | KDA projeksiyonu MXFP8 kurulunca çıktı bozuluyor | BF16 attention dequant yaması (136 modül) |

Yeni bir model indirmeden önce hedef imajda `sm_110a` cubin varlığı şu komutla doğrulanabilir:

```bash
docker run --rm --entrypoint bash "$IMG" -lc '
  SP=$(python3 -c "import sys;print([p for p in sys.path if \"site-packages\" in p][0])")
  for so in $SP/flash_mla/*.so; do
    echo "-- $so"; cuobjdump -lelf "$so" | grep -o -E "sm_[0-9]+[a-z]?" | sort | uniq -c
  done'
```

### 3.3 Ortak Başlatma Deseni {#launch-pattern}

Her iki modelde de konteyner içine verilen ortak ağ ortam değişkenleri şunlardır:

```bash
NCCL_IB_DISABLE=1            # No RDMA; socket transport
NCCL_SOCKET_IFNAME=mgbe0_0   # TP traffic only on the 25G data path
GLOO_SOCKET_IFNAME=mgbe0_0   # Control plane on the same interface
NCCL_P2P_DISABLE=1           # No inter-node P2P access
NCCL_DEBUG=WARN
```

- **Rank 0** (`DATA_IP0`): Engine + OpenAI uyumlu HTTP API (`:8000`).
- **Rank 1** (`DATA_IP1`): Aynı komut + `--headless` (API açmaz).
- **Başlatma sırası:** DeepSeek-V4'te önce rank 0, sonra rank 1; GLM-5.3-Flash'ta önce rank 1, 2 sn sonra rank 0. İlk açılış 7,5–10 dk sürebilir.

---

## 4. Adım Adım Ortak Kurulum {#shared-setup}

### 4.1 Adım 0 — Ağ Doğrulaması {#step0-network}

```bash
# On both nodes
ip -br addr show | grep mgbe
for i in 0 1 2 3; do ethtool mgbe${i}_0 | grep -E 'Speed:|Link detected:'; done
for i in 0 1 2 3; do ethtool -c mgbe${i}_0 | grep -E 'rx-usecs:|tx-usecs:'; done
ping -I mgbe0_0 -c 20 -i 0.01 "$DATA_IP1"    # from rank 0; expect avg < 0.15 ms
```

### 4.2 Adım 1 — Bellek Bütçesi ve Model Seçimi {#step1-memory}

Aşağıdaki değerler düğüm başına Linux/GPU'nun gördüğü **122,8 GiB** toplam bellek üzerinden hesaplanmıştır:

| Model | Disk Boyutu | Düğüm Başına GPU Ağırlığı* | KV Önbelleği | Toplam (Düğüm) | 122,8 GiB'a Kalan |
|---|---:|---:|---:|---:|---:|
| DeepSeek-V4-Flash-Vision-Exp | 156,3 GiB (~167,8 GB) | **79,37 GiB** | 8,00 GiB (sabit) | **87,37 GiB** | 35,43 GiB |
| GLM-5.3-Flash-FP4-Local | 164,6 GiB (176,71 GB) | **92,17 GiB** | 9,88 GiB | **102,05 GiB** | 20,75 GiB |

*\*GLM-5.3-Flash'ta düğüm başına ağırlık toplamının disk boyutunun yarısından yüksek olmasının nedeni, yükleme sırasında 136 attention modülünün BF16'ya dequantize edilmesi ve 2,2 GB'lık DFlash2 draft modelinin eklenmesidir.*

![Bellek ve ağ payı]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/memory-network-headroom.png' | relative_url }})

*Şekil 2 — Solda düğüm başına bellek bütçesi, sağda TP=2'nin `mgbe0_0` üzerindeki canlı bant genişliği kullanımı.*

Servis sırasında OS, runtime ve JIT önbelleği nedeniyle boş sistem RAM'i DeepSeek'te ~21–24 GiB, GLM'de ~10–12 GiB düzeyine iner. İki model aynı anda çalıştırılamaz; model değiştirirken önceki konteyner kapatılıp GPU belleğinin boşaldığı doğrulanmalıdır.

### 4.3 Adım 2 — Model Dosyalarını Düğümlere Yerleştirme {#step2-model-files}

**Seçenek A — İki düğüme yerel kopya (GLM yolu):** Yeterli disk alanı varsa en hızlı yöntemdir. Kopyalama 25G veri IP'si üzerinden yapılır (`-L` symlink'leri gerçek dosyaya çevirir):

```bash
rsync -aL --info=progress2 "$MODEL_DIR/" "$SSH_USER@$DATA_IP1:$MODEL_DIR/"
du -sb "$MODEL_DIR" && find "$MODEL_DIR" -type f | wc -l
```

Tek akışta ~15,6 Gbps ile 165 GiB'lık bir model ~1,5–2 dakikada kopyalanır.

**Seçenek B — NFSv3 ile tek kopya paylaşımı (DeepSeek yolu):** Bir düğümde yeterli disk alanı yoksa model diğer düğümde tutulup NFSv3 ile paylaşılabilir (Tegra çekirdeğinde `nfsd` yalnızca v3 destekler):

```bash
# On the model server (rank 1)
echo "$MODEL_DIR 192.168.10.0/24(ro,async,no_subtree_check,no_root_squash)" | sudo tee -a /etc/exports
sudo exportfs -ra
cat /proc/fs/nfsd/versions            # should show +3

# On the client (rank 0)
sudo mkdir -p /mnt/dsv4-model
echo "$DATA_IP1:$MODEL_DIR /mnt/dsv4-model nfs nfsvers=3,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,_netdev 0 0" | sudo tee -a /etc/fstab
sudo mount /mnt/dsv4-model
```

`mgbe0_0` üzerinden NFSv3 okuma hızı **~1,6 GB/s** ölçülmüş; 156,3 GiB'lık modelin ağırlık yüklemesi 33 saniye sürmüştür. `no_root_squash` yalnızca izole laboratuvar ağında kullanılmalıdır.

### 4.4 Adım 3 — Runtime İmajı ve JIT Önbelleği {#step3-runtime}

- **İmaj aktarımı:** Büyük Docker imajları (örn. 35,8 GB) yönetim ağı yerine 25G veri IP'si üzerinden taşınmalıdır:
  ```bash
  sudo docker save "$IMG" | ssh "$SSH_USER@$DATA_IP1" "sudo docker load"
  ```
- **JIT önbelleği:** TileLang/FlashInfer derlemelerini kalıcı hale getirmek için host dizinlerini (`/root/.cache/flashinfer`, `/root/.cache/vllm`, `/root/.tilelang`) konteynere bind-mount etmek sonraki açılışları kısaltır.
- Konteynerler `HF_HUB_OFFLINE=1` ile çevrimdışı çalışır.

### 4.5 Adım 4 — Başlatma, Sağlık Kontrolü ve Durdurma {#step4-launch}

```bash
# Health wait (over the management IP; can take 7.5–10 min)
for i in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 3 "http://$NODE0:$API_PORT/health")
  echo "$(date +%T) health=$code"
  [ "$code" = "200" ] && break
  sleep 10
done

# Model list
curl -s "http://$NODE0:$API_PORT/v1/models" | python3 -m json.tool

# Shutdown (on both nodes)
sudo docker rm -f <container-name>
```

> **Sayfa önbelleği notu:** Thor'da büyük dosya yazımları sonrası sayfa önbelleğini serbest bırakmak için başlatma öncesinde `sync && echo 3 | sudo tee /proc/sys/vm/drop_caches` kullanılabilir; ancak kirli önbellek yoğunsa `sync` tamamlanana kadar beklenmelidir.

### 4.6 Adım 5 — Ortak Benchmark Protokolü {#step5-benchmark}

Üç modelin karşılaştırıldığı OpenAI API ölçümleri aynı benchmark istemcisi ile aşağıdaki protokolde alınmıştır:

| Parametre | Değer |
|---|---|
| Uç nokta | `POST /v1/chat/completions` (streaming) |
| Prompt / Çıktı | `prompts.txt` (hedef ~128 girdi token) / zorunlu **128 çıktı token** (`ignore_eos`) |
| Eşzamanlılık | 1, 2, 4, 8 (Qwen referansında ek olarak 16) |
| Turlar ve Hata | 1 ısınma + **10 ölçüm turu**, `seed=0`, boşta sunucu · **%0 hata** (150 / 150 / 310 istek) |

**Metrikler:**
- **Kullanıcı başına TPS:** `output_tokens / latency` (TTFT dahil).
- **Decode TPS:** TTFT hariç çözümleme hızı ($\approx 1000 / \text{ITL}$).
- **Toplam TPS:** `toplam çıktı token / makespan` (`requests.csv` ham verisinden hesaplanmıştır; benchmark çıktısındaki `RPS` kolonu akış başına hız verdiği için toplam throughput olarak kullanılmamıştır).

*Tokenizer farkı:* Aynı prompt seti tokenizer farklılıkları nedeniyle DeepSeek'te 145–153, GLM'de 78–86, Qwen'de 125–133 ortalama girdi tokenı üretir. Bu nedenle modeller arası kıyaslama "aynı protokol" karşılaştırmasıdır; en güvenilir analiz her modelin kendi eşzamanlılık eğrisidir.

Ölçümler ve [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) sonuçları [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}) sayfasında da yer almaktadır.

---

## 5. Model A — DeepSeek-V4-Flash-Vision-Exp {#model-deepseek}

**Durum:** 2× Thor üzerinde TP=2 ile çalışıyor; metin ve görsel çıkarım doğrulandı.
**Endpoint:** `http://$NODE0:8000/v1` · Model adı: `DeepSeek-V4-Flash-Vision-Exp` · Konteyner: `dsv4-vision`.

### 5.1 Model Künyesi ve Bileşenler {#deepseek-model-card}

| Alan | Değer |
|---|---|
| Model | `deepseek-ai/DeepSeek-V4-Flash-Vision-Exp` (305B toplam / 13B aktif parametre) |
| Boyut ve Depolama | **156,3 GiB** (~167,8 GB, 48 shard); rank 1 yerel, rank 0 NFSv3 (`/mnt/dsv4-model`) |
| Mimari | `DeepseekV4ForCausalLM`, 43 katman, 256 routed / 6 aktif / 1 shared expert, 64 attention head |
| Nicelik | FP8 (e4m3, 128×128 blok, UE8M0 ölçek) + FP4 expert ağırlıkları |
| Bağlam ve Vision | 1.048.576 token (1M, YaRN factor 16); 32 katman vision encoder (patch 14, max 384 token) |
| Runtime İmajı | `registry.lazycat.cloud/catdogai/deepseek-v4-flash-vision:runtime-0.3.1-arm64` (vLLM `0.28.1rc1`, PyTorch 2.13, CUDA 13.0) |
| Paralellik ve İletişim | Saf TP=2 (`--pipeline-parallel-size 1`, EP kapalı); `mgbe0_0`, master `:29679` |

Temel metin modeli `DeepseekV4ForCausalLM` sınıfını kullanır; runtime yaması görsel destek için `DeepseekV4ForConditionalGeneration` sarmalayıcısını ekler (§3.2, §5.2).

### 5.2 Neden Topluluk Runtime'ı Gerekli? {#deepseek-runtime}

Stok vLLM ve SGLang imajlarında SM110 için `flash_mla` cubin'leri (`sm_110a`) ve MXFP4 FlashInfer desteği bulunmamakta, ayrıca vision sınıfı yalnızca `deepseek_v41` için yüklenmektedir. Kullanılan topluluk runtime'ı (`manateelazycat/DeepSeek-V4-Flash-Vision-Runtime` v0.3.1) şu yamaları içerir:

- **`patch_flashmla.py`:** `FLASHMLA_SPARSE_DSV4` backend'ini SM110'da PyTorch SDPA/einsum tabanlı taşınabilir sparse-MLA fallback'ine yönlendirir.
- **`patch_cutlass_e8m0.py` & `patch_o_proj_sm110.py` & `patch_indexer_sm110.py`:** Cutlass block-FP8 ölçek dönüşümü, gruplu FP8 O-projection ve Lightning Indexer SM110 düzeltmeleri.
- **`vl_model.py`:** `DeepseekV4ForConditionalGeneration` vision desteği.

İmaj içi kernel test paketi (`/opt/dsv4-thor-tests/test_thor_kernels.py`) 5/5 geçmiştir. Topluluk imajı resmî destek taşımadığından üretim ortamında imaj digest sabitlemesi ve kaynak denetimi yapılmalıdır.

### 5.3 Kurulum ve Başlatma {#deepseek-launch}

Orijinal runtime entrypoint'i portu `19038`'e sabitlediği için, `--port 8000` kullanan düzeltilmiş bir entrypoint dosyası (`dsv4-entrypoint.sh`) her iki düğümde konteynere bind-mount edilir.

```bash
#!/bin/bash
# Usage: bash run-dsv4.sh 0 (rank 0, first) | bash run-dsv4.sh 1 (rank 1, second)
set -euo pipefail
RANK="${1:?usage: $0 0|1}"
IMG="${IMG:-registry.lazycat.cloud/catdogai/deepseek-v4-flash-vision:runtime-0.3.1-arm64}"
HOST_HOME="${HOST_HOME:-/home/$SSH_USER}"
MODEL_ROOT="${MODEL_ROOT:-$HOST_HOME/dsv4-model}"
DATA_IP0="${DATA_IP0:-192.168.10.10}"
DATA_IF="${DATA_IF:-mgbe0_0}"
MASTER_PORT="${MASTER_PORT:-29679}"

[ "$RANK" = "0" ] && MODEL_DIR=/mnt/dsv4-model || MODEL_DIR="$MODEL_ROOT"

sudo docker rm -f dsv4-vision >/dev/null 2>&1 || true
sudo docker run -d --name dsv4-vision \
  --runtime nvidia --gpus all --ipc host --network host --shm-size 16g \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  -e DSV4_NODE_RANK="$RANK" \
  -e DSV4_MASTER_ADDR="$DATA_IP0" -e DSV4_MASTER_PORT="$MASTER_PORT" \
  -e DSV4_SOCKET_IFNAME= \
  -e NCCL_SOCKET_IFNAME="$DATA_IF" -e GLOO_SOCKET_IFNAME="$DATA_IF" \
  -e NCCL_IB_DISABLE=1 -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e DSV4_SERVED_MODEL_NAME=DeepSeek-V4-Flash-Vision-Exp \
  -e HF_HUB_OFFLINE=1 \
  -v "$MODEL_DIR":/model:ro \
  -v "$HOST_HOME/dsv4-entrypoint.sh":/usr/local/bin/deepseek-v4-vision-entrypoint:ro \
  -v "$HOST_HOME/dsv4-cache/flashinfer":/root/.cache/flashinfer:rw \
  -v "$HOST_HOME/dsv4-cache/vllm":/root/.cache/vllm:rw \
  -v "$HOST_HOME/dsv4-cache/tilelang":/root/.tilelang:rw \
  "$IMG"
```

> **Kritik Not (Gloo Tuzağı):** Entrypoint, `DSV4_SOCKET_IFNAME` doluysa `GLOO_SOCKET_IFNAME` değerini `=mgbe0_0` şeklinde ayarlar; Gloo `=` önekini kabul etmeyip `Unable to find address for: =mgbe0_0` hatasıyla çöker. Bu nedenle `DSV4_SOCKET_IFNAME` **boş bırakılmalı**, `NCCL_SOCKET_IFNAME` ve `GLOO_SOCKET_IFNAME` doğrudan `mgbe0_0` verilmelidir.

### 5.4 Sabitlenen Ayarlar ve Başlatma Süreleri {#deepseek-settings}

Entrypoint doğrulaması nedeniyle `--max-model-len 1048576` ve `--max-num-seqs 8` zorunludur. Diğer temel ayarlar: `--max-num-batched-tokens 512`, `--kv-cache-dtype fp8`, `--kv-cache-memory-bytes 8589934592` (8 GiB sabit), `--attention-backend FLASHMLA_SPARSE_DSV4`, `--linear-backend cutlass`, `--moe-backend marlin`, `--compilation-config` (`FULL_DECODE_ONLY`, capture `[1,2,4]`), `--no-enable-prefix-caching`, `--limit-mm-per-prompt '{"image":1}'`, `--speculative-config` (varsayılan DSpark, K=3).

- **İlk (soğuk) açılış:** ~10 dk (ağırlık yükleme 33 sn, kalanı JIT derleme + CUDA Graph yakalama).
- **JIT önbelleği ile sonraki açılış:** ~7,5 dk.
- **Bellek:** 79,37 GiB GPU ağırlık/rank, 8 GiB KV, ~21–24 GiB boş sistem RAM.

### 5.5 Performans {#deepseek-performance}

**OpenAI API ölçümü (128 çıktı token, 10 tur, boşta; ortalama girdi 145–153 token):**

| C | Kullanıcı başına TPS | Toplam TPS | TTFT ort. (ms) | TTFT p90 (ms) | ITL ort. (ms) | Decode TPS | Gecikme ort. (s) | Başarılı istek |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **28,75** | 28,55 | 398,6 | 425,0 | 32,15 | 31,34 | 4,48 | 10/10 |
| 2 | 15,18 | 29,98 | 553,1 | 611,7 | 62,46 | 16,13 | 8,49 | 20/20 |
| 4 | 14,06 | 54,82 | 746,6 | 937,0 | 66,21 | 15,22 | 9,16 | 40/40 |
| 8 | 11,57 | **89,92** | 880,6 | 1125,0 | 80,97 | 12,49 | 11,17 | 80/80 |

- **Ölçeklenme:** C8'de toplam hız C1'e göre **3,15×** artarak 89,92 tok/s'ye ulaşır.
- **C2 anomali gözlemi:** C2'de ITL 32,15 ms'den 62,46 ms'ye neredeyse iki katına çıkarken toplam hız sabit kalmaktadır (28,55 → 29,98 tok/s). Bu durum Marlin + TCP-TP yolunda düşük batch boyutlarında batching verimliliğinin sınırlı olduğunu gösterir.
- **Ek doğrulamalar (farklı koşular):** 400 token metin çıktısı 24,55 tok/s; 640×320 görsel (244 prompt → 124 çıktı token) 18,2 sn.

### 5.6 Sınırlılıklar {#deepseek-limitations}

- Topluluk runtime'ı resmî destek taşımaz; `max-num-seqs=8`, 8 GiB KV ve 1M bağlam sabitlenmiştir.
- Uzun bağlam (1M) ve yüksek eşzamanlı görsel throughput bu çalışmada ölçülmemiştir.

---

## 6. Model B — GLM-5.3-Flash {#model-glm}

**Durum:** 2× Thor üzerinde TP=2 ile çalışıyor; metin, streaming ve tool calling doğrulandı.
**Endpoint:** `http://$NODE0:8000/v1` · Model adı: `glm-5.3-flash-dflash2` · Konteyner: `glm53`.

### 6.1 Model Künyesi ve Bileşenler {#glm-model-card}

| Alan | Değer |
|---|---|
| Model | `nvidia/GLM-5.3-Flash-FP4-Local` — **164,6 GiB** (176,71 GB), ModelOpt mixed (MXFP8 + FP8_PB_WO + NVFP4 + W4A16_NVFP4) |
| Draft | `incoai/GLM-5.3-Flash-DFlash2` — 2,2 GB (kurulumda kullanılan varsayılan draft modeli) |
| Depolama | Her iki düğümde yerel kopya (`/models/glm53` ve `/models/glm53-dflash2`) |
| İmaj | `glm53-thor:dev` (taban: `narandill/mjolnir-vllm:v0.35.0rc0.dev`, vLLM 0.34, PyTorch 2.14, CUDA 13.2) |
| Dikkat / MoE | `FLASHMLA_SPARSE` (KV `fp8_ds_mla`, 32 → 64 head pad) / `FlashInferCuteDSLExperts [w=nvfp4, a=nvfp4]` |
| Limitler ve Mod | `--language-model-only`, `--enforce-eager`, `--max-model-len 131072` (128K), `--max-num-seqs 8`, `--gpu-memory-utilization 0.88` |
| Paralellik ve İletişim | Saf TP=2 (`mp`, `--nnodes 2`); `mgbe0_0`, master `:29501` |

### 6.2 SM110 Yama Yığını {#glm-patches}

Taban vLLM 0.34 imajı SM110 üzerinde GLM-5.3-Flash'ı desteklemediği için `glm53-thor:dev` imajı üç yama grubuyla derlenmiştir:

1. **SM110 Sparse MLA + DeepGEMM MQA-logits:** vLLM PR #66897, FlashMLA PR #43 ve DeepGEMM PR #58. `_flashmla_C` (`sm_110a`) ve `deep_gemm` 2.8.1 (`sm110f` JIT) derlendi; `support_deep_gemm` kapalı bırakılarak yalnızca MQA-logits yolu kullanıldı.
2. **ModelOpt Mixed Checkpoint:** Upstream vLLM PR #68299 ve #66882.
3. **BF16 Attention Dequantization (`patch_attn_bf16.py`):** KDA'nın karışık formatlı `in_proj_qkvbfg_a` katmanı MXFP8 olarak yüklendiğinde çıktı bozulduğu (`####`, `i-i-i`) için 136 attention modülü yükleme sırasında BF16'ya çevrildi.

**Uygulama sırası:** `apply_vllm_sm110_patches.py` → `patch_flashmla_dtype.py` → `unpatch_deepgemm_gemm.py` → `revert_kv_layout_patches.py` → `vllm-68299.diff` → `vllm-66882.diff` → `patch_attn_bf16.py`.

### 6.3 Kurulum ve Başlatma {#glm-launch}

Model ve draft dosyaları 25G üzerinden her iki düğüme `rsync -aL` ile kopyalanır. İmaj commit edilip 25G üzerinden diğer düğüme aktarılır. Doğrulanmış başlatma sırası **önce rank 1 (`NODE1`), 2 sn sonra rank 0 (`NODE0`)** şeklindedir:

```bash
# RANK=1 -> NODE1 (first);  RANK=0 -> NODE0 (2 seconds later)
docker run -d --name glm53 --runtime nvidia --gpus all --ipc host --network host \
  --shm-size 16g --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  -v "$MODEL_DIR":/models/glm53:ro \
  -v "$DRAFT_DIR":/models/glm53-dflash2:ro \
  -e NCCL_IB_DISABLE=1 -e NCCL_SOCKET_IFNAME=mgbe0_0 -e GLOO_SOCKET_IFNAME=mgbe0_0 \
  -e NCCL_P2P_DISABLE=1 -e NCCL_DEBUG=WARN \
  -e VLLM_KV_CACHE_LAYOUT=BLHNC -e VLLM_ENGINE_READY_TIMEOUT_S=3600 \
  -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1 \
  --entrypoint vllm "$IMG" serve /models/glm53 \
  --served-model-name glm-5.3-flash-dflash2 --host 0.0.0.0 --port 8000 \
  --trust-remote-code --tokenizer-mode glm5_next \
  --tensor-parallel-size 2 --distributed-executor-backend mp \
  --nnodes 2 --node-rank "$RANK" --master-addr "$DATA_IP0" --master-port 29501 \
  --attention-backend FLASHMLA_SPARSE --moe-backend auto --kv-cache-dtype fp8 \
  --max-model-len 131072 --max-num-seqs 8 --max-num-batched-tokens 8192 \
  --gpu-memory-utilization 0.88 --enforce-eager --disable-flashinfer-autotune \
  --language-model-only \
  --speculative-config '{"method":"dflash","model":"/models/glm53-dflash2","num_speculative_tokens":7,"kv_cache_dtype":"bfloat16"}' \
  --enable-auto-tool-choice --tool-call-parser glm47 --reasoning-parser glm47
# For rank 1, add: --headless
```

### 6.4 Başlatma Süresi, Bellek ve API Davranışı {#glm-startup}

- **Soğuk açılış:** ~8–10 dk (ağırlık yükleme + BF16 dequant ~200 sn, draft ~0,6 sn, TileLang/warmup ~2–3 dk, KV mmap ~1 dk).
- **Bellek:** 92,17 GiB GPU ağırlık; 9,88 GiB KV (391.444 token; 128K bağlamda 2,99× eşzamanlılık kapasitesi); ~10–12 GiB boş sistem RAM.
- **Draft KV gereksinimi:** Draft modeli MLA olmadığı için `--speculative-config` içinde `"kv_cache_dtype":"bfloat16"` zorunludur.
- **Reasoning davranışı:** Modelde reasoning her zaman açıktır; `--reasoning-parser glm47` ile `reasoning` ve `content` alanları ayrılır. Kısa `max_tokens` değerleri (örn. 128) çıktıyı `reasoning` içinde kesip `content` alanını boş bırakabilir; işlevsel testlerde `max_tokens >= 700` kullanılmalıdır.

### 6.5 Performans {#glm-performance}

**OpenAI API ölçümü — 128K yapılandırması (128 çıktı token, 10 tur, boşta; ortalama girdi 78–86 token):**

| C | Kullanıcı başına TPS | Toplam TPS | TTFT ort. (ms) | TTFT p90 (ms) | ITL ort. (ms) | Decode TPS | Gecikme ort. (s) | Başarılı istek |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **26,62** | 25,94 | 403,2 | 474,2 | 35,65 | 28,05 | 4,93 | 10/10 |
| 2 | 19,27 | 37,35 | 620,1 | 682,6 | 48,39 | 20,66 | 6,77 | 20/20 |
| 4 | 13,49 | 49,79 | 816,8 | 912,1 | 70,83 | 14,12 | 9,82 | 40/40 |
| 8 | 8,50 | **63,30** | 4571,9 | 7757,5 | 87,52 | 11,43 | 15,69 | 80/80 |

- **Ölçeklenme:** C8'de toplam hız C1'e göre **2,44×** artar (C4'te 1,92×). Önceki 32K yapılandırması C1–C4'te kullanıcı başına 19,00 / 17,30 / 14,13 ölçtü; düzeltilmiş koşu C1–C2'de daha hızlı, C4'te ise benzerdir, dolayısıyla önceki ±%5 uyumu artık geçerli değildir.

**Laboratuvar ölçüm seti** (sabit 123 token Türkçe prompt, 128 çıktı token, `temperature=0`, `ignore_eos`, streaming, boşta sunucu):

| Metrik | C1 | C2 | C4 | C8 |
|---|---:|---:|---:|---:|
| Toplam (tok/s) | **29,06–29,86** | 53,41–54,70 | 91,47–98,63 | **150,76–159,86** |
| Kullanıcı başına (tok/s) | 29,07–29,87 | 26,71–27,36 | 23,34–25,58 | 19,40–20,38 |
| TTFT ort. (ms) | 393–405 | 631–643 | 831–879 | 1317–1413 |

- **Harici 2×DGX Spark NVFP4 referansı (128/128, vLLM, farklı benchmark düzeni):** C1 25,95 tok/s (TTFT 395 ms), C4 14,47 tok/s, C8 11,88 tok/s (TTFT 4300 ms). Laboratuvar koşusunda 2× Thor, C1–C8 aralığında bu referansın üzerinde performans göstermiştir.
- **API ölçümü (26,62) ile laboratuvar ölçümü (29,1–29,9) farkı:** İki set farklı prompt setleri (~80 vs sabit 123 token), farklı reasoning token dağılımları ve farklı ölçüm metodolojileri (10 tur ortalama vs tekrarlı aralık) kullandığı için ayrı raporlanmaktadır.

### 6.6 Sınırlılıklar {#glm-limitations}

- `--enforce-eager` nedeniyle CUDA Graph kapalıdır; decode performansında iyileştirme potansiyeli mevcuttur.
- `--language-model-only` ile görsel kule devre dışıdır; 128K uzun bağlam performansı ayrıca ölçülmemiştir.

---

## 7. Karşılaştırma, Karar Rehberi ve Tartışma {#comparison}

### 7.1 Üç Modelin Karşılaştırması (OpenAI API Ölçümü) {#three-model-comparison}

| Model | C1 kullanıcı | C1 toplam | C4 toplam | C8 toplam | C16 toplam | C1 TTFT | C1 ITL |
|---|---:|---:|---:|---:|---:|---:|---:|
| DeepSeek-V4-Flash-Vision-Exp | 28,75 | 28,55 | 54,82 | **89,92** | — | 398,6 ms | 32,15 ms |
| GLM-5.3-Flash | 26,62 | 25,94 | 49,79 | 63,30 | — | 403,2 ms | 35,65 ms |
| Qwen3.8-Flash-Next (ref.) | **48,69** | 48,60 | 110,78 | 162,32 | **219,17** | 274,9 ms | 18,54 ms |

![Toplam ve kullanıcı başına throughput]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/throughput-vs-concurrency.png' | relative_url }})

*Şekil 3 — OpenAI API ölçümü: kullanıcı başına (sol) ve toplam (sağ) çıktı hızı.*

![TTFT ve ITL]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/latency-vs-concurrency.png' | relative_url }})

*Şekil 4 — TTFT (ort. çizgi, ort.→p90 bandı) ve ortalama ITL.*

### 7.2 Temel Çıkarımlar {#key-takeaways}

1. **RDMA'sız TP=2 pratikte verimlidir:** Doğru interrupt coalescing ayarıyla (16/32) tek Thor'a sığmayan 156–165 GiB'lık modeller iki düğümde üretim hızlarında servis edilebilir.
2. **Darboğaz bant genişliği değil, gecikme ve SM110 yazılım desteğidir:** Canlı TP trafiği ~0,6 Gbps düzeyinde kalırken, modellerin çalışabilmesi için SM110'a özel kernel/yama yığınları zorunludur.
3. **Ölçeklenme mimariye göre değişir:** C8/C1 toplam hız artışı DeepSeek'te 3,15×, GLM'de 2,44×, Qwen'de 3,34× (C16'da 4,51×) olmuştur. DeepSeek'te C2'deki ITL sıçraması (32 → 62 ms) Marlin + TCP-TP batching sınırını, GLM'de C8'deki ITL artışı (88 ms) eager modun maliyetini yansıtır.
4. **Bellek bütçesi eşzamanlı model barındırmayı engeller:** Düğüm başına 122,8 GiB belleğin %71–83'ü tek bir model tarafından tüketilir.
5. **Hız sıralaması mimari ve nicelik farkını yansıtır:** Qwen > DeepSeek > GLM sıralaması model kalitesini değil; parametre boyutu, nicelik biçimi ve girdi token uzunluğu farklarını yansıtır.

### 7.3 Karar Rehberi: Hangi Kurulum Ne Zaman? {#decision-guide}

| İhtiyaç / Senaryo | Önerilen Kurulum | Dikkat Edilmesi Gerekenler |
|---|---|---|
| Görsel anlama + çok uzun bağlam (1M), büyük MoE | **DeepSeek-V4-Flash-Vision-Exp** (TP=2) | Topluluk runtime'ı (resmî destek yok); KV 8 GiB ve `max_num_seqs=8` sabit |
| Metin, tool calling, 128K bağlam | **GLM-5.3-Flash** (TP=2) | `--enforce-eager` aktif; reasoning her zaman açık; görsel kule kapalı |
| En yüksek C1 hızı ve yüksek eşzamanlılık | **Qwen3.8-Flash-Next** (TP=2, ref.) | [Qwen3.8-Flash-Next ölçekleme çalışmasındaki]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/' | relative_url }}) kurulum geçerlidir |
| Model tek Thor'a sığıyorsa | **Tek düğüm veya 2 bağımsız replica (DP)** | Ağ gecikmesi olmaz; iki replica 2× toplam throughput verir |
| İki büyük modeli aynı anda sunmak | **Aynı iki düğümde mümkün değil** | Düğüm başına bellek bütçesi tek büyük modele göre sınırlıdır |

### 7.4 Ölçüm Sınırlılıkları {#measurement-limitations}

- Ölçülen kurulumlar modellerin varsayılan spekülatif çözümleme yapılandırmasıyla (`--speculative-config`) çalıştırılmıştır; spekülatif çözümlemenin kapalı olduğu taban performans bu çalışmanın kapsamı dışındadır.
- Her model için tek ölçüm oturumu (10 tur) alınmıştır; uzun süreli yük altında güç/termal throttling izlenmemiştir.
- Prompt seti farklı tokenizer'larda farklı girdi uzunlukları üretmektedir.
- Uzun bağlam (128K–1M), görsel throughput, tool-calling yükü ve PP/EP alternatifleri bu çalışmanın kapsamı dışındadır.
- GLM-5.3-Flash'te API ölçümü (26,62 tok/s) ile laboratuvar ölçümü (29,1–29,9 tok/s) arasındaki farkın bileşen bazlı ayrıştırması yapılmamıştır.

---

## 8. Sorun Giderme: Hata → Çözüm Tablosu {#troubleshooting}

| Belirti / Hata | Neden | Çözüm |
|---|---|---|
| `RuntimeError: Unable to find address for: =mgbe0_0` (Gloo) | `DSV4_SOCKET_IFNAME` doluysa entrypoint `GLOO_SOCKET_IFNAME` önüne `=` ekliyor | `DSV4_SOCKET_IFNAME` boş bırakın; `NCCL_SOCKET_IFNAME` ve `GLOO_SOCKET_IFNAME` değerlerini düz `mgbe0_0` verin (§5.3) |
| Başlatma takılıyor / NCCL yanlış arayüz seçiyor | `NCCL_SOCKET_IFNAME` eksik veya master yönetim IP'sinde | `mgbe0_0` arayüzünü ve `DATA_IP0` adresini kullanın; `ip route get $DATA_IP1` ile doğrulayın |
| DeepSeek API `19038`'de açılıyor, `8000` kapalı | Orijinal entrypoint portu `19038`'e sabitliyor | `--port 8000` içeren entrypoint kopyasını bind-mount edin |
| DeepSeek `max_model_len` / `max_num_seqs` hatası | Runtime doğrulaması değerleri sabitliyor | `1048576` ve `8` değerlerini koruyun |
| `No valid attention backend ... kv_cache_dtype=fp8_ds_mla, use_mla=False` | DFlash2 draft modeli MLA değil | `SPEC_CONFIG` içine `"kv_cache_dtype":"bfloat16"` ekleyin |
| GLM çıktısı bozuk (`####`, `i-i-i` tekrarları) | KDA attention projeksiyonu MXFP8 yüklendi | `patch_attn_bf16.py` yamasını uygulayın (136 modül BF16) |
| `NotImplementedError` (flashinfer_mxfp4) / FlashMLA desteklenmiyor | İmajda `sm_110a` kernel'i yok | Yamalı runtime/imaj kullanın; indirme öncesi `cuobjdump -lelf` kontrolü yapın (§3.2) |
| GLM'de kısa `max_tokens` ile `content` boş | Reasoning her zaman açık; çıktı `reasoning` alanında kesiliyor | Testlerde `max_tokens >= 700` kullanın |
| İlk açılış ~10 dk sürüyor | TileLang/FlashInfer JIT derleme + CUDA Graph yakalama | `docker logs -f` ile izleyin; JIT önbellek dizinlerini bind-mount edin |
| `drop_caches` uzun süre blokluyor | Büyük yazma sonrası kirli sayfa önbelleği | `sync` tamamlanmadan konteyneri başlatmayın |
| Benchmark sonuçları dalgalı / GPU askıda kalıyor | Canlı servis varken paralel GPU/NCCL testi çalıştırılması | Ölçümleri boşta yapın; ağır bellek testlerini servis durdurulmuşken çalıştırın |
| NCCL 5 KB all-reduce ~0,8 ms, TTFT yüksek | Interrupt coalescing uygulanmamış (`512/256`) | `ethtool -c mgbe0_0` → `16/32` ve `thor-mgbe-coalesce.service` durumunu doğrulayın |
| Rank 0 diskinde model için yer yok | Yerel NVMe boş alanı yetersiz | Modeli rank 1'de tutup NFSv3 ile paylaşın (§4.3) |

---

## 9. Sonuç ve Yol Haritası {#conclusion}

### 9.1 Sonuç {#conclusion-summary}

Tek bir Jetson AGX Thor'a sığmayan büyük MoE modelleri, ağ gecikmesi optimize edilmiş (interrupt coalescing 16/32) iki Thor üzerinde **RDMA olmadan saf TP=2 ile** servis edilebilir. DeepSeek-V4-Flash-Vision-Exp (C1 28,75 / C8 toplam 89,92 tok/s) ve GLM-5.3-Flash (C1 26,62 / C8 toplam 63,30 tok/s; lab C8 150,8–159,9 tok/s) kurulumları bunu doğrulamaktadır. Başarıyı belirleyen üç temel unsur **düşük küçük-mesaj gecikmesi**, **SM110'a özel kernel/yama desteği** ve **sıkı bellek bütçesi yönetimidir**.

### 9.2 Önerilen Sonraki Adımlar {#next-steps}

- **GLM-5.3-Flash:** 128K uzun bağlam ölçümü; `--enforce-eager` kaldırılarak CUDA Graph ve `--async-scheduling` testleri.
- **DeepSeek-V4:** C2'deki ITL sıçramasının (32 → 62 ms) kök neden analizi; uzun bağlam (32K–1M) ve görsel throughput ölçümleri.
- **Ortak:** `NCCL_ALGO=Ring` A/B testi; tek düğüme sığan modellerde DP vs TP=2 karşılaştırması; uzun süreli yük altında güç/termal profilleme.

### 9.3 Yeni Model Onboarding Kontrol Listesi {#onboarding-checklist}

1. **Boyut:** Model tek düğüme sığmıyorsa TP=2 seçin (sığıyorsa DP tercih edin).
2. **SM110 Desteği:** İmajda `cuobjdump -lelf` ile `sm_110a` cubin ve MoE backend uyumluluğunu doğrulayın.
3. **Bellek ve Disk:** Ağırlık/rank + KV toplamının 122,8 GiB içinde kaldığını doğrulayın; yerel kopya veya NFSv3 planlayın.
4. **Ağ:** 4 port 25G, MTU 8966, coalescing 16/32 ve ping < 0,15 ms ön koşulunu doğrulayın.
5. **Doğrulama:** `/health`, `/v1/models`, duman testleri ve boşta C1–C8 OpenAI API benchmarkını çalıştırıp `requests.csv` ile arşivleyin.

---

## Ek A — Referans Laboratuvar Değerleri {#appendix-a}

| Değişken / Öğe | Referans Değer |
|---|---|
| `NODE0` (rank 0, API) / `NODE1` (rank 1, headless) | `192.168.1.111` / `192.168.1.110` (`SSH_USER=openzeka`) |
| `mgbe0_0` veri yolu | rank 0: `192.168.10.10/24` · rank 1: `192.168.10.11/24` |
| Coalescing & Servisler | `rx-usecs 16, tx-usecs 32` · `thor-net-tune.service`, `thor-mgbe-coalesce.service` |
| DeepSeek-V4 | İmaj: `deepseek-v4-flash-vision:runtime-0.3.1-arm64` · Port: `29679` · Konteyner: `dsv4-vision` |
| GLM-5.3-Flash | İmaj: `glm53-thor:dev` · Port: `29501` · Konteyner: `glm53` · `MAX_MODEL_LEN=131072` |

## Ek B — Duman Testleri (curl) {#appendix-b}

```bash
# Health and model list
curl -s "http://$NODE0:8000/health" && echo
curl -s "http://$NODE0:8000/v1/models" | python3 -m json.tool

# DeepSeek-V4 — text
curl -s "http://$NODE0:8000/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "model":"DeepSeek-V4-Flash-Vision-Exp",
  "messages":[{"role":"user","content":"18*22 kac?"}],
  "max_tokens":200
}'

# DeepSeek-V4 — vision (data URI)
curl -s "http://$NODE0:8000/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "model":"DeepSeek-V4-Flash-Vision-Exp",
  "messages":[{"role":"user","content":[
    {"type":"text","text":"Gorselde ne yaziyor?"},
    {"type":"image_url","image_url":{"url":"data:image/png;base64,<BASE64>"}}
  ]}],
  "max_tokens":256
}'

# GLM-5.3-Flash — text (max_tokens high because of reasoning)
curl -s "http://$NODE0:8000/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "model":"glm-5.3-flash-dflash2",
  "messages":[{"role":"user","content":"2+2 kac? Turkce kisaca cevapla."}],
  "max_tokens":1024,
  "temperature":0,
  "stream":false
}'
```

## Ek C — Flag ve Ortam Değişkenleri Sözlüğü {#appendix-c}

| Değişken / Flag | Geçerli Yer | Anlamı |
|---|---|---|
| `NCCL_IB_DISABLE=1` | Her iki model | RDMA/IB kapalı; soket taşıması zorunlu |
| `NCCL_SOCKET_IFNAME=mgbe0_0` | Her iki model | NCCL 25G veri yolu arayüzü |
| `GLOO_SOCKET_IFNAME=mgbe0_0` | Her iki model | Gloo kontrol düzlemi arayüzü (`=` öneki olmadan) |
| `NCCL_P2P_DISABLE=1` | Her iki model | Düğümler arası P2P kapalı |
| `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1` | İki model / GLM | Çevrimdışı çalışma |
| `VLLM_KV_CACHE_LAYOUT=BLHNC` | GLM | Hybrid KDA/MLA KV düzeni |
| `VLLM_ENGINE_READY_TIMEOUT_S=3600` | GLM | Uzun açılışlar için zaman aşımı |
| `DSV4_SOCKET_IFNAME` | DeepSeek | **Boş bırakın** (Gloo tuzağı, §5.3) |
| `--tensor-parallel-size 2 --nnodes 2` | vLLM | İki düğümlü saf TP=2 |
| `--distributed-executor-backend mp` | vLLM | Çok süreçli dağıtım |
| `--headless` | vLLM (rank 1) | API açmadan worker olarak katılma |
| `--speculative-config` | vLLM | Kurulumda kullanılan varsayılan draft yapılandırması |
| `--attention-backend` | vLLM | DeepSeek: `FLASHMLA_SPARSE_DSV4`; GLM: `FLASHMLA_SPARSE` |
| `--moe-backend` | vLLM | DeepSeek: `marlin`; GLM: `auto` (FlashInfer CuteDSL NVFP4) |
| `--enforce-eager` | GLM | CUDA Graph kapalı |
| `--language-model-only` | GLM | Görsel kule kapalı |

## Ek D — Kaynaklar ve Veri Haritası {#appendix-d}

**Dış Kaynaklar**
- DeepSeek-V4-Flash-Vision-Exp: https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp
- DeepSeek-V4-Flash-Vision Runtime (topluluk, SM110 yamalı): https://huggingface.co/manateelazycat/DeepSeek-V4-Flash-Vision-Runtime
- FlashMLA: https://github.com/deepseek-ai/FlashMLA
- GLM-5.3-Flash-FP4-Local: https://huggingface.co/nvidia/GLM-5.3-Flash-FP4-Local
- GLM-5.3-Flash DFlash2 draft: https://huggingface.co/incoai/GLM-5.3-Flash-DFlash2
- vLLM PR #66897, #68299, #66882; FlashMLA PR #43; DeepGEMM PR #58
- NVIDIA Jetson Linux Developer Guide (`nvidia,tegra264-mgbe.yaml`)
- LLM Benchmark Tool: https://github.com/openzeka/llm-benchmark

**Proje Veri ve Grafik Dosyaları**
- `papers/jetson-agx-thor-multinode-tp2-inference/assets/make_charts.py` ve `papers/jetson-agx-thor-multinode-tp2-inference/assets/*.png` (4 şekil)
- `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/DeepSeek-V4-Flash-Vision-Exp_results_TP2/`, `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/glm-5.3-flash-dflash2/`, `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/Qwen3.8-Flash-Next-NVFP4-DFlash2-TP2/` (ham CSV/JSON benchmark çıktıları)
