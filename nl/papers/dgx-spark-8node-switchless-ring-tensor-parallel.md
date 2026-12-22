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

- **Acht DGX Sparks in een ring draaien TP8 even snel als via een switch van 200 Gb/s.** Met Amazon Ergo, een model met 1.1 biljoen parameters, bleef de tijd tot het eerste token (TTFT) van 128 tot 32K tokens binnen 5% van de switch, en vanaf 8K binnen ongeveer 1%. Een decodestap duurde op beide 90 ms.
- **Door het ontwerp verwachten we ook geen verschil.** Voor grote berichten gebruikt NCCL ook via een switch al een ring-all-reduce, zodat elke Spark alleen met zijn buren in een logische ring communiceert. Een fysieke ring geeft elk van die overdrachten een eigen kabel. Dat geldt voor acht Sparks net zo goed als voor vier.
- **Expertparallellisme kan op de ring draaien.** De TP4-paper noemt expertparallellisme over Sparks als reden om een switch te houden. Dat is de vorm die een all-to-all nodig heeft. Binnen één tensorparallelle groep is alleen een all-reduce nodig, en zo draaide Ergo hier (sectie 5).
- **RoCEnante, een nieuwere bibliotheek van NVIDIA, maakt een switch alleen sneller bij kleine berichten.** Ze heeft een switch nodig. Met één verzoek maakte ze de decodestappen van Ergo 11% korter, en heel korte prompts begonnen eerder. Bij meerdere verzoeken, of prompts van 1K tokens en meer, leverde ze geen winst op (sectie 4).
- **Voor flexibiliteit is een switch nog steeds nodig:** twee modellen op elk vier Sparks, 200 Gb/s-toegang tot opslag, of all-to-all-workloads.

---

## 1. Waarom we geen verschil verwachten {#why-no-difference}

De TP4-paper vond geen netwerkknelpunt in een ring van vier Sparks en liet grotere ringen buiten de tests. De redenering daar (sectie 3) hangt niet af van het aantal Sparks. Bij tensorparallellisme tellen de Sparks hun deelresultaten bij elkaar op in een *all-reduce*. De **ring-all-reduce** van NCCL, de bibliotheek die dit uitvoert, werkt in stappen: in elke stap stuurt elke Spark gegevens naar de volgende Spark en ontvangt hij gegevens van de vorige. Een andere Spark heeft hij nooit nodig.

- **Prefill** verplaatst grote berichten. Daarvoor gebruikt NCCL de ring-all-reduce ook wanneer er een switch is: op acht Sparks toont het logboek de ring voor elk bericht vanaf 32 KB. Elke Spark praat dan al alleen met zijn logische buren, en de switch stuurt elke overdracht slechts naar hen door. Vervangt u de switch door rechtstreekse kabels, dan blijven het aantal bytes, het aantal stappen en de linksnelheid gelijk.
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

De tests volgen de [TP4-paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#test-tools' | relative_url }}):

- **Korte prompts:** 128 tokens in en 128 uit, met 1, 2, 4 en 8 verzoeken tegelijk en tien rondes per niveau.
- **Lange prompts:** 1K, 8K en 32K tokens met één verzoek, en vier prompts van 8K tegelijk; 1,024 tokens uit, één opwarmronde en drie meetrondes.

Alle resultaten zijn medianen. Dezelfde acht Sparks werden eerst als ring bekabeld en daarna op een switch aangesloten, met hetzelfde image, dezelfde modelbestanden en dezelfde engine-instellingen. Alleen de kabels, de adressen en de NCCL-instellingen veranderden.

| Onderdeel | Waarde |
|---|---|
| Model | [Amazon Ergo](https://huggingface.co/Amazon-FMR/Ergo): 1.1 biljoen parameters, 55 miljard actief, MXFP4, 626 GB |
| Engine | vLLM, image `vllm/vllm-openai:amazon-fmr-ergo-arm64`, met de kernels voor Spark uit [Lightfoundry/dgx8-ergo](https://github.com/Lightfoundry/dgx8-ergo); NCCL 2.31.2 |
| Parallellisme | TP8 met expertparallellisme binnen de TP-groep |
| Speculatieve decodering (speculative decoding) | DSpark, 5 tokens |
| Ring | Acht direct-attach-kabels, poort 0 → poort 1 van de volgende Spark; 196 Gb/s gemeten op elke kabel |
| Switch | MikroTik CRS804, één 200G-poort per Spark; 196 Gb/s gemeten per Spark |

De test met korte prompts liep twee keer via de switch; beide runs tellen mee, behalve het niveau met 8 verzoeken van de eerste, waarin één Spark 20 seconden zijn beheerverbinding verloor. Elk verzoek dat voor deze paper is gemeten, gaf zijn volledige uitvoer terug. Volgens de tellers van de engine haalde geen enkel verzoek tokens uit de prefix-cache.

---

## 3. Resultaten {#results}

### 3.1. Eén verzoek {#results-long}

| Prompt | TTFT, ring | TTFT, switch | Decode, ring (tokens/s) | Decode, switch (tokens/s) |
|---|---|---|---|---|
| 128 tokens | 0.51 s | 0.48 s | 36.0 | 34.9 |
| 1K | 0.90 s | 0.86 s | 27.2 | 28.7 |
| 8K | 4.30 s | 4.27 s | 27.4 | 27.3 |
| 32K | 17.89 s | 17.70 s | 26.5 | 24.8 |

*Medianen. Uitvoer: 128 tokens na een prompt van 128 tokens, 1,024 tokens na de andere.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/results-one-request.png' | relative_url }}" alt="Tijd tot het eerste token en decodesnelheid met één verzoek bij 128, 1K, 8K en 32K tokens, ring en switch" width="820"/></p>
<sub><i>Figuur 2: Eén verzoek tegelijk, ring en switch.</i></sub>

**De tijd tot het eerste token is gelijk.** Bij elke promptlengte ligt hij binnen 5%, en vanaf 8K binnen ongeveer 1%. Bijna al het netwerkverkeer ontstaat bij het lezen van een prompt, en dat verkeer was op beide topologieën gelijk (sectie 3.3).

**Ook de tijd per decodestap is gelijk: een mediaan van 90 ms op beide.** De decodesnelheid in tokens per seconde varieert meer, door speculatieve decodering. Een stap levert zoveel tokens op als het model van zijn vijf voorspellingen accepteert, en dat verschilt per run, zelfs voor dezelfde tekst. In twee runs via de switch werd dezelfde korte prompt met 27 en met 44 tokens per seconde gedecodeerd. Bij slechts 128 uitvoertokens bepaalt dit toeval de eerste rij. Bij 1,024 uitvoertokens middelt het uit, en verschillen ring en switch hoogstens 7%, in beide richtingen.

### 3.2. Meerdere verzoeken tegelijk {#results-short}

| Verzoeken tegelijk | TTFT, ring | TTFT, switch | Decode, ring (tokens/s) | Decode, switch (tokens/s) |
|---|---|---|---|---|
| 2 × 128 tokens | 0.63 s | 0.70 s | 31.0 | 23.8 |
| 4 × 128 tokens | 0.75 s | 0.81 s | 21.2 | 18.9 |
| 8 × 128 tokens | 0.89 s | 1.00 s | 15.0 | 14.0 |
| 4 × 8K | 17.76 s | 17.63 s | 14.4 | 14.7 |

*Medianen per verzoek. Bij 4 × 8K is de TTFT de tijd tot het laatste van de vier verzoeken zijn eerste token heeft.*

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/results-concurrent.png' | relative_url }}" alt="Tijd tot het eerste token en decodesnelheid met 1, 2, 4 en 8 gelijktijdige verzoeken van 128 tokens, ring en switch" width="820"/></p>
<sub><i>Figuur 3: Prompts van 128 tokens met 1, 2, 4 en 8 verzoeken tegelijk, ring en switch.</i></sub>

Bij meerdere korte prompts is de tijd tot het eerste token op de ring 7–11% korter, en is decode 7–30% sneller. Bij vier lange prompts liggen beide binnen 2%, en duurde een decodestap 164 ms op de ring en 156 ms via de switch.

### 3.3. Het verkeer {#results-traffic}

De netwerktellers van de eerste Spark laten zien waarom de resultaten overeenkomen: hij deed op beide topologieën hetzelfde werk. Bij de prompts van 8K en 32K verstuurde hij op beide 5.6–5.7 MB per prompttoken, en de prompt van 32K hield zijn links op beide 7.6 s bezig, met een piek van 196 Gb/s op de ring en 195 Gb/s via de switch. Op de ring verliet 99% van deze bytes de Spark via poort 0, richting de volgende Spark.

Dit is ook een veeleisende test. De overdrachten vullen ongeveer 43% van de prefilltijd van Ergo, tegenover 5–12% bij de modellen van de TP4-paper, dus een trager pad zou direct zichtbaar zijn in de tijd tot het eerste token.

---

## 4. RoCEnante: wat een switch kan toevoegen {#rocenante}

Alles in sectie 3 gebruikt NCCL, dat vLLM en SGLang voor al het verkeer tussen de Sparks gebruiken, tenzij anders ingesteld. In oktober 2026 publiceerde NVIDIA resultaten met acht Sparks met **RoCEnante**, een bibliotheek die de kleine all-reduces van NCCL overneemt ([Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)). Ze maakt deel uit van [FlashInfer](https://github.com/flashinfer-ai/flashinfer), en NVIDIA noemt haar "geen vervanging voor NCCL, dat de ondersteunde standaard blijft". Ze heeft een rechtstreeks pad nodig tussen elk paar Sparks: een switch heeft dat, een ring van acht niet. Daarom draaiden we Ergo ook via de switch met RoCEnante.

### 4.1. Snel bij kleine berichten, traag bij grote {#one-shot}

In een ring-all-reduce geeft elke Spark gegevens door aan zijn buur, bij acht Sparks veertien keer na elkaar. Bij RoCEnante stuurt elke Spark zijn hele invoer in één keer naar alle zeven andere, en telt elke Spark zelf op wat hij ontvangt. Dat is één uitwisseling in plaats van veertien stappen, maar elke Spark verstuurt 7 keer het bericht in plaats van 1.75 keer.

RoCEnante wint dus wanneer het wachten de meeste tijd kost, zoals bij kleine berichten, en verliest wanneer het verplaatsen van de gegevens dat doet. Op onze acht Sparks via de switch duurde een all-reduce van 96 KB 56 µs met RoCEnante en 107 µs met NCCL. Bij 768 KB was het 288 µs tegenover 194 µs. Bij ongeveer 400 KB zijn de twee gelijk.

De grootte van de berichten van Ergo volgt uit hoeveel tokens het tegelijk verwerkt. Elk van zijn 64 lagen doet twee all-reduces, van 16 KB en 32 KB per token. **Genereren voor één verzoek** verwerkt zes tokens per stap, het laatste token en vijf voorspellingen, dus de berichten zijn 96 en 192 KB. **Een prompt lezen** verwerkt de hele prompt in één keer, dus een prompt van 1K verstuurt al 16 en 32 MB.

**Hoe RoCEnante is ingeschakeld.** Het artikel van NVIDIA zegt niet hoe u RoCEnante gebruikt, en de standaardversie van vLLM roept haar nog niet aan ([openstaand verzoek](https://github.com/vllm-project/vllm/issues/72483)). Het recipe dat in deze paper wordt gebruikt, levert de koppeling mee: [`roce_comm.py`](https://github.com/Lightfoundry/dgx8-ergo/blob/main/patches/ergo_opt/roce_comm.py) van Lightfoundry/dgx8-ergo, dat bij het starten van vLLM wordt geladen en berichten tot 4 MB aan RoCEnante geeft. De instellingen `ERGO_ROCE_AR=1` (all-reduces) en `ERGO_ROCE_AG=1` (all-gathers) schakelen haar in. Bij alle andere resultaten in deze paper staan beide op 0.

### 4.2. Resultaten met Ergo {#ergo-rocenante}

We herhaalden alle tests via de switch met RoCEnante ingeschakeld, en verder veranderde er niets:

| Via de switch | TTFT, NCCL | TTFT, RoCEnante | Decode, NCCL (tokens/s) | Decode, RoCEnante (tokens/s) |
|---|---|---|---|---|
| 128 tokens | 0.49 s | 0.46 s | 43.6 | 44.3 |
| 1K | 0.86 s | 0.87 s | 28.7 | 30.4 |
| 8K | 4.27 s | 4.27 s | 27.3 | 29.4 |
| 32K | 17.70 s | 17.60 s | 24.8 | 29.1 |
| 2 × 128 tokens | 0.61 s | 0.59 s | 31.3 | 31.0 |
| 4 × 128 tokens | 0.73 s | 0.75 s | 21.6 | 21.8 |
| 8 × 128 tokens | 0.86 s | 0.92 s | 16.4 | 15.0 |
| 4 × 8K | 17.63 s | 17.42 s | 14.7 | 15.4 |

*Medianen, zoals in sectie 3. De ring met NCCL presteert als de switch met NCCL (sectie 3).*

De resultaten volgen de berichtgroottes:

- **Genereren voor één verzoek is sneller.** Een decodestap duurde 80 ms in plaats van 90 ms (medianen), 11% minder, na prompts van elke lengte. De berichten zijn 96 en 192 KB, hoe lang de prompt ook was, en daar is RoCEnante het snelst.
- **Genereren voor meerdere verzoeken is dat niet.** Elk verzoek voegt zes tokens aan een stap toe, dus bij vier verzoeken zijn de berichten 384 en 768 KB, rond het punt waarop de twee gelijk zijn: een stap duurde 159 ms, tegenover 156 ms met NCCL. Bij acht verzoeken zijn ze 768 KB en 1.5 MB, waar NCCL sneller is, en decode was met RoCEnante 9% trager.
- **Het lezen van prompts van 1K tokens en meer verandert niet**, binnen ongeveer 1%. Deze berichten liggen ver boven de grens van 4 MB, dus vervoert NCCL ze in beide runs.

De netwerktellers laten de afweging zelf zien. Terwijl Ergo voor één verzoek genereerde, verstuurde de eerste Spark ongeveer 14 Gb/s met RoCEnante en 7 Gb/s met NCCL: meer gegevens, en minder wachten.

**Heel korte prompts beginnen eerder.** Met één verzoek kwam het eerste token na een prompt van 8 tokens 106 ms eerder (112 tegenover 218 ms) en na 120 tokens 32 ms eerder. Tussen 200 en 256 tokens kwam het 7–10% later, en vanaf 300 tokens liggen de twee binnen 3%:

<p><img src="{{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/images/rocenante-short-prompts.png' | relative_url }}" alt="Tijd tot het eerste token bij prompts van 8 tot 400 tokens, switch met en zonder RoCEnante" width="560"/></p>
<sub><i>Figuur 4: Tijd tot het eerste token per promptlengte, één verzoek, medianen van elf verzoeken.</i></sub>

Het tragere deel volgt de berichtgroottes. Tussen 200 en 256 tokens zijn de berichten na het attentionblok 3 tot 4 MB: het recipe geeft ze nog aan RoCEnante, terwijl NCCL bij die grootte sneller is. Boven 256 tokens passeren ze de grens van 4 MB, en neemt NCCL het over. De winst tot 120 tokens is groter dan de all-reducetijden verklaren: die geven bij 8 tokens een paar milliseconden, tegenover 106 ms gemeten.

### 4.3. De resultaten van NVIDIA {#nvidia-results}

NVIDIA mat een grotere winst. Met Qwen3.8-27B (NVFP4), één verzoek, een prompt van 8K en zonder speculatieve decodering decodeerden acht Sparks via de switch 3.05 keer zo snel als één Spark, op de ring 3.38 keer en via de switch met RoCEnante 4.43 keer. Zonder RoCEnante blijft de ring ook daar niet achter bij de switch, zoals in sectie 3.

De winst is om twee redenen groter dan de 11% van Ergo. Zonder speculatieve decodering verwerkt elke stap één token in plaats van zes, dus zijn de berichten nog kleiner. En een model van 27B rekent er minder tussen, dus nemen de all-reduces een groter deel van elke stap in. Voor de niet-gekwantiseerde versie van zijn model meldt NVIDIA ongeveer 18%.

### 4.4. Conclusie: wanneer RoCEnante verschil maakt {#rocenante-conclusion}

**Met NCCL presteren een ring van acht en een switch gelijk. Met RoCEnante is de switch alleen sneller waar het model kleine berichten verstuurt: bij het genereren voor één verzoek en bij heel korte prompts. Bij meerdere verzoeken of lange prompts levert ze geen winst op.**

Het is een reden om voor een switch te kiezen als het cluster meestal één gebruiker tegelijk bedient en elke token per seconde telt. Voor meerdere gebruikers tegelijk, of voor lange prompts, verandert het niets aan de vergelijking van sectie 3.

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

**Ondersteuning:** NVIDIA raadt voor vier Sparks een ring aan en voor acht een switch. De Cluster Assistant van [NVIDIA Sync](https://docs.nvidia.com/sync/latest/cluster-assistant.html) stelt via een switch tot acht Sparks in, maar in een ring slechts tot vier, dus een ring van acht wordt met de hand geconfigureerd.

---

## 7. Ander werk met ringen van acht {#other-work}

Naast NVIDIA kennen we één project dat modellen op een ring van acht Sparks draait:

- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)** vervangt NCCL door een eigen bibliotheek, die gegevens via de tussenliggende Sparks kan doorgeven. Met een context van 32K meldt het in totaal 74 / 174 / 259 tokens/s bij 1 / 4 / 8 verzoeken met DeepSeek-V4.1-Flash op TP8, en 46 / 94 / 129 met GLM-5.3. Het zusterproject [net-sircl](https://github.com/FujitsuPolycom/net-sircl) behoudt NCCL en voegt een netwerkplug-in toe; op acht Sparks is het getest met collectieve bewerkingen, niet met een model.

Collectives in één uitwisseling, zoals RoCEnante, zijn niet voor altijd aan een switch gebonden. [Hyperflare](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), het opensource-onderzoeksprototype van een inferentieserver van NVIDIA, draait RoCEnante op een fysieke ring door de tussenliggende Sparks de pakketten te laten doorgeven, tot zestien Sparks; de documentatie noemt tot nu toe alleen ringen van vier als getest.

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
| Korte prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark); promptlengtetest van figuur 4: ruwe tokenprompts, elf verzoeken per lengte |
| Systemen | 8× DGX Spark, kernel 6.17.0-1029-nvidia, driver 580.173.02 |

## Bronnen {#resources}

- [TP4-inferentie op vier DGX Sparks zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [Netwerklinksnelheid voor tensorparallelle inferentie op DGX Sparks (200G vs 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [Installatiehandleiding voor een ring van 8 DGX Sparks zonder switch]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [Running Frontier-Class AI Models Across 8 NVIDIA DGX Spark Nodes](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/), NVIDIA, oktober 2026
- [NVIDIA Sync: Cluster Assistant](https://docs.nvidia.com/sync/latest/cluster-assistant.html), ondersteunde topologieën, december 2026
- [Hyperflare: multi-host serving](https://github.com/NVIDIA/hyperflare-inference/blob/main/docs/multi-host.md), NVIDIA, ring- en ketentransport
- [Installatiehandleiding voor een DGX Spark AI-cluster met 8 nodes]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (met switch)
