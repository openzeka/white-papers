---
title: "GLM-5.4 754B NVFP4 op 8× DGX Spark: SM12x-patchstack, Humming MoE en MTP"
parent: White Papers
nav_order: 23
lang: nl
page_id: glm-5.4-nvfp4-8spark-deployment
date: 2026-12-29
card_tag: "LLM-deployment"
description: >-
  Deployment van GLM-5.4 (754B loop-transformer, NVFP4 routed experts) op 8× NVIDIA
  DGX Spark (GB10) met TP8: sm12x-compatibiliteitspatches, Humming W4A16 MoE,
  MTP k=2, CUDA-graphs, 262K-context en gemeten C=1/2/4-prestaties.
permalink: /papers/glm-5.4-nvfp4-8spark-deployment/
last_modified_date: 2026-12-29
toc: true
---

> **Publicatiedatum:** december 2026
> **Reikwijdte:** Configuratie, opstart en gemeten prestaties van GLM-5.4 (754B, NVFP4) op 8× NVIDIA DGX Spark (GB10) met TP8.
> **Opmerking:** De benchmarks gebruiken 128 uitvoertokens bij temperatuur 0 tot C=4; langcontextkwaliteit en aanhoudend gedrag boven die gelijktijdigheid vallen buiten deze studie.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Testplatform: 8× NVIDIA DGX Spark (GB10) · Model: RadixArk/GLM-5.4-NVFP4 (754B) · Engine: vLLM-fork in `vllm-glm54:sm12x-p4` · Rapportdatum: december 2026*

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Managementsamenvatting {#executive-summary}

GLM-5.4 is een loop-transformer met 754B parameters waarvan de routed experts in NVFP4 zijn opgeslagen. Met **58.3–58.9 GiB geladen gewicht per rank** past het model niet op één DGX Spark; deze deployment gebruikt **8 nodes op TP=8**, met één GPU per node. De standaard vLLM-image bevat geen `sm_121`-cubins voor de aangepaste CUDA-bewerkingen en leidt verschillende attentionpaden alleen naar SM100-familiekernels, daarom wordt een compatibiliteitslaag in de image gebouwd. Met die laag, Humming indexed GEMM voor de NVFP4-experts, MTP k=2 speculatieve decodering en CUDA-graphs serveert de cluster het model met een contextlimiet van 262,144 tokens.

| Onderdeel | Waarde |
|---|---|
| Model | `RadixArk/GLM-5.4-NVFP4` (revisie `846b0582a7c70ddbfc435c6f4a974833139c2c97`) — 754B loop-transformer, NVFP4 routed experts |
| Hardware | 8× NVIDIA DGX Spark (GB10, `sm_121`), ~121.69 GiB voor de GPU zichtbaar unified memory per node |
| Topologie | TP=8, één GPU per node, `mp` (multiprocess) executor, NCCL 2.31.2 |
| Engine | vLLM-fork `0.17.2rc1.dev11545+gd523fb57c.d20261224` in image `vllm-glm54:sm12x-p4` |
| MoE-backend | `--moe-backend humming` → `HummingIndexedExperts [w=float4e2m1, a=none]` (W4A16: FP4-gewichten, BF16-activaties) |
| Speculatieve decodering | MTP k=2: `--speculative-config '{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}'` |
| KV-cache | `fp8_ds_mla`, 28.49 GiB, `max_model_len=262144`, `block_size=64` |
| CUDA-graphs | Ingeschakeld (`enforce_eager=false`; `FULL_AND_PIECEWISE` met breakable CUDA-graphs) |
| Opstart | ~500–520 s tot HTTP 200: imageverificatie 35–43 s, modelverspreiding ~90 s, gewichten laden 215–220 s, graph capture ~7 s, engine-init ~55 s |
| Gemeten (128 uitvoertokens, T=0) | C=1: **19.11 TPS** (20.42 decode-TPS) · C=2: **14.98 TPS** (16.11) · C=4: **11.32 TPS** (12.10) |

**Belangrijkste bevindingen**

- Elke rank laadt 58.3–58.9 GiB gewichten uit 282 safetensors-shards; na profilering bij `gpu_memory_utilization=0.75` blijft 28.49 GiB over voor de `fp8_ds_mla` KV-cache.
- Alle 75 routed-expertlagen lopen via het indexed-GEMM-pad van Humming: NVFP4-gewichten worden naar de Humming-indeling omgezet en activaties blijven BF16.
- De capture-safe fallbacks houden CUDA-graphs ingeschakeld; met MTP k=2 is de gemeten gemiddelde acceptatielengte 2.43–2.68 over C=1/2/4.
- Bij C=4 levert de cluster 11.32 end-to-end TPS per verzoek, 869.59 ms gemiddelde TTFT en 82.61 ms gemiddelde ITL, met 40/40 geldige verzoeken.

---

## 1. Testomgeving en hardware {#test-environment}

| Onderdeel | Specificatie |
|---|---|
| Nodes | 8× NVIDIA DGX Spark (GB10, `sm_121`), ~48 SM's per node |
| Voor de GPU zichtbaar geheugen | ~121.69 GiB unified memory per node, ~273 GB/s geheugenbandbreedte |
| Cluster | `spark-lab-8`: head-node `192.168.1.153`; workers `147, 148, 157, 158, 161, 162, 166` |
| Interconnectie | Geen NVLink; TP-all-reduce loopt over RoCE — rail 1 `192.168.0.x`, rail 2 `192.168.2.x`, management `192.168.1.x` |
| HCA's en MTU | Twee actieve HCA's per node (`rocep1s0f1`, `roceP2p1s0f1`), MTU 9000 |
| Opslag | Image- en modelcache op de head-node; de Hugging Face-cache van het model is ~435 GB en wordt door `sparkrun` naar alle 8 nodes verspreid |

Omdat er tussen DGX Sparks geen NVLink is, loopt elke TP8-all-reduce over de RoCE-fabric. Het recipe hieronder houdt de communicatie-instellingen minimaal: NCCL gebruikt RoCEv2 met vier kanalen, terwijl NVLS en CUMEM zijn uitgeschakeld (sectie 4).

---

## 2. Model: GLM-5.4 loop-transformer {#model}

| Eigenschap | Waarde |
|---|---|
| Architectuur | `glm_loop` (GLM Loop Transformer), 78 lagen + 1 MTP-laag |
| Verborgen dimensie | 6144 |
| Attention | MLA met 64 heads; `q_lora_rank=2048`, `kv_lora_rank=512`, `qk_nope=192`, `qk_rope=64`, `qk_head_dim=256`, `v_head_dim=256` |
| MoE | 256 routed experts (top-8) + 1 shared expert; `moe_intermediate_size=2048`; eerste 3 lagen dense (`first_k_dense_replace=3`); `intermediate_size=12288` |
| Loopstructuur | `loop_prelude_layers=26`, `loop_layers=28`, `loop_cycles=2`, `loop_coda_layers=24` → 26 + 2×28 + 24 = 106 laagpassages + 1 MTP = 107 per forward pass; `loop_swa_window=128` |
| Sparse indexer (DSA) | `index_topk=2048`, `index_n_heads=32`, `index_head_dim=128`; `num_nextn_predict_layers=1` (MTP) |
| Vocabulaire | 154,880 |
| Kwantisatie | `modelopt_mixed` / `MIXED_PRECISION` |
| Geladen gewichten | ~58.3–58.9 GiB per rank; 282 safetensors-shards; laadtijd ~215–220 s |

De kwantisatieverdeling is smal en bewust gekozen:

- **Routed experts zijn NVFP4.** De groepsgrootte is 16 en `input_scale_policy` is `calibrated`; `input_scale`, `weight_scale` en `weight_scale_2` staan voor elke expertlaag in de checkpoint.
- **Al het overige blijft BF16.** Attentieprojecties, de shared expert, de indexer, de gate- en MTP-blokken, de embedding en `lm_head` zijn niet gekwantiseerd; ze staan in de `ignore`-lijst van de checkpoint.

De loopindeling verklaart waarom één forward pass 107 laagposities beslaat, hoewel de checkpoint 78 lagen plus de MTP-laag opslaat. Dat aantal is bepalend voor zowel de opstarttijd als de decodelatentie.

---

## 3. Softwarestack en de sm12x-compatibiliteitslaag {#sm12x-layer}

De basisimage is `vllm/vllm-openai:glm54-arm64-cu132`: een vLLM-fork met CUDA 13.2, PyTorch 2.14, FlashInfer 0.7.3 en Humming 0.1.20. De `_C`- en `_moe_C`-cubins bevatten geen `sm_121`, en paden als `flashmla_sparse` en FA4 richten zich op de SM100-familie. De aangepaste image `vllm-glm54:sm12x-p4` voegt de `sm12x`-compatibiliteitspatches van [TheNetEagle/glm54-gb10](https://github.com/TheNetEagle/glm54-gb10) toe.

### 3.1 Patchset {#patch-set}

De Dockerfile wordt op de head-node met het volgende recipe gebouwd:

```dockerfile
FROM vllm/vllm-openai:glm54-arm64-cu132
COPY sm12x_sparse_mla.py apply_patch.py /port/
RUN python3 /port/apply_patch.py
```

`apply_patch.py` past tijdens de imagebuild de volgende wijzigingen toe onder `/usr/local/lib/python3.14/dist-packages/vllm/`. Elke wijziging vervangt een cubin of kernel zonder GB10-tegenhanger door een werkend alternatief.

1. **Triton sparse-MLA-overlay:** `sm12x_sparse_mla.py` (`sparse_mla_fwd_sm12x` BF16 en `sparse_mla_fwd_sm12x_fp8` voor `fp8_ds_mla`) wordt onder `v1/attention/ops/` gekopieerd. De `flashmla_sparse`-backend wordt voor capability-majorversies 9, 10 en 12 (familie 120) naar deze Triton-paden geleid.
2. **`modelopt_mixed`-checkpointmapping:** de RadixArk-checkpoint vermeldt gekwantiseerde lagen onder fysieke laagnamen; de patch mapt ze naar de namen die vLLM verwacht.
3. **`fp8_ds_mla`-KV-cacheondersteuning:** ingeschakeld op `sm12x`.
4. **CuTe-DSL skinny GEMM uitgeschakeld:** niet-gekwantiseerde BF16-GEMM's vallen terug op cuBLAS; tijdens runtime neemt `linear_backend=flashinfer_cudnn` smalle-N-gevallen over (sectie 4).
5. **IR-op-prioriteit op `native`:** bewerkingen zoals `rms_norm` en `fused_add_rms_norm` gebruiken de native implementatie in plaats van `vllm_c`.
6. **Dense-MHA-prefill (FA4 CuTe-DSL) uitgeschakeld:** geen `sm_121`-ondersteuning.
7. **`CustomOp`-routering:** op `sm12x` gaan bewerkingen zoals `SiluAndMul` naar hun native implementaties.
8. **MoE-activatie:** het native/PyTorch-pad vervangt `torch.ops._C.silu_and_mul`.
9. **`merge_attn_states`:** draait via de Triton-implementatie.
10. **`vocab_parallel_embedding`:** draait native; de fused `_C`-embedding is uitgeschakeld.
11. **`_moe_C`-routing/align/sum-fallbacks:** `moe_align_block_size` is herschreven zodat het CUDA-graph-capture-safe is; `moe_sum`, `topk_softmax` en `topk_sigmoid` krijgen ook fallbacks.
12. **DSA-indexer-fallbacks:** `indexer_k_quant_and_cache` en `cp_gather_indexer_k_quant_cache` gebruiken Triton; prefill-top-k en decode-top-k gebruiken PyTorch op `sm12x`; `concat_mla_q` krijgt een fallback.
13. **GLM Loop long-prefill-warmup:** overgeslagen op `sm12x`.

### 3.2 Capture-safe `moe_align_block_size` {#capture-safe-align}

CUDA-graph-capture mislukt als een fallbackbewerking een hostsynchronisatie nodig heeft of een dynamische uitvoergrootte toewijst. De vervanging in `_custom_ops.py` gebruikt alleen statische vormen en geen hostsynchronisaties, met `scatter_add_` en `searchsorted` in plaats van `bincount` en `repeat_interleave`:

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

### 3.3 De image bouwen en verspreiden {#image-build}

Op de head-node:

```bash
cd /home/nvidia/glm54-gb10/patch
docker build -t vllm-glm54:sm12x-p4 .
```

Bij de eerste run verspreidt `sparkrun` de image via zijn OCI-relay naar alle 8 nodes. Latere runs verifiëren de image lokaal (`image already present — verified; 0 B`).

---

## 4. sparkrun-recipe en onderbouwing van de vlaggen {#recipe}

### 4.1 Recipe {#recipe-yaml}

Het werkende recipe is `glm-5.4-nvfp4-tp8-fp8kv.yaml` (op de head-node: `/home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml`).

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

### 4.2 Onderbouwing van de vlaggen {#flags}

| Instelling | Onderbouwing |
|---|---|
| `tensor_parallel: 8`, `mp`, `min/max_nodes: 8` | Het model past niet op één node, dus elk van de 8 nodes levert één GPU op TP8 met de multiprocess-executor. |
| `moe_backend: humming` | NVFP4 routed experts draaien via Humming's indexed GEMM (`HummingIndexedExperts [w=float4e2m1, a=none]`): FP4-gewichten worden naar de Humming-indeling omgezet en activaties blijven BF16 (W4A16). Humming 0.1.20 bevat `Sm121Heuristics` voor GB10; 75 MoE-lagen kiezen het indexed-GEMM-pad. |
| `--speculative-config '{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}'` | MTP k=2: de draftlaag (`model.layers.78`, een BF16 MoE-laag) draait met `TritonExperts` en accepteert gemiddeld 2.43–2.68 tokens per stap, terwijl de MoE-lagen van het doelmodel op Humming blijven. |
| CUDA-graphs (geen vlag → `enforce_eager=false`) | vLLM schakelt automatisch `cudagraph_mode=FULL_AND_PIECEWISE` en `VLLM_USE_BREAKABLE_CUDAGRAPH=1` in. Hiervoor is de capture-safe `moe_align_block_size`-fallback nodig (sectie 3.2). |
| `--kernel-config ... "linear_backend":"flashinfer_cudnn"` | Kiest het FlashInfer-cuDNN-pad voor smalle-N-GEMM's in niet-gekwantiseerde BF16-lagen; `enable_cutedsl_warmup` en `enable_jit_warmup` uitzetten verkort de opstart. |
| `--no-enable-flashinfer-autotune`, `--no-enable-extensible-kv-cache` | Autotuning en de experimentele KV-cache-uitbreiding zijn uitgeschakeld voor een deterministische, voorspelbare opstart. |
| `--kv-cache-dtype fp8_ds_mla`, `block_size: 64`, `max_model_len: 262144` | Slaat de MLA-latente KV-cache op in 8-bits FP8 en ondersteunt zo de contextlengte van 262K. |
| `gpu_memory_utilization: 0.75` | Budget van 91.27 GiB (`0.75 × 121.69`): gewichten en non-torch-geheugen gebruiken 58.4–58.9 GiB, piekactivaties 3.0–3.8 GiB, CUDA-graphs 0.75–1.4 GiB, waardoor **28.49 GiB voor de KV-cache** overblijft. |
| `max_num_seqs: 8`, `max_num_batched_tokens: 4096` | Schedulergrenzen: maximaal 8 gelijktijdige sequenties en 4,096 tokens per schedulerstap. Met MTP k=2 kan elke actieve sequentie naast het geverifieerde token maximaal twee speculatieve tokens meedragen. |
| `--max-model-len 262144`, `--enable-prefix-caching`, `--enable-chunked-prefill` | Stelt de 262K-contextlimiet in en schakelt prefix-caching en chunked prefill in. |
| `--limit-mm-per-prompt '{"image":0,"video":0}'` | Schakelt beeld- en video-invoer uit; dit is een tekst-only deployment. |
| `--reasoning-parser glm45`, `--tool-call-parser glm47`, `--enable-auto-tool-choice` | Parseert de reasoning- en tool-call-uitvoerformaten van GLM-5.4. |
| `env` | Richt zich op GB10 (`TORCH_CUDA_ARCH_LIST=12.1a`, `FLASHINFER_CUDA_ARCH_LIST=12.1a`), schakelt `expandable_segments` in, zet offline Hugging Face/Transformers-vlaggen, configureert NCCL voor RoCEv2 met vier kanalen en zonder CUMEM/NVLS, en zet `OMP_NUM_THREADS=1` en de time-outs van 600/3600 s. |
| `executor_config.entrypoint: ""` | Wist de standaard-entrypoint van de image zodat `sparkrun` het serve-commando direct kan uitvoeren. |
| `served_model_name: "GLM-5.4-NVFP4 glm-5.4 RadixArk/GLM-5.4-NVFP4"` | Zorgt ervoor dat de vLLM-API alle drie de modelaliassen accepteert. |

---

## 5. Serve-commando en opstart {#startup}

Het gerenderde serve-commando is:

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

*`sparkrun` voegt automatisch `--nnodes 8 --node-rank <0..7> --dist-init-addr 192.168.1.153:25000` aan dit commando toe.*

### 5.1 Starten {#launch}

Als de image en het model klaar zijn, voert u op de head-node (`192.168.1.153`) uit:

```bash
export PATH=$HOME/.local/bin:$PATH
setsid nohup sparkrun run /home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml \
  --cluster spark-lab-8 --no-auto-detect --trust \
  > /home/nvidia/glm54-run.log 2>&1 < /dev/null &
```

`sparkrun` verifieert en verspreidt de image via zijn OCI-relay, verspreidt het model naar de 8 nodes en controleert de Hugging Face-cache, start de containers op alle 8 nodes (`sparkrun_<job>_node_0..7`, image `vllm-glm54:sm12x-p4`), voert het serve-commando op de head-node uit en doet een readiness-probe.

### 5.2 Tijdlijn van de opstart {#startup-timeline}

| Stap | Duur |
|---|---|
| Imageverificatie / -verspreiding | ~35–43 s (0 B als de image aanwezig is) |
| Modelverspreiding | ~90 s |
| Gewichten laden (282 shards, 58.3–58.9 GiB per rank) | ~215–220 s |
| CUDA-graph-capture | ~7 s (pool ~1.39 GiB) |
| Engine-init (profiel + KV + warmup) | ~55 s |
| **Totaal (HTTP 200-endpoint)** | **~500–520 s** |

### 5.3 Verificatie en beheer {#verification}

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

### 5.4 API-opmerkingen {#api-notes}

- Het model produceert altijd reasoning; clients moeten `max_tokens >= 2048` toestaan.
- In deze vLLM-build staat reasoningtekst in streaming-antwoorden in `delta.reasoning`.
- `GET /health` geeft `200 OK`; `GET /v1/models` geeft de drie modelaliassen terug.
- De readiness-probe van `sparkrun` kan `endpoint did not become ready` melden omdat hij de met spaties gescheiden aliasstring als één modelnaam opvraagt en een 404 krijgt. De server is nog steeds gezond; controleer dit met `/v1/models`.

---

## 6. Benchmarkmethodologie en resultaten {#benchmarks}

### 6.1 Methodologie {#methodology}

De metingen zijn uitgevoerd met de [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) tegen het OpenAI-compatibele endpoint, met streaming SSE. Elk verzoek genereerde 128 uitvoertokens (`force_output_length=true`) met `seed=0` en temperatuur 0; na een warmup volgden 10 meetronden (C=1: 10 verzoeken, C=2: 20 verzoeken, C=4: 40 verzoeken). De metrieken zijn end-to-end (run-ID `9671fb`).

### 6.2 Resultaten {#results}

| Metriek | C=1 | C=2 | C=4 |
|---|---|---|---|
| **TPS — gemiddelde (p50 / p90)** (tokens/s, end-to-end) | **19.11** (19.07 / 19.90) | **14.98** (14.95 / 15.78) | **11.32** (11.45 / 12.29) |
| **Decode-TPS — gemiddelde** (tokens/s) | **20.42** | **16.11** | **12.10** |
| **ITL — gemiddelde (p50 / p90)** (ms) | 48.98 (49.03 / 51.26) | 62.08 (62.17 / 64.97) | 82.61 (81.80 / 90.48) |
| **TTFT — gemiddelde (p50 / p90)** (ms) | 487.49 (482.75 / 531.64) | 673.98 (668.94 / 719.13) | 869.59 (838.52 / 1008.28) |
| **Latentie — gemiddelde (p50 / p90)** (s) | 6.71 (6.71 / 6.93) | 8.56 (8.56 / 8.94) | 11.36 (11.18 / 12.36) |
| **Doorvoer** (RPS) | 0.15 | 0.12 | 0.09 |
| **Geldige verzoeken (foutpercentage)** | 10/10 (0.00%) | 20/20 (0.00%) | 40/40 (0.00%) |

MTP-acceptatie: de gemiddelde acceptatielengte in de serve-logs is **2.43–2.68** over de drie gelijktijdigheidsniveaus.

![End-to-end en decode-TPS per gelijktijdigheidsniveau]({{ '/papers/glm-5.4-nvfp4-8spark-deployment/glm-5.4-tps-vs-concurrency.png' | relative_url }})

*Figuur 1 — Gemiddelde end-to-end TPS en decode-TPS bij C=1, 2 en 4 (waarden uit de tabel hierboven).*

![Gemiddelde TTFT en ITL per gelijktijdigheidsniveau]({{ '/papers/glm-5.4-nvfp4-8spark-deployment/glm-5.4-ttft-itl-vs-concurrency.png' | relative_url }})

*Figuur 2 — Gemiddelde TTFT en ITL bij C=1, 2 en 4 (waarden uit de tabel hierboven).*

### 6.3 De cijfers lezen {#reading-numbers}

De end-to-end snelheid per verzoek daalt van 19.11 TPS bij C=1 naar 11.32 TPS bij C=4, terwijl de gemiddelde TTFT stijgt van 487.49 ms naar 869.59 ms en de gemiddelde ITL van 48.98 ms naar 82.61 ms. Decode-TPS blijft iets boven end-to-end TPS omdat de end-to-end waarde de wachttijd op het eerste token en de tussenpozen tussen tokens meeneemt. Op elk niveau zijn alle verzoeken succesvol afgerond.

---

## 7. Geprobeerde alternatieven en lessen {#alternatives}

Voordat de keuze viel op Humming, CUDA-graphs en MTP k=2, zijn op dezelfde cluster verschillende andere configuraties getest. De onderstaande resultaten zijn eerdere runs uit dezelfde testcampagne en zijn niet rechtstreeks vergelijkbaar met de definitieve tabel in sectie 6.

### 7.1 Wat is geprobeerd {#alternatives-tried}

| Configuratie | Resultaat |
|---|---|
| Eerste opstelling: `--moe-backend emulation`, `--enforce-eager`, MTP uit | Correcte uitvoer, nog geen prestatiemetingen |
| CUDA-graphs aan + MTP k=2, eerste poging | Graph-capture mislukte in `moe_align_block_size` omdat de fallback `bincount` gebruikte; de capture-safe herschrijving in sectie 3.2 loste dit op |
| Afgestemde emulation-config + `linear_backend=flashinfer_cudnn` | Ongeveer +1% ten opzichte van de emulation-basis in een vergelijking met 128 invoer/128 uitvoer |
| `--moe-backend humming` (indexed GEMM) | In een A/B-run met 128 invoer/128 uitvoer lag de end-to-end TPS per gebruiker +12.8% (C=1) en +20.4% (C=2) boven emulation; correctheid geverifieerd |
| `moe_backend=flashinfer_b12x`, `gpu_memory_utilization=0.75` | Mislukte tijdens init: een 262K-context had 13.79 GiB KV-cache nodig, maar er was slechts 4.14 GiB beschikbaar; de backend gebruikte ~24.5 GiB extra GPU-geheugen |
| `flashinfer_b12x`, `gpu_memory_utilization=0.88` | Startte en gaf HTTP 200, maar de uitvoer was kapot (`"1 1 1 …"`); de acceptatielengte van gemiddeld 3.00 was schijnbaar en de configuratie werd verworpen |
| `VLLM_HUMMING_MOE_GEMM_TYPE=grouped` | `cuModuleLoadData: CUDA_ERROR_ILLEGAL_INSTRUCTION` op sm121; de indexed GEMM moet worden gebruikt |
| MTP k=3 | Langzamer dan k=2 bij C=1 in de emulation-vergelijking (16.40 vs 16.92 TPS) |
| `max_num_batched_tokens=8192` | De dummy-run voor warmup/profiling hing ruim 33 minuten (ongeveer 55 s bij 4096); op 4096 gehouden |
| SGLang-image `lmsysorg/sglang:glm-5.4` | Geen sm121-attentionbackend: `trtllm` DSA weigert de architectuur, `flashmla_sparse` vereist SM90a/SM100f en `flashinfer_sparse_mla` richt zich alleen op de GLM-5.3-architectuur |

### 7.2 Lessen {#lessons}

- **Correctheid gaat voor snelheid.** Het `flashinfer_b12x`-pad startte bij de hogere geheugeninstelling maar leverde onbruikbare uitvoer; het is verworpen in plaats van afgestemd.
- **Fallbackkernels moeten capture-safe zijn.** CUDA-graph-capture maakt van een verder onschadelijke hostsynchronisatie een opstartfout. Statische vormen en in-place uitvoerkopieën houden de graphs ingeschakeld.
- **Geheugenreserve is een harde grens bij een 262K-context.** Ongeveer 24.5 GiB extra backendwerkruimte laat te weinig over voor een KV-behoefte van 13.79 GiB bij `gpu_memory_utilization=0.75`.
- **Houd het schedulersbudget op 4,096.** `max_num_batched_tokens` verhogen naar 8,192 liet de profiling-run vastlopen; de standaardwaarde hield de opstart voorspelbaar.

---

## 8. Beperkingen en reproduceerbaarheid {#limitations}

De benchmark legt de uitvoerlengte vast op 128 tokens en meet C=1, C=2 en C=4. Hij toont geen langcontext-retrievalkwaliteit, nauwkeurigheid bij reasoning- of tool-callingtaken, doorvoer boven C=4 of energie-efficiëntie aan. Het model is gebruikt als tekst-only endpoint; beeldinvoer is in het recipe uitgeschakeld.

De prestaties hangen af van de exacte modelrevisie, image, het aantal nodes en de NCCL/RoCE-instellingen hierboven. Gebruik voor reproductie dezelfde imagetag en modelrevisie en controleer vóór het benchmarken de drie modelaliassen, een reasoning-antwoord en de KV-cachegrootte in de serve-log.

### 8.1 Bestanden en paden op de head-node {#revisions-paths}

| Pad | Inhoud |
|---|---|
| `/home/nvidia/glm54-gb10/patch/` | Buildcontext: `Dockerfile`, `apply_patch.py`, `sm12x_sparse_mla.py` en de afgestemde MoE-configuratie |
| `/home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml` | `sparkrun`-recipe |
| `/home/nvidia/glm54-run*.log` | `sparkrun`-runlogs |
| `/cache/huggingface/hub/models--RadixArk--GLM-5.4-NVFP4/snapshots/846b0582a7c70ddbfc435c6f4a974833139c2c97` | Modelsnapshot in de container |

---

## 9. Bronnen {#references}

- Model: [RadixArk/GLM-5.4-NVFP4](https://huggingface.co/RadixArk/GLM-5.4-NVFP4), revisie `846b0582a7c70ddbfc435c6f4a974833139c2c97`
- Bron van de `sm12x`-compatibiliteitspatch: [TheNetEagle/glm54-gb10](https://github.com/TheNetEagle/glm54-gb10)
- Basisimage: `vllm/vllm-openai:glm54-arm64-cu132` (Docker Hub)
- Benchmarktool: [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark)
