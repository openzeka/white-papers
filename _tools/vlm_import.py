#!/usr/bin/env python3
"""Import the VLM benchmark tool's export into the VLM data store (assets/data/vlm-benchmarks/).

    python3 _tools/vlm_import.py <export.json>             # adds or updates its runs
    python3 _tools/vlm_import.py <export.json> --check     # reports, writes nothing
    python3 _tools/vlm_import.py <export.json> --replace   # rebuilds the file from this export only
    python3 _tools/vlm_import.py <export.json> --extra <extra.json>   # with a row's own extra section

<export.json> is the tool's results export: {"generated", "metrics", "runs":
[...], "system_info"}. Every configuration is two runs: "<tag>" (one camera,
image sizes x images per request) and "<tag>_conc" (one image per request,
image sizes x number of cameras). Both become one row whose data_points list
every measured cell: image size, images per request, cameras.

By default the runs of <export.json> are merged into the store: a run with the
same id is replaced, every other run is kept. An export usually
holds only the new runs, so --replace (which drops every row not in the export)
is only for rebuilding the whole file from one complete export.

Only public facts are kept. The export also carries host addresses, GPU slots,
container inventories and disk contents; none of it is copied. A device or
model not in the tables below stops the import rather than being guessed:
add it here first. Then run python3 _tools/validate_vlm.py.

--extra <extra.json> gives a run measurements of its own that do not fit the
explorer's matrix (Alpamayo2-Edge's driving test, say): {"<run id>": {"title",
"before", "tables": [{"caption", "head", "rows"}], "after"}}, every text in
en, tr and nl. It is stored as the row's "extra" and shown under the row's
explanation and on its page. A re-import of that run needs the same file again,
or the section is dropped. The file is made by a script from the measurement
results, like the export; validate_vlm.py checks its shape.
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench_store  # noqa: E402  (same folder; the VLM data store)
SIZES = ["480p", "720p", "1080p", "2K"]

# The export's device string starts with the product; the rest (address, GPU
# slot) is lab detail. name = shown in the explorer; full = the product.
# The first matching prefix wins, so a longer prefix goes before a shorter one.
DEVICES = [
    ("Jetson Orin NX 16 GB", "Jetson Orin NX 16GB", "orinnx",
     {"name": "Jetson Orin NX 16GB", "memory_gb": 16, "unified": True}),
    ("Jetson AGX Orin 32 GB module", "Jetson AGX Orin 32GB", "agxorin32",
     {"name": "Jetson AGX Orin 32GB", "memory_gb": 32, "unified": True}),
    ("Jetson AGX Orin 32 GB", "Jetson AGX Orin 32GB Developer Kit", "agxorin",
     {"name": "Jetson AGX Orin Developer Kit", "memory_gb": 32, "unified": True}),
    ("Jetson AGX Thor Developer Kit", "Jetson AGX Thor", "agxthor",
     {"name": "Jetson AGX Thor Developer Kit", "memory_gb": 128, "unified": True}),
    ("NVIDIA DGX Spark", "DGX Spark", "dgxspark",
     {"name": "NVIDIA DGX Spark", "memory_gb": 128, "unified": True}),
    ("NVIDIA DGX B300", "DGX B300 (1 GPU)", "b300",
     {"name": "NVIDIA DGX B300 (one of its eight B300 GPUs)", "memory_gb": 288, "unified": False}),
    ("RTX PRO 6000 Blackwell Max-Q", "RTX PRO 6000 Max-Q", "rtxpro6000maxq",
     {"name": "RTX PRO 6000 Blackwell Max-Q Workstation Edition", "memory_gb": 96, "unified": False}),
    ("RTX PRO 6000 Blackwell Workstation", "RTX PRO 6000", "rtxpro6000",
     {"name": "RTX PRO 6000 Blackwell Workstation Edition", "memory_gb": 96, "unified": False}),
]

# The export's model string -> (name shown, publisher repo, parameters as
# published, served checkpoint when it is a repackaging). A model also in the
# LLM explorer keeps that explorer's name and parameter figure.
MODELS = {
    "Inkling-2-Mini": ("Inkling-2-Mini", "thinkingmachines/Inkling-2-Mini", "26.4B", None),
    "Qwen3-VL-4B-Instruct": ("Qwen3-VL-4B-Instruct", "Qwen/Qwen3-VL-4B-Instruct", "4.4B", None),
    "Qwen3-VL-8B-Instruct": ("Qwen3-VL-8B-Instruct", "Qwen/Qwen3-VL-8B-Instruct", "8.8B", None),
    "Qwen3-VL-30B-A3B-Instruct": ("Qwen3-VL-30B-A3B-Instruct", "Qwen/Qwen3-VL-30B-A3B-Instruct", "30B", None),
    "Qwen3.5-4B": ("Qwen3.5-4B", "Qwen/Qwen3.5-4B", "4.7B", None),
    "Qwen3.6-35B-A3B": ("Qwen3.6-35B-A3B", "Qwen/Qwen3.6-35B-A3B", "35B", None),
    "nvidia/Qwen3.6-35B-A3B-NVFP4": ("Qwen3.6-35B-A3B", "Qwen/Qwen3.6-35B-A3B", "35B", "nvidia/Qwen3.6-35B-A3B-NVFP4"),
    "Qwen3.8-27B": ("Qwen3.8-27B", "Qwen/Qwen3.8-27B", "27B", None),
    "nvidia/Qwen3.8-27B-NVFP4-QAD": ("Qwen3.8-27B", "Qwen/Qwen3.8-27B", "27B", "nvidia/Qwen3.8-27B-NVFP4-QAD"),
    "RadixArk/Qwen4-35B-A3B-NVFP4": ("Qwen4-35B-A3B", "Qwen/Qwen4-35B-A3B", "35B", "RadixArk/Qwen4-35B-A3B-NVFP4"),
    "meta-models/Muse-Glimmer-1.5-30B-NVFP4": ("Muse-Glimmer-1.5-30B", "meta-models/Muse-Glimmer-1.5-30B", "30B",
                                               "meta-models/Muse-Glimmer-1.5-30B-NVFP4"),
    "gemma-4-26B-it": ("Gemma-4-26B-A4B-it", "google/gemma-4-26B-A4B-it", "26B", None),
    "gemma-4-31B-it": ("Gemma-4-31B-it", "google/gemma-4-31B-it", "31B", None),
    "nvidia/Gemma-4-31B-IT-NVFP4": ("Gemma-4-31B-it", "google/gemma-4-31B-it", "31B", "nvidia/Gemma-4-31B-IT-NVFP4"),
    "gemma-4-E4B-it": ("Gemma-4-E4B-it", "google/gemma-4-E4B-it", "8.0B", None),
    "gemma-4-E2B-it": ("Gemma-4-E2B-it", "google/gemma-4-E2B-it", "5.1B", None),
    "medgemma-1.5-4b-it": ("MedGemma-1.5-4B-it", "google/medgemma-1.5-4b-it", "4.3B", None),
    "nvidia/Cosmos-Reason1-7B": ("Cosmos-Reason1-7B", "nvidia/Cosmos-Reason1-7B", "8.3B", None),
    "nvidia/Cosmos-Reason2-2B": ("Cosmos-Reason2-2B", "nvidia/Cosmos-Reason2-2B", "2.4B", None),
    "Cosmos-Reason2-8B": ("Cosmos-Reason2-8B", "nvidia/Cosmos-Reason2-8B", "8.8B", None),
    "nvidia/Cosmos-Reason2-8B": ("Cosmos-Reason2-8B", "nvidia/Cosmos-Reason2-8B", "8.8B", None),
    "nvidia/Cosmos3-Edge": ("Cosmos3-Edge", "nvidia/Cosmos3-Edge", "3.9B", None),
    # the vision-language part (2.45B) is what vLLM serves; 2.7B = with the 0.2B trajectory expert, as published
    "nvidia/Alpamayo2-Edge": ("Alpamayo2-Edge", "nvidia/Alpamayo2-Edge", "2.7B", None),
    # vLLM serves its 32B Qwen3-VL part; 34.3B = with the 2.3B diffusion expert, as published
    "nvidia/Alpamayo2-Super": ("Alpamayo2-Super", "nvidia/Alpamayo2-Super", "34.3B", None),
    "nvidia/Cosmos3-Nano": ("Cosmos3-Nano", "nvidia/Cosmos3-Nano", "16B", None),
    "nvidia/Eagle2.5-8B": ("Eagle2.5-8B", "nvidia/Eagle2.5-8B", "8.1B", None),
    "nvidia/Llama-3.1-Nemotron-Nano-VL-8B-V1": ("Llama-3.1-Nemotron-Nano-VL-8B", "nvidia/Llama-3.1-Nemotron-Nano-VL-8B-V1", "8.7B", None),
    "nvidia/NVIDIA-Nemotron-Nano-12B-v2-VL": ("Nemotron-Nano-12B-v2-VL", "nvidia/NVIDIA-Nemotron-Nano-12B-v2-VL-BF16", "13B", None),
    "google/gemma-4-26B-A4B-it": ("Gemma-4-26B-A4B-it", "google/gemma-4-26B-A4B-it", "26B", None),
    "Qwen/Qwen3.5-0.8B": ("Qwen3.5-0.8B", "Qwen/Qwen3.5-0.8B", "0.9B", None),
    "Qwen/Qwen3.5-2B": ("Qwen3.5-2B", "Qwen/Qwen3.5-2B", "2.3B", None),
    "Qwen/Qwen3.5-9B": ("Qwen3.5-9B", "Qwen/Qwen3.5-9B", "9.7B", None),
    "Qwen/Qwen3.5-27B": ("Qwen3.5-27B", "Qwen/Qwen3.5-27B", "27B", None),
    "Qwen/Qwen3.5-27B-FP8": ("Qwen3.5-27B", "Qwen/Qwen3.5-27B", "27B", "Qwen/Qwen3.5-27B-FP8"),
    "Qwen/Qwen3.5-35B-A3B-FP8": ("Qwen3.5-35B-A3B", "Qwen/Qwen3.5-35B-A3B", "35B", "Qwen/Qwen3.5-35B-A3B-FP8"),
    "nvidia/Qwen3.5-122B-A10B-NVFP4": ("Qwen3.5-122B-A10B", "Qwen/Qwen3.5-122B-A10B", "122B", "nvidia/Qwen3.5-122B-A10B-NVFP4"),
    "Qwen/Qwen3.6-27B-FP8": ("Qwen3.6-27B", "Qwen/Qwen3.6-27B", "27B", "Qwen/Qwen3.6-27B-FP8"),
    "Qwen/Qwen3.6-27B": ("Qwen3.6-27B", "Qwen/Qwen3.6-27B", "27B", None),
    "Qwen/Qwen3.5-35B-A3B": ("Qwen3.5-35B-A3B", "Qwen/Qwen3.5-35B-A3B", "35B", None),
    "Qwen/Qwen-Drive-1.0-4B": ("Qwen-Drive-1.0-4B", "Qwen/Qwen-Drive-1.0-4B", "4.5B", None),
    "nvidia/Llama-4-Scout-17B-16E-Instruct-NVFP4": ("Llama-4-Scout-17B-16E-Instruct", "meta-llama/Llama-4-Scout-17B-16E-Instruct", "109B",
                                                    "nvidia/Llama-4-Scout-17B-16E-Instruct-NVFP4"),
    "nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4": ("NVIDIA-Nemotron-3.5-Super-VL-120B-A12B", "nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16",
                                                            "120B", "nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4"),
    "cloudnathan5/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-NVFP4": ("NVIDIA-Nemotron-3.5-Bolt-74B-A9B", "nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16",
                                                            "74B", "cloudnathan5/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-NVFP4"),
    "mistralai/Mistral-Small-4-119B-2603-NVFP4": ("Mistral-Small-4-119B-2603", "mistralai/Mistral-Small-4-119B-2603", "119B",
                                                  "mistralai/Mistral-Small-4-119B-2603-NVFP4"),
    "microsoft/Fara1.5-27B": ("Fara1.5-27B", "microsoft/Fara1.5-27B", "27B", None),
    "zai-org/GLM-4.6V-Flash": ("GLM-4.6V-Flash", "zai-org/GLM-4.6V-Flash", "10B", None),
    "apple/LensVLM-9B": ("LensVLM-9B", "apple/LensVLM-9B", "9.4B", None),
    "XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B": ("MiMo-V2.6-Distill-Qwen-9B", "XiaomiMiMo/MiMo-V2.6-Distill-Qwen-9B", "9.4B", None),
    "h2oai/h2o-lightning-4b": ("H2O-Lightning-4B", "h2oai/h2o-lightning-4b", "4.7B", None),
    "ibm-granite/granite-vision-4.1-4b": ("Granite-Vision-4.1-4B", "ibm-granite/granite-vision-4.1-4b", "4.0B", None),
    "LiquidAI/LFM2.5-VL-3B": ("LFM2.5-VL-3B", "LiquidAI/LFM2.5-VL-3B", "3.1B", None),
    "LiquidAI/d1-3B": ("d1-3B", "LiquidAI/d1-3B", "3.1B", None),
    "openbmb/MiniCPM-V-4.6": ("MiniCPM-V-4.6", "openbmb/MiniCPM-V-4.6", "1.3B", None),
    "openbmb/MiniCPM-V-4.7-1B": ("MiniCPM-V-4.7-1B", "openbmb/MiniCPM-V-4.7-1B", "1.6B", None),
    "openbmb/MiniCPM-V-4.7-35B-A3B": ("MiniCPM-V-4.7-35B-A3B", "openbmb/MiniCPM-V-4.7-35B-A3B", "35B", None),
}

ADDRESS = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b")


def device_of(s):
    for prefix, name, code, info in DEVICES:
        if s.startswith(prefix):
            return name, code, info
    sys.exit(f"unknown device {ADDRESS.sub('<address>', s)!r}: add it to DEVICES in {__file__}")


def platform_of(s):
    m = re.search(r"L4T (R[\d.]+)", s)
    return f"L4T {m.group(1)}" if m else None


def engine_of(s):
    """('llama.cpp', '6d78fb0') or ('vLLM', '0.28.0'), and the public settings."""
    s = ADDRESS.sub("", s)
    if s.startswith("llama.cpp"):
        name, m = "llama.cpp", re.match(r"llama\.cpp (\S+)", s)
    elif s.startswith("vLLM"):
        name, m = "vLLM", re.match(r"vLLM (\d[\w.+]*)", s)  # 0.28.0, or a nightly's 0.32.0rc1.dev190+g3f1bcfd82
    elif s.startswith("SGLang"):
        name, m = "SGLang", re.match(r"SGLang (\d[\w.+]*)", s)
    else:
        sys.exit(f"unknown engine {s!r}")
    return name, m.group(1) if m else None


def settings_of(run, conc):
    """The serving settings worth stating publicly, as a short note."""
    text = " ".join([run["engine"], run["quant"], (conc or {}).get("engine", "")])
    notes = []
    if "GGUF" in run["quant"]:
        notes.append("GGUF weights")
    if re.search(r"--no-cache-prompt|no prompt cache|prefix cache off", text):
        notes.append("prompt cache off")
    if "unique images per request" in text:
        # a shared server that kept prefix caching on: every request carried new images, so nothing was reused
        notes.append("prefix cache on, unique images per request")
    m = re.search(r"tensor-parallel-size (\d+)", text)
    if m:
        notes.append(f"{m.group(1)} GPU" + ("s" if m.group(1) != "1" else ""))
    if "enable_thinking false" in text:
        notes.append("thinking off")
    if "thinking always on" in text:
        # a model whose chat template has no switch: the first token is its first reasoning token
        notes.append("thinking always on")
    elif "thinking on" in text:
        # served with the model's default (reasoning on): the first token is its first reasoning token
        notes.append("thinking on")
    m = re.search(r"DSpark speculative decoding k=(\d+)", text)
    if m:
        notes.append(f"DSpark speculative decoding (k={m.group(1)})")
    m = re.search(r"DFlash2 speculative decoding k=(\d+)", text)
    if m:
        notes.append(f"DFlash2 speculative decoding (k={m.group(1)})")
    m = re.search(r"(\d+) parallel slots", (conc or {}).get("engine", ""))
    if m:
        notes.append(f"{m.group(1)} parallel slots")
    elif "parallel slots = max concurrency" in (conc or {}).get("engine", ""):
        notes.append("parallel slots = cameras")
    m = re.search(r"max-num-seqs (\d+)", text)
    if m:
        notes.append(f"max-num-seqs {m.group(1)}")
        # the camera-limit levels ran on a server restarted with room for every camera
        # (runs that kept one server for every phase record the same figure: nothing to add)
        cl = ((conc or {}).get("perf_settings") or {}).get("camera_limit") or {}
        if cl.get("max_num_seqs") and cl.get("levels") and str(cl["max_num_seqs"]) != m.group(1):
            notes[-1] += f" ({cl['resolution']}, {min(cl['levels'])} or more cameras: {cl['max_num_seqs']})"
    m = re.search(r"max-running-requests (\d+)", text)
    if m:
        notes.append(f"max-running-requests {m.group(1)}")
    m = (re.search(r"max-model-len (\d+)", text)
         if "shared server as deployed" in text or "model card command" in text else None)
    if m:
        notes.append(f"max-model-len {m.group(1)}")
    if "vllm-omni" in text:
        notes.append("vLLM-Omni image")
    if "cuda-compat-orin" in text or "compat driver" in text:
        notes.append("CUDA 13.2 compatibility driver on JetPack 6.2")
    if "nvidia-ai-iot/vllm" in text:
        notes.append("NVIDIA Jetson vLLM container")
    m = re.search(r"(\d+) checkpoint loading fixes backported from vLLM nightly", text)
    if m:
        notes.append(f"{m.group(1)} loading fixes from vLLM nightly")
    return "; ".join(notes) or None


def cells(run):
    out = {}
    for p in run.get("perf") or []:
        if p.get("Error"):
            continue
        key = (p["Resolution"], p["Images/Req"], p["Concurrency"])
        out[key] = {"res": p["Resolution"], "images": p["Images/Req"], "c": p["Concurrency"],
                    "ttft_s": round(p["TTFT Mean (ms)"] / 1000, 3), "tps": p["TPS Mean"],
                    "requests": p["Valid"] + p["Failed"], "failed": p["Failed"]}
    return out


def limits_of(run, conc):
    """Where a run went on until a request failed: the first image count per
    image size (one camera) and the first number of cameras (one image) that
    failed. {"images": {"720p": 512}, "cameras": {"720p": 128}}, or None."""
    out = {}
    fa = (run.get("perf_settings") or {}).get("failed_at") or {}
    if fa:
        out["images"] = {res: fa[res] for res in SIZES if res in fa}
    cl = ((conc or {}).get("perf_settings") or {}).get("camera_limit") or {}
    if cl.get("failed_at"):
        out["cameras"] = {cl["resolution"]: cl["failed_at"]}
    return out or None


def slug(s):
    return re.sub(r"[^a-z0-9.]+", "-", s.lower()).strip("-")


def build(doc):
    runs = {r["tag"]: r for r in doc["runs"]}
    rows, models, devices = [], {}, {}
    for tag, run in runs.items():
        if tag.endswith("_conc"):
            continue
        conc = runs.get(tag + "_conc")
        if run["model"] not in MODELS:
            sys.exit(f"unknown model {run['model']!r}: add it to MODELS in {__file__}")
        name, repo, params, served = MODELS[run["model"]]
        dev, code, info = device_of(run["device"])
        devices[dev] = info
        models[name] = {"repo": repo, "params": params}
        quant = run["quant"].split()[0]
        engine, version = engine_of(run["engine"])
        pts = cells(run)
        pts.update(cells(conc) if conc else {})  # the camera sweep wins where both measured a cell
        row = {
            "id": f"{slug(name)}_{code}_{quant.lower().replace('_', '')}_{engine.replace('.', '').lower()}",
            "model": name, "device": dev, "quantization": quant, "engine": engine,
            "engine_version": version, "platform": platform_of(run["device"]),
            "served_repo": served, "notes": settings_of(run, conc),
            "data_points": [pts[k] for k in sorted(pts, key=lambda k: (SIZES.index(k[0]), k[1], k[2]))],
        }
        limits = limits_of(run, conc)
        if limits:
            row["limits"] = limits
        rows.append(row)
    ids = [r["id"] for r in rows]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        sys.exit(f"two runs map to the same id: {dup}")
    order = [d[1] for d in DEVICES]
    rows.sort(key=lambda r: (r["model"].lower(), order.index(r["device"]), r["quantization"], r["engine"]))
    return {
        "source": {"tool": "VLM Benchmark Tool", "exported": doc.get("generated")},
        "config": {"response_target_s": 3, "images": 1},
        "workload": {"prompt": "Describe the scene.", "max_tokens": 128, "photos": 16,
                     "sizes": {"480p": "854×480", "720p": "1280×720", "1080p": "1920×1080", "2K": "2560×1440"}},
        "devices": {d[1]: devices[d[1]] for d in DEVICES if d[1] in devices},
        "models": dict(sorted(models.items(), key=lambda kv: kv[0].lower())),
        "benchmarks": rows,
    }


def merge(old, new):
    """The existing file with the export's rows added or replaced, by id."""
    rows = {r["id"]: r for r in old.get("benchmarks", [])}
    added = [r["id"] for r in new["benchmarks"] if r["id"] not in rows]
    replaced = [r["id"] for r in new["benchmarks"] if r["id"] in rows]
    rows.update({r["id"]: r for r in new["benchmarks"]})
    order = [d[1] for d in DEVICES]
    out = dict(old)
    out["source"] = new["source"]
    out["devices"] = {d: {**old.get("devices", {}), **new["devices"]}[d] for d in order
                      if d in {**old.get("devices", {}), **new["devices"]}}
    out["models"] = dict(sorted({**old.get("models", {}), **new["models"]}.items(), key=lambda kv: kv[0].lower()))
    out["benchmarks"] = sorted(rows.values(), key=lambda r: (r["model"].lower(), order.index(r["device"]),
                                                            r["quantization"], r["engine"]))
    return out, added, replaced


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("export")
    ap.add_argument("--check", action="store_true", help="report only, write nothing")
    ap.add_argument("--replace", action="store_true", help="drop every row not in this export")
    ap.add_argument("--extra", help="JSON {run id: extra section} for runs of this export")
    a = ap.parse_args()
    data = build(json.load(open(a.export, encoding="utf-8")))
    if a.extra:
        extras = json.load(open(a.extra, encoding="utf-8"))
        unknown = sorted(set(extras) - {r["id"] for r in data["benchmarks"]})
        if unknown:
            sys.exit(f"--extra names runs that are not in the export: {unknown}")
        for r in data["benchmarks"]:
            if r["id"] in extras:
                r["extra"] = extras[r["id"]]
    print(f"export: {len(data['benchmarks'])} runs, "
          f"{sum(len(r['data_points']) for r in data['benchmarks'])} measured cells")
    for r in data["benchmarks"]:
        print(f"  {r['id']}  ({r['model']} · {r['device']} · {r['quantization']} · {r['engine']}"
              f"{' · ' + r['notes'] if r['notes'] else ''})")
    store = os.path.relpath(bench_store.VLM_DIR)
    if os.path.exists(os.path.join(bench_store.VLM_DIR, "index.json")) and not a.replace:
        data, added, replaced = merge(bench_store.load_vlm(), data)
        print(f"merged into {store}: {len(added)} added, {len(replaced)} replaced, "
              f"{len(data['benchmarks'])} rows in all")
        for i in added:
            print(f"  + {i}")
    if not a.check:
        bench_store.save_vlm(data)
        print(f"wrote {store}")


if __name__ == "__main__":
    main()
