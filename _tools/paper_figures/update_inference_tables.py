#!/usr/bin/env python3
"""Regenerate the inference paper's generated tables and its measurement appendices.

Every table between <!-- NAME --> and <!-- /NAME --> markers in
papers/how-llm-inference-works.md is written here from the stored data
(_tools/estimator_data/spark-long-prompt.json, spark-run-records.json) and the
estimator (_tools/llm_estimate.py). --check exits 1 when the paper is stale.
"""
import argparse
import json
import math
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import llm_estimate as le  # noqa: E402
import bench_store  # noqa: E402

PAPER = le.ROOT / 'papers/how-llm-inference-works.md'
RECORDS = le.HERE / 'estimator_data' / 'spark-run-records.json'
KINDS = {'synthetic': 'padded', 'document': 'real document', 'code': 'code', 'bridge': '128-token bridge'}
NOMINAL = [1024, 4096, 8192, 16384, 32768, 65536]
# counter cells at one user with 256-token answers: label -> nominal prompt length
COUNTER_CELLS = {'on-S1on': 1024, 'on-A4': 4096, 'on-A16': 16384, 'on-D1': 32768, 'on-A64': 65536}
SHORT = {'qwen3.8-27b_1spark_nvfp4_sglang_dflash2_ult': 'Qwen3.8-27B NVFP4, SGLang, DFlash2',
         'qwen3.8-flash-next_1spark_nvfp4_sglang': 'Qwen3.8-Flash-Next NVFP4, SGLang, MTP',
         'minimax-m3.1-flash_4spark_nvfp4_vllm_tp4': 'MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark',
         'mimo-v2.6-flash-rl_2spark_fp4_vllm_256k': 'MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash',
         'mimo-v2.6-flash-rl_4spark_fp4_vllm_500k': 'MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash',
         'inkling-2-mini_1spark_mxfp8_vllm': 'Inkling-2-Mini MXFP8, vLLM, DSpark',
         'deepseek-v4.1-flash-1017_4spark_fp8_vllm_tp4': 'DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark',
         'qwen3.8-27b_1spark_nvfp4_vllm_c1': 'Qwen3.8-27B NVFP4, vLLM v0.32',
         'qwen3.8-27b_1spark_nvfp4_vllm034': 'Qwen3.8-27B NVFP4, vLLM v0.34',
         'qwen3.8-27b_1spark_fp8_vllm034': 'Qwen3.8-27B FP8, vLLM v0.34'}


def nominal(n):
    for x in NOMINAL:
        if abs(n - x) / x < 0.12:
            return x
    return None


def _put(text, name, lines):
    left, right = f'<!-- {name} -->', f'<!-- /{name} -->'
    start, end = text.index(left) + len(left), text.index(right)
    return text[:start] + '\n\n' + '\n'.join(lines) + '\n\n' + text[end:]


def score(pts):
    """Share within a factor 1.2, median error factor, middle 80%."""
    r = [math.log(p['meas'] / p['pred']) for p in pts]
    if not r:
        return None
    return dict(n=len(r), within=sum(abs(x) <= math.log(1 + le.BAND) for x in r) / len(r),
                factor=math.exp(st.median(abs(x) for x in r)),
                q10=math.exp(le.q(r, 0.10)), q90=math.exp(le.q(r, 0.90)),
                models=len({p['model'] for p in pts}),
                macro=st.mean(sum(abs(math.log(p['meas'] / p['pred'])) <= math.log(1 + le.BAND) for p in g) / len(g)
                              for g in _by_model(pts).values()))


def _by_model(pts):
    out = {}
    for p in pts:
        out.setdefault(p['model'], []).append(p)
    return out


def short_score(z):
    return '—' if not z else f"{z['within']:.0%} · ×{z['factor']:.2f}"


class Ctx:
    def __init__(self):
        self.doc = json.loads(le.DATA.read_text())
        self.rec = json.loads(RECORDS.read_text())['configs']
        self.rows = {r['id']: r for r in bench_store.load_llm()['benchmarks']}
        # Section 9 describes the first batch and v1.0, fitted on it
        self.configs = le.load_measurements(self.rows, '1.0')
        self.by_key = {c['key']: c for c in self.configs}
        self.cfg = {c['key']: c for c in self.doc['configs']}
        self.result = json.loads(le.OUT.read_text())
        self.checks = self.validate()
        self.prosp = SecondBatch(self.rows)
        self.eff = le.fit_ttft(self.configs)
        self.eff_kv = le.fit_kv(self.configs)[0]
        self.acc = le.accept_table(self.configs)
        self.ranges = {k: [math.exp(v) for v in b] for k, b in le.range_bands(self.configs, self.checks).items()}
        self.external = le.external_checks(self.eff, '1.0')

    def validate(self, **kw):
        ch, _ = le.validate(self.configs, le.fit_ttft(self.configs), le.fit_kv(self.configs)[0], **kw)
        for pts in ch.values():
            for p in pts:
                p['model'] = self.by_key[p['config']]['model'].row.get('model')
        return ch

    def label(self, key):
        c = self.cfg[key]
        spec = f", {c['spec_method']}, {c['draft_len']} drafted" if c.get('spec_method') else ', no speculation'
        eng = c['engine'] + (' v0.34' if 'vllm034' in key else ' v0.32' if key.endswith('vllm_c1') else '')
        return f"{c['model']}, {c['quantization']}, {c['device']}, TP{c['tp']}, {eng}{spec}"

    def spec_row(self, key):
        r = self.by_key[key]['row']
        return bool(r and r.get('mtp'))


# ------------------------------------------------------------------ Section 13
def fitted_table(x, text):
    f = x.result['fitted']
    a, k = x.eff, x.eff_kv
    rows = ['| Effective share | Symbol | v1.0 (first batch) | v1.1 (both batches, the Explorer) |', '| --- | --- | ---: | ---: |',
            f"| Dense matrix multiplies, FP4 weights, of the FP4 peak | e_dense4 | {a['dense']:.3f} | {f['prefill_compute_efficiency_dense']:.3f} |",
            f"| Dense matrix multiplies, other weights, of their compute peak | e_dense8 | {a['dense8']:.3f} | {f['prefill_compute_efficiency_dense8']:.3f} |",
            f"| MoE matrix multiplies, of the weight format's peak in v1.0 and the BF16 peak in v1.1 | e_moe | {a['moe']:.3f} | {f['prefill_compute_efficiency_moe']:.3f} |",
            f"| Attention, of the BF16 peak | e_attn | {a['attn']:.3f} | {f['attention_compute_efficiency']:.3f} |",
            f"| Exposed share of the prefill all-reduce time | e_comm | {a['link']:.3f} | {f['network_exposed_share']:.1f} (upper bound) |",
            f"| Cache reads, of datasheet bandwidth, dense models | e_kv | {k['dense']:.3f} | {f['kv_read_efficiency']['dense']:.3f} |",
            f"| Cache reads, of datasheet bandwidth, MoE models | e_kv | {k['moe']:.3f} | {f['kv_read_efficiency']['moe']:.3f} |"]
    return _put(text, 'FITTED_TABLE', rows)


# ------------------------------------------------------------------ Section 14
def software_table(x, text):
    rows = ['| Configuration | Engine | KV cache | Prefill chunk (tokens) | Memory fraction | Speculation |',
            '| --- | --- | --- | ---: | ---: | --- |']
    for key, c in x.cfg.items():
        s = x.rec[key]['software']
        eng = s['engine'].replace('sglang', 'SGLang').replace('vllm', 'vLLM')
        ver = s.get('engine_version') or ''
        ver = ver if ver and len(ver) < 16 else ('development build' if ver else '')
        kv = {'fp8': 'FP8', 'bf16': 'BF16'}[c['kv_cache_dtype']] + (' (auto)' if str(s.get('kv_cache_dtype_launched')).lower() in ('auto', 'none', 'null') else '')
        ch = f"{c['prefill_chunk']:,}" if c.get('prefill_chunk') and s.get('prefill_chunk_tokens') else 'default'
        sp = s.get('speculative')
        spec = f"{c['spec_method']}, {c['draft_len']} drafted" if sp else 'none'
        mf = s.get('memory_fraction')
        rows.append(f"| {SHORT[key]} | {eng} {ver} | {kv} | {ch} | {mf if mf is not None else 'default'} | {spec} |")
    return _put(text, 'SOFTWARE_TABLE', rows)


def spread_table(x, text):
    rows = ['| Configuration | Cells | Requests per cell | TTFT max ÷ min, padded (median) | TTFT max ÷ min, documents and code (median) | ITL max ÷ min (median) | Widest TTFT cell |',
            '| --- | ---: | --- | ---: | ---: | ---: | --- |']
    allp, alld = [], []
    for key in x.cfg:
        cells = x.rec[key]['cells']
        def ratio(v):
            return v['max'] / v['min'] if v and v.get('min') else None
        pad = [ratio(c['ttft_ms']) for c in cells if c['kind'] == 'synthetic' and c['n_requests'] > 1 and ratio(c['ttft_ms'])]
        doc = [ratio(c['ttft_ms']) for c in cells if c['kind'] != 'synthetic' and c['n_requests'] > 1 and ratio(c['ttft_ms'])]
        itl = [ratio(c['itl_ms']) for c in cells if c.get('itl_ms') and c['n_requests'] > 1 and ratio(c['itl_ms'])]
        allp += pad
        alld += doc
        nreq = sorted({c['n_requests'] for c in cells})
        worst = max((c for c in cells if c['n_requests'] > 1 and ratio(c['ttft_ms'])), key=lambda c: ratio(c['ttft_ms']))
        excluded = any(v[2] is None and v[4] == worst['spec_on'] and v[5] == worst['kind'] and v[1] == worst['output_tokens']
                       and nominal(v[0]) == nominal(worst['prompt_tokens'][0]) for v in x.cfg[key]['cells'])
        w = (f"×{ratio(worst['ttft_ms']):.2f} ({KINDS[worst['kind']] if worst['kind'] in KINDS else worst['kind']}, "
             f"{worst['prompt_tokens'][0]:,} tokens, speculation {'on' if worst['spec_on'] else 'off'}"
             f"{'; TTFT excluded from fit and validation' if excluded else ''})")
        rows.append(f"| {SHORT[key]} | {len(cells)} | {'–'.join(str(n) for n in (nreq[0], nreq[-1])) if len(nreq) > 1 else nreq[0]} | "
                    f"{'×%.2f' % st.median(pad) if pad else '—'} | {'×%.2f' % st.median(doc) if doc else '—'} | {'×%.2f' % st.median(itl) if itl else '—'} | {w} |")
    rows.append(f"| **All** | | | **×{st.median(allp):.2f}** | **×{st.median(alld):.2f}** | | |")
    return _put(text, 'SPREAD_TABLE', rows)


def bridge_table(x, text):
    rows = ['| Configuration | Published row | Explorer protocol, with the first batch | Unique-prefix 128-token cell | Unique-prefix ÷ anchor |',
            '| --- | ---: | ---: | ---: | ---: |']
    for key, c in x.cfg.items():
        cells = [dict(zip(x.doc['columns'], v)) for v in c['cells']]
        br = [v for v in cells if v['kind'] == 'bridge']
        if not br:
            continue
        a = le.anchor(x.rows[c['row']])['ttft_ms']
        rerun = [b for b in (x.rec[key].get('explorer_protocol_bridges') or []) if b['concurrency'] == 1]
        rr = f"{rerun[0]['ttft_ms_mean']:,.0f} ms" if rerun else '—'
        rows.append(f"| {SHORT[key]} | {a:,.0f} ms | {rr} | {br[0]['ttft_ms']:,.0f} ms | ×{br[0]['ttft_ms'] / le.anchor(x.rows[c.get('anchor_row') or c['row']])['ttft_ms']:.2f} |")
    return _put(text, 'BRIDGE_TABLE', rows)


def _padded_means(c, spec):
    out = {}
    for v in c['cells']:
        if v['kind'] != 'synthetic' or v['spec_on'] != spec or not v['ttft_ms']:
            continue
        n = nominal(v['prompt_tokens'])
        if n:
            out.setdefault(n, []).append(v['ttft_ms'])
    return {n: st.mean(v) for n, v in out.items()}


def prefill_table(x, text):
    rows = ['| Configuration | 128 (anchor) | 1K | 4K | 16K | 32K | 64K | Anchor share of TTFT at 4K |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for c in x.configs:
        if not c['row'] or c['key'].endswith('vllm_c1'):
            continue
        spec = x.spec_row(c['key'])
        m = _padded_means(c, spec)
        if len(m) < 3:
            continue
        a = le.anchor_of(c)['ttft_ms']
        f = lambda n: f"{m[n] / 1000:.2f} s" if n in m else '—'
        share = f"{a / m[4096]:.0%}" if 4096 in m else '—'
        rows.append(f"| {SHORT[c['key']]}{', speculation on' if spec else ''} | {a / 1000:.2f} s | {f(1024)} | {f(4096)} | {f(16384)} | {f(32768)} | {f(65536)} | {share} |")
    return _put(text, 'PREFILL_TABLE', rows)


def spec_prefill_table(x, text):
    rows = ['| Configuration | 1K | 4K | 16K | 32K | 64K |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for c in x.configs:
        on, off = _padded_means(c, True), _padded_means(c, False)
        common = [n for n in (1024, 4096, 16384, 32768, 65536) if n in on and n in off]
        if not common:
            continue
        rows.append(f"| {SHORT[c['key']]} | " + ' | '.join(f"×{on[n] / off[n]:.2f}" if n in common else '—' for n in (1024, 4096, 16384, 32768, 65536)) + ' |')
    return _put(text, 'SPEC_PREFILL_TABLE', rows)


def decode_depth_table(x, text):
    eff_kv = x.eff_kv
    rows = ['| Configuration | KV cache (as run) | ITL near 1K, speculation off | ITL near 32K, speculation off | Change | Modelled KV-read increase |',
            '| --- | --- | ---: | ---: | ---: | ---: |']
    for c in x.configs:
        off = sorted((v for v in c['cells'] if not v['spec_on'] and v['itl_ms'] and v['kind'] != 'bridge'
                      and v['prompt_tokens'] > 192), key=lambda v: v['prompt_tokens'])
        lo = [v for v in off if v['prompt_tokens'] < 1300]
        hi = [v for v in off if 30000 <= v['prompt_tokens'] <= 38000]
        if not lo or not hi:
            continue
        b, t = lo[0], hi[0]
        m = c['model']
        d = (le.kv_time(m, t['prompt_tokens'] + t['output_tokens'] / 2, eff_kv)
             - le.kv_time(m, b['prompt_tokens'] + b['output_tokens'] / 2, eff_kv)) * 1e3
        rows.append(f"| {SHORT[c['key']]} | {c['model'].kv_dtype.upper()} | {b['itl_ms']:.1f} ms | {t['itl_ms']:.1f} ms | "
                    f"{100 * (t['itl_ms'] / b['itl_ms'] - 1):+.1f}% | +{d:.1f} ms |".replace('| -', '| −'))
    return _put(text, 'DECODE_DEPTH_TABLE', rows)


def spec_onoff_table(x, text):
    rows = ['| Configuration | Tokens per step | ITL, speculation off | ITL, speculation on | Speed-up |', '| --- | ---: | ---: | ---: | ---: |']
    order = sorted((c for c in x.configs if x.cfg[c['key']].get('tokens_per_step')),
                   key=lambda c: -x.cfg[c['key']]['tokens_per_step'])
    for c in order:
        near = [v for v in c['cells'] if v['kind'] == 'synthetic' and v['itl_ms'] and 900 <= v['prompt_tokens'] <= 1200]
        on = [v['itl_ms'] for v in near if v['spec_on']]
        off = [v['itl_ms'] for v in near if not v['spec_on']]
        if not on or not off:
            continue
        rows.append(f"| {SHORT[c['key']]} | {x.cfg[c['key']]['tokens_per_step']:.2f} | {st.mean(off):.1f} ms | {st.mean(on):.1f} ms | {st.mean(off) / st.mean(on):.2f}× |")
    return _put(text, 'SPEC_ONOFF_TABLE', rows)


def tokens_per_step_table(x, text):
    rows = ['| Configuration | 1K | 4K | 16K | 32K | 64K |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key, c in x.cfg.items():
        cnt = x.rec[key].get('spec_counters') or []
        if not cnt or not x.spec_row(key):
            continue
        by = {}
        for v in cnt:
            n = COUNTER_CELLS.get(v['label'])
            if n and v.get('tokens_per_step'):
                by.setdefault(n, {})[v.get('session')] = v['tokens_per_step']
        def pick(n):
            s = by.get(n)
            if not s:
                return '—'
            val = s.get('campaign-1', next(iter(s.values())))
            return f"{val:.2f}"
        rows.append(f"| {SHORT[key]} | " + ' | '.join(pick(n) for n in (1024, 4096, 16384, 32768, 65536)) + ' |')
    return _put(text, 'TOKENS_PER_STEP_TABLE', rows)


def spec_ratio_table(x, text):
    ratios = le.spec_ratios(x.configs)
    rows = ['| Configuration | Benchmark prompts made longer | Technical documents | Code |', '| --- | ---: | ---: | ---: |']
    for key, r in ratios.items():
        vals = [r['by_kind'].get(k) for k in ('synthetic', 'document', 'code')]
        rows.append(f"| {SHORT[key]} | " + ' | '.join(f'{v:.2f}' if v is not None else '—' for v in vals) + ' |')
    med = [st.median(r['by_kind'][k] for r in ratios.values() if k in r['by_kind']) for k in ('synthetic', 'document', 'code')]
    rows.append('| **Median** | ' + ' | '.join(f'**{v:.2f}**' for v in med) + ' |')
    return _put(text, 'SPEC_RATIO_TABLE', rows)


def spec_residual_table(x, text):
    acc = x.acc
    rows = ['| Prompt bucket | Runtime residual factor ρ(N) |', '| --- | ---: |']
    for n, v in sorted(acc.items(), key=lambda kv: int(kv[0])):
        rows.append(f"| {int(n):,} | {v:.3f} |")
    return _put(text, 'SPEC_RESIDUAL_TABLE', rows)


# ------------------------------------------------------------------ Section 15
GROUPS = [('Length (32K–74K from ≤18K)', 'TTFT', 'length', lambda p: p['metric'] == 'ttft'),
          ('Length', 'TPS, speculation off', 'length', lambda p: p['metric'] == 'tps_plain'),
          ('Length', 'TPS, speculation on', 'length', lambda p: p['metric'] == 'tps'),
          ('Transfer (whole model left out)', 'TTFT, MoE', 'transfer', lambda p: p['metric'] == 'ttft'),
          ('Transfer', 'TPS, speculation off', 'transfer', lambda p: p['metric'] == 'tps_plain'),
          ('Transfer', 'TPS, speculation on, padded prompts', 'transfer', lambda p: p['metric'] == 'tps' and p['kind'] == 'synthetic'),
          ('Transfer', 'TPS, speculation on, documents and code', 'transfer', lambda p: p['metric'] == 'tps' and p['kind'] != 'synthetic')]


def results_table(x, text):
    rows = ['| Test | Metric | Points | Models | Within ×1.2 | Mean over models | Median error | Middle 80% of measured ÷ predicted |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |']
    for test, label, grp, sel in GROUPS:
        z = score([p for p in x.checks[grp] if sel(p)])
        if z:
            rows.append(f"| {test} | {label} | {z['n']} | {z['models']} | {z['within']:.0%} | {z['macro']:.0%} | ×{z['factor']:.2f} | ×{z['q10']:.2f} to ×{z['q90']:.2f} |")
    text = _put(text, 'RESULTS_TABLE', rows)
    # counts quoted beside the table
    slow = [p for p in x.checks['length_slower_builds'] + x.checks['transfer_slower_builds']]
    other = x.checks['length_other_spec'] + x.checks['transfer_other_spec']
    z = score([p for p in x.checks['transfer'] if p['metric'] == 'ttft'])
    within = lambda pts: sum(abs(math.log(p['meas'] / p['pred'])) <= math.log(1 + le.BAND) for p in pts)
    same = [p for p in slow if p['metric'] == 'ttft']
    dense = [p for p in x.checks['untestable'] if p['metric'] == 'ttft']
    rows = [f"Reported apart in Appendix C, not scored: {len(slow)} TTFT points of the slower Qwen3.8-27B SGLang build"
            f" ({len(same)} with the row's speculation setting, {within(same)} of them within ×1.2), and"
            f" {len(other)} TTFT cells measured with the other speculation setting than their row, which the estimate does not describe."
            f" Not scored or listed: {len(dense)} dense TTFT transfer predictions. With one dense model measured, leaving it out leaves no dense data to fit."]
    return _put(text, 'RESULTS_NOTE', rows)


def _variant(x, ablate=(), overlap=False, kv_recorded=True, flat_residual=False, bridge=False):
    le.ABLATE, le.PREFILL_OVERLAP = frozenset(ablate), overlap
    saved = {}
    if not kv_recorded:
        for c in x.configs:
            saved[c['key']] = c['model'].kv_traffic_per_token
            c['model'].kv_traffic_per_token /= le.KV_BYTES[c['model'].kv_dtype]
    orig = le.accept_table
    if flat_residual:
        le.accept_table = lambda *a, **k: {1024: 1.0}
    try:
        return x.validate(bridge=bridge)
    finally:
        le.ABLATE, le.PREFILL_OVERLAP, le.accept_table = frozenset(), False, orig
        for c in x.configs:
            if c['key'] in saved:
                c['model'].kv_traffic_per_token = saved[c['key']]


COLS = [('TTFT, length', 'length', lambda p: p['metric'] == 'ttft'),
        ('TTFT, transfer', 'transfer', lambda p: p['metric'] == 'ttft'),
        ('TPS spec on, length', 'length', lambda p: p['metric'] == 'tps'),
        ('TPS spec on, transfer, padded', 'transfer', lambda p: p['metric'] == 'tps' and p['kind'] == 'synthetic'),
        ('TPS spec off, length', 'length', lambda p: p['metric'] == 'tps_plain')]


def ablation_table(x, text):
    rows = ['| Variant (refitted) | ' + ' | '.join(c[0] for c in COLS) + ' |', '| --- |' + ' ---: |' * len(COLS)]
    for label, kw in [('**Estimator (v1.0)**', {}),
                      ('Compute overlapped with the weight sweep: the larger of the two per chunk', dict(overlap=True)),
                      ('No attention term', dict(ablate={'no_attn'})),
                      ('One weight sweep per prompt, not per chunk', dict(ablate={'one_sweep'})),
                      ('No prefill communication term', dict(ablate={'no_comm'})),
                      ('Every run modelled with an FP8 cache', dict(kv_recorded=False)),
                      ('No speculative residual table, ρ(N) = 1', dict(flat_residual=True))]:
        ch = _variant(x, **kw)
        rows.append(f"| {label} | " + ' | '.join(short_score(score([p for p in ch[g] if s(p)])) for _, g, s in COLS) + ' |')
    return _put(text, 'ABLATION_TABLE', rows)


def choices_table(x, text):
    """Each choice reverted, refitted and rescored on the first batch."""
    def nominal_bytes(row, feats, q):
        return feats['total_params'] * le.BYTES_PER_PARAM.get(q, 2) + feats.get('lm_head_params', 0) * 2
    def run(patch=None, rebuild=False, **kw):
        saved = (le.FASTEST_BUILD_ONLY, le.KV_FIT, le.window_flops, le.swept_weight_bytes, x.configs)
        try:
            if patch:
                patch()
            if rebuild:
                x.configs = le.load_measurements(x.rows, '1.0')
                for c in x.configs:
                    c['model'].chunk = le.CHUNK
            return _variant(x, **kw)
        finally:
            le.FASTEST_BUILD_ONLY, le.KV_FIT, le.window_flops, le.swept_weight_bytes, x.configs = saved
    cases = [('v1.0', '—', {}),
             ('Arithmetic plus sweep', 'the longer of the two', dict(overlap=True)),
             ('One sweep per chunk', 'one per prompt', dict(ablate={'one_sweep'})),
             ('Communication term', 'none', dict(ablate={'no_comm'})),
             ('Both of the above', 'no communication, one sweep', dict(ablate={'one_sweep', 'no_comm'})),
             ('Faster build sets dense prefill', 'every build fitted together', dict(patch=lambda: setattr(le, 'FASTEST_BUILD_ONLY', False))),
             ("Swept bytes from the checkpoint, each run's own chunk", 'bytes from the parameter count, 8,192-token chunks',
              dict(patch=lambda: setattr(le, 'swept_weight_bytes', nominal_bytes), rebuild=True)),
             ('Cache share: median by class', 'one least-squares share', dict(patch=lambda: setattr(le, 'KV_FIT', 'pooled'))),
             ('Windows cost as they fill', 'windows always full', dict(patch=lambda: setattr(le, 'window_flops', lambda f, a, b: f['lin_attn'] * (b - a))))]
    rows = ['| Choice in v1.0 | Alternative | TTFT, length | TTFT, transfer |', '| --- | --- | ---: | ---: |']
    for choice, alt, kw in cases:
        ch = run(**kw)
        rows.append(f'| {choice} | {alt} | ' + ' | '.join(short_score(score([p for p in ch[g] if s(p)])) for _, g, s in COLS[:2]) + ' |')
    return _put(text, 'CHOICES_TABLE', rows)


def _slope(c, maxn=None):
    spec = bool(c['row'] and c['row'].get('mtp'))
    pts = [(v['prompt_tokens'], v['ttft_ms']) for v in c['cells'] if v['kind'] == 'synthetic' and v['ttft_ms']
           and v['spec_on'] == spec and v['prompt_tokens'] >= 900 and (maxn is None or v['prompt_tokens'] <= maxn)]
    if len(pts) < 2:
        return None
    mx, my = st.mean(a for a, _ in pts), st.mean(b for _, b in pts)
    return sum((a - mx) * (b - my) for a, b in pts) / sum((a - mx) ** 2 for a, _ in pts)


def baseline_table(x, text):
    ch = x.checks
    def const(p):
        a = le.anchor_of(x.by_key[p['config']])
        if p['metric'] == 'tps_plain':
            c = x.by_key[p['config']]
            if c['row'].get('mtp'):     # spec-off cells of a speculative row start from their shortest point
                off = sorted((v for v in c['cells'] if not v['spec_on'] and v['itl_ms'] and v['kind'] != 'bridge'
                              and v['prompt_tokens'] > 192), key=lambda v: v['prompt_tokens'])
                return dict(p, pred=1000 / off[0]['itl_ms'])
        return dict(p, pred=a['ttft_ms'] if p['metric'] == 'ttft' else 1000 / a['itl_ms'])
    def linear(p, test):
        c = x.by_key[p['config']]
        if test == 'length':
            s = _slope(c, 18000)
        else:
            cls = c['model'].f['moe']
            s = st.median(v for v in (_slope(o) for o in x.configs if o['row'] and o['model'].f['moe'] == cls
                                      and o['model'].row.get('model') != c['model'].row.get('model')) if v)
        return dict(p, pred=le.anchor_of(c)['ttft_ms'] + s * (p['n'] - le.ANCHOR_PROMPT)) if s else None
    def roof(p):
        c = x.by_key[p['config']]
        e = dict(dense=1.0, dense8=1.0, moe=1.0, attn=1.0, link=0.0)
        m = c['model']
        return dict(p, pred=le.anchor_of(c)['ttft_ms'] + (le.prefill_time(m, p['n'], e) - le.prefill_time(m, le.ANCHOR_PROMPT, e)) * 1e3)
    rows = ['| Test | Metric | Points | Constant anchor | Linear in length | Uncalibrated model at peak compute | Estimator |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
    for test, label, grp, sel in GROUPS:
        pts = [p for p in ch[grp] if sel(p)]
        if not pts:
            continue
        lin = rf = '—'
        if pts[0]['metric'] == 'ttft':
            lp = [v for v in (linear(p, grp) for p in pts) if v]
            lin = short_score(score(lp)) + ('' if len(lp) == len(pts) else f' ({len(lp)} points)')
            rf = short_score(score([roof(p) for p in pts]))
        rows.append(f"| {test.split(' (')[0]} | {label} | {len(pts)} | {short_score(score([const(p) for p in pts]))} | {lin} | {rf} | {short_score(score(pts))} |")
    return _put(text, 'BASELINE_TABLE', rows)


def ttft_analysis(x, text):
    hdr = ['| | Points | Within ×1.2 | Median error | Middle 80% of measured ÷ predicted |', '| --- | ---: | ---: | ---: | --- |']
    def row(label, z):
        return f"| {label} | {z['n']} | {z['within']:.0%} | ×{z['factor']:.2f} | ×{z['q10']:.2f} to ×{z['q90']:.2f} |"
    # a) overlap, with Explorer anchors and with unique-prefix bridges
    rows = list(hdr)
    for bridge, alabel in ((False, 'Explorer anchors'), (True, 'unique-prefix anchors where measured')):
        for overlap, flabel in ((True, 'max()'), (False, 'sum (v1.0)')):
            ch = _variant(x, overlap=overlap, bridge=bridge)
            t = [p for p in ch['transfer'] if p['metric'] == 'ttft']
            rows.append(row(f'{flabel}, {alabel}: transfer, all lengths', score(t)))
            rows.append(row(f'{flabel}, {alabel}: transfer, ~1K prompts', score([p for p in t if p['n'] < 2000])))
    text = _put(text, 'TTFT_OVERLAP_TABLE', rows)
    # b) by held-out model
    t = [p for p in x.checks['transfer'] if p['metric'] == 'ttft']
    rows = ['| Held-out configuration | Points | Within ×1.2 | Median measured ÷ predicted, padded | Median, documents and code |', '| --- | ---: | ---: | ---: | ---: |']
    for key in sorted({p['config'] for p in t}):
        pts = [p for p in t if p['config'] == key]
        z = score(pts)
        def med(sel):
            v = [p['meas'] / p['pred'] for p in pts if sel(p)]
            return f"×{st.median(v):.2f}" if v else '—'
        rows.append(f"| {SHORT[key]} | {z['n']} | {z['within']:.0%} | {med(lambda p: p['kind'] == 'synthetic')} | {med(lambda p: p['kind'] != 'synthetic')} |")
    text = _put(text, 'TTFT_BY_MODEL_TABLE', rows)
    # c) what the 128-token TTFT contains
    eff = le.fit_ttft(x.configs)
    rows = ['| Configuration | Measured 128-token TTFT | Modelled weight sweep | Modelled 128-token compute | Compute share |', '| --- | ---: | ---: | ---: | ---: |']
    for c in x.configs:
        if not c['row'] or c['key'].endswith('vllm_c1'):
            continue
        m = c['model']
        read = m.weight_bytes_dev / (m.dev['bw'] * le.WEIGHT_READ_EFF) * 1e3
        comp = le.prefill_time(m, le.ANCHOR_PROMPT, eff) * 1e3 - read
        a = le.anchor_of(c)['ttft_ms']
        rows.append(f"| {SHORT[c['key']]} | {a:,.0f} ms | {read:,.0f} ms | {comp:,.0f} ms | {comp / a:.0%} |")
    text = _put(text, 'ANCHOR_COMPUTE_TABLE', rows)
    # d) one own longer measurement per configuration, scored on identical cells
    rows = list(hdr)
    ident = lambda p: (p['config'], p['n'], p['kind'], round(p['meas'], 3))
    for n in (4096, 16384):
        pts = le.one_point_check(x.configs, n)
        for p in pts:
            p['model'] = x.by_key[p['config']]['model'].row.get('model')
        for kinds, label in ((('synthetic',), 'padded prompts'), (('synthetic', 'document', 'code'), 'all prompt kinds')):
            cal = [p for p in pts if p['kind'] in kinds]
            keys = {ident(p) for p in cal}
            base = [p for p in t if ident(p) in keys]
            rows.append(row(f'{n // 1024}K cell held back, {label}: whole-model transfer only', score(base)))
            rows.append(row(f'{n // 1024}K cell used, {label}: plus one own padded cell at {n // 1024}K', score(cal)))
    return _put(text, 'ONE_POINT_TABLE', rows)


def range_table(x, text):
    ranges = [('TTFT, MoE', 'ttft_moe', 'a model left out', 'a model left out'),
              ('TTFT, dense', 'ttft_dense', 'length test, one dense model', 'a model left out, four dense models'),
              ('TPS, speculation on, own ratio', 'tps_spec_own', 'length test, padded prompts', 'length test, padded prompts'),
              ('TPS, speculation on, pooled ratio', 'tps_spec_pooled', 'a model left out, padded prompts', 'a model left out, padded prompts'),
              ('TPS, speculation off', 'tps_plain', 'length test', 'length test')]
    rows = ['| Estimate | v1.0 | v1.1, shown in the Explorer | Errors it comes from |', '| --- | --- | --- | --- |']
    for label, key, s0, s1 in ranges:
        a, b = x.ranges[key]
        lo, hi = x.result['range_factors'][key]
        rows.append(f"| {label} | ×{a:.2f} to ×{b:.2f} | ×{lo:.2f} to ×{hi:.2f} | {s0 if s0 == s1 else 'v1.0: ' + s0 + '. v1.1: ' + s1} |")
    return _put(text, 'RANGE_TABLE', rows)


# ------------------------------------------------------------------ Section 16
def external_table(x, text):
    rows = ['| Configuration, 8K-token prompt, one user | Measured TTFT | Modelled prefill, v1.0 | Measured ÷ modelled, v1.0 | Modelled prefill, v1.1 | Measured ÷ modelled, v1.1 |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for e0, e1 in zip(x.external, x.result['validation']['external_inferencex']):
        link = 'over PCIe, ' if e1['device'] == 'RTX PRO 6000' else ''
        rows.append(f"| {e1['model']}, {e1['device']}, TP{e1['tp']}, {link}{e1['engine']} | {e1['measured_ms']:,.1f} ms | {e0['predicted_ms']:,} ms | {e0['ratio']:.2f} | {e1['predicted_ms']:,} ms | {e1['ratio']:.2f} |")
    return _put(text, 'EXTERNAL_TABLE', rows)


# ------------------------------------------------------------------ Appendices B and C
def appendices(x, text):
    b = ['', 'Every cell the estimator uses, including repeats, in source order. The run records also hold cells it does not use: an acceptance ladder of 2 December with 7–27% of prompt tokens served from cache (Section 8.3), one further document cell and several 128-token repeats. One user; each value is the mean of two or three requests (their spread is in Section 8.4 and the run records). Padded, real-document and code prompts are described in Section 8.2; a 128-token bridge is a unique-prefix measurement of the row\'s own build (Section 8.5). A dash is a value not measured, or one excluded with its cause kept in the source record. Decode speed is 1000 ÷ the stored ITL in milliseconds.', '',
         '| Configuration | Prompt tokens | Answer tokens | Speculation | Prompt | KV cache | TTFT (ms) | Decode (tok/s) |',
         '| --- | ---: | ---: | --- | --- | --- | ---: | ---: |']
    for c in x.doc['configs']:
        for i, cell in enumerate(c['cells']):
            v = dict(zip(x.doc['columns'], cell))
            tt = f"{v['ttft_ms']:,.0f}" if v['ttft_ms'] is not None else '—'
            tps = f"{1000 / v['itl_ms']:.1f}" if v['itl_ms'] else '—'
            b.append(f"| {x.label(c['key']) if i == 0 else ''} | {v['prompt_tokens']:,} | {v['output_tokens']:,} | {'on' if v['spec_on'] else 'off'} | {KINDS[v['kind']]} | {c['kv_cache_dtype'].upper() if i == 0 else ''} | {tt} | {tps} |")
    text = _put(text, 'APPENDIX_B', b)
    titles = [('length', 'Length extrapolation'), ('transfer', 'Whole-model transfer'),
              ('length_slower_builds', 'Length extrapolation: the slower SGLang build of Qwen3.8-27B'),
              ('transfer_slower_builds', 'Whole-model transfer: the slower SGLang build of Qwen3.8-27B'),
              ('length_other_spec', 'Length extrapolation: cells with the other speculation setting (diagnostic, not scored)'),
              ('transfer_other_spec', 'Whole-model transfer: cells with the other speculation setting (diagnostic, not scored)')]
    c = ['', 'Every leave-one-out and length-test point of Section 9.7, from v1.0. Predictions come from the held-out fit; measured TTFT is the stored mean and measured TPS is 1000 ÷ the stored ITL. The last column divides measured by predicted. The length test hides every cell above 18K tokens from every fit and evaluates 32K and above. Transfer hides every build and TP size of the model. Each check starts from the configuration\'s 128-token anchor, or from the build\'s own 128-token cell where the row was measured with another build; plain-decode length checks of speculative rows start from their shortest speculation-off point.', '']
    for key, title in titles:
        pts = x.checks.get(key) or []
        if not pts:
            continue
        c += ['**' + title + '**', '', '| Configuration | Metric | Speculation | Prompt tokens | Prompt | Predicted | Measured | Measured ÷ predicted |',
              '| --- | --- | --- | ---: | --- | ---: | ---: | ---: |']
        for p in sorted(pts, key=lambda p: (p['config'], p['metric'], p['n'], p['kind'])):
            metric = 'TTFT (ms)' if p['metric'].startswith('ttft') else 'TPS'
            row_spec = x.spec_row(p['config'])
            spec = {'ttft': row_spec, 'ttft_other_spec': not row_spec, 'tps': True, 'tps_plain': False}[p['metric']]
            c.append(f"| {x.label(p['config'])} | {metric} | {'on' if spec else 'off'} | {p['n']:,} | {KINDS[p['kind']]} | {p['pred']:,.1f} | {p['meas']:,.1f} | ×{p['meas'] / p['pred']:.2f} |")
        c.append('')
    return _put(text, 'APPENDIX_C', c[:-1])



# ------------------------------------------------------------------ Sections 10 and 11: the second batch
import estimator_validation as ev  # noqa: E402

TEST_NAME = {'T1': ('Gemma-4-31B NVFP4', 'dense'), 'T2': ('Qwen3-4B NVFP4', 'dense'), 'T3': ('Muse-Glimmer-30B BF16', 'dense'),
             'T4': ('Gemma-4-26B-A4B BF16', 'MoE'), 'T5': ('Qwen3.6-35B-A3B FP8', 'MoE'), 'T6': ('gpt-oss-120b MXFP4', 'MoE'),
             'T7': ('Gemma-4-31B NVFP4, TP2', 'dense'), 'T8': ('Qwen3.5-397B-A17B INT4, TP4', 'MoE'),
             'T9': ('GLM-5.3-Flash FP8, TP4', 'MoE'), 'T10': ('Qwen3-Coder-30B-A3B NVFP4', 'MoE')}
LR = math.log(1.2)


def _ratio(p):
    return p['meas'] / p['pred']


def _tkey(k):
    return int(k[1:])


class SecondBatch:
    """v1.0 on the second batch, from both anchors, and the state of v1.1."""
    def __init__(self, rows):
        self.rows = rows
        self.s10, self.s11 = ev.fit_state(rows, '1.0'), ev.fit_state(rows, '1.1')
        self.test, self.pub = ev.test_configs(rows), ev.test_configs(rows, 'published')
        self.by = {c['key']: c for c in self.test}
        self.p10 = [p for c in self.test for p in ev.predict_estimator(c, self.s10)]
        self.p10pub = {(p['config'], p['metric'], p['n']): p for c in self.pub for p in ev.predict_estimator(c, self.s10)}
        self.r10, _ = self.ranges(self.s10)
        self.r11, self.ch11 = self.ranges(self.s11)

    @staticmethod
    def ranges(state):
        ch, _ = le.validate(state['configs'], state['eff'], state['eff_kv'])
        return {k: [math.exp(v) for v in b] for k, b in le.range_bands(state['configs'], ch).items()}, ch

    def envelope(self, p, configs=None):
        return ev.place(p, {c['key']: c for c in (configs or self.test)}, self.r10)


def _ident(p, x):
    return 'T1' if p['config'] == 'T7' else p['config']


def second_batch_tables(x, text):
    P = x.prosp
    ident = {c['key']: c['identity'] for c in P.test}
    rows = ['| | Models | Cells | Within ×1.2 | Median error | Below / inside / above the range |', '| --- | ---: | ---: | ---: | ---: | --- |']
    for m, label in (('tps_plain', 'Plain decode, TPS'), ('tps', 'Speculative decode, TPS'), ('ttft', 'TTFT')):
        q = [p for p in P.p10 if p['metric'] == m]
        z = ev.score(q, ident)
        env = [P.envelope(p) for p in q]
        rows.append(f"| {label} | {z['identities']} | {z['cells']} | {z['pooled_within']:.0%} | ×{z['median_identity_factor']:.2f} | "
                    f"{env.count('below')} / {env.count('inside')} / {env.count('above')} |")
    text = _put(text, 'SECOND_BATCH_PRIMARY', rows)
    # the same forecasts from the two anchors, on the same cells
    rows = ['| | Anchor measured in the same session | Anchor from the published row |', '| --- | --- | --- |']
    for m, label in (('tps_plain', 'Plain decode'), ('tps', 'Speculative decode'), ('ttft', 'TTFT')):
        cols = []
        for pts, cfgs in ((P.p10, P.test), (list(P.p10pub.values()), P.pub)):
            q = [p for p in pts if p['metric'] == m]
            e = [abs(math.log(_ratio(p))) for p in q]
            ins = sum(P.envelope(p, cfgs) == 'inside' for p in q)
            cols.append(f"{sum(v <= LR for v in e)} of {len(q)} within ×1.2 · median error ×{math.exp(st.median(e)):.2f} · {ins} inside the range")
        rows.append(f"| {label} | {cols[0]} | {cols[1]} |")
    text = _put(text, 'TWO_ANCHORS', rows)
    rows = ['| Model | TTFT | Decode |', '| --- | --- | --- |']
    out = []
    for k in sorted({_ident(p, x) for p in P.p10}, key=_tkey):
        keys = ('T1', 'T7') if k == 'T1' else (k,)
        q = [p for p in P.p10 if p['config'] in keys]
        def part(m):
            v = [p for p in q if p['metric'] == m]
            if not v:
                return None
            b = math.exp(st.median(math.log(_ratio(p)) for p in v))
            w = sum(abs(math.log(_ratio(p))) <= LR for p in v)
            a = st.median(abs(p['meas'] - p['pred']) for p in v)
            return b, w, len(v), a
        tt = part('ttft')
        dm = 'tps' if any(p['metric'] == 'tps' for p in q) else 'tps_plain'
        dd = part(dm)
        name, cls = TEST_NAME[k]
        lab = f"{name.replace(', TP2', '')} ({'T1, T7' if k == 'T1' else k}), {cls}"
        out.append((tt[0], f"| {lab} | ×{tt[0]:.2f} · {tt[1]} of {tt[2]} · {tt[3] / 1000:.1f} s | "
                           f"{'speculative' if dm == 'tps' else 'plain'} ×{dd[0]:.2f} · {dd[1]} of {dd[2]} · {dd[3]:.1f} tok/s |"))
    rows += [r for _, r in sorted(out, reverse=True)]
    text = _put(text, 'SECOND_BATCH_BY_MODEL', rows)
    # baselines on the same cells
    base = {}
    for c in P.test:
        for k, v in ev.predict_baselines(c, P.s10).items():
            base.setdefault(k, []).extend(v)
    def cell(q):
        if not q:
            return '—'
        return f"{sum(abs(math.log(_ratio(p))) <= LR for p in q) / len(q):.0%} · ×{math.exp(st.median(abs(math.log(_ratio(p))) for p in q)):.2f}"
    rows = ['| | TTFT | Plain decode | Speculative decode |', '| --- | --- | --- | --- |',
            '| v1.0 | ' + ' | '.join(cell([p for p in P.p10 if p['metric'] == m]) for m in ('ttft', 'tps_plain', 'tps')) + ' |']
    for k, label in (('constant', 'Constant anchor'), ('linear', 'Linear in length'), ('roofline', 'Uncalibrated model at peak compute'),
                     ('unanchored', 'Calibrated, without the anchor')):
        rows.append(f'| {label} | ' + ' | '.join(cell([p for p in base[k] if p['metric'] == m]) for m in ('ttft', 'tps_plain', 'tps')) + ' |')
    text = _put(text, 'SECOND_BATCH_BASELINES', rows)
    rows = ['| | TTFT, published → test session | TPS, published → test session |', '| --- | --- | --- |']
    pub = {c['key']: c['row'] for c in P.pub}
    for c in sorted(P.test, key=lambda c: _tkey(c['key'])):
        a = le.anchor(pub[c['key']])
        f = c['row']['data_points'][0]
        rows.append(f"| {c['key']} {TEST_NAME[c['key']][0].split(' ')[0]} | {a['ttft_ms']:.0f} → {f['ttft_ms']:.0f} ms | {1000 / a['itl_ms']:.1f} → {f['tps']:.1f} |")
    text = _put(text, 'ANCHOR_DRIFT_TABLE', rows)
    # Appendix C: every scored cell
    rows = ['| Configuration | Metric | Prompt tokens | Predicted | Measured | Measured ÷ predicted | With the published anchor |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: |']
    met = {'ttft': 'TTFT (ms)', 'tps_plain': 'TPS, plain', 'tps': 'TPS, speculative'}
    for p in sorted(P.p10, key=lambda p: (_tkey(p['config']), ['ttft', 'tps_plain', 'tps'].index(p['metric']), p['n'])):
        q = P.p10pub[(p['config'], p['metric'], p['n'])]
        f = '{:,.0f}' if p['metric'] == 'ttft' else '{:.1f}'
        rows.append(f"| {p['config']}, {TEST_NAME[p['config']][0]} | {met[p['metric']]} | {p['n']:,} | {f.format(p['pred'])} | {f.format(p['meas'])} | ×{_ratio(p):.2f} | ×{_ratio(q):.2f} |")
    text = _put(text, 'SECOND_BATCH_CELLS', rows)
    # the Explorer's version: cross-validated scores, with each model left out
    ch = P.ch11
    moe = {c['key']: c['model'].f['moe'] for c in P.s11['configs']}
    mdl = {c['key']: c['model'].row.get('model') for c in P.s11['configs']}
    def sc(q):
        r = [math.log(_ratio(p)) for p in q]
        g = {}
        for p in q:
            g.setdefault(mdl[p['config']], []).append(abs(math.log(_ratio(p))) <= LR)
        return (f"| {len(q)} | {len(g)} | {sum(abs(v) <= LR for v in r) / len(r):.0%} | {st.mean(sum(v) / len(v) for v in g.values()):.0%} | "
                f"×{math.exp(st.median(abs(v) for v in r)):.2f} | ×{math.exp(le.q(r, .1)):.2f} to ×{math.exp(le.q(r, .9)):.2f} |")
    rows = ['| Test | Metric | Points | Models | Within ×1.2 | Mean over models | Median error | Middle 80% of measured ÷ predicted |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |']
    for test, tl in (('length', 'Length (32K and above from ≤18K)'), ('transfer', 'Whole model left out')):
        for label, sel in (('TTFT, dense', lambda p: p['metric'] == 'ttft' and not moe[p['config']]),
                           ('TTFT, MoE', lambda p: p['metric'] == 'ttft' and moe[p['config']]),
                           ('TPS, speculation off', lambda p: p['metric'] == 'tps_plain'),
                           ('TPS, speculation on, padded prompts', lambda p: p['metric'] == 'tps' and p['kind'] == 'synthetic')):
            q = [p for p in ch[test] if sel(p)]
            if q:
                rows.append(f'| {tl} | {label} ' + sc(q))
    text = _put(text, 'CV_TABLE', rows)
    # the MoE compute rate: each configuration fitted alone, and the two forms with a model left out
    s, name = P.s11, lambda k: TEST_NAME[k][0] if k in TEST_NAME else SHORT[k].split(',')[0] + (f", TP{x.cfg[k]['tp']}" if x.cfg[k]['tp'] > 1 else '')
    rows = ['| Configuration | Weights | MoE rate fitted to it alone, per Spark | Share of its format\'s peak |', '| --- | --- | ---: | ---: |']
    alone = []
    for c in s['configs']:
        m = c['model']
        if m.f['moe']:
            grid = [0.02 * 1.01 ** i for i in range(460)]
            e = min(grid, key=lambda v: sum(q * q for q in le.ttft_residuals([c], dict(s['eff'], moe=v))))
            rate = e * m.dev['peak']['bf16']
            alone.append((rate, f"| {name(c['key'])} | {m.q.replace('FP16', 'BF16') if m.q == 'FP16' else m.q} | {rate / 1e12:.0f} TFLOP/s | {rate / m.dev['peak'][le.dtype_of(m.q)]:.0%} |"))
    text = _put(text, 'MOE_RATE_TABLE', rows + [r for _, r in sorted(alone)])
    rows = ['| MoE compute rate | Share of cells within ×1.2 | Median error | Middle 80% of measured ÷ predicted |', '| --- | ---: | ---: | --- |']
    for one, label in ((False, "a share of each format's own peak (as v1.0)"), (True, 'one rate for every format (v1.1)')):
        cfgs = le.load_measurements(x.rows, '1.1')
        for c in cfgs:
            c['model'].moe_one_rate = one
        cc, _ = le.validate(cfgs, le.fit_ttft(cfgs), le.fit_kv(cfgs)[0])
        q = [p for p in cc['transfer'] if p['metric'] == 'ttft' and moe[p['config']]]
        v = [math.log(_ratio(p)) for p in q]
        rows.append(f"| {label} | {sum(abs(z) <= LR for z in v) / len(v):.0%} of {len(v)} | ×{math.exp(st.median(map(abs, v))):.2f} | ×{math.exp(le.q(v, .1)):.2f} to ×{math.exp(le.q(v, .9)):.2f} |")
    return _put(text, 'MOE_FORMS_TABLE', rows)


def worked_example(x, text):
    """One Explorer estimate taken apart, from the code that made it (v1.1)."""
    rid, n = 'gemma-4-31b_1spark_nvfp4_vllm_eugr', 16384
    row, S = x.rows[rid], x.prosp.s11
    m = le.Model(row, le.model_features(row['model']))
    f, e, d = m.f, S['eff'], m.dev
    lin = 2 * f['lin_params'] / (d['peak']['fp4'] * e['dense'])
    att = d['peak']['bf16'] * e['attn']
    read = m.weight_bytes_dev / (d['bw'] * le.WEIGHT_READ_EFF)
    chunks = lambda k: math.ceil(k / le.CHUNK)  # noqa: E731
    parts = [(f"Projections: 2 × {f['lin_params'] / 1e9:.1f}B parameters × tokens ÷ (500 TFLOP/s × {e['dense']:.3f})", lambda k: lin * k),
             (f"Attention, {f['layout']['full']} full layers: {f['pair_flops']:,.0f} × tokens² ÷ (125 TFLOP/s × {e['attn']:.3f})", lambda k: f['pair_flops'] * k * k / att),
             (f"Attention, {f['layout']['sliding']} layers with a 1,024-token window", lambda k: le.window_flops(f, 0, k) / att),
             (f"Weight sweeps: {m.weight_bytes_dev / 1e9:.1f} GB per chunk ÷ (273 GB/s × 0.8)", lambda k: read * chunks(k))]
    tot = [le.prefill_time(m, k, e) for k in (128, n)]
    assert all(abs(sum(g(k) for _, g in parts) - v) < 1e-9 for k, v in zip((128, n), tot))
    ms = lambda v: f"{v * 1e3:,.1f} ms" if v < 0.01 else f"{v * 1e3:,.0f} ms"  # noqa: E731
    a = le.anchor(row)
    dkv = (le.kv_time(m, n + 128, S['eff_kv']) - le.kv_time(m, 192, S['eff_kv'])) * 1e3
    itl = a['itl_ms'] + dkv
    q = next(p for p in x.result['rows'][rid]['points'] if p['n'] == n)
    ttft = a['ttft_ms'] + (tot[1] - tot[0]) * 1e3
    assert round(ttft) == q['ttft_ms'] and round(1000 / itl, 1) == q['tps'], 'worked example differs from the Explorer'
    held = sum(K * b for K, b in m.kv_held) - 192 * sum(b for _, b in m.kv_held)
    rows = ['| Step | At 128 tokens | At 16,384 tokens |', '| --- | ---: | ---: |'] + [f"| {l} | {ms(g(128))} | {ms(g(n))} |" for l, g in parts]
    rows += [f"| **Modelled prefill** | **{ms(tot[0])}** | **{ms(tot[1])}** |",
             f"| **TTFT** = measured {a['ttft_ms']:.0f} ms + ({tot[1] * 1e3:,.0f} − {tot[0] * 1e3:,.0f}) ms | {a['ttft_ms']:.0f} ms (measured) | **{ttft:,.0f} ms** (range {q['ttft_lo'] / 1e3:.1f} to {q['ttft_hi'] / 1e3:.1f} s) |",
             f"| Cache read added per token: {m.kv_traffic_per_token * (n + 128 - 192) / 1e9:.2f} GB on full layers and {held / 1e9:.2f} GB until the windows are full ÷ (273 GB/s × {S['eff_kv']['dense']:.3f}) | — | {dkv:.2f} ms |",
             f"| **TPS** = 1 ÷ (measured {a['itl_ms']:.2f} ms + {dkv:.2f} ms) | {1000 / a['itl_ms']:.1f} tok/s (measured) | **{q['tps']} tok/s** (range {q['tps_lo']} to {q['tps_hi']}) |"]
    return _put(text, 'WORKED_EXAMPLE', rows)


def generate(text):
    x = Ctx()
    for f in (fitted_table, software_table, spread_table, bridge_table, prefill_table, spec_prefill_table,
              decode_depth_table, spec_onoff_table, tokens_per_step_table, spec_ratio_table, spec_residual_table,
              results_table, baseline_table, ablation_table, choices_table, ttft_analysis, range_table, external_table, appendices,
              second_batch_tables, worked_example):
        text = f(x, text)
    # Publisher configurations are architectural provenance, not measured kernel layouts.
    sources = ['<!-- MODEL_SOURCES_START -->', '<details markdown="1">', '<summary>Architecture sources: pinned publisher configurations</summary>', '',
               'These primary configuration snapshots supply model dimensions and layer types. The repository stores each revision and configuration hash. Cache layout and timing remain implementation assumptions; a configuration alone does not validate them.', '',
               '| Model | Publisher configuration at the recorded revision |', '| --- | --- |']
    for path in sorted((le.ROOT / '_tools/model_meta/models').glob('*/model.json')):
        meta = json.loads(path.read_text())
        repo, revision = meta['repo'], meta['revision']
        sources.append(f"| {meta['model']} | [{repo} · {revision[:12]}](https://huggingface.co/{repo}/blob/{revision}/config.json) |")
    sources += ['', '</details>', '<!-- MODEL_SOURCES_END -->']
    start = text.index('<!-- MODEL_SOURCES_START -->')
    end = text.index('<!-- MODEL_SOURCES_END -->') + len('<!-- MODEL_SOURCES_END -->')
    text = text[:start] + '\n'.join(sources) + text[end:]
    return text


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    old = PAPER.read_text()
    new = generate(old)
    if args.check:
        print('paper tables current' if old == new else 'paper tables OUT OF DATE')
        sys.exit(0 if old == new else 1)
    PAPER.write_text(new)
    print('updated paper tables and appendices')
