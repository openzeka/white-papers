# OpenZeka AI Infrastructure White Papers

**Real hardware. Real workloads. Measured results.**

OpenZeka White Papers is a public collection of hands-on AI infrastructure research, benchmark studies, deployment guides, and architecture analyses produced by OpenZeka.

The work published here is based on systems we **deploy, configure, benchmark, troubleshoot, and operate ourselves**. The goal is to go beyond datasheet specifications and answer practical engineering questions about LLM inference, GPU systems, multi-node scaling, networking, capacity planning, and production AI infrastructure.

**White Papers:** https://whitepapers.openzeka.com/papers/  
**OpenZeka:** https://openzeka.com/en

---

## Research & Engineering Library

Benchmarks, deployment guides, and architecture studies based on real AI infrastructure.

| Title | Topic | Platform |
|---|---|---|
| [Local LLM Usage Guide](https://whitepapers.openzeka.com/papers/local-llm-guide/) | Hardware → model → software decision guide | Jetson, RTX PRO, DGX Spark, DGX/HGX |
| [Supply Chain Attacks in LLM Runtime Environments](https://whitepapers.openzeka.com/papers/llm-supply-chain-security/) | Supply chain attacks on open-weight models, inference engines, chat templates, adapters, agents and MCP servers: real incidents, a control matrix, an acceptance procedure and a hardening checklist | Local and API-based LLM deployments (vLLM, SGLang, llama.cpp, Ollama) |
| [LLM Quantization Selection Guide](https://whitepapers.openzeka.com/papers/llm-quantization-selection/) | Quantization selection: workload × format × GPU architecture × checkpoint reliability, with the selection flow and case examples | NVIDIA Ampere → Blackwell (Jetson, RTX, DGX) |
| [How LLM Inference Works: Measuring and Estimating Performance](https://whitepapers.openzeka.com/papers/how-llm-inference-works/) | What sets TTFT and decode speed (memory bandwidth and compute, MoE, attention designs, tensor parallelism, speculative decoding, load), what a 128-token benchmark measures of each, and Spark-calibrated estimates up to 64K tokens, with preliminary estimates on other devices | DGX Spark (GB10), DGX B300, RTX PRO 6000, Jetson Thor |
| [Engram Offloading in LLM Inference](https://whitepapers.openzeka.com/papers/conditional-memory-offloading/) | Large embedding tables read a few rows per token: offloading them to host RAM or NVMe, with measured results | DGX Spark, RTX PRO 6000; DGX B300 memory architecture |
| [NVIDIA DGX B300 vs GB300 NVL72 Cluster Architecture Comparison](https://whitepapers.openzeka.com/papers/b300-gb300-cluster-architecture/) | Blackwell Ultra architecture comparison and workload-based platform selection | NVIDIA DGX B300 and GB300 NVL72 |
| [DGX Spark 2-Node AI Cluster Setup Guide](https://whitepapers.openzeka.com/papers/dgx-spark-2node-cluster-setup/) | Point-to-point topology, RoCEv2/RDMA and sparkrun | 2× NVIDIA DGX Spark (GB10) |
| [DGX Spark 3-Node AI Cluster Setup Guide](https://whitepapers.openzeka.com/papers/dgx-spark-3node-cluster-setup/) | Ring/mesh topology, RoCEv2/RDMA and sparkrun | 3× NVIDIA DGX Spark (GB10) |
| [DGX Spark 4-Node AI Cluster Setup Guide](https://whitepapers.openzeka.com/papers/dgx-spark-4node-cluster-setup/) | Switch-based cluster, RoCEv2/RDMA, sparkrun and NAS | 4× NVIDIA DGX Spark (GB10) |
| [DGX Spark HPC Developer Kit Setup Guide](https://whitepapers.openzeka.com/papers/dgx-spark-hpc-developer-kit-setup/) | Switchless four-Spark ring: ring addressing, RDMA tests, sparkrun and a TP4 model | 4× NVIDIA DGX Spark (GB10) |
| [DGX Spark 8-Node AI Cluster Setup Guide](https://whitepapers.openzeka.com/papers/dgx-spark-8node-cluster-setup/) | Switch-based cluster, RoCEv2/RDMA, sparkrun and NAS | 8× NVIDIA DGX Spark (GB10) |
| [DGX Spark 8-Node Switchless Ring Setup Guide](https://whitepapers.openzeka.com/papers/dgx-spark-8node-switchless-ring-setup/) | Switchless eight-Spark ring: cabling, link check, addressing, RDMA tests, sparkrun and a TP8 model | 8× NVIDIA DGX Spark (GB10) |
| [Qwen3.6-27B DGX Spark Benchmark](https://whitepapers.openzeka.com/papers/qwen3.6-27b-dgx-spark-benchmark/) | LLM quantization comparison: FP8, AWQ, NVFP4 and MTP | NVIDIA DGX Spark (GB10) |
| [Qwen3.6-27B DGX Spark Cluster Scaling](https://whitepapers.openzeka.com/papers/qwen3.6-27b-dgx-spark-scaling/) | Multi-node scaling (TP1/TP2/TP4) and SLO-driven capacity planning | 1× / 2× / 4× NVIDIA DGX Spark (GB10) |
| [KV Cache Offloading with LMCache in LLM Inference](https://whitepapers.openzeka.com/papers/kv-cache-offloading-lmcache/) | Repeated contexts and a KV cache bigger than GPU memory: three cache tiers (GPU, CPU, NVMe), measured TTFT and the settings to verify before production | NVIDIA DGX Spark (GB10) |
| [Network Link Speed for Tensor-Parallel Inference on DGX Sparks (200G vs 100G)](https://whitepapers.openzeka.com/papers/dgx-spark-link-speed-tensor-parallel/) | What tensor parallelism sends over the network, the estimated 100G penalty, a measured 200G vs emulated 100G comparison with GLM-5.3 at TP8, and real 100G links measured with GLM-5.3-Flash at TP4 | 8× / 4× NVIDIA DGX Spark (GB10) |
| [TP4 Inference on a 4× DGX Spark Cluster Without a Switch](https://whitepapers.openzeka.com/papers/dgx-spark-switchless-ring-tensor-parallel/) | How to move a working four-Spark TP4 recipe from a 200G switch to a direct ring, with NCCL settings and measured first-token latency and decode speed for vLLM and SGLang. | 4× NVIDIA DGX Spark (GB10) |
| [TP8 Inference on an 8× DGX Spark Cluster Without a Switch](https://whitepapers.openzeka.com/papers/dgx-spark-8node-switchless-ring-tensor-parallel/) | Why a direct ring of eight Sparks serves a TP8 model like a 200G switch, the measurements with a 1.1-trillion-parameter model, and which expert parallelism works without a switch | 8× NVIDIA DGX Spark (GB10) |
| [The First Open-Weight Alternatives to Jev](https://whitepapers.openzeka.com/papers/jev-open-weight-alternatives/) | Six open-weight typed-decision models compared: accuracy, calibration, option-order sensitivity and latency | NVIDIA DGX Spark (GB10) |
| [System One in Production](https://whitepapers.openzeka.com/papers/system-one-production-readiness/) | Six typed-decision models from 0.6B to 27B with vLLM and SGLang: Turkish accuracy, confidence calibration, paraphrase consistency, multimodal limits, engine portability and production thresholds | NVIDIA DGX Spark (GB10) |
| [DeepSeek-V4.1-Flash 4× DGX Spark Deployment](https://whitepapers.openzeka.com/papers/deepseek-v4.1-flash-4spark-deployment/) | 763B MoE model with TP4: vLLM build chain, SM121 patches, Engram-on-disk, DSpark speculative decoding | 4× NVIDIA DGX Spark (GB10) |
| [DeepSeek-V4.1-Flash 8× DGX Spark TP8 Deployment](https://whitepapers.openzeka.com/papers/deepseek-v4.1-flash-8spark-deployment/) | 763B MoE model with TP8: 300K Engram-in-memory vs 1M Engram-on-disk, NCCL optimization, TP4 comparison | 8× NVIDIA DGX Spark (GB10) |
| [GLM-5.4 754B NVFP4 on 8× DGX Spark: SM12x Patch Stack, Humming MoE and MTP](https://whitepapers.openzeka.com/papers/glm-5.4-nvfp4-8spark-deployment/) | 754B loop transformer with TP8: sm12x patches, Humming W4A16 MoE, MTP k=2, CUDA graphs, 262K context | 8× NVIDIA DGX Spark (GB10) |
| [Kimi K3 Inference Benchmark on DGX-B300](https://whitepapers.openzeka.com/papers/kimi-k3-dgx-b300-inference-benchmark/) | vLLM vs SGLang and direct vs speculative decoding | NVIDIA DGX-B300, 8× Blackwell Ultra, TP=8 |
| [4×25GbE Networking and NCCL Low-Latency Optimization on Jetson AGX Thor](https://whitepapers.openzeka.com/papers/jetson-agx-thor-4x25gbe-nccl-latency/) | Two-node cluster: 4×25GbE bandwidth tuning, AF_XDP verification, and hardware interrupt coalescing that cuts small-message NCCL all-reduce latency by about 7× | 2× NVIDIA Jetson AGX Thor |
| [Scaling Qwen3.8-Flash-Next NVFP4 on NVIDIA Jetson AGX Thor](https://whitepapers.openzeka.com/papers/qwen3.8-flash-next-agx-thor-scaling/) | Qwen3.8-Flash-Next NVFP4 scaling on Jetson AGX Thor: single-device NEXTN vs. DFlash2 and 2×Thor TP=2 with PLE in GPU, up to 16 concurrent users | 1×/2× NVIDIA Jetson AGX Thor |
| [Multi-Node LLM Inference on Jetson AGX Thor](https://whitepapers.openzeka.com/papers/jetson-agx-thor-multinode-tp2-inference/) | DeepSeek-V4-Flash-Vision-Exp and GLM-5.3-Flash at TP=2 on 2×Thor without RDMA: setup, SM110 patches, measured performance and memory budget | 2× NVIDIA Jetson AGX Thor |
| [Bonding the 4×25GbE Ports on Jetson AGX Thor Without a Kernel Build, and Making NCCL Use Them](https://whitepapers.openzeka.com/papers/jetson-agx-thor-4x25gbe-bonding-nccl/) | Bonding module built from the kernel headers, the four 25GbE ports in one link, NCCL settings that spread transfers over all four ports (about 1.9 to 3.4 GB/s), and the measured effect on a TP=2 model | 2× NVIDIA Jetson AGX Thor |
| [Switchyard + mini-swe-agent: Success–Cost Comparison on 50 SWE-bench Verified Tasks](https://whitepapers.openzeka.com/papers/switchyard-mini-swe-agent-swebench/) | Switchyard routing between a paid API model and a local DGX Spark model on 50 SWE-bench Verified tasks with mini-swe-agent: success, cost, duration and routing behaviour of big-only, small-only, auto and plan-execute | NVIDIA DGX Spark (GB10), DeepSeek API |
| [LLM Inference Benchmark Explorer](https://whitepapers.openzeka.com/llm-inference-benchmarks/) | Interactive table of every LLM configuration we have measured: filter, set your own latency and speed targets, read the supported concurrency and estimated user capacity | DGX Spark (1–8 nodes), DGX B300, RTX PRO 6000, Jetson Thor |
| [CV Inference Benchmark Explorer](https://whitepapers.openzeka.com/cv-inference-benchmarks/) | Interactive computer-vision benchmark: sustained FPS per device and model, and how many cameras it carries at your target FPS | DGX Spark (GB10), Jetson AGX Thor, Jetson Orin Nano, RTX 3060, RTX 3090 |
| [VLM Inference Benchmark Explorer](https://whitepapers.openzeka.com/vlm-inference-benchmarks/) | Interactive vision-language model benchmark: how many cameras each configuration keeps up with at your target response time, by image size | Jetson AGX Thor, DGX Spark, RTX PRO 6000 Blackwell, Jetson AGX Orin 32GB, Jetson Orin NX 16GB |
| [Device Advisor](https://advisor.openzeka.com/?lang=en) | Describe your cameras and pick a vision-language model: the smallest measured device that keeps up, and the resulting stream played back as a live timeline | Jetson AGX Thor, DGX Spark, RTX PRO 6000 Blackwell, Jetson AGX Orin 32GB, Jetson Orin NX 16GB |

---

## What We Study

AI infrastructure performance cannot be understood from a single specification or tokens-per-second number.

Our work focuses on questions such as:

- How many concurrent users can a system realistically serve?
- What happens to TTFT, ITL, TPS, and request latency as concurrency increases?
- How efficiently does inference scale across multiple GPUs or multiple nodes?
- When does speculative decoding improve performance, and when does its overhead become a bottleneck?
- Can tensor parallelism operate effectively over a 200 Gb/s RDMA Ethernet fabric?
- When is tensor parallelism preferable to independent replicas?
- How should GPU, memory, networking, inference engine, quantization, and model architecture be evaluated together?
- Which model components can move to host RAM or NVMe while retaining useful inference performance?
- What are the practical differences between server-scale and rack-scale AI architectures?
- How should small multi-node AI clusters actually be connected, configured, validated, and operated?

Where applicable, the repository includes benchmark data, charts, configuration details, test methodology, and implementation screenshots.

---

# Interactive Benchmark Explorers

## LLM Inference Benchmark Explorer

**Every LLM configuration we have measured, in one filterable table.**

The Explorer collects OpenZeka's LLM serving measurements across NVIDIA DGX B300,
one- to eight-node DGX Spark clusters, RTX PRO 6000 Blackwell and Jetson AGX Thor,
and grows as new models, engines and hardware are tested.

A row is a **complete deployment configuration**, not a model: hardware,
quantization, inference engine (vLLM or SGLang), TP/DP/PP topology and
speculative decoding are all part of what was tested.

You set the targets, and the table answers:

- **Your own service targets** — a maximum TTFT and a minimum per-request TPS.
  Every row is re-evaluated against them.
- **Max C** — the highest measured concurrency at which the configuration still
  meets both targets.
- **Estimated chat and agentic capacity** — how many *people* a configuration
  might serve: the smaller of a **speed limit** (Max C × a usage multiplier you
  can change) and a **KV cache memory limit** (how many sessions of your chosen
  context length fit in the memory left after the model weights). The cache size
  per token and the weight size come from each model's published configuration
  and the checkpoint the run served, both pinned in `_tools/model_meta/`. An icon
  shows which limit applies. This is an estimate, not a measured user count.
- **Full sweep per row** — TTFT, per-request TPS and aggregate throughput at
  every concurrency level, with pass/fail against your targets.
- **Model capability context** — Intelligence Index scores from
  [ai-leaderboard.dev](https://www.ai-leaderboard.dev), next to the measured
  speed.

Measurement protocol: [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark),
128 input and 128 output tokens, ten rounds per level across different prompt
topics, concurrency `1, 2, 4, 8, 16, 32, 64`, mean values. The page explains how
to read the figures at other prompt lengths — and what the table does not
replace: a production load test on your own workload.

The same data also powers the benchmark table on [openzeka.com](https://openzeka.com/en).

**[Open the LLM Inference Benchmark Explorer →](https://whitepapers.openzeka.com/llm-inference-benchmarks/)**

---

## CV Inference Benchmark Explorer

**How many cameras can this device run this model on, and at what frame rate?**

Pick a device and a detection model, set the frame rate you consider acceptable,
and the table shows the sustained FPS for every measured configuration, how it
falls as cameras are added, and how many cameras the device carries at your
target. Measured with the Cordatus Inference Engine on DeepStream, across
DGX Spark (GB10), Jetson AGX Thor, Jetson AGX Orin 64GB, Jetson Orin NX 16GB,
Jetson Orin Nano, RTX 3060 and RTX 3090.

**[Open the CV Inference Benchmark Explorer →](https://whitepapers.openzeka.com/cv-inference-benchmarks/)**

---

## VLM Inference Benchmark Explorer

**How many cameras can this device watch with this vision-language model?**

Pick the image size your cameras send and the longest a camera may wait for its
answer to start, and the table shows the mean TTFT (time to first token, in ms)
and the per-camera speed for every measured configuration, and how many cameras
it keeps up with. Each camera has one request in flight, so concurrency is the
number of cameras. Measured with llama.cpp and vLLM on Jetson AGX Thor, DGX
Spark, RTX PRO 6000 Blackwell, Jetson AGX Orin 32GB and Jetson Orin NX 16GB, with
one to 256 images per request from 480p to 2K.

**[Open the VLM Inference Benchmark Explorer →](https://whitepapers.openzeka.com/vlm-inference-benchmarks/)**

---

## Device Advisor

**Which device should I buy, and what will the stream actually look like?**

The question the VLM explorer answers one row at a time, asked the other way
round. Say how many cameras you have, how large their images are and which
vision-language model you want to run; the page names the smallest device we
have measured that answers every camera within your target, and then plays that
answer back as a timeline — one lane per camera, a band for every request, and
the frames piling up in between.

It reads the same measurements as the VLM explorer, so nothing new is published
for it: a figure between two measured camera counts is interpolated and marked
as such, and nothing is extrapolated past the highest count a configuration was
tested at. The timeline is a projection, not a running system.

**[Open the Device Advisor →](https://advisor.openzeka.com/?lang=en)**

---

# Featured Research

## Switchyard + mini-swe-agent on 50 SWE-bench Verified Tasks

**Four Switchyard routing strategies on 50 tasks · plan-execute: 45/50 at $1.60 vs big-only 48/50 at $4.26 · 62.5% lower total cost, similar duration (82.0 vs 75.5 min)**

This study compares four NVIDIA NeMo Switchyard routing configurations on 50 SWE-bench Verified tasks run with mini-swe-agent: strong API only (`big-only`), local Muse-Glimmer model only (`small-only`), `auto` (efficient-first) and `plan-execute` (capable-first + efficient_sticky), with DeepSeek-V4.1-Flash-1214 as the paid API model and Muse-Glimmer-1.5-30B-NVFP4 on a DGX Spark as the local model. `plan-execute` preserves success close to the API-only arm (45/50 vs 48/50; not statistically significant) while cutting total cost by 62.5%, and `auto` proves both less successful and more expensive; raw token counts, routing decision counters and matched failure analysis are included.

**[Read the Switchyard routing study →](https://whitepapers.openzeka.com/papers/switchyard-mini-swe-agent-swebench/)**

---

## GLM-5.4 754B NVFP4 on 8× DGX Spark

**754B loop transformer · NVFP4 routed experts via Humming indexed GEMM (W4A16) · MTP k=2 with CUDA graphs · 19.11 TPS at C=1**

This study brings up GLM-5.4 (754B), a loop transformer with NVFP4 routed experts, on eight DGX Sparks at TP8. The stock vLLM image has no `sm_121` cubins, so a compatibility image adds Triton sparse-MLA, capture-safe MoE fallbacks and native operation paths; Humming's indexed GEMM runs the FP4 weights with BF16 activations, and MTP k=2 with a Triton draft layer is served with CUDA graphs and a 262,144-token context. The measured 128-output-token benchmark reaches 19.11 TPS at C=1, 14.98 TPS at C=2 and 11.32 TPS at C=4, with 28.49 GiB of `fp8_ds_mla` KV cache and 40/40 valid requests at the highest concurrency.

**[Read the GLM-5.4 8× DGX Spark deployment study →](https://whitepapers.openzeka.com/papers/glm-5.4-nvfp4-8spark-deployment/)**

---

## Multi-Node LLM Inference on Jetson AGX Thor

**DeepSeek-V4-Flash-Vision-Exp and GLM-5.3-Flash · Pure TP=2 over 4×25GbE without RDMA · SM110 patches and memory budget**

This study deploys two large MoE models that do not fit on a single Jetson AGX Thor — DeepSeek-V4-Flash-Vision-Exp (156.3 GiB) and GLM-5.3-Flash (164.6 GiB) — with pure tensor parallelism on two Thors over a direct 4×25GbE link. It documents the SM110 kernel and patch stacks, NFSv3/local model placement and launch sequence, and measures C1–C8 with the LLM Benchmark Tool: DeepSeek-V4 reaches 28.75 tok/s per user at C1 and 89.92 tok/s total at C8, while GLM-5.3-Flash reaches 26.62 tok/s at C1 and 63.30 tok/s total at C8; live TP traffic stays near 0.6 Gbps, making small-message latency, not bandwidth, the network limit.

**[Read the Jetson AGX Thor multi-node TP=2 study →](https://whitepapers.openzeka.com/papers/jetson-agx-thor-multinode-tp2-inference/)**

---

## Scaling Qwen3.8-Flash-Next NVFP4 on NVIDIA Jetson AGX Thor

**Single-device NEXTN (MTP-3) vs. DFlash2 · 2×Thor TP=2 with PLE in GPU memory · Up to 16 concurrent users at 219.2 tok/s total**

This study compares three setups for the ~180B-parameter (6B active) Qwen3.8-Flash-Next NVFP4 model on Jetson AGX Thor with a fixed 128-input/128-output benchmark. On a single device, switching from NEXTN (MTP-3) to the external DFlash2 draft raises per-user speed by 19–23% and lowers ITL by 16–24%, but at 8 concurrent requests the mean TTFT jumps from 680 ms to 1302 ms. Joining two Thors with TP=2 over 25GbE, moving the 47.7 GiB PLE table from NVMe into GPU memory and applying MGBE interrupt coalescing lifts total output at 8 concurrent requests from 120.5 to 162.3 tok/s (+34.7%) and brings TTFT back to 569 ms, with 219.2 tok/s total output at 16 concurrent users.

**[Read the Qwen3.8-Flash-Next Jetson AGX Thor scaling study →](https://whitepapers.openzeka.com/papers/qwen3.8-flash-next-agx-thor-scaling/)**

---

## 4×25GbE Networking and NCCL Low-Latency Optimization on Jetson AGX Thor

**Two-node Jetson AGX Thor cluster · 4×25GbE bandwidth tuning · Hardware interrupt coalescing · ~7× lower 5 KB NCCL all-reduce latency**

The four 25GbE MGBE interfaces on Jetson AGX Thor are four independent 25 Gbps links, not one 100 Gbps interface. This study measures TCP and AF_XDP Zero-Copy performance, checks for native RoCE/RDMA support, and shows how multi-threaded NAPI, IRQ affinity and DMA-FQ tuning raise four-port TCP throughput to 67–69 Gbps. It then identifies hardware interrupt coalescing as the real bottleneck for small messages: lowering it at runtime, with no DTB or kernel-module change, brings ping RTT from ~0.84 ms to ~0.05 ms and a 5 KB NCCL all-reduce from 0.843 ms to 0.119 ms, with persistence across reboots through a systemd service or NetworkManager `pre-up.d` dispatcher.

**[Read the Jetson AGX Thor 4×25GbE and NCCL latency study →](https://whitepapers.openzeka.com/papers/jetson-agx-thor-4x25gbe-nccl-latency/)**

---

## Engram Offloading in LLM Inference

**763B DeepSeek on 4× DGX Spark · A 132.7 GB Qwen checkpoint on one device · Same-hardware Engram placement comparison on 8× DGX Spark**

This guide explains why large n-gram embedding tables can sit in host RAM or on
NVMe while attention and the remaining model computation stay on the GPU. It
connects the access pattern to the memory hierarchies of DGX Spark, RTX PRO 6000
and DGX B300, then evaluates the measured deployments.

The two 8-Spark DeepSeek configurations compare Engram in memory with Engram on
NVMe: the disk configuration reports about 21 GB more KV-cache allocation per
node, with lower measured TPS. The 4-Spark DeepSeek and single-device Qwen runs
show useful inference from checkpoints that exceed the available model-weight
memory; each is evaluated on its own results.

**[Read the Engram Offloading Guide →](https://whitepapers.openzeka.com/papers/conditional-memory-offloading/)**

---

## KV Cache Offloading with LMCache in LLM Inference

**665 × 8K contexts on one DGX Spark · 63 GB working set vs a 55.31 GiB GPU KV cache · vLLM 0.25.1 + LMCache 0.5.1**

**1.95× faster TTFT on repeated contexts — 3.3× across a service restart**

A workload in which the same contexts come back — agent turns, repeated code
review, shared prompts — pays for its prompt processing twice unless the KV
cache survives outside GPU memory. This study measures what LMCache's three
tiers (GPU, CPU cache, NVMe) do to TTFT on one DGX Spark serving
`nvidia/Qwen3.6-35B-A3B-NVFP4`, and separates the measured gains from what is
architectural potential only.

With the working set larger than the GPU KV cache, median TTFT over three runs
falls from 1,279.1 ms to 655.2 ms when LMCache reloads previously computed KV
data instead of recomputing it. After a service restart, workloads that match
the surviving disk records run in 2.61 s instead of the 8.51 s of a cold start.
The paper also documents what differs between the experiment and a production
setup — eviction ratio, the hybrid Mamba/GDN recipe's `--separate-object-groups`,
disk record accumulation on the `fs` adapter — and the acceptance test that
shows records are really stored and reloaded.

**[Read the KV cache offloading study →](https://whitepapers.openzeka.com/papers/kv-cache-offloading-lmcache/)**

---

## Kimi K3 on NVIDIA DGX-B300

**2.8T parameters · 8× Blackwell Ultra · TP8 · vLLM vs SGLang · Direct vs Speculative Decoding**

<p align="center">
  <img src="papers/kimi-k3-dgx-b300-inference-benchmark/karsilastirma-en/06-Kapasite.png" width="950" alt="Kimi K3 DGX-B300 capacity planning benchmark">
</p>

This study benchmarks four inference configurations of Kimi K3 on the same NVIDIA DGX-B300 system:

- vLLM — direct
- vLLM + DSpark speculative decoding
- SGLang — direct
- SGLang + DSpark speculative decoding

The workload is tested across concurrency levels from **1 to 64**, with measurements including:

- Time to First Token (TTFT)
- Inter-Token Latency (ITL)
- per-request tokens per second
- aggregate output throughput
- request latency
- P50 / P90 behavior
- speculative-decoding speedup
- SLO compliance
- capacity planning

The purpose is not simply to identify the highest single-user TPS result. It is to understand how different inference strategies behave as serving load increases, and which configuration is appropriate for a given workload.

**[Read the Kimi K3 DGX-B300 benchmark →](https://whitepapers.openzeka.com/papers/kimi-k3-dgx-b300-inference-benchmark/)**

---

## Scaling Qwen3.6-27B Across 1, 2 and 4 DGX Sparks

**Qwen3.6-27B-NVFP4 · Tensor Parallelism · ConnectX-7 · 200 Gb/s RDMA**

<p align="center">
  <img src="papers/qwen3.6-27b-dgx-spark-scaling/comparison-charts/aggregate-throughput-vs-concurrency.png" width="950" alt="Qwen3.6-27B aggregate throughput scaling across DGX Spark clusters">
</p>

This study evaluates the same model and workload on three configurations:

| Configuration | Infrastructure |
|---|---|
| TP1 | 1× DGX Spark |
| TP2 | 2× DGX Spark |
| TP4 | 4× DGX Spark |

A key part of the experiment is the interconnect: the DGX Spark nodes communicate through **NVIDIA ConnectX-7 over 200 Gb/s RDMA Ethernet**, rather than through an inter-node NVLink fabric.

The study measures:

- per-user TPS
- TTFT
- aggregate throughput
- scaling efficiency
- communication overhead
- concurrency behavior
- SLO-compliant capacity
- tensor parallelism vs replica-based deployment

<p align="center">
  <img src="papers/qwen3.6-27b-dgx-spark-scaling/comparison-charts/ttft-vs-concurrency.png" width="950" alt="Qwen3.6-27B TTFT scaling across TP1 TP2 and TP4">
</p>

The results show why raw throughput alone is not enough for infrastructure sizing: the best topology depends on whether the goal is **interactive latency, SLO compliance, high availability, or maximum batch throughput**.

**[Read the DGX Spark scaling study →](https://whitepapers.openzeka.com/papers/qwen3.6-27b-dgx-spark-scaling/)**

---

## Network Link Speed for Tensor Parallelism on DGX Sparks

**GLM-5.3 NVFP4 · TP8 · 200 Gb/s vs emulated 100 Gb/s · GLM-5.3-Flash · TP4 · real 100 Gb/s · RDMA traffic at 1 ms resolution**

<p align="center">
  <img src="papers/dgx-spark-link-speed-tensor-parallel/images/glm53-tp8-p2-8k-200g-vs-100g.png" width="950" alt="Network traffic of one DGX Spark during an 8K-token prompt at 200 Gb/s and emulated 100 Gb/s">
</p>

At 100 Gb/s per Spark, one switch connects twice as many DGX Sparks as at 200 Gb/s.
This study measures what that costs a tensor-parallel cluster. It explains what
tensor parallelism sends over the network, estimates the penalty from the model's
architecture and the engine's settings, and compares the estimate with
measurements on 8× DGX Spark serving GLM-5.3 at TP8.

Prefill traffic reaches 150–200 Gb/s in bursts of a few milliseconds, but averages
about 40 Gb/s over a second; decode stays at a few Gb/s. On the 100 Gb/s link, decode
speed is unchanged, and time to first token grows by 12.6–13.9% for single long
prompts and by up to 22.5% per request when four long prompts arrive together,
close to the estimate of about 0.11 s per 1,000 prompt tokens.

The emulation lets a workload be tried at 100 Gb/s on existing 200 Gb/s cabling
before any cable is bought. The study then builds real 100 Gb/s links for four
Sparks with a 4×100G breakout cable, which carry about 98 Gb/s, and measures
GLM-5.3-Flash at TP4 on them: the extra time to first token follows the same
estimate, and decode speed is unchanged.

**[Read the link-speed study →](https://whitepapers.openzeka.com/papers/dgx-spark-link-speed-tensor-parallel/)**

The companion study follows the same TP4 traffic around a direct ring. It gives the cabling, NCCL recipe changes and measured prefill and decode results for two engines. [Read the switchless ring study →](https://whitepapers.openzeka.com/papers/dgx-spark-switchless-ring-tensor-parallel/) A follow-up extends the ring to eight Sparks with a 1.1-trillion-parameter model at TP8. [Read the eight-Spark ring study →](https://whitepapers.openzeka.com/papers/dgx-spark-8node-switchless-ring-tensor-parallel/)

---

## Qwen3.6-27B Quantization Benchmark on DGX Spark

The Qwen3.6-27B benchmark evaluates multiple model variants on NVIDIA DGX Spark:

- FP8
- FP8 + MTP
- AWQ + MTP
- NVFP4
- NVFP4 + MTP

The study compares quantization and Multi-Token Prediction behavior using metrics such as TTFT, ITL, TPS, latency, throughput, and concurrency scaling.

Supporting benchmark directories contain the corresponding chart sets and CSV data, allowing the measurements behind the conclusions to be inspected directly.

```text
papers/qwen3.6-27b-dgx-spark-benchmark/
├── Qwen3.6-27B-FP8/
├── Qwen3.6-27B-FP8-MTP/
├── Qwen3.6-27B-AWQ-MTP/
├── Qwen3.6-27B-NVFP4/
├── Qwen3.6-27B-NVFP4-MTP/
└── comparison-charts/
```

**[Read the Qwen3.6-27B DGX Spark benchmark →](https://whitepapers.openzeka.com/papers/qwen3.6-27b-dgx-spark-benchmark/)**

---

## The First Open-Weight Alternatives to Jev

**Six typed-decision models · One shared `state + questions` interface · 25 questions · NVIDIA DGX Spark (GB10)**

A typed-decision model does not chat: it answers a fixed set of questions about
a `state` with calibrated probabilities in a single forward pass — no
chain-of-thought, no free text to parse. TypeSafe Jev is the closed reference;
this paper measures where the first open-weight models that follow the same
approach currently stand.

Six of them were run head-to-head on one NVIDIA DGX Spark behind one adapter
(`predict(state, questions)`) and one 25-question set: 10 `noul`, 10 `choice`,
5 `score`. `openjev` (27B) finishes 20/20 with the best calibration (ECE 0.008)
but carries a CC BY-NC licence; `NeoHorse-Jev-4B` matches that accuracy at 44 ms
under Apache 2.0 with a ready-made runtime; `Jev-Omni` is the only open-weight
multimodal option. Two patterns hold across every model: `score` is the weakest
primitive everywhere, and the models that fail a deliberately ambiguous question
fail it in exactly the same way.

**[Read the typed-decision model comparison →](https://whitepapers.openzeka.com/papers/jev-open-weight-alternatives/)**

---

## System One in Production on DGX Spark

**Six typed-decision models · 0.6B to 27B · vLLM and SGLang · Turkish decision quality · Confidence thresholds**

A typed-decision model returns a probability for each option instead of free
text. This study asks whether that approach is ready for production: six models,
one NVIDIA DGX Spark (GB10), two inference engines and the same client,
datasets and request bodies on both.

It measures Turkish accuracy against hard labels and a reviewer-panel
distribution, the coverage–risk trade-off behind a `confidence ≥ 0.90`
threshold, paraphrase consistency, image and video behaviour, and engine
portability. The results separate what the models reliably do from what needs
human review, and show why every model–engine–version combination needs its own
acceptance test.

**[Read the System One production study →](https://whitepapers.openzeka.com/papers/system-one-production-readiness/)**

---

## DeepSeek-V4.1-Flash on 4× and 8× DGX Spark

**763B-parameter MoE · Tensor Parallelism TP4 / TP8 · Engram-on-disk · DSpark speculative decoding**

A data-center-class model, normally served on DGX B300-class hardware, deployed
on small DGX Spark clusters. Two companion reports:

| Report | What it covers |
|---|---|
| 4× DGX Spark, TP4 | The full build: vLLM build chain, 7 SM 12.1a (GB10) patches, Engram-on-disk, DSpark k=5, benchmark results |
| 8× DGX Spark, TP8 | Two configurations — 300K context with Engram in memory vs 1M context with Engram-on-disk — NCCL tuning, memory analysis, and comparison with TP4 and B300 |

**[Read the 4× DGX Spark deployment →](https://whitepapers.openzeka.com/papers/deepseek-v4.1-flash-4spark-deployment/)**  
**[Read the 8× DGX Spark TP8 deployment →](https://whitepapers.openzeka.com/papers/deepseek-v4.1-flash-8spark-deployment/)**

---

# From Benchmarks to Real Infrastructure

## 2-, 3-, 4- and 8-Node NVIDIA DGX Spark Clusters

The repository also contains practical implementation guides for building multi-node DGX Spark environments.

The guides cover progressively different network topologies:

| Cluster | Topology | Key Topics |
|---|---|---|
| 2 nodes | Point-to-point | ConnectX-7, RoCEv2/RDMA, SSH, sparkrun |
| 3 nodes | Ring / mesh | Multi-node networking, RoCEv2/RDMA, distributed execution |
| 4 nodes | Switch-based | 200GbE fabric, DCB/PFC, RDMA, NAS, NCCL validation |
| 4 nodes (HPC Developer Kit) | Switchless ring | Ring cabling and addressing, RoCEv2/RDMA, ring NCCL settings, TP4 with sparkrun |
| 8 nodes | Switch-based | 200GbE fabric, RoCEv2/RDMA, sparkrun, NAS |

### 4-Node Cluster

<p align="center">
  <img src="papers/dgx-spark-4node-cluster-setup/images/spark-4-1.2.png" width="760" alt="OpenZeka four-node NVIDIA DGX Spark AI cluster">
</p>

The 4-node implementation documents a complete switch-based environment including:

- 4× NVIDIA DGX Spark
- NVIDIA ConnectX-7
- 200GbE compute fabric
- MikroTik CRS812 compute switch
- separate management network
- NAS integration
- RoCEv2 / RDMA
- Data Center Bridging
- Priority Flow Control
- Jumbo Frames / MTU configuration
- NCCL communication validation
- sparkrun
- distributed model execution
- bandwidth and latency tests
- troubleshooting

The guide contains actual configuration steps and screenshots from deployment, making it useful as an implementation reference rather than only a conceptual topology.

**[2-Node Setup Guide →](https://whitepapers.openzeka.com/papers/dgx-spark-2node-cluster-setup/)**  
**[3-Node Setup Guide →](https://whitepapers.openzeka.com/papers/dgx-spark-3node-cluster-setup/)**  
**[4-Node Setup Guide →](https://whitepapers.openzeka.com/papers/dgx-spark-4node-cluster-setup/)**  
**[HPC Developer Kit Setup Guide (4-node switchless ring) →](https://whitepapers.openzeka.com/papers/dgx-spark-hpc-developer-kit-setup/)**  
**[8-Node Setup Guide →](https://whitepapers.openzeka.com/papers/dgx-spark-8node-cluster-setup/)**  
**[8-Node Switchless Ring Setup Guide →](https://whitepapers.openzeka.com/papers/dgx-spark-8node-switchless-ring-setup/)**

---

# AI Factory Architecture

## NVIDIA DGX B300 vs GB300 NVL72

DGX B300 and GB300 NVL72 both belong to the Blackwell Ultra generation, but they represent fundamentally different approaches to AI infrastructure.

<p align="center">
  <img src="papers/b300-gb300-cluster-architecture/images/rack.png" width="950" alt="NVIDIA GB300 NVL72 rack-scale architecture">
</p>

The architecture study compares the platforms from a system-design perspective, covering topics such as:

- server-scale vs rack-scale design
- x86 vs NVIDIA Grace CPU architecture
- NVLink domains
- compute fabrics
- InfiniBand networking
- storage networks
- out-of-band management
- virtualization and GPU sharing
- power density
- air vs liquid cooling
- training workloads
- large-scale inference
- Mixture-of-Experts models
- HPC
- incremental scaling
- hybrid infrastructure

The objective is not to declare a universal winner, but to understand **which platform is appropriate for which workload and data-center environment**.

**[Read the DGX B300 vs GB300 NVL72 architecture study →](https://whitepapers.openzeka.com/papers/b300-gb300-cluster-architecture/)**

---

# Local LLM Deployment Guide

The **Local LLM Usage Guide** provides an end-to-end framework for organizations evaluating self-hosted LLM infrastructure.

It follows the practical decision chain:

```text
Business Requirement
        ↓
Local vs Cloud
        ↓
Training vs Inference
        ↓
Model Requirements
        ↓
Memory / VRAM
        ↓
Hardware
        ↓
Quantization
        ↓
Inference Engine
        ↓
Deployment Architecture
```

Topics include:

- local vs cloud deployment
- data privacy and sovereignty
- training vs inference
- hardware sizing
- VRAM and memory requirements
- context length and KV cache
- NVIDIA hardware classes
- Jetson
- RTX PRO
- DGX Spark
- DGX / HGX
- model selection
- quantization
- open-weight models
- commercial licensing
- vLLM
- TensorRT-LLM
- local AI workspaces
- RAG
- API gateways
- fine-tuning
- coding assistants and agents
- Total Cost of Ownership
- example deployment scenarios

The goal is to help readers select an appropriate:

**Hardware × Model × Software**

combination for their workload.

**[Read the Local LLM Usage Guide →](https://whitepapers.openzeka.com/papers/local-llm-guide/)**

---

# How We Benchmark

A benchmark result is meaningful only when its test conditions are understood.

Depending on the study, our methodology documents:

1. hardware configuration
2. model and quantization
3. inference engine
4. runtime parameters
5. parallelism strategy
6. prompt and output lengths
7. concurrency levels
8. measurement methodology
9. latency and throughput metrics
10. SLO assumptions
11. known limitations

LLM serving performance can change significantly with model architecture, context length, batching, KV-cache usage, concurrency, quantization, networking, scheduler behavior, and software versions.

For that reason, benchmark numbers in this repository should always be interpreted together with the methodology documented in the corresponding paper.

---

## Metrics We Care About

Performance is evaluated using more than peak tokens per second.

| Metric | Why It Matters |
|---|---|
| **TTFT** | How long the user waits before the first generated token |
| **ITL** | Smoothness and speed of token generation after the first token |
| **TPS** | Generation speed experienced by an individual request |
| **Latency** | Total end-to-end request duration |
| **Throughput / RPS** | Number of completed requests over time |
| **Aggregate TPS** | Total token-generation capacity of the system |
| **P50 / P90** | Typical and tail behavior |
| **Concurrency** | Performance under simultaneous requests |
| **SLO Compliance** | Whether a configuration remains usable under defined service targets |

This matters because a configuration that is fastest at concurrency 1 may not be the best production configuration at concurrency 16, 32, or 64.

---

# Raw Data, Charts and Reproducibility

Where applicable, benchmark-related directories include supporting assets such as:

- CSV benchmark data
- PNG charts
- interactive HTML charts
- configuration details
- comparison charts
- screenshots
- topology diagrams

For example:

```text
papers/
├── switchyard-mini-swe-agent-swebench/
│   └── images/
│       ├── en/
│       ├── tr/
│       └── nl/
│
├── kimi-k3-dgx-b300-inference-benchmark/
│   ├── karsilastirma/
│   └── karsilastirma-en/
│
├── qwen3.6-27b-dgx-spark-benchmark/
│   ├── Qwen3.6-27B-FP8/
│   ├── Qwen3.6-27B-FP8-MTP/
│   ├── Qwen3.6-27B-AWQ-MTP/
│   ├── Qwen3.6-27B-NVFP4/
│   ├── Qwen3.6-27B-NVFP4-MTP/
│   └── comparison-charts/
│
└── qwen3.6-27b-dgx-spark-scaling/
    ├── TP1/
    ├── TP2/
    ├── TP4/
    └── comparison-charts/
```

The intent is to make it possible to inspect the measurements behind the conclusions rather than relying only on summarized benchmark claims.

The Explorer's capacity estimates are traceable the same way: `_tools/model_meta/` keeps every model's `config.json` and every served checkpoint's file list exactly as published on Hugging Face, pinned to a commit, and `_tools/kv_geometry.py` derives the table's memory inputs from them.

---

# Benchmark Tooling

Several LLM studies use the open-source **LLM Benchmark Tool**.

The benchmark client communicates with OpenAI-compatible inference endpoints and measures streaming LLM serving behavior across metrics such as TTFT, ITL, TPS, latency, and throughput.

**Benchmark tool:** https://github.com/openzeka/llm-benchmark

This provides a consistent methodology for comparing different models, inference engines, configurations, and hardware platforms.

---

# Repository Structure

```text
white-papers/
│
├── papers/                # English papers (the source) and their images
├── tr/                    # Turkish translations of every page
├── nl/                    # Dutch translations of every page
├── assets/                # Shared website assets
├── _diagram_sources/      # Technical diagram sources
├── _data/                 # Structured site data
├── _includes/             # Shared Jekyll components
├── _layouts/              # Site layouts
├── _sass/                 # Site styling
├── _tools/                # Maintenance scripts, kept out of the build
│   └── model_meta/        # Pinned Hugging Face configs and checkpoint sizes behind the capacity columns
├── skills/                # Step-by-step procedures for adding an LLM or VLM benchmark run or a paper,
│                          # and the translation rules and glossary (add-white-paper/TERMINOLOGY.md)
├── docker-compose.yml     # Local development server
├── index.md
└── README.md
```

This repository is also the source for the public OpenZeka White Papers
website, published in English, Turkish (`/tr/`) and Dutch (`/nl/`). English is
written first; every page has a Turkish and a Dutch version, made by the rules
in [`skills/add-white-paper/TERMINOLOGY.md`](skills/add-white-paper/TERMINOLOGY.md)
and checked by `_tools/check_translation.py`.

---

# Running the Site Locally

```bash
docker compose up          # site  http://localhost:4000
                           # data  http://localhost:4001
```

No Ruby on the host: the container carries Jekyll and the build tools the
native gems need. The first start installs the gems into `vendor/bundle`
(gitignored) and takes a couple of minutes; later starts are a second or two.
The site rebuilds on save, LiveReload is on, and `docker compose down` stops it.

Two services come up:

| Port | What |
|---|---|
| **4000** | The site itself — every page, exactly as it will be published |
| **4001** | The CV benchmark data store: what has been published, and delete buttons for a device, a model or a single camera count. The site is static and cannot delete its own files, so deletion needs a process. It is never deployed (`_tools/` is excluded from the build) and its port is bound to 127.0.0.1. |

The container runs as your user, so `_site/` and `.jekyll-cache/` are not left
owned by root. It defaults to uid/gid 1000; if yours differs, write them once
into `.env` (also gitignored):

```bash
printf 'UID=%s\nGID=%s\n' "$(id -u)" "$(id -g)" > .env
```

Publishing still goes through git: commit and push, and GitHub Actions builds
and deploys. Adding a paper: [`skills/add-white-paper/SKILL.md`](skills/add-white-paper/SKILL.md);
adding an LLM benchmark run: [`skills/add-benchmark/SKILL.md`](skills/add-benchmark/SKILL.md);
adding VLM benchmark runs: [`skills/add-vlm-benchmark/SKILL.md`](skills/add-vlm-benchmark/SKILL.md).
See [`DEVELOPMENT.md`](DEVELOPMENT.md) for updating gems and running Jekyll
directly on the host.

---

# Who Is This Repository For?

The material is primarily intended for:

- AI infrastructure engineers
- LLM platform engineers
- ML engineers
- solution architects
- data center architects
- HPC engineers
- researchers
- system integrators
- organizations evaluating private or on-premise AI
- teams planning multi-GPU or multi-node AI infrastructure

It may also be useful to anyone trying to understand how modern AI infrastructure behaves beyond datasheet specifications.

---

# About OpenZeka

OpenZeka works across AI infrastructure, GPU computing, edge AI, local LLM deployment, distributed inference, multi-node GPU systems, and AI factory architectures.

The engineering knowledge produced while testing and deploying these systems is published here when we believe it can help other teams make better infrastructure decisions.

**OpenZeka:** https://openzeka.com/en  
**White Papers:** https://whitepapers.openzeka.com/papers/

---

# Using the Research

You are welcome to use these papers as technical references.

When comparing benchmark results, please keep the documented test conditions in mind. Results should not be generalized to different models, prompt distributions, output lengths, context sizes, inference engines, quantization formats, software versions, or hardware configurations without additional validation.

When referencing results publicly, please cite the corresponding **OpenZeka White Paper** and link to the original publication.

---

# License

This repository is licensed under the **GNU General Public License v3.0 (GPL-3.0)**.

See the [`LICENSE`](LICENSE) file for details.

---

<p align="center">
  <strong>OpenZeka White Papers</strong><br>
  <em>Measured. Documented. Shared.</em><br><br>
  Real systems, real workloads, and engineering data for building modern AI infrastructure.
</p>
