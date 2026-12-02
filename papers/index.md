---
title: White Papers
nav_order: 3
has_children: true
lang: en
page_id: papers-index
description: Openzeka technical white paper list.
permalink: /papers/
---

# White Papers

The following technical white papers are published by {% include company/block.html name="legal_name" %}

| Title | Topic | Platform |
| --- | --- | --- |
| [Local LLM Usage Guide](local-llm-guide) | Hardware → model → software decision guide | Jetson, RTX PRO, DGX Spark, DGX/HGX |
| [Supply Chain Attacks in LLM Runtime Environments](llm-supply-chain-security) | Open-weight models, inference engines, chat templates, adapters, agents and MCP servers: real incidents, a control matrix, an acceptance procedure and a hardening checklist | Local and API-based LLM deployments (vLLM, SGLang, llama.cpp, Ollama) |
| [LLM Quantization Selection Guide](llm-quantization-selection) | Quantization selection: workload × format × GPU architecture × checkpoint reliability, with the selection flow and case examples | NVIDIA Ampere → Blackwell (Jetson, RTX, DGX) |
| [Engram Offloading in LLM Inference](conditional-memory-offloading) | Large embedding tables read a few rows per token: offloading them to host RAM or NVMe, with measured results | DGX Spark, RTX PRO 6000; DGX B300 memory architecture |
| [NVIDIA DGX B300 vs GB300 NVL72 Cluster Architecture Comparison](b300-gb300-cluster-architecture) | Technical comparison of two Blackwell Ultra architectures, workload-based platform selection guide | NVIDIA DGX B300, GB300 NVL72 (Blackwell Ultra) |
| [DGX Spark 2-Node AI Cluster Setup Guide](dgx-spark-2node-cluster-setup) | Point-to-point topology cluster setup, RoCEv2/RDMA, sparkrun | 2x NVIDIA DGX Spark (GB10) |
| [DGX Spark 3-Node AI Cluster Setup Guide](dgx-spark-3node-cluster-setup) | Ring (mesh) topology cluster setup, RoCEv2/RDMA, sparkrun | 3x NVIDIA DGX Spark (GB10) |
| [DGX Spark 4-Node AI Cluster Setup Guide](dgx-spark-4node-cluster-setup) | Switch-based cluster setup, RoCEv2/RDMA, sparkrun, NAS | 4x NVIDIA DGX Spark (GB10) |
| [DGX Spark HPC Developer Kit Setup Guide](dgx-spark-hpc-developer-kit-setup) | Switchless setup of four DGX Sparks cabled in a ring: management network, ring addressing, RDMA tests, sparkrun and a TP4 model with the ring NCCL settings | 4× NVIDIA DGX Spark (GB10) |
| [DGX Spark 8-Node AI Cluster Setup Guide](dgx-spark-8node-cluster-setup) | Switch-based cluster setup, RoCEv2/RDMA, sparkrun, NAS | 8x NVIDIA DGX Spark (GB10) |
| [Qwen3.6-27B DGX Spark Benchmark](qwen3.6-27b-dgx-spark-benchmark) | LLM quantization comparison (FP8/AWQ/NVFP4 + MTP) | NVIDIA DGX Spark (GB10) |
| [Qwen3.6-27B DGX Spark Cluster Scaling](qwen3.6-27b-dgx-spark-scaling) | Multi-node scaling (TP1/TP2/TP4), SLO-driven capacity planning | 1x/2x/4x NVIDIA DGX Spark (GB10) |
| [KV Cache Offloading with LMCache in LLM Inference](kv-cache-offloading-lmcache) | Repeated contexts and a KV cache bigger than GPU memory: three cache tiers (GPU, CPU, NVMe), measured TTFT and the settings to verify before production | NVIDIA DGX Spark (GB10) |
| [Network Link Speed for Tensor-Parallel Inference on DGX Sparks (200G vs 100G)](dgx-spark-link-speed-tensor-parallel) | What tensor parallelism sends over the network, an estimate of the 100G penalty from the model's architecture, a measured 200G vs emulated 100G comparison with GLM-5.3 at TP8, and real 100G links measured with GLM-5.3-Flash at TP4 | 8× / 4× NVIDIA DGX Spark (GB10) |
| [TP4 Inference on a 4× DGX Spark Cluster Without a Switch](dgx-spark-switchless-ring-tensor-parallel) | How to move a working four-Spark TP4 recipe from a 200G switch to a direct ring, with NCCL settings and measured first-token latency and decode speed for vLLM and SGLang. | 4× NVIDIA DGX Spark (GB10) |
| [The First Open-Weight Alternatives to Jev](jev-open-weight-alternatives) | Six open-weight typed-decision models compared on one DGX Spark: accuracy, calibration, option-order sensitivity and latency, and which model fits which job | NVIDIA DGX Spark (GB10) |
| [System One in Production: Decision Quality, Reliability and Performance on DGX Spark with vLLM and SGLang](system-one-production-readiness) | Six typed-decision models from 0.6B to 27B on one DGX Spark: Turkish accuracy, calibration, paraphrase consistency, multimodal limits, engine portability and confidence thresholds for production | NVIDIA DGX Spark (GB10) |
| [DeepSeek-V4.1-Flash 4× DGX Spark Deployment](deepseek-v4.1-flash-4spark-deployment) | 763B MoE model deployment on 4× DGX Spark (GB10) with TP4: vLLM build chain, 7 SM121 patches, Engram-on-disk, DSpark k=5 | 4× NVIDIA DGX Spark (GB10) |
| [DeepSeek-V4.1-Flash 8× DGX Spark TP8 Deployment](deepseek-v4.1-flash-8spark-deployment) | 763B MoE model on 8× DGX Spark (GB10) with TP8: two configurations (300K Engram-in-memory, 1M Engram-on-disk), NCCL optimization, benchmark results and TP4 comparison | 8× NVIDIA DGX Spark (GB10) |
| [Kimi K3 Inference Benchmark on DGX-B300](kimi-k3-dgx-b300-inference-benchmark) | Inference engine + speculative decoding comparison (vLLM vs SGLang, direct vs DSpark) | NVIDIA DGX-B300 (8x Blackwell Ultra, TP=8) |
| [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}) | Interactive benchmark table: filter by device, model and quantization, set your own service-level thresholds | DGX Spark (GB10), DGX B300, RTX PRO 6000, Jetson Thor |
| [CV Inference Benchmark Explorer]({{ '/cv-inference-benchmarks/' | relative_url }}) | Interactive computer-vision benchmark: pick a device and a detection model to see sustained FPS, how it falls as cameras are added, and how many cameras it carries at your target FPS | DGX Spark (GB10), Jetson AGX Thor, Jetson Orin Nano, RTX 3060, RTX 3090 |
| [VLM Inference Benchmark Explorer]({{ '/vlm-inference-benchmarks/' | relative_url }}) | Interactive vision-language model benchmark: pick the image size and the longest a camera may wait for its answer, and see how many cameras each configuration keeps up with | Jetson AGX Thor, DGX Spark, RTX PRO 6000 Blackwell, Jetson AGX Orin 32GB, Jetson Orin NX 16GB |
