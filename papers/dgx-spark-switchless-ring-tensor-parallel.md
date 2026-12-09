---
title: TP4 Inference on a 4× DGX Spark Cluster Without a Switch
parent: White Papers
nav_order: 15
lang: en
page_id: dgx-spark-switchless-ring-tensor-parallel
date: 2026-11-30
card_tag: "Technical Guide"
description: >-
  How four DGX Sparks cabled directly in a ring run tensor-parallel inference without a
  switch: why NCCL's ring all-reduce needs only neighbour links, the NCCL settings that
  keep it on the ring with no rebuilt image, and measurements against a 200G switch on
  identically configured Sparks with vLLM and SGLang.
permalink: /papers/dgx-spark-switchless-ring-tensor-parallel/
last_modified_date: 2026-12-09
toc: true
---

> **Publication date:** November 2026
> **Scope:** Why tensor-parallel (TP) inference on four DGX Sparks needs only the links between neighbouring Sparks, how to cable and configure four Sparks as a ring without a switch, the NCCL settings that keep all communication on that ring, and a measured comparison of the ring against a 200 Gb/s switch on identically configured Sparks, with DeepSeek-V4.1-Flash on vLLM and GLM-5.3-Flash on SGLang at TP4.
> **Note:** The measurements apply to the models, inference engines, versions and settings listed in Section 4. The reasoning of Part I and the procedure of Part III carry over to other models and engines that meet the conditions of Section 8.6; the measured numbers do not.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Table of contents

* TOC
{:toc}

---

## Executive Summary

- **The question.** NVIDIA's [DGX Spark HPC Developer Kit](https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/) connects four DGX Sparks directly to their two neighbours in a ring, with no network switch. Can such a ring serve one large model with tensor parallelism across all four Sparks, and how fast is it compared with the usual switched cluster?
- **Why it works.** With tensor parallelism, the Sparks add their partial results together twice per layer in an *all-reduce*. For the large transfers of prefill, NCCL, the library that performs it, already runs a *ring all-reduce* through a switch: every Spark sends only to the next Spark in a logical ring, and the switch merely forwards each step to that neighbour. A physical ring of four cables gives each of those steps a direct 200G cable at the same speed. The small transfers of decode reach the next Spark in one cable hop, with no switch in between. **The ring therefore introduces no network bottleneck, in prefill or in decode.**
- **What does not work on a ring.** Spark 1 and Spark 3, and Spark 2 and Spark 4, have no cable between them. Anything that needs a Spark to reach the opposite Spark fails: NCCL's tree all-reduce, and the all-to-all traffic of expert parallelism across Sparks.
- **What it takes.** Four cables, a reboot, the addressing that NVIDIA's own networking playbook uses, and a block of NCCL environment settings in the serving recipe that keeps NCCL on the ring. **No image is rebuilt, no patched NCCL is loaded and no engine or model code changes:** the NCCL 2.30.7 already inside both tested images has every setting needed.
- **Compared with earlier community approaches.** Earlier switchless setups patch and rebuild NCCL and load it into the container in place of the bundled one, and the first of them used only one PCIe half of each cable, about half of the cable's speed. Our method uses all four RDMA devices of every Spark, the full speed of each cable, with the NCCL already in the image (Appendix A).
- **Measured** with the same software, images, model files and recipes, ring against a 200 Gb/s switch, median of three rounds:
  - **DeepSeek-V4.1-Flash on vLLM:** time to first token (TTFT) 0.87 / 3.91 / 15.78 s on the ring and 0.89 / 3.92 / 15.94 s through the switch for 1K / 8K / 32K-token prompts. Decode speed differed by 8% or less.
  - **GLM-5.3-Flash on SGLang:** TTFT 0.69 / 3.04 / 29.71 s on the ring and 0.68 / 2.99 / 28.51 s through the switch. Decode speed differed by 6% or less.
  - **Equivalent link time for a 32K prompt:** the head Spark’s prefill traffic accounted for 1.74 s on the ring and 1.73 s through the switch for DeepSeek, and 1.53 s on both topologies for GLM. The network did the same work on both.
- **Engine independence.** The change is NCCL settings and host networking only, so it applies to engines that send their cross-node traffic through NCCL and meet the conditions of Section 8.6. Both vLLM and SGLang ran with the same change.
- **When a switch is still needed.** 200 Gb/s links to storage and other systems, expert parallelism across Sparks, or regrouping Sparks between jobs (Section 10).
- **Verdict.** For TP4 on four DGX Sparks, the ring of direct cables introduces no network bottleneck. The measured differences of a few percent go in both directions: they are measurement variability, not a cost of the ring. The switch is not needed.

---

## 1. Introduction

A single DGX Spark holds 128 GB of unified memory. Larger models are served by splitting them across several Sparks connected through their ConnectX-7 network adapters, usually through a switch. With **tensor parallelism**, every layer of the model is split across all the Sparks, so they exchange data many times for every token, and every step of inference waits for the network.

At SC26 NVIDIA announced the [DGX Spark HPC Developer Kit](https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/): four DGX Sparks, each "connected directly to its two neighbors in a ring" over ConnectX-7, "with no network switch to buy or set up". NVIDIA's [Connect Multiple DGX Sparks](https://build.nvidia.com/spark/connect-multiple-sparks/overview) playbook documents how to cable and address four Sparks as such a ring. The steps after that are not yet in NVIDIA's guides: the [NCCL playbook](https://build.nvidia.com/spark/nccl/overview) covers three Sparks on a ring and four Sparks through a switch, and the [vLLM cluster playbook](https://build.nvidia.com/spark/vllm-cluster/overview) lists a switch as required for four Sparks. This paper covers that remaining part: running tensor-parallel inference across all four Sparks of the ring, and checking what it costs.

At first sight a ring looks slower than a switch. Through a switch every Spark reaches every other Spark directly; on a ring, Spark 1 cannot reach Spark 3. The answer lies in how tensor parallelism uses the network. Our earlier paper, [Network Link Speed for Tensor-Parallel Inference on DGX Sparks]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}), used one property of NCCL's ring all-reduce, the idle time between its bursts, to show that a slower link is affordable. This paper uses another property of the same algorithm: every Spark sends only to its neighbour. A ring of cables therefore carries the same traffic as a switch, at the same speed.

Part I (Sections 2–3) explains the network of a DGX Spark, the ring all-reduce and why it maps onto a physical ring, and why NCCL's tree algorithm cannot be used on it. Part II (Sections 4–5) measures both topologies with two models and two inference engines. Part III (Sections 6–9) builds the ring step by step, from a working switched TP4 deployment to the same deployment without a switch, and back. Sections 10–12 draw the conclusions. Appendix A compares our method with earlier community approaches to switchless Sparks, some of which use only half of each cable's speed.

---

# Part I: Theory

## 2. The DGX Spark Network

### 2.1. The ConnectX-7 adapter and its two PCIe links

Each DGX Spark has a ConnectX-7 network adapter with two QSFP ports, each with a nominal link speed of 200 Gb/s. Seen from the back of a Spark, **port 0** is the one closest to the ordinary RJ45 Ethernet port and **port 1** is the one farther away.

The adapter is connected to the GB10 chip over PCIe Gen5, through two separate links of four lanes (×4) each, and every port is reached over both. Linux sees the adapter once per PCIe link, so each port appears twice, as two network interfaces with an RDMA device each:

| Port | Network interfaces | RDMA devices |
|---|---|---|
| Port 0 | `enp1s0f0np0`, `enP2p1s0f0np0` | `rocep1s0f0`, `roceP2p1s0f0` |
| Port 1 | `enp1s0f1np1`, `enP2p1s0f1np1` | `rocep1s0f1`, `roceP2p1s0f1` |

The names can differ between units (one of our switched Sparks shows its RDMA devices as `mlx5_1` and `mlx5_3`); `ibdev2netdev` lists the pairs on each host. One PCIe half carries about **111 Gb/s** on its own, measured with `ib_write_bw`; with both halves of a port sending at once, each carries about 98 Gb/s, about **196 Gb/s** per port in each direction. NCCL, the library inference engines use for communication between the Sparks, treats each RDMA device as a separate network path and needs both halves of a port to reach full speed. The traffic itself is RDMA over Ethernet (RoCE v2): the adapters move data directly between the applications' memory, without the operating system's network stack.

### 2.2. Two ways to connect four Sparks

In the usual **switched** cluster ([DGX Spark 4-Node Cluster Setup]({{ '/papers/dgx-spark-4node-cluster-setup/' | relative_url }})), one port of every Spark is cabled to its own 200G switch port, and all four Sparks share one subnet per PCIe half. Every Spark can reach every other Spark directly, at up to about 196 Gb/s.

In the **ring**, both ports of every Spark are used, and no switch is involved. Port 0 of each Spark is cabled to port 1 of the next one, and the last Spark closes the ring back to the first:

| Cable | From | To |
|---|---|---|
| 1 | Spark 1, port 0 | Spark 2, port 1 |
| 2 | Spark 2, port 0 | Spark 3, port 1 |
| 3 | Spark 3, port 0 | Spark 4, port 1 |
| 4 | Spark 4, port 0 | Spark 1, port 1 |

This is the four-Spark "direct ring" of NVIDIA's [cabling guide](https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices). Each cable is a point-to-point link with two subnets, one per PCIe half, so the ring has eight subnets. Each Spark has all four of its RDMA devices in use: two face the next Spark and two face the previous one.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/topology.png' | relative_url }}" alt="Four Sparks in a ring, port 0 to the next Spark's port 1, two subnets per cable, and no link between opposite Sparks" width="820"/></p>
<sub><i>Figure 1: The four-Spark ring. Left: cable order and the two subnets of each cable (10.20.x.0/24). The arrows show the direction in which the all-reduce traffic flows. Right: the opposite Sparks have no link between them.</i></sub>

### 2.3. What the ring cannot reach

Spark 1 and Spark 3, and Spark 2 and Spark 4, have no cable between them. RDMA traffic cannot cross the middle Spark either: RoCE is not routed by the host, and enabling IP forwarding on the Sparks did not make the opposite Spark reachable in our tests. Any operation that needs a Spark to exchange data directly with the opposite Spark therefore fails on the ring, typically as a hang at startup.

Two smaller consequences follow. There is no high-speed subnet that all four Sparks share, so the startup handshake of NCCL and of the inference engine (the *bootstrap*) runs over the 10GbE management port, `enP7s7`, which must connect all four Sparks to one LAN. And a single failed cable breaks the tensor-parallel group, as a failed switch port would.

---

## 3. How Tensor Parallelism Uses the Network

### 3.1. Partial results and the all-reduce

In tensor parallelism with four Sparks (TP4), each split weight matrix is cut into four slices, one per Spark. Twice per layer, after the attention block and after the feed-forward or Mixture-of-Experts block, the four partial results have to be added together before the next layer can start. This is an **all-reduce**: every Spark contributes a block and receives the full sum. Section 3 of the [link-speed paper]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) works through the block sizes in detail.

### 3.2. The ring all-reduce: who sends to whom

NCCL's **ring all-reduce** arranges the Sparks in a logical ring and cuts each block into as many segments as there are Sparks. It runs in two phases. In the first, *reduce-scatter*, each Spark sends one segment to the next Spark in every step, and the receiving Spark adds it to its own copy of that segment; after three steps each of the four Sparks holds the complete sum of one segment. In the second, *all-gather*, the finished segments travel around the ring once more until every Spark has the full sum.

<p><img src="{{ '/papers/dgx-spark-link-speed-tensor-parallel/images/ring-allreduce-steps.png' | relative_url }}" alt="Ring all-reduce among four Sparks, step by step: reduce-scatter in three ring steps, then all-gather in three ring steps" width="820"/></p>
<sub><i>Figure 2: Ring all-reduce among four Sparks. In every step, each Spark sends to the next Spark and receives from the previous one.</i></sub>

In each of the 2 × (N − 1) = 6 steps, every Spark sends one segment, a quarter of its block, **to the next Spark only**, and receives one from the previous Spark only. Over the whole all-reduce each Spark sends 1.5× its block, the minimum average send volume per rank ([Patarasuk & Yuan, 2009](https://www.cs.fsu.edu/~xyuan/paper/09jpdc.pdf)).

### 3.3. Why the logical ring fits the physical ring

The ring all-reduce never needs a direct link between Spark 1 and Spark 3. Every transfer goes from a Spark to its successor. On the physical ring of Section 2.2, the successor is the Spark at the other end of the cable on port 0, so every transfer of the all-reduce has a direct cable, and the opposite Sparks are never involved.

The amount of data and its speed do not change either. In both topologies each Spark sends 1.5× its block per all-reduce, through one port, at up to about 196 Gb/s. Through a switch, NCCL runs the large all-reduces as this same ring (Section 3.4): each Spark already sends only to its logical neighbour, and the switch forwards each step to it. The switch cannot remove a step or reduce the bytes each Spark sends. Each step is one transfer between neighbours, with or without a switch in between, so **for this traffic the switch adds nothing that the cable does not already provide**, and removing it takes nothing away.

On the ring the traffic also takes a fixed direction. Each Spark sends almost all of it out of port 0, towards the next Spark, and receives it on port 1 (Section 5.4). The opposite direction of each cable stays almost idle.

### 3.4. Ring or tree, and why the ring is forced here

The ring is not NCCL's only all-reduce algorithm. Between DGX Sparks, NCCL chooses for every all-reduce between the ring and a **tree**, a *double binary tree* in which partial sums flow up two trees and the result flows back down ([NCCL 2.4: double binary trees](https://developer.nvidia.com/blog/massively-scale-deep-learning-training-nccl-2-4/)). It estimates the time of each algorithm as a fixed latency plus the bytes divided by an effective bandwidth, and picks the faster one ([Understanding NCCL tuning](https://developer.nvidia.com/blog/understanding-nccl-tuning-to-accelerate-gpu-to-gpu-communication)). The ring needs 2 × (N − 1) steps in sequence, six for four Sparks; a tree needs about 2 × log₂ N, four for four Sparks, but in it some Sparks send more than in a ring. The tree can therefore be faster for small transfers, where fixed delays dominate, and the ring for large ones, where moving the bytes dominates.

<p><img src="{{ '/papers/dgx-spark-link-speed-tensor-parallel/images/allreduce-ring-vs-tree.png' | relative_url }}" alt="Ring and double binary tree all-reduce among four Sparks, with the amount each Spark sends" width="820"/></p>
<sub><i>Figure 3: Ring and tree all-reduce among four Sparks. In the tree, Spark 1 exchanges data with Spark 3, which has no cable to it on the ring.</i></sub>

The tree cannot run on the ring. With four Sparks, NCCL's tree pairs rank 0 with rank 2 (in our launch log: `Trees [0] 2/-1/-1->0->-1`), and on the ring these two Sparks are the opposite ones. If NCCL sets up the tree connections at startup, the connection to the opposite Spark times out and the launch hangs. NCCL must therefore be limited to the ring (`NCCL_ALGO=Ring`) and must not open the tree's connections at all (Section 8).

For the large prefill transfers, which decide how long a prompt takes, forcing the ring changes nothing: NCCL picks the ring for them through a switch as well. Our counters show it. Each Spark sent the same prefill traffic per prompt token on both topologies (Section 5.4), and on the switched four-Spark cluster of the link-speed paper the measured traffic per Spark was within 2% of the ring all-reduce's volume, with all four Sparks sending the same number of bytes to within 0.02%. During decode the transfers are a few kilobytes and are set by fixed delays, not by link speed; through a switch NCCL may run some of them as a tree, while on the ring each step is a single cable hop. NCCL still adapts its transfer protocol to the size within the ring: in a GLM-5.3-Flash run, decode transfers of 8–152 KB used the low-latency protocol LL and the prefill transfers SIMPLE, the full-bandwidth protocol.

### 3.5. Prefill and decode on the ring

As the [link-speed paper]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) (Section 4) shows, large prefill transfers fill the link in bursts and are **bandwidth-bound**, while the small transfers during decode carry kilobytes per step and are **latency-bound**. On the ring this gives a clear expectation:

- **Prefill** runs the same ring all-reduce as through a switch: the same bytes, between the same neighbours, in the same number of steps, at the same link speed. The time to first token should not change.
- **Decode** moves only kilobytes per step, far below what either topology can carry, so link speed plays no part. Each step crosses one cable on the ring and two cables plus the switch through a switch. Neither topology has a bottleneck here either.

By design, then, the ring takes nothing away from tensor-parallel inference. The measurements of Part II test this expectation.

---

# Part II: Measurement

## 4. Test Design

### 4.1. Changing only the topology

Both topologies were measured on identically configured DGX Sparks with the same software (kernel 6.17.0-1029-nvidia, driver 580.173.02), the same images, the same model files and the same serving recipes apart from the NCCL block of Section 8.1. Before every run, each Spark's GPU had to reach at least 80 TFLOPS in a BF16 matrix multiplication, and swap was cleared.

### 4.2. Setup

| Item | Value |
|---|---|
| Systems | 4× NVIDIA DGX Spark (GB10, 128 GB unified memory), kernel 6.17.0-1029-nvidia, driver 580.173.02 |
| Ring | four QSFP112 direct-attach cables, port 0 → next Spark's port 1, eight /24 subnets, MTU 9000 |
| Switch | MikroTik CRS804, one 200G port per Spark (port 1 of each Spark), MTU 9000 |
| Model 1 · engine | **DeepSeek-V4.1-Flash-1017 · vLLM 0.28.1rc1**, NCCL 2.30.7, multiprocessing launcher (no Ray) |
| Model 2 · engine | **GLM-5.3-Flash (FP8) · SGLang 0.5.22.dev7**, NCCL 2.30.7 |
| Parallelism | TP4: one model instance across all four Sparks |
| DeepSeek settings | DSpark speculative decoding (5 tokens), up to 8,192 batched tokens per pass, 300K context, up to 8 concurrent requests |
| GLM settings | DFlash2 speculative decoding (1B draft model, block of 8), Triton attention, FP8 KV cache, 262K context, up to 8 running requests |

### 4.3. Test plan

| Test | Requests | Prompt → output tokens | Purpose |
|---|---|---|---|
| P1 | 1 | 1,024 → 1,024 | a short prompt |
| P2 | 1 | 8,192 → 1,024 | a typical long prompt |
| P3 | 1 | 32,768 → 1,024 | a long document |
| P4 | 4, arriving together | 4 × 8,192 → 1,024 | several requests at once |
| Short prompts | 1, 2, 4 and 8 at once, 10 rounds each | 68–86 → 128 | many short chat requests; the most sensitive to the per-step delays of small transfers |

Each test of P1–P4 ran one warm-up round, which is not counted, and then three measured rounds. That gives, for each model and topology, 3 measured requests for each of P1, P2 and P3 and 12 for P4 (four per round). The short-prompt sweep ran one warm-up request and then ten measured rounds at each of 1, 2, 4 and 8 concurrent requests, 10 × (1 + 2 + 4 + 8) = **150 measured requests** per model and topology. Every request completed with its full output.

### 4.4. Tools and prompt content {#test-tools}

**P1–P4** were sent by the predecessor of [netinfermon](https://github.com/openzeka/netinfermon), our open-source tool that runs an LLM benchmark and records the RDMA traffic of the Spark's network adapter on the same clock. The test plan is the one netinfermon ships as its link-speed plan, with the same fixed seed on both topologies, so both received exactly the same prompts.

- **Content:** every prompt starts with one of 100 questions from different fields, each asking the model to answer as an expert (a historian, a hydrologist, a nephrologist, a linguist and so on), followed by background notes, text taken from the other questions, up to the target length of 1K, 8K or 32K tokens. The length is sized with the server's own tokenizer.
- **Output:** exactly 1,024 tokens per request. The request sets the minimum and maximum output length to the same value and ignores the end-of-sequence token, so every decode measurement covers the same number of tokens. Each request's output length was checked.

**The short-prompt sweep** used the [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark), the tool behind our LLM Inference Explorer, with the same 100 questions sent on their own: 68–86 input tokens as measured, and exactly 128 output tokens.

### 4.5. Keeping the prefix cache out of the measurement {#prefix-cache}

vLLM and SGLang keep the KV cache of earlier requests and reuse it when a new prompt starts with the same tokens (*prefix caching*). A prompt served from that cache skips most of its prefill, and its TTFT then measures neither the GPUs nor the network. Every measured request therefore had to pay its full prefill:

- **A fresh model instance** for every model and topology, so the cache started empty.
- **Long prompts (P1–P4):** the background notes are put together in a new random order for every request, so two requests can share at most their opening question. In P1–P3 no measured request began with the same question as an earlier request; in P4 at most the opening question, under 2% of an 8K prompt, could be reused.
- **Short prompts:** every prompt starts with a tag unique to the request, made of the run's ID and the request number, so no request shares even its first token with another.
- **Warm-up rounds** are not counted.

The results confirm it. A prompt served from the cache returns its first token in a fraction of its normal time; an 8K prompt would take well under a second instead of 3–4 s. None of the measured P1–P3 requests was more than 7% faster than the median of its test.

### 4.6. What was measured

- **TTFT (time to first token):** from sending a request to receiving its first token. For P4, the time until the last of the four requests receives its first token (*last first token*).
- **Decode speed:** tokens per second after the first token, per request.
- **Network traffic:** the RDMA counters of the head Spark's adapter, sampled at millisecond resolution on the same clock as the requests ([netinfermon](https://github.com/openzeka/netinfermon) records the same way).
- **Medians:** P1–P4 use three measured rounds. At P4 we report the median round’s last first token and the median per-request decode speed. The short-prompt sweep uses ten rounds per concurrency level.

---

## 5. Results: Ring vs Switch

### 5.1. Time to first token

| TTFT, median (s) | DeepSeek-V4.1-Flash · vLLM, ring | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, ring | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| P1: 1K | 0.87 | 0.89 | 0.69 | 0.68 |
| P2: 8K | 3.91 | 3.92 | 3.04 | 2.99 |
| P3: 32K | 15.78 | 15.94 | 29.71 | 28.51 |
| P4: 4 × 8K, last first token | 15.64 | 15.47 | 20.33 | 24.12 |

For single prompts of 1K to 32K tokens, the two topologies differ by 5% or less for both models, and neither is consistently faster: for DeepSeek the ring was marginally ahead for single prompts and the switch for four prompts at once; for GLM the switch was marginally ahead for single prompts and the ring for four prompts at once. Differences this small, in both directions, are measurement variability. P4 for GLM is discussed in Section 5.5.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/ttft.png' | relative_url }}" alt="Median time to first token, ring and switch, for DeepSeek-V4.1-Flash on vLLM and GLM-5.3-Flash on SGLang" width="820"/></p>
<sub><i>Figure 4: Median time to first token (P4: last first token), ring and switch.</i></sub>

### 5.2. Decode speed

| Decode, median (tokens/s per request) | DeepSeek-V4.1-Flash · vLLM, ring | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, ring | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| P1: 1K | 33.0 | 34.8 | 34.3 | 34.7 |
| P2: 8K | 29.5 | 31.9 | 26.0 | 24.6 |
| P3: 32K | 27.9 | 28.6 | 16.5 | 15.8 |
| P4: 4 × 8K | 12.9 | 12.6 | 12.1 | 11.5 |

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/decode.png' | relative_url }}" alt="Median decode speed per request, ring and switch, for DeepSeek-V4.1-Flash on vLLM and GLM-5.3-Flash on SGLang" width="820"/></p>
<sub><i>Figure 5: Median decode speed per request, ring and switch.</i></sub>

Decode speed differed by at most 8% for DeepSeek and 6% for GLM. The direction varied with model and prompt: the switch was faster for DeepSeek's shorter prompts, and the ring for GLM's longer ones.

### 5.3. Short prompts at higher concurrency

| 68–86 → 128 tokens | DeepSeek-V4.1-Flash · vLLM, ring | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, ring | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| 1 request: TTFT p50 (ms) / decode (tokens/s) | 343 / 31.5 | 339 / 32.6 | 377 / 46.6 | 386 / 44.0 |
| 2 requests | 437 / 21.1 | 440 / 21.7 | 473 / 32.5 | 464 / 30.2 |
| 4 requests | 619 / 13.0 | 611 / 12.9 | 644 / 19.7 | 680 / 19.2 |
| 8 requests | 821 / 8.8 | 827 / 8.6 | 938 / 14.6 | 930 / 14.2 |

With inputs of 68–86 tokens the network carries only small transfers, so this sweep is the most sensitive to the per-step delays of Section 3.4. TTFT agrees within 6% on both models, with neither topology consistently ahead. Decode speed agrees within 5% for DeepSeek; for GLM the ring was up to 8% faster with one and two requests and within 3% with four and eight. Even here, where per-step delays weigh most, the ring is not slower.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/short-prompts.png' | relative_url }}" alt="Short-prompt TTFT and decode speed at 1, 2, 4 and 8 concurrent requests, ring and switch" width="820"/></p>
<sub><i>Figure 6: Short prompts (68–86 → 128 tokens) at 1, 2, 4 and 8 concurrent requests: TTFT p50 (top) and median decode speed per request (bottom), ring and switch.</i></sub>

### 5.4. The traffic on the ring

The traffic counters show why no difference is to be expected: the network did the same work on both topologies. The prefill traffic per prompt token was the same on both, 1.29 MB per Spark for DeepSeek and 1.14 MB for GLM, and so was the time it would occupy the link:

| Prefill traffic as link time (s) | DeepSeek, ring | DeepSeek, switch | GLM, ring | GLM, switch |
|---|---|---|---|---|
| P2: 8K | 0.43 | 0.43 | 0.38 | 0.38 |
| P3: 32K | 1.74 | 1.73 | 1.53 | 1.53 |
| P4: 4 × 8K | 1.73 | 1.73 | 1.53 | 1.53 |

*Equivalent link time: the bits the head Spark sent during prefill, divided by the 195 Gb/s reference rate of the test plan.* On both topologies this amounted to only 5–12% of prefill time. GPU computation occupies much of the interval between transfers.

On the ring, the head Spark sent 98.0% (DeepSeek) and 98.7% (GLM) of its bytes out of port 0, split across both PCIe halves, towards the next Spark (Figure 7). Through the switch, the same traffic left port 1, its only connected port. This is the logical ring of Section 3.3 running on the physical one.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/port-share.png' | relative_url }}" alt="Share of the head Spark's transmitted bytes per port, ring and switch" width="820"/></p>
<sub><i>Figure 7: Share of the head Spark's transmitted bytes per port over the measured tests P1–P4. On the ring, almost everything leaves port 0, towards the next Spark.</i></sub>

The traffic over time looks the same on both topologies (Figure 8): bursts during prefill that reach 170–185 Gb/s in 5 ms windows, separated by gaps in which the GPUs compute, followed by low decode traffic.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/prefill.png' | relative_url }}" alt="Transmitted traffic of the head Spark during one 8K prompt, ring and switch" width="820"/></p>
<sub><i>Figure 8: Traffic sent by the head Spark during one 8K-token request (DeepSeek-V4.1-Flash, vLLM, P2, first measured round, 5 ms bins), ring above and switch below.</i></sub>

### 5.5. Where the measurement departs from the expectation

Only one value stands out: GLM's P4, 20.33 s on the ring and 24.12 s through the switch. The three rounds show why:

| GLM-5.3-Flash · SGLang, P4 last first token (s) | Round 1 | Round 2 | Round 3 | Median |
|---|---|---|---|---|
| Ring | 11.9 | 20.3 | 20.5 | 20.33 |
| Switch | 11.6 | 24.1 | 24.1 | 24.12 |

On both topologies, the rounds fall into two groups: about 12 s when SGLang processes the four 8K prompts together, and 20–24 s when it takes them in turn while the earlier requests are already decoding. Which of the two happens can depend on how the four requests arrive at the engine's scheduler. Both topologies had one fast and two slow rounds, and the prefill traffic took the same link time on both (1.53 s), a pattern consistent with scheduling affecting the last first token. DeepSeek on vLLM does not show this pattern; its P4 rounds stayed between 15.3 and 16.1 s on both topologies.

---

# Part III: Building the Ring

## 6. Before You Recable

This part moves an existing switched deployment to a ring. To set up a new DGX Spark HPC Developer Kit from scratch, from node preparation to a running model, follow the [DGX Spark HPC Developer Kit Setup Guide]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }}).

Moving a switched TP4 deployment to a ring changes three things: the cables, the host addressing and the NCCL block of the serving recipe. **The image, the model files and the engine settings stay as they are.** Check four things first:

- **The NCCL your engine actually loads** must support subnet-aware routing. Launch the switched deployment with `NCCL_DEBUG=INFO` and look for the version line; both of our images load **2.30.7**:

  ```
  NCCL INFO NCCL version 2.30.7+cuda13.3
  ```

  Read it from the log only. The image's `NCCL_VERSION` variable and PyTorch's `torch.cuda.nccl.version()` can name a different library than the one loaded: the SGLang image also contains an older 2.28.3, which lacks the setting, but loads 2.30.7. NVIDIA's NCCL playbook builds 2.31.2 for its three-Spark ring. We have not determined the oldest release that works.
- **Only all-reduce, all-gather and reduce-scatter** may cross the Sparks (Section 8.6). No expert parallelism across Sparks.
- **All four management ports (`enP7s7`) on one LAN**, with SSH from Spark 1 to the others as a sudo-capable user.
- **Four QSFP112 direct-attach cables** from NVIDIA's [approved list](https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices), and a backup of `/etc/netplan/` on every Spark.

## 7. Building the Ring Step by Step

### 7.1. Cable and reboot

1. Stop the inference service on all four Sparks.
2. Number the Sparks 1 to 4. Spark 1 is the head node.
3. Connect **port 0 of each Spark to port 1 of the next**, and Spark 4's port 0 back to Spark 1's port 1 (table in Section 2.2). Port 0 is the one next to the RJ45 port.
4. **Reboot all four Sparks with every cable in place.** A port that gets its cable while the Spark is running sends at only about 13 Gb/s until the next reboot.

### 7.2. Address the ring

On Spark 1, with the four management addresses in cable order:

```bash
git clone https://github.com/eugr/spark-vllm-docker.git
cd spark-vllm-docker
./setup-cluster.sh <spark1> <spark2> <spark3> <spark4> --topology ring --dry-run
./setup-cluster.sh <spark1> <spark2> <spark3> <spark4> --topology ring --yes
./setup-cluster.sh --doctor --dry-run
```

The first command only shows the plan. The second writes eight /24 subnets from 10.20.0.0/16, two per cable, to `/etc/netplan/98-spark-vllm-docker.yaml` on every Spark and sets up passwordless SSH between them. The third must end with all checks passed; if it fails, the Sparks were probably listed out of cable order. This is the same helper that NVIDIA's [manual setup](https://build.nvidia.com/spark/connect-multiple-sparks/overview) uses. We used commit `e8969e2`, which sets MTU 9000 on the ConnectX-7 interfaces by default, and measured everything at MTU 9000. NVIDIA's playbook uses `--mtu 1500` for rings.

**Why use jumbo frames here?** On a clean point-to-point cable, a larger RoCE payload lets the adapter carry a long prefill transfer in fewer packets. That reduces the header bytes per useful byte and the packet rate the adapter must sustain. Ethernet MTU 9000 gives the ConnectX-7 room for a [RoCE path MTU](https://docs.nvidia.com/holoscan/sensor-bridge/support/notes) of up to 4,096 bytes, which `ibv_devinfo` reports as the active MTU on our Sparks. A short message that already fits in one packet gains nothing from the packet-count reduction. We verified jumbo connectivity across all eight ring subnets, measured about 196 Gb/s in one direction on a cable, and served both models with this setting, a working jumbo-frame configuration beyond the playbook's 1500-byte example.

### 7.3. Check the links

Test each cable with both PCIe halves at once. For cable 1 (Spark 1 → Spark 2), on **Spark 2**:

```bash
ip -4 -br addr show | grep np1          # note the two port-1 addresses
ib_write_bw -d rocep1s0f1   -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18515 &
ib_write_bw -d roceP2p1s0f1 -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18516 &
```

then on **Spark 1**, with Spark 2's addresses:

```bash
ib_write_bw -d rocep1s0f0   -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18515 <spark2-enp1s0f1np1-address> &
ib_write_bw -d roceP2p1s0f0 -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18516 <spark2-enP2p1s0f1np1-address>
```

Each half should report about **98 Gb/s**, about 196 Gb/s per cable. Repeat for cables 2–4. Check the RDMA device names with `ibdev2netdev` first; they can differ between units, and so can the GID index (`-x 3` here: the IPv4 RoCE v2 entry).

## 8. Running the Model on the Ring

### 8.1. The NCCL block

In a switched recipe, **replace the NCCL, Gloo and socket-interface lines that select the network paths with this block in the recipe’s `env` section.** Preserve the remaining model- and engine-specific settings.

```yaml
  NCCL_NET: IB
  NCCL_IB_DISABLE: '0'
  NCCL_IB_HCA: rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1
  NCCL_IB_ROCE_VERSION_NUM: '2'
  NCCL_IB_ADDR_FAMILY: AF_INET
  NCCL_NET_PLUGIN: none
  NCCL_SOCKET_IFNAME: enP7s7
  GLOO_SOCKET_IFNAME: enP7s7
  TP_SOCKET_IFNAME: enP7s7
  NCCL_NVLS_ENABLE: '0'
  NCCL_CROSS_NIC: '1'
  NCCL_IB_MERGE_NICS: '0'
  NCCL_IB_SUBNET_AWARE_ROUTING: '1'
  NCCL_ALGO: Ring
  NCCL_CUMEM_ENABLE: '1'
  NCCL_RUNTIME_CONNECT: '1'
  NCCL_IGNORE_CPU_AFFINITY: '1'
  NCCL_DEBUG: INFO
  NCCL_DEBUG_SUBSYS: INIT,NET
```

For SGLang, also set `MN_IF_NAME: enP7s7`. Remove any other `NCCL_IB_*` lines of the switched recipe that this block does not set, such as a fixed `NCCL_IB_GID_INDEX` or `NCCL_IB_ADDR_RANGE`.

### 8.2. Full recipe: DeepSeek-V4.1-Flash on vLLM

The complete ring recipe used in this paper, for the [sparkrun](https://github.com/spark-arena/sparkrun) launcher. The image `vllm-dsv41` is the vLLM image of the switched deployment, unchanged; use your own.

{% raw %}
```yaml
recipe_version: '1'
model: deepseek-ai/DeepSeek-V4.1-Flash-1017
runtime: vllm-distributed
min_nodes: 4
container: vllm-dsv41:latest
defaults:
  port: 8000
  host: 0.0.0.0
  tensor_parallel: 4
  gpu_memory_utilization: 0.80
  max_model_len: 300000
  max_num_seqs: 8
  max_num_batched_tokens: 8192
  block_size: 128
  served_model_name: deepseek-v4.1-flash-1017
env:
  NCCL_NET: IB
  NCCL_IB_DISABLE: '0'
  NCCL_IB_HCA: rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1
  NCCL_IB_ROCE_VERSION_NUM: '2'
  NCCL_IB_ADDR_FAMILY: AF_INET
  NCCL_NET_PLUGIN: none
  NCCL_SOCKET_IFNAME: enP7s7
  GLOO_SOCKET_IFNAME: enP7s7
  TP_SOCKET_IFNAME: enP7s7
  NCCL_NVLS_ENABLE: '0'
  NCCL_CROSS_NIC: '1'
  NCCL_IB_MERGE_NICS: '0'
  NCCL_IB_SUBNET_AWARE_ROUTING: '1'
  NCCL_ALGO: Ring
  NCCL_CUMEM_ENABLE: '1'
  NCCL_RUNTIME_CONNECT: '1'
  NCCL_IGNORE_CPU_AFFINITY: '1'
  NCCL_DEBUG: INFO
  NCCL_DEBUG_SUBSYS: INIT,NET
  DSV41_ENGRAM_DISK: '1'
  DSV41_ENGRAM_DISK_THREADS: '32'
  DSV41_ENGRAM_DISK_CHUNK: '16'
  VLLM_USE_BREAKABLE_CUDAGRAPH: '1'
  MAX_JOBS: '2'
  FLASHINFER_NVCC_THREADS: '1'
  VLLM_USE_FLASHINFER_SAMPLER: '0'
  OMP_NUM_THREADS: '1'
  HF_HUB_OFFLINE: '1'
  TRANSFORMERS_OFFLINE: '1'
  VLLM_ENGINE_READY_TIMEOUT_S: '3600'
  PYTORCH_CUDA_ALLOC_CONF: expandable_segments:True
  VLLM_USE_RUST_FRONTEND: '0'
  VLLM_HAS_FLASHINFER_CUBIN: '1'
  TORCH_CUDA_ARCH_LIST: 12.1a
  FLASHINFER_CUDA_ARCH_LIST: 12.1a
  FLASHINFER_DISABLE_VERSION_CHECK: '1'
command: |
  vllm serve {model} \
    --served-model-name {served_model_name} \
    --host {host} --port {port} \
    --trust-remote-code \
    --tensor-parallel-size {tensor_parallel} \
    --gpu-memory-utilization {gpu_memory_utilization} \
    --max-model-len {max_model_len} \
    --max-num-seqs {max_num_seqs} \
    --max-num-batched-tokens {max_num_batched_tokens} \
    --block-size {block_size} \
    --engram-config '{{"cpu_offload": false}}' \
    --default-chat-template-kwargs '{{"thinking": false}}' \
    --tool-call-parser deepseek_v41 \
    --enable-auto-tool-choice \
    --reasoning-parser deepseek_v41 \
    --limit-mm-per-prompt '{{"image":4}}' \
    --mm-processor-cache-gb 1 \
    --speculative-config '{{"method":"dspark","num_speculative_tokens":5,"draft_sample_method":"probabilistic","rejection_sample_method":"block","enable_adaptive_verification":false}}' \
    --compilation-config '{{"cudagraph_mode":"FULL_AND_PIECEWISE","cudagraph_capture_sizes":[5,6,10,12,15,18,20,24,25,30,35,36,40,42,48]}}' \
    --distributed-executor-backend mp
```
{% endraw %}

Save it as `deepseek-v4.1-flash-ring.yaml` on Spark 1 and launch it with the management addresses, head first:

```bash
sparkrun run deepseek-v4.1-flash-ring.yaml --hosts <spark1>,<spark2>,<spark3>,<spark4>
```

### 8.3. Full recipe: GLM-5.3-Flash on SGLang

{% raw %}
```yaml
pre_exec:
  - "sed -i 's/aux_hidden_state = hidden_states + residual$/aux_hidden_state = hidden_states + residual if residual is not None else hidden_states/' /opt/sglang/lib/python3.12/site-packages/sglang/srt/models/glm5_next.py"
  - "grep -q 'residual is not None else hidden_states' /opt/sglang/lib/python3.12/site-packages/sglang/srt/models/glm5_next.py"
recipe_version: "2"
model: zai-org/GLM-5.3-Flash
runtime: sglang
container: sglang-glm53-dflash2:pr36708
min_nodes: 4
max_nodes: 4
defaults:
  port: 8000
  host: 0.0.0.0
  tensor_parallel: 4
  gpu_memory_utilization: 0.80
  max_model_len: 262144
  max_running_requests: 8
  served_model_name: glm-5.3-flash
  attention_backend: triton
  cuda_graph_backend_decode: disabled
  cuda_graph_max_bs_decode: 16
  speculative_dflash_block_size: 8
  kv_cache_dtype: fp8_e4m3
  reasoning_parser: glm45
  tool_call_parser: glm47
  speculative_algorithm: DFLASH
  speculative_draft_model_path: incoai/GLM-5.3-Flash-DFlash2
  speculative_draft_attention_backend: fa4
env:
  HF_HUB_OFFLINE: "1"
  TRANSFORMERS_OFFLINE: "1"
  PYTORCH_CUDA_ALLOC_CONF: "expandable_segments:True"
  TORCH_CUDA_ARCH_LIST: "12.1a"
  CUTE_DSL_ARCH: "sm_121a"
  NCCL_NET: "IB"
  NCCL_IB_DISABLE: "0"
  NCCL_IB_HCA: "rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1"
  NCCL_IB_ROCE_VERSION_NUM: "2"
  NCCL_IB_ADDR_FAMILY: "AF_INET"
  NCCL_NET_PLUGIN: "none"
  NCCL_SOCKET_IFNAME: "enP7s7"
  GLOO_SOCKET_IFNAME: "enP7s7"
  TP_SOCKET_IFNAME: "enP7s7"
  MN_IF_NAME: "enP7s7"
  NCCL_NVLS_ENABLE: "0"
  NCCL_CROSS_NIC: "1"
  NCCL_IB_MERGE_NICS: "0"
  NCCL_IB_SUBNET_AWARE_ROUTING: "1"
  NCCL_MAX_NCHANNELS: "4"
  NCCL_MIN_NCHANNELS: "4"
  NCCL_IGNORE_CPU_AFFINITY: "1"
  NCCL_ALGO: "Ring"
  NCCL_CUMEM_ENABLE: "1"
  NCCL_RUNTIME_CONNECT: "1"
  NCCL_DEBUG: "INFO"
  NCCL_DEBUG_SUBSYS: "INIT,NET"
command: |
  python3 -m sglang.launch_server \
    --model-path {model} \
    --served-model-name {served_model_name} \
    --host {host} --port {port} \
    --trust-remote-code \
    --tp-size {tensor_parallel} \
    --attention-backend {attention_backend} \
    --cuda-graph-backend-decode {cuda_graph_backend_decode} \
    --cuda-graph-max-bs-decode {cuda_graph_max_bs_decode} \
    --mem-fraction-static {gpu_memory_utilization} \
    --context-length {max_model_len} \
    --max-running-requests {max_running_requests} \
    --kv-cache-dtype {kv_cache_dtype} \
    --speculative-algorithm {speculative_algorithm} \
    --speculative-draft-model-path {speculative_draft_model_path} \
    --speculative-dflash-block-size {speculative_dflash_block_size} \
    --speculative-draft-attention-backend {speculative_draft_attention_backend} \
    --tool-call-parser {tool_call_parser} \
    --reasoning-parser {reasoning_parser}
```
{% endraw %}

Save it as `glm-5.3-flash-ring.yaml` and launch it the same way. The `pre_exec` lines fix an issue between this SGLang build and GLM-5.3-Flash's speculative decoding; they are part of the switched recipe as well and have nothing to do with the ring. This recipe also keeps four NCCL channels from the switched one.

### 8.4. Check the launch

On Spark 1:

{% raw %}
```bash
c=$(docker ps --format '{{.Names}}' | grep sparkrun | head -1)
docker exec $c grep -E "NCCL version|NET/IB : Using|Init COMPLETE|ibv_modify_qp" /tmp/sparkrun_serve.log
```
{% endraw %}

Expect the NCCL version, `NET/IB : Using` with all four RDMA devices and the handshake on `enP7s7`, `Init COMPLETE`, and no `ibv_modify_qp` lines. A launch that hangs after initialisation with `ibv_modify_qp` timeouts can indicate that NCCL is trying to reach the opposite Spark: check that `NCCL_ALGO`, `NCCL_CUMEM_ENABLE` and `NCCL_RUNTIME_CONNECT` reached the container. Then send a test request.

### 8.5. What each setting does

| Variable | Value | What it does | Without it |
|---|---|---|---|
| `NCCL_IB_HCA` | all four RDMA devices | Lets NCCL use both halves of both cables | Only one cable, or one half of each cable, is used |
| `NCCL_IB_SUBNET_AWARE_ROUTING` | `1` | For each peer, uses the local device on the peer's subnet, that is, the cable that leads to it | NCCL can pair devices with no cable between them |
| `NCCL_IB_MERGE_NICS` | `0` | Keeps the two PCIe halves as separate devices | Merged devices span subnets that lead to different neighbours; the first all-reduce can hang |
| `NCCL_CROSS_NIC` | `1` | Lets the ring send on one device and receive on another (port 0 out, port 1 in) | The ring may not match the cabling |
| `NCCL_ALGO` | `Ring` | Uses only the ring all-reduce | NCCL may pick the tree, which needs the opposite Spark |
| `NCCL_CUMEM_ENABLE`, `NCCL_RUNTIME_CONNECT` | `1`, `1` | Connects peers only when an operation first needs them | NCCL connects every algorithm's peers at startup, including the tree's opposite Spark, and the launch hangs |
| `NCCL_IB_ROCE_VERSION_NUM`, `NCCL_IB_ADDR_FAMILY` | `2`, `AF_INET` | Picks each device's RoCE v2 IPv4 address instead of a fixed GID index | A fixed index can point at the wrong address on some devices |
| `NCCL_SOCKET_IFNAME`, `GLOO_SOCKET_IFNAME`, `TP_SOCKET_IFNAME` | `enP7s7` | Runs the startup handshake over the management LAN | No ConnectX-7 subnet reaches all four Sparks |
| `NCCL_NET`, `NCCL_IB_DISABLE`, `NCCL_NET_PLUGIN` | `IB`, `0`, `none` | Uses NCCL's built-in RDMA transport | — |
| `NCCL_DEBUG`, `NCCL_DEBUG_SUBSYS` | `INFO`, `INIT,NET` | Logs the version and the device used for each peer | Logging only |

The lazy-connection pair matters most. The sparkrun launcher sets `NCCL_CUMEM_ENABLE=0` for both vLLM and SGLang, harmless on a switch; on the ring it makes NCCL open the tree's connection to the opposite Spark at startup even with `NCCL_ALGO=Ring`. The recipe's value overrides the launcher; with another launcher, check what it sets. `NCCL_IGNORE_CPU_AFFINITY` and `NCCL_NVLS_ENABLE` came from the switched recipes; their effect on the ring was not isolated.

### 8.6. Which engines and images this applies to

The ring changes the host network and NCCL's environment, not the engine, so it applies to any engine and image in which:

1. the cross-node collectives go through NCCL, as in multi-node vLLM and SGLang ([vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/distributed/device_communicators/custom_all_reduce.py), [SGLang](https://github.com/sgl-project/sglang/blob/main/python/sglang/srt/distributed/parallel_state.py));
2. the NCCL actually loaded supports subnet-aware routing (Section 6);
3. the launcher lets the recipe set NCCL's environment;
4. only all-reduce, all-gather and reduce-scatter cross the Sparks; serve Mixture-of-Experts models with plain tensor parallelism, as both tested models were.

We tested two engines on purpose, vLLM for DeepSeek-V4.1-Flash and SGLang for GLM-5.3-Flash, each in its own unchanged image, with only the NCCL block changed. Nothing in these conditions is specific to an engine or a launcher. An engine started with MPI, such as TensorRT-LLM, also runs MPI's own handshake, which has to use the management LAN as well (`OMPI_MCA_btl_tcp_if_include=enP7s7` and `UCX_NET_DEVICES=enP7s7`, as in NVIDIA's NCCL playbook).

## 9. Returning to a Switch

On Spark 1, from the same checkout:

```bash
./setup-cluster.sh --restore
```

It restores the original network configuration of all four Sparks. If it refuses because a managed file such as `~/.ssh/authorized_keys` changed since the setup, restore by hand on every Spark:

```bash
sudo rm /etc/netplan/98-spark-vllm-docker.yaml
sudo cp <backup>/*.yaml /etc/netplan/
sudo netplan apply
```

Then recable port 1 of every Spark to its switch port, reboot all four with the cables in place, restore the switched recipe, and check the links with `ib_write_bw` before launching.

---

## 10. Do You Still Need a Switch? {#still-need-a-switch}

For the most common use of a four-Spark cluster, **one model served with tensor parallelism across all four Sparks, the ring is enough**. It introduces no network bottleneck for TP4, because the all-reduces already run as a ring between neighbouring Sparks through a switch (Sections 3 and 5), and a switched deployment moves over with its images, model files and engine settings unchanged (Section 8).

The ring connects each Spark to its two neighbours only, and it uses both ports of every Spark. Workloads that need more than that still need a switch. In order of how often they matter:

| Workload | Ring | Switch | Why |
|---|---|---|---|
| One model, TP4 across all four Sparks (vLLM, SGLang) | ✓ | ✓ | Tensor parallelism sends every transfer to a neighbouring Spark, which the ring connects directly (Section 3.3). |
| 200 Gb/s access to storage or other systems from the Sparks | ✗ | ✓ | Both ConnectX-7 ports of every Spark are taken by the ring, so network storage, another cluster or any other system is reachable only through the 10 Gb/s management port. Loading or copying model weights from network storage is then limited to about a twentieth of what a 200 Gb/s link allows. Through a switch, the same port that serves inference also reaches the storage. |
| Expert parallelism across Sparks | ✗ | ✓ | Expert parallelism places different experts of a Mixture-of-Experts model on different Sparks and sends tokens between every pair of Sparks (all-to-all). Spark 1 and Spark 3, and Spark 2 and Spark 4, have no link on the ring, and the middle Spark does not forward RDMA traffic (Section 2.3). Serve such models with plain tensor parallelism on the ring, as both tested models were. |
| Regrouping Sparks between jobs, or several models on changing groups of Sparks | ✗ | ✓ | On the ring, the cabling fixes which Sparks can work together: two-Spark groups can only be neighbours (Sparks 1 and 2, or 3 and 4, but never 1 and 3), and any other grouping means recabling and new addresses. Through a switch, any group is a software setting. |
| Disaggregated prefill and decode | ✗ | ✓ | Disaggregated serving processes prompts on some Sparks and generates answers on others, and moves each request's KV cache between them. On the ring that transfer works only between neighbours; through a switch it works between any two Sparks. |
| Images whose NCCL lacks subnet-aware routing | after an NCCL update | ✓ | Without subnet-aware routing, NCCL cannot pick the cable that leads to each peer (Section 6). The image's NCCL has to be updated before it runs on the ring; through a switch it runs as it is. |

In short: if the cluster will serve one model at a time with tensor parallelism across its four Sparks, as most four-Spark deployments do, the switch can be left out. If it will move data to storage or other systems at full speed, run expert-parallel or disaggregated serving, or share its Sparks between changing workloads, plan for a switch.

---

## 11. Limits and Points to Consider

The measurements cover two models and two inference engines, each at TP4 on four Sparks with MTU 9000. The following cases remain outside the tests.

- pipeline parallelism;
- rings of more than four Sparks;
- the tree all-reduce on the switch against the forced ring in isolation; the decode results of Section 5.2 show the combined effect.

### Common mistakes when building the ring

- ✗ **Plugging cables into running Sparks:** the ports come up but can send only about 13 Gb/s until a reboot.
- ✗ **Listing the Sparks out of cable order** in the setup helper: the addresses do not match the cables and verification fails.
- ✗ **Forcing `NCCL_ALGO=Ring` but leaving `NCCL_CUMEM_ENABLE=0`** from the launcher: NCCL still connects the tree to the opposite Spark at startup and the launch hangs.
- ✗ **Reading the NCCL version from the image's environment or from PyTorch:** only the launch log shows the library actually loaded.
- ✗ **Copying RDMA device names from another Spark:** check them with `ibdev2netdev` on every host.
- ✗ **Using expert parallelism across Sparks:** its all-to-all traffic needs the opposite Spark.

### Checklist for moving a TP4 deployment to a ring

- ☐ Does the launch log of the switched deployment show an NCCL version with subnet-aware routing (2.30.7 in our images)?
- ☐ Do the engine's cross-node operations use only all-reduce, all-gather and reduce-scatter?
- ☐ Are all four management ports on one LAN, reachable over SSH from Spark 1?
- ☐ Are the netplan files and the switched recipe backed up?
- ☐ Were all four Sparks rebooted with the ring cables in place?
- ☐ Does the setup helper's doctor run pass, and does `ib_write_bw` show about 196 Gb/s per cable with both halves?
- ☐ Does the recipe contain the NCCL block of Section 8.1, with this host's device names?
- ☐ Does the launch log show all four devices, `Init COMPLETE` on every rank and no queue-pair timeouts?

---

## 12. Conclusion

NCCL's ring all-reduce sends every byte to the next Spark only. A physical ring of four DGX Sparks, cabled port 0 to port 1, gives each of those transfers a direct cable at the full speed of a switch port, and the opposite Sparks, which the ring cannot reach, are never needed. Keeping NCCL on that ring takes a block of environment settings: all four RDMA devices, subnet-aware routing, separate devices, the forced ring, and lazy connection so that NCCL never opens the tree's link to the opposite Spark.

The ring of direct cables introduces no network bottleneck for TP4 inference. Through a switch, NCCL already runs the large prefill all-reduces as a ring in which each Spark sends only to its neighbour; the physical ring gives each of those steps a direct cable at the same speed, and the small decode transfers reach the next Spark in one cable hop. The counters confirm it: the same prefill traffic per prompt token and the same link time on both topologies. With DeepSeek-V4.1-Flash on vLLM and GLM-5.3-Flash on SGLang, first-token times and decode speeds differed by a few percent, in both directions. Those differences are measurement variability, not a cost of the ring. Both engines ran with the NCCL bundled in their images; no image was rebuilt and no NCCL was patched.

For tensor-parallel inference on four DGX Sparks, including NVIDIA's DGX Spark HPC Developer Kit, the switch is not needed.

---

## Appendix A: Other Switchless Approaches and How Ours Differs

Several community projects ran four DGX Sparks without a switch before NVIDIA's playbook described the ring. They all face the two problems of Sections 2.3 and 3.4: NCCL must not try to reach the opposite Spark, and it must pick, for each neighbour, the RDMA device on the cable that leads to it. They differ in how they solve them, and in how much of each cable they use.

- **[alexellis/switchless-nccl](https://github.com/alexellis/switchless-nccl)** patches NCCL 2.30.7 and rebuilds it as a complete library for the GB10, which is then loaded into the inference container in place of the bundled one (`LD_PRELOAD`, `VLLM_NCCL_SO_PATH`). The patches skip the tree and PAT connection step at startup (`NCCL_SWITCHLESS_RING_ONLY`), make every RDMA device advertise its address so that NCCL can pick the right cable for each peer, and refuse to run with merged network devices. **Its first version uses one RDMA device per port, that is, one PCIe half of each cable**, so the ring runs at the speed of one half: an all-reduce reached about 111 Gb/s, about half of the 196 Gb/s the cable carries with both halves (Section 2.1). The companion repository [alexellis/glm-5.3-flash-4x-dgx-spark-switchless](https://github.com/alexellis/glm-5.3-flash-4x-dgx-spark-switchless) runs GLM-5.3-Flash with vLLM at TP4 on such a ring.
- **[ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10](https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10)** extends that patch to all four RDMA devices, each PCIe half on its own subnet. In its measurements this raised the all-reduce at 1 GiB from 111.6 to 193.1 Gb/s and the prefill speed of vLLM at TP4 by 26–34%, which shows what the half-speed ring costs a prefill-heavy workload. It still relies on the patched, preloaded NCCL, and notes that transfers to the opposite Spark and all-to-all traffic still fail.
- The patch that skips the tree connection step originates from **SparkRing**, which also has its own transport, and from the earlier **nccl-spark-switchless** project.
- **[dgx-spark-networking](https://forums.developer.nvidia.com/t/385049)** provides its own switchless RoCE collectives and NCCL profiles for multi-Spark inference, built on a patched NCCL 2.30.7. Its author reports that long prefills can pause the streams of requests that are already decoding.
- **[eugr/spark-vllm-docker](https://github.com/eugr/spark-vllm-docker)** has a ring mode that uses NCCL without patches: subnet-aware routing, separate (unmerged) network devices, the ring algorithm forced, and all four RDMA devices. Its `setup-cluster.sh --topology ring` writes the eight-subnet addressing, and it is the helper that NVIDIA's own playbook uses for the manual ring setup. Our method builds on it.

| | switchless-nccl, first version | ondigo fork | This paper |
|---|---|---|---|
| RDMA devices per Spark | 2 (one PCIe half per cable) | 4 | 4 |
| Network speed per cable | **about half** (~111 Gb/s all-reduce) | full (~193 Gb/s all-reduce) | **full** (~196 Gb/s per direction) |
| NCCL | Patched, rebuilt, preloaded | Patched, rebuilt, preloaded | **As shipped in the image (2.30.7)** |
| Image changes | Preload in every image and update | Preload in every image and update | **None**; only the recipe's environment |
| Avoiding the tree connection | Patch skips it at startup | Patch skips it at startup | NCCL's own lazy connection plus the forced ring (Section 8.5) |
| Engines tested | vLLM | vLLM | **vLLM and SGLang** |
| Compared with a switch | No | No | **Yes** |

Our method therefore uses the full speed of every cable, as the patched fork does, without patching, rebuilding or preloading NCCL: a deployment moves to the ring with its images unchanged, and an image update needs no extra step. It is also measured against a switch, with two inference engines.

The community figures above come from their own tools and settings, so they are not compared here number for number with ours. With the settings of Section 8, our own all-reduce check on the ring (PyTorch, four NCCL channels) reached 145–150 Gb/s of bus bandwidth at 64 MiB–1 GiB.

---

## Appendix B: Reproducibility

| Item | Value |
|---|---|
| Test driver, P1–P4 | the predecessor of [netinfermon](https://github.com/openzeka/netinfermon), running netinfermon's link-speed plan: sends streaming requests, timestamps the first and every following token, and records the RDMA counters on the same clock |
| Test driver, short prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Model 1 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` |
| Engine 1 | vLLM 0.28.1rc1, NCCL 2.30.7; `--tensor-parallel-size 4`, `--max-num-batched-tokens 8192`, `--max-num-seqs 8`, `--max-model-len 300000`, `--block-size 128`, `--gpu-memory-utilization 0.80`; speculative decoding: DSpark, 5 tokens |
| Model 2 | `zai-org/GLM-5.3-Flash` (FP8), speculative draft `incoai/GLM-5.3-Flash-DFlash2` |
| Engine 2 | SGLang 0.5.22.dev7 with pull request #36708, NCCL 2.30.7 installed with PyTorch; `--tp-size 4`, `--max-running-requests 8`, `--context-length 262144`, `--kv-cache-dtype fp8_e4m3`, `--mem-fraction-static 0.8`, `--attention-backend triton`; speculative decoding: `--speculative-algorithm DFLASH`, block size 8 |
| Ring setup | [eugr/spark-vllm-docker](https://github.com/eugr/spark-vllm-docker) `setup-cluster.sh --topology ring`, commit `e8969e2`; MTU 9000 |
| NCCL on the ring | Sections 8.1–8.3 |
| NCCL on the switch | two port-1 RDMA devices; RoCE v2 |
| Plan | P1–P4 as in Section 4.3: one warm-up and three measured rounds, fixed question set and seed, shuffled padding, 1,024 output tokens. Short questions: 68–86 input tokens with unique prefix tags, 128 output tokens, ten rounds at each of 1, 2, 4 and 8 concurrent requests |
| Prefix cache | fresh model instance per model and topology; long prompts with background notes in a new random order per request; short prompts with a unique tag at the start; warm-up rounds not counted (Section 4.5) |
| Preflight | BF16 matrix multiplication ≥ 80 TFLOPS on every Spark, swap cleared, fresh model instance |

---

## Glossary (Terms)

- **All-reduce:** A collective operation that adds up data held in parts on every device and gives every device the full sum.
- **Bandwidth-bound / latency-bound:** A transfer is bandwidth-bound when its duration is set by how fast the link moves bytes (large transfers), and latency-bound when it is set by fixed delays (small transfers).
- **Bootstrap:** The startup handshake in which NCCL and the inference engine exchange connection details between the Sparks.
- **ConnectX-7:** The NVIDIA network adapter built into DGX Spark.
- **Decode:** The phase that generates the answer, one forward pass at a time.
- **Direct-attach cable (DAC):** A copper cable with fixed connectors that links two ports directly.
- **Expert parallelism:** Placing the experts of a Mixture-of-Experts model on different devices, which then exchange tokens with all-to-all transfers.
- **GID:** The address entry an RDMA device uses for RoCE; each ConnectX-7 device has one RoCE v2 entry per IP address.
- **Lazy connection:** NCCL opening the connection to a peer only when an operation first needs it.
- **NCCL:** NVIDIA's library for communication between GPUs, which the inference engine uses for all-reduce.
- **Prefill:** The phase that processes the prompt before the first output token.
- **RDMA:** Remote direct memory access: the network adapter reads and writes application memory directly.
- **Ring all-reduce:** An all-reduce in which each device sends segments of its data only to the next device in a ring; each device sends 2 × (N − 1) / N times its data in total.
- **RoCE v2:** RDMA over Converged Ethernet, version 2: RDMA packets carried inside UDP/IP over Ethernet.
- **Subnet-aware routing:** An NCCL mode in which each peer is reached through the local device on the same subnet as the peer's device.
- **Switchless ring:** Sparks cabled directly to their two neighbours in a closed loop, without a switch.
- **Tensor parallelism (TP):** Splitting a model's tensor operations across several devices, which combine their partial results after each step.
- **Tree all-reduce:** An all-reduce in which partial sums flow up a tree of devices to its root and the result flows back down.
- **TTFT (time to first token):** The time from sending a request to receiving the first token of the answer.

---

## Resources

**Hardware and NVIDIA guides:**

- NVIDIA DGX Spark — <https://www.nvidia.com/en-us/products/workstations/dgx-spark/>
- DGX Spark HPC Developer Kit (SC26 announcement) — <https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/>
- Connect Multiple DGX Sparks: overview — <https://build.nvidia.com/spark/connect-multiple-sparks/overview>
- Connect Multiple DGX Sparks: cabling — <https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices>
- NCCL playbook for DGX Spark — <https://build.nvidia.com/spark/nccl/overview>
- vLLM cluster playbook for DGX Spark — <https://build.nvidia.com/spark/vllm-cluster/overview>
- MikroTik CRS804 DDQ — <https://mikrotik.com/product/crs804_ddq>

**Models and software:**

- GLM-5.3-Flash — <https://huggingface.co/zai-org/GLM-5.3-Flash>
- vLLM — <https://github.com/vllm-project/vllm>
- SGLang — <https://github.com/sgl-project/sglang>
- NCCL — <https://github.com/NVIDIA/nccl>
- NCCL environment variables — <https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/env.html>
- spark-vllm-docker (ring setup helper) — <https://github.com/eugr/spark-vllm-docker>
- sparkrun — <https://github.com/spark-arena/sparkrun>
- perftest (`ib_write_bw`) — <https://github.com/linux-rdma/perftest>
- LLM Benchmark Tool — <https://github.com/openzeka/llm-benchmark>
- netinfermon (inference benchmark with RDMA traffic recording) — <https://github.com/openzeka/netinfermon>

**Other switchless approaches:**

- switchless-nccl — <https://github.com/alexellis/switchless-nccl>
- GLM-5.3-Flash on 4× DGX Spark without a switch — <https://github.com/alexellis/glm-5.3-flash-4x-dgx-spark-switchless>
- SWITCHLESS-NCCL-RING-4-GB10 — <https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10>
- dgx-spark-networking (NVIDIA Developer Forum) — <https://forums.developer.nvidia.com/t/385049>

**All-reduce algorithms:**

- Massively Scale Your Deep Learning Training with NCCL 2.4 (double binary trees) — <https://developer.nvidia.com/blog/massively-scale-deep-learning-training-nccl-2-4/>
- Understanding NCCL Tuning to Accelerate GPU-to-GPU Communication — <https://developer.nvidia.com/blog/understanding-nccl-tuning-to-accelerate-gpu-to-gpu-communication>
- Patarasuk & Yuan, Bandwidth Optimal All-reduce Algorithms for Clusters of Workstations — <https://www.cs.fsu.edu/~xyuan/paper/09jpdc.pdf>

**Related papers:**

- [Network Link Speed for Tensor-Parallel Inference on DGX Sparks (200G vs 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [DGX Spark 4-Node Cluster Setup]({{ '/papers/dgx-spark-4node-cluster-setup/' | relative_url }})
- [DGX Spark HPC Developer Kit Setup Guide]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }})
- [DeepSeek-V4.1-Flash on 4× DGX Spark]({{ '/papers/deepseek-v4.1-flash-4spark-deployment/' | relative_url }})

---

{% include company/block.html name="cta_logo" %}

**Let's plan your DGX Spark cluster together.** For cluster designs with or without a switch, sized for your models and workloads, {% include company/block.html name="contact_cta" %}
