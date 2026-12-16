#!/usr/bin/env python3
"""Per-token arithmetic of a model, read from its config.json in _tools/model_meta.

Used by llm_estimate.py. Everything here describes the model, not a run:
  lin_params   parameters a prompt token is multiplied by (attention projections,
               the dense MLP or the experts it is routed to, shared experts).
               The embedding lookup and the LM head are left out: the LM head
               runs for the last prompt token only.
  pair_flops   attention FLOPs per (query, key) pair summed over layers, for a
               causal prompt: the cost that grows with the square of its length.
  lin_attn     attention FLOPs per prompt token that do not grow with length
               once the prompt is longer than the window: sliding windows and
               the fixed number of keys a sparse-attention layer selects.
  windows      the same cost split by its key budget K, as {K: FLOPs per key}:
               a query at position p attends min(p, K) keys, so a prompt
               shorter than K pays less than lin_attn per token (D39).
  traffic      cache bytes a decode step reads per token of context: shared (split
               over the KV heads), copied (held by every device) and held (reads
               that stop growing at a window or a selection)
  layers, hidden, moe
Attention is described layer by layer (layer_geometry); the layers of one model
often differ in head size, KV heads or attention type.
Approximations are deliberate: projection shapes are counted, small norms and
gates are not. The fitted efficiencies absorb what remains.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kv_geometry as kg  # noqa: E402


def _g(c, *names, default=None):
    for n in names:
        if c.get(n) is not None:
            return c[n]
    return default


def config(model):
    p = HERE / "model_meta" / "models" / kg.slug(model) / "config.json"
    if not p.exists():
        return None
    return kg._text(json.loads(p.read_text(encoding="utf-8")))


def _kinds(c):
    n = kg.nlayers(c)
    if c.get("global_attention_every_n_layers") and c.get("local_attention_window"):
        k = c["global_attention_every_n_layers"]         # Ergo: one layer in k attends globally
        return ["full" if (i + 1) % k == 0 else "sliding" for i in range(n)]
    return kg.layer_kinds(c)


HYBRID_PATTERN = {"M": "mamba", "*": "attention", "E": "moe", "-": "mlp"}


def _hybrid_features(c, types):
    """Nemotron-H style stacks: each layer is one block (mamba, attention, moe
    or mlp). Latent MoE (moe_latent_size) runs the routed experts in a smaller
    space, with one down- and one up-projection per MoE layer; relu2 MLPs have
    two matrices, not three; block_configs can vary experts layer by layer."""
    h = c["hidden_size"]
    heads = _g(c, "num_attention_heads", default=h // 128)
    hd = _g(c, "head_dim", default=h // heads)
    kvh = _g(c, "num_key_value_heads", default=heads)
    act = str(c.get("mlp_hidden_act") or c.get("hidden_act") or "")
    mats = 2 if "relu2" in act else 3
    lat = c.get("moe_latent_size")
    E = _g(c, "n_routed_experts", "num_experts", "num_local_experts", default=0) or 0
    k = _g(c, "num_experts_per_tok", "moe_topk", default=0) or 0
    inter_e = _g(c, "moe_intermediate_size", "intermediate_size", default=0)
    sh_inter = _g(c, "moe_shared_expert_intermediate_size", "shared_expert_intermediate_size", default=0) or 0
    n_sh = c.get("n_shared_experts") or (1 if sh_inter else 0)
    nh, mhd = c.get("mamba_num_heads", 0), c.get("mamba_head_dim", 0)
    di = nh * mhd
    mamba = h * (2 * di + 2 * (c.get("n_groups") or 1) * (c.get("ssm_state_size") or 0) + nh) + di * h
    attn_proj = h * heads * hd + h * 2 * kvh * hd + heads * hd * h
    bc = c.get("block_configs") or []
    active = total = 0
    n_attn = 0
    moe_seen = False
    for i, t in enumerate(types):
        b = bc[i] if i < len(bc) and isinstance(bc[i], dict) else {}
        if t == "mamba":
            active += mamba; total += mamba
        elif t == "attention":
            active += attn_proj; total += attn_proj; n_attn += 1
        elif t == "moe":
            Ei = b.get("n_routed_experts") or E
            ki = b.get("num_experts_per_tok") or k
            ii = b.get("moe_intermediate_size") or inter_e
            expert = mats * (lat or h) * ii
            fixed = (2 * h * lat if lat else 0) + mats * h * sh_inter * n_sh + h * Ei
            active += ki * expert + fixed
            total += Ei * expert + fixed
            moe_seen = moe_seen or bool(Ei and ki)
        elif t == "mlp":
            d = mats * h * _g(c, "intermediate_size", default=4 * h)
            active += d; total += d
    return dict(lin_params=active, total_params=total, pair_flops=float(n_attn * heads * 2 * hd), lin_attn=0.0, windows={},
                traffic=dict(shared={kvh: float(n_attn * kvh * 2 * hd)}, copied=0.0, held={}),
                layout=dict(full=n_attn, other=len(types) - n_attn), layers=len(types), hidden=h, moe=moe_seen, experts=E, experts_per_token=k, sparse_attention=False)


def features(c):
    types = c.get("layers_block_type") or (
        [HYBRID_PATTERN.get(ch) for ch in c["hybrid_override_pattern"]] if c.get("hybrid_override_pattern") else None)
    if types and all(types) and any(t in ("mamba", "moe") for t in types):
        return _hybrid_features(c, types)
    h = c["hidden_size"]
    n = kg.nlayers(c)
    # MLP
    E = _g(c, "num_experts", "n_routed_experts", "num_local_experts", "moe_num_experts", default=0) or 0
    k = _g(c, "num_experts_per_tok", "num_experts_per_token", "top_k_experts", "moe_top_k", "moe_topk", default=0) or 0
    ergo = c.get("model_type") == "ergo"
    moe_layers = [False] * n
    if E and k:
        if isinstance(c.get("mlp_layer_types"), list):
            moe_layers = [t == "sparse" for t in c["mlp_layer_types"][:n]]
        elif isinstance(c.get("moe_layer_list"), list):
            on = set(c["moe_layer_list"])
            moe_layers = [i in on for i in range(n)]
        elif isinstance(c.get("moe_layer_freq"), list):
            moe_layers = [bool(x) for x in c["moe_layer_freq"][:n]]
        elif c.get("first_k_dense_replace") is not None:
            moe_layers = [i >= c["first_k_dense_replace"] for i in range(n)]
        elif ergo:
            moe_layers = [i >= (c.get("num_dense_blocks") or 0) for i in range(n)]
        elif c.get("mlp_only_layers"):
            only = set(c["mlp_only_layers"])
            moe_layers = [i not in only for i in range(n)]
        else:
            moe_layers = [True] * n
    act = str(c.get("mlp_hidden_act") or c.get("hidden_act") or c.get("hidden_activation") or "")
    # Ergo names no activation; with two matrices per MLP its count is 1,105B, the
    # checkpoint's own 1,106B, with three it would be 1,650B
    mats = 2 if "relu2" in act or ergo else 3
    inter_e = _g(c, "moe_intermediate_size", default=c.get("intermediate_size") or 0)
    # latent MoE: routed experts work at a smaller width, with one down- and one
    # up-projection per MoE layer
    lat = _g(c, "moe_latent_size", "routed_expert_hidden_size", "moe_hidden_size", default=None)
    if lat and lat >= h:
        lat = None
    expert = mats * (lat or h) * inter_e
    lat_proj = 2 * h * lat if lat else 0
    n_sh = _g(c, "n_shared_experts", "num_shared_experts", default=1 if ergo else 0) or 0
    shared = 0
    if c.get("shared_expert_intermediate_size"):
        shared = mats * h * c["shared_expert_intermediate_size"]
    elif c.get("share_expert_dim"):
        shared = mats * h * c["share_expert_dim"]
    elif c.get("shared_intermediate_size") and n_sh:
        shared = mats * h * c["shared_intermediate_size"] * n_sh
    elif n_sh:
        shared = mats * h * inter_e * n_sh
    dense_inter = _g(c, "dense_intermediate_size", "first_dense_intermediate_size", "intermediate_size", default=4 * h)
    dense_mlp = mats * h * dense_inter
    both = bool(c.get("enable_moe_block"))          # Gemma 4: dense MLP and MoE block in every layer
    mlp, mlp_total = 0, 0
    for is_moe in moe_layers:
        if is_moe:
            mlp += k * expert + lat_proj + shared + h * E + (dense_mlp if both else 0)
            mlp_total += E * expert + lat_proj + shared + h * E + (dense_mlp if both else 0)
        else:
            mlp += dense_mlp
            mlp_total += dense_mlp
    L = layer_geometry(c)
    attn = sum(x["proj"] for x in L)
    windows, shared, held = {}, {}, {}
    for x in L:
        for K, per in x["budgets"]:
            windows[K] = windows.get(K, 0.0) + per
        if x["grow_shared"]:
            shared[x["kv_heads"]] = shared.get(x["kv_heads"], 0.0) + x["grow_shared"]
        for K, b in x["held"]:
            held[(K, x["kv_heads"])] = held.get((K, x["kv_heads"]), 0.0) + b
    kinds = [x["kind"] for x in L]
    return dict(lin_params=attn + mlp, total_params=attn + mlp_total, pair_flops=float(sum(x["pair"] for x in L)),
                windows=windows, lin_attn=sum(K * per for K, per in windows.items()),
                traffic=dict(shared=shared, copied=float(sum(x["grow_copied"] for x in L)), held=held),
                layout={k: kinds.count(k) for k in dict.fromkeys(kinds)},
                layers=n, hidden=h, moe=bool(E and k), experts=E, experts_per_token=k,
                sparse_attention=any(x in ("sparse", "compressed") for x in kinds))


# ------------------------------------------------------------ one layer at a time

def _layer(kind, H, kvh, dk, dv, proj, full_scan=0.0, index_pair=0.0, pair_scale=1.0, budgets=(),
           grow_shared=0.0, grow_copied=0.0, held=()):
    """One decoder layer's attention. budgets: (tokens, FLOPs per attended key);
    grow_*: cache bytes read per token of context at one byte per value, split over
    the KV heads or copied to every rank; held: (tokens, bytes per token) of a
    read that stops growing at that many tokens, split over the KV heads."""
    return dict(kind=kind, heads=H, kv_heads=kvh, d_qk=dk, d_v=dv, proj=proj, pair=full_scan + index_pair,
                budgets=[b for b in budgets if b[0] and b[1]], grow_shared=grow_shared, grow_copied=grow_copied,
                held=[b for b in held if b[0] and b[1]])


def layer_geometry(c):
    """Each layer's attention as the checkpoint holds it: its own query and KV
    heads, key and value widths, projections, window or selection, and index
    ownership. Both the prefill arithmetic and the decode traffic come from this
    one description. A layout the config does not let us place raises
    kv_geometry.Unsupported; it is never counted as ordinary full attention.

    Checked against tensor shapes in the published checkpoints: Gemma 4 (global
    layers: 512-wide heads, 4 or 2 KV heads, one matrix for K and V), MiMo-V2.6
    (4 KV heads on full, 8 on sliding layers, 192-wide keys, 128-wide values),
    MiniMax-M3 (no index on its three ordinary layers), GLM-5.2 (an indexer on
    every fourth layer)."""
    n, h = kg.nlayers(c), c["hidden_size"]
    H = _g(c, "num_attention_heads", default=h // 128)
    hd = _g(c, "head_dim", default=0) or h // H
    kvh = _g(c, "num_key_value_heads", "num_attention_groups", default=H)
    W = _g(c, "sliding_window", "sliding_window_size", "local_attention_window", default=0) or 0
    per_layer_heads = c.get("num_attention_heads_per_layer")

    def qkvo(Hq, K, dk, dv, shared_kv=False, q_rank=None):
        q = h * q_rank + q_rank * Hq * dk if q_rank else h * Hq * dk
        return q + h * K * (dk if shared_kv else dk + dv) + Hq * dv * h

    def mla(Hq, nope, rope, dv, rank, q_rank):
        dk = nope + rope
        q = h * q_rank + q_rank * Hq * dk if q_rank else h * Hq * dk
        return q + h * (rank + rope) + rank * Hq * (nope + dv) + Hq * dv * h

    out = []
    if c.get("compress_ratios"):
        # DeepSeek V4 family and ERNIE 5.5: a shared K = V latent of head_dim values,
        # a sliding window on every layer, and compressed entries of r tokens
        ratios = c["compress_ratios"][:n]
        ih, iH, topk = c["index_head_dim"], c["index_n_heads"], c.get("index_topk") or 0
        kv_src, idx_src = c.get("kv_source_layer_ids"), c.get("index_source_layer_ids")
        key = lambda a, b: 2 * H * (a + b)                                        # noqa: E731
        base = qkvo(H, 1, hd, hd, shared_kv=True, q_rank=c.get("q_lora_rank"))
        for i, r in enumerate(ratios):
            if r < 0:                          # ERNIE: a token-level MLA layer with its own index
                mh, nope = c["hybrid_mla_num_attention_heads"], c["hybrid_mla_qk_nope_head_dim"]
                rope, dv, rank = c["hybrid_mla_qk_rope_head_dim"], c["hybrid_mla_v_head_dim"], c["hybrid_mla_kv_lora_rank"]
                per = 2 * mh * (nope + rope + dv)
                out.append(_layer("sparse", mh, 1, nope + rope, dv, mla(mh, nope, rope, dv, rank, c.get("hybrid_mla_q_lora_rank")),
                                  index_pair=iH * ih, budgets=[(W, per), (topk, per)], grow_copied=ih,
                                  held=[(W + topk, rank + rope)]))
                continue
            budgets, held, pair, grow = [(W, key(hd, hd))], [(W, hd)], 0.0, 0.0
            if r and (idx_src is not None or r <= 4):       # top-k compressed entries, chosen by an indexer
                owns = idx_src is None or i in idx_src
                budgets.append((topk * r, key(hd, hd) / r)); held.append((topk * r, hd / r))
                pair, grow = (iH * ih / r, ih / r) if owns else (0.0, 0.0)
            elif r:                                         # every compressed entry is attended
                pair, grow = key(hd, hd) / 2 / r, hd / r
            out.append(_layer("compressed", H, 1, hd, hd, base, index_pair=pair, budgets=budgets, grow_copied=grow, held=held))
        return out

    kinds = _kinds(c)
    sa = c.get("sparse_attention_config") or {}
    if "linear_num_value_heads" in c:                       # Gated DeltaNet
        lin = h * (2 * c["linear_num_key_heads"] * c["linear_key_head_dim"] + 3 * c["linear_num_value_heads"] * c["linear_value_head_dim"])
    elif "mamba_num_heads" in c:
        lin = 3 * h * c["mamba_num_heads"] * c["mamba_head_dim"]
    else:
        lin = None
    dsa = bool(c.get("index_topk") and c.get("index_head_dim"))
    owners = kg.indexer_owners(c, n) if dsa else [False] * n
    if sa.get("use_sparse_attention"):
        iH, idim, icr = sa["sparse_num_index_heads"], sa["sparse_index_dim"], 1
        topk, on = sa["sparse_topk_blocks"] * sa["sparse_block_size"], [bool(x) for x in sa["sparse_attention_freq"][:n]]
        owners = on
    elif c.get("indexer_head_dim"):
        iH, idim, icr = c["indexer_n_heads"], c["indexer_head_dim"], c.get("indexer_compress_ratio") or 1
        topk, on, owners = c["indexer_budget"], [True] * n, [True] * n
    elif dsa:
        iH, idim, icr = c["index_n_heads"], c["index_head_dim"], (c.get("compressed_indexer_compress_ratio") or 1 if c.get("use_compressed_indexer") else 1)
        topk, on = c["index_topk"], [True] * n
    else:
        topk, on = 0, [False] * n

    for i, kind in enumerate(kinds):
        if kind in ("linear", "none"):
            out.append(_layer(kind, 0, 0, 0, 0, 0 if kind == "none" else lin if lin is not None else None))
            continue
        full = kind == "full"
        Hq = per_layer_heads[i] if per_layer_heads else (H if full else _g(c, "swa_num_attention_heads", default=H))
        if c.get("kv_lora_rank"):                           # multi-head latent attention, latent copied to every rank
            pre = "" if full or not c.get("swa_qk_nope_head_dim") else "swa_"
            nope, rope = c[pre + "qk_nope_head_dim"], c.get(pre + "qk_rope_head_dim") or 0
            dv = _g(c, pre + "v_head_dim", default=hd)
            K, dk, proj, latent = 1, nope + rope, mla(Hq, nope, rope, dv, c["kv_lora_rank"], c.get("q_lora_rank")), c["kv_lora_rank"] + rope
            per_tok = latent
        else:
            if full:
                K = _g(c, "num_global_key_value_heads", "num_attention_groups_full_attention", default=kvh)
                dk = _g(c, "global_head_dim", "head_dim_full_attention", default=hd)
                shared = bool(c.get("global_head_dim") and c.get("attention_k_eq_v"))
                dv = dk if c.get("global_head_dim") or c.get("head_dim_full_attention") else _g(c, "v_head_dim", default=dk)
            else:
                K = _g(c, "swa_num_key_value_heads", "num_attention_groups_sliding_attention", default=kvh)
                dk = _g(c, "swa_head_dim", "head_dim_sliding_attention", default=hd)
                shared = False
                dv = _g(c, "swa_v_head_dim", "v_head_dim", default=dk) if not c.get("head_dim_sliding_attention") else dk
            proj, per_tok = qkvo(Hq, K, dk, dv, shared), K * (dk + dv)
        per_key = 2 * Hq * (dk + dv)                        # 2 FLOPs per multiply-add
        if not full:
            out.append(_layer("sliding", Hq, K, dk, dv, proj, budgets=[(W, per_key)], held=[(W, per_tok)]))
        elif on[i]:
            own = owners[i]
            out.append(_layer("sparse", Hq, K, dk, dv, proj, index_pair=iH * idim / icr if own else 0.0,
                              budgets=[(topk, per_key)], grow_copied=idim / icr if own else 0.0, held=[(topk, per_tok)]))
        else:
            copied = bool(c.get("kv_lora_rank"))
            out.append(_layer("full", Hq, K, dk, dv, proj, full_scan=per_key / 2,   # x 1/2: causal triangle
                              grow_shared=0.0 if copied else per_tok, grow_copied=per_tok if copied else 0.0))
    if any(x["proj"] is None for x in out):                  # recurrent layers without named widths (KDA): as the softmax layers
        ref = next(x["proj"] for x in out if x["proj"])
        for x in out:
            if x["proj"] is None:
                x["proj"] = ref
    return out


def extras(model):
    """Parameters outside the decoder projections, for the bytes a forward pass
    reads (llm_estimate D33): the LM head (read once per pass), the input
    embedding table and a vision tower (never read for a text prompt). The
    vision count is approximate: 4 h^2 attention + 2 h i MLP per block
    (3 h i for gated activations)."""
    p = HERE / "model_meta" / "models" / kg.slug(model) / "config.json"
    if not p.exists():
        return {}
    full = json.loads(p.read_text(encoding="utf-8"))
    t = kg._text(full)
    V, H = t.get("vocab_size") or 0, t.get("hidden_size") or 0
    tie = t.get("tie_word_embeddings", full.get("tie_word_embeddings"))
    vc = full.get("vision_config") or {}
    vis = 0
    L = _g(vc, "depth", "num_hidden_layers", "num_layers", default=0)
    h = _g(vc, "hidden_size", "embed_dim", default=0)
    i = vc.get("intermediate_size") or (h * vc["mlp_ratio"] if vc.get("mlp_ratio") else 4 * h)
    if L and h:
        gated = str(vc.get("hidden_act") or "").startswith(("silu", "swiglu"))
        vis = L * (4 * h * h + (3 if gated else 2) * h * i)
    # n-gram or per-layer lookup tables (Qwen3.8-Flash-Next, DeepSeek-V4.1-Flash
    # Engram) dominate some checkpoints but are looked up, never swept
    lookup = any(t.get(k) for k in ("ngram_vocab_size_base", "engram_layer_ids", "ple_embed_dim"))
    return dict(lm_head_params=V * H, embed_params=0 if tie else V * H, vision_params=vis, lookup_tables=lookup)


if __name__ == "__main__":
    for m in sys.argv[1:]:
        c = config(m)
        f = features(c)
        print(m, {k: (round(v / 1e9, 2) if k == "lin_params" else v) for k, v in f.items()})
