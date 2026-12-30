---
name: add-white-paper
description: Add a new white paper to whitepapers.openzeka.com, in English, Turkish and Dutch. Use whenever the user asks to add, publish or create a white paper, report, guide or benchmark write-up on the site. Creates the three language pages with the right front matter, translates by the site's terminology rules, places the paper in a category, adds it to the README and the changelog, prepares it for later updates, and checks the result. Also covers recording an update to a published paper or explorer.
---

# Add a white paper

Every paper exists **three times**: `papers/<slug>.md` (English, the source),
`tr/papers/<slug>.md` (Turkish) and `nl/papers/<slug>.md` (Dutch). Five lists
show the papers, and all five must pick the new one up correctly:

| List | Ordered by | Automatic? |
|---|---|---|
| Home page "All White Papers" cards | `date`, newest first | **Yes** — from front matter |
| Sidebar under White Papers, grouped by category | category, then `date`, newest first | No — you choose the category (step 4) |
| `/papers/` contents page (a table per category) | same as the sidebar | No — you add the paper to a category in `_data/paper_categories.yml` (step 4) |
| `README.md` "Research & Engineering Library" table (the GitHub front page) | `nav_order` | No — you add the row |
| `/changelog/` and "What's new" on the home page (the newest paper or update of the last 45 days leads it) | entries in `_data/changelog.yml`, newest first | No — you add the entry (step 6) |

Later, when the paper gains a section, measurements or a method, the paper's
update panel, the section marks, the changelog and the home page pick the
update up from one file (see "Updating a published paper or explorer"). Two
things in step 2 prepare the paper for that: the update panel's include and
explicit heading ids.

## 1. Confirm the details with the user — before writing any file

**Do not create or edit anything until the user has answered.** Read the draft,
then send the user one message proposing a value for each item below and wait
for their reply. Propose, never pick silently — even where the default seems
obvious, the user confirms it:

- **Content in all three languages.** English is the source. If the Turkish
  or Dutch version was not provided, ask whether you should translate it or
  whether a translation exists. Every translation — yours or supplied — follows
  [`TERMINOLOGY.md`](TERMINOLOGY.md) in this folder: what is never translated,
  the register, and the term to use for each concept in each language.
- **The slug** — propose one: **English**, lowercase, hyphenated, e.g.
  `qwen3.6-27b-dgx-spark-benchmark`. It becomes the URL `/papers/<slug>/` in
  every language. Changing it later needs a `redirect_from:` line with the old
  URL in all three files, or existing links break.
- **The publication date** — propose today's date.
- **The title and one-sentence description** in each language (step 2).
- **The `card_tag`** — propose one from the existing list (step 2).
- **Its category** — propose one of the categories in
  `_data/paper_categories.yml` (step 4).
- **Its topic position** (`nav_order`, for the README) — propose the paper it
  follows, with the reason (step 3), and name any papers that would be
  renumbered.
- **The images**, if the draft refers to any.

If the draft looks like a test, a placeholder or unfinished work (placeholder
numbers, "draft", "TBD"), say so and ask whether it should be added at all.

## 2. Create the three pages

Same slug in all three folders. Write English first; translate it into Turkish
and Dutch by [`TERMINOLOGY.md`](TERMINOLOGY.md). Front matter, in this order:

```yaml
---
title: <Title in this language>
parent: White Papers
nav_order: <see step 3>
lang: en                      # tr / nl in the translations
page_id: <slug>
date: 2026-09-24              # publication date — see below
card_tag: "LLM Benchmark"     # short label on the home card, in this language
description: >-
  One or two sentences in this language. This is both the home-page card text
  and the page's meta description.
permalink: /papers/<slug>/
last_modified_date: 2026-09-24
toc: true
---
```

- **`page_id`, `permalink`, `parent`, `nav_order` and `date` are identical in
  all three files.** `permalink` is `/papers/<slug>/` in every language — the
  site adds `/tr` or `/nl` itself.
- **`date` puts the paper on the home page.** It is the publication date, and
  the card's month ("September 2026" / "Eylül 2026") is generated from it. Do
  not add a `card_order` or `card_date` field — they no longer exist.
- `parent: White Papers` stays in English in every file.
- **`card_tag`** — reuse an existing one where it fits, translated per
  language; the list is in [`TERMINOLOGY.md`](TERMINOLOGY.md). It also labels
  the paper in the home page's "What's new" box.
- **`last_modified_date`** starts equal to `date`. Raise it whenever the page
  changes; after an update it must be at least the update's date.

**The opening, and the update panel.** Open the paper the way the paper most
like it opens: the `prepared_by` block and/or the header quote
(`> **Publication date:** …`, `> **Scope:** …`, `> **Note:** …`, with the
labels in each language as that paper has them). Right after that opening —
or right after the front matter if the paper has none — put this line, at the
same place in all three languages:

```markdown
{% include updates.html %}
```

It shows nothing until the paper has an update; then it becomes the panel
with the publication date, the last update and the list of updates. With it in
place from the start, a later update does not have to touch the top of the
page.

**Give every `##` section an explicit id**, starting with a letter and the
same in all three languages:

```markdown
## 4. Results at TP4 {#results-tp4}       English
## 4. TP4'te Sonuçlar {#results-tp4}       Turkish
## 4. Resultaten op TP4 {#results-tp4}     Dutch
```

An update names the sections it touched by these ids, and links into the
paper from other pages and from the changelog keep working when a heading is
reworded or translated. An automatic id differs per language, and an id that
starts with a digit (`{#4-results}`) is silently ignored. A hand-written table
of contents links to these ids in every language.

**Images** go in `papers/<slug>/` only — **never** under `tr/papers/` or
`nl/papers/`. When a figure has no text, every language links to the same file:

```markdown
![Alt text]({{ '/papers/<slug>/images/chart.png' | relative_url }})
```

When a figure contains text (labels, titles, annotations), generate one version
per language and put them under `papers/<slug>/images/en/`, `images/tr/` and
`images/nl/`; each language page links to its own language's file. The
translation checker treats `images/en|tr|nl/` as the same path.

Links to other pages use the same form,
`{{ '/papers/other-slug/' | relative_url }}`, so they get the `/tr` or `/nl`
prefix on translated pages. A plain `[text](/papers/x/)` link does not.

**Company details are never written into a paper.** The "Prepared by" line,
the contact footer, the "About us" section, the closing call to action and
the purchase buttons all come from `_data/<lang>/company.yml` (`en`, `tr`,
`nl`); the paper places them with one line each, and holds only its own
content:

```markdown
{% include company/block.html name="prepared_by" %}
{% include company/product-button.html product="dgx-spark-bundle" %}
```

| Block (`name=`) | What it shows | Used by |
|---|---|---|
| `prepared_by` | the "Prepared by" / "Hazırlayan" line under the title | most papers, line ~18 |
| `prepared_by_short` | the short "Prepared by" line at the very end | Qwen3.6-27B benchmark |
| `footer` | company, website, phone, address | DeepSeek papers |
| `footer_with_email` | the same with the support email (English only) | Qwen3.6-27B scaling |
| `about_report` / `contact_table` | an "About us" section and its contact table | Qwen3.6-27B benchmark |
| `about_profile` | the longer company profile with logo | Local LLM guide |
| `cta_logo` + `contact_cta` | logo and "contact us: …" at the close | Local LLM guide, Engram Offloading |
| `legal_name`, `name`, `website` | single values, usable inside a sentence | `/papers/` index |

Copy the lines from the paper most like yours. `contact_cta` stands inside a
sentence (`… TCO analysis, {% include company/block.html name="contact_cta" %}`).
A product card's button names a key under `products:`; a new product needs its
page URL added there, in every language. If a paper needs a company sentence
that no block covers, add a new key to every `company.yml` file rather than
writing the details into the paper.

**Keep the company name out of the running text as well.** Say what was done
and with what, not by whom: "measured with the LLM Benchmark Tool",
"these results show", not "our measurements" or "<company> measured". Where
the paper genuinely needs the company — who prepared it, how to get in touch,
a product — use a block above, or add one. The text then stays correct
wherever the paper is shown, whichever company presents it.

**The LLM benchmark tool.** Any paper with LLM measurements made with the
benchmark tool names it as the open-source
[LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) and links that
URL, at its first mention and in the references. It is never called by an older
name or linked to an older repository; `_tools/check_papers.py` fails if it is.

**Turkish headings inside a `<div markdown="1">` block** need an explicit ASCII
id, e.g. `### Önce iki ayrım {#once-iki-ayrim}` — otherwise the Turkish letters
are dropped from the anchor.

## 3. Choose the topic position (`nav_order`)

`nav_order` orders the README library table (step 5), **by topic**, in the
order a reader works: decide → build → run and measure. (The sidebar and
`/papers/` do not use it: they group by category and run newest first.)

| Block | What goes in it | Order inside |
|---|---|---|
| 1. Guides | general decision guides | — |
| 2. Architecture | platform and architecture comparisons | — |
| 3. Cluster setup | cluster build guides | fewest nodes first |
| 4. Benchmarks & deployments | measured results, model deployments | DGX Spark before larger platforms; within a model, fewer nodes first |

See where the paper fits:

```bash
grep -H '^nav_order' papers/*.md | sort -t: -k3 -n
```

Give it the `nav_order` of the paper it should come right before, and add 1
to **every** paper from that one onward — in **all three** languages. Numbers
stay whole (1, 2, 3 …), with no gaps and no decimals. A paper at the end of
the last block simply takes the next number.

If it fits no block, stop and ask the user where it belongs.

## 4. Put it in a category

`/papers/` shows one table per category (Title | Topic | Platform |
Published), and the sidebar groups the papers the same way under White
Papers; both are built from `_data/paper_categories.yml`. Within a category
the papers run by publication date (`date`), newest first, by themselves. The
paper files keep `parent: White Papers` — the build moves each paper under its
category. Add the paper to the `papers` list of one category (the order in the
file does not matter), with the two text columns of its row — `topic`, what it
covers, in all three languages, and `platform`, the hardware or software it is
about:

```yaml
      - id: <page_id>
        topic:
          en: "Switch-based cluster setup, RoCEv2/RDMA, sparkrun, NAS"
          tr: "Switch tabanlı cluster kurulumu, RoCEv2/RDMA, sparkrun, NAS"
          nl: "Clusterinstallatie op basis van een switch, RoCEv2/RDMA, sparkrun, NAS"
        platform: "8× NVIDIA DGX Spark (GB10)"
```

Write `platform` once when it reads the same in every language (device and
engine names); give `en`, `tr` and `nl` when it has words to translate. Title,
date and link come from the paper itself.

| Category | What goes in it |
|---|---|
| `research` | measured studies and technical explanations: benchmarks, scaling, engine and configuration comparisons, how an architecture or technique works |
| `guides` | decision guides: which hardware, model, software or quantization to choose |
| `setup-deployment` | step-by-step setup and deployment guides: clusters, networking, bringing a model up |

If the paper fits none of them, stop and ask the user. A new category is a
new entry in the same file (id, title and description in all three
languages). A category is a heading on `/papers/` and a label in the
sidebar that opens and closes its group — never a page or a link; keep its
title short.
Nothing else needs editing: the `/papers/` tables are generated.

## 5. Update the README

`README.md` is what people see first on GitHub. It is English only.

1. **Library table** — under "Research & Engineering Library", add the paper's
   row at the **same position as its `nav_order`**, benchmark Explorer rows
   last. Same three columns, but the link is the
   **full URL**: `https://whitepapers.openzeka.com/papers/<slug>/`.
2. **The section it belongs to** — the README also has longer sections by
   theme ("Featured Research", "From Benchmarks to Real Infrastructure",
   "AI Factory Architecture", …). If the paper extends one of them — a new
   cluster size, a new model on a platform already covered — add it there too:
   the row in that section's table and a `**[Read … →](full URL)**` link. For
   a substantial new study, a short section of its own under "Featured
   Research" (heading, one bold line of key facts, a few sentences on what it
   measures, the read link). Summarise only what the paper itself says.
3. If the paper brings a **new chart directory** worth pointing at, the tree
   under "Raw Data, Charts and Reproducibility" can gain it — optional.

## 6. Add the changelog entry

Add one entry at the top of `_data/changelog.yml` (newest first), dated the
day the paper goes live — the same day as its `date`:

```yaml
- date: 2026-10-05
  type: paper
  page: <page_id>           # links to the paper, with its title, in each language
  text:
    en: "<the paper's description>"
    tr: "<its Turkish description>"
    nl: "<its Dutch description>"
```

The text is normally the `description` of each language's page. Show it to the
user and add it once they approve. This entry is what puts the paper on
`/changelog/` and in the home page's "What's new" box, where the newest paper
or update of the last 45 days leads; without it the paper has a card but no
news. Revisions of an existing paper get no changelog entry; an update (a
section added, new measurements, a changed method) reaches the changelog by
itself (see "Updating a published paper or explorer" below).

## 7. Check it

Run every check, and fix every error before looking at the pages:

```bash
python3 _tools/check_papers.py      # the three pages, category, README
python3 _tools/check_translation.py # translations match the English source
python3 _tools/check_changelog.py   # the changelog entry
python3 _tools/check_updates.py     # update records (and their includes)
```

Then build the site (`DEVELOPMENT.md`; with `JEKYLL_ENV=production` it is the
build the site is deployed from — it must finish without an error) and check
the in-page links on the result:

```bash
python3 _tools/check_translation.py --anchors _site
```

`check_papers.py` fails if a Turkish or Dutch twin is missing, a required
field is missing, the languages disagree on `page_id` / `permalink` / `parent` / `nav_order` /
`date`, two papers share a `nav_order`, images were copied under a language folder,
the README library table is out of order or missing the paper, or
`_data/paper_categories.yml` does not list the paper in exactly one category
with a topic in every language and a platform. It also fails if a paper names a
company block or product that `company.yml` does not have in that language, or
writes company details by hand (a "Prepared by" line, a purchase-button link,
the legal name, the support email or phone). Fix every error. `check_translation.py` fails a Dutch page whose code blocks,
Liquid tags, images, links, tables or headings differ from the English, or
that still contains English paragraphs; Turkish findings are warnings (older
Turkish pages differ on purpose). `check_changelog.py` fails on an entry
whose page does not exist in every language; the build fails on the same.

Then look at it in a browser, in all three languages (`/…`, `/tr/…`, `/nl/…`):

| Page | What to see |
|---|---|
| Home page | "What's new": the paper leads the left box, with its card tag, date and description. "All White Papers": its card is **first**, with the right month. |
| `/papers/` | The paper is the first row of its category's table (newest), with its topic, platform and month. |
| Sidebar, on any page | Under White Papers, the category label opens to the paper, first in its group. On the paper's own page the group is already open and the paper marked. |
| The paper | Images load, links work, the language switch opens the same paper. No update panel yet — nothing shows where the include stands. |
| `/changelog/` | The paper is the first entry, "New white paper", linked to it. |

## 8. Report back

Tell the user the slug, its category, its README position (which paper it
follows), which other papers were renumbered, what was added to the README
beyond the table row, and the URLs to look at on the local preview. Say plainly
that the change is **local only**: nothing is published until it is committed,
reviewed and merged, and external publication needs the author's approval.
Never describe the paper as "published".

## Updating a published paper or explorer

A paper can grow after it goes live: a section for a device measured later,
new measurements, a new or changed method. So can an explorer, when the way it
measures, calculates or shows results changes. Readers who already know the
page must be able to see what was added and where. Each such update is
recorded once, for all three languages, in `_data/updates/<page_id>.yml`:

```yaml
status:                     # optional: where the page stands now, one sentence
  en: "…"                   # shown in the panel; do not repeat it in the header block
  tr: "…"
  nl: "…"
updates:                    # newest first
  - date: 2026-12-20        # the day the update goes live
    type: measurements      # section | measurements | method
    sections: [thor]        # heading ids the update touched; may be left out
    text:
      en: "Long-prompt measurements on Jetson AGX Thor, in a section of their own."
      tr: "…"
      nl: "…"
```

| type | use it for | mark under the heading |
|---|---|---|
| `section` | a new section | Added 20 December 2026 |
| `measurements` | new measured data, in a new or an existing section | Measurements added 20 December 2026 |
| `method` | a change in how results are measured, calculated or shown — an explorer's mechanism, a paper's estimator | Method updated 20 December 2026 |

**Only updates, never revisions.** A fixed mistake, a corrected translation, a
new title or reworded text is not recorded anywhere — just make the change.
A new benchmark run is not an explorer update either: it has its own changelog
entry (the add-benchmark skill).

What the site does with an update:

- **The panel.** `{% include updates.html %}`, placed in a paper in every
  language right after its header block (the `> **Publication date:**`
  quote), shows the publication and last-updated dates, the `status`, and the
  updates newest first with links to their sections; older than the three
  newest fold away. An explorer uses `{% include updates.html compact=true %}`
  after its introduction: one line, "Last updated …" and the newest update,
  that opens to the list. A paper added with this skill has the include
  already (step 2); an older paper gets it with its first update.
- **Section marks.** A short line under every heading named in `sections`,
  written in at build time, links to the update's entry in the panel. Nothing
  goes into the page's text for it.
- **The changelog.** Every update appears on `/changelog/` and in "Latest
  changes" as "Updated white paper" or "Updated explorer", linking to its first
  section (or to its entry in the panel). Never add it to `_data/changelog.yml`.
- **Home page.** The page's card adds "· Updated <month>", and its `/papers/`
  row adds "Updated <month>" under the publication month. An update of the
  last 45 days can lead "What's new" when it is the newest paper or update;
  otherwise it is listed under "Also new".

Which type, by example:

| What happened | Record it? | type |
|---|---|---|
| A section on a new device, a new part with its own tests | yes | `section` or `measurements` |
| Results added to a section that had none | yes | `measurements` |
| An explorer's figures calculated differently (a new definition, a new default assumption, a new limit) | yes | `method` |
| An explorer shows something new: a column, an explanation, a page per run | yes | `method` |
| A paper gains a subsection explaining how its results were measured (test rounds, prompts, how a cache was kept out), with the same measurements | yes | `section` |
| A clearer or reworded conclusion, summary or explanation, with no new subsection | no | — |
| A typo, a corrected number, a better translation, a new title, a moved filter | no | — |
| A new benchmark run or result in an explorer | no — it has its own changelog entry | — |

Rules:

- **Every heading in `sections` needs an explicit id, the same in all three
  languages**: `## 17. Jetson AGX Thor {#thor}`. An automatic id differs per
  language and changes with the wording. The id must start with a letter —
  `{#17-thor}` is silently ignored by the Markdown parser. Adding an id to an
  existing heading changes its anchor; check that nothing links to the old one.
  `sections` may be left out when the update has no heading of its own; the
  panel and the changelog then link to the update's entry in the panel.
- Set `last_modified_date` in all three pages to at least the newest update's date.
- Write the text like a changelog entry: one or two sentences on what was
  added, no company name. Show it to the user and add it once they approve.
- The page's own text changes as usual, in all three languages.

Check with `python3 _tools/check_updates.py` (exit 0 = consistent): every
update needs text in every language and a known type, dates newest first and
within the page's `date` / `last_modified_date`, every section id present in
every language, and the include in every language. The build fails on the same
mistakes. Then look at the page, `/changelog/` and the home page in all three
languages.

## Keeping this skill true

If the front-matter fields, the home-page ordering, the categories file or the
company blocks change, update this file and `_tools/check_papers.py` in the
same commit. The categories are read by `_plugins/paper_categories.rb`, the
sidebar (`_includes/components/nav.html`) and the `/papers/` tables
(`_includes/paper-catalog.html`); "What's new" is built in
`_plugins/changelog.rb`. If the update format changes, update the section
above, `_tools/check_updates.py`, `_plugins/updates.rb` and
`_plugins/changelog.rb` together.
