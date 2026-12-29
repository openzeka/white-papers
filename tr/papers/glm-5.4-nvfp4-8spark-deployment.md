---
title: "8× DGX Spark Üzerinde GLM-5.4 754B NVFP4: SM12x Yama Yığını, Humming MoE ve MTP"
parent: White Papers
nav_order: 23
lang: tr
page_id: glm-5.4-nvfp4-8spark-deployment
date: 2026-12-29
card_tag: "LLM Dağıtımı"
description: >-
  GLM-5.4 (754B loop transformer, NVFP4 routed expert'ler) modelinin 8× NVIDIA
  DGX Spark (GB10) üzerinde TP8 dağıtımı: sm12x uyumluluk yamaları, Humming
  W4A16 MoE, MTP k=2, CUDA graph'lar, 262K bağlam ve ölçülen C=1/2/4 performansı.
permalink: /papers/glm-5.4-nvfp4-8spark-deployment/
last_modified_date: 2026-12-29
toc: true
---

> **Yayın tarihi:** Aralık 2026
> **Kapsam:** GLM-5.4 (754B, NVFP4) modelinin 8× NVIDIA DGX Spark (GB10) üzerinde TP8 ile yapılandırılması, başlatılması ve ölçülen performansı.
> **Not:** Benchmark'lar 128 çıktı tokenı ve sıcaklık 0 ile C=4'e kadar ölçülmüştür; uzun bağlam kalitesi ve bu eşzamanlılığın üzerindeki sürdürülebilir davranış bu çalışmanın kapsamı dışındadır.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Test platformu: 8× NVIDIA DGX Spark (GB10) · Model: RadixArk/GLM-5.4-NVFP4 (754B) · Motor: `vllm-glm54:sm12x-p4` içindeki vLLM fork'u · Rapor tarihi: Aralık 2026*

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Özet {#executive-summary}

GLM-5.4, routed expert'leri NVFP4 biçiminde saklanan 754B parametreli bir loop transformer'dır. Rank başına **58.3–58.9 GiB yüklenen ağırlıkla** model tek bir DGX Spark'a sığmaz; bu dağıtım **8 düğümde TP=8** ve düğüm başına bir GPU kullanır. Stok vLLM imajı, özel CUDA işlemleri için `sm_121` cubin'lerini içermez ve birkaç attention yolunu yalnızca SM100 ailesi çekirdeklerine yönlendirir; bu yüzden imaja bir uyumluluk katmanı eklenmiştir. Bu katman, NVFP4 uzmanlar için Humming indexed GEMM, MTP k=2 spekülatif kod çözme ve CUDA graph'larla birlikte cluster'ın modeli 262,144 token'lık bağlam sınırıyla sunmasını sağlar.

| Başlık | Değer |
|---|---|
| Model | `RadixArk/GLM-5.4-NVFP4` (revizyon `846b0582a7c70ddbfc435c6f4a974833139c2c97`) — 754B loop transformer, NVFP4 routed expert'ler |
| Donanım | 8× NVIDIA DGX Spark (GB10, `sm_121`), düğüm başına ~121.69 GiB GPU'ya görünür birleşik bellek |
| Topoloji | TP=8, düğüm başına bir GPU, `mp` (multiprocess) executor, NCCL 2.31.2 |
| Motor | `vllm-glm54:sm12x-p4` imajındaki vLLM fork'u `0.17.2rc1.dev11545+gd523fb57c.d20261224` |
| MoE backend | `--moe-backend humming` → `HummingIndexedExperts [w=float4e2m1, a=none]` (W4A16: FP4 ağırlıklar, BF16 aktivasyonlar) |
| Spekülatif kod çözme | MTP k=2: `--speculative-config '{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}'` |
| KV cache | `fp8_ds_mla`, 28.49 GiB, `max_model_len=262144`, `block_size=64` |
| CUDA graph'lar | Açık (`enforce_eager=false`; breakable CUDA graph'larla `FULL_AND_PIECEWISE`) |
| Başlatma | HTTP 200'e ~500–520 s: imaj doğrulama 35–43 s, model dağıtımı ~90 s, ağırlık yükleme 215–220 s, graph capture ~7 s, engine init ~55 s |
| Ölçüm (128 çıktı tokenı, T=0) | C=1: **19.11 TPS** (20.42 decode TPS) · C=2: **14.98 TPS** (16.11) · C=4: **11.32 TPS** (12.10) |

**Temel bulgular**

- Her rank 282 safetensors shard'ından 58.3–58.9 GiB ağırlık yükler; `gpu_memory_utilization=0.75` ile profillemeden sonra `fp8_ds_mla` KV cache için 28.49 GiB kalır.
- 75 routed-expert katmanının tamamı Humming'in indexed GEMM yolundan çalışır: NVFP4 ağırlıklar Humming düzenine dönüştürülür, aktivasyonlar BF16 kalır.
- Capture-safe fallback'ler CUDA graph'ları açık tutar; MTP k=2 ile C=1/2/4 genelinde ölçülen ortalama kabul uzunluğu 2.43–2.68'dir.
- C=4'te cluster istek başına 11.32 uçtan uca TPS, 869.59 ms ortalama TTFT ve 82.61 ms ortalama ITL sunar; 40/40 istek geçerlidir.

---

## 1. Test Ortamı ve Donanım {#test-environment}

| Bileşen | Özellik |
|---|---|
| Düğümler | 8× NVIDIA DGX Spark (GB10, `sm_121`), düğüm başına ~48 SM |
| GPU'ya görünür bellek | Düğüm başına ~121.69 GiB birleşik bellek, ~273 GB/s bellek bant genişliği |
| Cluster | `spark-lab-8`: head düğümü `192.168.1.153`; worker'lar `147, 148, 157, 158, 161, 162, 166` |
| Ara bağlantı | NVLink yok; TP all-reduce RoCE üzerinden çalışır — rail 1 `192.168.0.x`, rail 2 `192.168.2.x`, yönetim `192.168.1.x` |
| HCA ve MTU | Düğüm başına iki aktif HCA (`rocep1s0f1`, `roceP2p1s0f1`), MTU 9000 |
| Depolama | İmaj ve model önbelleği head düğümündedir; modelin Hugging Face önbelleği ~435 GB'dır ve `sparkrun` tarafından 8 düğüme de dağıtılır |

DGX Spark'lar arasında NVLink olmadığı için her TP8 all-reduce RoCE fabric'inden geçer. Aşağıdaki reçete iletişim ayarlarını en düşük düzeyde tutar: NCCL, RoCEv2'yi dört kanalla kullanır; NVLS ve CUMEM kapalıdır (Bölüm 4).

---

## 2. Model: GLM-5.4 Loop Transformer {#model}

| Özellik | Değer |
|---|---|
| Mimari | `glm_loop` (GLM Loop Transformer), 78 katman + 1 MTP katmanı |
| Gizli boyut | 6144 |
| Attention | 64 head'li MLA; `q_lora_rank=2048`, `kv_lora_rank=512`, `qk_nope=192`, `qk_rope=64`, `qk_head_dim=256`, `v_head_dim=256` |
| MoE | 256 routed expert (top-8) + 1 shared expert; `moe_intermediate_size=2048`; ilk 3 katman dense (`first_k_dense_replace=3`); `intermediate_size=12288` |
| Loop yapısı | `loop_prelude_layers=26`, `loop_layers=28`, `loop_cycles=2`, `loop_coda_layers=24` → 26 + 2×28 + 24 = 106 katman geçişi + 1 MTP = ileri yayılım başına 107; `loop_swa_window=128` |
| Sparse indexer (DSA) | `index_topk=2048`, `index_n_heads=32`, `index_head_dim=128`; `num_nextn_predict_layers=1` (MTP) |
| Sözlük | 154,880 |
| Kuantizasyon | `modelopt_mixed` / `MIXED_PRECISION` |
| Yüklenen ağırlıklar | Rank başına ~58.3–58.9 GiB; 282 safetensors shard'ı; yükleme süresi ~215–220 s |

Kuantizasyon ayrımı dar ve bilinçlidir:

- **Routed expert'ler NVFP4'tür.** Grup boyutu 16, `input_scale_policy` ise `calibrated`'dır; her expert katmanı için `input_scale`, `weight_scale` ve `weight_scale_2` checkpoint içinde bulunur.
- **Geri kalan her şey BF16 kalır.** Attention projeksiyonları, shared expert, indexer, gate ve MTP bloğu, embedding ve `lm_head` kuantize edilmemiştir; checkpoint'in `ignore` listesinde adlandırılırlar.

Loop düzeni, checkpoint 78 katman artı MTP katmanı saklasa bile bir ileri yayılımın neden 107 katman yuvası kapsadığını açıklar. Bu sayı hem başlatma süresi hem de decode gecikmesi için önemlidir.

---

## 3. Yazılım Yığını ve sm12x Uyumluluk Katmanı {#sm12x-layer}

Temel imaj `vllm/vllm-openai:glm54-arm64-cu132`'dir: CUDA 13.2, PyTorch 2.14, FlashInfer 0.7.3 ve Humming 0.1.20 içeren bir vLLM fork'u. `_C` ve `_moe_C` cubin'leri `sm_121` içermez; `flashmla_sparse` ve FA4 gibi yollar SM100 ailesini hedefler. Özel `vllm-glm54:sm12x-p4` imajı, [TheNetEagle/glm54-gb10](https://github.com/TheNetEagle/glm54-gb10) deposundan gelen `sm12x` uyumluluk yamalarını ekler.

### 3.1 Yama seti {#patch-set}

Dockerfile, head düğümünde aşağıdaki tarifle derlenir:

```dockerfile
FROM vllm/vllm-openai:glm54-arm64-cu132
COPY sm12x_sparse_mla.py apply_patch.py /port/
RUN python3 /port/apply_patch.py
```

`apply_patch.py`, imaj derlemesi sırasında `/usr/local/lib/python3.14/dist-packages/vllm/` altına aşağıdaki değişiklikleri uygular. Her biri, GB10'da karşılığı olmayan bir cubin veya çekirdeğin yerine çalışan bir alternatif koyar.

1. **Triton sparse MLA overlay'i:** `sm12x_sparse_mla.py` (`sparse_mla_fwd_sm12x` BF16 ve `fp8_ds_mla` için `sparse_mla_fwd_sm12x_fp8`) `v1/attention/ops/` altına kopyalanır. `flashmla_sparse` backend'i, yetenek ana sürümleri 9, 10 ve 12 (aile 120) için bu Triton yollarına yönlendirilir.
2. **`modelopt_mixed` checkpoint eşlemesi:** RadixArk checkpoint'i kuantize katmanları fiziksel katman adları altında listeler; yama bunları vLLM'in beklediği adlara eşler.
3. **`fp8_ds_mla` KV cache desteği:** `sm12x` üzerinde etkinleştirilir.
4. **CuTe-DSL skinny GEMM devre dışı:** Kuantize olmayan BF16 GEMM'ler cuBLAS'a düşer; çalışma zamanında dar-N durumlarında `linear_backend=flashinfer_cudnn` devralır (Bölüm 4).
5. **IR op önceliği `native` olarak ayarlanır:** `rms_norm` ve `fused_add_rms_norm` gibi işlemler `vllm_c` yerine native implementasyonu kullanır.
6. **Dense-MHA prefill (FA4 CuTe-DSL) devre dışı:** `sm_121` desteği yoktur.
7. **`CustomOp` yönlendirmesi:** `sm12x` üzerinde `SiluAndMul` gibi işlemler native implementasyonlarına gönderilir.
8. **MoE aktivasyonu:** `torch.ops._C.silu_and_mul` yerine native/PyTorch yolu kullanılır.
9. **`merge_attn_states`:** Triton implementasyonu üzerinden çalışır.
10. **`vocab_parallel_embedding`:** Native çalışır; fused `_C` embedding kapalıdır.
11. **`_moe_C` routing/align/sum fallback'leri:** `moe_align_block_size` CUDA-graph-capture-safe olacak şekilde yeniden yazılır; `moe_sum`, `topk_softmax` ve `topk_sigmoid` de fallback alır.
12. **DSA indexer fallback'leri:** `indexer_k_quant_and_cache` ve `cp_gather_indexer_k_quant_cache` Triton kullanır; prefill top-k ve decode top-k `sm12x` üzerinde PyTorch kullanır; `concat_mla_q` fallback alır.
13. **GLM Loop long-prefill warmup:** `sm12x` üzerinde atlanır.

### 3.2 Capture-safe `moe_align_block_size` {#capture-safe-align}

Bir fallback işlem host senkronizasyonuna ihtiyaç duyar veya çıktı boyutunu dinamik olarak ayırırsa CUDA graph capture başarısız olur. `_custom_ops.py` içindeki değiştirme yalnızca statik şekiller kullanır ve host senkronizasyonu yapmaz; `bincount` ve `repeat_interleave` yerine `scatter_add_` ile `searchsorted` gelir:

```python
def moe_align_block_size(
    topk_ids, num_experts, block_size, sorted_token_ids, experts_ids,
    num_tokens_post_pad, expert_map=None, scatter_idx=None,
):
    # CUDA-graph-capture safe: static shapes, no host syncs, no bincount /
    # repeat_interleave (their output sizes or internals need the host).
    flat = topk_ids.reshape(-1).to(torch.int64)
    numel = flat.numel()
    device = flat.device
    E = int(num_experts)
    bs = int(block_size)
    safe = torch.clamp(flat, 0, max(E - 1, 0))
    counts = torch.zeros(E, dtype=torch.int64, device=device)
    counts.scatter_add_(0, safe, torch.ones_like(safe))
    padded = ((counts + bs - 1) // bs) * bs
    counts_pad = padded.to(torch.int64)
    starts = torch.cumsum(counts, 0) - counts
    block_start = torch.cumsum(counts_pad, 0) - counts_pad
    order = torch.argsort(safe, stable=True)
    sorted_exp = safe[order]
    pos = torch.arange(numel, device=device) - starts[sorted_exp]
    dest = block_start[sorted_exp] + pos
    out = torch.full(
        (sorted_token_ids.numel(),), numel,
        dtype=torch.int32, device=device,
    )
    out[dest] = order.to(torch.int32)
    sorted_token_ids.copy_(out)
    # Expert id for each fixed-size output block: first expert whose
    # cumulative padded block count is > block index; -1 past the end.
    total_blocks = padded.sum() // bs
    cum_blocks = torch.cumsum(padded // bs, 0)
    blk = torch.arange(experts_ids.numel(), device=device, dtype=torch.int64)
    exp_idx = torch.searchsorted(cum_blocks, blk, right=True)
    exp_idx = exp_idx.clamp(max=max(E - 1, 0)).to(torch.int32)
    exp_ids = torch.where(
        blk < total_blocks,
        exp_idx,
        torch.full_like(exp_idx, -1),
    )
    if expert_map is not None:
        em = expert_map.to(dtype=torch.int32)
        exp_ids = torch.where(
            exp_ids >= 0,
            em[exp_ids.clamp(min=0)],
            exp_ids,
        )
    experts_ids.copy_(exp_ids)
    num_tokens_post_pad.copy_(
        (total_blocks * bs).to(dtype=num_tokens_post_pad.dtype).reshape(1)
    )
    if scatter_idx is not None:
        scatter_idx.copy_(
            torch.arange(numel, device=device, dtype=scatter_idx.dtype)
            .reshape(scatter_idx.shape)
        )
```

### 3.3 İmajı derleme ve dağıtma {#image-build}

Head düğümünde:

```bash
cd /home/nvidia/glm54-gb10/patch
docker build -t vllm-glm54:sm12x-p4 .
```

İlk koşuda `sparkrun`, imajı OCI relay'i üzerinden 8 düğüme de dağıtır. Sonraki koşular imajı yerelde doğrular (`image already present — verified; 0 B`).

---

## 4. sparkrun Reçetesi ve Bayrak Gerekçeleri {#recipe}

### 4.1 Reçete {#recipe-yaml}

Çalışan reçete `glm-5.4-nvfp4-tp8-fp8kv.yaml` dosyasıdır (head düğümünde: `/home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml`).

```yaml
recipe_version: '1'
model: RadixArk/GLM-5.4-NVFP4
model_revision: 846b0582a7c70ddbfc435c6f4a974833139c2c97
runtime: vllm-distributed
min_nodes: 8
max_nodes: 8
container: vllm-glm54:sm12x-p4
executor_config:
  entrypoint: ""
defaults:
  port: 8000
  host: 0.0.0.0
  tensor_parallel: 8
  gpu_memory_utilization: 0.75
  max_model_len: 262144
  max_num_seqs: 8
  max_num_batched_tokens: 4096
  block_size: 64
  kv_cache_dtype: fp8_ds_mla
  distributed_executor_backend: mp
  moe_backend: humming
  served_model_name: "GLM-5.4-NVFP4 glm-5.4 RadixArk/GLM-5.4-NVFP4"
env:
  VLLM_EXECUTE_MODEL_TIMEOUT_SECONDS: "600"
  VLLM_ENGINE_READY_TIMEOUT_S: "3600"
  HF_HUB_OFFLINE: "1"
  TRANSFORMERS_OFFLINE: "1"
  VLLM_NO_USAGE_STATS: "1"
  PYTHONUNBUFFERED: "1"
  PYTORCH_CUDA_ALLOC_CONF: "expandable_segments:True"
  VLLM_ALLREDUCE_USE_SYMM_MEM: "0"
  VLLM_USE_FUSED_MOE_GROUPED_TOPK: "0"
  TORCH_CUDA_ARCH_LIST: "12.1a"
  FLASHINFER_CUDA_ARCH_LIST: "12.1a"
  FLASHINFER_DISABLE_VERSION_CHECK: "1"
  NCCL_DEBUG: "WARN"
  NCCL_IB_ROCE_VERSION_NUM: "2"
  NCCL_IB_ADDR_FAMILY: "AF_INET"
  NCCL_IB_TC: "106"
  NCCL_NVLS_ENABLE: "0"
  NCCL_MAX_NCHANNELS: "4"
  NCCL_MIN_NCHANNELS: "4"
  NCCL_CUMEM_ENABLE: "0"
  TORCH_NCCL_ASYNC_ERROR_HANDLING: "1"
  OMP_NUM_THREADS: "1"
command: |
  vllm serve {model} \
    --revision {model_revision} \
    --served-model-name {served_model_name} \
    --host {host} --port {port} \
    --tensor-parallel-size {tensor_parallel} \
    --gpu-memory-utilization {gpu_memory_utilization} \
    --max-model-len {max_model_len} \
    --max-num-seqs {max_num_seqs} \
    --max-num-batched-tokens {max_num_batched_tokens} \
    --block-size {block_size} \
    --kv-cache-dtype {kv_cache_dtype} \
    --limit-mm-per-prompt '{{"image":0,"video":0}}' \
    --enable-prefix-caching \
    --enable-chunked-prefill \
    --load-format safetensors \
    --reasoning-parser glm45 \
    --tool-call-parser glm47 \
    --enable-auto-tool-choice \
    --distributed-executor-backend {distributed_executor_backend} \
    --moe-backend {moe_backend} \
    --speculative-config '{{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}}' \
    --no-enable-flashinfer-autotune \
    --no-enable-extensible-kv-cache \
    --kernel-config '{{"enable_cutedsl_warmup":false,"enable_jit_warmup":false,"linear_backend":"flashinfer_cudnn"}}' \
    --seed 42
```

### 4.2 Bayrak gerekçeleri {#flags}

| Ayar | Gerekçe |
|---|---|
| `tensor_parallel: 8`, `mp`, `min/max_nodes: 8` | Model tek düğüme sığmadığı için 8 düğümün her biri TP8'de bir GPU katkısı verir ve multiprocess executor kullanılır. |
| `moe_backend: humming` | NVFP4 routed expert'ler Humming'in indexed GEMM'inden çalışır (`HummingIndexedExperts [w=float4e2m1, a=none]`): FP4 ağırlıklar Humming düzenine dönüştürülür, aktivasyonlar BF16 kalır (W4A16). Humming 0.1.20, GB10 için `Sm121Heuristics` içerir; 75 MoE katmanı indexed GEMM yolunu seçer. |
| `--speculative-config '{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}'` | MTP k=2: draft katmanı (`model.layers.78`, bir BF16 MoE katmanı) `TritonExperts` ile çalışır ve ortalama adım başına 2.43–2.68 token kabul eder; hedef modelin MoE katmanları Humming'de kalır. |
| CUDA graph'lar (bayrak yok → `enforce_eager=false`) | vLLM otomatik olarak `cudagraph_mode=FULL_AND_PIECEWISE` ve `VLLM_USE_BREAKABLE_CUDAGRAPH=1` ayarlarını etkinleştirir. Bunun için capture-safe `moe_align_block_size` fallback'i gereklidir (Bölüm 3.2). |
| `--kernel-config ... "linear_backend":"flashinfer_cudnn"` | Kuantize olmayan BF16 katmanlardaki dar-N GEMM'ler için FlashInfer cuDNN yolunu seçer; `enable_cutedsl_warmup` ve `enable_jit_warmup` değerlerini kapatmak başlatmayı kısaltır. |
| `--no-enable-flashinfer-autotune`, `--no-enable-extensible-kv-cache` | Belirlenimci ve öngörülebilir başlatma için autotune ve deneysel KV cache uzantısı kapatılır. |
| `--kv-cache-dtype fp8_ds_mla`, `block_size: 64`, `max_model_len: 262144` | MLA latent KV cache'ini 8-bit FP8'de saklayarak 262K bağlam uzunluğunu destekler. |
| `gpu_memory_utilization: 0.75` | 91.27 GiB bütçe (`0.75 × 121.69`): ağırlıklar ve non-torch bellek 58.4–58.9 GiB, tepe aktivasyonlar 3.0–3.8 GiB, CUDA graph'lar 0.75–1.4 GiB kullanır ve **KV cache için 28.49 GiB** kalır. |
| `max_num_seqs: 8`, `max_num_batched_tokens: 4096` | Zamanlayıcı sınırları: en fazla 8 eşzamanlı dizi ve zamanlayıcı adımı başına 4,096 token. MTP k=2 ile her aktif dizi, doğrulanan token'ın yanında en fazla iki spekülatif token taşıyabilir. |
| `--max-model-len 262144`, `--enable-prefix-caching`, `--enable-chunked-prefill` | 262K bağlam sınırını ayarlar; prefix önbelleği ve chunked prefill'i etkinleştirir. |
| `--limit-mm-per-prompt '{"image":0,"video":0}'` | Görüntü ve video girdilerini kapatır; bu yalnızca metin sunan bir dağıtımdır. |
| `--reasoning-parser glm45`, `--tool-call-parser glm47`, `--enable-auto-tool-choice` | GLM-5.4 reasoning ve tool-call çıktı biçimlerini ayrıştırır. |
| `env` | GB10'u hedefler (`TORCH_CUDA_ARCH_LIST=12.1a`, `FLASHINFER_CUDA_ARCH_LIST=12.1a`), `expandable_segments`'i açar, çevrimdışı Hugging Face/Transformers bayraklarını ayarlar, NCCL'i dört kanallı RoCEv2 ve CUMEM/NVLS olmadan yapılandırır; `OMP_NUM_THREADS=1` ve 600/3600 s zaman aşımlarını ayarlar. |
| `executor_config.entrypoint: ""` | İmajın varsayılan entrypoint'ini temizler; böylece `sparkrun` serve komutunu doğrudan çalıştırabilir. |
| `served_model_name: "GLM-5.4-NVFP4 glm-5.4 RadixArk/GLM-5.4-NVFP4"` | vLLM API'sinin üç model takma adını da kabul etmesini sağlar. |

---

## 5. Serve Komutu ve Başlatma {#startup}

Render edilmiş serve komutu şöyledir:

```bash
vllm serve /cache/huggingface/hub/models--RadixArk--GLM-5.4-NVFP4/snapshots/846b0582a7c70ddbfc435c6f4a974833139c2c97 \
  --revision 846b0582a7c70ddbfc435c6f4a974833139c2c97 \
  --served-model-name GLM-5.4-NVFP4 glm-5.4 RadixArk/GLM-5.4-NVFP4 \
  --host 0.0.0.0 --port 8000 \
  --tensor-parallel-size 8 \
  --gpu-memory-utilization 0.75 \
  --max-model-len 262144 \
  --max-num-seqs 8 \
  --max-num-batched-tokens 4096 \
  --block-size 64 \
  --kv-cache-dtype fp8_ds_mla \
  --limit-mm-per-prompt '{"image":0,"video":0}' \
  --enable-prefix-caching \
  --enable-chunked-prefill \
  --load-format safetensors \
  --reasoning-parser glm45 \
  --tool-call-parser glm47 \
  --enable-auto-tool-choice \
  --distributed-executor-backend mp \
  --moe-backend humming \
  --speculative-config '{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}' \
  --no-enable-flashinfer-autotune \
  --no-enable-extensible-kv-cache \
  --kernel-config '{"enable_cutedsl_warmup":false,"enable_jit_warmup":false,"linear_backend":"flashinfer_cudnn"}' \
  --seed 42
```

*`sparkrun` bu komuta otomatik olarak `--nnodes 8 --node-rank <0..7> --dist-init-addr 192.168.1.153:25000` parametrelerini ekler.*

### 5.1 Başlatma {#launch}

İmaj ve model hazır olduğunda head düğümünde (`192.168.1.153`) çalıştırılır:

```bash
export PATH=$HOME/.local/bin:$PATH
setsid nohup sparkrun run /home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml \
  --cluster spark-lab-8 --no-auto-detect --trust \
  > /home/nvidia/glm54-run.log 2>&1 < /dev/null &
```

`sparkrun` imajı OCI relay'i üzerinden doğrular ve dağıtır, modeli 8 düğüme dağıtıp Hugging Face önbelleğini kontrol eder, 8 düğümde konteynerleri başlatır (`sparkrun_<job>_node_0..7`, imaj `vllm-glm54:sm12x-p4`), serve komutunu head düğümünde çalıştırır ve bir readiness probe gerçekleştirir.

### 5.2 Başlatma zaman çizelgesi {#startup-timeline}

| Adım | Süre |
|---|---|
| İmaj doğrulama / dağıtım | ~35–43 s (imaj mevcutsa 0 B) |
| Model dağıtımı | ~90 s |
| Ağırlık yükleme (282 shard, rank başına 58.3–58.9 GiB) | ~215–220 s |
| CUDA graph capture | ~7 s (pool ~1.39 GiB) |
| Engine init (profile + KV + warmup) | ~55 s |
| **Toplam (HTTP 200 endpoint)** | **~500–520 s** |

### 5.3 Doğrulama ve operasyon {#verification}

```bash
curl -s http://192.168.1.153:8000/v1/models
# -> ["GLM-5.4-NVFP4", "glm-5.4", "RadixArk/GLM-5.4-NVFP4"]

curl -s http://192.168.1.153:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"GLM-5.4-NVFP4",
       "messages":[{"role":"user","content":"What is 17*23? Reply with the number only."}],
       "max_tokens":2048,"temperature":0}'
# -> content: "391" (12 tokens, ~1.3 s)
```

```bash
sparkrun status                     # job and node status
sparkrun stop <job_id>

# Follow the serve log inside the head container:
docker exec sparkrun_<job_id>_node_0 tail -f /tmp/sparkrun_serve.log
```

### 5.4 API notları {#api-notes}

- Model her zaman reasoning üretir; istemciler `max_tokens >= 2048` değerine izin vermelidir.
- Bu vLLM derlemesinde streaming yanıtları reasoning metnini `delta.reasoning` alanında taşır.
- `GET /health` `200 OK` döndürür; `GET /v1/models` üç model takma adını döndürür.
- `sparkrun` readiness probe'u, boşlukla ayrılmış takma ad dizesini tek bir model adı gibi sorgulayıp 404 aldığı için `endpoint did not become ready` raporlayabilir. Sunucu yine de sağlıklıdır; `/v1/models` ile doğrulayın.

---

## 6. Benchmark Yöntemi ve Sonuçları {#benchmarks}

### 6.1 Yöntem {#methodology}

Ölçümler, OpenAI uyumlu endpoint'e karşı streaming SSE kullanılarak [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) ile alındı. Her istek `seed=0` ve sıcaklık 0 ile 128 çıktı tokenı üretti (`force_output_length=true`); bir warmup'ın ardından 10 ölçüm turu yapıldı (C=1: 10 istek, C=2: 20 istek, C=4: 40 istek). Metrikler uçtan ucadır (koşu kimliği `9671fb`).

### 6.2 Sonuçlar {#results}

| Metrik | C=1 | C=2 | C=4 |
|---|---|---|---|
| **TPS — ortalama (p50 / p90)** (token/s, uçtan uca) | **19.11** (19.07 / 19.90) | **14.98** (14.95 / 15.78) | **11.32** (11.45 / 12.29) |
| **Decode TPS — ortalama** (token/s) | **20.42** | **16.11** | **12.10** |
| **ITL — ortalama (p50 / p90)** (ms) | 48.98 (49.03 / 51.26) | 62.08 (62.17 / 64.97) | 82.61 (81.80 / 90.48) |
| **TTFT — ortalama (p50 / p90)** (ms) | 487.49 (482.75 / 531.64) | 673.98 (668.94 / 719.13) | 869.59 (838.52 / 1008.28) |
| **Gecikme — ortalama (p50 / p90)** (s) | 6.71 (6.71 / 6.93) | 8.56 (8.56 / 8.94) | 11.36 (11.18 / 12.36) |
| **Verim** (RPS) | 0.15 | 0.12 | 0.09 |
| **Geçerli istek (hata oranı)** | 10/10 (0.00%) | 20/20 (0.00%) | 40/40 (0.00%) |

MTP kabulü: serve loglarında bildirilen ortalama kabul uzunluğu üç eşzamanlılık düzeyinde de **2.43–2.68**'dir.

![Eşzamanlılık düzeylerine göre uçtan uca ve decode TPS]({{ '/papers/glm-5.4-nvfp4-8spark-deployment/glm-5.4-tps-vs-concurrency.png' | relative_url }})

*Şekil 1 — C=1, 2 ve 4'te ortalama uçtan uca TPS ve decode TPS (değerler yukarıdaki tablodan).*

![Eşzamanlılık düzeylerine göre ortalama TTFT ve ITL]({{ '/papers/glm-5.4-nvfp4-8spark-deployment/glm-5.4-ttft-itl-vs-concurrency.png' | relative_url }})

*Şekil 2 — C=1, 2 ve 4'te ortalama TTFT ve ITL (değerler yukarıdaki tablodan).*

### 6.3 Sayıları okumak {#reading-numbers}

İstek başına uçtan uca hız C=1'de 19.11 TPS'den C=4'te 11.32 TPS'ye düşerken ortalama TTFT 487.49 ms'den 869.59 ms'ye, ortalama ITL de 48.98 ms'den 82.61 ms'ye çıkar. Uçtan uca değer ilk token beklemesini ve token'lar arası boşlukları içerdiği için decode TPS uçtan uca TPS'nin biraz üzerinde kalır. Her düzeyde tüm istekler başarıyla tamamlandı.

---

## 7. Denenen Alternatifler ve Dersler {#alternatives}

Humming, CUDA graph'lar ve MTP k=2 üzerinde karar kılınmadan önce aynı cluster'da birkaç başka yapılandırma denendi. Aşağıdaki sonuçlar aynı test kampanyasının önceki koşularıdır ve Bölüm 6'daki nihai tabloyla doğrudan karşılaştırılamaz.

### 7.1 Neler denendi {#alternatives-tried}

| Yapılandırma | Sonuç |
|---|---|
| İlk kurulum: `--moe-backend emulation`, `--enforce-eager`, MTP kapalı | Doğru çıktı, henüz performans ölçümü yok |
| CUDA graph'lar açık + MTP k=2, ilk deneme | Graph capture `moe_align_block_size` içinde başarısız oldu çünkü fallback `bincount` kullanıyordu; Bölüm 3.2'deki capture-safe yeniden yazım bunu düzeltti |
| Ayarlanmış emulation config + `linear_backend=flashinfer_cudnn` | 128 giriş/128 çıkış karşılaştırmasında emulation tabanına göre yaklaşık +%1 |
| `--moe-backend humming` (indexed GEMM) | 128 giriş/128 çıkışlı A/B koşusunda kullanıcı başına uçtan uca TPS emulation'a göre C=1'de +%12.8, C=2'de +%20.4; doğruluk teyit edildi |
| `moe_backend=flashinfer_b12x`, `gpu_memory_utilization=0.75` | Init sırasında başarısız: 262K bağlam 13.79 GiB KV cache istedi, yalnızca 4.14 GiB vardı; backend ~24.5 GiB ek GPU belleği kullandı |
| `flashinfer_b12x`, `gpu_memory_utilization=0.88` | Açıldı ve HTTP 200 verdi, ancak çıktı bozuktu (`"1 1 1 …"`); 3.00 ortalama kabul uzunluğu sahteydi ve yapılandırma reddedildi |
| `VLLM_HUMMING_MOE_GEMM_TYPE=grouped` | sm121'de `cuModuleLoadData: CUDA_ERROR_ILLEGAL_INSTRUCTION`; indexed GEMM kullanılmalıdır |
| MTP k=3 | Emulation karşılaştırmasında C=1'de k=2'den yavaş (16.40 vs 16.92 TPS) |
| `max_num_batched_tokens=8192` | Warmup/profiling dummy koşusu 33 dakikadan uzun süre takıldı (4096'da yaklaşık 55 s); 4096'da kalındı |
| SGLang imajı `lmsysorg/sglang:glm-5.4` | sm121 attention backend'i yok: `trtllm` DSA mimariyi reddediyor, `flashmla_sparse` SM90a/SM100f istiyor ve `flashinfer_sparse_mla` yalnızca GLM-5.3 mimarisini hedefliyor |

### 7.2 Dersler {#lessons}

- **Doğruluk hızdan önce gelir.** `flashinfer_b12x` yolu daha yüksek bellek ayarında açıldı ama kullanılamaz çıktı üretti; ayarlanmak yerine bırakıldı.
- **Fallback çekirdekleri capture-safe olmalıdır.** CUDA graph capture, zararsız görünen bir host senkronizasyonunu başlatma hatasına dönüştürür. Statik şekiller ve yerinde çıktı kopyaları graph'ları açık tutar.
- **262K bağlamda bellek payı katı bir kısıttır.** Yaklaşık 24.5 GiB ek backend çalışma alanı, `gpu_memory_utilization=0.75` ile 13.79 GiB'lık KV gereksinimine çok az yer bırakır.
- **Zamanlayıcı bütçesini 4,096'da tutun.** `max_num_batched_tokens` değerini 8,192'ye çıkarmak profiling koşusunun takılmasına neden oldu; varsayılan başlatmayı öngörülebilir tuttu.

---

## 8. Sınırlar ve Tekrarlanabilirlik {#limitations}

Benchmark çıktı uzunluğunu 128 token'da sabitler ve C=1, C=2 ile C=4'ü ölçer. Uzun bağlam geri çağırma kalitesini, reasoning veya tool-calling görevlerindeki doğruluğu, C=4 üzerindeki verimi ya da güç verimliliğini ortaya koymaz. Model yalnızca metin endpoint'i olarak kullanıldı; reçetede görüntü girdileri kapalıdır.

Performans; tam model revizyonuna, imaja, düğüm sayısına ve yukarıdaki NCCL/RoCE ayarlarına bağlıdır. Sonucu tekrarlamak için aynı imaj etiketini ve model revizyonunu kullanın, ardından benchmark'tan önce üç model takma adını, bir reasoning yanıtını ve serve logundaki KV cache boyutunu doğrulayın.

### 8.1 Head düğümündeki dosyalar ve yollar {#revisions-paths}

| Yol | İçerik |
|---|---|
| `/home/nvidia/glm54-gb10/patch/` | Derleme bağlamı: `Dockerfile`, `apply_patch.py`, `sm12x_sparse_mla.py` ve ayarlanmış MoE yapılandırması |
| `/home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml` | `sparkrun` reçetesi |
| `/home/nvidia/glm54-run*.log` | `sparkrun` koşu logları |
| `/cache/huggingface/hub/models--RadixArk--GLM-5.4-NVFP4/snapshots/846b0582a7c70ddbfc435c6f4a974833139c2c97` | Konteyner içindeki model anlık görüntüsü |

---

## 9. Kaynaklar {#references}

- Model: [RadixArk/GLM-5.4-NVFP4](https://huggingface.co/RadixArk/GLM-5.4-NVFP4), revizyon `846b0582a7c70ddbfc435c6f4a974833139c2c97`
- `sm12x` uyumluluk yaması kaynağı: [TheNetEagle/glm54-gb10](https://github.com/TheNetEagle/glm54-gb10)
- Temel imaj: `vllm/vllm-openai:glm54-arm64-cu132` (Docker Hub)
- Benchmark aracı: [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark)
