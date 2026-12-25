#!/usr/bin/env python3
"""2x Jetson AGX Thor TP=2 whitepaper charts (language-neutral English labels).

Reads the benchmark outputs that are copied under ./raw/:
  * config.json, models.json
  * *-table.csv   (per-concurrency summary statistics)
  * *-requests.csv (one row per request; used for aggregate throughput)

Aggregate output throughput is computed from the wall-clock span of the
measured rounds in requests.csv (output tokens / makespan). The benchmark client's own
"Throughput (RPS)" column is a per-stream rate (RPS * 128 ~= per-user TPS) and
is intentionally not used here.

Usage:
    python3 make_charts.py
    python3 make_charts.py --raw-dir ./raw --out-dir .
"""
from __future__ import annotations

import argparse
import csv
import glob
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import numpy as np

OUT = Path(__file__).resolve().parent
DEFAULT_RAW = OUT / "raw"

RUNS = {
    "dsv4": {
        "folder": "DeepSeek-V4-Flash-Vision-Exp_results_TP2",
        "label": "DeepSeek-V4-Flash-Vision-Exp (TP2 + DSpark)",
        "short": "DSV4-Flash-Vision",
        "color": "#2563eb",
        "marker": "o",
    },
    "glm": {
        "folder": "glm-5.3-flash-dflash2",
        "label": "GLM-5.3-Flash DFlash2 (TP2)",
        "short": "GLM-5.3-Flash",
        "color": "#ea580c",
        "marker": "s",
    },
    "qwen": {
        "folder": "Qwen3.8-Flash-Next-NVFP4-DFlash2-TP2",
        "label": "Qwen3.8-Flash-Next (TP2 + DFlash2, ref.)",
        "short": "Qwen3.8-Flash-Next",
        "color": "#16a34a",
        "marker": "^",
    },
}

GRID = "#d1d5db"
INK = "#111827"
MUTED = "#6b7280"

# Per-point annotation offsets (dx, dy, ha) to avoid label collisions.
PER_USER_OFFSETS = {
    ("dsv4", 2): (-10, -5, "right"),
    ("glm", 1): (0, -16, "center"),
    ("glm", 2): (10, 2, "left"),
    ("dsv4", 4): (0, -16, "center"),
    ("glm", 4): (0, 9, "center"),
    ("glm", 8): (0, -16, "center"),
}
AGG_OFFSETS = {
    ("dsv4", 2): (0, -15, "center"),
    ("dsv4", 4): (0, 9, "center"),
    ("glm", 1): (0, -15, "center"),
    ("glm", 2): (0, 9, "center"),
    ("glm", 4): (0, -15, "center"),
    ("dsv4", 8): (-10, 0, "right"),
    ("glm", 8): (0, -16, "center"),
}
TTFT_OFFSETS = {
    ("glm", 1): (0, 9, "center"),
    ("glm", 2): (0, 9, "center"),
    ("glm", 4): (0, 9, "center"),
    ("glm", 8): (0, 9, "center"),
    ("dsv4", 2): (0, -16, "center"),
    ("dsv4", 4): (0, -16, "center"),
    ("dsv4", 8): (0, -16, "center"),
}
ITL_OFFSETS = {
    ("dsv4", 2): (0, 9, "center"),
    ("glm", 2): (10, -4, "left"),
    ("dsv4", 4): (0, 9, "center"),
    ("glm", 4): (0, -15, "center"),
    ("qwen", 4): (10, -3, "left"),
    ("qwen", 8): (10, -3, "left"),
}


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
def load_run(folder: Path) -> dict[int, dict[str, float]]:
    with open(glob.glob(str(folder / "*-requests.csv"))[0], newline="") as f:
        rows = list(csv.DictReader(f))

    by_c: dict[int, list[dict[str, str]]] = {}
    for r in rows:
        if r.get("error"):
            continue
        by_c.setdefault(int(r["concurrency"]), []).append(r)

    out: dict[int, dict[str, float]] = {}
    for c, rs in sorted(by_c.items()):
        t0 = min(float(r["start_s"]) for r in rs)
        t1 = max(float(r["start_s"]) + float(r["latency_s"]) for r in rs)
        span = t1 - t0
        out_tokens = sum(int(r["output_tokens"]) for r in rs)
        out[c] = {
            "tps": float(np.mean([float(r["tps"]) for r in rs])),
            "decode_tps": float(np.mean([float(r["decode_tps"]) for r in rs])),
            "itl_ms": float(np.mean([float(r["itl_ms"]) for r in rs])),
            "ttft_ms": float(np.mean([float(r["ttft_ms"]) for r in rs])),
            "latency_s": float(np.mean([float(r["latency_s"]) for r in rs])),
            "agg_tps": out_tokens / span,
            "agg_rps": len(rs) / span,
            "prompt_mean": float(np.mean([int(r["prompt_tokens"]) for r in rs])),
            "n": len(rs),
        }
    return out


def load_table(folder: Path) -> dict[int, dict[str, float]]:
    path = glob.glob(str(folder / "*-table.csv"))[0]
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    out: dict[int, dict[str, float]] = {}
    for row in rows:
        c = int(row["Concurrency"])
        out[c] = {
            "ttft_p50": float(row["TTFT (p50, ms)"]),
            "ttft_p90": float(row["TTFT (p90, ms)"]),
            "itl_p50": float(row["ITL (p50, ms)"]),
            "itl_p90": float(row["ITL (p90, ms)"]),
        }
    return out


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def setup_axes(ax, ylabel="", xlabel="Concurrency (c)"):
    ax.set_xscale("log", base=2)
    ax.set_xticks([1, 2, 4, 8, 16])
    ax.set_xticklabels(["1", "2", "4", "8", "16"])
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, which="major", color=GRID, linewidth=0.7, alpha=0.8)
    ax.grid(True, which="minor", axis="x", color="#e5e7eb", linewidth=0.5, alpha=0.6)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)


def save(fig, out_dir: Path, stem: str):
    fig.savefig(out_dir / f"{stem}.png", dpi=200, bbox_inches="tight")
    fig.savefig(out_dir / f"{stem}.svg", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------
# Charts
# --------------------------------------------------------------------------
def chart_throughput(data, out_dir: Path):
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.9), constrained_layout=True)

    for key, meta in RUNS.items():
        cs = sorted(data[key])
        tps = [data[key][c]["tps"] for c in cs]
        agg = [data[key][c]["agg_tps"] for c in cs]
        color, marker = meta["color"], meta["marker"]
        axes[0].plot(cs, tps, marker=marker, color=color, linewidth=2.0,
                     markersize=7, label=meta["label"])
        axes[1].plot(cs, agg, marker=marker, color=color, linewidth=2.0,
                     markersize=7, label=meta["label"])
        for x, y in zip(cs, tps):
            dx, dy, ha = PER_USER_OFFSETS.get((key, x), (0, 8, "center"))
            axes[0].annotate(f"{y:.1f}", (x, y), textcoords="offset points",
                             xytext=(dx, dy), ha=ha, fontsize=8, color=color)
        for x, y in zip(cs, agg):
            dx, dy, ha = AGG_OFFSETS.get((key, x), (0, 8, "center"))
            axes[1].annotate(f"{y:.1f}", (x, y), textcoords="offset points",
                             xytext=(dx, dy), ha=ha, fontsize=8, color=color)

    setup_axes(axes[0], ylabel="Per-user output TPS (tokens/s)")
    axes[0].set_title("Per-user output throughput", fontsize=11, fontweight="bold")
    axes[0].set_ylim(0, 56)

    setup_axes(axes[1], ylabel="Aggregate output TPS (tokens/s)")
    axes[1].set_title("Aggregate output throughput", fontsize=11, fontweight="bold")
    axes[1].set_ylim(0, 250)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, frameon=False,
               bbox_to_anchor=(0.5, 1.09), fontsize=9)
    fig.suptitle(
        "2x Jetson AGX Thor, TP=2 — OpenAI API benchmark "
        "(128 output tokens, 10 rounds + warmup, idle)",
        fontsize=12, fontweight="bold", y=1.15,
    )
    save(fig, out_dir, "throughput-vs-concurrency")


def chart_latency(data, stats, out_dir: Path):
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.9), constrained_layout=True)

    for key, meta in RUNS.items():
        cs = sorted(data[key])
        ttft = [data[key][c]["ttft_ms"] for c in cs]
        p90 = [stats[key][c]["ttft_p90"] for c in cs]
        itl = [data[key][c]["itl_ms"] for c in cs]
        color, marker = meta["color"], meta["marker"]
        axes[0].plot(cs, ttft, marker=marker, color=color, linewidth=2.0,
                     markersize=7, label=meta["label"])
        axes[0].fill_between(cs, ttft, p90, color=color, alpha=0.13, linewidth=0)
        axes[1].plot(cs, itl, marker=marker, color=color, linewidth=2.0,
                     markersize=7, label=meta["label"])
        for x, y in zip(cs, ttft):
            dx, dy, ha = TTFT_OFFSETS.get((key, x), (0, -15, "center"))
            axes[0].annotate(f"{y:.0f} ms", (x, y), textcoords="offset points",
                             xytext=(dx, dy), ha=ha, fontsize=8, color=color)
        for x, y in zip(cs, itl):
            dx, dy, ha = ITL_OFFSETS.get((key, x), (0, 8, "center"))
            axes[1].annotate(f"{y:.1f} ms", (x, y), textcoords="offset points",
                             xytext=(dx, dy), ha=ha, fontsize=8, color=color)

    setup_axes(axes[0], ylabel="TTFT (ms)")
    axes[0].set_title("TTFT — line: mean, band: mean to p90",
                      fontsize=11, fontweight="bold")
    axes[0].set_yscale("log")
    axes[0].set_ylim(200, 10000)
    axes[0].set_yticks([300, 500, 1000, 2000, 5000, 8000])
    axes[0].set_yticklabels(["300", "500", "1000", "2000", "5000", "8000"])

    setup_axes(axes[1], ylabel="ITL (ms)")
    axes[1].set_title("Inter-token latency (mean)", fontsize=11, fontweight="bold")
    axes[1].set_ylim(0, 115)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, frameon=False,
               bbox_to_anchor=(0.5, 1.11), fontsize=8.5)
    fig.suptitle(
        "2x Jetson AGX Thor, TP=2 — latency vs concurrency (OpenAI API benchmark)",
        fontsize=12, fontweight="bold", y=1.18,
    )
    save(fig, out_dir, "latency-vs-concurrency")


def chart_glm_spec(out_dir: Path):
    """GLM-5.3-Flash C1 decode speed by speculative decoding setup.

    DFlash2 has two measurements under different conditions:
      * lab notes: fixed 123-token Turkish prompt, streaming, idle server
      * API benchmark: prompt set, 10-round mean, mean input 86 tokens
    """
    labels = [
        "No spec.\n(lab)",
        "MTP-3\n(lab)",
        "DFlash2 K=7\n(lab)",
        "DFlash2 K=7\n(API)",
    ]
    values = [6.87, 23.75, 29.5, 26.62]
    lo = [0.0, 0.65, 0.4, 0.0]
    hi = [0.0, 0.65, 0.4, 0.0]
    texts = ["6.87", "23.1–24.4", "29.1–29.9", "26.6"]
    colors = ["#9ca3af", "#f59e0b", "#16a34a", "#2563eb"]

    fig, ax = plt.subplots(figsize=(8.4, 4.9), constrained_layout=True)
    x = np.arange(len(labels))
    bars = ax.bar(x, values, width=0.58, color=colors, yerr=[lo, hi],
                  capsize=5, error_kw=dict(ecolor="#374151", lw=1.2))
    for xi, y, t in zip(x, values, texts):
        ax.annotate(t, (xi, y), textcoords="offset points", xytext=(0, 11 if hi[xi] else 7),
                    ha="center", fontsize=9, fontweight="bold", color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9)
    ax.set_ylabel("C1 output TPS (tokens/s)")
    ax.set_ylim(0, 38)
    ax.grid(True, axis="y", color=GRID, linewidth=0.7, alpha=0.8)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.set_title(
        "GLM-5.3-Flash — C1 speed by speculative decoding (2xThor, TP=2)",
        fontsize=11.5, fontweight="bold",
    )
    fig.text(
        0.5, -0.055,
        "Lab: fixed 123-token Turkish prompt, 128 output, streaming, idle server.  "
        "API benchmark: prompt set, 10-round mean, input ~86 tokens.",
        ha="center", fontsize=8, color=MUTED,
    )
    save(fig, out_dir, "glm-speculative-c1")


def chart_resources(out_dir: Path):
    fig, axes = plt.subplots(1, 2, figsize=(12.6, 4.4), constrained_layout=True)

    # --- per-node memory budget ---
    total = 122.8  # GiB visible to Linux/GPU on Thor
    names = ["DSV4-Flash-Vision\n(TP2 + DSpark)", "GLM-5.3-Flash\n(TP2 + DFlash2)"]
    weights = [79.37, 92.17]
    kv = [8.0, 9.88]
    headroom = [total - w - k for w, k in zip(weights, kv)]
    y = np.arange(len(names))
    axes[0].barh(y, weights, height=0.5, color="#2563eb", label="Model weights (GPU)")
    axes[0].barh(y, kv, left=weights, height=0.5, color="#f59e0b", label="KV cache")
    axes[0].barh(y, headroom, left=[w + k for w, k in zip(weights, kv)], height=0.5,
                 color="#e5e7eb", label="Remaining (OS, runtime, JIT, headroom)")
    for i, (w, k, h) in enumerate(zip(weights, kv, headroom)):
        axes[0].text(w / 2, i, f"{w:.1f} GiB", ha="center", va="center",
                     color="white", fontsize=9, fontweight="bold")
        axes[0].text(w + k / 2, i, f"{k:.1f}", ha="center", va="center",
                     color=INK, fontsize=8.5, fontweight="bold")
        axes[0].text(w + k + h / 2, i, f"{h:.1f} GiB", ha="center", va="center",
                     color=INK, fontsize=8.5)
    axes[0].axvline(total, color="#dc2626", linestyle="--", linewidth=1.2)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(names, fontsize=9)
    axes[0].set_xlim(0, 132)
    axes[0].set_ylim(-0.6, 1.6)
    axes[0].set_xlabel("GiB per node — dashed line: 122.8 GiB visible RAM (weights are per-rank)")
    axes[0].set_title("Per-node memory budget while serving", fontsize=11, fontweight="bold")
    axes[0].grid(True, axis="x", color=GRID, linewidth=0.7, alpha=0.8)
    axes[0].set_axisbelow(True)
    axes[0].legend(loc="lower center", bbox_to_anchor=(0.5, -0.38), ncol=2,
                   frameon=False, fontsize=8)

    # --- network headroom on mgbe0_0 ---
    net_labels = ["Link speed\n(25GbE)", "iperf3 single stream\n(measured)", "Live TP=2 traffic\n(4 concurrent, measured)"]
    net_vals = [25.0, 15.6, 0.6]
    net_colors = ["#cbd5e1", "#64748b", "#16a34a"]
    y2 = np.arange(len(net_labels))
    axes[1].barh(y2, net_vals, height=0.5, color=net_colors)
    for i, v in enumerate(net_vals):
        axes[1].text(v + 0.4, i, f"{v:g} Gbps" + (f"  ({v / 25 * 100:.1f}% of link)" if i == 2 else ""),
                     va="center", fontsize=9, fontweight="bold", color=INK)
    axes[1].set_yticks(y2)
    axes[1].set_yticklabels(net_labels, fontsize=9)
    axes[1].set_xlim(0, 31)
    axes[1].set_xlabel("Gbps on mgbe0_0")
    axes[1].set_title("TP=2 network usage is far below the link ceiling",
                      fontsize=11, fontweight="bold")
    axes[1].grid(True, axis="x", color=GRID, linewidth=0.7, alpha=0.8)
    axes[1].set_axisbelow(True)
    for spine in ("top", "right"):
        axes[0].spines[spine].set_visible(False)
        axes[1].spines[spine].set_visible(False)

    fig.suptitle("2x Jetson AGX Thor (122.8 GiB RAM / node, 4x25GbE) — capacity headroom",
                 fontsize=12, fontweight="bold", y=1.04)
    save(fig, out_dir, "memory-network-headroom")


def chart_topology(out_dir: Path):
    fig, ax = plt.subplots(figsize=(13.0, 6.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 62)
    ax.axis("off")

    ink = "#111827"
    muted = "#4b5563"
    edge = "#94a3b8"

    def node_box(x0, x1, title, sub, accent):
        ax.add_patch(FancyBboxPatch((x0, 10), x1 - x0, 42,
                                    boxstyle="round,pad=0.2,rounding_size=1.2",
                                    linewidth=1.6, edgecolor=accent,
                                    facecolor="#f8fafc", zorder=1))
        ax.text((x0 + x1) / 2, 49.4, title, ha="center", va="center",
                fontsize=11.5, fontweight="bold", color=ink)
        ax.text((x0 + x1) / 2, 46.6, sub, ha="center", va="center",
                fontsize=9, color=muted)
        # engine box
        ax.add_patch(FancyBboxPatch((x0 + 2.2, 16), (x1 - x0) - 4.4, 27,
                                    boxstyle="round,pad=0.15,rounding_size=0.8",
                                    linewidth=1.0, edgecolor=edge,
                                    facecolor="white", zorder=2))
        ax.text((x0 + x1) / 2, 39.6, "vLLM  (TP=2, mp, --nnodes 2)",
                ha="center", va="center", fontsize=9.6, fontweight="bold", color=ink)
        ax.text((x0 + x1) / 2, 35.8, "mgbe0_0  192.168.10.x", ha="center",
                va="center", fontsize=9, color=accent)

    node_box(3, 43, "Node 0 · .111  (rank 0)", "OpenAI API :8000  +  TP shard 0", "#2563eb")
    node_box(57, 97, "Node 1 · .110  (rank 1)", "TP shard 1  ·  --headless", "#16a34a")

    # API details inside node 0
    ax.text(23, 30.2, "/health  ·  /v1/models\n/v1/chat/completions",
            ha="center", va="center", fontsize=8.6, color=muted, linespacing=1.5)
    ax.text(23, 21.4, "Model: NFSv3 mount or\nlocal copy (per model)",
            ha="center", va="center", fontsize=8.4, color=muted, linespacing=1.4)
    ax.text(77, 30.2, "waits for rank 0\n(no API server)",
            ha="center", va="center", fontsize=8.6, color=muted, linespacing=1.5)
    ax.text(77, 21.4, "Model: local copy or\nNFSv3 server (DSV4)",
            ha="center", va="center", fontsize=8.4, color=muted, linespacing=1.4)

    # Data-plane links (between x=43 and x=57)
    def link(y, label, sub, color, lw):
        ax.add_patch(FancyArrowPatch((43.4, y), (56.6, y), arrowstyle="<|-|>",
                                     mutation_scale=13, linewidth=lw, color=color,
                                     zorder=3))
        ax.text(50, y + 1.3, label, ha="center", va="bottom",
                fontsize=8.6, fontweight="bold", color=color)
        if sub:
            ax.text(50, y - 1.4, sub, ha="center", va="top",
                    fontsize=7.8, color=muted)

    link(40.5, "mgbe0_0  ·  25 Gbps", "TP all-reduce + control\nmaster :29501 / :29679", "#dc2626", 2.6)
    link(29.0, "mgbe1_0", "", "#94a3b8", 1.0)
    link(24.0, "mgbe2_0", "", "#94a3b8", 1.0)
    link(19.0, "mgbe3_0", "", "#94a3b8", 1.0)
    ax.text(50, 7.6, "mgbe1–3: bulk copy only\n(rsync / NFS, up to ~69 Gbps total)",
            ha="center", va="center", fontsize=7.8, color=muted, linespacing=1.4)

    # Management plane (top)
    ax.add_patch(FancyBboxPatch((25, 55), 50, 5.0,
                                boxstyle="round,pad=0.15,rounding_size=0.8",
                                linewidth=1.0, edgecolor="#6b7280",
                                facecolor="#f3f4f6", zorder=2))
    ax.text(50, 57.5, "Management plane — Wi-Fi / LAN (192.168.1.0/24):  SSH · /health · benchmarks",
            ha="center", va="center", fontsize=9.2, color=ink)
    for x in (23, 77):
        ax.add_patch(FancyArrowPatch((x, 54.8), (x, 52.3), arrowstyle="-|>",
                                     mutation_scale=11, linewidth=1.1,
                                     color="#6b7280", linestyle=(0, (3, 3))))
    ax.plot([25, 5.5], [55.2, 52.2], color="#6b7280", linestyle=(0, (3, 3)), linewidth=1.1)
    ax.plot([75, 94.5], [55.2, 52.2], color="#6b7280", linestyle=(0, (3, 3)), linewidth=1.1)

    ax.text(50, 3.4,
            "All tensor-parallel traffic stays on mgbe0_0.  Live use: ~0.6 Gbps (~2.4% of the 25 Gbps link) at 4 concurrent requests.",
            ha="center", va="center", fontsize=8.8, color=ink, style="italic")
    ax.text(50, 0.6,
            "Addresses shown are the lab plan (Appendix A); substitute your own variables.",
            ha="center", va="center", fontsize=8, color=muted)

    fig.suptitle("2x Jetson AGX Thor — TP=2 data plane vs management plane",
                 fontsize=13, fontweight="bold", y=0.98)
    save(fig, out_dir, "topology")


# --------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--out-dir", type=Path, default=OUT)
    args = parser.parse_args()

    data, stats = {}, {}
    for key, meta in RUNS.items():
        folder = args.raw_dir / meta["folder"]
        data[key] = load_run(folder)
        stats[key] = load_table(folder)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    chart_throughput(data, args.out_dir)
    chart_latency(data, stats, args.out_dir)
    chart_glm_spec(args.out_dir)
    chart_resources(args.out_dir)
    chart_topology(args.out_dir)

    print(f"{'model':8s} {'c':>3s} {'TTFT':>8s} {'p90':>8s} {'ITL':>7s} {'TPS':>7s} {'decode':>7s} {'aggTPS':>8s} {'aggRPS':>7s} {'inTok':>6s}")
    for key in RUNS:
        for c in sorted(data[key]):
            d = data[key][c]
            s = stats[key][c]
            print(f"{key:8s} {c:3d} {d['ttft_ms']:8.1f} {s['ttft_p90']:8.1f} {d['itl_ms']:7.2f} "
                  f"{d['tps']:7.2f} {d['decode_tps']:7.2f} {d['agg_tps']:8.2f} {d['agg_rps']:7.3f} {d['prompt_mean']:6.1f}")


if __name__ == "__main__":
    main()
