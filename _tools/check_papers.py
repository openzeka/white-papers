#!/usr/bin/env python3
"""Check that every white paper is wired into the site consistently.

    python3 _tools/check_papers.py        # exit 0 = consistent

For each papers/<slug>.md it checks: a twin exists in every translation
language (tr/papers/<slug>.md, nl/papers/<slug>.md); all carry the required
front matter; the twins agree on page_id, permalink, parent, nav_order and
date; no two papers share a nav_order; the README library table lists the
papers in nav_order order; and _data/paper_categories.yml puts every paper
in exactly one category, with a title and description in every language,
and gives every paper a topic in every language and a platform (the /papers/
tables and the sidebar groups are built from it;
every papers/index.md must include _includes/paper-catalog.html). Whether the
twins are faithful translations is _tools/check_translation.py's job.

It also checks the company-identity blocks: every
{% include company/block.html name="…" %} and
{% include company/product-button.html product="…" %} in a paper must name a
key that exists in that paper's language file, _data/<lang>/company.yml; and no
paper may carry company details written out by hand ("Prepared by" /
"Hazırlayan" lines, purchase-button links, the legal name, contact email or
phone) — those belong in company.yml.
"""
import io, re, sys, glob, os

REQUIRED = ["title", "parent", "nav_order", "lang", "page_id", "date",
            "card_tag", "description", "permalink", "last_modified_date"]
SAME = ["page_id", "permalink", "parent", "nav_order", "date"]
LANGS = ["tr", "nl"]          # translations; English is the source at the root


def front(path):
    s = io.open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n", s, re.S)
    fm = {}
    for line in (m.group(1) if m else "").splitlines():
        k = re.match(r"^([a-z_]+):\s*(.*)$", line)
        if k:
            fm[k.group(1)] = k.group(2).strip().strip('"')
    return fm


def mini_yaml(path):
    """The subset of YAML _data/paper_categories.yml uses (maps, lists of maps,
    quoted or plain scalars, # comments), so the check needs only the standard
    library."""
    lines = []
    for raw in io.open(path, encoding="utf-8"):
        t = raw.rstrip("\n")
        if not t.strip() or t.lstrip().startswith("#"):
            continue
        lines.append(t)
    pos = 0

    def scalar(v):
        v = v.strip()
        return v[1:-1].replace('\\"', '"') if len(v) > 1 and v[0] == v[-1] == '"' else v

    def ind(t):
        return len(t) - len(t.lstrip(" "))

    def block(level):
        nonlocal pos
        if lines[pos].lstrip().startswith("- "):
            out = []
            while pos < len(lines) and ind(lines[pos]) == level and lines[pos].lstrip().startswith("- "):
                t = lines[pos]
                lines[pos] = " " * (level + 2) + t.lstrip()[2:]
                out.append(block(level + 2))
            return out
        out = {}
        while pos < len(lines) and ind(lines[pos]) == level and not lines[pos].lstrip().startswith("- "):
            k, _, v = lines[pos].strip().partition(":")
            pos += 1
            if v.strip():
                out[k] = scalar(v)
            elif pos < len(lines) and ind(lines[pos]) >= level:
                out[k] = block(ind(lines[pos]))
            else:
                out[k] = None
        return out

    return block(0) if lines else {}


errors = []
papers = {}
for en in sorted(glob.glob("papers/*.md")):
    slug = os.path.basename(en)[:-3]
    if slug == "index":
        continue
    a = front(en)
    twins = [("en", a, en)]
    for lang in LANGS:
        path = f"{lang}/{en}"
        if not os.path.exists(path):
            errors.append(f"{slug}: no {lang} twin at {path}")
            continue
        twins.append((lang, front(path), path))
        if os.path.isdir(f"{lang}/papers/{slug}"):
            errors.append(f"{slug}: {lang}/papers/{slug}/ exists — images belong only under papers/{slug}/")
    for lang, fm, path in twins:
        missing = [k for k in REQUIRED if not fm.get(k)]
        if missing:
            errors.append(f"{path}: missing {', '.join(missing)}")
        if fm.get("lang") != lang:
            errors.append(f"{path}: lang should be {lang}")
        for k in SAME:
            if lang != "en" and a.get(k) != fm.get(k):
                errors.append(f"{slug}: {k} differs — en {a.get(k)!r}, {lang} {fm.get(k)!r}")
    if a.get("permalink") != f"/papers/{slug}/":
        errors.append(f"{slug}: permalink should be /papers/{slug}/")
    papers[slug] = float(a.get("nav_order") or 0)

for lang in LANGS:
    for path in glob.glob(f"{lang}/papers/*.md"):
        if not os.path.exists(path[len(lang) + 1:]):
            errors.append(f"{path}: no English twin at {path[len(lang) + 1:]}")

seen = {}
for slug, n in papers.items():
    if n in seen:
        errors.append(f"nav_order {n:g} used by both {seen[n]} and {slug}")
    seen[n] = slug

def readme_order(path="README.md"):
    s = io.open(path, encoding="utf-8").read()
    lib = s[s.index("## Research & Engineering Library"):]
    lib = lib[:lib.index("\n---\n")]
    return re.findall(r"^\| \[[^\]]*\]\(https://whitepapers\.openzeka\.com/papers/([^/)]+)/\)", lib, re.M)


expected = sorted(papers, key=papers.get)
# The sidebar groups a paper under the page whose title equals its `parent`,
# so every language's papers index must carry that exact title — a translated
# title leaves that language's papers out of the group.
parents = {front(p).get("parent") for p in glob.glob("papers/*.md") if not p.endswith("index.md")}
for idx in ["papers/index.md"] + [f"{l}/papers/index.md" for l in LANGS]:
    if not os.path.exists(idx):
        errors.append(f"{idx} is missing")
        continue
    if front(idx).get("title") not in parents:
        errors.append(f"{idx}: title {front(idx).get('title')!r} must be the papers' parent {sorted(parents)} — the sidebar matches them by name")
    if "{% include paper-catalog.html %}" not in io.open(idx, encoding="utf-8").read():
        errors.append(f"{idx}: must include {{% include paper-catalog.html %}} — the contents are built from _data/paper_categories.yml")

got = readme_order()
if got != expected:
    missing = [s for s in expected if s not in got]
    extra = [s for s in got if s not in expected]
    errors.append("README.md library table: rows do not match nav_order"
                  + (f" — missing {missing}" if missing else "")
                  + (f" — unknown {extra}" if extra else "")
                  + ("" if missing or extra else f" — expected {expected}"))

# ── Categories (_data/paper_categories.yml) ─────────────────────────────
CATS = "_data/paper_categories.yml"
cat_data = mini_yaml(CATS) if os.path.exists(CATS) else {}
by_slug = {s: front(f"papers/{s}.md").get("page_id") for s in papers}
page_ids = set(by_slug.values())
placed = {}
for c in (cat_data.get("categories") or []):
    cid = c.get("id")
    for k in ["title", "description"]:
        for l in ["en"] + LANGS:
            if not (c.get(k) or {}).get(l):
                errors.append(f"{CATS}: category {cid} has no {k} in {l}")
    for e in (c.get("papers") or []):
        pid = e.get("id")
        if pid not in page_ids:
            errors.append(f"{CATS}: {cid} lists {pid}, which is no paper's page_id")
        if pid in placed:
            errors.append(f"{CATS}: {pid} is in both {placed[pid]} and {cid}")
        placed[pid] = cid
        for l in ["en"] + LANGS:
            if not (e.get("topic") or {}).get(l):
                errors.append(f"{CATS}: {pid} has no topic in {l}")
        if not e.get("platform"):
            errors.append(f"{CATS}: {pid} has no platform")
for pid in sorted(page_ids - set(placed)):
    errors.append(f"{CATS}: {pid} is in no category — add it under one")
for e in (cat_data.get("explorers") or []):
    if not all((e.get("topic") or {}).get(l) for l in ["en"] + LANGS) or not e.get("platform"):
        errors.append(f"{CATS}: explorer {e.get('id')} needs a topic in every language and a platform")
    if not glob.glob(f"{e.get('id')}.md"):
        errors.append(f"{CATS}: explorer {e.get('id')} has no page {e.get('id')}.md")

# ── Company identity ─────────────────────────────────────────────────────
# company.yml is read with a regex rather than a YAML library, so the check
# needs nothing beyond the standard library: top-level keys start in column 0,
# product keys are indented two spaces under `products:`.
def company_keys(lang):
    path = f"_data/{lang}/company.yml"
    if not os.path.exists(path):
        errors.append(f"{path} is missing")
        return set(), set()
    s = io.open(path, encoding="utf-8").read()
    top = set(re.findall(r"^([a-z_]+):", s, re.M))
    m = re.search(r"^products:\n((?:  .*\n?)*)", s, re.M)
    products = set(re.findall(r"^  ([a-z0-9-]+):", m.group(1), re.M)) if m else set()
    return top, products


BLOCK = re.compile(r'\{%-?\s*include\s+company/block\.html\s+name="([^"]+)"')
PRODUCT = re.compile(r'\{%-?\s*include\s+company/product-button\.html\s+product="([^"]+)"')
HANDWRITTEN = [
    (re.compile(r"^\*(Prepared by|Hazırlayan):", re.M), '"Prepared by" line — use {% include company/block.html name="prepared_by" %}'),
    (re.compile(r'class="product-card-btn"'), 'purchase button — use {% include company/product-button.html product="…" %}'),
    (re.compile(r"Teknoloji A\.Ş\."), "company legal name — use a company.yml block"),
    (re.compile(r"support@openzeka\.com"), "company contact email — use a company.yml block"),
    (re.compile(r"\+90 312 266 2055"), "company phone — use a company.yml block"),
]
for lang, pattern in [("en", "papers/*.md")] + [(l, f"{l}/papers/*.md") for l in LANGS]:
    top, products = company_keys(lang)
    for path in sorted(glob.glob(pattern)):
        s = io.open(path, encoding="utf-8").read()
        for name in BLOCK.findall(s):
            if name not in top:
                errors.append(f"{path}: company block {name!r} is not in _data/{lang}/company.yml")
        for name in PRODUCT.findall(s):
            if name not in products:
                errors.append(f"{path}: product {name!r} has no URL under products in _data/{lang}/company.yml")
        for rx, what in HANDWRITTEN:
            for m in rx.finditer(s):
                line = s.count("\n", 0, m.start()) + 1
                errors.append(f"{path}:{line}: hand-written {what}")

# The LLM benchmark tool is the LLM Benchmark Tool, https://github.com/openzeka/llm-benchmark
# (renamed from an earlier repository). Every page that cites it links that URL.
OLD_TOOL = re.compile(r"CordatusAI/llm-benchmark|CordatusAI LLM Benchmark", re.I)
pages = sorted(set(glob.glob("*.md") + glob.glob("papers/*.md") +
                   [f for l in LANGS for f in glob.glob(f"{l}/*.md") + glob.glob(f"{l}/papers/*.md")]))
for path in pages:
    s = io.open(path, encoding="utf-8").read()
    if not s.startswith("---"):          # site pages only (front matter)
        continue
    for m in OLD_TOOL.finditer(s):
        line = s.count("\n", 0, m.start()) + 1
        errors.append(f"{path}:{line}: old benchmark-tool name or link — cite the [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark)")

for e in errors:
    print("ERROR", e)
print(f"{len(papers)} papers, {len(errors)} error(s)")
sys.exit(1 if errors else 0)
