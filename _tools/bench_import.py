#!/usr/bin/env python3
"""Import a benchmark-tool result folder into the LLM data store (assets/data/llm-benchmarks/).

    python3 _tools/bench_import.py inspect <folder>                  # what the folder tells us
    python3 _tools/bench_import.py add <entry.json> --folder <folder>  # insert a finished entry

Driven by skills/add-benchmark/SKILL.md. `inspect` reads only what the
tool actually recorded and lists what a human still has to supply; it never
guesses a number. `add` writes the entry with the canonical field order and the
file's exact formatting, so the diff is only the new entry.

Nothing here judges the data — run `python3 _tools/validate.py` afterwards.
"""
import argparse, csv, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kv_geometry
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import bench_store  # noqa: E402  (same folder; the LLM data store)
DATA = bench_store.LLM_DIR

# The on-disk key order, identical in all existing entries. Keep it: a reordered
# entry produces a needlessly large diff and hides the real change.
FIELDS = ["id", "model", "params", "intelligence_index",
          "device", "quantization", "engine", "mtp", "mtp_k", "tp",
          "notes", "measured", "sources", "data_points", "dp", "pp",
          "kv_bytes_per_token", "kv_window_bytes", "kv_heads", "model_context_length",
          "kv_replicated_bytes_per_token", "kv_state_bytes", "served_repo", "weights_gb"]

# Only these three CSV columns reach the table. The tool also emits p50/p90 for
# TTFT, ITL, TPS and Latency plus Throughput (RPS); the table has no field for
# any of them, so they are read and dropped rather than invented into the JSON.
CSV_C    = "Concurrency"
CSV_TTFT = "TTFT (Mean, ms)"
CSV_TPS  = "TPS (Mean, tokens/s)"
# The Explorer's TPS is decode speed, 1000 / ITL, with TTFT excluded. Some
# versions of the tool write that as "Decode TPS" and use "TPS" for tokens over
# the whole request, TTFT included; where the decode column exists it is used.
CSV_DECODE_TPS = "Decode TPS (Mean, tokens/s)"

DEVICE_SLUG = {
    "Thor": "thor", "2× Thor": "2thor",
    "1× DGX Spark": "1spark", "2× DGX Spark": "2spark",
    "3× DGX Spark": "3spark", "4× DGX Spark": "4spark", "8× DGX Spark": "8spark",
    "RTX PRO 6000": "rtxpro6000", "DGX B300": "b300",
}
QUANTS = ["NVFP4", "MXFP4", "MXFP8", "INT4", "AWQ", "FP16", "FP8", "BF16", "FP4"]
ENGINE_BY_OWNER = {"vllm": "vLLM", "sglang": "SGLang"}


def load_data():
    """The combined document (what /assets/data/benchmarks.json serves)."""
    return bench_store.load_llm()


def write_data(doc):
    """Back to the store: one file per run under its device, plus index.json
    and the device files. A file that would not change is not rewritten."""
    bench_store.save_llm(doc)


def num(s):
    s = (s or "").strip()
    if s in ("", "-", "n/a", "N/A", "null", "None"):
        return None
    return float(s)


def read_csv(folder):
    hits = sorted(glob.glob(os.path.join(folder, "*-table.csv"))) \
        or sorted(glob.glob(os.path.join(folder, "*.csv")))
    if not hits:
        sys.exit(f"no CSV in {folder} — expected a '*-table.csv' from the benchmark tool")
    path = hits[0]
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        sys.exit(f"{path} has a header but no rows")
    missing = [c for c in (CSV_C, CSV_TTFT, CSV_TPS) if c not in rows[0]]
    if missing:
        sys.exit(f"{path} is missing column(s) {missing}.\n"
                 f"  columns found: {list(rows[0])}\n"
                 f"  If the tool's header changed, update CSV_C/CSV_TTFT/CSV_TPS here "
                 f"and the mapping table in the skill.")
    tps_col = CSV_DECODE_TPS if CSV_DECODE_TPS in rows[0] else CSV_TPS
    pts, dropped = [], sorted(set(rows[0]) - {CSV_C, CSV_TTFT, tps_col})
    for r in rows:
        c = num(r[CSV_C])
        if c is None:
            continue
        pts.append(OrderedDict(c=int(c),
                               ttft_ms=num(r[CSV_TTFT]),
                               tps=num(r[tps_col])))
    pts.sort(key=lambda p: p["c"])
    return path, pts, dropped


def read_models_json(folder):
    path = os.path.join(folder, "models.json")
    if not os.path.exists(path):
        return None, {}
    try:
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        row = (d.get("data") or [{}])[0]
    except Exception as exc:
        return path, {"_error": str(exc)}
    return path, {"repo": row.get("id"), "owned_by": row.get("owned_by"),
                  "max_model_len": row.get("max_model_len")}


def shortpath(p):
    r = os.path.relpath(p, ROOT)
    return r if not r.startswith("..") else os.path.abspath(p)


def norm_model(name):
    """'Kimi K3' -> 'KIMI-K3'. Folds only separators and case."""
    return re.sub(r"[\s_]+", "-", (name or "").strip()).upper()


# Suffixes the serving repo adds that are not part of the model's identity.
SUFFIXES = QUANTS + ["MTP", "INSTRUCT", "IT", "CHAT", "THINKING", "REASONING", "HF"]


def strip_suffixes(repo):
    """'Inferact/GLM-5.3-NVFP4' -> 'GLM-5.3'. Peels trailing quantization and
    variant tokens so the stem can be compared exactly to a model name."""
    stem = norm_model((repo or "").split("/")[-1])
    changed = True
    while changed:
        changed = False
        for suf in SUFFIXES:
            if stem.endswith("-" + suf):
                stem, changed = stem[: -len(suf) - 1], True
    return stem


def guess(repo, folder):
    """Only from strings the tool wrote. Every guess is presented for
    confirmation, never written unattended."""
    hay = f"{repo or ''} {os.path.basename(os.path.abspath(folder))}".upper()
    quant = next((q for q in QUANTS if q in hay), None)
    mtp = "MTP" in re.sub(r"[^A-Z]", "", hay) and "MTP" in hay
    return quant, mtp


def cmd_inspect(a):
    folder = a.folder
    csv_path, pts, dropped = read_csv(folder)
    mj_path, mj = read_models_json(folder)
    repo = mj.get("repo")
    quant, mtp_hint = guess(repo, folder)

    doc = load_data()
    entries = doc["benchmarks"]
    cfg = doc.get("config", {})

    print(f"CSV         {shortpath(csv_path)}")
    print(f"models.json {shortpath(mj_path) if mj_path else '(absent)'}")
    if repo:
        print(f"  repo          {repo}")
        print(f"  owned_by      {mj.get('owned_by')}  -> engine guess: "
              f"{ENGINE_BY_OWNER.get(str(mj.get('owned_by')).lower(), '(unknown)')}")
        print(f"  max_model_len {mj.get('max_model_len')}")
    print()
    print(f"data_points ({len(pts)} measured levels, from the Mean columns only)")
    for p in pts:
        print(f"  C={p['c']:<4} ttft_ms={p['ttft_ms']:<10} tps={p['tps']}")
    if dropped:
        print(f"\n  columns present but NOT stored (no field in the table): {', '.join(dropped)}")

    # What Max C would be at the file's own default targets.
    tt, tp = cfg.get("ttft_threshold_ms", 1000), cfg.get("tps_threshold", 20)
    ok = [p["c"] for p in pts
          if p["ttft_ms"] is not None and p["ttft_ms"] <= tt and (p["tps"] or 0) >= tp]
    print(f"\nAt the file's default targets (TTFT<={tt}ms, TPS>={tp}): "
          f"Max C = {max(ok) if ok else 0}"
          f"{'' if ok else '  (no measured level passes)'}")
    if len(pts) == 1:
        print("  NOTE single measured level — the validator will warn that capacity "
              "figures come from one data point.")

    # Does this model already exist? Then params is settled.
    # Matched exactly, never by substring: "GLM-5.3-NVFP4" contains "GLM-5" as
    # well as "GLM-5.3", and reusing the wrong row's params would publish a
    # wrong parameter count for the model.
    stem = strip_suffixes(repo) if repo else None
    exact = [e for e in entries if stem and norm_model(e["model"]) == stem]
    names = sorted({e["model"] for e in exact})
    print()
    if len(names) == 1:
        e = exact[0]
        print(f"MODEL ALREADY IN THE FILE as {e['model']!r} ({len(exact)} row(s))")
        print(f"  params             {e['params']}")
        print("  -> Reuse params verbatim; it is a property of the model, not the run,")
        print("     so do NOT ask the user. intelligence_index is never typed: leave it")
        print("     null and run `python3 _tools/ailb_index_fetch.py`, which refreshes")
        print("     every row. The KV-cache fields are generated")
        print("     by `python3 _tools/kv_geometry.py apply` — never type them.")
    elif len(names) > 1:
        print(f"AMBIGUOUS: {stem!r} matches more than one model: {names}")
        print("  -> Ask the user which one. Do not pick.")
    else:
        near = sorted({e["model"] for e in entries
                       if stem and (norm_model(e["model"]).startswith(stem[:6])
                                    or stem.startswith(norm_model(e["model"])))})
        print(f"MODEL NOT FOUND in the file (looked for {stem!r})")
        if near:
            print(f"  similar existing names, NOT assumed to be the same model: {near}")
        print("  -> params must come from the user; intelligence_index comes from")
        print("     `python3 _tools/ailb_index_fetch.py` (null in the entry until then).")
        print("  -> store the model's Hugging Face data (skill step 4b):")
        base = None
        if repo:
            try:
                info = kv_geometry._api(repo)
                base = (info.get("cardData") or {}).get("base_model")
                base = base[0] if isinstance(base, list) and base else base
            except SystemExit as exc:
                print(f"     (could not read {repo} on Hugging Face: {exc})")
        if base:
            print(f"     {repo} declares base_model {base!r} — the publisher's repo, if the user agrees:")
        print(f'     python3 _tools/kv_geometry.py fetch-model "<model name>" {base or "<publisher/repo>"}')

    if repo:
        sized = repo in kv_geometry.load_checkpoints()
        print(f"\nserved_repo   {repo}  (from models.json — confirm with the user)")
        print(f"  checkpoint  {'already recorded' if sized else 'NOT recorded — run: python3 _tools/kv_geometry.py fetch-checkpoint ' + repo}")
    else:
        print("\nserved_repo   no models.json — ask the user which Hugging Face repo the run loaded")

    print("\nStill to be confirmed by the user (none of it is in the folder):")
    print(f"  device        required, exactly one of: {', '.join(DEVICE_SLUG)}")
    print(f"  quantization  guess from the name: {quant or '(none)'}")
    print(f"  engine        guess from owned_by: "
          f"{ENGINE_BY_OWNER.get(str(mj.get('owned_by')).lower(), '(unknown)')}")
    # Column is headed "Speculative Decoding"; the fields keep the older mtp
    # names because benchmarks.json is consumed cross-origin by another site.
    print(f"  mtp / mtp_k   speculative decoding — name "
          f"{'suggests MTP' if mtp_hint else 'does not mention a mechanism'}")
    print("  tp / dp / pp  parallelism actually used — tp is 1, not null, on a single GPU")
    if len(names) != 1:
        print("  params        (model not resolved above)")
    print("  notes         optional; unverified sibling results belong here")
    return 0


def cmd_add(a):
    with open(a.entry, encoding="utf-8") as fh:
        entry = json.load(fh)

    unknown = [k for k in entry if k not in FIELDS]
    missing = [k for k in FIELDS if k not in entry]
    if unknown:
        sys.exit(f"unknown field(s) {unknown} — the table has no column for them.\n"
                 f"  Allowed: {FIELDS}")
    if missing:
        sys.exit(f"missing field(s) {missing} — every entry carries all {len(FIELDS)} keys "
                 f"(use null where a value does not apply)")

    doc = load_data()
    entries = doc["benchmarks"]
    if any(e["id"] == entry["id"] for e in entries):
        sys.exit(f"id {entry['id']!r} already exists — deep links (#id) must be unique")

    # The Hugging Face data the generated fields come from must be in the repo
    # before the row is: nothing about the model is typed into the entry.
    if kv_geometry.load_meta(entry["model"]) is None:
        sys.exit(f"no stored Hugging Face data for model {entry['model']!r} — run:\n"
                 f"  python3 _tools/kv_geometry.py fetch-model \"{entry['model']}\" <publisher/repo>")
    served = entry.get("served_repo")
    if served and served not in kv_geometry.load_checkpoints():
        sys.exit(f"served checkpoint {served!r} is not recorded — run:\n"
                 f"  python3 _tools/kv_geometry.py fetch-checkpoint {served}")
    if a.folder:
        _, mj = read_models_json(a.folder)
        if mj.get("repo") and mj["repo"] != served:
            sys.exit(f"served_repo is {served!r} but {a.folder}/models.json says {mj['repo']!r}")
    elif served:
        print("  note: no --folder given, so the run's models.json is not kept")

    ordered = OrderedDict((k, entry[k]) for k in FIELDS)
    ordered["data_points"] = [OrderedDict(c=int(p["c"]), ttft_ms=p.get("ttft_ms"),
                                          tps=p.get("tps"))
                              for p in sorted(entry["data_points"],
                                              key=lambda p: int(p["c"]))]

    # Keep rows for one model together: insert after the last sibling, else append.
    idx = max((i for i, e in enumerate(entries) if e["model"] == ordered["model"]),
              default=None)
    if idx is None:
        entries.append(ordered)
        where = f"appended as entry {len(entries)} (new model)"
    else:
        entries.insert(idx + 1, ordered)
        where = f"inserted at position {idx + 2}, after the last {ordered['model']!r} row"

    write_data(doc)
    print(f"added {ordered['id']}\n  {where}\n  {len(entries)} entries total")
    if a.folder and os.path.exists(os.path.join(a.folder, "models.json")):
        kv_geometry.cmd_record_run(argparse.Namespace(id=ordered["id"], folder=a.folder))
    kv_geometry.cmd_apply(argparse.Namespace())          # fill the generated fields
    print("\nThe model's generated fields:")
    kv_geometry._show(ordered["model"])
    print("\nNow run:  python3 _tools/validate.py")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inspect", help="report what a result folder contains")
    i.add_argument("folder")
    i.set_defaults(fn=cmd_inspect)
    d = sub.add_parser("add", help="insert a finished entry JSON")
    d.add_argument("entry")
    d.add_argument("--folder", help="the result folder, so its models.json is kept with the row")
    d.set_defaults(fn=cmd_add)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
