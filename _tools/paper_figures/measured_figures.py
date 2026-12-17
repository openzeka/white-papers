"""Measured-data figures for papers/how-llm-inference-works.md.

Unlike how_llm_inference.py (theoretical illustrations), every mark here is a
measurement from our DGX Spark long-prompt campaign, or a measurement divided by
an estimate. Sources (read only):

  _tools/estimator_data/spark-long-prompt.json   cell means used by the estimator
  _tools/estimator_data/spark-run-records.json   per-cell run records: engine-counted
                                                 prompt tokens (min/max), sessions
  assets/data/llm-benchmarks/                    Explorer rows (128-token anchors)
  _tools/llm_estimate.py                         validation points (computed, not stored)

Prompt length on every axis is the engine-counted prompt length: the middle of the
range of the cell's requests (the run records keep min and max). Missing cells are
never drawn or bridged by a line. Run:

    python3 _tools/paper_figures/measured_figures.py      (needs matplotlib)
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, "..")
sys.path.insert(0, HERE)
sys.path.insert(0, TOOLS)

import how_llm_inference as base  # noqa: E402  (style, colours, save, standalone SVG)
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch, Rectangle  # noqa: E402

C1, C2, C3 = base.C1, base.C2, base.C3          # blue, orange, aqua: palette slots 1-3
INK, INK2, GREY = base.INK, base.INK2, base.GREY
CONTEXT = "#d4d4d4"                              # other configurations, behind the highlight
CRIT = "#dc3c3d"                                 # status: critical (always with a label)

DATA = os.path.join(TOOLS, "estimator_data")
SHAPE = {"synthetic": "o", "bridge": "^", "document": "s", "code": "D"}
KIND_NAME = {"synthetic": "padded prompt", "bridge": "128-token unique-prefix check",
             "document": "technical document", "code": "code"}

# Fixed configuration order: dense builds first, then MoE by size of deployment.
ORDER = [
    "qwen3.8-27b_1spark_nvfp4_vllm034",
    "qwen3.8-27b_1spark_fp8_vllm034",
    "qwen3.8-27b_1spark_nvfp4_vllm_c1",
    "qwen3.8-27b_1spark_nvfp4_sglang_dflash2_ult",
    "qwen3.8-flash-next_1spark_nvfp4_sglang",
    "inkling-2-mini_1spark_mxfp8_vllm",
    "mimo-v2.6-flash-rl_2spark_fp4_vllm_256k",
    "mimo-v2.6-flash-rl_4spark_fp4_vllm_500k",
    "minimax-m3.1-flash_4spark_nvfp4_vllm_tp4",
    "deepseek-v4.1-flash-1017_4spark_fp8_vllm_tp4",
]
# Documented outcomes that left no cell (paper Section 8.3; run notes): the node
# stopped responding during the cell. (config, prompt kind, nominal length).
# Not drawn: cells without a result are shown empty, whatever the reason.
NOT_COMPLETED = []


def k_tokens(n):
    return f"{n / 1024:.0f}K" if n >= 1024 else str(int(n))


def load():
    lp = json.load(open(os.path.join(DATA, "spark-long-prompt.json")))
    rr = json.load(open(os.path.join(DATA, "spark-run-records.json")))["configs"]
    configs = {c["key"]: c for c in lp["configs"]}
    assert sorted(configs) == sorted(ORDER), "configuration list changed: update ORDER"
    out = []
    for key in ORDER:
        c = configs[key]
        recs = rr[key]["cells"]
        cells = []
        for n, o, t, i, on, kind in c["cells"]:
            best = None
            for r in recs:
                if r["spec_on"] != on:
                    continue
                if (kind == "bridge" and "Z" not in r["label"]) or (kind != "bridge" and r["kind"] != kind):
                    continue
                mid = sum(r["prompt_tokens"]) / 2
                if abs(mid - n) / n > 0.2 or r.get("output_tokens") != o:
                    continue
                s = (abs(r["ttft_ms"]["mean"] - t) if t is not None else 0) + \
                    (abs(r["itl_ms"]["mean"] - i) * 20 if i is not None and r.get("itl_ms") else 0)
                if best is None or s < best[0]:
                    best = (s, r)
            assert best and best[0] <= 5, f"no run record for {key} {n} {kind} {on}"
            cells.append(dict(nominal=n, n=sum(best[1]["prompt_tokens"]) / 2, out=o, ttft=t, itl=i,
                              on=on, kind=kind, session=best[1].get("session")))
        out.append(dict(c, cells=cells, label=label(c, rr[key])))
    return out


def label(c, rec):
    eng = c["engine"]
    v = rec["software"].get("engine_version") or ""
    if c["model"] == "Qwen3.8-27B" and eng == "vLLM":
        eng += " " + ".".join(v.split(".")[:2])
    if c.get("spec_method"):
        eng += f" + {c['spec_method']}"
    nodes = c["device"].split("×")[0]
    dev = "1 Spark" if nodes == "1" else f"{nodes} Sparks, TP{c['tp']}"
    return dict(model=c["model"], detail=f"{c['quantization']} · {eng}\n{dev}",
                short=f"{c['model']} · {c['quantization']} · {eng} · {dev}")


def panel_title(ax, c, extra="", draft_off=False):
    ax.set_title(c["label"]["model"], fontsize=9.6, pad=27, loc="left")
    detail = c["label"]["detail"]
    if draft_off and c.get("spec_method"):
        # the panel plots speculation-off cells only: name the draft as off
        detail = detail.replace(f" + {c['spec_method']}", f", {c['spec_method']} off")
    ax.text(0, 1.015, detail + extra, transform=ax.transAxes, fontsize=7.6,
            color=INK2, va="bottom", ha="left")


def log_x(ax, ticks=(128, 1024, 4096, 16384, 65536)):
    ax.set_xscale("log")
    ax.set_xticks(ticks)
    ax.set_xticklabels([k_tokens(t) for t in ticks])
    ax.minorticks_off()
    ax.tick_params(labelsize=8.4)
    ax.grid(axis="both", color="#e7e7e7", lw=0.6)
    ax.set_axisbelow(True)


def mark(ax, x, y, kind, color, filled=True, size=26, z=3):
    ax.scatter([x], [y], marker=SHAPE[kind], s=size if kind != "code" else size * 0.7,
               facecolor=color if filled else "white", edgecolor=color if not filled else "white",
               linewidth=1.1 if not filled else 0.6, zorder=z)


def describe(fig, title, desc):
    """Title and description for the SVG's <title>/<desc> (added after saving)."""
    fig._oz_meta = (title, desc)


def save(fig, name):
    path = os.path.join(base.OUT, name)
    base.save(fig, name)
    title, desc = getattr(fig, "_oz_meta", (None, None))
    if title:
        s = open(path, encoding="utf-8").read()
        esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")  # noqa: E731
        i = s.index(">", s.index("<svg")) + 1
        s = s[:i] + f"\n <title>{esc(title)}</title>\n <desc>{esc(desc)}</desc>" + s[i:]
        open(path, "w", encoding="utf-8").write(s)


# ---------------------------------------------------------------- a. TTFT vs prompt length
def fig_ttft(cfgs):
    fig, axes = plt.subplots(2, 5, figsize=(11.2, 6.1), sharex=True, sharey=True,
                             gridspec_kw={"hspace": 0.78, "wspace": 0.12})
    allpts = [(x["n"], x["ttft"] / 1e3) for c in cfgs for x in c["cells"] if x["ttft"] is not None]
    for ax, c in zip(axes.flat, cfgs):
        ax.scatter(*zip(*allpts), s=9, color=CONTEXT, lw=0, zorder=1)
        for x in c["cells"]:
            if x["ttft"] is None:
                continue
            col = C2 if x["on"] else C1
            mark(ax, x["n"], x["ttft"] / 1e3, x["kind"], col, filled=x["kind"] in ("synthetic", "bridge"))
        log_x(ax)
        ax.set_yscale("log")
        ax.set_ylim(0.08, 90)
        ax.set_yticks([0.1, 1, 10, 60])
        ax.set_yticklabels(["0.1 s", "1 s", "10 s", "60 s"])
        ax.minorticks_off()
        panel_title(ax, c)
    fig.supxlabel("prompt tokens, as counted by the engine", fontsize=8.8, color=INK2, y=0.03)
    for ax in axes[:, 0]:
        ax.set_ylabel("TTFT", fontsize=8.6)
    handles = [Line2D([], [], marker="o", ls="", color=C1, label="padded prompt, speculation off"),
               Line2D([], [], marker="o", ls="", color=C2, label="padded prompt, speculation on"),
               Line2D([], [], marker="^", ls="", color=INK2, label="128-token unique-prefix check"),
               Line2D([], [], marker="s", ls="", mfc="white", color=INK2, label="technical document"),
               Line2D([], [], marker="D", ls="", mfc="white", color=INK2, ms=5, label="code"),
               Line2D([], [], marker="o", ls="", color=CONTEXT, label="other configurations")]
    fig.legend(handles=handles, loc="upper center", ncol=6, frameon=False, fontsize=8.4,
               bbox_to_anchor=(0.5, 1.03), handletextpad=0.3, columnspacing=1.2)
    fig.text(0.5, -0.02, "One user. Each mark is the mean of 2–3 requests of one cell; nothing is interpolated. "
             "Hollow marks: real documents and code (fill colour by speculation state as above).",
             ha="center", color=INK2, fontsize=8.2)
    describe(fig, "Measured time to first token against prompt length, ten DGX Spark configurations",
             "Log-log small multiples, one per configuration (model, weight format, engine and speculation "
             "method, number of Sparks and TP). TTFT of one user against the engine-counted prompt length, "
             "1K to 74K tokens; padded prompts, real documents and code; speculation on and off.")
    save(fig, "measured-ttft-vs-length.svg")


# ---------------------------------------------------------------- b. plain decode vs context
def fig_decode(cfgs):
    fig, axes = plt.subplots(2, 5, figsize=(11.2, 6.1), sharex=True, sharey=True,
                             gridspec_kw={"hspace": 0.82, "wspace": 0.12})
    for ax, c in zip(axes.flat, cfgs):
        pts = [x for x in c["cells"] if not x["on"] and x["itl"] is not None]
        b = min(pts, key=lambda x: x["n"] + x["out"] / 2)
        ax.axhline(0, color=INK2, lw=0.8, zorder=2)
        for x in pts:
            ctx = x["n"] + x["out"] / 2
            mark(ax, ctx, (x["itl"] / b["itl"] - 1) * 100, x["kind"], C1,
                 filled=x["kind"] in ("synthetic", "bridge"))
        log_x(ax, (256, 1024, 4096, 16384, 65536))
        ax.set_ylim(-8, 52)
        ax.set_yticks([0, 10, 20, 30, 40, 50])
        ax.set_yticklabels(["0", "+10%", "+20%", "+30%", "+40%", "+50%"])
        kv = c.get("kv_cache_dtype", "").upper()
        panel_title(ax, c, draft_off=True)
        ax.text(0.03, 0.95, f"KV cache {kv}\nbase {b['itl']:.1f} ms at {k_tokens(b['n'] + b['out'] / 2)}",
                transform=ax.transAxes, fontsize=7.6, color=INK, va="top", ha="left")
    fig.supxlabel("context: prompt + half the answer (engine-counted tokens)", fontsize=8.8, color=INK2, y=0.03)
    for ax in axes[:, 0]:
        ax.set_ylabel("decode ITL, change", fontsize=8.6)
    handles = [Line2D([], [], marker="o", ls="", color=C1, label="padded prompt"),
               Line2D([], [], marker="^", ls="", color=C1, label="128-token cell"),
               Line2D([], [], marker="s", ls="", mfc="white", color=C1, label="technical document"),
               Line2D([], [], marker="D", ls="", mfc="white", color=C1, ms=5, label="code")]
    fig.legend(handles=handles, loc="upper center", ncol=4, frameon=False, fontsize=8.4,
               bbox_to_anchor=(0.5, 1.03), handletextpad=0.3, columnspacing=1.4)
    fig.text(0.5, -0.02, "Speculation off, one user, 256-token answers (128 at the 128-token cells). Change in mean "
             "ITL against the configuration's shortest-context cell, whose ITL is given in each panel.",
             ha="center", color=INK2, fontsize=8.2)
    describe(fig, "Measured plain decode time per token against context, ten DGX Spark configurations",
             "Small multiples, one per configuration, each labelled with its KV cache precision and its "
             "base ITL. Percentage change in mean inter-token latency with speculation off, against context "
             "length (prompt plus half the answer), log scale from about 200 to 74K tokens.")
    save(fig, "measured-decode-vs-context.svg")


# ---------------------------------------------------------------- c. speculative ITL vs anchor
def anchor_itl(rows, row_id):
    r = rows.get(row_id)
    if not r:
        return None
    p = next((d for d in r["data_points"] if d["c"] == 1), None)
    return 1e3 / p["tps"] if p and p.get("tps") else None


def fig_spec(cfgs, rows):
    use = []
    for c in cfgs:
        if not c.get("spec_method"):
            continue
        a = anchor_itl(rows, c.get("anchor_row") or c["row"]) if c.get("row") else None
        if a:
            use.append((c, a))
    fig, axes = plt.subplots(2, 3, figsize=(9.6, 6.1), sharex=True, sharey=True,
                             gridspec_kw={"hspace": 0.78, "wspace": 0.12})
    for ax, (c, a) in zip(axes.flat, use):
        ax.axhspan(1 / 1.2, 1.2, color=GREY, alpha=0.13, lw=0, zorder=0)
        ax.axhline(1, color=INK2, lw=0.8, zorder=2)
        for x in c["cells"]:
            if not x["on"] or x["itl"] is None:
                continue
            col = C1 if x["kind"] in ("synthetic", "bridge") else C2
            mark(ax, x["n"], x["itl"] / a, x["kind"], col, filled=x["kind"] in ("synthetic", "bridge"))
        log_x(ax)
        ax.set_ylim(0.5, 2.15)
        ax.set_yticks([0.5, 0.75, 1, 1.25, 1.5, 1.75, 2])
        ax.set_yticklabels(["×0.5", "", "×1", "", "×1.5", "", "×2"])
        panel_title(ax, c, f" · anchor {a:.1f} ms")
    fig.supxlabel("prompt tokens, as counted by the engine", fontsize=8.8, color=INK2, y=0.03)
    for ax in axes[:, 0]:
        ax.set_ylabel("ITL ÷ 128-token anchor ITL", fontsize=8.6)
    handles = [Line2D([], [], marker="o", ls="", color=C1, label="padded prompt"),
               Line2D([], [], marker="^", ls="", color=C1, label="128-token unique-prefix check"),
               Line2D([], [], marker="s", ls="", mfc="white", color=C2, label="technical document"),
               Line2D([], [], marker="D", ls="", mfc="white", color=C2, ms=5, label="code"),
               Patch(color=GREY, alpha=0.3, label="within a factor 1.2 of the anchor")]
    fig.legend(handles=handles, loc="upper center", ncol=5, frameon=False, fontsize=8.4,
               bbox_to_anchor=(0.5, 1.03), handletextpad=0.3, columnspacing=1.2)
    fig.text(0.5, -0.02, "Speculation on, one user, 256-token answers. Above ×1: decoding slower than the Explorer "
             "row's 128-token measurement. DeepSeek-V4.1-Flash-1017 has no Explorer row and is not shown.",
             ha="center", color=INK2, fontsize=8.2)
    describe(fig, "Measured speculative decode time per token relative to the 128-token anchor",
             "Small multiples for six speculative DGX Spark configurations: mean ITL with speculation on, "
             "divided by the Explorer row's one-user ITL, against engine-counted prompt length; padded "
             "prompts filled, technical documents and code hollow.")
    save(fig, "measured-spec-ratio.svg")


# ---------------------------------------------------------------- d. measured vs estimated
def validation_checks():
    import bench_store
    import llm_estimate as le
    doc = bench_store.load_llm()
    rows = {r["id"]: r for r in doc["benchmarks"]}
    configs = le.load_measurements(rows, "1.0")          # the scores of v1.0, on the first batch
    eff = le.fit_ttft(configs)
    eff_kv, _ = le.fit_kv(configs)
    checks, _ = le.validate(configs, eff, eff_kv)
    return checks, rows


# ---------------------------------------------------------------- f. v1.0 on the second batch
SECOND_BATCH = {"dense": [("T1", "Gemma-4-31B, 1 Spark", C1, "o"), ("T7", "Gemma-4-31B, 2 Sparks", C1, "s"),
                         ("T3", "Muse-Glimmer-30B", C2, "o"), ("T2", "Qwen3-4B", C3, "o")],
               "MoE": [("T5", "Qwen3.6-35B-A3B", C1, "o"), ("T6", "gpt-oss-120b", C2, "o"),
                       ("T8", "Qwen3.5-397B, 4 Sparks", C3, "o"), ("T4", "Gemma-4-26B-A4B", base.C4, "o"),
                       ("T10", "Qwen3-Coder-30B", base.C5, "o"), ("T9", "GLM-5.3-Flash, 4 Sparks", base.INK2, "s")]}


def fig_second_batch(rows):
    """TTFT of the second batch: measured / v1.0 estimate (same-session anchor)
    against prompt length, and the longer cells with and without one own 16K cell."""
    import estimator_validation as ev
    import llm_estimate as le
    state = ev.fit_state(rows, "1.0")
    tests = ev.test_configs(rows)
    pts = {(p["config"], p["n"]): p["meas"] / p["pred"] for c in tests for p in ev.predict_estimator(c, state)
           if p["metric"] == "ttft"}
    one = {(p["config"], p["n"]): p["meas"] / p["pred"] for c in tests for p in ev.predict_one_cell(c, state)}
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 4.5), sharey=True, gridspec_kw={"wspace": 0.10, "width_ratios": [1, 1, 0.82]})
    for ax in axes:
        ax.axhspan(1 / 1.2, 1.2, color=GREY, alpha=0.16, lw=0, zorder=0)
        ax.axhline(1, color=INK2, lw=0.9, zorder=1)
        ax.set_yscale("log")
        ax.set_ylim(0.17, 4.2)
        ax.set_yticks([0.2, 0.33, 0.5, 1, 2, 3])
        ax.set_yticklabels(["×0.2", "×0.33", "×0.5", "×1", "×2", "×3"])
        ax.minorticks_off()
    for ax, (cls, series) in zip(axes, SECOND_BATCH.items()):
        for key, label, col, shape in series:
            q = sorted((n, v) for (k, n), v in pts.items() if k == key)
            ax.plot(*zip(*q), color=col, lw=1.6, ls="--" if shape == "s" else "-", zorder=2)
            ax.scatter(*zip(*q), s=34, marker=shape, color=col, edgecolor="white", linewidth=0.8, zorder=3)
        log_x(ax, (1024, 4096, 16384, 65536))
        ax.set_xlim(850, 80000)
        ax.set_title({"dense": "a. Dense models", "MoE": "b. MoE models"}[cls], fontsize=10.5, pad=8)
        ax.set_xlabel("prompt tokens", fontsize=8.8)
        ax.legend(handles=[Line2D([], [], color=c, marker=m, ls="--" if m == "s" else "-", lw=1.6, label=l) for _, l, c, m in series],
                  frameon=False, fontsize=8, loc="upper left" if cls == "dense" else "upper right", handlelength=2.2)
    ax = axes[2]
    style = {k: (c, m) for s in SECOND_BATCH.values() for k, _, c, m in s}
    dense = {k for k, *_ in SECOND_BATCH["dense"]}
    for k in sorted(one):
        mk = "o" if k[0] in dense else "^"
        ax.plot([0, 1], [pts[k], one[k]], color="#b9b9b9", lw=1.1, zorder=2)
        ax.scatter([0, 1], [pts[k], one[k]], s=34, marker=mk, color=INK, edgecolor="white", linewidth=0.8, zorder=3)
    ax.set_xlim(-0.35, 1.35)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["128-token\nanchor only", "plus one own\n16K cell"], fontsize=8.8)
    ax.grid(axis="y", color="#e7e7e7", lw=0.6)
    ax.set_axisbelow(True)
    ax.set_title("c. Cells above 20K tokens", fontsize=10.5, pad=8)
    ax.legend(handles=[Line2D([], [], marker="o", ls="", color=INK, label="dense"), Line2D([], [], marker="^", ls="", color=INK, label="MoE")],
              frameon=False, fontsize=8, loc="upper right")
    axes[0].set_ylabel("measured TTFT ÷ estimate", fontsize=9)
    inside = [sum(1 / 1.2 <= v <= 1.2 for v in d) for d in ([pts[k] for k in one], list(one.values()))]
    fig.text(0.5, -0.045, f"v1.0's estimates from the same-session anchor, padded prompts, one user. Above ×1: slower than estimated. "
             f"Shaded: within a factor of 1.2.\nPanel c joins each of the {len(one)} longer cells with and without the extra "
             f"measurement: {inside[0]} and {inside[1]} of {len(one)} fall in the band.", ha="center", color=INK2, fontsize=8.2)
    describe(fig, "Second batch: measured time to first token divided by v1.0's estimate",
             "Three panels on one log scale. a: dense models; Gemma-4-31B rises from about 0.9 at 1K tokens to above 2 at 32K, "
             "Muse-Glimmer stays near 0.8, Qwen3-4B falls from 1 to about 0.5. b: six MoE models, most of them nearly flat from 4K tokens on, "
             "between 0.2 and 0.8. c: the cells above 20K tokens, with the anchor alone and with one own 16K measurement; most move into the factor-1.2 band.")
    save(fig, "second-batch-ttft.svg")


def fig_validation_by_config(cfgs, checks):
    scored = {c["config"] for g in ("length", "transfer", "length_slower_builds", "transfer_slower_builds")
              for c in checks.get(g, []) if c["metric"] in ("ttft", "tps", "tps_plain")}
    dropped = [c["label"]["model"] for c in cfgs if c["key"] not in scored]
    cfgs = [c for c in cfgs if c["key"] in scored]
    cfg_idx = {c["key"]: i for i, c in enumerate(cfgs)}
    panels = [("ttft", "TTFT"), ("tps", "Decode TPS, speculation on"), ("tps_plain", "Decode TPS, speculation off")]
    groups = [("length", "o", 0.17, False), ("transfer", "^", -0.17, False), ("length_slower_builds", "o", 0.17, True),
              ("transfer_slower_builds", "^", -0.17, True)]
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 5.4), sharey=True, gridspec_kw={"wspace": 0.08})
    n = len(cfgs)
    lo_all, hi_all = 1, 1
    for ax, (metric, title) in zip(axes, panels):
        # above the row stripes (zorder 0), below the unity line and the points
        ax.axvspan(1 / 1.2, 1.2, color=GREY, alpha=0.15, lw=0, zorder=0.5)
        ax.axvline(1, color=INK2, lw=0.9, zorder=1)
        for i in range(n):
            if i % 2:
                ax.axhspan(n - 1 - i - 0.5, n - 1 - i + 0.5, color="#f6f6f6", lw=0, zorder=0)
        for g, shape, dy, slow in groups:
            pts = sorted((c for c in checks.get(g, []) if c["metric"] == metric), key=lambda c: (c["config"], c["n"]))
            seen = {}
            for c in pts:
                r = c["meas"] / c["pred"]
                lo_all, hi_all = min(lo_all, r), max(hi_all, r)
                k = (c["config"], dy)
                j = seen.get(k, 0)
                seen[k] = j + 1
                y = n - 1 - cfg_idx[c["config"]] + dy + ((j % 3) - 1) * 0.05
                col = GREY if slow else (C1 if c["kind"] == "synthetic" else C2)
                filled = not slow and c["kind"] == "synthetic"
                ax.scatter([r], [y], marker=shape, s=24, facecolor=col if filled else "white",
                           edgecolor="white" if filled else col, linewidth=0.6 if filled else 1.1, zorder=3)
        ax.set_xscale("log")
        ax.set_xlim(0.4, 3.2)
        ax.set_xticks([0.5, 1 / 1.2, 1, 1.2, 2, 3])
        ax.set_xticklabels(["×0.5", "", "×1", "", "×2", "×3"])
        ax.minorticks_off()
        ax.tick_params(labelsize=8.4)
        ax.set_title(title, fontsize=10, pad=8)
        ax.set_xlabel("measured ÷ estimated", fontsize=8.6)
        ax.set_ylim(-0.6, n - 0.4)
        ax.tick_params(axis="y", length=0)
    axes[0].set_yticks(range(n))
    axes[0].set_yticklabels([c["label"]["short"] for c in cfgs][::-1], fontsize=8)
    handles = [Line2D([], [], marker="o", ls="", color=INK2, label="length test (same configuration, shorter prompts)"),
               Line2D([], [], marker="^", ls="", color=INK2, label="transfer test (model left out of the fit)"),
               Line2D([], [], marker="s", ls="", color=C1, label="padded prompt"),
               Line2D([], [], marker="s", ls="", mfc="white", color=C2, label="document or code"),
               Line2D([], [], marker="o", ls="", mfc="white", color=GREY, label="slower build of a fitted model"),
               Patch(color=GREY, alpha=0.3, label="within a factor 1.2")]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False, fontsize=8.4,
               bbox_to_anchor=(0.55, 1.09), handletextpad=0.3, columnspacing=1.4)
    fig.text(0.55, -0.03, "TTFT above ×1 and TPS below ×1 mean slower than estimated. A configuration's row is empty\n"
             "in a panel when it has no point of that kind (TTFT of speculative-off series is not scored)."
             + (f"\nNot shown, no scored points: {', '.join(dropped)} (fit only, no Explorer row)." if dropped else ""),
             ha="center", color=INK2, fontsize=8.2)
    assert 0.4 < lo_all and hi_all < 3.2, ("points outside the axis", lo_all, hi_all)
    describe(fig, "Measured against estimated, per configuration: retrospective length and transfer tests",
             "Three panels (TTFT, decode with speculation on, decode with speculation off) share one row per "
             "DGX Spark configuration. Each mark is one measurement divided by the estimator's prediction, on a "
             "log scale from ×0.4 to ×3; circles are the length test, triangles the transfer test, hollow grey "
             "marks a slower build, the shaded band a factor 1.2.")
    save(fig, "measured-vs-predicted.svg")


# ---------------------------------------------------------------- e. coverage
PAD_COLS = [128, 1024, 4096, 16384, 32768, 65536]
DOC_COLS = [1024, 4250, 17600, 36500, 73700]          # the documents' engine-counted lengths, rounded
DOC_LABELS = ["~1K", "~4K", "~17K", "~36K", "~73K"]


def nearest(n, cols):
    return min(cols, key=lambda c: abs(math.log(max(n, 1) / c)))


def fig_coverage(cfgs):
    cols = [("synthetic", c) for c in PAD_COLS] + [("document", c) for c in DOC_COLS] + [("code", 1024)]
    fig, ax = plt.subplots(figsize=(11.2, 4.9))
    n = len(cfgs)
    for i, c in enumerate(cfgs):
        y = n - 1 - i
        state = {}
        for x in c["cells"]:
            kind = "synthetic" if x["kind"] == "bridge" else x["kind"]
            key = (kind, nearest(x["n"], PAD_COLS if kind == "synthetic" else DOC_COLS if kind == "document" else [1024]))
            s = state.setdefault(key, {"on": False, "off": False, "excl_on": False, "excl_off": False})
            s["on" if x["on"] else "off"] = True
            s["excl_on" if x["on"] else "excl_off"] |= x["ttft"] is None and x["out"] > 16 and not any(
                z for z in c["cells"] if z is not x and z["on"] == x["on"] and z["kind"] == x["kind"]
                and abs(math.log(z["n"] / x["n"])) < 0.2 and z["ttft"] is not None)
        for j, col in enumerate(cols):
            s = state.get(col)
            failed = any(k == c["key"] and kd == col[0] and ln == col[1] for k, kd, ln in NOT_COMPLETED)
            if s:
                txt = " · ".join(t + ("*" if s["excl_" + t] else "") for t in ("on", "off") if s[t])
                ax.add_patch(Rectangle((j + 0.06, y - 0.4), 0.88, 0.8, color="#cce3fd", lw=0))
                ax.text(j + 0.5, y, txt, ha="center", va="center", fontsize=7.8, color=INK)
            elif failed:
                ax.add_patch(Rectangle((j + 0.06, y - 0.4), 0.88, 0.8, facecolor="#fbe2e2", edgecolor=CRIT, lw=0.8))
                ax.text(j + 0.5, y, "✕ stopped", ha="center", va="center", fontsize=7.4, color=CRIT)
            else:
                ax.add_patch(Rectangle((j + 0.06, y - 0.4), 0.88, 0.8, facecolor="white", edgecolor="#e7e7e7", lw=0.8))
    ax.set_xlim(0, len(cols))
    ax.set_ylim(-0.6, n - 0.4 + 0.9)
    ax.set_yticks(range(n))
    ax.set_yticklabels([c["label"]["short"] for c in cfgs][::-1], fontsize=8)
    ax.set_xticks([j + 0.5 for j in range(len(cols))])
    ax.set_xticklabels([k_tokens(c) for c in PAD_COLS] + DOC_LABELS + ["~1K"], fontsize=8.2)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    for x0, x1, t in [(0, len(PAD_COLS), "Padded prompts (nominal length)"),
                      (len(PAD_COLS), len(PAD_COLS) + len(DOC_COLS), "Technical documents"),
                      (len(cols) - 1, len(cols), "Code")]:
        ax.text((x0 + x1) / 2, n - 0.15, t, ha="center", va="bottom", fontsize=8.8, color=INK, fontweight="bold")
        if x0:
            ax.axvline(x0, color="#c2c2c2", lw=0.8, ymax=0.93)
    fig.text(0.5, -0.03, "on / off: measured with speculation on, off or both (plain builds show “off”).\n"
             "* TTFT excluded with a documented cause (first requests after launch), decode kept. "
             "Empty: no result.",
             ha="center", color=INK2, fontsize=8.2)
    describe(fig, "Coverage of the DGX Spark long-prompt campaign by configuration and prompt length",
             "A grid with one row per configuration and one column per prompt kind and length: padded prompts "
             "128 to 64K, technical documents about 1K to 73K, code about 1K. Each cell says whether it was "
             "measured with speculation on, off or both, excluded, or has no result.")
    save(fig, "measured-coverage.svg")


def main():
    cfgs = load()
    checks, rows = validation_checks()
    fig_ttft(cfgs)
    fig_decode(cfgs)
    fig_spec(cfgs, rows)
    fig_validation_by_config(cfgs, checks)
    fig_coverage(cfgs)
    fig_second_batch(rows)


if __name__ == "__main__":
    main()
