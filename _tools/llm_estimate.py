#!/usr/bin/env python3
"""Estimate one-user TTFT and decode speed (TPS = 1/ITL) at longer prompts for
every Explorer row, from its 128/128 measurement.

    python3 _tools/llm_estimate.py                  # fit v1.1, validate, write assets/data/llm-estimates.json
    python3 _tools/llm_estimate.py --report         # also print every validation point
    python3 _tools/llm_estimate.py --check          # exit 1 if the file is not what this run writes
    python3 _tools/llm_estimate.py --audit          # every slow measurement needs a recorded cause
    python3 _tools/llm_estimate.py --version 1.0    # v1.0 (first batch only), printed only

Method (anchor-preserving differences; nothing that does not depend on length
is modelled, it stays as measured):

  TTFT(N)  = TTFT_anchor + prefill_time(N) - prefill_time(128)
  ITL(N)   = ITL_anchor  + kv_read_time(N) - kv_read_time(anchor)         no speculation
  ITL(N)   = ITL_anchor x ratio(N) + (kv_read_time(N) - kv_read_time(~1K)) / tokens_per_step
                                                                          speculative decoding
prefill_time sums, chunk by chunk, compute time plus one read of the weights
(D29: the measured short-prompt increments show the sweep does not hide the
arithmetic), plus the tensor-parallel all-reduce traffic. Peaks are datasheet
values; seven efficiencies are fitted on our DGX Spark long-prompt measurements.
v1.0 is fitted on the first batch (estimator_data/spark-long-prompt.json);
estimator_validation.py tests it on the second (spark-second-batch.json), nine
models it was not fitted on. v1.1, the Explorer's, is fitted on both batches and
changes one equation the test showed to be wrong, the MoE compute rate (D41). Each measured configuration is
anchored on the Explorer row of its own session. Rows on other devices use the
same efficiencies with their own datasheet peaks ("transferred"). Decisions are
in estimator_data/DECISIONS.md.
"""
import argparse
import datetime
import json
import math
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import bench_store  # noqa: E402
import llm_features  # noqa: E402

OUT = ROOT / "assets" / "data" / "llm-estimates.json"
DATA = HERE / "estimator_data" / "spark-long-prompt.json"
SECOND = HERE / "estimator_data" / "spark-second-batch.json"
VERSION = "1.1"
VERSIONS = ("1.0", "1.1")          # fitted on the first batch; on both
# The one equation that differs: v1.0 charges MoE matrix multiplies at a share of
# the weight format's own peak, v1.1 at one share of the BF16 peak for every
# format, which is what the measurements of both batches show (D41).


def model_features(model):
    """Features of a model, or None without a config."""
    cfg = llm_features.config(model)
    if cfg is None:
        return None
    return dict(llm_features.features(cfg), **llm_features.extras(model))


LENGTHS = [1024, 4096, 16384, 32768, 65536]
OUTPUT_TOKENS = 256
ANCHOR_PROMPT = 128
ANCHOR_OUTPUT = 128
CHUNK = 8192                      # prefill chunk (tokens per scheduler step)
# D47: the lengths the Explorer's calculator interpolates between: every 2,048
# tokens from 1K to 64K, plus the first token of each new prefill chunk, where
# TTFT steps up by one weight sweep. Linear interpolation (TTFT, and 1/TPS)
# stays within 1% of the equations at every length checked.
CURVE_LENGTHS = sorted({1024} | set(range(2048, LENGTHS[-1] + 1, 2048))
                       | {k * CHUNK + 1 for k in range(1, LENGTHS[-1] // CHUNK)})
PREFILL_OVERLAP = False           # D29: False = a chunk's compute and weight sweep add; True = max() (perfect overlap, the pre-D29 form, kept for the paper's ablation)
ABLATE = frozenset()              # paper ablations only (Section 9.8): "no_attn", "one_sweep", "no_comm"
BAND = 0.20                       # reporting band: measured within a factor 1.2 of the prediction (D36)
WEIGHT_READ_EFF = 0.8             # share of datasheet bandwidth a weight sweep reaches
DEFAULT_TOKENS_PER_STEP = 2.5  # explicit prior where counter measurements are unavailable
# Engine-counter means (emitted tokens per verification step at ~1K padded
# prompts), stored per configuration in the data file and reported in paper
# Section 9.3. These are counter readings, NOT spec-on/off speed-up.
SPEC_TOKENS_PER_STEP = {c["key"]: c["tokens_per_step"] for f in (DATA, SECOND)
                        for c in json.loads(f.read_text(encoding="utf-8"))["configs"] if c.get("tokens_per_step")}

# Datasheet values. Compute is dense tensor throughput per device (GPU, node or module).
DEVICES = {
    "DGX Spark":    dict(bw=273e9,   peak=dict(fp4=500e12, fp8=250e12, bf16=125e12), link=25e9),
    "DGX B300":     dict(bw=8.0e12,  peak=dict(fp4=13.5e15, fp8=4.5e15, bf16=2.25e15), link=900e9),
    "RTX PRO 6000": dict(bw=1.792e12, peak=dict(fp4=2e15, fp8=1e15, bf16=0.5e15), link=64e9),
    "Thor":         dict(bw=273e9,   peak=dict(fp4=1035e12, fp8=517e12, bf16=259e12), link=25e9),
}
VALIDATED = {"DGX Spark"}
FP4 = {"NVFP4", "FP4", "MXFP4"}
BYTES_PER_PARAM = {"NVFP4": 0.5625, "FP4": 0.5625, "MXFP4": 0.53, "INT4": 0.53, "AWQ": 0.53,
                   "FP8": 1.0, "MXFP8": 1.03, "BF16": 2.0, "FP16": 2.0}
FP8 = {"FP8", "MXFP8"}


def device_of(row):
    d = row["device"]
    for k in DEVICES:
        if k in d:
            return k
    return None


AT_BF16 = {"BF16", "FP16", "INT4", "AWQ"}     # INT4 and AWQ kernels multiply in 16-bit


def dtype_of(q):
    if q not in FP4 | FP8 | AT_BF16:
        raise ValueError(f"no compute rate for weight format {q!r}")
    return "fp4" if q in FP4 else "fp8" if q in FP8 else "bf16"


APPLICABILITY = HERE / "estimator_data" / "applicability.json"


def applicability(row, feats):
    """(withheld reason or None, conditions) of a row's long-prompt estimates (D40).
    The equations divide the weights and caches of one request evenly over TP, read
    them from the device's own memory and run its stages in series. A deployment
    that does something else gets no estimate; one that rests on an assumption the
    record does not settle is shown with that condition."""
    listed = json.loads(APPLICABILITY.read_text(encoding="utf-8"))["withheld"].get(row["id"])
    if listed:
        return listed[0], []
    cond = []
    if (row.get("dp") or 1) > 1:
        cond.append("replica")               # one of the DP replicas is assumed to serve the request alone
    if row["quantization"] == "BF16" and "default" in row["id"]:
        cond.append("precision")             # the run did not record its weight format; BF16 is assumed
    if feats.get("lookup_tables"):
        cond.append("lookup")                # n-gram or per-layer tables are looked up, not timed
    if feats["sparse_attention"]:
        cond.append("sparse")                # selection and index reads follow the config, not a kernel trace
    return None, cond


# D32: every Explorer estimate assumes an FP8 KV cache (one byte per value),
# the same assumption as the Explorer's capacity calculation. A measured run is
# modelled with the cache it actually used (kv_cache_dtype in the data file).
KV_BYTES = {"fp8": 1, "bf16": 2}
EXPLORER_KV_DTYPE = "fp8"


def swept_weight_bytes(row, feats, q):
    """Bytes one forward pass reads (D33). Projection weights at the nominal
    width of the weight format, plus the LM head in BF16 (it runs once per
    forward pass). Where the served checkpoint's size is known, the larger of
    that and the checkpoint less what a forward pass never reads: the input
    embedding table and a vision tower. A checkpoint holding n-gram or per-layer
    lookup tables keeps the nominal count. Quantized checkpoints keep some
    projections in BF16 (linear-attention blocks, gates, the first and last
    layers), which the nominal width misses: for Qwen3.8-27B NVFP4 the
    nominal count is 13 GB, the checkpoint 26 GB."""
    nominal = feats["total_params"] * BYTES_PER_PARAM.get(q, 2) + feats.get("lm_head_params", 0) * 2
    ck = row.get("weights_gb")
    if not ck or feats.get("lookup_tables"):
        return nominal
    return max(nominal, ck * 1e9 - feats.get("embed_params", 0) * 2 - feats.get("vision_params", 0) * 2)


class Model:
    """Everything the equations need about one configuration."""

    def __init__(self, row, feats, kv_dtype=EXPLORER_KV_DTYPE, chunk=None, version=VERSION):
        self.row = row
        self.version = version
        self.moe_one_rate = version != "1.0"
        self.dev = DEVICES[device_of(row)]
        self.tp = row.get("tp") or 1
        self.pp = row.get("pp") or 1
        self.q = row["quantization"]
        self.f = feats
        # bytes one prefill chunk reads: every layer's weights (a chunk of
        # thousands of tokens reaches nearly every expert), D33
        self.weight_bytes_dev = swept_weight_bytes(row, feats, self.q) / self.tp
        self.kv_dtype = kv_dtype
        self.chunk = chunk or CHUNK      # a measured run's own prefill budget where it was set
        v = KV_BYTES[kv_dtype]
        # every layer's own cache, split over at most its KV heads or held by every device;
        # one request visits all PP stages serially, so nothing is divided by PP
        tr = feats["traffic"]
        self.kv_held = [(K, b / min(self.tp, k) * v) for (K, k), b in sorted(tr["held"].items())]   # reads that stop at K tokens
        self.kv_traffic_per_token = (sum(b / min(self.tp, k) for k, b in tr["shared"].items()) + tr["copied"]) * v


def _keys_attended(budget, n):
    """Sum over query positions p < n of min(p, budget): the keys a prompt's
    queries attend in a layer with a fixed key budget (sliding window or
    sparse top-k selection). Quadratic below the budget, linear above (D39)."""
    if n <= budget:
        return n * n / 2
    return budget * n - budget * budget / 2


def window_flops(f, a, b):
    """FLOPs of the fixed-budget attention layers for prompt positions a..b."""
    w = f.get("windows")
    if w is None:  # features without the split: saturated budget everywhere
        return f["lin_attn"] * (b - a)
    return sum(per_key * (_keys_attended(K, b) - _keys_attended(K, a)) for K, per_key in w.items())


def prefill_time(m, n, eff):
    """Seconds to process an n-token prompt, without the fixed costs."""
    d, f = m.dev, m.f
    eff_lin = eff["moe"] if f["moe"] else (eff["dense"] if dtype_of(m.q) == "fp4" else eff.get("dense8", eff["dense"]))
    lin_dtype = "bf16" if f["moe"] and m.moe_one_rate else dtype_of(m.q)
    r_lin = d["peak"][lin_dtype] * eff_lin * m.tp
    r_att = d["peak"]["bf16"] * eff["attn"] * m.tp
    read = m.weight_bytes_dev / (d["bw"] * WEIGHT_READ_EFF)
    comm_per_token = 0.0
    if m.tp > 1:
        g = m.tp
        # two all-reduces per layer of hidden-size BF16 activations, ring
        # transfer volume 2(g-1)/g; "link" is the exposed share of that time
        comm_per_token = eff["link"] * 2 * f["layers"] * f["hidden"] * 2 * 2 * (g - 1) / g / (d["link"] * 0.9)
    t, a = 0.0, 0
    while a < n:
        b = min(n, a + m.chunk)
        k = b - a
        compute = 2 * f["lin_params"] * k / r_lin \
            + (0 if "no_attn" in ABLATE else (f["pair_flops"] * (b * b - a * a) + window_flops(f, a, b)) / r_att)
        if "one_sweep" in ABLATE and a > 0:
            read = 0.0
        if "no_comm" in ABLATE:
            comm_per_token = 0.0
        # D29: compute and the chunk's weight sweep add; the earlier max()
        # assumed perfect overlap, which the 128-to-1K increments contradict
        t += (max(compute, read) if PREFILL_OVERLAP else compute + read) + comm_per_token * k
        a = b
    return t


def kv_class(m):
    return "moe" if m.f["moe"] else "dense"


def kv_time(m, context, eff_kv):
    """eff_kv: one share of bandwidth, or {"dense": x, "moe": y} (D39)."""
    e = eff_kv[kv_class(m)] if isinstance(eff_kv, dict) else eff_kv
    held = sum(b * min(context, K) for K, b in m.kv_held)
    return (m.kv_traffic_per_token * context + held) / (m.dev["bw"] * e)


def kv_growth(m, a, b, eff_kv):
    """Seconds one decode step's cache read grows by between contexts a and b."""
    if m.kv_held:
        return kv_time(m, b, eff_kv) - kv_time(m, a, eff_kv)
    return kv_time(m, b - a, eff_kv)     # linear in the context


# ------------------------------------------------------------------ fitting

def load_measurements(rows_by_id, version=VERSION):
    """The configurations a version is fitted on: the first batch (1.0), or both
    (1.1). Each is anchored on the Explorer row of its own session where one
    exists (anchor_row), else on the row measured with the same recipe."""
    doc = json.loads(DATA.read_text(encoding="utf-8"))
    entries = list(doc["configs"])
    if version != "1.0":
        second = json.loads(SECOND.read_text(encoding="utf-8"))
        assert second["columns"] == doc["columns"]
        entries += [c for c in second["configs"] if not c["repeat"]]
    out = []
    for c in entries:
        rid = c.get("anchor_row") or c["row"]
        row = rows_by_id.get(rid) if rid else None
        base = dict(row) if row else {}
        base.update(device=c["device"], tp=c["tp"], quantization=c["quantization"], model=c["model"])
        if not row:
            base.setdefault("weights_gb", None)
            from kv_geometry import geometry, load_meta
            cfg = json.loads((HERE / "model_meta" / "models" / llm_features.kg.slug(c["model"]) / "config.json").read_text())
            base.update({k: v for k, v in geometry(cfg).items() if k.startswith("kv_")})
        feats = model_features(c["model"])
        cells = [dict(zip(doc["columns"], x)) for x in c["cells"]]
        out.append(dict(key=c["key"], row=row, model=Model(base, feats, c["kv_cache_dtype"], c.get("prefill_chunk"), version), cells=cells,
                        own_anchor=any(x["kind"] == "synthetic" and x["prompt_tokens"] <= ANCHOR_PROMPT * 1.5 for x in cells)))
    return out


def synthetic(cell):
    return cell["kind"] == "synthetic"


def ttft_residuals(configs, eff, select=synthetic):
    """log(pred/meas) of each config's TTFT points, each predicted from the
    config's own shortest measured point of the same prompt kind and the same
    speculation setting (anchor-free; on and off were often measured on
    different days, so mixing them in one chain adds session noise).
    The fit uses padded prompts by default: they change the length and nothing
    else. Real documents are a validation set (on Qwen3.8-Flash-Next they
    prefill 35-45% slower than padded prompts of the same length; on the other
    models within ~5%)."""
    res = []
    for c in configs:
        for kind, spec in sorted({(x["kind"], x["spec_on"]) for x in c["cells"]}):
            pts = sorted((x for x in c["cells"] if x["ttft_ms"] and x["kind"] == kind and x["spec_on"] == spec
                          and select(x) and x["prompt_tokens"] > ANCHOR_PROMPT * 1.5),
                         key=lambda x: x["prompt_tokens"])
            if len(pts) < 2:
                continue
            b = pts[0]
            pb = prefill_time(c["model"], b["prompt_tokens"], eff)
            for x in pts[1:]:
                pred = b["ttft_ms"] + (prefill_time(c["model"], x["prompt_tokens"], eff) - pb) * 1e3
                res.append(math.log(max(pred, 1) / x["ttft_ms"]))
    return res


def slower_builds(configs, select=synthetic):
    """D12: among configurations of the same model, device, parallelism and
    quantization, only the fastest build feeds the prefill fit. A device is not
    judged by its slower software (D2). Speed = measured TTFT increase between
    the shortest and longest prompt length both builds measured, prompts of the
    fitted kind, speculation off where available. The slower builds stay in the
    validation."""
    groups = {}
    for c in configs:
        m = c["model"]
        groups.setdefault((m.row.get("model"), m.row.get("device"), m.tp, m.row.get("quantization")), []).append(c)
    out = set()
    for cs in groups.values():
        if len(cs) < 2:
            continue
        def series(c):
            pts = [x for x in c["cells"] if x["ttft_ms"] and select(x)]
            off = [x for x in pts if not x["spec_on"]]
            return {x["prompt_tokens"]: x["ttft_ms"] for x in (off or pts)}
        ser = {c["key"]: series(c) for c in cs}
        common = set.intersection(*(set(v) for v in ser.values() if len(v) >= 2)) if any(len(v) >= 2 for v in ser.values()) else set()
        cand = [k for k, v in ser.items() if len(v) >= 2 and common <= set(v)]
        if len(common) < 2 or len(cand) < 2:
            continue
        lo, hi = min(common), max(common)
        best = min(cand, key=lambda k: ser[k][hi] - ser[k][lo])
        out |= {k for k in cand if k != best}
    return out


FASTEST_DECODE_BUILD_ONLY = False  # D16, retired 8 Dec 2026 (D32): the "slower" decode builds used a BF16 cache; with the recorded cache dtype all builds agree
FASTEST_BUILD_ONLY = True    # D12: in force from 7 Dec 2026 (the fast build has padded cells to 32K and documents to 74K)


def fit_ttft(configs, select=synthetic):
    skip = slower_builds(configs, select) if FASTEST_BUILD_ONLY else set()
    configs = [c for c in configs if c["key"] not in skip]
    eff = dict(dense=0.3, dense8=0.3, moe=0.15, attn=0.3, link=0.5)
    bounds = dict(dense=(0.02, 1.0), dense8=(0.02, 1.0), moe=(0.01, 1.0), attn=(0.02, 1.0), link=(0.0, 1.0))
    # D15: dense GEMM efficiency per weight format, FP4 vs FP8/BF16
    used = {k for c in configs for k in (("moe",) if c["model"].f["moe"] else
                                          ("dense",) if dtype_of(c["model"].q) == "fp4" else ("dense8",))}
    used |= {"attn"} | ({"link"} if any(c["model"].tp > 1 for c in configs) else set())

    def loss(e):
        r = ttft_residuals(configs, e, select)
        return sum(x * x for x in r) / max(len(r), 1)
    best = loss(eff)
    step = 1.6
    while step > 1.005:
        improved = False
        for k in sorted(used):
            for mul in (step, 1 / step):
                e = dict(eff)
                e[k] = min(max(max(e[k], 0.005) * mul, bounds[k][0]), bounds[k][1])
                l = loss(e)
                if l < best - 1e-12:
                    eff, best, improved = e, l, True
        if not improved:
            step = math.sqrt(step)
    if "dense8" not in used:          # no FP8/BF16 dense data in this fit: fall back to the FP4 value
        eff["dense8"] = eff["dense"]
    return eff


def _kv_pairs(c):
    """(ideal ms at full bandwidth, measured ms) of each step between consecutive
    spec-off decode points of one configuration."""
    off = sorted((x for x in c["cells"] if not x["spec_on"] and x["itl_ms"] and x["kind"] != "bridge"),
                 key=lambda x: x["prompt_tokens"])
    out = []
    for a, b in zip(off, off[1:]):
        la = a["prompt_tokens"] + a["output_tokens"] / 2
        lb = b["prompt_tokens"] + b["output_tokens"] / 2
        out.append((kv_growth(c["model"], la, lb, 1.0) * 1e3, b["itl_ms"] - a["itl_ms"]))
    return out


def slower_decode_builds(configs):
    """D16: D12 for decode. Among configurations of the same model, device and
    parallelism, only the build whose decode slows least with context feeds the
    KV-read fit (weight format does not change the KV read). The others stay in
    the validation."""
    groups = {}
    for c in configs:
        m = c["model"]
        groups.setdefault((m.row.get("model"), m.row.get("device"), m.tp), []).append(c)
    out = set()
    for cs in groups.values():
        eff = {}
        for c in cs:
            # shortest to longest spec-off point: steps between neighbours are
            # within noise for most configurations
            p = _kv_pairs(c)
            dx, dy = sum(x for x, y in p), sum(y for x, y in p)
            if p and dy > 0:
                eff[c["key"]] = dx / dy
        if len(eff) >= 2:
            best = max(eff, key=eff.get)
            out |= {k for k in eff if k != best}
    return out


KV_FIT = "median_by_class"   # D39; "pooled" = the least-squares share over all pairs (before D39)
KV_MIN_SIGNAL_MS = 0.5        # D39: a pair whose modelled KV increment is smaller sits inside ITL timing noise


def fit_kv(configs):
    """Achieved share of bandwidth for KV reads, from spec-off decode at two lengths.
    D39: the median of the per-pair shares, separately for dense and MoE models,
    over pairs whose modelled increment at full bandwidth is >= KV_MIN_SIGNAL_MS.
    The median needs no cut-off for physically impossible pairs (one v0.32 pair
    implies 4.6x the datasheet bandwidth); MoE configurations slow 2-2.5x more
    with depth than their KV bytes predict, so one pooled share would carry the
    dense value to them."""
    skip = slower_decode_builds(configs) if FASTEST_DECODE_BUILD_ONLY else set()
    pairs = {"dense": [], "moe": []}
    for c in configs:
        if c["key"] in skip:
            continue
        for x, y in _kv_pairs(c):
            pairs[kv_class(c["model"])].append((x, y))
    allp = pairs["dense"] + pairs["moe"]
    if KV_FIT == "pooled":
        sxy = sum(x * y for x, y in allp)
        sxx = sum(x * x for x, _ in allp)
        eff = sxx / sxy if sxy > 0 else 1.0
        return min(max(eff, 0.1), 1.0), allp
    out = {}
    for cls, ps in pairs.items():
        shares = [x / y for x, y in ps if x * 1.0 >= KV_MIN_SIGNAL_MS and y > 0]
        out[cls] = min(max(st.median(shares), 0.1), 1.0) if shares else None
    # a class without usable pairs borrows the other class's share
    for cls in out:
        if out[cls] is None:
            out[cls] = next((v for v in out.values() if v is not None), 1.0)
    return out, allp


def spec_ratios(configs, exclude=None):
    """content_ratio = ITL with speculation at ~1K on our prompts / ITL at the
    Explorer anchor; tokens_per_step comes from engine counters, where recorded."""
    out = {}
    for c in configs:
        if c["key"] == exclude or not c["row"] or not c["row"].get("mtp"):
            continue
        a = anchor_of(c)
        if not a:
            continue
        near = [x for x in c["cells"] if x["spec_on"] and x["itl_ms"] and x["kind"] != "bridge"
                and ANCHOR_PROMPT * 1.5 < x["prompt_tokens"] <= 1200]
        docs = [x for x in near if x["kind"] != "synthetic"] or near
        if not docs:
            continue
        spec_itl = st.mean(x["itl_ms"] for x in docs)
        by_kind, context = {}, {}
        for k in ("synthetic", "document", "code"):
            v = [x["itl_ms"] for x in near if x["kind"] == k]
            if v:
                by_kind[k] = st.mean(v) / a["itl_ms"]
                context[k] = st.mean(x["prompt_tokens"] + x["output_tokens"] / 2 for x in near if x["kind"] == k)
        out[c["key"]] = dict(row=c["row"]["id"], content_ratio=spec_itl / a["itl_ms"],
                             tokens_per_step=SPEC_TOKENS_PER_STEP.get(c["key"]),
                             kind=docs[0]["kind"], by_kind=by_kind, context=context)
    return out


ACCEPT_POINTS = [4096, 16384, 32768, 65536]


def accept_table(configs, exclude=None, eff_kv=None):
    """accept_ratio(context): speculative decode speed at a longer prompt relative
    to the same configuration at ~1K after subtracting the added KV cost.
    This legacy-named table is a cycle-cost residual, not an acceptance counter."""
    if eff_kv is None:
        eff_kv, _ = fit_kv(configs)
    per = {n: [] for n in ACCEPT_POINTS}
    for c in configs:
        if c["key"] == exclude:
            continue
        for kind in ("synthetic", "document"):          # longer prompt vs ~1K of the same kind
            on = [x for x in c["cells"] if x["spec_on"] and x["itl_ms"] and x["kind"] == kind]
            base = [x for x in on if x["prompt_tokens"] <= 1200]
            if not base:
                continue
            b = st.mean(x["itl_ms"] for x in base)
            for x in on:
                if x["prompt_tokens"] < 3000:
                    continue
                n = min(ACCEPT_POINTS, key=lambda p: abs(math.log(x["prompt_tokens"] / p)))
                # Fit the residual cycle-cost change, after removing the KV
                # increment that the prediction adds separately. This is not
                # an acceptance measurement: drafting and verification remain.
                tau = SPEC_TOKENS_PER_STEP.get(c["key"], DEFAULT_TOKENS_PER_STEP)
                lbase = st.mean(y["prompt_tokens"] + y["output_tokens"] / 2 for y in base)
                dx = kv_growth(c["model"], lbase, x["prompt_tokens"] + x["output_tokens"] / 2, eff_kv) * 1e3 / tau
                residual = x["itl_ms"] - dx
                if residual > 0:
                    per[n].append(b / residual)
    table = {1024: 1.0}
    last = 1.0
    for n in ACCEPT_POINTS:
        if per[n]:
            last = min(1.0, st.median(per[n]))
        table[n] = last
    return table


def accept_ratio(table, n):
    pts = sorted(table.items())
    if n <= pts[0][0]:
        return pts[0][1]
    for (a, ra), (b, rb) in zip(pts, pts[1:]):
        if n <= b:
            t = math.log(n / a) / math.log(b / a)
            return ra + (rb - ra) * t
    return pts[-1][1]


def anchor(row):
    c1 = [p for p in row["data_points"] if p["c"] == 1]
    if not c1 or not c1[0].get("tps"):
        return None
    return dict(ttft_ms=c1[0]["ttft_ms"], itl_ms=1000.0 / c1[0]["tps"])


def anchor_of(c, bridge=False):
    """Validation anchor: the configuration's own 128-token measurement where it
    has one (a build other than the one the Explorer row measured), else the
    Explorer row. A build is compared with its own short-prompt speed, as the
    Explorer estimate is with the row's (D1). bridge=True uses a unique-prefix
    128-token bridge of the row's own build where one exists (the sensitivity
    analysis of the anchor's prefix-cache bias, D34)."""
    spec = bool(c["row"].get("mtp"))
    short = [x for x in c["cells"] if x["prompt_tokens"] <= ANCHOR_PROMPT * 1.5
             and x["spec_on"] == spec and x["ttft_ms"] and x["itl_ms"]]
    own = ([x for x in short if x["kind"] == "bridge"] if bridge else []) or [x for x in short if x["kind"] == "synthetic"]
    if own:
        return dict(ttft_ms=st.mean(x["ttft_ms"] for x in own), itl_ms=st.mean(x["itl_ms"] for x in own))
    return anchor(c["row"])


# ------------------------------------------------------------------ estimating

def spec_slowdown(n, r1k, acc):
    """D14: speculative decode time per token at an n-token prompt relative to
    the 128-token measurement, as an empirical cycle-cost correction. 1.0 at 128 tokens; r1k at
    ~1K (measured, the benchmark's own prompts made longer); beyond that the
    measured accept_ratio table (a few % more by 64K). 128-1K is interpolated
    on log(length); nothing between was measured, and no Explorer length
    falls there."""
    if n <= ANCHOR_PROMPT:
        return 1.0
    if n < 1024:
        w = math.log(n / ANCHOR_PROMPT) / math.log(1024 / ANCHOR_PROMPT)
        return r1k ** w
    return r1k / accept_ratio(acc, n)


RATIO_CONTEXT = 1024 + 256 / 2       # average context of a nominal ~1K ratio cell, for pooled ratios


def predict_itl(m, itl0, n, out_tokens, eff_kv, spec=None):
    """ITL (ms) at an n-token prompt, from the anchor's ITL. spec: None for plain
    decode, else dict(ratio, context, acc, tau). One function for the Explorer's
    estimates and for every scored cell. The measured ratio holds the whole change
    up to the context it was measured at, so only the KV growth beyond that is added."""
    l0, l1 = ANCHOR_PROMPT + ANCHOR_OUTPUT / 2, n + out_tokens / 2
    if not spec:
        return itl0 + (kv_time(m, l1, eff_kv) - kv_time(m, l0, eff_kv)) * 1e3
    start = spec["context"]
    grown = (kv_time(m, max(l1, start), eff_kv) - kv_time(m, start, eff_kv)) * 1e3
    return itl0 * spec_slowdown(n, spec["ratio"], spec["acc"]) + grown / spec["tau"]


def spec_inputs(ratios, key, kind, acc):
    """The speculative inputs of one row and prompt kind: its own measured ratio
    of that kind, else the median over the measured configurations."""
    own = ratios.get(key) or {}
    tau = max(own.get("tokens_per_step") or DEFAULT_TOKENS_PER_STEP, 1.0)
    if kind in own.get("by_kind", {}):
        return dict(ratio=own["by_kind"][kind], context=own["context"][kind], acc=acc, tau=tau, own=True)
    same = [r["by_kind"][kind] for r in ratios.values() if kind in r["by_kind"]]
    return dict(ratio=st.median(same), context=RATIO_CONTEXT, acc=acc, tau=tau, own=False) if same else None


def ttft_interval(pred, band, anchor_ttft):
    """The TTFT range shown and scored: multiplied, then never below the anchor (D30)."""
    return max(pred * math.exp(band[0]), anchor_ttft), pred * math.exp(band[1])


def estimate_row(m, row, eff, eff_kv, ratios, pooled_syn, pooled_doc, acc, lengths=LENGTHS):
    """Speculative rows (D14, D20): empirical slowdown with prompt length
    (spec_slowdown). Main line, the measured padded reference case: the benchmark's
    own prompts made longer (the tool's padded mode: the same question, other
    benchmark prompts appended as background). Second line, only where
    this configuration was measured: our long technical documents. The main
    line uses the configuration's own ratio, else the median over
    configurations; no pooled documents line (the ratios span 0.88-1.69x). Plain rows
    have one line: the plain-decode approximation does not model content effects."""
    a = anchor(row)
    if not a:
        return None
    p0 = prefill_time(m, ANCHOR_PROMPT, eff)
    spec = bool(row.get("mtp"))
    own = next((v for v in ratios.values() if v["row"] == row["id"]), None)
    own_doc = (own or {}).get("by_kind", {}).get("document")
    own_syn = (own or {}).get("by_kind", {}).get("synthetic")
    cr = (own_syn or pooled_syn) if spec else 1.0
    cr_doc = (own_doc or pooled_doc) if spec else None
    tps_step = max((own or {}).get("tokens_per_step") or DEFAULT_TOKENS_PER_STEP, 1.0)
    pts = []
    for n in lengths:
        ctx_max = row.get("model_context_length")
        if ctx_max and n + OUTPUT_TOKENS > ctx_max:
            continue
        ttft = a["ttft_ms"] + (prefill_time(m, n, eff) - p0) * 1e3
        inp = dict(ratio=cr, context=(own or {}).get("context", {}).get("synthetic", RATIO_CONTEXT) if own_syn else RATIO_CONTEXT,
                   acc=acc, tau=tps_step) if spec else None
        d = dict(n=n, ttft_ms=ttft, itl_ms=predict_itl(m, a["itl_ms"], n, OUTPUT_TOKENS, eff_kv, inp))
        if spec and own_doc:
            d["itl_docs_ms"] = predict_itl(m, a["itl_ms"], n, OUTPUT_TOKENS, eff_kv,
                                           dict(inp, ratio=cr_doc, context=own["context"]["document"]))
        pts.append(d)
    return pts, dict(main=(cr, own_syn is not None), docs=(cr_doc, own_doc is not None))


def q(vals, p):
    v = sorted(vals)
    if not v:
        return 0.0
    i = (len(v) - 1) * p
    lo, hi = math.floor(i), math.ceil(i)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)


def validate(configs, eff_all, eff_kv, bridge=False):
    """Two tests, both predicting from the Explorer anchor of the configuration."""
    out = {"length": [], "transfer": []}
    by_key = {c["key"]: c for c in configs}
    # 1. length prediction: efficiencies fitted on prompts up to ~16K only
    short = [dict(c, cells=[x for x in c["cells"] if x["prompt_tokens"] <= 18000]) for c in configs]
    eff_short = fit_ttft(short)  # synthetic only, just like the production fit
    kv_short, _ = fit_kv(short)
    ratios_all = spec_ratios(short)
    acc_short = accept_table(short, eff_kv=kv_short)
    for c in configs:
        if not c["row"]:
            continue
        for x in c["cells"]:
            if x["prompt_tokens"] < 30000 or x["prompt_tokens"] <= ANCHOR_PROMPT * 1.5:
                continue
            out["length"] += point_checks(c, x, eff_short, kv_short, ratios_all, acc_short, bridge)
    # 1b. decode without speculation: spec-off ITL at length from the same
    # configuration's ~1K spec-off point plus the KV-read term
    for c in configs:
        # a plain row's cells are already checked from its anchor above; this
        # check is for the spec-off cells of speculative rows
        if not (c["row"] and c["row"].get("mtp")):
            continue
        off = sorted((x for x in c["cells"] if not x["spec_on"] and x["itl_ms"] and x["kind"] != "bridge"
                      and x["prompt_tokens"] > ANCHOR_PROMPT * 1.5), key=lambda x: x["prompt_tokens"])
        if len(off) < 2 or off[0]["prompt_tokens"] > 1200:
            continue
        b = off[0]
        for x in off[1:]:
            if x["prompt_tokens"] < 30000:
                continue
            d = (kv_time(c["model"], x["prompt_tokens"] + x["output_tokens"] / 2, kv_short)
                 - kv_time(c["model"], b["prompt_tokens"] + b["output_tokens"] / 2, kv_short)) * 1e3
            out["length"].append(dict(config=c["key"], n=x["prompt_tokens"], kind=x["kind"], metric="tps_plain",
                                      pred=1000 / (b["itl_ms"] + d), meas=1000 / x["itl_ms"]))
    # 2. configuration transfer: leave out every build of this model on this
    # device and parallelism (sibling builds are not independent configurations)
    def group(o):
        return o["model"].row.get("model")  # all TP sizes and builds of the held-out model

    def eff_class(o):
        return "moe" if o["model"].f["moe"] else ("dense" if dtype_of(o["model"].q) == "fp4" else "dense8")
    out["untestable"] = []
    for c in configs:
        if not c["row"]:
            continue
        others = [o for o in configs if group(o) != group(c)]
        eff_o = fit_ttft(others)
        kv_o, _ = fit_kv(others)
        rat_o = spec_ratios(others)
        acc_o = accept_table(others)
        # an efficiency class with no other configuration cannot be tested by transfer
        ttft_ok = any(eff_class(o) == eff_class(c) and any(x["kind"] == "synthetic" for x in o["cells"]) for o in others)
        for x in c["cells"]:
            if x["prompt_tokens"] < 900:
                continue
            pts = point_checks(c, x, eff_o, kv_o, rat_o, acc_o, bridge)
            if not ttft_ok:
                out["untestable"] += [p for p in pts if p["metric"].startswith("ttft")]
                pts = [p for p in pts if not p["metric"].startswith("ttft")]
            out["transfer"] += pts
    # D2: a build slower than another build of the same configuration lands above
    # the estimate by design; its points are reported apart, never dropped
    for test in ("length", "transfer"):
        selection = short if test == "length" else configs
        slow_t = slower_builds(selection) if FASTEST_BUILD_ONLY else set()
        slow_d = slower_decode_builds(selection) if FASTEST_DECODE_BUILD_ONLY else set()
        keep, slow = [], []
        spec_cfg = {c["key"] for c in configs if c["row"] and c["row"].get("mtp")}
        for p in out[test]:
            # the decode rule judges spec-off decode only
            plain = p["metric"] == "tps_plain" or (p["metric"] == "tps" and p["config"] not in spec_cfg)
            is_slow = p["config"] in slow_t if p["metric"].startswith("ttft") else (plain and p["config"] in slow_d)
            (slow if is_slow else keep).append(p)
        out[test] = [p for p in keep if p["metric"] != "ttft_other_spec"]
        out[test + "_other_spec"] = [p for p in keep if p["metric"] == "ttft_other_spec"]
        out[test + "_slower_builds"] = slow
    return out, eff_short


def point_checks(c, x, eff, eff_kv, ratios, acc, bridge=False):
    row, m = c["row"], c["model"]
    # like with like (D10): a padded cell against the pooled padded ratio, a
    # document cell against the pooled document ratio
    same = [r["by_kind"][x["kind"]] for r in ratios.values() if x["kind"] in r["by_kind"]]
    pooled = st.median(same) if same else (st.median([r["content_ratio"] for r in ratios.values()]) if ratios else 1.3)
    a = anchor_of(c)
    a_t = anchor_of(c, bridge=True) if bridge else a
    res = []
    p0 = prefill_time(m, ANCHOR_PROMPT, eff)
    spec_row = bool(row.get("mtp"))
    if x["ttft_ms"]:
        # D35: the prediction is anchored on the row's configuration, speculation
        # included; a cell with the other setting is a diagnostic, not a test
        pred = a_t["ttft_ms"] + (prefill_time(m, x["prompt_tokens"], eff) - p0) * 1e3
        res.append(dict(config=c["key"], n=x["prompt_tokens"], kind=x["kind"],
                        metric="ttft" if x["spec_on"] == spec_row else "ttft_other_spec",
                        pred=pred, meas=x["ttft_ms"]))
    if x["itl_ms"] and x["spec_on"] == spec_row:
        inp = spec_inputs(ratios, c["key"], x["kind"], acc) if spec_row else None
        if spec_row and inp is None:              # no measured ratio of this prompt kind: nothing to predict from
            return res
        res.append(dict(config=c["key"], n=x["prompt_tokens"], kind=x["kind"], metric="tps" if spec_row else "tps_plain",
                        pred=1000 / predict_itl(m, a["itl_ms"], x["prompt_tokens"], x["output_tokens"], eff_kv, inp),
                        meas=1000 / x["itl_ms"]))
    return res


def one_point_check(configs, cal_n):
    """Paper analysis (8 Dec 2026): whole-model transfer for MoE TTFT, then one
    own padded TTFT cell near cal_n scales that configuration's modelled prefill
    increment; every other cell of >=900 tokens is predicted. Shows what a single
    longer measurement per row would add; not used by the Explorer."""
    out = []
    for c in configs:
        if not c["row"] or not c["model"].f["moe"]:
            continue
        others = [o for o in configs if o["model"].row.get("model") != c["model"].row.get("model")]
        e, m, a = fit_ttft(others), c["model"], anchor_of(c)["ttft_ms"]
        p0 = prefill_time(m, ANCHOR_PROMPT, e)
        spec = bool(c["row"].get("mtp"))  # D35: only cells with the row's speculation setting
        cells = [x for x in c["cells"] if x["spec_on"] == spec and x["kind"] != "bridge"]
        cal = [x for x in cells if x["ttft_ms"] and x["kind"] == "synthetic"
               and abs(math.log(x["prompt_tokens"] / cal_n)) < 0.2]
        if not cal:
            continue
        x0 = min(cal, key=lambda x: abs(x["prompt_tokens"] - cal_n))
        s = (x0["ttft_ms"] - a) / ((prefill_time(m, x0["prompt_tokens"], e) - p0) * 1e3)
        for x in cells:
            if not x["ttft_ms"] or x["prompt_tokens"] < 900 or \
                    (x["prompt_tokens"] == x0["prompt_tokens"] and x["kind"] == x0["kind"]):
                continue
            pred = a + s * (prefill_time(m, x["prompt_tokens"], e) - p0) * 1e3
            out.append(dict(config=c["key"], n=x["prompt_tokens"], kind=x["kind"], metric="ttft",
                            pred=pred, meas=x["ttft_ms"]))
    return out


def summarise(checks):
    s = {}
    for metric in ("ttft", "tps", "tps_plain"):
        r = [math.log(c["meas"] / c["pred"]) for c in checks if c["metric"] == metric]
        if not r:
            continue
        # D36: symmetric in log space; "within 20%" = measured between 1/1.2
        # and 1.2 times the prediction; error = exp(|log ratio|) - 1
        within = sum(1 for x in r if abs(x) <= math.log(1 + BAND)) / len(r)
        s[metric] = dict(n=len(r), within_20pct=round(within, 3),
                         median_abs_error_pct=round(100 * (math.exp(st.median(abs(x) for x in r)) - 1), 1),
                         q10=round(math.exp(q(r, 0.10)), 3), q90=round(math.exp(q(r, 0.90)), 3))
    return s


# External check: SemiAnalysis InferenceX single-user rows (NVIDIA's public
# benchmark feed, developer.nvidia.com/search-data/nv_inference_benchmark.json,
# fetched 3 Dec 2026). Mean TTFT at the stated prompt length; compared with the
# prefill time predicted from datasheet peaks and the Spark-fitted efficiencies.
EXTERNAL = [
    dict(model="MiniMax-M3", device="DGX B300", tp=4, quantization="NVFP4", engine="vLLM", n=8192, ttft_ms=155.5),
    dict(model="MiniMax-M3", device="DGX B300", tp=8, quantization="NVFP4", engine="vLLM", n=8192, ttft_ms=144.1),
    dict(model="DeepSeek-V4-Pro", device="DGX B300", tp=4, quantization="FP4", engine="SGLang", n=8192, ttft_ms=353.8),
    dict(model="Qwen3.5-397B-A17B", device="RTX PRO 6000", tp=4, quantization="NVFP4", engine="SGLang", n=8192, ttft_ms=826.8),
]


def external_checks(eff, version=VERSION):
    out = []
    for x in EXTERNAL:
        row = dict(device=x["device"], tp=x["tp"], quantization=x["quantization"], model=x["model"],
                   kv_bytes_per_token=0, kv_heads=1)
        m = Model(row, model_features(x["model"]), version=version)
        # prefill time alone for all four: no 128-token anchor exists for these rows
        pred = prefill_time(m, x["n"], eff) * 1e3
        out.append(dict(model=x["model"], device=x["device"], tp=x["tp"], engine=x["engine"], n=x["n"],
                        predicted_ms=round(pred), measured_ms=x["ttft_ms"],
                        ratio=round(x["ttft_ms"] / pred, 2),
                        note="prediction is prefill time alone, without fixed overhead"))
    return out


# ------------------------------------------------------------------ audit
# A measurement that is slower than it should be pulls an efficiency down and
# makes every estimate built on it pessimistic. The audit flags anything more
# than AUDIT_SLOW slower than expected, at three levels. A flag is not an
# exclusion: it has to be explained (a cause and what was done about it) in the
# configuration's "audit" list in spark-long-prompt.json, or --audit fails.
AUDIT_SLOW = 1.10


def _geo(v):
    return math.exp(st.mean(math.log(x) for x in v)) if v else None


def _chain_ratios(c, eff, kinds=("synthetic",)):
    """meas/pred of each prefill increment, chained within (kind, speculation)."""
    out = []
    for kind, spec in {(x["kind"], x["spec_on"]) for x in c["cells"] if x["kind"] in kinds}:
        pts = sorted((x for x in c["cells"] if x["ttft_ms"] and x["kind"] == kind and x["spec_on"] == spec),
                     key=lambda x: x["prompt_tokens"])
        if len(pts) < 2:
            continue
        b = pts[0]
        pb = prefill_time(c["model"], b["prompt_tokens"], eff)
        for x in pts[1:]:
            if x["prompt_tokens"] < 1.5 * b["prompt_tokens"]:
                continue
            dp = (prefill_time(c["model"], x["prompt_tokens"], eff) - pb) * 1e3
            dm = x["ttft_ms"] - b["ttft_ms"]
            if dp > 0 and dm > 0:
                out.append((x, dm / dp))
    return out


def audit(configs, eff, eff_kv):
    flags = []
    # 1. configuration against the pooled fit of its class (dense or MoE)
    per = {}
    for c in configs:
        r = _chain_ratios(c, eff)
        g = _geo([v for _, v in r])
        per[c["key"]] = g
        if g and g > AUDIT_SLOW:
            flags.append(dict(config=c["key"], id="prefill-class",
                              what=f"prefill {g:.2f}x slower than the pooled {'MoE' if c['model'].f['moe'] else 'dense'} fit"))
    # 2. same model and device, another engine or build: the slower one is flagged
    groups = {}
    for c in configs:
        groups.setdefault((c["model"].row.get("model"), c["model"].row.get("device")), []).append(c)
    for (model, dev), cs in groups.items():
        if len(cs) < 2:
            continue
        g = {c["key"]: _geo([v for _, v in _chain_ratios(c, eff, kinds=("synthetic", "document"))]) for c in cs}
        g = {k: v for k, v in g.items() if v}
        if len(g) < 2:
            continue
        best = min(g.values())
        for k, v in g.items():
            if v / best > AUDIT_SLOW:
                flags.append(dict(config=k, id="engine",
                                  what=f"prefill {v / best:.2f}x slower than the fastest {model} build on {dev}"))
    # 3. single cells against their own configuration
    for c in configs:
        r = _chain_ratios(c, eff, kinds=("synthetic", "document", "code"))
        if len(r) < 2:
            continue
        med = st.median(v for _, v in r)
        for x, v in r:
            if x["prompt_tokens"] >= 4000 and v / med > AUDIT_SLOW:
                flags.append(dict(config=c["key"], id=f"cell:{x['kind']}:{x['prompt_tokens']}:{'on' if x['spec_on'] else 'off'}",
                                  what=f"TTFT {x['ttft_ms']} ms at {x['prompt_tokens']} is {v / med:.2f}x slower than the rest of this configuration"))
        off = sorted((x for x in c["cells"] if not x["spec_on"] and x["itl_ms"] and x["kind"] != "bridge"),
                     key=lambda x: x["prompt_tokens"])
        for b, x in zip(off, off[1:]):
            d = kv_growth(c["model"], b["prompt_tokens"], x["prompt_tokens"], eff_kv) * 1e3
            if x["itl_ms"] / (b["itl_ms"] + d) > AUDIT_SLOW:
                flags.append(dict(config=c["key"], id=f"decode:{x['prompt_tokens']}",
                                  what=f"ITL {x['itl_ms']} ms at {x['prompt_tokens']} is {x['itl_ms'] / (b['itl_ms'] + d):.2f}x the expected"))
        for x in c["cells"]:
            if x["ttft_ms"] is None and x["output_tokens"] > 16 or (x["ttft_ms"] is None and x["itl_ms"] is None):
                flags.append(dict(config=c["key"], id=f"excluded:{x['kind']}:{x['prompt_tokens']}:{'on' if x['spec_on'] else 'off'}",
                                  what="TTFT excluded from the fit"))
    notes = {c["key"]: {a["id"]: a for a in c.get("audit", [])} for f in (DATA, SECOND)
             for c in json.loads(f.read_text(encoding="utf-8"))["configs"]}
    for f in flags:
        f["explained"] = notes.get(f["config"], {}).get(f["id"])
    return flags, per


def first_batch_fit(rows):
    """v1.0's fitted values: the paper's regime explorer illustrates mechanisms with them."""
    configs = load_measurements(rows, "1.0")
    e, k = fit_ttft(configs), fit_kv(configs)[0]
    return {"prefill_compute_efficiency_dense": round(e["dense"], 3), "prefill_compute_efficiency_dense8": round(e["dense8"], 3),
            "prefill_compute_efficiency_moe": round(e["moe"], 3), "attention_compute_efficiency": round(e["attn"], 3),
            "network_exposed_share": round(e["link"], 3), "kv_read_efficiency": {c: round(v, 3) for c, v in k.items()}}


def dense_transfer(configs):
    """True when more than one dense model is measured, so that leaving one out
    leaves dense data to fit (D22, D37)."""
    return len({c["model"].row.get("model") for c in configs if not c["model"].f["moe"]}) > 1


def range_bands(configs, checks):
    """(lo, hi) in log space of measured / predicted, per kind of estimate: the
    10th to 90th percentile of the evaluation population that matches the row's
    situation (D18, D22), with minimum widths."""
    moe = {c["key"]: c["model"].f["moe"] for c in configs}
    spec_keys = {c["key"] for c in configs if c["row"] and c["row"].get("mtp")}

    def band(test, metric, floor, keep=lambda p: True):
        r = [math.log(p["meas"] / p["pred"]) for p in checks[test] if p["metric"] == metric and keep(p)]
        if not r:                            # no residuals is missing evidence, not a narrow range
            raise ValueError(f"no {metric} residuals in the {test} test to take a range from")
        return min(q(r, 0.10), math.log(1 - floor)), max(q(r, 0.90), math.log(1 + floor))
    padded = lambda p: p["config"] in spec_keys and p["kind"] == "synthetic"
    return dict(
        ttft_moe=band("transfer", "ttft", 0.10, lambda p: moe[p["config"]]),
        # dense: whole-model transfer once a second dense model exists, else the length test
        ttft_dense=band("transfer" if dense_transfer(configs) else "length", "ttft", 0.10, lambda p: not moe[p["config"]]),
        # D18: a row with its own measured ratio has only the length model's error left;
        # a row on the pooled ratio has the transfer error on padded prompts
        tps_spec_own=band("length", "tps", 0.08, padded),
        tps_spec_pooled=band("transfer", "tps", 0.08, padded),
        tps_plain=band("length", "tps_plain", 0.08))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", choices=VERSIONS, default=VERSION,
                    help="1.0 (first batch only) is printed, never written")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check", action="store_true", help="exit 1 if the file on disk is not what this run would write")
    ap.add_argument("--audit", action="store_true", help="flag measurements >10%% slower than expected; exit 2 if any is unexplained")
    a = ap.parse_args()

    doc = bench_store.load_llm()
    rows = {r["id"]: r for r in doc["benchmarks"]}
    run(a, rows, doc)


def run(a, rows, doc):
    configs = load_measurements(rows, a.version)
    eff = fit_ttft(configs)
    eff_kv, kv_pairs = fit_kv(configs)
    ratios = spec_ratios(configs)
    pooled = st.median(r["content_ratio"] for r in ratios.values())
    pooled_doc = st.median(r["by_kind"]["document"] for r in ratios.values() if "document" in r["by_kind"])
    pooled_syn = st.median(r["by_kind"]["synthetic"] for r in ratios.values() if "synthetic" in r["by_kind"])
    acc = accept_table(configs)
    checks, eff_short = validate(configs, eff, eff_kv)
    summary = {k: summarise(v) for k, v in checks.items()}
    summary["external_inferencex"] = external_checks(eff, a.version)

    bands = range_bands(configs, checks)
    b_ttft, b_ttft_dense = bands["ttft_moe"], bands["ttft_dense"]
    b_tps_spec_own, b_tps_spec, b_tps_plain = bands["tps_spec_own"], bands["tps_spec_pooled"], bands["tps_plain"]
    dense_basis = "transfer_dense" if dense_transfer(configs) else "length_dense"

    out_rows, skipped = {}, []
    for rid, row in rows.items():
        dev = device_of(row)
        if not dev:
            skipped.append((rid, "device")); continue
        try:
            feats = model_features(row["model"])
        except (llm_features.kg.Unsupported, KeyError) as e:     # a layout we cannot place gets no estimate
            out_rows[rid] = dict(status="withheld", reason="layout"); skipped.append((rid, f"layout: {e}")); continue
        if feats is None:
            skipped.append((rid, "no model config")); continue
        withheld, conditions = applicability(row, feats)
        if withheld:
            out_rows[rid] = dict(status="withheld", reason=withheld); continue
        m = Model(row, feats, version=a.version)
        r = estimate_row(m, row, eff, eff_kv, ratios, pooled_syn, pooled_doc, acc)
        if not r:
            skipped.append((rid, "no C=1 anchor")); continue
        pts, wl = r
        own = wl["main"][1]
        widen = 1.0 if dev in VALIDATED else 1.5
        spec = bool(row.get("mtp"))
        btt = b_ttft_dense if not feats["moe"] else b_ttft
        bt = (b_tps_spec_own if own else b_tps_spec) if spec else b_tps_plain
        points = []
        a_ttft = anchor(row)["ttft_ms"]
        for p in pts:
            tps = 1000.0 / p["itl_ms"]
            lo, hi = ttft_interval(p["ttft_ms"], [b * widen for b in btt], a_ttft)
            points.append(dict(
                n=p["n"],
                ttft_ms=round(p["ttft_ms"]),
                # D30: a longer prompt cannot start answering sooner than the
                # row's measured 128-token TTFT; the residual band multiplies the
                # whole estimate, so near 128 tokens it is floored there
                ttft_lo=round(lo), ttft_hi=round(hi),
                tps=round(tps, 1),
                tps_lo=round(tps * math.exp(bt[0] * widen), 1),
                tps_hi=round(tps * math.exp(bt[1] * widen), 1)))
            if "itl_docs_ms" in p:
                points[-1]["tps_docs"] = round(1000.0 / p["itl_docs_ms"], 1)
        # D47: the calculator's curve, same equations, at CURVE_LENGTHS; its
        # range is the row's factors (and D30's floor at the measured TTFT)
        cpts, _ = estimate_row(m, row, eff, eff_kv, ratios, pooled_syn, pooled_doc, acc, CURVE_LENGTHS)
        curve = dict(ttft=[round(p["ttft_ms"]) for p in cpts],
                     tps=[round(1000.0 / p["itl_ms"], 2) for p in cpts])
        if any("itl_docs_ms" in p for p in cpts):
            curve["tps_docs"] = [round(1000.0 / p["itl_docs_ms"], 2) for p in cpts]
        rng = dict(ttft=[round(math.exp(b * widen), 4) for b in btt], ttft_min=a_ttft,
                   tps=[round(math.exp(b * widen), 4) for b in bt])
        entry = dict(basis="validated" if dev in VALIDATED else "transferred",
                     range_basis=dict(ttft=dense_basis if not feats["moe"] else "transfer_moe",
                                      tps=("length_spec" if own else "transfer_spec_padded") if spec else "length_plain",
                                      device_widening=widen), points=points, curve=curve, range=rng)
        if conditions:
            entry["conditions"] = conditions
        if spec:
            entry["main"] = dict(ratio=round(wl["main"][0], 2), basis="own" if wl["main"][1] else "pooled")
            if wl["docs"][1]:      # the documents line only where this configuration was measured
                entry["docs"] = dict(ratio=round(wl["docs"][0], 2))
        # measured long-prompt points are validation (the paper), not Explorer content
        out_rows[rid] = entry

    result = {
        "generated": datetime.date.today().isoformat(),
        "method_version": 2,
        "estimator_version": a.version,
        "range_factors": {"ttft_moe": [math.exp(x) for x in b_ttft],
                          "ttft_dense": [math.exp(x) for x in b_ttft_dense],
                          "tps_spec_own": [math.exp(x) for x in b_tps_spec_own],
                          "tps_spec_pooled": [math.exp(x) for x in b_tps_spec],
                          "tps_plain": [math.exp(x) for x in b_tps_plain]},
        "paper_languages": ["en", "tr", "nl"],
        "range_method": "Empirical residual quantiles; transferred-device widening is a provisional allowance, not measured device coverage.",
        "lengths": LENGTHS,
        "curve_lengths": CURVE_LENGTHS,
        "output_tokens": OUTPUT_TOKENS,
        "concurrency": 1,
        "paper": "/papers/how-llm-inference-works/",
        "fitted": {
            "prefill_compute_efficiency_dense": round(eff["dense"], 3),
            "prefill_compute_efficiency_dense8": round(eff["dense8"], 3),
            "prefill_compute_efficiency_moe": round(eff["moe"], 3),
            "attention_compute_efficiency": round(eff["attn"], 3),
            "network_exposed_share": round(eff["link"], 3),
            "kv_read_efficiency": ({k: round(v, 3) for k, v in eff_kv.items()} if isinstance(eff_kv, dict) else round(eff_kv, 3)),
            "content_ratio_pooled": round(pooled, 3),
            "document_ratio_pooled": round(pooled_doc, 3),
            "padded_ratio_pooled": round(pooled_syn, 3),
            "accept_ratio": {str(k): round(v, 3) for k, v in acc.items()},
            "fitted_on": "DGX Spark, %d configurations" % len(configs),
        },
        "validation": summary,
        # v1.0's fit, which the paper's regime explorer uses to illustrate mechanisms
        "fitted_development": first_batch_fit(rows),
        "rows": dict(sorted(out_rows.items())),
    }
    print("fitted:", json.dumps(result["fitted"]))
    print("fitted on <=18K only:", {k: round(v, 3) for k, v in eff_short.items()})
    print("spec ratios:", {k: {kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in ratios.items()})
    print("validation:", json.dumps(summary, indent=1))
    print("rows estimated:", sum("points" in v for v in out_rows.values()), "withheld:",
          {k: v["reason"] for k, v in out_rows.items() if "points" not in v}, "skipped:", skipped)
    print("bands ttft dense", [round(math.exp(x), 2) for x in b_ttft_dense])
    print("bands ttft", [round(math.exp(x), 2) for x in b_ttft], "tps spec own", [round(math.exp(x), 2) for x in b_tps_spec_own],
          "tps spec pooled", [round(math.exp(x), 2) for x in b_tps_spec],
          "tps plain", [round(math.exp(x), 2) for x in b_tps_plain])
    if a.report:
        for k, v in checks.items():
            print("==", k)
            for c in v:
                print(f"  {c['config'][:44]:44} {c['metric']:4} n={c['n']:6} {c['kind'][:4]} pred {c['pred']:9.1f} meas {c['meas']:9.1f}  x{c['meas']/c['pred']:.2f}")
        print("kv pairs (pred ms at eff 1, measured ms):", [(round(x, 2), round(y, 2)) for x, y in kv_pairs])
    if a.audit:
        flags, per = audit(configs, eff, eff_kv)
        print("\n== audit (threshold: %d%% slower than expected)" % round(100 * (AUDIT_SLOW - 1)))
        for k, g in per.items():
            print(f"  prefill vs pooled  {k[:46]:46} {'x%.2f' % g if g else '-'}")
        open_ = 0
        for f in flags:
            e = f["explained"]
            e = e if e and e.get("cause") and e.get("action") else None
            open_ += not e
            print(f"  {'OK ' if e else 'OPEN'} {f['config'][:46]:46} {f['id']:28} {f['what']}")
            if e:
                print(f"       -> {e['cause']} [{e['action']}]")
        print(f"  {len(flags)} flags, {open_} unexplained")
        if open_:
            sys.exit(2)
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n"
    if a.check:
        cur = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
        new = json.loads(text)
        cur.pop("generated", None), new.pop("generated", None)
        ok = cur == new
        print("llm-estimates.json is", "current" if ok else "OUT OF DATE: run python3 _tools/llm_estimate.py")
        sys.exit(0 if ok else 1)
    if not a.dry_run and not a.audit and a.version == VERSION:
        OUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
