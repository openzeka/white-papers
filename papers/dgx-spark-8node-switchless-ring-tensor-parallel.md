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
last_modified_date: 2026-12-21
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

- **Eight DGX Sparks in a ring run TP8 as fast as through a 200 Gb/s switch.** With Amazon Ergo, a 1.1-trillion-parameter model, the time to first token (TTFT) stayed within 5% of the switch from 128 to 32K tokens, and within about 1% from 8K up. A decoding step took 90 ms on both.
- **We do not expect a difference, by design.** For large messages NCCL already uses a ring all-reduce through a switch, so each Spark communicates only with its neighbours in a logical ring. A physical ring gives each of those transfers its own cable. That holds for eight Sparks as it does for four.
- **Expert parallelism can run on the ring.** The TP4 paper lists expert parallelism across Sparks as a reason to keep a switch. That is the kind that needs an all-to-all. Inside one tensor-parallel group it needs only an all-reduce, and Ergo ran that way here (Section 5).
- **RoCEnante, a newer NVIDIA library, makes a switch faster only for small messages.** It needs a switch. With one request it made Ergo's decoding steps 11% shorter, and very short prompts started sooner. With several requests, or prompts of 1K tokens and more, it brought no gain (Section 4).
- **A switch is still needed for flexibility:** two models on four Sparks each, 200 Gb/s access to storage, or all-to-all workloads.

---

## 1. Why No Difference Is Expected {#why-no-difference}

The TP4 paper found no network bottleneck in a ring of four Sparks and left larger rings untested. Its reasoning (Section 3 there) does not depend on the number of Sparks. In tensor parallelism, the Sparks add up their partial results in an *all-reduce*. The **ring all-reduce** of NCCL, the library that performs it, works in steps: in every step, each Spark sends to the next Spark and receives from the previous one. It never needs any other Spark.

- **Prefill** moves large messages. For these, NCCL uses the ring all-reduce even when there is a switch: on eight Sparks its log shows the ring for every message from 32 KB up. Each Spark already talks only to its logical neighbours, and the switch merely forwards every transfer to them. Replacing the switch with direct cables leaves the same bytes, the same steps and the same link speed.
- **Decode** moves small messages, far below what either topology can carry. With Ergo they are 96 and 192 KB for one request, so NCCL uses the ring for them as well, with or without a switch. On the ring, each transfer reaches the next Spark over one cable, with no switch in between.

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

The tests follow the [TP4 paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#test-tools' | relative_url }}):

- **Short prompts:** 128 tokens in and 128 out, with 1, 2, 4 and 8 requests at once and ten rounds per level.
- **Long prompts:** 1K, 8K and 32K tokens with one request, and four 8K prompts at once; 1,024 tokens out, one warm-up round and three measured rounds.

All results are medians. The same eight Sparks were cabled first as a ring and then to a switch, with the same image, model files and engine settings. Only the cables, the addresses and the NCCL settings changed.

| Item | Value |
|---|---|
| Model | [Amazon Ergo](https://huggingface.co/Amazon-FMR/Ergo): 1.1 trillion parameters, 55 billion active, MXFP4, 626 GB |
| Engine | vLLM, image `vllm/vllm-openai:amazon-fmr-ergo-arm64`, with the Spark kernels of [Lightfoundry/dgx8-ergo](https://github.com/Lightfoundry/dgx8-ergo); NCCL 2.31.2 |
| Parallelism | TP8 with expert parallelism inside the TP group |
| Speculative decoding | DSpark, 5 tokens |
| Ring | eight direct-attach cables, port 0 → next Spark's port 1; 196 Gb/s measured on each |
| Switch | MikroTik CRS804, one 200G port per Spark; 196 Gb/s measured per Spark |

The short-prompt test ran twice through the switch; both runs count, except the 8-request level of the first, during which one Spark lost its management link for 20 seconds. Every request measured for this paper returned its full output, and the engine's counters show that none took a token from the prefix cache.

---

## 3. Results {#results}

### 3.1. One request {#results-long}

| Prompt | TTFT, ring | TTFT, switch | Decode, ring (tokens/s) | Decode, switch (tokens/s) |
|---|---|---|---|---|
| 128 tokens | 0.51 s | 0.48 s | 36.0 | 34.9 |
| 1K | 0.90 s | 0.86 s | 27.2 | 28.7 |
| 8K | 4.30 s | 4.27 s | 27.4 | 27.3 |
| 32K | 17.89 s | 17.70 s | 26.5 | 24.8 |

*Medians. Output: 128 tokens after a 128-token prompt, 1,024 tokens after the others.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/results-one-request.png' | relative_url }}" alt="Time to first token and decode speed with one request at 128, 1K, 8K and 32K tokens, ring and switch" width="820"/></p>
<sub><i>Figure 2: One request at a time, ring and switch.</i></sub>

**The time to first token is the same.** It is within 5% at every prompt length and within about 1% from 8K up. Reading a prompt is where almost all the network traffic happens, and the traffic was the same on both topologies (Section 3.3).

**The time per decoding step is the same as well: a median of 90 ms on both.** The decode speed in tokens per second varies more, because of speculative decoding. A step produces as many tokens as the model accepts from its five guesses, and that changes from run to run, even for the same text. In two runs through the switch, the same short prompt decoded at 27 and at 44 tokens per second. With only 128 output tokens, this chance decides the first row. With 1,024 output tokens it evens out, and ring and switch differ by up to 7%, in both directions.

### 3.2. Several requests at once {#results-short}

| Requests at once | TTFT, ring | TTFT, switch | Decode, ring (tokens/s) | Decode, switch (tokens/s) |
|---|---|---|---|---|
| 2 × 128 tokens | 0.63 s | 0.70 s | 31.0 | 23.8 |
| 4 × 128 tokens | 0.75 s | 0.81 s | 21.2 | 18.9 |
| 8 × 128 tokens | 0.89 s | 1.00 s | 15.0 | 14.0 |
| 4 × 8K | 17.76 s | 17.63 s | 14.4 | 14.7 |

*Medians per request. For 4 × 8K, TTFT until the last of the four requests has its first token.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/results-concurrent.png' | relative_url }}" alt="Time to first token and decode speed with 1, 2, 4 and 8 concurrent 128-token requests, ring and switch" width="820"/></p>
<sub><i>Figure 3: 128-token prompts with 1, 2, 4 and 8 requests at once, ring and switch.</i></sub>

With several short prompts, the time to first token is 7–11% shorter on the ring, and decode is 7–30% faster. With four long prompts, both are within 2%, and a decoding step took 164 ms on the ring and 156 ms through the switch.

### 3.3. The traffic {#results-traffic}

The network counters of the first Spark show why the results match: it did the same work on both topologies. For the 8K and 32K prompts it sent 5.6–5.7 MB per prompt token on both, and the 32K prompt kept its links busy for 7.6 s on both, at a peak of 196 Gb/s on the ring and 195 Gb/s through the switch. On the ring, 99% of these bytes left through port 0, towards the next Spark.

This is also a demanding test. The transfers fill about 43% of Ergo's prefill time, against 5–12% for the models of the TP4 paper, so a slower path would show directly in the time to first token.

---

## 4. RoCEnante: What a Switch Can Add {#rocenante}

Everything in Section 3 uses NCCL, which vLLM and SGLang use for all traffic between the Sparks unless told otherwise. In October 2026, NVIDIA published eight-Spark results with **RoCEnante**, a library that takes over the small all-reduces from NCCL ([Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)). It is part of [FlashInfer](https://github.com/flashinfer-ai/flashinfer), and NVIDIA calls it "not a replacement for NCCL, which remains the supported default". It needs a direct path between every pair of Sparks: a switch has one, and a ring of eight does not. So we also ran Ergo through the switch with RoCEnante.

### 4.1. Fast for small messages, slow for large ones {#one-shot}

In a ring all-reduce, each Spark passes data to its neighbour, fourteen times in a row with eight Sparks. In RoCEnante, every Spark sends its whole input to all seven others at once, and each one adds up what it receives. That is one exchange instead of fourteen steps, but each Spark sends 7 times the message instead of 1.75 times.

So RoCEnante wins when the waiting takes most of the time, which is the case for small messages, and loses when moving the data does. On our eight Sparks through the switch, an all-reduce of 96 KB took 56 µs with RoCEnante and 107 µs with NCCL. At 768 KB it took 288 µs against 194 µs. The two meet at about 400 KB.

The size of Ergo's messages follows from how many tokens it handles at once. Each of its 64 layers does two all-reduces, of 16 KB and 32 KB per token. **Generating for one request** handles six tokens per step, the last token and five guesses, so the messages are 96 and 192 KB. **Reading a prompt** handles the whole prompt at once, so a 1K prompt already sends 16 and 32 MB.

**How it was switched on.** NVIDIA's article does not say how to use RoCEnante, and standard vLLM does not call it yet ([open request](https://github.com/vllm-project/vllm/issues/72483)). The recipe used in this paper brings the connection: [`roce_comm.py`](https://github.com/Lightfoundry/dgx8-ergo/blob/main/patches/ergo_opt/roce_comm.py) of Lightfoundry/dgx8-ergo, which is loaded when vLLM starts and hands messages of up to 4 MB to RoCEnante. The settings `ERGO_ROCE_AR=1` (all-reduces) and `ERGO_ROCE_AG=1` (all-gathers) turn it on. For all other results in this paper, both are 0.

### 4.2. Results with Ergo {#ergo-rocenante}

We repeated all tests through the switch with RoCEnante switched on, and nothing else changed:

| Through the switch | TTFT, NCCL | TTFT, RoCEnante | Decode, NCCL (tokens/s) | Decode, RoCEnante (tokens/s) |
|---|---|---|---|---|
| 128 tokens | 0.49 s | 0.46 s | 43.6 | 44.3 |
| 1K | 0.86 s | 0.87 s | 28.7 | 30.4 |
| 8K | 4.27 s | 4.27 s | 27.3 | 29.4 |
| 32K | 17.70 s | 17.60 s | 24.8 | 29.1 |
| 2 × 128 tokens | 0.61 s | 0.59 s | 31.3 | 31.0 |
| 4 × 128 tokens | 0.73 s | 0.75 s | 21.6 | 21.8 |
| 8 × 128 tokens | 0.86 s | 0.92 s | 16.4 | 15.0 |
| 4 × 8K | 17.63 s | 17.42 s | 14.7 | 15.4 |

*Medians, as in Section 3. The ring with NCCL performs like the switch with NCCL (Section 3).*

The results follow the message sizes:

- **Generating for one request is faster.** A decoding step took 80 ms instead of 90 ms (medians), 11% less, after prompts of every length. The messages are 96 and 192 KB however long the prompt was, which is where RoCEnante is fastest.
- **Generating for several requests is not.** Each request adds six tokens to a step, so with four requests the messages are 384 and 768 KB, around the point where the two are equal: a step took 159 ms, against 156 ms with NCCL. With eight requests they are 768 KB and 1.5 MB, where NCCL is faster, and decoding was 9% slower with RoCEnante.
- **Reading prompts of 1K tokens and more is unchanged**, within about 1%. These messages are far above the 4 MB limit, so NCCL carries them in both runs.

The network counters show the trade itself. While Ergo generated for one request, the first Spark sent about 14 Gb/s with RoCEnante and 7 Gb/s with NCCL: more data, and less waiting.

**Very short prompts start sooner.** With one request, the first token came 106 ms sooner after an 8-token prompt (112 against 218 ms) and 32 ms sooner after 120 tokens. Between 200 and 256 tokens it came 7–10% later, and from 300 tokens the two are within 3%:

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/rocenante-short-prompts.png' | relative_url }}" alt="Time to first token for prompts of 8 to 400 tokens, switch with and without RoCEnante" width="560"/></p>
<sub><i>Figure 4: Time to first token by prompt length, one request, medians of eleven requests.</i></sub>

The slower part follows the message sizes. Between 200 and 256 tokens, the messages after the attention block are 3 to 4 MB: the recipe still gives them to RoCEnante, although NCCL is faster at that size. Above 256 tokens they pass the 4 MB limit, and NCCL takes over. The gain up to 120 tokens is larger than the all-reduce times explain: they give a few milliseconds at 8 tokens, against 106 ms measured.

### 4.3. NVIDIA's results {#nvidia-results}

NVIDIA measured a larger gain. With Qwen3.8-27B (NVFP4), one request, an 8K prompt and no speculative decoding, eight Sparks decoded 3.05 times as fast as one Spark through the switch, 3.38 times on the ring and 4.43 times through the switch with RoCEnante. Without RoCEnante, the ring is not behind the switch there either, as in Section 3.

The gain is larger than Ergo's 11% for two reasons. Without speculative decoding, each step handles one token instead of six, so the messages are smaller still. And a 27B model computes less between them, so the all-reduces take a larger share of each step. For the non-quantized version of its model, NVIDIA reports about 18%.

### 4.4. Conclusion: when RoCEnante matters {#rocenante-conclusion}

**With NCCL, a ring of eight and a switch perform the same. With RoCEnante, the switch is faster only where the model sends small messages: generating for one request, and very short prompts. With several requests or long prompts, it brings no gain.**

It is a reason to choose a switch if the cluster mostly serves one user at a time and every token per second counts. For several users at once, or for long prompts, it changes nothing in the comparison of Section 3.

---

## 5. What You Can and Cannot Do Without a Switch {#without-a-switch}

Section 10 of the [TP4 paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#still-need-a-switch' | relative_url }}) lists the workloads that need a switch, and the list applies to eight Sparks too. Three points need an addition.

### 5.1. Expert parallelism: two kinds {#expert-parallelism}

The TP4 paper says that expert parallelism across Sparks does not work on a ring. Yet Ergo runs with expert parallelism here. Both are true, because the name covers two ways of working. In both, each Spark holds whole experts of a Mixture-of-Experts model. They differ in which tokens a Spark has:

- **Each Spark works on different tokens** (expert parallelism with data parallelism). A token must travel to the Sparks that hold its experts, and the results must travel back. That is an all-to-all between every pair of Sparks. This is the kind the TP4 paper means, and **it needs a switch**.
- **All Sparks work on the same tokens** (expert parallelism inside one tensor-parallel group, data parallelism of 1). Every Spark already has every token, computes only the experts it holds, and the partial results are added up in an all-reduce. **This runs on the ring**, like any other tensor parallelism.

In vLLM, `--enable-expert-parallel` with `--tensor-parallel-size 8` and no data parallelism is the second kind.

### 5.2. Batch-sharded sampling needs a switch {#batch-sharded-sampling}

vLLM's `--enable-batch-sharded-sampling` spreads the choice of the next token over the Sparks with an all-to-all. On the ring the launch fails with `ibv_modify_qp failed with 110 Connection timed out`, followed by `batch_shard.py`. Remove the flag; the model runs without it.

### 5.3. One group of eight {#one-group}

A ring of eight cannot be split into two rings of four without recabling, so it serves **one model on all eight Sparks**, or small models on pairs of neighbours. With a switch, the groups are a software setting. This is the main practical reason to choose a switch for eight Sparks.

---

## 6. Setting It Up {#setup}

The [DGX Spark 8-Node Switchless Ring Setup Guide]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }}) covers every step from the cables to a running model. To move an existing switched deployment, follow Part III of the TP4 paper. Only these points differ:

- **Cables and addresses:** eight cables in one loop, and eight addresses in cable order in the setup command. Reboot all eight Sparks once the cables are in place.
- **NCCL settings:** the block of Section 8.1 of the TP4 paper, unchanged. Device names can differ between Sparks, and NCCL ignores names that a Spark does not have, so one recipe can list both sets in `NCCL_IB_HCA`: `rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1,mlx5_0,mlx5_1,mlx5_2,mlx5_3`.
- **Engine options:** no `--enable-batch-sharded-sampling`. The recipe of Lightfoundry/dgx8-ergo also needs RoCEnante switched off (`ERGO_ROCE_AR=0`, `ERGO_ROCE_AG=0`), because it needs a direct path between all Sparks.

No image is rebuilt and no NCCL is patched.

**Support:** NVIDIA recommends a ring for four Sparks and a switch for eight. The Cluster Assistant of [NVIDIA Sync](https://docs.nvidia.com/sync/latest/cluster-assistant.html) sets up as many as eight Sparks through a switch, but only up to four in a ring, so a ring of eight is configured by hand.

---

## 7. Other Work on Rings of Eight {#other-work}

Besides NVIDIA, we know of one project that runs models on a ring of eight Sparks:

- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)** replaces NCCL with its own library, which can relay data through the Sparks in between. With a 32K context it reports 74 / 174 / 259 tokens/s in total for 1 / 4 / 8 requests with DeepSeek-V4.1-Flash at TP8, and 46 / 94 / 129 with GLM-5.3. Its sister project [net-sircl](https://github.com/FujitsuPolycom/net-sircl) keeps NCCL and adds a network plugin; on eight Sparks it has been tested with collective operations, not with a model.

One-shot collectives like RoCEnante are not tied to a switch for good. [Hyperflare](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA's open-source research prototype of an inference server, runs RoCEnante on a physical ring by letting the Sparks in between pass the packets on, for up to sixteen Sparks; its documentation lists rings of four as tested.

Rings of other sizes above four exist as well: a [ring of six](https://forums.developer.nvidia.com/t/377435) that needed two of the NCCL settings used here (`NCCL_IB_MERGE_NICS=0` and `NCCL_IB_SUBNET_AWARE_ROUTING=1`), and a [ring of five](https://github.com/HawkBearPig/dgpp/issues/232).

This paper adds a comparison of ring and switch on the same eight Sparks, with stock NCCL and a model that needs all eight.

---

## 8. Conclusion {#conclusion}

Tensor parallelism needs each Spark to reach only its neighbours, and that does not change with the number of Sparks. Eight DGX Sparks in a ring run a 1.1-trillion-parameter model as they do through a 200 Gb/s switch, with no meaningful difference in time to first token or decode speed. NCCL runs the same ring on both.

**To serve one large model across eight DGX Sparks with tensor parallelism, the switch is not needed.** Plan for one if the cluster will be divided between models, connected to fast storage, or used for all-to-all workloads, or if generation speed for a single user matters most and you want to use RoCEnante.

---

## Appendix: Reproducibility {#reproducibility}

| Item | Value |
|---|---|
| Image | `vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc` |
| vLLM, PyTorch, NCCL | 0.1.dev26190+g7fd7b0f93, 2.14.0, 2.31.2 (as loaded) |
| Model | `Amazon-FMR/Ergo`, revision `6c3135eb`; draft `Amazon-FMR/Ergo-dspark`, revision `dd6ea892` |
| Recipe | Lightfoundry/dgx8-ergo, commit `4a58daf`, configuration r22; 256K context, 12 requests, 8,192 tokens per pass |
| NCCL | ring: Section 6; switch: the two port-1 devices, algorithm chosen by NCCL; four channels on both |
| Ring addresses | eugr/spark-vllm-docker `setup-cluster.sh --topology ring`, commit `e8969e2`, MTU 9000 |
| Long prompts | [netinfermon](https://github.com/openzeka/netinfermon) link-speed plan, seed 20261013 |
| RoCEnante | as in the recipe: `ERGO_ROCE_AR=1`, `ERGO_ROCE_AG=1`, up to 4 MB; FlashInfer 0.7.4; measured on 21 December 2026 |
| Short prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark); prompt-length test of Figure 4: raw token prompts, eleven requests per length |
| Systems | 8× DGX Spark, kernel 6.17.0-1029-nvidia, driver 580.173.02 |

## Resources {#resources}

- [TP4 Inference on a 4× DGX Spark Cluster Without a Switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [Network Link Speed for Tensor-Parallel Inference on DGX Sparks]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [DGX Spark 8-Node Switchless Ring Setup Guide]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/), NVIDIA, October 2026
- [NVIDIA Sync: Cluster Assistant](https://docs.nvidia.com/sync/latest/cluster-assistant.html), supported topologies, December 2026
- [Hyperflare: multi-host serving](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA, ring and chain transport
- [DGX Spark 8-Node AI Cluster Setup Guide]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (with a switch)
