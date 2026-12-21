---
title: Scaling Qwen3.8-Flash-Next NVFP4 on NVIDIA Jetson AGX Thor
parent: White Papers
nav_order: 25
lang: en
page_id: qwen3.8-flash-next-agx-thor-scaling
date: 2026-12-21
card_tag: "LLM Scaling"
description: >-
  Scaling study of Qwen3.8-Flash-Next NVFP4 on NVIDIA Jetson AGX Thor:
  single-device NEXTN (MTP-3) and DFlash2 compared with 2×Thor TP=2, PLE in GPU
  memory and capacity planning up to 16 concurrent users.
permalink: /papers/qwen3.8-flash-next-agx-thor-scaling/
last_modified_date: 2026-12-21
toc: true
---

# Scaling Qwen3.8-Flash-Next NVFP4 on NVIDIA Jetson AGX Thor

### Single-Device NEXTN, Single-Device DFlash2 and 2×Thor TP=2 Comparative Performance Study

> **Publication date:** December 2026
> **Scope:** Comparative performance study of Qwen3.8-Flash-Next NVFP4 on NVIDIA Jetson AGX Thor: single-device NEXTN (MTP-3), single-device DFlash2 and 2×Thor TP=2.
> **Note:** The headline metrics come from a fixed 128-input/128-output benchmark; the ad-hoc long-output observations in Appendix C are not directly comparable with the main tables.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Test platform: 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110, 128 GB unified memory), 4×25GbE direct link · Model: Qwen3.8-Flash-Next-NVFP4 · Engine: SGLang 0.5.23 (`lmsysorg/sglang:latest`) · Report date: December 2026*

---

{:.no_toc}
## Contents

* TOC
{:toc}

---

## Executive Summary {#executive-summary}

Running large language models in desktop or edge environments instead of data-centre racks is becoming increasingly critical for data privacy, low infrastructure cost and local speed. This whitepaper examines how the **Qwen3.8-Flash-Next NVFP4** model, with ~180B total (6B active) parameters, scales on the compact yet high-capacity **NVIDIA Jetson AGX Thor** platform across three systematic setups.

All setups were measured with the same 128-input / 128-output benchmark; A and B cover $c = 1, 2, 4, 8$ levels, while C additionally covers $c = 16$:

| Code | Setup | Key difference |
|---|---|---|
| **A** | Single device (Node 0), TP=1, **NEXTN (MTP-3)**, PLE file-offload | Baseline (in-checkpoint speculative decoding) |
| **B** | Single device (Node 0), TP=1, **DFlash2** draft, PLE file-offload | Only difference from A is the external block-diffusion drafter |
| **C** | **2×Thor TP=2**, DFlash2, **PLE in GPU**, MGBE coalescing | Multi-node scaling + removal of NVMe offload |

### Key Findings {#key-findings}

1. **Speculative speed-up on a single device (A → B):** Moving to DFlash2 increased per-user speed at every concurrency level on a single Thor by **19–23%** and reduced inter-token latency (ITL) by **16–24%**. However, at $c=8$ mean time to first token (TTFT) jumped from 680 ms to **1302 ms** (p90: **2227 ms**).
2. **Multi-node + PLE GPU gain (B → C):** Joining two Thors with TP=2 over 25GbE and moving the 47.7 GiB PLE table from NVMe into GPU memory raised total output at $c=8$ to **120.5 → 162.3 tok/s (+34.7%)** and completely eliminated the TTFT spike in B (**1302 → 569 ms**).
3. **User experience preserved at twice the concurrency:** Study C reaches **219.2 tok/s** total output at $c=16$ while delivering **14.13 tok/s** per user (66.5 ms ITL). This shows that the single-device user experience at $c=8$ (13.33 tok/s) is preserved at twice the concurrency.
4. **Workload dependency:** DFlash2 provides a clear advantage for short/standard requests and English code generation, whereas the in-checkpoint NEXTN showed a higher acceptance rate and speed for long Turkish text generation (see Appendix C).

### Quick Decision Guide {#quick-decision-guide}

| Target scenario | Recommended setup | Measured performance |
|---|---|---|
| Single user, lowest latency | **C** (TP=2 + DFlash2) | $c=1$: 48.7 tok/s · 18.5 ms ITL |
| Interactive team (per user $\ge 20$ tok/s) | **C** ($c \approx 8$) | 21.1 tok/s · 44.0 ms ITL · 162.3 tok/s total |
| Maximum capacity (per user $\ge 14$ tok/s) | **C** ($c \approx 16$) | 14.1 tok/s · 66.5 ms ITL · 219.2 tok/s total |
| Long Turkish text generation | **NEXTN** or **DFlash2** depending on workload | See Section 8 and Appendix C |

---

## 1. Introduction: Why Jetson AGX Thor and Multi-Node? {#introduction}

Next-generation sparse large language models exceed hundreds of billions of total parameters while using only a few billion active parameters per token, offering a strong balance of quality and efficiency. **Qwen3.8-Flash-Next** has an architecture consisting of a 125B body + 51B PLE (engram) table + 4B MTP head, with **6B active parameters**, 48 layers (36 GDN + 12 QSA) and a 262,144-token context. Its NVFP4-quantized checkpoint size is **135.2 GB**.

Running a model of this scale traditionally requires multiple data-centre GPUs, while the **NVIDIA Jetson AGX Thor** brings this boundary to desktop and edge environments with 128 GB of unified LPDDR5X memory and the SM110 architecture in a compact form factor. However, the 135.2 GB model does not fit entirely in a single Thor node's memory, so the PLE table must be offloaded to NVMe disk. Combining two Thor nodes under **Tensor Parallelism (TP=2)** with a direct 25GbE link makes it possible both to overcome this memory wall and to reach multi-user production performance with a compact two-node cluster.

This study seeks measurement-based answers to three engineering questions:

1. What is the performance difference between in-checkpoint **NEXTN (MTP-3)** and the external **DFlash2** draft model on a single Jetson AGX Thor? *(Study A vs. B)*
2. What is gained by distributing the PLE table across two Thors with **TP=2** instead of reading it from NVMe and by optimizing 25GbE network latency? *(Study B vs. C)*
3. How does the two-node setup scale under increasing concurrency ($c = 1 \dots 16$)? *(Study C)*

**Out of Scope:** Detailed network hardware/OS tuning (covered in a separate network setup guide), comprehensive model quality benchmarks (MMLU etc.), long-context tests and power consumption / tokens-per-watt (tok/s/W) measurements are outside the scope of this study.

---

## 2. Architecture Overview and Test Environment {#architecture}

### 2.1 System Topology: Single Device vs. 2×Thor TP=2 {#topology}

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

### 2.2 Hardware and Software Specifications {#hardware}

| Component | Specification |
|---|---|
| Device | 2 × NVIDIA Jetson AGX Thor Developer Kit (Jetson T5000) |
| GPU Architecture | NVIDIA Thor, **SM110** (Compute Capability 11.0) |
| Memory | 128 GB unified LPDDR5X, 256-bit, **273 GB/s** (~122 GiB usable by OS) |
| Operating System | L4T R39.2.2, Ubuntu 24.04.5 |
| Interconnect | 4 × 25GbE MGBE ports, direct cable between the two nodes |
| Node Roles | **Node 0 (Rank 0 + API)** and **Node 1 (Rank 1)**; TP data path `mgbe0_0` (`192.168.10.10` / `192.168.10.11`) |
| Container / Engine | `lmsysorg/sglang:latest` (SGLang 0.5.23), `--runtime nvidia --gpus all --ipc host --network host --shm-size 16g` |

### 2.3 Common Inference Settings {#inference-settings}

Core SGLang parameters shared by all three studies:

```bash
--quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass
--page-size 64 --chunked-prefill-size 4096 --context-length 262144
--mem-fraction-static 0.85
--reasoning-parser qwen3
-e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
```

* **NVFP4 Backend:** On SM110, the FlashInfer CUTLASS MoE backend is selected automatically by SGLang.
* **Memory Safety Margin:** Because GPU hangs were observed on Thor when trying `--mem-fraction-static 0.90`, **0.85** was used in all tests.
* **Prefill CUDA Graph:** In the TP=2 setup, the prefill graph capture stage can stall at `num_tokens=4096`, so `--cuda-graph-backend-prefill disabled` is used; decode CUDA graphs stay active.

### 2.4 PLE (Engram) Table and Memory Budget {#memory-budget}

The model's PLE table is a sparse FP8 structure of ~47.7 GiB (`ple_table_320001536x160_float8_e4m3fn_*.bin`).

* **On a single device (Studies A and B):** Body weights (~83 GB) + PLE (~48 GB) exceed the 122 GiB of usable memory. The PLE is therefore run with file-based offload on NVMe (`--ple-offload-embedding --ple-offload-backend file`, `SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8`). The old sparse file must be deleted at every launch (writing to a full file is ~17 MB/s, whereas writing to an empty file is on the order of GB/s). In this setup the KV pool was allocated as **201,536 tokens** in Study A and **357,824 tokens** in Study B (with the bf16 mamba state).
* **At TP=2 (Study C):** PLE rows are split between the two nodes (~24 GB/rank) and kept entirely in GPU memory. Total load including PLE is ~75.2 GB/rank + ~0.7 GB draft. NVMe I/O disappears completely, start-up time drops by about half, and the KV pool remains at **~1.0–1.08M tokens**. *(Note: although using PLE file-offload at TP=2 could raise the KV pool to ~4.4M tokens, the PLE was kept in GPU memory in this study because of the latency advantage.)*

### 2.5 Speculative Decoding Components {#speculative-decoding}

| Method | Technical details |
|---|---|
| **NEXTN (MTP-3)** | Uses the `mtp.*` head inside the checkpoint (bf16, 31 tensors); requires no external model. Settings: `--speculative-num-steps 3 --speculative-eagle-topk 1 --speculative-num-draft-tokens 4`. |
| **DFlash2** | `incoai/Qwen3.8-Flash-Next-DFlash2` (1.21 GB / 603M parameters, Apache-2.0) is a block-diffusion drafter. It captures hyper-connection (hc)-averaged hidden states (12,800 features) from layers `[5, 15, 25, 35, 45]` of the target model. |

For DFlash2 to work with SGLang 0.5.23, a 53-line patch is applied to `qwen4_exp.py` and bind-mounted read-only into the container (the full patch is given in **Appendix B**). The `block_size mismatch: 4 vs 8` warning in the startup log is harmless (`set_block_size(4)` is applied automatically).

### 2.6 Multi-Node Network Prerequisite {#network-prerequisite}

TP=2 performance depends directly on small-message (all-reduce) latency over the 25GbE link. The measured effect of the network optimizations applied on both nodes (jumbo MTU 8966, threaded NAPI, IRQ affinity, DMA-FQ, `jetson_clocks` and **MGBE interrupt coalescing:** `rx-usecs 16`, `tx-usecs 32`, `rx-frames 0`, `tx-frames 0`) is shown below:

| Network metric | Before optimization | After optimization |
|---|---:|---:|
| Ping RTT (direct 25GbE) | ~0.84 ms | **~0.05 ms** |
| NCCL 5 KB All-Reduce | 0.843 ms | **0.119 ms** |
| 4-port parallel TCP (`iperf3`) | — | ~68–69 Gbps |

During TP=2, NCCL runs over TCP sockets without RDMA (`NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1`, `GLOO_SOCKET_IFNAME=mgbe0_0`).

---

## 3. Benchmark Methodology {#methodology}

### 3.1 Measurement Setup {#measurement-setup}

| Parameter | Value |
|---|---|
| Input / output length | ~128 input tokens (124–133 avg.) / **128 output tokens** (`force_output_length: true`) |
| Randomness / repetitions | Seed = 0 · 1 warm-up round + **10 measurement rounds** |
| Concurrency ($c$) | A and B: $c \in \{1, 2, 4, 8\}$ · C: $c \in \{1, 2, 4, 8, 16\}$ |
| Error rate | **0%** at all levels (A: 150/150, B: 150/150, C: 310/310 valid requests) |

### 3.2 Metric Definitions {#metric-definitions}

* **TTFT (ms):** Time to first token (mean and p90).
* **ITL (ms):** Inter-token latency between consecutive tokens (mean).
* **Latency (s):** Total response time per request (mean).
* **TPS (token/s):** Tokens generated per second per request (per-user speed).
* **Decode TPS (token/s):** Pure generation speed after the first token.
* **Total TPS:** Computed directly from raw request logs (`requests.csv`) on a wall-clock span basis: $\text{Total TPS} = \frac{\sum \text{output\_tokens}}{t_{\text{last}} - t_{\text{first}}}$. The approximate $\text{TPS} \times c$ formula was not used.
* **Total RPS:** Requests completed per second on the same wall-clock basis: $\text{Total RPS} = \frac{\text{request count}}{t_{\text{last}} - t_{\text{first}}}$.

### 3.3 Experimental Design and Causality {#experimental-design}

* **A → B (isolated comparison):** Same device, same PLE file-offload, same `max-running-requests=8`; the only variable is the speculative method (NEXTN → DFlash2).
* **B → C (package gain):** Includes TP=2, moving PLE into the GPU, MGBE coalescing and `max-running-requests` 8 → 24 at the same time. Therefore the B → C difference should be interpreted as the total gain of the **scaling package**, not of a single component.
* **Basic verification checks:** Across all three setups, Turkish chat, mathematics (`18×22=396`), `reasoning_content` separation and output stability with both the recommended sampling (`temperature=0.7, top_p=0.8, presence_penalty=1.5`) and greedy (`temperature=0`) settings were verified.

---

## 4. Study A — Single Device, NEXTN (MTP-3) {#study-a}

**Setup summary:** On Node 0, the `RadixArk/Qwen3.8-Flash-Next-NVFP4` model was run with PLE file-offload on NVMe, `--speculative-algorithm NEXTN` (MTP-3) and `--max-running-requests 8 --max-mamba-cache-size 40` (full command in Appendix A.1).

**Startup observations:** Weight loading ~447 s, total time to ready ~13–16 min; KV pool **201,536 tokens**; memory usage during service 110–112 GiB / 122 GiB.

| $c$ | TPS (per user) | Decode TPS | ITL avg. | TTFT avg. | TTFT p90 | Latency avg. | Total TPS | Total RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 35.58 | 38.48 | 26.18 ms | 288.6 ms | 308.8 ms | 3.62 s | 35.4 | 0.28 |
| 2 | 27.13 | 29.69 | 34.14 ms | 425.8 ms | 533.7 ms | 4.77 s | 53.1 | 0.42 |
| 4 | 18.95 | 20.36 | 49.77 ms | 511.3 ms | 590.1 ms | 6.84 s | 73.7 | 0.58 |
| 8 | 13.33 | 14.27 | 71.53 ms | 680.5 ms | 839.6 ms | 9.77 s | 102.1 | 0.80 |

---

## 5. Study B — Single Device, DFlash2 {#study-b}

**Setup summary (differences from A):** The `qwen4_exp.py` patch was mounted into the container; the NEXTN flags were removed and the `incoai/Qwen3.8-Flash-Next-DFlash2` draft model was enabled (`--linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16 --speculative-algorithm DFLASH --speculative-num-draft-tokens 4`). PLE file-offload and concurrency limits were kept the same as in A (full command in Appendix A.2).

**Startup observations:** Total start-up time ~14 min; `DFlash2DraftModel` loaded 1.17 GB; thanks to the bf16 mamba state, the KV pool rose to **357,824 tokens**.

| $c$ | TPS (per user) | Decode TPS | ITL avg. | TTFT avg. | TTFT p90 | Latency avg. | Total TPS | Total RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 42.45 | 46.01 | 21.89 ms | 252.3 ms | 275.8 ms | 3.04 s | 42.2 | 0.33 |
| 2 | 33.29 | 36.40 | 27.74 ms | 349.5 ms | 363.5 ms | 3.88 s | 65.0 | 0.51 |
| 4 | 22.86 | 24.89 | 40.65 ms | 487.0 ms | 584.3 ms | 5.66 s | 88.7 | 0.69 |
| 8 | 16.02 | 18.75 | 54.61 ms | **1302.3 ms** | **2226.8 ms** | 8.24 s | 120.5 | 0.94 |

**Observation:** At $c=8$, mean TTFT jumps to 1302 ms (p90: 2227 ms). This behaviour may indicate resource contention between the DFlash2 draft model and prefill on a single device, as well as I/O pressure from PLE NVMe file-offload; however, the exact cause has not been isolated with separate experiments.

---

## 6. Study C — 2×Thor TP=2 + DFlash2 + PLE GPU {#study-c}

**Setup summary:** Two Thor nodes were joined over 25GbE with `--tp-size 2 --nnodes 2`. The PLE file-offload flags were removed and the PLE table was distributed across both GPUs. For high concurrency, `--max-running-requests 24 --max-mamba-cache-size 96 --mamba-radix-cache-strategy extra_buffer_lazy` and `--cuda-graph-backend-prefill disabled` were added (full command in Appendix A.3).

**Startup observations:** With the NVMe PLE load removed, the service reached `health=200` in ~390 s (≈6.5 min). The KV pool was allocated as **~1.0–1.08M tokens**.

| $c$ | TPS (per user) | Decode TPS | ITL avg. | TTFT avg. | TTFT p90 | Latency avg. | Total TPS | Total RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 48.69 | 54.05 | 18.54 ms | 274.9 ms | 300.3 ms | 2.63 s | 48.6 | 0.38 |
| 2 | 37.05 | 40.84 | 24.75 ms | 340.1 ms | 358.3 ms | 3.49 s | 71.5 | 0.56 |
| 4 | 28.35 | 31.43 | 32.23 ms | 477.7 ms | 552.3 ms | 4.57 s | 110.8 | 0.87 |
| 8 | 21.07 | 23.18 | 44.01 ms | 568.6 ms | 820.1 ms | 6.16 s | 162.3 | 1.27 |
| 16 | 14.13 | 15.38 | 66.54 ms | 740.4 ms | 958.1 ms | 9.20 s | 219.2 | 1.71 |

---

## 7. Comparative Results and Scaling Analysis {#comparison}

### 7.1 Visual Comparison {#visual-comparison}

**TPS — Concurrency:** The left panel shows per-user output speed and the right panel shows wall-time-based total throughput.

![TPS comparison]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/comparison-charts/tps-vs-concurrency.png' | relative_url }})

**TTFT — Concurrency:** Lines show mean TTFT and shaded areas show the mean $\rightarrow$ p90 range.

![TTFT comparison]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/comparison-charts/ttft-vs-concurrency.png' | relative_url }})

### 7.2 Summary Comparison Table {#summary-table}

| $c$ | A: TP1 + NEXTN | B: TP1 + DFlash2 | C: TP2 + DFlash2 |
|---:|---|---|---|
| 1 | 35.58 · 26.18 · 289 · **35.4** | 42.45 · 21.89 · 252 · **42.2** | **48.69 · 18.54 · 275 · 48.6** |
| 2 | 27.13 · 34.14 · 426 · 53.1 | 33.29 · 27.74 · 350 · 65.0 | **37.05 · 24.75 · 340 · 71.5** |
| 4 | 18.95 · 49.77 · 511 · 73.7 | 22.86 · 40.65 · 487 · 88.7 | **28.35 · 32.23 · 478 · 110.8** |
| 8 | 13.33 · 71.53 · 681 · 102.1 | 16.02 · 54.61 · **1302** · 120.5 | **21.07 · 44.01 · 569 · 162.3** |
| 16 | — | — | 14.13 · 66.54 · 740 · **219.2** |

*(Cell format: per-user TPS (tok/s) · ITL avg. (ms) · TTFT avg. (ms) · total output TPS (tok/s).)*

### 7.3 Relative Changes {#relative-changes}

| Transition | $c=1$ (TPS / ITL / TTFT / Total) | $c=4$ (TPS / ITL / TTFT / Total) | $c=8$ (TPS / ITL / TTFT / Total) |
|---|---|---|---|
| **A → B** *(DFlash2)* | +19.3% / −16.4% / −12.6% / +19.2% | +20.7% / −18.3% / −4.8% / +20.4% | +20.2% / −23.7% / **+91.4%** / +18.1% |
| **B → C** *(TP=2 package)* | +14.7% / −15.3% / +8.9% / +15.2% | +24.0% / −20.7% / −1.9% / +24.9% | +31.5% / −19.4% / **−56.3%** / +34.7% |
| **A → C** *(end to end)* | **+36.8%** / −29.2% / −4.7% / +37.4% | **+49.6%** / −35.2% / −6.6% / +50.3% | **+58.1%** / −38.5% / −16.4% / **+59.0%** |

### 7.4 Capacity Planning Summary (Study C) {#capacity-planning}

| Concurrency ($c$) | Per-user TPS | ITL avg. | TTFT avg. / p90 | Total TPS | Suitable usage scenario |
|---:|---:|---:|---:|---:|---|
| 1 | 48.7 | 18.5 ms | 275 / 300 ms | 48.6 | Single user, instant response |
| 4 | 28.4 | 32.2 ms | 478 / 552 ms | 110.8 | Small team, high fluency |
| 8 | 21.1 | 44.0 ms | 569 / 820 ms | 162.3 | Per-user $\ge 20$ tok/s SLA target |
| 16 | 14.1 | 66.5 ms | 740 / 958 ms | 219.2 | High density, maximum total output |

---

## 8. Discussion and Limitations {#discussion}

### 8.1 Technical Interpretation of Results {#interpretation}

* **Speculative method and language/task dependency:** In the standard 128/128 test, DFlash2 increased per-user speed by ~20% using hidden states captured from 5 layers. However, ad-hoc tests with long outputs (Appendix C) show that this gain is workload-dependent: DFlash2 is very strong in English code generation (~45.9 tok/s, 85% acceptance), whereas the in-checkpoint NEXTN provided higher speed for long Turkish text generation (25.5 vs. 17.0 tok/s). DFlash2 should therefore not be treated as unconditionally superior for every workload.
* **TP=2 and PLE GPU synergy:** While the 47.7 GiB PLE table is read from NVMe on a single device, at TP=2 moving PLE into the GPU and reducing NCCL all-reduce latency from 0.84 ms to 0.12 ms with 25GbE MGBE coalescing both increased total output by +34.7% and restored TTFT stability (1302 → 569 ms), especially at high concurrency ($c=8$).
* **Queueing behaviour:** In Study C, from $c=8 \rightarrow 16$ total output rises by +35% while per-user speed falls by 33%; `max-running-requests=24` did not become a bottleneck in this range.

### 8.2 Limitations {#limitations}

1. **Synthetic and short workload:** The main comparison was made with fixed 128/128-token (`force_output_length=true`) requests. Acceptance rates and TTFT may differ in long thinking, multi-turn agentic or long-context workloads.
2. **Multi-variable B → C transition:** Because TP=2, PLE GPU, coalescing and `max-running-requests=24` changed together, the individual contribution of each component cannot be separated from this data set.
3. **B's $c=8$ TTFT spike:** Observational; no repeatability test was performed.
4. **Single seed and 10 rounds:** Although the upper tail distribution is reported with p90, longer load tests would clarify the variance.
5. **Data parallelism (2× single-device replica) comparison:** Running two independent single-device DFlash2 servers behind a router (DP=2) was not measured in this study. By a rough projection it could approach around ~240 tok/s total at $c=16$; however, single-user latency would stay below C's (48.7 tok/s).
6. **Power consumption:** Tokens per watt (tok/s/W) and power profile measurements were not performed at this stage.

---

## 9. Conclusion, Architecture Recommendations and Roadmap {#conclusion}

This study shows that two compact **NVIDIA Jetson AGX Thor** nodes joined by a direct 25GbE link can run an ~180B-parameter NVFP4 model at a level usable in production.

* **Production recommendation (general and multi-user):** **Study C (2×Thor TP=2 + DFlash2 + PLE GPU)** is the strongest setup, offering both the highest single-user speed and lowest ITL (48.7 tok/s, 18.5 ms) and 219 tok/s total capacity at 16 concurrent users with stable TTFT.
* **Workloads dominated by long Turkish text:** Because DFlash2's acceptance rate drops on long Turkish text, evaluating a **TP=2 + NEXTN (MTP-3)** combination is recommended for production environments with this profile.
* **Next research steps:**
  1. Separate component contributions with target-only (DFlash disabled) and NEXTN runs at TP=2,
  2. Measure the capacity ceiling in Study C at $c=24$ and $c=32$,
  3. Compare two independent single-device replicas (DP=2 + router) against TP=2 with the same benchmark,
  4. Add long-context (32K–128K) and tokens-per-watt (tok/s/W) efficiency tests.

---

## Appendix A — Launch Commands and Configuration Differences {#appendix-a}

The following commands assume these environment variables for local directories:
`MODEL_DIR` (model directory), `DFLASH_DIR` (DFlash2 directory), `HF_CACHE` (Hugging Face cache), `PLE_DIR` (NVMe PLE directory), `PATCH_FILE` (path to the patched `qwen4_exp.py`).

### A.1 Study A — Single Device NEXTN (MTP-3) {#appendix-a1}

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

### A.2 Study B — Single Device DFlash2 {#appendix-a2}

Differences from Study A:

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

### A.3 Study C — 2×Thor TP=2 + DFlash2 + PLE GPU {#appendix-a3}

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

## Appendix B — DFlash2 Hidden-State Capture Patch (`qwen38-dflash2-capture.patch`) {#appendix-b}

The patch applied to `python/sglang/srt/models/qwen4_exp.py` inside SGLang 0.5.23 is shown below. *(Note: the `assert not shards_rows` statement in the patch is also valid at TP=2, because no row sharding is performed on these layer outputs, so `shards_rows` remains `False`.)*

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

## Appendix C — Workload Dependency: Ad-Hoc Long-Output Observations {#appendix-c}

The measurements below were made with prompt and output lengths different from the main 128/128 benchmark (136–400 tokens); they **should not be compared directly with the main tables** and should be taken only as a reference to show how the speculative acceptance rate varies with language and task type.

### Single Device: NEXTN vs. DFlash2 {#appendix-c-single}

| Workload | NEXTN (MTP-3) | DFlash2 |
|---|---|---|
| Long Turkish text (400 tokens) | **2.9 accept / 25.5 tok/s** | 1.38 accept / 17.0 tok/s |
| English code (250 tokens) | not measured (~28 expected) | **3.55 (85%) / 45.9 tok/s** |
| Mathematics with thinking enabled (136 tokens) | — | 2.62 accept / ~35 tok/s |

### 2×Thor TP=2 + PLE GPU + DFlash2 (Long-Output Observations) {#appendix-c-tp2}

| Scenario | Measured speed |
|---|---:|
| $c=1$ long Turkish text (400 tokens) | 25.11 tok/s |
| $c=1$ English code | 57.61 tok/s |
| $c=1$ Turkish mathematics (thinking) | 45.51 tok/s |
| $c=4$ / $c=8$ / $c=16$ total (mixed long) | 67.13 / 106.49 / 145.57 tok/s |

---

## Appendix D — Flag and Environment Variable Glossary {#appendix-d}

| Parameter / Variable | Description |
|---|---|
| `--tp-size 2 --nnodes 2 --node-rank 0\|1` | 2-node Tensor Parallelism; 25GbE bootstrap over `dist-init-addr` |
| `--quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass` | NVFP4 weights and the SM110-compatible FlashInfer CUTLASS MoE backend |
| `--page-size 64 --chunked-prefill-size 4096 --context-length 262144` | QSA page size, prefill chunk size and 256K context |
| `--speculative-algorithm NEXTN` / `DFLASH` | In-checkpoint MTP-3 or external DFlash2 speculative decode |
| `--linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16` | GDN linear attention and bf16 mamba state during DFlash2 verification |
| `--ple-offload-embedding --ple-offload-backend file --ple-offload-dir /ple` | Offloads the PLE/engram table to NVMe on a single device |
| `SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8` | Host RSS budget for PLE file-offload (8 GiB) |
| `--max-running-requests 8` / `24` | Upper limit on concurrent requests |
| `--max-mamba-cache-size 40` / `96` | GDN/mamba cache capacity |
| `--mamba-radix-cache-strategy extra_buffer_lazy` | Mamba/radix cache strategy for high concurrency |
| `--mem-fraction-static 0.85` | Static GPU memory fraction (hangs were observed on Thor at 0.90) |
| `--reasoning-parser qwen3` | Separates thinking output into the `reasoning_content` field |
| `--cuda-graph-backend-prefill disabled` | Prevents prefill graph capture stalls; decode graphs stay enabled |
| `NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1` | NCCL communication over a 25GbE TCP socket without RDMA |
| `GLOO_SOCKET_IFNAME=mgbe0_0` | Routes the Gloo control plane over the same 25GbE interface |
| `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` | Reduces memory fragmentation |

---

## References {#references}

* Model Card: `RadixArk/Qwen3.8-Flash-Next-NVFP4`
* Draft Model: `incoai/Qwen3.8-Flash-Next-DFlash2`
* SGLang Qwen3.8-Flash-Next Cookbook: `docs.sglang.io/cookbook/autoregressive/Qwen/Qwen3.8-Flash-Next`
* Chart Generation Script: `whitepaper-assets/make_charts.edited.py`
