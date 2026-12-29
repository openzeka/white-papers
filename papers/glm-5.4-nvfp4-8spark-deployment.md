---
title: "GLM-5.4 754B NVFP4 on 8× DGX Spark: SM12x Patch Stack, Humming MoE and MTP"
parent: White Papers
nav_order: 23
lang: en
page_id: glm-5.4-nvfp4-8spark-deployment
date: 2026-12-29
card_tag: "LLM Deployment"
description: >-
  Deployment of GLM-5.4 (754B loop transformer, NVFP4 routed experts) on 8× NVIDIA
  DGX Spark (GB10) with TP8: sm12x compatibility patches, Humming W4A16 MoE,
  MTP k=2, CUDA graphs, 262K context and measured C=1/2/4 performance.
permalink: /papers/glm-5.4-nvfp4-8spark-deployment/
last_modified_date: 2026-12-29
toc: true
---

> **Publication date:** December 2026
> **Scope:** Configuration, startup and measured performance of GLM-5.4 (754B, NVFP4) on 8× NVIDIA DGX Spark (GB10) with TP8.
> **Note:** The benchmarks use 128 output tokens at temperature 0 up to C=4; long-context quality and sustained behaviour above that concurrency are outside this study.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Test platform: 8× NVIDIA DGX Spark (GB10) · Model: RadixArk/GLM-5.4-NVFP4 (754B) · Engine: vLLM fork in `vllm-glm54:sm12x-p4` · Report date: December 2026*

---

{:.no_toc}
## Contents

* TOC
{:toc}

---

## Executive Summary {#executive-summary}

GLM-5.4 is a 754B-parameter loop transformer whose routed experts are stored in NVFP4. With **58.3–58.9 GiB of loaded weight per rank**, the model does not fit on a single DGX Spark; this deployment uses **8 nodes at TP=8**, one GPU per node. The stock vLLM image does not contain `sm_121` cubins for its custom CUDA operations and routes several attention paths only to SM100-family kernels, so a compatibility layer is built into the image. With that layer, Humming indexed GEMM for the NVFP4 experts, MTP k=2 speculative decoding and CUDA graphs, the cluster serves the model with a 262,144-token context limit.

| Item | Value |
|---|---|
| Model | `RadixArk/GLM-5.4-NVFP4` (revision `846b0582a7c70ddbfc435c6f4a974833139c2c97`) — 754B loop transformer, NVFP4 routed experts |
| Hardware | 8× NVIDIA DGX Spark (GB10, `sm_121`), ~121.69 GiB GPU-visible unified memory per node |
| Topology | TP=8, one GPU per node, `mp` (multiprocess) executor, NCCL 2.31.2 |
| Engine | vLLM fork `0.17.2rc1.dev11545+gd523fb57c.d20261224` in image `vllm-glm54:sm12x-p4` |
| MoE backend | `--moe-backend humming` → `HummingIndexedExperts [w=float4e2m1, a=none]` (W4A16: FP4 weights, BF16 activations) |
| Speculative decoding | MTP k=2: `--speculative-config '{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}'` |
| KV cache | `fp8_ds_mla`, 28.49 GiB, `max_model_len=262144`, `block_size=64` |
| CUDA graphs | Enabled (`enforce_eager=false`; `FULL_AND_PIECEWISE` with breakable CUDA graphs) |
| Startup | ~500–520 s to HTTP 200: image verify 35–43 s, model distribution ~90 s, weight load 215–220 s, graph capture ~7 s, engine init ~55 s |
| Measured (128 output tokens, T=0) | C=1: **19.11 TPS** (20.42 decode TPS) · C=2: **14.98 TPS** (16.11) · C=4: **11.32 TPS** (12.10) |

**Key findings**

- Each rank loads 58.3–58.9 GiB of weights from 282 safetensors shards, with 28.49 GiB left for a `fp8_ds_mla` KV cache after profiling at `gpu_memory_utilization=0.75`.
- All 75 routed-expert layers run through Humming's indexed GEMM path: NVFP4 weights are converted to the Humming layout and activations stay in BF16.
- The capture-safe fallbacks keep CUDA graphs enabled; with MTP k=2, the measured mean acceptance length is 2.43–2.68 across C=1/2/4.
- At C=4 the cluster delivers 11.32 end-to-end TPS per request, 869.59 ms mean TTFT and 82.61 ms mean ITL, with 40/40 valid requests.

---

## 1. Test Environment and Hardware {#test-environment}

| Component | Specification |
|---|---|
| Nodes | 8× NVIDIA DGX Spark (GB10, `sm_121`), ~48 SMs per node |
| GPU-visible memory | ~121.69 GiB unified memory per node, ~273 GB/s memory bandwidth |
| Cluster | `spark-lab-8`: head node `192.168.1.153`; workers `147, 148, 157, 158, 161, 162, 166` |
| Interconnect | No NVLink; TP all-reduce runs over RoCE — rail 1 `192.168.0.x`, rail 2 `192.168.2.x`, management `192.168.1.x` |
| HCAs and MTU | Two active HCAs per node (`rocep1s0f1`, `roceP2p1s0f1`), MTU 9000 |
| Storage | Image and model cache on the head node; the Hugging Face cache for the model is ~435 GB and is distributed to all 8 nodes by `sparkrun` |

Because there is no NVLink between DGX Sparks, every TP8 all-reduce crosses the RoCE fabric. The recipe below keeps the communication settings minimal: NCCL uses RoCEv2 with four channels, while NVLS and CUMEM are disabled (Section 4).

---

## 2. Model: GLM-5.4 Loop Transformer {#model}

| Property | Value |
|---|---|
| Architecture | `glm_loop` (GLM Loop Transformer), 78 layers + 1 MTP layer |
| Hidden size | 6144 |
| Attention | MLA with 64 heads; `q_lora_rank=2048`, `kv_lora_rank=512`, `qk_nope=192`, `qk_rope=64`, `qk_head_dim=256`, `v_head_dim=256` |
| MoE | 256 routed experts (top-8) + 1 shared expert; `moe_intermediate_size=2048`; first 3 layers dense (`first_k_dense_replace=3`); `intermediate_size=12288` |
| Loop structure | `loop_prelude_layers=26`, `loop_layers=28`, `loop_cycles=2`, `loop_coda_layers=24` → 26 + 2×28 + 24 = 106 layer passes + 1 MTP = 107 per forward pass; `loop_swa_window=128` |
| Sparse indexer (DSA) | `index_topk=2048`, `index_n_heads=32`, `index_head_dim=128`; `num_nextn_predict_layers=1` (MTP) |
| Vocabulary | 154,880 |
| Quantization | `modelopt_mixed` / `MIXED_PRECISION` |
| Loaded weights | ~58.3–58.9 GiB per rank; 282 safetensors shards; load time ~215–220 s |

The quantization split is narrow and deliberate:

- **Routed experts are NVFP4.** Group size is 16 and `input_scale_policy` is `calibrated`; `input_scale`, `weight_scale` and `weight_scale_2` are present in the checkpoint for each expert layer.
- **Everything else stays BF16.** Attention projections, the shared expert, the indexer, the gate and MTP block, the embedding and `lm_head` are unquantized; they are named in the checkpoint's `ignore` list.

The loop layout is why one forward pass covers 107 layer slots even though the checkpoint stores 78 layers plus the MTP layer. That count matters for both startup time and decode latency.

---

## 3. Software Stack and the sm12x Compatibility Layer {#sm12x-layer}

The base image is `vllm/vllm-openai:glm54-arm64-cu132`: a vLLM fork with CUDA 13.2, PyTorch 2.14, FlashInfer 0.7.3 and Humming 0.1.20. Its `_C` and `_moe_C` cubins do not include `sm_121`, and paths such as `flashmla_sparse` and FA4 target the SM100 family. The custom image `vllm-glm54:sm12x-p4` adds the `sm12x` compatibility patches from [TheNetEagle/glm54-gb10](https://github.com/TheNetEagle/glm54-gb10).

### 3.1 Patch set {#patch-set}

The Dockerfile is built on the head node with the following recipe:

```dockerfile
FROM vllm/vllm-openai:glm54-arm64-cu132
COPY sm12x_sparse_mla.py apply_patch.py /port/
RUN python3 /port/apply_patch.py
```

`apply_patch.py` applies the following changes under `/usr/local/lib/python3.14/dist-packages/vllm/` during the image build. Each replaces a cubin or kernel that has no GB10 counterpart with a working alternative.

1. **Triton sparse MLA overlay:** `sm12x_sparse_mla.py` (`sparse_mla_fwd_sm12x` BF16 and `sparse_mla_fwd_sm12x_fp8` for `fp8_ds_mla`) is copied under `v1/attention/ops/`. The `flashmla_sparse` backend is routed to these Triton paths for capability major versions 9, 10 and 12 (family 120).
2. **`modelopt_mixed` checkpoint mapping:** the RadixArk checkpoint lists quantized layers under physical layer names; the patch maps them to the names vLLM expects.
3. **`fp8_ds_mla` KV cache support:** enabled on `sm12x`.
4. **CuTe-DSL skinny GEMM disabled:** unquantized BF16 GEMMs fall back to cuBLAS; at runtime, `linear_backend=flashinfer_cudnn` takes over narrow-N cases (Section 4).
5. **IR op priority set to `native`:** operations such as `rms_norm` and `fused_add_rms_norm` use the native implementation instead of `vllm_c`.
6. **Dense-MHA prefill (FA4 CuTe-DSL) disabled:** no `sm_121` support.
7. **`CustomOp` routing:** on `sm12x`, operations such as `SiluAndMul` are sent to their native implementations.
8. **MoE activation:** the native/PyTorch path replaces `torch.ops._C.silu_and_mul`.
9. **`merge_attn_states`:** runs through the Triton implementation.
10. **`vocab_parallel_embedding`:** runs natively; the fused `_C` embedding is disabled.
11. **`_moe_C` routing/align/sum fallbacks:** `moe_align_block_size` is rewritten to be CUDA-graph-capture-safe; `moe_sum`, `topk_softmax` and `topk_sigmoid` also get fallbacks.
12. **DSA indexer fallbacks:** `indexer_k_quant_and_cache` and `cp_gather_indexer_k_quant_cache` use Triton; prefill top-k and decode top-k use PyTorch on `sm12x`; `concat_mla_q` gets a fallback.
13. **GLM Loop long-prefill warmup:** skipped on `sm12x`.

### 3.2 Capture-safe `moe_align_block_size` {#capture-safe-align}

CUDA graph capture fails if a fallback operation needs a host synchronization or allocates a dynamic output size. The replacement in `_custom_ops.py` uses only static shapes and no host syncs, with `scatter_add_` and `searchsorted` replacing `bincount` and `repeat_interleave`:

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

### 3.3 Building and distributing the image {#image-build}

On the head node:

```bash
cd /home/nvidia/glm54-gb10/patch
docker build -t vllm-glm54:sm12x-p4 .
```

On the first run, `sparkrun` distributes the image to all 8 nodes through its OCI relay. Later runs verify it locally (`image already present — verified; 0 B`).

---

## 4. sparkrun Recipe and Flag Rationale {#recipe}

### 4.1 Recipe {#recipe-yaml}

The working recipe is `glm-5.4-nvfp4-tp8-fp8kv.yaml` (on the head node: `/home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml`).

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

### 4.2 Flag rationale {#flags}

| Setting | Rationale |
|---|---|
| `tensor_parallel: 8`, `mp`, `min/max_nodes: 8` | The model does not fit on one node, so each of the 8 nodes contributes one GPU at TP8 with the multiprocess executor. |
| `moe_backend: humming` | NVFP4 routed experts run through Humming's indexed GEMM (`HummingIndexedExperts [w=float4e2m1, a=none]`): FP4 weights are converted to the Humming layout and activations stay BF16 (W4A16). Humming 0.1.20 includes `Sm121Heuristics` for GB10; 75 MoE layers select the indexed GEMM path. |
| `--speculative-config '{"method":"mtp","num_speculative_tokens":2,"moe_backend":"triton"}'` | MTP k=2: the draft layer (`model.layers.78`, a BF16 MoE layer) runs with `TritonExperts`, accepting 2.43–2.68 tokens per step on average, while the target model's MoE layers stay on Humming. |
| CUDA graphs (no flag → `enforce_eager=false`) | vLLM enables `cudagraph_mode=FULL_AND_PIECEWISE` and `VLLM_USE_BREAKABLE_CUDAGRAPH=1` automatically. The capture-safe `moe_align_block_size` fallback is required for this (Section 3.2). |
| `--kernel-config ... "linear_backend":"flashinfer_cudnn"` | Selects the FlashInfer cuDNN path for narrow-N GEMMs in unquantized BF16 layers; turning `enable_cutedsl_warmup` and `enable_jit_warmup` off shortens startup. |
| `--no-enable-flashinfer-autotune`, `--no-enable-extensible-kv-cache` | Autotuning and the experimental KV-cache extension are disabled for deterministic, predictable startup. |
| `--kv-cache-dtype fp8_ds_mla`, `block_size: 64`, `max_model_len: 262144` | Stores the MLA latent KV cache in 8-bit FP8, supporting the 262K context length. |
| `gpu_memory_utilization: 0.75` | Budget of 91.27 GiB (`0.75 × 121.69`): weights and non-torch memory use 58.4–58.9 GiB, peak activations 3.0–3.8 GiB, CUDA graphs 0.75–1.4 GiB, leaving **28.49 GiB for KV cache**. |
| `max_num_seqs: 8`, `max_num_batched_tokens: 4096` | Scheduler limits: at most 8 concurrent sequences and 4,096 tokens per scheduler step. With MTP k=2, each active sequence can carry up to two speculative tokens alongside the verified token. |
| `--max-model-len 262144`, `--enable-prefix-caching`, `--enable-chunked-prefill` | Sets the 262K context limit and enables prefix caching and chunked prefill. |
| `--limit-mm-per-prompt '{"image":0,"video":0}'` | Disables image and video inputs; this is a text-only deployment. |
| `--reasoning-parser glm45`, `--tool-call-parser glm47`, `--enable-auto-tool-choice` | Parses the GLM-5.4 reasoning and tool-call output formats. |
| `env` | Targets GB10 (`TORCH_CUDA_ARCH_LIST=12.1a`, `FLASHINFER_CUDA_ARCH_LIST=12.1a`), enables `expandable_segments`, sets offline Hugging Face/Transformers flags, configures NCCL for RoCEv2 with four channels and no CUMEM/NVLS, and sets `OMP_NUM_THREADS=1` and the 600/3600 s timeouts. |
| `executor_config.entrypoint: ""` | Clears the image's default entrypoint so `sparkrun` can run the serve command directly. |
| `served_model_name: "GLM-5.4-NVFP4 glm-5.4 RadixArk/GLM-5.4-NVFP4"` | Makes the vLLM API accept all three model aliases. |

---

## 5. Serving Command and Startup {#startup}

The rendered serve command is:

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

*`sparkrun` adds `--nnodes 8 --node-rank <0..7> --dist-init-addr 192.168.1.153:25000` to this command automatically.*

### 5.1 Launch {#launch}

With the image and model in place, run on the head node (`192.168.1.153`):

```bash
export PATH=$HOME/.local/bin:$PATH
setsid nohup sparkrun run /home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml \
  --cluster spark-lab-8 --no-auto-detect --trust \
  > /home/nvidia/glm54-run.log 2>&1 < /dev/null &
```

`sparkrun` verifies and distributes the image through its OCI relay, distributes the model to the 8 nodes and checks the Hugging Face cache, starts the containers on all 8 nodes (`sparkrun_<job>_node_0..7`, image `vllm-glm54:sm12x-p4`), runs the serve command on the head node and performs a readiness probe.

### 5.2 Startup timeline {#startup-timeline}

| Step | Duration |
|---|---|
| Image verification / distribution | ~35–43 s (0 B when the image is present) |
| Model distribution | ~90 s |
| Weight load (282 shards, 58.3–58.9 GiB per rank) | ~215–220 s |
| CUDA graph capture | ~7 s (pool ~1.39 GiB) |
| Engine init (profile + KV + warmup) | ~55 s |
| **Total (HTTP 200 endpoint)** | **~500–520 s** |

### 5.3 Verification and operations {#verification}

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

### 5.4 API notes {#api-notes}

- The model always produces reasoning; clients should allow `max_tokens >= 2048`.
- In this vLLM build, streaming responses carry reasoning text in `delta.reasoning`.
- `GET /health` returns `200 OK`; `GET /v1/models` returns the three model aliases.
- The `sparkrun` readiness probe may report `endpoint did not become ready` because it queries the space-separated alias string as a single model name and receives 404. The server is still healthy; verify it with `/v1/models`.

---

## 6. Benchmark Methodology and Results {#benchmarks}

### 6.1 Methodology {#methodology}

Measurements were taken with the [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) against the OpenAI-compatible endpoint, using streaming SSE. Each request generated 128 output tokens (`force_output_length=true`) with `seed=0` and temperature 0; a warm-up was followed by 10 measurement rounds (C=1: 10 requests, C=2: 20 requests, C=4: 40 requests). Metrics are end-to-end (run ID `9671fb`).

### 6.2 Results {#results}

| Metric | C=1 | C=2 | C=4 |
|---|---|---|---|
| **TPS — mean (p50 / p90)** (tokens/s, end-to-end) | **19.11** (19.07 / 19.90) | **14.98** (14.95 / 15.78) | **11.32** (11.45 / 12.29) |
| **Decode TPS — mean** (tokens/s) | **20.42** | **16.11** | **12.10** |
| **ITL — mean (p50 / p90)** (ms) | 48.98 (49.03 / 51.26) | 62.08 (62.17 / 64.97) | 82.61 (81.80 / 90.48) |
| **TTFT — mean (p50 / p90)** (ms) | 487.49 (482.75 / 531.64) | 673.98 (668.94 / 719.13) | 869.59 (838.52 / 1008.28) |
| **Latency — mean (p50 / p90)** (s) | 6.71 (6.71 / 6.93) | 8.56 (8.56 / 8.94) | 11.36 (11.18 / 12.36) |
| **Throughput** (RPS) | 0.15 | 0.12 | 0.09 |
| **Valid requests (error rate)** | 10/10 (0.00%) | 20/20 (0.00%) | 40/40 (0.00%) |

MTP acceptance: the mean acceptance length reported in the serve logs is **2.43–2.68** across the three concurrency levels.

![End-to-end and decode TPS across concurrency levels]({{ '/papers/glm-5.4-nvfp4-8spark-deployment/glm-5.4-tps-vs-concurrency.png' | relative_url }})

*Figure 1 — Mean end-to-end TPS and decode TPS at C=1, 2 and 4 (values from the table above).*

![Mean TTFT and ITL across concurrency levels]({{ '/papers/glm-5.4-nvfp4-8spark-deployment/glm-5.4-ttft-itl-vs-concurrency.png' | relative_url }})

*Figure 2 — Mean TTFT and ITL at C=1, 2 and 4 (values from the table above).*

### 6.3 Reading the numbers {#reading-numbers}

Per-request end-to-end speed falls from 19.11 TPS at C=1 to 11.32 TPS at C=4, while mean TTFT rises from 487.49 ms to 869.59 ms and mean ITL from 48.98 ms to 82.61 ms. Decode TPS remains slightly above end-to-end TPS because the end-to-end value includes the first-token wait and inter-token gaps. All requests completed successfully at every level.

---

## 7. Alternatives Tried and Lessons {#alternatives}

Before settling on Humming, CUDA graphs and MTP k=2, several other configurations were tested on the same cluster. The results below are earlier runs from the same test campaign and are not directly comparable with the final table in Section 6.

### 7.1 What was tried {#alternatives-tried}

| Configuration | Result |
|---|---|
| Initial setup: `--moe-backend emulation`, `--enforce-eager`, MTP off | Correct output, no performance measurements yet |
| CUDA graphs on + MTP k=2, first attempt | Graph capture failed in `moe_align_block_size` because the fallback used `bincount`; the capture-safe rewrite in Section 3.2 fixed it |
| Tuned emulation config + `linear_backend=flashinfer_cudnn` | About +1% over the emulation baseline in a 128-in/128-out comparison |
| `--moe-backend humming` (indexed GEMM) | In an A/B run at 128-in/128-out, per-user E2E TPS was +12.8% at C=1 and +20.4% at C=2 over emulation; correctness verified |
| `moe_backend=flashinfer_b12x`, `gpu_memory_utilization=0.75` | Failed during init: a 262K context needed 13.79 GiB of KV cache but only 4.14 GiB was available; the backend used ~24.5 GiB of extra GPU memory |
| `flashinfer_b12x`, `gpu_memory_utilization=0.88` | Booted and served HTTP 200, but output was broken (`"1 1 1 …"`); the 3.00 mean acceptance length was spurious and the configuration was rejected |
| `VLLM_HUMMING_MOE_GEMM_TYPE=grouped` | `cuModuleLoadData: CUDA_ERROR_ILLEGAL_INSTRUCTION` on sm121; the indexed GEMM must be used |
| MTP k=3 | Slower than k=2 at C=1 in the emulation comparison (16.40 vs 16.92 TPS) |
| `max_num_batched_tokens=8192` | Warmup/profiling dummy run stalled for over 33 minutes (about 55 s at 4096); kept at 4096 |
| SGLang image `lmsysorg/sglang:glm-5.4` | No sm121 attention backend: `trtllm` DSA rejects the architecture, `flashmla_sparse` requires SM90a/SM100f, and `flashinfer_sparse_mla` targets only the GLM-5.3 architecture |

### 7.2 Lessons {#lessons}

- **Correctness comes before speed.** The `flashinfer_b12x` path booted at the higher memory setting but produced unusable output; it was dropped rather than tuned.
- **Fallback kernels must be capture-safe.** CUDA graph capture turns an otherwise harmless host synchronization into a startup failure. Static shapes and in-place output copies keep the graphs enabled.
- **Memory headroom is a hard constraint at 262K context.** An extra ~24.5 GiB of backend workspace leaves too little for a 13.79 GiB KV requirement at `gpu_memory_utilization=0.75`.
- **Keep the scheduler budget at 4,096.** Raising `max_num_batched_tokens` to 8,192 caused the profiling run to hang; the default kept startup predictable.

---

## 8. Limitations and Reproducibility {#limitations}

The benchmark fixes the output length at 128 tokens and measures C=1, C=2 and C=4. It does not establish long-context retrieval quality, accuracy on reasoning or tool-calling tasks, throughput above C=4, or power efficiency. The model was exercised as a text-only endpoint; vision inputs are disabled in the recipe.

Performance depends on the exact model revision, image, node count and NCCL/RoCE settings above. To reproduce the result, use the same image tag and model revision, then verify the three model aliases, a reasoning response and the KV-cache size in the serve log before benchmarking.

### 8.1 Files and paths on the head node {#revisions-paths}

| Path | Content |
|---|---|
| `/home/nvidia/glm54-gb10/patch/` | Build context: `Dockerfile`, `apply_patch.py`, `sm12x_sparse_mla.py` and the tuned MoE configuration |
| `/home/nvidia/glm-5.4-nvfp4-tp8-fp8kv.yaml` | `sparkrun` recipe |
| `/home/nvidia/glm54-run*.log` | `sparkrun` run logs |
| `/cache/huggingface/hub/models--RadixArk--GLM-5.4-NVFP4/snapshots/846b0582a7c70ddbfc435c6f4a974833139c2c97` | Model snapshot inside the container |

---

## 9. References {#references}

- Model: [RadixArk/GLM-5.4-NVFP4](https://huggingface.co/RadixArk/GLM-5.4-NVFP4), revision `846b0582a7c70ddbfc435c6f4a974833139c2c97`
- `sm12x` compatibility patch source: [TheNetEagle/glm54-gb10](https://github.com/TheNetEagle/glm54-gb10)
- Base image: `vllm/vllm-openai:glm54-arm64-cu132` (Docker Hub)
- Benchmark tool: [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark)
