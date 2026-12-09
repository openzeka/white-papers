#!/usr/bin/env python3
"""Check the update records of published white papers and explorers.

    python3 _tools/check_updates.py        # exit 0 = consistent

One file per updated page, _data/updates/<page_id>.yml (format:
skills/add-white-paper/SKILL.md, "Updating a published paper or explorer").
Updates are additions only — fixes, retitles and wording are never recorded.
The changelog lists every update (_plugins/changelog.rb). For each file:

- the page_id is a white paper or an explorer with a twin in every language;
- `updates` is a non-empty list, newest first; every date is YYYY-MM-DD, not
  before the paper's `date` and not after its `last_modified_date` (in every
  language); every type is one of section, measurements, method;
- every update has text in every language, and so has `status` if present;
  no company name in any of it (company details live in company.yml);
- every section an update names is an explicit heading id `{#id}` in every
  language, starting with a letter (kramdown ignores `{#2-intro}`) — an
  automatic id differs per language and changes with the heading's wording;
- every language's page places {% include updates.html %} (explorers:
  {% include updates.html compact=true %}).

The build (_plugins/updates.rb) fails on the same mistakes; this finds
them without a build.
"""
import datetime, glob, io, os, re, sys

try:
    import yaml
except ImportError:
    sys.exit("needs PyYAML (pip install pyyaml)")

LANGS = ["en", "tr", "nl"]
TYPES = {"section", "measurements", "method"}
COMPANY = re.compile(r"openzeka|cordatus", re.I)
ID = re.compile(r"^[A-Za-z][\w:-]*$")


def paper_files():
    """page_id → {lang: path} for every paper."""
    out = {}
    pages = [p for l in ("", "tr/", "nl/") for p in glob.glob(f"{l}papers/*.md") + glob.glob(f"{l}*-inference-benchmarks.md")]
    for path in pages:
        if path.endswith("/index.md"):
            continue
        head = io.open(path, encoding="utf-8").read().split("\n---", 1)[0]
        pid = re.search(r"^page_id:\s*(\S+)", head, re.M)
        lang = re.search(r"^lang:\s*(\S+)", head, re.M)
        if pid and lang:
            out.setdefault(pid.group(1), {})[lang.group(1)] = path
    return out


def front_date(text, key):
    m = re.search(rf"^{key}:\s*(\d{{4}}-\d{{2}}-\d{{2}})", text, re.M)
    return datetime.date.fromisoformat(m.group(1)) if m else None


errors = []
papers = paper_files()
files = sorted(glob.glob("_data/updates/*.yml"))
for f in files:
    pid = os.path.basename(f)[:-4]
    data = yaml.safe_load(io.open(f, encoding="utf-8")) or {}
    paths = papers.get(pid, {})
    missing = [l for l in LANGS if l not in paths]
    if missing:
        errors.append(f"{f}: no {', '.join(missing)} paper or explorer with page_id {pid}")
        continue
    src = {l: io.open(paths[l], encoding="utf-8").read() for l in LANGS}
    ups = data.get("updates")
    if not isinstance(ups, list) or not ups:
        errors.append(f"{f}: needs a non-empty `updates:` list")
        continue
    status = data.get("status")
    if status is not None:
        for l in LANGS:
            t = str((status or {}).get(l, "")).strip()
            if not t:
                errors.append(f"{f}: status has no {l} text")
            elif COMPANY.search(t):
                errors.append(f"{f}: status ({l}) names a company")
    for l in LANGS:
        if not re.search(r"\{% include updates\.html( compact=true)? %\}", src[l]):
            errors.append(f"{paths[l]}: has updates but no {{% include updates.html %}}")
    prev = None
    for i, e in enumerate(ups, 1):
        where = f"{f} update {i}"
        d = e.get("date")
        if not isinstance(d, datetime.date):
            errors.append(f"{where}: date must be YYYY-MM-DD")
            d = None
        if e.get("type") not in TYPES:
            errors.append(f"{where}: type must be one of {sorted(TYPES)}")
        if d:
            if prev and d > prev:
                errors.append(f"{where}: {d} is newer than the update above it — keep newest first")
            prev = d
            for l in LANGS:
                pub, mod = front_date(src[l], "date"), front_date(src[l], "last_modified_date")
                if pub and d < pub:
                    errors.append(f"{where}: {d} is before the page's date {pub} ({l})")
                if i == 1 and mod and d > mod:
                    errors.append(f"{paths[l]}: last_modified_date {mod} is before the latest update {d}")
        text = e.get("text") or {}
        for l in LANGS:
            t = str(text.get(l, "")).strip()
            if not t:
                errors.append(f"{where}: no {l} text")
            elif COMPANY.search(t):
                errors.append(f"{where}: {l} text names a company")
        secs = e.get("sections") or []
        if not isinstance(secs, list):
            errors.append(f"{where}: sections must be a list of heading ids")
            secs = []
        for s in secs:
            s = str(s)
            if not ID.match(s):
                errors.append(f"{where}: section id {s!r} must start with a letter (letters, digits, - _ :)")
                continue
            for l in LANGS:
                if not re.search(rf"^#{{2,6}} .*\{{#{re.escape(s)}\}}\s*$", src[l], re.M):
                    errors.append(f"{where}: no heading with {{#{s}}} in {paths[l]}")

for x in errors:
    print("ERROR", x)
print(f"{len(files)} page(s) with updates, {len(errors)} error(s)")
sys.exit(1 if errors else 0)
