---
name: add-benchmark
description: Add one or more benchmark-tool result folders to the LLM Inference Benchmark Explorer (the LLM data store, assets/data/llm-benchmarks/). Use whenever the user points at a benchmark result folder and asks to add it to the whitepapers, add these results to the table, publish a benchmark run, or import a benchmark. Handles the CSV, asks for the facts the folder does not contain, writes the entry and validates it.
---

# Add a benchmark run to the Explorer

This skill is for **LLM** runs. Vision-language model runs (a VLM benchmark
tool export) go to the VLM Inference Benchmark Explorer by their own
procedure: [`skills/add-vlm-benchmark/SKILL.md`](../add-vlm-benchmark/SKILL.md).

The LLM data store, `assets/data/llm-benchmarks/`, is the single source of truth
for the
[LLM Inference Benchmark Explorer](https://whitepapers.openzeka.com/llm-inference-benchmarks/).
It is laid out like the CV store — a folder per device with a `device.json`,
one `<run id>.json` per run, and an `index.json` with the shared settings and
the list of what exists:

```
assets/data/llm-benchmarks/
├── index.json                 attribution, default targets, memory constants, devices and their runs
├── dgx-b300/
│   ├── device.json            name, base device, units, memory per GPU/node, unified or not
│   └── <run id>.json          one run = one row of the Explorer
└── 4x-dgx-spark/ …
```

The site build combines it into `/assets/data/benchmarks.json`, which the
Explorer fetches — and so does openzeka.com, cross-origin, so the store feeds
**two live sites** from one commit. A wrong number here is a wrong number on
two public pages with nothing in between to catch it. Work slowly, ask rather
than guess, and never invent a value.

**Never edit the store by hand.** `_tools/bench_import.py`, `_tools/kv_geometry.py`
and `_tools/ailb_index_fetch.py` read and write it through `_tools/bench_store.py`,
which keeps the index, the device files and the run files consistent. The one
exception is a new device's memory, below.

**Adding a run is a data-only change.** The table is generated from this file, so
no page, no JS and no CSS needs touching. Each run's own page
(`/llm-inference-benchmarks/<model>/<device>/<configuration>/`, in every
language), its sitemap entry and the link to it from the opened row are
generated from the entry at build time too. Editing those is only for adding a
*column*, which is a different job — see the `cols` array and the row loop in
`assets/js/benchmark-table.js`.

## 1. Read the folder

The benchmark tool ([LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark))
writes a folder per run:

| File | Use |
|---|---|
| `<Name>-table.csv` | **The authoritative numbers.** One row per concurrency level. |
| `models.json` | The served repo id (becomes `served_repo`, which sets the weight size), `owned_by` (engine hint), `max_model_len`. |
| `*.png`, `*.html` | Charts. **Not used** — the widget draws its own from `data_points`. |

Only three CSV columns reach the table:

| CSV column | JSON field |
|---|---|
| `Concurrency` | `data_points[].c` |
| `TTFT (Mean, ms)` | `data_points[].ttft_ms` |
| `Decode TPS (Mean, tokens/s)`, or `TPS (Mean, tokens/s)` when the CSV has no decode column | `data_points[].tps` |

The Explorer's TPS is decode speed, 1000 ÷ ITL, with TTFT excluded. Some versions
of the tool write that as `Decode TPS` and use `TPS` for tokens over the whole
request; `bench_import.py` takes the decode column whenever it is there.

Everything else the CSV carries — p50/p90 for TTFT, ITL, TPS and Latency, plus
`Throughput (RPS)` — has **no field in the table**. Read it, ignore it, do not
add fields for it.

Start here, from the repo root:

```bash
python3 _tools/bench_import.py inspect <folder>
```

It prints the parsed `data_points`, the engine hint, what Max C would be at the
file's default targets, whether the model already exists, and exactly what is
still missing. It never guesses a number.

## 2. Resolve the model

`inspect` matches the served repo against existing model names **exactly**, after
stripping quantization and variant suffixes (`Inferact/GLM-5.3-NVFP4` → `GLM-5.3`).
Substring matching is deliberately not used: `GLM-5.3-NVFP4` also contains
`GLM-5`, and reusing that row's values would publish the wrong numbers.

- **Model already in the file** → reuse `params` verbatim. It is a property of
  the *model*, not the run, so every row for one model carries the same value —
  the validator fails if they differ. Do not ask the user. The model's KV-cache
  fields are generated, not reused by hand (step 4).
- **Ambiguous** → ask which model. Do not pick.
- **New model** → ask for the parameter count (step 3), and fetch its
  `config.json` into the repo (step 4).

`intelligence_index` is never reused or typed: put `null` in the entry, and
step 5b computes it for every row.

## 3. Ask the user

Ask in one round, showing the guesses from `inspect` for confirmation. Apart from a
date the folder's timestamps suggest, nothing in this list is recoverable from it.

**Always:**

1. **Device** — must be one of exactly these strings, note the `×`:
   `Thor`, `2× Thor`, `1× DGX Spark`, `2× DGX Spark`, `3× DGX Spark`,
   `4× DGX Spark`, `8× DGX Spark`, `RTX PRO 6000`, `DGX B300`.
   Anything else fails validation and sorts last in the filter row. A genuinely
   new device is more than a new string: `add` creates its folder and its
   `device.json`, whose `memory_gb` (per GPU, node or module) and `unified`
   (whether CPU and GPU share one pool) must then be filled in — a device with
   `memory_gb: null` gets no KV cache memory limit. Ask the user for both values
   rather than guessing, edit them into `device.json`, and run the validator.
2. **Quantization** — confirm the guess from the repo name. Uppercase.
   Already in use: `BF16` `FP16` `FP8` `MXFP8` `NVFP4` `MXFP4` `FP4` `INT4` `AWQ`.
   If the run did not record a precision, say so — do **not** label it `BF16` by
   default; that is an existing data problem the validator already warns about.
   The weight size comes from the served checkpoint (step 4); the label's bytes
   per parameter (`memory.weight_bytes_per_param`) are only the fallback when no
   checkpoint is recorded. A format not in that table fails validation until it
   is added. The KV cache is assumed FP8 for every row, whatever the weights are
   (`memory.kv_cache_bytes_per_value`), so the label does not change it.
3. **Inference engine** — confirm the `owned_by` hint. `vLLM` or `SGLang`,
   spelled exactly like that.
4. **Speculative decoding** — did the run guess tokens ahead and verify them?
   Ask it in those words: that is what the column is called. If yes, ask which
   mechanism and how far ahead — multi-token prediction (MTP) to a depth *k*, a
   draft model, or a vendor implementation such as DSpark — then set
   `mtp: true`, put the depth in `mtp_k`, and name the mechanism in the notes,
   because the column itself only shows Yes. If no, `mtp: false` and
   `mtp_k: null`.

   **The two fields are still named `mtp` and `mtp_k`.** That is deliberate, not
   a leftover: the column was renamed from MTP to Speculative Decoding because
   MTP is only one mechanism, but `/assets/data/benchmarks.json` is fetched
   cross-origin by another site, so the field names did not change with it. Do not "fix" them.
5. **TP / DP / PP** — the parallelism actually used. `dp` and `pp` are `null`
   when not used, but **`tp` is always a number — `1` on a single GPU or node**.
   The memory limit reads `tp × dp × pp` as the number of devices the run
   occupied, so on a DGX B300 (eight GPUs) the difference between TP=2 and TP=8
   is four times the memory; the validator rejects a null `tp`. Never assume a
   B300 run used all eight GPUs. For an *N*× DGX Spark or *N*× Thor device the
   validator expects `tp × dp × pp == N`.
6. **Notes** — optional, one line. Tell the user what usefully goes here:
   - the served repo, when it is not obvious — `Model: zai-org/GLM-5.3`
   - context length — `1M context`, `4K context`
   - engine build — `vLLM v0.22.0`, `eugr nightly`
   - kernels and backends — `CUTLASS MoE, FlashInfer attn`
   - memory settings — `GMU 0.7`, `KV fp8`
   - the speculative-decoding mechanism, its depth, and what it bought —
     `Speculative MTP k=3. +24% TPS at C1`, or `DSpark k=8`
   - a comparison against a sibling run — `NVFP4 is 2.2x faster than FP16 at C1`

   If the notes mention `PP=` or `DP=`, the matching field must be set or the
   validator warns that the column will render blank.
7. **Measurement date** — the day the benchmark ran, as `YYYY-MM-DD`
   (`YYYY-MM` when only the month is known). It is the run's date, not the
   model's release date: the Explorer's Date column and Measured filter show it.
   Propose it from the result folder's timestamps and ask the user to confirm.
   If nobody knows, store `null` (the validator warns) rather than guessing.
8. **Any other unverified results?** Runs that were measured but are not going in
   as their own row — a variant with no full sweep, a partial re-run, a
   configuration tested once. These belong in `notes` on the row they relate to,
   phrased so a reader knows they are not in the table:
   `nvidia eugr variant exists with +28% TPS but full sweep unavailable`.
   Do not create a row for a run without its own `data_points`.

**Only when the model is new to the file:**

9. **Parameter count** — as released, e.g. `753B`, `27B`, `2.8T`. For
   mixture-of-experts models this is the **total**, not the active-per-token
   count: the column tracks weight memory, not per-token compute. It is now
   load-bearing — the memory limit multiplies it by the quantization's bytes
   per parameter to get the weight size — so a wrong figure moves a number.

Do not ask for the Intelligence Index: step 5b computes it.

## 4. Store the Hugging Face data, then generate the fields

The capacity columns show the smaller of two limits: the speed limit
(`floor(Max C × multiplier)`) and the KV cache memory limit — how many user
sessions fit in the KV cache left beside the model weights. The page's how-to
explains the method. This step produces its inputs, and **none of them is typed
by hand**. The model's and the checkpoint's Hugging Face data is pulled into
`_tools/model_meta/` (its `README.md` describes every file), and
`_tools/kv_geometry.py` derives the fields from it. `bench_import.py add`
refuses a row whose data is not stored yet, and the validator recomputes every
field and checks every stored file's sha256.

| Stored in `_tools/model_meta/` | What it is |
|---|---|
| `models/<model>/config.json` | the model's `config.json`, byte-identical to Hugging Face at a pinned commit. Native Mistral repos publish `params.json` instead; `fetch-model` stores that as `params.json` and records `config_file` in `model.json` |
| `models/<model>/model.json` | repo, revision, architecture file, sha256, and the HF model info (dates, licence, base model, parameter counts) |
| `checkpoints/<org>--<name>.json` | a served checkpoint: pinned revision, every weight file and its size, declared quantization |
| `runs/<row-id>/models.json` | the result folder's own record of what the run served |

**a. The served checkpoint.** `served_repo` is the repo the run loaded — the
`served_repo` line `inspect` prints from `models.json`. Confirm it with the
user; if the folder has no `models.json`, ask. If `inspect` says the checkpoint
is not recorded, pull it:

```bash
python3 _tools/kv_geometry.py fetch-checkpoint <served-repo>
```

If the run used a local quantization that is not on Hugging Face, set
`served_repo` to `null`: the weights are then estimated as parameters × bytes
per parameter, and the row says so.

**b. New model only — pull its config and model info.** Use the publisher's
repo (the unquantized release; `inspect` prints the served repo's declared
`base_model` when it has one):

```bash
python3 _tools/kv_geometry.py fetch-model "<Model display name>" <publisher/repo>
```

The display name must be exactly the `model` string the entry will carry. The
command prints the six fields it derives. Gated repos need `HF_TOKEN` in the
environment. Record the repo and commit in your report to the user.

**c.** `bench_import.py add --folder <result-folder>` (step 5) then keeps the
run's `models.json` and writes every generated field into the run files.
To regenerate the fields at any other time: `python3 _tools/kv_geometry.py apply`.

What the six model fields mean, all at one byte per stored value except the
state (`kv_geometry.py` documents each rule in code):

| Field | What it is |
|---|---|
| `kv_bytes_per_token` | cache growth per token over the layers whose cache grows with context — `2 × KV heads × head size` per full-attention layer, or the compressed latent (+ index keys on the layers that own an indexer) for MLA; divided over `min(TP, kv_heads)` GPUs |
| `kv_window_bytes` | sliding-window layers: fixed per session, `window × per-token size` of those layers |
| `kv_heads` | KV heads of the full-attention layers; `null` = the cache is copied whole to every GPU (MLA, DeepSeek V4) |
| `kv_replicated_bytes_per_token` | single-head index keys (Qwen QSA indexer, MiniMax sparse attention), copied to every GPU |
| `kv_state_bytes` | the fixed recurrent + convolution state of linear-attention, Mamba and KDA layers per session, as vLLM keeps it (convolution BF16, recurrent state in the model's declared dtype, two pages per request); divided over TP |
| `model_context_length` | the model's own context window, `max_position_embeddings` (or `model_max_length`) — not the run's launch length |

**If the tool says the layout is unsupported**, it sets the KV fields to `null`
and the row shows its speed limit alone, with an explanation in its Capacity
summary. That is the correct outcome for a cache the tool does not understand —
**never enter numbers by hand to get a memory figure**. Tell the user which
config fields it could not place. Supporting a genuinely new kind of cache means
adding one rule to `geometry()` in `kv_geometry.py` that keys on the config
fields, never on a model name, so it covers the next model of that kind too.

**Sanity-check the printout** against the model card before finishing: per-token
sizes in the file range from about 1.6 KB (DeepSeek-V4.1-Flash) to about 190 KB
(GLM-4.6 and GLM-4.7). A figure in megabytes means a layer type was misread.

The KV cache is assumed stored at FP8 for every row, whatever the weights are:
the cache precision is an engine setting, so every configuration can run with
one. Two limits are deliberate and are explained on the page rather than
modelled: rows whose served checkpoint does not fit the standard memory
allocation (the run offloaded, or gave the engine more memory) show the speed
limit only; and engine-specific storage details — block rounding, scale bytes,
separate cache pools, experts spread over data-parallel ranks — are not
followed.

## 5. Build the entry

Every entry carries **all 24 keys in this order**, `null` where a value does not
apply:

| Field | Type | Source |
|---|---|---|
| `id` | string | you construct it — see below |
| `model` | string | display name; match an existing one exactly if the model is known |
| `params` | string | user, or reused from a sibling row |
| `intelligence_index` | number \| null | `null` in the entry; set by step 5b |
| `device` | string | user; one of the eight exact strings |
| `quantization` | string | user; uppercase |
| `engine` | string | user; `vLLM` or `SGLang` |
| `mtp` | boolean | user; the column headed **Speculative Decoding** |
| `mtp_k` | number \| null | user; the depth guessed ahead, null when `mtp` is false |
| `tp` | number | user; `1` on a single GPU or node, never null |
| `notes` | string | user; `""` when there is nothing to say; facts about the run only, no company names |
| `measured` | string \| null | user, step 3 — `YYYY-MM-DD` (or `YYYY-MM`), the day the benchmark ran |
| `sources` | array | `[]`, or the URL of the white paper this run came from |
| `data_points` | array | the CSV — `{c, ttft_ms, tps}`, ascending by `c` |
| `dp` | number \| null | user |
| `pp` | number \| null | user |
| `kv_bytes_per_token` | number \| null | generated — leave `null`, `kv_geometry.py apply` fills it |
| `kv_window_bytes` | number \| null | generated |
| `kv_heads` | number \| null | generated |
| `model_context_length` | number \| null | generated |
| `kv_replicated_bytes_per_token` | number \| null | generated |
| `kv_state_bytes` | number \| null | generated |
| `served_repo` | string \| null | step 4a — the checkpoint the run loaded, from `models.json` |
| `weights_gb` | number \| null | generated from `served_repo` |

**`id` convention** — lowercase, underscore-separated, and unique because deep
links (`#id`) target it:

```
<model-slug>_<device-slug>_<quant>_<engine>[_<extras>]
glm-5.3_b300_nvfp4_vllm
deepseek-v4-flash_4spark_nvfp4_vllm_tp2dp2_c1
```

Device slugs: `thor`, `2thor`, `1spark`…`8spark`, `rtxpro6000`, `b300`. Add an extra
segment (`_tp4`, `_mtp`, `_c1`) only when it is needed to distinguish the row
from an existing one.

Write the finished entry to a temporary JSON file, then:

```bash
python3 _tools/bench_import.py add /tmp/entry.json --folder <result-folder>
```

That rejects unknown or missing fields and duplicate ids, enforces the key order,
sorts `data_points`, inserts the row next to its siblings, and preserves the
file's exact formatting so the diff is only the new entry. It refuses the entry
if the model's or the checkpoint's Hugging Face data is not stored (step 4), or
if `served_repo` disagrees with the folder's `models.json`; it then keeps that
`models.json` under `_tools/model_meta/runs/` and fills in every generated field.

## 5b. Refresh the Intelligence Index — every row

```bash
python3 _tools/ailb_index_fetch.py            # dry run: shows what would change
python3 _tools/ailb_index_fetch.py --write    # only after the user approves the dry run
```

The Intelligence Index comes from [ai-leaderboard.dev](https://www.ai-leaderboard.dev).
The script downloads the site's data, computes the index for **every** model in
the store with a pinned copy of the site's method (60% Agentic Coding Index +
40% Scientific Knowledge Index, missing benchmark scores estimated from the
ones a model has), and rewrites the field on every row. Recomputing every row
each time keeps all of them on one snapshot of the site, so rows you did not
touch can move. That is expected; say so to the user.

The script does all of the reading and all of the arithmetic. Your part is the
judgement around it:

- **Show the user the dry run**: the new model's value (or that it gets none),
  the "No name match" list, and how many other rows change.
- **"No name match"** means the cell will show a dash. If the new model is on
  that list, look at its near misses. If one is the *same model* under another
  name (an effort suffix such as `(max)`, or a size the site's name leaves out),
  propose a `PINNED` entry in `_tools/ailb_index_fetch.py` and ask the user
  before adding it. A different version, a preview against a release, or a
  different size is **not** the same model: leave it. Never pick one yourself.
- **STOP** means a safety check failed and nothing was written (the site's
  structure changed, an anchor model is missing, too few models were read).
  Report the message and the likely cause. Do not work around it.
- **DRIFT** means the site's own displayed values no longer match our copy of
  its method, so the site has changed its method. Show the list to the user;
  only they decide between `--write --accept-drift` (keep our pinned method)
  and having the method updated. Never change `METHOD`, the weights or the
  constants in the script yourself. If the drift message says the site's
  values could not be read, the site was slow or down: run the dry run again
  later before offering `--accept-drift`.
- **Never** read an index value off the site yourself, and never type an
  `intelligence_index` into the store by hand.
- The drift check renders the site with Chrome or Chromium. Without one it is
  skipped with a note; tell the user it was skipped.
- The attribution line under the widget and the `attribution` block in
  `index.json` are a condition of using the data: do not remove them.

## 6. Validate

```bash
python3 _tools/validate.py       # exit 0 = safe to publish
```

Errors must be fixed. Warnings need judgement. These are known properties of the
existing data, not new faults you introduced — read each one, decide, and tell
the user what you decided:

- **single data point (C=1)** — real, and worth telling the user: Max C and both
  capacity figures then rest on one measurement.
- **Max C above a failing level** — the run passes at a high C but fails a lower
  one. Almost always a TTFT outlier in the source data. Show the user and ask
  before publishing; the fix belongs in the data, not the code.
- **TTFT falls as concurrency rises** — the sweep was probably not measured under
  equivalent conditions. Flag it.
- **BF16 without a recorded precision** — see question 2.
- **rows that render identically** — an error, not a warning: two rows with the
  same model/device/quant/engine/mtp/tp/dp/pp are indistinguishable to a reader.
  Set the parallelism fields or add notes.
- **weights exceed the assumed memory budget** — the served checkpoint ÷
  (tp × pp) does not fit in one device's standard share. The run evidently
  worked, so it gave the engine more memory than the standard allocation, or
  kept part of the model or its KV cache in CPU memory or on disk. Check that
  `served_repo`, `tp` and `pp` are right, then tell the user. The row's capacity
  rests on the speed estimate alone, and its Capacity summary says so.
- **differ from what kv_geometry.py derives** / **no _tools/model_meta/models
  entry** / **no checkpoints record** / **does not match its recorded sha256** —
  errors: a generated field or a stored file was edited by hand, or step 4 was
  skipped. Run step 4 again, never patch the number.
- **served_repo … but the run's models.json says …** — error: the entry names a
  different checkpoint from the one the run reported. Ask the user.
- **engine … but the run's models.json says it was served by …** — the engine
  label disagrees with the tool's own record. Ask the user which is right.
- **no served_repo** — the weights are estimated from the parameter count. Fine
  for a local quantization; otherwise record the repo.
- **unsupported cache layout** / **no KV-cache size** — the model's KV fields
  are null and its rows show the speed limit alone. Tell the user which config
  fields the tool could not place.
- **context window shorter than the default agentic context** — the model
  cannot hold a 64K session, so its agentic capacity shows a dash. Correct if
  the config says so; tell the user.

## 6b. Regenerate the prompt-length estimates

The Explorer's "Prompt length" control shows estimated TTFT and TPS at 1K–64K
for every row, read from `assets/data/llm-estimates.json`. That file is
generated, never edited by hand. After any change to the store, rebuild it and
check it is current:

```bash
python3 _tools/llm_estimate.py           # rewrites assets/data/llm-estimates.json
python3 _tools/llm_estimate.py --check   # exit 0 = the file matches the store
```

A row is estimated when its model has a `config.json` under
`_tools/model_meta/models/` (step 4) and a C=1 measurement. The script prints
any row it skipped or withheld and why; tell the user.

Some deployments do not fit the estimator's equations, and an ordinary estimate
for them would be wrong. Add the row's id, a reason (`offload`,
`expert_parallel` or `precision_conflict`) and one sentence of evidence to
`_tools/estimator_data/applicability.json` when:

- part of the weights or a lookup table is read from host memory (a lookup
  table on disk that the run was measured with is fine);
- expert parallelism is on, or DP is used with a checkpoint too large for one
  replica;
- the measured speed contradicts the recorded weight format: at one user without
  speculation, 1 ÷ TPS should not be far below checkpoint size ÷ memory bandwidth
  for a dense model.

The Explorer then shows the reason in place of the estimate. A model whose
attention layout the script cannot read is withheld by itself; tell the user
rather than forcing it. Long-prompt measurements of our own
(TTFT and ITL at 1K–64K, one user) go in `_tools/estimator_data/` and are what
the estimator is fitted and validated on. Add them there when a run includes
them, then rerun.

## 7. Add a changelog entry

Each new run gets **its own** entry at the top of `_data/changelog.yml`
(newest first). It appears on `/changelog/` and in "What's new" on the
home page, in every language, linked to the run's own page:

```yaml
- date: 2026-10-01          # the day the run goes live (the merge day)
  type: benchmarks
  run: <the run's id — its file name in the store, without .json>
  text:
    en: "Qwen3.8-27B on a single RTX PRO 6000: FP8 weights served with vLLM, with MTP speculative decoding (k=3), measured up to 128 concurrent requests."
    tr: "…"
    nl: "…"
```

One sentence, from the entry's own fields: model (and size), device,
precision, engine, parallelism, speculative decoding, context length — and
anything notable from `notes`. Translate it (terms:
`skills/add-white-paper/TERMINOLOGY.md`). **Show the user the three sentences
and add them only once they approve.** A re-import or a correction of an
existing row gets no entry: the changelog lists additions, not fixes. Then:

```bash
python3 _tools/check_changelog.py   # exit 0 = every id resolves, all languages present
```

## 8. Report back

The run's page address is built from its fields — model, device, then
quantization, engine, `tp`/`dp`/`pp` and speculative decoding (for example
`/llm-inference-benchmarks/glm-5-3/dgx-b300/fp8-sglang-tp4/`). Tell the user
that address. Once a row is live its address is permanent: **correcting one of
those fields on an existing row moves its page**, so links and search results
pointing at the old address stop working. Do it only when the value was wrong,
and say so when you report.

Say plainly that the change is **local only**: the table on the live sites
changes only once it is committed, reviewed and merged, and publishing new
figures needs the author's approval. Never describe the row as "published". Then
tell the user: the id added, its Intelligence Index from step 5b (or why it has
none) and how many other rows' values moved, the Max C the row will show at the default targets,
its chat and agentic capacity **and which limit set each** (speed targets or KV
cache memory — open the row on the page to read its Capacity summary), and every
warning the validator raised with your reading of it.

If the model was new, say so and paste the generated fields `add` printed (or
`python3 _tools/kv_geometry.py show "<model>"`), with the config repo and
commit, so a person can check it. Before finishing,
`python3 _tools/kv_geometry.py verify --online` confirms the stored files still
match Hugging Face.

If the run introduces a **quantization format not already explained** in the
how-to glossary, say so — the glossary on `llm-inference-benchmarks.md`,
`tr/llm-inference-benchmarks.md` and `nl/llm-inference-benchmarks.md` should
gain a line, in all three languages (terms: `skills/add-white-paper/TERMINOLOGY.md`).

## Keeping this skill true

The field table in step 5 and the CSV mapping in step 1 mirror the real schema.
**If a field is added to or removed from the run files, or the benchmark
tool's CSV headers change, update this file in the same commit** — along with the
`cols` array and row loop in the widget (edit `benchmark-table.js`, then copy
its body into the `.tr.js` and `.nl.js` files — only the `S` string block
differs between them), `REQUIRED` in
`_tools/validate.py`, and `FIELDS` / `CSV_*` in `_tools/bench_import.py`. The
KV cache memory calculation is implemented in `memoryBudget()` / `sessionBytes()`
/ `capacity()` in the widget, mirrored by the memory check in
`_tools/validate.py`, fed by `geometry()` in `_tools/kv_geometry.py`, and
explained in the how-to of the three `llm-inference-benchmarks.md` files
(English, `tr/`, `nl/`); change all
of them together, and step 4 here if its inputs change. A skill that describes a
stale schema is worse than no skill, because it will be followed.
