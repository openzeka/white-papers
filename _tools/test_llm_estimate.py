"""Regression checks for estimation and validation semantics; no device access."""
import copy
import re
import unittest
from unittest.mock import patch
import llm_estimate as le
import llm_features as lf


class EstimatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.configs = le.load_measurements({r['id']: r for r in le.bench_store.load_llm()['benchmarks']})

    def test_error_uses_measured_denominator(self):
        result = le.summarise([dict(metric='ttft', meas=100, pred=125)])['ttft']
        self.assertEqual(result['median_abs_error_pct'], 25)
        self.assertEqual(result['within_20pct'], 0)

    def test_pipeline_stages_do_not_parallelise_one_token(self):
        m = self.configs[0]['model']
        row = dict(m.row, pp=4)
        pp = le.Model(row, m.f)
        self.assertEqual(pp.weight_bytes_dev, m.weight_bytes_dev)
        self.assertEqual(pp.kv_traffic_per_token, m.kv_traffic_per_token)

    def test_tokens_per_step_is_not_speedup(self):
        ratios = le.spec_ratios(self.configs)
        self.assertEqual(ratios['minimax-m3.1-flash_4spark_nvfp4_vllm_tp4']['tokens_per_step'], 2.30)

    def test_kv_increment_not_fitted_twice(self):
        c = copy.deepcopy(next(c for c in self.configs if c['key'] in le.SPEC_TOKENS_PER_STEP))
        tau = le.SPEC_TOKENS_PER_STEP[c['key']]
        def cell(n, itl):
            return dict(prompt_tokens=n, output_tokens=256, itl_ms=itl, ttft_ms=1, spec_on=True, kind='synthetic')
        c['cells'] = [cell(1024, 100), cell(16384, 100 + le.kv_time(c['model'], 16384-1024, .7)*1000/tau)]
        table = le.accept_table([c], eff_kv=.7)
        self.assertAlmostEqual(table[16384], 1)

    def test_length_predictions_ignore_long_measurements(self):
        original, _ = le.validate(self.configs, {}, .7)
        changed = copy.deepcopy(self.configs)
        for c in changed:
            for x in c['cells']:
                if x['prompt_tokens'] > 18000:
                    for k in ('ttft_ms', 'itl_ms'):
                        if x.get(k):
                            x[k] *= 3
        other, _ = le.validate(changed, {}, .7)
        for group in ('length', 'length_slower_builds'):
            self.assertEqual([p['pred'] for p in original[group]], [p['pred'] for p in other[group]])

    def test_model_transfer_excludes_all_sibling_builds(self):
        seen = []
        original = le.fit_ttft
        def observe(configs, *args, **kwargs):
            seen.append({c['model'].row['model'] for c in configs})
            return original(configs, *args, **kwargs)
        with patch.object(le, 'fit_ttft', observe):
            le.validate(self.configs, {}, .7)
        eligible = [c for c in self.configs if c['row']]
        for c, models in zip(eligible, seen[1:]):
            self.assertNotIn(c['model'].row['model'], models)

    def test_versions_differ_in_data_and_moe_rate(self):
        rows = {r['id']: r for r in le.bench_store.load_llm()['benchmarks']}
        first, both = le.load_measurements(rows, '1.0'), le.load_measurements(rows, '1.1')
        self.assertEqual((len(first), len(both)), (10, 20))
        self.assertEqual([c['key'] for c in both[:10]], [c['key'] for c in first])
        models = lambda cs: {c['model'].row['model'] for c in cs}      # noqa: E731
        self.assertFalse(models(first) & models(both[10:]))            # the second batch holds other models
        eff = dict(dense=.2, dense8=.5, moe=.2, attn=.5, link=0.)
        for a, b in zip(first, both):
            same = le.prefill_time(a['model'], 16384, eff) == le.prefill_time(b['model'], 16384, eff)
            self.assertEqual(same, not a['model'].f['moe'] or le.dtype_of(a['model'].q) == 'bf16')

    def test_configurations_use_their_session_anchor(self):
        by = {c['key']: c for c in self.configs}
        self.assertEqual(by['T5']['row']['id'], 'qwen3.6-35b-a3b_1spark_fp8_vllm_mtp_0221')
        self.assertEqual(by['mimo-v2.6-flash-rl_2spark_fp4_vllm_256k']['row']['id'], 'mimo-v2.6-flash-rl_2spark_fp4_vllm_256k_c1c8')
        self.assertNotIn('R1', by)                                     # the repeat is in no fit


class GeometryTests(unittest.TestCase):
    """Attention layer by layer (D42), against tensor shapes of the published checkpoints."""
    def layers(self, model):
        return lf.layer_geometry(lf.config(model))

    def test_gemma_global_and_local_layers_differ(self):
        for model, n_full, kv_full, kv_local in (('Gemma-4-31B-it', 10, 4, 16), ('Gemma-4-26B-A4B-it', 5, 2, 8)):
            L = self.layers(model)
            full, local = [x for x in L if x['kind'] == 'full'], [x for x in L if x['kind'] == 'sliding']
            self.assertEqual(len(full), n_full)
            self.assertEqual({(x['d_qk'], x['d_v'], x['kv_heads']) for x in full}, {(512, 512, kv_full)})
            self.assertEqual({(x['d_qk'], x['d_v'], x['kv_heads']) for x in local}, {(256, 256, kv_local)})
            # H x (d_qk + d_v) summed over the full-attention layers
            self.assertEqual(sum(x['pair'] for x in L), n_full * full[0]['heads'] * 1024)
        h = 5376                                # one shared K = V matrix on global layers, two on local ones
        self.assertEqual(self.layers('Gemma-4-31B-it')[5]['proj'], h * (16384 + 2048 + 16384))
        self.assertEqual(self.layers('Gemma-4-31B-it')[0]['proj'], h * (8192 + 4096 + 4096 + 8192))

    def test_mimo_projection_widths(self):
        L, h = self.layers('MiMo-V2.6-Flash-RL'), 4096
        self.assertEqual(L[0]['proj'], h * 13568 + 8192 * h)      # qkv_proj [13568, 4096], full layer
        self.assertEqual(L[1]['proj'], h * 14848 + 8192 * h)      # qkv_proj [14848, 4096], sliding layer

    def test_mixed_full_and_sparse_layers(self):
        L = self.layers('MiniMax-M3')
        self.assertEqual([x['kind'] for x in L[:4]], ['full', 'full', 'full', 'sparse'])
        self.assertEqual(sum(x['pair'] for x in L), 3 * 64 * 256 + 57 * 4 * 128)
        self.assertEqual(sum(x['grow_shared'] for x in L), 3 * 4 * 256)      # the ordinary layers' cache still grows

    def test_shared_indexers_are_counted_once(self):
        for model, owners in (('GLM-5.2', 21), ('GLM-5.3', 21), ('GLM-5.1', 78), ('Mistral-Large-4-1T-A52B', 44)):
            self.assertEqual(sum(x['grow_copied'] > 0 for x in self.layers(model)), owners, model)

    def test_traffic_agrees_with_the_capacity_geometry(self):
        """Where nothing is sparse, what a step reads per token is what the cache stores per token."""
        for d in sorted((lf.HERE / 'model_meta' / 'models').iterdir()):
            cfg = le.json.loads((d / 'config.json').read_text())
            try:
                f = lf.features(lf.kg._text(cfg))
                g = lf.kg.geometry(cfg)
            except lf.kg.Unsupported:
                continue
            if f['sparse_attention']:
                continue
            tr = f['traffic']
            self.assertEqual(sum(tr['shared'].values()) + tr['copied'], g['kv_bytes_per_token'], d.name)
            self.assertEqual(sum(K * b for (K, _), b in tr['held'].items()), g['kv_window_bytes'], d.name)

    def test_an_unreadable_layout_is_refused(self):
        c = dict(lf.config('Qwen3-4B-Instruct-2507'), hybrid_attention_interval=4)
        with self.assertRaises(lf.kg.Unsupported):
            lf.layer_geometry(c)

    def test_window_arithmetic_is_continuous(self):
        W = 1000
        self.assertEqual(le._keys_attended(W, W), W * W / 2)
        self.assertEqual(le._keys_attended(W, 2 * W), 1.5 * W * W)
        self.assertAlmostEqual(le._keys_attended(W, W + 1) - le._keys_attended(W, W), W, delta=1)


class PredictionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r['id']: r for r in le.bench_store.load_llm()['benchmarks']}
        cls.configs = le.load_measurements(cls.rows)
        cls.kv = le.fit_kv(cls.configs)[0]
        cls.ratios, cls.acc = le.spec_ratios(cls.configs), le.accept_table(cls.configs)

    def test_own_1k_cell_is_reconstructed(self):
        """The measured ratio holds the whole change up to ~1K: a configuration's own
        ~1K cell comes back exactly, without a KV increment on top (D46)."""
        checked = 0
        for c in self.configs:
            if c['key'] not in self.ratios:
                continue
            near = [x for x in c['cells'] if x['spec_on'] and x['itl_ms'] and x['kind'] == 'synthetic' and 1024 <= x['prompt_tokens'] <= 1200]
            if len(near) != 1:
                continue
            inp = le.spec_inputs(self.ratios, c['key'], 'synthetic', {1024: 1.0})
            itl = le.predict_itl(c['model'], le.anchor_of(c)['itl_ms'], near[0]['prompt_tokens'], near[0]['output_tokens'], self.kv, inp)
            self.assertAlmostEqual(itl, near[0]['itl_ms'], places=6)
            checked += 1
        self.assertGreaterEqual(checked, 5)

    def test_export_and_scoring_share_one_prediction(self):
        for c in self.configs:
            if not c['row']:
                continue
            m = c['model']
            syn = le.st.median(r['by_kind']['synthetic'] for r in self.ratios.values() if 'synthetic' in r['by_kind'])
            eff = dict(dense=.2, dense8=.5, moe=.1, attn=.4, link=1.)
            row = dict(c['row'], data_points=[dict(c=1, ttft_ms=le.anchor_of(c)['ttft_ms'], tps=1000 / le.anchor_of(c)['itl_ms'])])
            pts, _ = le.estimate_row(m, row, eff, self.kv, self.ratios,
                                     syn, None, self.acc)
            for p in pts:
                cell = dict(prompt_tokens=p['n'], output_tokens=256, ttft_ms=1., itl_ms=1., spec_on=bool(row.get('mtp')), kind='synthetic')
                got = {q['metric']: q['pred'] for q in le.point_checks(c, cell, eff, self.kv, self.ratios, self.acc)}
                self.assertAlmostEqual(got['ttft'], p['ttft_ms'], places=6)
                self.assertAlmostEqual(got.get('tps', got.get('tps_plain')), 1000 / p['itl_ms'], places=6)

    def test_calculator_curve_interpolates_within_one_percent(self):
        """D47: the Explorer interpolates TTFT and 1/TPS linearly between
        CURVE_LENGTHS; between them it stays within 1% of the equations."""
        L = le.CURVE_LENGTHS
        self.assertTrue(set(le.LENGTHS) <= set(L))
        eff = le.fit_ttft(self.configs)
        syn = le.st.median(r['by_kind']['synthetic'] for r in self.ratios.values() if 'synthetic' in r['by_kind'])
        probe = sorted({int(a + (b - a) * t) for a, b in zip(L, L[1:]) for t in (0.25, 0.5, 0.75)})
        checked = 0
        for c in self.configs:
            if not c['row']:
                continue
            m = le.Model(c['row'], c['model'].f)      # as the Explorer builds a row: default chunk
            curve, _ = le.estimate_row(m, c['row'], eff, self.kv, self.ratios, syn, None, self.acc, L)
            exact, _ = le.estimate_row(m, c['row'], eff, self.kv, self.ratios, syn, None, self.acc, probe)
            by_n = {p['n']: p for p in curve}
            for p in exact:
                i = max(k for k in range(len(L) - 1) if L[k] <= p['n'])
                a, b = by_n[L[i]], by_n[L[i + 1]]
                t = (p['n'] - L[i]) / (L[i + 1] - L[i])
                ttft = a['ttft_ms'] + (b['ttft_ms'] - a['ttft_ms']) * t
                itl = a['itl_ms'] + (b['itl_ms'] - a['itl_ms']) * t
                self.assertLess(abs(ttft / p['ttft_ms'] - 1), 0.01, (c['key'], p['n']))
                self.assertLess(abs(itl / p['itl_ms'] - 1), 0.01, (c['key'], p['n']))
            checked += 1
        self.assertGreaterEqual(checked, 10)

    def test_window_reads_stop_growing(self):
        c = next(c for c in self.configs if c['model'].kv_held)
        m = c['model']
        K = max(k for k, _ in m.kv_held)
        step = lambda a, b: le.kv_growth(m, a, b, 1.0)      # noqa: E731
        self.assertGreater(step(K - 100, K), step(K, K + 100))
        self.assertAlmostEqual(step(K, K + 100), step(2 * K, 2 * K + 100))

    def test_no_residuals_is_not_a_narrow_range(self):
        with self.assertRaises(ValueError):
            le.range_bands(self.configs, {'length': [], 'transfer': []})

    def test_unknown_weight_format_is_refused(self):
        with self.assertRaises(ValueError):
            le.dtype_of('FP6')

    def test_unsupported_deployments_get_no_estimate(self):
        est = le.json.loads(le.OUT.read_text())['rows']
        for rid in ('muse-glimmer-30b_1spark_sglang', 'qwen4-35b-a3b_rtxpro6000_bf16_vllm', 'step-5-preview_b300_fp8_vllm_dp4'):
            self.assertNotIn('points', est[rid])
        for rid, row in self.rows.items():           # a note that says so must be on the list
            if re.search(r'offloaded|pinned host RAM|expert parallel|\bEP\b', row.get('notes') or '', re.I):
                self.assertEqual(est[rid].get('status'), 'withheld', rid)

    def test_ranges_are_ordered_and_floored_at_the_anchor(self):
        est = le.json.loads(le.OUT.read_text())['rows']
        for rid, e in est.items():
            a = le.anchor(self.rows[rid])['ttft_ms']
            for p in e.get('points', []):
                self.assertTrue(round(a) <= p['ttft_lo'] <= p['ttft_ms'] <= p['ttft_hi'], (rid, p))
                self.assertTrue(0 < p['tps_lo'] <= p['tps'] <= p['tps_hi'], (rid, p))


if __name__ == '__main__':
    unittest.main()
