---
title: "Switchyard + mini-swe-agent: Success–Cost Comparison on 50 SWE-bench Verified Tasks"
parent: White Papers
nav_order: 29
lang: en
page_id: switchyard-mini-swe-agent-swebench
date: 2026-12-30
card_tag: "LLM Benchmark"
description: >-
  Routing 50 SWE-bench Verified tasks between a paid API model
  (DeepSeek-V4.1-Flash-1214) and a local DGX Spark model
  (Muse-Glimmer-1.5-30B-NVFP4) with NVIDIA NeMo Switchyard and mini-swe-agent:
  big-only, small-only, auto and plan-execute compared on success, cost and
  duration.
permalink: /papers/switchyard-mini-swe-agent-swebench/
last_modified_date: 2026-12-30
toc: true
---

> **Publication date:** December 2026
> **Scope:** Comparison of four NVIDIA NeMo Switchyard routing configurations on 50 SWE-bench Verified tasks with mini-swe-agent: big-only, small-only, auto and plan-execute, on success, cost, duration and routing behaviour.
> **Note:** Each arm ran the 50 tasks once on a single task set; results are reported with 95% Wilson confidence intervals and paired McNemar tests.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Test setup: 50 SWE-bench Verified tasks · Harness: mini-swe-agent 3.1.0 · Router: NVIDIA NeMo Switchyard 0.5.0 · Report date: December 2026*

---

{:.no_toc}
## Contents

* TOC
{:toc}

---

## Executive Summary {#executive-summary}

This study examines the effect of per-request model routing by **NVIDIA NeMo Switchyard** between two models on success rate, cost and run duration, using the standard software-engineering agent harness **mini-swe-agent** and the industry-standard **SWE-bench Verified** benchmark set. In the setup, **DeepSeek-V4.1-Flash-1214** is positioned as a per-token billed external API model, while **Muse-Glimmer-1.5-30B-NVFP4** is positioned as a local model hosted on a local network and hardware (DGX Spark) with no per-token API fee. Four different configurations (arms) were tested on the same **50 tasks**: strong model only (`big-only`), local small model only (`small-only`) and Switchyard's two routing strategies (`auto`, `plan-execute`).

**Summary results of the 50-task experiment:**

| Arm | Solved tasks | Success | 95% confidence interval | Duration | Estimated cost* | Savings |
|---|---:|---:|---|---:|---:|---:|
| `big-only` (strong API only) | 48/50 | **96.0%** | 86.5–98.9 | 75.5 min | **$4.26** | 0% |
| `small-only` (local Muse only) | 39/50 | 78.0% | 64.8–87.2 | 207.7 min | **$0.08** | 98.0% |
| `auto` (efficient-first) | 41/50 | 82.0% | 69.2–90.2 | 187.7 min | $1.86 | 56.3% |
| **`plan-execute` (capable-first + sticky)** | **45/50** | **90.0%** | 78.6–95.7 | 82.0 min | **$1.60** | **62.5%** |

*\* Estimated **total cost** per 50-task run: DeepSeek API official off-peak prices (input $0.15/M, output $0.60/M; cache-miss) plus the estimated local electricity consumption for Muse (~$0.03–0.08). The detailed cost model and peak-hour sensitivity analysis are in §3.4 and §5.3.*

**Key finding:** For this model pair and agent architecture, **`plan-execute`** stands out as the most balanced strategy. Compared with the strong-model-only reference arm it solves only 3 fewer tasks (45/50 vs 48/50; the difference is not statistically significant, McNemar $p = 0.250$), while reducing total cost by **62.5%** ($1.60 vs $4.26) and nearly preserving run duration (82.0 vs 75.5 min). By contrast, the `auto` (`efficient-first`) strategy is not recommended for this model pair, as it produced both lower success (82.0%) and **higher cost** ($1.86) than `plan-execute`, as well as a much longer run duration (187.7 min). Although `small-only` offers the lowest cost ($0.08), it drops success to 78.0% and raises duration to 207.7 minutes.

**Notable takeaways:**
- **A local LLM does not have to replace the expensive API; it complements it.** Using the API only for planning and high-value decisions and delegating implementation work to the local model yields large savings without giving up the API entirely.
- **Even when the paid API is used, the savings are large.** With `plan-execute` total cost falls by 62.5% (63.2% on the API bill alone) while success drops by only 3 tasks (45/50 vs 48/50; not statistically significant, $p = 0.250$) and duration is practically unchanged.
- **The condition for saving is the right division of labour.** The local model consumes more raw tokens (more than 2.5×); this does not show up on the API bill, but appears as duration and local hardware load. Separating planning from implementation is the most efficient way to use the API as the "brain" and the local model as the "implementation engine".
- **Automatic "start cheap" is not enough.** `efficient-first` strategies such as `auto` inflate the context on tasks where the local model struggles, eroding both success and savings; the routing policy and threshold calibration are at least as decisive as model choice.
- **The local model's cost is infrastructure, not tokens.** On a DGX Spark the electricity cost of a 50-task run is around ~$0.03–0.08 while the API bill is $1.56–4.26. Even with hardware depreciation and maintenance added, local model support is a strong cost lever at high usage volume.

---

## 1. Research Question and Approach {#research-question}

This study seeks answers to three basic questions:

1. **Success:** Can hybrid arms using Switchyard routing preserve the success level of the strong API model alone?
2. **Cost:** When DeepSeek is modelled as an external API and Muse as a local model, how much do API spending and total operational cost fall?
3. **Behaviour and speed:** How does Switchyard distribute requests between models, and what is the effect of these decisions on total run duration?

To answer these questions a controlled and holistic experiment was designed. **50 tasks** were selected from the SWE-bench Verified test set by stratified sampling preserving the repository distribution. All four arms were run on the same 50 tasks with identical prompts, the same step limit and the same evaluation procedure. Thus all observed differences can be attributed directly to the model and routing strategy.

---

## 2. What Is Switchyard? {#what-is-switchyard}

**NVIDIA NeMo Switchyard** is an Apache 2.0 licensed open-source **intelligent LLM router** that dynamically selects the most appropriate model for each request made by AI agents and LLM applications. Its main purpose is to strike the best balance between task success, cost and latency: instead of sending all requests to an expensive API or relying only on a local model and losing quality on complex steps, it distributes traffic between strong (capable) and efficient models according to the configured strategies.

The **`switchyard-server`** used in this study is Switchyard's standalone Rust-based proxy server. It supports OpenAI Chat Completions/Responses, Anthropic Messages and Amazon Bedrock Converse formats; the core routing algorithms live in the `libsy` library. Its configuration has three layers:

- **`llm_clients` (LLM clients):** defines how providers (paid API or local model server) are accessed.
- **`targets` (targets):** names the specific models on those clients.
- **`routes` (routes):** rules that appear to the application as a single `model` name and determine which routing strategy is applied behind the scenes.

**How it works?** The client sends a request to an OpenAI-compatible endpoint; the `model` field contains not a real model name but a **route id** (e.g. `plan-execute`). According to the chosen route's algorithm — evaluating tool results in the request history, error/repetition signals and generation density — Switchyard selects the corresponding target model for each turn and forwards the request to that model. The model selected in each request and the token usage are written to the routing log; the reasons for decisions can be followed from the counters at the `/v1/stats` endpoint.

The main route types in Switchyard are: `passthrough` (fixed routing to a single target), `stage_router` (adaptive routing based on tool results: `efficient_first` or `capable_first` + `efficient_sticky`), `auto` (the fixed preset of the stage router), `llm_classifier` / `composite` (classification with a referee model) and specialised strategies such as `advisor` / `escalation`. Adaptive strategies use mechanisms such as `hold_turns` and `efficient_sticky` to preserve the tier decision in later turns; for this the client must send `x-switchyard-session-id` (or a harness-specific session header recognised by Switchyard) on requests belonging to the same task.

This study used Switchyard version 0.5.0 as the local evaluation server; all four experiment arms (fixed strong API, fixed local model, `efficient_first` Stage routing and Plan/Execute) were defined through the same Switchyard configuration. Detailed concept explanations are in §3, the experimental setup in §4 and official documentation references in §9.

---

## 3. Key Concepts and Methodology {#concepts-methodology}

This section summarises the components, cost model and statistical methods used, so that the experiment results can be interpreted correctly.

### 3.1 Agent Harness and Task Loop
The **harness** is the execution layer that gives the language model a software-engineering task, runs the commands produced by the model and feeds the results back to the model. This study used **mini-swe-agent**. The system expects the model to produce commands through only the `bash` tool; it runs these commands in the `/testbed` directory inside a Docker container and sends the output back to the model. The loop continues linearly until the model produces a patch with `git diff` and ends the task, and every step is added to the conversation history.

Throughout each task `x-switchyard-session-id: <instance_id>` is sent as an HTTP header. This header makes Switchyard track consecutive requests belonging to the same task as a single **session**; without session tracking, the *tier hold* and *Plan/Execute* state mechanisms cannot work.

### 3.2 Model Pair: Strong API and Local Model
- **Capable (strong) model — external API:** `deepseek-ai/DeepSeek-V4.1-Flash-1214` (named `deepseek-flash` in the DeepSeek API). Represents the success upper bound and is billed per token.
- **Efficient (small) model — local model:** `meta-models/Muse-Glimmer-1.5-30B-NVFP4`. A 29.6B-parameter dense vision-language model with a 1,048,576-token context window, trained with a focus on tool calling and error recovery. In this experiment it was served with NVFP4 weights on a local DGX Spark server (`192.168.1.166`, GB10, vLLM) together with a DFlash2 speculative drafter. **The per-token API fee is zero**; its operational cost consists only of electricity consumption and hardware depreciation.

The fundamental trade-off between the two models is this: the local model creates no API cost, but because of its more limited reasoning capacity it may take more turns to complete the task and consume far more context (tokens) in total.

### 3.3 Router and Switchyard Strategies
Switchyard runs as an OpenAI Chat Completions compatible **proxy** server. It analyses each request coming from the agent and routes it to the appropriate model behind the scenes. The four routes compared in the experiment are summarised below:

| Route | Type | Behaviour |
|---|---|---|
| `big-only` | `passthrough` | Forwards all requests directly to the strong model (upper reference). |
| `small-only` | `passthrough` | Forwards all requests directly to the local small model (lower reference). |
| `auto` | `stage_router`, `efficient_first` | Evaluates tool outputs in the request history. If there is no clear signal it stays on the **small model**; it switches to the strong model when error, repetition or long-exploration signals strengthen. |
| `plan-execute` | `stage_router`, `capable_first`, `efficient_sticky` | Uses the **strong model** in the first stage (planning); on successful edit/write signals it hands over to the local small model and **keeps it there** until the end of the session (`sticky`). |

**Stage router** operates its decision mechanism on two axes: *recovery* signals (error severity, looping on the same error, exploration steps that stretch without production) push the request to the strong model, while *progress* signals (density of file editing and writing) trigger the switch to the small model. The `hold_turns` parameter sets the minimum number of turns to stay in a tier after switching; `efficient_sticky` prevents returning after switching to the small model until the session ends.

The decision counters in Switchyard's `/v1/stats` output mean:
- **fall_open:** the strategy's default tier was chosen because no sufficient signal formed.
- **dimensions:** the signal score crossed the configured threshold and the tier it pointed to was chosen.
- **capable_hold / efficient_hold:** the current tier was kept because of the previous decision.
- **override:** a forced switch directly to the strong model due to a critical condition such as an error.

### 3.4 Token Accounting and Cost Model

In each request three basic token metrics are written to the routing log: **prompt** (context sent to the model), **completion** (output generated by the model; `reasoning` tokens are reported separately) and **cached** (input read from cache). The total raw token count uses the `prompt + completion` sum.

**Cost assumptions (as of 30 December 2026):**
- **DeepSeek API (external):** Based on the official DeepSeek API pricing (`Models & Pricing`, `deepseek-flash` = DeepSeek-V4.1-Flash-1214):
  - **Off-peak:** input cache-miss **$0.15 / 1M tokens**, input cache-hit $0.003 / 1M, output **$0.60 / 1M**.
  - **Peak:** input cache-miss **$0.30 / 1M tokens**, input cache-hit $0.006 / 1M, output **$1.20 / 1M**.
  - Peak hours are defined as Monday–Friday 01:00–04:00 and 06:00–10:00 UTC (excluding Chinese public holidays); off-peak rates are half of peak prices. The `deepseek/deepseek-v4.1-flash-1214` tariff on OpenRouter (input $0.15/M, output $0.60/M) also matches the off-peak level.
  - Because `cached_tokens = 0` was observed in the routing logs, all DeepSeek inputs were calculated at the **cache-miss** tariff (the possible effect of prompt caching is discussed in §7).
- **Muse-Glimmer (local):** The per-token API fee is **$0**. Only **electricity consumption** was added as marginal cost. According to a Tom's Hardware hardware review the DGX Spark has a 240 W USB-C power supply; a 140 W power budget is allocated to the NVIDIA GB10 SoC; the system draws ~35 W idle when headless and typically ~160 W from the wall under GPU-heavy load. In the local measurement `nvidia-smi` reported only the GB10 chip at ~12 W idle / ~35 W under vLLM load; a conservative upper bound covering the whole system of **160 W wall power** and an electricity tariff of $0.15/kWh were used. With this assumption the electricity cost of a 50-task run is in the ~$0.03–0.08 range. Because the hardware is part of the existing local network, purchase/depreciation cost is not included in the marginal calculation and is addressed separately in the limitations section.
- **Total cost** = DeepSeek API spending + local electricity estimate.
- **Savings** = 1 − (cost_arm / cost_big-only).
- **Peak sensitivity:** The same token consumption was also calculated with the peak-hour tariff; in this scenario the DeepSeek API cost doubles while local electricity stays constant.

This approach is consistent with Switchyard's own benchmark methodology: success rate is evaluated together with the cost savings achieved relative to the strong model; evaluation (grading) and general infrastructure expenses are excluded. In addition, since the local model's high token consumption does not show on the API bill but is critical in terms of latency and hardware capacity, **raw token counts** are always reported separately.

### 3.5 Statistical Evaluation
- **Success rate:** the ratio of solved tasks to the total number of tasks (50).
- **95% Wilson confidence interval:** reflects the statistical uncertainty introduced by the 50-task sample.
- **McNemar exact test:** compares the matched pairs where two arms produced different outcomes on the same 50 tasks (A solved/B did not and vice versa). It is the most appropriate significance test for a dependent-sample structure.

---

## 4. Experimental Setup {#experimental-setup}

![System architecture]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig0_system.png' | relative_url }})

*Figure 1 — System architecture of the experiment: the same 50 tasks are run with four routes; Switchyard selects the model on every request and writes it to the routing log; output patches are evaluated with the official SWE-bench harness.*

### 4.1 Models and Server Infrastructure

| Role | Model | Server / Hardware | Context | Sampling |
|---|---|---|---|---|
| Capable (API) | `deepseek-ai/DeepSeek-V4.1-Flash-1214` | vLLM, `192.168.1.194:8000` (priced with DeepSeek API prices in the cost model) | 1,048,576 | Endpoint default |
| Efficient (local) | `meta-models/Muse-Glimmer-1.5-30B-NVFP4` | vLLM, `192.168.1.166:8000`, local DGX Spark (GB10, aarch64, 121 GB RAM) | 1,048,576 | Model's `generation_config.json` settings: `temperature=1.0`, `top_p=0.95`, `top_k=64`; DFlash2 drafter |

External `temperature`, `top_p` or `top_k` parameters were **not sent** through the agent harness; each model's own recommended default settings were kept. Switchyard connects to both backends with the OpenAI Chat Completions (`openai_chat`) interface. Muse Glimmer is served with `muse_glimmer` tool-calling and reasoning parsers so that tool calls return structurally in `tool_calls` and thinking text in the `reasoning` field.

### 4.2 Harness and Dataset
- **Harness:** `mini-swe-agent` 3.1.0 (Python 3.12 virtual environment, `swebench` 5.0.2).
- **Task set:** **50 repo-stratified tasks** were selected from the SWE-bench Verified test set with `seed=42` (`data/all50_instances.json`). All arms were run on this identical task set.
  - Repository distribution: `django/django` (22), `sympy/sympy` (8), `sphinx-doc/sphinx` (5), `matplotlib/matplotlib` (4), `scikit-learn/scikit-learn` (4), `astropy/astropy` (3), `pydata/xarray` (2), `pytest-dev/pytest` (1), `pylint-dev/pylint` (1).

![Repository distribution]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig9_repo_mix.png' | relative_url }})

*Figure 2 — Repository distribution of the 50 tasks (donut): django-weighted stratified sample, all arms run the same 50 tasks.*

- **Run and evaluation environment:** Official SWE-bench Docker images were run on a local x86_64 machine (16 cores, 23 GB RAM) with `workers=2` concurrency. Evaluation was also performed on the same machine with the official `swebench.harness.run_evaluation` (`SWE-bench/SWE-bench_Verified`) tool.
- **Logging and monitoring:** For each arm, separate `routing.jsonl`, `stats.json`, `preds.json` and trajectory files were recorded together with run start/end timestamps.

### 4.3 The Four Experiment Arms

| Arm | Route Configuration | Design Purpose |
|---|---|---|
| `big-only` | `passthrough` → capable | Measure the highest achievable success without regard to API cost. |
| `small-only` | `passthrough` → efficient | Measure the baseline success and duration achievable with zero API cost. |
| `auto` | `stage_router`, `efficient_first`, `confidence=0.5`, `recent_turn_window=5`, `hold_turns=2` | Start with the local model and escalate to the strong API only when struggle signals appear. |
| `plan-execute` | `stage_router`, `capable_first`, `confidence=0.0`, `hold_turns=0`, `efficient_sticky=true`, planning prompt | Have the strong API do the planning and hand the implementation phase to the local model. |

---

## 5. Findings (50 Tasks) {#findings}

### 5.1 Overall Performance Table

| Arm | Solved | Success | 95% CI | Duration (min) | Calls (small/large) | Prompt tokens | Completion tokens | DeepSeek API ($, off-peak) | Local electricity ($) | Total cost ($, off-peak) | Savings | Cost per solved task |
|---|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `big-only` | **48/50** | 96.0% | 86.5–98.9 | 75.5 | 0 / 1269 | 26,345,346 | 506,209 | $4.2555 | $0.0000 | **$4.2555** | 0% | $0.0887 |
| `small-only` | 39/50 | 78.0% | 64.8–87.2 | 207.7 | 2135 / 0 | 67,503,620 | 725,276 | $0.0000 | $0.0831 | **$0.0831** | 98.0% | $0.0021 |
| `auto` | 41/50 | 82.0% | 69.2–90.2 | 187.7 | 1886 / 262 | 76,131,272 | 756,627 | $1.7829 | $0.0751 | $1.8580 | 56.3% | $0.0453 |
| `plan-execute` | 45/50 | 90.0% | 78.6–95.7 | 82.0 | 828 / 724 | 36,877,851 | 511,271 | $1.5638 | $0.0328 | **$1.5966** | **62.5%** | $0.0355 |

*Notes:*
- DeepSeek API cost was calculated only for **DeepSeek tokens** at the official off-peak tariff (Muse is billed $0 per token). When electricity is excluded, **API-only savings** are: `small-only` 100%, `auto` 58.1% and `plan-execute` 63.2%.
- The local electricity estimate was calculated as `160 W × run duration × $0.15/kWh` ($0 for `big-only` because Muse was not used). Hardware depreciation is excluded.
- The table uses the `prompt + completion` sum; separately reported `reasoning` token amounts are: `big-only` 307,869; `small-only` 415,848; `auto` 441,245; `plan-execute` 287,368.

![Success rates]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig1_success_ci.png' | relative_url }})

*Figure 3 — Success rates and 95% Wilson confidence intervals. `plan-execute` (45/50) is close to `big-only` (48/50), while `auto` (41/50) and `small-only` (39/50) are clearly lower.*

### 5.2 Cost–Success Balance

![Cost vs success]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig2_cost_vs_success.png' | relative_url }})

*Figure 4 — The upper-left corner is the "cheaper and more successful" region. Points show off-peak total cost (DeepSeek API + local electricity), horizontal bars show the cost increase up to DeepSeek API peak-hour pricing (2×), and vertical bars show the 95% confidence interval for success. `plan-execute` is the most balanced point among the four arms between lowering success and reducing cost; it is both more successful and cheaper than `auto`.*

This visualisation is an adaptation of the "accuracy versus cost savings relative to the strong model" presentation on Switchyard's own benchmark page for this experiment; the reference point is `big-only` and all savings rates are calculated relative to that arm.

### 5.3 Cost Scenarios and Price Sensitivity

![Cost scenarios]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig3_cost_scenarios.png' | relative_url }})

*Figure 5 — Estimated cost of 50 tasks with DeepSeek API off-peak and peak-hour prices. Because Muse is local, its API cost is $0; only the electricity estimate exists. At peak hours the DeepSeek API cost doubles, but savings percentages barely change (plan-execute 62.5% → 62.9%).*

| Arm | API ($ off-peak) | API ($ peak) | Local electricity ($) | Total ($ off-peak) | Total ($ peak) | Savings (off-peak) | Savings (peak) | API-only savings |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `big-only` | $4.2555 | $8.5111 | $0.0000 | $4.2555 | $8.5111 | 0% | 0% | 0% |
| `small-only` | $0.0000 | $0.0000 | $0.0831 | $0.0831 | $0.0831 | 98.0% | 99.0% | 100% |
| `auto` | $1.7829 | $3.5659 | $0.0751 | $1.8580 | $3.6410 | 56.3% | 57.2% | 58.1% |
| `plan-execute` | $1.5638 | $3.1276 | $0.0328 | $1.5966 | $3.1604 | 62.5% | 62.9% | 63.2% |

The main factor determining the cost structure is the amount of DeepSeek tokens spent in the arms. As a notable finding, although `plan-execute` makes far more calls to the strong model than `auto` (724 vs 262), these calls take place with much shorter contexts (9.35M vs 11.38M prompt tokens). As a result, `plan-execute` achieves both lower API cost ($1.56 vs $1.78) and higher success (45 vs 41). In the `small-only` arm the API cost is zero and the total expense consists only of electricity consumption.

### 5.4 Raw Token Consumption: The Operational Cost of the Local Model

![Token consumption]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig4_tokens.png' | relative_url }})

*Figure 6 — Raw token consumption of the routes (millions). Because the local Muse takes more turns, total raw token counts in the small-only/auto arms are higher than big-only (e.g. auto 76.9M, big-only 26.9M). These tokens do not appear on the API bill (Muse is local), but increase duration and local hardware load.*

| Arm | Raw prompt+completion tokens | Ratio vs `big-only` | DeepSeek API cost (off-peak) | Total cost (off-peak) |
|---|---:|---:|---:|---:|
| `big-only` | 26,851,555 | 1.00× | $4.2555 | $4.2555 |
| `small-only` | 68,228,896 | 2.54× | $0.0000 | $0.0831 |
| `auto` | 76,887,899 | 2.86× | $1.7829 | $1.8580 |
| `plan-execute` | 37,389,122 | 1.39× | $1.5638 | $1.5966 |

These data reveal a hidden operational cost of the local model with no API fee: the small model can process more than 2.5× as many raw tokens to complete the task. This directly increases latency, local GPU usage and energy consumption. Still, at the scale of 50 tasks the local electricity cost stays in the $0.03–0.08 band while the DeepSeek API bill is $1.56–4.26.

### 5.5 Routing Behaviour

![Routing donuts]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig5_routing_donuts.png' | relative_url }})

*Figure 7 — Routing distribution (donut): the share of calls and tokens between local Muse and DeepSeek API in the auto and plan-execute arms.*

![Routing decision reasons]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig6_routing_decisions.png' | relative_url }})

*Figure 8 — Routing decision reasons (donut): distribution of the fall_open, capable_hold, efficient_hold, override and dimensions counters.*

| Arm | Small-model calls | Strong-model calls | Small-model token share | Decision distribution |
|---|---:|---:|---:|---|
| `auto` | 1886 (87.8%) | 262 (12.2%) | 85.0% | `fall_open` 1325; `capable_hold` 173; `efficient_hold` 86; `override` 17; `dimensions` 547 (72 capable / 475 efficient) |
| `plan-execute` | 828 (53.4%) | 724 (46.6%) | 74.3% | `fall_open` 192 (capable); `efficient_hold` 778; `dimensions` 582 (532 capable / 50 efficient) |

The behaviour of the two routing strategies diverges clearly:
- **`auto`** routes 87.8% of requests to the local model. In most requests (1325 times) no signal above threshold forms, so `fall_open` takes effect and it stays on the small model; it switches to the strong model only 12.2% of the time. As the small model struggles it takes more turns and the context grows rapidly (64.8M prompt tokens on the local model — about 2.5× the big-only total). Although relatively few calls go to DeepSeek, these calls are made with inflated contexts, so the API cost climbs to $1.78.
- **`plan-execute`** brings in the strong API during the planning phase (724 calls, 46.6%), then switches to the local model with the `efficient_sticky` mechanism and stays there until the end of the session (778 `efficient_hold`). The small model works with a clearer plan, in fewer turns and with smaller contexts (27.5M prompt tokens). The result is higher success (45/50), lower cost ($1.60) and a much shorter duration (82.0 min).

### 5.6 Run Duration

![Duration]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig7_duration.png' | relative_url }})

*Figure 9 — Total wall-clock duration of the 50 tasks (minutes, workers=2; Docker image pulls and official evaluation excluded).*

- `big-only` 75.5 min; `plan-execute` 82.0 min (**+8.6%**, practically similar duration).
- `small-only` 207.7 min (**2.75×**); `auto` 187.7 min (**2.49×**). The local model taking more turns and producing responses relatively slowly substantially lengthens wall-clock duration in these two arms.

In summary, `plan-execute` achieves the cost savings with almost no duration penalty, while `auto` trails on success, cost and speed alike.

### 5.7 Error Analysis and Paired Comparison

![Outcome distribution]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig10_outcomes_donuts.png' | relative_url }})

*Figure 10 — Outcome distribution (donut): share of solved vs unsolved tasks for each arm.*

![Failure matrix]({{ '/papers/switchyard-mini-swe-agent-swebench/images/en/fig8_failure_matrix.png' | relative_url }})

*Figure 11 — The 14 tasks not solved in at least one arm and the outcomes of the arms. The remaining 36 tasks were solved in all four arms.*

| Arm | Unsolved | Unsolved Tasks |
|---|---:|---|
| `big-only` | 2 | `django-11477`, `django-14376` |
| `small-only` | 11 | `astropy-14369`, `django-11087`, `django-11477`, `django-15037`, `matplotlib-23299`, `pydata-xarray-7229`, `pylint-4551`, `sphinx-7462`, `sympy-11618`, `sympy-17318`, `sympy-21930` |
| `auto` | 9 | `astropy-14369`, `django-11087`, `django-11477`, `matplotlib-23299`, `pydata-xarray-7229`, `scikit-learn-10908`, `sphinx-8056`, `sympy-11618`, `sympy-21930` |
| `plan-execute` | 5 | `astropy-14369`, `django-11477`, `django-14376`, `matplotlib-23299`, `sphinx-7462` |

**Paired differences and McNemar exact test:**

| Comparison | A only solved | B only solved | McNemar exact $p$ | Interpretation |
|---|---:|---:|---:|---|
| `big-only` vs `small-only` | 10 | 1 | **0.0117** | `big-only` is statistically significantly superior |
| `big-only` vs `auto` | 8 | 1 | **0.0391** | `big-only` is statistically significantly superior |
| `big-only` vs `plan-execute` | 3 | 0 | 0.2500 | No statistically significant difference |
| `small-only` vs `auto` | 2 | 4 | 0.6875 | No significant difference |
| `small-only` vs `plan-execute` | 1 | 7 | 0.0703 | Strong trend in favour of `plan-execute` |
| `auto` vs `plan-execute` | 2 | 6 | 0.2891 | No significant difference (in favour of `plan-execute`) |

Because of the 50-task sample size, statistical power is limited; therefore a non-significant result ($p > 0.05$) does not mean there is no real difference between two arms. The only difference between `plan-execute` and `big-only` is that 3 tasks solved by `big-only` (`astropy-14369`, `matplotlib-23299`, `sphinx-7462`) could not be solved by `plan-execute`; `plan-execute` additionally solved none of the tasks that `big-only` could not solve. `auto`, on the other hand, solved `django-14376`, which `big-only` could not solve, but failed on 8 tasks.

**Evaluation notes:**
- In the `big-only` arm `django__django-11099` produced an empty patch due to a Docker `exit 125` infrastructure error on the first run; when re-run and evaluated with the same settings it was solved successfully.
- In the `small-only` arm the evaluation of `pylint-dev__pylint-4551` remained inconclusive due to the `no_tests_collected` condition and was counted as failed.
- No infrastructure error, empty patch or evaluation problem occurred in any other arm.

---

## 6. Discussion {#discussion}

### 6.1 Why Is `auto` Both Less Successful and More Expensive?
The core idea of the `auto` strategy is "start with the cheap model and escalate to the strong model if needed". However, in `mini-swe-agent` traffic, Switchyard's tool-signal-based decision mechanism frequently falls into the `fall_open` state (1325 of 2148 requests). When the local small model struggles, it often enters a long and scattered search/trial loop rather than producing a sharp "critical error". This makes it hard for the router to receive early warning; the small model inflates the context over 1886 requests (64.8M prompt tokens). The 262 calls later made to the strong model also happen with these grown contexts, so the DeepSeek API cost reaches $1.78. The resulting picture is lower success (41/50), higher cost than `plan-execute` and a 2.3× longer run duration. This finding confirms the observation in Switchyard's documentation: *if the efficient model is not strong enough for the task, the router must escalate late or frequently to rescue success and the cost advantage erodes.*

### 6.2 Why Is `plan-execute` More Effective?
`plan-execute` leaves the cognitively most critical stage (understanding the problem and forming a solution plan) to the strong API at the start. Because the plan formed by the strong model stays in the conversation history, the local model moves to the implementation stage with a much more focused and clean context. The `efficient_sticky` mechanism prevents unnecessary returns after switching to the small model, keeping both context growth under control and API cost limited. As a result, although 724 calls go to DeepSeek, total prompt tokens stay at 9.35M (quite striking given that the 262 calls in `auto` consumed 11.38M prompt tokens). Thus success close to `big-only` is combined with the highest cost efficiency.

### 6.3 Trade-off Summary for Strategy Selection
- **If success is the priority:** `big-only` (48/50, $4.26). However, the 3-task difference with `plan-execute` is not statistically significant.
- **Cost–success–speed balance:** **`plan-execute`** (45/50, $1.60, 62.5% savings, duration similar to `big-only`). For this model pair it beats `auto` on all three criteria.
- **If zero API cost is the priority:** `small-only` (39/50, $0.08 total cost, 98.0% savings), but with a clear success and duration penalty.
- **`auto`:** Not recommended with the current model pair and default thresholds.

These findings parallel Switchyard's official benchmark observations: when the local/cheap model is not sufficient on its own, the design of the planning and escalation strategy becomes decisive.

---

## 7. Limitations and Methodological Notes {#limitations}

1. **Sample size:** 50 tasks were selected by stratification from the 500-task SWE-bench Verified set. Confidence intervals for absolute success rates are wide; findings should be interpreted together with paired differences and confidence intervals.
2. **Repetitions:** Each arm was run once on each task. Because multiple repetitions were not performed, stochastic variance between runs was not measured.
3. **Model pair and hyperparameters:** The experiment was conducted with a single local model (`Muse-Glimmer-1.5-30B-NVFP4`) and a single strong model (`DeepSeek-V4.1-Flash-1214`). The `auto` arm was tested with the default threshold (`0.5`) and window (`5`) settings, without additional calibration.
4. **Quantization and sampling:** NVFP4 (4-bit) weights were used for Muse-Glimmer; quality and speed differences compared with the BF16 reference model may occur. In addition, because sampling settings were left at model defaults (`temperature=1.0` etc.), natural variation between repetitions is expected.
5. **API pricing:** DeepSeek API fees were taken from the official `Models & Pricing` page dated 30 December 2026; tariffs and peak-hour windows may change over time. The main calculation uses off-peak prices ($0.15/M input, $0.60/M output), and the sensitivity analysis uses 2× peak prices.
6. **Prompt caching effect:** Because `cached_tokens = 0` in the routing logs, all DeepSeek inputs were priced as cache-miss. When DeepSeek API's prompt caching feature activates in a real production environment, the cache-hit input fee falls to $0.003/M (off-peak); this could substantially change the `big-only` cost and relative savings rates.
7. **Local hardware power consumption and depreciation:** Electricity cost for Muse is estimated with **160 W wall power** and a $0.15/kWh tariff (~$0.03–0.08 / 50 tasks). According to the Tom's Hardware review the DGX Spark has a 240 W USB-C adapter, budgets 140 W for the NVIDIA GB10 SoC, draws ~35 W idle and ~160 W from the wall under GPU-heavy load (`nvidia-smi` showed only chip-level ~12 W idle / ~35 W vLLM load). Even if the full 240 W capacity of the power supply were used, the electricity cost of 50 tasks would stay below $0.13. Hardware purchase/depreciation, maintenance and cooling expenses are not included in this marginal calculation; real unit cost may increase depending on usage intensity.
8. **Latency conditions:** Wall-clock durations were measured on a single hardware setup (local machine with 23 GB RAM, `workers=2`; Muse on DGX Spark). Different hardware or concurrency settings will change durations.
9. **Evaluation scope:** The cost calculation covers only model/API and local electricity expenses; SWE-bench evaluation cost, Docker infrastructure and human labour are excluded. One infrastructure-caused re-run and one inconclusive test case in the evaluation are documented in §5.7.

---

## 8. Conclusion and Recommendations {#conclusion}

- **Switchyard `plan-execute` (`capable-first` + `efficient_sticky`) on 50 SWE-bench Verified tasks** preserves success close to the reference arm using only the strong API (45/50 vs 48/50; no statistically significant difference), while reducing total cost by **62.5%** ($1.60 vs $4.26; API-only 63.2%) and causing almost no loss in duration (82.0 vs 75.5 min).
- **`auto` (`efficient-first`)** is not suitable for this model pair: with 41/50 success, $1.86 cost and 187.7 minutes duration it trails `plan-execute` in every dimension. Because stage-router signals mostly fail to cross the threshold in the current harness (`fall_open` 62%), the local model's context grows uncontrolled.
- **`small-only`** offers the lowest total cost ($0.08; zero API fee) but drops success to 78.0% and lengthens duration by 2.75×; it should only be considered where the API budget must be strictly zero or success tolerance is high.
- **Future work:** Variance analysis with multiple repetitions, a larger sample size, prompt cache measurement through real DeepSeek API billing, direct wall-plug energy and hardware depreciation analysis, threshold/window calibration for the `auto` strategy, and comparison of different efficient models and the BF16 Muse version are recommended.

**Practical and strategic implications:** Even teams with an API budget should position local LLM support not as a "complete alternative to the API" but as **an architectural lever that concentrates API spending on high-value steps**. The `capable-first` planning + `efficient_sticky` implementation pattern ensures the strong model is used only where it is necessary; this approach keeps both the API bill and total latency under control in high-volume software maintenance/development workflows. Return on investment should be monitored depending on task distribution, routing threshold, real prompt-cache hit rate and local hardware usage intensity; the local model's token efficiency and hardware depreciation should be measured regularly.

---

## 9. References {#references}

- **DeepSeek API — Models & Pricing:** https://api-docs.deepseek.com/quick_start/pricing (accessed 30 December 2026; `deepseek-flash` = DeepSeek-V4.1-Flash-1214; off-peak input $0.15/M cache-miss, $0.003/M cache-hit, output $0.60/M; peak 2×).
- **OpenRouter model list:** `deepseek/deepseek-v4.1-flash-1214` — input $0.15/M, output $0.60/M, cache-read $0.003/M (accessed 30 December 2026).
- **NVIDIA NeMo Switchyard — Benchmarks:** https://github.com/NVIDIA-NeMo/Switchyard/blob/main/docs/benchmarks.md (accuracy versus cost savings relative to the strong model; evaluation and infrastructure expenses excluded).
- **Switchyard — Stage Router and Plan/Execute:** `docs/routing_algorithms/stage_router_routing.md`.
- **Tom's Hardware — NVIDIA DGX Spark review, "Power, efficiency, heat, and noise":** https://www.tomshardware.com/pc-components/gpus/nvidia-dgx-spark-review/4 (accessed 30 December 2026; 240 W USB-C PSU, 140 W budget for the NVIDIA GB10 SoC, ~35 W headless idle, ~160 W from the wall under GPU-heavy load).
- **Muse-Glimmer-1.5-30B model card and vLLM recipe:** HuggingFace `meta-models/Muse-Glimmer-1.5-30B`, `GETTING_STARTED.md`, `recipes.vllm.ai/meta-models/Muse-Glimmer-1.5-30B`.
- **SWE-bench Verified / harness:** `princeton-nlp/SWE-bench_Verified`, evaluation schema `SWE-bench/SWE-bench_Verified`.
