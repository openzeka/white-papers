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
last_modified_date: 2026-12-18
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
- **Expertparallellisme kan op de ring draaien.** De TP4-paper noemt expertparallellisme over Sparks als reden om een switch te houden. Dat is de vorm die een all-to-all nodig heeft. Binnen één tensorparallelle groep is alleen een all-reduce nodig, en zo draaide Ergo hier (sectie 4).
- **Voor flexibiliteit is een switch nog steeds nodig:** twee modellen op elk vier Sparks, 200 Gb/s-toegang tot opslag, of all-to-all-workloads.

---

## 1. Waarom we geen verschil verwachten {#why-no-difference}

De TP4-paper vond geen netwerkknelpunt in een ring van vier Sparks en liet grotere ringen buiten de tests. De redenering daar (sectie 3) hangt niet af van het aantal Sparks. Bij tensorparallellisme tellen de Sparks hun deelresultaten bij elkaar op in een *all-reduce*. De **ring-all-reduce** van NCCL, de bibliotheek die dit uitvoert, werkt in stappen: in elke stap stuurt elke Spark gegevens naar de volgende Spark en ontvangt hij gegevens van de vorige. Een andere Spark heeft hij nooit nodig.

- **Prefill** verplaatst grote berichten. Daarvoor gebruikt NCCL de ring-all-reduce ook wanneer er een switch is. Elke Spark praat dan al alleen met zijn logische buren, en de switch stuurt elke overdracht slechts naar hen door. Vervangt u de switch door rechtstreekse kabels, dan blijven het aantal bytes, het aantal stappen en de linksnelheid gelijk.
- **Decode** verplaatst enkele kilobytes per stap, ver onder wat beide topologieën aankunnen. Op de ring bereikt elke overdracht de volgende Spark via één kabel, zonder switch ertussen.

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

Vanaf 8K tokens is de TTFT binnen ongeveer 1% gelijk; bij 1K is het verschil 0.04 s. De decodesnelheid verschilt hoogstens 7%, en geen van beide topologieën is steeds sneller. Bij speculatieve decodering hangt de snelheid van een verzoek af van hoeveel voorspelde tokens het model accepteert, en dat verschilt per tekst. De tijd per decodestap, die daar niet van afhangt, geeft hetzelfde beeld: bij de tests met één verzoek gemiddeld 97 ms op de ring en 103 ms via de switch, en bij P4 162 ms en 155 ms.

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

## 4. Wat kan wel en niet zonder switch? {#without-a-switch}

Sectie 10 van de [TP4-paper]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/#still-need-a-switch' | relative_url }}) somt de workloads op die een switch nodig hebben. Die lijst geldt ook voor acht Sparks. Drie punten vragen een aanvulling.

### 4.1. Expertparallellisme: twee vormen {#expert-parallelism}

Volgens de TP4-paper werkt expertparallellisme over Sparks niet op een ring. Toch draait Ergo hier met expertparallellisme. Beide kloppen, want de naam omvat twee werkwijzen. In beide gevallen bevat elke Spark hele experts van een Mixture-of-Experts-model. Het verschil zit in welke tokens een Spark heeft:

- **Elke Spark werkt aan andere tokens** (expertparallellisme met dataparallellisme). Een token moet naar de Sparks die zijn experts bevatten, en de resultaten moeten terug. Dat is een all-to-all tussen elk paar Sparks. Deze vorm bedoelt de TP4-paper, en **die heeft een switch nodig**.
- **Alle Sparks werken aan dezelfde tokens** (expertparallellisme binnen één tensorparallelle groep, dataparallellisme van 1). Elke Spark heeft al elk token, berekent alleen de experts die hij bevat, en de deelresultaten worden in een all-reduce opgeteld. **Deze vorm draait op de ring**, net als elk ander tensorparallellisme.

In vLLM is `--enable-expert-parallel` met `--tensor-parallel-size 8` en zonder dataparallellisme de tweede vorm.

### 4.2. Batch-sharded sampling heeft een switch nodig {#batch-sharded-sampling}

De optie `--enable-batch-sharded-sampling` van vLLM verdeelt de keuze van het volgende token met een all-to-all over de Sparks. Op de ring mislukt het opstarten met `ibv_modify_qp failed with 110 Connection timed out`, gevolgd door `batch_shard.py`. Laat de optie weg; het model draait zonder.

### 4.3. Eén groep van acht {#one-group}

Een ring van acht is niet zonder omkabelen te splitsen in twee ringen van vier. Hij bedient dus **één model op alle acht Sparks**, of kleine modellen op paren buren. Met een switch zijn de groepen een software-instelling. Dat is de belangrijkste praktische reden om voor acht Sparks een switch te kiezen.

---

## 5. Installatie {#setup}

De [Installatiehandleiding voor een ring van 8 DGX Sparks zonder switch]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }}) behandelt elke stap, van de kabels tot een draaiend model. Wilt u een bestaande deployment met switch verplaatsen, volg dan deel III van de TP4-paper. Alleen deze punten verschillen:

- **Kabels en adressen:** acht kabels in één lus, en acht adressen in de volgorde van de bekabeling in de installatieopdracht. Start alle acht Sparks opnieuw op zodra de kabels vastzitten.
- **NCCL-instellingen:** het blok uit sectie 8.1 van de TP4-paper, ongewijzigd. Apparaatnamen kunnen per Spark verschillen. NCCL negeert namen die een Spark niet heeft, dus één recipe kan beide reeksen in `NCCL_IB_HCA` opnemen: `rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1,mlx5_0,mlx5_1,mlx5_2,mlx5_3`.
- **Engineopties:** geen `--enable-batch-sharded-sampling`. Bij het recipe van Lightfoundry/dgx8-ergo moeten ook de eigen RoCE-collectives uit staan (`ERGO_ROCE_AR=0`, `ERGO_ROCE_AG=0`), omdat die een rechtstreeks pad tussen alle Sparks nodig hebben.

Er wordt geen image opnieuw gebouwd en NCCL wordt niet gepatcht.

**Ondersteuning:** NVIDIA ondersteunt rechtstreekse bekabeling voor maximaal vier Sparks; voor vijf of meer schrijft de [clusterhandleiding](https://docs.nvidia.com/sync/latest/cluster-assistant.html) een switch voor. Een ring van acht wordt met de hand geconfigureerd.

---

## 6. Ander werk met ringen van acht {#other-work}

- **[NVIDIA](https://developer.nvidia.com/blog/running-frontier-class-ai-models-across-8-nvidia-dgx-spark-nodes/)** mat in oktober 2026 een ring van acht met Qwen3.8-27B en één verzoek: 3.38× de decodesnelheid van één Spark. Via een switch mat het 3.05×, en 4.43× met RoCEnante, een experimentele bibliotheek voor kleine berichten die een switch nodig heeft. NVIDIA raadt voor acht Sparks een switch aan, om het cluster te kunnen splitsen, all-to-all-workloads te draaien en RoCEnante te gebruiken.
- **[SparkRing](https://github.com/FujitsuPolycom/sparkring)** draait DeepSeek-V4.1-Flash en GLM-5.3 met TP8 op een ring van acht, met een eigen communicatiebibliotheek in plaats van NCCL.

Deze paper voegt daar een vergelijking van ring en switch op dezelfde acht Sparks aan toe, met standaard-NCCL en een model dat alle acht nodig heeft.

---

## 7. Conclusie {#conclusion}

Bij tensorparallellisme hoeft elke Spark alleen zijn buren te bereiken, en dat verandert niet met het aantal Sparks. Acht DGX Sparks in een ring draaien een model met 1.1 biljoen parameters zoals ze dat via een 200 Gb/s-switch doen, zonder betekenisvol verschil in tijd tot het eerste token of decodesnelheid.

**Om één groot model met tensorparallellisme op acht DGX Sparks te draaien, is geen switch nodig.** Plan er wel een als het cluster over meerdere modellen wordt verdeeld, op snelle opslag wordt aangesloten of voor all-to-all-workloads wordt gebruikt.

---

## Bijlage: Reproduceerbaarheid {#reproducibility}

| Onderdeel | Waarde |
|---|---|
| Image | `vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc` |
| vLLM, PyTorch, NCCL | 0.1.dev26190+g7fd7b0f93, 2.14.0, 2.31.2 (zoals geladen) |
| Model | `Amazon-FMR/Ergo`, revisie `6c3135eb`; draftmodel `Amazon-FMR/Ergo-dspark`, revisie `dd6ea892` |
| Recipe | Lightfoundry/dgx8-ergo, commit `4a58daf`, configuratie r22; context van 256K, 12 verzoeken, 8,192 tokens per verwerkingsstap |
| NCCL | Ring: sectie 5; switch: de twee apparaten van poort 1, algoritme gekozen door NCCL; vier kanalen op beide |
| Ringadressen | eugr/spark-vllm-docker `setup-cluster.sh --topology ring`, commit `e8969e2`, MTU 9000 |
| Lange prompts | [netinfermon](https://github.com/openzeka/netinfermon), testprogramma voor linksnelheid, seed 20261013 |
| Korte prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Systemen | 8× DGX Spark, kernel 6.17.0-1029-nvidia, driver 580.173.02 |

## Bronnen {#resources}

- [TP4-inferentie op vier DGX Sparks zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [Netwerklinksnelheid voor tensorparallelle inferentie op DGX Sparks (200G vs 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [Installatiehandleiding voor een ring van 8 DGX Sparks zonder switch]({{ '/papers/dgx-spark-8node-switchless-ring-setup/' | relative_url }})
- [Installatiehandleiding voor een DGX Spark AI-cluster met 8 nodes]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}) (met switch)
