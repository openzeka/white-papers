---
title: "Switchyard + mini-swe-agent: succes-kostenvergelijking op 50 SWE-bench Verified-taken"
parent: White Papers
nav_order: 29
lang: nl
page_id: switchyard-mini-swe-agent-swebench
date: 2026-12-30
card_tag: "LLM-benchmark"
description: >-
  Routering van 50 SWE-bench Verified-taken tussen een betaald API-model
  (DeepSeek-V4.1-Flash-1214) en een lokaal DGX Spark-model
  (Muse-Glimmer-1.5-30B-NVFP4) met NVIDIA NeMo Switchyard en mini-swe-agent:
  big-only, small-only, auto en plan-execute vergeleken op succes, kosten en
  duur.
permalink: /papers/switchyard-mini-swe-agent-swebench/
last_modified_date: 2026-12-30
toc: true
---

> **Publicatiedatum:** december 2026
> **Reikwijdte:** Vergelijking van vier NVIDIA NeMo Switchyard-routeringsconfiguraties op 50 SWE-bench Verified-taken met mini-swe-agent: big-only, small-only, auto en plan-execute, op succes, kosten, duur en routeringsgedrag.
> **Opmerking:** Elke arm voerde de 50 taken één keer uit op één taakset; resultaten worden gerapporteerd met 95%-Wilson-betrouwbaarheidsintervallen en gepaarde McNemar-toetsen.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Testopstelling: 50 SWE-bench Verified-taken · Harness: mini-swe-agent 3.1.0 · Router: NVIDIA NeMo Switchyard 0.5.0 · Rapportdatum: december 2026*

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Managementsamenvatting {#executive-summary}

Deze studie onderzoekt het effect van modelroutering per verzoek door **NVIDIA NeMo Switchyard** tussen twee modellen op succespercentage, kosten en looptijd, met de standaard harness voor software-engineeringagents **mini-swe-agent** en de industriestandaard **SWE-bench Verified**-benchmarkset. In de opstelling is **DeepSeek-V4.1-Flash-1214** gepositioneerd als een per token gefactureerd extern API-model, terwijl **Muse-Glimmer-1.5-30B-NVFP4** is gepositioneerd als een lokaal model dat op een lokaal netwerk en lokale hardware (DGX Spark) wordt gehost, zonder API-kosten per token. Vier verschillende configuraties (armen) werden getest op dezelfde **50 taken**: alleen het sterke model (`big-only`), alleen het lokale kleine model (`small-only`) en Switchyards twee routeringsstrategieën (`auto`, `plan-execute`).

**Samenvattende resultaten van het experiment met 50 taken:**

| Arm | Opgeloste taken | Succes | 95%-betrouwbaarheidsinterval | Duur | Geschatte kosten* | Besparing |
|---|---:|---:|---|---:|---:|---:|
| `big-only` (alleen sterke API) | 48/50 | **96.0%** | 86.5–98.9 | 75.5 min | **$4.26** | 0% |
| `small-only` (alleen lokale Muse) | 39/50 | 78.0% | 64.8–87.2 | 207.7 min | **$0.08** | 98.0% |
| `auto` (efficient-first) | 41/50 | 82.0% | 69.2–90.2 | 187.7 min | $1.86 | 56.3% |
| **`plan-execute` (capable-first + sticky)** | **45/50** | **90.0%** | 78.6–95.7 | 82.0 min | **$1.60** | **62.5%** |

*\* Geschatte **totale kosten** per run van 50 taken: officiële off-peakprijzen van de DeepSeek API (invoer $0.15/M, uitvoer $0.60/M; cache-miss) plus het geschatte lokale elektriciteitsverbruik voor Muse (~$0.03–0.08). Het gedetailleerde kostenmodel en de gevoeligheidsanalyse voor piekuren staan in §3.4 en §5.3.*

**Belangrijkste bevinding:** Voor dit modelpaar en deze agentarchitectuur springt **`plan-execute`** eruit als de meest gebalanceerde strategie. Vergeleken met de referentiearm met alleen het sterke model lost het slechts 3 taken minder op (45/50 tegenover 48/50; het verschil is statistisch niet significant, McNemar $p = 0.250$), terwijl het de totale kosten met **62.5%** verlaagt ($1.60 vs $4.26) en de looptijd vrijwel behoudt (82.0 vs 75.5 min). De `auto`-strategie (`efficient-first`) wordt daarentegen voor dit modelpaar niet aanbevolen, omdat zij zowel een lager succes (82.0%) als **hogere kosten** ($1.86) dan `plan-execute` opleverde, evenals een veel langere looptijd (187.7 min). Hoewel `small-only` de laagste kosten biedt ($0.08), verlaagt het het succes tot 78.0% en verhoogt het de duur tot 207.7 minuten.

**Opvallende conclusies:**
- **Een lokaal LLM hoeft de dure API niet te vervangen; het vult die aan.** De API alleen gebruiken voor planning en beslissingen met hoge toegevoegde waarde en het implementatiewerk overlaten aan het lokale model levert grote besparingen op zonder de API volledig op te geven.
- **Zelfs wanneer de betaalde API wordt gebruikt, zijn de besparingen groot.** Met `plan-execute` dalen de totale kosten met 62.5% (63.2% op de API-factuur alleen), terwijl het succes met slechts 3 taken daalt (45/50 vs 48/50; niet statistisch significant, $p = 0.250$) en de duur vrijwel gelijk blijft.
- **De voorwaarde voor besparing is de juiste taakverdeling.** Het lokale model verbruikt meer ruwe tokens (meer dan 2.5×); dit verschijnt niet op de API-factuur, maar wel als duur en lokale hardwarebelasting. Planning en uitvoering scheiden is de meest efficiënte manier om de API als het "brein" en het lokale model als de "uitvoeringsmotor" te gebruiken.
- **Automatisch "goedkoop beginnen" is niet genoeg.** `efficient-first`-strategieën zoals `auto` blazen de context op bij taken waar het lokale model zwak presteert, wat zowel het succes als de besparing uitholt; het routeringsbeleid en de drempelkalibratie zijn minstens zo bepalend als de modelkeuze.
- **De kosten van het lokale model zijn infrastructuur, niet tokens.** Op een DGX Spark bedragen de elektriciteitskosten van een run van 50 taken ongeveer ~$0.03–0.08, terwijl de API-factuur $1.56–4.26 is. Zelfs met afschrijving en onderhoud van hardware erbij is lokale modelondersteuning bij hoge gebruiksvolumes een sterke kostenhefboom.

---

## 1. Onderzoeksvraag en aanpak {#research-question}

Deze studie zoekt antwoorden op drie basisvragen:

1. **Succes:** Kunnen hybride armen met Switchyard-routering het succesniveau behouden van het sterke API-model alleen?
2. **Kosten:** Als DeepSeek als externe API en Muse als lokaal model worden gemodelleerd, hoeveel dalen de API-uitgaven en de totale operationele kosten dan?
3. **Gedrag en snelheid:** Hoe verdeelt Switchyard verzoeken tussen modellen, en wat is het effect van deze beslissingen op de totale looptijd?

Om deze vragen te beantwoorden is een gecontroleerd en samenhangend experiment opgezet. **50 taken** werden geselecteerd uit de SWE-bench Verified-teset door gestratificeerde steekproef met behoud van de repositoryverdeling. Alle vier armen werden uitgevoerd op dezelfde 50 taken met identieke prompts, dezelfde stappenlimiet en dezelfde evaluatieprocedure. Zo kunnen alle waargenomen verschillen direct worden toegeschreven aan het model en de routeringsstrategie.

---

## 2. Wat is Switchyard? {#what-is-switchyard}

**NVIDIA NeMo Switchyard** is een onder Apache 2.0 gelicenseerde open-source **intelligente LLM-router** die voor elk verzoek van AI-agents en LLM-applicaties dynamisch het meest geschikte model selecteert. Het hoofddoel is de beste balans te vinden tussen taaksucces, kosten en latentie: in plaats van alle verzoeken naar een dure API te sturen of alleen op een lokaal model te vertrouwen en kwaliteit te verliezen bij complexe stappen, verdeelt het verkeer het tussen sterke (capable) en efficiënte modellen volgens de geconfigureerde strategieën.

De **`switchyard-server`** die in deze studie is gebruikt, is Switchyards op zichzelf staande Rust-proxyserver. Hij ondersteunt OpenAI Chat Completions/Responses, Anthropic Messages en Amazon Bedrock Converse; de kernrouteringsalgoritmen staan in de `libsy`-bibliotheek. De configuratie heeft drie lagen:

- **`llm_clients` (LLM-clients):** definieert hoe providers (betaalde API of lokale modelserver) worden benaderd.
- **`targets` (doelen):** benoemt de specifieke modellen op die clients.
- **`routes` (routes):** regels die voor de applicatie verschijnen als één `model`-naam en bepalen welke routeringsstrategie op de achtergrond wordt toegepast.

**Hoe werkt het?** De client stuurt een verzoek naar een OpenAI-compatibel endpoint; het `model`-veld bevat geen echte modelnaam maar een **route-id** (bijv. `plan-execute`). Afhankelijk van het algoritme van de gekozen route — door toolresultaten in de verzoekhistorie, fout-/herhalingssignalen en generatiedichtheid te evalueren — kiest Switchyard voor elke beurt het bijbehorende doelmodel en stuurt het verzoek naar dat model. Het in elk verzoek gekozen model en het tokengebruik worden in de routeringslog geschreven; de redenen voor beslissingen zijn te volgen via de tellers op het `/v1/stats`-endpoint.

De belangrijkste routetypen in Switchyard zijn: `passthrough` (vaste routering naar één doel), `stage_router` (adaptieve routering op basis van toolresultaten: `efficient_first` of `capable_first` + `efficient_sticky`), `auto` (de vaste preset van de stage router), `llm_classifier` / `composite` (classificatie met een scheidsrechtermodel) en gespecialiseerde strategieën zoals `advisor` / `escalation`. Adaptieve strategieën gebruiken mechanismen zoals `hold_turns` en `efficient_sticky` om de tierbeslissing in latere beurten te behouden; daarvoor moet de client `x-switchyard-session-id` (of een harness-specifieke sessieheader die Switchyard herkent) meesturen op verzoeken die bij dezelfde taak horen.

Deze studie gebruikte Switchyard versie 0.5.0 als lokale evaluatieserver; alle vier experimentarmen (vaste sterke API, vast lokaal model, `efficient_first` Stage-routering en Plan/Execute) werden gedefinieerd via dezelfde Switchyard-configuratie. Gedetailleerde begripsuitleg staat in §3, de experimentele opzet in §4 en officiële documentatieverwijzingen in §9.

---

## 3. Kernbegrippen en methodologie {#concepts-methodology}

Deze sectie vat de gebruikte componenten, het kostenmodel en de statistische methoden samen, zodat de experimentresultaten correct kunnen worden geïnterpreteerd.

### 3.1 Agent-harness en taaklus
De **harness** is de uitvoeringslaag die het taalmodel een software-engineeringtaak geeft, de door het model geproduceerde opdrachten uitvoert en de resultaten terugvoert naar het model. Deze studie gebruikte **mini-swe-agent**. Het systeem verwacht dat het model opdrachten produceert via alleen de `bash`-tool; het voert deze opdrachten uit in de map `/testbed` binnen een Docker-container en stuurt de uitvoer terug naar het model. De lus loopt lineair door tot het model met `git diff` een patch produceert en de taak beëindigt, en elke stap wordt aan de gespreksgeschiedenis toegevoegd.

Gedurende elke taak wordt `x-switchyard-session-id: <instance_id>` als HTTP-header meegestuurd. Deze header zorgt ervoor dat Switchyard opeenvolgende verzoeken die bij dezelfde taak horen als één **sessie** volgt; zonder sessietracking kunnen de *tier hold*- en *Plan/Execute*-statusmechanismen niet werken.

### 3.2 Modelpaar: sterke API en lokaal model
- **Capable (sterk) model — externe API:** `deepseek-ai/DeepSeek-V4.1-Flash-1214` (in de DeepSeek API `deepseek-flash` genoemd). Vertegenwoordigt de bovengrens van succes en wordt per token gefactureerd.
- **Efficient (klein) model — lokaal model:** `meta-models/Muse-Glimmer-1.5-30B-NVFP4`. Een dicht vision-languagemodel met 29.6B parameters en een contextvenster van 1,048,576 tokens, getraind met focus op tool calling en foutherstel. In dit experiment werd het met NVFP4-gewichten geserveerd op een lokale DGX Spark-server (`192.168.1.166`, GB10, vLLM) samen met een DFlash2-speculatieve drafter. **De API-kosten per token zijn nul**; de operationele kosten bestaan alleen uit elektriciteitsverbruik en hardware-afschrijving.

De fundamentele afweging tussen de twee modellen is deze: het lokale model veroorzaakt geen API-kosten, maar door de beperktere redeneercapaciteit kan het meer beurten nodig hebben om de taak te voltooien en in totaal veel meer context (tokens) verbruiken.

### 3.3 Router en Switchyard-strategieën
Switchyard draait als een OpenAI Chat Completions-compatibele **proxyserver**. Hij analyseert elk verzoek van de agent en routeert het naar het juiste model op de achtergrond. De vier routes die in het experiment worden vergeleken, staan hieronder samengevat:

| Route | Type | Gedrag |
|---|---|---|
| `big-only` | `passthrough` | Stuurt alle verzoeken direct naar het sterke model (bovenreferentie). |
| `small-only` | `passthrough` | Stuurt alle verzoeken direct naar het lokale kleine model (onderreferentie). |
| `auto` | `stage_router`, `efficient_first` | Evalueert tooluitvoer in de verzoekhistorie. Als er geen duidelijk signaal is, blijft hij op het **kleine model**; hij schakelt over naar het sterke model wanneer fout-, herhalings- of lange-verkenningssignalen sterker worden. |
| `plan-execute` | `stage_router`, `capable_first`, `efficient_sticky` | Gebruikt het **sterke model** in de eerste fase (planning); bij succesvolle bewerkings-/schrijfsignalen geeft hij het over aan het lokale kleine model en **houdt het daar** tot het einde van de sessie (`sticky`). |

De **stage router** laat zijn beslissingsmechanisme op twee assen werken: *recovery*-signalen (fouternst, in een lus raken bij dezelfde fout, verkenningsstappen die zonder productie uitlopen) duwen het verzoek naar het sterke model, terwijl *progress*-signalen (dichtheid van bestandsbewerking en -schrijving) de overstap naar het kleine model triggeren. De parameter `hold_turns` bepaalt het minimum aantal beurten om in een tier te blijven na een overstap; `efficient_sticky` voorkomt terugkeer nadat naar het kleine model is overgeschakeld, tot de sessie eindigt.

De beslissingstellers in Switchyards `/v1/stats`-uitvoer betekenen:
- **fall_open:** de standaard-tier van de strategie is gekozen omdat er onvoldoende signaal ontstond.
- **dimensions:** de signaalscore overschreed de ingestelde drempel en de tier waarnaar hij wees is gekozen.
- **capable_hold / efficient_hold:** de huidige tier is behouden vanwege de vorige beslissing.
- **override:** een gedwongen overstap direct naar het sterke model vanwege een kritieke situatie zoals een fout.

### 3.4 Tokenverantwoording en kostenmodel

Bij elk verzoek worden drie basistokenmetrieken in de routeringslog geschreven: **prompt** (context naar het model), **completion** (door het model gegenereerde uitvoer; `reasoning`-tokens worden apart gerapporteerd) en **cached** (invoer uit cache gelezen). Voor de totale ruwe tokentelling wordt de som `prompt + completion` gebruikt.

**Kostenaannames (per 30 december 2026):**
- **DeepSeek API (extern):** Gebaseerd op de officiële DeepSeek API-prijzen (`Models & Pricing`, `deepseek-flash` = DeepSeek-V4.1-Flash-1214):
  - **Off-peak:** invoer cache-miss **$0.15 / 1M tokens**, invoer cache-hit $0.003 / 1M, uitvoer **$0.60 / 1M**.
  - **Peak:** invoer cache-miss **$0.30 / 1M tokens**, invoer cache-hit $0.006 / 1M, uitvoer **$1.20 / 1M**.
  - Piekuren zijn gedefinieerd als maandag–vrijdag 01:00–04:00 en 06:00–10:00 UTC (exclusief Chinese feestdagen); off-peaktarieven zijn de helft van de piekprijzen. Het `deepseek/deepseek-v4.1-flash-1214`-tarief op OpenRouter (invoer $0.15/M, uitvoer $0.60/M) komt ook overeen met het off-peakniveau.
  - Omdat `cached_tokens = 0` werd waargenomen in de routeringslogboeken, werden alle DeepSeek-invoeren tegen het **cache-miss**-tarief berekend (het mogelijke effect van prompt-caching wordt besproken in §7).
- **Muse-Glimmer (lokaal):** De API-kosten per token zijn **$0**. Alleen **elektriciteitsverbruik** is als marginale kosten toegevoegd. Volgens een Tom's Hardware-hardwarereview heeft de DGX Spark een USB-C-voeding van 240 W; aan de NVIDIA GB10 SoC is een vermogensbudget van 140 W toegewezen; het systeem neemt ~35 W op in headless idle en doorgaans ~160 W uit het stopcontact onder GPU-zware belasting. In de lokale meting rapporteerde `nvidia-smi` alleen de GB10-chip op ~12 W idle / ~35 W onder vLLM-belasting; een conservatieve bovengrens voor het hele systeem van **160 W stopcontactvermogen** en een elektriciteitstarief van $0.15/kWh werden gebruikt. Met deze aanname liggen de elektriciteitskosten van een run van 50 taken in het bereik ~$0.03–0.08. Omdat de hardware deel uitmaakt van het bestaande lokale netwerk, zijn aankoop-/afschrijvingskosten niet in de marginale berekening opgenomen en worden ze apart behandeld in de beperkingensectie.
- **Totale kosten** = DeepSeek API-uitgaven + schatting lokale elektriciteit.
- **Besparing** = 1 − (kosten_arm / kosten_big-only).
- **Piekgevoeligheid:** Hetzelfde tokenverbruik werd ook berekend met het piekuurtarief; in dit scenario verdubbelen de DeepSeek API-kosten terwijl lokale elektriciteit constant blijft.

Deze aanpak is consistent met Switchyards eigen benchmarkmethodologie: het succespercentage wordt samen met de kostenbesparing ten opzichte van het sterke model geëvalueerd; evaluatie (grading) en algemene infrastructuurkosten zijn uitgesloten. Daarnaast worden **ruwe tokentellingen** altijd apart gerapporteerd, omdat het hoge tokenverbruik van het lokale model niet op de API-factuur verschijnt maar wel kritisch is voor latentie en hardwarecapaciteit.

### 3.5 Statistische evaluatie
- **Succespercentage:** de verhouding tussen opgeloste taken en het totale aantal taken (50).
- **95%-Wilson-betrouwbaarheidsinterval:** weerspiegelt de statistische onzekerheid die de steekproef van 50 taken met zich meebrengt.
- **McNemar exact-toets:** vergelijkt de gepaarde paren waarbij twee armen verschillende uitkomsten produceerden op dezelfde 50 taken (A opgelost/B niet en omgekeerd). Het is de meest geschikte significantietoets voor een afhankelijke steekproefstructuur.

---

## 4. Experimentele opzet {#experimental-setup}

![Systeemarchitectuur]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig0_system.png' | relative_url }})

*Figuur 1 — Systeemarchitectuur van het experiment: dezelfde 50 taken worden met vier routes uitgevoerd; Switchyard kiest bij elk verzoek het model en schrijft het in de routeringslog; uitvoerpatches worden geëvalueerd met de officiële SWE-bench-harness.*

### 4.1 Modellen en serverinfrastructuur

| Rol | Model | Server / hardware | Context | Sampling |
|---|---|---|---|---|
| Capable (API) | `deepseek-ai/DeepSeek-V4.1-Flash-1214` | vLLM, `192.168.1.194:8000` (in het kostenmodel geprijsd met DeepSeek API-prijzen) | 1,048,576 | Endpoint-standaard |
| Efficient (lokaal) | `meta-models/Muse-Glimmer-1.5-30B-NVFP4` | vLLM, `192.168.1.166:8000`, lokale DGX Spark (GB10, aarch64, 121 GB RAM) | 1,048,576 | Instellingen uit `generation_config.json` van het model: `temperature=1.0`, `top_p=0.95`, `top_k=64`; DFlash2-drafter |

Externe parameters `temperature`, `top_p` of `top_k` werden **niet** via de agent-harness meegestuurd; de eigen aanbevolen standaardinstellingen van elk model bleven behouden. Switchyard verbindt met beide backends via de OpenAI Chat Completions-interface (`openai_chat`). Muse Glimmer wordt geserveerd met `muse_glimmer` tool-calling- en reasoning-parsers, zodat tool calls structureel in `tool_calls` terugkomen en denktekst in het `reasoning`-veld.

### 4.2 Harness en dataset
- **Harness:** `mini-swe-agent` 3.1.0 (Python 3.12 virtuele omgeving, `swebench` 5.0.2).
- **Taakset:** **50 repo-gestratificeerde taken** werden geselecteerd uit de SWE-bench Verified-teset met `seed=42` (`data/all50_instances.json`). Alle armen werden op deze identieke taakset uitgevoerd.
  - Repositoryverdeling: `django/django` (22), `sympy/sympy` (8), `sphinx-doc/sphinx` (5), `matplotlib/matplotlib` (4), `scikit-learn/scikit-learn` (4), `astropy/astropy` (3), `pydata/xarray` (2), `pytest-dev/pytest` (1), `pylint-dev/pylint` (1).

![Repositoryverdeling]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig9_repo_mix.png' | relative_url }})

*Figuur 2 — Repositoryverdeling van de 50 taken (donut): django-gewogen gestratificeerde steekproef, alle armen voeren dezelfde 50 taken uit.*

- **Uitvoerings- en evaluatieomgeving:** Officiële SWE-bench Docker-images werden uitgevoerd op een lokale x86_64-machine (16 cores, 23 GB RAM) met `workers=2` gelijktijdigheid. De evaluatie werd ook op dezelfde machine uitgevoerd met de officiële `swebench.harness.run_evaluation` (`SWE-bench/SWE-bench_Verified`)-tool.
- **Logging en monitoring:** Voor elke arm werden afzonderlijke `routing.jsonl`, `stats.json`, `preds.json` en trajectory-bestanden vastgelegd, samen met start- en eindtijdstempels van de run.

### 4.3 De vier experimentarmen

| Arm | Routeconfiguratie | Ontwerpdoel |
|---|---|---|
| `big-only` | `passthrough` → capable | Het hoogst haalbare succes meten zonder rekening te houden met API-kosten. |
| `small-only` | `passthrough` → efficient | Het basissucces en de duur meten die met nul API-kosten haalbaar zijn. |
| `auto` | `stage_router`, `efficient_first`, `confidence=0.5`, `recent_turn_window=5`, `hold_turns=2` | Beginnen met het lokale model en alleen escaleren naar de sterke API wanneer er signalen van moeite optreden. |
| `plan-execute` | `stage_router`, `capable_first`, `confidence=0.0`, `hold_turns=0`, `efficient_sticky=true`, planning prompt | De sterke API de planning laten doen en de implementatiefase overdragen aan het lokale model. |

---

## 5. Bevindingen (50 taken) {#findings}

### 5.1 Algemene prestatietabel

| Arm | Opgelost | Succes | 95%-BI | Duur (min) | Aanroepen (klein/groot) | Prompt-tokens | Completion-tokens | DeepSeek API ($, off-peak) | Lokale elektriciteit ($) | Totale kosten ($, off-peak) | Besparing | Kosten per opgeloste taak |
|---|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `big-only` | **48/50** | 96.0% | 86.5–98.9 | 75.5 | 0 / 1269 | 26,345,346 | 506,209 | $4.2555 | $0.0000 | **$4.2555** | 0% | $0.0887 |
| `small-only` | 39/50 | 78.0% | 64.8–87.2 | 207.7 | 2135 / 0 | 67,503,620 | 725,276 | $0.0000 | $0.0831 | **$0.0831** | 98.0% | $0.0021 |
| `auto` | 41/50 | 82.0% | 69.2–90.2 | 187.7 | 1886 / 262 | 76,131,272 | 756,627 | $1.7829 | $0.0751 | $1.8580 | 56.3% | $0.0453 |
| `plan-execute` | 45/50 | 90.0% | 78.6–95.7 | 82.0 | 828 / 724 | 36,877,851 | 511,271 | $1.5638 | $0.0328 | **$1.5966** | **62.5%** | $0.0355 |

*Opmerkingen:*
- DeepSeek API-kosten werden alleen voor **DeepSeek-tokens** berekend tegen het officiële off-peaktarief (Muse kost $0 per token). Zonder elektriciteit zijn de **API-only besparingen**: `small-only` 100%, `auto` 58.1% en `plan-execute` 63.2%.
- De schatting van lokale elektriciteit is berekend als `160 W × looptijd × $0.15/kWh` ($0 voor `big-only` omdat Muse niet werd gebruikt). Hardware-afschrijving is uitgesloten.
- De tabel gebruikt de som `prompt + completion`; apart gerapporteerde `reasoning`-tokentellingen zijn: `big-only` 307,869; `small-only` 415,848; `auto` 441,245; `plan-execute` 287,368.

![Succespercentages]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig1_success_ci.png' | relative_url }})

*Figuur 3 — Succespercentages en 95%-Wilson-betrouwbaarheidsintervallen. `plan-execute` (45/50) ligt dicht bij `big-only` (48/50), terwijl `auto` (41/50) en `small-only` (39/50) duidelijk lager liggen.*

### 5.2 Kosten–succesbalans

![Kosten vs succes]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig2_cost_vs_success.png' | relative_url }})

*Figuur 4 — De linkerbovenhoek is het gebied "goedkoper en succesvoller". Punten tonen de totale off-peakkosten (DeepSeek API + lokale elektriciteit), horizontale balken tonen de kostenstijging tot DeepSeek API-piekuurprijzen (2×), en verticale balken tonen het 95%-betrouwbaarheidsinterval voor succes. `plan-execute` is het meest gebalanceerde punt van de vier armen tussen het verlagen van succes en het verlagen van kosten; het is zowel succesvoller als goedkoper dan `auto`.*

Deze visualisatie is een aanpassing van de presentatie "nauwkeurigheid versus kostenbesparing ten opzichte van het sterke model" op Switchyards eigen benchmarkpagina voor dit experiment; het referentiepunt is `big-only` en alle besparingspercentages worden ten opzichte van die arm berekend.

### 5.3 Kostenscenario's en prijsgevoeligheid

![Kostenscenario's]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig3_cost_scenarios.png' | relative_url }})

*Figuur 5 — Geschatte kosten van 50 taken met DeepSeek API off-peak- en piekuurprijzen. Omdat Muse lokaal is, zijn de API-kosten $0; alleen de elektriciteitsschatting bestaat. In piekuren verdubbelen de DeepSeek API-kosten, maar de besparingspercentages veranderen nauwelijks (plan-execute 62.5% → 62.9%).*

| Arm | API ($ off-peak) | API ($ peak) | Lokale elektriciteit ($) | Totaal ($ off-peak) | Totaal ($ peak) | Besparing (off-peak) | Besparing (peak) | API-only besparing |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `big-only` | $4.2555 | $8.5111 | $0.0000 | $4.2555 | $8.5111 | 0% | 0% | 0% |
| `small-only` | $0.0000 | $0.0000 | $0.0831 | $0.0831 | $0.0831 | 98.0% | 99.0% | 100% |
| `auto` | $1.7829 | $3.5659 | $0.0751 | $1.8580 | $3.6410 | 56.3% | 57.2% | 58.1% |
| `plan-execute` | $1.5638 | $3.1276 | $0.0328 | $1.5966 | $3.1604 | 62.5% | 62.9% | 63.2% |

De belangrijkste factor die de kostenstructuur bepaalt, is de hoeveelheid DeepSeek-tokens die in de armen worden verbruikt. Als opvallende bevinding geldt dat hoewel `plan-execute` veel meer aanroepen naar het sterke model doet dan `auto` (724 vs 262), deze aanroepen plaatsvinden met veel kortere contexten (9.35M vs 11.38M prompt-tokens). Daardoor behaalt `plan-execute` zowel lagere API-kosten ($1.56 vs $1.78) als hoger succes (45 vs 41). In de `small-only`-arm zijn de API-kosten nul en bestaat de totale uitgave alleen uit elektriciteitsverbruik.

### 5.4 Ruw tokenverbruik: de operationele kosten van het lokale model

![Tokenverbruik]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig4_tokens.png' | relative_url }})

*Figuur 6 — Ruw tokenverbruik van de routes (miljoenen). Omdat de lokale Muse meer beurten neemt, liggen de totale ruwe tokentellingen in de small-only/auto-armen hoger dan big-only (bijv. auto 76.9M, big-only 26.9M). Deze tokens verschijnen niet op de API-factuur (Muse is lokaal), maar verhogen de duur en de lokale hardwarebelasting.*

| Arm | Ruwe prompt+completion-tokens | Verhouding t.o.v. `big-only` | DeepSeek API-kosten (off-peak) | Totale kosten (off-peak) |
|---|---:|---:|---:|---:|
| `big-only` | 26,851,555 | 1.00× | $4.2555 | $4.2555 |
| `small-only` | 68,228,896 | 2.54× | $0.0000 | $0.0831 |
| `auto` | 76,887,899 | 2.86× | $1.7829 | $1.8580 |
| `plan-execute` | 37,389,122 | 1.39× | $1.5638 | $1.5966 |

Deze gegevens onthullen een verborgen operationele kostenpost van het lokale model zonder API-kosten: het kleine model kan meer dan 2.5× zoveel ruwe tokens verwerken om de taak te voltooien. Dit verhoogt rechtstreeks de latentie, het lokale GPU-gebruik en het energieverbruik. Toch blijft op de schaal van 50 taken de lokale elektriciteitskost in de band $0.03–0.08 terwijl de DeepSeek API-factuur $1.56–4.26 bedraagt.

### 5.5 Routeringsgedrag

![Routeringsdonuts]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig5_routing_donuts.png' | relative_url }})

*Figuur 7 — Routeringsverdeling (donut): het aandeel aanroepen en tokens tussen lokale Muse en DeepSeek API in de auto- en plan-execute-armen.*

![Redenen voor routeringsbeslissingen]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig6_routing_decisions.png' | relative_url }})

*Figuur 8 — Redenen voor routeringsbeslissingen (donut): verdeling van de tellers fall_open, capable_hold, efficient_hold, override en dimensions.*

| Arm | Aanroepen klein model | Aanroepen sterk model | Tokenaandeel klein model | Beslissingsverdeling |
|---|---:|---:|---:|---|
| `auto` | 1886 (87.8%) | 262 (12.2%) | 85.0% | `fall_open` 1325; `capable_hold` 173; `efficient_hold` 86; `override` 17; `dimensions` 547 (72 capable / 475 efficient) |
| `plan-execute` | 828 (53.4%) | 724 (46.6%) | 74.3% | `fall_open` 192 (capable); `efficient_hold` 778; `dimensions` 582 (532 capable / 50 efficient) |

Het gedrag van de twee routeringsstrategieën loopt duidelijk uiteen:
- **`auto`** routeert 87.8% van de verzoeken naar het lokale model. Bij de meeste verzoeken (1325 keer) ontstaat geen signaal boven de drempel, dus treedt `fall_open` op en blijft hij op het kleine model; hij schakelt slechts 12.2% van de tijd over naar het sterke model. Naarmate het kleine model moeite heeft, neemt het meer beurten en groeit de context snel (64.8M prompt-tokens op het lokale model — ongeveer 2.5× het big-only-totaal). Hoewel relatief weinig aanroepen naar DeepSeek gaan, gebeuren deze aanroepen met opgeblazen contexten, waardoor de API-kosten klimmen naar $1.78.
- **`plan-execute`** zet de sterke API in tijdens de planningsfase (724 aanroepen, 46.6%), schakelt daarna met het `efficient_sticky`-mechanisme over naar het lokale model en blijft daar tot het einde van de sessie (778 `efficient_hold`). Het kleine model werkt met een duidelijker plan, in minder beurten en met kleinere contexten (27.5M prompt-tokens). Het resultaat is hoger succes (45/50), lagere kosten ($1.60) en een veel kortere duur (82.0 min).

### 5.6 Looptijd

![Duur]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig7_duration.png' | relative_url }})

*Figuur 9 — Totale kloktijd van de 50 taken (minuten, workers=2; Docker-image-downloads en officiële evaluatie uitgesloten).*

- `big-only` 75.5 min; `plan-execute` 82.0 min (**+8.6%**, vrijwel vergelijkbare duur).
- `small-only` 207.7 min (**2.75×**); `auto` 187.7 min (**2.49×**). Het lokale model dat meer beurten neemt en relatief langzaam antwoorden produceert, verlengt de kloktijd in deze twee armen aanzienlijk.

Samenvattend behaalt `plan-execute` de kostenbesparing vrijwel zonder duurstraf, terwijl `auto` achterblijft op succes, kosten en snelheid tegelijk.

### 5.7 Foutanalyse en gepaarde vergelijking

![Uitkomstverdeling]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig10_outcomes_donuts.png' | relative_url }})

*Figuur 10 — Uitkomstverdeling (donut): aandeel opgeloste vs niet-opgeloste taken voor elke arm.*

![Mislukkingsmatrix]({{ '/papers/switchyard-mini-swe-agent-swebench/images/nl/fig8_failure_matrix.png' | relative_url }})

*Figuur 11 — De 14 taken die in minstens één arm niet zijn opgelost en de uitkomsten van de armen. De overige 36 taken werden in alle vier armen opgelost.*

| Arm | Niet opgelost | Niet-opgeloste taken |
|---|---:|---|
| `big-only` | 2 | `django-11477`, `django-14376` |
| `small-only` | 11 | `astropy-14369`, `django-11087`, `django-11477`, `django-15037`, `matplotlib-23299`, `pydata-xarray-7229`, `pylint-4551`, `sphinx-7462`, `sympy-11618`, `sympy-17318`, `sympy-21930` |
| `auto` | 9 | `astropy-14369`, `django-11087`, `django-11477`, `matplotlib-23299`, `pydata-xarray-7229`, `scikit-learn-10908`, `sphinx-8056`, `sympy-11618`, `sympy-21930` |
| `plan-execute` | 5 | `astropy-14369`, `django-11477`, `django-14376`, `matplotlib-23299`, `sphinx-7462` |

**Gepaarde verschillen en McNemar exact-toets:**

| Vergelijking | Alleen A opgelost | Alleen B opgelost | McNemar exact $p$ | Interpretatie |
|---|---:|---:|---:|---|
| `big-only` vs `small-only` | 10 | 1 | **0.0117** | `big-only` is statistisch significant superieur |
| `big-only` vs `auto` | 8 | 1 | **0.0391** | `big-only` is statistisch significant superieur |
| `big-only` vs `plan-execute` | 3 | 0 | 0.2500 | Geen statistisch significant verschil |
| `small-only` vs `auto` | 2 | 4 | 0.6875 | Geen significant verschil |
| `small-only` vs `plan-execute` | 1 | 7 | 0.0703 | Sterke trend in het voordeel van `plan-execute` |
| `auto` vs `plan-execute` | 2 | 6 | 0.2891 | Geen significant verschil (in het voordeel van `plan-execute`) |

Door de steekproefgrootte van 50 taken is de statistische power beperkt; daarom betekent een niet-significant resultaat ($p > 0.05$) niet dat er geen echt verschil is tussen twee armen. Het enige verschil tussen `plan-execute` en `big-only` is dat 3 taken die `big-only` oploste (`astropy-14369`, `matplotlib-23299`, `sphinx-7462`) niet door `plan-execute` konden worden opgelost; `plan-execute` loste daarnaast geen enkele taak op die `big-only` niet kon oplossen. `auto` loste daarentegen `django-14376` op, die `big-only` niet kon oplossen, maar faalde op 8 taken.

**Evaluatieopmerkingen:**
- In de `big-only`-arm produceerde `django__django-11099` bij de eerste run een lege patch door een Docker `exit 125`-infrastructuurfout; bij opnieuw uitvoeren en evalueren met dezelfde instellingen werd het met succes opgelost.
- In de `small-only`-arm bleef de evaluatie van `pylint-dev__pylint-4551` onbeslist door de `no_tests_collected`-situatie en werd als mislukt geteld.
- In geen enkele andere arm trad een infrastructuurfout, lege patch of evaluatieprobleem op.

---

## 6. Discussie {#discussion}

### 6.1 Waarom is `auto` zowel minder succesvol als duurder?
Het kernidee van de `auto`-strategie is "begin met het goedkope model en escaleer indien nodig naar het sterke model". In `mini-swe-agent`-verkeer valt Switchyards op toolsignalen gebaseerde beslissingsmechanisme echter vaak in de `fall_open`-status (1325 van 2148 verzoeken). Wanneer het lokale kleine model moeite heeft, komt het vaak in een lange en verspreide zoek-/probeerlus terecht in plaats van een scherpe "kritieke fout" te produceren. Dit maakt het moeilijk voor de router om een vroege waarschuwing te krijgen; het kleine model blaast de context op gedurende 1886 verzoeken (64.8M prompt-tokens). De 262 aanroepen die later naar het sterke model worden gedaan, gebeuren ook met deze gegroeide contexten, waardoor de DeepSeek API-kosten $1.78 bereiken. Het resulterende beeld is lager succes (41/50), hogere kosten dan `plan-execute` en een 2.3× langere looptijd. Deze bevinding bevestigt de observatie in Switchyards documentatie: *als het efficiënte model niet sterk genoeg is voor de taak, moet de router laat of frequent escaleren om het succes te redden en erodeert het kostenvoordeel.*

### 6.2 Waarom is `plan-execute` doeltreffender?
`plan-execute` laat de cognitief meest kritieke fase (het begrijpen van het probleem en het vormen van een oplossingsplan) aan het begin over aan de sterke API. Omdat het plan van het sterke model in de gespreksgeschiedenis blijft, gaat het lokale model met een veel gerichtere en schonere context naar de implementatiefase. Het `efficient_sticky`-mechanisme voorkomt onnodige terugkeer na de overstap naar het kleine model, waardoor zowel de contextgroei onder controle blijft als de API-kosten beperkt worden. Daardoor blijven, hoewel 724 aanroepen naar DeepSeek gaan, de totale prompt-tokens op 9.35M (opvallend, gezien de 262 aanroepen in `auto` 11.38M prompt-tokens verbruikten). Zo wordt succes dicht bij `big-only` gecombineerd met de hoogste kostenefficiëntie.

### 6.3 Afwegingssamenvatting voor strategiekeuze
- **Als succes prioriteit heeft:** `big-only` (48/50, $4.26). Het verschil van 3 taken met `plan-execute` is echter niet statistisch significant.
- **Kosten–succes–snelheidsbalans:** **`plan-execute`** (45/50, $1.60, 62.5% besparing, duur vergelijkbaar met `big-only`). Voor dit modelpaar verslaat het `auto` op alle drie criteria.
- **Als nul API-kosten prioriteit hebben:** `small-only` (39/50, $0.08 totale kosten, 98.0% besparing), maar met een duidelijke straf op succes en duur.
- **`auto`:** Niet aanbevolen met het huidige modelpaar en de standaarddrempels.

Deze bevindingen lopen parallel met de officiële benchmarkobservaties van Switchyard: wanneer het lokale/goedkope model op zichzelf niet voldoende is, wordt het ontwerp van de plannings- en escalatiestrategie bepalend.

---

## 7. Beperkingen en methodologische opmerkingen {#limitations}

1. **Steekproefgrootte:** 50 taken werden door stratificatie geselecteerd uit de SWE-bench Verified-set van 500 taken. Betrouwbaarheidsintervallen voor absolute succespercentages zijn breed; bevindingen moeten samen met gepaarde verschillen en betrouwbaarheidsintervallen worden geïnterpreteerd.
2. **Herhalingen:** Elke arm werd één keer per taak uitgevoerd. Omdat meerdere herhalingen niet werden uitgevoerd, is de stochastische variantie tussen runs niet gemeten.
3. **Modelpaar en hyperparameters:** Het experiment werd uitgevoerd met één lokaal model (`Muse-Glimmer-1.5-30B-NVFP4`) en één sterk model (`DeepSeek-V4.1-Flash-1214`). De `auto`-arm werd getest met de standaarddrempel (`0.5`) en vensterinstelling (`5`), zonder extra kalibratie.
4. **Kwantisatie en sampling:** Voor Muse-Glimmer werden NVFP4-gewichten (4-bit) gebruikt; kwaliteits- en snelheidsverschillen ten opzichte van het BF16-referentiemodel kunnen optreden. Bovendien werden samplinginstellingen op modelstandaarden gelaten (`temperature=1.0` enz.), waardoor natuurlijke variatie tussen herhalingen te verwachten is.
5. **API-prijzen:** DeepSeek API-tarieven werden overgenomen van de officiële `Models & Pricing`-pagina van 30 december 2026; tarieven en piekuurvensters kunnen in de tijd veranderen. De hoofdberekening gebruikt off-peakprijzen ($0.15/M invoer, $0.60/M uitvoer), en de gevoeligheidsanalyse gebruikt 2× piekprijzen.
6. **Effect van prompt-caching:** Omdat `cached_tokens = 0` in de routeringslogboeken staat, werden alle DeepSeek-invoeren als cache-miss geprijsd. Wanneer de prompt-cachingfunctie van de DeepSeek API in een echte productieomgeving actief wordt, daalt het cache-hit-invoertarief naar $0.003/M (off-peak); dit kan de `big-only`-kosten en relatieve besparingspercentages aanzienlijk veranderen.
7. **Stroomverbruik en afschrijving van lokale hardware:** Elektriciteitskosten voor Muse worden geschat met **160 W stopcontactvermogen** en een tarief van $0.15/kWh (~$0.03–0.08 / 50 taken). Volgens de Tom's Hardware-review heeft de DGX Spark een 240 W USB-C-adapter, reserveert 140 W voor de NVIDIA GB10 SoC, neemt ~35 W op in idle en ~160 W uit het stopcontact onder GPU-zware belasting (`nvidia-smi` toonde alleen chipniveau ~12 W idle / ~35 W vLLM-belasting). Zelfs als de volledige 240 W-capaciteit van de voeding zou worden gebruikt, zouden de elektriciteitskosten van 50 taken onder $0.13 blijven. Aankoop/afschrijving van hardware, onderhoud en koeling zijn niet in deze marginale berekening opgenomen; de werkelijke eenheidskosten kunnen stijgen afhankelijk van de gebruiksintensiteit.
8. **Latentieomstandigheden:** Kloktijden werden gemeten op één hardwareopstelling (lokale machine met 23 GB RAM, `workers=2`; Muse op DGX Spark). Andere hardware of gelijktijdigheidsinstellingen zullen de duur veranderen.
9. **Evaluatiebereik:** De kostenberekening dekt alleen model/API- en lokale elektriciteitskosten; SWE-bench-evaluatiekosten, Docker-infrastructuur en menselijke arbeid zijn uitgesloten. Eén door infrastructuur veroorzaakte heruitvoering en één onbesliste testcase in de evaluatie zijn gedocumenteerd in §5.7.

---

## 8. Conclusie en aanbevelingen {#conclusion}

- **Switchyard `plan-execute` (`capable-first` + `efficient_sticky`) op 50 SWE-bench Verified-taken** behoudt succes dicht bij de referentiearm met alleen de sterke API (45/50 vs 48/50; geen statistisch significant verschil), terwijl het de totale kosten met **62.5%** verlaagt ($1.60 vs $4.26; API-only 63.2%) en vrijwel geen verlies in duur veroorzaakt (82.0 vs 75.5 min).
- **`auto` (`efficient-first`)** is niet geschikt voor dit modelpaar: met 41/50 succes, $1.86 kosten en 187.7 minuten duur blijft het op elk vlak achter bij `plan-execute`. Omdat stage-router-signalen in de huidige harness meestal de drempel niet overschrijden (`fall_open` 62%), groeit de context van het lokale model onbeheerst.
- **`small-only`** biedt de laagste totale kosten ($0.08; nul API-kosten), maar verlaagt het succes tot 78.0% en verlengt de duur met 2.75×; het moet alleen worden overwogen waar het API-budget strikt nul moet zijn of de succestolerantie hoog is.
- **Toekomstig werk:** Variantieanalyse met meerdere herhalingen, een grotere steekproefgrootte, prompt-cache-meting via echte DeepSeek API-facturering, analyse van direct stopcontactenergie en hardware-afschrijving, drempel-/vensterkalibratie voor de `auto`-strategie, en vergelijking van verschillende efficiënte modellen en de BF16 Muse-versie worden aanbevolen.

**Praktische en strategische implicaties:** Zelfs teams met een API-budget moeten lokale LLM-ondersteuning niet positioneren als een "volledig alternatief voor de API", maar als **een architectonische hefboom die API-uitgaven concentreert op stappen met hoge toegevoegde waarde**. Het patroon `capable-first` planning + `efficient_sticky` implementatie zorgt ervoor dat het sterke model alleen wordt gebruikt waar het nodig is; deze aanpak houdt zowel de API-factuur als de totale latentie onder controle in workflows voor softwareonderhoud/-ontwikkeling met hoog volume. Het rendement op investering moet worden gevolgd afhankelijk van taakverdeling, routeringsdrempel, echte prompt-cache-hitrate en de gebruiksintensiteit van lokale hardware; de kostenefficiëntie van het lokale model en de hardware-afschrijving moeten regelmatig worden gemeten.

---

## 9. Bronnen {#references}

- **DeepSeek API — Models & Pricing:** https://api-docs.deepseek.com/quick_start/pricing (geraadpleegd op 30 december 2026; `deepseek-flash` = DeepSeek-V4.1-Flash-1214; off-peak invoer $0.15/M cache-miss, $0.003/M cache-hit, uitvoer $0.60/M; peak 2×).
- **OpenRouter-modellenlijst:** `deepseek/deepseek-v4.1-flash-1214` — invoer $0.15/M, uitvoer $0.60/M, cache-read $0.003/M (geraadpleegd op 30 december 2026).
- **NVIDIA NeMo Switchyard — Benchmarks:** https://github.com/NVIDIA-NeMo/Switchyard/blob/main/docs/benchmarks.md (nauwkeurigheid versus kostenbesparing ten opzichte van het sterke model; evaluatie- en infrastructuurkosten uitgesloten).
- **Switchyard — Stage Router en Plan/Execute:** `docs/routing_algorithms/stage_router_routing.md`.
- **Tom's Hardware — NVIDIA DGX Spark-review, "Power, efficiency, heat, and noise":** https://www.tomshardware.com/pc-components/gpus/nvidia-dgx-spark-review/4 (geraadpleegd op 30 december 2026; 240 W USB-C-voeding, 140 W budget voor de NVIDIA GB10 SoC, ~35 W headless idle, ~160 W uit het stopcontact onder GPU-zware belasting).
- **Muse-Glimmer-1.5-30B-modelkaart en vLLM-recipe:** HuggingFace `meta-models/Muse-Glimmer-1.5-30B`, `GETTING_STARTED.md`, `recipes.vllm.ai/meta-models/Muse-Glimmer-1.5-30B`.
- **SWE-bench Verified / harness:** `princeton-nlp/SWE-bench_Verified`, evaluatieschema `SWE-bench/SWE-bench_Verified`.
