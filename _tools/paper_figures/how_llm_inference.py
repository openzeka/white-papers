"""Illustrative figures for papers/how-llm-inference-works.md.

Every figure is a theoretical illustration: curves come
from the equations in the paper with round, made-up constants, and the axes
carry no measured values. Run:

    python3 _tools/paper_figures/how_llm_inference.py

(needs matplotlib) and the SVGs are written to
papers/how-llm-inference-works/images/.
"""
import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "papers",
                   "how-llm-inference-works", "images")

C1, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647"
INK, INK2, GRID, GREY = "#191919", "#666666", "#e6e6e6", "#9a9a9a"

plt.rcParams.update({
    "svg.fonttype": "none",
    "font.family": "sans-serif",
    "font.sans-serif": ["Inter", "Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 10.5,
    "axes.edgecolor": "#b0b0b0",
    "axes.labelcolor": INK2,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.titlecolor": INK,
    "axes.titlelocation": "left",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "lines.linewidth": 2.2,
    "lines.solid_capstyle": "round",
    "svg.hashsalt": "oz-how-llm",
})


def bare(ax, xlabel, ylabel):
    """Axes without tick values: these figures show shapes, not numbers."""
    ax.set_xticks([])
    ax.set_yticks([])
    ax.minorticks_off()
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)


def note(ax, x, y, text, color=INK2, **kw):
    kw.setdefault("fontsize", 9.5)
    ax.annotate(text, (x, y), color=color, **kw)


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, format="svg", bbox_inches="tight", metadata={"Date": None})
    plt.close(fig)
    standalone_svg(path)
    print("wrote", name)


_PRESENTATION = ("fill", "fill-opacity", "stroke", "stroke-width", "stroke-opacity", "stroke-dasharray",
                 "stroke-dashoffset", "stroke-linecap", "stroke-linejoin", "opacity", "font-family",
                 "font-size", "font-weight", "font-style", "text-anchor")


def standalone_svg(path):
    """Copy each element's style declarations into presentation attributes.

    Matplotlib writes colours and fonts only inside style="..."; viewers and
    sanitisers that drop style attributes (some RSS readers, converters) then show
    black shapes and unstyled or missing text. Presentation attributes are the
    fallback: where style survives it still wins, so the look does not change.
    Idempotent."""
    import re
    s = open(path, encoding="utf-8").read()

    def fix(m):
        tag, attrs = m.group(1), m.group(2)
        st = re.search(r'\sstyle="([^"]*)"', attrs)
        if not st:
            return m.group(0)
        add = []
        for decl in st.group(1).split(";"):
            if ":" not in decl:
                continue
            k, v = (p.strip() for p in decl.split(":", 1))
            if k in _PRESENTATION and not re.search(r'\s%s="' % re.escape(k), attrs):
                v = v.replace('"', "'")
                if k == "font-size" and v.endswith("px"):
                    v = v[:-2]
                add.append(f'{k}="{v}"')
        return f"<{tag}{attrs}{' ' + ' '.join(add) if add else ''}" if add else m.group(0)

    s = re.sub(r"<([a-zA-Z]+)((?:\s[^<>]*?)?)(?=\s*/?>)", fix, s)
    s = re.sub(r"<svg\b(?![^>]*font-family)", "<svg font-family=\"'Inter', 'Helvetica', 'Arial', "
               "'DejaVu Sans', sans-serif\"", s, count=1)
    open(path, "w", encoding="utf-8").write(s)


# ---------------------------------------------------------------- 1. timeline
def fig_request_timeline():
    fig, ax = plt.subplots(figsize=(8.6, 2.9))
    ax.set_xlim(0, 110)
    ax.set_ylim(0, 10)
    ax.axis("off")

    def row(y, label, prefill_len, itl, n=11):
        ax.text(0, y + 0.5, label, ha="left", va="center", color=INK, fontsize=10)
        x0 = 17
        ax.add_patch(plt.Rectangle((x0, y), 1.5, 1, color=GREY, lw=0))
        ax.add_patch(plt.Rectangle((x0 + 1.5, y), prefill_len, 1, color=C1, lw=0))
        ax.text(x0 + 1.5 + prefill_len / 2, y + 0.5, "prefill", color="white",
                ha="center", va="center", fontsize=9.5, fontweight="bold")
        x = x0 + 1.5 + prefill_len
        ticks = []
        for i in range(n):
            ax.add_patch(plt.Rectangle((x + 0.3, y), itl - 0.6, 1, color=C2, lw=0))
            ticks.append(x)
            x += itl
        return x0, x0 + 1.5 + prefill_len, ticks, x

    a0, a1, at, aend = row(6.2, "Short prompt", 6, 4.2)
    b0, b1, bt, bend = row(1.6, "Long prompt", 34, 4.6)

    def bracket(x0, x1, y, text, above=True):
        dy = 0.35 if above else -0.35
        ax.plot([x0, x0, x1, x1], [y, y + dy, y + dy, y], color=INK2, lw=1)
        ax.text((x0 + x1) / 2, y + dy + (0.25 if above else -0.25), text,
                ha="center", va="bottom" if above else "top", color=INK, fontsize=9.5)

    bracket(a0, at[0], 7.45, "TTFT")
    bracket(at[3], at[4], 7.45, "ITL")
    bracket(b0, bt[0], 2.85, "TTFT")
    bracket(bt[3], bt[4], 2.85, "ITL")
    ax.text(aend + 1, 6.7, "each token\none step", color=INK2, fontsize=9, va="center")
    ax.text(17, 0.55, "queue", color=INK2, fontsize=8.5)
    ax.text(100, 9.6, "TPS = 1 / ITL     whole answer = TTFT + (tokens − 1) × ITL",
            ha="right", color=INK, fontsize=10)
    save(fig, "request-timeline.svg")


# ---------------------------------------------------------------- 2. roofline
def fig_roofline():
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    x = np.logspace(-0.3, 4.3, 400)
    bw, peak = 1.0, 600.0
    ax.loglog(x, np.minimum(peak, bw * x), color=C1, label="device")
    ax.loglog(x, np.minimum(2 * peak, bw * x), color=C1, ls=(0, (4, 3)), lw=1.6,
              label="same bandwidth, twice the compute")
    ridge = peak / bw
    ax.axvspan(x[0], ridge, color=C1, alpha=0.06, lw=0)
    ax.axvspan(ridge, x[-1], color=C2, alpha=0.06, lw=0)
    ax.axvline(ridge, color=INK2, lw=1, ls=":")
    ax.axvline(2 * ridge, color=INK2, lw=1, ls=":")
    note(ax, ridge * 0.93, 3.0, "ridge point\n= peak FLOP/s ÷ bandwidth", ha="right")
    note(ax, 2 * ridge * 1.07, 3.0, "ridge of the\nfaster device", ha="left")
    ax.text(1.0, 2200, "memory-bound\nonly more bandwidth or\nfewer bytes help", color=C1,
            fontsize=10, va="top")
    ax.text(16000, 60, "compute-bound\nonly more FLOP/s or\nless arithmetic help",
            color=C2, fontsize=10, va="top", ha="right")
    pts = [(2, "decode, 1 user"), (16, "decode, 8 users"), (128, "decode, 64 users"),
           (2500, "prefill, a chunk of\nthousands of tokens")]
    for xi, lab in pts:
        yi = min(peak, bw * xi)
        ax.plot([xi], [yi], "o", ms=8, color=INK, mec="white", mew=2, zorder=5)
        if xi < ridge:
            note(ax, xi * 1.15, yi * 0.62, lab, ha="left", va="top", color=INK)
        else:
            note(ax, xi, yi * 0.72, lab, ha="center", va="top", color=INK)
    note(ax, 1.25, 1.9, "slope = bandwidth", rotation=33, color=C1)
    ax.set_xlim(x[0], x[-1])
    ax.set_ylim(0.8, 3000)
    bare(ax, "arithmetic intensity: FLOPs per byte read from memory (log)",
         "achieved FLOP/s (log)")
    ax.legend(frameon=False, loc="upper left", fontsize=9.5, bbox_to_anchor=(0.0, 0.8))
    save(fig, "roofline-ridge.svg")


# ---------------------------------------------------------------- 3. TTFT regions
def fig_ttft_regions():
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    n = np.logspace(math.log10(48), math.log10(160000), 500)
    fixed, read = 0.6, 1.0
    n1, n2 = 600.0, 24000.0
    a = read / n1
    b = a / n2

    def soft(u, v, p=5):
        return (u ** p + v ** p) ** (1 / p)

    full = fixed + soft(read, a * n) + b * n * n
    lin = fixed + soft(read, a * n)
    ax.loglog(n, full, color=C1, label="full attention")
    ax.loglog(n, lin, color=C3, ls=(0, (5, 3)), lw=1.8,
              label="sliding-window or linear attention")
    ax.loglog(n, lin + 0.03 * b * n * n, color=C4, ls=":", lw=1.8,
              label="sparse attention: smaller quadratic index term")
    for v in (n1, n2):
        ax.axvline(v, color=INK2, lw=1, ls=":")
    ymin, ymax = 0.9, 2500
    ax.set_ylim(ymin, ymax)
    ax.set_xlim(n[0], n[-1])
    ax.text(150, 250, "① flat\nfixed costs +\none weight read", ha="center", color=INK, fontsize=10)
    ax.text(3800, 250, "② linear\nmatrix multiplies:\ndouble the prompt,\ndouble the TTFT",
            ha="center", color=INK, fontsize=10)
    ax.text(60000, 250, "③ quadratic\nattention", ha="center", color=INK, fontsize=10)
    note(ax, n1 * 1.08, 1.05, "compute = one weight read\nbytes per weight × peak ÷ (2 × bandwidth)",
         fontsize=8.8)
    note(ax, n2 * 1.08, 4.0, "attention = matrix multiplies\n≈ active params ÷ attention width",
         fontsize=8.8)
    x128 = 128
    y128 = fixed + soft(read, a * x128) + b * x128 * x128
    ax.plot([x128], [y128], "o", ms=9, color=INK, mec="white", mew=2, zorder=6)
    note(ax, x128 * 1.15, y128 * 1.5, "128-token example\nin this illustration", color=INK)
    xs = np.array([2500, 8000])
    ax.loglog(xs, 0.0009 * xs, color=GREY, lw=1)
    note(ax, 8400, 0.0009 * 8000 * 0.8, "slope 1", fontsize=8.5)
    xs2 = np.array([50000, 120000])
    ax.loglog(xs2, 1.0e-8 * xs2 ** 2, color=GREY, lw=1)
    note(ax, 125000, 1.0e-8 * 120000 ** 2 * 0.7, "slope 2", fontsize=8.5, ha="left")
    bare(ax, "prompt length (log)", "TTFT (log)")
    ax.legend(frameon=False, loc="center left", fontsize=9.5)
    save(fig, "ttft-three-regions.svg")


# ---------------------------------------------------------------- 4. decode vs context
def fig_decode_context():
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(9.6, 4.2), gridspec_kw={"wspace": 0.28})
    ctx = np.linspace(0, 128, 300)
    floor, net, weights = 0.15, 0.25, 1.0
    kv = ctx * 1.0 / 48
    layers = [(floor, "#c9c9c9", "step floor"), (net, GREY, "network (TP)"),
              (weights, C1, "weight read")]
    base = np.zeros_like(ctx)
    for val, col, lab in layers:
        ax.fill_between(ctx, base, base + val, color=col, lw=0, label=lab)
        base = base + val
    ax.fill_between(ctx, base, base + kv, color=C2, lw=0, label="KV-cache read")
    xc = 48 * weights
    ax.axvline(xc, color=INK2, lw=1, ls=":")
    note(ax, xc + 3, 4.8, va="top", text="KV read = weight read\ncontext = weight bytes ÷\n(users × KV bytes per token)",
         fontsize=8.8)
    ax.set_xlim(0, 128)
    ax.set_ylim(0, 5.0)
    bare(ax, "context per user", "time of one decode step")
    ax.set_title("a. One decode step, full attention", pad=8)
    ax.legend(frameon=False, loc="upper left", fontsize=8.8)

    c = np.linspace(0, 128, 300)
    designs = [
        (c * 1.0, C1, "full attention: the whole cache", "-"),
        (c * 0.28, C4, "compressed latent: smaller per token", "-"),
        (0.25 + c * 0.04, C3, "sparse: a light index + fixed top-k", "-"),
        (np.minimum(c, 8) * 1.0, C2, "sliding window: stops at the window", "-"),
        (np.full_like(c, 3.0), GREY, "linear / state-space: fixed state", "--"),
    ]
    for y, col, lab, ls in designs:
        bx.plot(c, y, color=col, ls=ls, label=lab)
    bx.set_xlim(0, 128)
    bx.set_ylim(0, 140)
    bare(bx, "context per user", "KV bytes a step reads")
    bx.set_title("b. What a step reads, by attention design", pad=8)
    bx.legend(frameon=False, loc="upper left", fontsize=8.6)
    save(fig, "decode-vs-context.svg")


# ---------------------------------------------------------------- 5. expert union
def fig_expert_union():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    t = np.logspace(0, math.log10(512), 300)
    for (E, k, col) in [(512, 10, C2), (256, 8, C1), (64, 8, C3)]:
        share = 1 - (1 - k / E) ** t
        ax.semilogx(t, share * 100, color=col,
                    label=f"{E} experts, {k} per token")
    ax.axhline(100, color=INK2, lw=1.2, ls="--")
    note(ax, 1.05, 101.5, "dense model: every weight, every step", fontsize=9)
    for n in (1, 8, 32, 64):
        s = (1 - (1 - 8 / 256) ** n) * 100
        ax.plot([n], [s], "o", ms=8, color=C1, mec="white", mew=2, zorder=5)
        note(ax, n * 1.12, s - 6, f"{n} token{'s' if n > 1 else ''}: {s:.0f}%", color=INK, fontsize=9)
    ax.set_xlim(1, 512)
    ax.set_ylim(0, 108)
    ax.set_xticks([1, 2, 4, 8, 16, 32, 64, 128, 256, 512])
    ax.set_xticklabels(["1", "2", "4", "8", "16", "32", "64", "128", "256", "512"])
    ax.minorticks_off()
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("tokens processed in one step (users × drafted positions)")
    ax.set_ylabel("share of experts the step reads")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.legend(frameon=False, loc="lower right", fontsize=9.5)
    save(fig, "expert-union.svg")


# ---------------------------------------------------------------- 6. batching
def union(n, E=256, k=8):
    return E * (1 - (1 - k / E) ** n)


def fig_batching():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    u = np.logspace(0, math.log10(512), 300)
    floor = 0.08
    dense_w = 1.0
    dense_c = u * 2 * 1.0 / 260          # compute time rises past the ridge
    dense = floor + np.maximum(dense_w, dense_c)
    shared, expert_bytes = 0.04, 1.25 / 256
    moe_w = shared + union(u) * expert_bytes
    moe_c = u * 2 * 0.11 / 260
    moe = floor + np.maximum(moe_w, moe_c)
    ax.loglog(u, dense, color=C1, label="dense model")
    ax.loglog(u, moe, color=C2, label="mixture of experts, more total weights, few active")
    ax.set_xlim(1, 512)
    ax.set_ylim(0.08, 4)
    note(ax, 1.1, 0.23, "one user: the MoE reads\nonly its active experts", color=INK)
    note(ax, 40, 1.55, "union saturates:\nthe MoE reads all its experts", color=INK)
    note(ax, 150, 0.62, "past the ridge:\ncompute takes over", color=INK, ha="center")
    note(ax, 1.1, 1.18, "weights read once per step, shared by all users", color=INK2, fontsize=9)
    bare(ax, "users decoding together (log)", "time between tokens, per user (log)")
    ax.legend(frameon=False, loc="lower right", fontsize=9.5)
    save(fig, "batching-dense-vs-moe.svg")


# ---------------------------------------------------------------- 7. tensor parallelism
def fig_tensor_parallel():
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(9.6, 4.0), gridspec_kw={"wspace": 0.28})
    n = np.array([1, 2, 4, 8])
    floor, read = 0.1, 1.0
    eth = floor + read / n + 0.05 * (n - 1)
    nvl = floor + read / n + 0.02 * (n > 1)
    ax.plot(n, eth, "-o", color=C2, ms=7, mec="white", mew=1.5, label="ring over Ethernet")
    ax.plot(n, nvl, "-o", color=C1, ms=7, mec="white", mew=1.5, label="one-shot inside an NVLink box")
    ax.plot(n, floor + read / n, color=GREY, ls="--", lw=1.4, label="weight read alone (÷ TP)")
    ax.set_xscale("log", base=2)
    ax.set_xticks(n)
    ax.set_xticklabels(["1", "2", "4", "8"])
    ax.minorticks_off()
    ax.set_yticks([])
    ax.set_xlabel("TP size")
    ax.set_ylabel("time between tokens, one user")
    ax.set_title("a. Decode: latency is paid every layer", pad=8)
    ax.legend(frameon=False, fontsize=8.8, loc="upper right")
    ax.set_ylim(0, 1.25)

    pre = 1.0 / n
    exposed = 1.0 / n + 0.3 * 2 * (n - 1) / n + 0.03 * (n - 1)
    bx.plot(n, pre, "-o", color=C1, ms=7, mec="white", mew=1.5, label="traffic hidden under compute")
    bx.plot(n, exposed, "-o", color=C2, ms=7, mec="white", mew=1.5, label="traffic exposed")
    bx.set_xscale("log", base=2)
    bx.set_xticks(n)
    bx.set_xticklabels(["1", "2", "4", "8"])
    bx.minorticks_off()
    bx.set_yticks([])
    bx.set_xlabel("TP size")
    bx.set_ylabel("TTFT of a long prompt")
    bx.set_title("b. Long-prompt prefill: compute divides", pad=8)
    bx.legend(frameon=False, fontsize=8.8, loc="upper right")
    bx.set_ylim(0, 1.15)
    save(fig, "tensor-parallel.svg")


# ---------------------------------------------------------------- 8. speculation
def fig_spec_speedup():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    u = np.logspace(0, math.log10(128), 200)
    k, tps = 7, 3.2
    floor = 0.08

    def dense_step(tokens):
        return floor + np.maximum(1.0, tokens * 2 / 300)

    def moe_step(tokens):
        return floor + np.maximum(0.04 + union(tokens) * 1.25 / 256, tokens * 0.22 / 300)

    draft = 0.06
    dense = tps * dense_step(u) / (dense_step(u * (k + 1)) + draft)
    moe = 2.4 * moe_step(u) / (moe_step(u * (k + 1)) + draft * 0.4)
    ax.semilogx(u, dense, color=C1, label="dense model")
    ax.semilogx(u, moe, color=C2, label="mixture of experts")
    ax.axhline(1, color=INK2, lw=1.2, ls="--")
    note(ax, 70, 1.05, "no gain", fontsize=9)
    note(ax, 1.1, 3.3, "verify step ≈ one normal step:\nspeed-up ≈ tokens emitted per step", color=INK)
    note(ax, 1.1, 1.62, "drafted tokens widen the expert union:\nthe verify step reads several times more", color=INK)
    note(ax, 7.2, 2.2, "drafts push the dense\nstep past the ridge", color=INK)
    note(ax, 125, 2.62, "all experts read anyway:\nverifying is cheap again", color=INK, ha="right")
    ax.set_xlim(1, 128)
    ax.set_ylim(0, 3.9)
    bare(ax, "users decoding together (log)", "decode speed-up from speculation")
    ax.legend(frameon=False, loc="upper right", fontsize=9.5)
    save(fig, "spec-speedup-theory.svg")


# ---------------------------------------------------------------- 9. spec vs length
def fig_spec_length():
    fig, ax = plt.subplots(figsize=(8.2, 4.0))
    n = np.logspace(math.log10(128), math.log10(65536), 300)
    r1k = 1.3
    acc = np.interp(np.log2(n), np.log2([1024, 4096, 16384, 32768, 65536]),
                    [1.0, 0.99, 0.96, 0.95, 0.94])
    w = np.clip(np.log(n / 128) / np.log(8), 0, 1)
    slow = np.where(n < 1024, r1k ** w, r1k / acc)
    kv_plain = 1 + 0.06 * (n - 128) / 65536
    kv_spec = 0.02 * (n - 128) / 65536
    ax.semilogx(n, 1 / (slow + kv_spec), color=C2, label="speculative decoding")
    ax.semilogx(n, 1 / kv_plain, color=C1, label="plain decode: only the KV reads grow")
    ax.axvline(1024, color=INK2, lw=1, ls=":")
    ax.plot([128], [1], "o", ms=9, color=INK, mec="white", mew=2, zorder=5)
    note(ax, 140, 1.025, "the row's 128-token measurement", color=INK)
    note(ax, 1100, 0.66, "illustrative ratio at ~1K tokens", color=INK)
    note(ax, 2600, 0.80, "then residual cycle cost grows with length", color=INK)
    ax.set_xlim(110, 70000)
    ax.set_ylim(0.6, 1.1)
    ax.set_xticks([128, 1024, 4096, 16384, 65536])
    ax.set_xticklabels(["128", "1K", "4K", "16K", "64K"])
    ax.minorticks_off()
    ax.set_yticks([])
    ax.set_xlabel("prompt length (log)")
    ax.set_ylabel("decode speed, relative to 128 tokens")
    ax.legend(frameon=False, loc="lower left", fontsize=9.5)
    save(fig, "spec-vs-length.svg")


# ---------------------------------------------------------------- 10. anchor
def fig_anchor():
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    n = np.logspace(math.log10(128), math.log10(65536), 300)
    a = 1 / 600.0
    model = (1.0 ** 5 + (a * n) ** 5) ** 0.2 + (a / 30000) * n * n
    anchor = 2.6
    m128 = model[0]
    est = anchor + model - m128
    ax.loglog(n, model, color=GREY, ls="--", lw=1.6, label="physics alone: datasheet × fitted efficiencies")
    ax.fill_between(n, est * 0.85, est * 1.35, color=C1, alpha=0.14, lw=0,
                    label="illustrative uncertainty range")
    ax.loglog(n, est, color=C1, label="estimate = anchor + change the physics predicts")
    ax.plot([128], [anchor], "o", ms=10, color=INK, mec="white", mew=2, zorder=6)
    note(ax, 150, anchor * 1.75, "anchor: the Explorer's measured 128-token value\n"
         "carries overhead, weight read, network latency, engine", color=INK)
    ax.annotate("", (128, m128), (128, anchor),
                arrowprops=dict(arrowstyle="<->", color=INK2, lw=1))
    note(ax, 150, 1.25, "fixed costs: measured, not modelled", fontsize=9)
    note(ax, 9000, 3.0, "at long prompts the modelled\nincrease dominates", color=INK, ha="left")
    ax.set_xlim(110, 70000)
    ax.set_ylim(0.8, 300)
    ax.set_xticks([128, 1024, 4096, 16384, 65536])
    ax.set_xticklabels(["128", "1K", "4K", "16K", "64K"])
    ax.minorticks_off()
    ax.set_yticks([])
    ax.set_xlabel("prompt length (log)")
    ax.set_ylabel("TTFT (log)")
    ax.legend(frameon=False, loc="upper left", fontsize=9.2, bbox_to_anchor=(0.0, 0.82))
    save(fig, "anchor-estimate.svg")


# ---------------------------------------------------------------- 10b. the estimator's flow
def fig_estimator_flow():
    fig, ax = plt.subplots(figsize=(10.6, 5.0))
    ax.set_xlim(0, 106)
    ax.set_ylim(0, 50)
    ax.axis("off")

    def box(x, y, w, h, title, body, edge, face="white"):
        ax.add_patch(plt.matplotlib.patches.FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.1",
                                                            facecolor=face, edgecolor=edge, lw=1.5))
        ax.text(x + w / 2, y + h - 2.5, title, ha="center", va="center", fontsize=9.8, fontweight="bold", color=INK)
        ax.text(x + w / 2, y + (h - 4) / 2, body, ha="center", va="center", fontsize=8.5, color=INK2, linespacing=1.45)

    def arrow(a, b):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.3, shrinkA=0, shrinkB=0))

    box(1, 35, 22, 13, "Measured row", "128-token TTFT and TPS\nof this configuration,\none user", C1, "#eef5fd")
    box(1, 18.5, 22, 13, "Model files", "layer shapes, experts,\ncache geometry,\ncheckpoint size", GREY)
    box(1, 2, 22, 13, "Datasheet", "peak per number format,\nmemory and link bandwidth", GREY)
    box(28, 17.5, 23.5, 15, "Does the model apply?", "Not with host offload,\nexpert parallelism or an\nunreadable layout: then no\nestimate, only the reason", C5)
    box(56, 33, 23, 15, "Added prefill time", "projections + attention\n+ weight sweeps\n+ communication,\nat N minus at 128", C2)
    box(56, 2, 23, 15, "Added time per token", "cache read at N\nminus at the anchor;\nspeculative rows also a\nmeasured workload ratio", C3)
    box(84, 33, 21, 15, "TTFT(N)", "measured TTFT\n+ added prefill time,\nwith its error range", C1, "#eef5fd")
    box(84, 2, 21, 15, "TPS(N)", "1 ÷ (measured time\nper token + added time),\nwith its error range", C1, "#eef5fd")
    box(56, 19.2, 23, 11.6, "Fitted on DGX Spark", "seven effective efficiencies,\nspeculative ratios", C4)
    arrow((23, 41.5), (33, 32.7)); arrow((23, 25), (27.8, 25)); arrow((23, 8.5), (33, 17.3))
    arrow((51.5, 29), (55.8, 35)); arrow((51.5, 21), (55.8, 15))
    arrow((67.5, 30.9), (67.5, 32.8)); arrow((67.5, 19.1), (67.5, 17.2))
    arrow((79, 40.5), (83.8, 40.5)); arrow((79, 9.5), (83.8, 9.5))
    save(fig, "estimator-flow.svg")


# ---------------------------------------------------------------- 11. load
def fig_load():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    u = np.arange(1, 17)
    cap = 10
    short = 0.3 + 0.03 * (u - 1)
    long_ = 2.0 * (u + 1) / 2
    req_short, req_long = 6.0, 14.0
    short = short + np.where(u > cap, (u / cap - 1) * req_short * 1.6, 0)
    long_ = long_ + np.where(u > cap, (u / cap - 1) * req_long * 1.6, 0)
    ax.plot(u, long_, "-o", color=C2, ms=6, mec="white", mew=1.5,
            label="long prompts: each prefill waits for the ones ahead")
    ax.plot(u, short, "-o", color=C1, ms=6, mec="white", mew=1.5,
            label="short prompts: prefill is cheap, TTFT stays low")
    ax.axvline(cap + 0.5, color=INK2, lw=1, ls=":")
    note(ax, cap + 0.8, 5.5, "every slot taken:\nnew users queue for a\nwhole request", color=INK)
    note(ax, 3.2, 8.5, "prefill-bound", color=C2, fontsize=10)
    ax.set_xlim(0.5, 16.5)
    ax.set_ylim(0, 28)
    bare(ax, "users arriving together", "mean TTFT")
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    save(fig, "load-ttft.svg")


# ---------------------------------------------------------------- 12. capacity
def fig_capacity():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    c = np.logspace(math.log10(1024), math.log10(131072), 300)
    mem = 1.2e6 / c
    speed = 120 / (1 + c / 60000)
    served = np.minimum(mem, speed)
    ax.loglog(c, mem, color=C1, ls="--", lw=1.6, label="memory limit: sessions whose KV cache fits")
    ax.loglog(c, speed, color=C2, ls="--", lw=1.6, label="speed limit: users at the TPS target")
    ax.loglog(c, served, color=INK, lw=2.6, label="users served = the smaller one")
    ax.fill_between(c, 1, served, color=GREY, alpha=0.12, lw=0)
    xc = c[np.argmin(np.abs(mem - speed))]
    ax.axvline(xc, color=INK2, lw=1, ls=":")
    note(ax, 1200, 160, "speed binds", color=C2, fontsize=10)
    note(ax, xc * 1.15, 160, "memory binds", color=C1, fontsize=10)
    ax.set_xlim(1024, 131072)
    ax.set_ylim(8, 400)
    bare(ax, "context per user (log)", "users (log)")
    ax.legend(frameon=False, loc="lower left", fontsize=9.5)
    save(fig, "capacity-two-limits.svg")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in [fig_request_timeline, fig_roofline, fig_ttft_regions, fig_decode_context,
              fig_expert_union, fig_batching, fig_tensor_parallel, fig_spec_speedup,
              fig_spec_length, fig_anchor, fig_estimator_flow, fig_load, fig_capacity]:
        f()
