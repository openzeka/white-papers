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

- **Eight DGX Sparks in a ring run TP8 without a switch, and we see no meaningful performance difference.** With Amazon Ergo, a 1.1-trillion-parameter model, time to first token (TTFT) stayed within 5% of the switch for prompts of 1K to 32K tokens, and within about 1% from 8K up. Decode speed differed by up to 7%, in both directions.
- **We do not expect a difference, by design.** For large messages NCCL already uses a ring all-reduce through a switch, so each Spark communicates only with its neighbours in a logical ring. A physical ring gives each of those transfers its own cable. That holds for eight Sparks as it does for four.
- **Expert parallelism can run on the ring.** The TP4 paper lists expert parallelism across Sparks as a reason to keep a switch. That is the kind that needs an all-to-all. Inside one tensor-parallel group it needs only an all-reduce, and Ergo ran that way here (Section 5).
- **NVIDIA's RoCEnante changes this for small messages.** This newer library takes them over from NCCL, and it needs a switch. For a single request it made Ergo's generation steps 11% shorter, and prompts of up to about 120 tokens started sooner. With four requests at once, or while reading long prompts, it made no difference (Section 4).
- **A switch is still needed for flexibility:** two models on four Sparks each, 200 Gb/s access to storage, or all-to-all workloads.

---

## 1. Why No Difference Is Expected {#why-no-difference}

The TP4 paper found no network bottleneck in a ring of four Sparks and left larger rings untested. Its reasoning (Section 3 there) does not depend on the number of Sparks. In tensor parallelism, the Sparks add up their partial results in an *all-reduce*. The **ring all-reduce** of NCCL, the library that performs it, works in steps: in every step, each Spark sends to the next Spark and receives from the previous one. It never needs any other Spark.

- **Prefill** moves large messages. For these, NCCL uses the ring all-reduce even when there is a switch: on eight Sparks we saw it choose the ring for every message from 32 KB up (Section 4.2). Each Spark already talks only to its logical neighbours, and the switch merely forwards every transfer to them. Replacing the switch with direct cables leaves the same bytes, the same steps and the same link speed.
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

From 8K tokens up, TTFT is the same within about 1%; at 1K the difference is 0.04 s. Decode differs by up to 7%, and neither topology is consistently faster. With speculative decoding, the speed of a request depends on how many guessed tokens the model accepts, which varies from text to text. The time per decoding step, which does not depend on that, shows the same picture: a median of 90 ms on both topologies in the single-request tests, and 164 ms on the ring against 156 ms through the switch in P4.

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

## 4. RoCEnante: What a Switch Can Add {#rocenante}

**What we have done so far.** Every result up to this point uses NCCL, NVIDIA's communication library, for all traffic between the Sparks. That is not a special choice for this paper. It is the normal way to run a model across several Sparks: vLLM and SGLang hand their all-reduces to NCCL unless told otherwise, and so did both models of the TP4 paper. With NCCL, the ring and the switch perform the same.

**What is new.** NCCL is no longer the only option for small messages. In October 2026, together with its support for eight-Spark clusters, NVIDIA published results with **RoCEnante**, a library that takes over the small all-reduces from NCCL ([Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)). It is part of [FlashInfer](https://github.com/flashinfer-ai/flashinfer), a library of GPU kernels that vLLM already uses. On eight Sparks behind a switch, NVIDIA reports 45% better decode scaling with it. NVIDIA is still evaluating it and calls it "not a replacement for NCCL, which remains the supported default".

**Why it matters here.** RoCEnante needs a direct path between every pair of Sparks. A switch provides that, and a ring of eight does not. If it made everything faster, the switch would have an advantage that the ring cannot follow, and the result of Section 3 would hold only for clusters without it. So this section asks three questions:

1. What does RoCEnante do differently from NCCL (Section 4.1)?
2. For which messages is it faster, and when does a model send such messages (Section 4.2)?
3. How much does Ergo gain from it, compared with the ring and with the switch as measured so far (Section 4.3)?

Section 4.4 then reads NVIDIA's results in the same light, and Section 4.6 gives the conclusion.

### 4.1. One exchange instead of fourteen steps {#one-shot}

In a ring all-reduce, data passes from neighbour to neighbour. In a tree, it passes up and down a few levels. RoCEnante does neither: every Spark sends its whole input to all the others at once, and each one adds up everything it receives.

| All-reduce across eight Sparks | Ring (NCCL) | RoCEnante |
|---|---|---|
| Steps in sequence | 14 | 1 exchange |
| Data each Spark sends | 1.75 × the message | 7 × the message |
| Must reach | the next Spark | all seven others |

It saves waiting and pays with data. That is worth it as long as the message is small. A ring of eight has no direct path between most Sparks, so RoCEnante in this form needs a switch.

### 4.2. The size of the message decides {#message-size}

We measured one all-reduce across the eight Sparks through the switch, with RoCEnante and with NCCL:

| Message | RoCEnante (µs) | NCCL (µs) | NCCL's choice |
|---|---|---|---|
| 8 KB | 37 | 60 | tree |
| 16 KB | 37 | 86 | tree |
| 32 KB | 37 | 98 | ring |
| 96 KB | 56 | 107 | ring |
| 192 KB | 88 | 128 | ring |
| 384 KB | 159 | 163 | ring |
| 768 KB | 288 | 194 | ring |
| 2 MB | 725 | 304 | ring |

*Mean time per operation, BF16, four NCCL channels. NCCL's choice as reported in its log.*

RoCEnante is about twice as fast for small messages. The two meet at about 400 KB, and above that NCCL is faster. This is the trade of Section 4.1: for a small message, most of the time is waiting for the fourteen steps, and RoCEnante waits only once. For a large message, most of the time is moving the data, and RoCEnante moves four times as much.

**What counts is the size of the message, not the length of the prompt.** The size depends on how many tokens the model works on at once. While it generates, each step handles only the newest tokens, so the messages stay small even after a very long prompt. While it reads a prompt, it handles the whole prompt, or thousands of tokens of it, at once. For a long prompt the messages are many megabytes; only a very short prompt keeps them small.

The table also shows what a switch gives NCCL by itself: a tree for messages of up to 16 KB. Ergo's messages are larger, so NCCL runs the same ring on both topologies.

### 4.3. Ergo: what we expect, and what we measured {#ergo-rocenante}

**How RoCEnante was switched on.** NVIDIA's article does not say how to use it, and standard vLLM does not call it yet ([open request](https://github.com/vllm-project/vllm/issues/72483)). The library itself is already in the vLLM image, as part of FlashInfer. What is missing is the connection, and the recipe used in this paper brings one: [`roce_comm.py`](https://github.com/Lightfoundry/dgx8-ergo/blob/main/patches/ergo_opt/roce_comm.py) of Lightfoundry/dgx8-ergo, a Python file that is loaded when vLLM starts and hands messages of up to 4 MB to RoCEnante. Two settings of the recipe turn it on: `ERGO_ROCE_AR=1` for all-reduces and `ERGO_ROCE_AG=1` for all-gathers. For all other results in this paper, both are 0.

**The expectation follows from the message sizes.** Ergo does two all-reduces in each of its 64 layers. The one after the attention block carries 16 KB per token, and the one after the experts 32 KB per token, because it adds up the routed and the shared experts together. In a generation step with DSpark, each request contributes six tokens: the last one and five guesses. With the times of Section 4.2, that gives:

| What Ergo is doing | Tokens at once | Messages | RoCEnante against NCCL, per message | We expect |
|---|---|---|---|---|
| Generating for 1 request | 6 | 96 and 192 KB | 51 and 40 µs faster | steps about 6 ms shorter |
| Generating for 4 requests | 24 | 384 and 768 KB | 4 µs faster and 94 µs slower | no gain, steps up to 6 ms longer |
| Reading a prompt of 1K or more | 1,000 to 8,192 | 16 MB and more | not used | no change |

*Per step: 64 layers × the sum of both differences. The recipe uses RoCEnante for messages of up to 4 MB and leaves larger ones to NCCL.*

**Then we measured it.** We repeated the long-prompt tests through the switch with RoCEnante switched on, and nothing else changed:

| | TTFT, ring (s) | TTFT, switch (s) | TTFT, switch + RoCEnante (s) | Decode, ring (tokens/s) | Decode, switch (tokens/s) | Decode, switch + RoCEnante (tokens/s) |
|---|---|---|---|---|---|---|
| P1: 1K, 1 request | 0.90 | 0.86 | 0.87 | 27.2 | 28.7 | 30.4 |
| P2: 8K, 1 request | 4.30 | 4.27 | 4.27 | 27.4 | 27.3 | 29.5 |
| P3: 32K, 1 request | 17.89 | 17.70 | 17.60 | 26.5 | 24.8 | 29.1 |
| P4: 4 × 8K at once | 17.76 | 17.63 | 17.42 | 14.4 | 14.7 | 15.4 |

The results follow the expectation in all three cases:

- **Reading prompts: no change, as expected.** The time to first token is within about 1% of the switch with NCCL. These messages are too large for RoCEnante, so NCCL carries them in both runs.
- **Generating for one request: faster, as expected, and at every prompt length.** The time per decoding step fell from 90 ms to 80 ms, or 11% (medians). On the ring it is 90 ms as well. The messages are just as small after a long prompt as after a short one, so the gain appears in all three tests: 10 ms after 1K, 11 ms after 8K and 6 ms after 32K. That is as much as the 6 ms of the table or more; the table leaves out the all-gathers, which RoCEnante also takes over.
- **Generating for four requests: no gain, as expected.** A step took 159 ms, against 156 ms with NCCL. The messages have grown past the point where RoCEnante is faster.

The time per step is the fair measure here. The tokens per second also depend on how many guessed tokens the model accepts, which varies from text to text and explains why they rose by 6% in P1 and by 17% in P3.

**Very short prompts are the other case with small messages**, so we tested them separately, with prompts of 8 to 400 tokens and one request at a time:

| Prompt | TTFT, switch with NCCL (ms) | TTFT, switch + RoCEnante (ms) | Difference |
|---|---|---|---|
| 8 tokens | 218 | 112 | −49% |
| 32 tokens | 288 | 183 | −36% |
| 64 tokens | 337 | 257 | −24% |
| 120 tokens | 408 | 376 | −8% |
| 200 tokens | 423 | 451 | +7% |
| 256 tokens | 473 | 520 | +10% |
| 300 tokens | 431 | 418 | −3% |
| 400 tokens | 503 | 487 | −3% |

*Medians of eleven requests per length.*

The direction is again the expected one: the shorter the prompt, the larger the gain. At 200 and 256 tokens the messages after the attention block are 3 to 4 MB. The recipe still gives them to RoCEnante, although NCCL is faster at that size, so the prompt takes longer. Above 256 tokens they pass the 4 MB limit, NCCL takes over, and the two are within 3%. The gain for the shortest prompts is larger than the times of Section 4.2 alone explain; part of it comes from how the engine runs such small passes.

**The network counters show the trade itself.** While Ergo generated for one request, the first Spark sent about 14 Gb/s with RoCEnante and 7 with NCCL: more data, for less waiting. While it read prompts, it sent the same amount in both runs.

### 4.4. NVIDIA's results in this light {#nvidia-results}

NVIDIA's measurements use Qwen3.8-27B (NVFP4) with one request, an 8K prompt and no speculative decoding. That is the case in which RoCEnante helps most: the smallest messages, and little computing between them.

| Eight Sparks, decode against one Spark | Scaling |
|---|---|
| Switch, without RoCEnante | 3.05× |
| Ring | 3.38× |
| Switch, with RoCEnante | 4.43× |

*From Figure 1 and Table 2 of NVIDIA's article.*

Without RoCEnante, NVIDIA's ring is not behind its switch either, which matches Section 3 with a much smaller model. With RoCEnante, the switch gains 45% in NVIDIA's test and about 11% per step with Ergo. Ergo's messages are larger, and it computes longer between them. For the non-quantized version of its model, NVIDIA itself reports about 18%.

### 4.5. Support, and what is coming for rings {#nvidia-support}

NVIDIA recommends a ring for four Sparks and a switch for eight, to split the cluster, to run all-to-all workloads and to use RoCEnante. Its tools follow that line: the Cluster Assistant of [NVIDIA Sync](https://docs.nvidia.com/sync/latest/cluster-assistant.html) sets up as many as eight Sparks through a switch, but only up to four in a ring. A ring of eight works, but it is configured by hand.

One-shot collectives are not tied to a switch for good. [Hyperflare](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA's open-source research prototype of an inference server, runs RoCEnante on a physical ring by letting the Sparks in between pass the packets on, for up to sixteen Sparks. So far its documentation lists rings of four as tested.

### 4.6. Conclusion: when RoCEnante matters {#rocenante-conclusion}

**With NCCL, the normal way to run a model, a ring of eight and a switch perform the same. RoCEnante gives the switch an advantage when the model works on few tokens at a time: generating for one request, or very few, and reading very short prompts.**

| What the Sparks are doing | Ring or switch, with NCCL | Switch with RoCEnante |
|---|---|---|
| Generating for one request | the same | faster: 11% shorter steps with Ergo, 45% better scaling in NVIDIA's test with a smaller model |
| Reading a very short prompt | the same | faster with Ergo up to about 120 tokens |
| Generating for several requests at once | the same | no gain with Ergo from four requests |
| Reading a prompt of 1K tokens or more | the same | no gain: the messages are too large |

RoCEnante does not make a switch faster in general, and it does not make a ring slower. It is a reason to choose a switch if the cluster mostly serves a single user at a time, or answers very short prompts, and every moment counts. For long prompts, or for several users at once, it changes nothing in the comparison of Section 3.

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

**Support:** NVIDIA supports direct cabling for up to four Sparks (Section 4.5), so a ring of eight is configured by hand.

---

## 7. Other Work on Rings of Eight {#other-work}

Besides NVIDIA, we know of one project that runs models on a ring of eight Sparks:

- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)** replaces NCCL with its own library, which can relay data through the Sparks in between. With a 32K context it reports 74 / 174 / 259 tokens/s in total for 1 / 4 / 8 requests with DeepSeek-V4.1-Flash at TP8, and 46 / 94 / 129 with GLM-5.3. Its sister project [net-sircl](https://github.com/FujitsuPolycom/net-sircl) keeps NCCL and adds a network plugin; on eight Sparks it has been tested with collective operations, not with a model.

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
| Short prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Systems | 8× DGX Spark, kernel 6.17.0-1029-nvidia, driver 580.173.02 |

## Resources {#resources}

- [TP4 Inference on a 4× DGX Spark Cluster Without a Switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [Network Link Speed for Tensor-Parallel Inference on DGX Sparks]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [DGX Spark 8-Node Switchless Ring Setup Guide]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/), NVIDIA, October 2026
- [NVIDIA Sync: Cluster Assistant](https://docs.nvidia.com/sync/latest/cluster-assistant.html), supported topologies, December 2026
- [Hyperflare: multi-host serving](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA, ring and chain transport
- [DGX Spark 8-Node AI Cluster Setup Guide]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (with a switch)
