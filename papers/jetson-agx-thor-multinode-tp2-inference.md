---
title: Multi-Node LLM Inference on Jetson AGX Thor
parent: White Papers
nav_order: 26
lang: en
page_id: jetson-agx-thor-multinode-tp2-inference
date: 2026-12-24
card_tag: "LLM Deployment"
description: >-
  Running DeepSeek-V4-Flash-Vision-Exp and GLM-5.3-Flash with tensor
  parallelism (TP=2) on two Jetson AGX Thor modules over 4×25GbE without RDMA:
  setup, SM110 patch stack, measured performance and capacity limits.
permalink: /papers/jetson-agx-thor-multinode-tp2-inference/
last_modified_date: 2026-12-25
toc: true
---

# Multi-Node LLM Inference on Jetson AGX Thor

### DeepSeek-V4-Flash-Vision-Exp and GLM-5.3-Flash at TP=2 on 2× AGX Thor — RDMA-less Hands-On Setup and Performance White Paper

> **Publication date:** December 2026
> **Platform:** 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110), 4×25GbE direct link
> **Related studies:** [4×25GbE Networking and NCCL Low-Latency Optimization on Jetson AGX Thor]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }}) · [Scaling Qwen3.8-Flash-Next NVFP4 on NVIDIA Jetson AGX Thor]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/' | relative_url }})

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Version: 2.1 · Test platform: 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110), 4×25GbE direct link · Report date: December 2026*

---

{:.no_toc}
## Contents {#contents}

* TOC
{:toc}

---

> **Executive Summary:** In the previous network optimization study, MGBE interrupt coalescing had reduced small-message latency on the 4×25GbE link between two Jetson AGX Thor modules from ~0.84 ms to ~0.12 ms (NCCL 5 KB all-reduce); however, because Thor has no RDMA, whether Tensor Parallelism (TP=2) would be practical remained an open question. This study answers that question: two large MoE models that do not fit on a single Thor — **DeepSeek-V4-Flash-Vision-Exp** (156.3 GiB) and **GLM-5.3-Flash** (164.6 GiB / 176.71 GB) — were deployed on two Thors with **pure TP=2** as vLLM inference servers and measured through an OpenAI-compatible API.
>
> **Key Findings:**
> - **TP=2 works and can serve without RDMA:** In the OpenAI API benchmark, DeepSeek-V4 reached **28.75 tok/s** per user at C1 and **89.92 tok/s** total at C8; GLM-5.3-Flash reached **26.62 tok/s** at C1 and **63.30 tok/s** total at C8 (in its fixed Turkish-prompt laboratory measurement, GLM-5.3-Flash reached **29.1–29.9 tok/s** at C1 and **150.8–159.9 tok/s** total at C8).
> - **Latency, not bandwidth, is decisive on the network:** Live TP=2 traffic uses only **~0.6 Gbps** at four concurrent requests (~2.4% of a 25 Gbps link). The main contribution of 4×25GbE to TP is the small-message latency brought down to ~0.12 ms by interrupt coalescing.
> - **The real technical threshold is SM110 software support and the memory budget:** Neither model runs on stock vLLM/SGLang images; DeepSeek requires a community runtime, while GLM requires a local patch stack in three groups. Of the 122.8 GiB of usable memory per node, 87.4 GiB (DeepSeek) and 102.1 GiB (GLM) are allocated to weights and KV cache; the two models cannot run at the same time.

### Inference Server Measurement Summary (OpenAI API; 128 output tokens, 10 rounds + 1 warm-up, idle server) {#measurement-summary}

| Model | Setup | C1 per user (tok/s) | C1 total (tok/s) | C4 total (tok/s) | C8 total (tok/s) | C16 total (tok/s) |
|---|---|---:|---:|---:|---:|---:|
| **DeepSeek-V4-Flash-Vision-Exp** | TP=2 | **28.75** | 28.55 | 54.82 | **89.92** | — |
| **GLM-5.3-Flash** | TP=2 | **26.62** | 25.94 | 49.79 | **63.30** | — |
| Qwen3.8-Flash-Next (reference) | TP=2 | **48.69** | 48.60 | 110.78 | 162.32 | **219.17** |

> *Note:* Laboratory measurements of GLM-5.3-Flash taken under different conditions (fixed 123-token Turkish prompt, streaming) give **29.1–29.9 tok/s** at C1 and **150.8–159.9 tok/s** total at C8. The condition differences between the two measurement sets are explained in §6.5 and §7.4.

---

## 1. Introduction and Scope {#introduction}

When the network optimization study began, there was no measured reference running TP=2 across two Jetson AGX Thor modules over 4×25GbE without RDMA; community discussions considered only Data Parallelism (DP) or Pipeline Parallelism (PP) meaningful because of the lack of RoCE/RDMA. However, with threaded NAPI, IRQ affinity, DMA-FQ, jumbo frames and especially **MGBE interrupt coalescing (`rx-usecs 16 / tx-usecs 32`)**, 5 KB NCCL all-reduce latency was reduced from **0.843 ms to 0.119 ms** (~7× improvement). The Qwen3.8-Flash-Next scaling study then showed that a single model can be served with 2×Thor TP=2 under these network settings. This whitepaper takes that approach and extends it to two large MoE models that do not fit on a single Thor, answering: **can these models be served with pure TP=2 on this two-node cluster; how are they set up, at what speeds do they run, and where are the bottlenecks?**

**Contributions:**
- **Two working TP=2 setups:** DeepSeek-V4-Flash-Vision-Exp (text + vision, 1M context) and GLM-5.3-Flash (text, tool calling, 128K context).
- **End-to-end setup guide:** Model placement (local copy and NFSv3), SM110 runtime/patch stack, launch order, verification and troubleshooting.
- **Standardized performance measurement:** C1–C16 scaling analysis of the two models and the Qwen3.8-Flash-Next reference with the same open-source [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark).

**Out of scope:** Low-level network setup steps (refer to the previous network study), Pipeline Parallel (PP), Expert Parallel (EP), speculative-decoding comparisons, more than two nodes, training and model output quality evaluation.

### Measurement Datasets Used {#measurement-datasets}

| Abbreviation | Definition |
|---|---|
| **API measurement** | Requests sent to the OpenAI-compatible API with the same benchmark client: 1 warm-up + 10 measurement rounds, `seed=0`, forced 128 output tokens, idle server (`papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/`). |
| **Lab notes** | Fixed-prompt, streaming measurements taken during the models' own development/test processes. |
| **Network measurements** | `iperf3`, `ping`, NCCL microbenchmark and live interface counters. |

---

## 2. System, Environment and Prerequisites {#system-prerequisites}

### 2.1 Hardware and Software {#hardware-software}

| Component | Value |
|---|---|
| Nodes | 2 × NVIDIA Jetson AGX Thor Developer Kit (compute capability **11.0 / SM110**) |
| CPU | 14 cores; `performance` governor; `jetson_clocks` enabled |
| Memory | 128 GB LPDDR5X; **122.8 GiB** visible to Linux/GPU; ~273 GB/s bandwidth |
| Storage | 936 GB NVMe (per node) |
| OS / L4T | Ubuntu 24.04.5 LTS / L4T **R39.2.2**, kernel `6.8.12-1029-tegra` |
| Power profile | **MAXN** (on both nodes) |
| Data network | 4×25GbE MGBE (`mgbe0_0`–`mgbe3_0`), port-to-port direct cable, 25 Gbps link, MTU 8966 |
| Management network | Wi-Fi / LAN (`192.168.1.0/24`); SSH, API access and benchmark client |
| CUDA / PyTorch | DeepSeek: CUDA 13.0 / PyTorch 2.13 · GLM: CUDA 13.2 / PyTorch 2.14 |

### 2.2 Topology: Data Plane and Management Plane {#topology}

There are four independent 25GbE links between the two nodes. **All tensor-parallel traffic passes over `mgbe0_0`**; `mgbe1_0`–`mgbe3_0` are used only for bulk data transfers (model copy, image transfer). Keeping management traffic (SSH, API, benchmark) on a separate network prevents disruptions to the data interfaces or configuration changes from affecting the management session.

![Topology]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/topology.png' | relative_url }})

*Figure 1 — Two-node TP=2 setup: rank 0 API + TP shard 0, rank 1 headless TP shard 1. (SVG: `papers/jetson-agx-thor-multinode-tp2-inference/assets/topology.svg`)*

### 2.3 Network Prerequisite {#network-prerequisite}

The values below were obtained in the previous network optimization study and verified live. **Without these settings, TP=2 may still run, but latency rises noticeably.**

| Metric | Default (untuned) | Optimized value |
|---|---|---|
| Interrupt coalescing (`mgbe0_0`) | rx-usecs 512 / tx-usecs 256 | **rx-usecs 16 / tx-usecs 32**, rx/tx-frames 0 |
| Ping RTT (direct 25G) | ~0.84 ms | **0.084 ms** avg. (min 0.056 / max 0.113) |
| Jumbo ping (8938 B, `-M do`) | — | 0.135 ms, no loss |
| NCCL 5 KB all-reduce | 0.843 ms | **~0.119 ms** |
| NCCL 256 MB all-reduce (single interface) | — | ~165 ms (~1.6 GB/s ≈ 13 Gbps) |
| `iperf3` single port (tuned, multi-stream) | ~11.8 Gbps | **~14.3–16.9 Gbps** |
| `iperf3` 4 ports in parallel | — | **~68–69 Gbps** (~17 Gbps/port) |
| Live TP=2 traffic (4 concurrent requests) | — | **~0.6 Gbps rx / ~0.6 Gbps tx** |

The persistence services (`thor-net-tune.service` and `thor-mgbe-coalesce.service`) must be enabled on both nodes.

### 2.4 Addressing Plan and Shell Variables {#addressing}

The values below belong to the reference lab environment in this study; adapt them to your own environment (see Appendix A for a summary).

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

| Interface | rank 0 (`NODE0`) | rank 1 (`NODE1`) | Use |
|---|---|---|---|
| `mgbe0_0` | `192.168.10.10/24` | `192.168.10.11/24` | TP all-reduce, Gloo, master |
| `mgbe1_0` | `192.168.20.10/24` | `192.168.20.11/24` | Bulk copy |
| `mgbe2_0` | `192.168.30.10/24` | `192.168.30.11/24` | Bulk copy |
| `mgbe3_0` | `192.168.40.10/24` | `192.168.40.11/24` | Bulk copy |

> **Master IP selection:** `--master-addr`, NCCL/Gloo and vLLM rendezvous traffic must flow over the `mgbe0_0` data path. Using the management network increases latency and can cause NCCL to select the wrong interface.

---

## 3. TP=2 Mechanics: Network Latency and the SM110 Threshold {#tp2-mechanics}

### 3.1 Synchronization Cost per Token {#sync-cost}

In tensor parallelism, the weights of every transformer layer are split across two nodes, and two **all-reduce** operations are performed per layer on every forward pass. For a 43-layer model, including additional synchronizations, this means **~90 small collective operations** per token. Because Thor has no RDMA and the stock kernel has no bonding module, NCCL carries this communication over a TCP socket on a single interface (`mgbe0_0`).

- **Before coalescing:** 90 × 0.843 ms ≈ **75.9 ms/step** in communication latency alone.
- **After coalescing:** 90 × 0.119 ms ≈ **10.7 ms/step** (~7× improvement).

Bandwidth, however, is not the bottleneck: live TP=2 traffic is only ~0.6 Gbps. Therefore, the main contribution of the 4×25GbE hardware to TP is not raw bandwidth but low small-message latency.

### 3.2 The Real Technical Threshold: SM110 Kernel and Backend Support {#sm110-support}

Neither model runs on stock vLLM or SGLang images. The core obstacle is not configuration but **the lack of attention and MoE kernels compiled for SM110 (`sm_110a`)**:

| Component | Stock state (vLLM / SGLang) | Solution in this study |
|---|---|---|
| DeepSeek-V4 attention (FlashMLA sparse) | SM90/SM100 only; SGLang 0.5.23 `flash_mla` cubins lack `sm_110a` | Community runtime: SDPA/einsum-based portable sparse-MLA fallback |
| DeepSeek-V4 MoE (MXFP4) | `flashinfer_mxfp4` raises `NotImplementedError` on SM110 | `--moe-backend marlin` |
| DeepSeek-V4 vision | Stock version supports only `model_type == "deepseek_v41"` | `vl_model.py` + `--hf-overrides` with `DeepseekV4ForConditionalGeneration` |
| GLM-5.3-Flash sparse MLA + DeepGEMM | SM110 gates disabled | `_flashmla_C` (`sm_110a`) and `deep_gemm` 2.8.1 (`sm110f`) compiled; MQA-logits path enabled |
| GLM-5.3-Flash ModelOpt mixed checkpoint | Upstream loading incomplete | vLLM PR #68299 + #66882 patches |
| GLM-5.3-Flash mixed-format attention | Output corrupts when the KDA projection is loaded as MXFP8 | BF16 attention dequantization patch (136 modules) |

Before downloading a new model, check for `sm_110a` cubins in the target image with:

```bash
docker run --rm --entrypoint bash "$IMG" -lc '
  SP=$(python3 -c "import sys;print([p for p in sys.path if \"site-packages\" in p][0])")
  for so in $SP/flash_mla/*.so; do
    echo "-- $so"; cuobjdump -lelf "$so" | grep -o -E "sm_[0-9]+[a-z]?" | sort | uniq -c
  done'
```

### 3.3 Common Launch Pattern {#launch-pattern}

The common network environment variables passed into the container in both models are:

```bash
NCCL_IB_DISABLE=1            # No RDMA; socket transport
NCCL_SOCKET_IFNAME=mgbe0_0   # TP traffic only on the 25G data path
GLOO_SOCKET_IFNAME=mgbe0_0   # Control plane on the same interface
NCCL_P2P_DISABLE=1           # No inter-node P2P access
NCCL_DEBUG=WARN
```

- **Rank 0** (`DATA_IP0`): Engine + OpenAI-compatible HTTP API (`:8000`).
- **Rank 1** (`DATA_IP1`): Same command + `--headless` (does not expose the API).
- **Launch order:** For DeepSeek-V4, rank 0 first, then rank 1; for GLM-5.3-Flash, rank 1 first, then rank 0 2 seconds later. The first start can take 7.5–10 min.

---

## 4. Step-by-Step Shared Setup {#shared-setup}

### 4.1 Step 0 — Network Verification {#step0-network}

```bash
# On both nodes
ip -br addr show | grep mgbe
for i in 0 1 2 3; do ethtool mgbe${i}_0 | grep -E 'Speed:|Link detected:'; done
for i in 0 1 2 3; do ethtool -c mgbe${i}_0 | grep -E 'rx-usecs:|tx-usecs:'; done
ping -I mgbe0_0 -c 20 -i 0.01 "$DATA_IP1"    # from rank 0; expect avg < 0.15 ms
```

### 4.2 Step 1 — Memory Budget and Model Selection {#step1-memory}

The values below are calculated over the **122.8 GiB** of total memory visible to Linux/GPU per node:

| Model | Disk size | GPU weights per node* | KV cache | Total (per node) | Remaining out of 122.8 GiB |
|---|---:|---:|---:|---:|---:|
| DeepSeek-V4-Flash-Vision-Exp | 156.3 GiB (~167.8 GB) | **79.37 GiB** | 8.00 GiB (fixed) | **87.37 GiB** | 35.43 GiB |
| GLM-5.3-Flash-FP4-Local | 164.6 GiB (176.71 GB) | **92.17 GiB** | 9.88 GiB | **102.05 GiB** | 20.75 GiB |

*\*The reason the total per-node weight footprint of GLM-5.3-Flash exceeds half of its disk size is that 136 attention modules are dequantized to BF16 during loading and the 2.2 GB DFlash2 draft model is added.*

![Memory and network headroom]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/memory-network-headroom.png' | relative_url }})

*Figure 2 — On the left, the memory budget per node; on the right, live bandwidth usage of TP=2 over `mgbe0_0`.*

During service, OS, runtime and JIT cache bring free system RAM down to ~21–24 GiB for DeepSeek and ~10–12 GiB for GLM. The two models cannot run at the same time; when switching models, shut down the previous container and verify that GPU memory has been freed.

### 4.3 Step 2 — Placing Model Files on the Nodes {#step2-model-files}

**Option A — Local copy on both nodes (GLM path):** If there is enough disk space, this is the fastest method. Copy over the 25G data IP (`-L` resolves symlinks to real files):

```bash
rsync -aL --info=progress2 "$MODEL_DIR/" "$SSH_USER@$DATA_IP1:$MODEL_DIR/"
du -sb "$MODEL_DIR" && find "$MODEL_DIR" -type f | wc -l
```

At ~15.6 Gbps in a single stream, a 165 GiB model copies in ~1.5–2 minutes.

**Option B — Single-copy sharing with NFSv3 (DeepSeek path):** If one node lacks enough disk space, the model can be kept on the other node and shared with NFSv3 (the Tegra kernel supports only v3 for `nfsd`):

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

NFSv3 read speed over `mgbe0_0` was measured at **~1.6 GB/s**; the 156.3 GiB model's weights loaded in 33 seconds. `no_root_squash` should be used only in an isolated lab network.

### 4.4 Step 3 — Runtime Image and JIT Cache {#step3-runtime}

- **Image transfer:** Large Docker images (e.g. 35.8 GB) should be moved over the 25G data IP rather than the management network:
  ```bash
  sudo docker save "$IMG" | ssh "$SSH_USER@$DATA_IP1" "sudo docker load"
  ```
- **JIT cache:** Bind-mount host directories (`/root/.cache/flashinfer`, `/root/.cache/vllm`, `/root/.tilelang`) into the container to persist TileLang/FlashInfer builds; subsequent starts become shorter.
- Containers run offline with `HF_HUB_OFFLINE=1`.

### 4.5 Step 4 — Launch, Health Check and Shutdown {#step4-launch}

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

> **Page cache note:** To release the page cache after large file writes on Thor before launch, you can use `sync && echo 3 | sudo tee /proc/sys/vm/drop_caches`; however, if dirty cache is heavy, wait until `sync` completes.

### 4.6 Step 5 — Shared Benchmark Protocol {#step5-benchmark}

The OpenAI API measurements in which the three models are compared were taken with the same benchmark client under the following protocol:

| Parameter | Value |
|---|---|
| Endpoint | `POST /v1/chat/completions` (streaming) |
| Prompt / output | `prompts.txt` (target ~128 input tokens) / forced **128 output tokens** (`ignore_eos`) |
| Concurrency | 1, 2, 4, 8 (plus 16 for the Qwen reference) |
| Rounds and errors | 1 warm-up + **10 measurement rounds**, `seed=0`, idle server · **0% error** (150 / 150 / 310 requests) |

**Metrics:**
- **Per-user TPS:** `output_tokens / latency` (including TTFT).
- **Decode TPS:** Decode speed excluding TTFT ($\approx 1000 / \text{ITL}$).
- **Total TPS:** `total output tokens / makespan` (computed from raw `requests.csv`; the `RPS` column in the benchmark output reports per-stream speed and was not used as total throughput).

*Tokenizer difference:* The same prompt set yields an average of 145–153 input tokens for DeepSeek, 78–86 for GLM and 125–133 for Qwen because of tokenizer differences. Therefore, cross-model comparison is a "same protocol" comparison; the most reliable analysis is each model's own concurrency curve.

The measurements and the [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) results are also available in the [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}).

---

## 5. Model A — DeepSeek-V4-Flash-Vision-Exp {#model-deepseek}

**Status:** Running on 2× Thor with TP=2; text and vision inference verified.
**Endpoint:** `http://$NODE0:8000/v1` · Model name: `DeepSeek-V4-Flash-Vision-Exp` · Container: `dsv4-vision`.

### 5.1 Model Card and Components {#deepseek-model-card}

| Field | Value |
|---|---|
| Model | `deepseek-ai/DeepSeek-V4-Flash-Vision-Exp` (305B total / 13B active parameters) |
| Size and storage | **156.3 GiB** (~167.8 GB, 48 shards); rank 1 local, rank 0 NFSv3 (`/mnt/dsv4-model`) |
| Architecture | `DeepseekV4ForCausalLM`, 43 layers, 256 routed / 6 active / 1 shared expert, 64 attention heads |
| Precision | FP8 (e4m3, 128×128 block, UE8M0 scale) + FP4 expert weights |
| Context and vision | 1,048,576 tokens (1M, YaRN factor 16); 32-layer vision encoder (patch 14, max 384 tokens) |
| Runtime image | `registry.lazycat.cloud/catdogai/deepseek-v4-flash-vision:runtime-0.3.1-arm64` (vLLM `0.28.1rc1`, PyTorch 2.13, CUDA 13.0) |
| Parallelism and communication | Pure TP=2 (`--pipeline-parallel-size 1`, EP disabled); `mgbe0_0`, master `:29679` |

The base text model uses `DeepseekV4ForCausalLM`; the runtime patch adds the `DeepseekV4ForConditionalGeneration` wrapper for vision support (§3.2, §5.2).

### 5.2 Why Is the Community Runtime Required? {#deepseek-runtime}

Stock vLLM and SGLang images lack the `flash_mla` cubins (`sm_110a`) and MXFP4 FlashInfer support for SM110, and the vision class is loaded only for `deepseek_v41`. The community runtime used (`manateelazycat/DeepSeek-V4-Flash-Vision-Runtime` v0.3.1) includes these patches:

- **`patch_flashmla.py`:** Routes the `FLASHMLA_SPARSE_DSV4` backend to a portable sparse-MLA fallback based on PyTorch SDPA/einsum on SM110.
- **`patch_cutlass_e8m0.py` & `patch_o_proj_sm110.py` & `patch_indexer_sm110.py`:** Cutlass block-FP8 scale conversion, grouped FP8 O-projection and Lightning Indexer SM110 fixes.
- **`vl_model.py`:** `DeepseekV4ForConditionalGeneration` vision support.

The in-image kernel test suite (`/opt/dsv4-thor-tests/test_thor_kernels.py`) passed 5/5. Because the community image carries no official support, pin the image digest and audit the source in production.

### 5.3 Setup and Launch {#deepseek-launch}

Because the original runtime entrypoint pins port `19038`, a corrected entrypoint file (`dsv4-entrypoint.sh`) using `--port 8000` is bind-mounted into the container on both nodes.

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

> **Critical note (Gloo trap):** If `DSV4_SOCKET_IFNAME` is non-empty, the entrypoint sets `GLOO_SOCKET_IFNAME` to `=mgbe0_0`; Gloo does not accept the `=` prefix and crashes with `Unable to find address for: =mgbe0_0`. Therefore, leave `DSV4_SOCKET_IFNAME` **empty** and pass `NCCL_SOCKET_IFNAME` and `GLOO_SOCKET_IFNAME` directly as `mgbe0_0`.

### 5.4 Fixed Settings and Startup Times {#deepseek-settings}

Because of entrypoint validation, `--max-model-len 1048576` and `--max-num-seqs 8` are mandatory. Other key settings: `--max-num-batched-tokens 512`, `--kv-cache-dtype fp8`, `--kv-cache-memory-bytes 8589934592` (fixed 8 GiB), `--attention-backend FLASHMLA_SPARSE_DSV4`, `--linear-backend cutlass`, `--moe-backend marlin`, `--compilation-config` (`FULL_DECODE_ONLY`, capture `[1,2,4]`), `--no-enable-prefix-caching`, `--limit-mm-per-prompt '{"image":1}'`, `--speculative-config` (default DSpark, K=3).

- **First (cold) start:** ~10 min (weight loading 33 s, the rest JIT compilation + CUDA Graph capture).
- **Subsequent start with JIT cache:** ~7.5 min.
- **Memory:** 79.37 GiB GPU weights/rank, 8 GiB KV, ~21–24 GiB free system RAM.

### 5.5 Performance {#deepseek-performance}

**OpenAI API measurement (128 output tokens, 10 rounds, idle; average input 145–153 tokens):**

| C | Per-user TPS | Total TPS | TTFT mean (ms) | TTFT p90 (ms) | ITL mean (ms) | Decode TPS | Latency mean (s) | Successful requests |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **28.75** | 28.55 | 398.6 | 425.0 | 32.15 | 31.34 | 4.48 | 10/10 |
| 2 | 15.18 | 29.98 | 553.1 | 611.7 | 62.46 | 16.13 | 8.49 | 20/20 |
| 4 | 14.06 | 54.82 | 746.6 | 937.0 | 66.21 | 15.22 | 9.16 | 40/40 |
| 8 | 11.57 | **89.92** | 880.6 | 1125.0 | 80.97 | 12.49 | 11.17 | 80/80 |

- **Scaling:** At C8, total speed reaches 89.92 tok/s, a **3.15×** increase over C1.
- **C2 anomaly observation:** At C2, ITL nearly doubles from 32.15 ms to 62.46 ms while total speed stays flat (28.55 → 29.98 tok/s). This shows that batching efficiency is limited at low batch sizes on the Marlin + TCP-TP path.
- **Additional verifications (different runs):** 400-token text output 24.55 tok/s; 640×320 image (244 prompt → 124 output tokens) 18.2 s.

### 5.6 Limitations {#deepseek-limitations}

- The community runtime has no official support; `max-num-seqs=8`, 8 GiB KV and 1M context are fixed.
- Long context (1M) and high-concurrency vision throughput were not measured in this study.

---

## 6. Model B — GLM-5.3-Flash {#model-glm}

**Status:** Running on 2× Thor with TP=2; text, streaming and tool calling verified.
**Endpoint:** `http://$NODE0:8000/v1` · Model name: `glm-5.3-flash-dflash2` · Container: `glm53`.

### 6.1 Model Card and Components {#glm-model-card}

| Field | Value |
|---|---|
| Model | `nvidia/GLM-5.3-Flash-FP4-Local` — **164.6 GiB** (176.71 GB), ModelOpt mixed (MXFP8 + FP8_PB_WO + NVFP4 + W4A16_NVFP4) |
| Draft | `incoai/GLM-5.3-Flash-DFlash2` — 2.2 GB (default draft model used in the setup) |
| Storage | Local copy on both nodes (`/models/glm53` and `/models/glm53-dflash2`) |
| Image | `glm53-thor:dev` (base: `narandill/mjolnir-vllm:v0.35.0rc0.dev`, vLLM 0.34, PyTorch 2.14, CUDA 13.2) |
| Attention / MoE | `FLASHMLA_SPARSE` (KV `fp8_ds_mla`, 32 → 64 head pad) / `FlashInferCuteDSLExperts [w=nvfp4, a=nvfp4]` |
| Limits and mode | `--language-model-only`, `--enforce-eager`, `--max-model-len 131072` (128K), `--max-num-seqs 8`, `--gpu-memory-utilization 0.88` |
| Parallelism and communication | Pure TP=2 (`mp`, `--nnodes 2`); `mgbe0_0`, master `:29501` |

### 6.2 SM110 Patch Stack {#glm-patches}

Because the base vLLM 0.34 image does not support GLM-5.3-Flash on SM110, the `glm53-thor:dev` image was built with three patch groups:

1. **SM110 Sparse MLA + DeepGEMM MQA-logits:** vLLM PR #66897, FlashMLA PR #43 and DeepGEMM PR #58. `_flashmla_C` (`sm_110a`) and `deep_gemm` 2.8.1 (`sm110f` JIT) were compiled; `support_deep_gemm` was left disabled so that only the MQA-logits path is used.
2. **ModelOpt Mixed Checkpoint:** Upstream vLLM PR #68299 and #66882.
3. **BF16 Attention Dequantization (`patch_attn_bf16.py`):** Because the output corrupted (`####`, `i-i-i`) when KDA's mixed-format `in_proj_qkvbfg_a` layer was loaded as MXFP8, 136 attention modules were converted to BF16 during loading.

**Application order:** `apply_vllm_sm110_patches.py` → `patch_flashmla_dtype.py` → `unpatch_deepgemm_gemm.py` → `revert_kv_layout_patches.py` → `vllm-68299.diff` → `vllm-66882.diff` → `patch_attn_bf16.py`.

### 6.3 Setup and Launch {#glm-launch}

The model and draft files are copied to both nodes with `rsync -aL` over 25G. The image is committed and transferred to the other node over 25G. The verified launch order is **first rank 1 (`NODE1`), then rank 0 (`NODE0`) 2 seconds later**:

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

### 6.4 Startup Time, Memory and API Behavior {#glm-startup}

- **Cold start:** ~8–10 min (weight loading + BF16 dequant ~200 s, draft ~0.6 s, TileLang/warmup ~2–3 min, KV mmap ~1 min).
- **Memory:** 92.17 GiB GPU weights; 9.88 GiB KV (391,444 tokens; 2.99× concurrency capacity at 128K context); ~10–12 GiB free system RAM.
- **Draft KV requirement:** Because the draft model is not MLA, `"kv_cache_dtype":"bfloat16"` is mandatory in `--speculative-config`.
- **Reasoning behavior:** Reasoning is always on in the model; `--reasoning-parser glm47` separates the `reasoning` and `content` fields. Short `max_tokens` values (e.g. 128) can truncate the output inside `reasoning` and leave `content` empty; use `max_tokens >= 700` in functional tests.

### 6.5 Performance {#glm-performance}

**OpenAI API measurement — 128K configuration (128 output tokens, 10 rounds, idle; average input 78–86 tokens):**

| C | Per-user TPS | Total TPS | TTFT mean (ms) | TTFT p90 (ms) | ITL mean (ms) | Decode TPS | Latency mean (s) | Successful requests |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **26.62** | 25.94 | 403.2 | 474.2 | 35.65 | 28.05 | 4.93 | 10/10 |
| 2 | 19.27 | 37.35 | 620.1 | 682.6 | 48.39 | 20.66 | 6.77 | 20/20 |
| 4 | 13.49 | 49.79 | 816.8 | 912.1 | 70.83 | 14.12 | 9.82 | 40/40 |
| 8 | 8.50 | **63.30** | 4571.9 | 7757.5 | 87.52 | 11.43 | 15.69 | 80/80 |

- **Scaling:** Total speed increases **2.44×** at C8 relative to C1 (1.92× at C4). The earlier 32K configuration measured 19.00 / 17.30 / 14.13 per user at C1–C4; the corrected run is faster at C1–C2 and comparable at C4, so the earlier ±5% agreement no longer holds.

**Laboratory measurement set** (fixed 123-token Turkish prompt, 128 output tokens, `temperature=0`, `ignore_eos`, streaming, idle server):

| Metric | C1 | C2 | C4 | C8 |
|---|---:|---:|---:|---:|
| Total (tok/s) | **29.06–29.86** | 53.41–54.70 | 91.47–98.63 | **150.76–159.86** |
| Per user (tok/s) | 29.07–29.87 | 26.71–27.36 | 23.34–25.58 | 19.40–20.38 |
| TTFT mean (ms) | 393–405 | 631–643 | 831–879 | 1317–1413 |

- **External 2×DGX Spark NVFP4 reference (128/128, vLLM, different benchmark layout):** C1 25.95 tok/s (TTFT 395 ms), C4 14.47 tok/s, C8 11.88 tok/s (TTFT 4300 ms). In the laboratory run, 2× Thor outperformed this reference across C1–C8.
- **Difference between the API measurement (26.62) and the laboratory measurement (29.1–29.9) for GLM-5.3-Flash:** The two sets use different prompt sets (~80 vs fixed 123 tokens), different reasoning token distributions and different measurement methodologies (10-round average vs repeated range), so they are reported separately.

### 6.6 Limitations {#glm-limitations}

- Because of `--enforce-eager`, CUDA Graph is disabled; there is potential for decode performance improvement.
- `--language-model-only` disables the vision tower; 128K long-context performance has not been measured separately.

---

## 7. Comparison, Decision Guide and Discussion {#comparison}

### 7.1 Comparison of the Three Models (OpenAI API Measurement) {#three-model-comparison}

| Model | C1 per user | C1 total | C4 total | C8 total | C16 total | C1 TTFT | C1 ITL |
|---|---:|---:|---:|---:|---:|---:|---:|
| DeepSeek-V4-Flash-Vision-Exp | 28.75 | 28.55 | 54.82 | **89.92** | — | 398.6 ms | 32.15 ms |
| GLM-5.3-Flash | 26.62 | 25.94 | 49.79 | 63.30 | — | 403.2 ms | 35.65 ms |
| Qwen3.8-Flash-Next (ref.) | **48.69** | 48.60 | 110.78 | 162.32 | **219.17** | 274.9 ms | 18.54 ms |

![Total and per-user throughput]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/throughput-vs-concurrency.png' | relative_url }})

*Figure 3 — OpenAI API measurement: per-user (left) and total (right) output speed.*

![TTFT and ITL]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/latency-vs-concurrency.png' | relative_url }})

*Figure 4 — TTFT (mean line, mean→p90 band) and mean ITL.*

### 7.2 Key Takeaways {#key-takeaways}

1. **RDMA-less TP=2 is practical:** With the right interrupt coalescing setting (16/32), 156–165 GiB models that do not fit on a single Thor can be served at production speeds on two nodes.
2. **The bottleneck is not bandwidth but latency and SM110 software support:** Live TP traffic stays around ~0.6 Gbps, while model-specific kernel/patch stacks are mandatory for SM110.
3. **Scaling varies by architecture:** The C8/C1 total speed increase is 3.15× for DeepSeek, 2.44× for GLM and 3.34× for Qwen (4.51× at C16). The ITL jump at C2 for DeepSeek (32 → 62 ms) reflects the Marlin + TCP-TP batching limit, while the ITL increase at C8 for GLM (88 ms) reflects the cost of eager mode.
4. **The memory budget prevents running models concurrently:** Per node, 71–83% of the 122.8 GiB of memory is consumed by a single model.
5. **The speed ordering reflects architecture and precision differences:** The Qwen > DeepSeek > GLM order reflects parameter count, precision format and input token length differences, not model quality.

### 7.3 Decision Guide: Which Setup, When? {#decision-guide}

| Need / scenario | Recommended setup | Considerations |
|---|---|---|
| Vision understanding + very long context (1M), large MoE | **DeepSeek-V4-Flash-Vision-Exp** (TP=2) | Community runtime (no official support); KV fixed at 8 GiB and `max_num_seqs=8` |
| Text, tool calling, 128K context | **GLM-5.3-Flash** (TP=2) | `--enforce-eager` active; reasoning always on; vision tower disabled |
| Highest C1 speed and high concurrency | **Qwen3.8-Flash-Next** (TP=2, ref.) | The setup in the [Qwen3.8-Flash-Next scaling study]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/' | relative_url }}) applies |
| If the model fits on a single Thor | **Single node or 2 independent replicas (DP)** | No network latency; two replicas give 2× total throughput |
| Serving two large models at once | **Not possible on the same two nodes** | The per-node memory budget is tight for a single large model |

### 7.4 Measurement Limitations {#measurement-limitations}

- The measured setups were run with the models' default speculative decoding configuration (`--speculative-config`); baseline performance with speculative decoding disabled is outside the scope of this study.
- A single measurement session (10 rounds) was taken per model; power/thermal throttling under sustained load was not monitored.
- The prompt set produces different input lengths across tokenizers.
- Long context (128K–1M), vision throughput, tool-calling load and PP/EP alternatives are outside the scope of this study.
- In GLM-5.3-Flash, the difference between the API measurement (26.62 tok/s) and the laboratory measurement (29.1–29.9 tok/s) has not been decomposed by component.

---

## 8. Troubleshooting: Error → Solution Table {#troubleshooting}

| Symptom / Error | Cause | Solution |
|---|---|---|
| `RuntimeError: Unable to find address for: =mgbe0_0` (Gloo) | If `DSV4_SOCKET_IFNAME` is set, the entrypoint prepends `=` to `GLOO_SOCKET_IFNAME` | Leave `DSV4_SOCKET_IFNAME` empty; pass `NCCL_SOCKET_IFNAME` and `GLOO_SOCKET_IFNAME` as plain `mgbe0_0` (§5.3) |
| Launch hangs / NCCL selects the wrong interface | `NCCL_SOCKET_IFNAME` missing or master on the management IP | Use the `mgbe0_0` interface and the `DATA_IP0` address; verify with `ip route get $DATA_IP1` |
| DeepSeek API opens on `19038`, `8000` is closed | The original entrypoint pins the port to `19038` | Bind-mount the entrypoint copy containing `--port 8000` |
| DeepSeek `max_model_len` / `max_num_seqs` error | Runtime validation pins these values | Keep `1048576` and `8` |
| `No valid attention backend ... kv_cache_dtype=fp8_ds_mla, use_mla=False` | The DFlash2 draft model is not MLA | Add `"kv_cache_dtype":"bfloat16"` to `SPEC_CONFIG` |
| GLM output corrupted (`####`, `i-i-i` repetitions) | KDA attention projection loaded as MXFP8 | Apply the `patch_attn_bf16.py` patch (136 modules to BF16) |
| `NotImplementedError` (flashinfer_mxfp4) / FlashMLA unsupported | The image lacks the `sm_110a` kernel | Use the patched runtime/image; check with `cuobjdump -lelf` before downloading (§3.2) |
| GLM `content` empty with short `max_tokens` | Reasoning is always on; output is truncated in the `reasoning` field | Use `max_tokens >= 700` in tests |
| First launch takes ~10 min | TileLang/FlashInfer JIT compilation + CUDA Graph capture | Watch with `docker logs -f`; bind-mount JIT cache directories |
| `drop_caches` blocks for a long time | Dirty page cache after large writes | Do not start the container until `sync` completes |
| Benchmark results fluctuate / GPU hangs | Running parallel GPU/NCCL tests while the service is live | Run measurements on an idle server; run heavy memory tests with the service stopped |
| NCCL 5 KB all-reduce ~0.8 ms, TTFT high | Interrupt coalescing not applied (`512/256`) | Check `ethtool -c mgbe0_0` → `16/32` and the status of `thor-mgbe-coalesce.service` |
| No disk space for the model on rank 0 | Local NVMe free space insufficient | Keep the model on rank 1 and share it with NFSv3 (§4.3) |

---

## 9. Conclusion and Roadmap {#conclusion}

### 9.1 Conclusion {#conclusion-summary}

Large MoE models that do not fit on a single Jetson AGX Thor can be served on two Thors with **pure TP=2 without RDMA** when network latency is optimized (interrupt coalescing 16/32). The DeepSeek-V4-Flash-Vision-Exp (C1 28.75 / C8 total 89.92 tok/s) and GLM-5.3-Flash (C1 26.62 / C8 total 63.30 tok/s; lab C8 150.8–159.9 tok/s) setups confirm this. Three factors determine success: **low small-message latency**, **SM110-specific kernel/patch support** and **tight memory budget management**.

### 9.2 Recommended Next Steps {#next-steps}

- **GLM-5.3-Flash:** 128K long-context measurement; CUDA Graph and `--async-scheduling` tests with `--enforce-eager` removed.
- **DeepSeek-V4:** Root-cause analysis of the C2 ITL jump (32 → 62 ms); long-context (32K–1M) and vision throughput measurements.
- **Common:** `NCCL_ALGO=Ring` A/B test; DP vs TP=2 comparison for models that fit on a single node; power/thermal profiling under sustained load.

### 9.3 New Model Onboarding Checklist {#onboarding-checklist}

1. **Size:** Choose TP=2 if the model does not fit on a single node (prefer DP if it fits).
2. **SM110 support:** Verify `sm_110a` cubins and MoE backend compatibility in the image with `cuobjdump -lelf`.
3. **Memory and disk:** Verify that weights/rank + KV fit within 122.8 GiB; plan a local copy or NFSv3.
4. **Network:** Verify the four 25G ports, MTU 8966, coalescing 16/32 and ping < 0.15 ms prerequisite.
5. **Verification:** Run `/health`, `/v1/models`, smoke tests and the idle C1–C8 OpenAI API benchmark; archive with `requests.csv`.

---

## Appendix A — Reference Lab Values {#appendix-a}

| Variable / Item | Reference value |
|---|---|
| `NODE0` (rank 0, API) / `NODE1` (rank 1, headless) | `192.168.1.111` / `192.168.1.110` (`SSH_USER=openzeka`) |
| `mgbe0_0` data path | rank 0: `192.168.10.10/24` · rank 1: `192.168.10.11/24` |
| Coalescing & services | `rx-usecs 16, tx-usecs 32` · `thor-net-tune.service`, `thor-mgbe-coalesce.service` |
| DeepSeek-V4 | Image: `deepseek-v4-flash-vision:runtime-0.3.1-arm64` · Port: `29679` · Container: `dsv4-vision` |
| GLM-5.3-Flash | Image: `glm53-thor:dev` · Port: `29501` · Container: `glm53` · `MAX_MODEL_LEN=131072` |

## Appendix B — Smoke Tests (curl) {#appendix-b}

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

## Appendix C — Flag and Environment Variable Glossary {#appendix-c}

| Variable / Flag | Applies to | Meaning |
|---|---|---|
| `NCCL_IB_DISABLE=1` | Both models | RDMA/IB disabled; socket transport mandatory |
| `NCCL_SOCKET_IFNAME=mgbe0_0` | Both models | NCCL 25G data path interface |
| `GLOO_SOCKET_IFNAME=mgbe0_0` | Both models | Gloo control plane interface (without `=` prefix) |
| `NCCL_P2P_DISABLE=1` | Both models | Inter-node P2P disabled |
| `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1` | Both models / GLM | Offline operation |
| `VLLM_KV_CACHE_LAYOUT=BLHNC` | GLM | Hybrid KDA/MLA KV layout |
| `VLLM_ENGINE_READY_TIMEOUT_S=3600` | GLM | Timeout for long startups |
| `DSV4_SOCKET_IFNAME` | DeepSeek | **Leave empty** (Gloo trap, §5.3) |
| `--tensor-parallel-size 2 --nnodes 2` | vLLM | Two-node pure TP=2 |
| `--distributed-executor-backend mp` | vLLM | Multi-process distribution |
| `--headless` | vLLM (rank 1) | Join as a worker without exposing the API |
| `--speculative-config` | vLLM | Default draft configuration used in the setup |
| `--attention-backend` | vLLM | DeepSeek: `FLASHMLA_SPARSE_DSV4`; GLM: `FLASHMLA_SPARSE` |
| `--moe-backend` | vLLM | DeepSeek: `marlin`; GLM: `auto` (FlashInfer CuteDSL NVFP4) |
| `--enforce-eager` | GLM | CUDA Graph disabled |
| `--language-model-only` | GLM | Vision tower disabled |

## Appendix D — Sources and Data Map {#appendix-d}

**External Sources**
- DeepSeek-V4-Flash-Vision-Exp: https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp
- DeepSeek-V4-Flash-Vision Runtime (community, SM110-patched): https://huggingface.co/manateelazycat/DeepSeek-V4-Flash-Vision-Runtime
- FlashMLA: https://github.com/deepseek-ai/FlashMLA
- GLM-5.3-Flash-FP4-Local: https://huggingface.co/nvidia/GLM-5.3-Flash-FP4-Local
- GLM-5.3-Flash DFlash2 draft: https://huggingface.co/incoai/GLM-5.3-Flash-DFlash2
- vLLM PR #66897, #68299, #66882; FlashMLA PR #43; DeepGEMM PR #58
- NVIDIA Jetson Linux Developer Guide (`nvidia,tegra264-mgbe.yaml`)
- LLM Benchmark Tool: https://github.com/openzeka/llm-benchmark

**Project Data and Chart Files**
- `papers/jetson-agx-thor-multinode-tp2-inference/assets/make_charts.py` and `papers/jetson-agx-thor-multinode-tp2-inference/assets/*.png` (4 figures)
- `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/DeepSeek-V4-Flash-Vision-Exp_results_TP2/`, `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/glm-5.3-flash-dflash2/`, `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/Qwen3.8-Flash-Next-NVFP4-DFlash2-TP2/` (raw CSV/JSON benchmark outputs)
