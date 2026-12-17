# Prompt-length estimator: design choices

Every choice that changes an estimate, with its reason. Code:
`_tools/llm_estimate.py`, `_tools/llm_features.py`, `_tools/estimator_validation.py`.
Data beside this file: `spark-long-prompt.json` (first batch of measurements),
`spark-second-batch.json` (second batch), `applicability.json`. The D-numbers are
identifiers used in the code, not a count.

```bash
python3 _tools/llm_estimate.py --dry-run --report   # fitted values, every leave-one-out point
python3 _tools/llm_estimate.py --dry-run --audit    # measurements >10% slower than expected
python3 _tools/estimator_validation.py              # v1.0 on the second batch
```

## Versions

- **v1.0** is fitted on the first batch: ten configurations of six models,
  1–7 December 2026. It is checked by leaving one model out at a time and by
  predicting prompts longer than those it was fitted on.
- The **second batch**, ten configurations of nine other models, tests v1.0.
- **v1.1**, the Explorer's version, is fitted on both batches (20 configurations,
  15 models). One equation changes because of what the test showed: the MoE
  compute rate (D41). It is checked by leaving one model out at a time.

## What is estimated

- **D1. Differences from the measured 128/128 row.** `TTFT(N) = TTFT_128 +
  prefill(N) − prefill(128)`; `ITL(N) = ITL_128 + the growth of the cache read`.
  Costs that do not depend on length stay as measured.
- **D2. Datasheet peaks.** No device is marked down for immature software.
  Efficiencies are fitted on DGX Spark and carried to the other devices, labelled
  "transferred".
- **D13. One user.** The multi-user cells are data for a later model.
- **D32. FP8 KV cache in every estimate,** as in the Explorer's capacity
  calculation; each measured run is modelled with the cache it ran.
- **D40. No estimate where the equations do not describe the deployment:** weights
  or tables read from host memory, whole experts placed on different devices, a
  recorded weight format that contradicts the measured speed (`applicability.json`),
  or an attention layout the configuration does not explain. Weaker assumptions are
  shown as conditions with the estimate.
- **D43. Same-session anchors.** A configuration with long-prompt cells is anchored
  on the Explorer-protocol run of its own session, published as its own row
  (`anchor_row`). Where none exists, the row measured with the same recipe serves.
  An older row would mix engine changes into the fit.

## Prefill

- **D42. Attention is described layer by layer** (`llm_features.layer_geometry`),
  for the prefill arithmetic and the decode traffic alike, because layers of one
  model differ: Gemma 4's global layers have 512-wide heads, its local ones 256;
  MiMo has 4 KV heads on full layers and 8 on sliding ones; MiniMax-M3 has three
  ordinary layers before 57 sparse ones; GLM-5.2 computes an index on 21 of 78
  layers. Checked against tensor shapes in the published checkpoints, and against
  their parameter counts.
- **D39. Windows and top-k selections cost as they fill:** a query at position p
  attends min(p, K) keys.
- **D29. A chunk's arithmetic and its weight sweep add.** Taking the longer of the
  two would make the first ~1K tokens of an MoE prompt almost free on a Spark; they
  are not.
- **D33. Swept bytes** are the larger of the nominal projection bytes (plus a BF16
  output head) and the served checkpoint without its input embedding and vision
  tower: quantised checkpoints keep some projections in BF16. Lookup tables are
  never swept. Measured runs use their own prefill chunk, estimates 8,192 tokens.
- **D15. Dense matrix multiplies: one efficiency for FP4 weights, one for the rest.**
- **D41. MoE matrix multiplies: one rate for every weight format** (v1.1), a fitted
  share of the BF16 peak. v1.0 charged each format at a share of its own peak, so an
  FP4 model was credited with four times the compute of a BF16 one. Fitted one
  configuration at a time, the tested MoE models do not follow the format that way. With
  each model left out in turn, one rate predicts MoE TTFT much better (paper,
  Section 11.2).
- **D5. Tensor-parallel communication is an exposed share of all-reduce time.**
  Overlap is not measured, so the share is fitted between 0 and 1.
- **D21. Pipeline stages run in series for one request;** latency is not divided by PP.

## Decode

- **D39. The cache-read share of bandwidth is a median** over pairs of
  speculation-off cells, separately for dense and MoE models; pairs whose modelled
  increment is below 0.5 ms are inside timing noise.
- **D14, D20. Speculative rows: a measured workload ratio.** ITL at ~1K padded
  tokens over the 128-token ITL, the configuration's own where measured, else the
  median. A document figure only where documents were measured: those ratios differ
  in direction between models. It is not an acceptance model.
- **D46. The ratio holds the whole change up to the context it was measured at;**
  only cache growth beyond it is added.
- **D6. The residual at longer prompts** is fitted after the cache growth is
  subtracted, as medians per length bucket, capped at 1.
- **D31, D38. Tokens per verification step** come from engine counters at one user,
  stored with the measurements; 2.5 otherwise.

## Fitting and checking

- **D8, D9, D17. Like with like.** TTFT is fitted on padded prompts, on increments
  within one configuration, prompt kind and speculation setting. Documents and code
  evaluate.
- **D12. Dense prefill is fitted on the fastest build** of a model on a device: the
  estimate describes the hardware at well-optimised software. The slower build's
  errors are reported beside the scores.
- **D10, D35. Scored cells** have the row's speculation setting, and a ratio of their
  own prompt kind.
- **D19, D37. Leave-one-out.** A whole model is left out with every build, size, ratio
  and counter; the length test hides every prompt above 18K tokens from every fit.
  Dense TTFT transfer needs more than one dense model in the fit.
- **D3, D36. Within a factor of 1.2,** the same in both directions, is a reporting
  band and not a target. Scores per model stand beside scores per cell.
- **D11. Audit.** Anything more than 10% slower than expected needs a recorded cause
  and action. Valid slow results stay; deleting only slow points would bias the fit.
- **D34. The anchors' prefix-cache state** is measured and reported, not corrected.

## Ranges

- **D18, D22. A range is the middle 80% of measured ÷ predicted** over the leave-one-out
  or length points that match the row's situation, at least ±10% for TTFT and ±8% for
  TPS, widened by the exponent 1.5 on devices other than DGX Spark (a policy).
- **D30. The lower TTFT edge is never below the row's measured 128-token TTFT.**
- **D45. One prediction function and one range function** serve the Explorer and the
  scores.
- **D47. The Explorer's calculator interpolates** between estimates written every
  2,048 tokens from 1K to 64K, plus the first token of each new prefill chunk, where
  TTFT steps up by one weight sweep (`CURVE_LENGTHS`): linearly in TTFT and in 1/TPS,
  within 1% of the equations at every length checked. At the five listed lengths it
  shows the listed estimates. Its range applies the row's factors (`range`) to the
  interpolated value, with D30's floor.
- **D23. Tables in the paper are generated** from the data by
  `_tools/paper_figures/update_inference_tables.py`.
