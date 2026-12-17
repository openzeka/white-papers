---
title: TP8 Inference on an 8× DGX Spark Cluster Without a Switch
parent: White Papers
nav_order: 18
lang: en
page_id: dgx-spark-8node-switchless-ring-tensor-parallel
date: 2026-12-18
card_tag: "Technical Guide"
description: >-
  Eight DGX Sparks cabled directly in a ring serve a 1.1-trillion-parameter model with tensor
  parallelism and no switch. Why no difference to a switch is expected, the measurements that
  confirm it, and what is new compared with a ring of four.
permalink: /papers/dgx-spark-8node-switchless-ring-tensor-parallel/
last_modified_date: 2026-12-18
toc: true
---

> **Publication date:** December 2026
> **Scope:** Tensor-parallel (TP) inference across eight DGX Sparks in a ring without a switch, as a continuation of [TP4 Inference on a 4× DGX Spark Cluster Without a Switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}), called "the TP4 paper" below. The theory, the NCCL settings and the test method are explained there; this paper covers what changes with eight Sparks.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Table of contents

* TOC
{:toc}

---

## Executive Summary {#executive-summary}

- **Eight DGX Sparks in a ring run TP8 without a switch, and we see no meaningful performance difference.** With Amazon Ergo, a 1.1-trillion-parameter model, time to first token (TTFT) stayed within 5% of the switch for prompts of 1K to 32K tokens, and within about 1% from 8K up. Decode speed differed by up to 7%, in both directions.
- **We do not expect a difference, by design.** For large messages NCCL already uses a ring all-reduce through a switch, so each Spark communicates only with its neighbours in a logical ring. A physical ring gives each of those transfers its own cable. That holds for eight Sparks as it does for four.
- **Expert parallelism can run on the ring.** The TP4 paper lists expert parallelism across Sparks as a reason to keep a switch. That is the kind that needs an all-to-all. Inside one tensor-parallel group it needs only an all-reduce, and Ergo ran that way here (Section 4).
- **A switch is still needed for flexibility:** two models on four Sparks each, 200 Gb/s access to storage, or all-to-all workloads.

---

## 1. Why No Difference Is Expected {#why-no-difference}

The TP4 paper found no network bottleneck in a ring of four Sparks and left larger rings untested. Its reasoning (Section 3 there) does not depend on the number of Sparks. In tensor parallelism, the Sparks add up their partial results in an *all-reduce*. The **ring all-reduce** of NCCL, the library that performs it, works in steps: in every step, each Spark sends to the next Spark and receives from the previous one. It never needs any other Spark.

- **Prefill** moves large messages. For these, NCCL uses the ring all-reduce even when there is a switch. Each Spark already talks only to its logical neighbours, and the switch merely forwards every transfer to them. Replacing the switch with direct cables leaves the same bytes, the same steps and the same link speed.
- **Decode** moves a few kilobytes per step, far below what either topology can carry. On the ring, each transfer reaches the next Spark over one cable, with no switch in between.

**A physical ring therefore introduces no inherent bottleneck for tensor-parallel inference, in prefill or in decode.**

### What changes from four Sparks to eight {#four-to-eight}

| | Ring of 4 | Ring of 8 |
|---|---|---|
| Unified memory | 512 GB | 1 TB |
| Cables / subnets | 4 / 8 | 8 / 16 |
| Sparks each one is cabled to | 2 of 3 | 2 of 7 |
| Steps in a ring all-reduce, 2 × (N − 1) | 6 | 14 |
| Data each Spark sends, 2 × (N − 1) ÷ N | 1.5 × the message | 1.75 × the message |

The additional steps and data come from having eight Sparks, not from leaving out the switch: a ring all-reduce through a switch has the same 14 steps. Each Spark now has no cable to five of the others instead of one, and the ring all-reduce needs none of them.

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/topology.png' | relative_url }}" alt="Eight DGX Sparks in a ring: port 0 of each Spark goes to port 1 of the next, two subnets per cable; Spark 1 has cables to Spark 2 and Spark 8 only" width="820"/></p>
<sub><i>Figure 1: The eight-Spark ring. Left: cable order and the two subnets of each cable. Right: Spark 1 has a cable to two Sparks and none to the other five.</i></sub>

---

## 2. Test Design {#test-design}

The tests follow the [TP4 paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#test-tools' | relative_url }}): the same long-prompt plan, with one warm-up round and three measured rounds. The same eight Sparks were cabled first as a ring and then to a switch, with the same image, model files and engine settings. Only the cables, the addresses and the NCCL settings changed.

| Item | Value |
|---|---|
| Model | [Amazon Ergo](https://huggingface.co/Amazon-FMR/Ergo): 1.1 trillion parameters, 55 billion active, MXFP4, 626 GB |
| Engine | vLLM, image `vllm/vllm-openai:amazon-fmr-ergo-arm64`, with the Spark kernels of [Lightfoundry/dgx8-ergo](https://github.com/Lightfoundry/dgx8-ergo); NCCL 2.31.2 |
| Parallelism | TP8 with expert parallelism inside the TP group |
| Speculative decoding | DSpark, 5 tokens |
| Ring | eight direct-attach cables, port 0 → next Spark's port 1; 196 Gb/s measured on each |
| Switch | MikroTik CRS804, one 200G port per Spark; 196 Gb/s measured per Spark |

Every request measured for this paper returned its full output, and the engine's counters show that none took a token from the prefix cache.

---

## 3. Results {#results}

### 3.1. Long prompts {#results-long}

| Median of three rounds | TTFT, ring (s) | TTFT, switch (s) | Decode, ring (tokens/s) | Decode, switch (tokens/s) |
|---|---|---|---|---|
| P1: 1K, 1 request | 0.90 | 0.86 | 27.2 | 28.7 |
| P2: 8K, 1 request | 4.30 | 4.27 | 27.4 | 27.3 |
| P3: 32K, 1 request | 17.89 | 17.70 | 26.5 | 24.8 |
| P4: 4 × 8K at once | 17.76 | 17.63 | 14.4 | 14.7 |

*1,024 output tokens per request. P4: TTFT until the last of the four requests has its first token; decode per request.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/long-prompts.png' | relative_url }}" alt="Time to first token and decode speed for P1 to P4, ring and switch" width="820"/></p>
<sub><i>Figure 2: Time to first token and decode speed, ring and switch.</i></sub>

From 8K tokens up, TTFT is the same within about 1%; at 1K the difference is 0.04 s. Decode differs by up to 7%, and neither topology is consistently faster. With speculative decoding, the speed of a request depends on how many guessed tokens the model accepts, which varies from text to text. The time per decoding step, which does not depend on that, shows the same picture: on average 97 ms on the ring and 103 ms through the switch in the single-request tests, and 162 ms and 155 ms in P4.

### 3.2. Short prompts {#results-short}

For short prompts, the ring is compared with the published [LLM Inference Explorer result]({{ '/llm-inference-benchmarks/amazon-ergo/8x-dgx-spark/mxfp4-vllm-tp8-spec5/' | relative_url }}) for the same model, recipe and eight Sparks through the switch, measured on 7 December 2026 with the same protocol (128 output tokens, ten rounds per level, mean values).

| Concurrent requests | TTFT, ring (ms) | TTFT, switch (ms) | Speed, ring (tokens/s) | Speed, switch (tokens/s) |
|---|---|---|---|---|
| 1 | 497 | 485 | 32.4 | 34.9 |
| 2 | 645 | 703 | 26.7 | 23.8 |
| 4 | 807 | 807 | 19.0 | 18.9 |
| 8 | 989 | 996 | 13.8 | 14.0 |

*Speed: output tokens per second and request over the whole request, including the time to first token, as in the published result.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/short-prompts.png' | relative_url }}" alt="Time to first token and speed with 1, 2, 4 and 8 concurrent short requests, ring and switch" width="820"/></p>
<sub><i>Figure 3: Short prompts at 1, 2, 4 and 8 concurrent requests, ring and switch.</i></sub>

The switch is faster with one request, the ring with two, and at four and eight requests the two are within 2%. Differences like these, in both directions, are normal between two runs.

### 3.3. The traffic {#results-traffic}

The network counters of the first Spark show why the results match: it did the same work on both topologies.

| | Ring | Switch |
|---|---|---|
| Sent per prompt token, 8K and 32K prompts | 5.6–5.7 MB | 5.6–5.7 MB |
| Link time for a 32K prompt | 7.6 s | 7.6 s |
| Peak rate during prefill | 196 Gb/s | 195 Gb/s |

*Link time: the bits sent during prefill, divided by 195 Gb/s.*

On the ring, 99% of the bytes of these prompts left through port 0, towards the next Spark. This is also a demanding test: the transfers fill about 43% of Ergo's prefill time, against 5–12% for the models of the TP4 paper. A slower path would show directly in the time to first token.

---

## 4. What You Can and Cannot Do Without a Switch {#without-a-switch}

Section 10 of the [TP4 paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#still-need-a-switch' | relative_url }}) lists the workloads that need a switch, and the list applies to eight Sparks too. Three points need an addition.

### 4.1. Expert parallelism: two kinds {#expert-parallelism}

The TP4 paper says that expert parallelism across Sparks does not work on a ring. Yet Ergo runs with expert parallelism here. Both are true, because the name covers two ways of working. In both, each Spark holds whole experts of a Mixture-of-Experts model. They differ in which tokens a Spark has:

- **Each Spark works on different tokens** (expert parallelism with data parallelism). A token must travel to the Sparks that hold its experts, and the results must travel back. That is an all-to-all between every pair of Sparks. This is the kind the TP4 paper means, and **it needs a switch**.
- **All Sparks work on the same tokens** (expert parallelism inside one tensor-parallel group, data parallelism of 1). Every Spark already has every token, computes only the experts it holds, and the partial results are added up in an all-reduce. **This runs on the ring**, like any other tensor parallelism.

In vLLM, `--enable-expert-parallel` with `--tensor-parallel-size 8` and no data parallelism is the second kind.

### 4.2. Batch-sharded sampling needs a switch {#batch-sharded-sampling}

vLLM's `--enable-batch-sharded-sampling` spreads the choice of the next token over the Sparks with an all-to-all. On the ring the launch fails with `ibv_modify_qp failed with 110 Connection timed out`, followed by `batch_shard.py`. Remove the flag; the model runs without it.

### 4.3. One group of eight {#one-group}

A ring of eight cannot be split into two rings of four without recabling, so it serves **one model on all eight Sparks**, or small models on pairs of neighbours. With a switch, the groups are a software setting. This is the main practical reason to choose a switch for eight Sparks.

---

## 5. Setting It Up {#setup}

The [DGX Spark 8-Node Switchless Ring Setup Guide]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }}) covers every step from the cables to a running model. To move an existing switched deployment, follow Part III of the TP4 paper. Only these points differ:

- **Cables and addresses:** eight cables in one loop, and eight addresses in cable order in the setup command. Reboot all eight Sparks once the cables are in place.
- **NCCL settings:** the block of Section 8.1 of the TP4 paper, unchanged. Device names can differ between Sparks, and NCCL ignores names that a Spark does not have, so one recipe can list both sets in `NCCL_IB_HCA`: `rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1,mlx5_0,mlx5_1,mlx5_2,mlx5_3`.
- **Engine options:** no `--enable-batch-sharded-sampling`. The recipe of Lightfoundry/dgx8-ergo also needs its own RoCE collectives switched off (`ERGO_ROCE_AR=0`, `ERGO_ROCE_AG=0`), because they need a direct path between all Sparks.

No image is rebuilt and no NCCL is patched.

**Support:** NVIDIA supports direct cabling for up to four Sparks; for five or more, its [cluster guide](https://docs.nvidia.com/sync/latest/cluster-assistant.html) says to use a switch. A ring of eight is configured by hand.

---

## 6. Other Work on Rings of Eight {#other-work}

- **[NVIDIA](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)** measured a ring of eight in October 2026 with Qwen3.8-27B and one request: 3.38× the decode speed of one Spark. Through a switch it measured 3.05×, and 4.43× with RoCEnante, an experimental library for small messages that needs a switch. NVIDIA recommends a switch for eight Sparks, to split the cluster, run all-to-all workloads and use RoCEnante.
- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)** serves DeepSeek-V4.1-Flash and GLM-5.3 at TP8 on a ring of eight with its own communication library in place of NCCL.

This paper adds a comparison of ring and switch on the same eight Sparks, with stock NCCL and a model that needs all eight.

---

## 7. Conclusion {#conclusion}

Tensor parallelism needs each Spark to reach only its neighbours, and that does not change with the number of Sparks. Eight DGX Sparks in a ring run a 1.1-trillion-parameter model as they do through a 200 Gb/s switch, with no meaningful difference in time to first token or decode speed.

**To serve one large model across eight DGX Sparks with tensor parallelism, the switch is not needed.** Plan for one if the cluster will be divided between models, connected to fast storage, or used for all-to-all workloads.

---

## Appendix: Reproducibility {#reproducibility}

| Item | Value |
|---|---|
| Image | `vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc` |
| vLLM, PyTorch, NCCL | 0.1.dev26190+g7fd7b0f93, 2.14.0, 2.31.2 (as loaded) |
| Model | `Amazon-FMR/Ergo`, revision `6c3135eb`; draft `Amazon-FMR/Ergo-dspark`, revision `dd6ea892` |
| Recipe | Lightfoundry/dgx8-ergo, commit `4a58daf`, configuration r22; 256K context, 12 requests, 8,192 tokens per pass |
| NCCL | ring: Section 5; switch: the two port-1 devices, algorithm chosen by NCCL; four channels on both |
| Ring addresses | eugr/spark-vllm-docker `setup-cluster.sh --topology ring`, commit `e8969e2`, MTU 9000 |
| Long prompts | [netinfermon](https://github.com/openzeka/netinfermon) link-speed plan, seed 20261013 |
| Short prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Systems | 8× DGX Spark, kernel 6.17.0-1029-nvidia, driver 580.173.02 |

## Resources {#resources}

- [TP4 Inference on a 4× DGX Spark Cluster Without a Switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [Network Link Speed for Tensor-Parallel Inference on DGX Sparks]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [DGX Spark 8-Node Switchless Ring Setup Guide]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [DGX Spark 8-Node AI Cluster Setup Guide]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (with a switch)
