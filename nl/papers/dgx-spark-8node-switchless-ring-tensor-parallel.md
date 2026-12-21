---
title: TP8-inferentie op acht DGX Sparks zonder switch
parent: White Papers
nav_order: 18
lang: nl
page_id: dgx-spark-8node-switchless-ring-tensor-parallel
date: 2026-12-18
card_tag: "Technische gids"
description: >-
  Acht DGX Sparks, rechtstreeks in een ring bekabeld, draaien een model met 1.1 biljoen parameters
  met tensorparallellisme en zonder switch. Waarom we geen verschil met een switch verwachten, de
  metingen die dat bevestigen, en wat er nieuw is ten opzichte van een ring van vier.
permalink: /papers/dgx-spark-8node-switchless-ring-tensor-parallel/
last_modified_date: 2026-12-21
toc: true
---

> **Publicatiedatum:** december 2026
> **Reikwijdte:** Tensorparallelle (TP) inferentie (inference) op acht DGX Sparks in een ring zonder switch, als vervolg op [TP4-inferentie op vier DGX Sparks zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}), hieronder "de TP4-paper" genoemd. De theorie, de NCCL-instellingen en de testmethode staan daar; deze paper behandelt wat er met acht Sparks verandert.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Managementsamenvatting {#executive-summary}

- **Acht DGX Sparks in een ring draaien TP8 zonder switch, en we zien geen betekenisvol prestatieverschil.** Met Amazon Ergo, een model met 1.1 biljoen parameters, bleef de tijd tot het eerste token (TTFT) bij prompts van 1K tot 32K tokens binnen 5% van de switch, en vanaf 8K binnen ongeveer 1%. De decodesnelheid verschilde hoogstens 7%, in beide richtingen.
- **Door het ontwerp verwachten we ook geen verschil.** Voor grote berichten gebruikt NCCL ook via een switch al een ring-all-reduce, zodat elke Spark alleen met zijn buren in een logische ring communiceert. Een fysieke ring geeft elk van die overdrachten een eigen kabel. Dat geldt voor acht Sparks net zo goed als voor vier.
- **Expertparallellisme kan op de ring draaien.** De TP4-paper noemt expertparallellisme over Sparks als reden om een switch te houden. Dat is de vorm die een all-to-all nodig heeft. Binnen één tensorparallelle groep is alleen een all-reduce nodig, en zo draaide Ergo hier (sectie 5).
- **RoCEnante van NVIDIA verandert dit voor kleine berichten.** Deze nieuwere bibliotheek neemt kleine berichten van NCCL over en heeft een switch nodig. Voor één verzoek maakte ze de generatiestappen van Ergo 11% korter, en bij prompts tot ongeveer 120 tokens kwam het eerste token eerder. Bij vier verzoeken tegelijk of tijdens het lezen van lange prompts maakte ze geen verschil (sectie 4).
- **Voor flexibiliteit is een switch nog steeds nodig:** twee modellen op elk vier Sparks, 200 Gb/s-toegang tot opslag, of all-to-all-workloads.

---

## 1. Waarom we geen verschil verwachten {#why-no-difference}

De TP4-paper vond geen netwerkknelpunt in een ring van vier Sparks en liet grotere ringen buiten de tests. De redenering daar (sectie 3) hangt niet af van het aantal Sparks. Bij tensorparallellisme tellen de Sparks hun deelresultaten bij elkaar op in een *all-reduce*. De **ring-all-reduce** van NCCL, de bibliotheek die dit uitvoert, werkt in stappen: in elke stap stuurt elke Spark gegevens naar de volgende Spark en ontvangt hij gegevens van de vorige. Een andere Spark heeft hij nooit nodig.

- **Prefill** verplaatst grote berichten. Daarvoor gebruikt NCCL de ring-all-reduce ook wanneer er een switch is: op acht Sparks zagen we dat het voor elk bericht vanaf 32 KB de ring koos (sectie 4.2). Elke Spark praat dan al alleen met zijn logische buren, en de switch stuurt elke overdracht slechts naar hen door. Vervangt u de switch door rechtstreekse kabels, dan blijven het aantal bytes, het aantal stappen en de linksnelheid gelijk.
- **Decode** verplaatst kleine berichten, ver onder wat beide topologieën aankunnen. Bij Ergo zijn ze voor één verzoek 96 en 192 KB, dus gebruikt NCCL ook daarvoor de ring, met of zonder switch. Op de ring bereikt elke overdracht de volgende Spark via één kabel, zonder switch ertussen.

**Een fysieke ring introduceert dus geen inherent knelpunt voor tensorparallelle inferentie, niet bij prefill en niet bij decode.**

### Wat er verandert van vier naar acht Sparks {#four-to-eight}

| | Ring van 4 | Ring van 8 |
|---|---|---|
| Unified memory | 512 GB | 1 TB |
| Kabels / subnetten | 4 / 8 | 8 / 16 |
| Sparks waarmee elke Spark bekabeld is | 2 van 3 | 2 van 7 |
| Stappen in een ring-all-reduce, 2 × (N − 1) | 6 | 14 |
| Gegevens die elke Spark verstuurt, 2 × (N − 1) ÷ N | 1.5 × het bericht | 1.75 × het bericht |

De extra stappen en gegevens komen doordat er acht Sparks zijn, niet doordat de switch ontbreekt: een ring-all-reduce via een switch heeft dezelfde 14 stappen. Elke Spark heeft nu naar vijf van de andere geen kabel in plaats van naar één, en de ring-all-reduce heeft geen van die vijf nodig.

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/topology.png' | relative_url }}" alt="Acht DGX Sparks in een ring: poort 0 van elke Spark gaat naar poort 1 van de volgende, twee subnetten per kabel; Spark 1 heeft alleen kabels naar Spark 2 en Spark 8" width="820"/></p>
<sub><i>Figuur 1: De ring van acht Sparks. Links: de kabelvolgorde en de twee subnetten van elke kabel. Rechts: Spark 1 heeft een kabel naar twee Sparks en geen naar de andere vijf.</i></sub>

---

## 2. Proefopzet {#test-design}

De tests volgen de [TP4-paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#test-tools' | relative_url }}): hetzelfde testprogramma met lange prompts, met één opwarmronde en drie meetrondes. Dezelfde acht Sparks werden eerst als ring bekabeld en daarna op een switch aangesloten, met hetzelfde image, dezelfde modelbestanden en dezelfde engine-instellingen. Alleen de kabels, de adressen en de NCCL-instellingen veranderden.

| Onderdeel | Waarde |
|---|---|
| Model | [Amazon Ergo](https://huggingface.co/Amazon-FMR/Ergo): 1.1 biljoen parameters, 55 miljard actief, MXFP4, 626 GB |
| Engine | vLLM, image `vllm/vllm-openai:amazon-fmr-ergo-arm64`, met de kernels voor Spark uit [Lightfoundry/dgx8-ergo](https://github.com/Lightfoundry/dgx8-ergo); NCCL 2.31.2 |
| Parallellisme | TP8 met expertparallellisme binnen de TP-groep |
| Speculatieve decodering (speculative decoding) | DSpark, 5 tokens |
| Ring | Acht direct-attach-kabels, poort 0 → poort 1 van de volgende Spark; 196 Gb/s gemeten op elke kabel |
| Switch | MikroTik CRS804, één 200G-poort per Spark; 196 Gb/s gemeten per Spark |

Elk verzoek dat voor deze paper is gemeten, gaf zijn volledige uitvoer terug. Volgens de tellers van de engine haalde geen enkel verzoek tokens uit de prefix-cache.

---

## 3. Resultaten {#results}

### 3.1. Lange prompts {#results-long}

| Mediaan van drie rondes | TTFT, ring (s) | TTFT, switch (s) | Decode, ring (tokens/s) | Decode, switch (tokens/s) |
|---|---|---|---|---|
| P1: 1K, 1 verzoek | 0.90 | 0.86 | 27.2 | 28.7 |
| P2: 8K, 1 verzoek | 4.30 | 4.27 | 27.4 | 27.3 |
| P3: 32K, 1 verzoek | 17.89 | 17.70 | 26.5 | 24.8 |
| P4: 4 × 8K tegelijk | 17.76 | 17.63 | 14.4 | 14.7 |

*1,024 uitvoertokens per verzoek. P4: TTFT tot het laatste van de vier verzoeken zijn eerste token heeft; decode per verzoek.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/long-prompts.png' | relative_url }}" alt="Tijd tot het eerste token en decodesnelheid voor P1 tot en met P4, ring en switch" width="820"/></p>
<sub><i>Figuur 2: Tijd tot het eerste token en decodesnelheid, ring en switch.</i></sub>

Vanaf 8K tokens is de TTFT binnen ongeveer 1% gelijk; bij 1K is het verschil 0.04 s. De decodesnelheid verschilt hoogstens 7%, en geen van beide topologieën is steeds sneller. Bij speculatieve decodering hangt de snelheid van een verzoek af van hoeveel voorspelde tokens het model accepteert, en dat verschilt per tekst. De tijd per decodestap, die daar niet van afhangt, geeft hetzelfde beeld: bij de tests met één verzoek een mediaan van 90 ms op beide topologieën, en bij P4 164 ms op de ring tegenover 156 ms via de switch.

### 3.2. Korte prompts {#results-short}

Voor korte prompts vergelijken we de ring met het gepubliceerde [resultaat in de LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/amazon-ergo/8x-dgx-spark/mxfp4-vllm-tp8-spec5/' | relative_url }}) voor hetzelfde model, hetzelfde recipe en dezelfde acht Sparks via de switch. Dat is op 7 december 2026 gemeten met hetzelfde protocol (128 uitvoertokens, tien rondes per niveau, gemiddelden).

| Gelijktijdige verzoeken | TTFT, ring (ms) | TTFT, switch (ms) | Snelheid, ring (tokens/s) | Snelheid, switch (tokens/s) |
|---|---|---|---|---|
| 1 | 497 | 485 | 32.4 | 34.9 |
| 2 | 645 | 703 | 26.7 | 23.8 |
| 4 | 807 | 807 | 19.0 | 18.9 |
| 8 | 989 | 996 | 13.8 | 14.0 |

*Snelheid: uitvoertokens per seconde en per verzoek over het hele verzoek, inclusief de tijd tot het eerste token, zoals in het gepubliceerde resultaat.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/short-prompts.png' | relative_url }}" alt="Tijd tot het eerste token en snelheid bij 1, 2, 4 en 8 gelijktijdige korte verzoeken, ring en switch" width="820"/></p>
<sub><i>Figuur 3: Korte prompts bij 1, 2, 4 en 8 gelijktijdige verzoeken, ring en switch.</i></sub>

Bij één verzoek is de switch sneller, bij twee de ring, en bij vier en acht verzoeken blijft het verschil binnen 2%. Zulke verschillen, in beide richtingen, zijn normaal tussen twee runs.

### 3.3. Het verkeer {#results-traffic}

De netwerktellers van de eerste Spark laten zien waarom de resultaten overeenkomen: het netwerk deed op beide topologieën hetzelfde werk.

| | Ring | Switch |
|---|---|---|
| Verstuurd per prompttoken, prompts van 8K en 32K | 5.6–5.7 MB | 5.6–5.7 MB |
| Transmissietijd voor een prompt van 32K | 7.6 s | 7.6 s |
| Hoogste snelheid tijdens prefill | 196 Gb/s | 195 Gb/s |

*Transmissietijd: de bits die tijdens prefill zijn verstuurd, gedeeld door 195 Gb/s.*

Op de ring verliet 99% van de bytes van deze prompts de Spark via poort 0, richting de volgende Spark. Dit is ook een veeleisende test: de overdrachten vullen ongeveer 43% van de prefilltijd van Ergo, tegenover 5–12% bij de modellen uit de TP4-paper. Een tragere route zou direct zichtbaar zijn in de tijd tot het eerste token.

---

## 4. RoCEnante: wat een switch kan toevoegen {#rocenante}

**Wat we tot nu toe deden.** Alle resultaten tot hier gebruiken NCCL, de communicatiebibliotheek van NVIDIA, voor al het verkeer tussen de Sparks. Dat is geen bijzondere keuze voor deze paper. Het is de normale manier om een model over meerdere Sparks te draaien: vLLM en SGLang geven hun all-reduces aan NCCL, tenzij anders ingesteld, en zo draaiden ook beide modellen van de TP4-paper. Met NCCL presteren de ring en de switch gelijk.

**Wat er nieuw is.** NCCL is niet langer de enige optie voor kleine berichten. In oktober 2026 publiceerde NVIDIA, samen met de ondersteuning voor clusters van acht Sparks, resultaten met **RoCEnante**, een bibliotheek die de kleine all-reduces van NCCL overneemt ([Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)). Ze maakt deel uit van [FlashInfer](https://github.com/flashinfer-ai/flashinfer), een bibliotheek met GPU-kernels die vLLM al gebruikt. Op acht Sparks achter een switch meldt NVIDIA er een 45% betere decodeschaling mee. NVIDIA evalueert haar nog en noemt haar "geen vervanging voor NCCL, dat de ondersteunde standaard blijft".

**Waarom dat hier telt.** RoCEnante heeft een rechtstreeks pad nodig tussen elk paar Sparks. Een switch biedt dat, een ring van acht niet. Zou ze alles sneller maken, dan had de switch een voordeel dat de ring niet kan volgen, en gold het resultaat van sectie 3 alleen voor clusters zonder RoCEnante. Daarom stelt deze sectie drie vragen:

1. Wat doet RoCEnante anders dan NCCL (sectie 4.1)?
2. Bij welke berichten is ze sneller, en wanneer verstuurt een model zulke berichten (sectie 4.2)?
3. Hoeveel wint Ergo ermee, vergeleken met de ring en met de switch zoals tot nu toe gemeten (sectie 4.3)?

Sectie 4.4 bekijkt daarna de resultaten van NVIDIA in hetzelfde licht, en sectie 4.6 geeft de conclusie.

### 4.1. Eén uitwisseling in plaats van veertien stappen {#one-shot}

In een ring-all-reduce gaan gegevens van buur naar buur. In een boom gaan ze enkele niveaus omhoog en omlaag. RoCEnante doet geen van beide: elke Spark stuurt zijn hele invoer in één keer naar alle andere, en elke Spark telt alles wat hij ontvangt zelf op.

| All-reduce over acht Sparks | Ring (NCCL) | RoCEnante |
|---|---|---|
| Stappen na elkaar | 14 | 1 uitwisseling |
| Gegevens die elke Spark verstuurt | 1.75 × het bericht | 7 × het bericht |
| Moet bereiken | de volgende Spark | alle zeven andere |

Dat bespaart wachten en kost gegevens. Zolang het bericht klein is, loont dat. In een ring van acht is er tussen de meeste Sparks geen rechtstreeks pad, dus in deze vorm heeft RoCEnante een switch nodig.

### 4.2. De grootte van het bericht beslist {#message-size}

We maten één all-reduce over de acht Sparks via de switch, met RoCEnante en met NCCL:

| Bericht | RoCEnante (µs) | NCCL (µs) | Keuze van NCCL |
|---|---|---|---|
| 8 KB | 37 | 60 | boom |
| 16 KB | 37 | 86 | boom |
| 32 KB | 37 | 98 | ring |
| 96 KB | 56 | 107 | ring |
| 192 KB | 88 | 128 | ring |
| 384 KB | 159 | 163 | ring |
| 768 KB | 288 | 194 | ring |
| 2 MB | 725 | 304 | ring |

*Gemiddelde tijd per bewerking, BF16, vier NCCL-kanalen. De keuze van NCCL zoals gemeld in het eigen logboek.*

Bij kleine berichten is RoCEnante ongeveer twee keer zo snel. Bij ongeveer 400 KB zijn de twee gelijk, en daarboven is NCCL sneller. Dat is de afweging van sectie 4.1: bij een klein bericht gaat de meeste tijd zitten in het wachten op de veertien stappen, en RoCEnante wacht maar één keer. Bij een groot bericht gaat de meeste tijd zitten in het verplaatsen van de gegevens, en RoCEnante verplaatst er vier keer zoveel.

**Het gaat om de grootte van het bericht, niet om de lengte van de prompt.** Die grootte hangt af van hoeveel tokens het model tegelijk verwerkt. Tijdens het genereren verwerkt elke stap alleen de nieuwste tokens, dus blijven de berichten ook na een heel lange prompt klein. Tijdens het lezen van een prompt verwerkt het model de hele prompt, of duizenden tokens ervan, in één keer. Bij een lange prompt zijn de berichten vele megabytes groot; alleen bij een heel korte prompt blijven ze klein.

De tabel laat ook zien wat een switch NCCL op zichzelf oplevert: een boom voor berichten tot 16 KB. De berichten van Ergo zijn groter, dus draait NCCL op beide topologieën dezelfde ring.

### 4.3. Ergo: wat we verwachten en wat we maten {#ergo-rocenante}

**Hoe RoCEnante is ingeschakeld.** Het artikel van NVIDIA zegt niet hoe u haar gebruikt, en de standaardversie van vLLM roept haar nog niet aan ([openstaand verzoek](https://github.com/vllm-project/vllm/issues/72483)). De bibliotheek zelf zit al in het vLLM-image, als onderdeel van FlashInfer. Wat ontbreekt is de koppeling, en het recipe dat in deze paper wordt gebruikt levert die mee: [`roce_comm.py`](https://github.com/Lightfoundry/dgx8-ergo/blob/main/patches/ergo_opt/roce_comm.py) van Lightfoundry/dgx8-ergo, een Python-bestand dat bij het starten van vLLM wordt geladen en berichten tot 4 MB aan RoCEnante geeft. Twee instellingen van het recipe schakelen haar in: `ERGO_ROCE_AR=1` voor all-reduces en `ERGO_ROCE_AG=1` voor all-gathers. Bij alle andere resultaten in deze paper staan beide op 0.

**De verwachting volgt uit de berichtgroottes.** Ergo doet twee all-reduces in elk van zijn 64 lagen. Die na het attentionblok bevat 16 KB per token, en die na de experts 32 KB per token, omdat ze de gerouteerde en de gedeelde experts samen optelt. In een generatiestap met DSpark levert elk verzoek zes tokens: het laatste en vijf voorspellingen. Met de tijden uit sectie 4.2 geeft dat:

| Wat Ergo doet | Tokens tegelijk | Berichten | RoCEnante tegenover NCCL, per bericht | Onze verwachting |
|---|---|---|---|---|
| Genereren voor 1 verzoek | 6 | 96 en 192 KB | 51 en 40 µs sneller | stappen ongeveer 6 ms korter |
| Genereren voor 4 verzoeken | 24 | 384 en 768 KB | 4 µs sneller en 94 µs trager | geen winst, stappen tot 6 ms langer |
| Een prompt van 1K of meer lezen | 1,000 tot 8,192 | 16 MB en meer | niet gebruikt | geen verandering |

*Per stap: 64 lagen × de som van beide verschillen. Het recipe gebruikt RoCEnante voor berichten tot 4 MB en laat grotere aan NCCL over.*

**Daarna maten we het.** We herhaalden de tests met lange prompts via de switch met RoCEnante ingeschakeld, en verder veranderde er niets:

| | TTFT, ring (s) | TTFT, switch (s) | TTFT, switch + RoCEnante (s) | Decode, ring (tokens/s) | Decode, switch (tokens/s) | Decode, switch + RoCEnante (tokens/s) |
|---|---|---|---|---|---|---|
| P1: 1K, 1 verzoek | 0.90 | 0.86 | 0.87 | 27.2 | 28.7 | 30.4 |
| P2: 8K, 1 verzoek | 4.30 | 4.27 | 4.27 | 27.4 | 27.3 | 29.5 |
| P3: 32K, 1 verzoek | 17.89 | 17.70 | 17.60 | 26.5 | 24.8 | 29.1 |
| P4: 4 × 8K tegelijk | 17.76 | 17.63 | 17.42 | 14.4 | 14.7 | 15.4 |

De resultaten volgen in alle drie de gevallen de verwachting:

- **Prompts lezen: geen verandering, zoals verwacht.** De tijd tot het eerste token blijft binnen ongeveer 1% van de switch met NCCL. Deze berichten zijn te groot voor RoCEnante, dus vervoert NCCL ze in beide runs.
- **Genereren voor één verzoek: sneller, zoals verwacht, en bij elke promptlengte.** De tijd per decodestap daalde van 90 ms naar 80 ms, oftewel 11% (medianen). Op de ring is het ook 90 ms. Na een lange prompt zijn de berichten even klein als na een korte, dus de winst is in alle drie de tests zichtbaar: 10 ms na 1K, 11 ms na 8K en 6 ms na 32K. Dat is evenveel als de 6 ms uit de tabel of meer; in de tabel ontbreken de all-gathers, die RoCEnante ook overneemt.
- **Genereren voor vier verzoeken: geen winst, zoals verwacht.** Een stap duurde 159 ms, tegenover 156 ms met NCCL. De berichten zijn voorbij het punt gegroeid waarop RoCEnante sneller is.

De tijd per stap is hier de eerlijke maat. Het aantal tokens per seconde hangt ook af van hoeveel voorspelde tokens het model accepteert. Dat verschilt per tekst en verklaart waarom het in P1 met 6% steeg en in P3 met 17%.

**Heel korte prompts zijn het andere geval met kleine berichten.** Die testten we daarom apart, met prompts van 8 tot 400 tokens en één verzoek tegelijk:

| Prompt | TTFT, switch met NCCL (ms) | TTFT, switch + RoCEnante (ms) | Verschil |
|---|---|---|---|
| 8 tokens | 218 | 112 | −49% |
| 32 tokens | 288 | 183 | −36% |
| 64 tokens | 337 | 257 | −24% |
| 120 tokens | 408 | 376 | −8% |
| 200 tokens | 423 | 451 | +7% |
| 256 tokens | 473 | 520 | +10% |
| 300 tokens | 431 | 418 | −3% |
| 400 tokens | 503 | 487 | −3% |

*Medianen van elf verzoeken per lengte.*

De richting is ook hier zoals verwacht: hoe korter de prompt, hoe groter de winst. Bij 200 en 256 tokens zijn de berichten na het attentionblok 3 tot 4 MB. Het recipe geeft ze nog aan RoCEnante, terwijl NCCL bij die grootte sneller is, dus duurt de prompt langer. Boven 256 tokens passeren ze de grens van 4 MB, neemt NCCL het over en blijft het verschil binnen 3%. De winst bij de kortste prompts is groter dan de tijden uit sectie 4.2 alleen verklaren; een deel komt door de manier waarop de engine zulke kleine verwerkingsstappen uitvoert.

**De netwerktellers laten de afweging zelf zien.** Terwijl Ergo voor één verzoek genereerde, verstuurde de eerste Spark ongeveer 14 Gb/s met RoCEnante en 7 met NCCL: meer gegevens, om minder te wachten. Tijdens het lezen van prompts verstuurde hij in beide runs evenveel.

### 4.4. De resultaten van NVIDIA in dit licht {#nvidia-results}

De metingen van NVIDIA gebruiken Qwen3.8-27B (NVFP4) met één verzoek, een prompt van 8K en zonder speculatieve decodering. Dat is het geval waarin RoCEnante het meest helpt: de kleinste berichten, met weinig rekenwerk ertussen.

| Acht Sparks, decode tegenover één Spark | Schaling |
|---|---|
| Switch, zonder RoCEnante | 3.05× |
| Ring | 3.38× |
| Switch, met RoCEnante | 4.43× |

*Uit figuur 1 en tabel 2 van het artikel van NVIDIA.*

Zonder RoCEnante blijft ook de ring van NVIDIA niet achter bij de switch, wat met een veel kleiner model overeenkomt met sectie 3. Met RoCEnante wint de switch 45% in de test van NVIDIA en ongeveer 11% per stap met Ergo. De berichten van Ergo zijn groter, en het rekent er langer tussen. Voor de niet-gekwantiseerde versie van zijn model meldt NVIDIA zelf ongeveer 18%.

### 4.5. Ondersteuning, en wat er voor ringen aankomt {#nvidia-support}

NVIDIA raadt voor vier Sparks een ring aan en voor acht een switch, om het cluster te kunnen splitsen, all-to-all-workloads te draaien en RoCEnante te gebruiken. De eigen tools volgen die lijn: de Cluster Assistant van [NVIDIA Sync](https://docs.nvidia.com/sync/latest/cluster-assistant.html) stelt via een switch tot acht Sparks in, maar in een ring slechts tot vier. Een ring van acht werkt, maar wordt met de hand geconfigureerd.

Collectives in één uitwisseling zijn niet voor altijd aan een switch gebonden. [Hyperflare](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), het opensource-onderzoeksprototype van een inferentieserver van NVIDIA, draait RoCEnante op een fysieke ring door de tussenliggende Sparks de pakketten te laten doorgeven, tot zestien Sparks. De documentatie noemt tot nu toe alleen ringen van vier als getest.

### 4.6. Conclusie: wanneer RoCEnante verschil maakt {#rocenante-conclusion}

**Met NCCL, de normale manier om een model te draaien, presteren een ring van acht en een switch gelijk. RoCEnante geeft de switch een voordeel wanneer het model aan weinig tokens tegelijk werkt: bij het genereren voor één verzoek, of heel weinig, en bij het lezen van heel korte prompts.**

| Wat de Sparks doen | Ring of switch, met NCCL | Switch met RoCEnante |
|---|---|---|
| Genereren voor één verzoek | gelijk | sneller: 11% kortere stappen met Ergo, 45% betere schaling in de test van NVIDIA met een kleiner model |
| Een heel korte prompt lezen | gelijk | sneller met Ergo tot ongeveer 120 tokens |
| Genereren voor meerdere verzoeken tegelijk | gelijk | geen winst met Ergo vanaf vier verzoeken |
| Een prompt van 1K tokens of meer lezen | gelijk | geen winst: de berichten zijn te groot |

RoCEnante maakt een switch niet in het algemeen sneller, en een ring niet trager. Ze is een reden om voor een switch te kiezen als het cluster meestal één gebruiker tegelijk bedient, of heel korte prompts beantwoordt, en elk moment telt. Voor lange prompts, of voor meerdere gebruikers tegelijk, verandert ze niets aan de vergelijking van sectie 3.

---

## 5. Wat kan wel en niet zonder switch? {#without-a-switch}

Sectie 10 van de [TP4-paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#still-need-a-switch' | relative_url }}) somt de workloads op die een switch nodig hebben. Die lijst geldt ook voor acht Sparks. Drie punten vragen een aanvulling.

### 5.1. Expertparallellisme: twee vormen {#expert-parallelism}

Volgens de TP4-paper werkt expertparallellisme over Sparks niet op een ring. Toch draait Ergo hier met expertparallellisme. Beide kloppen, want de naam omvat twee werkwijzen. In beide gevallen bevat elke Spark hele experts van een Mixture-of-Experts-model. Het verschil zit in welke tokens een Spark heeft:

- **Elke Spark werkt aan andere tokens** (expertparallellisme met dataparallellisme). Een token moet naar de Sparks die zijn experts bevatten, en de resultaten moeten terug. Dat is een all-to-all tussen elk paar Sparks. Deze vorm bedoelt de TP4-paper, en **die heeft een switch nodig**.
- **Alle Sparks werken aan dezelfde tokens** (expertparallellisme binnen één tensorparallelle groep, dataparallellisme van 1). Elke Spark heeft al elk token, berekent alleen de experts die hij bevat, en de deelresultaten worden in een all-reduce opgeteld. **Deze vorm draait op de ring**, net als elk ander tensorparallellisme.

In vLLM is `--enable-expert-parallel` met `--tensor-parallel-size 8` en zonder dataparallellisme de tweede vorm.

### 5.2. Batch-sharded sampling heeft een switch nodig {#batch-sharded-sampling}

De optie `--enable-batch-sharded-sampling` van vLLM verdeelt de keuze van het volgende token met een all-to-all over de Sparks. Op de ring mislukt het opstarten met `ibv_modify_qp failed with 110 Connection timed out`, gevolgd door `batch_shard.py`. Laat de optie weg; het model draait zonder.

### 5.3. Eén groep van acht {#one-group}

Een ring van acht is niet zonder omkabelen te splitsen in twee ringen van vier. Hij bedient dus **één model op alle acht Sparks**, of kleine modellen op paren buren. Met een switch zijn de groepen een software-instelling. Dat is de belangrijkste praktische reden om voor acht Sparks een switch te kiezen.

---

## 6. Installatie {#setup}

De [Installatiehandleiding voor een ring van 8 DGX Sparks zonder switch]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }}) behandelt elke stap, van de kabels tot een draaiend model. Wilt u een bestaande deployment met switch verplaatsen, volg dan deel III van de TP4-paper. Alleen deze punten verschillen:

- **Kabels en adressen:** acht kabels in één lus, en acht adressen in de volgorde van de bekabeling in de installatieopdracht. Start alle acht Sparks opnieuw op zodra de kabels vastzitten.
- **NCCL-instellingen:** het blok uit sectie 8.1 van de TP4-paper, ongewijzigd. Apparaatnamen kunnen per Spark verschillen. NCCL negeert namen die een Spark niet heeft, dus één recipe kan beide reeksen in `NCCL_IB_HCA` opnemen: `rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1,mlx5_0,mlx5_1,mlx5_2,mlx5_3`.
- **Engineopties:** geen `--enable-batch-sharded-sampling`. Bij het recipe van Lightfoundry/dgx8-ergo moet ook RoCEnante uit staan (`ERGO_ROCE_AR=0`, `ERGO_ROCE_AG=0`), omdat ze een rechtstreeks pad tussen alle Sparks nodig heeft.

Er wordt geen image opnieuw gebouwd en NCCL wordt niet gepatcht.

**Ondersteuning:** NVIDIA ondersteunt rechtstreekse bekabeling voor maximaal vier Sparks (sectie 4.5), dus een ring van acht wordt met de hand geconfigureerd.

---

## 7. Ander werk met ringen van acht {#other-work}

Naast NVIDIA kennen we één project dat modellen op een ring van acht Sparks draait:

- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)** vervangt NCCL door een eigen bibliotheek, die gegevens via de tussenliggende Sparks kan doorgeven. Met een context van 32K meldt het in totaal 74 / 174 / 259 tokens/s bij 1 / 4 / 8 verzoeken met DeepSeek-V4.1-Flash op TP8, en 46 / 94 / 129 met GLM-5.3. Het zusterproject [net-sircl](https://github.com/FujitsuPolycom/net-sircl) behoudt NCCL en voegt een netwerkplug-in toe; op acht Sparks is het getest met collectieve bewerkingen, niet met een model.

Er bestaan ook andere ringen van meer dan vier: een [ring van zes](https://forums.developer.nvidia.com/t/377435) die twee van de hier gebruikte NCCL-instellingen nodig had (`NCCL_IB_MERGE_NICS=0` en `NCCL_IB_SUBNET_AWARE_ROUTING=1`), en een [ring van vijf](https://github.com/HawkBearPig/dgpp/issues/232).

Deze paper voegt daar een vergelijking van ring en switch op dezelfde acht Sparks aan toe, met standaard-NCCL en een model dat alle acht nodig heeft.

---

## 8. Conclusie {#conclusion}

Bij tensorparallellisme hoeft elke Spark alleen zijn buren te bereiken, en dat verandert niet met het aantal Sparks. Acht DGX Sparks in een ring draaien een model met 1.1 biljoen parameters zoals ze dat via een 200 Gb/s-switch doen, zonder betekenisvol verschil in tijd tot het eerste token of decodesnelheid. NCCL draait op beide dezelfde ring.

**Om één groot model met tensorparallellisme op acht DGX Sparks te draaien, is geen switch nodig.** Plan er wel een als het cluster over meerdere modellen wordt verdeeld, op snelle opslag wordt aangesloten of voor all-to-all-workloads wordt gebruikt, of als de generatiesnelheid voor één gebruiker het zwaarst weegt en u RoCEnante wilt gebruiken.

---

## Bijlage: Reproduceerbaarheid {#reproducibility}

| Onderdeel | Waarde |
|---|---|
| Image | `vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc` |
| vLLM, PyTorch, NCCL | 0.1.dev26190+g7fd7b0f93, 2.14.0, 2.31.2 (zoals geladen) |
| Model | `Amazon-FMR/Ergo`, revisie `6c3135eb`; draftmodel `Amazon-FMR/Ergo-dspark`, revisie `dd6ea892` |
| Recipe | Lightfoundry/dgx8-ergo, commit `4a58daf`, configuratie r22; context van 256K, 12 verzoeken, 8,192 tokens per verwerkingsstap |
| NCCL | Ring: sectie 6; switch: de twee apparaten van poort 1, algoritme gekozen door NCCL; vier kanalen op beide |
| Ringadressen | eugr/spark-vllm-docker `setup-cluster.sh --topology ring`, commit `e8969e2`, MTU 9000 |
| Lange prompts | [netinfermon](https://github.com/openzeka/netinfermon), testprogramma voor linksnelheid, seed 20261013 |
| RoCEnante | Zoals in het recipe: `ERGO_ROCE_AR=1`, `ERGO_ROCE_AG=1`, tot 4 MB; FlashInfer 0.7.4; gemeten op 21 december 2026 |
| Korte prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Systemen | 8× DGX Spark, kernel 6.17.0-1029-nvidia, driver 580.173.02 |

## Bronnen {#resources}

- [TP4-inferentie op vier DGX Sparks zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [Netwerklinksnelheid voor tensorparallelle inferentie op DGX Sparks (200G vs 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [Installatiehandleiding voor een ring van 8 DGX Sparks zonder switch]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/), NVIDIA, oktober 2026
- [NVIDIA Sync: Cluster Assistant](https://docs.nvidia.com/sync/latest/cluster-assistant.html), ondersteunde topologieën, december 2026
- [Hyperflare: multi-host serving](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA, ring- en ketentransport
- [Installatiehandleiding voor een DGX Spark AI-cluster met 8 nodes]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (met switch)
