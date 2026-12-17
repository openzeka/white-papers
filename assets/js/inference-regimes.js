/* Inference regimes explorer: an interactive companion to the paper
   "How LLM Inference Works". Plain JS, no build step.
   Every user-visible string is in S below; everything after the marker
   comment is language-independent, so Turkish and Dutch twins can be made by
   replacing S only (as with the benchmark widgets). */
(function () {
  "use strict";
  var S = {
    lang: "en-US",
    ctlDevice: "Device",
    ctlModel: "Model archetype",
    ctlWeights: "Weights",
    ctlTp: "Tensor parallel",
    ctlSpec: "Speculative decoding",
    qBf16: "BF16 (2 B/param)",
    qFp8: "FP8 (1 B/param)",
    qFp4: "NVFP4 / MXFP4 (≈0.56 B/param)",
    specOff: "Off",
    specOn: "MTP, draft_len 3",
    tpNone: "1 (no TP)",
    tpNodes: " ({n} nodes)",
    devB300: "DGX B300 (per GPU)",
    devRtx: "RTX PRO 6000 Blackwell",
    devSpark: "DGX Spark (GB10)",
    devThor: "Jetson AGX Thor (T5000)",
    linkB300: "NVLink 5, 900 GB/s per direction",
    linkRtx: "PCIe Gen5 x16, ~64 GB/s",
    linkSpark: "ConnectX-7 200 Gb/s ≈ 25 GB/s",
    linkThor: "single module",
    modD27: "Dense 27B, hybrid attention",
    modM35: "MoE 35B, 3B active, hybrid attention",
    modM120: "MoE 117B, 5B active, sliding-window attention",
    modM229: "MoE 229B, 10B active, full attention",
    shD27: "Dense 27B", shM35: "MoE 35B-A3B", shM120: "MoE 117B-A5B", shM229: "MoE 229B-A10B",
    lgFloor: "Step floor (CPU, launches)",
    lgW: "Weight reads",
    lgKv: "KV cache reads",
    lgFl: "Compute",
    lgCm: "Network (all-reduce)",
    lgQ: "KV pool full: users queue",
    nFloor: "Step floor", nW: "Weight reads", nKv: "KV reads", nFl: "Compute", nCm: "Network",
    mapNote: "Rows are concurrent users (C), columns are context length per user. Each cell shows decode speed TPS (tokens per second per user, 1000 ÷ the step time in ms), coloured by the largest modelled contribution to the step (a model output, not a measured bottleneck); a dot marks cells where the two largest contributions are within 15%, so a small change in an assumed efficiency could swap the colour. Click a cell to see its breakdown. The capacity table follows this selection; the worked examples use fixed settings.",
    cellTitle: "C={c}, context {l}",
    noFit: "Does not fit: {w} GB of weights per device against a {b} GB budget. Raise TP, pick a smaller format, or another device.",
    noLedgerH: "No breakdown",
    noLedger: "The model does not fit this configuration.",
    ledgerH: "C {c} · context {l} · {dev}{tp}",
    kpiItl: "Decode, uninterrupted: ITL · TPS (context {l})",
    kpiItlLoad: "Decode under load: ITL · TPS (1K answer, other users' prefills)",
    kpiTtft: "TTFT ({l} in, C {c})",
    kpiE2e: "Full 1K answer",
    kpiE2eHow: "{ttft} + 1,023 × {itl} ms",
    kpiFit: "Estimated resident sessions (KV memory)",
    fitNote: "Resident sessions is memory sizing: how many {l} sessions the KV pool holds{grp}. It is not a measured number of users served at this speed.",
    fitGrp: " per TP{g} group ({g} devices together)",
    nearNote: " Near the boundary with {other}: the two largest modelled contributions are within 15%, so the colour depends on the assumed efficiencies.",
    nearTitle: " · near the {a} / {b} boundary",
    largest: "Largest modelled contribution: {n}.",
    whyFloor: "In this model, fixed per-step costs lead: a faster GPU or fewer bytes will not help much. CUDA graphs, a newer engine or a bigger batch will.",
    whyW: "In this model, weight reads lead: fewer bytes per parameter or more TP devices may help. Dense weights are shared across users; MoE expert unions can grow with the batch.",
    whyKv: "In this model, KV cache reads lead: each extra user or token of context costs time. Smaller KV per token (MLA, hybrids, windows, FP8 KV) helps most.",
    whyFl: "In this model, arithmetic leads: the step is past the ridge point. Only more FLOP/s or fewer tokens per step help.",
    whyCm: "In this model, the network leads: fewer TP ranks, a faster interconnect or replicas (DP) instead of TP help.",
    queueNote: " At this C the KV pool holds only {n} sessions, so the rest queue: TTFT includes waiting for a slot.",
    specNote: " With MTP, expected tokens per step here: {t}.",
    toolNote: "A theoretical model, not a measurement. Its sources: datasheet values for every device (B300 FP4 dense 13.5 PFLOPS; Thor T5000 datasheet); the efficiencies fitted on the first batch of DGX Spark measurements (estimator v1.0, Section 7.3): prefill compute efficiency {dense} dense with FP4 weights, {dense8} dense with other weights and {moe} MoE, attention efficiency {attn}, KV read efficiency {kv} dense and {kvm} MoE, exposed prefill communication {net}; and public model configurations. Assumed, not fitted: the step floor, weight-read efficiency, decode compute efficiency (0.5), prefill fixed overhead, MTP acceptance (0.8 per drafted token), and the share of other users' prefill that interrupts decoding (0.7). Each archetype is a model class, not a specific model: its total and active parameters, layers, attention layout and KV bytes per token are rounded from public configurations of models in that class.",
    selLine: "Settings: {dev}{tp} · {mod} · {q}{spec} · C {c} · context {l}",
    selLink: "change them in the explorer",
    ax_ctx: "context length per user (tokens)",
    ax_msTok: "ms per output token",
    ax_ai: "arithmetic intensity (FLOP per byte)",
    ax_tflops: "TFLOP/s achievable",
    ax_c: "concurrency C",
    ax_tokStep: "tokens in the step",
    ax_expRead: "experts read",
    ax_prompt: "prompt length (tokens)",
    ax_ttftS: "TTFT (s)",
    ax_out: "output length (tokens)",
    ax_tpsUser: "decode tokens / s per user",
    ax_users: "concurrent users",
    ax_tp: "TP size",
    ax_ttft32: "TTFT at 32K (s)",
    ax_speedup: "ITL without ÷ with",
    ax_avgCtx: "average context (tokens)",
    ax_tps: "tokens per step",
    ax_itl: "ITL (ms)",
    itlTotal: "ITL total",
    wlDec1: "decode, 1 user", wlDec64: "decode, 64 users", wlPre128: "prefill 128", wlPre2k: "prefill 2K", wlPre16k: "prefill 16K",
    wlOn: "workloads on {dev}",
    capStep: "Decode step time vs context at C={c}, stacked by cost line ({dev}, {mod}, {q}{tp}{spec}). Pick another C in the map.",
    capRoof: "Rooflines of the four devices at {q}. The markers sit on {dev}'s roof: decode at 1 and 64 users, prefill of 128, 2K and 16K tokens for {mod}.",
    capBatch: "ITL vs concurrency at 1K context on {dev}, {q}{spec}. Each model uses the fewest devices that fit. Dense lines stay flat; MoE lines climb as the expert union widens.",
    union256: "256 experts, 8 per token", union256s: "256 experts, 8 per token",
    union128: "128 experts, 4 per token", union128s: "128 experts, 4 per token",
    capUnion: "Share of all experts read per step against tokens in the step (uniform routing).",
    wOnly: "without KV cache reads, C=8",
    capCtx: "ITL vs context at C = 1, 8, 32 ({dev}, {mod}, {q}). The KV read overtakes the weight read near {l1} tokens at C=1, {l8} at C=8 and {l32} at C=32 (beyond 128K means never in range). Lines stop where the KV pool cannot hold C sessions.",
    capPrefill: "TTFT for one request vs prompt length, {mod}, {q}, each device at the fewest units that fit. Log–log: a slope of 1 is linear, 2 is quadratic. For this model attention arithmetic matches the matrix multiplies near {n} tokens.",
    tpsIn: "TPS (decode), {l} in", tpsInS: "{l} in",
    capOut: "Decode TPS (1 ÷ ITL) vs answer length at C=1, for 1K, 8K and 32K prompts. TTFT is not part of TPS. Longer answers and prompts raise the average context, so the stream slows as the KV cache grows; how much depends on the model's KV bytes per token.",
    memLim: "memory limit (sessions that fit, capped 256)", memLimS: "memory",
    spdLim: "speed limit (ITL ≤ 50 ms)", spdLimS: "speed",
    capUsers: "Users served on {dev}{tp} with {mod} {q}: the lower line binds. A missing point means zero (no session fits, or even one user is slower than 20 tok/s).",
    capTabH: "{mod}, {q}", capTabSweep: "Sweep time", capTabMem: "{l}: memory", capTabSpd: "{l}: speed",
    capTabNoFit: "does not fit on up to {n} units",
    capTabNoFit1: "does not fit on one unit",
    capTp: "ITL at C=1, 1K context vs TP size for {mod} {q}. On DGX Spark each TP rank is another node over Ethernet; on B300 another GPU over NVLink.",
    capTp32: "TTFT of one 32K-token prompt vs TP size, same model. The illustration uses a Spark-fitted exposed communication share of {net}; this is an effective coefficient, not a measured overlap fraction.",
    spdAt: "speed-up at {l}", breakEven: "break-even",
    capSpec: "Decode speed-up from MTP (draft_len 3, 0.8 acceptance per drafted token, held constant with context for this illustration) vs C, for {dev} and {mod}. The shape follows these fixed illustrative assumptions; measured acceptance is context- and workload-dependent.",
    capAcc: "Measured tokens per verify step against average context, one user, DGX Spark. Nearly flat from 1K to 64K.",
    lock: "lockstep", lockL: "lockstep (Explorer protocol)", stag: "staggered", stagL: "staggered (real users)",
    ttftOf: "TTFT, {m}", itlOf: "ITL, {m}",
    capLoad: "{l} prompts, 1K answers on {dev}{tp}, {mod}. The KV pool holds {n} sessions: beyond that TTFT climbs steeply while ITL stops rising. Staggered prefills tax ITL; lockstep pushes the cost into TTFT.",
    capLoadItl: "ITL for the same 32K-token prompts and 1K answers on {dev}{tp}, {mod}. With staggered arrivals other users' prefills stall the shared decode step, so ITL rises with load; the idealised lockstep case separates the phases.",
    wkA: "A · One user, 32K prompt, 1K answer, dense 27B FP8 on one DGX Spark",
    wkB: "B · 32 users, 32K prompts, MoE 229B (10B active, full attention) in FP8 on B300 TP2",
    wkC: "C · 8 users, 8K prompts, MoE 117B (5B active) in FP4: 2× DGX Spark TP2 vs one RTX PRO 6000",
    wkBody: "Uninterrupted decode at the average context of {ctx}: floor {floor} ms, weights {w} ms, KV {kv} ms, network {cm} ms → ITL ≈ {itl} ms ({tps0} tok/s), largest contribution {dom}. Prefill of one prompt: compute ≈ {pc} (attention {att}% of it), weight reads over {chk} {wr}, network {pn}. Under load (other users' prefills interrupt decoding): TTFT ≈ {ttft}, ITL ≈ {itl2} ms, decode TPS ≈ {tps} per user, {agg} tok/s aggregate decode rate across users (not end-to-end throughput). Full 1K answer: {ttft} + 1,023 × {itl2} ms ≈ {e2e} (KV pool {bm} sessions).",
    wkRtx: " The RTX PRO 6000 alone: uninterrupted ITL ≈ {itl} ms ({tps0} tok/s), largest contribution {dom}; under load TTFT ≈ {ttft}, ITL ≈ {itl2} ms, decode TPS ≈ {tps}; full 1K answer: {ttft} + 1,023 × {itl2} ms ≈ {e2e}. Two Sparks give twice the capacity of one Spark but still read {x}× slower than the one RTX card, and pay the network on every layer.",
    chunkOne: "1 chunk",
    chunkMany: "{n} chunks",
    wkLessonA: "In short: on a DGX Spark a long prompt is mostly a TTFT problem. Decode barely moves, because one 33K-token cache is small next to 27 GB of weights.",
    wkLessonB: "In short: 32 users × 33K tokens × 124 KB is about 130 GB of cache, and reading it at every step takes longer than reading the activated weights, so KV reads become the largest modelled cost. Every extra user now slows everyone, and staggered prefills add their stall on top. On a model with compressed attention (about 1.6 KB of KV per token) the same load stays weight-bound.",
    wkLessonC: "In short: compare devices line by line, not by spec sheet. More nodes buy capacity; a bandwidth-rich card buys speed."
  };

  /* ═══════════════════════════════════════════════════════════════════════
     Everything below is identical in every language.
     ═══════════════════════════════════════════════════════════════════════ */

  function T(key, o) { return String(S[key]).replace(/\{(\w+)\}/g, function (_, k) { return o && o[k] != null ? o[k] : ""; }); }

  var DEV = {
    b300: { name: S.devB300, sh: "B300", bw: 8.0e12, mem: 288, uni: false, fl: { bf16: 2.25e15, fp8: 4.5e15, fp4: 13.5e15 }, t0: 2.0, t0m: 1.0, pf0: 45, ah: 3e-6, os: 8e-6, lb: 900e9, tps: [1, 2, 4, 8], ew: { bf16: .8, fp8: .8, fp4: .8 }, link: S.linkB300, approx: false },
    rtx: { name: S.devRtx, sh: "RTX PRO 6000", bw: 1.792e12, mem: 96, uni: false, fl: { bf16: .5e15, fp8: 1e15, fp4: 2e15 }, t0: 3.0, t0m: 1.5, pf0: 45, ah: 8e-6, lb: 50e9, tps: [1, 2, 4], ew: { bf16: .8, fp8: .8, fp4: .75 }, link: S.linkRtx, approx: false },
    spark: { name: S.devSpark, sh: "Spark", bw: 273e9, mem: 128, uni: true, fl: { bf16: .125e15, fp8: .25e15, fp4: .5e15 }, t0: 4.0, t0m: 2.0, pf0: 60, ah: 15e-6, lb: 22e9, tps: [1, 2, 4, 8], ew: { bf16: .85, fp8: .85, fp4: .6 }, link: S.linkSpark, approx: true },
    thor: { name: S.devThor, sh: "Thor", bw: 273e9, mem: 128, uni: true, fl: { bf16: .259e15, fp8: .517e15, fp4: 1.035e15 }, t0: 6.0, t0m: 3.0, pf0: 80, ah: 0, lb: 1, tps: [1], ew: { bf16: .8, fp8: .8, fp4: .6 }, link: S.linkThor, approx: false }
  };
  var MOD = {
    d27: { name: S.modD27, sh: S.shD27, P: 27e9, D: 27e9, E: 0, k: 0, e: 0, layers: 64, hid: 5120, A: 98304, kv: 32768, kvh: 4, win: 0, kvw: 0, Aw: 0, moe: false },
    m35: { name: S.modM35, sh: S.shM35, P: 35e9, D: 2.0e9, E: 256, k: 8, e: 0.129e9, layers: 40, hid: 2048, A: 40960, kv: 10240, kvh: 2, win: 0, kvw: 0, Aw: 0, moe: true },
    m120: { name: S.modM120, sh: S.shM120, P: 117e9, D: 1.49e9, E: 128, k: 4, e: 0.902e9, layers: 36, hid: 2880, A: 73728, kv: 18432, kvh: 8, win: 128, kvw: 18432, Aw: 73728, moe: true },
    m229: { name: S.modM229, sh: S.shM229, P: 229e9, D: 2.94e9, E: 256, k: 8, e: 0.883e9, layers: 62, hid: 3072, A: 380928, kv: 126976, kvh: 8, win: 0, kvw: 0, Aw: 0, moe: true }
  };
  /* Fitted on DGX Spark, v1.0 (assets/data/llm-estimates.json,
     "fitted_development"); the file is read at start-up and overrides these
     defaults when it loads, so they only matter if it does not. */
  var FIT = { dense: 0.379, dense8: 0.487, moe: 0.057, attn: 0.271, kv: 0.886, kvm: 0.392, net: 0.008 };
  var BPP = { bf16: 2, fp8: 1, fp4: 0.56 };
  var CTX = [128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072];
  var CS = [1, 2, 4, 8, 16, 32, 64];
  var CHUNK = 8192, KAPPA = 0.7, ALPHA0 = 0.8, KSPEC = 3;
  var ST = { dev: "spark", mod: "m35", q: "fp8", tp: 1, spec: false, C: 8, L: 8192 };

  function fT(n) { return n >= 1024 ? (n / 1024) + "K" : String(n); }
  function fTr(n) { return n >= 1024 ? Math.round(n / 1024) + "K" : String(Math.round(n)); }
  function f1(x) { return !isFinite(x) ? "—" : x >= 1000 ? Math.round(x).toLocaleString(S.lang) : x >= 100 ? String(Math.round(x)) : x >= 10 ? x.toFixed(1) : x.toFixed(2); }
  function fMs(ms) { return ms >= 10000 ? (ms / 1000).toFixed(1) + " s" : ms >= 1000 ? (ms / 1000).toFixed(2) + " s" : f1(ms) + " ms"; }
  function union(n, E, k) { return E ? E * (1 - Math.pow(1 - k / E, n)) : 0; }
  function nAct(m) { return m.moe ? m.D + m.k * m.e : m.P; }
  function wRead(m, n, q) { return (m.moe ? m.D + union(n, m.E, m.k) * m.e : m.P) * BPP[q]; }
  function ar(d, g, bytes) { if (g < 2) return 0; if (d.os && bytes < 4e6) return d.os + bytes / d.lb; return 2 * (g - 1) * d.ah + 2 * (g - 1) / g * bytes / d.lb; }
  function perSeq(m, L, g) { return (L * m.kv + Math.min(L, m.win || 0) * m.kvw) / Math.min(g, m.kvh); }
  function fits(s) { var d = DEV[s.dev], m = MOD[s.mod]; var budget = d.mem * 1e9 * (d.uni ? .85 : .95) * .9; var w = m.P * BPP[s.q] / s.tp; return { ok: w < budget, free: budget - w, w: w, budget: budget }; }
  function fitTP(dev, mod, q) { var t = DEV[dev].tps; for (var i = 0; i < t.length; i++) if (fits({ dev: dev, mod: mod, q: q, tp: t[i] }).ok) return t[i]; return 0; }
  function step(s, B, L, Sx) {
    var d = DEV[s.dev], m = MOD[s.mod], q = s.q, g = s.tp, BW = d.bw;
    var floor = d.t0 + (m.moe ? d.t0m : 0) + 0.02 * B;
    var w = wRead(m, B * Sx, q) / g / (d.ew[q] * BW) * 1e3;
    var kv = B * perSeq(m, L, g) / ((m.moe ? FIT.kvm : FIT.kv) * BW) * 1e3;
    var mat = B * Sx * 2 * nAct(m) / g / (0.5 * d.fl[q]) * 1e3;
    var att = B * Sx * (4 * L * m.A + 4 * Math.min(L, m.win || 0) * m.Aw) / g / (0.5 * d.fl.bf16) * 1e3;
    var ct = mat + att;
    var comm = 2 * m.layers * ar(d, g, B * Sx * m.hid * 2) * 1e3;
    var mem = w + kv, ex = Math.max(0, mat - w) + Math.max(0, att - kv);
    return { floor: floor, w: w, kv: kv, fl: ex, ct: ct, comm: comm, total: floor + mem + ex + comm };
  }
  function etau(L) { var a = ALPHA0; return (1 - Math.pow(a, KSPEC + 1)) / (1 - a); }
  function itl(s, B, L) {
    if (!s.spec) return step(s, B, L, 1).total;
    var v = step(s, B, L, KSPEC + 1).total, dr = KSPEC * 0.06 * step(s, B, L, 1).total;
    return (v + dr) / etau(L);
  }
  function itlParts(s, B, L) {
    var Sx = s.spec ? KSPEC + 1 : 1, p = step(s, B, L, Sx);
    if (!s.spec) return p;
    var e = etau(L), dr = KSPEC * 0.06 * step(s, B, L, 1).total, o = {};
    ["floor", "w", "kv", "fl", "comm"].forEach(function (k) { o[k] = p[k] / e; });
    o.floor += dr / e; o.total = (p.total + dr) / e; o.ct = p.ct / e; return o;
  }
  function prefill(s, N, nb) {
    nb = nb || 1; var d = DEV[s.dev], m = MOD[s.mod], q = s.q, g = s.tp;
    var tok = N * nb, ch = Math.ceil(tok / CHUNK);
    var lin = 2 * nAct(m) * tok / (d.fl[q] * (m.moe ? FIT.moe : (q === "fp4" ? FIT.dense : FIT.dense8)));
    /* A causal window attends min(position, window) keys: N²/2 pairs until it is full, then W more per token. */
    var W = m.win || 0, pairs = N <= W ? N * N / 2 : W * N - W * W / 2;
    var att = nb * (2 * m.A * N * N + 4 * pairs * m.Aw) / (d.fl.bf16 * FIT.attn);
    var ct = (lin + att) / g;
    var wr = ch * wRead(m, Math.min(tok, CHUNK), q) / g / (d.ew[q] * d.bw);
    var comm = g < 2 ? 0 : FIT.net * 2 * m.layers * (ch * 2 * (g - 1) * d.ah + 2 * (g - 1) / g * tok * m.hid * 2 / d.lb);
    return { lin: lin / g, att: att / g, wr: wr, comm: comm, total: (ct + wr + comm) * 1e3 };  /* D29: compute and the chunk weight sweep add */
  }
  function bmax(s, ctx) { var f = fits(s); if (!f.ok) return 0; return Math.max(0, Math.min(256, Math.floor(f.free / perSeq(MOD[s.mod], ctx, s.tp)))); }
  function serve(s, ISL, OSL, C, mode) {
    var d = DEV[s.dev], Bm = bmax(s, ISL + OSL); if (Bm < 1) return null;
    var B = Math.min(C, Bm), Lb = ISL + OSL / 2, td = itl(s, B, Lb), P = prefill(s, ISL, 1).total, TTFT, IT, E2E;
    if (mode === "lock") { TTFT = d.pf0 + prefill(s, ISL, B).total; IT = td; E2E = TTFT + (OSL - 1) * IT; }
    else {
      var stall = (B - 1) * KAPPA * P; TTFT = d.pf0 + P; E2E = TTFT + (OSL - 1) * td;
      for (var i = 0; i < 40; i++) { var sh = TTFT / E2E; TTFT = d.pf0 + P + stall * sh; IT = td + stall * (1 - sh) / (OSL - 1); E2E = TTFT + (OSL - 1) * IT; }
    }
    if (C > Bm) { TTFT += (C / Bm - 1) * E2E; E2E = TTFT + (OSL - 1) * IT; }
    return { TTFT: TTFT, ITL: IT, E2E: E2E, TPS: 1000 / IT, Bm: Bm, B: B, P: P };
  }
  var COL = { floor: "var(--ir-fo)", w: "var(--ir-w)", kv: "var(--ir-kv)", fl: "var(--ir-fl)", comm: "var(--ir-cm)" };
  var NAME = { floor: S.nFloor, w: S.nW, kv: S.nKv, fl: S.nFl, comm: S.nCm };
  var CLS = { floor: "ir-c-floor", w: "ir-c-w", kv: "ir-c-kv", fl: "ir-c-fl", comm: "ir-c-cm" };
  var WHY = { floor: S.whyFloor, w: S.whyW, kv: S.whyKv, fl: S.whyFl, comm: S.whyCm };
  var DC = { b300: "var(--ir-w)", rtx: "var(--ir-fl)", spark: "var(--ir-kv)", thor: "var(--ir-cm)" };
  var MC = { d27: "var(--ir-w)", m35: "var(--ir-fl)", m120: "var(--ir-fo)", m229: "var(--ir-kv)" };
  function topTwo(p) { var k = ["floor", "w", "kv", "fl", "comm"].sort(function (a, b) { return p[b] - p[a]; }); return k; }
  function near(p) { var k = topTwo(p); return p[k[1]] >= 0.85 * p[k[0]] ? k[1] : null; }
  function dominant(p) { var c = { floor: p.floor, w: p.w, kv: p.kv, comm: p.comm, fl: p.fl }; var k = "floor"; for (var x in c) if (c[x] > c[k]) k = x; return k; }
  function lc(t) { return /^[A-Z][a-z]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t; }
  function qName(q) { return q === "fp4" ? "NVFP4" : q.toUpperCase(); }
  function tpTxt(g) { return g > 1 ? " TP" + g : ""; }
  function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;"); }

  /* ---------- generic SVG chart ---------- */
  function nice(mx) { var p = Math.pow(10, Math.floor(Math.log10(mx))), r = mx / p; return (r <= 1 ? 1 : r <= 2 ? 2 : r <= 2.5 ? 2.5 : r <= 5 ? 5 : 10) * p; }
  function linTicks(mx) { var st = nice(mx / 5), t = []; for (var v = 0; v <= mx + 1e-9; v += st) t.push(+v.toPrecision(6)); return t; }
  function logTicks(a, b) { var t = []; for (var e = Math.floor(Math.log10(a)); e <= Math.ceil(Math.log10(b)); e++) [1, 2, 5].forEach(function (m) { var v = m * Math.pow(10, e); if (v >= a * 0.999 && v <= b * 1.001) t.push(v); }); return t; }
  var CH = [];
  function chart(host, build) {
    var svg = host.querySelector("svg"), tip = host.querySelector(".ir-tip"), pts = [];
    function draw() {
      var W = host.clientWidth, H = host.clientHeight; if (!W || !H) return;
      var c = build(); if (!c) { svg.innerHTML = ""; return; }
      var narrow = W < 520;
      var m = { l: 58, r: narrow ? 12 : (c.rpad || 18), t: 16, b: 46 };
      var all = []; c.series.forEach(function (s) { s.pts.forEach(function (p) { if (isFinite(p[1]) && p[1] > 0) all.push(p); }); });
      var ymax = c.y.max || (all.length ? nice(Math.max.apply(null, all.map(function (p) { return p[1]; })) * 1.05) : 1);
      var ymin = c.y.log ? (c.y.min || Math.max(Math.min.apply(null, all.map(function (p) { return p[1]; })) * 0.8, 1e-9)) : (c.y.min || 0);
      var sx = c.x.log ? function (v) { return m.l + (Math.log(v) - Math.log(c.x.min)) / (Math.log(c.x.max) - Math.log(c.x.min)) * (W - m.l - m.r); } : function (v) { return m.l + (v - c.x.min) / (c.x.max - c.x.min) * (W - m.l - m.r); };
      var sy = c.y.log ? function (v) { return H - m.b - (Math.log(v) - Math.log(ymin)) / (Math.log(ymax) - Math.log(ymin)) * (H - m.t - m.b); } : function (v) { return H - m.b - (v - ymin) / (ymax - ymin) * (H - m.t - m.b); };
      var o = "", yt = c.y.ticks || (c.y.log ? logTicks(ymin, ymax) : linTicks(ymax)), yf = c.y.fmt || f1, xf = c.x.fmt || f1;
      yt.forEach(function (v) { if (v < ymin || v > ymax) return; o += '<line class="ir-grid" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + sy(v) + '" y2="' + sy(v) + '"/><text x="' + (m.l - 7) + '" y="' + (sy(v) + 4) + '" text-anchor="end">' + yf(v) + "</text>"; });
      var xt = c.x.ticks; if (narrow && xt.length > 6) xt = xt.filter(function (_, i) { return i % 2 === 0; });
      xt.forEach(function (v) { o += '<text x="' + sx(v) + '" y="' + (H - m.b + 18) + '" text-anchor="middle">' + xf(v) + "</text>"; });
      o += '<line class="ir-axis" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + (H - m.b) + '" y2="' + (H - m.b) + '"/>';
      o += '<text x="' + ((m.l + W - m.r) / 2) + '" y="' + (H - 8) + '" text-anchor="middle" class="ir-lab">' + esc(c.x.label) + '</text><text x="14" y="' + (m.t + 4) + '" class="ir-lab" transform="rotate(-90 14 ' + (m.t + 4) + ')" text-anchor="end">' + esc(c.y.label) + "</text>";
      pts = [];
      c.series.forEach(function (s) {
        var P = s.pts.filter(function (p) { return isFinite(p[1]) && p[1] > 0 && p[1] <= ymax * 1.0001 && p[1] >= ymin * 0.9999; }); if (!P.length) return;
        if (s.area) {
          var top = s.pts.map(function (p) { return sx(p[0]) + "," + sy(Math.max(p[1], ymin)); });
          var bot = s.base.map(function (p) { return sx(p[0]) + "," + sy(Math.max(p[1], ymin)); }).reverse();
          o += '<polygon points="' + top.concat(bot).join(" ") + '" style="fill:' + s.col + ';fill-opacity:.85;stroke:var(--ir-panel);stroke-width:1"/>';
        } else if (!s.only) {
          o += '<path d="' + P.map(function (p, i) { return (i ? "L" : "M") + sx(p[0]).toFixed(1) + "," + sy(p[1]).toFixed(1); }).join("") + '" style="fill:none;stroke:' + s.col + ";stroke-width:" + (s.wd || 2.2) + ";" + (s.dash ? "stroke-dasharray:6 5" : "") + '"/>';
        }
        if (s.dots || s.only) P.forEach(function (p) { o += '<circle cx="' + sx(p[0]) + '" cy="' + sy(p[1]) + '" r="' + (s.r || 4.5) + '" style="fill:' + s.col + ';stroke:var(--ir-panel);stroke-width:2"/>'; });
        if (s.label && !narrow) { var p = P[P.length - 1], end = sx(p[0]) + 6 > W - 60; o += '<text x="' + Math.min(sx(p[0]) + 6, W - 4) + '" y="' + (sy(p[1]) + 4) + '" class="ir-lab"' + (end ? ' text-anchor="end"' : "") + ">" + esc(s.label) + "</text>"; }
        P.forEach(function (p) { pts.push({ x: sx(p[0]), y: sy(p[1]), t: s.name + ": " + xf(p[0]) + " → " + (c.y.tfmt || yf)(p[1]) }); });
      });
      if (c.extra && !narrow) o += c.extra(sx, sy, W, H, m);
      o += '<circle class="ir-hv" r="6" style="display:none"/>';
      svg.innerHTML = o;
      if (c.legend || (narrow && c.series.some(function (s) { return s.label; }))) {
        var lg = host.parentNode.querySelector(".ir-mlegend");
        if (lg) lg.innerHTML = c.series.filter(function (s) { return s.label || c.legend; }).map(function (s) { return '<span><i style="background:' + s.col + '"></i>' + esc(s.name) + "</span>"; }).join("");
      } else { var lg2 = host.parentNode.querySelector(".ir-mlegend"); if (lg2) lg2.innerHTML = ""; }
    }
    svg.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, b = null, bd = 1e9;
      pts.forEach(function (p) { var dd = (p.x - x) * (p.x - x) + (p.y - y) * (p.y - y); if (dd < bd) { bd = dd; b = p; } });
      var hv = svg.querySelector(".ir-hv");
      if (!b || bd > 2500) { tip.hidden = true; if (hv) hv.style.display = "none"; return; }
      tip.hidden = false; tip.textContent = b.t; var tw = tip.offsetWidth;
      tip.style.left = Math.max(4, Math.min(b.x + 10, r.width - tw - 4)) + "px"; tip.style.top = Math.max(4, b.y - 34) + "px";
      if (hv) { hv.setAttribute("cx", b.x); hv.setAttribute("cy", b.y); hv.style.display = ""; }
    });
    svg.addEventListener("pointerleave", function () { tip.hidden = true; var hv = svg.querySelector(".ir-hv"); if (hv) hv.style.display = "none"; });
    if (window.ResizeObserver) new ResizeObserver(draw).observe(host); else window.addEventListener("resize", draw);
    CH.push(draw);
  }
  var ctxAx = { log: true, min: 128, max: 131072, ticks: CTX, fmt: fT, label: S.ax_ctx };

  /* ---------- the charts, keyed by data-ir-chart ---------- */
  var CHARTS = {
    step: function (cap) {
      if (!fits(ST).ok) return null; var B = ST.C, keys = ["floor", "comm", "w", "kv", "fl"], acc = CTX.map(function (L) { return [L, 0]; }), series = [];
      keys.forEach(function (k) {
        var base = acc.map(function (p) { return [p[0], p[1]]; });
        CTX.forEach(function (L, i) { acc[i][1] += itlParts(ST, B, L)[k]; });
        var mx = Math.max.apply(null, CTX.map(function (L, i) { return acc[i][1] - base[i][1]; }));
        if (mx < 1e-6) return;
        series.push({ name: NAME[k], col: COL[k], area: true, base: base, pts: acc.map(function (p) { return [p[0], p[1]]; }) });
      });
      series.push({ name: S.itlTotal, col: "var(--ir-ink)", wd: 1.5, pts: CTX.map(function (L) { return [L, itlParts(ST, B, L).total]; }) });
      cap(T("capStep", { c: B, dev: DEV[ST.dev].sh, mod: MOD[ST.mod].sh, q: qName(ST.q), tp: ST.tp > 1 ? ", TP" + ST.tp : "", spec: ST.spec ? ", MTP" : "" }));
      return { x: ctxAx, y: { label: S.ax_msTok, fmt: f1 }, series: series, legend: true };
    },
    roofline: function (cap) {
      var q = ST.q, xs = []; for (var e = -0.5; e <= 5; e += 0.05) xs.push(Math.pow(10, e));
      var series = Object.keys(DEV).map(function (k) { var d = DEV[k]; return { name: d.sh, col: DC[k], label: d.sh, pts: xs.map(function (I) { return [I, Math.min(d.fl[q], I * d.bw) / 1e12]; }) }; });
      var d = DEV[ST.dev], m = MOD[ST.mod], pts = [];
      function dec(B) { return B * 2 * nAct(m) / (wRead(m, B, q) + B * 1024 * m.kv); }
      function pre(n) { return 2 * nAct(m) * n / wRead(m, n, q); }
      [[S.wlDec1, dec(1)], [S.wlDec64, dec(64)], [S.wlPre128, pre(128)], [S.wlPre2k, pre(2048)], [S.wlPre16k, pre(16384)]].forEach(function (a) { pts.push({ lab: a[0], I: a[1], y: Math.min(d.fl[q], a[1] * d.bw) / 1e12 }); });
      series.push({ name: T("wlOn", { dev: d.sh }), col: "var(--ir-ink)", only: true, r: 5, pts: pts.map(function (p) { return [p.I, p.y]; }) });
      cap(T("capRoof", { q: qName(q), dev: d.sh, mod: m.sh }));
      var kf = function (v) { return v >= 1000 ? (v / 1000) + "K" : v; };
      return { x: { log: true, min: Math.pow(10, -0.5), max: 1e5, ticks: [1, 10, 100, 1000, 10000, 100000], fmt: kf, label: S.ax_ai }, y: { log: true, min: 0.1, max: 20000, ticks: [1, 10, 100, 1000, 10000], label: S.ax_tflops, fmt: kf, tfmt: f1 }, series: series, rpad: 70,
        extra: function (sx, sy) { return pts.map(function (p, i) { return '<text x="' + (sx(p.I) + 7) + '" y="' + (sy(p.y) + (i % 2 ? 16 : -8)) + '" class="ir-lab">' + esc(p.lab) + "</text>"; }).join(""); } };
    },
    batch: function (cap) {
      var series = [];
      Object.keys(MOD).forEach(function (k) { var m = MOD[k], g = fitTP(ST.dev, k, ST.q); if (!g) return; var s = { dev: ST.dev, mod: k, q: ST.q, tp: g, spec: ST.spec }; series.push({ name: m.sh + tpTxt(g), label: m.sh, col: MC[k], dots: true, pts: CS.map(function (C) { return [C, itl(s, C, 1024)]; }) }); });
      cap(T("capBatch", { dev: DEV[ST.dev].sh, q: qName(ST.q), spec: ST.spec ? ", MTP" : "" }));
      return { x: { log: true, min: 1, max: 64, ticks: CS, label: S.ax_c }, y: { label: S.ax_msTok }, series: series, rpad: 110 };
    },
    union: function (cap) {
      var ns = [1, 2, 4, 8, 16, 32, 64, 128, 256]; cap(S.capUnion);
      return { x: { log: true, min: 1, max: 256, ticks: ns, label: S.ax_tokStep }, y: { max: 1, ticks: [0, .25, .5, .75, 1], fmt: function (v) { return Math.round(v * 100) + "%"; }, label: S.ax_expRead }, rpad: 140, series: [
        { name: S.union256, label: S.union256s, col: "var(--ir-kv)", dots: true, pts: ns.map(function (n) { return [n, union(n, 256, 8) / 256]; }) },
        { name: S.union128, label: S.union128s, col: "var(--ir-w)", dots: true, pts: ns.map(function (n) { return [n, union(n, 128, 4) / 128]; }) }] };
    },
    context: function (cap) {
      if (!fits(ST).ok) return null; var series = [], cols = ["var(--ir-w)", "var(--ir-fl)", "var(--ir-kv)"];
      [1, 8, 32].forEach(function (C, i) { series.push({ name: "C=" + C, label: "C=" + C, col: cols[i], pts: CTX.filter(function (L) { return bmax(ST, L) >= C; }).map(function (L) { return [L, itl(ST, C, L)]; }) }); });
      var s8 = step(ST, 8, 128, 1); series.push({ name: S.wOnly, col: "var(--ir-mute)", dash: true, wd: 1.5, pts: CTX.map(function (L) { return [L, s8.floor + s8.w + s8.comm]; }) });
      var m = MOD[ST.mod]; function Ls(C) { return wRead(m, C, ST.q) / (C * m.kv / Math.min(ST.tp, m.kvh) * ST.tp); }
      cap(T("capCtx", { dev: DEV[ST.dev].sh, mod: m.sh, q: qName(ST.q), l1: fTr(Ls(1)), l8: fTr(Ls(8)), l32: fTr(Ls(32)) }));
      return { x: ctxAx, y: { log: true, label: S.ax_msTok }, series: series, rpad: 60 };
    },
    prefill: function (cap) {
      var Ns = [128, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072], series = [];
      Object.keys(DEV).forEach(function (k) { var g = fitTP(k, ST.mod, ST.q); if (!g) return; var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: false }; series.push({ name: DEV[k].sh + tpTxt(g), label: DEV[k].sh, col: DC[k], dots: true, pts: Ns.map(function (N) { return [N, (DEV[k].pf0 + prefill(s, N, 1).total) / 1000]; }) }); });
      var m = MOD[ST.mod], eff = m.moe ? FIT.moe : (ST.q === "fp4" ? FIT.dense : FIT.dense8), d = DEV[ST.dev];
      var cross = nAct(m) / m.A * (d.fl.bf16 * FIT.attn) / (d.fl[ST.q] * eff);
      cap(T("capPrefill", { mod: m.sh, q: qName(ST.q), n: fTr(cross) }));
      return { x: { log: true, min: 128, max: 131072, ticks: Ns, fmt: fT, label: S.ax_prompt }, y: { log: true, label: S.ax_ttftS, fmt: function (v) { return v < 1 ? String(v) : v.toFixed(0); }, tfmt: function (v) { return fMs(v * 1000); } }, series: series, rpad: 90 };
    },
    output: function (cap) {
      if (!fits(ST).ok) return null; var Os = [16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384], series = [];
      [[1024, "var(--ir-w)"], [8192, "var(--ir-fl)"], [32768, "var(--ir-kv)"]].forEach(function (a) { var I = a[0]; series.push({ name: T("tpsIn", { l: fT(I) }), label: T("tpsInS", { l: fT(I) }), col: a[1], dots: true, pts: Os.filter(function (O) { return bmax(ST, I + O) >= 1; }).map(function (O) { return [O, 1000 / itl(ST, 1, I + O / 2)]; }) }); });
      cap(S.capOut);
      return { x: { log: true, min: 16, max: 16384, ticks: Os.filter(function (_, i) { return i % 2 === 0; }), fmt: fT, label: S.ax_out }, y: { label: S.ax_tpsUser }, series: series, rpad: 70 };
    },
    users: function (cap) {
      if (!fits(ST).ok) return null; var mem = [], spd = [];
      CTX.forEach(function (L) { mem.push([L, bmax(ST, L)]); var lo = 0, hi = 4096; while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (itl(ST, mid, L) <= 50) lo = mid; else hi = mid; } spd.push([L, lo]); });
      cap(T("capUsers", { dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh, q: qName(ST.q) }));
      return { x: ctxAx, y: { log: true, min: 1, max: 4096, ticks: [1, 4, 16, 64, 256, 1024, 4096], label: S.ax_users, fmt: function (v) { return v; } }, series: [
        { name: S.memLim, label: S.memLimS, col: "var(--ir-w)", dots: true, pts: mem },
        { name: S.spdLim, label: S.spdLimS, col: "var(--ir-kv)", dots: true, pts: spd }], rpad: 70 };
    },
    tp: function (cap) {
      var series = []; ["b300", "spark"].forEach(function (k) { var pts = []; [1, 2, 4, 8].forEach(function (g) { var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: ST.spec }; if (!fits(s).ok) return; pts.push([g, itl(s, 1, 1024)]); }); series.push({ name: DEV[k].sh, label: DEV[k].sh, col: DC[k], dots: true, pts: pts }); });
      cap(T("capTp", { mod: MOD[ST.mod].sh, q: qName(ST.q) }));
      return { x: { log: true, min: 1, max: 8, ticks: [1, 2, 4, 8], label: S.ax_tp }, y: { log: true, label: S.ax_msTok }, series: series, rpad: 70 };
    },
    tp32k: function (cap) {
      var series = []; ["b300", "spark"].forEach(function (k) { var pts = []; [1, 2, 4, 8].forEach(function (g) { var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: false }; if (!fits(s).ok) return; pts.push([g, (DEV[k].pf0 + prefill(s, 32768, 1).total) / 1000]); }); series.push({ name: DEV[k].sh, label: DEV[k].sh, col: DC[k], dots: true, pts: pts }); });
      cap(T("capTp32", { net: FIT.net }));
      return { x: { log: true, min: 1, max: 8, ticks: [1, 2, 4, 8], label: S.ax_tp }, y: { log: true, label: S.ax_ttft32, fmt: function (v) { return v < 1 ? String(v) : v.toFixed(0); }, tfmt: function (v) { return fMs(v * 1000); } }, series: series, rpad: 70 };
    },
    spec: function (cap) {
      if (!fits(ST).ok) return null; var series = [], on = Object.assign({}, ST, { spec: true }), off = Object.assign({}, ST, { spec: false });
      [[1024, "var(--ir-w)"], [8192, "var(--ir-fl)"], [32768, "var(--ir-kv)"]].forEach(function (a) { var L = a[0]; series.push({ name: T("spdAt", { l: fT(L) }), label: fT(L), col: a[1], dots: true, pts: CS.filter(function (C) { return bmax(ST, L) >= C; }).map(function (C) { return [C, itl(off, C, L) / itl(on, C, L)]; }) }); });
      series.push({ name: S.breakEven, col: "var(--ir-mute)", dash: true, wd: 1.2, pts: [[1, 1], [64, 1]] });
      cap(T("capSpec", { dev: DEV[ST.dev].sh, mod: MOD[ST.mod].sh }));
      return { x: { log: true, min: 1, max: 64, ticks: CS, label: S.ax_c }, y: { min: 0, max: 3, ticks: [0, .5, 1, 1.5, 2, 2.5, 3], fmt: function (v) { return v + "×"; }, label: S.ax_speedup }, series: series, rpad: 50 };
    },
    load: function (cap) {
      if (!fits(ST).ok) return null; var ISL = 32768, Cs = [1, 2, 4, 8, 16, 32, 64], series = [];
      [["lock", "var(--ir-w)", S.lockL, S.lock], ["stag", "var(--ir-kv)", S.stagL, S.stag]].forEach(function (a) { series.push({ name: T("ttftOf", { m: a[2] }), label: a[3], col: a[1], dots: true, pts: Cs.map(function (C) { var r = serve(ST, ISL, 1024, C, a[0]); return [C, r ? r.TTFT / 1000 : NaN]; }) }); });
      var bm = bmax(ST, ISL + 1024);
      cap(T("capLoad", { l: fT(ISL), dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh, n: bm >= 256 ? "256+" : bm }));
      return { x: { log: true, min: 1, max: 64, ticks: Cs, label: S.ax_c }, y: { log: true, label: S.ax_ttftS, fmt: function (v) { return v < 1 ? String(v) : v.toFixed(0); }, tfmt: function (v) { return fMs(v * 1000); } }, series: series, rpad: 80 };
    },
    loaditl: function (cap) {
      if (!fits(ST).ok) return null; var ISL = 32768, Cs = [1, 2, 4, 8, 16, 32, 64], series = [];
      [["lock", "var(--ir-w)", S.lockL, S.lock], ["stag", "var(--ir-kv)", S.stagL, S.stag]].forEach(function (a) { series.push({ name: T("itlOf", { m: a[2] }), label: a[3], col: a[1], dots: true, pts: Cs.map(function (C) { var r = serve(ST, ISL, 1024, C, a[0]); return [C, r ? r.ITL : NaN]; }) }); });
      cap(T("capLoadItl", { dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh }));
      return { x: { log: true, min: 1, max: 64, ticks: Cs, label: S.ax_c }, y: { label: S.ax_itl }, series: series, rpad: 80 };
    }
  };

  /* ---------- tool: controls, map, ledger ---------- */
  var root, sDev, sMod, sQ, sTp, bSp;
  function syncTp() {
    var d = DEV[ST.dev];
    sTp.innerHTML = d.tps.map(function (g) { return '<option value="' + g + '">' + (g === 1 ? S.tpNone : "TP" + g + (ST.dev === "spark" ? T("tpNodes", { n: g }) : "")) + "</option>"; }).join("");
    if (d.tps.indexOf(ST.tp) < 0) ST.tp = fitTP(ST.dev, ST.mod, ST.q) || d.tps[d.tps.length - 1];
    sTp.value = ST.tp;
  }
  function drawMap() {
    var map = root.querySelector(".ir-map"), f = fits(ST);
    if (!f.ok) { map.style.gridTemplateColumns = "1fr"; map.innerHTML = '<div class="ir-cell ir-c-no ir-nofit">' + T("noFit", { w: f1(f.w / 1e9), b: f1(f.budget / 1e9) }) + "</div>"; return; }
    map.style.gridTemplateColumns = "3.2em repeat(" + CTX.length + ",minmax(0,1fr))";
    var h = "";
    CS.slice().reverse().forEach(function (C) {
      h += '<div class="ir-ax ir-ay">C ' + C + "</div>";
      CTX.forEach(function (L) {
        var Bm = bmax(ST, L), cls, txt;
        if (C > Bm) { cls = "ir-c-q"; txt = Bm < 1 ? "×" : "Q"; } else { var p = itlParts(ST, C, L), nr = near(p), dm = dominant(p); cls = CLS[dm] + (nr ? " ir-near" : ""); txt = f1(1000 / p.total); }
        var ttl = T("cellTitle", { c: C, l: fT(L) }) + (C <= Bm && nr ? T("nearTitle", { a: lc(NAME[dm]), b: lc(NAME[nr]) }) : "");
        h += '<button type="button" class="ir-cell ' + cls + (C === ST.C && L === ST.L ? " ir-sel" : "") + '" data-c="' + C + '" data-l="' + L + '" title="' + ttl + '">' + txt + "</button>";
      });
    });
    h += "<div></div>" + CTX.map(function (L) { return '<div class="ir-ax">' + fT(L) + "</div>"; }).join("");
    map.innerHTML = h;
    Array.prototype.forEach.call(map.querySelectorAll(".ir-cell"), function (b) { b.onclick = function () { ST.C = +b.getAttribute("data-c"); ST.L = +b.getAttribute("data-l"); upd(); }; });
  }
  function drawLedger() {
    var el = root.querySelector(".ir-ledger"), f = fits(ST);
    if (!f.ok) { el.innerHTML = "<h4>" + S.noLedgerH + '</h4><p class="ir-note">' + S.noLedger + "</p>"; return; }
    var Bm = bmax(ST, ST.L);
    if (Bm < 1) { el.innerHTML = "<h4>" + S.noLedgerH + '</h4><p class="ir-note">' + S.noLedger + "</p>"; return; }
    var B = Math.min(ST.C, Math.max(Bm, 1)), p = itlParts(ST, B, ST.L), d = DEV[ST.dev];
    var parts = ["floor", "w", "kv", "fl", "comm"], mx = Math.max.apply(null, parts.map(function (k) { return p[k]; }).concat([1e-9]));
    var sv = serve(ST, ST.L, 1024, ST.C, "stag"), dom = dominant(p), nr = near(p);
    el.innerHTML = "<h4>" + T("ledgerH", { c: ST.C, l: fT(ST.L), dev: d.sh, tp: tpTxt(ST.tp) }) + "</h4>" +
      parts.map(function (k) { return '<div class="ir-lrow"><span><span class="ir-sw" style="background:' + COL[k] + '"></span>' + NAME[k] + '</span><div class="ir-bar" style="width:' + (p[k] / mx * 100).toFixed(1) + "%;background:" + COL[k] + '"></div><b>' + f1(p[k]) + " ms</b></div>"; }).join("") +
      '<div class="ir-kpis"><div class="ir-kpi"><span>' + T("kpiItl", { l: fT(ST.L) }) + "</span><strong>" + fMs(p.total) + " · " + f1(1000 / p.total) + '</strong></div><div class="ir-kpi"><span>' + S.kpiItlLoad + "</span><strong>" + (sv ? fMs(sv.ITL) + " · " + f1(sv.TPS) : "—") + '</strong></div><div class="ir-kpi"><span>' + T("kpiTtft", { l: fT(ST.L), c: ST.C }) + "</span><strong>" + (sv ? fMs(sv.TTFT) : "—") + '</strong></div><div class="ir-kpi"><span>' + S.kpiE2e + "</span><strong>" + (sv ? fMs(sv.E2E) : "—") + "</strong>" + (sv ? '<small>' + T("kpiE2eHow", { ttft: fMs(sv.TTFT), itl: f1(sv.ITL) }) + "</small>" : "") + '</div><div class="ir-kpi"><span>' + S.kpiFit + "</span><strong>" + (Bm >= 256 ? "256+" : Bm) + "</strong></div></div>" +
      '<p class="ir-note ir-fitnote">' + T("fitNote", { l: fT(ST.L), grp: ST.tp > 1 ? T("fitGrp", { g: ST.tp }) : "" }) + "</p>" +
      '<p class="ir-verdict"><b>' + T("largest", { n: NAME[dom] }) + "</b> " + WHY[dom] + (nr ? T("nearNote", { other: lc(NAME[nr]) }) : "") + (ST.C > Bm ? T("queueNote", { n: Bm }) : "") + (ST.spec ? T("specNote", { t: etau(ST.L).toFixed(2) }) : "") + "</p>";
  }
  function selLine() {
    return T("selLine", { dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh, q: qName(ST.q), spec: ST.spec ? " · MTP" : "", c: ST.C, l: fT(ST.L) });
  }
  function capTable(tbl) {
    var m = MOD[ST.mod], Ls = [8192, 32768, 131072];
    var h = "<thead><tr><th>" + T("capTabH", { mod: m.sh, q: qName(ST.q) }) + '</th><th class="ir-n">' + S.capTabSweep + "</th>" + Ls.map(function (L) { return '<th class="ir-n">' + T("capTabMem", { l: fT(L) }) + '</th><th class="ir-n">' + T("capTabSpd", { l: fT(L) }) + "</th>"; }).join("") + "</tr></thead><tbody>";
    Object.keys(DEV).forEach(function (k) {
      var d = DEV[k], g = fitTP(k, ST.mod, ST.q);
      h += "<tr><td>" + d.sh + (g > 1 ? " ×" + g : "") + '</td><td class="ir-n">' + f1(d.mem * 1e9 / d.bw * 1e3) + " ms</td>";
      if (!g) { h += '<td colspan="6">' + (d.tps[d.tps.length - 1] === 1 ? T("capTabNoFit1") : T("capTabNoFit", { n: d.tps[d.tps.length - 1] })) + "</td></tr>"; return; }
      var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: ST.spec };
      Ls.forEach(function (L) { var bm = bmax(s, L), lo = 0, hi = 4096; while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (itl(s, mid, L) <= 50) lo = mid; else hi = mid; } h += '<td class="ir-n">' + (bm >= 256 ? "256+" : bm) + '</td><td class="ir-n">' + lo + "</td>"; });
      h += "</tr>";
    });
    tbl.innerHTML = h + "</tbody>";
  }
  function worked(el) {
    var ex = [
      { t: S.wkA, k: "A", s: { dev: "spark", mod: "d27", q: "fp8", tp: 1, spec: false }, I: 32768, O: 1024, C: 1 },
      { t: S.wkB, k: "B", s: { dev: "b300", mod: "m229", q: "fp8", tp: 2, spec: false }, I: 32768, O: 1024, C: 32 },
      { t: S.wkC, k: "C", s: { dev: "spark", mod: "m120", q: "fp4", tp: 2, spec: false }, s2: { dev: "rtx", mod: "m120", q: "fp4", tp: 1, spec: false }, I: 8192, O: 1024, C: 8 }];
    var h = "";
    ex.forEach(function (e) {
      var r = serve(e.s, e.I, e.O, e.C, "stag"), B = Math.min(e.C, r ? r.Bm : 1), p = step(e.s, B, e.I + e.O / 2, 1), pf = prefill(e.s, e.I, 1);
      h += "<h4>" + e.t + "</h4><p>" + T("wkBody", { ctx: fT(e.I + e.O / 2), floor: f1(p.floor), w: f1(p.w), kv: f1(p.kv), cm: f1(p.comm), itl: f1(p.total), tps0: f1(1000 / p.total), dom: "<b>" + lc(NAME[dominant(p)]) + "</b>", pc: fMs((pf.lin + pf.att) * 1e3), att: Math.round(pf.att / (pf.lin + pf.att) * 100), chk: Math.ceil(e.I / CHUNK) === 1 ? S.chunkOne : T("chunkMany", { n: Math.ceil(e.I / CHUNK) }), wr: fMs(pf.wr * 1e3), pn: fMs(pf.comm * 1e3), ttft: r ? fMs(r.TTFT) : "—", itl2: r ? f1(r.ITL) : "—", tps: r ? f1(r.TPS) : "—", agg: r ? f1(r.TPS * Math.min(e.C, r.Bm)) : "—", e2e: r ? fMs(r.E2E) : "—", bm: r ? (r.Bm >= 256 ? "256+" : r.Bm) : "—" });
      if (e.s2) { var r2 = serve(e.s2, e.I, e.O, e.C, "stag"), p2 = step(e.s2, Math.min(e.C, r2.Bm), e.I + e.O / 2, 1); h += T("wkRtx", { itl: f1(p2.total), tps0: f1(1000 / p2.total), dom: lc(NAME[dominant(p2)]), ttft: fMs(r2.TTFT), itl2: f1(r2.ITL), tps: f1(r2.TPS), e2e: fMs(r2.E2E), x: f1(DEV.rtx.bw / DEV.spark.bw / 2) }); }
      h += '</p><p class="ir-lesson">' + S["wkLesson" + e.k] + "</p>";
    });
    el.innerHTML = h;
  }
  var EXTRA = [];
  function upd() {
    if (root) { drawMap(); drawLedger(); }
    CH.forEach(function (f) { f(); });
    EXTRA.forEach(function (f) { f(); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-sel]"), function (el) { el.firstChild.nodeValue = selLine() + " — "; });
  }
  function toolNote() {
    var n = root && root.querySelector(".ir-toolnote");
    if (n) n.textContent = T("toolNote", { dense: FIT.dense, dense8: FIT.dense8, moe: FIT.moe, attn: FIT.attn, kv: FIT.kv, kvm: FIT.kvm, net: FIT.net });
  }

  function init() {
    root = document.querySelector(".ir-tool");
    if (root) {
      sDev = root.querySelector("[data-ir-ctl=dev]"); sMod = root.querySelector("[data-ir-ctl=mod]"); sQ = root.querySelector("[data-ir-ctl=q]"); sTp = root.querySelector("[data-ir-ctl=tp]"); bSp = root.querySelector("[data-ir-ctl=spec]");
      root.querySelector("[data-ir-lab=dev]").textContent = S.ctlDevice; root.querySelector("[data-ir-lab=mod]").textContent = S.ctlModel;
      root.querySelector("[data-ir-lab=q]").textContent = S.ctlWeights; root.querySelector("[data-ir-lab=tp]").textContent = S.ctlTp; root.querySelector("[data-ir-lab=spec]").textContent = S.ctlSpec;
      sDev.innerHTML = Object.keys(DEV).map(function (k) { return '<option value="' + k + '">' + DEV[k].name + "</option>"; }).join("");
      sMod.innerHTML = Object.keys(MOD).map(function (k) { return '<option value="' + k + '">' + MOD[k].name + "</option>"; }).join("");
      sQ.innerHTML = '<option value="bf16">' + S.qBf16 + '</option><option value="fp8">' + S.qFp8 + '</option><option value="fp4">' + S.qFp4 + "</option>";
      sDev.value = ST.dev; sMod.value = ST.mod; sQ.value = ST.q; bSp.textContent = S.specOff; syncTp();
      sDev.onchange = function () { ST.dev = sDev.value; ST.tp = fitTP(ST.dev, ST.mod, ST.q) || DEV[ST.dev].tps.slice(-1)[0]; syncTp(); upd(); };
      sMod.onchange = function () { ST.mod = sMod.value; ST.tp = Math.max(ST.tp, fitTP(ST.dev, ST.mod, ST.q) || ST.tp); syncTp(); upd(); };
      sQ.onchange = function () { ST.q = sQ.value; ST.tp = Math.max(ST.tp, fitTP(ST.dev, ST.mod, ST.q) || ST.tp); syncTp(); upd(); };
      sTp.onchange = function () { ST.tp = +sTp.value; upd(); };
      bSp.onclick = function () { ST.spec = !ST.spec; bSp.setAttribute("aria-pressed", ST.spec); bSp.textContent = ST.spec ? S.specOn : S.specOff; upd(); };
      var lg = root.querySelector(".ir-legend");
      lg.innerHTML = [["ir-c-floor", S.lgFloor], ["ir-c-w", S.lgW], ["ir-c-kv", S.lgKv], ["ir-c-fl", S.lgFl], ["ir-c-cm", S.lgCm], ["ir-c-q", S.lgQ]].map(function (a) { return '<span><i class="' + a[0] + '"></i>' + a[1] + "</span>"; }).join("");
      root.querySelector(".ir-mapnote").textContent = S.mapNote;
      toolNote();
    }
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-chart]"), function (fig) {
      var key = fig.getAttribute("data-ir-chart"), fn = CHARTS[key]; if (!fn) return;
      var wrap = fig.parentNode, capEl = wrap.querySelector(".ir-captext") || wrap.querySelector(".ir-cap");
      chart(fig, function () { return fn(function (t) { if (capEl) capEl.textContent = t; }); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-table=capacity]"), function (t) { EXTRA.push(function () { capTable(t); }); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-worked]"), function (t) { worked(t); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-sel]"), function (el) {
      el.textContent = "";
      el.appendChild(document.createTextNode(""));
      var a = document.createElement("a"); a.href = "#regime-explorer"; a.textContent = S.selLink; el.appendChild(a);
    });
    upd();
    if (window.fetch) {
      fetch("/assets/data/llm-estimates.json").then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        var f = j && (j.fitted_development || j.fitted); if (!f) return;
        FIT.dense = f.prefill_compute_efficiency_dense || FIT.dense; FIT.dense8 = f.prefill_compute_efficiency_dense8 || FIT.dense8; FIT.moe = f.prefill_compute_efficiency_moe || FIT.moe;
        FIT.attn = f.attention_compute_efficiency || FIT.attn; var k = f.kv_read_efficiency;
        if (typeof k === "number") { FIT.kv = FIT.kvm = k; } else if (k) { FIT.kv = k.dense || FIT.kv; FIT.kvm = k.moe || FIT.kvm; }
        if (f.network_exposed_share != null) FIT.net = f.network_exposed_share;
        toolNote();
        Array.prototype.forEach.call(document.querySelectorAll("[data-ir-worked]"), function (t) { worked(t); });
        upd();
      }).catch(function () {});
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
