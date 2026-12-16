#!/usr/bin/env python3
"""Test of estimator v1.0 on models it was not fitted on.

    python3 _tools/estimator_validation.py            # every score, as JSON

v1.0 is fitted on the first batch of DGX Spark measurements. The second batch
(estimator_data/spark-second-batch.json) holds ten configurations of nine other
models. This file predicts each of their cells with v1.0 and scores it: from the
128/128 run of the same session, from the Explorer row as published before, and
against simple baselines fitted on the first batch. v1.1 is then fitted on both
batches (llm_estimate.py), so it has no such test; it is checked by leaving one
model out at a time.
"""
import contextlib
import json
import math
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_store  # noqa: E402
import llm_estimate as le  # noqa: E402

BAND = math.log(1 + le.BAND)
MIN_PROMPT = 900            # scored cells: >= ~1K prompt tokens
METRICS = ("ttft", "tps", "tps_plain")


# ------------------------------------------------------------------ the fitted state

@contextlib.contextmanager
def variant(name):
    """Simplified forms of the estimator, each refitted on the same data."""
    saved = (le.KV_FIT, le.ABLATE, le.window_flops)
    try:
        if name == "pooled_kv":
            le.KV_FIT = "pooled"
        elif name == "simplified_prefill":
            le.ABLATE = frozenset({"no_comm", "one_sweep"})
        elif name == "saturated_windows":
            le.window_flops = lambda f, a, b: f["lin_attn"] * (b - a)
        else:
            raise ValueError(name)
        yield
    finally:
        le.KV_FIT, le.ABLATE, le.window_flops = saved


def fit_state(rows, version):
    configs = le.load_measurements(rows, version)
    eff = le.fit_ttft(configs)
    eff_kv, _ = le.fit_kv(configs)
    return dict(version=version, configs=configs, eff=eff, eff_kv=eff_kv, ratios=le.spec_ratios(configs),
                acc=le.accept_table(configs), baselines=baseline_constants(configs, eff, eff_kv))


def _slope(c):
    spec = bool(c["row"] and c["row"].get("mtp"))
    pts = [(v["prompt_tokens"], v["ttft_ms"]) for v in c["cells"] if v["kind"] == "synthetic" and v["ttft_ms"]
           and v["spec_on"] == spec and v["prompt_tokens"] >= MIN_PROMPT]
    if len(pts) < 2:
        return None
    mx, my = st.mean(a for a, _ in pts), st.mean(b for _, b in pts)
    return sum((a - mx) * (b - my) for a, b in pts) / sum((a - mx) ** 2 for a, _ in pts)


def decode_bytes(m):
    """Weight bytes one decode step reads per device at one user: the active
    projections at the format's width plus the BF16 LM head."""
    f = m.f
    return (f["lin_params"] * le.BYTES_PER_PARAM.get(m.q, 2) + f.get("lm_head_params", 0) * 2) / m.tp


def baseline_constants(configs, eff, eff_kv):
    """Constants of the comparison baselines, fitted on the same data as the version.
    linear: median TTFT slope (ms per prompt token) by class (dense / MoE).
    unanchored TTFT: c0 + modelled prefill, c0 = median of (anchor TTFT -
    modelled prefill at 128 tokens). unanchored decode: ITL = t0 + k x
    decode_bytes / bandwidth + KV term, least squares on spec-off cells near 1K."""
    slopes = {"dense": [], "moe": []}
    c0 = []
    xs, ys = [], []
    for c in configs:
        cls = le.kv_class(c["model"])
        s = _slope(c)
        if s and c["row"]:
            slopes[cls].append(s)
        if c["row"]:
            a = le.anchor_of(c)
            c0.append(a["ttft_ms"] - le.prefill_time(c["model"], le.ANCHOR_PROMPT, eff) * 1e3)
        for v in c["cells"]:
            if not v["spec_on"] and v["itl_ms"] and v["kind"] == "synthetic" and 900 <= v["prompt_tokens"] <= 1300:
                m = c["model"]
                kv = le.kv_time(m, v["prompt_tokens"] + v["output_tokens"] / 2, eff_kv) * 1e3
                xs.append(decode_bytes(m) / m.dev["bw"] * 1e3)
                ys.append(v["itl_ms"] - kv)
    mx, my = st.mean(xs), st.mean(ys)
    k = sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / sum((a - mx) ** 2 for a in xs)
    return dict(linear_slope_ms_per_token={k_: st.median(v) for k_, v in slopes.items() if v},
                unanchored_ttft_c0_ms=st.median(c0),
                unanchored_decode=dict(t0_ms=my - k * mx, bytes_factor=k, points=len(xs)))


# ------------------------------------------------------------------ the second batch

def test_configs(rows, anchor="session", version="1.0", repeat=False):
    """The second batch as configurations of one version. anchor "session": the
    128/128 run of the same session; "published": the Explorer row as it was
    before the test."""
    doc = json.loads(le.SECOND.read_text(encoding="utf-8"))
    out = []
    for c in doc["configs"]:
        if c["repeat"] != repeat:
            continue
        row = dict(rows[c["anchor_row"] if anchor == "session" else c["row"]])
        if anchor == "session":
            row["data_points"] = [dict(c=1, ttft_ms=c["anchor"]["ttft_ms"], tps=c["anchor"]["tps"])]
        out.append(dict(key=c["key"], identity=c["model"], row=row, cells=[dict(zip(doc["columns"], x)) for x in c["cells"]],
                        model=le.Model(row, le.model_features(c["model"]), c["kv_cache_dtype"], c["prefill_chunk"], version)))
    return out


def scored_cells(c):
    """Padded prompts of >= ~1K tokens with the row's speculation setting."""
    spec = bool(c["row"].get("mtp"))
    return [x for x in c["cells"] if x["kind"] == "synthetic" and x["spec_on"] == spec
            and x["prompt_tokens"] >= MIN_PROMPT]


def predict_estimator(c, state):
    assert c["model"].version == state["version"], "configuration built for another version"
    return [p for x in scored_cells(c)
            for p in le.point_checks(c, x, state["eff"], state["eff_kv"], state["ratios"], state["acc"])]


def predict_baselines(c, state):
    """constant anchor, linear in length, the estimator's equations at peak compute
    (all anchored), and the calibrated model without the anchor."""
    b = state["baselines"]
    m, a = c["model"], le.anchor(c["row"])
    cls = le.kv_class(m)
    peaks = dict(dense=1.0, dense8=1.0, moe=1.0, attn=1.0, link=0.0)
    out = {"constant": [], "linear": [], "roofline": [], "unanchored": []}
    for x in scored_cells(c):
        n = x["prompt_tokens"]
        base = dict(config=c["key"], n=n, kind=x["kind"])
        if x["ttft_ms"]:
            meas = x["ttft_ms"]
            out["constant"].append(dict(base, metric="ttft", pred=a["ttft_ms"], meas=meas))
            s = b["linear_slope_ms_per_token"].get(cls)
            if s:
                out["linear"].append(dict(base, metric="ttft", pred=a["ttft_ms"] + s * (n - le.ANCHOR_PROMPT), meas=meas))
            out["roofline"].append(dict(base, metric="ttft", meas=meas, pred=a["ttft_ms"] + (
                le.prefill_time(m, n, peaks) - le.prefill_time(m, le.ANCHOR_PROMPT, peaks)) * 1e3))
            out["unanchored"].append(dict(base, metric="ttft", meas=meas,
                                          pred=b["unanchored_ttft_c0_ms"] + le.prefill_time(m, n, state["eff"]) * 1e3))
        if x["itl_ms"]:
            spec = bool(c["row"].get("mtp"))
            metric = "tps" if spec else "tps_plain"
            meas = 1000 / x["itl_ms"]
            out["constant"].append(dict(base, metric=metric, pred=1000 / a["itl_ms"], meas=meas))
            if not spec:
                u = b["unanchored_decode"]
                itl = u["t0_ms"] + u["bytes_factor"] * decode_bytes(m) / m.dev["bw"] * 1e3 \
                    + le.kv_time(m, n + x["output_tokens"] / 2, state["eff_kv"]) * 1e3
                out["unanchored"].append(dict(base, metric=metric, pred=1000 / itl, meas=meas))
    return out


def predict_one_cell(c, state, cal_n=16384):
    """One measured padded TTFT near 16K scales the modelled prefill
    increment; cells above 20K are predicted (the paper's one-extra-cell rule)."""
    m, a = c["model"], le.anchor(c["row"])["ttft_ms"]
    e = state["eff"]
    p0 = le.prefill_time(m, le.ANCHOR_PROMPT, e)
    cells = [x for x in scored_cells(c) if x["ttft_ms"]]
    cal = [x for x in cells if abs(math.log(x["prompt_tokens"] / cal_n)) < 0.2]
    if not cal:
        return []
    x0 = min(cal, key=lambda x: abs(x["prompt_tokens"] - cal_n))
    s = (x0["ttft_ms"] - a) / ((le.prefill_time(m, x0["prompt_tokens"], e) - p0) * 1e3)
    return [dict(config=c["key"], n=x["prompt_tokens"], kind=x["kind"], metric="ttft", meas=x["ttft_ms"],
                 pred=a + s * (le.prefill_time(m, x["prompt_tokens"], e) - p0) * 1e3)
            for x in cells if x["prompt_tokens"] > 20000]


# ------------------------------------------------------------------ scoring

def _err(p):
    return math.log(p["meas"] / p["pred"])


def score(pts, identity_of):
    """Per identity: median |log error| (as a factor) and share within x1.2;
    then the median over identities and the pooled cell figures."""
    if not pts:
        return None
    by = {}
    for p in pts:
        by.setdefault(identity_of[p["config"]], []).append(p)
    per = {k: dict(cells=len(v), factor=round(math.exp(st.median(abs(_err(p)) for p in v)), 3),
                   within=round(sum(abs(_err(p)) <= BAND for p in v) / len(v), 3),
                   bias=round(math.exp(st.median(_err(p) for p in v)), 3),
                   abs_ms_median=round(st.median(abs(p["meas"] - p["pred"]) for p in v), 1))
           for k, v in sorted(by.items())}
    r = [_err(p) for p in pts]
    return dict(identities=len(per), cells=len(pts),
                median_identity_factor=round(st.median(v["factor"] for v in per.values()), 3),
                mean_identity_within=round(st.mean(v["within"] for v in per.values()), 3),
                pooled_within=round(sum(abs(x) <= BAND for x in r) / len(r), 3),
                pooled_factor=round(math.exp(st.median(abs(x) for x in r)), 3),
                per_identity=per)


def coverage(pts, c_by_key, ranges):
    """Share of cells inside the published range (Explorer range factors, DGX Spark)."""
    return round(sum(place(p, c_by_key, ranges) == "inside" for p in pts) / len(pts), 3) if pts else None


def place(p, c_by_key, ranges):
    """below / inside / above: where a measurement falls against the range the
    Explorer would show for its prediction (before rounding), the TTFT floor at
    the anchor included."""
    c = c_by_key[p["config"]]
    if p["metric"] == "ttft":
        band = [math.log(x) for x in ranges["ttft_moe" if c["model"].f["moe"] else "ttft_dense"]]
        lo, hi = le.ttft_interval(p["pred"], band, le.anchor(c["row"])["ttft_ms"])
    else:
        a, b = ranges["tps_spec_pooled" if c["row"].get("mtp") else "tps_plain"]
        lo, hi = p["pred"] * a, p["pred"] * b
    return "below" if p["meas"] < lo else "above" if p["meas"] > hi else "inside"



def one_cell_leave_one_out(rows):
    """v1.1 with each model left out of the fit: its cells above 20K tokens, from
    the 128-token anchor alone and with one own 16K cell."""
    configs = [c for c in le.load_measurements(rows, "1.1") if c["row"]]
    name = lambda c: c["model"].row["model"]                           # noqa: E731
    plain, cal = [], []
    for c in configs:
        eff = le.fit_ttft([o for o in le.load_measurements(rows, "1.1") if o["model"].row["model"] != name(c)])
        one = predict_one_cell(c, dict(eff=eff))
        m, a = c["model"], le.anchor(c["row"])["ttft_ms"]
        p0 = le.prefill_time(m, le.ANCHOR_PROMPT, eff)
        cal += one
        plain += [dict(p, pred=a + (le.prefill_time(m, p["n"], eff) - p0) * 1e3) for p in one]
    ident = {c["key"]: name(c) for c in configs}
    worst = lambda pts: round(max(math.exp(abs(_err(p))) for p in pts), 2)  # noqa: E731
    return {"anchor_only": dict(score(plain, ident), largest_factor=worst(plain)),
            "with_own_16k": dict(score(cal, ident), largest_factor=worst(cal))}


def run_score():
    rows = {r["id"]: r for r in bench_store.load_llm()["benchmarks"]}
    state = fit_state(rows, "1.0")
    checks, _ = le.validate(state["configs"], state["eff"], state["eff_kv"])
    ranges = {k: [math.exp(x) for x in v] for k, v in le.range_bands(state["configs"], checks).items()}
    report = {}
    for source in ("session", "published"):
        tests = test_configs(rows, source)
        ident, by_key = {c["key"]: c["identity"] for c in tests}, {c["key"]: c for c in tests}
        pts = [p for c in tests for p in predict_estimator(c, state)]
        report[source] = {m: dict(score([p for p in pts if p["metric"] == m], ident),
                                  range_coverage=coverage([p for p in pts if p["metric"] == m], by_key, ranges)) for m in METRICS}
    tests = test_configs(rows)
    table = lambda pts: {m: score([p for p in pts if p["metric"] == m], ident) for m in METRICS}        # noqa: E731
    base = {}
    for c in tests:
        for k, v in predict_baselines(c, state).items():
            base.setdefault(k, []).extend(v)
    report["baselines"] = {k: table(v) for k, v in base.items()}
    report["variants"] = {}
    for name in ("pooled_kv", "simplified_prefill", "saturated_windows"):
        with variant(name):
            s2 = fit_state(rows, "1.0")
            report["variants"][name] = table([p for c in tests for p in predict_estimator(c, s2)])
    report["one_16k_cell"] = score([p for c in tests for p in predict_one_cell(c, state)], ident)
    report["one_16k_cell_v1.1_leave_one_out"] = one_cell_leave_one_out(rows)
    return report


if __name__ == "__main__":
    print(json.dumps(run_score(), indent=1))
