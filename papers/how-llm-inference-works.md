---
title: "How LLM Inference Works: Measuring and Estimating Performance"
parent: White Papers
nav_order: 4
lang: en
page_id: how-llm-inference-works
date: 2026-12-03
card_tag: "Technical Guide"
description: >-
  An engineering guide to what sets time to first token and decode speed in LLM inference,
  built up mechanism by mechanism into an experimental estimator that extends the LLM Inference
  Benchmark Explorer's 128-token measurements to prompts of up to 64K tokens, with long-prompt
  measurements on DGX Spark and a test on models the estimator was not fitted on.
permalink: /papers/how-llm-inference-works/
last_modified_date: 2026-12-16
toc: true
---

> **Publication date:** December 2026
> **What this paper contains:** the mechanisms behind time to first token (TTFT) and decode speed (TPS), each followed by how our estimator represents it; long-prompt measurements on DGX Spark; and a test of the estimator on models it was not fitted on. The estimator extends each row of the [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}) from its 128-token measurement to one-user prompts of 1K to 64K tokens.
> **Scope of this edition:** DGX Spark is the only device with long-prompt measurements. Estimates describe one user, a padded reference prompt, a 256-token answer and an FP8 KV cache. Estimates for DGX B300, RTX PRO 6000 Blackwell and Jetson AGX Thor are scenarios until those devices are measured.
> **Note:** Measurements were taken with the open-source [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark). Device figures are datasheet values. Figures 1–13 and the regime explorer are theoretical illustrations under their stated assumptions; Figures 14–19 plot measurements.

{% include company/block.html name="prepared_by" %}

{% include updates.html %}

---

{:.no_toc}
## Table of contents

* TOC
{:toc}

---

## Executive Summary

The [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}) measures more than 150 configurations with one short workload: nominal 128-token prompts and 128-token answers, at one user and at doubling numbers of users, up to 64 in the standard sweep. Production sends 16K-token documents, 32K-token codebases and 64K-token agent histories. How long does a configuration then take to start answering, how fast does it answer, and how much of that can a short benchmark tell?

**The answer in one paragraph.** A short benchmark is a strong starting point for estimating plain decode speed at longer context, particularly when the benchmark and the deployment use the same engine build. Time to first token is harder to estimate, because long-prompt prefill depends on effective computational rates that a short prompt does not characterise well. The estimator captures how TTFT scales with prompt length for several models, and a single additional 16K-token measurement substantially improves its accuracy at longer prompts.

**How we know.** We worked in three steps on DGX Spark:

1. **A first batch of measurements:** ten configurations of six models, at prompts of up to 74K tokens. On it we built an estimator, v1.0, that keeps each row's measured 128-token result and adds the extra time a longer prompt should cost.
2. **A second batch:** ten configurations of nine other models. v1.0 estimated them without having been fitted on any of them.
3. **Both batches together** gave v1.1, the version in the Explorer, with one equation changed because of what the second batch showed.

This is how v1.0 did on the nine new models. "Within ×1.2" means that measurement and estimate differ by a factor of at most 1.2 in either direction.

| Estimate for models v1.0 was not fitted on | From a 128-token row measured in the same session | From the row published months earlier |
| --- | --- | --- |
| Plain decode speed | 28 of 31 within ×1.2 | 16 of 31 |
| Speculative decode speed | 11 of 13 | 3 of 13 |
| TTFT, 1K to 64K tokens | 5 of 44 | 4 of 44 |
| TTFT above 20K tokens, plus one 16K measurement | 11 of 14 (0 of 14 without it) | — |

- **Plain decode speed carries over from a matched short benchmark.** The measured row does most of the work, and its age matters: with today's engine builds, one model decoded 31% faster than its published row and another 1.7 times slower.
- **TTFT is less predictable than decode speed.** The estimator captured the approximate scaling with prompt length for five of the nine models, but differences in effective prefill performance limited the accuracy of its absolute values: for eight models the estimate was mostly too long, by up to five times, and for one too short, by up to 2.4 times. A fixed time per prompt token reached a similar accuracy.
- **One 16K-token measurement is the best improvement we tested.** It cut the median prediction error on longer prompts from ×2.27 to ×1.10.
- **Speculative decoding depends on the text.** A correction pooled from other models worked on padded prompts. On documents and code from a model left out of the fit, the same kind of correction, pooled from other models' documents and code, was worse than no correction.

**What changed in v1.1.** v1.0 scaled the prefill rate of mixture-of-experts (MoE) models with the hardware peak of their weight format, which on DGX Spark credits an FP4 model with four times the compute of a BF16 one. Across the configurations we tested, that was not a reliable approximation. v1.1 uses one effective rate for all formats instead. With each model left out of the fit in turn, this puts 50% of MoE TTFT estimates within ×1.2 instead of 23%. For dense models the share is 16%.

**What the measurements show about DGX Spark** (first batch, 1–7 December 2026):

- From 4K tokens, TTFT grew roughly in proportion to prompt length.
- Plain decode barely slowed: at 32K tokens its time per token was at most 16% higher than at 1K.
- Speculative decoding sped one dense model up 3.08 times at 1K tokens and slowed one MoE model to 0.85 times its plain speed.
- Going from two to four Sparks made 64K-token TTFT 2.05 times faster, and decode only 1.55 to 1.66 times.

**What to do with it.** Use the plain-decode estimates with their ranges, after checking that the row's engine build is the one you will run. Treat speculative estimates as rougher. Use a TTFT estimate as an approximate guide to latency and to how it grows with the prompt, read it with its error range, and measure one 16K-token prompt before sizing a deployment on it. The estimator covers one user: it does not predict long-prompt concurrency, and the Explorer's capacity columns are a separate sizing calculation.

**Where to read.** Part I explains the mechanisms and builds the estimator from them, one term at a time. Part II reports the measurements and the tests. Part III applies the findings. Readers who want only the results can start at [Section 10](#second-batch-test); readers who want only the method at [Section 7](#estimator).

---

## 1. The Question and the Scope {#introduction}

Every row of the Explorer was measured with the same protocol: nominal 128-token prompts and 128-token answers, at one user and at doubling numbers of concurrent users, up to 64 in the standard sweep. That protocol was chosen because it is short and repeatable enough to run on every combination of model, device, weight format, engine, parallelism and speculative decoding. It was not chosen to predict long prompts.

A full sweep of prompt lengths for every configuration is not feasible. Each row does, however, already contain the configuration's real startup time and its real time per token, with the engine, the kernels, the quantisation and the parallel layout included. This study asks how far those two numbers reach: what a 128-token benchmark says about a 16K-token contract or a 64K-token agent history, what it cannot say, and what the cheapest additional measurement would be.

### 1.1. Three products {#three-products}

| Product | What it is for | What it rests on |
| --- | --- | --- |
| The Explorer's measurements | How fast a configuration answers short prompts, from one user upward | Measurement |
| The long-prompt estimator (Section 7) | One-user TTFT and decode speed of a measured row at 1K to 64K prompt tokens | The row's own measurement, model geometry, datasheets, and efficiencies fitted on DGX Spark; tested on new models (Section 10) |
| The regime explorer (Section 12.3) | Seeing which cost dominates as device, model, users and context change | Datasheets, rounded model archetypes and stated assumptions; theoretical |

The last two are different calculations. The estimator starts from a measured row; the regime explorer starts from an archetype and has no measured row to start from.

### 1.2. Scope of this edition {#scope}

- **Device.** DGX Spark is calibrated and tested. B300, RTX PRO 6000 and Thor estimates combine those devices' own 128-token rows and datasheet values with efficiencies carried over from DGX Spark.
- **Workload.** One user, a padded prompt made of the benchmark's own questions, a 256-token answer and an FP8 KV cache. Technical documents and code appear only where a configuration was measured with them.
- **Models.** 20 configurations of 15 models, four of them dense: a first batch of ten configurations of six models, and a second of ten configurations of nine others.
- **Not covered.** Long prompts with many users, and capacity at long context.

### 1.3. How to read the evidence {#evidence-status}

Every quantity is one of five kinds, and the text says which wherever it matters:

- **Measured:** a timing or counter observed under named conditions.
- **Derived:** arithmetic on measurements, model files or datasheets.
- **Fitted:** an effective coefficient calibrated on the DGX Spark measurements. It belongs to the model it was fitted in and is not a hardware utilisation read by a profiler.
- **Assumed:** an input or simplification without a fit.
- **Estimated:** an output of the estimator or the regime explorer.

Scores come from three kinds of check. A **leave-one-out** score takes one model out of the fit with everything measured on it, refits on the others and estimates it; the **length test** does the same with long prompts. A **second-batch** score applies v1.0 to models that were not in its data at all.

### 1.4. Main findings at a glance {#at-a-glance}

| Finding | Evidence | Section |
| --- | --- | --- |
| **On nine models v1.0 was not fitted on, from a same-session anchor:** plain decode 28 of 31 within ×1.2, speculative 11 of 13, TTFT 5 of 44 | second batch, v1.0 | 10.2 |
| **The same from the published rows:** 16 of 31, 3 of 13, 4 of 44 | second batch, v1.0 | 10.2 |
| One measured 16K-token TTFT per configuration: 11 of 14 longer cells within ×1.2, against none without it | second batch, v1.0 | 10.6 |
| A fixed time per prompt token reaches a TTFT accuracy similar to the estimator's (14% and 11% within ×1.2) | second batch, v1.0 | 10.5 |
| Scaling the MoE prefill rate with the peak of the weight format was not a reliable approximation across the tested configurations; one effective rate puts 50% of MoE TTFT estimates within ×1.2 instead of 23% | leave-one-out, both batches | 11.2 |
| v1.1 on models left out of its fit: plain decode 100% within ×1.2, speculative 78%, TTFT 50% for MoE and 16% for dense models | leave-one-out, both batches | 11.3 |
| TTFT grows roughly in proportion to prompt length from 4K tokens; the 128-token TTFT is 9–29% of the 4K TTFT and 0.4–1.8% of the 64K TTFT | measured, 8 configurations, 6 of them at 64K | 9.1 |
| Plain-decode time per token at 32K tokens is at most 16% higher than at 1K, and within about 1% on two models | measured, 9 configurations | 9.2 |
| Speculative speed-up at 1K ranges from 3.08× (dense) to 0.85× (MoE, two Sparks) | measured, 5 configurations | 9.3 |
| From two to four Sparks, 64K-token TTFT is 2.05× faster and decode 1.55–1.66× | measured, one model | 9.4 |
| A pooled speculative correction on documents and code: 8% within ×1.2, against 27% for no correction | leave-one-out, first batch | 9.7 |

### 1.5. How the paper is organised

**Part I (Sections 2–7)** goes from mechanisms to a model. Each section explains a mechanism, shows what the benchmark reveals of it, and says in a green box, **In the estimator**, which term represents it and what that term leaves out. Section 6 covers memory and concurrency, which the estimator does not model. Section 7 assembles the terms.

**Part II (Sections 8–11)** is the evidence: how the measurements were made, what they show, how the first version scored on its own data and on new models, and what changed when both batches were fitted together.

**Part III (Sections 12–14)** applies the findings: a procedure for reasoning about a deployment, the evidence behind each device, and the conclusion.

**The appendices** hold the cache size of the main model families (A), the first batch's long-prompt measurements (B), every scored point (C), the layer-by-layer equations (D), the record of design choices (E), how the estimates appear in the Explorer (F) and a glossary (G).

---

## Part I — From Mechanisms to a Performance Model {#part-mechanisms}

---

## 2. The Measurement and the Anchor {#two-numbers}

> **Mechanism.** A request has two phases. **Prefill** processes the whole prompt and normally produces the first output token. **Decode** then produces the remaining tokens, one step after another. TTFT covers queueing, request handling and prefill, first token included. For an answer of n tokens, the mean inter-token latency is ITL = (time of the last token − time of the first) ÷ (n − 1), the whole answer takes TTFT + (n − 1) × ITL, and decode speed is TPS = 1 ÷ ITL. With speculative decoding one step can produce several tokens, so a step and a token are then not the same thing. The distinction between the phases follows [Sarathi-Serve, OSDI 2024](https://www.usenix.org/conference/osdi24/presentation/agrawal).

<p><img src="{{ '/papers/how-llm-inference-works/images/request-timeline.svg' | relative_url }}" alt="Timeline of a short and a long request: a queue slot, a prefill block whose length grows with the prompt and sets TTFT, then a row of equal decode steps, one token each, slightly wider for the long prompt" width="860"/></p>
<sub><i>Figure 1: One request, short and long prompt. Illustrative.</i></sub>

### 2.1. What the Explorer's TPS is

In the Explorer, **TPS is decode speed**: how fast the answer streams once it has started, TTFT excluded. A row showing 72.8 tok/s at one user (MiniMax-M2.5 on a DGX B300) has a measured ITL of 13.74 ms, and 1 ÷ 0.01374 s = 72.8. Each figure is computed from the mean over a cell's requests: TTFT is the mean of their TTFTs, and TPS is 1 ÷ the mean of their ITLs.

Other sources publish two different kinds of rate, and only the first can be compared with the Explorer:

- **Decode only:** vLLM's 1/TPOT (time per output token), AIPerf's "output token throughput per user", InferenceX's "interactivity".
- **End to end, TTFT included:** AIPerf's "E2E output token throughput", InferenceX's "E2E normalised interactivity", [Artificial Analysis's API "output speed"](https://artificialanalysis.ai/methodology#definitions).

### 2.2. What a 128/128 row measures

The LLM Benchmark Tool runs a **closed loop**: C users, each sending a new request the moment the previous one finishes. It doubles the number of users from one, up to 64 in the standard sweep (some rows stop earlier, a few continue to 256), runs ten rounds of short prompts on different topics at each level, and the Explorer shows the means. Three properties matter later:

- **The 128 tokens are nominal.** When we reran the protocol on DGX Spark, the engine counted 61–74 prompt tokens in the first batch and 86–140 in the second, whose tool version adds a unique tag (Sections 8.5 and 8.6).
- **Requests start together.** Each level starts its users at the same moment, and each sends its next request as soon as the last one ends. Equal requests launched together tend to prefill and decode in step, which real traffic does not.
- **Some prompts hit the prefix cache.** The tool's warm-up prompts are part of the measured set, so some one-user prompts are partly served from cache. How much depends on the engine and its settings.

A row therefore fixes a configuration's real operating point at one short length. It cannot say which cost the time went to, or how each cost changes with length, content or load. Even under a simple model, `time(N) = a + b × N + c × N²`, one value at N = 128 cannot separate a, b and c: many combinations match it and then diverge at 64K.

### 2.3. Answer length and the midpoint

A longer answer changes decode and not TTFT. Every generated token joins the context, so later tokens read a slightly larger cache than early ones. Because the cost of reading the cache grows in a straight line with its size, the average over an answer equals the cost at its middle. With a 16,384-token prompt and a 256-token answer, the context grows from 16,384 to 16,640 tokens, and one step computed at 16,512 tokens stands for all of them. By the same rule the 128/128 row sits at 128 + 64 = 192 tokens of context.

The 256-token answer is an assumption of every estimate, chosen to match the measured long-prompt cells. The estimates say nothing about speed sustained over thousands of generated tokens.

### 2.4. The anchor principle {#anchor}

> **In the estimator.** An estimate starts from the row's **measured** 128-token value, the **anchor**, and adds only the **change** that a modelled cost makes between 128 tokens and the target length:
>
> `TTFT(N) = TTFT_128 + [ prefill_time(N) − prefill_time(128) ]`
>
> `ITL(N)  = ITL_128 + [ cache_read_time(N + 128) − cache_read_time(192) ]`
>
> Whatever stays constant between the two lengths cancels and is carried as measured: engine overhead, kernel launches, scheduling, the short-prompt weight read, the network cost of each step.
{: .oz-est }

<p><img src="{{ '/papers/how-llm-inference-works/images/anchor-estimate.svg' | relative_url }}" alt="TTFT against prompt length, log axes: the physics alone, from datasheet values and fitted efficiencies, starts below the measured 128-token anchor; the estimate starts at the anchor and adds the change the physics predicts, so the fixed costs are carried as measured and the curves converge at long prompts; a shaded error range surrounds the estimate" width="820"/></p>
<sub><i>Figure 2: An estimate keeps the measured anchor and adds a modelled change. Agreement at 128 tokens holds by construction. Illustrative.</i></sub>

The principle has a price, and it returns throughout the paper:

- **What is missing from the model is missing from the estimate.** A cost that grows with length but has no term cannot cancel.
- **The anchor brings its own conditions.** Its engine build, its recipe and its cache hits carry into every estimate made from it. On models outside the fit, 28 of 31 plain-decode estimates were within ×1.2 from an anchor measured in the same session, and 16 of 31 from the published row (Section 10.2).
- **The anchor's weight differs between the two numbers.** At 64K tokens the anchor is 0.4–1.8% of TTFT, so the modelled increment is nearly the whole estimate. For plain decode the anchor is nearly the whole estimate. That is why the same method is more accurate for one than for the other.

The rest of Part I works out the two brackets: Section 4 the prefill increment, Section 5 the decode increment.

---

## 3. Bytes or Arithmetic: The Roofline {#roofline}

> **Mechanism.** The [roofline model (Williams, Waterman and Patterson, 2009)](https://doi.org/10.1145/1498765.1498785) bounds how fast an operation can run by the smaller of two ceilings: the arithmetic a device can do, and the bytes its memory can supply.
>
> `reachable FLOP/s = min( peak FLOP/s , FLOPs per byte × memory bandwidth )`
>
> The two ceilings meet at the **ridge**, peak FLOP/s ÷ bandwidth. An operation that does few FLOPs per byte sits below the ridge and waits for memory; one that does many sits above it and waits for arithmetic. The bound is a ceiling, not a prediction: launch overhead, kernels and communication can keep an operation well under it. [Pope et al.](https://arxiv.org/abs/2211.05102) and [Yuan et al.](https://arxiv.org/abs/2402.16363) apply this reasoning to LLM inference.

<p><img src="{{ '/papers/how-llm-inference-works/images/roofline-ridge.svg' | relative_url }}" alt="Roofline on log axes: achieved FLOP/s rises with arithmetic intensity along the bandwidth slope until the ridge point, then stays flat at the compute peak. Decode at 1, 8 and 64 users sits on the sloped part; a prefill chunk of thousands of tokens sits on the flat part. A second device with the same bandwidth and twice the compute has its ridge twice as far right" width="820"/></p>
<sub><i>Figure 3: The roofline. Illustrative.</i></sub>

### 3.1. The four devices, by the datasheet {#devices-datasheet}

| | DGX B300 (per GPU) | RTX PRO 6000 Blackwell | DGX Spark (GB10) | Jetson AGX Thor (T5000) |
| --- | --- | --- | --- | --- |
| Memory | 288 GB HBM3e | 96 GB GDDR7 | 128 GB unified LPDDR5X | 128 GB unified LPDDR5X |
| Bandwidth | 8 TB/s | 1.79 TB/s | 273 GB/s | 273 GB/s |
| Dense compute, BF16 / FP8 / FP4 | 2.25 / 4.5 / 13.5 PFLOPS | 0.5 / 1.0 / 2.0 PFLOPS | 0.125 / 0.25 / 0.5 PFLOPS | 0.26 / 0.52 / 1.04 PFLOPS |
| Ridge, FP8 (FLOPs per byte) | ~560 | ~560 | ~920 | ~1,900 |
| Time to read all memory once | 36 ms | 54 ms | 469 ms | 469 ms |
| Link between devices | NVLink 5, 900 GB/s per direction | PCIe Gen5 x16, ~64 GB/s | ConnectX-7, 200 Gb/s | — |

**Sources and conversions.**

- **DGX B300.** The [datasheet](https://dam-cdn.nvd.orangelogic.com/AssetLink/625w0j7hnw6f07ui7fo63211mti2v08o.pdf) gives 108 PFLOPS of dense FP4 for eight GPUs. Memory and bandwidth per GPU follow NVIDIA's [user guide](https://docs.nvidia.com/dgx/dgxb300-user-guide/introduction-to-dgxb300.html) and [HGX reference architecture](https://docs.nvidia.com/reference-architectures/hgx-ai-factory/components); the product datasheet's total of 2.1 TB is lower than their 2.3 TB.
- **DGX Spark.** NVIDIA [publishes](https://docs.nvidia.com/dgx/dgx-spark/hardware.html) 1 PFLOP of FP4 with sparsity. The dense value halves that, and each wider format halves it again. An open-source microbenchmark has [reached the full sparse figure](https://forums.developer.nvidia.com/t/gb10-really-does-hit-1-pflop-nvfp4-2-4-sparse-measured-with-an-open-source-tool-to-reproduce-it/373618).
- **RTX PRO 6000 and Jetson Thor.** NVIDIA's pages for the [RTX PRO 6000](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000/) and [Jetson Thor](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-thor/); for Thor, the T5000 module's dense 1,035 TFLOPS in FP4.

The peaks per format derived from an advertised sparse FP4 figure are modelling inputs, not separate measurements of each format.

**No single ratio describes two devices.** Each ratio below is computed from the rounded datasheet values; none is a measured application speed-up:

| Comparison | Ratio | What it means |
| --- | --- | --- |
| B300 / Spark bandwidth | 29.3× | The advantage for the same bandwidth-limited traffic; fixed costs reduce it |
| RTX PRO 6000 / Spark bandwidth | 6.6× | Faster reads if the workload fits in 96 GB |
| Thor / Spark compute, same format | about 2.1×, at 1× bandwidth | Prefill can gain while decode need not |
| B300 / RTX PRO 6000 compute | 4.5× in BF16 and FP8, 6.75× in FP4 | The ratio depends on the number format |
| B300 / Spark memory capacity | 2.25× | What fits differs far less than how fast it is read |
| B300 NVLink / Spark Ethernet, one way | 36× (900 / 25 GB/s) | Collective latency and topology still matter |

### 3.2. Decode sits below the ridge

Decode multiplies one new token per user by every weight it uses. With FP8 weights each byte serves 2 FLOPs per user, so a dense layer's intensity is about **2 × users** FLOPs per byte. Reaching a B300's FP8 ridge would take about 280 users in one step; reaching a Spark's, about 460. Small-batch decode therefore waits for memory.

Below the ridge does not always mean limited by bandwidth. MiniMax-M2.5 on two B300 GPUs with one user would read its active weights in about 0.7 ms at datasheet bandwidth, against a 13.7 ms step. The rest is overhead, kernels and 124 exchanges between the two GPUs (Sections 4.7 and 5.4).

### 3.3. Prefill crosses it

Prefill pushes a whole chunk of tokens through each weight, so its intensity is about 2 × tokens in the chunk ÷ bytes per weight. For dense layers a chunk of about two thousand tokens is past the ridge on every device of Section 3.1 and waits for arithmetic. An expert layer sees only the tokens routed to each expert, so it crosses much later (Section 4.4).

This is the structural reason the two numbers behave so differently. A 128-token row of a DGX Spark configuration measures mostly memory reads and fixed costs. That is what decode consists of at any length, and not what a long prefill consists of.

### 3.4. From ceilings to effective rates {#software-maturity}

> **In the estimator.** Every ceiling is a datasheet value multiplied by an **effective share**, written e:
>
> `rate of matrix multiplies = TP × peak(weight format) × e_dense     (dense models)`
>
> `rate of matrix multiplies = TP × peak(BF16) × e_moe               (MoE models, any format)`
>
> `rate of attention = TP × peak(BF16) × e_attn`
>
> `rate of cache reads = bandwidth × e_kv`
>
> TP is the number of devices the model is split over (Section 4.7), and peak(format) the datasheet FLOP/s in that number format. e_dense has two values, e_dense4 for FP4 weights and e_dense8 for all others. The shares are fitted on DGX Spark and used unchanged for the other devices. Dense INT4 and AWQ weights are charged at the BF16 peak, because their kernels multiply in 16 bits. MoE models are charged at it in every format, because the peak of the format did not predict their effective rate in our measurements (Section 11.2).
{: .oz-est }

A share like e_dense is a property of the software, the kernels, the model's shapes and the accounting together, not of the hardware alone. A faster result from a specialised engine or a slower one from a general engine does not, by itself, separate hardware capability from software maturity. NVIDIA's [TensorRT Edge-LLM results](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html), for example, report component prefill times, which are not serving TTFTs.

We keep datasheet values for every device rather than lowering one whose engine is still immature. An estimate for Thor or B300 therefore reads: this hardware, at the efficiency the DGX Spark builds reached. Whether that is attainable is an empirical question, which is why those estimates are scenarios.

---
## 4. Prefill: What a Longer Prompt Adds to TTFT {#prefill}

Prefill pushes the whole prompt through the model before the first token can appear. This section takes its costs one at a time, gives the term the estimator uses for each, and ends with the sum.

### 4.1. Three reference regimes

> **Mechanism.** For a model with full attention, TTFT against prompt length passes through three regimes, each the leading term of one kind of work:
>
> 1. **Flat:** fixed overhead plus one read of the weights, which costs the same for one token or a few hundred.
> 2. **Linear:** the matrix multiplies, `2 × active_params` FLOPs per prompt token. Doubling the prompt doubles this term.
> 3. **Quadratic:** full attention, `2 × attn_width × N²` FLOPs, where attn_width is attention layers × query heads × head width. Doubling the prompt quadruples this term.
>
> Sliding-window, linear and sparse attention remove most of the third regime.

<p><img src="{{ '/papers/how-llm-inference-works/images/ttft-three-regions.svg' | relative_url }}" alt="TTFT against prompt length on log axes: flat at short prompts where the 128-token TTFT sits, then rising with slope 1 once projection time exceeds one weight read near 600 tokens; full attention bends toward slope 2 after attention equals projection time near 24,000 tokens, while window and sparse designs stay close to the projections line after their window or selection fills" width="820"/></p>
<sub><i>Figure 4: TTFT against prompt length. Illustrative.</i></sub>

**Counting convention.** One multiply-add counts as two FLOPs, as in [Kaplan et al., 2020](https://arxiv.org/abs/2001.08361) and [Hoffmann et al., 2022](https://arxiv.org/abs/2203.15556). **active_params** are the projection parameters one token is multiplied by: all of them in a dense model, the selected experts plus the shared projections in a mixture-of-experts (MoE) model. An embedding lookup is not a multiplication and is not counted. The attention count covers the query–key and probability–value products and leaves out softmax and norms. [FlashAttention](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html) reduces attention's memory traffic and keeps its quadratic arithmetic.

### 4.2. Where the regimes meet

**Flat to linear.** Arithmetic overtakes one weight read at `bytes_per_weight × peak_flops ÷ (2 × bandwidth)` tokens. From the datasheet values of Section 3.1, for a dense model:

| | DGX B300 | RTX PRO 6000 | DGX Spark | Jetson Thor |
| --- | --- | --- | --- | --- |
| Compute equals one weight read (FP8 to FP4) | 280–475 tokens | 280–315 | 460–515 | 950–1,070 |

FP8 weights take one byte; NVFP4 takes 0.5625 bytes (four bits plus one 8-bit scale per 16 values) and MXFP4 0.53125 (one scale per 32 values). A dense prompt of more than about a thousand tokens is past this point on every device. In the expert layers of a mixture-of-experts (MoE) model the crossover comes later by about n_experts ÷ experts_per_token, because each expert sees only the fraction experts_per_token ÷ n_experts of the prompt (Section 4.4). With 256 experts, 8 per token and FP8 weights that is 32 times later: near 9K tokens in one chunk on a B300 and 15K on a Spark, for those layers alone. With the 8,192-token chunks of the estimates, a Spark's expert layers do not reach it.

**Linear to quadratic.** Counted in FLOPs, attention overtakes the matrix multiplies at about `active_params ÷ attn_width` tokens: around 100K for a dense 70B model, but about 26K for an MoE model with 10B active parameters and wide full attention. In time the second crossover depends on the rates each kind of work reaches. In the Explorer's version of the estimator, attention on a Spark runs at about 120 TFLOP/s and MoE matrix multiplies at 30, so on the clock the second crossover of an MoE model comes at a prompt about four times longer than the FLOP count suggests.

### 4.3. What a 128-token TTFT contains

A 128-token prompt sits in the flat regime, so its TTFT is a startup time and not a prefill rate. The table sets measured TTFTs beside the time one read of the checkpoint would take at datasheet bandwidth:

| Explorer row | Device | Checkpoint per device | One read | Measured TTFT, 128 tokens |
| --- | --- | --- | --- | --- |
| gpt-oss-120b MXFP4 | 1× DGX Spark | 65.2 GB | 239 ms | 220 ms |
| Qwen3-Coder-30B NVFP4 | 1× DGX Spark | 18.1 GB | 66 ms | 66 ms |
| Qwen3.6-35B-A3B FP8 | 1× DGX Spark | 37.5 GB | 137 ms | 115 ms |
| DeepSeek-V4-Flash NVFP4, TP2 | 2× DGX Spark | 83.5 GB | 306 ms | 308 ms |
| MiniMax-M2.7 NVFP4, TP2 | 2× DGX Spark | 70.0 GB | 256 ms | 289 ms |
| GLM-5.3-Flash NVFP4, TP2 | 2× DGX Spark | 97.4 GB | 357 ms | 395 ms |
| Qwen3.6-27B FP8 (dense) | 1× DGX Spark | 30.9 GB | 113 ms | 271 ms |
| Qwen3.6-35B-A3B BF16 | DGX B300 | 71.9 GB | 9 ms | 54 ms |
| Kimi-K3 MXFP4, TP8 | DGX B300 | 195 GB | 24 ms | 67 ms |

- **MoE on Spark: about one checkpoint read.** The totals agree within roughly 20%. With uniform routing, 128 tokens touch nearly every expert, so one full read is a plausible explanation, though matching totals do not prove it.
- **Dense on Spark: longer than the read,** because the arithmetic adds to it.
- **B300: the read is a small part of the TTFT.** Overhead, communication and compute make up the rest.
- **A few rows come in under the read time.** Cached prompts, or checkpoint parts that a text prompt never reads, such as a vision tower, can explain that.

Under the fitted model, arithmetic is only 10–30% of the 128-token TTFT on our Spark configurations (Section 9.9). A row that starts 20% faster than another therefore says little about which of the two will process a long prompt faster.

### 4.4. Projections: dense layers and experts {#moe}

> **Mechanism.** A dense layer multiplies every prompt token by all its weights in one large matrix multiply. An MoE layer sends each token to a few of its experts, so a long prompt becomes many small multiplies: each expert receives about tokens × experts_per_token ÷ n_experts of them. Which experts a step must read at all is the **union** of its tokens' choices. For uniform routing, independent between tokens, the expected union is
>
> `experts_used(n) = n_experts × (1 − (1 − experts_per_token ÷ n_experts)^n)`
>
> With 256 experts and 8 per token, 1 token touches 3% of the layer, 8 tokens 22% and 64 tokens 87%. A prefill chunk of thousands of tokens touches essentially all of it.

<p><img src="{{ '/papers/how-llm-inference-works/images/expert-union.svg' | relative_url }}" alt="Expected fraction of experts touched against positions processed together, for three expert layouts: rising from a few percent at one position to 100% at a few hundred, S-shaped on the logarithmic axis; for 256 experts with 8 per token, 1 position touches 3%, 8 touch 22%, 32 touch 64% and 64 touch 87%; dense projection weights are always 100%" width="820"/></p>
<sub><i>Figure 5: Share of experts a step touches, uniform routing. Computed from the formula above.</i></sub>

In words: experts_per_token ÷ n_experts is the chance that one token picks a given expert; one minus that, to the power n, is the chance that none of n tokens does. The formula counts distinct experts under those routing assumptions. It is not a measurement of physical reads. Uneven routing lowers the expected union, and correlated tokens change it further; [MoESD](https://arxiv.org/abs/2505.19645) and [XShare](https://arxiv.org/abs/2602.07265) study both effects.

> **In the estimator.** The matrix multiplies of an N-token prompt take
>
> `t_proj(N) = 2 × active_params × N ÷ ( TP × peak × e )`
>
> For dense models the peak is that of the weight format, with one share for FP4 (0.179 in the Explorer's version) and one for wider weights (0.517). For MoE models it is the BF16 peak whatever the format, with a share of 0.240, or 30 TFLOP/s on a Spark.
>
> **How active_params is counted.** Layer by layer from the model's configuration: its own query and KV heads, key and value widths, dense or expert MLP, shared experts and latent projections. For 54 of the 62 models in the Explorer's store the total so counted is within 7% of the parameter count its checkpoint reports. Six of the others carry large embedding tables that are looked up and not multiplied, one checkpoint packs two FP4 values into each stored byte, and one reports no count.
>
> **What it leaves out.** One share serves all MoE models. Expert width, routing balance and kernels differ between them and stay in the residuals, where they turn out to be the largest source of TTFT error (Sections 9.9, 10.4 and 11.2).
{: .oz-est }

### 4.5. Chunks and weight sweeps

> **Mechanism.** Engines split long prompts into **chunks** with a token budget, so that other users' decode steps can run in between ([Sarathi-Serve](https://www.usenix.org/conference/osdi24/presentation/agrawal)). Each chunk passes through every layer, and so reads the weights again. On a device with slow memory that read is not negligible: a 22 GB checkpoint takes 80 ms to read at a Spark's full bandwidth.

Whether the read hides under the chunk's arithmetic is an empirical question. The roofline's ideal is complete overlap, so that a chunk costs the longer of the two. If that held, the first thousand tokens of an MoE prompt on a Spark would be almost free, because their arithmetic would fit under the weight read that the 128-token anchor already contains. Measured MoE TTFT instead rose by 0.13–0.36 s between 128 and about 1K tokens, two to five times what complete overlap predicts for MiMo and Qwen3.8-Flash-Next.

> **In the estimator.** Each chunk pays its arithmetic **plus** one sweep of the weights:
>
> `t_sweep(N) = chunks(N) × swept_bytes ÷ ( TP × bandwidth × 0.8 )`
>
> chunks(N) is N ÷ the chunk size, rounded up. Adding the two, the pessimistic end of the roofline, fitted the measurements better than taking the longer one (Section 9.9). On a B300 the two nearly coincide, because it reads the weights in milliseconds. The chunk is 8,192 tokens in every Explorer estimate; measured runs are modelled with their own budget where they set one. The 0.8 is assumed.
>
> **swept_bytes** are the bytes one pass reads, the larger of two counts: the projection weights at their format's width plus the output head in BF16, and, where the served checkpoint's size is known, that checkpoint without its input embedding table and vision tower. The difference matters, because quantised checkpoints keep some projections in BF16: Qwen3.8-27B in NVFP4 is 16 GB by its format's width and 23 GB as served. Tables that are only looked up, such as n-gram embeddings, are left out.
{: .oz-est }

### 4.6. Attention in prefill {#attention-prefill}

> **Mechanism.** In an attention layer each token is compared with earlier ones, and the layer's design decides with how many:
>
> - **Full attention:** all of them, about N² ÷ 2 pairs in a causal prompt.
> - **Sliding window of W tokens:** at most W. The cost is quadratic until the window is full and linear afterwards.
> - **Sparse attention with an index:** a light index scores all earlier tokens, and the full-width attention then reads only the k best ([DeepSeek Sparse Attention](https://arxiv.org/html/2512.02556v1#S2.SS1)). The quadratic part shrinks to the index.
> - **Linear attention and state-space layers:** none. They update a fixed-size state ([linear attention](https://proceedings.mlr.press/v119/katharopoulos20a.html), [Mamba](https://arxiv.org/abs/2312.00752), [Gated DeltaNet](https://arxiv.org/abs/2412.06464)).

Most 2026 models mix these designs, and the layers of one model need not share a shape. Gemma-4-31B has 50 sliding-window layers with 256-wide heads and ten global layers with 512-wide heads. MiniMax-M3 opens with three ordinary full-attention layers and continues with 57 sparse ones. GLM-5.2 computes a new index on 21 of its 78 layers and reuses it on the rest. A model cannot be described by one head size and one attention type.

> **In the estimator.** Attention is summed layer by layer:
>
> `t_attn(N) = [ N² × Σ over layers of pair + Σ over layers of per_key × keys(K, N) ] ÷ ( TP × peak(BF16) × e_attn )`
>
> `keys(K, N) = N² ÷ 2 while N ≤ K ;  K × N − K² ÷ 2 beyond it`
>
> - **pair** is what keeps growing with the square of the prompt: for a full-attention layer its query heads × (key width + value width), for a sparse layer its index heads × index width, divided by the number of tokens the index summarises into one key, and counted only on layers that compute an index.
> - **K** is the window or the number of selected tokens, and **per_key** the cost of one attended token, 2 × query heads × (key width + value width). A prompt shorter than K pays only for the tokens it has.
>
> Appendix D lists the terms for every layer type. The shapes come from the model's configuration file and were checked against the tensor shapes in the published checkpoints for the families where layers differ. One share, e_attn = 0.964 in the Explorer's version, covers every kernel. So close to the full peak, it is best read as a term that also takes up errors of the others (Section 11.1).
>
> **What it leaves out.** The arithmetic of recurrent state updates and any difference between attention kernels. A model whose configuration does not say how its layers are laid out gets no estimate; it is not treated as ordinary full attention.
{: .oz-est }

### 4.7. Communication between devices {#prefill-communication}

> **Mechanism.** Tensor parallelism (TP) splits the large weight matrices over the devices, so each does 1/TP of the arithmetic and reads 1/TP of the weights. In the standard layout ([Megatron-LM](https://arxiv.org/abs/1909.08053)) the devices then combine their partial results in two **all-reduces per layer**. In a ring with a given latency per hop, one all-reduce of a message takes about
>
> `2 × (TP − 1) × hop_latency + 2 × (TP − 1) ÷ TP × message_bytes ÷ link_bandwidth`
>
> following the analysis of [Rabenseifner and Adamidis](https://www.cug.org/5-publications/proceedings_attendee_lists/2004CD/S04_Proceedings/pages/Authors/Rabenseifner/Rabenseifner.pdf). In prefill the messages are large, tokens × hidden size × 2 bytes: for a 32K-token prompt and a hidden size of 3,072, about 200 MB per all-reduce in each layer, sent as one message of about 50 MB per 8,192-token chunk. The second term then dominates. In decode they are a few kilobytes and the first term dominates (Section 5.4).

Transfer time per token is constant, and so is most arithmetic per token, so long-prompt TTFT falls to about 1/TP of its one-device value when the transfer is small or hidden under the arithmetic, and flattens when it is not.

> **In the estimator.**
>
> `t_comm(N) = e_comm × N × 2 × layers × hidden_size × 2 bytes × 2 × (TP − 1) ÷ TP ÷ ( link_bandwidth × 0.9 )`
>
> layers and hidden_size are the model's, and link_bandwidth the datasheet rate in one direction. **e_comm** is the share of the transfer that is not hidden under arithmetic, fitted between 0 and 1. The 0.9 is assumed. On the first batch of measurements the share came out at 0.008: nearly all hidden. On both batches it runs to its upper limit of 1, where it no longer measures overlap. It absorbs whatever makes multi-Spark configurations slower than the rest of the model expects (Section 11.1).
>
> **What it leaves out.** Hop latency in prefill, and any difference between Ethernet, PCIe and NVLink beyond their nominal bandwidth. Pipeline stages run one after another for a single request, so pipeline parallelism does not divide the time.
{: .oz-est }

### 4.8. The prefill model assembled {#prefill-model}

> **In the estimator.**
>
> `prefill_time(N) = t_proj(N) + t_sweep(N) + t_attn(N) + t_comm(N)`
>
> `TTFT(N) = TTFT_128 + prefill_time(N) − prefill_time(128)`
{: .oz-est }

The terms differ in what they scale with. Projections and communication grow with N, sweeps with the number of chunks, and attention with N² on the layers that keep it. For Gemma-4-31B on one Spark at 16K tokens, the Explorer's version puts 10.7 s into projections, 1.0 s into attention and 0.2 s into sweeps (Section 7.6 works the example through). Projections dominate, which makes the estimate only as good as e_dense: a share fitted on other models and applied to this one.

The fitted total constrains the sum, not its parts. A configuration that prefills slowly for a reason outside the model shows up in whichever share can absorb it.

---

## 5. Decode: Why Context Changes the Time per Token {#decode}

Decode produces one token per user per step. Most of what a step costs does not depend on how long the prompt was, which is why a short benchmark captures it. This section explains the costs of a step, separates the one that grows with context, and gives the terms the estimator uses for it.

### 5.1. One step, five costs

> **Mechanism.** The time of a decode step can be approximated by five contributions:
>
> ```
> step_time = fixed_overhead                                        scheduling, kernel launches, sampling
>           + weight_bytes ÷ (bandwidth × share)                    the active weights, read once per step
>           + Σ over users of cache_bytes(context) ÷ (bandwidth × share)
>           + arithmetic that does not hide under those reads
>           + 2 × layers × allreduce_time                           tensor parallelism only
> ```
>
> Each share is the part of the datasheet bandwidth the read reaches, and allreduce_time is the expression of Section 4.7. On a bandwidth-limited device the weight read dominates at short context, and TPS ≈ achieved bandwidth ÷ weight bytes per token.

This ledger follows [Pope et al.](https://arxiv.org/abs/2211.05102) and [Yuan et al.](https://arxiv.org/abs/2402.16363). It describes where time should go, not where a profiler found it: engines fuse operations, reuse cached data and overlap work. Arithmetic overlaps with memory reads inside an operation and not across operations, so a more exact form takes the longer of the two for each operation and adds those up. The regime explorer of Section 12.3 does that, with assumed efficiencies.

> **In the estimator.** The five costs are never separated. The row's measured ITL contains their sum at 192 tokens of context, and only the cache read is modelled, because it is the one that grows with the prompt.
{: .oz-est }

### 5.2. Measured decode speed follows the weight bytes

Four one-user rows of one dense model, with the time one read of the checkpoint should take:

| Explorer row, one user | Checkpoint | One read at datasheet bandwidth | Measured ITL (TPS) |
| --- | --- | --- | --- |
| Qwen3.8-27B NVFP4, 1× DGX Spark, vLLM | 26.4 GB | 97 ms | 103 ms (9.74 tok/s) |
| Qwen3.8-27B FP8, 1× DGX Spark, vLLM | 30.9 GB | 113 ms | 126 ms (7.93 tok/s) |
| Qwen3.8-27B BF16, 1× DGX Spark, vLLM | 55.6 GB | 204 ms | 222 ms (4.50 tok/s) |
| Qwen3.8-27B BF16, DGX B300, vLLM | 55.6 GB | 7 ms | 11.3 ms (88.3 tok/s) |

- **On DGX Spark, speed tracks bytes.** BF16, FP8 and NVFP4 run at 4.5, 7.9 and 9.7 tok/s.
- **The achieved bandwidth is close to the datasheet's.** Checkpoint size ÷ step time gives 90–94% of 273 GB/s. That is an upper bound, since a step does not read the whole input embedding table. With only the bytes the estimator counts as swept (23 GB for the NVFP4 build), it is about 82%.
- **On the B300, fixed costs show.** About 4 ms of an 11.3 ms step is not the read. On a Spark the same 4 ms would disappear in a step of 100 ms or more. Faster memory buys less once the read is no longer most of the step.

The same arithmetic is a useful check on a benchmark row. One published row lists Muse-Glimmer-30B at 25.2 tok/s on a Spark with a 59.5 GB BF16 checkpoint. Reading that checkpoint once takes 218 ms, and 25.2 tok/s leaves 40 ms per token. The two cannot both be right, and our own BF16 measurement of the model gave 4.3 tok/s (Section 10.2).

### 5.3. More users: the expert union grows {#expert-union}

Each user waits one decode step for the next token. A dense model reads the same weights once per step however many users decode together, so ITL stays nearly flat while that read dominates. An MoE model reads its shared weights and the union of the experts its tokens select (Section 4.4). As Figure 5 shows, each additional token brings in fewer new experts on average, and the read approaches the cost of reading all the shared and routed weights.

<p><img src="{{ '/papers/how-llm-inference-works/images/batching-dense-vs-moe.svg' | relative_url }}" alt="Time between tokens per user against users decoding together, both on log scales. The 34B MoE starts at 2.5 ms and approaches the 34B dense model's 18 ms at 256 users; the 34B dense model then rises faster. The MoE takes longer than the 10B dense model between about 9 and 1,024 users and less time outside that range. Routed experts reach the compute ridge near 8,192 users." width="820"/></p>
<sub><i>Figure 6: Batching one MoE model and two dense models. The MoE has 2B shared weights and 32B in experts; each token selects 8 of 256 experts per layer, uniformly and independently. The times count only projections and 1 ms of overhead per step, on one device with 2 TB/s and 1,024 TFLOP/s that reads each weight it uses once per step at one byte per weight. Shared and routed projections each take the longer of their read and compute times. Illustrative.</i></sub>

With equal total weights the two reads converge: at 256 users the MoE touches almost every expert, and both 34B models take about 18 ms. Beyond that point arithmetic limits the dense model, which uses all 34B weights for each additional token, while the MoE uses only 3B. Each routed expert sees one token in 32 on average, so the experts reach the same compute ridge only at about 32 × 256 = 8,192 users. Against the 10B dense model, which has fewer weights in total but more active ones, the order reverses twice: near 9 users the MoE starts to read more than 10 GB per step, and beyond 1,024 users the 10B model spends more time on arithmetic than the MoE spends on all its projections.

The Explorer shows how each model's speed changes with the number of users. From 1 to 16 users on DGX B300, Qwen3.8-27B (BF16, TP1) slows only from 88.3 to 79.2 tok/s per user, and MiniMax-M2.5 (FP8, TP2) from 72.8 to 40.4. The table compares MiniMax's measured ITL with the expected expert union and weight read:

| MiniMax-M2.5, DGX B300, FP8, TP2, by users | 1 | 2 | 4 | 8 | 16 | 32 |
| --- | --- | --- | --- | --- | --- | --- |
| Measured ITL (ms) | 13.7 | 17.3 | 17.7 | 20.5 | 24.7 | 31.3 |
| Computed expert union, uniform routing | 3% | 6% | 12% | 22% | 40% | 64% |
| Computed weight bytes per GPU, FP8 projections and BF16 output head | 5.5 GB | 8.9 GB | 15.3 GB | 27.1 GB | 46.5 GB | 73.3 GB |

From 1 to 32 users the union adds about 8.5 ms of reads per GPU at datasheet bandwidth, against a measured rise of 17.6 ms. Per-request work, kernels and communication may account for the rest; the sweep cannot separate them. The same effect returns with speculative decoding, where the extra tokens in a step come from a draft and not from more users.

> **In the estimator.** The union plays no part in a one-user estimate. Its cost at one user is inside the anchor, and the estimate assumes that it does not change with prompt length.
{: .oz-est }

### 5.4. Splitting a model over devices {#tensor-parallelism}

Under tensor parallelism each device reads 1/TP of the weights, and every token pays two all-reduces per layer. The messages are small, so their latency counts and not their size. On an Ethernet ring that latency grows with the number of devices: at tens of microseconds per hop, an assumed value, one all-reduce would take roughly 0.03–0.2 ms from TP2 to TP8, and a token pays it twice per layer.

<p><img src="{{ '/papers/how-llm-inference-works/images/tensor-parallel.svg' | relative_url }}" alt="Two panels against TP size 1, 2, 4, 8. Left, decode time between tokens: the floor plus the sharded weight read falls with TP; one-shot NVLink stays close to it; an Ethernet ring with per-hop latency falls less and rises again at TP8. Right, long-prompt prefill time: with zero communication cost it falls as 1/TP; with the transfer exposed it falls less and flattens" width="900"/></p>
<sub><i>Figure 7: Tensor parallelism in decode and in prefill. Illustrative.</i></sub>

| One user, 128/128 | 1× Spark | 2× Spark | 4× Spark | Reading |
| --- | --- | --- | --- | --- |
| Qwen3.6-27B NVFP4 (dense) | 10.0 tok/s | 23.0 (TP2) | 34.3 (TP4) | 1 → 2 more than doubles, which points to a change of kernel or configuration as well; 2 → 4 gains 49% |
| Gemma-4-31B NVFP4 (dense) | 10.9 | 19.7 (TP2) | 32.5 (TP4) | gains of 81% and 65%; the 128-token TTFT goes 202 → 136 → 280 ms |
| gpt-oss-120b MXFP4 (MoE) | 61.1 | 76.3 (TP2) | — | little weight to split (about 2.7 GB active), so fixed costs and communication fill most of a 13 ms step |
| MiniMax-M2.7 NVFP4 (MoE) | — | 28.1 (TP2), 18.0 (PP2) | 31.3 (TP4) | TP4 gains 11% over TP2 |

The dense models gain strongly from a second Spark and less from four. The MoE models, whose active weights are small, gain less. The [link-speed]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) and [switchless-ring]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}) papers measure both kinds of traffic on this network.

**Other ways to split.** **Pipeline parallelism (PP)** gives each device some of the layers. A request still passes through all of them in order, so PP adds capacity and not single-request speed. **Expert parallelism (EP)** places whole experts on different devices and exchanges tokens between them. **Data parallelism (DP)** runs replicas.

> **In the estimator.** The cost of communication in a decode step does not depend on prompt length, so it stays inside the row's measured anchor, which was taken with the same layout. Weights and full-attention caches are divided by TP; pipeline stages are added up. Expert parallelism is not represented, and rows that use it get no estimate (Section 7.7).
{: .oz-est }

### 5.5. The KV cache and attention design {#attention}

> **Mechanism.** Every processed token leaves keys and values in the **KV cache**, and decode reads that cache at each step. With full attention a step reads all of it, so the read grows in a straight line with context and overtakes the weight read at
>
> `context* = weight_bytes ÷ ( users × cache_bytes_per_token )`
>
> tokens per user, where weight_bytes is what one step reads of the weights and cache_bytes_per_token what one token of context adds to the cache, when both are read at the same rate ([Pope et al.](https://arxiv.org/abs/2211.05102)). **What a model stores is not what a step reads.** The attention design decides how much of the cache a step touches.

<p><img src="{{ '/papers/how-llm-inference-works/images/decode-vs-context.svg' | relative_url }}" alt="Two panels. Left: decode step time against context per user, stacked: a constant step floor, network and weight read, and a KV-cache read that grows linearly and overtakes the weight read at the crossover context. Right: KV bytes a step reads against context for five attention designs: full attention rises steeply, a compressed latent rises less, sparse attention rises slowly, a sliding window stops at the window, and linear attention is flat" width="900"/></p>
<sub><i>Figure 8: Decode against context. Illustrative.</i></sub>

| Design | What a step reads as context grows |
| --- | --- |
| **Grouped-query attention (GQA)** | The whole history. Groups of query heads share KV heads, which shrinks it ([Ainslie et al., 2023](https://aclanthology.org/2023.emnlp-main.298/)) |
| **Multi-head latent attention (MLA)** | The whole history of a compressed latent ([DeepSeek-V2](https://arxiv.org/abs/2405.04434)) |
| **Sliding window** | At most the window ([Mistral 7B](https://arxiv.org/abs/2310.06825)) |
| **Sparse attention with an index** | A light index over the whole history, plus a fixed selection of full entries |
| **Linear attention, state-space layers** | A state of fixed size |

Cache size per token spans two orders of magnitude among 2026 models (Appendix A). In an FP8 cache MiniMax-M2.7 keeps 126,976 bytes per token and DeepSeek-V4.1-Flash 1,600. For 32 users at 32K tokens, that is about 130 GB against under 2 GB of growing cache.

A 128-token benchmark shows almost none of this. At 192 tokens of context a full cache, a half-filled window and a small index are all negligible beside the weights. Two models with equal 128-token TPS can have very different slopes.

### 5.6. The plain-decode model {#plain-decode-model}

> **In the estimator.**
>
> `cache_read_time(c) = [ growing_bytes × c + Σ over layers of held_bytes × min(c, K) ] ÷ ( bandwidth × e_kv )`
>
> `ITL(N) = ITL_128 + cache_read_time(N + 128) − cache_read_time(192) ;  TPS(N) = 1 ÷ ITL(N)`
>
> - c is the context in tokens. **growing_bytes** is what each further token of context adds to a step's read: the keys and values of full-attention layers, split over min(TP, KV heads) devices; latents and index keys, which every device holds in full.
> - **held_bytes × min(c, K)** is the read of a window or a selection of K tokens. It grows until K is reached and then stops.
> - Both are summed from the same per-layer description that gives the prefill arithmetic, at one byte per value: every Explorer estimate assumes an **FP8 cache**. Measured runs are modelled with the cache they ran.
> - **e_kv** is 0.862 for dense and 0.820 for MoE models in the Explorer's version.
>
> **What it leaves out.** Attention arithmetic in decode, reads of lookup tables, and any change of kernel with depth. Sparse selection is modelled from the configuration and not from a trace of what the kernel reads.
{: .oz-est }

The FP8 assumption is the Explorer's throughout, because an FP8 cache is an engine setting that does not depend on the weight format. With their default settings, the engines we ran stored the cache in BF16 (Section 8.3). Such a deployment reads twice the bytes and slows with context about twice as fast as the estimate.

For Gemma-4-31B on one Spark, going from 192 to 16,512 tokens of context adds 0.67 GB per step on the ten global layers and 0.34 GB until the windows of the other fifty are full. Together that is 4.3 ms on a step of 87 ms. The size of the correction explains why plain decode is predictable: most of the answer was measured.

### 5.7. Speculative decoding {#speculative}

> **Mechanism.** A cheap **draft** proposes several tokens, and the model verifies them in one step. The gain is
>
> `speed-up ≈ plain_step_time × tokens_emitted_per_cycle ÷ cycle_time`
>
> where a cycle includes drafting, verification and overhead, and the emitted tokens include the one the model adds itself. How many drafted tokens are accepted depends on the text. [Leviathan et al., ICML 2023](https://proceedings.mlr.press/v202/leviathan23a.html) give the analysis of exact speculative sampling.

<p><img src="{{ '/papers/how-llm-inference-works/images/spec-speedup-theory.svg' | relative_url }}" alt="Speculative over plain TPS against users decoding together: the dense model holds about 3 times until verification reaches the ridge at about 19 users, then falls below 1 near 62 users; the MoE model starts just below 1, dips at a few users as eight verified positions widen the expert union, passes 1 near 14 users and rises while the plain step itself grows with the union" width="820"/></p>
<sub><i>Figure 9: Computed speed-up for fixed emitted counts (3.2 for dense, 2.4 for MoE), draft costs and archetype geometry. These are illustrative inputs, not counter readings.</i></sub>

**Why the text matters.** For exact sampling, the chance of accepting a token after a prefix h is

```
acceptance(h) = Σ_x min( p(x | h), q(x | h) ) = 1 − ½ Σ_x | p(x | h) − q(x | h) |
```

where p is the model's distribution and q the draft's. Both change with every prefix, so architecture and prompt length cannot determine acceptance on their own. Deployed greedy, tree-based or adaptive methods need not follow this identity.

For a chain of D drafted tokens, let a_i be the probability that token i is accepted when all earlier ones were. A cycle then emits 1 + a_1 + a_1 × a_2 + … + a_1 × … × a_D tokens on average. With one constant probability α this becomes (1 − α^(D+1)) ÷ (1 − α). That is a useful illustration and not a law of acceptance, because it assumes the same [conditional acceptance](https://arxiv.org/html/2211.17192#S3) at every position; the regime explorer uses it with α = 0.8.

**Why the model matters.** A dense model reads all its weights anyway, so verifying eight positions costs little more than producing one token. An MoE model must read the union of their experts, which can be several times more.

**What others report.** There is no universal curve. [MoESD](https://arxiv.org/abs/2505.19645) and [Cascade](https://arxiv.org/abs/2506.20675) relate MoE verification cost to the additional experts. [EAGLE-3](https://arxiv.org/html/2503.01840v3#S4.SS3) reports gains that shrink with batch size in one setup, from 1.81× at batch 2 to 1.38× at batch 64; its 6.5× headline is another model and benchmark. [MagicDec](https://arxiv.org/abs/2408.11049) finds speculation more useful at long context, where cache reads dominate. [SPEED-Bench](https://arxiv.org/html/2604.09557v2) reports acceptance that varies by subject and falls with sampling temperature, and one drafter that degrades beyond its training length while others stay stable.

**Three quantities that are easily confused:** the acceptance rate (accepted ÷ proposed tokens), the tokens emitted per cycle, and the speed-up. The [vLLM counter definitions](https://docs.vllm.ai/en/latest/features/speculative_decoding/acceptance_metrics/) give the first two.

### 5.8. The speculative model {#speculative-model}

Of the Explorer's rows, 47% use speculative decoding. Such a row measures the net speed of one draft, one model, one engine and one short workload together. The same ITL can come from an expensive cycle that emits many tokens or from a cheap one that emits few. The estimator does not try to separate them. It uses an empirical correction for the change of workload, from the benchmark's short prompts and 128-token answers to padded prompts and 256-token answers.

> **In the estimator.**
>
> `ITL_spec(N) = ITL_128 × r ÷ ρ(N) + [ cache_read_time(max(N + 128, c_r)) − cache_read_time(c_r) ] ÷ τ     for N from about 1K`
>
> - **r** is the measured ITL at about 1K padded tokens divided by the 128-token ITL, so it holds the whole change between those two workloads, the small growth of the cache read included. A configuration uses its own ratio where it was measured, and the median of the measured ones otherwise: 1.18 in the Explorer's version, 1.20 in v1.0. Between 128 and 1K tokens it is interpolated on the logarithm of the length.
> - **c_r** is the context at which r was measured, 1,152 tokens for the median. Only cache growth beyond it is added, so nothing is counted twice.
> - **τ** is the tokens emitted per cycle, from engine counters where recorded and 2.5 otherwise. One read of the cache serves all tokens of a cycle.
> - **ρ(N)** is what remains at longer prompts after the cache growth is removed. Each cell of 3,000 tokens or more gives the configuration's ITL near 1K divided by the cell's ITL less its cache growth; the median of these at each listed length, capped at 1, is interpolated on the logarithm of the length. It lies between 0.91 and 1 in the Explorer's version. Section 9.3 lists v1.0's values.
>
> **What it leaves out.** Acceptance. The ratio describes a change from the benchmark's short prompts to its padded ones, and it mixes content, drafting, verification and routing. Where a configuration's own ratio was also measured on technical documents near 1K tokens, the Explorer gives a second figure with that workload's ratio.
{: .oz-est }

<p><img src="{{ '/papers/how-llm-inference-works/images/spec-vs-length.svg' | relative_url }}" alt="TPS relative to the row's own 128/128 TPS against prompt length: plain decode, from 1K, stays near 1 and falls slightly as the KV reads grow; speculative decode falls from 1 at 128 tokens to the configuration's measured ratio at about 1K tokens, then follows the empirical residual and the added KV cost" width="820"/></p>
<sub><i>Figure 10: Decode speed against prompt length, as the estimator models it. Illustrative.</i></sub>

---

## 6. Memory, Users and the Queue {#memory}

The estimator covers one user. This section explains what decides how many users a device can serve and how long prompts behave under load, because those questions follow directly from the mechanisms above and the Explorer gives figures for them. None of it enters an estimate.

### 6.1. Two limits on users

> **Mechanism.** Memory size decides what fits: the weights and every user's cache. Bandwidth decides how fast what fits can be used. The number of users is the smaller of two limits:
>
> - **memory:** the number of sessions whose cache fits beside the weights. Once the growing cache dominates, it falls roughly in inverse proportion to context;
> - **speed:** the users at which decode still meets the speed target.

<p><img src="{{ '/papers/how-llm-inference-works/images/capacity-two-limits.svg' | relative_url }}" alt="Users against context per user, log axes: the memory limit falls in inverse proportion to context, the speed limit is nearly flat and falls slowly; users served is the smaller of the two, set by speed at short contexts and by memory past their crossing" width="820"/></p>
<sub><i>Figure 11: The two limits on users. Illustrative.</i></sub>

One number captures the tension: the time to read all of a device's memory once. It is 36 ms on a B300, 54 ms on an RTX PRO 6000 and 469 ms on a DGX Spark or a Thor. A Spark can hold 100 GB of weights and cache, but a step that read all of it would take about 0.4 s. Unified-memory devices are rich in capacity and poor in bandwidth. The RTX PRO 6000 is the opposite. The B300 is rich in both, so its fixed costs show sooner.

The table follows the model selected in the regime explorer (Section 12.3). It gives each device's sweep time and its memory and speed limits at three context lengths. The speed limit is the number of users at which modelled decode stays at or below 50 ms per token. Memory figures are cut off at 256 sessions for display:

{% include inference-regimes-table.html kind="capacity" %}

Real capacity also depends on TTFT targets, the scheduler and workspace. [PagedAttention (Kwon et al., SOSP 2023)](https://arxiv.org/abs/2309.06180) shows how allocation and sharing change the usable batch.

### 6.2. "The cache fits" is not "the machine fits"

On a discrete GPU, host work has its own RAM. On a DGX Spark or a Thor, the engine, the operating system and the CPU share one pool. The engine reserves a fixed share of it at start-up for weights and cache, 0.75–0.85 in typical recipes. The operating system, a draft model's buffers, the tokenisation of several long prompts and the prefill workspace must live in what is left. Our long-prompt tests ran into this directly (Section 8.3).

### 6.3. Closed and open loops {#concurrency}

The benchmark is a closed loop: a user sends the next request when the last one ends. For stable averages without think time, [Little's law](https://doi.org/10.1287/opre.9.3.383) then gives requests per second = C ÷ end-to-end time. Real traffic is closer to an open loop, where requests arrive whether or not earlier ones have finished, and it behaves very differently near saturation ([Schroeder et al.](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale)). [MLPerf's server scenario](https://github.com/mlcommons/inference/blob/master/loadgen/loadgen.cc) uses such arrivals.

### 6.4. Long prompts arriving together

> **Mechanism.** A long prefill fills the compute of a device, so prompts that arrive together wait for one another, and prefills that land among decode steps slow everyone's answers. Schematically,
>
> `end_to_end = own_prefill + (output_tokens − 1) × decode_step + other_users × their_prefill × unhidden_share`
>
> where unhidden_share is the part of another prefill that really interrupts. What users see depends on chunking, admission and scheduling.

<p><img src="{{ '/papers/how-llm-inference-works/images/load-ttft.svg' | relative_url }}" alt="Mean TTFT across a burst against users arriving together, with ten slots: long prompts rise steadily because each prefill waits for the ones ahead; short prompts stay low until the eleventh user, who waits for the first slot to reopen, after which their mean TTFT rises steeply" width="820"/></p>
<sub><i>Figure 12: TTFT under load, short and long prompts. Illustrative.</i></sub>

Two designs reduce the interference. Chunked prefill ([Sarathi-Serve](https://arxiv.org/abs/2403.02310)) hides part of a prefill under decode's memory time. Separate devices for the two phases ([DistServe](https://arxiv.org/abs/2401.09670), [Splitwise](https://arxiv.org/abs/2311.18677)) remove it, at the cost of moving the cache. When TTFT jumps while ITL stays flat, a cap on running requests is one common cause and prefill contention another; the engine's running and waiting counts tell them apart.

On DGX Spark, four 16K-token prompts arriving together waited 2.5–3.0 times as long for their first token as one prompt alone (Section 9.5).

### 6.5. What the Explorer's capacity columns are {#capacity}

**Max C** is the highest measured concurrency at which the 128-token runs meet the TTFT and TPS targets. The chat and agentic **capacity** columns turn it into a sizing figure, the smaller of two limits:

- **Speed:** Max C times an activity factor that stands for how rarely a user of that kind has a request running, 4 for chat and 1.5 for agentic use by default. It assumes that targets met with 128-token prompts carry over to longer ones.
- **Memory:** the sessions of the configured context length (16K and 64K tokens by default) whose cache fits beside the weights, with 0.85 (unified) or 0.95 (discrete) of memory given to the engine and 90% of that to weights and cache. Where the weights already exceed that budget, usually because a run used more memory or offloaded part of the model, no memory limit is calculated. The figure then rests on the speed side alone, and the row says so.

These columns are a calculation with stated assumptions. They are neither a measurement nor a prediction of service under long-prompt load, and they do not change with the prompt-length setting.

---

## 7. The Complete Estimator {#estimator}

Sections 2 to 5 gave every term. This section puts them together: what an estimate says, how it is calculated, where each number comes from, how the fitted ones were fitted, what the error ranges mean, and where the estimator declines to answer.

<p><img src="{{ '/papers/how-llm-inference-works/images/estimator-flow.svg' | relative_url }}" alt="Flow diagram. The measured 128-token row, the model files and the datasheet lead to a check: with host offload, expert parallelism or an unreadable layout the estimator gives no estimate, only the reason. Otherwise two branches follow: added prefill time, from projections, attention, weight sweeps and communication, gives TTFT; added time per token, from the cache read and for speculative rows a measured workload ratio, gives TPS. Seven efficiencies fitted on DGX Spark enter both branches" width="880"/></p>
<sub><i>Figure 13: The estimator. Blue boxes are the measured start and the two results.</i></sub>

### 7.1. What an estimate says {#prediction-target}

> How long would this configuration take, for one user with a padded N-token prompt, a 256-token answer and an FP8 KV cache, if its long-prompt efficiency matched the DGX Spark builds the estimator was fitted on?

Four choices define that question:

- **Datasheet peaks,** for every device (Section 3.4).
- **Reference builds.** Where two builds of one model were measured on one device with the same parallelism and weight format, the one whose TTFT grew least between the lengths both measured sets the dense prefill share. The slower one's errors are reported beside the scores, as what a user of that build would meet.
- **Same-session anchors.** A configuration with long-prompt measurements is anchored on the 128/128 run of the same session, and each such run is published as an Explorer row of its own. Where none exists, the row measured with the same recipe serves.
- **Explorer defaults:** FP8 cache, 8,192-token chunks, 256-token answers.

### 7.2. The calculation, step by step {#calculation}

Every estimate the Explorer shows can be recomputed this way.

1. **Read the row.** TTFT_128 and ITL_128 = 1 ÷ TPS at one user; TP, PP, weight format, speculative method.
2. **Check that the model of the deployment holds** (Section 7.7). If not, stop and give the reason.
3. **Read the model.** From its configuration, layer by layer: active parameters, attention terms, growing and held cache bytes (Appendix D). From the checkpoint listing: swept bytes. Skip any prompt length that, with its answer, exceeds the model's context window.
4. **Prefill time** at N and at 128: `t_proj + t_sweep + t_attn + t_comm` (Sections 4.4 to 4.7).
5. **TTFT(N)** = TTFT_128 + the difference.
6. **Cache read time** at N + 128, minus the same at 192 tokens for plain rows (Section 5.6) or at c_r for speculative rows (Section 5.8).
7. **ITL(N)** = ITL_128 + the difference for plain rows; `ITL_128 × r ÷ ρ(N) + difference ÷ τ` for speculative rows (Section 5.8). TPS(N) = 1 ÷ ITL(N).
8. **Error range:** multiply by the factors of Section 7.5.

### 7.3. Inputs and fitted values {#fitted}

| Input | Kind | Enters as |
| --- | --- | --- |
| TTFT and TPS at 128/128, one user | measured, the Explorer row | the anchor |
| Peak FLOP/s per format, memory and link bandwidth | datasheet | the denominators |
| Layer shapes, experts, attention layout, cache geometry | derived, the model's configuration file at a pinned revision | active parameters, attention terms, cache bytes |
| Checkpoint size | derived, the served checkpoint's file listing | swept bytes |
| Seven effective shares | fitted on DGX Spark | the table below |
| Speculative ratio r, residual ρ(N) | measured per configuration, else a median; fitted | speculative rows |
| Tokens per cycle τ | measured by engine counters, else 2.5 assumed | speculative rows |
| Prompt length N | chosen by the reader | — |
| 256-token answer, FP8 cache, 8,192-token chunks, weight-read share 0.8, link share 0.9 | assumed | Sections 2.3, 4.5, 4.7, 5.6 |

There are two versions, one for each stage of the work:

| Version | Fitted on | Checked by |
| --- | --- | --- |
| **v1.0** | the first batch: ten configurations, six models | leaving one model out, predicting longer prompts (Section 9.7), and the second batch (Section 10) |
| **v1.1**, in the Explorer | both batches: 20 configurations, 15 models, four of them dense | leaving one model out, predicting longer prompts (Section 11.3) |

They share every equation but one. v1.0 charges MoE matrix multiplies at a share of the weight format's own peak; v1.1 charges them at one share of the BF16 peak whatever the format, which described the tested configurations better (Section 11.2). The fitted shares:

<!-- FITTED_TABLE -->

| Effective share | Symbol | v1.0 (first batch) | v1.1 (both batches, the Explorer) |
| --- | --- | ---: | ---: |
| Dense matrix multiplies, FP4 weights, of the FP4 peak | e_dense4 | 0.379 | 0.179 |
| Dense matrix multiplies, other weights, of their compute peak | e_dense8 | 0.487 | 0.517 |
| MoE matrix multiplies, of the weight format's peak in v1.0 and the BF16 peak in v1.1 | e_moe | 0.057 | 0.240 |
| Attention, of the BF16 peak | e_attn | 0.271 | 0.964 |
| Exposed share of the prefill all-reduce time | e_comm | 0.008 | 1.0 (upper bound) |
| Cache reads, of datasheet bandwidth, dense models | e_kv | 0.886 | 0.862 |
| Cache reads, of datasheet bandwidth, MoE models | e_kv | 0.392 | 0.820 |

<!-- /FITTED_TABLE -->

The two values of e_moe are shares of different peaks and cannot be compared directly. For FP4 weights, v1.0's 0.057 of 500 TFLOP/s is 28 TFLOP/s; v1.1's 0.240 of 125 TFLOP/s is 30. Section 11.1 discusses the other changes.

### 7.4. How the values are fitted {#fitting}

There are four separate rules and no joint optimisation:

- **Prefill shares.** The five prefill shares minimise the mean squared logarithm of predicted ÷ measured TTFT. Within one configuration, on padded prompts and at one speculation setting, each cell is predicted from the shortest such cell above 192 tokens plus the modelled difference in prefill time, so each configuration is compared with itself. The search is a bounded coordinate search (0.02–1 for dense and attention, 0.01–1 for MoE, 0–1 for communication). It does not prove that the optimum is unique.
- **Cache-read shares.** For each pair of neighbouring prompt lengths without speculation, the modelled increase at full bandwidth ÷ the measured increase is one estimate of the share. The value is the median over pairs, for dense and MoE models separately. Pairs with a modelled increase under 0.5 ms or a measured decrease are dropped. A median keeps one odd pair from setting the value.
- **Speculative ratios.** The mean near 1K ÷ the anchor, per configuration and prompt kind, with the median over configurations as the fallback.
- **Residual ρ(N).** Medians, in length buckets, of what remains after the cache growth is subtracted, capped at 1 and interpolated on the logarithm of the length.

**Why so few parameters.** Twenty configurations of fifteen models cannot support many. Per-architecture factors were tried and did not improve held-out accuracy (Section 9.9). The price is that a whole class of models shares one value.

**A check by hand.** Qwen3.8-27B's matrix multiplies cost about 48 GFLOP per prompt token. On the faster build each token between 1K and 4K took 0.32 ms, which is 150 TFLOP/s or 30% of the Spark's dense FP4 peak. Both prompts fit in one chunk, so no weight sweep falls between them; taking out the modelled attention leaves about 33% for the projections over this interval. v1.0's fit over all lengths gives 38%.

### 7.5. Error ranges {#error-envelopes}

Each estimate carries a range made of past errors. It answers: for comparable estimates, between which factors did measured ÷ estimated lie in the middle 80% of cases?

```
lo, hi   = 10th and 90th percentile of measured ÷ estimated, over comparable held-out points
lo, hi   = at least 1 ∓ 0.10 for TTFT, 1 ∓ 0.08 for TPS
other devices:  lo^1.5, hi^1.5
TTFT range = [ max( TTFT(N) × lo , TTFT_128 ) , TTFT(N) × hi ]
TPS range  = [ TPS(N) × lo , TPS(N) × hi ]
```

<!-- RANGE_TABLE -->

| Estimate | v1.0 | v1.1, shown in the Explorer | Errors it comes from |
| --- | --- | --- | --- |
| TTFT, MoE | ×0.90 to ×1.38 | ×0.67 to ×1.46 | a model left out |
| TTFT, dense | ×0.90 to ×1.20 | ×0.55 to ×1.75 | v1.0: length test, one dense model. v1.1: a model left out, four dense models |
| TPS, speculation on, own ratio | ×0.87 to ×1.08 | ×0.83 to ×1.08 | length test, padded prompts |
| TPS, speculation on, pooled ratio | ×0.78 to ×1.08 | ×0.76 to ×1.14 | a model left out, padded prompts |
| TPS, speculation off | ×0.92 to ×1.08 | ×0.92 to ×1.08 | length test |

<!-- /RANGE_TABLE -->

- **Which errors are comparable.** Plain TPS takes its range from the length test for every row. For TTFT and for speculative TPS with a pooled ratio, a row without long-prompt data is in the position of a model left out of the fit, so the range comes from that test. A speculative row with its own measured ratio has only the length model's error left. v1.0 had one dense model and so no such test for dense TTFT. It used the length test instead, and that range proved far too narrow for other dense models (Section 10.3).
- **The ranges are asymmetric** because the errors are.
- **The lower TTFT edge is never below the anchor.** This is a policy for matched workloads: a longer prompt is not expected to start answering sooner than a short one.
- **TPS ranges are not capped at the 128-token value.** No long-prompt cell without speculation decoded faster than its own anchor in the first batch, but the same build can measure up to about 4% faster on another day, and speculative decode can really be faster on some texts.
- **On other devices the range is widened** by the exponent 1.5, so that ×0.67 to ×1.46 becomes ×0.55 to ×1.76. That is a policy for scenarios, not a measured uncertainty. A pooled speculative ratio is not widened twice.

**What a range does not cover.** It is conditional on the anchor. The plain-decode range describes the error of adding a few milliseconds to a matched measurement, and holds nothing for a row whose engine has changed since. Counted from the published rows, only 11 of 31 plain-decode measurements fell inside v1.0's range, against 25 from same-session anchors (Section 10.2). Neither does it cover content, concurrency or another cache precision. It is a record of past errors and not a confidence interval.

### 7.6. A worked example {#worked-example}

Gemma-4-31B in NVFP4 on one DGX Spark, with the row measured in the same session as its long prompts, at 16,384 prompt tokens, in the Explorer's version:

<!-- WORKED_EXAMPLE -->

| Step | At 128 tokens | At 16,384 tokens |
| --- | ---: | ---: |
| Projections: 2 × 29.3B parameters × tokens ÷ (500 TFLOP/s × 0.179) | 84 ms | 10,698 ms |
| Attention, 10 full layers: 327,680 × tokens² ÷ (125 TFLOP/s × 0.964) | 0.0 ms | 730 ms |
| Attention, 50 layers with a 1,024-token window | 0.1 ms | 221 ms |
| Weight sweeps: 22.4 GB per chunk ÷ (273 GB/s × 0.8) | 103 ms | 206 ms |
| **Modelled prefill** | **187 ms** | **11,854 ms** |
| **TTFT** = measured 113.2 ms + (11,854.2 − 186.5) ms | 113 ms (measured) | **11,781 ms** (range 6.4 to 20.6 s) |
| Cache read added per token: 0.67 GB on full layers and 0.34 GB until the windows are full ÷ (273 GB/s × 0.862) | — | 4.29 ms |
| **TPS** = 1 ÷ (measured 87.03 ms + 4.29 ms) | 11.5 tok/s (measured) | **11.0 tok/s** (range 10.1 to 11.8) |

<!-- /WORKED_EXAMPLE -->

The measurement gave 14.7 s and 10.7 tok/s. Decode was close, because 87 of the 91 ms per token were measured to begin with. TTFT was 25% longer than estimated and inside the range, because nearly all of the 11.8 s was modelled. This model is in v1.1's fit, so the example shows the arithmetic and not the accuracy on a new model. v1.0, which was not fitted on it, gives 8.6 s (Appendix C).

### 7.7. Where the estimator gives no estimate {#applicability}

The equations divide a request's weights and cache evenly over TP, read them from the device's own memory, and pass through pipeline stages in order. Six of the 158 Explorer rows do not fit that description and show no long-prompt estimate:

| Reason | Rows |
| --- | --- |
| Part of the model is read from host memory | Qwen4-35B-A3B BF16 and Qwen3.8-Flash-Next NVFP4, both on one RTX PRO 6000 |
| Whole experts are placed on different devices (expert parallelism) | GLM-5.2 on eight Sparks with 256K context; Step-5-Preview on B300 with EP4; Step-5-Preview with DP4, whose 650 GB checkpoint cannot be four full copies on one GPU each |
| The recorded weight format contradicts the measured speed | Muse-Glimmer-30B, the published SGLang row (Section 5.2); the new BF16 row carries the estimate |

Other rows are shown with a condition attached, in the information mark beside the Explorer's estimate calculator: the weight format was assumed to be BF16 because the run did not record it; one replica of a data-parallel deployment is assumed to serve the request; lookup tables are not timed; sparse attention follows the configuration and not a kernel trace.

### 7.8. Why this kind of model {#why-grey-box}

In the terms of system identification this is a **grey-box model** ([Bohlin, 2006](https://link.springer.com/10.1007/1-84628-403-1)): its structure comes from first principles, and a few parameters are calibrated on measurements.

- **A purely analytical model** needs only datasheets and shapes, and describes what the hardware could do. With every share set to 1, keeping the measured anchor, ours was off by a factor of about five on the first batch and 2.4 on the second (Sections 9.8 and 10.5).
- **An operator-level simulator** uses finer-grained timing data from profiling the target. [Vidur](https://arxiv.org/abs/2405.05465) profiles each operator and replays a full scheduler, with latency errors under 9% in its own evaluation. [AIConfigurator](https://arxiv.org/abs/2601.06288) combines analytical structure with a database of measured operators. Both need each target device profiled.
- **A regression on the measurements alone** gives no reason to expect its slope on another model. The simplest one, a fixed time per prompt token, is among our baselines, and on TTFT it did as well as the estimator.

Between these lie other analytical frameworks. [GenZ](https://arxiv.org/abs/2406.01698) models inference platforms and is validated against hardware; [LIFE](https://arxiv.org/abs/2508.00904) forecasts from hardware specifications. Combining analytical structure with measured machine parameters is long-standing practice in performance engineering ([Hoefler et al., 2011](https://doi.org/10.1145/2063348.2063356); [Treibig and Hager](https://arxiv.org/abs/0905.0792)). Treating the residual of a calibration as model discrepancy is standard in the calibration of computer models ([Kennedy and O'Hagan, 2001](https://doi.org/10.1111/1467-9868.00294)). Our error ranges play that role.

**What is borrowed and what is ours.** The mechanisms and counting formulas are established. The anchor difference, the classes of shares, the choice of reference build, the pooled speculative correction and the range policy are choices of this study.

**What a good fit would show.** Only that the totals agree. Kernels and schedulers are moving targets: iteration-level batching ([Orca](https://www.usenix.org/conference/osdi22/presentation/yu)), paged caches ([PagedAttention](https://arxiv.org/abs/2309.06180)), prefix sharing ([SGLang](https://arxiv.org/abs/2312.07104)) and attention kernels ([FlashAttention-2](https://arxiv.org/abs/2307.08691), [FlashAttention-3](https://arxiv.org/abs/2407.08608), [FlashInfer](https://arxiv.org/abs/2501.01005)) all change the shares fitted here.

### 7.9. External sources, and how much each counts {#sources}

| Source | What it provides | How it counts |
| --- | --- | --- |
| Device datasheets | memory, bandwidth, peaks | fixed inputs |
| Model configurations and checkpoint listings, at pinned revisions | shapes, cache geometry, sizes | fixed inputs (Appendix A) |
| Our DGX Spark measurements | long-prompt TTFT and decode, counters | fit and evaluation (Sections 8–11) |
| [SemiAnalysis InferenceX](https://github.com/SemiAnalysisAI/InferenceX), through [NVIDIA's performance feed](https://developer.nvidia.com/search-data/nv_inference_benchmark.json) | TTFT at 8K tokens on B300 and RTX PRO 6000 | a comparison of prefill on other devices (Section 13.1) |
| [llama.cpp DGX Spark benchmarks](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) | decode at 0–32K context on the same chip | a check of the cache-read share with another engine (Section 9.2) |
| [NVIDIA SPEED-Bench](https://huggingface.co/datasets/nvidia/SPEED-Bench) | long real documents ([paper](https://arxiv.org/abs/2604.09557)) | source of the document prompts (Section 8.2) |
| [TensorRT Edge-LLM benchmarks](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html) | component timings on Spark and Thor | context |

Only the datasheets, the model files and our own measurements enter an estimate numerically.

---

## Part II — What the Measurements Establish {#part-evidence}

---

## 8. Measurement Method and Data {#measurements}

### 8.1. Two batches {#timeline}

| | First batch | Second batch |
| --- | --- | --- |
| Measured | 1–7 December 2026 | 9–15 December 2026; one configuration on 30 November |
| Configurations | ten, of six models, one of them dense | ten, of nine other models, three of them dense |
| Prompts | padded, technical documents, code | padded; one technical document of about 16K–18K tokens per configuration except T9 |
| What it is for | building the estimator and fitting v1.0 | testing v1.0 on models it was not fitted on, then fitting v1.1 together with the first batch |

### 8.2. How every measurement was made {#measurement-method}

All measurements used the open-source [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) against the engine's OpenAI-compatible endpoint. Token counts are the engine's own.

**Explorer rows, the anchors.** A closed loop at 1, 2, 4, 8, 16, 32 and 64 users in the standard sweep, ten rounds per level, short prompts on the tool's 100 topics, 128-token answers.

**Long-prompt cells.** One user, two or three requests per cell, means reported. A cell that measures only TTFT asks for 16 tokens; a cell that measures decode asks for 256. There are three kinds of prompt:

- **Padded prompts.** One of the tool's 100 questions, then the line "Background notes (for reference only):", then the tool's questions in random order until the target length is reached. The questions total about 7K tokens, so longer prompts repeat them in a new order. The model answers the first question. This is the reference workload of every estimate: the benchmark's own content made longer, not natural text.
- **Technical documents.** In the first batch at several lengths; in the second, one of about 16K–18K tokens per configuration except T9. Long texts from [SPEED-Bench](https://huggingface.co/datasets/nvidia/SPEED-Bench)'s long-input sets and from public-domain books, with a request to summarise section by section and keep every reported number.
- **Code** (first batch only). A completion in the middle of a source file, at about 1K tokens.

**Keeping the prefix cache out.** Prefix caching stays on, as in serving. Every long-prompt request begins with a tag unique to it, and the padding is drawn anew, so no request shares more than the chat template's opening tokens with an earlier one. The engines' cache and speculation counters are read before and after every cell.

### 8.3. The first batch {#spark-campaign}

The configurations are recent Explorer rows relaunched with their published recipes, plus two newer builds of the dense model and one model revision without a matching row. They were chosen to span the attention designs of 2026, not to cover many models of one kind:

| Configuration | Kind | Attention | Anchor |
| --- | --- | --- | --- |
| Qwen3.8-27B NVFP4, 1× Spark, SGLang, DFlash2 | dense | hybrid linear, 1 in 4 layers full | Explorer row |
| Qwen3.8-27B NVFP4, 1× Spark, vLLM v0.32 | dense | hybrid linear | Explorer row |
| Qwen3.8-27B NVFP4 and FP8, 1× Spark, vLLM v0.34 | dense | hybrid linear | their own 128-token cells |
| Qwen3.8-Flash-Next NVFP4, 1× Spark, SGLang, MTP | MoE | linear, sparse with index | Explorer row |
| Inkling-2-Mini MXFP8, 1× Spark, vLLM, DSpark | MoE | sliding window, some full | Explorer row |
| MiMo-V2.6-Flash-RL FP4, 2× Spark TP2, vLLM, DFlash | MoE | sliding window, some full | Explorer row measured with the first batch |
| MiMo-V2.6-Flash-RL FP4, 4× Spark TP4, vLLM, DFlash | MoE | sliding window, some full | Explorer row measured with the first batch |
| MiniMax-M3.1-Flash NVFP4, 4× Spark TP4, vLLM, DSpark | MoE | sparse with index | Explorer row |
| DeepSeek-V4.1-Flash-1017 FP8, 4× Spark TP4, vLLM, DSpark | MoE | compressed and sparse | none; enters only through differences between its own cells |

The Explorer rows used as anchors were measured with the same recipes between about a week and four months before the long cells. The two MiMo configurations are anchored on 128/128 runs of the first batch itself, which are Explorer rows of their own.

The draft methods (DFlash, DSpark, MTP) are described in Section 9.3. The settings of each run, from its launch record:

<!-- SOFTWARE_TABLE -->

| Configuration | Engine | KV cache | Prefill chunk (tokens) | Memory fraction | Speculation |
| --- | --- | --- | ---: | ---: | --- |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | SGLang development build | FP8 | 8,192 | 0.5 | DFlash2, 8 drafted |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | SGLang development build | BF16 (auto) | 4,096 | 0.85 | MTP, 3 drafted |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | vLLM development build | FP8 | 8,192 | 0.8 | DSpark, 7 drafted |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | vLLM development build | FP8 | default | 0.85 | DFlash, 7 drafted |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | vLLM development build | FP8 | default | 0.78 | DFlash, 7 drafted |
| Inkling-2-Mini MXFP8, vLLM, DSpark | vLLM development build | BF16 (auto) | default | 0.75 | DSpark, 7 drafted |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | vLLM development build | BF16 (auto) | 8,192 | 0.8 | DSpark, 5 drafted |
| Qwen3.8-27B NVFP4, vLLM v0.32 | vLLM 0.32.0 | BF16 (auto) | default | 0.7 | none |
| Qwen3.8-27B NVFP4, vLLM v0.34 | vLLM 0.34.0 | BF16 (auto) | 8,192 | 0.5 | none |
| Qwen3.8-27B FP8, vLLM v0.34 | vLLM 0.34.0 | BF16 (auto) | 8,192 | 0.5 | none |

<!-- /SOFTWARE_TABLE -->

"Auto" is the model's activation type, BF16, which doubles the cache bytes read per step. "Default" means the run set no prefill budget and the engine's own was not logged; the estimator assumes 8,192 tokens there. On MiMo at TP4 one of the four Sparks ran a different build of the same engine image in every session.

**What was tested.** Each test varies something the 128/128 protocol holds fixed:

| Test | Settings | What it is used for |
| --- | --- | --- |
| Prefill ladder | one user; 1K to 64K tokens; 16-token answers | the prefill shares |
| Decode at depth | one user at 1K and 32K; 256-token answers; speculation off | the cache-read shares |
| Speculation on and off | a relaunch with the draft removed | the net benefit of the draft |
| Acceptance ladder | speculation on; 1K to 64K; counters read | tokens emitted per cycle |
| Prompt kinds at ~1K | padded, documents, code | how much the ratio depends on content |
| TP2 against TP4 | one model and recipe on two and four Sparks | net scaling |
| Arrivals together | four users × 16K; eight users × 8K | interference; not used by the estimator |
| Anchor checks | 128-token cells with a unique prefix; the Explorer protocol at one and eight users | how the long cells relate to the rows |

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-coverage.svg' | relative_url }}" alt="A grid of ten configurations by twelve prompt-length columns, showing for each cell whether it was measured with speculation on, off or both, excluded with a recorded cause, or has no result" width="820"/></p>
<sub><i>Figure 14: What the first batch measured, by configuration, prompt kind and length.</i></sub>

**Cache hits.** The counters show 3% of prompt tokens served from cache over all cells, and 0–27% in single cells. They include unmeasured probe requests, so they cannot be assigned to individual measured requests. Nine cells of an acceptance ladder from 2 December had 6–27%; their counters are used and their timings are not. On MiMo at TP4 at 16K, the acceptance cell with 27% of hits took 5.39 s to its first token, and the retained prefill cell of the same day, with 7%, took 5.36 s.

**A memory guard.** Early cells with eight users at 32K tokens needed only about 2 GB of a cache pool of 1.2 million tokens, and still exhausted the host's memory until the Spark stopped responding. The harness now reads the engine's pool and the free host memory, skips multi-user long cells below 14 GiB free and stops a cell below 6 GiB. Plain vLLM builds of Qwen3.8-27B also left a Spark unresponsive three times at 32K–64K tokens, without an error in the logs, so no 64K padded cell exists for them.

**An audit of slow results.** A slow measurement lowers a share and makes every estimate built on it pessimistic. The fitting tool therefore flags anything more than 10% slower than its class, than the fastest build of its model, than the rest of its own configuration, or than its own short-prompt decode plus the modelled cache read. The threshold lies above the usual spread within a session and below the spread between sessions. Each flag needs a recorded cause and action. A flag is not an exclusion: deleting only slow points would bias the estimates the other way. Four cells were excluded because their TTFT came from the first requests after a launch (two of Inkling-2-Mini at 1K, two of Qwen3.8-Flash-Next without speculation at 1K and 4K). Section 9.7 shows how the scores change when slow first requests are removed throughout.

### 8.4. How much the measurements vary {#variation}

Each cell holds two or three requests. The table gives the spread between the fastest and the slowest:

<!-- SPREAD_TABLE -->

| Configuration | Cells | Requests per cell | TTFT max ÷ min, padded (median) | TTFT max ÷ min, documents and code (median) | ITL max ÷ min (median) | Widest TTFT cell |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 19 | 2–3 | ×1.02 | ×1.20 | ×1.22 | ×1.41 (real document, 1,008 tokens, speculation on) |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 25 | 2–3 | ×1.06 | ×1.14 | ×1.11 | ×10.93 (padded, 4,030 tokens, speculation off; TTFT excluded from fit and validation) |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 10 | 2 | ×1.02 | — | ×1.08 | ×1.50 (padded, 1,014 tokens, speculation off) |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 23 | 2–3 | ×1.02 | ×1.19 | ×1.27 | ×1.74 (padded, 994 tokens, speculation off) |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 21 | 2–3 | ×1.02 | ×1.22 | ×1.30 | ×2.19 (real document, 941 tokens, speculation on) |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 7 | 2 | ×1.03 | — | ×1.05 | ×2.44 (padded, 1,016 tokens, speculation off; TTFT excluded from fit and validation) |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | 7 | 2–3 | ×1.02 | ×1.24 | ×1.05 | ×1.95 (real document, 909 tokens, speculation on) |
| Qwen3.8-27B NVFP4, vLLM v0.32 | 7 | 3 | ×1.01 | ×1.13 | ×1.00 | ×1.37 (real document, 3,826 tokens, speculation off) |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 10 | 3 | ×1.02 | ×1.14 | ×1.00 | ×1.32 (real document, 33,683 tokens, speculation off) |
| Qwen3.8-27B FP8, vLLM v0.34 | 8 | 3 | ×1.02 | ×1.15 | ×1.00 | ×1.28 (real document, 33,684 tokens, speculation off) |
| **All** | | | **×1.02** | **×1.15** | | |

<!-- /SPREAD_TABLE -->

Some configurations were also measured in more than one session. A repeat counts as one only with the same checkpoint, the same container image and the same launch and device settings. Another image, engine version, power mode or clock limit is another configuration, and its effect is not measurement variation. From these repeats:

| Quantity | Within a cell | Between sessions | Smallest difference we read |
| --- | --- | --- | --- |
| TTFT, padded prompts of 4K tokens or more | about 1% | under 5% in most repeats; one launch 12–14% slower | about 5% |
| TTFT, 1K and 128-token prompts | 2–6% | about 2% for the 128-token cells | about 15% |
| Plain decode, time per token | 0.2% | up to 4% between days | about 4% |
| Speculative decode, time per token | 12% padded, 21% documents | 1–16% | about 20% |

Three mechanisms explain most of it:

- **Clock and power.** Within fixed settings, the driver moves the GPU clock with load, temperature and power. A DGX Spark at default settings runs between about 0.6 and 3.0 GHz, and its counters show it at the power cap for much of the time under heavy load ([NVML clock event reasons](https://docs.nvidia.com/deploy/nvml-api/group__nvmlClocksEventReasons.html)). [Jetson Thor](https://docs.nvidia.com/jetson/archives/r39.2.1/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonThor.html) behaves the same way within its power mode. NVIDIA's [measurement guidelines](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_performance_measurement_methodology_guidelines.html) note that default power settings vary more than locked clocks. This affects prefill much more than decode.
- **Warm-up.** 13 of the 137 cells, 12 of them on MoE models, contain one request 1.2 to 11 times slower than the others. Such cells are almost always the first after a launch.
- **Content.** Speculative decode varies with the text generated.

Between sessions, three cases exceeded 5%. Qwen3.8-27B on SGLang took 10.2 s and 54.2 s at 16K and 64K in the first session, and 9.0 s and 48.3 s in the second. Qwen3.8-Flash-Next, which keeps a 47.7 GiB embedding table on disk, had two slow requests of three in one 4K cell. MiMo at TP4 took 1.68 s and 1.46 s at 4K.

For long-prompt TTFT, the estimator's errors are several times larger than this variation. For plain decode they are about the same size, and much of the speculative range is the noise of two or three requests. The ranges contain this variation once and are not widened for it. The paper draws no conclusion from a difference below the last column of the table, in the spirit of [Kalibera and Jones](https://doi.org/10.1145/2464157.2464160) and [Hoefler and Belli](https://doi.org/10.1145/2807591.2807644).

### 8.5. What an anchor was measured under {#matched-anchors}

A row's 128-token TTFT can include prompts partly served from the prefix cache, and its prompts are shorter than their name. A 128-token cell with a unique prefix, measured with the same build in the same session as the long cells, shows the difference:

<!-- BRIDGE_TABLE -->

| Configuration | Published row | Explorer protocol, with the first batch | Unique-prefix 128-token cell | Unique-prefix ÷ anchor |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 302 ms | — | 334 ms | ×1.11 |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 378 ms | 386 ms | 499 ms | ×1.29 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 303 ms | 265 ms | 407 ms | ×1.54 |
| Qwen3.8-27B NVFP4, vLLM v0.32 | 155 ms | — | 178 ms | ×1.15 |

<!-- /BRIDGE_TABLE -->

The unique-prefix cells took 11–54% longer, while on MiMo the Explorer's own protocol, run again, came within 13% of the published rows. Prompt length explains most of the gap on single Sparks: the protocol's prompts counted 61–74 tokens and the unique-prefix ones 133–140. On MiMo a larger part remains, which cache reuse may explain.

The estimator takes each anchor as measured and treats it as 128 tokens. At the fitted prefill rates the missing 60 tokens are worth about 15–30 ms. Section 9.9 repeats the TTFT scores with the unique-prefix cells as anchors.

### 8.6. The second batch {#test-set}

The models were chosen by three rules: none of them is in the first batch; a published DGX Spark row exists for each; and together they cover what the method claims, preferring newer models.

| | Explorer row it corresponds to | What it covers |
| --- | --- | --- |
| T1 | Gemma-4-31B NVFP4, 1× Spark, vLLM | dense, sliding window of 1,024 |
| T2 | Qwen3-4B NVFP4, 1× Spark, vLLM | dense, full attention only |
| T3 | Muse-Glimmer-30B, 1× Spark, SGLang | dense, sliding window of 2,048, BF16 |
| T4 | Gemma-4-26B, 1× Spark, vLLM, MTP | MoE, sliding window of 1,024, FP16, speculative |
| T5 | Qwen3.6-35B-A3B FP8, 1× Spark, vLLM, MTP | MoE, linear hybrid, speculative |
| T6 | gpt-oss-120b MXFP4, 1× Spark, vLLM | MoE, sliding window of 128 |
| T7 | Gemma-4-31B NVFP4, 2× Spark TP2, vLLM | T1's model on two Sparks |
| T8 | Qwen3.5-397B-A17B INT4, 4× Spark TP4, vLLM | MoE, linear hybrid, four Sparks |
| T9 | GLM-5.3-Flash FP8, 4× Spark TP4, SGLang, DFlash2 | MoE, linear and sparse with index, speculative |
| T10 | Qwen3-Coder-30B-A3B NVFP4, 1× Spark, vLLM | MoE, full attention only |

T1 and T7 are one model and count as one in every per-model figure. The set shows how the method transfers across this selection. It does not isolate the effect of a single feature, since engine, format and attention vary together.

**One session per configuration,** with an FP8 cache and 8,192-token chunks, the Explorer's defaults:

- **The anchor:** the Explorer protocol, one-user mean. Each of these runs is now an Explorer row.
- **A bridge:** a 128-token prompt with a unique prefix.
- **Padded cells** at nominal 1K, 4K, 16K and 32K tokens, and 64K for MoE models, with three requests each and exactly 256 output tokens. Dense models stop at 32K because dense 64K prefill had frozen Sparks in the first batch, so the dense models of this batch have no measurement beyond 32K.
- **One technical document** of about 16K–18K tokens, for every configuration except T9.
- **For T4 and T5,** a relaunch without speculation and a repeat of the 1K, 16K, 32K and 64K cells.

T9 was measured on 30 November at 1K, 8K and 32K tokens with 1,024-token answers; its estimates use that answer length.

| | Engine | Memory fraction | Speculation | Checkpoint revision |
| --- | --- | ---: | --- | --- |
| T1 | vLLM, community nightly build 0.30.1rc1 | 0.5 | none | `254f13461ffb` |
| T2 | vLLM 0.34.0 | 0.4 | none | `7009563e02c4` |
| T3 | SGLang 0.5.20 | 0.5 | none | `1297fd7dfeac` |
| T4 | vLLM 0.34.0 | 0.6 | MTP, 3 tokens | `4d7ae4984b7d` |
| T5 | vLLM 0.22.1 | 0.4 | MTP, 3 tokens | `c653bba46dfa` |
| T6 | vLLM 0.34.0 | 0.7 | none | `b5c939de8f75` |
| T7 | vLLM, community nightly build 0.30.1rc1, TP2 | 0.5 | none | `254f13461ffb` |
| T8 | vLLM 0.34.0, TP4 through a 200G switch | 0.8 | none | `5d1728a2094d` |
| T9 | SGLang, TP4; build not recorded | not recorded | DFlash2, 7 tokens | `eb9eb208eb0d` |
| T10 | vLLM 0.34.0 | 0.6 | none | `c24333e4f026` |

**What to know about these measurements:**

- **All run at normal speed.** After recovering from a freeze, some Sparks ran two to three times slower than normal without reporting an error. Five configurations measured in that state were measured again in full on Sparks whose compute and memory speed were checked first, and only those runs are used.
- **No prompt comes from the prefix cache.** The current version of the tool starts every prompt with a unique tag. The anchors count 86–140 prompt tokens.
- **No cell was excluded.** An error, a short answer, a node failure or more than 5% of cached prompt tokens would have been a reason.

---

## 9. The First Batch: Behaviour, and How v1.0 Scores on It {#first-batch}

Sections 9.1 to 9.5 report what the first batch measured. Sections 9.6 to 9.9 report how v1.0, which was built on it, scores when parts of it are held back.

### 9.1. Prefill {#measured-prefill}

TTFT by prompt length, means of the repeats with the row's speculation setting:

<!-- PREFILL_TABLE -->

| Configuration | 128 (anchor) | 1K | 4K | 16K | 32K | 64K | Anchor share of TTFT at 4K |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2, speculation on | 0.23 s | 0.50 s | 1.88 s | 9.57 s | 22.80 s | 51.23 s | 12% |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP, speculation on | 0.30 s | 0.66 s | 2.27 s | 7.18 s | 14.69 s | 29.21 s | 13% |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark, speculation on | 0.49 s | 0.62 s | 1.69 s | 7.08 s | 13.59 s | 27.85 s | 29% |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash, speculation on | 0.39 s | 0.74 s | 2.42 s | 10.39 s | 22.64 s | 54.00 s | 16% |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash, speculation on | 0.26 s | 0.48 s | 1.57 s | 5.48 s | 11.40 s | 26.40 s | 17% |
| Inkling-2-Mini MXFP8, vLLM, DSpark, speculation on | 0.36 s | — | 2.68 s | 5.79 s | 12.32 s | 26.53 s | 13% |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 0.12 s | 0.32 s | 1.29 s | 5.79 s | 13.39 s | — | 10% |
| Qwen3.8-27B FP8, vLLM v0.34 | 0.17 s | 0.48 s | 1.83 s | 7.96 s | — | — | 9% |

<!-- /PREFILL_TABLE -->

- **From 4K tokens, TTFT grows broadly in proportion to length.**
- **The dense 27B bends upward,** as its full-attention layers add their quadratic term. On the SGLang build, each extra prompt token cost 0.30 ms between 128 and 1K tokens, 0.45 ms between 1K and 4K, 0.63 ms between 4K and 16K, 0.81 ms between 16K and 32K and 0.87 ms between 32K and 64K.
- **MiniMax-M3.1-Flash and Qwen3.8-Flash-Next stay nearly straight,** at about 0.40–0.46 ms per prompt token from 4K to 64K. The MiMo builds and Inkling-2-Mini, which keep some full-attention layers beside their windowed ones, bend upward as well.
- **Neither shortcut from 128 tokens works.** For the dense 27B at 4K, scaling the 128-token TTFT with length predicts 7.4 s, four times too long; keeping it flat predicts 0.23 s, eight times too short.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-ttft-vs-length.svg' | relative_url }}" alt="Ten log-log panels of TTFT against prompt length from 128 to about 74K tokens; TTFT rises over each configuration's measured lengths, and the configurations measured at 64K take between about 25 and 60 seconds there" width="820"/></p>
<sub><i>Figure 15: Measured one-user TTFT against prompt length on DGX Spark, one panel per configuration. Filled marks are padded prompts, hollow marks documents and code; blue is speculation off, orange on; grey marks are the other configurations.</i></sub>

**The reference build for dense prefill.** The plain vLLM v0.34 build of Qwen3.8-27B prefills 1.46–1.70 times faster than the speculative SGLang build: 13.4 s against 22.8 s at 32K. The two serve different NVFP4 checkpoints (26.4 and 21.9 GB), so the gap mixes engine, speculation and checkpoint. The lead holds on documents up to the longest prompt:

| Build | 17,854 tokens | 36,889 tokens | 74,520 tokens |
| --- | --- | --- | --- |
| NVFP4, vLLM v0.34 | 6.42 s | 15.4 s | 39.1 s |
| FP8, vLLM v0.34 | 8.61 s | 19.8 s | 48.3 s |
| NVFP4, SGLang, DFlash2 | 9.63 s | 22.7 s | 57.0 s |

The two vLLM builds also separate the weight formats. With the whole increment from 1K to 4K charged to the matrix multiplies, FP8 reached about 44% of the FP8 peak and NVFP4 about 30% of the FP4 peak. The estimator therefore carries two dense shares.

**Speculation changes prefill inconsistently.** TTFT with speculation on ÷ off, at matching lengths:

<!-- SPEC_PREFILL_TABLE -->

| Configuration | 1K | 4K | 16K | 32K | 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | ×1.14 | ×1.03 | ×1.07 | ×1.16 | ×1.07 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | — | — | ×0.97 | ×0.88 | ×1.03 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | ×0.85 | — | — | ×0.94 | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | ×0.94 | ×0.99 | ×1.40 | ×1.36 | ×1.32 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | — | ×1.15 | ×1.10 | — | ×0.95 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | — | — | — | ×0.97 | — |

<!-- /SPEC_PREFILL_TABLE -->

On MiMo at TP2 it is 32–40% higher from 16K tokens, and on Qwen3.8-27B up to 16%, consistent with the draft's own prefill. The ratios below 1 reflect variation between requests, mostly in the cells without speculation. Because the effect is not consistent it is not modelled: each estimate keeps its row's speculation setting, and TTFT is scored only on cells with that setting.

### 9.2. Decode at depth {#decode-at-depth}

One user decoded 256 tokens after a prompt of about 1K and one of about 32K tokens, with speculation off. For two vLLM builds the long prompt is a 36,889-token document, and for v0.32 the short one is 958 tokens of code:

<!-- DECODE_DEPTH_TABLE -->

| Configuration | KV cache (as run) | ITL near 1K, speculation off | ITL near 32K, speculation off | Change | Modelled KV-read increase |
| --- | --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | FP8 | 89.8 ms | 94.3 ms | +5.0% | +4.3 ms |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | BF16 | 59.0 ms | 59.7 ms | +1.2% | +0.4 ms |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | FP8 | 33.3 ms | 35.8 ms | +7.5% | +2.4 ms |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | FP8 | 37.7 ms | 38.8 ms | +2.9% | +1.7 ms |
| Inkling-2-Mini MXFP8, vLLM, DSpark | BF16 | 25.4 ms | 29.5 ms | +16.1% | +4.9 ms |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | BF16 | 65.0 ms | 64.9 ms | −0.2% | +0.5 ms |
| Qwen3.8-27B NVFP4, vLLM v0.32 | BF16 | 106.1 ms | 111.9 ms | +5.5% | +9.7 ms |
| Qwen3.8-27B NVFP4, vLLM v0.34 | BF16 | 79.2 ms | 88.7 ms | +12.0% | +8.6 ms |
| Qwen3.8-27B FP8, vLLM v0.34 | BF16 | 124.6 ms | 135.5 ms | +8.7% | +9.7 ms |

<!-- /DECODE_DEPTH_TABLE -->

- **Models that read a small index barely slow down** (Qwen3.8-Flash-Next, DeepSeek-V4.1-Flash), as their geometry predicts.
- **Dense slowdowns follow the cache precision.** The three vLLM builds with a BF16 cache slowed by 5.8–10.9 ms, the SGLang build with an FP8 cache by 4.5 ms. Counted with the bytes each run really read, the three builds with consistent pairs imply similar shares of the bandwidth, 0.79–0.85.
- **One pair spans two sessions.** The v0.32 cells were measured on 3 and 7 December, between which the same build's 128-token step fell by 3.9 ms. As measured, the pair slowed less than the full datasheet bandwidth allows; corrected for that offset it gives 0.89. This is one reason the fit takes a median: over all 15 dense pairs it is 89% of datasheet bandwidth.
- **MoE decode slowed more than its cache bytes explain.** Over the pairs the fit uses, these MoE models slowed 2.2–2.7 times as much as reading their bytes at full bandwidth would take, a median share of 39%. With the models of the second batch the share becomes 82%, so the low value belonged to these models and not to MoE in general.

**Another engine as a check.** llama.cpp's [published table](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) has gpt-oss-120b at 58.7 tok/s with an empty context and 42.8 tok/s at 32K on the same chip, 6.3 ms more per token. With its default 16-bit cache that corresponds to a share of about 0.70, between the two values fitted here for MoE models, 0.39 in v1.0 and 0.82 in v1.1. Another engine has other attention kernels, so this bounds how far the share carries and does not confirm it.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-decode-vs-context.svg' | relative_url }}" alt="Ten panels of percentage change in time per token against context; most stay within 10% up to 64K, the dense Qwen3.8-27B builds with a 16-bit cache rise about 16–27% on 74K-token documents" width="820"/></p>
<sub><i>Figure 16: Measured change in decode time per token with speculation off, against context, relative to each configuration's shortest-context cell.</i></sub>

### 9.3. Speculative decoding {#measured-speculation}

**On against off at 1K tokens,** from paired runs with the draft on and off. Tokens per cycle are engine-counter means, for Qwen3.8-Flash-Next from the engine's log, and the speed-up is the ratio of the two ITLs:

<!-- SPEC_ONOFF_TABLE -->

| Configuration | Tokens per step | ITL, speculation off | ITL, speculation on | Speed-up |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 4.22 | 89.8 ms | 29.2 ms | 3.08× |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 2.46 | 25.4 ms | 22.6 ms | 1.12× |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 2.45 | 59.0 ms | 38.5 ms | 1.53× |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 2.30 | 33.3 ms | 33.8 ms | 0.99× |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 2.06 | 37.7 ms | 44.3 ms | 0.85× |

<!-- /SPEC_ONOFF_TABLE -->

- **The dense model gains three times.** It emits 4.22 tokens per cycle, and a cycle takes 1.37 times as long as a plain step.
- **The MoE models gain less, and two not at all.** Qwen3.8-Flash-Next gains 53% with three drafted tokens and Inkling-2-Mini 12%; MiniMax and MiMo at TP2 reach 0.99× and 0.85×. A cycle checks the drafted positions together and reads the union of their experts: for seven drafts plus one position, with uniform routing, that is about 28 of 128 experts per layer instead of 4 on MiniMax, and 57 of 256 instead of 8 on MiMo. [Cascade](https://arxiv.org/abs/2506.20675) measured MoE verification at 2–3 times a normal step.

The drafts are DFlash and DFlash2, which propose a block of tokens with a small diffusion model ([DFlash](https://arxiv.org/abs/2602.06036)); [DSpark](https://arxiv.org/abs/2607.05147), which extends it with confidence scheduling; and multi-token-prediction heads (MTP), introduced in [DeepSeek-V3](https://arxiv.org/abs/2412.19437).

**Tokens per cycle do not fall steadily with length:**

<!-- TOKENS_PER_STEP_TABLE -->

| Configuration | 1K | 4K | 16K | 32K | 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 4.22 | 4.02 | 3.92 | 3.58 | 4.02 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 2.45 | 2.48 | 2.52 | 2.55 | 2.52 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 2.30 | 2.16 | 2.48 | 2.19 | 2.53 |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 2.06 | 2.09 | 2.57 | 2.27 | 2.56 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 2.39 | 2.16 | 2.73 | 2.16 | 2.58 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 2.46 | — | — | 2.87 | — |

<!-- /TOKENS_PER_STEP_TABLE -->

They describe the sampled prompts. [SPEED-Bench, Appendix H](https://arxiv.org/html/2604.09557v2#A8) reports an EAGLE-3 drafter for a Llama 70B model that falls from 2.93 to 1.19 tokens per cycle between 1K and 8K on one workload; these did not.

**Time per token at about 1K tokens, relative to the 128-token row.** This is the ratio r of Section 5.8, by kind of prompt:

<!-- SPEC_RATIO_TABLE -->

| Configuration | Benchmark prompts made longer | Technical documents | Code |
| --- | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 1.52 | 1.69 | 1.98 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 1.16 | 1.31 | 1.63 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 1.18 | — | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 1.22 | 0.79 | 0.96 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 1.35 | 1.00 | 1.30 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 1.08 | — | — |
| **Median** | **1.20** | **1.16** | **1.46** |

<!-- /SPEC_RATIO_TABLE -->

Every configuration decoded more slowly on padded prompts than in its row. Documents went either way: MiMo on two Sparks decoded them 27% faster than its row, plausibly because the requested summary copies from the text, while Qwen3.8-27B took 69% more time per token. A median of such ratios describes no model, so the Explorer shows a document figure only for configurations measured with documents.

What remains at longer prompts, once the modelled cache growth is removed, is small. These factors are runtime residuals and not acceptance rates:

<!-- SPEC_RESIDUAL_TABLE -->

| Prompt bucket | Runtime residual factor ρ(N) |
| --- | ---: |
| 1,024 | 1.000 |
| 4,096 | 0.998 |
| 16,384 | 0.963 |
| 32,768 | 0.955 |
| 65,536 | 0.974 |

<!-- /SPEC_RESIDUAL_TABLE -->

Two observations on documents at length. With speculation on, the dense 27B stayed between 26 and 31 tok/s from 1K to 74K tokens, and its TTFT stayed within about 11% of padded prompts of the same nominal length. On Qwen3.8-Flash-Next documents took 43–55% longer to prefill than padded prompts of the same nominal length from 4K to 64K (without the slow 4K cell of Section 8.4), and twice as long in one repeat at 16K, although they were only 6–14% longer; real text probably touches many more rows of its on-disk embedding table.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-spec-ratio.svg' | relative_url }}" alt="Six panels of the speculative time-per-token ratio against prompt length; padded prompts sit 1.1 to 1.8 times the anchor, MiMo's documents near or below 1 at about 1K tokens and up to about 1.55 at longer lengths, and Qwen3.8-27B with SGLang well above 1" width="820"/></p>
<sub><i>Figure 17: Measured decode time per token with speculation on ÷ the row's value at 128 tokens, against prompt length. Padded prompts filled, documents and code hollow; the band marks a factor of 1.2.</i></sub>

### 9.4. Two Sparks against four {#measured-tp}

| MiMo-V2.6-Flash-RL, one user, speculation on | 2× Spark TP2 | 4× Spark TP4 | Speed-up |
| --- | --- | --- | --- |
| TTFT at 4K | 2.42 s | 1.57 s | 1.54× |
| TTFT at 16K | 10.39 s | 5.48 s | 1.90× |
| TTFT at 64K | 54.00 s | 26.40 s | 2.05× |
| Decode at 1K | 22.6 tok/s | 37.5 tok/s | 1.66× |
| Decode at 128 tokens (published Explorer rows) | 30.8 tok/s | 47.9 tok/s | 1.55× |

Long-prompt TTFT comes close to halving, as Figure 7 shows for traffic hidden under arithmetic. Decode gains less, because every token still pays the network's latency on each layer. The pair measures net scaling: arithmetic, kernels and communication all change together.

### 9.5. Arrivals together {#measured-arrivals}

| Configuration | One user | Four users × 16K, arriving together | Eight users × 8K |
| --- | --- | --- | --- |
| Qwen3.8-27B, 1× Spark, SGLang | TTFT 9.57 s at 16K; ITL 29.2 ms at 1K | TTFT 29.0 s; ITL 62.0 ms | TTFT 28.2 s; ITL 86.4 ms (without speculation: 20.5 s, 149 ms) |
| Qwen3.8-Flash-Next, 1× Spark | TTFT 7.18 s; ITL 38.5 ms | TTFT 18.8 s; ITL 100 ms | TTFT 20.8 s; ITL 124 ms |
| MiMo-V2.6-Flash-RL, 4× Spark TP4 | TTFT 5.48 s; ITL 26.7 ms | TTFT 13.7 s; ITL 68.8 ms | TTFT 12.2 s; ITL 92.1 ms |
| Inkling-2-Mini, 1× Spark | TTFT 5.79 s; ITL 22.6 ms | TTFT 15.3 s; ITL 54.8 ms | TTFT 14.7 s; ITL 84.4 ms |

Four 16K prompts arriving together waited 2.5–3.0 times as long for their first token as one alone, because a single prefill already fills the compute. Once all were decoding, each ran at 0.39–0.47 of its one-user speed. The one-user ITLs were measured at 1K tokens, so these last ratios combine load and context.

### 9.6. Two tests, one metric {#scoring}

Two tests hold cells out of the fit and then estimate them:

- **Length.** Every fitted value comes from prompts of at most 18K tokens, and prompts of nominally 32K and above (30,000 tokens or more) are predicted. This asks whether a configuration's own shorter prompts carry to longer ones.
- **Whole-model transfer, or leave-one-out.** One model at a time is left out with all its builds, sizes, ratios and counters, the rest is refitted, and every cell of about 1K tokens and up (900 or more) is predicted from the 128-token anchor alone. This is the situation of almost every Explorer row.

The anchor is the configuration's Explorer row or, for a build the row was not measured with, that build's own 128-token cell. Plain decode on a configuration whose row was measured with speculation starts from its own cell without speculation near 1K, for the estimate and for the baselines alike.

The error of a point is the factor between measured and estimated, the same in either direction. **Within ×1.2** means between 1/1.2 and 1.2 times the estimate. It is a reporting convention and not a target. One model (MiMo, at two sizes) supplies about half of the transfer cells, so a mean over models stands beside the share over points.

The held-out cells are not in the fit, but the equations, thresholds and rules were chosen with the whole batch in view, which tends to make such scores optimistic ([Varma and Simon, 2006](https://doi.org/10.1186/1471-2105-7-91)). Section 10 tests v1.0 on other models. Its scores differ from these for more than one reason, because the models and configurations differ as well.

### 9.7. Scores on the first batch {#validation}

<!-- RESULTS_TABLE -->

| Test | Metric | Points | Models | Within ×1.2 | Mean over models | Median error | Middle 80% of measured ÷ predicted |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Length (32K–74K from ≤18K) | TTFT | 23 | 5 | 65% | 63% | ×1.13 | ×0.94 to ×1.27 |
| Length | TPS, speculation off | 14 | 5 | 100% | 100% | ×1.01 | ×0.96 to ×1.00 |
| Length | TPS, speculation on | 16 | 5 | 88% | 93% | ×1.05 | ×0.85 to ×1.06 |
| Transfer (whole model left out) | TTFT, MoE | 53 | 4 | 58% | 50% | ×1.17 | ×0.91 to ×1.38 |
| Transfer | TPS, speculation off | 18 | 1 | 94% | 94% | ×1.04 | ×0.98 to ×1.14 |
| Transfer | TPS, speculation on, padded prompts | 24 | 5 | 75% | 72% | ×1.05 | ×0.78 to ×1.08 |
| Transfer | TPS, speculation on, documents and code | 26 | 3 | 8% | 8% | ×1.51 | ×0.62 to ×1.91 |

<!-- /RESULTS_TABLE -->

<!-- RESULTS_NOTE -->

Reported apart in Appendix C, not scored: 7 TTFT points of the slower Qwen3.8-27B SGLang build (5 with the row's speculation setting, 0 of them within ×1.2), and 21 TTFT cells measured with the other speculation setting than their row, which the estimate does not describe. Not scored or listed: 32 dense TTFT transfer predictions. With one dense model measured, leaving it out leaves no dense data to fit.

<!-- /RESULTS_NOTE -->

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-vs-predicted.svg' | relative_url }}" alt="A three-panel dot plot on a logarithmic scale from 0.4 to 3, one row per configuration, for TTFT, decode with speculation on and decode with speculation off; plain decode clusters on 1, speculative document points on MiMo fall mostly between 1.5 and 2.2 in the transfer test" width="820"/></p>
<sub><i>Figure 18: Measured ÷ estimated for every point of the two tests, v1.0. Circles are the length test, triangles the transfer test, colour the prompt kind, hollow grey a slower build; the band marks a factor of 1.2.</i></sub>

- **Plain decode is close:** within ×1.2 at all 14 length points and 17 of 18 transfer points. The transfer score rests on one model in three builds. Its one miss (×1.25 at 74,520 tokens) arises because, without the only dense model, the fit has no dense cache share and borrows the MoE one.
- **Speculative decode mostly holds:** 88% in the length test, on padded prompts and documents with each configuration's own ratio, and 75% in transfer on padded prompts. The workload ratio does that: keeping the 128-token speed gives 25% in both.
- **TTFT is harder:** 65% and 58%, with the misses mostly on the slow side.
- **A pooled ratio for documents and code does not transfer:** 8% within ×1.2, against 27% for leaving the 128-token speed unchanged, because the ratios differ in direction between models. This is the largest prediction error in the first batch.

**Two sensitivities.** Scored on each cell's fastest request, length-test TTFT rises from 65% to 78%; with only requests more than 1.2 times slower than their cell's fastest removed, transfer TTFT rises from 58% to 64%. Slow first requests explain part of the error. Scored with the Explorer's defaults instead of each run's recorded cache and chunk settings, length TTFT falls to 61%, the plain-decode median error in the length test rises from ×1.01 to ×1.04, and plain-decode transfer rises from 94% to 100%.

### 9.8. Baselines, ablations and design choices {#baselines}

**Simpler predictors,** on the same points:

- **Constant anchor:** the 128-token value at every length.
- **Linear in length:** the anchor plus a fixed time per prompt token, from the configuration's own shorter cells in the length test, or the median of the other configurations' slopes in its class in transfer.
- **Uncalibrated model at peak compute:** the estimator's own equations with every fitted share set to 1 and no communication. It still adds sweeps to arithmetic, so it is not the strict roofline bound.

<!-- BASELINE_TABLE -->

| Test | Metric | Points | Constant anchor | Linear in length | Uncalibrated model at peak compute | Estimator |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Length | TTFT | 23 | 0% · ×96.86 | 55% · ×1.14 (22 points) | 0% · ×5.62 | 65% · ×1.13 |
| Length | TPS, speculation off | 14 | 93% · ×1.09 | — | — | 100% · ×1.01 |
| Length | TPS, speculation on | 16 | 25% · ×1.30 | — | — | 88% · ×1.05 |
| Transfer | TTFT, MoE | 53 | 0% · ×21.16 | 43% · ×1.23 | 0% · ×5.04 | 58% · ×1.17 |
| Transfer | TPS, speculation off | 18 | 94% · ×1.05 | — | — | 94% · ×1.04 |
| Transfer | TPS, speculation on, padded prompts | 24 | 25% · ×1.24 | — | — | 75% · ×1.05 |
| Transfer | TPS, speculation on, documents and code | 26 | 27% · ×1.34 | — | — | 8% · ×1.51 |

<!-- /BASELINE_TABLE -->

Each cell gives the share within ×1.2 and the median error. The linear baseline has one point fewer in the length test, because one configuration lacks the two padded cells below 18K that it needs. On this data the estimator matches or beats each of them except on documents and code. The linear baseline comes close where it has the configuration's own cells, and the constant anchor is already strong for plain decode.

**Removing parts of the estimator,** each variant refitted:

<!-- ABLATION_TABLE -->

| Variant (refitted) | TTFT, length | TTFT, transfer | TPS spec on, length | TPS spec on, transfer, padded | TPS spec off, length |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Estimator (v1.0)** | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Compute overlapped with the weight sweep: the larger of the two per chunk | 70% · ×1.15 | 36% · ×1.24 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| No attention term | 57% · ×1.19 | 51% · ×1.18 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| One weight sweep per prompt, not per chunk | 70% · ×1.15 | 60% · ×1.15 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| No prefill communication term | 70% · ×1.12 | 64% · ×1.16 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Every run modelled with an FP8 cache | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.06 | 75% · ×1.05 | 100% · ×1.01 |
| No speculative residual table, ρ(N) = 1 | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |

<!-- /ABLATION_TABLE -->

- **Adding sweeps to arithmetic matters most for transfer:** 58% against 36% for taking the longer of the two. In the length test the order is reversed, 65% against 70%; Section 9.9 looks at why.
- **The attention term helps modestly,** by seven to eight points.
- **Two terms do not earn their place on this data.** One sweep per prompt instead of one per chunk, or no communication term, scores the same or higher. They stay because chunks do re-read weights and tensor parallelism does move activations, costs that grow with slower links and smaller chunks. On new models the simplified form scored about the same (Section 10.5).
- **The recorded cache precision and the residual ρ(N) change no share here.** Both stay for consistency with the Explorer's capacity calculation and with the measured trend.

**Removing the anchor.** The same fitted model with constants in place of each row's measured value (a median offset for TTFT; a fixed step time plus scaled weight bytes for decode, both fitted on the other models) predicts TTFT about as well: 65% and 60%, against 65% and 58%. It is far less accurate on plain decode, with 7% in the length test (median error ×2.38) and 0% in transfer (×3.04), against 100% and 94%. The anchor makes decode estimates work; the modelled increment is nearly the whole TTFT estimate.

**Choices made with this data in view,** each reverted and refitted:

<!-- CHOICES_TABLE -->

| Choice in v1.0 | Alternative | TTFT, length | TTFT, transfer |
| --- | --- | ---: | ---: |
| v1.0 | — | 65% · ×1.13 | 58% · ×1.17 |
| Arithmetic plus sweep | the longer of the two | 70% · ×1.15 | 36% · ×1.24 |
| One sweep per chunk | one per prompt | 70% · ×1.15 | 60% · ×1.15 |
| Communication term | none | 70% · ×1.12 | 64% · ×1.16 |
| Both of the above | no communication, one sweep | 70% · ×1.15 | 64% · ×1.14 |
| Faster build sets dense prefill | every build fitted together | 71% · ×1.11 | 68% · ×1.14 |
| Swept bytes from the checkpoint, each run's own chunk | bytes from the parameter count, 8,192-token chunks | 65% · ×1.12 | 60% · ×1.14 |
| Cache share: median by class | one least-squares share | 65% · ×1.13 | 58% · ×1.17 |
| Windows cost as they fill | windows always full | 65% · ×1.14 | 58% · ×1.17 |

<!-- /CHOICES_TABLE -->

Several simpler alternatives score as well on TTFT. The choices were kept for reasons given where each term is introduced, not because this sample demands them. Fitting every build together even scores a little higher, but it would lower the dense FP4 share from 0.38 to 0.25, and the estimate would no longer describe the faster build.

### 9.9. Where TTFT errors come from, and what one more measurement adds {#ttft-error}

**At short prompts: sum or overlap, and the anchor's cache.** The two ways of combining arithmetic and sweeps, with the Explorer's anchors and with the unique-prefix cells of Section 8.5:

<!-- TTFT_OVERLAP_TABLE -->

| | Points | Within ×1.2 | Median error | Middle 80% of measured ÷ predicted |
| --- | ---: | ---: | ---: | --- |
| max(), Explorer anchors: transfer, all lengths | 53 | 36% | ×1.24 | ×1.05 to ×2.11 |
| max(), Explorer anchors: transfer, ~1K prompts | 11 | 9% | ×1.79 | ×1.36 to ×2.51 |
| sum (v1.0), Explorer anchors: transfer, all lengths | 53 | 58% | ×1.17 | ×0.91 to ×1.38 |
| sum (v1.0), Explorer anchors: transfer, ~1K prompts | 11 | 55% | ×1.18 | ×0.90 to ×1.58 |
| max(), unique-prefix anchors where measured: transfer, all lengths | 53 | 45% | ×1.22 | ×1.00 to ×1.79 |
| max(), unique-prefix anchors where measured: transfer, ~1K prompts | 11 | 36% | ×1.48 | ×0.99 to ×2.27 |
| sum (v1.0), unique-prefix anchors where measured: transfer, all lengths | 53 | 55% | ×1.16 | ×0.79 to ×1.33 |
| sum (v1.0), unique-prefix anchors where measured: transfer, ~1K prompts | 11 | 27% | ×1.26 | ×0.77 to ×1.28 |

<!-- /TTFT_OVERLAP_TABLE -->

With the Explorer's anchors the sum is clearly better. With the unique-prefix anchors, the sum falls on both sides of the measurements at 1K and the overlapped form still under-predicts, so part of the 1K error is the anchor's cache state. Over all lengths the sum stays the better form.

**Across models: one factor per model.** Each left-out configuration sits on its own side of the estimate, at nearly every length:

<!-- TTFT_BY_MODEL_TABLE -->

| Held-out configuration | Points | Within ×1.2 | Median measured ÷ predicted, padded | Median, documents and code |
| --- | ---: | ---: | ---: | ---: |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 4 | 75% | ×1.15 | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 13 | 85% | ×1.12 | ×1.10 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 13 | 62% | ×1.17 | ×1.17 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 5 | 0% | ×0.75 | — |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 18 | 50% | ×1.04 | ×1.35 |

<!-- /TTFT_BY_MODEL_TABLE -->

MiniMax-M3.1-Flash takes about a quarter less time than the other models' share predicts, MiMo and Inkling-2-Mini 10–17% more, and Qwen3.8-Flash-Next is close on padded prompts and a third slower on documents. That is the pattern a model-specific kernel efficiency would leave. Scaling the MoE share by expert width, or by the tokens each expert receives, did not improve held-out accuracy consistently.

**The 128-token TTFT says little about that factor,** because little of it is arithmetic:

<!-- ANCHOR_COMPUTE_TABLE -->

| Configuration | Measured 128-token TTFT | Modelled weight sweep | Modelled 128-token compute | Compute share |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 232 ms | 85 ms | 32 ms | 14% |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 302 ms | 324 ms | 46 ms | 15% |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 489 ms | 282 ms | 52 ms | 11% |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 386 ms | 399 ms | 64 ms | 17% |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 265 ms | 199 ms | 32 ms | 12% |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 358 ms | 122 ms | 36 ms | 10% |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 123 ms | 105 ms | 32 ms | 26% |
| Qwen3.8-27B FP8, vLLM v0.34 | 170 ms | 126 ms | 50 ms | 30% |

<!-- /ANCHOR_COMPUTE_TABLE -->

**One longer measurement can.** Here each left-out configuration is given one of its own padded cells, which scales its modelled prefill increment; all its other cells are then predicted:

<!-- ONE_POINT_TABLE -->

| | Points | Within ×1.2 | Median error | Middle 80% of measured ÷ predicted |
| --- | ---: | ---: | ---: | --- |
| 4K cell held back, padded prompts: whole-model transfer only | 24 | 71% | ×1.14 | ×0.77 to ×1.19 |
| 4K cell used, padded prompts: plus one own padded cell at 4K | 24 | 54% | ×1.17 | ×0.64 to ×1.23 |
| 4K cell held back, all prompt kinds: whole-model transfer only | 44 | 59% | ×1.17 | ×0.92 to ×1.35 |
| 4K cell used, all prompt kinds: plus one own padded cell at 4K | 44 | 52% | ×1.18 | ×0.81 to ×1.26 |
| 16K cell held back, padded prompts: whole-model transfer only | 24 | 62% | ×1.16 | ×0.76 to ×1.32 |
| 16K cell used, padded prompts: plus one own padded cell at 16K | 24 | 83% | ×1.07 | ×0.87 to ×1.18 |
| 16K cell held back, all prompt kinds: whole-model transfer only | 44 | 55% | ×1.17 | ×0.92 to ×1.52 |
| 16K cell used, all prompt kinds: plus one own padded cell at 16K | 44 | 70% | ×1.08 | ×0.93 to ×1.44 |

<!-- /ONE_POINT_TABLE -->

A 16K cell raises padded TTFT within ×1.2 from 62% to 83%. A 4K cell does not help: on padded prompts it lowers the share from 71% to 54%, because at 4K the costs that dominate long prompts are still small. This was a simulation on the first batch. Section 10.6 repeats it on the second.

**At long prompts: the attention share.** With cells only up to 18K tokens the fit cannot pin the attention share down, and it runs to its upper bound of 1, against 0.27 with all cells. That is one reason the length test scores TTFT lower than the full fit would. Its errors grow with length on the models whose full-attention layers carry a quadratic term, and stay flat on those with a sparse index.

---

## 10. The Second Batch: v1.0 on Models It Was Not Fitted On {#second-batch-test}

### 10.1. What is tested {#second-batch-scoring}

v1.0 is fitted on the first batch alone, with the equations of Part I. Here it estimates the ten configurations of the second batch, whose nine models played no part in that fit. This is the position of almost every Explorer row: a 128-token measurement, and no long one. Separating calibration from validation data follows the practice of model verification ([Oberkampf and Roy, 2010](https://doi.org/10.1017/CBO9780511760396)) and of statistical learning ([Hastie, Tibshirani and Friedman, ch. 7](https://hastie.su.domains/ElemStatLearn/)).

Each cell gets two estimates that differ only in the anchor:

- **From the same session.** The 128/128 value measured in the same session with the same engine. This tests the modelled increment.
- **From the published row.** The value the Explorer showed before. This is what a reader of the Explorer has.

Scored cells are padded prompts of at least 900 tokens with the row's speculation setting (the documents of this batch are not scored here; they enter v1.1's fit): 44 for TTFT and 44 for decode, 31 of them plain and 13 speculative. Every estimate uses the prompt and answer lengths the engine counted.

### 10.2. Two anchors, two answers {#second-batch-results}

<!-- TWO_ANCHORS -->

| | Anchor measured in the same session | Anchor from the published row |
| --- | --- | --- |
| Plain decode | 28 of 31 within ×1.2 · median error ×1.01 · 25 inside the range | 16 of 31 within ×1.2 · median error ×1.20 · 11 inside the range |
| Speculative decode | 11 of 13 within ×1.2 · median error ×1.15 · 5 inside the range | 3 of 13 within ×1.2 · median error ×1.23 · 1 inside the range |
| TTFT | 5 of 44 within ×1.2 · median error ×1.88 · 2 inside the range | 4 of 44 within ×1.2 · median error ×1.87 · 2 inside the range |

<!-- /TWO_ANCHORS -->

"Inside the range" counts measurements within v1.0's error range; the median here is over cells.

- **Plain decode transfers, given a matched anchor:** 28 of 31 cells. The anchor supplies most of the value, so the modelled increment needs only to be roughly right. The three misses are one model, Qwen3-Coder-30B, from 16K tokens on (Section 10.3).
- **An old anchor loses much of that.** From the published rows 16 of 31 were within ×1.2, with the same increments. The error came with the anchor.
- **Speculative decode depends even more on the anchor:** 11 of 13 against 3 of 13.
- **TTFT accuracy is low with either anchor.** At long prompts the anchor is a small part of the total, so a better one changes little.

The anchors moved because engines and recipes did:

<!-- ANCHOR_DRIFT_TABLE -->

| | TTFT, published → test session | TPS, published → test session |
| --- | --- | --- |
| T1 Gemma-4-31B | 202 → 113 ms | 10.9 → 11.5 |
| T2 Qwen3-4B | 42 → 28 ms | 50.0 → 65.4 |
| T3 Muse-Glimmer-30B | 765 → 498 ms | 25.2 → 4.3 |
| T4 Gemma-4-26B-A4B | 256 → 208 ms | 32.0 → 37.0 |
| T5 Qwen3.6-35B-A3B | 140 → 174 ms | 69.0 → 73.6 |
| T6 gpt-oss-120b | 220 → 259 ms | 61.1 → 35.8 |
| T7 Gemma-4-31B | 136 → 168 ms | 19.7 → 18.9 |
| T8 Qwen3.5-397B-A17B | 325 → 312 ms | 41.9 → 43.1 |
| T9 GLM-5.3-Flash | 332 → 410 ms | 46.8 → 46.2 |
| T10 Qwen3-Coder-30B-A3B | 66 → 70 ms | 66.8 → 75.6 |

<!-- /ANCHOR_DRIFT_TABLE -->

Five configurations decode within 7% of their published rows. Qwen3-4B, Gemma-4-26B and Qwen3-Coder-30B are 31%, 16% and 13% faster with the engines available now. gpt-oss-120b is 1.7 times slower on the stock engine, because the specialised build of its published row no longer runs on the current driver. Muse-Glimmer-30B is 5.9 times slower: its published speed is inconsistent with the dense BF16 checkpoint on record and with our BF16 measurement (Section 5.2).

### 10.3. Model by model

With the same-session anchor:

<!-- SECOND_BATCH_PRIMARY -->

| | Models | Cells | Within ×1.2 | Median error | Below / inside / above the range |
| --- | ---: | ---: | ---: | ---: | --- |
| Plain decode, TPS | 6 | 31 | 90% | ×1.03 | 0 / 25 / 6 |
| Speculative decode, TPS | 3 | 13 | 85% | ×1.16 | 2 / 5 / 6 |
| TTFT | 9 | 44 | 11% | ×1.76 | 36 / 2 / 6 |

<!-- /SECOND_BATCH_PRIMARY -->

Here the median error is the median of the per-model medians, so each model counts once. All medians of ratios are taken on a logarithmic scale. The last column places the measurements against v1.0's range. For TTFT 42 of 44 measurements fell outside, most of them below. The next table gives measured ÷ estimated, the cells within ×1.2 and the median absolute error. A ratio below 1 means faster than estimated for TTFT and slower than estimated for decode:

<!-- SECOND_BATCH_BY_MODEL -->

| Model | TTFT | Decode |
| --- | --- | --- |
| Gemma-4-31B NVFP4 (T1, T7), dense | ×1.57 · 3 of 8 · 2.3 s | plain ×0.98 · 8 of 8 · 0.3 tok/s |
| GLM-5.3-Flash FP8, TP4 (T9), MoE | ×0.79 · 0 of 3 · 1.8 s | speculative ×0.65 · 1 of 3 · 13.2 tok/s |
| Muse-Glimmer-30B BF16 (T3), dense | ×0.78 · 0 of 4 · 1.9 s | plain ×1.00 · 4 of 4 · 0.0 tok/s |
| Qwen3-4B NVFP4 (T2), dense | ×0.74 · 2 of 4 · 0.6 s | plain ×0.99 · 4 of 4 · 0.5 tok/s |
| Qwen3.6-35B-A3B FP8 (T5), MoE | ×0.57 · 0 of 5 · 3.0 s | speculative ×1.16 · 5 of 5 · 8.8 tok/s |
| gpt-oss-120b MXFP4 (T6), MoE | ×0.51 · 0 of 5 · 3.4 s | plain ×1.03 · 5 of 5 · 1.1 tok/s |
| Qwen3-Coder-30B-A3B NVFP4 (T10), MoE | ×0.41 · 0 of 5 · 3.9 s | plain ×1.24 · 2 of 5 · 11.7 tok/s |
| Qwen3.5-397B-A17B INT4, TP4 (T8), MoE | ×0.31 · 0 of 5 · 12.5 s | plain ×1.03 · 5 of 5 · 1.3 tok/s |
| Gemma-4-26B-A4B FP16 (T4), MoE | ×0.24 · 0 of 5 · 12.1 s | speculative ×1.11 · 5 of 5 · 3.1 tok/s |

<!-- /SECOND_BATCH_BY_MODEL -->

Two decode results stand out:

- **Qwen3-Coder-30B decoded faster at depth than estimated,** by 24% at 16K and 60% at 64K. It keeps full attention on all 48 layers, so its cache read is large beside its few active weights, and v1.0's MoE cache-read share (0.39) was too low for it.
- **GLM-5.3-Flash with speculation slowed far more than estimated:** to ×0.87 of the estimate at 1K, ×0.65 at 8K and ×0.43 at 32K. It slowed with context more than any other configuration we measured. Its answers were also four times longer than the others', and the measurement does not isolate a cause.

Appendix C lists every cell.

### 10.4. Understanding TTFT prediction errors {#ttft-errors}

<p><img src="{{ '/papers/how-llm-inference-works/images/second-batch-ttft.svg' | relative_url }}" alt="Three panels of measured TTFT divided by v1.0's estimate on a log scale. Dense models: Gemma-4-31B rises from about 0.9 at 1K tokens to above 2 at 32K on one and two Sparks, Muse-Glimmer-30B stays near 0.8, Qwen3-4B falls from 1 to about 0.5. MoE models: most lines are nearly flat from 4K tokens on, between 0.2 and 0.6; GLM-5.3-Flash rises from 0.8 to 1.4. Cells above 20K tokens: most move into the factor-1.2 band when one own 16K measurement is added" width="880"/></p>
<sub><i>Figure 19: The second batch. Measured TTFT ÷ v1.0's estimate from the same-session anchor, by prompt length (a, b), and the cells above 20K tokens without and with one 16K measurement (c).</i></sub>

Two patterns are visible:

- **For five models the error is close to one factor.** From 4K tokens on it hardly changes with length: ×0.77–0.80 for Muse-Glimmer-30B, ×0.49–0.58 for gpt-oss-120b, ×0.52–0.58 for Qwen3.6-35B, ×0.39–0.42 for Qwen3-Coder-30B and ×0.30–0.34 for Qwen3.5-397B. The estimator captured how TTFT scales with the prompt for these models and missed its absolute level. Gemma-4-26B stays between ×0.21 and ×0.29.
- **For three it changes with length.** Qwen3-4B falls from ×0.97 at 1K to ×0.53 at 32K. Gemma-4-31B rises from ×0.89 to ×2.16 on one Spark: doubling its prompt from 16K to 32K took 3.3 times as long, where the estimate said 2.6. GLM-5.3-Flash goes from ×0.63 at 8K to ×1.42 at 32K.

What lies behind them:

- **The peak of the weight format was not a reliable guide to the MoE rate.** The largest errors are on the 16-bit and INT4 models, which v1.0 gave the lowest peak and which prefilled three to four times faster than it expected. Section 11.2 follows this up; it is the one equation v1.1 changes.
- **Dense models differ in both directions.** Of the three, one was slower than estimated and two were faster. A dense share fitted on one model did not describe these three.
- **Gemma-4-31B bends more than its arithmetic explains.** Its attention is counted from its own layer shapes; the rest may lie in the kernel, which we did not profile. A repeat on another Spark gave the same times within 2%.

### 10.5. Against simple baselines {#second-batch-baselines}

On the same cells, with every constant taken from the first batch (share within ×1.2 and median error over cells):

<!-- SECOND_BATCH_BASELINES -->

| | TTFT | Plain decode | Speculative decode |
| --- | --- | --- | --- |
| v1.0 | 11% · ×1.88 | 90% · ×1.01 | 85% · ×1.15 |
| Constant anchor | 0% · ×17.35 | 81% · ×1.06 | 69% · ×1.16 |
| Linear in length | 14% · ×1.68 | — | — |
| Uncalibrated model at peak compute | 2% · ×2.36 | — | — |
| Calibrated, without the anchor | 11% · ×1.92 | 39% · ×1.51 | — |

<!-- /SECOND_BATCH_BASELINES -->

- **TTFT.** Adding a fixed time per prompt token did as well as v1.0, with a slightly smaller median error. Where a model's effective rate is unknown, modelling its arithmetic in detail did not improve the absolute estimate.
- **Plain decode.** Keeping the 128-token speed is already within ×1.2 in 81% of cells. The modelled cache read brings that to 90% and the median error from ×1.06 to ×1.01.
- **Speculative decode.** The correction helps modestly: 85% against 69%.
- **Simpler variants.** With no communication and one sweep per prompt, or with windows always full, v1.0 reaches the same 11% on TTFT. With one cache-read share for dense and MoE models together, all 31 plain-decode cells are within ×1.2.

The measured anchor does most of the work for decode. For TTFT, no predictor fitted on other models took the place of a longer measurement.

### 10.6. One 16K measurement {#one-cell}

Section 9.9 suggested adding one long TTFT measurement to each row. Here each configuration's own 16K cell scales its modelled prefill increment, and the cells above 20K tokens are estimated from it. 11 of 14 fall within ×1.2, with a median error of ×1.10. Without it, the same fourteen cells score 0 of 14 and ×2.27 (Figure 19, panel c). T9 has no 16K cell and is left out. The three misses are the Gemma models, whose error changes with length. This was the best single addition we tested, and it costs one more measurement per configuration: a 16K cell of three requests.

### 10.7. Other checks

- **Without speculation,** T4 and T5 were also estimated closely from their own 1K cell: within 15% from 16K to 64K tokens, and within 5% for T4. On the same padded prompts, speculation made decode 1.24 to 1.55 times faster.
- **One and two Sparks behave alike.** For Gemma-4-31B the plain-decode ratios stay within 1% of each other at every length on one and two Sparks, and TTFT shows the same upward curve.
- **Repeatability.** T1 measured again on another Spark on another day matched within 2% in TTFT and 2.2% in time per token at every long-prompt length.
- **The bridges** took 0.96 to 1.14 times as long as the same-session anchors.

---

## 11. Both Batches Together: the Version in the Explorer {#v11}

### 11.1. What changes with more models

v1.1 is fitted on all 20 configurations by the rules of Section 7.4. The data cover 15 models, four of them dense, instead of six and one. Apart from the MoE term, four shares move a lot (Section 7.3):

- **The dense FP4 share falls by half,** from 0.379 to 0.179, now that Gemma-4-31B, on one and two Sparks, and Qwen3-4B count as well.
- **The attention share rises to 0.964** of the BF16 peak. It is an effective value: with one MoE rate for all formats, this term probably also takes up part of what distinguishes models with wide full attention from the rest.
- **The communication share reaches its limit of 1.** Configurations on several Sparks look slow beside the fast single-Spark ones, and this term absorbs the difference. It no longer says anything about how well the link is used.
- **The MoE cache-read share doubles,** from 0.392 to 0.820, close to the dense value. The low value of v1.0 belonged to the first batch's models.

### 11.2. The MoE compute rate {#moe-rate}

v1.0 charged an MoE model's matrix multiplies at a share of its weight format's own peak, so an FP4 model was credited with four times the compute of a BF16 one. The measured configurations did not follow that scaling. This is the effective rate each configuration reaches when the term is fitted to it alone, with the other shares as in v1.1:

<!-- MOE_RATE_TABLE -->

| Configuration | Weights | MoE rate fitted to it alone, per Spark | Share of its format's peak |
| --- | --- | ---: | ---: |
| Inkling-2-Mini MXFP8 | MXFP8 | 13 TFLOP/s | 5% |
| GLM-5.3-Flash FP8, TP4 | FP8 | 16 TFLOP/s | 6% |
| DeepSeek-V4.1-Flash-1017 FP8, TP4 | FP8 | 25 TFLOP/s | 10% |
| MiMo-V2.6-Flash-RL FP4, TP4 | FP4 | 26 TFLOP/s | 5% |
| Qwen3.6-35B-A3B FP8 | FP8 | 26 TFLOP/s | 10% |
| Qwen3.8-Flash-Next NVFP4 | NVFP4 | 26 TFLOP/s | 5% |
| MiMo-V2.6-Flash-RL FP4, TP2 | FP4 | 28 TFLOP/s | 6% |
| Qwen3.5-397B-A17B INT4, TP4 | INT4 | 31 TFLOP/s | 25% |
| Gemma-4-26B-A4B FP16 | FP16 | 36 TFLOP/s | 29% |
| MiniMax-M3.1-Flash NVFP4, TP4 | NVFP4 | 41 TFLOP/s | 8% |
| gpt-oss-120b MXFP4 | MXFP4 | 53 TFLOP/s | 11% |
| Qwen3-Coder-30B-A3B NVFP4 | NVFP4 | 58 TFLOP/s | 12% |

<!-- /MOE_RATE_TABLE -->

Eight of the twelve lie between 25 and 41 TFLOP/s, with FP4, FP8, INT4 and 16-bit weights all among them, while their shares of the format's peak run from 5% to 29%. Across these configurations, the weight format says little about the effective rate. They also differ in architecture, engine and number of Sparks, so the table does not isolate the effect of the format. A plausible reason is that many small multiplies on unpacked weights spend their time elsewhere than in the arithmetic units, but we did not profile it.

v1.1 therefore uses one effective rate for every format, 0.240 of the BF16 peak or 30 TFLOP/s per Spark. Both forms, fitted on both batches and with each MoE model left out in turn:

<!-- MOE_FORMS_TABLE -->

| MoE compute rate | Share of cells within ×1.2 | Median error | Middle 80% of measured ÷ predicted |
| --- | ---: | ---: | --- |
| a share of each format's own peak (as v1.0) | 23% of 86 | ×1.70 | ×0.45 to ×2.11 |
| one rate for every format (v1.1) | 50% of 86 | ×1.19 | ×0.67 to ×1.46 |

<!-- /MOE_FORMS_TABLE -->

The gain is not uniform. With the model left out, the single rate is too low for gpt-oss-120b, Qwen3-Coder-30B and MiniMax-M3.1-Flash, all FP4, and much too high for Inkling-2-Mini, which is FP8. FP4 models may well be somewhat faster than others, only not by a factor of four. The form was chosen on the same data that this table scores, so the next models measured will be its first independent test.

### 11.3. How accurate v1.1 is {#v11-scores}

No measurements are left over to test v1.1 on, because it uses all of them. It is checked the way v1.0 was on the first batch, with each model left out in turn and with long prompts held back:

<!-- CV_TABLE -->

| Test | Metric | Points | Models | Within ×1.2 | Mean over models | Median error | Middle 80% of measured ÷ predicted |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Length (32K and above from ≤18K) | TTFT, dense | 10 | 4 | 50% | 62% | ×1.21 | ×0.80 to ×2.12 |
| Length (32K and above from ≤18K) | TTFT, MoE | 28 | 10 | 46% | 48% | ×1.22 | ×0.83 to ×1.74 |
| Length (32K and above from ≤18K) | TPS, speculation off | 28 | 13 | 100% | 100% | ×1.01 | ×0.96 to ×1.00 |
| Length (32K and above from ≤18K) | TPS, speculation on, padded prompts | 13 | 8 | 85% | 81% | ×1.06 | ×0.83 to ×1.06 |
| Whole model left out | TTFT, dense | 38 | 4 | 16% | 21% | ×1.50 | ×0.55 to ×1.75 |
| Whole model left out | TTFT, MoE | 86 | 10 | 50% | 42% | ×1.19 | ×0.67 to ×1.46 |
| Whole model left out | TPS, speculation off | 56 | 7 | 100% | 100% | ×1.01 | ×0.97 to ×1.02 |
| Whole model left out | TPS, speculation on, padded prompts | 37 | 8 | 78% | 74% | ×1.11 | ×0.76 to ×1.14 |

<!-- /CV_TABLE -->

- **Plain decode is close in both tests,** now over seven models left out in turn.
- **Speculative decode** is within ×1.2 for about four cells in five.
- **MoE TTFT** for a left-out model is within ×1.2 in half the cells, with a median error of ×1.19.
- **Dense TTFT** is within ×1.2 in 16% of the cells, with a median error of ×1.50. The four dense models reach effective rates too different for one shared value.
- **One 16K measurement helps v1.1 as well.** Scaling each left-out model's estimate with its own 16K cell, as in Section 10.6, raises the cells above 20K tokens from 45% to 69% within ×1.2 (29 cells, 13 models), and the largest error falls from a factor of 2.7 to 1.5.

The Explorer's ranges come from these errors (Section 7.5).

### 11.4. Limits of the evidence {#threats}

- **Few models.** Fifteen in all, four of them dense, on one device. TTFT errors behave like one factor per model, so the number of models matters more than the number of cells.
- **The scores of v1.1 are leave-one-out scores.** The equations were chosen with these data in view, which tends to make such scores optimistic ([Varma and Simon, 2006](https://doi.org/10.1186/1471-2105-7-91)). Accuracy on other models can be lower: v1.0 had 58% of MoE TTFT cells within ×1.2 with a model left out of the first batch, and none of the second batch's MoE cells. The models differ too, so that gap does not measure the optimism alone.
- **Two or three requests per cell.** Enough for long-prompt TTFT and plain decode, coarse for speculative decode (Section 8.4).
- **The shares describe engine builds.** Many runs used development builds of vLLM and SGLang, which change quickly. The slower SGLang build of Qwen3.8-27B had none of its five points within ×1.2.
- **One prompt family.** Padded prompts define the workload. Documents and code change speculative speed in different directions, and Qwen3.8-Flash-Next also prefilled documents more slowly.
- **Some inputs are assumed:** 8,192-token chunks for four runs that did not log theirs, the weight-read share of 0.8, the link share of 0.9, and BF16 for 13 estimated rows whose runs did not record a weight format.
- **Some anchors may be slow.** 13 of the 147 rows measured at one and two users show a higher TTFT at one user, which suggests a slow first request.
- **The decomposition is not unique.** Simpler forms score as well on TTFT (Section 9.8), and the attention and communication shares show how one term can absorb another's error.

---

## Part III — Applying the Findings {#part-applying}

---

## 12. Reasoning Through a Deployment {#putting-together}

### 12.1. Six questions, in order {#six-questions}

Note for each input whether it was measured, read from a file, fitted or assumed, and treat the result as a prediction to check.

1. **Does it fit?** Weights per device against the memory budget. The rest of the pool ÷ (context × cache bytes per token) is the number of sessions (Section 6.1).
2. **What limits decode?** Compare the fixed overhead, weight bytes ÷ bandwidth, the cache reads of all users at their context, and the all-reduces (Section 5.1). A step processes one token per user, or draft length + 1 with speculation.
   - Dense weights do about 2 × tokens in the step ÷ bytes per weight FLOPs for each byte read; compare that with the ridge.
   - Expert layers do about 2 × tokens × experts_per_token ÷ (experts used × bytes per weight).
   - Attention: as its design and kernel decide (Section 5.5).
3. **How long is prefill?** Place the prompt in one of the three regimes of Figure 4 and divide its FLOPs by an achieved rate, not by the peak (Section 4).
4. **What does load do?** Compare users × prefill time with answer length × step time. The larger one says whether prefill or decode sets the limit (Section 6.4).
5. **Does speculation pay?** Tokens per cycle × plain step time ÷ cycle time. For dense models at few users a cycle costs little more than a step; for MoE models it reads the experts of all drafted tokens (Section 5.7).
6. **What does a published figure mean?** Decode speed or an end-to-end rate? Which arrivals, which prefix-cache hits, which cap on running requests (Section 2)?

### 12.2. Which number to trust, and what to measure {#decision}

| You need | Use | Measure yourself when |
| --- | --- | --- |
| Short-prompt TTFT and TPS | The Explorer's measurement | Your engine build or recipe differs from the row's |
| Plain decode speed at long context | The estimate with its range | The row is months old: one 128/128 run on your build resets the anchor. With a BF16 cache, double the modelled cache growth |
| Speculative decode speed | The estimate as a rough guide for prompts like the benchmark's | Always for documents, code or conversation, with your own prompts |
| TTFT at long prompts | The estimate as an approximate guide to latency and its scaling with prompt length, read with its error range, which records past errors and guarantees nothing | Always before committing to a latency target: one padded 16K prompt on your configuration |
| TTFT at 32K or 64K after measuring about 16K | `TTFT_128 + (TTFT_M − TTFT_128) × [prefill_time(N) − prefill_time(128)] ÷ [prefill_time(M) − prefill_time(128)]`, with M the measured length | The model bends strongly upward, as Gemma-4 did: measure the longest prompt too |
| Any of these on B300, RTX PRO 6000 or Thor | The estimate as a scenario | Before any decision |
| Long prompts from many users | Neither the estimates nor the capacity columns predict it | A load test with your own arrivals |

**An example from our test.** Suppose Qwen3.5-397B on four DGX Sparks must start answering 32K-token questions within 15 seconds. From its 128-token row alone, v1.0 estimated 37 s, which would have ruled it out. One 16K measurement took 5.4 s, and scaling the estimate with it gave 10.9 s. The measured value at 32K was 11.3 s. Where the result lands close to the limit, measure the full length as well.

### 12.3. The regime explorer {#regime-explorer}

Question 2 asks which of five costs is largest. The regime explorer answers it for classes of models, so that a reader can see how the answer moves with device, users and context. It is a theoretical tool and a different calculation from the estimator: it does not start from a measured row.

- **It covers** four devices, four archetypes (a dense 27B model, and MoE models of 35B, 117B and 229B parameters), three weight formats, TP sizes, and speculation on or off.
- **Derived:** the archetypes' dimensions, rounded from public configurations.
- **Fitted on Spark:** the prefill, communication and cache-read shares of v1.0, whose communication share still describes overlap. In v1.1 it no longer does (Section 11.1).
- **Assumed:** fixed floors, decode efficiencies, weight-read efficiencies, link rates with a latency per hop, an acceptance of 0.8 with three drafted tokens at 0.06 of a step each, a prefill interference of 0.7, and an FP8 cache.

Each cell is one load (rows, concurrent users) at one context length per user (columns). The number is the decode speed per user. The colour names the largest modelled cost, a dot marks a near-tie within 15%, and hatching marks loads whose caches do not fit. Selecting a cell opens its breakdown. The session count is cut off at 256, a display limit and not a property of the device.

{% include inference-regimes.html %}
<sub><i>Figure 20: The regime explorer, a theoretical model of archetypes that stand for classes of models.</i></sub>

Change one control at a time and watch what moves:

| Try this | What to look for | Why it matters |
| --- | --- | --- |
| One user, moving right to longer contexts | Cache reads grow while the fixed floor stays, and some rows change colour | A configuration that is faster at short context need not stay ahead |
| Short context, moving up to more users, dense model | Weight reads are shared, so total throughput rises before anyone's speed falls much | Better utilisation and faster answers are different goals |
| The same with an MoE model | The expert union widens, and weight traffic rises with the batch | Active parameters per token do not determine batched traffic |
| The large MoE on B300 | Transitions between the floor, weight reads and cache reads | Fast memory exposes costs that slow memory hides |
| Spark against Thor | Equal bandwidth keeps reads alike while arithmetic differs | The compute ratio does not predict the speed ratio |
| BF16 → FP8 → FP4 | Weight traffic falls; cache reads, floors and communication need not | Quantisation does not divide latency by the same factor as bytes |
| More Sparks, same workload | Weight reads per device fall while collective costs appear | More devices can make a model fit without speeding one request up much |
| Full attention against a windowed or hybrid model | Slopes and the hatched area differ | The archetypes also differ in size, so this shows combined designs |
| Speculation at small and large batches | Verification is spread over more tokens, but drafts widen the union | The fixed acceptance is an input, not a prediction for your prompts |
| A coloured cell beside a hatched one | Memory can run out before or after a speed target is missed | A speed computed for an infeasible cell is not achievable |

### 12.4. Three worked scenarios

The regime explorer works through three scenarios with its archetypes and assumptions. They are computed, not measured:

{% include inference-regimes-table.html kind="worked" %}

---

## 13. Evidence by Device, and What Comes Next {#devices}

| Device | Status of its long-prompt estimates | What it rests on |
| --- | --- | --- |
| DGX Spark | **calibrated** | Fitted on 20 configurations of 15 models; v1.0 tested on nine models it was not fitted on |
| DGX B300 | **scenario** | Its own 128-token rows and datasheet, with DGX Spark's shares |
| RTX PRO 6000 Blackwell | **scenario** | the same |
| Jetson AGX Thor | **scenario** | the same |

Calibrated does not mean that each of the 77 DGX Spark rows with estimates was checked. It means the shares were fitted on this device and the method was tested on it.

### 13.1. A comparison with published results {#external-comparison}

InferenceX publishes one-user TTFTs at 8K tokens. No 128-token anchor exists for those rows, so the table compares them with modelled prefill alone, without fixed costs:

<!-- EXTERNAL_TABLE -->

| Configuration, 8K-token prompt, one user | Measured TTFT | Modelled prefill, v1.0 | Measured ÷ modelled, v1.0 | Modelled prefill, v1.1 | Measured ÷ modelled, v1.1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| MiniMax-M3, DGX B300, TP4, vLLM | 155.5 ms | 146 ms | 1.06 | 212 ms | 0.73 |
| MiniMax-M3, DGX B300, TP8, vLLM | 144.1 ms | 73 ms | 1.97 | 121 ms | 1.19 |
| DeepSeek-V4-Pro, DGX B300, TP4, SGLang | 353.8 ms | 404 ms | 0.88 | 556 ms | 0.64 |
| Qwen3.5-397B-A17B, RTX PRO 6000, TP4, over PCIe, SGLang | 826.8 ms | 599 ms | 1.38 | 762 ms | 1.09 |

<!-- /EXTERNAL_TABLE -->

With v1.0's shares the two B300 rows at TP4 land within 6% and 14%, and the other two measure longer than modelled, by 1.4 and 2 times. With v1.1's shares all four are within a factor of 1.6, two longer and two shorter. Since the prediction leaves out fixed costs, a measured value below it, as for the two TP4 rows, means that the B300 prefills faster than one Spark-fitted rate allows. Four rows from one source are context, not validation, and they play no part in the fit.

### 13.2. Open questions {#next}

| Next evaluation | The question it answers |
| --- | --- |
| **One 16K-token TTFT per Explorer row** | Whether the gain of Section 10.6 holds across the Explorer |
| **MoE models in BF16, FP8 and FP4 at long prompts** | Whether one compute rate holds for models outside the fit (Section 11.2) |
| **More dense models** | Whether any shared dense share can work, or only a measured one |
| Documents, code and conversation with full speculation counters | How acceptance and cycle cost vary with content |
| Controlled chunk size, cache precision and TP, with profiling | Which modelled cost a residual belongs to |
| Several anchor lengths on the same workloads | What accuracy each additional measurement buys |
| Long prompts on B300, RTX PRO 6000 and Thor | Whether shares carry over between devices at all |
| Staggered arrivals with mixed lengths | The data for a model of long prompts under load |

Each will first be estimated with the current version, then measured, and only then added to the fit.

**Reproducibility.** The code, the measurements and the fitted values are kept in the study's repository, `llm-inference-estimator` on GitHub. Every fit, score, range and generated table in this paper can be recomputed from them; the commands are at the end of Appendix C.

---

## 14. Conclusion: What a 128-Token Benchmark Tells You {#conclusion}

**It tells you how fast a configuration decodes, long prompts included,** as long as it was run on the build you will use. In decode, a short and a long prompt do nearly the same work: the same weights, the same kernels, the same network. The cache read that grows with context is usually small beside them, and simple geometry is enough to add it. On nine models the estimator was not fitted on, 28 of 31 plain-decode estimates were within a factor of 1.2 when the short benchmark came from the same session, and about half were when it was months old. Keeping benchmark rows current is worth more than refining the model of decode.

**It tells you much less about how fast a configuration processes a long prompt.** A 128-token prompt is too short to show that: most of its time goes to reading the weights and to overhead. Each model reaches its own share of the hardware's arithmetic, and neither the short benchmark nor the shares of other models reveal it reliably. The estimator still showed how TTFT scales with the prompt for most of the models, which is useful for seeing which cost drives it. Its absolute values were less accurate: fitted on six models, it was off by up to five times on the next nine. Fitted on fifteen, with one effective rate for mixture-of-experts models, its median error is a factor of about 1.2 for a mixture-of-experts model left out of the fit and 1.5 for a dense one.

**One more measurement helps more than anything else we tried.** A single 16K-token TTFT per configuration brought 11 of 14 longer estimates within a factor of 1.2, where none had been, and the median error from ×2.27 to ×1.10. It did not repair the two Gemma models, whose curve bends. On this evidence we recommend it wherever only short prompts are measured, and we plan to add it to the Explorer's protocol.

**Speculative decoding has to be measured on the text it will write.** On documents and code, corrections pooled from other models did not carry over, even from the same kind of prompt; with a configuration's own document ratio, 7 of 8 long-document estimates were within a factor of 1.2.

The estimator is useful for what it has been shown to do: adding context to a current decode measurement, showing how TTFT grows and which cost drives it, and choosing which configuration to measure next. It does not replace the measurement.

---

## Appendix A. KV Cache per Token {#appendix-kv}

What each model stores per token of context, computed from its published configuration at one byte per value (FP8) on one device. The session columns multiply that by the length. These are storage sizes: what a decode step reads of them depends on the attention design (Section 5.5). Windows and recurrent state add a fixed amount per session, which the Explorer counts separately.

| Model | Attention | Bytes per token | One 32K session | One 128K session |
| --- | --- | --- | --- | --- |
| GLM-4.6 / 4.7 | GQA, full | 188,416 | 6.17 GB | 24.70 GB |
| Tencent Hy3 | GQA, full | 163,840 | 5.37 GB | 21.47 GB |
| MiniMax-M2 / M2.5 / M2.7 | GQA, full | 126,976 | 4.16 GB | 16.64 GB |
| Qwen3-235B-A22B | GQA, full | 96,256 | 3.15 GB | 12.62 GB |
| GLM-4.5-Air | GQA, full | 94,208 | 3.09 GB | 12.35 GB |
| MiniMax-M3.1-Flash | hybrid, with index keys | 69,120 | 2.26 GB | 9.06 GB |
| MiniMax-M3 | hybrid, with index keys | 68,736 | 2.25 GB | 9.01 GB |
| GLM-5 / 5.1 | MLA + sparse attention | 54,912 | 1.80 GB | 7.20 GB |
| GLM-5.2 / 5.3 | MLA + sparse attention | 47,616 | 1.56 GB | 6.24 GB |
| Gemma-4-31B | GQA + sliding window | 40,960 | 1.34 GB | 5.37 GB |
| DeepSeek-V3.1, Kimi-K2.x | MLA (copied per TP rank) | 35,136 | 1.15 GB | 4.61 GB |
| Qwen3.6 / 3.8-27B | hybrid linear (1 in 4 layers full) | 32,768 | 1.07 GB | 4.29 GB |
| gpt-oss-120b | GQA, half sliding (128) | 18,432 | 604 MB | 2.42 GB |
| Qwen3.5-397B-A17B | hybrid linear | 15,360 | 503 MB | 2.01 GB |
| Kimi-K3 | MLA variant | 13,824 | 453 MB | 1.81 GB |
| Qwen3.6-35B-A3B | hybrid linear | 10,240 | 336 MB | 1.34 GB |
| GLM-5.3-Flash | MLA + sparse attention | 5,984 | 196 MB | 784 MB |
| Nemotron-3.5 (Mamba hybrid) | hybrid state-space | 4,096 | 134 MB | 537 MB |
| DeepSeek-V4-Flash | compressed | 3,440 | 113 MB | 451 MB |
| DeepSeek-V4.1-Flash | compressed | 1,600 | 52 MB | 210 MB |

---

<!-- MODEL_SOURCES_START -->
<details markdown="1">
<summary>Architecture sources: pinned publisher configurations</summary>

These primary configuration snapshots supply model dimensions and layer types. The repository stores each revision and configuration hash. Cache layout and timing remain implementation assumptions; a configuration alone does not validate them.

| Model | Publisher configuration at the recorded revision |
| --- | --- |
| Amazon-Ergo | [Amazon-FMR/Ergo-bf16 · 173c7520f36a](https://huggingface.co/Amazon-FMR/Ergo-bf16/blob/173c7520f36aca27fd694aeb5835c42b1a182827/config.json) |
| DeepSeek-V3.1 | [deepseek-ai/DeepSeek-V3.1 · c0781d039fb7](https://huggingface.co/deepseek-ai/DeepSeek-V3.1/blob/c0781d039fb7a1ba2abc4add0bdc293e92d2b8db/config.json) |
| DeepSeek V4 Flash 0731 | [deepseek-ai/DeepSeek-V4-Flash-0731 · 7872f01b1d1f](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731/blob/7872f01b1d1fe23eabc4c98b48bffcef5a386062/config.json) |
| DeepSeek-V4-Flash-Vision-Exp | [deepseek-ai/DeepSeek-V4-Flash-Vision-Exp · 6821d6ad3681](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp/blob/6821d6ad3681a4b137b066b76094fa82ebd0a380/config.json) |
| DeepSeek-V4-Pro | [deepseek-ai/DeepSeek-V4-Pro · b5968e9190ef](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro/blob/b5968e9190ef611bbf34a7229255be88a0e937c1/config.json) |
| DeepSeek-V4-Pro-0813 | [deepseek-ai/DeepSeek-V4-Pro-0813 · 72e1d3230f6c](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813/blob/72e1d3230f6c080a530b0a1d46f8eb4602340597/config.json) |
| DeepSeek-V4.1-Flash | [deepseek-ai/DeepSeek-V4.1-Flash · dba1be0a40aa](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/blob/dba1be0a40aa45a94ad051997016db3960a90277/config.json) |
| DeepSeek-V4.1-Flash-1017 | [deepseek-ai/DeepSeek-V4.1-Flash-1017 · 1bae0e108899](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017/blob/1bae0e1088993b9b82de08f59de5be5a34e42170/config.json) |
| DeepSeek-V4.1-Flash-1214 | [deepseek-ai/DeepSeek-V4.1-Flash-1214 · 1589ebaad349](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/blob/1589ebaad349c28fa53ee02584ff0b48c1728522/config.json) |
| ERNIE-5.5-Flash-Preview | [baidu/ERNIE-5.5-Flash-Preview-BF16 · 33a9925b1750](https://huggingface.co/baidu/ERNIE-5.5-Flash-Preview-BF16/blob/33a9925b17506c5ff57accac2b31a6520c951c4e/config.json) |
| Gemma-4-26B-A4B-it | [google/gemma-4-26b-a4b-it · 4d7ae4984b7d](https://huggingface.co/google/gemma-4-26b-a4b-it/blob/4d7ae4984b7db7de8f8457170b3f1a419ee76d52/config.json) |
| Gemma-4-31B-it | [google/gemma-4-31b-it · 842da3794eaa](https://huggingface.co/google/gemma-4-31b-it/blob/842da3794eaa0b77d5f08bae87a17459d91ff475/config.json) |
| GLM-4.5-Air | [zai-org/GLM-4.5-Air · a24ceef6ce4f](https://huggingface.co/zai-org/GLM-4.5-Air/blob/a24ceef6ce4f3536971efe9b778bdaa1bab18daa/config.json) |
| GLM-4.6 | [zai-org/GLM-4.6 · be72194883d9](https://huggingface.co/zai-org/GLM-4.6/blob/be72194883d968d7923a07e2f61681ea9a2826d1/config.json) |
| GLM-4.7 | [zai-org/GLM-4.7 · 602d01efcdd3](https://huggingface.co/zai-org/GLM-4.7/blob/602d01efcdd332c5238ca4bcede555defbe83eb7/config.json) |
| GLM-5 | [zai-org/GLM-5 · c183ef8c61fa](https://huggingface.co/zai-org/GLM-5/blob/c183ef8c61faee82855eca1ed9bb3a9a7ce3b0b2/config.json) |
| GLM-5.1 | [zai-org/GLM-5.1 · 26e1bd6e011f](https://huggingface.co/zai-org/GLM-5.1/blob/26e1bd6e011feb778d25ae34b09b07074139d92d/config.json) |
| GLM-5.2 | [zai-org/GLM-5.2 · cf457fa734ab](https://huggingface.co/zai-org/GLM-5.2/blob/cf457fa734ab149ffef225f80893eb38c6ff5cdc/config.json) |
| GLM-5.3 | [zai-org/GLM-5.3 · aca966e4e027](https://huggingface.co/zai-org/GLM-5.3/blob/aca966e4e02791568aa6a4ced368624b3d897f42/config.json) |
| GLM-5.3-Flash | [zai-org/GLM-5.3-Flash · eb9eb208eb0d](https://huggingface.co/zai-org/GLM-5.3-Flash/blob/eb9eb208eb0d988989d07a6a12d0fdeb5f52574a/config.json) |
| GPT-OSS 120B | [openai/gpt-oss-120b · b5c939de8f75](https://huggingface.co/openai/gpt-oss-120b/blob/b5c939de8f754692c1647ca79fbf85e8c1e70f8a/config.json) |
| Inkling | [thinkingmachines/Inkling · 828496eeae4c](https://huggingface.co/thinkingmachines/Inkling/blob/828496eeae4c243ff1a22f7f28ff83694f2f7bc9/config.json) |
| Inkling-2-Mini | [thinkingmachines/Inkling-2-Mini · 7a67ae2314b4](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6/config.json) |
| Kimi-K2-Thinking | [moonshotai/Kimi-K2-Thinking · a51ccc050d73](https://huggingface.co/moonshotai/Kimi-K2-Thinking/blob/a51ccc050d73dab088bf7b0e2dd9b30ae85a4e55/config.json) |
| Kimi-K2.5 | [moonshotai/Kimi-K2.5 · 4d01dfe0332d](https://huggingface.co/moonshotai/Kimi-K2.5/blob/4d01dfe0332d63057c186e0b262165819efb6611/config.json) |
| Kimi-K2.6 | [moonshotai/Kimi-K2.6 · 7eb5002f6aad](https://huggingface.co/moonshotai/Kimi-K2.6/blob/7eb5002f6aadc958aed6a9177b7ed26bb94011bb/config.json) |
| Kimi K3 | [moonshotai/Kimi-K3 · f831ab668142](https://huggingface.co/moonshotai/Kimi-K3/blob/f831ab66814297da540d832a5235f8e904f29d06/config.json) |
| Kimi-K3.1-Pro | [moonshotai/Kimi-K3.1-Pro · d9e99b0792a5](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/blob/d9e99b0792a5e93b78ea9bea62a68167e36ddd9e/config.json) |
| Laguna-S-2.1 | [poolside/Laguna-S-2.1 · 0f573140834b](https://huggingface.co/poolside/Laguna-S-2.1/blob/0f573140834b11cfac0c2af97a101a7a69a13e22/config.json) |
| MiMo-V2.5-Pro | [XiaomiMiMo/MiMo-V2.5-Pro · 21d1ecfecd7b](https://huggingface.co/XiaomiMiMo/MiMo-V2.5-Pro/blob/21d1ecfecd7bd70f31be25ca49d7edd21f003659/config.json) |
| MiMo-V2.6-Flash-RL | [XiaomiMiMo/MiMo-V2.6-Flash-RL · 5711b2681699](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Flash-RL/blob/5711b268169967567844e1e560e8a3966da959b1/config.json) |
| MiMo-V2.6-Pro-MOPD | [XiaomiMiMo/MiMo-V2.6-Pro-MOPD · adea8e2c5373](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Pro-MOPD/blob/adea8e2c5373181e5a973fa1ecb343cb31af214b/config.json) |
| MiMo-V2.6-Pro-RL | [XiaomiMiMo/MiMo-V2.6-Pro-RL · 73875d00b30a](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Pro-RL/blob/73875d00b30a89ef8cc353a0b60b0e9f9561952d/config.json) |
| MiniMax-M2 | [MiniMaxAI/MiniMax-M2 · 757303d492a5](https://huggingface.co/MiniMaxAI/MiniMax-M2/blob/757303d492a50514c312788b5247a4f696a4c6a3/config.json) |
| MiniMax-M2.5 | [MiniMaxAI/MiniMax-M2.5 · f710177d938e](https://huggingface.co/MiniMaxAI/MiniMax-M2.5/blob/f710177d938eff80b684d42c5aa84b382612f21f/config.json) |
| MiniMax-M2.7 | [MiniMaxAI/MiniMax-M2.7 · d494266a4aff](https://huggingface.co/MiniMaxAI/MiniMax-M2.7/blob/d494266a4affc0d2995ba1fa35c8481cbd84294b/config.json) |
| MiniMax-M3 | [MiniMaxAI/MiniMax-M3 · f0e1c1e04d40](https://huggingface.co/MiniMaxAI/MiniMax-M3/blob/f0e1c1e04d40177e4673a22097036854f536e9c0/config.json) |
| MiniMax-M3.1-Flash | [MiniMaxAI/MiniMax-M3.1-Flash · 2f33a8b9ae49](https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash/blob/2f33a8b9ae49ce7b51c994df97166a7fd059bc2e/config.json) |
| Mistral-Large-4-1T-A52B | [mistralai/Mistral-Large-4-1T-A52B · af26e7869af6](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B/blob/af26e7869af601441d5cdf75a1272469ddc3d059/config.json) |
| Muse-Glimmer-30B | [meta-models/Muse-Glimmer-30B · a4e59da52a7b](https://huggingface.co/meta-models/Muse-Glimmer-30B/blob/a4e59da52a7bc87ae7251dd5545c0dd437c44b68/config.json) |
| Muse-Spark-Open-816B-A42B | [meta-models/Muse-Spark-Open-816B-A42B · 0fb02478b025](https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B/blob/0fb02478b02565b2ce7fc57e6051c91172774ac9/config.json) |
| Nemotron-3-Ultra | [nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16 · 77df655d5e9f](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16/blob/77df655d5e9f8362164ed14dd8b48f8bce657498/config.json) |
| NVIDIA-Nemotron-3.5-Bolt-74B-A9B | [nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16 · e09a4cedb178](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16/blob/e09a4cedb1787db1760375ee5539f222cae0c672/config.json) |
| NVIDIA-Nemotron-3.5-Super-VL-120B-A12B | [nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16 · 1f8953f7f093](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16/blob/1f8953f7f0935358e3605150d22bc15df062061c/config.json) |
| Qwen3-235B-A22B | [Qwen/Qwen3-235B-A22B-Instruct-2507 · ac9c66cc9b46](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507/blob/ac9c66cc9b46af7306746a9250f23d47083d689e/config.json) |
| Qwen3-4B-Instruct-2507 | [Qwen/Qwen3-4B-Instruct-2507 · cdbee75f17c0](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/config.json) |
| Qwen3-Coder-30B-A3B-Instruct | [Qwen/Qwen3-Coder-30B-A3B-Instruct · b2cff646eb4b](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/b2cff646eb4bb1d68355c01b18ae02e7cf42d120/config.json) |
| Qwen3-VL-30B-A3B-Instruct | [Qwen/Qwen3-VL-30B-A3B-Instruct · 9c4b90e1e4ba](https://huggingface.co/Qwen/Qwen3-VL-30B-A3B-Instruct/blob/9c4b90e1e4ba969fd3b5378b57d966d725f1b86c/config.json) |
| Qwen3.5-27B | [Qwen/Qwen3.5-27B · fc05daec18b0](https://huggingface.co/Qwen/Qwen3.5-27B/blob/fc05daec18b0a78c049392ed2e771dde82bdf654/config.json) |
| Qwen3.5-35B-A3B | [Qwen/Qwen3.5-35B-A3B · 59d61f3ce65a](https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/59d61f3ce65a6d9863b86d2e96597125219dc754/config.json) |
| Qwen3.5-397B-A17B | [Qwen/Qwen3.5-397B-A17B · 8472618112ab](https://huggingface.co/Qwen/Qwen3.5-397B-A17B/blob/8472618112abcbd45acbcdc58436aff4233c23f7/config.json) |
| Qwen3.6-27B | [Qwen/Qwen3.6-27B · 6a9e13bd6fc8](https://huggingface.co/Qwen/Qwen3.6-27B/blob/6a9e13bd6fc8f0983b9b99948120bc37f49c13e9/config.json) |
| Qwen3.6-35B-A3B | [Qwen/Qwen3.6-35B-A3B · 995ad96eacd9](https://huggingface.co/Qwen/Qwen3.6-35B-A3B/blob/995ad96eacd98c81ed38be0c5b274b04031597b0/config.json) |
| Qwen3.8-2.4T-A95B | [Qwen/Qwen3.8-2.4T-A95B · 207bd685a7e3](https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B/blob/207bd685a7e3696cfaff12ded7c6a7ea0f88c996/config.json) |
| Qwen3.8-27B | [Qwen/Qwen3.8-27B · 1d4bf0f2ff60](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/config.json) |
| Qwen3.8-Flash-Next | [Qwen/Qwen3.8-Flash-Next · de4b8e4d43b9](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/de4b8e4d43b917e7706784d8bb445c9af86a3540/config.json) |
| Qwen4-35B-A3B | [Qwen/Qwen4-35B-A3B · 849378c8db0d](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/849378c8db0d4537b7c6731738147378729d8920/config.json) |
| Ripple-65B-Preview | [ricursiveAI/Ripple-65B-Preview · 4f872a1ef137](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/4f872a1ef1376a1962c56bab6d874d017be7eb96/config.json) |
| Step-5-Preview | [stepfun-ai/Step-5-Preview · 364b3b03fed2](https://huggingface.co/stepfun-ai/Step-5-Preview/blob/364b3b03fed2477aa0953fe855a2c4c8c48ee3cc/config.json) |
| Tencent-Hy3 | [tencent/Hy3 · a960ebc3da32](https://huggingface.co/tencent/Hy3/blob/a960ebc3da325ba167f069f76c41eb62c9280d22/config.json) |
| Tencent-Hy4-flash | [tencent/Hy4-flash · eccd3123eec7](https://huggingface.co/tencent/Hy4-flash/blob/eccd3123eec73f2040f4c9ed0de1883593470510/config.json) |
| Tencent-Hy4-preview | [tencent/Hy4-preview · 705d81ee5156](https://huggingface.co/tencent/Hy4-preview/blob/705d81ee51566a186d645b74c974d642ef2828fe/config.json) |

</details>
<!-- MODEL_SOURCES_END -->

## Appendix B. The Long-Prompt Measurements {#appendix-measurements}

<!-- APPENDIX_B -->


Every first-batch cell the estimator uses, including repeats, in source order. The run records also hold cells it does not use: an acceptance ladder of 2 December with 6–27% of prompt tokens served from cache (Section 8.3), one further document cell and several 128-token repeats. One user; each value is the mean of two or three requests (their spread is in Section 8.4 and the run records). Padded, real-document and code prompts are described in Section 8.2; a 128-token bridge is a unique-prefix measurement of the row's own build (Section 8.5). A dash is a value not measured, or one excluded with its cause kept in the source record. Decode speed is 1000 ÷ the stored ITL in milliseconds.

| Configuration | Prompt tokens | Answer tokens | Speculation | Prompt | KV cache | TTFT (ms) | Decode (tok/s) |
| --- | ---: | ---: | --- | --- | --- | ---: | ---: |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | 4,096 | 16 | on | padded | FP8 | 1,875 | — |
|  | 16,384 | 16 | on | padded |  | 10,181 | — |
|  | 65,536 | 16 | on | padded |  | 54,208 | — |
|  | 32,768 | 256 | on | padded |  | 22,804 | 28.4 |
|  | 1,024 | 256 | on | padded |  | 504 | 34.2 |
|  | 1,024 | 256 | off | padded |  | 444 | 11.1 |
|  | 32,768 | 256 | off | padded |  | 19,708 | 10.6 |
|  | 1,106 | 256 | on | real document |  | 543 | 30.8 |
|  | 958 | 256 | on | code |  | 416 | 26.3 |
|  | 4,335 | 256 | on | real document |  | 1,971 | 27.1 |
|  | 17,854 | 256 | on | real document |  | 9,631 | 26.5 |
|  | 36,889 | 256 | on | real document |  | 22,713 | 30.5 |
|  | 74,518 | 256 | on | real document |  | 56,963 | 29.2 |
|  | 4,096 | 256 | on | padded |  | 1,881 | 32.8 |
|  | 16,384 | 256 | on | padded |  | 8,953 | 31.9 |
|  | 65,536 | 256 | on | padded |  | 48,257 | 30.7 |
|  | 4,096 | 256 | off | padded |  | 1,815 | 11.0 |
|  | 16,384 | 256 | off | padded |  | 8,938 | 10.8 |
|  | 65,536 | 256 | off | padded |  | 47,705 | 10.1 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | 128 | 128 | on | 128-token bridge | BF16 | 334 | 36.2 |
|  | 4,096 | 16 | on | padded |  | 1,859 | — |
|  | 16,384 | 16 | on | padded |  | 7,072 | — |
|  | 65,536 | 16 | on | padded |  | 29,184 | — |
|  | 32,768 | 256 | on | padded |  | 14,693 | 23.6 |
|  | 1,024 | 256 | on | padded |  | 661 | 26.0 |
|  | 1,024 | 256 | off | padded |  | — | 16.9 |
|  | 32,768 | 256 | off | padded |  | 16,627 | 16.8 |
|  | 1,105 | 256 | on | real document |  | 1,329 | 22.6 |
|  | 957 | 256 | on | code |  | 781 | 18.5 |
|  | 4,334 | 256 | on | real document |  | 2,847 | 24.0 |
|  | 17,855 | 256 | on | real document |  | 10,397 | 22.1 |
|  | 36,889 | 256 | on | real document |  | 20,987 | 22.5 |
|  | 74,520 | 256 | on | real document |  | 45,193 | 23.4 |
|  | 4,096 | 256 | on | padded |  | 3,121 | 24.7 |
|  | 16,384 | 256 | on | padded |  | 7,117 | 24.9 |
|  | 65,536 | 256 | on | padded |  | 29,245 | 24.4 |
|  | 4,096 | 256 | off | padded |  | — | 16.8 |
|  | 16,384 | 256 | off | padded |  | 7,380 | 16.5 |
|  | 65,536 | 256 | off | padded |  | 28,444 | 16.7 |
|  | 1,105 | 256 | on | real document |  | 850 | 23.4 |
|  | 4,096 | 256 | on | padded |  | 1,836 | 25.8 |
|  | 16,384 | 256 | on | padded |  | 7,359 | 24.6 |
|  | 17,854 | 256 | on | real document |  | 14,902 | 21.3 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | 4,096 | 16 | on | padded | FP8 | 1,688 | — |
|  | 16,384 | 16 | on | padded |  | 7,079 | — |
|  | 65,536 | 16 | on | padded |  | 27,850 | — |
|  | 32,768 | 256 | on | padded |  | 13,585 | 26.7 |
|  | 1,024 | 256 | on | padded |  | 619 | 29.6 |
|  | 1,024 | 256 | off | padded |  | 724 | 30.0 |
|  | 32,768 | 256 | off | padded |  | 14,492 | 27.9 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | 128 | 128 | on | 128-token bridge | FP8 | 499 | 32.9 |
|  | 4,096 | 16 | on | padded |  | 2,415 | — |
|  | 16,384 | 16 | on | padded |  | 10,251 | — |
|  | 65,536 | 16 | on | padded |  | 53,997 | — |
|  | 32,768 | 256 | on | padded |  | 22,638 | 22.1 |
|  | 1,024 | 256 | on | padded |  | 742 | 22.6 |
|  | 1,024 | 256 | off | padded |  | 789 | 26.5 |
|  | 32,768 | 256 | off | padded |  | 16,628 | 25.8 |
|  | 1,029 | 256 | on | real document |  | 976 | 35.2 |
|  | 850 | 256 | on | code |  | 692 | 28.6 |
|  | 4,181 | 256 | on | real document |  | 2,506 | 39.1 |
|  | 17,249 | 256 | on | real document |  | 10,608 | 37.0 |
|  | 35,800 | 256 | on | real document |  | 24,846 | 29.9 |
|  | 72,642 | 256 | on | real document |  | 61,824 | 32.5 |
|  | 4,096 | 256 | off | padded |  | 2,458 | 26.6 |
|  | 16,384 | 256 | off | padded |  | 7,444 | 25.8 |
|  | 65,536 | 256 | off | padded |  | 40,786 | 24.7 |
|  | 1,029 | 256 | on | real document |  | 803 | 34.5 |
|  | 4,096 | 256 | on | padded |  | 2,432 | 22.6 |
|  | 16,384 | 256 | on | padded |  | 10,520 | 24.1 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | 128 | 128 | on | 128-token bridge | FP8 | 407 | 54.3 |
|  | 4,096 | 16 | on | padded |  | 1,679 | — |
|  | 16,384 | 16 | on | padded |  | 5,357 | — |
|  | 65,536 | 16 | on | padded |  | 26,401 | — |
|  | 32,768 | 256 | on | padded |  | 11,403 | 29.0 |
|  | 1,024 | 256 | on | padded |  | 481 | 37.5 |
|  | 1,029 | 256 | on | real document |  | 765 | 49.8 |
|  | 852 | 256 | on | code |  | 647 | 38.9 |
|  | 4,182 | 256 | on | real document |  | 1,482 | 56.2 |
|  | 17,250 | 256 | on | real document |  | 5,619 | 48.1 |
|  | 35,800 | 256 | on | real document |  | 12,634 | 49.5 |
|  | 72,643 | 256 | on | real document |  | 30,548 | 32.7 |
|  | 4,096 | 256 | off | padded |  | 1,370 | 37.3 |
|  | 16,384 | 256 | off | padded |  | 4,988 | 36.6 |
|  | 65,536 | 256 | off | padded |  | 27,928 | 34.8 |
|  | 1,030 | 256 | on | real document |  | 499 | 51.0 |
|  | 4,096 | 256 | on | padded |  | 1,459 | 37.2 |
|  | 16,384 | 256 | on | padded |  | 5,604 | 37.0 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | 4,096 | 16 | on | padded | BF16 | 2,680 | — |
|  | 16,384 | 16 | on | padded |  | 5,786 | — |
|  | 65,536 | 16 | on | padded |  | 26,533 | — |
|  | 32,768 | 256 | on | padded |  | 12,319 | 46.7 |
|  | 1,024 | 256 | on | padded |  | — | 44.2 |
|  | 1,024 | 256 | off | padded |  | — | 39.4 |
|  | 32,768 | 256 | off | padded |  | 12,714 | 33.9 |
| DeepSeek-V4.1-Flash-1017, FP8, 4× DGX Spark, TP4, vLLM, DSpark, 5 drafted | 65,536 | 16 | on | padded | BF16 | 33,752 | — |
|  | 1,024 | 256 | off | padded |  | 863 | 15.4 |
|  | 32,768 | 256 | off | padded |  | 16,734 | 15.4 |
|  | 986 | 256 | on | real document |  | 1,353 | 49.8 |
|  | 861 | 256 | on | code |  | 905 | 44.1 |
|  | 3,999 | 256 | on | real document |  | 2,559 | 49.8 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | 128 | 128 | off | 128-token bridge | BF16 | 178 | 9.5 |
|  | 1,106 | 256 | off | real document |  | 472 | 9.4 |
|  | 958 | 256 | off | code |  | 465 | 9.4 |
|  | 4,334 | 256 | off | real document |  | 1,668 | 9.3 |
|  | 17,853 | 256 | off | real document |  | 7,364 | 9.0 |
|  | 36,889 | 256 | off | real document |  | 17,619 | 8.9 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | 128 | 128 | off | padded | BF16 | 123 | 12.7 |
|  | 1,024 | 256 | off | padded |  | 315 | 12.6 |
|  | 4,096 | 256 | off | padded |  | 1,286 | 12.5 |
|  | 16,384 | 256 | off | padded |  | 5,791 | 12.0 |
|  | 17,854 | 256 | off | real document |  | 6,421 | 11.9 |
|  | 36,889 | 256 | off | real document |  | 15,402 | 11.2 |
|  | 74,520 | 256 | off | real document |  | 39,128 | 10.0 |
|  | 32,768 | 256 | off | padded |  | 13,392 | 11.3 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | 128 | 128 | off | padded | BF16 | 170 | 8.0 |
|  | 1,024 | 256 | off | padded |  | 482 | 8.0 |
|  | 4,096 | 256 | off | padded |  | 1,829 | 8.0 |
|  | 16,384 | 256 | off | padded |  | 7,961 | 7.8 |
|  | 17,854 | 256 | off | real document |  | 8,608 | 7.7 |
|  | 36,890 | 256 | off | real document |  | 19,835 | 7.4 |
|  | 74,520 | 256 | off | real document |  | 48,340 | 6.9 |

<!-- /APPENDIX_B -->

---

## Appendix C. Validation Points {#appendix-validation}

<!-- APPENDIX_C -->


Every leave-one-out and length-test point of Section 9.7, from v1.0. Predictions come from the held-out fit; measured TTFT is the stored mean and measured TPS is 1000 ÷ the stored ITL. The last column divides measured by predicted. The length test hides every cell above 18K tokens from every fit and evaluates 32K and above. Transfer hides every build and TP size of the model. Each check starts from the configuration's 128-token anchor, or from the build's own 128-token cell where the row was measured with another build; plain-decode length checks of speculative rows start from their shortest speculation-off point.

**Length extrapolation**

| Configuration | Metric | Speculation | Prompt tokens | Prompt | Predicted | Measured | Measured ÷ predicted |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TPS | on | 32,768 | padded | 41.0 | 46.7 | ×1.14 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TPS | off | 32,768 | padded | 36.3 | 33.9 | ×0.93 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 32,768 | padded | 10,894.8 | 12,319.0 | ×1.13 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 65,536 | padded | 22,015.6 | 26,533.0 | ×1.21 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 32,768 | padded | 21.5 | 22.1 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 35,800 | real document | 33.0 | 29.9 | ×0.91 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 72,642 | real document | 32.5 | 32.5 | ×1.00 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | off | 32,768 | padded | 26.0 | 25.8 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | off | 65,536 | padded | 25.5 | 24.7 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 32,768 | padded | 20,210.4 | 22,638.0 | ×1.12 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 35,800 | real document | 22,419.4 | 24,846.0 | ×1.11 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 65,536 | padded | 42,087.3 | 53,997.0 | ×1.28 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 72,642 | real document | 47,093.3 | 61,824.0 | ×1.31 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 32,768 | padded | 35.7 | 29.0 | ×0.81 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 35,800 | real document | 48.0 | 49.5 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 72,643 | real document | 47.5 | 32.7 | ×0.69 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 32,768 | padded | 10,329.7 | 11,403.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 35,800 | real document | 11,448.4 | 12,634.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 65,536 | padded | 21,421.3 | 26,401.0 | ×1.23 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 72,643 | real document | 23,957.8 | 30,548.0 | ×1.28 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TPS | on | 32,768 | padded | 28.0 | 26.7 | ×0.95 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TPS | off | 32,768 | padded | 29.1 | 27.9 | ×0.96 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 32,768 | padded | 16,564.1 | 13,585.0 | ×0.82 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 65,536 | padded | 33,119.5 | 27,850.0 | ×0.84 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 36,890 | real document | 7.4 | 7.4 | ×0.99 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 74,520 | real document | 6.9 | 6.9 | ×0.99 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TTFT (ms) | off | 36,890 | real document | 19,110.8 | 19,835.0 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TTFT (ms) | off | 74,520 | real document | 43,015.9 | 48,340.0 | ×1.12 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 32,768 | padded | 31.8 | 28.4 | ×0.89 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 36,889 | real document | 28.6 | 30.5 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 65,536 | padded | 30.8 | 30.7 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 74,518 | real document | 27.6 | 29.2 | ×1.06 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | off | 32,768 | padded | 10.6 | 10.6 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | off | 65,536 | padded | 10.2 | 10.1 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 32,768 | padded | 11.4 | 11.3 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 36,889 | real document | 11.3 | 11.2 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 74,520 | real document | 10.1 | 10.0 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TTFT (ms) | off | 32,768 | padded | 12,420.2 | 13,392.0 | ×1.08 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TTFT (ms) | off | 36,889 | real document | 14,276.5 | 15,402.0 | ×1.08 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TTFT (ms) | off | 74,520 | real document | 33,263.5 | 39,128.0 | ×1.18 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | TPS | off | 36,889 | real document | 8.9 | 8.9 | ×1.01 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | TTFT (ms) | off | 36,889 | real document | 14,308.5 | 17,619.0 | ×1.23 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 32,768 | padded | 24.9 | 23.6 | ×0.95 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 36,889 | real document | 22.0 | 22.5 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 65,536 | padded | 24.9 | 24.4 | ×0.98 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 74,520 | real document | 22.0 | 23.4 | ×1.06 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | off | 32,768 | padded | 16.9 | 16.8 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | off | 65,536 | padded | 16.9 | 16.7 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 32,768 | padded | 15,532.2 | 14,693.0 | ×0.95 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 36,889 | real document | 17,819.3 | 20,987.0 | ×1.18 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 65,536 | padded | 31,168.1 | 29,184.0 | ×0.94 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 65,536 | padded | 31,168.1 | 29,245.0 | ×0.94 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 74,520 | real document | 35,721.0 | 45,193.0 | ×1.27 |

**Whole-model transfer**

| Configuration | Metric | Speculation | Prompt tokens | Prompt | Predicted | Measured | Measured ÷ predicted |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TPS | on | 1,024 | padded | 39.1 | 44.2 | ×1.13 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TPS | on | 32,768 | padded | 33.8 | 46.7 | ×1.38 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 4,096 | padded | 1,504.1 | 2,680.0 | ×1.78 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 16,384 | padded | 5,320.7 | 5,786.0 | ×1.09 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 32,768 | padded | 10,812.4 | 12,319.0 | ×1.14 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 65,536 | padded | 22,898.9 | 26,533.0 | ×1.16 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 1,024 | padded | 23.4 | 22.6 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 1,029 | real document | 18.3 | 35.2 | ×1.93 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 1,029 | real document | 18.3 | 34.5 | ×1.89 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 4,096 | padded | 22.9 | 22.6 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 4,181 | real document | 17.8 | 39.1 | ×2.19 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 16,384 | padded | 22.1 | 24.1 | ×1.09 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 17,249 | real document | 17.2 | 37.0 | ×2.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 32,768 | padded | 22.1 | 22.1 | ×1.00 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 35,800 | real document | 17.3 | 29.9 | ×1.73 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TPS | on | 72,642 | real document | 17.6 | 32.5 | ×1.85 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 1,024 | padded | 823.4 | 742.0 | ×0.90 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 1,029 | real document | 825.8 | 976.0 | ×1.18 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 1,029 | real document | 825.8 | 803.0 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 4,096 | padded | 2,345.8 | 2,415.0 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 4,096 | padded | 2,345.8 | 2,432.0 | ×1.04 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 4,181 | real document | 2,388.4 | 2,506.0 | ×1.05 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 16,384 | padded | 9,165.2 | 10,251.0 | ×1.12 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 16,384 | padded | 9,165.2 | 10,520.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 17,249 | real document | 10,036.0 | 10,608.0 | ×1.06 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 32,768 | padded | 19,347.1 | 22,638.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 35,800 | real document | 21,585.8 | 24,846.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 65,536 | padded | 42,534.6 | 53,997.0 | ×1.27 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 72,642 | real document | 48,112.5 | 61,824.0 | ×1.28 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 1,024 | padded | 43.2 | 37.5 | ×0.87 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 1,029 | real document | 33.7 | 49.8 | ×1.48 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 1,030 | real document | 33.6 | 51.0 | ×1.52 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 4,096 | padded | 42.1 | 37.2 | ×0.88 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 4,182 | real document | 32.8 | 56.2 | ×1.71 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 16,384 | padded | 40.7 | 37.0 | ×0.91 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 17,250 | real document | 31.8 | 48.1 | ×1.51 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 32,768 | padded | 40.7 | 29.0 | ×0.71 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 35,800 | real document | 31.9 | 49.5 | ×1.55 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TPS | on | 72,643 | real document | 32.4 | 32.7 | ×1.01 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 1,024 | padded | 483.8 | 481.0 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 1,029 | real document | 485.0 | 765.0 | ×1.58 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 1,030 | real document | 485.3 | 499.0 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 4,096 | padded | 1,245.3 | 1,679.0 | ×1.35 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 4,096 | padded | 1,245.3 | 1,459.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 4,182 | real document | 1,266.9 | 1,482.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 16,384 | padded | 4,656.4 | 5,357.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 16,384 | padded | 4,656.4 | 5,604.0 | ×1.20 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 17,250 | real document | 5,092.1 | 5,619.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 32,768 | padded | 9,749.1 | 11,403.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 35,800 | real document | 10,868.8 | 12,634.0 | ×1.16 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 65,536 | padded | 21,346.4 | 26,401.0 | ×1.24 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | on | 72,643 | real document | 24,136.6 | 30,548.0 | ×1.27 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TPS | on | 1,024 | padded | 28.7 | 29.6 | ×1.03 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TPS | on | 32,768 | padded | 27.5 | 26.7 | ×0.97 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 1,024 | padded | 927.6 | 619.0 | ×0.67 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 4,096 | padded | 2,477.3 | 1,688.0 | ×0.68 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 16,384 | padded | 9,016.0 | 7,079.0 | ×0.79 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 32,768 | padded | 18,006.0 | 13,585.0 | ×0.75 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | on | 65,536 | padded | 36,272.8 | 27,850.0 | ×0.77 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 1,024 | padded | 8.0 | 8.0 | ×1.00 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 4,096 | padded | 7.9 | 8.0 | ×1.01 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 16,384 | padded | 7.4 | 7.8 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 17,854 | real document | 7.4 | 7.7 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 36,890 | real document | 6.8 | 7.4 | ×1.08 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 74,520 | real document | 5.9 | 6.9 | ×1.17 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 958 | code | 40.4 | 26.3 | ×0.65 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 1,024 | padded | 44.1 | 34.2 | ×0.78 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 1,106 | real document | 51.9 | 30.8 | ×0.59 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 4,096 | padded | 43.4 | 32.8 | ×0.76 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 4,335 | real document | 50.8 | 27.1 | ×0.53 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 16,384 | padded | 39.3 | 31.9 | ×0.81 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 17,854 | real document | 45.3 | 26.5 | ×0.58 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 32,768 | padded | 36.2 | 28.4 | ×0.78 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 36,889 | real document | 40.8 | 30.5 | ×0.75 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 65,536 | padded | 32.0 | 30.7 | ×0.96 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TPS | on | 74,518 | real document | 34.6 | 29.2 | ×0.84 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 1,024 | padded | 12.6 | 12.6 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 4,096 | padded | 12.3 | 12.5 | ×1.02 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 16,384 | padded | 11.2 | 12.0 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 17,854 | real document | 11.1 | 11.9 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 32,768 | padded | 10.1 | 11.3 | ×1.12 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 36,889 | real document | 9.9 | 11.2 | ×1.13 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, no speculation | TPS | off | 74,520 | real document | 8.0 | 10.0 | ×1.25 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | TPS | off | 958 | code | 9.7 | 9.4 | ×0.97 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | TPS | off | 1,106 | real document | 9.7 | 9.4 | ×0.97 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | TPS | off | 4,334 | real document | 9.5 | 9.3 | ×0.98 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | TPS | off | 17,853 | real document | 8.8 | 9.0 | ×1.02 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, no speculation | TPS | off | 36,889 | real document | 8.0 | 8.9 | ×1.12 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 957 | code | 23.4 | 18.5 | ×0.79 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 1,024 | padded | 24.8 | 26.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 1,105 | real document | 30.0 | 22.6 | ×0.75 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 1,105 | real document | 30.0 | 23.4 | ×0.78 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 4,096 | padded | 24.7 | 24.7 | ×1.00 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 4,096 | padded | 24.7 | 25.8 | ×1.04 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 4,334 | real document | 29.9 | 24.0 | ×0.80 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 16,384 | padded | 24.2 | 24.9 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 16,384 | padded | 24.2 | 24.6 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 17,854 | real document | 29.2 | 21.3 | ×0.73 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 17,855 | real document | 29.2 | 22.1 | ×0.75 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 32,768 | padded | 23.8 | 23.6 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 36,889 | real document | 28.8 | 22.5 | ×0.78 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 65,536 | padded | 24.0 | 24.4 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TPS | on | 74,520 | real document | 29.0 | 23.4 | ×0.81 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 957 | code | 582.7 | 781.0 | ×1.34 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 1,024 | padded | 605.7 | 661.0 | ×1.09 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 1,105 | real document | 633.6 | 1,329.0 | ×2.10 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 1,105 | real document | 633.6 | 850.0 | ×1.34 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 4,096 | padded | 1,686.0 | 1,859.0 | ×1.10 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 4,096 | padded | 1,686.0 | 3,121.0 | ×1.85 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 4,096 | padded | 1,686.0 | 1,836.0 | ×1.09 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 4,334 | real document | 2,094.2 | 2,847.0 | ×1.36 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 16,384 | padded | 7,008.6 | 7,072.0 | ×1.01 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 16,384 | padded | 7,008.6 | 7,117.0 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 16,384 | padded | 7,008.6 | 7,359.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 17,854 | real document | 7,854.2 | 14,902.0 | ×1.90 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 17,855 | real document | 7,854.5 | 10,397.0 | ×1.32 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 32,768 | padded | 14,128.8 | 14,693.0 | ×1.04 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 36,889 | real document | 16,246.0 | 20,987.0 | ×1.29 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 65,536 | padded | 28,448.9 | 29,184.0 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 65,536 | padded | 28,448.9 | 29,245.0 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | on | 74,520 | real document | 32,655.1 | 45,193.0 | ×1.38 |

**Length extrapolation: the slower SGLang build of Qwen3.8-27B**

| Configuration | Metric | Speculation | Prompt tokens | Prompt | Predicted | Measured | Measured ÷ predicted |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TTFT (ms) | on | 32,768 | padded | 12,468.2 | 22,804.0 | ×1.83 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TTFT (ms) | on | 36,889 | real document | 14,304.1 | 22,713.0 | ×1.59 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TTFT (ms) | on | 65,536 | padded | 28,207.1 | 54,208.0 | ×1.92 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TTFT (ms) | on | 65,536 | padded | 28,207.1 | 48,257.0 | ×1.71 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TTFT (ms) | on | 74,518 | real document | 33,187.9 | 56,963.0 | ×1.72 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TTFT (ms) | off | 32,768 | padded | 12,468.2 | 19,708.0 | ×1.58 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 drafted | TTFT (ms) | off | 65,536 | padded | 28,207.1 | 47,705.0 | ×1.69 |

**Length extrapolation: cells with the other speculation setting (diagnostic, not scored)**

| Configuration | Metric | Speculation | Prompt tokens | Prompt | Predicted | Measured | Measured ÷ predicted |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | off | 32,768 | padded | 10,894.8 | 12,714.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 32,768 | padded | 20,210.4 | 16,628.0 | ×0.82 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 65,536 | padded | 42,087.3 | 40,786.0 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 65,536 | padded | 21,421.3 | 27,928.0 | ×1.30 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | off | 32,768 | padded | 16,564.1 | 14,492.0 | ×0.87 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | off | 32,768 | padded | 15,532.2 | 16,627.0 | ×1.07 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | off | 65,536 | padded | 31,168.1 | 28,444.0 | ×0.91 |

**Whole-model transfer: cells with the other speculation setting (diagnostic, not scored)**

| Configuration | Metric | Speculation | Prompt tokens | Prompt | Predicted | Measured | Measured ÷ predicted |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 drafted | TTFT (ms) | off | 32,768 | padded | 10,812.4 | 12,714.0 | ×1.18 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 1,024 | padded | 823.4 | 789.0 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 4,096 | padded | 2,345.8 | 2,458.0 | ×1.05 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 16,384 | padded | 9,165.2 | 7,444.0 | ×0.81 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 32,768 | padded | 19,347.1 | 16,628.0 | ×0.86 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 65,536 | padded | 42,534.6 | 40,786.0 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 4,096 | padded | 1,245.3 | 1,370.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 16,384 | padded | 4,656.4 | 4,988.0 | ×1.07 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 drafted | TTFT (ms) | off | 65,536 | padded | 21,346.4 | 27,928.0 | ×1.31 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | off | 1,024 | padded | 927.6 | 724.0 | ×0.78 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 drafted | TTFT (ms) | off | 32,768 | padded | 18,006.0 | 14,492.0 | ×0.80 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | off | 16,384 | padded | 7,008.6 | 7,380.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | off | 32,768 | padded | 14,128.8 | 16,627.0 | ×1.18 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 drafted | TTFT (ms) | off | 65,536 | padded | 28,448.9 | 28,444.0 | ×1.00 |

<!-- /APPENDIX_C -->

**The second batch: every scored cell of Section 10**

Estimates are v1.0's, from the same-session anchor and at the measured prompt length. The last column gives measured ÷ estimated when the anchor is the published Explorer row instead.

<!-- SECOND_BATCH_CELLS -->

| Configuration | Metric | Prompt tokens | Predicted | Measured | Measured ÷ predicted | With the published anchor |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 1,029 | 427 | 382 | ×0.89 | ×0.74 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 4,056 | 1,660 | 1,980 | ×1.19 | ×1.13 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 16,384 | 8,620 | 14,723 | ×1.71 | ×1.69 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 32,797 | 22,627 | 48,843 | ×2.16 | ×2.15 |
| T1, Gemma-4-31B NVFP4 | TPS, plain | 1,029 | 11.3 | 11.2 | ×0.99 | ×1.05 |
| T1, Gemma-4-31B NVFP4 | TPS, plain | 4,056 | 11.2 | 11.1 | ×0.99 | ×1.04 |
| T1, Gemma-4-31B NVFP4 | TPS, plain | 16,384 | 11.0 | 10.7 | ×0.98 | ×1.02 |
| T1, Gemma-4-31B NVFP4 | TPS, plain | 32,797 | 10.6 | 10.1 | ×0.95 | ×1.00 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 1,036 | 72 | 70 | ×0.97 | ×0.82 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 4,035 | 320 | 281 | ×0.88 | ×0.85 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 16,389 | 3,018 | 1,861 | ×0.62 | ×0.61 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 32,828 | 10,725 | 5,733 | ×0.53 | ×0.53 |
| T2, Qwen3-4B NVFP4 | TPS, plain | 1,036 | 64.2 | 63.8 | ×0.99 | ×1.29 |
| T2, Qwen3-4B NVFP4 | TPS, plain | 4,035 | 60.6 | 59.9 | ×0.99 | ×1.27 |
| T2, Qwen3-4B NVFP4 | TPS, plain | 16,389 | 49.3 | 48.9 | ×0.99 | ×1.22 |
| T2, Qwen3-4B NVFP4 | TPS, plain | 32,828 | 39.6 | 39.0 | ×0.99 | ×1.17 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 1,042 | 1,224 | 950 | ×0.78 | ×0.64 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 4,034 | 3,712 | 2,975 | ×0.80 | ×0.75 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 16,367 | 14,844 | 11,763 | ×0.79 | ×0.78 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 32,803 | 31,574 | 24,217 | ×0.77 | ×0.76 |
| T3, Muse-Glimmer-30B BF16 | TPS, plain | 1,042 | 4.3 | 4.2 | ×0.99 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, plain | 4,034 | 4.3 | 4.3 | ×1.00 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, plain | 16,367 | 4.3 | 4.3 | ×1.00 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, plain | 32,803 | 4.3 | 4.2 | ×1.00 | ×0.17 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 1,030 | 994 | 352 | ×0.35 | ×0.34 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 4,056 | 3,673 | 767 | ×0.21 | ×0.21 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 16,384 | 15,280 | 3,222 | ×0.21 | ×0.21 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 32,796 | 32,263 | 7,863 | ×0.24 | ×0.24 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 65,505 | 69,306 | 20,185 | ×0.29 | ×0.29 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculative | 1,030 | 30.8 | 36.6 | ×1.19 | ×1.37 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculative | 4,056 | 30.7 | 32.2 | ×1.05 | ×1.21 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculative | 16,384 | 29.2 | 32.3 | ×1.11 | ×1.28 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculative | 32,796 | 28.4 | 32.0 | ×1.12 | ×1.29 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculative | 65,505 | 28.0 | 30.1 | ×1.08 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 1,037 | 474 | 333 | ×0.70 | ×0.75 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 4,041 | 1,496 | 851 | ×0.57 | ×0.58 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 16,381 | 6,315 | 3,351 | ×0.53 | ×0.53 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 32,853 | 14,167 | 7,318 | ×0.52 | ×0.52 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 65,487 | 33,125 | 19,302 | ×0.58 | ×0.58 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculative | 1,037 | 61.4 | 64.8 | ×1.06 | ×1.13 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculative | 4,041 | 60.8 | 62.5 | ×1.03 | ×1.10 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculative | 16,381 | 57.1 | 66.1 | ×1.16 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculative | 32,853 | 54.8 | 63.6 | ×1.16 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculative | 65,487 | 52.1 | 62.4 | ×1.20 | ×1.27 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 1,035 | 553 | 415 | ×0.75 | ×0.81 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 4,035 | 1,575 | 915 | ×0.58 | ×0.60 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 16,376 | 6,901 | 3,520 | ×0.51 | ×0.51 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 32,822 | 16,550 | 8,157 | ×0.49 | ×0.49 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 65,468 | 41,821 | 21,078 | ×0.50 | ×0.50 |
| T6, gpt-oss-120b MXFP4 | TPS, plain | 1,035 | 35.5 | 34.9 | ×0.98 | ×0.58 |
| T6, gpt-oss-120b MXFP4 | TPS, plain | 4,035 | 34.9 | 34.7 | ×0.99 | ×0.59 |
| T6, gpt-oss-120b MXFP4 | TPS, plain | 16,376 | 32.5 | 33.6 | ×1.03 | ×0.64 |
| T6, gpt-oss-120b MXFP4 | TPS, plain | 32,822 | 29.8 | 32.2 | ×1.08 | ×0.71 |
| T6, gpt-oss-120b MXFP4 | TPS, plain | 65,468 | 25.5 | 29.8 | ×1.17 | ×0.82 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 1,029 | 325 | 281 | ×0.86 | ×0.96 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 4,055 | 943 | 1,357 | ×1.44 | ×1.49 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 16,383 | 4,429 | 8,685 | ×1.96 | ×1.97 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 32,796 | 11,439 | 27,276 | ×2.38 | ×2.39 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, plain | 1,029 | 18.6 | 18.5 | ×0.99 | ×0.95 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, plain | 4,055 | 18.5 | 18.3 | ×0.99 | ×0.95 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, plain | 16,383 | 18.2 | 17.6 | ×0.97 | ×0.93 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, plain | 32,796 | 17.7 | 16.7 | ×0.94 | ×0.91 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 1,037 | 1,252 | 518 | ×0.41 | ×0.41 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 4,040 | 4,380 | 1,366 | ×0.31 | ×0.31 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 16,384 | 17,837 | 5,368 | ×0.30 | ×0.30 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 32,852 | 37,078 | 11,330 | ×0.31 | ×0.31 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 65,488 | 77,364 | 26,643 | ×0.34 | ×0.34 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, plain | 1,037 | 43.0 | 43.5 | ×1.01 | ×1.04 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, plain | 4,040 | 42.6 | 42.6 | ×1.00 | ×1.03 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, plain | 16,384 | 41.0 | 42.6 | ×1.04 | ×1.07 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, plain | 32,852 | 39.1 | 40.4 | ×1.03 | ×1.06 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, plain | 65,488 | 35.8 | 39.1 | ×1.09 | ×1.12 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 1,019 | 889 | 704 | ×0.79 | ×0.87 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 8,168 | 4,806 | 3,046 | ×0.63 | ×0.64 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 32,817 | 20,075 | 28,450 | ×1.42 | ×1.42 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, speculative | 1,019 | 38.5 | 33.6 | ×0.87 | ×0.86 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, speculative | 8,168 | 37.7 | 24.5 | ×0.65 | ×0.64 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, speculative | 32,817 | 36.6 | 15.7 | ×0.43 | ×0.43 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 1,037 | 256 | 137 | ×0.53 | ×0.54 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 4,035 | 1,004 | 402 | ×0.40 | ×0.40 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 16,391 | 6,451 | 2,518 | ×0.39 | ×0.39 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 32,830 | 19,147 | 7,770 | ×0.41 | ×0.41 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 65,474 | 62,901 | 26,245 | ×0.42 | ×0.42 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, plain | 1,037 | 73.2 | 74.2 | ×1.01 | ×1.15 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, plain | 4,035 | 66.5 | 71.1 | ×1.07 | ×1.20 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, plain | 16,391 | 48.3 | 59.9 | ×1.24 | ×1.35 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, plain | 32,830 | 35.4 | 49.5 | ×1.40 | ×1.49 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, plain | 65,474 | 23.1 | 37.0 | ×1.60 | ×1.67 |

<!-- /SECOND_BATCH_CELLS -->

**Reproducing the tables.** From a checkout of the repository:

```bash
python3 _tools/llm_estimate.py --dry-run --report    # recompute the fit and every evaluation point
python3 _tools/llm_estimate.py --check               # the Explorer's estimates match the stored data
python3 _tools/llm_estimate.py --audit               # every slow measurement has a recorded cause
python3 _tools/paper_figures/update_inference_tables.py --check   # this paper's tables match
python3 _tools/estimator_validation.py               # Section 10, and the 16K check of Section 11.3
python3 _tools/test_llm_estimate.py                  # regression tests
```

An explained audit flag remains an observed discrepancy; passing the audit is not a statistical accuracy guarantee.

---

## Appendix D. The Layer-by-Layer Terms {#appendix-attention}

Every layer of a model is described once, from its `config.json`: query heads H, KV heads, key width d_k, value width d_v, projections, and the window or selection K. Both the prefill arithmetic and the cache reads of a decode step are summed from that description. These are derived approximations of what kernels do, not measured traffic.

**Prefill.** Over an N-token prompt the attention layers cost

```
attention_flops(N) = N² × Σ over layers of pair  +  Σ over layers of per_key × keys(K, N)
keys(K, N) = N² ÷ 2            while N ≤ K
           = K × N − K² ÷ 2    beyond it
```

Attending one token to one earlier token costs 2 × H × (d_k + d_v) FLOPs: a multiply-add per key dimension and one per value dimension. A causal prompt has about N² ÷ 2 such pairs, so the ½ cancels the 2 and a full-attention layer contributes pair = H × (d_k + d_v).

**Decode.** A step at context c reads

```
cache_bytes(c) = c × Σ over layers of growing  +  Σ over layers of held × min(c, K)
```

at one byte per value in every Explorer estimate and at the recorded precision for measured runs.

| Layer | pair (grows with N²) | K and per_key | Cache read that grows with context | Cache read held at K |
| --- | --- | --- | --- | --- |
| Full attention (GQA) | H × (d_k + d_v) | — | KV heads × (d_k + d_v), split over min(TP, KV heads) | — |
| Full attention (MLA) | H × (d_k + d_v) | — | latent + positional width, on every device | — |
| Sliding window W | — | W; 2 × H × (d_k + d_v) | — | KV heads × (d_k + d_v), split over min(TP, KV heads) |
| Sparse, computes its index | index heads × index width ÷ c_i | top_k; 2 × H × (d_k + d_v) | index width ÷ c_i, on every device | one token's keys and values |
| Sparse, reuses another layer's index | — | top_k; 2 × H × (d_k + d_v) | — | one token's keys and values |
| Compressed, m tokens per entry, with index | index heads × index width ÷ m | two budgets: the window, and top_k × m tokens at 1/m of the cost each | index width ÷ m, on every device | the window and the selected entries |
| Compressed, m tokens per entry, no index | H × (d_k + d_v) ÷ m | the window | head width ÷ m, on every device | the window |
| Linear attention, Mamba, Gated DeltaNet | — | — | — | a fixed state, inside the anchor |

c_i is the number of tokens an indexer summarises into one key. In MLA, d_k is the sum of the positional and non-positional query widths. The expert or dense MLP and the projections of recurrent layers are counted in active_params. The output head is not, because a prefill needs its result for the last token only; its weights are counted in the bytes of a sweep (Section 4.5).

**Families whose layers differ,** as found in the published checkpoints:

| Model | What differs between layers |
| --- | --- |
| Gemma-4-31B, 26B-A4B | Global layers: 512-wide heads, 4 or 2 KV heads, one matrix for keys and values. Windowed layers: 256-wide heads, 16 or 8 KV heads |
| MiMo-V2.6-Flash-RL | 4 KV heads on full layers, 8 on windowed ones; keys 192 wide, values 128 |
| MiniMax-M3 | Three ordinary full-attention layers, then 57 sparse ones. M3.1-Flash is sparse throughout |
| GLM-5.2, GLM-5.3, Tencent-Hy4-preview | 21 of 78 layers compute an index |
| Mistral-Large-4-1T | 44 of 72 layers compute an index |
| Laguna-S-2.1 | 72 query heads on windowed layers, 48 on full ones |
| ERNIE-5.5-Flash | 37 compressed layers and 6 token-level MLA layers with an index |

---

## Appendix E. Design Choices {#appendix-decisions}

Every choice that changes an estimate is recorded with its reason in `_tools/estimator_data/DECISIONS.md`, kept with the estimator's code. The identifiers are those used there:

| | Choice | Reason |
| --- | --- | --- |
| D1 | Estimates are differences from the measured 128/128 row | Keeps each configuration's engine, kernels and layout |
| D2 | Datasheet peaks; no device is marked down for its software | The estimate describes the hardware at the reference builds' efficiency (Section 3.4) |
| D3, D36 | Accuracy reported as a factor of 1.2, the same in both directions | A reporting convention |
| D5 | Prefill communication as an exposed share of all-reduce time | Overlap is not measured; the share is fitted |
| D8, D9, D17 | TTFT fitted on padded prompts, each cell predicted from the shortest cell of its configuration, prompt kind and speculation setting | Like is compared with like |
| D11 | A result more than 10% slower than expected needs a recorded cause; valid slow results stay | Deleting only slow points biases the estimates |
| D12 | Dense prefill fitted on the fastest build of a model on a device | Reference-build calibration |
| D13 | One user | The multi-user cells are data for a later model |
| D14, D20 | Padded prompts define the speculative figure; own document cells a second one | A pooled document ratio does not transfer |
| D15 | One dense share for FP4 weights, one for the rest | The formats reach different shares of their peaks |
| D18, D22, D30 | Ranges from the matching errors, floored at the anchor, widened by policy on other devices | Section 7.5 |
| D19, D37 | Held-out lengths excluded from every fit; a whole model left out at a time; scores per model beside scores per cell | Cells of one model are correlated |
| D21 | Pipeline stages timed in series | One request passes through all of them |
| D29 | A chunk's arithmetic added to its weight sweep | Fits better than ideal overlap (Section 9.9) |
| D31, D38 | Tokens per cycle from one-user engine counters | Other users change acceptance |
| D32 | FP8 cache in every estimate; measured runs with their recorded precision | The Explorer's capacity calculation assumes FP8 |
| D33 | Swept bytes from the served checkpoint where known | Quantised checkpoints keep some projections in BF16 |
| D34 | The anchors' cache state reported, not corrected | No measured correction exists for unmeasured rows |
| D35 | TTFT scored on cells with the row's speculation setting | Its effect on prefill is not modelled |
| D39 | Windows and selections cost as they fill; cache shares as medians by class | One odd pair cannot set the share |
| D40 | No estimate where the deployment does not fit the equations | Section 7.7 |
| D41 | One MoE compute rate for every weight format, from v1.1 | The peak of the format did not predict the effective rate across the tested configurations (Section 11.2) |
| D42 | Attention and cache reads summed layer by layer | Layers of one model differ (Section 4.6) |
| D43 | A configuration is anchored on the 128/128 run of its own session where one exists | An older anchor mixes engine changes into the fit |
| D45 | One prediction function and one range function for the Explorer and the scores | What is scored is what is shown |
| D46 | The measured 1K speculative ratio holds the cache growth up to 1K | Only growth beyond it is added |
| D47 | The Explorer's calculator interpolates between estimates computed every 2,048 tokens and at the first token of each new prefill chunk | Any length can be asked for, within 1% of the equations |

---

## Appendix F. The Estimates in the Explorer {#explorer}

- **Prompt length.** The buttons **128 · measured, 1K, 4K, 16K, 32K, 64K** switch the TPS and TTFT columns between the 128-token measurements and the estimates. At longer lengths the two columns are tinted and their headers marked as estimates, and a note above the table says that the figures are one-user estimates (≈) with an FP8 cache, and that B300, RTX PRO 6000 and Thor rows are scenarios. Max C and the capacity columns do not change (Section 6.5).
- **Estimated cells** show the value marked ≈ with its error range beneath it.
- **The opened row** is one box. On the left is the 128-token sweep, **TPS and TTFT measurements by concurrency,** with the reader's targets. Under it, the calculator **Estimate performance for longer prompts** opens with the 1K estimate; it takes any prompt length from 1K to 64K tokens (20000, or 20K) and gives one user's TTFT and TPS with their error ranges. Where the configuration's own document ratio was measured near 1K, it also gives that workload's speed. Between the five lengths of the buttons it interpolates estimates computed every 2,048 tokens and at the first token of each new prefill chunk (D47). On the right, a speed preview plays text at the TPS of the selected sweep row or estimate.

  The information mark beside the calculator gives the device's status, any condition the estimate rests on, and the assumptions. Below are the measured chart of per-user and total TPS, the capacity summary and a written explanation.
- **Rows without an estimate** say why in its place (Section 7.7).
- **Run pages.** Each run has a permanent page with the same opened row.

For the 256-token answer the estimates assume, the whole answer takes about TTFT + 255 ÷ TPS.

---

## Appendix G. Glossary {#glossary}

- **TTFT:** time from sending a request to its first token: queueing, prefill and the first step.
- **ITL, TPOT:** the mean time between output tokens of one request, (last − first) ÷ (n − 1). vLLM's per-chunk "ITL" is a different quantity; its TPOT is this one.
- **TPS (Explorer):** decode speed, 1 ÷ ITL, TTFT excluded. **End-to-end rate:** output tokens ÷ total time, TTFT included. **Aggregate throughput:** tokens per second over all users.
- **Prefill, decode:** processing the prompt; generating the tokens after the first.
- **Context:** the tokens a request holds in its cache: prompt plus answer so far.
- **Anchor:** the measured 128-token value an estimate starts from. **Same-session anchor:** one measured in the session of the long prompts. **Published anchor:** the value an Explorer row already showed. **Unique-prefix bridge:** a 128-token cell that cannot hit the prefix cache.
- **Nominal 128/128:** the Explorer protocol's label. The engine counted 61–74 prompt tokens in reruns.
- **Roofline:** the bound min(peak FLOP/s, FLOPs per byte × bandwidth). **Ridge:** where its two parts meet.
- **Effective share (e):** the fitted fraction of a datasheet peak or bandwidth that makes the model's total match the measurements. Not a profiler reading.
- **Active parameters:** the projection parameters one token is multiplied by. **Swept bytes:** the weight bytes one pass reads.
- **KV cache:** stored keys and values of past tokens. **Growing, held:** the part of a step's cache read that keeps growing with context, and the part that stops at a window or selection.
- **GQA, MLA, sliding window, sparse attention, linear attention:** attention designs (Section 5.5).
- **MoE, expert union:** a layer in which each token uses a few experts; the distinct experts the tokens of one step use.
- **Chunked prefill:** processing a prompt in parts, with other work in between.
- **TP, PP, EP, DP:** splitting matrices, layers or experts over devices; running replicas. **All-reduce:** combining partial results across devices.
- **Speculative decoding:** a draft proposes tokens that the model verifies in one cycle. **Tokens per cycle (τ):** tokens emitted per cycle, the model's own included. **MTP:** a prediction head used as the draft.
- **r, ρ(N):** a speculative configuration's time per token at about 1K tokens ÷ its 128-token value; what remains at longer prompts after cache growth is removed.
- **Within ×1.2:** measured and estimated differ by a factor of at most 1.2.
- **Leave-one-out score:** accuracy on a model left out of the fit, with everything measured on it. **Second-batch score:** accuracy of v1.0 on models that were not in its data.
- **Error range:** the middle 80% of past measured ÷ estimated factors for comparable estimates, with minimum widths. On devices other than DGX Spark it is widened by policy into a scenario band.
- **Max C:** the highest measured concurrency that meets the targets. **Resident sessions:** sessions whose cache fits in memory.
- **Closed, open loop:** users who resend when an answer ends; arrivals at a rate of their own. **Little's law:** requests in flight = rate × time.
- **Sweep time:** memory size ÷ bandwidth.
- **Unified memory:** CPU and GPU share one pool (DGX Spark, Thor). **Discrete:** the GPU has its own (B300, RTX PRO 6000).

---

## References

**Hardware**

- NVIDIA, [DGX B300](https://www.nvidia.com/en-us/data-center/dgx-b300/) and [HGX platform](https://www.nvidia.com/en-us/data-center/hgx/) specifications.
- NVIDIA, [DGX B300 user guide](https://docs.nvidia.com/dgx/dgxb300-user-guide/introduction-to-dgxb300.html) and [HGX AI Factory reference architecture](https://docs.nvidia.com/reference-architectures/hgx-ai-factory/components).
- NVIDIA, [DGX Spark hardware overview](https://docs.nvidia.com/dgx/dgx-spark/hardware.html).
- NVIDIA, [Jetson Thor](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-thor/) and [Introducing NVIDIA Jetson Thor](https://developer.nvidia.com/blog/introducing-nvidia-jetson-thor-the-ultimate-platform-for-physical-ai/).
- NVIDIA, [RTX PRO 6000 Blackwell](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000/).
- NVIDIA Developer Forums, [GB10 measured at 1 PFLOP sparse NVFP4](https://forums.developer.nvidia.com/t/gb10-really-does-hit-1-pflop-nvfp4-2-4-sparse-measured-with-an-open-source-tool-to-reproduce-it/373618).

**Inference performance models**

- J. Kaplan et al., [Scaling Laws for Neural Language Models](https://arxiv.org/abs/2001.08361), 2020.
- J. Hoffmann et al., [Training Compute-Optimal Large Language Models](https://arxiv.org/abs/2203.15556), 2022.
- T. Bohlin, [Practical Grey-box Process Identification](https://link.springer.com/10.1007/1-84628-403-1), Springer, 2006.
- M. C. Kennedy and A. O'Hagan, [Bayesian Calibration of Computer Models](https://doi.org/10.1111/1467-9868.00294), Journal of the Royal Statistical Society B, 2001.
- T. Hoefler, W. Gropp, M. Snir, W. Kramer, [Performance Modeling for Systematic Performance Tuning](https://doi.org/10.1145/2063348.2063356), SC 2011.
- J. Treibig and G. Hager, [Introducing a Performance Model for Bandwidth-Limited Loop Kernels](https://arxiv.org/abs/0905.0792), 2009.
- S. Williams, A. Waterman, D. Patterson, [Roofline: An Insightful Visual Performance Model for Multicore Architectures](https://doi.org/10.1145/1498765.1498785), Communications of the ACM, 2009.
- W. Kwon et al., [Efficient Memory Management for Large Language Model Serving with PagedAttention](https://arxiv.org/abs/2309.06180), SOSP 2023.
- M. Shoeybi et al., [Megatron-LM](https://arxiv.org/abs/1909.08053), architecture report, 2019/2020.
- R. Rabenseifner and P. Adamidis, [Collective Reduction Operation on Cray X1 and Other Platforms](https://www.cug.org/5-publications/proceedings_attendee_lists/2004CD/S04_Proceedings/pages/Authors/Rabenseifner/Rabenseifner.pdf), CUG 2004.

- R. Pope et al., [Efficiently Scaling Transformer Inference](https://arxiv.org/abs/2211.05102), 2022.
- Z. Yuan et al., [LLM Inference Unveiled: Survey and Roofline Model Insights](https://arxiv.org/abs/2402.16363), 2024.
- A. Agrawal et al., [Sarathi-Serve: Taming Throughput-Latency Tradeoff in LLM Inference](https://arxiv.org/abs/2403.02310), OSDI 2024.
- Y. Zhong et al., [DistServe: Disaggregating Prefill and Decoding](https://arxiv.org/abs/2401.09670), OSDI 2024.
- AIConfigurator, [paper](https://arxiv.org/abs/2601.06288) and [repository](https://github.com/ai-dynamo/aiconfigurator).
- A. Agrawal et al., [Vidur: A Large-Scale Simulation Framework for LLM Inference](https://arxiv.org/abs/2405.05465), MLSys 2024.
- [GenZ: an analytical model of LLM inference platforms](https://arxiv.org/abs/2406.01698), arXiv 2406.01698, 2024.
- [LIFE: analytical forecasting of LLM inference performance](https://arxiv.org/abs/2508.00904), arXiv 2508.00904, 2025.
- G.-I. Yu et al., [Orca: A Distributed Serving System for Transformer-Based Generative Models](https://www.usenix.org/conference/osdi22/presentation/yu), OSDI 2022.
- L. Zheng et al., [SGLang: Efficient Execution of Structured Language Model Programs](https://arxiv.org/abs/2312.07104), NeurIPS 2024.
- P. Patel et al., [Splitwise: Efficient Generative LLM Inference Using Phase Splitting](https://arxiv.org/abs/2311.18677), ISCA 2024.

**Mixture of experts, attention and long context**

- T. Dao et al., [FlashAttention](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html), NeurIPS 2022.
- T. Dao, [FlashAttention-2](https://arxiv.org/abs/2307.08691), 2023; J. Shah et al., [FlashAttention-3](https://arxiv.org/abs/2407.08608), 2024.
- Z. Ye et al., [FlashInfer: Efficient and Customizable Attention Engine for LLM Inference Serving](https://arxiv.org/abs/2501.01005), MLSys 2025.
- J. Ainslie et al., [GQA](https://aclanthology.org/2023.emnlp-main.298/), EMNLP 2023.
- A. Katharopoulos et al., [Transformers are RNNs](https://proceedings.mlr.press/v119/katharopoulos20a.html), ICML 2020.
- A. Gu and T. Dao, [Mamba](https://arxiv.org/abs/2312.00752), 2023/2024.
- S. Yang et al., [Gated Delta Networks](https://arxiv.org/abs/2412.06464), 2024/2025.
- A. Q. Jiang et al., [Mistral 7B](https://arxiv.org/abs/2310.06825), technical report, 2023.
- DeepSeek-AI, [DeepSeek-V2](https://arxiv.org/abs/2405.04434), technical report, 2024.

- [XShare: expert union under batching](https://arxiv.org/abs/2602.07265).
- DeepSeek-AI, [DeepSeek-V3.2 and DeepSeek Sparse Attention](https://arxiv.org/abs/2512.02556).

**Speculative decoding**

- Y. Leviathan, M. Kalman, Y. Matias, [Fast Inference from Transformers via Speculative Decoding](https://proceedings.mlr.press/v202/leviathan23a.html), ICML 2023.
- Y. Li et al., [EAGLE-3](https://arxiv.org/abs/2503.01840), 2025.
- R. Sadhukhan et al., [MagicDec](https://arxiv.org/abs/2408.11049), 2024.
- J. Chen, Y. Liang, Z. Liu, [DFlash: Block Diffusion for Flash Speculative Decoding](https://arxiv.org/abs/2602.06036), ICML 2026.
- [DSpark: Confidence-Scheduled Speculative Decoding with Semi-Autoregressive Generation](https://arxiv.org/abs/2607.05147), 2026.
- DeepSeek-AI, [DeepSeek-V3 technical report](https://arxiv.org/abs/2412.19437) (multi-token prediction), 2024.
- [Cascade: utility-driven speculative decoding for mixture-of-experts](https://arxiv.org/abs/2506.20675), 2025.
- [MoESD](https://arxiv.org/abs/2505.19645), 2025.
- NVIDIA, [SPEED-Bench](https://arxiv.org/abs/2604.09557) and [dataset](https://huggingface.co/datasets/nvidia/SPEED-Bench).

**Benchmarks and measurement**

- J. D. C. Little, [A Proof for the Queuing Formula: L = λW](https://doi.org/10.1287/opre.9.3.383), Operations Research, 1961.
- T. Kalibera and R. Jones, [Rigorous Benchmarking in Reasonable Time](https://doi.org/10.1145/2464157.2464160), ISMM 2013.
- T. Hoefler and R. Belli, [Scientific Benchmarking of Parallel Computing Systems](https://doi.org/10.1145/2807591.2807644), SC 2015.
- S. Varma and R. Simon, [Bias in Error Estimation When Using Cross-Validation for Model Selection](https://doi.org/10.1186/1471-2105-7-91), BMC Bioinformatics, 2006.
- W. L. Oberkampf and C. J. Roy, [Verification and Validation in Scientific Computing](https://doi.org/10.1017/CBO9780511760396), Cambridge University Press, 2010.
- T. Hastie, R. Tibshirani, J. Friedman, [The Elements of Statistical Learning](https://hastie.su.domains/ElemStatLearn/), 2nd ed., Springer, 2009, ch. 7.
- NVIDIA, [NVML clock event reasons](https://docs.nvidia.com/deploy/nvml-api/group__nvmlClocksEventReasons.html), [CUTLASS performance measurement guidelines](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_performance_measurement_methodology_guidelines.html) and [Jetson Thor power and performance](https://docs.nvidia.com/jetson/archives/r39.2.1/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonThor.html).
- vLLM, [Per-request acceptance metrics](https://docs.vllm.ai/en/latest/features/speculative_decoding/acceptance_metrics/), engine documentation; definitions checked 8 December 2026.

- SemiAnalysis, [InferenceX](https://github.com/SemiAnalysisAI/InferenceX) ([methodology](https://inferencex.semianalysis.com/about)); NVIDIA, [public inference performance feed](https://developer.nvidia.com/search-data/nv_inference_benchmark.json).
- NVIDIA, [TensorRT Edge-LLM performance benchmarks](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html).
- ggml-org, [llama.cpp DGX Spark benchmarks](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) and [discussion](https://github.com/ggml-org/llama.cpp/discussions/16578).
- MLCommons, [MLPerf Inference](https://mlcommons.org/benchmarks/inference-datacenter/).
- Artificial Analysis, [methodology](https://artificialanalysis.ai/methodology).
- [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark).
- B. Schroeder, A. Wierman, M. Harchol-Balter, [Open Versus Closed: A Cautionary Tale](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale), NSDI 2006.

**Related papers on this site**

- [Network Link Speed for Tensor-Parallel Inference on DGX Sparks]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [TP4 Inference on a 4× DGX Spark Cluster Without a Switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [LLM Quantization Selection Guide]({{ '/papers/llm-quantization-selection/' | relative_url }})
- [Qwen3.6-27B DGX Spark Cluster Scaling]({{ '/papers/qwen3.6-27b-dgx-spark-scaling/' | relative_url }})

---

{% include company/block.html name="cta_logo" %}
