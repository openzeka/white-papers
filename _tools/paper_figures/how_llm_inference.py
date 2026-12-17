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


def callout(ax, xy, label, text_at, ha="left", color=INK, size=9.5):
    ax.annotate(label, xy, xytext=text_at, ha=ha, va="center", color=color,
                fontsize=size, linespacing=1.25,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=.9, shrinkB=4, shrinkA=3))


def dot(ax, x, y, color=INK, size=7):
    ax.plot(x, y, "o", ms=size, color=color, mec="white", mew=1.3, zorder=5)


def scale(ax, xt, yt, xlabel, ylabel, labels=None):
    ax.set_xticks(xt, labels if labels else [f"{x:,}" for x in xt])
    ax.set_yticks(yt, [f"{y:,}" for y in yt])
    ax.minorticks_off()
    ax.tick_params(length=3, labelsize=9.5)
    ax.set_xlabel(xlabel, labelpad=6)
    ax.set_ylabel(ylabel, labelpad=6)
    ax.grid(axis="y", color=GRID, lw=.55)
    ax.set_axisbelow(True)


# ---------------------------------------------------------------- 1. timeline
def fig_request_timeline():
    fig, ax = plt.subplots(figsize=(8.6, 2.9))
    ax.set(xlim=(0, 110), ylim=(0, 10))
    ax.axis("off")

    def bracket(left, right, y, text):
        ax.plot([left, left, right, right], [y, y + .3, y + .3, y], color=INK2, lw=1)
        ax.text((left + right) / 2, y + .55, text, ha="center", color=INK, fontsize=9.5)

    def row(y, label, prefill, itl):
        start, queue = 18, 3
        end = start + queue + prefill
        ax.text(0, y + .5, label, va="center", color=INK, fontsize=10)
        ax.add_patch(plt.Rectangle((start, y), queue, 1, color=GREY, lw=0))
        ax.add_patch(plt.Rectangle((start + queue, y), prefill, 1, color=C1, lw=0))
        ax.text(end - prefill / 2, y + .5, "prefill", color="white", ha="center",
                va="center", fontsize=9.5, fontweight="bold")
        for i in range(11):
            ax.add_patch(plt.Rectangle((end + i * itl + .25, y), itl - .5, 1, color=C2, lw=0))
        ax.plot([end, end], [y - .25, y + 1.05], color=INK, lw=1.1)
        ax.text(end, y - .4, "token 1", ha="center", va="top", color=INK, fontsize=9.5)
        bracket(start, end, y + 1.25, "TTFT")
        bracket(end + 3 * itl, end + 4 * itl, y + 1.25, "ITL")

    row(7, "Short prompt", 12, 4.2)
    row(3.1, "Long prompt", 36, 4.6)
    ax.text(0, 9.35, "Plain decode", color=INK, weight="bold")
    ax.text(109, 9.85, "TPS = 1 ÷ ITL\nAnswer time = TTFT + (tokens − 1) × ITL",
            ha="right", va="top", linespacing=1.35, color=INK, fontsize=9.5)
    ax.text(19.5, 2.7, "queue", ha="center", va="top", color=INK2, fontsize=9.5)
    ax.text(18, .55, "elapsed time", va="center", color=INK2, fontsize=9.5)
    ax.annotate("", (108, .55), (34, .55), arrowprops=dict(arrowstyle="->", color=INK2))
    save(fig, "request-timeline.svg")


# ---------------------------------------------------------------- 2. anchor
def fig_anchor():
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    # Include the last token of each sweep and the first token of the next.
    cuts = np.arange(8192, 65536, 8192)
    n = np.unique(np.r_[np.geomspace(128, 65536, 600), 1024, cuts, cuts + 1])
    a, read, anchor = 1 / 600, 1., 2.6
    model = a * n + (a / 30000) * n ** 2 + read * np.ceil(n / 8192)
    est = anchor + (model - model[0])
    lo, hi = .55, 1.75
    ax.loglog(n, model, color=GREY, ls="--", lw=1.7, label="Modelled prefill on one device")
    ax.loglog(n, est, color=C1, label="Measured anchor + change in modelled prefill")
    ax.fill_between(n, np.maximum(anchor, lo * est), hi * est, where=n >= 1024,
                    color=C1, alpha=.14, lw=0, label="Dense v1.1 range from 1K, floored at the anchor")
    ax.annotate("", (128, model[0]), (128, anchor),
                arrowprops=dict(arrowstyle="<->", color=INK2, lw=1.1, shrinkA=4, shrinkB=0))
    dot(ax, 128, anchor, size=8)
    callout(ax, (128, anchor), "Measured TTFT at 128 tokens", (158, 10))
    mid = math.sqrt(anchor * model[0])
    ax.plot([123, 110, 110, 124], [mid, mid, .62, .62], lw=.9, color=INK2)
    ax.text(128, .62, "Measured anchor − model at 128", color=INK, fontsize=9.5, va="center")
    callout(ax, (16384, est[n == 16384][0]), "The offset stays constant\nin relative time units", (50000, 7), "right")
    ax.set(xlim=(98, 76000), ylim=(.43, hi * est.max() * 1.2))
    scale(ax, [128, 1024, 4096, 16384, 65536], [1, 3, 10, 30, 100, 300],
          "prompt tokens (log)", "TTFT in relative time units (log)", ["128", "1K", "4K", "16K", "64K"])
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    save(fig, "anchor-estimate.svg")


# ---------------------------------------------------------------- 3. roofline
def fig_roofline():
    fig, ax = plt.subplots(figsize=(8.2, 4.4))
    bw, peak = 1., 600.
    ridge = peak / bw
    x = np.array([1, ridge, 2 * ridge, 20000])
    ax.loglog(x, np.minimum(peak, bw * x), color=C1, label="Base device")
    ax.loglog(x, np.minimum(2 * peak, bw * x), color=C1, ls=(0, (4, 3)), lw=1.7,
              label="Same bandwidth, twice the compute")
    for v in [ridge, 2 * ridge]:
        ax.axvline(v, color=INK2, lw=1, ls=":", zorder=1)
    for xi, label in [(2, "1 user"), (16, "8 users"), (128, "64 users")]:
        dot(ax, xi, bw * xi)
        ax.text(xi * 1.17, xi * .7, "Decode\n" + label, va="top", color=INK, fontsize=9.5)
    dot(ax, 4096, peak)
    callout(ax, (4096, peak), "Prefill\n2,048 tokens", (5000, 125), "center")
    ax.text(1.4, 560, "Bandwidth sets the ceiling\nThroughput = bandwidth × intensity\nLog–log slope = 1",
            color=C1, fontsize=10, va="top", linespacing=1.4)
    ax.text(18000, 18, "Compute sets\nboth ceilings", color=C2, ha="right", va="top", fontsize=10)
    ax.text(520, 1.4, "Base ridge", color=INK2, ha="right", fontsize=9.5)
    ax.text(1400, 1.4, "Second ridge", color=INK2, fontsize=9.5)
    ax.set(xlim=(1, 20000), ylim=(.47, 2350))
    scale(ax, [2, 16, 128, 600, 1200, 4096], [1, 10, 100, 600, 1200],
          "arithmetic intensity (FLOP/B, log)", "roofline ceiling (FLOP/s, log)")
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1), ncol=2, fontsize=9.5)
    save(fig, "roofline-ridge.svg")


# ---------------------------------------------------------------- 4. TTFT regions
def fig_ttft_regions():
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    n = np.geomspace(48, 160000, 800)
    fixed, read, budget = .6, 1., 2048
    a = read / 600
    b = a / 24000
    # Smooth approximation to max(read, projection time), one sweep.
    ref = fixed + (read ** 5 + (a * n) ** 5) ** .2
    keys = np.where(n <= budget, n ** 2 / 2, budget * n - budget ** 2 / 2)
    ax.loglog(n, ref + b * n ** 2, color=C1, label="Full attention")
    ax.loglog(n, ref + 2 * b * keys, color=C2, lw=1.9, ls=(0, (6, 3)), label="Window")
    ax.loglog(n, ref + 2 * b * keys + .03 * b * n ** 2, color=C4, ls=":", lw=2, label="Sparse + index")
    ax.loglog(n, ref, color=C3, ls=(0, (4, 4)), lw=1.5, label="Projections, read and floor")
    for v in (600, budget, 24000):
        ax.axvline(v, color=GREY, lw=1, ls=":", zorder=1)
    dot(ax, 128, fixed + (read ** 5 + (a * 128) ** 5) ** .2 + b * 128 ** 2)
    ax.text(64, 3.3, "128 tokens", fontsize=9.5, color=INK)
    ax.text(64, 940, "One weight read\nplus fixed cost", color=INK, fontsize=10, va="top")
    ax.text(2350, 940, "Doubling the prompt\ndoubles projection time", color=INK, fontsize=10, va="top")
    ax.text(540, 44, "All curves\nProjection time\n= one weight read", ha="right", color=INK2, fontsize=9.5)
    ax.text(2370, 1.22, "Window and\nselection fill", color=INK2, fontsize=9.5)
    ax.text(27000, 1.22, "Full attention\n= projection time", color=INK2, fontsize=9.5)
    callout(ax, (97000, b * 97000 ** 2 + a * 97000 + fixed),
            "Full attention\nnears slope 2", (48400, 1890), "center", C1)
    ax.set(xlim=(48, 160000), ylim=(.85, 3000))
    scale(ax, [128, 600, 2048, 24000, 160000], [1, 3, 10, 30, 100, 300, 1000],
          "prompt tokens (log)", "TTFT in relative time units (log)")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(.5, 1), ncol=4, fontsize=9.2,
              columnspacing=1.2, handlelength=2)
    ax.text(.5, -.23, "One sweep without chunking. A smooth maximum approximates ideal overlap of reads and projections.",
            transform=ax.transAxes, ha="center", fontsize=9, color=INK2)
    save(fig, "ttft-three-regions.svg")


# ---------------------------------------------------------------- 5. expert union
def fig_expert_union():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    t = np.geomspace(1, 512, 300)
    for experts, k, col in [(512, 10, C2), (256, 8, C1), (64, 8, C3)]:
        fraction = 1 - (1 - k / experts) ** t
        ax.semilogx(t, fraction * 100, color=col, label=f"{experts} experts, {k} per token")
    ax.axhline(100, color=INK2, lw=1.2, ls="--")
    ax.text(1, 103, "Dense projection weights, 100%", color=INK2, fontsize=9.5)
    for n, label_at in [(1, (.9, 25)), (8, (6, 36)), (32, (18, 63)), (64, (32, 86))]:
        s = share(n) * 100
        dot(ax, n, s, C1)
        callout(ax, (n, s), f"{n} → {s:.0f}%", label_at, "center")
    ax.set(xlim=(.61, 565), ylim=(-2, 110))
    scale(ax, 2 ** np.arange(10), [0, 25, 50, 75, 100], "positions processed together (log)",
          "expected fraction of experts touched")
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.legend(frameon=False, loc="lower right", fontsize=9.5)
    save(fig, "expert-union.svg")


# ---------------------------------------------------------------- 6. batching
# Same effective rates for dense, shared and grouped expert operations.
BANDWIDTH = 2.0   # decimal TB/s
COMPUTE = 1024.0  # TFLOP/s
BPP = 1.0         # bytes per parameter
FLOOR = 1.0       # ms per step
E, K = 256, 8
P = K / E
SHARED, ROUTED = 2.0, 32.0
TOTAL, ACTIVE = SHARED + ROUTED, SHARED + P * ROUTED
SMALL = 10.0
RIDGE = BPP * COMPUTE / (2 * BANDWIDTH)


def share(users):
    """Expected fraction of experts selected, using the Figure 5 model."""
    return -np.expm1(math.log1p(-P) * np.asarray(users))


def operation(weights_read, active_per_token, users):
    """Use the slower resource within a projection, in milliseconds."""
    return np.maximum(BPP * weights_read / BANDWIDTH,
                      2 * active_per_token * users / COMPUTE)


def dense(users, size):
    return FLOOR + operation(size, size, users)


def moe(users):
    # One shared projection group and a separate grouped expert operation.
    # Apply the roofline to expected traffic, with ideal pooling within each group.
    return (FLOOR + operation(SHARED, SHARED, users)
            + operation(ROUTED * share(users), ROUTED * P, users))


def intersection(fn, low, high):
    """Find a zero with a sign change from negative to positive."""
    assert fn(low) <= 0 <= fn(high)
    for _ in range(70):
        m = (low + high) / 2
        if fn(m) < 0:
            low = m
        else:
            high = m
    return (low + high) / 2


def landmarks():
    """Use the same timing functions for the callouts and for both crossings."""
    at95 = math.ceil(math.log(.05) / math.log1p(-P))
    meet = intersection(lambda n: moe(n) - dense(n, SMALL), 1, RIDGE)
    pass_again = intersection(lambda n: dense(n, SMALL) - moe(n), RIDGE, RIDGE / P)
    expert = intersection(lambda n: P * n / RIDGE - share(n), RIDGE, RIDGE / P)
    assert share(at95 - 1) < .95 <= share(at95)
    assert np.allclose([moe(1), dense(1, TOTAL), dense(1, SMALL)], [2.5, 18, 6])
    assert np.allclose([meet, pass_again, expert], [9.061224, 1024, 8192])
    return at95, meet, pass_again, expert


def fig_batching():
    at95, first, second, expert = landmarks()
    stop = 16384
    users = np.unique(np.r_[np.geomspace(1, stop, 1601), at95, first, second, RIDGE, expert])
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    ax.set_xscale("log", base=2)
    ax.set_yscale("log", base=2)
    ax.set_xlim(1, stop)
    ax.set_ylim(1.6, 1410)
    xt = 2 ** np.arange(0, 15, 2)
    yt = 2 ** np.arange(1, 11)
    ax.set_xticks(xt, [f"{n:,}" for n in xt])
    ax.set_yticks(yt, [f"{n:,}" for n in yt])
    ax.minorticks_off()
    ax.tick_params(length=3, labelsize=9.5)
    ax.set_xlabel("users decoding together (log)", labelpad=8)
    ax.set_ylabel("time between tokens per user (ms, log)", labelpad=8)
    ax.grid(axis="y", color=GRID, lw=.55)
    ax.set_axisbelow(True)
    ax.axvline(RIDGE, color=GREY, ls=":", lw=1)
    ax.plot(users, moe(users), color=C2, lw=2.6,
            label=f"MoE, {TOTAL:g}B total, {ACTIVE:g}B active per token")
    # Draw dashes over orange so that both lines remain visible near 18 ms.
    ax.plot(users, dense(users, TOTAL), color=C1, ls=(0, (4, 2.95)), lw=2.1,
            label=f"Dense, {TOTAL:g}B (same total)")
    ax.plot(users, dense(users, SMALL), color=C1, label=f"Dense, {SMALL:g}B (all active)")
    leg = ax.legend(frameon=True, edgecolor="white", framealpha=1, loc="upper left",
                    fontsize=9, labelspacing=.48, title="Illustrative times with 1 ms overhead",
                    title_fontproperties={"size": 9.5, "weight": "bold"})
    leg.set_alignment("left")

    def mark(x, y, c=INK):
        ax.plot(x, y, "o", ms=6, color=c, mec="white", mew=1.2, zorder=5)

    white = dict(facecolor="white", edgecolor="none", pad=1.5)

    def callout(x, y, label, tx, ty, ha="center"):
        ax.annotate(label, (x, y), xytext=(tx, ty), fontsize=8.6, color=INK,
                    ha=ha, va="center", linespacing=1.3, bbox=white,
                    arrowprops=dict(arrowstyle="-", color=INK2, lw=.9,
                                    shrinkB=4, shrinkA=3))

    mark(at95, moe(at95), C2)
    callout(at95, moe(at95), "At 95 users, a step touches\n95% of experts on average", 22, 54)
    mark(first, moe(first))
    callout(first, moe(first), "Near 9 users, the MoE and the\n10B model each read 10 GB", 35, 3.1)
    mark(second, moe(second))
    callout(second, moe(second), "The 10B model and the MoE tie\nagain at 1,024 users (21 ms)", 1180, 3.1)
    mark(RIDGE, dense(RIDGE, TOTAL), C1)
    mark(RIDGE, dense(RIDGE, SMALL), C1)
    ax.text(RIDGE * 1.13, 1024,
            "Compute limits both dense\nmodels and shared MoE\nprojections past 256 users",
            color=INK, fontsize=8.6, ha="left", va="top", linespacing=1.3, bbox=white)
    mark(expert, moe(expert), C2)
    callout(expert, moe(expert), "Expert compute ridge\nat 8,192 users",
            15600, 8.9, "right")
    save(fig, "batching-dense-vs-moe.svg")


# ---------------------------------------------------------------- 7. tensor parallelism
def fig_tensor_parallel():
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(9.6, 4.0), gridspec_kw={"wspace": .3})
    g = np.array([1, 2, 4, 8])
    floor_read = .1 + 1 / g
    ax.plot(g, floor_read + .05 * (g - 1), "-o", color=C2, ms=7, mec="white",
            label="Ethernet ring, per-hop latency")
    ax.plot(g, floor_read + .02 * (g > 1), "-o", color=C1, ms=7, mec="white",
            label="One-shot NVLink")
    ax.plot(g, floor_read, color=INK2, ls=(0, (3, 2)), lw=1.5, label="Floor + sharded read")
    ax.set_title("a. Decode with link latency", pad=8)
    # Exposed transfer in Section 4.7 scales as (g-1)/g, with no hop term.
    bx.plot(g, 1 / g + .6 * (g - 1) / g, "-o", color=C2, ms=7, mec="white",
            label="Exposed transfer")
    bx.plot(g, 1 / g, "--o", color=C1, ms=7, mec="white", label="Zero communication cost")
    bx.set_title("b. Long prefill with transfer cost", pad=8)
    for a, label in [(ax, "ITL ÷ TP1 weight read time"), (bx, "prefill time ÷ TP1 compute time")]:
        a.set_xscale("log", base=2)
        a.set(xlim=(.92, 8.8), ylim=(0, 1.25))
        scale(a, g, [0, .25, .5, .75, 1], "TP size", label)
        a.legend(frameon=False, fontsize=9, loc="upper right")
    save(fig, "tensor-parallel.svg")


# ---------------------------------------------------------------- 8. decode vs context
def fig_decode_context():
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(9.6, 4.2), gridspec_kw={"wspace": .31})
    c = np.linspace(0, 128, 513)
    bottom = np.zeros_like(c)
    for cost, col, label in [(.15, "#c9c9c9", "Step floor"), (.25, GREY, "Network"),
                             (1., C1, "Weights"), (c / 48, C2, "KV cache")]:
        ax.fill_between(c, bottom, bottom + cost, color=col, lw=0, label=label)
        bottom = bottom + cost
    ax.axvline(48, color=INK2, lw=1, ls=":")
    ax.text(52, 4.85, "Equal read times\nat 48,000 tokens\nper user", color=INK, va="top", fontsize=9.5)
    ax.set(xlim=(0, 128), ylim=(0, 5))
    xlabel = "context per user (thousands of tokens)"
    scale(ax, [0, 24, 48, 80, 104, 128], [0, 1, 2, 3, 4], xlabel, "step time (relative units)")
    ax.set_title("a. One full-attention step", pad=8)
    ax.legend(frameon=False, loc="upper left", fontsize=9, handlelength=1.1, handletextpad=.5)

    designs = [(c, C1, "Full", "-"), (.28 * c, C4, "Compressed latent", "-"),
               (np.minimum(c, 2) + .04 * c, C3, "Selection + index", "-"),
               (np.minimum(c, 8), C2, "Window", (0, (4, 2))),
               (np.full_like(c, 3.), GREY, "Fixed state", "--")]
    zoom = bx.inset_axes([.135, .59, .39, .32])
    for y, color, label, ls in designs:
        bx.plot(c, y, color=color, ls=ls, label=label)
        if color != C1:
            zoom.plot(c, y, color=color, ls=ls, lw=1.45)
    zoom.set(xlim=(0, 16), ylim=(0, 10), xticks=[0, 2, 8, 16], yticks=[0, 3, 8])
    zoom.tick_params(labelsize=8.5, length=2, pad=2)
    zoom.set_title("Detail, 0 to 16", fontsize=9, pad=4)
    bx.set(xlim=(0, 128), ylim=(0, 134))
    scale(bx, [0, 32, 64, 96, 128], [0, 32, 64, 96, 128], xlabel,
          "history or state bytes per step (relative)")
    bx.set_title("b. What each design reads", pad=8)
    fig.legend(*bx.get_legend_handles_labels(), loc="upper center", ncol=5,
               bbox_to_anchor=(.52, -.04), frameon=False, fontsize=9.5, columnspacing=1.5)
    save(fig, "decode-vs-context.svg")


# ---------------------------------------------------------------- 9. speculation
def fig_spec_speedup():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    # Same separate rooflines as Figure 6, here in units of one dense sweep.
    ridge = 300 / 2  # FLOP/B divided by two FLOPs per one-byte weight
    floor, verify = .08, 8

    def dense_step(n):
        return floor + np.maximum(1, n / ridge)

    def moe_step(n):
        shared = .04 * np.maximum(1, n / ridge)
        routed = 1.25 * np.maximum(share(n), P * n / ridge)
        return floor + shared + routed

    def gain(step, n, emitted, draft):
        return emitted * step(n) / (step(verify * n) + draft)

    def dense_gain(n):
        return gain(dense_step, n, 3.2, .060)

    def moe_gain(n):
        return gain(moe_step, n, 2.4, .024)

    knee = ridge / verify
    up = intersection(lambda n: moe_gain(n) - 1, 1, 32)
    down = intersection(lambda n: 1 - dense_gain(n), knee, 128)
    u = np.unique(np.r_[np.geomspace(1, 128, 800), knee, up, down])
    dip = u[moe_gain(u).argmin()]
    ax.semilogx(u, dense_gain(u), color=C1, label="Dense, 3.2 tokens per cycle, draft cost 0.060")
    ax.semilogx(u, moe_gain(u), color=C2, label="MoE, 2.4 tokens per cycle, draft cost 0.024")
    ax.axhline(1, color=INK2, lw=1, ls="--")
    for x, y in [(knee, dense_gain(knee)), (dip, moe_gain(dip)), (up, 1), (down, 1)]:
        dot(ax, x, y)
    callout(ax, (knee, dense_gain(knee)), "Dense verification reaches\nthe ridge at 18.75 users",
            (28, 3.16))
    callout(ax, (dip, moe_gain(dip)), "Verifying eight positions per user\nwidens the expert union",
            (1.15, 1.82))
    callout(ax, (up, 1), f"MoE breaks even\nnear {up:.0f} users", (11, .39), "center")
    callout(ax, (down, 1), f"Dense breaks even\nnear {down:.0f} users", (43, .39), "center")
    ax.set(xlim=(1, 132), ylim=(.07, 3.55))
    yt = [.5, 1, 2, 3]
    scale(ax, 2 ** np.arange(8), yt, "users decoding together (log)", "speculative TPS ÷ plain TPS")
    ax.set_yticklabels([f"×{v:g}" for v in yt])
    ax.legend(frameon=False, loc="lower center", ncol=2, bbox_to_anchor=(.5, 1),
              fontsize=9, handlelength=1.6, columnspacing=1.2)
    ax.text(.5, -.24, "Gain = tokens per cycle × T(U) ÷ [T(8U) + draft cost]. Times are in dense weight sweeps.",
            transform=ax.transAxes, ha="center", color=INK2, fontsize=9.5)
    save(fig, "spec-speedup-theory.svg")


# ---------------------------------------------------------------- 10. speculation vs length
def fig_spec_length():
    fig, ax = plt.subplots(figsize=(8.2, 4.0))
    lengths = [1024, 4096, 16384, 32768, 65536]
    n = np.unique(np.r_[np.geomspace(1024, 65536, 400), lengths])
    r = 1.30
    rho = np.interp(np.log2(n), np.log2(lengths), [1., .993, .960, .914, .959])
    context = n + 128
    plain = 1 / (1 + .06 * (context - 192) / 65536)
    spec = 1 / (r / rho + .02 * np.maximum(0, context - 1152) / 65536)
    ax.semilogx(n, plain, color=C1, label="Plain decode")
    ax.semilogx(n, spec, color=C2, label="Speculative decode")
    short = np.geomspace(128, 1024, 100)
    ax.semilogx(short, r ** (-np.log2(short / 128) / 3), color=C2, ls="--", lw=1.7,
                label="Speculative interpolation")
    ax.axvline(1024, color=GREY, lw=1, ls=":", zorder=1)
    dot(ax, 128, 1)
    dot(ax, 1024, 1 / r, C2)
    ax.text(147, 1.035, "Own 128/128 speed", color=INK, fontsize=9.5)
    ax.text(900, .735, "At 1K\n1 ÷ 1.30 ≈ 0.77", ha="right", color=INK, fontsize=9.5)
    callout(ax, (32768, spec[n == 32768][0]), "Residual and additional KV cost", (8400, .845), "center")
    ax.set(xlim=(110, 74000), ylim=(.64, 1.085))
    scale(ax, [128] + lengths, [.7, .8, .9, 1], "prompt tokens (log)", "TPS ÷ own 128/128 TPS",
          ["128", "1K", "4K", "16K", "32K", "64K"])
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(.5, 1), ncol=3, fontsize=9.5)
    ax.text(.5, -.24, "Each extra 64K of context adds 0.06 of plain anchor ITL or 0.02 of speculative anchor ITL.",
            transform=ax.transAxes, ha="center", color=INK2, fontsize=9.5)
    save(fig, "spec-vs-length.svg")


# ---------------------------------------------------------------- 11. capacity
def fig_capacity():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    slots, peak_users, half = 1.2e6, 120, 60000
    cross = slots / (peak_users - slots / half)
    c = np.unique(np.r_[np.geomspace(1024, 131072, 300), cross])
    mem = slots / c
    speed = peak_users / (1 + c / half)
    ax.loglog(c, mem, color=C1, ls="--", lw=1.5, label="Cache capacity = 1,200,000 ÷ c")
    ax.loglog(c, speed, color=C2, ls="--", lw=1.5, label="Speed limit = 120 ÷ (1 + c / 60,000)")
    ax.fill_between(c, np.minimum(mem, speed), 6, color=GREY, alpha=.12, lw=0)
    for y, mask, col in [(speed, c <= cross, C2), (mem, c >= cross, C1)]:
        ax.plot(c[mask], y[mask], color=col, lw=3)
    ax.axvline(cross, color=GREY, lw=1, ls=":", zorder=1)
    dot(ax, cross, slots / cross)
    callout(ax, (cross, slots / cross), "12,000 tokens\n100 users", (16400, 325))
    ax.text(1220, 62, "Speed sets capacity", color=INK, fontsize=10)
    ax.text(18400, 16, "Memory sets capacity", color=INK, fontsize=10)
    ax.text(1250, 11, "Solid line = users served", color=INK2, fontsize=9.5)
    ax.set(xlim=(980, 145000), ylim=(7, 1470))
    scale(ax, [1024, 4096, 12000, 32768, 65536, 131072], [10, 30, 100, 300, 1000],
          "context per user, c (tokens, log)", "users (log)")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(.5, 1), ncol=2, fontsize=9.5)
    save(fig, "capacity-two-limits.svg")


# ---------------------------------------------------------------- 12. load
def fig_load():
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    users = np.arange(1, 17)
    slots, decode = 10, 20

    def mean_ttft(prefill):
        # All requests arrive at zero. Decode holds a slot but can overlap prefill.
        first = [0.]
        for i in users:
            free = first[i - slots] + decode if i > slots else 0
            first.append(max(first[-1], free) + prefill)
        return np.cumsum(first[1:]) / users

    for p, col, label in [(2, C2, "Long prompts"), (.06, C1, "Short prompts")]:
        ax.plot(users, mean_ttft(p), "-o", color=col, ms=6, mec="white", mew=1.2,
                label=f"{label}, prefill = {p:g}")
    ax.axvline(slots + .5, color=INK2, lw=1, ls=":")
    ax.text(10.15, 18.1, "10 slots", ha="right", color=INK2, fontsize=9.5)
    ax.text(11, 8.3, "Request 11 waits\nfor the first slot\nto reopen", color=INK, fontsize=9.5)
    ax.set_xlim(.5, 16.5)
    ax.margins(y=.08)
    scale(ax, [1, 4, 8, 10, 11, 16], [0, 5, 10, 15], "users arriving together",
          "mean TTFT across the burst (time units)")
    ax.legend(frameon=False, loc="upper left", fontsize=9.5)
    ax.text(.5, -.24, "Prefills run one at a time in arrival order. Each decode lasts 20 units and overlaps later prefills.",
            transform=ax.transAxes, ha="center", color=INK2, fontsize=9.5)
    save(fig, "load-ttft.svg")


# ---------------------------------------------------------------- 13. estimator flow
def fig_estimator_flow():
    fig, ax = plt.subplots(figsize=(10.6, 5.0))
    ax.set(xlim=(0, 106), ylim=(0, 50))
    ax.axis("off")

    def box(x, y, w, h, title, body, edge, face="white"):
        ax.add_patch(matplotlib.patches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=1.1", facecolor=face, edgecolor=edge, lw=1.5))
        ax.text(x + w / 2, y + h - 2.4, title, ha="center", va="center",
                fontsize=10, fontweight="bold", color=INK)
        ax.text(x + w / 2, y + (h - 3.8) / 2, body, ha="center", va="center",
                fontsize=9.2, color=INK2, linespacing=1.35)

    def arrow(a, b):
        ax.annotate("", b, a, arrowprops=dict(arrowstyle="-|>", color=INK2, lw=1.3, shrinkA=1, shrinkB=1))

    blue = "#eef5fd"
    box(1, 34, 22, 15, "Measured row", "One user, 128/128\nTTFT₁₂₈ and TPS₁₂₈\nI₀ = 1 ÷ TPS₁₂₈", C1, blue)
    box(1, 19, 22, 12, "Model files", "Layers, experts, cache\nand checkpoint size", GREY)
    box(1, 4, 22, 12, "Datasheet", "Compute, memory and\nlink bandwidth", GREY)
    box(27, 14, 22, 22, "Deployment check", "Stop for host offload,\nexpert parallelism,\nunreadable layout\nor format conflict.\nCheck that N + 256\nfits the model context.", C5)
    box(53, 37, 30, 12, "Prefill change", "ΔP = P(N) − P(128)\nFive fitted prefill shares", C2)
    box(53, 22, 30, 12, "Plain ITL", "I₀ + ΔKV(192, c)\nDense or MoE KV share", C3)
    box(53, 4, 30, 15, "Speculative ITL", "I₀ × r ÷ ρ(N) + ΔKV(cᵣ, c) ÷ τ\nDense or MoE KV share\nInputs r, ρ, cᵣ and τ", C4)
    box(87, 37, 18, 12, "TTFT(N)", "TTFT₁₂₈ + ΔP", C1, blue)
    box(87, 14, 18, 12, "TPS(N)", "1 ÷ ITL", C1, blue)
    for y, end in [(41.5, (32, 36)), (25, (27, 25)), (10, (32, 14))]:
        arrow((23, y), end)
    for y, target in [(33, 43), (26, 28), (17, 11.5)]:
        arrow((49, y), (53, target))
    for y, target in [(43, 43), (28, 24), (11.5, 16)]:
        arrow((83, y), (87, target))
    ax.text(53, 1, "For a 256-token answer, c = N + 128. ΔKV counts only growth in cache read time. "
            "Apply error factors to the results.", ha="center", va="center", color=INK2, fontsize=9.1)
    save(fig, "estimator-flow.svg")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in [fig_request_timeline, fig_anchor, fig_roofline, fig_ttft_regions, fig_expert_union,
              fig_batching, fig_tensor_parallel, fig_decode_context, fig_spec_speedup,
              fig_spec_length, fig_capacity, fig_load, fig_estimator_flow]:
        f()
