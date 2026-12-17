---
title: "Hoe LLM-inferentie werkt: prestaties meten en schatten"
parent: White Papers
nav_order: 4
lang: nl
page_id: how-llm-inference-works
date: 2026-12-03
card_tag: "Technische gids"
description: >-
  Een technische gids over wat de tijd tot het eerste token en de decodesnelheid bij LLM-inferentie bepaalt,
  mechanisme voor mechanisme opgebouwd tot een experimenteel schattingsmodel dat de metingen van 128 tokens
  uit de LLM Inference Benchmark Explorer doortrekt naar prompts tot 64K tokens, met metingen met lange prompts
  op DGX Spark en een test op modellen waarop het schattingsmodel niet is gefit.
permalink: /papers/how-llm-inference-works/
last_modified_date: 2026-12-16
toc: true
---

> **Publicatiedatum:** december 2026
> **Inhoud van deze paper:** de mechanismen achter de tijd tot het eerste token (TTFT) en de decodesnelheid (TPS), telkens gevolgd door de manier waarop ons schattingsmodel (estimator) ze weergeeft; metingen met lange prompts op DGX Spark; en een test van het schattingsmodel op modellen waarop het niet is gefit. Het schattingsmodel trekt elke rij van de [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}) door van de meting bij 128 tokens naar prompts van één gebruiker van 1K tot 64K tokens.
> **Reikwijdte van deze editie:** DGX Spark is het enige apparaat met metingen bij lange prompts. De schattingen gelden voor één gebruiker, een opgevulde referentieprompt, een antwoord van 256 tokens en een FP8-KV-cache. Schattingen voor DGX B300, RTX PRO 6000 Blackwell en Jetson AGX Thor blijven scenario's totdat die apparaten zijn gemeten.
> **Opmerking:** De metingen zijn uitgevoerd met de opensource [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark). De apparaatcijfers zijn datasheetwaarden. Figuren 1–13 en de regime explorer zijn theoretische illustraties onder de vermelde aannames; figuren 14–19 tonen metingen.

{% include company/block.html name="prepared_by" %}

{% include updates.html %}

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Managementsamenvatting

De [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}) meet meer dan 150 configuraties met één korte workload: nominale prompts van 128 tokens en antwoorden van 128 tokens, bij één gebruiker en bij telkens verdubbelde aantallen gebruikers, tot 64 in de standaardreeks. In productie komen er documenten van 16K tokens, codebases van 32K tokens en agentgeschiedenissen van 64K tokens binnen. Hoe lang duurt het dan voordat een configuratie begint te antwoorden, hoe snel antwoordt ze, en hoeveel daarvan kan een korte benchmark vertellen?

**Het antwoord in één alinea.** Een korte benchmark is een sterk vertrekpunt om de gewone decodesnelheid bij een langere context te schatten, vooral wanneer de benchmark en de deployment dezelfde build van de engine gebruiken. De tijd tot het eerste token is moeilijker te schatten, omdat prefill bij lange prompts afhangt van effectieve rekensnelheden die een korte prompt slecht in beeld brengt. Het schattingsmodel volgt voor verscheidene modellen hoe de TTFT met de promptlengte schaalt, en één extra meting bij 16K tokens maakt het bij langere prompts een stuk nauwkeuriger.

**Hoe we dat weten.** We hebben op DGX Spark in drie stappen gewerkt:

1. **Een eerste meetreeks:** tien configuraties van zes modellen, met prompts tot 74K tokens. Daarop hebben we een schattingsmodel gebouwd, v1.0, dat het gemeten resultaat bij 128 tokens van elke rij behoudt en daar de extra tijd bij optelt die een langere prompt zou moeten kosten.
2. **Een tweede meetreeks:** tien configuraties van negen andere modellen. v1.0 heeft die geschat zonder op een van hen te zijn gefit.
3. **Beide meetreeksen samen** leverden v1.1 op, de versie in de Explorer, met één vergelijking die we hebben aangepast vanwege wat de tweede meetreeks liet zien.

Zo deed v1.0 het op de negen nieuwe modellen. "Binnen ×1.2" betekent dat meting en schatting hoogstens een factor 1.2 van elkaar verschillen, in welke richting ook.

| Schatting voor modellen waarop v1.0 niet is gefit | Vanuit een rij bij 128 tokens uit dezelfde sessie | Vanuit de rij die maanden eerder is gepubliceerd |
| --- | --- | --- |
| Gewone decodesnelheid | 28 van 31 binnen ×1.2 | 16 van 31 |
| Speculatieve decodesnelheid | 11 van 13 | 3 van 13 |
| TTFT, 1K tot 64K tokens | 5 van 44 | 4 van 44 |
| TTFT boven 20K tokens, plus één meting bij 16K | 11 van 14 (0 van 14 zonder) | — |

- **De gewone decodesnelheid laat zich overdragen vanuit een korte benchmark onder dezelfde omstandigheden.** De gemeten rij doet het meeste werk, en haar leeftijd doet ertoe: met de huidige builds van de engines decodeerde het ene model 31% sneller dan zijn gepubliceerde rij en een ander 1.7 keer zo traag.
- **De TTFT is minder voorspelbaar dan de decodesnelheid.** Het schattingsmodel gaf bij vijf van de negen modellen bij benadering weer hoe de TTFT met de promptlengte schaalt, maar verschillen in effectieve prefillprestaties beperkten de nauwkeurigheid van de absolute waarden: bij acht modellen was de schatting meestal te lang, tot vijf keer, en bij één te kort, tot 2.4 keer. Een vaste tijd per prompttoken kwam op een vergelijkbare nauwkeurigheid uit.
- **Eén meting bij 16K tokens is de beste verbetering die we hebben getest.** Ze verlaagde de mediane voorspellingsfout bij langere prompts van ×2.27 naar ×1.10.
- **Speculatieve decodering hangt af van de tekst.** Een correctie die uit andere modellen was gepoold, werkte op opgevulde prompts. Op documenten en code van een model dat buiten de fit was gehouden, deed dezelfde soort correctie, gepoold uit de documenten en code van andere modellen, het slechter dan helemaal geen correctie.

**Wat er in v1.1 is veranderd.** v1.0 schaalde de prefillsnelheid van mixture-of-experts-modellen (MoE) met de hardwarepiek van hun gewichtsformaat, waardoor een FP4-model op DGX Spark vier keer zoveel rekenkracht kreeg als een BF16-model. Over de configuraties die we hebben getest, bleek dat geen betrouwbare benadering. v1.1 gebruikt in plaats daarvan één effectieve snelheid voor alle formaten. Als elk model om de beurt buiten de fit blijft, komt daarmee 50% van de MoE-schattingen van de TTFT binnen ×1.2, in plaats van 23%. Voor dense modellen is dat aandeel 16%.

**Wat de metingen over DGX Spark laten zien** (eerste meetreeks, 1–7 december 2026):

- Vanaf 4K tokens groeide de TTFT ruwweg evenredig met de promptlengte.
- Gewone decode werd nauwelijks trager: bij 32K tokens was de tijd per token hoogstens 16% hoger dan bij 1K.
- Speculatieve decodering maakte één dense model bij 1K tokens 3.08 keer zo snel en vertraagde één MoE-model tot 0.85 keer zijn gewone snelheid.
- Van twee naar vier Sparks werd de TTFT bij 64K tokens 2.05 keer zo snel, en decode slechts 1.55 tot 1.66 keer.

**Wat u ermee doet.** Gebruik de schattingen voor gewone decode met hun bereiken, nadat u hebt nagegaan dat de build van de engine in de rij dezelfde is als die u gaat draaien. Beschouw speculatieve schattingen als ruwer. Gebruik een TTFT-schatting als globale indicatie van de latentie (latency) en van hoe die met de prompt groeit, lees haar samen met haar foutbereik, en meet één prompt van 16K tokens voordat u een deployment erop dimensioneert. Het schattingsmodel dekt één gebruiker: het voorspelt geen gelijktijdigheid (concurrency) bij lange prompts, en de capaciteitskolommen van de Explorer zijn een afzonderlijke dimensioneringsberekening.

**Waar u wat leest.** Deel I verklaart de mechanismen en bouwt er term voor term het schattingsmodel uit op. Deel II doet verslag van de metingen en de tests. Deel III past de bevindingen toe. Wie alleen de resultaten wil, kan bij [sectie 10](#second-batch-test) beginnen; wie alleen de methode wil, bij [sectie 7](#estimator).

---

## 1. De vraag en de reikwijdte {#introduction}

Elke rij van de Explorer is met hetzelfde protocol gemeten: nominale prompts van 128 tokens en antwoorden van 128 tokens, bij één gebruiker en bij telkens verdubbelde aantallen gelijktijdige gebruikers, tot 64 in de standaardreeks. Voor dat protocol is gekozen omdat het kort en herhaalbaar genoeg is om op elke combinatie van model, apparaat, gewichtsformaat, engine, parallellisme en speculatieve decodering te draaien. Het is niet gekozen om lange prompts te voorspellen.

Een volledige reeks promptlengtes voor elke configuratie is niet haalbaar. Elke rij bevat echter al de werkelijke aanlooptijd van de configuratie en haar werkelijke tijd per token, met de engine, de kernels, de kwantisatie (quantisation) en de parallelle indeling inbegrepen. Deze studie onderzoekt hoe ver die twee getallen reiken: wat een benchmark van 128 tokens zegt over een contract van 16K tokens of een agentgeschiedenis van 64K tokens, wat hij niet kan zeggen, en wat de goedkoopste aanvullende meting zou zijn.

### 1.1. Drie producten {#three-products}

| Product | Waarvoor het dient | Waarop het berust |
| --- | --- | --- |
| De metingen van de Explorer | Hoe snel een configuratie korte prompts beantwoordt, vanaf één gebruiker en meer | Meting |
| Het schattingsmodel voor lange prompts (sectie 7) | TTFT en decodesnelheid voor één gebruiker van een gemeten rij bij prompts van 1K tot 64K tokens | De eigen meting van de rij, de modelgeometrie, datasheets en efficiënties die op DGX Spark zijn gefit; getest op nieuwe modellen (sectie 10) |
| De regime explorer (sectie 12.3) | Zien welke kostenpost domineert wanneer apparaat, model, gebruikers en context veranderen | Datasheets, afgeronde modelarchetypen en vermelde aannames; theoretisch |

De laatste twee zijn verschillende berekeningen. Het schattingsmodel gaat uit van een gemeten rij; de regime explorer gaat uit van een archetype en heeft geen gemeten rij om van uit te gaan.

### 1.2. Reikwijdte van deze editie {#scope}

- **Apparaat.** DGX Spark is gekalibreerd en getest. Schattingen voor B300, RTX PRO 6000 en Thor combineren de eigen rijen bij 128 tokens en datasheetwaarden van die apparaten met efficiënties die van DGX Spark zijn overgenomen.
- **Workload.** Eén gebruiker, een opgevulde prompt die is opgebouwd uit de eigen vragen van de benchmark, een antwoord van 256 tokens en een FP8-KV-cache. Technische documenten en code komen alleen voor waar een configuratie ermee is gemeten.
- **Modellen.** 20 configuraties van 15 modellen, waarvan vier dense: een eerste meetreeks van tien configuraties van zes modellen, en een tweede van tien configuraties van negen andere.
- **Niet behandeld.** Lange prompts met veel gebruikers, en capaciteit bij lange context.

### 1.3. Hoe u het bewijs leest {#evidence-status}

Elke grootheid hoort bij een van vijf soorten, en de tekst zegt overal waar het ertoe doet welke:

- **Gemeten:** een tijd of tellerwaarde die onder benoemde omstandigheden is waargenomen.
- **Afgeleid:** rekenwerk op metingen, modelbestanden of datasheets.
- **Gefit:** een effectieve coëfficiënt, gekalibreerd op de metingen op DGX Spark. Hij hoort bij het model waarin hij is gefit en is geen hardwarebenutting die een profiler heeft uitgelezen.
- **Aangenomen:** een invoer of vereenvoudiging zonder fit.
- **Geschat:** een uitvoer van het schattingsmodel of de regime explorer.

Scores komen uit drie soorten controle. Een **leave-one-out**-score haalt één model met alles wat erop is gemeten uit de fit, fit opnieuw op de andere en schat het weggelaten model; de **lengtetest** doet hetzelfde met lange prompts. Een score op de **tweede meetreeks** past v1.0 toe op modellen die helemaal niet in zijn data zaten.

### 1.4. De belangrijkste bevindingen in één oogopslag {#at-a-glance}

| Bevinding | Bewijs | Sectie |
| --- | --- | --- |
| **Op negen modellen waarop v1.0 niet is gefit, vanuit een referentiemeting (anchor) uit dezelfde sessie:** gewone decode 28 van 31 binnen ×1.2, speculatief 11 van 13, TTFT 5 van 44 | tweede meetreeks, v1.0 | 10.2 |
| **Hetzelfde vanuit de gepubliceerde rijen:** 16 van 31, 3 van 13, 4 van 44 | tweede meetreeks, v1.0 | 10.2 |
| Eén gemeten TTFT bij 16K tokens per configuratie: 11 van 14 langere cellen binnen ×1.2, tegen geen enkele zonder | tweede meetreeks, v1.0 | 10.6 |
| Een vaste tijd per prompttoken haalt een TTFT-nauwkeurigheid die vergelijkbaar is met die van het schattingsmodel (14% en 11% binnen ×1.2) | tweede meetreeks, v1.0 | 10.5 |
| De MoE-prefillsnelheid schalen met de piek van het gewichtsformaat bleek over de geteste configuraties geen betrouwbare benadering; met één effectieve snelheid komt 50% van de MoE-schattingen van de TTFT binnen ×1.2, tegen 23% | leave-one-out, beide meetreeksen | 11.2 |
| v1.1 op modellen die buiten de fit zijn gehouden: gewone decode 100% binnen ×1.2, speculatief 78%, TTFT 50% bij MoE- en 16% bij dense modellen | leave-one-out, beide meetreeksen | 11.3 |
| De TTFT groeit vanaf 4K tokens ruwweg evenredig met de promptlengte; de TTFT bij 128 tokens is 9–29% van de TTFT bij 4K en 0.4–1.8% van die bij 64K | gemeten, 8 configuraties, waarvan 6 bij 64K | 9.1 |
| De tijd per token bij gewone decode ligt bij 32K tokens hoogstens 16% hoger dan bij 1K, en bij twee modellen binnen ongeveer 1% | gemeten, 9 configuraties | 9.2 |
| De speculatieve versnelling bij 1K loopt uiteen van 3.08× (dense) tot 0.85× (MoE, twee Sparks) | gemeten, 5 configuraties | 9.3 |
| Van twee naar vier Sparks wordt de TTFT bij 64K tokens 2.05× sneller en decode 1.55–1.66× | gemeten, één model | 9.4 |
| Een gepoolde speculatieve correctie op documenten en code: 8% binnen ×1.2, tegen 27% zonder correctie | leave-one-out, eerste meetreeks | 9.7 |

### 1.5. Opbouw van de paper

**Deel I (secties 2–7)** gaat van mechanismen naar een model. Elke sectie verklaart een mechanisme, laat zien wat de benchmark ervan prijsgeeft, en zegt in een groen kader, **In het schattingsmodel**, welke term het weergeeft en wat die term weglaat. Sectie 6 behandelt geheugen en gelijktijdigheid, die het schattingsmodel niet modelleert. Sectie 7 voegt de termen samen.

**Deel II (secties 8–11)** is het bewijs: hoe de metingen zijn gedaan, wat ze laten zien, hoe de eerste versie scoorde op haar eigen data en op nieuwe modellen, en wat er veranderde toen beide meetreeksen samen werden gefit.

**Deel III (secties 12–14)** past de bevindingen toe: een werkwijze om een deployment te doordenken, het bewijs achter elk apparaat, en de conclusie.

**De bijlagen** bevatten de cachegrootte van de belangrijkste modelfamilies (A), de metingen met lange prompts uit de eerste meetreeks (B), elk gescoord punt (C), de vergelijkingen per laag (D), het overzicht van ontwerpkeuzes (E), hoe de schattingen in de Explorer verschijnen (F) en een woordenlijst (G).

---

## Deel I — Van mechanismen naar een prestatiemodel {#part-mechanisms}

---

## 2. De meting en de referentiemeting {#two-numbers}

> **Mechanisme.** Een verzoek kent twee fasen. **Prefill** verwerkt de hele prompt en produceert normaal gesproken het eerste output-token. **Decode** produceert daarna de overige tokens, stap na stap. De TTFT omvat de wachttijd in de wachtrij, de afhandeling van het verzoek en prefill, het eerste token inbegrepen. Voor een antwoord van n tokens is de gemiddelde tijd tussen tokens (inter-token latency) ITL = (tijd van het laatste token − tijd van het eerste) ÷ (n − 1), duurt het hele antwoord TTFT + (n − 1) × ITL, en is de decodesnelheid TPS = 1 ÷ ITL. Bij speculatieve decodering kan één stap meerdere tokens opleveren, zodat een stap en een token dan niet hetzelfde zijn. Het onderscheid tussen de fasen volgt [Sarathi-Serve, OSDI 2024](https://www.usenix.org/conference/osdi24/presentation/agrawal).

<p><img src="{{ '/papers/how-llm-inference-works/images/request-timeline.svg' | relative_url }}" alt="Tijdlijn van een kort en een lang verzoek: een plek in de wachtrij, een prefillblok waarvan de lengte met de prompt groeit en dat de TTFT bepaalt, daarna een rij gelijke decodestappen van elk één token, iets breder bij de lange prompt" width="860"/></p>
<sub><i>Figuur 1. Eén verzoek, met een korte en een lange prompt. Illustratief.</i></sub>

### 2.1. Wat de TPS in de Explorer is

In de Explorer is **TPS de decodesnelheid**: hoe snel het antwoord binnenstroomt zodra het is begonnen, zonder de TTFT. Een rij die bij één gebruiker 72.8 tok/s aangeeft (MiniMax-M2.5 op een DGX B300), heeft een gemeten ITL van 13.74 ms, en 1 ÷ 0.01374 s = 72.8. Elk cijfer wordt berekend uit het gemiddelde over de verzoeken van een cel: de TTFT is het gemiddelde van hun TTFT's, en de TPS is 1 ÷ het gemiddelde van hun ITL's.

Andere bronnen publiceren twee verschillende soorten snelheid, en alleen de eerste is met de Explorer te vergelijken:

- **Alleen decode:** de 1/TPOT (time per output token) van vLLM, de "output token throughput per user" van AIPerf en de "interactivity" van InferenceX.
- **End-to-end, inclusief de TTFT:** de "E2E output token throughput" van AIPerf, de "E2E normalised interactivity" van InferenceX en de [API-"output speed" van Artificial Analysis](https://artificialanalysis.ai/methodology#definitions).

### 2.2. Wat een 128/128-rij meet

De LLM Benchmark Tool werkt met een **gesloten lus**: C gebruikers die elk een nieuw verzoek sturen zodra het vorige klaar is. De tool verdubbelt het aantal gebruikers vanaf één, tot 64 in de standaardreeks (sommige rijen stoppen eerder, een paar gaan door tot 256), voert op elk niveau tien rondes uit met korte prompts over verschillende onderwerpen, en de Explorer toont de gemiddelden. Drie eigenschappen spelen verderop een rol:

- **De 128 tokens zijn nominaal.** Toen we het protocol op DGX Spark herhaalden, telde de engine 61–74 prompttokens in de eerste meetreeks en 86–140 in de tweede, waarvan de versie van de tool een unieke tag toevoegt (secties 8.5 en 8.6).
- **Verzoeken starten tegelijk.** Elk niveau start zijn gebruikers op hetzelfde moment, en elke gebruiker stuurt zijn volgende verzoek zodra het vorige klaar is. Gelijke verzoeken die tegelijk worden gestart, doorlopen prefill en decode meestal in de pas, wat echt verkeer niet doet.
- **Sommige prompts treffen de prefix-cache.** De opwarmprompts van de tool maken deel uit van de gemeten set, zodat sommige prompts van één gebruiker deels uit de cache worden bediend. Hoeveel, hangt af van de engine en haar instellingen.

Een rij legt dus het werkelijke werkpunt van een configuratie vast bij één korte lengte. Ze kan niet zeggen aan welke kostenpost de tijd is besteed, of hoe elke kostenpost verandert met lengte, inhoud of belasting. Zelfs onder een eenvoudig model, `time(N) = a + b × N + c × N²`, kan één waarde bij N = 128 a, b en c niet van elkaar scheiden: veel combinaties passen erbij en lopen bij 64K vervolgens uiteen.

### 2.3. Antwoordlengte en het middelpunt

Een langer antwoord verandert decode, niet de TTFT. Elk gegenereerd token komt bij de context, dus latere tokens lezen een iets grotere cache dan vroege. Omdat de kosten van het lezen van de cache lineair met de grootte ervan stijgen, is het gemiddelde over een antwoord gelijk aan de kosten in het midden. Met een prompt van 16,384 tokens en een antwoord van 256 tokens groeit de context van 16,384 naar 16,640 tokens, en één stap berekend bij 16,512 tokens staat voor allemaal. Volgens dezelfde regel ligt de 128/128-rij op 128 + 64 = 192 tokens context.

Het antwoord van 256 tokens is een aanname van elke schatting, gekozen in overeenstemming met de gemeten cellen met lange prompts. Over snelheid die over duizenden gegenereerde tokens wordt volgehouden, zeggen de schattingen niets.

### 2.4. Het principe van de referentiemeting {#anchor}

> **In het schattingsmodel.** Een schatting begint bij de **gemeten** waarde bij 128 tokens van de rij, de **referentiemeting**, en telt daar alleen de **verandering** bij op die een gemodelleerde kostenpost tussen 128 tokens en de doellengte veroorzaakt:
>
> `TTFT(N) = TTFT_128 + [ prefill_time(N) − prefill_time(128) ]`
>
> `ITL(N)  = ITL_128 + [ cache_read_time(N + 128) − cache_read_time(192) ]`
>
> Wat tussen de twee lengtes gelijk blijft, valt tegen elkaar weg en gaat mee zoals het is gemeten: de overhead van de engine, het starten van kernels, scheduling, het lezen van de gewichten bij een korte prompt, de netwerkkosten van elke stap.
{: .oz-est }

<p><img src="{{ '/papers/how-llm-inference-works/images/anchor-estimate.svg' | relative_url }}" alt="TTFT tegen promptlengte, logaritmische assen: de fysica alleen, op basis van datasheetwaarden en gefitte efficiënties, begint onder de gemeten referentiemeting bij 128 tokens; de schatting begint bij de referentiemeting en telt de verandering op die de fysica voorspelt, zodat de vaste kosten worden meegenomen zoals gemeten en de curves bij lange prompts naar elkaar toe lopen; een gearceerd foutbereik omgeeft de schatting" width="820"/></p>
<sub><i>Figuur 2. Een schatting behoudt de gemeten referentiemeting en telt er een gemodelleerde verandering bij op. De overeenstemming bij 128 tokens geldt per constructie. Illustratief.</i></sub>

Het principe heeft een prijs, en die komt in de hele paper terug:

- **Wat in het model ontbreekt, ontbreekt ook in de schatting.** Een kostenpost die met de lengte groeit maar geen term heeft, valt niet tegen de referentiemeting weg.
- **De referentiemeting brengt haar eigen omstandigheden mee.** Haar build van de engine, haar recipe en haar cache-hits werken door in elke schatting die van haar uitgaat. Op modellen buiten de fit vielen 28 van 31 schattingen voor gewone decode binnen ×1.2 vanuit een referentiemeting uit dezelfde sessie, en 16 van 31 vanuit de gepubliceerde rij (sectie 10.2).
- **Het gewicht van de referentiemeting verschilt tussen de twee getallen.** Bij 64K tokens is de referentiemeting 0.4–1.8% van de TTFT, zodat de gemodelleerde toename bijna de hele schatting is. Bij gewone decode is de referentiemeting bijna de hele schatting. Daarom is dezelfde methode voor het ene getal nauwkeuriger dan voor het andere.

De rest van deel I werkt de twee termen tussen haken uit: sectie 4 de toename bij prefill, sectie 5 die bij decode.

---

## 3. Bytes of rekenwerk: de roofline {#roofline}

> **Mechanisme.** Het [rooflinemodel (Williams, Waterman en Patterson, 2009)](https://doi.org/10.1145/1498765.1498785) begrenst hoe snel een bewerking kan lopen door het laagste van twee plafonds: het rekenwerk dat een apparaat aankan, en de bytes die zijn geheugen kan aanvoeren.
>
> `reachable FLOP/s = min( peak FLOP/s , FLOPs per byte × memory bandwidth )`
>
> De twee plafonds komen samen in het **ridge point**, piek-FLOP/s ÷ bandbreedte. Een bewerking met weinig FLOPs per byte ligt onder het ridge point en wacht op het geheugen; een bewerking met veel FLOPs per byte ligt erboven en wacht op het rekenwerk. De grens is een plafond, geen voorspelling: launch-overhead, kernels en communicatie kunnen een bewerking er ruim onder houden. [Pope et al.](https://arxiv.org/abs/2211.05102) en [Yuan et al.](https://arxiv.org/abs/2402.16363) passen deze redenering toe op LLM-inferentie.

<p><img src="{{ '/papers/how-llm-inference-works/images/roofline-ridge.svg' | relative_url }}" alt="Roofline op logaritmische assen: de behaalde FLOP/s stijgen met de rekenintensiteit langs de bandbreedtehelling tot het ridge point en blijven daarna vlak op de rekenpiek. Decode bij 1, 8 en 64 gebruikers ligt op het hellende deel; een prefill-chunk van duizenden tokens ligt op het vlakke deel. Een tweede apparaat met dezelfde bandbreedte en twee keer zoveel rekenkracht heeft zijn ridge point twee keer zo ver naar rechts" width="820"/></p>
<sub><i>Figuur 3. De roofline. Illustratief.</i></sub>

### 3.1. De vier apparaten volgens de datasheet {#devices-datasheet}

| | DGX B300 (per GPU) | RTX PRO 6000 Blackwell | DGX Spark (GB10) | Jetson AGX Thor (T5000) |
| --- | --- | --- | --- | --- |
| Geheugen | 288 GB HBM3e | 96 GB GDDR7 | 128 GB unified LPDDR5X | 128 GB unified LPDDR5X |
| Bandbreedte | 8 TB/s | 1.79 TB/s | 273 GB/s | 273 GB/s |
| Dense rekenkracht, BF16 / FP8 / FP4 | 2.25 / 4.5 / 13.5 PFLOPS | 0.5 / 1.0 / 2.0 PFLOPS | 0.125 / 0.25 / 0.5 PFLOPS | 0.26 / 0.52 / 1.04 PFLOPS |
| Ridge point, FP8 (FLOPs per byte) | ~560 | ~560 | ~920 | ~1,900 |
| Tijd om het hele geheugen één keer te lezen | 36 ms | 54 ms | 469 ms | 469 ms |
| Verbinding tussen apparaten | NVLink 5, 900 GB/s per richting | PCIe Gen5 x16, ~64 GB/s | ConnectX-7, 200 Gb/s | — |

**Bronnen en omrekeningen.**

- **DGX B300.** De [datasheet](https://dam-cdn.nvd.orangelogic.com/AssetLink/625w0j7hnw6f07ui7fo63211mti2v08o.pdf) geeft 108 PFLOPS dense FP4 voor acht GPU's. Geheugen en bandbreedte per GPU zijn ontleend aan NVIDIA's [gebruikershandleiding](https://docs.nvidia.com/dgx/dgxb300-user-guide/introduction-to-dgxb300.html) en [HGX-referentiearchitectuur](https://docs.nvidia.com/reference-architectures/hgx-ai-factory/components); het totaal van 2.1 TB in de productdatasheet ligt lager dan hun 2.3 TB.
- **DGX Spark.** NVIDIA [geeft](https://docs.nvidia.com/dgx/dgx-spark/hardware.html) 1 PFLOP FP4 met sparsity op. De dense waarde is de helft daarvan, en elk breder formaat halveert die opnieuw. Een opensource-microbenchmark heeft [het volledige sparse cijfer gehaald](https://forums.developer.nvidia.com/t/gb10-really-does-hit-1-pflop-nvfp4-2-4-sparse-measured-with-an-open-source-tool-to-reproduce-it/373618).
- **RTX PRO 6000 en Jetson Thor.** De productpagina's van NVIDIA voor de [RTX PRO 6000](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000/) en [Jetson Thor](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-thor/); voor Thor de dense 1,035 TFLOPS in FP4 van de T5000-module.

De pieken per formaat die uit een opgegeven sparse FP4-cijfer zijn afgeleid, zijn invoer voor het model, geen afzonderlijke metingen van elk formaat.

**Geen enkele verhouding beschrijft twee apparaten.** Elke verhouding hieronder is berekend uit de afgeronde datasheetwaarden; geen enkele is een gemeten versnelling van een applicatie:

| Vergelijking | Verhouding | Wat het betekent |
| --- | --- | --- |
| Bandbreedte B300 / Spark | 29.3× | Het voordeel bij hetzelfde bandbreedtegebonden verkeer; vaste kosten verkleinen het |
| Bandbreedte RTX PRO 6000 / Spark | 6.6× | Sneller lezen als de workload in 96 GB past |
| Rekenkracht Thor / Spark, zelfde formaat | ongeveer 2.1×, bij 1× de bandbreedte | Prefill kan winnen terwijl decode dat niet hoeft te doen |
| Rekenkracht B300 / RTX PRO 6000 | 4.5× in BF16 en FP8, 6.75× in FP4 | De verhouding hangt af van het getalformaat |
| Geheugencapaciteit B300 / Spark | 2.25× | Wat er past, verschilt veel minder dan hoe snel het wordt gelezen |
| B300-NVLink / Spark-Ethernet, één richting | 36× (900 / 25 GB/s) | De latentie van collectieve bewerkingen en de topologie blijven van belang |

### 3.2. Decode ligt onder het ridge point

Decode vermenigvuldigt per gebruiker één nieuw token met elk gewicht dat het gebruikt. Met FP8-gewichten levert elke byte 2 FLOPs per gebruiker, dus de intensiteit van een dense laag is ongeveer **2 × gebruikers** FLOPs per byte. Om het FP8-ridge point van een B300 te halen, zijn ongeveer 280 gebruikers in één stap nodig; voor dat van een Spark ongeveer 460. Decode met kleine batches wacht dus op het geheugen.

Onder het ridge point betekent niet altijd begrensd door de bandbreedte. MiniMax-M2.5 op twee B300-GPU's met één gebruiker zou zijn actieve gewichten bij datasheetbandbreedte in ongeveer 0.7 ms lezen, tegenover een stap van 13.7 ms. De rest is overhead, kernels en 124 uitwisselingen tussen de twee GPU's (secties 4.7 en 5.4).

### 3.3. Prefill komt erboven

Prefill stuurt een hele chunk tokens door elk gewicht, dus de intensiteit is ongeveer 2 × tokens in de chunk ÷ bytes per gewicht. Bij dense lagen ligt een chunk van ongeveer tweeduizend tokens op elk apparaat uit sectie 3.1 voorbij het ridge point en wacht hij op het rekenwerk. Een expertlaag ziet alleen de tokens die naar elke expert worden gerouteerd, en komt er dus veel later overheen (sectie 4.4).

Dat is de structurele reden waarom de twee getallen zich zo verschillend gedragen. Een rij bij 128 tokens van een configuratie op DGX Spark meet vooral geheugenlezingen en vaste kosten. Daaruit bestaat decode bij elke lengte, en een lange prefill niet.

### 3.4. Van plafonds naar effectieve snelheden {#software-maturity}

> **In het schattingsmodel.** Elk plafond is een datasheetwaarde vermenigvuldigd met een **effectief aandeel**, genoteerd als e:
>
> `rate of matrix multiplies = TP × peak(weight format) × e_dense     (dense models)`
>
> `rate of matrix multiplies = TP × peak(BF16) × e_moe               (MoE models, any format)`
>
> `rate of attention = TP × peak(BF16) × e_attn`
>
> `rate of cache reads = bandwidth × e_kv`
>
> TP is het aantal apparaten waarover het model is verdeeld (sectie 4.7), en peak(format) de datasheetwaarde in FLOP/s voor dat getalformaat. e_dense heeft twee waarden: e_dense4 voor FP4-gewichten en e_dense8 voor alle andere. De aandelen zijn op DGX Spark gefit en worden ongewijzigd voor de andere apparaten gebruikt. Dense INT4- en AWQ-gewichten worden tegen de BF16-piek gerekend, omdat hun kernels in 16 bits vermenigvuldigen. MoE-modellen worden er in elk formaat tegen gerekend, omdat de piek van het formaat in onze metingen hun effectieve snelheid niet voorspelde (sectie 11.2).
{: .oz-est }

Een aandeel als e_dense is een eigenschap van de software, de kernels, de vormen van het model en de manier van tellen samen, niet van de hardware alleen. Een sneller resultaat van een gespecialiseerde engine of een trager resultaat van een algemene engine scheidt op zichzelf niet wat de hardware kan van hoe volwassen de software is. Zo rapporteren NVIDIA's [resultaten van TensorRT Edge-LLM](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html) prefilltijden van componenten, en dat zijn geen TTFT's bij serving.

We houden voor elk apparaat de datasheetwaarden aan, in plaats van een apparaat lager in te schatten omdat zijn engine nog niet volwassen is. Een schatting voor Thor of B300 betekent dus: deze hardware, op de efficiëntie die de builds op DGX Spark haalden. Of dat haalbaar is, is een empirische vraag, en daarom zijn die schattingen scenario's.

---
## 4. Prefill: wat een langere prompt toevoegt aan de TTFT {#prefill}

Prefill stuurt de hele prompt door het model voordat het eerste token kan verschijnen. Deze sectie behandelt de kosten één voor één, geeft per kostenpost de term die het schattingsmodel gebruikt, en eindigt met de som.

### 4.1. Drie referentieregimes

> **Mechanisme.** Voor een model met volledige attention doorloopt de TTFT, uitgezet tegen de promptlengte, drie regimes, elk met de leidende term van één soort werk:
>
> 1. **Vlak:** vaste overhead plus één keer de gewichten lezen, wat evenveel kost voor één token als voor een paar honderd.
> 2. **Lineair:** de matrixvermenigvuldigingen, `2 × active_params` FLOPs per prompttoken. Een twee keer zo lange prompt verdubbelt deze term.
> 3. **Kwadratisch:** volledige attention, `2 × attn_width × N²` FLOPs, waarbij attn_width gelijk is aan attention-lagen × query-heads × headbreedte. Een twee keer zo lange prompt verviervoudigt deze term.
>
> Sliding-window-, lineaire en sparse attention nemen het grootste deel van het derde regime weg.

<p><img src="{{ '/papers/how-llm-inference-works/images/ttft-three-regions.svg' | relative_url }}" alt="TTFT tegen promptlengte op logaritmische assen: vlak bij korte prompts, waar de TTFT bij 128 tokens ligt, daarna stijgend met helling 1 zodra de projectietijd groter wordt dan één keer de gewichten lezen, bij ongeveer 600 tokens; volledige attention buigt naar helling 2 af nadat attention gelijk wordt aan de projectietijd, bij ongeveer 24,000 tokens, terwijl window- en sparse ontwerpen dicht bij de lijn van de projecties blijven zodra hun window of selectie vol is" width="820"/></p>
<sub><i>Figuur 4. TTFT tegen promptlengte. Illustratief.</i></sub>

**Telconventie.** Eén vermenigvuldig-en-optelbewerking telt als twee FLOPs, zoals in [Kaplan et al., 2020](https://arxiv.org/abs/2001.08361) en [Hoffmann et al., 2022](https://arxiv.org/abs/2203.15556). **active_params** zijn de projectieparameters waarmee één token wordt vermenigvuldigd: allemaal in een dense model, de gekozen experts plus de gedeelde projecties in een mixture-of-experts-model (MoE). Het opzoeken van een embedding is geen vermenigvuldiging en telt niet mee. De telling voor attention omvat de query–key- en de kans–value-producten en laat softmax en normalisaties weg. [FlashAttention](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html) beperkt het geheugenverkeer van attention, maar het kwadratische rekenwerk blijft.

### 4.2. Waar de regimes elkaar raken

**Van vlak naar lineair.** Het rekenwerk haalt één keer de gewichten lezen in bij `bytes_per_weight × peak_flops ÷ (2 × bandwidth)` tokens. Met de datasheetwaarden uit sectie 3.1 geeft dat voor een dense model:

| | DGX B300 | RTX PRO 6000 | DGX Spark | Jetson Thor |
| --- | --- | --- | --- | --- |
| Rekenwerk gelijk aan één keer de gewichten lezen (FP8 tot FP4) | 280–475 tokens | 280–315 | 460–515 | 950–1,070 |

FP8-gewichten nemen één byte in; NVFP4 neemt 0.5625 bytes (vier bits plus één schaalfactor van 8 bits per 16 waarden) en MXFP4 0.53125 (één schaalfactor per 32 waarden). Een dense prompt van meer dan ongeveer duizend tokens ligt op elk apparaat voorbij dit punt. In de expertlagen van een mixture-of-experts-model (MoE) komt het omslagpunt ongeveer een factor n_experts ÷ experts_per_token later, omdat elke expert maar het deel experts_per_token ÷ n_experts van de prompt ziet (sectie 4.4). Met 256 experts, 8 per token en FP8-gewichten is dat 32 keer later: bij ongeveer 9K tokens in één chunk op een B300 en 15K op een Spark, voor alleen die lagen. Met de chunks van 8,192 tokens van de schattingen bereiken de expertlagen van een Spark het niet.

**Van lineair naar kwadratisch.** Geteld in FLOPs haalt attention de matrixvermenigvuldigingen in bij ongeveer `active_params ÷ attn_width` tokens: rond 100K voor een dense model van 70B, maar ongeveer 26K voor een MoE-model met 10B actieve parameters en brede volledige attention. In tijd hangt het tweede omslagpunt af van de snelheden die elk soort werk haalt. In de versie van het schattingsmodel in de Explorer draait attention op een Spark op ongeveer 120 TFLOP/s en draaien de MoE-matrixvermenigvuldigingen op 30, zodat het tweede omslagpunt van een MoE-model op de klok bij een ongeveer vier keer zo lange prompt ligt als de FLOP-telling doet vermoeden.

### 4.3. Wat een TTFT bij 128 tokens bevat

Een prompt van 128 tokens ligt in het vlakke regime, dus zijn TTFT is een aanlooptijd en geen prefillsnelheid. De tabel zet gemeten TTFT's naast de tijd die één keer de checkpoint lezen bij datasheetbandbreedte zou kosten:

| Explorer-rij | Apparaat | Checkpoint per apparaat | Eén keer lezen | Gemeten TTFT, 128 tokens |
| --- | --- | --- | --- | --- |
| gpt-oss-120b MXFP4 | 1× DGX Spark | 65.2 GB | 239 ms | 220 ms |
| Qwen3-Coder-30B NVFP4 | 1× DGX Spark | 18.1 GB | 66 ms | 66 ms |
| Qwen3.6-35B-A3B FP8 | 1× DGX Spark | 37.5 GB | 137 ms | 115 ms |
| DeepSeek-V4-Flash NVFP4, TP2 | 2× DGX Spark | 83.5 GB | 306 ms | 308 ms |
| MiniMax-M2.7 NVFP4, TP2 | 2× DGX Spark | 70.0 GB | 256 ms | 289 ms |
| GLM-5.3-Flash NVFP4, TP2 | 2× DGX Spark | 97.4 GB | 357 ms | 395 ms |
| Qwen3.6-27B FP8 (dense) | 1× DGX Spark | 30.9 GB | 113 ms | 271 ms |
| Qwen3.6-35B-A3B BF16 | DGX B300 | 71.9 GB | 9 ms | 54 ms |
| Kimi-K3 MXFP4, TP8 | DGX B300 | 195 GB | 24 ms | 67 ms |

- **MoE op Spark: ongeveer één keer de checkpoint lezen.** De totalen komen binnen ruwweg 20% overeen. Bij uniforme routering raken 128 tokens bijna elke expert, dus één volledige lezing is een aannemelijke verklaring, al bewijzen overeenkomende totalen dat niet.
- **Dense op Spark: langer dan de leestijd,** omdat het rekenwerk erbij komt.
- **B300: het lezen is een klein deel van de TTFT.** Overhead, communicatie en rekenwerk vormen de rest.
- **Een paar rijen blijven onder de leestijd.** Prompts uit de cache, of delen van de checkpoint die een tekstprompt nooit leest, zoals een vision tower, kunnen dat verklaren.

Volgens het gefitte model is rekenwerk op onze Spark-configuraties maar 10–30% van de TTFT bij 128 tokens (sectie 9.9). Een rij die 20% sneller start dan een andere, zegt dus weinig over welke van de twee een lange prompt sneller verwerkt.

### 4.4. Projecties: dense lagen en experts {#moe}

> **Mechanisme.** Een dense laag vermenigvuldigt elk prompttoken in één grote matrixvermenigvuldiging met al haar gewichten. Een MoE-laag stuurt elk token naar een paar van haar experts, zodat een lange prompt uiteenvalt in veel kleine vermenigvuldigingen: elke expert krijgt er ongeveer tokens × experts_per_token ÷ n_experts. Welke experts een stap überhaupt moet lezen, is de **vereniging** (union) van de keuzes van zijn tokens. Bij uniforme routering, onafhankelijk tussen tokens, is de verwachte vereniging
>
> `experts_used(n) = n_experts × (1 − (1 − experts_per_token ÷ n_experts)^n)`
>
> Met 256 experts en 8 per token raakt 1 token 3% van de laag, raken 8 tokens 22% en 64 tokens 87%. Een prefill-chunk van duizenden tokens raakt in wezen de hele laag.

<p><img src="{{ '/papers/how-llm-inference-works/images/expert-union.svg' | relative_url }}" alt="Verwacht aandeel van de geraakte experts tegen het aantal posities dat samen wordt verwerkt, voor drie expertindelingen: stijgend van een paar procent bij één positie tot 100% bij een paar honderd, S-vormig op de logaritmische as; bij 256 experts met 8 per token raakt 1 positie 3%, raken 8 posities 22%, 32 posities 64% en 64 posities 87%; dense projectiegewichten zijn altijd 100%" width="820"/></p>
<sub><i>Figuur 5. Aandeel van de experts dat een stap raakt, bij uniforme routering. Berekend met de formule hierboven.</i></sub>

In woorden: experts_per_token ÷ n_experts is de kans dat één token een bepaalde expert kiest; één min die kans, tot de macht n, is de kans dat geen van n tokens dat doet. De formule telt verschillende experts onder die aannames over de routering. Ze is geen meting van fysieke lezingen. Ongelijke routering verlaagt de verwachte vereniging, en gecorreleerde tokens veranderen haar verder; [MoESD](https://arxiv.org/abs/2505.19645) en [XShare](https://arxiv.org/abs/2602.07265) onderzoeken beide effecten.

> **In het schattingsmodel.** De matrixvermenigvuldigingen van een prompt van N tokens kosten
>
> `t_proj(N) = 2 × active_params × N ÷ ( TP × peak × e )`
>
> Voor dense modellen is de piek die van het gewichtsformaat, met één aandeel voor FP4 (0.179 in de versie in de Explorer) en één voor bredere gewichten (0.517). Voor MoE-modellen is het de BF16-piek, welk formaat ook, met een aandeel van 0.240, ofwel 30 TFLOP/s op een Spark.
>
> **Hoe active_params wordt geteld.** Laag voor laag uit de configuratie van het model: de eigen query- en KV-heads, de breedtes van key en value, dense of expert-MLP, gedeelde experts en latente projecties. Voor 54 van de 62 modellen in de opslag van de Explorer ligt het zo getelde totaal binnen 7% van het aantal parameters dat de checkpoint opgeeft. Zes van de overige bevatten grote embeddingtabellen die worden opgezocht en niet vermenigvuldigd, één checkpoint pakt twee FP4-waarden in elke opgeslagen byte, en één geeft geen aantal op.
>
> **Wat het weglaat.** Eén aandeel geldt voor alle MoE-modellen. Expertbreedte, routeringsbalans en kernels verschillen tussen die modellen en blijven achter in de residuen, waar ze de grootste bron van TTFT-fouten blijken te zijn (secties 9.9, 10.4 en 11.2).
{: .oz-est }

### 4.5. Chunks en gewichtsdoorlopen

> **Mechanisme.** Engines delen lange prompts op in **chunks** met een tokenbudget, zodat de decodestappen van andere gebruikers ertussen kunnen draaien ([Sarathi-Serve](https://www.usenix.org/conference/osdi24/presentation/agrawal)). Elke chunk gaat door elke laag en leest de gewichten dus opnieuw. Op een apparaat met traag geheugen is dat lezen niet te verwaarlozen: een checkpoint van 22 GB lezen kost op de volle bandbreedte van een Spark 80 ms.

Of het lezen wegvalt onder het rekenwerk van de chunk, is een empirische vraag. Het ideaal van de roofline is volledige overlap, zodat een chunk het langste van de twee kost. Als dat klopte, zouden de eerste duizend tokens van een MoE-prompt op een Spark bijna niets kosten, omdat hun rekenwerk zou passen onder de gewichtslezing die de referentiemeting bij 128 tokens al bevat. In plaats daarvan steeg de gemeten MoE-TTFT tussen 128 en ongeveer 1K tokens met 0.13–0.36 s, voor MiMo en Qwen3.8-Flash-Next twee tot vijf keer zoveel als volledige overlap voorspelt.

> **In het schattingsmodel.** Elke chunk betaalt zijn rekenwerk **plus** één doorloop van de gewichten:
>
> `t_sweep(N) = chunks(N) × swept_bytes ÷ ( TP × bandwidth × 0.8 )`
>
> chunks(N) is N ÷ de chunkgrootte, naar boven afgerond. De twee bij elkaar optellen, de pessimistische kant van de roofline, paste beter bij de metingen dan de langste van de twee nemen (sectie 9.9). Op een B300 vallen beide bijna samen, omdat die de gewichten in milliseconden leest. De chunk is in elke schatting in de Explorer 8,192 tokens; gemeten runs worden gemodelleerd met hun eigen budget waar ze er een instelden. De 0.8 is aangenomen.
>
> **swept_bytes** zijn de bytes die één doorloop leest, de grootste van twee tellingen: de projectiegewichten op de breedte van hun formaat plus de output-head in BF16, en, waar de grootte van de geserveerde checkpoint bekend is, die checkpoint zonder zijn input-embeddingtabel en vision tower. Het verschil doet ertoe, omdat gekwantiseerde checkpoints sommige projecties in BF16 houden: Qwen3.8-27B in NVFP4 is 16 GB volgens de breedte van zijn formaat en 23 GB zoals het wordt geserveerd. Tabellen die alleen worden opgezocht, zoals n-gram-embeddings, blijven buiten beschouwing.
{: .oz-est }

### 4.6. Attention bij prefill {#attention-prefill}

> **Mechanisme.** In een attention-laag wordt elk token vergeleken met eerdere tokens, en het ontwerp van de laag bepaalt met hoeveel:
>
> - **Volledige attention:** met allemaal, ongeveer N² ÷ 2 paren in een causale prompt.
> - **Sliding window van W tokens:** met hoogstens W. De kosten zijn kwadratisch tot het venster vol is en daarna lineair.
> - **Sparse attention met een index:** een lichte index beoordeelt alle eerdere tokens, waarna de attention op volle breedte alleen de k beste leest ([DeepSeek Sparse Attention](https://arxiv.org/html/2512.02556v1#S2.SS1)). Het kwadratische deel krimpt tot de index.
> - **Lineaire attention en state-space-lagen:** met geen enkel. Ze werken een toestand van vaste grootte bij ([lineaire attention](https://proceedings.mlr.press/v119/katharopoulos20a.html), [Mamba](https://arxiv.org/abs/2312.00752), [Gated DeltaNet](https://arxiv.org/abs/2412.06464)).

De meeste modellen uit 2026 mengen deze ontwerpen, en de lagen van één model hoeven niet dezelfde vorm te hebben. Gemma-4-31B heeft 50 sliding-window-lagen met heads van 256 breed en tien globale lagen met heads van 512 breed. MiniMax-M3 begint met drie gewone lagen met volledige attention en gaat verder met 57 sparse lagen. GLM-5.2 berekent op 21 van zijn 78 lagen een nieuwe index en hergebruikt die op de rest. Eén headgrootte en één attention-type volstaan niet om een model te beschrijven.

> **In het schattingsmodel.** Attention wordt laag voor laag opgeteld:
>
> `t_attn(N) = [ N² × Σ over layers of pair + Σ over layers of per_key × keys(K, N) ] ÷ ( TP × peak(BF16) × e_attn )`
>
> `keys(K, N) = N² ÷ 2 while N ≤ K ;  K × N − K² ÷ 2 beyond it`
>
> - **pair** is wat met het kwadraat van de prompt blijft groeien: voor een laag met volledige attention haar query-heads × (keybreedte + valuebreedte), voor een sparse laag haar index-heads × indexbreedte, gedeeld door het aantal tokens dat de index samenvat tot één key, en alleen geteld op lagen die een index berekenen.
> - **K** is het venster of het aantal geselecteerde tokens, en **per_key** de kosten van één token waarop attention wordt toegepast: 2 × query-heads × (keybreedte + valuebreedte). Een prompt die korter is dan K, betaalt alleen voor de tokens die hij heeft.
>
> Bijlage D geeft de termen voor elk laagtype. De vormen komen uit het configuratiebestand van het model en zijn, voor de families waarin de lagen verschillen, gecontroleerd aan de hand van de tensorvormen in de gepubliceerde checkpoints. Eén aandeel, e_attn = 0.964 in de versie in de Explorer, dekt elke kernel. Zo dicht bij de volle piek leest u het het best als een term die ook fouten van de andere termen opvangt (sectie 11.1).
>
> **Wat het weglaat.** Het rekenwerk voor het bijwerken van recurrente toestanden en elk verschil tussen attention-kernels. Een model waarvan de configuratie niet zegt hoe de lagen zijn ingedeeld, krijgt geen schatting; het wordt niet behandeld als gewone volledige attention.
{: .oz-est }

### 4.7. Communicatie tussen apparaten {#prefill-communication}

> **Mechanisme.** Tensorparallellisme (TP) verdeelt de grote gewichtsmatrices over de apparaten, zodat elk apparaat 1/TP van het rekenwerk doet en 1/TP van de gewichten leest. In de standaardindeling ([Megatron-LM](https://arxiv.org/abs/1909.08053)) voegen de apparaten daarna hun deelresultaten samen in twee **all-reduces per laag**. In een ring met een gegeven latentie per hop kost één all-reduce van een bericht ongeveer
>
> `2 × (TP − 1) × hop_latency + 2 × (TP − 1) ÷ TP × message_bytes ÷ link_bandwidth`
>
> volgens de analyse van [Rabenseifner en Adamidis](https://www.cug.org/5-publications/proceedings_attendee_lists/2004CD/S04_Proceedings/pages/Authors/Rabenseifner/Rabenseifner.pdf). Bij prefill zijn de berichten groot, tokens × verborgen dimensie × 2 bytes: voor een prompt van 32K tokens en een verborgen dimensie van 3,072 ongeveer 200 MB per all-reduce in elke laag, verstuurd als één bericht van ongeveer 50 MB per chunk van 8,192 tokens. De tweede term domineert dan. Bij decode zijn ze een paar kilobyte groot en domineert de eerste term (sectie 5.4).

De overdrachtstijd per token is constant, net als het meeste rekenwerk per token. De TTFT bij lange prompts daalt dus tot ongeveer 1/TP van de waarde op één apparaat wanneer de overdracht klein is of wegvalt onder het rekenwerk, en vlakt af wanneer dat niet zo is.

> **In het schattingsmodel.**
>
> `t_comm(N) = e_comm × N × 2 × layers × hidden_size × 2 bytes × 2 × (TP − 1) ÷ TP ÷ ( link_bandwidth × 0.9 )`
>
> layers en hidden_size zijn die van het model, en link_bandwidth is de datasheetwaarde in één richting. **e_comm** is het deel van de overdracht dat niet wegvalt onder het rekenwerk, gefit tussen 0 en 1. De 0.9 is aangenomen. Op de eerste meetreeks kwam het aandeel uit op 0.008: bijna alles valt weg. Op beide meetreeksen loopt het op tot zijn bovengrens van 1, waar het geen overlap meer meet. Het vangt dan op wat configuraties met meerdere Sparks trager maakt dan de rest van het model verwacht (sectie 11.1).
>
> **Wat het weglaat.** De latentie per hop bij prefill, en elk verschil tussen Ethernet, PCIe en NVLink buiten hun nominale bandbreedte. Pipelinefasen lopen voor één verzoek na elkaar, dus pipelineparallellisme deelt de tijd niet.
{: .oz-est }

### 4.8. Het prefillmodel samengevoegd {#prefill-model}

> **In het schattingsmodel.**
>
> `prefill_time(N) = t_proj(N) + t_sweep(N) + t_attn(N) + t_comm(N)`
>
> `TTFT(N) = TTFT_128 + prefill_time(N) − prefill_time(128)`
{: .oz-est }

De termen schalen met verschillende dingen. Projecties en communicatie groeien met N, doorlopen met het aantal chunks, en attention met N² op de lagen die dat kwadratische deel houden. Voor Gemma-4-31B op één Spark bij 16K tokens rekent de versie in de Explorer 10.7 s toe aan projecties, 1.0 s aan attention en 0.2 s aan doorlopen (sectie 7.6 werkt het voorbeeld uit). De projecties domineren, waardoor de schatting maar zo goed is als e_dense: een aandeel dat op andere modellen is gefit en op dit model wordt toegepast.

Het gefitte totaal legt de som vast, niet de delen. Een configuratie die om een reden buiten het model traag prefillt, komt terecht in het aandeel dat het kan opvangen.

---

## 5. Decode: waarom de context de tijd per token verandert {#decode}

Decode produceert per stap één token per gebruiker. Het meeste van wat een stap kost, hangt niet af van hoe lang de prompt was, en daarom vangt een korte benchmark het op. Deze sectie verklaart de kosten van een stap, zondert de kostenpost af die met de context groeit, en geeft de termen die het schattingsmodel daarvoor gebruikt.

### 5.1. Eén stap, vijf kostenposten

> **Mechanisme.** De tijd van een decodestap is te benaderen met vijf bijdragen:
>
> ```
> step_time = fixed_overhead                                        scheduling, kernel launches, sampling
>           + weight_bytes ÷ (bandwidth × share)                    the active weights, read once per step
>           + Σ over users of cache_bytes(context) ÷ (bandwidth × share)
>           + arithmetic that does not hide under those reads
>           + 2 × layers × allreduce_time                           tensor parallelism only
> ```
>
> Elk aandeel is het deel van de datasheetbandbreedte dat de lezing haalt, en allreduce_time is de uitdrukking uit sectie 4.7. Op een apparaat dat door de bandbreedte wordt begrensd, domineert bij korte context het lezen van de gewichten, en geldt TPS ≈ behaalde bandbreedte ÷ gewichtsbytes per token.

Deze opstelling volgt [Pope et al.](https://arxiv.org/abs/2211.05102) en [Yuan et al.](https://arxiv.org/abs/2402.16363). Ze beschrijft waar de tijd naartoe zou moeten gaan, niet waar een profiler haar heeft aangetroffen: engines voegen bewerkingen samen, hergebruiken gecachete gegevens en laten werk overlappen. Rekenwerk overlapt met geheugenlezingen binnen een bewerking en niet over bewerkingen heen, dus een nauwkeuriger vorm neemt per bewerking de langste van de twee en telt die op. De regime explorer uit sectie 12.3 doet dat, met aangenomen efficiënties.

> **In het schattingsmodel.** De vijf kostenposten worden nooit van elkaar gescheiden. De gemeten ITL van de rij bevat hun som bij 192 tokens context, en alleen het lezen van de cache wordt gemodelleerd, omdat dat de kostenpost is die met de prompt groeit.
{: .oz-est }

### 5.2. De gemeten decodesnelheid volgt de gewichtsbytes

Vier rijen met één gebruiker van één dense model, met de tijd die één keer de checkpoint lezen zou moeten kosten:

| Explorer-rij, één gebruiker | Checkpoint | Eén keer lezen bij datasheetbandbreedte | Gemeten ITL (TPS) |
| --- | --- | --- | --- |
| Qwen3.8-27B NVFP4, 1× DGX Spark, vLLM | 26.4 GB | 97 ms | 103 ms (9.74 tok/s) |
| Qwen3.8-27B FP8, 1× DGX Spark, vLLM | 30.9 GB | 113 ms | 126 ms (7.93 tok/s) |
| Qwen3.8-27B BF16, 1× DGX Spark, vLLM | 55.6 GB | 204 ms | 222 ms (4.50 tok/s) |
| Qwen3.8-27B BF16, DGX B300, vLLM | 55.6 GB | 7 ms | 11.3 ms (88.3 tok/s) |

- **Op DGX Spark volgt de snelheid de bytes.** BF16, FP8 en NVFP4 draaien op 4.5, 7.9 en 9.7 tok/s.
- **De behaalde bandbreedte ligt dicht bij de datasheetwaarde.** Checkpointgrootte ÷ staptijd geeft 90–94% van 273 GB/s. Dat is een bovengrens, want een stap leest niet de hele input-embeddingtabel. Met alleen de bytes die het schattingsmodel als doorlopen telt (23 GB voor de NVFP4-build), komt het uit op ongeveer 82%.
- **Op de B300 worden de vaste kosten zichtbaar.** Ongeveer 4 ms van een stap van 11.3 ms is geen lezen. Op een Spark zouden diezelfde 4 ms wegvallen in een stap van 100 ms of meer. Sneller geheugen levert minder op zodra het lezen niet meer het grootste deel van de stap is.

Dezelfde rekensom is een nuttige controle op een benchmarkrij. Eén gepubliceerde rij geeft Muse-Glimmer-30B op 25.2 tok/s op een Spark, met een BF16-checkpoint van 59.5 GB. Die checkpoint één keer lezen kost 218 ms, en 25.2 tok/s laat 40 ms per token over. Beide kunnen niet tegelijk kloppen, en onze eigen BF16-meting van het model gaf 4.3 tok/s (sectie 10.2).

### 5.3. Meer gebruikers: de expertvereniging groeit {#expert-union}

Elke gebruiker wacht één decodestap op het volgende token. Een dense model leest dezelfde gewichten één keer per stap, hoeveel gebruikers er ook samen decoderen, dus de ITL blijft bijna vlak zolang die lezing domineert. Een MoE-model leest zijn gedeelde gewichten en de vereniging van de experts die zijn tokens kiezen (sectie 4.4). Zoals figuur 5 laat zien, brengt elk extra token gemiddeld minder nieuwe experts mee, en nadert de lezing de kosten van het lezen van alle gedeelde en gerouteerde gewichten.

<p><img src="{{ '/papers/how-llm-inference-works/images/batching-dense-vs-moe.svg' | relative_url }}" alt="Tijd tussen tokens per gebruiker tegen het aantal gebruikers dat samen decodeert, beide op logaritmische schaal. Het MoE-model van 34B begint bij 2.5 ms en nadert bij 256 gebruikers de 18 ms van het dense model van 34B; daarna stijgt het dense model van 34B sneller. Het MoE-model doet er tussen ongeveer 9 en 1,024 gebruikers langer over dan het dense model van 10B, en buiten dat bereik korter. Gerouteerde experts bereiken het ridge point van het rekenwerk bij ongeveer 8,192 gebruikers." width="820"/></p>
<sub><i>Figuur 6. Batching van één MoE-model en twee dense modellen. Het MoE-model heeft 2B gedeelde gewichten en 32B in experts; elk token kiest per laag 8 van de 256 experts, uniform en onafhankelijk. De tijden tellen alleen de projecties en 1 ms overhead per stap, op één apparaat met 2 TB/s en 1,024 TFLOP/s dat elk gewicht dat het gebruikt één keer per stap leest, met één byte per gewicht. Gedeelde en gerouteerde projecties nemen elk de langste van hun lees- en rekentijd. Illustratief.</i></sub>

Bij gelijke totale gewichten komen de twee lezingen samen: bij 256 gebruikers raakt het MoE-model bijna elke expert, en beide modellen van 34B hebben ongeveer 18 ms nodig. Voorbij dat punt begrenst het rekenwerk het dense model, dat voor elk extra token alle 34B gewichten gebruikt, terwijl het MoE-model er maar 3B gebruikt. Elke gerouteerde expert ziet gemiddeld één token op de 32, dus de experts bereiken hetzelfde ridge point pas bij ongeveer 32 × 256 = 8,192 gebruikers. Tegenover het dense model van 10B, dat in totaal minder gewichten heeft maar meer actieve, keert de volgorde twee keer om: bij ongeveer 9 gebruikers begint het MoE-model per stap meer dan 10 GB te lezen, en voorbij 1,024 gebruikers besteedt het model van 10B meer tijd aan rekenwerk dan het MoE-model aan al zijn projecties.

De Explorer laat zien hoe de snelheid van elk model verandert met het aantal gebruikers. Van 1 naar 16 gebruikers op DGX B300 vertraagt Qwen3.8-27B (BF16, TP1) maar van 88.3 naar 79.2 tok/s per gebruiker, en MiniMax-M2.5 (FP8, TP2) van 72.8 naar 40.4. De tabel vergelijkt de gemeten ITL van MiniMax met de verwachte expertvereniging en het verwachte lezen van de gewichten:

| MiniMax-M2.5, DGX B300, FP8, TP2, per aantal gebruikers | 1 | 2 | 4 | 8 | 16 | 32 |
| --- | --- | --- | --- | --- | --- | --- |
| Gemeten ITL (ms) | 13.7 | 17.3 | 17.7 | 20.5 | 24.7 | 31.3 |
| Berekende expertvereniging, uniforme routering | 3% | 6% | 12% | 22% | 40% | 64% |
| Berekende gewichtsbytes per GPU, FP8-projecties en output-head in BF16 | 5.5 GB | 8.9 GB | 15.3 GB | 27.1 GB | 46.5 GB | 73.3 GB |

Van 1 naar 32 gebruikers voegt de vereniging bij datasheetbandbreedte ongeveer 8.5 ms aan lezen per GPU toe, tegenover een gemeten stijging van 17.6 ms. Werk per verzoek, kernels en communicatie kunnen de rest verklaren; de reeks kan ze niet van elkaar scheiden. Hetzelfde effect keert terug bij speculatieve decodering, waar de extra tokens in een stap van een draft komen en niet van meer gebruikers.

> **In het schattingsmodel.** De vereniging speelt geen rol in een schatting voor één gebruiker. Haar kosten bij één gebruiker zitten in de referentiemeting, en de schatting neemt aan dat ze niet veranderen met de promptlengte.
{: .oz-est }

### 5.4. Een model verdelen over apparaten {#tensor-parallelism}

Bij tensorparallellisme leest elk apparaat 1/TP van de gewichten, en elk token betaalt twee all-reduces per laag. De berichten zijn klein, dus telt hun latentie en niet hun grootte. Op een Ethernet-ring groeit die latentie met het aantal apparaten: bij tientallen microseconden per hop, een aangenomen waarde, zou één all-reduce van TP2 tot TP8 ruwweg 0.03–0.2 ms kosten, en een token betaalt dat twee keer per laag.

<p><img src="{{ '/papers/how-llm-inference-works/images/tensor-parallel.svg' | relative_url }}" alt="Twee panelen tegen TP-grootte 1, 2, 4, 8. Links de decodetijd tussen tokens: de vaste ondergrens plus het verdeelde lezen van de gewichten daalt met TP; one-shot NVLink blijft daar dicht bij; een Ethernet-ring met latentie per hop daalt minder en stijgt weer bij TP8. Rechts de prefilltijd bij lange prompts: zonder communicatiekosten daalt ze als 1/TP; met een zichtbaar blijvende overdracht daalt ze minder en vlakt ze af" width="900"/></p>
<sub><i>Figuur 7. Tensorparallellisme bij decode en bij prefill. Illustratief.</i></sub>

| Eén gebruiker, 128/128 | 1× Spark | 2× Spark | 4× Spark | Interpretatie |
| --- | --- | --- | --- | --- |
| Qwen3.6-27B NVFP4 (dense) | 10.0 tok/s | 23.0 (TP2) | 34.3 (TP4) | 1 → 2 is meer dan een verdubbeling, wat ook op een andere kernel of configuratie wijst; 2 → 4 levert 49% op |
| Gemma-4-31B NVFP4 (dense) | 10.9 | 19.7 (TP2) | 32.5 (TP4) | winst van 81% en 65%; de TTFT bij 128 tokens gaat van 202 → 136 → 280 ms |
| gpt-oss-120b MXFP4 (MoE) | 61.1 | 76.3 (TP2) | — | weinig gewicht om te verdelen (ongeveer 2.7 GB actief), dus vaste kosten en communicatie vullen het grootste deel van een stap van 13 ms |
| MiniMax-M2.7 NVFP4 (MoE) | — | 28.1 (TP2), 18.0 (PP2) | 31.3 (TP4) | TP4 wint 11% ten opzichte van TP2 |

De dense modellen winnen sterk bij een tweede Spark en minder bij vier. De MoE-modellen, met kleine actieve gewichten, winnen minder. De papers over [linksnelheid]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) en de [ring zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}) meten beide soorten verkeer op dit netwerk.

**Andere manieren van verdelen.** **Pipelineparallellisme (PP)** geeft elk apparaat een deel van de lagen. Een verzoek gaat nog steeds op volgorde door allemaal heen, dus PP voegt capaciteit toe en geen snelheid per verzoek. **Expertparallellisme (EP)** plaatst hele experts op verschillende apparaten en wisselt tokens tussen die apparaten uit. **Dataparallellisme (DP)** draait replica's.

> **In het schattingsmodel.** De communicatiekosten van een decodestap hangen niet af van de promptlengte, dus ze blijven in de gemeten referentiemeting van de rij, die met dezelfde indeling is gemeten. Gewichten en caches van volledige attention worden door TP gedeeld; pipelinefasen worden opgeteld. Expertparallellisme wordt niet weergegeven, en rijen die het gebruiken, krijgen geen schatting (sectie 7.7).
{: .oz-est }

### 5.5. De KV-cache en het attention-ontwerp {#attention}

> **Mechanisme.** Elk verwerkt token laat keys en values achter in de **KV-cache**, en decode leest die cache bij elke stap. Met volledige attention leest een stap de hele cache, dus de lezing groeit lineair met de context en haalt het lezen van de gewichten in bij
>
> `context* = weight_bytes ÷ ( users × cache_bytes_per_token )`
>
> tokens per gebruiker, waarbij weight_bytes is wat één stap van de gewichten leest en cache_bytes_per_token wat één token context aan de cache toevoegt, als beide met dezelfde snelheid worden gelezen ([Pope et al.](https://arxiv.org/abs/2211.05102)). **Wat een model opslaat, is niet wat een stap leest.** Het attention-ontwerp bepaalt hoeveel van de cache een stap aanraakt.

<p><img src="{{ '/papers/how-llm-inference-works/images/decode-vs-context.svg' | relative_url }}" alt="Twee panelen. Links de tijd van een decodestap tegen de context per gebruiker, gestapeld: een constante ondergrens per stap, netwerk en het lezen van de gewichten, en het lezen van de KV-cache, dat lineair groeit en het lezen van de gewichten inhaalt bij de omslagcontext. Rechts de KV-bytes die een stap leest tegen de context, voor vijf attention-ontwerpen: volledige attention stijgt steil, een gecomprimeerde latent minder, sparse attention langzaam, een sliding window stopt bij het venster en lineaire attention blijft vlak" width="900"/></p>
<sub><i>Figuur 8. Decode tegen de context. Illustratief.</i></sub>

| Ontwerp | Wat een stap leest naarmate de context groeit |
| --- | --- |
| **Grouped-query attention (GQA)** | De hele geschiedenis. Groepen query-heads delen KV-heads, wat die geschiedenis kleiner maakt ([Ainslie et al., 2023](https://aclanthology.org/2023.emnlp-main.298/)) |
| **Multi-head latent attention (MLA)** | De hele geschiedenis van een gecomprimeerde latent ([DeepSeek-V2](https://arxiv.org/abs/2405.04434)) |
| **Sliding window** | Hoogstens het venster ([Mistral 7B](https://arxiv.org/abs/2310.06825)) |
| **Sparse attention met een index** | Een lichte index over de hele geschiedenis, plus een vaste selectie volledige entries |
| **Lineaire attention, state-space-lagen** | Een toestand van vaste grootte |

De cachegrootte per token beslaat bij de modellen uit 2026 twee ordes van grootte (bijlage A). In een FP8-cache houdt MiniMax-M2.7 126,976 bytes per token bij en DeepSeek-V4.1-Flash 1,600. Voor 32 gebruikers bij 32K tokens is dat ongeveer 130 GB tegenover minder dan 2 GB aan groeiende cache.

Een benchmark van 128 tokens laat hier vrijwel niets van zien. Bij 192 tokens context zijn een volledige cache, een half gevuld venster en een kleine index allemaal te verwaarlozen naast de gewichten. Twee modellen met dezelfde TPS bij 128 tokens kunnen heel verschillende hellingen hebben.

### 5.6. Het model voor gewone decode {#plain-decode-model}

> **In het schattingsmodel.**
>
> `cache_read_time(c) = [ growing_bytes × c + Σ over layers of held_bytes × min(c, K) ] ÷ ( bandwidth × e_kv )`
>
> `ITL(N) = ITL_128 + cache_read_time(N + 128) − cache_read_time(192) ;  TPS(N) = 1 ÷ ITL(N)`
>
> - c is de context in tokens. **growing_bytes** is wat elk extra token context toevoegt aan wat een stap leest: de keys en values van lagen met volledige attention, verdeeld over min(TP, KV-heads) apparaten; latents en indexkeys, die elk apparaat volledig bijhoudt.
> - **held_bytes × min(c, K)** is het lezen van een venster of van een selectie van K tokens. Het groeit tot K is bereikt en stopt dan.
> - Beide worden opgeteld uit dezelfde beschrijving per laag die ook het prefillrekenwerk geeft, met één byte per waarde: elke schatting in de Explorer gaat uit van een **FP8-cache**. Gemeten runs worden gemodelleerd met de cache waarmee ze draaiden.
> - **e_kv** is in de versie in de Explorer 0.862 voor dense en 0.820 voor MoE-modellen.
>
> **Wat het weglaat.** Het attention-rekenwerk bij decode, het lezen van opzoektabellen en elke verandering van kernel met de diepte. Sparse selectie wordt gemodelleerd uit de configuratie, niet uit een trace van wat de kernel leest.
{: .oz-est }

De FP8-aanname geldt in de hele Explorer, omdat een FP8-cache een instelling van de engine is die niet afhangt van het gewichtsformaat. Met hun standaardinstellingen sloegen de engines die we hebben gedraaid de cache op in BF16 (sectie 8.3). Zo'n deployment leest twee keer zoveel bytes en vertraagt met de context ongeveer twee keer zo snel als de schatting.

Voor Gemma-4-31B op één Spark voegt de stap van 192 naar 16,512 tokens context per stap 0.67 GB toe op de tien globale lagen, en 0.34 GB totdat de vensters van de andere vijftig vol zijn. Samen is dat 4.3 ms op een stap van 87 ms. De grootte van de correctie verklaart waarom gewone decode voorspelbaar is: het grootste deel van het antwoord is gemeten.

### 5.7. Speculatieve decodering {#speculative}

> **Mechanisme.** Een goedkope **draft** stelt meerdere tokens voor, en het model verifieert ze in één stap. De winst is
>
> `speed-up ≈ plain_step_time × tokens_emitted_per_cycle ÷ cycle_time`
>
> waarbij een cyclus het drafting, de verificatie en de overhead omvat, en de opgeleverde tokens ook het token bevatten dat het model zelf toevoegt. Hoeveel voorgestelde tokens worden geaccepteerd, hangt af van de tekst. [Leviathan et al., ICML 2023](https://proceedings.mlr.press/v202/leviathan23a.html) geven de analyse van exacte speculatieve sampling.

<p><img src="{{ '/papers/how-llm-inference-works/images/spec-speedup-theory.svg' | relative_url }}" alt="Speculatieve gedeeld door gewone TPS tegen het aantal gebruikers dat samen decodeert: het dense model houdt ongeveer 3 keer vast totdat de verificatie bij ongeveer 19 gebruikers het ridge point bereikt, en zakt dan bij ongeveer 62 gebruikers onder 1; het MoE-model begint net onder 1, zakt bij een paar gebruikers verder doordat acht geverifieerde posities de expertvereniging verbreden, komt bij ongeveer 14 gebruikers boven 1 en stijgt terwijl de gewone stap zelf met de vereniging groeit" width="820"/></p>
<sub><i>Figuur 9. Berekende versnelling bij vaste aantallen opgeleverde tokens (3.2 voor dense, 2.4 voor MoE), draftkosten en archetypegeometrie. Dit zijn illustratieve invoerwaarden, geen tellerwaarden.</i></sub>

**Waarom de tekst ertoe doet.** Bij exacte sampling is de kans dat een token na een prefix h wordt geaccepteerd

```
acceptance(h) = Σ_x min( p(x | h), q(x | h) ) = 1 − ½ Σ_x | p(x | h) − q(x | h) |
```

waarbij p de verdeling van het model is en q die van de draft. Beide veranderen met elke prefix, dus architectuur en promptlengte kunnen de acceptatie niet op zichzelf bepalen. Greedy, boomgebaseerde of adaptieve methoden in de praktijk hoeven deze identiteit niet te volgen.

Neem voor een keten van D voorgestelde tokens a_i als de kans dat token i wordt geaccepteerd wanneer alle eerdere tokens dat waren. Een cyclus levert dan gemiddeld 1 + a_1 + a_1 × a_2 + … + a_1 × … × a_D tokens op. Met één constante kans α wordt dat (1 − α^(D+1)) ÷ (1 − α). Dat is een nuttige illustratie en geen wet voor acceptatie, omdat het op elke positie dezelfde [voorwaardelijke acceptatie](https://arxiv.org/html/2211.17192#S3) aanneemt; de regime explorer gebruikt het met α = 0.8.

**Waarom het model ertoe doet.** Een dense model leest hoe dan ook al zijn gewichten, dus acht posities verifiëren kost nauwelijks meer dan één token produceren. Een MoE-model moet de vereniging van hun experts lezen, en dat kan een veelvoud zijn.

**Wat anderen rapporteren.** Er bestaat geen universele curve. [MoESD](https://arxiv.org/abs/2505.19645) en [Cascade](https://arxiv.org/abs/2506.20675) relateren de verificatiekosten bij MoE aan de extra experts. [EAGLE-3](https://arxiv.org/html/2503.01840v3#S4.SS3) rapporteert in één opstelling een winst die kleiner wordt met de batchgrootte, van 1.81× bij batch 2 tot 1.38× bij batch 64; het kopcijfer van 6.5× hoort bij een ander model en een andere benchmark. [MagicDec](https://arxiv.org/abs/2408.11049) vindt speculatie nuttiger bij lange context, waar het lezen van de cache domineert. [SPEED-Bench](https://arxiv.org/html/2604.09557v2) rapporteert een acceptatie die per onderwerp verschilt en daalt met de samplingtemperatuur, en één drafter die achteruitgaat voorbij zijn trainingslengte terwijl andere stabiel blijven.

**Drie grootheden die gemakkelijk worden verward:** de acceptatieverhouding (geaccepteerde ÷ voorgestelde tokens), de opgeleverde tokens per cyclus, en de versnelling. De [tellerdefinities van vLLM](https://docs.vllm.ai/en/latest/features/speculative_decoding/acceptance_metrics/) geven de eerste twee.

### 5.8. Het speculatieve model {#speculative-model}

Van de rijen in de Explorer gebruikt 47% speculatieve decodering. Zo'n rij meet de nettosnelheid van één draft, één model, één engine en één korte workload samen. Dezelfde ITL kan voortkomen uit een dure cyclus die veel tokens oplevert of uit een goedkope die er weinig oplevert. Het schattingsmodel probeert die niet te scheiden. Het gebruikt een empirische correctie voor de verandering van workload, van de korte prompts en antwoorden van 128 tokens van de benchmark naar opgevulde prompts en antwoorden van 256 tokens.

> **In het schattingsmodel.**
>
> `ITL_spec(N) = ITL_128 × r ÷ ρ(N) + [ cache_read_time(max(N + 128, c_r)) − cache_read_time(c_r) ] ÷ τ     for N from about 1K`
>
> - **r** is de gemeten ITL bij ongeveer 1K opgevulde tokens gedeeld door de ITL bij 128 tokens, en bevat dus de hele verandering tussen die twee workloads, de kleine groei van het lezen van de cache inbegrepen. Een configuratie gebruikt haar eigen verhouding waar die is gemeten, en anders de mediaan van de gemeten verhoudingen: 1.18 in de versie in de Explorer, 1.20 in v1.0. Tussen 128 en 1K tokens wordt geïnterpoleerd op de logaritme van de lengte.
> - **c_r** is de context waarbij r is gemeten, 1,152 tokens voor de mediaan. Alleen de cachegroei voorbij die context wordt opgeteld, zodat niets dubbel wordt geteld.
> - **τ** is het aantal opgeleverde tokens per cyclus, uit de tellers van de engine waar die zijn vastgelegd en anders 2.5. Eén lezing van de cache bedient alle tokens van een cyclus.
> - **ρ(N)** is wat bij langere prompts overblijft nadat de cachegroei is verwijderd. Elke cel van 3,000 tokens of meer geeft de ITL van de configuratie bij ongeveer 1K gedeeld door de ITL van de cel min haar cachegroei; de mediaan daarvan bij elke vermelde lengte, begrensd op 1, wordt geïnterpoleerd op de logaritme van de lengte. Ze ligt tussen 0.91 en 1 in de versie in de Explorer. Sectie 9.3 geeft de waarden van v1.0.
>
> **Wat het weglaat.** De acceptatie. De verhouding beschrijft een verandering van de korte prompts van de benchmark naar zijn opgevulde prompts, en vermengt inhoud, drafting, verificatie en routering. Waar de eigen verhouding van een configuratie ook op technische documenten van ongeveer 1K tokens is gemeten, geeft de Explorer een tweede cijfer met de verhouding van die workload.
{: .oz-est }

<p><img src="{{ '/papers/how-llm-inference-works/images/spec-vs-length.svg' | relative_url }}" alt="TPS ten opzichte van de eigen 128/128-TPS van de rij, tegen de promptlengte: gewone decode blijft vanaf 1K dicht bij 1 en daalt licht naarmate de KV-lezingen groeien; speculatieve decode daalt van 1 bij 128 tokens naar de gemeten verhouding van de configuratie bij ongeveer 1K tokens en volgt daarna het empirische residu en de toegevoegde KV-kosten" width="820"/></p>
<sub><i>Figuur 10. Decodesnelheid tegen de promptlengte, zoals het schattingsmodel die modelleert. Illustratief.</i></sub>

---

## 6. Geheugen, gebruikers en de wachtrij {#memory}

Het schattingsmodel dekt één gebruiker. Deze sectie verklaart wat bepaalt hoeveel gebruikers een apparaat kan bedienen en hoe lange prompts zich onder belasting gedragen, omdat die vragen rechtstreeks uit de mechanismen hierboven volgen en de Explorer er cijfers voor geeft. Niets hiervan komt in een schatting terecht.

### 6.1. Twee limieten voor het aantal gebruikers

> **Mechanisme.** De geheugengrootte bepaalt wat er past: de gewichten en de cache van elke gebruiker. De bandbreedte bepaalt hoe snel wat er past kan worden gebruikt. Het aantal gebruikers is het laagste van twee limieten:
>
> - **geheugen:** het aantal sessies waarvan de cache naast de gewichten past. Zodra de groeiende cache domineert, daalt het ruwweg omgekeerd evenredig met de context;
> - **snelheid:** het aantal gebruikers waarbij decode nog aan het snelheidsdoel voldoet.

<p><img src="{{ '/papers/how-llm-inference-works/images/capacity-two-limits.svg' | relative_url }}" alt="Gebruikers tegen de context per gebruiker, logaritmische assen: de geheugenlimiet daalt omgekeerd evenredig met de context, de snelheidslimiet is bijna vlak en daalt langzaam; het aantal bediende gebruikers is het laagste van de twee, bij korte contexten bepaald door de snelheid en voorbij hun snijpunt door het geheugen" width="820"/></p>
<sub><i>Figuur 11. De twee limieten voor het aantal gebruikers. Illustratief.</i></sub>

Eén getal vat de spanning samen: de tijd om het hele geheugen van een apparaat één keer te lezen. Die is 36 ms op een B300, 54 ms op een RTX PRO 6000 en 469 ms op een DGX Spark of een Thor. Een Spark kan 100 GB aan gewichten en cache bevatten, maar een stap die dat allemaal las, zou ongeveer 0.4 s duren. Apparaten met unified memory zijn rijk aan capaciteit en arm aan bandbreedte. De RTX PRO 6000 is het omgekeerde. De B300 is rijk aan beide, dus zijn vaste kosten worden eerder zichtbaar.

De tabel volgt het model dat in de regime explorer is gekozen (sectie 12.3). Ze geeft per apparaat de doorlooptijd en de geheugen- en snelheidslimiet bij drie contextlengtes. De snelheidslimiet is het aantal gebruikers waarbij de gemodelleerde decode op of onder 50 ms per token blijft. Geheugencijfers worden voor de weergave afgekapt op 256 sessies:

{% include inference-regimes-table.html kind="capacity" %}

De werkelijke capaciteit hangt ook af van TTFT-doelen, de scheduler en werkruimte. [PagedAttention (Kwon et al., SOSP 2023)](https://arxiv.org/abs/2309.06180) laat zien hoe toewijzing en delen de bruikbare batch veranderen.

### 6.2. "De cache past" betekent niet "de machine past"

Op een losse GPU heeft het werk van de host zijn eigen RAM. Op een DGX Spark of een Thor delen de engine, het besturingssysteem en de CPU één geheugenpool. De engine reserveert daar bij het opstarten een vast deel van voor gewichten en cache, 0.75–0.85 in gangbare recipes. Het besturingssysteem, de buffers van een draftmodel, de tokenisatie van meerdere lange prompts en de werkruimte voor prefill moeten het doen met wat overblijft. Onze tests met lange prompts liepen hier direct tegenaan (sectie 8.3).

### 6.3. Gesloten en open lussen {#concurrency}

De benchmark is een gesloten lus: een gebruiker stuurt het volgende verzoek zodra het vorige klaar is. Voor stabiele gemiddelden zonder denktijd geeft [de wet van Little](https://doi.org/10.1287/opre.9.3.383) dan verzoeken per seconde = C ÷ end-to-end-tijd. Echt verkeer lijkt meer op een open lus, waarin verzoeken binnenkomen of eerdere nu klaar zijn of niet, en dat gedraagt zich in de buurt van verzadiging heel anders ([Schroeder et al.](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale)). [Het serverscenario van MLPerf](https://github.com/mlcommons/inference/blob/master/loadgen/loadgen.cc) gebruikt zulke aankomsten.

### 6.4. Lange prompts die tegelijk binnenkomen

> **Mechanisme.** Een lange prefill vult de rekenkracht van een apparaat, dus prompts die tegelijk binnenkomen wachten op elkaar, en prefills die tussen decodestappen terechtkomen, vertragen de antwoorden van iedereen. Schematisch:
>
> `end_to_end = own_prefill + (output_tokens − 1) × decode_step + other_users × their_prefill × unhidden_share`
>
> waarbij unhidden_share het deel van een andere prefill is dat echt onderbreekt. Wat gebruikers zien, hangt af van chunking, toelating en scheduling.

<p><img src="{{ '/papers/how-llm-inference-works/images/load-ttft.svg' | relative_url }}" alt="Gemiddelde TTFT over een burst tegen het aantal gebruikers dat tegelijk binnenkomt, met tien slots: lange prompts stijgen gestaag omdat elke prefill wacht op de prefills ervoor; korte prompts blijven laag tot de elfde gebruiker, die wacht tot het eerste slot weer vrijkomt, waarna hun gemiddelde TTFT steil stijgt" width="820"/></p>
<sub><i>Figuur 12. TTFT onder belasting, korte en lange prompts. Illustratief.</i></sub>

Twee ontwerpen beperken die interferentie. Chunked prefill ([Sarathi-Serve](https://arxiv.org/abs/2403.02310)) laat een deel van een prefill wegvallen onder de geheugentijd van decode. Aparte apparaten voor de twee fasen ([DistServe](https://arxiv.org/abs/2401.09670), [Splitwise](https://arxiv.org/abs/2311.18677)) nemen haar weg, ten koste van het verplaatsen van de cache. Als de TTFT omhoogspringt terwijl de ITL vlak blijft, is een limiet op lopende verzoeken een veelvoorkomende oorzaak en concurrentie tussen prefills een andere; de aantallen lopende en wachtende verzoeken van de engine onderscheiden ze.

Op DGX Spark wachtten vier prompts van 16K tokens die tegelijk binnenkwamen 2.5–3.0 keer zo lang op hun eerste token als één prompt alleen (sectie 9.5).

### 6.5. Wat de capaciteitskolommen van de Explorer zijn {#capacity}

**Max C** is de hoogste gemeten gelijktijdigheid waarbij de runs van 128 tokens aan de TTFT- en TPS-doelen voldoen. De **capaciteitskolommen** voor chat en agentisch gebruik maken daar een dimensioneringscijfer van, het laagste van twee limieten:

- **Snelheid:** Max C maal een activiteitsfactor die aangeeft hoe zelden een gebruiker van dat type een lopend verzoek heeft, standaard 4 voor chat en 1.5 voor agentisch gebruik. Deze limiet gaat ervan uit dat doelen die met prompts van 128 tokens zijn gehaald, ook voor langere prompts gelden.
- **Geheugen:** het aantal sessies van de ingestelde contextlengte (standaard 16K en 64K tokens) waarvan de cache naast de gewichten past, waarbij 0.85 (unified) of 0.95 (los) van het geheugen naar de engine gaat en 90% daarvan naar gewichten en cache. Waar de gewichten dat budget al overschrijden, meestal omdat een run meer geheugen gebruikte of een deel van het model offloadde, wordt geen geheugenlimiet berekend. Het cijfer berust dan alleen op de snelheidskant, en de rij vermeldt dat.

Deze kolommen zijn een berekening met vermelde aannames. Ze zijn geen meting en geen voorspelling van de dienstverlening onder belasting met lange prompts, en ze veranderen niet met de instelling voor de promptlengte.

---

## 7. Het volledige schattingsmodel {#estimator}

Secties 2 tot en met 5 gaven elke term. Deze sectie voegt ze samen: wat een schatting zegt, hoe ze wordt berekend, waar elk getal vandaan komt, hoe de gefitte getallen zijn gefit, wat de foutbereiken betekenen, en waar het schattingsmodel geen antwoord geeft.

<p><img src="{{ '/papers/how-llm-inference-works/images/estimator-flow.svg' | relative_url }}" alt="Stroomdiagram. De gemeten rij bij 128 tokens, de modelbestanden en de datasheet leiden naar een controle: bij offloading naar de host, expertparallellisme of een onleesbare indeling geeft het schattingsmodel geen schatting, alleen de reden. Anders volgen twee takken: extra prefilltijd, uit projecties, attention, gewichtsdoorlopen en communicatie, geeft de TTFT; extra tijd per token, uit het lezen van de cache en bij speculatieve rijen een gemeten workloadverhouding, geeft de TPS. Zeven efficiënties die op DGX Spark zijn gefit, gaan beide takken in" width="880"/></p>
<sub><i>Figuur 13. Het schattingsmodel. De blauwe vakken zijn het gemeten vertrekpunt en de twee resultaten.</i></sub>

### 7.1. Wat een schatting zegt {#prediction-target}

> Hoe lang zou deze configuratie nodig hebben voor één gebruiker met een opgevulde prompt van N tokens, een antwoord van 256 tokens en een FP8-KV-cache, als haar efficiëntie bij lange prompts gelijk was aan die van de builds op DGX Spark waarop het schattingsmodel is gefit?

Vier keuzes leggen die vraag vast:

- **Datasheetpieken,** voor elk apparaat (sectie 3.4).
- **Referentiebuilds.** Waar twee builds van één model op één apparaat met hetzelfde parallellisme en gewichtsformaat zijn gemeten, bepaalt de build waarvan de TTFT het minst groeide tussen de lengtes die beide hebben gemeten het dense prefillaandeel. De fouten van de tragere worden naast de scores gerapporteerd, als de fouten die een gebruiker van die build zou tegenkomen.
- **Referentiemetingen uit dezelfde sessie.** Een configuratie met metingen bij lange prompts gaat uit van de 128/128-run uit dezelfde sessie, en elke zo'n run is als eigen rij in de Explorer gepubliceerd. Waar die niet bestaat, dient de rij die met hetzelfde recipe is gemeten.
- **Standaardinstellingen van de Explorer:** FP8-cache, chunks van 8,192 tokens, antwoorden van 256 tokens.

### 7.2. De berekening stap voor stap {#calculation}

Elke schatting die de Explorer toont, is op deze manier na te rekenen.

1. **Lees de rij.** TTFT_128 en ITL_128 = 1 ÷ TPS bij één gebruiker; TP, PP, gewichtsformaat, speculatieve methode.
2. **Controleer of het model van de deployment klopt** (sectie 7.7). Zo niet, stop dan en geef de reden.
3. **Lees het model.** Uit zijn configuratie, laag voor laag: actieve parameters, attention-termen, groeiende en vastgehouden cachebytes (bijlage D). Uit de bestandslijst van de checkpoint: de doorlopen bytes. Sla elke promptlengte over die samen met haar antwoord het contextvenster van het model overschrijdt.
4. **Prefilltijd** bij N en bij 128: `t_proj + t_sweep + t_attn + t_comm` (secties 4.4 tot en met 4.7).
5. **TTFT(N)** = TTFT_128 + het verschil.
6. **Leestijd van de cache** bij N + 128, min dezelfde tijd bij 192 tokens voor gewone rijen (sectie 5.6) of bij c_r voor speculatieve rijen (sectie 5.8).
7. **ITL(N)** = ITL_128 + het verschil voor gewone rijen; `ITL_128 × r ÷ ρ(N) + difference ÷ τ` voor speculatieve rijen (sectie 5.8). TPS(N) = 1 ÷ ITL(N).
8. **Foutbereik:** vermenigvuldig met de factoren uit sectie 7.5.

### 7.3. Invoer en gefitte waarden {#fitted}

| Invoer | Soort | Komt binnen als |
| --- | --- | --- |
| TTFT en TPS bij 128/128, één gebruiker | gemeten, de Explorer-rij | de referentiemeting |
| Piek-FLOP/s per formaat, geheugen- en linkbandbreedte | datasheet | de noemers |
| Laagvormen, experts, attention-indeling, cachegeometrie | afgeleid, het configuratiebestand van het model bij een vastgepinde revisie | actieve parameters, attention-termen, cachebytes |
| Grootte van de checkpoint | afgeleid, de bestandslijst van de geserveerde checkpoint | doorlopen bytes |
| Zeven effectieve aandelen | gefit op DGX Spark | de tabel hieronder |
| Speculatieve verhouding r, residu ρ(N) | gemeten per configuratie, anders een mediaan; gefit | speculatieve rijen |
| Tokens per cyclus τ | gemeten met tellers van de engine, anders aangenomen op 2.5 | speculatieve rijen |
| Promptlengte N | gekozen door de lezer | — |
| Antwoord van 256 tokens, FP8-cache, chunks van 8,192 tokens, aandeel 0.8 bij het lezen van de gewichten, linkaandeel 0.9 | aangenomen | secties 2.3, 4.5, 4.7, 5.6 |

Er zijn twee versies, één voor elke fase van het werk:

| Versie | Gefit op | Gecontroleerd door |
| --- | --- | --- |
| **v1.0** | de eerste meetreeks: tien configuraties, zes modellen | één model weglaten, langere prompts voorspellen (sectie 9.7), en de tweede meetreeks (sectie 10) |
| **v1.1**, in de Explorer | beide meetreeksen: 20 configuraties, 15 modellen, waarvan vier dense | één model weglaten, langere prompts voorspellen (sectie 11.3) |

Ze delen alle vergelijkingen op één na. v1.0 rekent de MoE-matrixvermenigvuldigingen tegen een aandeel van de eigen piek van het gewichtsformaat; v1.1 rekent ze tegen één aandeel van de BF16-piek, welk formaat ook, wat de geteste configuraties beter beschreef (sectie 11.2). De gefitte aandelen:

<!-- FITTED_TABLE -->

| Effectief aandeel | Symbool | v1.0 (eerste meetreeks) | v1.1 (beide meetreeksen, de Explorer) |
| --- | --- | ---: | ---: |
| Dense matrixvermenigvuldigingen, FP4-gewichten, van de FP4-piek | e_dense4 | 0.379 | 0.179 |
| Dense matrixvermenigvuldigingen, andere gewichten, van hun rekenpiek | e_dense8 | 0.487 | 0.517 |
| MoE-matrixvermenigvuldigingen, van de piek van het gewichtsformaat in v1.0 en van de BF16-piek in v1.1 | e_moe | 0.057 | 0.240 |
| Attention, van de BF16-piek | e_attn | 0.271 | 0.964 |
| Niet-verborgen aandeel van de all-reducetijd bij prefill | e_comm | 0.008 | 1.0 (bovengrens) |
| Lezen van de cache, van de datasheetbandbreedte, dense modellen | e_kv | 0.886 | 0.862 |
| Lezen van de cache, van de datasheetbandbreedte, MoE-modellen | e_kv | 0.392 | 0.820 |

<!-- /FITTED_TABLE -->

De twee waarden van e_moe zijn aandelen van verschillende pieken en zijn niet direct te vergelijken. Voor FP4-gewichten is 0.057 van 500 TFLOP/s in v1.0 gelijk aan 28 TFLOP/s; 0.240 van 125 TFLOP/s in v1.1 is 30. Sectie 11.1 bespreekt de andere veranderingen.

### 7.4. Hoe de waarden worden gefit {#fitting}

Er zijn vier afzonderlijke regels en geen gezamenlijke optimalisatie:

- **Prefillaandelen.** De vijf prefillaandelen minimaliseren het gemiddelde gekwadrateerde logaritme van voorspelde ÷ gemeten TTFT. Binnen één configuratie, op opgevulde prompts en bij één speculatie-instelling, wordt elke cel voorspeld vanuit de kortste zulke cel boven 192 tokens plus het gemodelleerde verschil in prefilltijd, zodat elke configuratie met zichzelf wordt vergeleken. Er wordt coördinaat voor coördinaat gezocht, binnen grenzen (0.02–1 voor dense en attention, 0.01–1 voor MoE, 0–1 voor communicatie). Die zoektocht bewijst niet dat het optimum uniek is.
- **Aandelen voor het lezen van de cache.** Voor elk paar naburige promptlengtes zonder speculatie is de gemodelleerde toename bij volle bandbreedte ÷ de gemeten toename één schatting van het aandeel. De waarde is de mediaan over de paren, apart voor dense en MoE-modellen. Paren met een gemodelleerde toename onder 0.5 ms of een gemeten afname vallen af. Een mediaan voorkomt dat één afwijkend paar de waarde bepaalt.
- **Speculatieve verhoudingen.** Het gemiddelde rond 1K ÷ de referentiemeting, per configuratie en soort prompt, met de mediaan over de configuraties als terugvaloptie.
- **Residu ρ(N).** Medianen, in lengteklassen, van wat overblijft nadat de cachegroei is afgetrokken, begrensd op 1 en geïnterpoleerd op de logaritme van de lengte.

**Waarom zo weinig parameters.** Twintig configuraties van vijftien modellen kunnen er niet veel dragen. Factoren per architectuur zijn geprobeerd en verbeterden de nauwkeurigheid op weggelaten data niet (sectie 9.9). De prijs is dat een hele klasse modellen één waarde deelt.

**Een controle met de hand.** De matrixvermenigvuldigingen van Qwen3.8-27B kosten ongeveer 48 GFLOP per prompttoken. Op de snellere build kostte elk token tussen 1K en 4K 0.32 ms, ofwel 150 TFLOP/s of 30% van de dense FP4-piek van de Spark. Beide prompts passen in één chunk, dus er valt geen gewichtsdoorloop tussen; als de gemodelleerde attention eruit wordt gehaald, blijft over dit interval ongeveer 33% voor de projecties over. De fit van v1.0 over alle lengtes geeft 38%.

### 7.5. Foutbereiken {#error-envelopes}

Elke schatting heeft een bereik dat uit eerdere fouten is opgebouwd. Het beantwoordt de vraag: tussen welke factoren lag gemeten ÷ geschat bij vergelijkbare schattingen in de middelste 80% van de gevallen?

```
lo, hi   = 10th and 90th percentile of measured ÷ estimated, over comparable held-out points
lo, hi   = at least 1 ∓ 0.10 for TTFT, 1 ∓ 0.08 for TPS
other devices:  lo^1.5, hi^1.5
TTFT range = [ max( TTFT(N) × lo , TTFT_128 ) , TTFT(N) × hi ]
TPS range  = [ TPS(N) × lo , TPS(N) × hi ]
```

<!-- RANGE_TABLE -->

| Schatting | v1.0 | v1.1, getoond in de Explorer | Fouten waar het uit komt |
| --- | --- | --- | --- |
| TTFT, MoE | ×0.90 tot ×1.38 | ×0.67 tot ×1.46 | een weggelaten model |
| TTFT, dense | ×0.90 tot ×1.20 | ×0.55 tot ×1.75 | v1.0: lengtetest, één dense model. v1.1: een weggelaten model, vier dense modellen |
| TPS, speculatie aan, eigen verhouding | ×0.87 tot ×1.08 | ×0.83 tot ×1.08 | lengtetest, opgevulde prompts |
| TPS, speculatie aan, gepoolde verhouding | ×0.78 tot ×1.08 | ×0.76 tot ×1.14 | een weggelaten model, opgevulde prompts |
| TPS, speculatie uit | ×0.92 tot ×1.08 | ×0.92 tot ×1.08 | lengtetest |

<!-- /RANGE_TABLE -->

- **Welke fouten vergelijkbaar zijn.** Gewone TPS neemt haar bereik voor elke rij uit de lengtetest. Voor de TTFT en voor speculatieve TPS met een gepoolde verhouding verkeert een rij zonder data bij lange prompts in de positie van een model dat buiten de fit is gehouden, dus het bereik komt uit die test. Bij een speculatieve rij met een eigen gemeten verhouding blijft alleen de fout van het lengtemodel over. v1.0 had één dense model en dus geen zo'n test voor de dense TTFT. Het gebruikte in plaats daarvan de lengtetest, en dat bereik bleek voor andere dense modellen veel te smal (sectie 10.3).
- **De bereiken zijn asymmetrisch,** omdat de fouten dat zijn.
- **De onderrand van de TTFT ligt nooit onder de referentiemeting.** Dat is een beleidskeuze voor vergelijkbare workloads: van een langere prompt wordt niet verwacht dat hij eerder begint te antwoorden dan een korte.
- **TPS-bereiken worden niet afgekapt op de waarde bij 128 tokens.** In de eerste meetreeks decodeerde geen enkele cel met een lange prompt zonder speculatie sneller dan haar eigen referentiemeting, maar dezelfde build kan op een andere dag tot ongeveer 4% sneller meten, en speculatieve decode kan op sommige teksten echt sneller zijn.
- **Op andere apparaten wordt het bereik verbreed** met de exponent 1.5, zodat ×0.67 tot ×1.46 verandert in ×0.55 tot ×1.76. Dat is een beleidskeuze voor scenario's, geen gemeten onzekerheid. Een gepoolde speculatieve verhouding wordt niet twee keer verbreed.

**Wat een bereik niet dekt.** Het is afhankelijk van de referentiemeting. Het bereik voor gewone decode beschrijft de fout van een paar milliseconden optellen bij een meting onder dezelfde omstandigheden, en zegt niets over een rij waarvan de engine sindsdien is veranderd. Gerekend vanuit de gepubliceerde rijen vielen maar 11 van de 31 metingen van gewone decode binnen het bereik van v1.0, tegen 25 vanuit referentiemetingen uit dezelfde sessie (sectie 10.2). Het dekt evenmin inhoud, gelijktijdigheid of een andere cacheprecisie. Het is een overzicht van eerdere fouten en geen betrouwbaarheidsinterval.

### 7.6. Een rekenvoorbeeld {#worked-example}

Gemma-4-31B in NVFP4 op één DGX Spark, met de rij die in dezelfde sessie als de lange prompts is gemeten, bij 16,384 prompttokens, in de versie in de Explorer:

<!-- WORKED_EXAMPLE -->

| Stap | Bij 128 tokens | Bij 16,384 tokens |
| --- | ---: | ---: |
| Projecties: 2 × 29.3B parameters × tokens ÷ (500 TFLOP/s × 0.179) | 84 ms | 10,698 ms |
| Attention, 10 volledige lagen: 327,680 × tokens² ÷ (125 TFLOP/s × 0.964) | 0.0 ms | 730 ms |
| Attention, 50 lagen met een venster van 1,024 tokens | 0.1 ms | 221 ms |
| Gewichtsdoorlopen: 22.4 GB per chunk ÷ (273 GB/s × 0.8) | 103 ms | 206 ms |
| **Gemodelleerde prefill** | **187 ms** | **11,854 ms** |
| **TTFT** = gemeten 113.2 ms + (11,854.2 − 186.5) ms | 113 ms (gemeten) | **11,781 ms** (bereik 6.4 tot 20.6 s) |
| Extra cachelezing per token: 0.67 GB op volledige lagen en 0.34 GB totdat de vensters vol zijn ÷ (273 GB/s × 0.862) | — | 4.29 ms |
| **TPS** = 1 ÷ (gemeten 87.03 ms + 4.29 ms) | 11.5 tok/s (gemeten) | **11.0 tok/s** (bereik 10.1 tot 11.8) |

<!-- /WORKED_EXAMPLE -->

De meting gaf 14.7 s en 10.7 tok/s. Decode zat er dichtbij, omdat 87 van de 91 ms per token van meet af aan gemeten waren. De TTFT was 25% langer dan geschat en viel binnen het bereik, omdat bijna de hele 11.8 s was gemodelleerd. Dit model zit in de fit van v1.1, dus het voorbeeld laat de rekenkunde zien en niet de nauwkeurigheid op een nieuw model. v1.0, dat er niet op is gefit, geeft 8.6 s (bijlage C).

### 7.7. Waar het schattingsmodel geen schatting geeft {#applicability}

De vergelijkingen verdelen de gewichten en de cache van een verzoek gelijk over TP, lezen ze uit het eigen geheugen van het apparaat en gaan op volgorde door de pipelinefasen. Zes van de 158 rijen in de Explorer passen niet in die beschrijving en tonen geen schatting voor lange prompts:

| Reden | Rijen |
| --- | --- |
| Een deel van het model wordt uit het host-geheugen gelezen | Qwen4-35B-A3B BF16 en Qwen3.8-Flash-Next NVFP4, beide op één RTX PRO 6000 |
| Hele experts staan op verschillende apparaten (expertparallellisme) | GLM-5.2 op acht Sparks met een context van 256K; Step-5-Preview op B300 met EP4; Step-5-Preview met DP4, waarvan de checkpoint van 650 GB geen vier volledige kopieën op elk één GPU kan zijn |
| Het vastgelegde gewichtsformaat is in strijd met de gemeten snelheid | Muse-Glimmer-30B, de gepubliceerde SGLang-rij (sectie 5.2); de nieuwe BF16-rij draagt de schatting |

Andere rijen worden getoond met een voorwaarde erbij, in het informatieteken naast de schattingscalculator van de Explorer: het gewichtsformaat is als BF16 aangenomen omdat de run het niet vastlegde; er wordt aangenomen dat één replica van een dataparallelle deployment het verzoek bedient; opzoektabellen worden niet getimed; sparse attention volgt de configuratie en geen kerneltrace.

### 7.8. Waarom dit soort model {#why-grey-box}

In de termen van systeemidentificatie is dit een **grey-boxmodel** ([Bohlin, 2006](https://link.springer.com/10.1007/1-84628-403-1)): de structuur komt uit basisprincipes, en een paar parameters worden op metingen gekalibreerd.

- **Een zuiver analytisch model** heeft alleen datasheets en vormen nodig, en beschrijft wat de hardware zou kunnen. Met elk aandeel op 1, met behoud van de gemeten referentiemeting, zat ons model er op de eerste meetreeks ongeveer een factor vijf naast en op de tweede een factor 2.4 (secties 9.8 en 10.5).
- **Een simulator op operatorniveau** gebruikt fijnmaziger timingdata uit profilering van het doelapparaat. [Vidur](https://arxiv.org/abs/2405.05465) profileert elke operator en speelt een volledige scheduler na, met latentiefouten onder 9% in zijn eigen evaluatie. [AIConfigurator](https://arxiv.org/abs/2601.06288) combineert analytische structuur met een database van gemeten operatoren. Beide vragen dat elk doelapparaat wordt geprofileerd.
- **Een regressie op alleen de metingen** geeft geen reden om te verwachten dat haar helling op een ander model klopt. De eenvoudigste, een vaste tijd per prompttoken, hoort bij onze baselines, en deed het op de TTFT even goed als het schattingsmodel.

Daartussen liggen andere analytische raamwerken. [GenZ](https://arxiv.org/abs/2406.01698) modelleert inferentieplatforms en is gevalideerd tegen hardware; [LIFE](https://arxiv.org/abs/2508.00904) voorspelt op basis van hardwarespecificaties. Analytische structuur combineren met gemeten machineparameters is in performance engineering al lang gangbaar ([Hoefler et al., 2011](https://doi.org/10.1145/2063348.2063356); [Treibig en Hager](https://arxiv.org/abs/0905.0792)). Het residu van een kalibratie behandelen als modelafwijking is standaard bij de kalibratie van computermodellen ([Kennedy en O'Hagan, 2001](https://doi.org/10.1111/1467-9868.00294)). Onze foutbereiken vervullen die rol.

**Wat is overgenomen en wat van ons is.** De mechanismen en telformules zijn gevestigd. Het verschil ten opzichte van de referentiemeting, de klassen van aandelen, de keuze van de referentiebuild, de gepoolde speculatieve correctie en het beleid voor de bereiken zijn keuzes van deze studie.

**Wat een goede fit zou laten zien.** Alleen dat de totalen kloppen. Kernels en schedulers zijn bewegende doelen: batching op iteratieniveau ([Orca](https://www.usenix.org/conference/osdi22/presentation/yu)), gepagineerde caches ([PagedAttention](https://arxiv.org/abs/2309.06180)), het delen van prefixen ([SGLang](https://arxiv.org/abs/2312.07104)) en attention-kernels ([FlashAttention-2](https://arxiv.org/abs/2307.08691), [FlashAttention-3](https://arxiv.org/abs/2407.08608), [FlashInfer](https://arxiv.org/abs/2501.01005)) veranderen allemaal de aandelen die hier zijn gefit.

### 7.9. Externe bronnen, en hoe zwaar elk ervan weegt {#sources}

| Bron | Wat ze levert | Hoe ze meetelt |
| --- | --- | --- |
| Datasheets van de apparaten | geheugen, bandbreedte, pieken | vaste invoer |
| Modelconfiguraties en bestandslijsten van checkpoints, bij vastgepinde revisies | vormen, cachegeometrie, groottes | vaste invoer (bijlage A) |
| Onze metingen op DGX Spark | TTFT en decode bij lange prompts, tellers | fit en evaluatie (secties 8–11) |
| [SemiAnalysis InferenceX](https://github.com/SemiAnalysisAI/InferenceX), via [NVIDIA's prestatiefeed](https://developer.nvidia.com/search-data/nv_inference_benchmark.json) | TTFT bij 8K tokens op B300 en RTX PRO 6000 | een vergelijking van prefill op andere apparaten (sectie 13.1) |
| [llama.cpp-benchmarks op DGX Spark](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) | decode bij een context van 0–32K op dezelfde chip | een controle van het aandeel voor het lezen van de cache met een andere engine (sectie 9.2) |
| [NVIDIA SPEED-Bench](https://huggingface.co/datasets/nvidia/SPEED-Bench) | lange echte documenten ([paper](https://arxiv.org/abs/2604.09557)) | bron van de documentprompts (sectie 8.2) |
| [Benchmarks van TensorRT Edge-LLM](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html) | timings van componenten op Spark en Thor | context |

Alleen de datasheets, de modelbestanden en onze eigen metingen komen als getal in een schatting terecht.

---

## Deel II — Wat de metingen aantonen {#part-evidence}

---

## 8. Meetmethode en data {#measurements}

### 8.1. Twee meetreeksen {#timeline}

| | Eerste meetreeks | Tweede meetreeks |
| --- | --- | --- |
| Gemeten | 1–7 december 2026 | 9–15 december 2026; één configuratie op 30 november |
| Configuraties | tien, van zes modellen, waarvan één dense | tien, van negen andere modellen, waarvan drie dense |
| Prompts | opgevuld, technische documenten, code | opgevuld; één technisch document van ongeveer 16K–18K tokens per configuratie, behalve T9 |
| Waarvoor ze dient | het schattingsmodel bouwen en v1.0 fitten | v1.0 testen op modellen waarop het niet is gefit, daarna v1.1 fitten samen met de eerste meetreeks |

### 8.2. Hoe elke meting is uitgevoerd {#measurement-method}

Alle metingen zijn gedaan met de opensource [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) tegen het OpenAI-compatibele endpoint van de engine. De tokenaantallen zijn die van de engine zelf.

**Explorer-rijen, de referentiemetingen.** Een gesloten lus bij 1, 2, 4, 8, 16, 32 en 64 gebruikers in de standaardreeks, tien rondes per niveau, korte prompts over de 100 onderwerpen van de tool, antwoorden van 128 tokens.

**Cellen met lange prompts.** Eén gebruiker, twee of drie verzoeken per cel, met de gemiddelden gerapporteerd. Een cel die alleen de TTFT meet, vraagt om 16 tokens; een cel die decode meet, om 256. Er zijn drie soorten prompts:

- **Opgevulde prompts.** Een van de 100 vragen van de tool, dan de regel "Background notes (for reference only):", en daarna de vragen van de tool in willekeurige volgorde totdat de doellengte is bereikt. De vragen zijn samen ongeveer 7K tokens lang, dus langere prompts herhalen ze in een nieuwe volgorde. Het model beantwoordt de eerste vraag. Dit is de referentieworkload van elke schatting: de eigen inhoud van de benchmark, langer gemaakt, geen natuurlijke tekst.
- **Technische documenten.** In de eerste meetreeks bij verscheidene lengtes; in de tweede één van ongeveer 16K–18K tokens per configuratie, behalve T9. Lange teksten uit de sets met lange invoer van [SPEED-Bench](https://huggingface.co/datasets/nvidia/SPEED-Bench) en uit boeken in het publieke domein, met het verzoek ze sectie voor sectie samen te vatten en elk vermeld getal te behouden.
- **Code** (alleen eerste meetreeks). Een aanvulling midden in een bronbestand, bij ongeveer 1K tokens.

**De prefix-cache buiten de deur houden.** Prefix-caching blijft aan, zoals bij serving. Elk verzoek met een lange prompt begint met een eigen unieke tag, en de opvulling wordt telkens opnieuw getrokken, zodat geen verzoek meer met een eerder verzoek deelt dan de openingstokens van het chatsjabloon. De cache- en speculatietellers van de engines worden voor en na elke cel uitgelezen.

### 8.3. De eerste meetreeks {#spark-campaign}

De configuraties zijn recente Explorer-rijen die opnieuw zijn gestart met hun gepubliceerde recipes, plus twee nieuwere builds van het dense model en één modelrevisie zonder bijpassende rij. Ze zijn gekozen om de attention-ontwerpen van 2026 te bestrijken, niet om veel modellen van één soort te dekken:

| Configuratie | Soort | Attention | Referentiemeting |
| --- | --- | --- | --- |
| Qwen3.8-27B NVFP4, 1× Spark, SGLang, DFlash2 | dense | hybride lineair, 1 op 4 lagen volledig | Explorer-rij |
| Qwen3.8-27B NVFP4, 1× Spark, vLLM v0.32 | dense | hybride lineair | Explorer-rij |
| Qwen3.8-27B NVFP4 en FP8, 1× Spark, vLLM v0.34 | dense | hybride lineair | hun eigen cellen bij 128 tokens |
| Qwen3.8-Flash-Next NVFP4, 1× Spark, SGLang, MTP | MoE | lineair, sparse met index | Explorer-rij |
| Inkling-2-Mini MXFP8, 1× Spark, vLLM, DSpark | MoE | sliding window, enkele volledig | Explorer-rij |
| MiMo-V2.6-Flash-RL FP4, 2× Spark TP2, vLLM, DFlash | MoE | sliding window, enkele volledig | Explorer-rij gemeten met de eerste meetreeks |
| MiMo-V2.6-Flash-RL FP4, 4× Spark TP4, vLLM, DFlash | MoE | sliding window, enkele volledig | Explorer-rij gemeten met de eerste meetreeks |
| MiniMax-M3.1-Flash NVFP4, 4× Spark TP4, vLLM, DSpark | MoE | sparse met index | Explorer-rij |
| DeepSeek-V4.1-Flash-1017 FP8, 4× Spark TP4, vLLM, DSpark | MoE | gecomprimeerd en sparse | geen; telt alleen mee via verschillen tussen zijn eigen cellen |

De Explorer-rijen die als referentiemeting dienen, zijn met dezelfde recipes gemeten, tussen ongeveer een week en vier maanden vóór de lange cellen. De twee MiMo-configuraties gaan uit van 128/128-runs uit de eerste meetreeks zelf, die als eigen rijen in de Explorer staan.

De draftmethoden (DFlash, DSpark, MTP) worden beschreven in sectie 9.3. De instellingen van elke run, uit het startrecord:

<!-- SOFTWARE_TABLE -->

| Configuratie | Engine | KV-cache | Prefill-chunk (tokens) | Geheugenfractie | Speculatie |
| --- | --- | --- | ---: | ---: | --- |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | SGLang-ontwikkelbuild | FP8 | 8,192 | 0.5 | DFlash2, 8 voorgesteld |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | SGLang-ontwikkelbuild | BF16 (auto) | 4,096 | 0.85 | MTP, 3 voorgesteld |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | vLLM-ontwikkelbuild | FP8 | 8,192 | 0.8 | DSpark, 7 voorgesteld |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | vLLM-ontwikkelbuild | FP8 | default | 0.85 | DFlash, 7 voorgesteld |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | vLLM-ontwikkelbuild | FP8 | default | 0.78 | DFlash, 7 voorgesteld |
| Inkling-2-Mini MXFP8, vLLM, DSpark | vLLM-ontwikkelbuild | BF16 (auto) | default | 0.75 | DSpark, 7 voorgesteld |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | vLLM-ontwikkelbuild | BF16 (auto) | 8,192 | 0.8 | DSpark, 5 voorgesteld |
| Qwen3.8-27B NVFP4, vLLM v0.32 | vLLM 0.32.0 | BF16 (auto) | default | 0.7 | geen |
| Qwen3.8-27B NVFP4, vLLM v0.34 | vLLM 0.34.0 | BF16 (auto) | 8,192 | 0.5 | geen |
| Qwen3.8-27B FP8, vLLM v0.34 | vLLM 0.34.0 | BF16 (auto) | 8,192 | 0.5 | geen |

<!-- /SOFTWARE_TABLE -->

"Auto" is het activatietype van het model, BF16, wat het aantal cachebytes dat per stap wordt gelezen verdubbelt. "Default" betekent dat de run geen prefillbudget instelde en dat het eigen budget van de engine niet is gelogd; het schattingsmodel neemt daar 8,192 tokens aan. Bij MiMo op TP4 draaide een van de vier Sparks in elke sessie een andere build van hetzelfde engine-image.

**Wat is getest.** Elke test varieert iets wat het 128/128-protocol vast houdt:

| Test | Instellingen | Waarvoor hij dient |
| --- | --- | --- |
| Prefillladder | één gebruiker; 1K tot 64K tokens; antwoorden van 16 tokens | de prefillaandelen |
| Decode op diepte | één gebruiker bij 1K en 32K; antwoorden van 256 tokens; speculatie uit | de aandelen voor het lezen van de cache |
| Speculatie aan en uit | een herstart met de draft verwijderd | het nettovoordeel van de draft |
| Acceptatieladder | speculatie aan; 1K tot 64K; tellers uitgelezen | opgeleverde tokens per cyclus |
| Soorten prompts bij ~1K | opgevuld, documenten, code | hoe sterk de verhouding afhangt van de inhoud |
| TP2 tegenover TP4 | één model en recipe op twee en vier Sparks | nettoschaling |
| Tegelijk binnenkomen | vier gebruikers × 16K; acht gebruikers × 8K | interferentie; niet gebruikt door het schattingsmodel |
| Controles van de referentiemeting | cellen van 128 tokens met een unieke prefix; het Explorer-protocol bij één en acht gebruikers | hoe de lange cellen zich tot de rijen verhouden |

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-coverage.svg' | relative_url }}" alt="Een raster van tien configuraties bij twaalf kolommen met promptlengtes, dat per cel laat zien of die is gemeten met speculatie aan, uit of beide, is uitgesloten met een vastgelegde oorzaak, of geen resultaat heeft" width="820"/></p>
<sub><i>Figuur 14. Wat de eerste meetreeks heeft gemeten, per configuratie, soort prompt en lengte.</i></sub>

**Cache-hits.** Over alle cellen tonen de tellers dat 3% van de prompttokens uit de cache kwam, en in afzonderlijke cellen 0–27%. Ze omvatten niet-gemeten testverzoeken, dus ze zijn niet toe te wijzen aan afzonderlijke gemeten verzoeken. Negen cellen van een acceptatieladder van 2 december hadden 6–27%; hun tellers worden gebruikt, hun timings niet. Op MiMo bij TP4 bij 16K deed de acceptatiecel met 27% hits er 5.39 s over tot haar eerste token, en de behouden prefillcel van dezelfde dag, met 7%, 5.36 s.

**Een geheugenbewaking.** Vroege cellen met acht gebruikers bij 32K tokens hadden maar ongeveer 2 GB nodig van een cachepool van 1.2 miljoen tokens, en putten toch het geheugen van de host uit totdat de Spark niet meer reageerde. De meetopstelling leest nu de pool van de engine en het vrije host-geheugen uit, slaat lange cellen met meerdere gebruikers over onder 14 GiB vrij geheugen en stopt een cel onder 6 GiB. Gewone vLLM-builds van Qwen3.8-27B lieten een Spark ook drie keer onbereikbaar achter bij 32K–64K tokens, zonder een fout in de logs, dus voor die builds bestaat geen opgevulde cel van 64K.

**Een audit van trage resultaten.** Een trage meting verlaagt een aandeel en maakt elke schatting die erop rust pessimistisch. Het fitprogramma markeert daarom alles wat meer dan 10% trager is dan zijn klasse, dan de snelste build van zijn model, dan de rest van zijn eigen configuratie, of dan zijn eigen decode bij een korte prompt plus het gemodelleerde lezen van de cache. De drempel ligt boven de gebruikelijke spreiding binnen een sessie en onder de spreiding tussen sessies. Elke markering vraagt om een vastgelegde oorzaak en actie. Een markering is geen uitsluiting: alleen trage punten schrappen zou de schattingen de andere kant op scheeftrekken. Vier cellen zijn uitgesloten omdat hun TTFT kwam van de eerste verzoeken na een start (twee van Inkling-2-Mini bij 1K, twee van Qwen3.8-Flash-Next zonder speculatie bij 1K en 4K). Sectie 9.7 laat zien hoe de scores veranderen als trage eerste verzoeken overal worden verwijderd.

### 8.4. Hoeveel de metingen variëren {#variation}

Elke cel bevat twee of drie verzoeken. De tabel geeft de spreiding tussen het snelste en het traagste:

<!-- SPREAD_TABLE -->

| Configuratie | Cellen | Verzoeken per cel | TTFT max ÷ min, opgevuld (mediaan) | TTFT max ÷ min, documenten en code (mediaan) | ITL max ÷ min (mediaan) | Breedste TTFT-cel |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 19 | 2–3 | ×1.02 | ×1.20 | ×1.22 | ×1.41 (echt document, 1,008 tokens, speculatie aan) |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 25 | 2–3 | ×1.06 | ×1.14 | ×1.11 | ×10.93 (opgevuld, 4,030 tokens, speculatie uit; TTFT uitgesloten van fit en validatie) |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 10 | 2 | ×1.02 | — | ×1.08 | ×1.50 (opgevuld, 1,014 tokens, speculatie uit) |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 23 | 2–3 | ×1.02 | ×1.19 | ×1.27 | ×1.74 (opgevuld, 994 tokens, speculatie uit) |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 21 | 2–3 | ×1.02 | ×1.22 | ×1.30 | ×2.19 (echt document, 941 tokens, speculatie aan) |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 7 | 2 | ×1.03 | — | ×1.05 | ×2.44 (opgevuld, 1,016 tokens, speculatie uit; TTFT uitgesloten van fit en validatie) |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | 7 | 2–3 | ×1.02 | ×1.24 | ×1.05 | ×1.95 (echt document, 909 tokens, speculatie aan) |
| Qwen3.8-27B NVFP4, vLLM v0.32 | 7 | 3 | ×1.01 | ×1.13 | ×1.00 | ×1.37 (echt document, 3,826 tokens, speculatie uit) |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 10 | 3 | ×1.02 | ×1.14 | ×1.00 | ×1.32 (echt document, 33,683 tokens, speculatie uit) |
| Qwen3.8-27B FP8, vLLM v0.34 | 8 | 3 | ×1.02 | ×1.15 | ×1.00 | ×1.28 (echt document, 33,684 tokens, speculatie uit) |
| **Alle** | | | **×1.02** | **×1.15** | | |

<!-- /SPREAD_TABLE -->

Sommige configuraties zijn ook in meer dan één sessie gemeten. Een herhaling telt alleen als zodanig met dezelfde checkpoint, hetzelfde containerimage en dezelfde start- en apparaatinstellingen. Een ander image, een andere engineversie, een andere energiemodus of een andere kloklimiet maakt er een andere configuratie van, en het effect daarvan is geen meetvariatie. Uit deze herhalingen:

| Grootheid | Binnen een cel | Tussen sessies | Kleinste verschil dat we interpreteren |
| --- | --- | --- | --- |
| TTFT, opgevulde prompts van 4K tokens of meer | ongeveer 1% | onder 5% in de meeste herhalingen; één start 12–14% trager | ongeveer 5% |
| TTFT, prompts van 1K en 128 tokens | 2–6% | ongeveer 2% voor de cellen van 128 tokens | ongeveer 15% |
| Gewone decode, tijd per token | 0.2% | tot 4% tussen dagen | ongeveer 4% |
| Speculatieve decode, tijd per token | 12% opgevuld, 21% documenten | 1–16% | ongeveer 20% |

Drie mechanismen verklaren het grootste deel:

- **Klok en vermogen.** Binnen vaste instellingen verschuift de driver de GPU-klok met belasting, temperatuur en vermogen. Een DGX Spark op standaardinstellingen draait tussen ongeveer 0.6 en 3.0 GHz, en volgens zijn tellers zit hij onder zware belasting een groot deel van de tijd op de vermogenslimiet ([NVML clock event reasons](https://docs.nvidia.com/deploy/nvml-api/group__nvmlClocksEventReasons.html)). [Jetson Thor](https://docs.nvidia.com/jetson/archives/r39.2.1/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonThor.html) gedraagt zich binnen zijn energiemodus net zo. NVIDIA's [richtlijnen voor metingen](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_performance_measurement_methodology_guidelines.html) merken op dat standaardinstellingen voor het vermogen meer variëren dan vastgezette klokken. Dat raakt prefill veel meer dan decode.
- **Opwarmen.** 13 van de 137 cellen, waarvan 12 op MoE-modellen, bevatten één verzoek dat 1.2 tot 11 keer zo traag is als de andere. Zulke cellen zijn bijna altijd de eerste na een start.
- **Inhoud.** Speculatieve decode varieert met de gegenereerde tekst.

Tussen sessies gingen drie gevallen boven 5%. Qwen3.8-27B op SGLang deed in de eerste sessie 10.2 s en 54.2 s over 16K en 64K, en in de tweede 9.0 s en 48.3 s. Qwen3.8-Flash-Next, dat een embeddingtabel van 47.7 GiB op schijf houdt, had in één cel van 4K twee trage verzoeken van de drie. MiMo op TP4 deed 1.68 s en 1.46 s over 4K.

Bij de TTFT voor lange prompts zijn de fouten van het schattingsmodel een veelvoud van deze variatie. Bij gewone decode zijn ze ongeveer even groot, en een groot deel van het speculatieve bereik is de ruis van twee of drie verzoeken. De bereiken bevatten deze variatie één keer en worden er niet voor verbreed. De paper trekt geen conclusie uit een verschil onder de laatste kolom van de tabel, in de geest van [Kalibera en Jones](https://doi.org/10.1145/2464157.2464160) en [Hoefler en Belli](https://doi.org/10.1145/2807591.2807644).

### 8.5. Onder welke omstandigheden een referentiemeting is gedaan {#matched-anchors}

De TTFT bij 128 tokens van een rij kan prompts bevatten die deels uit de prefix-cache komen, en haar prompts zijn korter dan hun naam. Een cel van 128 tokens met een unieke prefix, gemeten met dezelfde build in dezelfde sessie als de lange cellen, laat het verschil zien:

<!-- BRIDGE_TABLE -->

| Configuratie | Gepubliceerde rij | Explorer-protocol, met de eerste meetreeks | Cel van 128 tokens met unieke prefix | Unieke prefix ÷ referentiemeting |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 302 ms | — | 334 ms | ×1.11 |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 378 ms | 386 ms | 499 ms | ×1.29 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 303 ms | 265 ms | 407 ms | ×1.54 |
| Qwen3.8-27B NVFP4, vLLM v0.32 | 155 ms | — | 178 ms | ×1.15 |

<!-- /BRIDGE_TABLE -->

De cellen met een unieke prefix duurden 11–54% langer, terwijl op MiMo het eigen protocol van de Explorer, opnieuw gedraaid, binnen 13% van de gepubliceerde rijen uitkwam. De promptlengte verklaart het grootste deel van het verschil op losse Sparks: de prompts van het protocol telden 61–74 tokens en die met een unieke prefix 133–140. Op MiMo blijft een groter deel over, dat hergebruik van de cache zou kunnen verklaren.

Het schattingsmodel neemt elke referentiemeting zoals ze is gemeten en behandelt haar als 128 tokens. Bij de gefitte prefillsnelheden zijn de ontbrekende 60 tokens ongeveer 15–30 ms waard. Sectie 9.9 herhaalt de TTFT-scores met de cellen met een unieke prefix als referentiemeting.

### 8.6. De tweede meetreeks {#test-set}

De modellen zijn gekozen volgens drie regels: geen ervan zit in de eerste meetreeks; voor elk bestaat een gepubliceerde rij op DGX Spark; en samen dekken ze wat de methode claimt, met een voorkeur voor nieuwere modellen.

| | Bijbehorende Explorer-rij | Wat deze dekt |
| --- | --- | --- |
| T1 | Gemma-4-31B NVFP4, 1× Spark, vLLM | dense, sliding window van 1,024 |
| T2 | Qwen3-4B NVFP4, 1× Spark, vLLM | dense, alleen volledige attention |
| T3 | Muse-Glimmer-30B, 1× Spark, SGLang | dense, sliding window van 2,048, BF16 |
| T4 | Gemma-4-26B, 1× Spark, vLLM, MTP | MoE, sliding window van 1,024, FP16, speculatief |
| T5 | Qwen3.6-35B-A3B FP8, 1× Spark, vLLM, MTP | MoE, lineair hybride, speculatief |
| T6 | gpt-oss-120b MXFP4, 1× Spark, vLLM | MoE, sliding window van 128 |
| T7 | Gemma-4-31B NVFP4, 2× Spark TP2, vLLM | het model van T1 op twee Sparks |
| T8 | Qwen3.5-397B-A17B INT4, 4× Spark TP4, vLLM | MoE, lineair hybride, vier Sparks |
| T9 | GLM-5.3-Flash FP8, 4× Spark TP4, SGLang, DFlash2 | MoE, lineair en sparse met index, speculatief |
| T10 | Qwen3-Coder-30B-A3B NVFP4, 1× Spark, vLLM | MoE, alleen volledige attention |

T1 en T7 zijn één model en tellen in elk cijfer per model als één. De set laat zien hoe de methode zich over deze selectie laat overdragen. Ze isoleert niet het effect van één kenmerk, omdat engine, formaat en attention samen variëren.

**Eén sessie per configuratie,** met een FP8-cache en chunks van 8,192 tokens, de standaardinstellingen van de Explorer:

- **De referentiemeting:** het Explorer-protocol, gemiddelde bij één gebruiker. Elk van deze runs is nu een rij in de Explorer.
- **Een overbruggingscel:** een prompt van 128 tokens met een unieke prefix.
- **Opgevulde cellen** bij nominaal 1K, 4K, 16K en 32K tokens, en 64K voor MoE-modellen, met elk drie verzoeken en precies 256 output-tokens. Dense modellen stoppen bij 32K, omdat dense prefill bij 64K in de eerste meetreeks Sparks had laten vastlopen; de dense modellen van deze meetreeks hebben dus geen meting voorbij 32K.
- **Eén technisch document** van ongeveer 16K–18K tokens, voor elke configuratie behalve T9.
- **Voor T4 en T5** een herstart zonder speculatie en een herhaling van de cellen van 1K, 16K, 32K en 64K.

T9 is op 30 november gemeten bij 1K, 8K en 32K tokens met antwoorden van 1,024 tokens; zijn schattingen gebruiken die antwoordlengte.

| | Engine | Geheugenfractie | Speculatie | Checkpointrevisie |
| --- | --- | ---: | --- | --- |
| T1 | vLLM, nightly communitybuild 0.30.1rc1 | 0.5 | geen | `254f13461ffb` |
| T2 | vLLM 0.34.0 | 0.4 | geen | `7009563e02c4` |
| T3 | SGLang 0.5.20 | 0.5 | geen | `1297fd7dfeac` |
| T4 | vLLM 0.34.0 | 0.6 | MTP, 3 tokens | `4d7ae4984b7d` |
| T5 | vLLM 0.22.1 | 0.4 | MTP, 3 tokens | `c653bba46dfa` |
| T6 | vLLM 0.34.0 | 0.7 | geen | `b5c939de8f75` |
| T7 | vLLM, nightly communitybuild 0.30.1rc1, TP2 | 0.5 | geen | `254f13461ffb` |
| T8 | vLLM 0.34.0, TP4 via een 200G-switch | 0.8 | geen | `5d1728a2094d` |
| T9 | SGLang, TP4; build niet vastgelegd | niet vastgelegd | DFlash2, 7 tokens | `eb9eb208eb0d` |
| T10 | vLLM 0.34.0 | 0.6 | geen | `c24333e4f026` |

**Wat u over deze metingen moet weten:**

- **Alles draaide op normale snelheid.** Na herstel van een vastloper draaiden sommige Sparks twee tot drie keer zo traag als normaal, zonder een fout te melden. Vijf configuraties die in die toestand waren gemeten, zijn volledig opnieuw gemeten op Sparks waarvan de reken- en geheugensnelheid eerst was gecontroleerd, en alleen die runs worden gebruikt.
- **Geen enkele prompt komt uit de prefix-cache.** De huidige versie van de tool begint elke prompt met een unieke tag. De referentiemetingen tellen 86–140 prompttokens.
- **Geen enkele cel is uitgesloten.** Een fout, een te kort antwoord, een uitgevallen node of meer dan 5% gecachete prompttokens zou een reden zijn geweest.

---

## 9. De eerste meetreeks: gedrag, en hoe v1.0 erop scoort {#first-batch}

Secties 9.1 tot en met 9.5 doen verslag van wat de eerste meetreeks heeft gemeten. Secties 9.6 tot en met 9.9 laten zien hoe v1.0, dat erop is gebouwd, scoort wanneer delen ervan buiten de fit worden gehouden.

### 9.1. Prefill {#measured-prefill}

TTFT per promptlengte, gemiddelden van de herhalingen met de speculatie-instelling van de rij:

<!-- PREFILL_TABLE -->

| Configuratie | 128 (referentiemeting) | 1K | 4K | 16K | 32K | 64K | Aandeel van de referentiemeting in de TTFT bij 4K |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2, speculatie aan | 0.23 s | 0.50 s | 1.88 s | 9.57 s | 22.80 s | 51.23 s | 12% |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP, speculatie aan | 0.30 s | 0.66 s | 2.27 s | 7.18 s | 14.69 s | 29.21 s | 13% |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark, speculatie aan | 0.49 s | 0.62 s | 1.69 s | 7.08 s | 13.59 s | 27.85 s | 29% |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash, speculatie aan | 0.39 s | 0.74 s | 2.42 s | 10.39 s | 22.64 s | 54.00 s | 16% |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash, speculatie aan | 0.26 s | 0.48 s | 1.57 s | 5.48 s | 11.40 s | 26.40 s | 17% |
| Inkling-2-Mini MXFP8, vLLM, DSpark, speculatie aan | 0.36 s | — | 2.68 s | 5.79 s | 12.32 s | 26.53 s | 13% |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 0.12 s | 0.32 s | 1.29 s | 5.79 s | 13.39 s | — | 10% |
| Qwen3.8-27B FP8, vLLM v0.34 | 0.17 s | 0.48 s | 1.83 s | 7.96 s | — | — | 9% |

<!-- /PREFILL_TABLE -->

- **Vanaf 4K tokens groeit de TTFT grofweg evenredig met de lengte.**
- **Het dense 27B-model buigt omhoog,** doordat zijn lagen met volledige attention hun kwadratische term toevoegen. Op de SGLang-build kostte elk extra prompttoken 0.30 ms tussen 128 en 1K tokens, 0.45 ms tussen 1K en 4K, 0.63 ms tussen 4K en 16K, 0.81 ms tussen 16K en 32K en 0.87 ms tussen 32K en 64K.
- **MiniMax-M3.1-Flash en Qwen3.8-Flash-Next blijven bijna recht,** op ongeveer 0.40–0.46 ms per prompttoken van 4K tot 64K. De MiMo-builds en Inkling-2-Mini, die naast hun lagen met venster-attention enkele lagen met volledige attention behouden, buigen ook omhoog.
- **Geen van beide snelle benaderingen vanuit 128 tokens werkt.** Voor het dense 27B-model bij 4K geeft de TTFT bij 128 tokens evenredig met de lengte opschalen 7.4 s, vier keer te lang; haar gelijk houden geeft 0.23 s, acht keer te kort.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-ttft-vs-length.svg' | relative_url }}" alt="Tien log-logpanelen van de TTFT tegen de promptlengte van 128 tot ongeveer 74K tokens; de TTFT stijgt over de gemeten lengtes van elke configuratie, en de configuraties die bij 64K zijn gemeten, doen er daar ongeveer 25 tot 60 seconden over" width="820"/></p>
<sub><i>Figuur 15. Gemeten TTFT bij één gebruiker tegen de promptlengte op DGX Spark, één paneel per configuratie. Gevulde markeringen zijn opgevulde prompts, open markeringen documenten en code; blauw is speculatie uit, oranje aan; grijze markeringen zijn de andere configuraties.</i></sub>

**De referentiebuild voor dense prefill.** De gewone vLLM-v0.34-build van Qwen3.8-27B prefillt 1.46–1.70 keer zo snel als de speculatieve SGLang-build: 13.4 s tegenover 22.8 s bij 32K. De twee serveren verschillende NVFP4-checkpoints (26.4 en 21.9 GB), dus in het verschil lopen engine, speculatie en checkpoint door elkaar. De voorsprong houdt op documenten stand tot en met de langste prompt:

| Build | 17,854 tokens | 36,889 tokens | 74,520 tokens |
| --- | --- | --- | --- |
| NVFP4, vLLM v0.34 | 6.42 s | 15.4 s | 39.1 s |
| FP8, vLLM v0.34 | 8.61 s | 19.8 s | 48.3 s |
| NVFP4, SGLang, DFlash2 | 9.63 s | 22.7 s | 57.0 s |

De twee vLLM-builds maken ook onderscheid tussen de gewichtsformaten. Als de hele toename van 1K naar 4K aan de matrixvermenigvuldigingen wordt toegerekend, haalde FP8 ongeveer 44% van de FP8-piek en NVFP4 ongeveer 30% van de FP4-piek. Het schattingsmodel hanteert daarom twee dense aandelen.

**Speculatie verandert prefill niet consistent.** TTFT met speculatie aan ÷ uit, bij overeenkomende lengtes:

<!-- SPEC_PREFILL_TABLE -->

| Configuratie | 1K | 4K | 16K | 32K | 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | ×1.14 | ×1.03 | ×1.07 | ×1.16 | ×1.07 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | — | — | ×0.97 | ×0.88 | ×1.03 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | ×0.85 | — | — | ×0.94 | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | ×0.94 | ×0.99 | ×1.40 | ×1.36 | ×1.32 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | — | ×1.15 | ×1.10 | — | ×0.95 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | — | — | — | ×0.97 | — |

<!-- /SPEC_PREFILL_TABLE -->

Op MiMo bij TP2 ligt ze vanaf 16K tokens 32–40% hoger, en op Qwen3.8-27B tot 16%, wat past bij de eigen prefill van de draft. De verhoudingen onder 1 weerspiegelen variatie tussen verzoeken, vooral in de cellen zonder speculatie. Omdat het effect niet consistent is, wordt het niet gemodelleerd: elke schatting houdt de speculatie-instelling van haar rij aan, en de TTFT wordt alleen gescoord op cellen met die instelling.

### 9.2. Decode op diepte {#decode-at-depth}

Eén gebruiker decodeerde 256 tokens na een prompt van ongeveer 1K en een van ongeveer 32K tokens, met speculatie uit. Voor twee vLLM-builds is de lange prompt een document van 36,889 tokens, en voor v0.32 is de korte 958 tokens code:

<!-- DECODE_DEPTH_TABLE -->

| Configuratie | KV-cache (zoals gedraaid) | ITL rond 1K, speculatie uit | ITL rond 32K, speculatie uit | Verandering | Gemodelleerde toename van de KV-lezing |
| --- | --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | FP8 | 89.8 ms | 94.3 ms | +5.0% | +4.3 ms |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | BF16 | 59.0 ms | 59.7 ms | +1.2% | +0.4 ms |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | FP8 | 33.3 ms | 35.8 ms | +7.5% | +2.4 ms |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | FP8 | 37.7 ms | 38.8 ms | +2.9% | +1.7 ms |
| Inkling-2-Mini MXFP8, vLLM, DSpark | BF16 | 25.4 ms | 29.5 ms | +16.1% | +4.9 ms |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | BF16 | 65.0 ms | 64.9 ms | −0.2% | +0.5 ms |
| Qwen3.8-27B NVFP4, vLLM v0.32 | BF16 | 106.1 ms | 111.9 ms | +5.5% | +9.7 ms |
| Qwen3.8-27B NVFP4, vLLM v0.34 | BF16 | 79.2 ms | 88.7 ms | +12.0% | +8.6 ms |
| Qwen3.8-27B FP8, vLLM v0.34 | BF16 | 124.6 ms | 135.5 ms | +8.7% | +9.7 ms |

<!-- /DECODE_DEPTH_TABLE -->

- **Modellen die een kleine index lezen, worden nauwelijks trager** (Qwen3.8-Flash-Next, DeepSeek-V4.1-Flash), zoals hun geometrie voorspelt.
- **De vertraging bij dense volgt de cacheprecisie.** De drie vLLM-builds met een BF16-cache vertraagden met 5.8–10.9 ms, de SGLang-build met een FP8-cache met 4.5 ms. Gerekend met de bytes die elke run werkelijk las, wijzen de drie builds met consistente paren op vergelijkbare aandelen van de bandbreedte, 0.79–0.85.
- **Eén paar beslaat twee sessies.** De cellen van v0.32 zijn gemeten op 3 en 7 december, en tussen die dagen daalde de stap bij 128 tokens van dezelfde build met 3.9 ms. Zoals gemeten vertraagde het paar minder dan de volle datasheetbandbreedte toestaat; gecorrigeerd voor die verschuiving geeft het 0.89. Dat is een van de redenen waarom de fit een mediaan neemt: over alle 15 dense paren is die 89% van de datasheetbandbreedte.
- **MoE-decode vertraagde meer dan de cachebytes verklaren.** Over de paren die de fit gebruikt, vertraagden deze MoE-modellen 2.2–2.7 keer zoveel als het lezen van hun bytes bij volle bandbreedte zou kosten, een mediaan aandeel van 39%. Met de modellen van de tweede meetreeks wordt het aandeel 82%, dus de lage waarde hoorde bij deze modellen en niet bij MoE in het algemeen.

**Een andere engine als controle.** De [gepubliceerde tabel](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) van llama.cpp geeft gpt-oss-120b op dezelfde chip 58.7 tok/s met een lege context en 42.8 tok/s bij 32K, 6.3 ms meer per token. Met de standaard 16-bits cache komt dat overeen met een aandeel van ongeveer 0.70, tussen de twee waarden die hier voor MoE-modellen zijn gefit: 0.39 in v1.0 en 0.82 in v1.1. Een andere engine heeft andere attention-kernels, dus dit begrenst hoe ver het aandeel reikt en bevestigt het niet.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-decode-vs-context.svg' | relative_url }}" alt="Tien panelen van de procentuele verandering in de tijd per token tegen de context; de meeste blijven tot 64K binnen 10%, de dense builds van Qwen3.8-27B met een 16-bits cache stijgen ongeveer 16–27% op documenten van 74K tokens" width="820"/></p>
<sub><i>Figuur 16. Gemeten verandering in de decodetijd per token met speculatie uit, tegen de context, ten opzichte van de cel met de kortste context van elke configuratie.</i></sub>

### 9.3. Speculatieve decodering {#measured-speculation}

**Aan tegenover uit bij 1K tokens,** uit gepaarde runs met de draft aan en uit. De tokens per cyclus zijn gemiddelden van de enginetellers, voor Qwen3.8-Flash-Next uit de log van de engine, en de versnelling is de verhouding tussen de twee ITL's:

<!-- SPEC_ONOFF_TABLE -->

| Configuratie | Tokens per stap | ITL, speculatie uit | ITL, speculatie aan | Versnelling |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 4.22 | 89.8 ms | 29.2 ms | 3.08× |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 2.46 | 25.4 ms | 22.6 ms | 1.12× |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 2.45 | 59.0 ms | 38.5 ms | 1.53× |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 2.30 | 33.3 ms | 33.8 ms | 0.99× |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 2.06 | 37.7 ms | 44.3 ms | 0.85× |

<!-- /SPEC_ONOFF_TABLE -->

- **Het dense model wint een factor drie.** Het levert 4.22 tokens per cyclus op, en een cyclus duurt 1.37 keer zo lang als een gewone stap.
- **De MoE-modellen winnen minder, en twee helemaal niets.** Qwen3.8-Flash-Next wint 53% met drie voorgestelde tokens en Inkling-2-Mini 12%; MiniMax en MiMo bij TP2 komen op 0.99× en 0.85×. Een cyclus controleert de voorgestelde posities samen en leest de vereniging van hun experts: voor zeven drafts plus één positie zijn dat bij uniforme routering ongeveer 28 van de 128 experts per laag in plaats van 4 op MiniMax, en 57 van de 256 in plaats van 8 op MiMo. [Cascade](https://arxiv.org/abs/2506.20675) mat dat MoE-verificatie 2–3 keer zo lang duurt als een normale stap.

De drafts zijn DFlash en DFlash2, die met een klein diffusiemodel een blok tokens voorstellen ([DFlash](https://arxiv.org/abs/2602.06036)); [DSpark](https://arxiv.org/abs/2607.05147), dat daar scheduling op basis van zekerheid aan toevoegt; en heads voor multi-token prediction (MTP), geïntroduceerd in [DeepSeek-V3](https://arxiv.org/abs/2412.19437).

**De tokens per cyclus dalen niet gestaag met de lengte:**

<!-- TOKENS_PER_STEP_TABLE -->

| Configuratie | 1K | 4K | 16K | 32K | 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 4.22 | 4.02 | 3.92 | 3.58 | 4.02 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 2.45 | 2.48 | 2.52 | 2.55 | 2.52 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 2.30 | 2.16 | 2.48 | 2.19 | 2.53 |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 2.06 | 2.09 | 2.57 | 2.27 | 2.56 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 2.39 | 2.16 | 2.73 | 2.16 | 2.58 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 2.46 | — | — | 2.87 | — |

<!-- /TOKENS_PER_STEP_TABLE -->

Ze beschrijven de bemonsterde prompts. [SPEED-Bench, bijlage H](https://arxiv.org/html/2604.09557v2#A8) rapporteert een EAGLE-3-drafter voor een Llama-model van 70B die op één workload tussen 1K en 8K daalt van 2.93 naar 1.19 tokens per cyclus; deze drafts deden dat niet.

**Tijd per token bij ongeveer 1K tokens, ten opzichte van de rij bij 128 tokens.** Dit is de verhouding r uit sectie 5.8, per soort prompt:

<!-- SPEC_RATIO_TABLE -->

| Configuratie | Benchmarkprompts, langer gemaakt | Technische documenten | Code |
| --- | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 1.52 | 1.69 | 1.98 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 1.16 | 1.31 | 1.63 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 1.18 | — | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 1.22 | 0.79 | 0.96 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 1.35 | 1.00 | 1.30 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 1.08 | — | — |
| **Mediaan** | **1.20** | **1.16** | **1.46** |

<!-- /SPEC_RATIO_TABLE -->

Elke configuratie decodeerde op opgevulde prompts trager dan in haar rij. Documenten gingen beide kanten op: MiMo op twee Sparks decodeerde ze 27% sneller dan zijn rij, aannemelijk omdat de gevraagde samenvatting uit de tekst overneemt, terwijl Qwen3.8-27B 69% meer tijd per token nodig had. Een mediaan van zulke verhoudingen beschrijft geen enkel model, dus de Explorer toont alleen een documentcijfer voor configuraties die met documenten zijn gemeten.

Wat bij langere prompts overblijft nadat de gemodelleerde cachegroei is verwijderd, is klein. Deze factoren zijn runtime-residuen en geen acceptatieverhoudingen:

<!-- SPEC_RESIDUAL_TABLE -->

| Lengteklasse van de prompt | Runtime-residufactor ρ(N) |
| --- | ---: |
| 1,024 | 1.000 |
| 4,096 | 0.998 |
| 16,384 | 0.963 |
| 32,768 | 0.955 |
| 65,536 | 0.974 |

<!-- /SPEC_RESIDUAL_TABLE -->

Twee waarnemingen bij documenten op lengte. Met speculatie aan bleef het dense 27B-model van 1K tot 74K tokens tussen 26 en 31 tok/s, en bleef zijn TTFT binnen ongeveer 11% van die bij opgevulde prompts van dezelfde nominale lengte. Op Qwen3.8-Flash-Next duurde de prefill van documenten van 4K tot 64K 43–55% langer dan die van opgevulde prompts van dezelfde nominale lengte (zonder de trage cel van 4K uit sectie 8.4), en in één herhaling bij 16K twee keer zo lang, hoewel de documenten maar 6–14% langer waren; echte tekst raakt waarschijnlijk veel meer rijen van de embeddingtabel op schijf.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-spec-ratio.svg' | relative_url }}" alt="Zes panelen van de speculatieve verhouding van de tijd per token tegen de promptlengte; opgevulde prompts liggen op 1.1 tot 1.8 keer de referentiemeting, de documenten van MiMo rond of onder 1 bij ongeveer 1K tokens en tot ongeveer 1.55 bij langere lengtes, en Qwen3.8-27B met SGLang ruim boven 1" width="820"/></p>
<sub><i>Figuur 17. Gemeten decodetijd per token met speculatie aan ÷ de waarde van de rij bij 128 tokens, tegen de promptlengte. Opgevulde prompts gevuld, documenten en code open; de band markeert een factor 1.2.</i></sub>

### 9.4. Twee Sparks tegenover vier {#measured-tp}

| MiMo-V2.6-Flash-RL, één gebruiker, speculatie aan | 2× Spark TP2 | 4× Spark TP4 | Versnelling |
| --- | --- | --- | --- |
| TTFT bij 4K | 2.42 s | 1.57 s | 1.54× |
| TTFT bij 16K | 10.39 s | 5.48 s | 1.90× |
| TTFT bij 64K | 54.00 s | 26.40 s | 2.05× |
| Decode bij 1K | 22.6 tok/s | 37.5 tok/s | 1.66× |
| Decode bij 128 tokens (gepubliceerde Explorer-rijen) | 30.8 tok/s | 47.9 tok/s | 1.55× |

De TTFT bij lange prompts halveert bijna, zoals figuur 7 laat zien voor verkeer dat wegvalt onder het rekenwerk. Decode wint minder, omdat elk token op elke laag nog steeds de latentie van het netwerk betaalt. Het paar meet de nettoschaling: rekenwerk, kernels en communicatie veranderen allemaal tegelijk.

### 9.5. Tegelijk binnenkomen {#measured-arrivals}

| Configuratie | Eén gebruiker | Vier gebruikers × 16K, tegelijk binnengekomen | Acht gebruikers × 8K |
| --- | --- | --- | --- |
| Qwen3.8-27B, 1× Spark, SGLang | TTFT 9.57 s bij 16K; ITL 29.2 ms bij 1K | TTFT 29.0 s; ITL 62.0 ms | TTFT 28.2 s; ITL 86.4 ms (zonder speculatie: 20.5 s, 149 ms) |
| Qwen3.8-Flash-Next, 1× Spark | TTFT 7.18 s; ITL 38.5 ms | TTFT 18.8 s; ITL 100 ms | TTFT 20.8 s; ITL 124 ms |
| MiMo-V2.6-Flash-RL, 4× Spark TP4 | TTFT 5.48 s; ITL 26.7 ms | TTFT 13.7 s; ITL 68.8 ms | TTFT 12.2 s; ITL 92.1 ms |
| Inkling-2-Mini, 1× Spark | TTFT 5.79 s; ITL 22.6 ms | TTFT 15.3 s; ITL 54.8 ms | TTFT 14.7 s; ITL 84.4 ms |

Vier prompts van 16K die tegelijk binnenkwamen, wachtten 2.5–3.0 keer zo lang op hun eerste token als één prompt alleen, omdat één prefill de rekenkracht al vult. Zodra ze allemaal decodeerden, draaide elk op 0.39–0.47 van zijn snelheid bij één gebruiker. De ITL's bij één gebruiker zijn gemeten bij 1K tokens, dus in die laatste verhoudingen zitten belasting en context samen.

### 9.6. Twee tests, één maatstaf {#scoring}

Twee tests houden cellen buiten de fit en schatten ze daarna:

- **Lengte.** Elke gefitte waarde komt van prompts van hoogstens 18K tokens, en prompts van nominaal 32K en meer (30,000 tokens of meer) worden voorspeld. Dit test of de eigen kortere prompts van een configuratie zich laten doortrekken naar langere.
- **Overdracht naar een heel model, of leave-one-out.** Telkens wordt één model met al zijn builds, groottes, verhoudingen en tellers weggelaten, wordt de rest opnieuw gefit, en wordt elke cel van ongeveer 1K tokens en meer (900 of meer) voorspeld uit alleen de referentiemeting bij 128 tokens. Dit is de situatie van vrijwel elke rij in de Explorer.

De referentiemeting is de Explorer-rij van de configuratie of, voor een build waarmee de rij niet is gemeten, de eigen cel van die build bij 128 tokens. Gewone decode op een configuratie waarvan de rij met speculatie is gemeten, gaat uit van haar eigen cel zonder speculatie rond 1K, voor de schatting en voor de baselines.

De fout van een punt is de factor tussen gemeten en geschat, in beide richtingen dezelfde. **Binnen ×1.2** betekent tussen 1/1.2 en 1.2 keer de schatting. Het is een rapportageconventie en geen doel. Eén model (MiMo, in twee groottes) levert ongeveer de helft van de overdrachtscellen, dus naast het aandeel over de punten staat een gemiddelde over de modellen.

De weggelaten cellen zitten niet in de fit, maar de vergelijkingen, drempels en regels zijn gekozen met de hele meetreeks in beeld, wat zulke scores doorgaans optimistisch maakt ([Varma en Simon, 2006](https://doi.org/10.1186/1471-2105-7-91)). Sectie 10 test v1.0 op andere modellen. De scores daar verschillen om meer dan één reden van deze, omdat ook de modellen en configuraties verschillen.

### 9.7. Scores op de eerste meetreeks {#validation}

<!-- RESULTS_TABLE -->

| Test | Maatstaf | Punten | Modellen | Binnen ×1.2 | Gemiddelde over modellen | Mediane fout | Middelste 80% van gemeten ÷ voorspeld |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Lengte (32K–74K vanuit ≤18K) | TTFT | 23 | 5 | 65% | 63% | ×1.13 | ×0.94 tot ×1.27 |
| Lengte | TPS, speculatie uit | 14 | 5 | 100% | 100% | ×1.01 | ×0.96 tot ×1.00 |
| Lengte | TPS, speculatie aan | 16 | 5 | 88% | 93% | ×1.05 | ×0.85 tot ×1.06 |
| Overdracht (heel model weggelaten) | TTFT, MoE | 53 | 4 | 58% | 50% | ×1.17 | ×0.91 tot ×1.38 |
| Overdracht | TPS, speculatie uit | 18 | 1 | 94% | 94% | ×1.04 | ×0.98 tot ×1.14 |
| Overdracht | TPS, speculatie aan, opgevulde prompts | 24 | 5 | 75% | 72% | ×1.05 | ×0.78 tot ×1.08 |
| Overdracht | TPS, speculatie aan, documenten en code | 26 | 3 | 8% | 8% | ×1.51 | ×0.62 tot ×1.91 |

<!-- /RESULTS_TABLE -->

<!-- RESULTS_NOTE -->

Apart gerapporteerd in bijlage C, niet gescoord: 7 TTFT-punten van de tragere SGLang-build van Qwen3.8-27B (5 met de speculatie-instelling van de rij, waarvan 0 binnen ×1.2), en 21 TTFT-cellen die met de andere speculatie-instelling dan die van hun rij zijn gemeten, en die de schatting dus niet beschrijft. Niet gescoord en niet vermeld: 32 dense TTFT-voorspellingen bij overdracht. Met maar één gemeten dense model blijft er na het weglaten ervan geen dense data over om te fitten.

<!-- /RESULTS_NOTE -->

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-vs-predicted.svg' | relative_url }}" alt="Een puntendiagram in drie panelen op een logaritmische schaal van 0.4 tot 3, één rij per configuratie, voor TTFT, decode met speculatie aan en decode met speculatie uit; gewone decode clustert rond 1, speculatieve documentpunten op MiMo vallen in de overdrachtstest grotendeels tussen 1.5 en 2.2" width="820"/></p>
<sub><i>Figuur 18. Gemeten ÷ geschat voor elk punt van de twee tests, v1.0. Cirkels zijn de lengtetest, driehoeken de overdrachtstest, de kleur de soort prompt, open grijs een tragere build; de band markeert een factor 1.2.</i></sub>

- **Gewone decode zit er dichtbij:** binnen ×1.2 op alle 14 punten van de lengtetest en 17 van de 18 overdrachtspunten. De overdrachtsscore berust op één model in drie builds. De ene misser (×1.25 bij 74,520 tokens) ontstaat doordat de fit zonder het enige dense model geen dense cacheaandeel heeft en het MoE-aandeel leent.
- **Speculatieve decode houdt grotendeels stand:** 88% in de lengtetest, op opgevulde prompts en documenten met de eigen verhouding van elke configuratie, en 75% bij overdracht op opgevulde prompts. Dat komt door de workloadverhouding: de snelheid bij 128 tokens aanhouden geeft in beide 25%.
- **De TTFT is lastiger:** 65% en 58%, met de missers vooral aan de trage kant.
- **Een gepoolde verhouding voor documenten en code laat zich niet overdragen:** 8% binnen ×1.2, tegen 27% als de snelheid bij 128 tokens ongewijzigd blijft, omdat de verhoudingen tussen modellen in richting verschillen. Dit is de grootste voorspellingsfout in de eerste meetreeks.

**Twee gevoeligheden.** Gescoord op het snelste verzoek van elke cel stijgt de TTFT in de lengtetest van 65% naar 78%; worden alleen de verzoeken verwijderd die meer dan 1.2 keer zo traag zijn als het snelste van hun cel, dan stijgt de TTFT bij overdracht van 58% naar 64%. Trage eerste verzoeken verklaren een deel van de fout. Gescoord met de standaardinstellingen van de Explorer in plaats van de vastgelegde cache- en chunkinstellingen van elke run, daalt de TTFT in de lengtetest naar 61%, stijgt de mediane fout van gewone decode in de lengtetest van ×1.01 naar ×1.04, en stijgt gewone decode bij overdracht van 94% naar 100%.

### 9.8. Baselines, ablaties en ontwerpkeuzes {#baselines}

**Eenvoudigere voorspellers,** op dezelfde punten:

- **Constante referentiemeting:** de waarde bij 128 tokens bij elke lengte.
- **Lineair in de lengte:** de referentiemeting plus een vaste tijd per prompttoken, uit de eigen kortere cellen van de configuratie in de lengtetest, of de mediaan van de hellingen van de andere configuraties in haar klasse bij overdracht.
- **Ongekalibreerd model op piekrekenkracht:** de eigen vergelijkingen van het schattingsmodel met elk gefit aandeel op 1 en zonder communicatie. Het telt de doorlopen nog steeds bij het rekenwerk op, dus het is niet de strikte rooflinegrens.

<!-- BASELINE_TABLE -->

| Test | Maatstaf | Punten | Constante referentiemeting | Lineair in de lengte | Ongekalibreerd model op piekrekenkracht | Schattingsmodel |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Lengte | TTFT | 23 | 0% · ×96.86 | 55% · ×1.14 (22 punten) | 0% · ×5.62 | 65% · ×1.13 |
| Lengte | TPS, speculatie uit | 14 | 93% · ×1.09 | — | — | 100% · ×1.01 |
| Lengte | TPS, speculatie aan | 16 | 25% · ×1.30 | — | — | 88% · ×1.05 |
| Overdracht | TTFT, MoE | 53 | 0% · ×21.16 | 43% · ×1.23 | 0% · ×5.04 | 58% · ×1.17 |
| Overdracht | TPS, speculatie uit | 18 | 94% · ×1.05 | — | — | 94% · ×1.04 |
| Overdracht | TPS, speculatie aan, opgevulde prompts | 24 | 25% · ×1.24 | — | — | 75% · ×1.05 |
| Overdracht | TPS, speculatie aan, documenten en code | 26 | 27% · ×1.34 | — | — | 8% · ×1.51 |

<!-- /BASELINE_TABLE -->

Elke cel geeft het aandeel binnen ×1.2 en de mediane fout. De lineaire baseline heeft in de lengtetest één punt minder, omdat één configuratie de twee opgevulde cellen onder 18K mist die ze nodig heeft. Op deze data evenaart of verslaat het schattingsmodel elk ervan, behalve op documenten en code. De lineaire baseline komt dichtbij waar ze de eigen cellen van de configuratie heeft, en de constante referentiemeting is voor gewone decode al sterk.

**Delen van het schattingsmodel weglaten,** met elke variant opnieuw gefit:

<!-- ABLATION_TABLE -->

| Variant (opnieuw gefit) | TTFT, lengte | TTFT, overdracht | TPS spec. aan, lengte | TPS spec. aan, overdracht, opgevuld | TPS spec. uit, lengte |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Schattingsmodel (v1.0)** | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Rekenwerk overlapt met de gewichtsdoorloop: per chunk de grootste van de twee | 70% · ×1.15 | 36% · ×1.24 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Geen attention-term | 57% · ×1.19 | 51% · ×1.18 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Eén gewichtsdoorloop per prompt, niet per chunk | 70% · ×1.15 | 60% · ×1.15 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Geen communicatieterm voor prefill | 70% · ×1.12 | 64% · ×1.16 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Elke run gemodelleerd met een FP8-cache | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.06 | 75% · ×1.05 | 100% · ×1.01 |
| Geen speculatieve residutabel, ρ(N) = 1 | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |

<!-- /ABLATION_TABLE -->

- **Doorlopen bij het rekenwerk optellen doet er bij overdracht het meest toe:** 58% tegenover 36% als de langste van de twee wordt genomen. In de lengtetest is de volgorde omgekeerd, 65% tegenover 70%; sectie 9.9 gaat na waarom.
- **De attention-term helpt bescheiden,** met zeven tot acht punten.
- **Twee termen bewijzen op deze data hun nut niet.** Eén doorloop per prompt in plaats van één per chunk, of geen communicatieterm, scoort gelijk of hoger. Ze blijven, omdat chunks de gewichten wel degelijk opnieuw lezen en tensorparallellisme wel degelijk activaties verplaatst, kosten die groeien bij tragere verbindingen en kleinere chunks. Op nieuwe modellen scoorde de vereenvoudigde vorm ongeveer gelijk (sectie 10.5).
- **De vastgelegde cacheprecisie en het residu ρ(N) veranderen hier geen enkel aandeel.** Beide blijven, voor de consistentie met de capaciteitsberekening van de Explorer en met de gemeten trend.

**De referentiemeting weglaten.** Hetzelfde gefitte model met constanten in plaats van de gemeten waarde van elke rij (een mediane verschuiving voor de TTFT; een vaste staptijd plus geschaalde gewichtsbytes voor decode, beide gefit op de andere modellen) voorspelt de TTFT ongeveer even goed: 65% en 60%, tegenover 65% en 58%. Bij gewone decode is het veel minder nauwkeurig, met 7% in de lengtetest (mediane fout ×2.38) en 0% bij overdracht (×3.04), tegenover 100% en 94%. De referentiemeting laat de decodeschattingen werken; de gemodelleerde toename is bijna de hele TTFT-schatting.

**Keuzes die met deze data in beeld zijn gemaakt,** elk teruggedraaid en opnieuw gefit:

<!-- CHOICES_TABLE -->

| Keuze in v1.0 | Alternatief | TTFT, lengte | TTFT, overdracht |
| --- | --- | ---: | ---: |
| v1.0 | — | 65% · ×1.13 | 58% · ×1.17 |
| Rekenwerk plus doorloop | de langste van de twee | 70% · ×1.15 | 36% · ×1.24 |
| Eén doorloop per chunk | één per prompt | 70% · ×1.15 | 60% · ×1.15 |
| Communicatieterm | geen | 70% · ×1.12 | 64% · ×1.16 |
| Beide hierboven | geen communicatie, één doorloop | 70% · ×1.15 | 64% · ×1.14 |
| Snellere build bepaalt dense prefill | alle builds samen gefit | 71% · ×1.11 | 68% · ×1.14 |
| Doorlopen bytes uit de checkpoint, eigen chunk van elke run | bytes uit het aantal parameters, chunks van 8,192 tokens | 65% · ×1.12 | 60% · ×1.14 |
| Cacheaandeel: mediaan per klasse | één kleinste-kwadratenaandeel | 65% · ×1.13 | 58% · ×1.17 |
| Vensters kosten naarmate ze vollopen | vensters altijd vol | 65% · ×1.14 | 58% · ×1.17 |

<!-- /CHOICES_TABLE -->

Verscheidene eenvoudigere alternatieven scoren op de TTFT even goed. De keuzes zijn behouden om de redenen die bij de introductie van elke term zijn gegeven, niet omdat deze steekproef erom vraagt. Alle builds samen fitten scoort zelfs iets hoger, maar zou het dense FP4-aandeel verlagen van 0.38 naar 0.25, en de schatting zou de snellere build dan niet meer beschrijven.

### 9.9. Waar TTFT-fouten vandaan komen, en wat één extra meting toevoegt {#ttft-error}

**Bij korte prompts: som of overlap, en de cache van de referentiemeting.** De twee manieren om rekenwerk en doorlopen te combineren, met de referentiemetingen van de Explorer en met de cellen met een unieke prefix uit sectie 8.5:

<!-- TTFT_OVERLAP_TABLE -->

| | Punten | Binnen ×1.2 | Mediane fout | Middelste 80% van gemeten ÷ voorspeld |
| --- | ---: | ---: | ---: | --- |
| max(), referentiemetingen van de Explorer: overdracht, alle lengtes | 53 | 36% | ×1.24 | ×1.05 tot ×2.11 |
| max(), referentiemetingen van de Explorer: overdracht, prompts van ~1K | 11 | 9% | ×1.79 | ×1.36 tot ×2.51 |
| som (v1.0), referentiemetingen van de Explorer: overdracht, alle lengtes | 53 | 58% | ×1.17 | ×0.91 tot ×1.38 |
| som (v1.0), referentiemetingen van de Explorer: overdracht, prompts van ~1K | 11 | 55% | ×1.18 | ×0.90 tot ×1.58 |
| max(), referentiemetingen met unieke prefix waar gemeten: overdracht, alle lengtes | 53 | 45% | ×1.22 | ×1.00 tot ×1.79 |
| max(), referentiemetingen met unieke prefix waar gemeten: overdracht, prompts van ~1K | 11 | 36% | ×1.48 | ×0.99 tot ×2.27 |
| som (v1.0), referentiemetingen met unieke prefix waar gemeten: overdracht, alle lengtes | 53 | 55% | ×1.16 | ×0.79 tot ×1.33 |
| som (v1.0), referentiemetingen met unieke prefix waar gemeten: overdracht, prompts van ~1K | 11 | 27% | ×1.26 | ×0.77 tot ×1.28 |

<!-- /TTFT_OVERLAP_TABLE -->

Met de referentiemetingen van de Explorer is de som duidelijk beter. Met de referentiemetingen met een unieke prefix valt de som bij 1K aan beide kanten van de metingen en voorspelt de overlapvorm nog steeds te laag, dus een deel van de fout bij 1K is de cachetoestand van de referentiemeting. Over alle lengtes blijft de som de betere vorm.

**Tussen modellen: één factor per model.** Elke weggelaten configuratie ligt aan haar eigen kant van de schatting, bij bijna elke lengte:

<!-- TTFT_BY_MODEL_TABLE -->

| Weggelaten configuratie | Punten | Binnen ×1.2 | Mediaan gemeten ÷ voorspeld, opgevuld | Mediaan, documenten en code |
| --- | ---: | ---: | ---: | ---: |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 4 | 75% | ×1.15 | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 13 | 85% | ×1.12 | ×1.10 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 13 | 62% | ×1.17 | ×1.17 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 5 | 0% | ×0.75 | — |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 18 | 50% | ×1.04 | ×1.35 |

<!-- /TTFT_BY_MODEL_TABLE -->

MiniMax-M3.1-Flash heeft ongeveer een kwart minder tijd nodig dan het aandeel van de andere modellen voorspelt, MiMo en Inkling-2-Mini 10–17% meer, en Qwen3.8-Flash-Next zit op opgevulde prompts dichtbij en is op documenten een derde trager. Dat is het patroon dat een modelspecifieke kernelefficiëntie zou achterlaten. Het MoE-aandeel schalen met de expertbreedte, of met het aantal tokens dat elke expert krijgt, verbeterde de nauwkeurigheid op weggelaten data niet consistent.

**De TTFT bij 128 tokens zegt weinig over die factor,** omdat er weinig rekenwerk in zit:

<!-- ANCHOR_COMPUTE_TABLE -->

| Configuratie | Gemeten TTFT bij 128 tokens | Gemodelleerde gewichtsdoorloop | Gemodelleerd rekenwerk bij 128 tokens | Rekenaandeel |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 232 ms | 85 ms | 32 ms | 14% |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 302 ms | 324 ms | 46 ms | 15% |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 489 ms | 282 ms | 52 ms | 11% |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 386 ms | 399 ms | 64 ms | 17% |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 265 ms | 199 ms | 32 ms | 12% |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 358 ms | 122 ms | 36 ms | 10% |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 123 ms | 105 ms | 32 ms | 26% |
| Qwen3.8-27B FP8, vLLM v0.34 | 170 ms | 126 ms | 50 ms | 30% |

<!-- /ANCHOR_COMPUTE_TABLE -->

**Eén langere meting kan dat wel.** Hier krijgt elke weggelaten configuratie één van haar eigen opgevulde cellen, die haar gemodelleerde prefilltoename schaalt; daarna worden al haar andere cellen voorspeld:

<!-- ONE_POINT_TABLE -->

| | Punten | Binnen ×1.2 | Mediane fout | Middelste 80% van gemeten ÷ voorspeld |
| --- | ---: | ---: | ---: | --- |
| Cel van 4K achtergehouden, opgevulde prompts: alleen overdracht van het hele model | 24 | 71% | ×1.14 | ×0.77 tot ×1.19 |
| Cel van 4K gebruikt, opgevulde prompts: plus één eigen opgevulde cel bij 4K | 24 | 54% | ×1.17 | ×0.64 tot ×1.23 |
| Cel van 4K achtergehouden, alle soorten prompts: alleen overdracht van het hele model | 44 | 59% | ×1.17 | ×0.92 tot ×1.35 |
| Cel van 4K gebruikt, alle soorten prompts: plus één eigen opgevulde cel bij 4K | 44 | 52% | ×1.18 | ×0.81 tot ×1.26 |
| Cel van 16K achtergehouden, opgevulde prompts: alleen overdracht van het hele model | 24 | 62% | ×1.16 | ×0.76 tot ×1.32 |
| Cel van 16K gebruikt, opgevulde prompts: plus één eigen opgevulde cel bij 16K | 24 | 83% | ×1.07 | ×0.87 tot ×1.18 |
| Cel van 16K achtergehouden, alle soorten prompts: alleen overdracht van het hele model | 44 | 55% | ×1.17 | ×0.92 tot ×1.52 |
| Cel van 16K gebruikt, alle soorten prompts: plus één eigen opgevulde cel bij 16K | 44 | 70% | ×1.08 | ×0.93 tot ×1.44 |

<!-- /ONE_POINT_TABLE -->

Een cel van 16K verhoogt het aandeel opgevulde TTFT-punten binnen ×1.2 van 62% naar 83%. Een cel van 4K helpt niet: op opgevulde prompts verlaagt ze het aandeel van 71% naar 54%, omdat bij 4K de kosten die lange prompts domineren nog klein zijn. Dit was een simulatie op de eerste meetreeks. Sectie 10.6 herhaalt haar op de tweede.

**Bij lange prompts: het attention-aandeel.** Met cellen tot maar 18K tokens kan de fit het attention-aandeel niet vastleggen, en loopt het op tot zijn bovengrens van 1, tegenover 0.27 met alle cellen. Dat is een van de redenen waarom de lengtetest de TTFT lager scoort dan de volledige fit zou doen. De fouten in die test groeien met de lengte bij de modellen waarvan de lagen met volledige attention een kwadratische term dragen, en blijven vlak bij de modellen met een sparse index.

---

## 10. De tweede meetreeks: v1.0 op modellen waarop het niet is gefit {#second-batch-test}

### 10.1. Wat wordt getest {#second-batch-scoring}

v1.0 is alleen op de eerste meetreeks gefit, met de vergelijkingen uit deel I. Hier schat het de tien configuraties van de tweede meetreeks, waarvan de negen modellen geen rol speelden in die fit. Dat is de positie van vrijwel elke rij in de Explorer: een meting bij 128 tokens, en geen lange. Kalibratie- en validatiedata gescheiden houden volgt de praktijk van modelverificatie ([Oberkampf en Roy, 2010](https://doi.org/10.1017/CBO9780511760396)) en van statistisch leren ([Hastie, Tibshirani en Friedman, hfst. 7](https://hastie.su.domains/ElemStatLearn/)).

Elke cel krijgt twee schattingen die alleen in de referentiemeting verschillen:

- **Uit dezelfde sessie.** De 128/128-waarde die in dezelfde sessie met dezelfde engine is gemeten. Dit test de gemodelleerde toename.
- **Uit de gepubliceerde rij.** De waarde die de Explorer eerder toonde. Dat is wat een lezer van de Explorer heeft.

De gescoorde cellen zijn opgevulde prompts van minstens 900 tokens met de speculatie-instelling van de rij (de documenten van deze meetreeks worden hier niet gescoord; ze gaan de fit van v1.1 in): 44 voor de TTFT en 44 voor decode, waarvan 31 gewoon en 13 speculatief. Elke schatting gebruikt de prompt- en antwoordlengtes die de engine heeft geteld.

### 10.2. Twee referentiemetingen, twee antwoorden {#second-batch-results}

<!-- TWO_ANCHORS -->

| | Referentiemeting uit dezelfde sessie | Referentiemeting uit de gepubliceerde rij |
| --- | --- | --- |
| Gewone decode | 28 van 31 binnen ×1.2 · mediane fout ×1.01 · 25 binnen het bereik | 16 van 31 binnen ×1.2 · mediane fout ×1.20 · 11 binnen het bereik |
| Speculatieve decode | 11 van 13 binnen ×1.2 · mediane fout ×1.15 · 5 binnen het bereik | 3 van 13 binnen ×1.2 · mediane fout ×1.23 · 1 binnen het bereik |
| TTFT | 5 van 44 binnen ×1.2 · mediane fout ×1.88 · 2 binnen het bereik | 4 van 44 binnen ×1.2 · mediane fout ×1.87 · 2 binnen het bereik |

<!-- /TWO_ANCHORS -->

"Binnen het bereik" telt de metingen die binnen het foutbereik van v1.0 vallen; de mediaan is hier over de cellen genomen.

- **Gewone decode laat zich overdragen, mits de referentiemeting onder dezelfde omstandigheden is gedaan:** 28 van 31 cellen. De referentiemeting levert het grootste deel van de waarde, dus de gemodelleerde toename hoeft alleen ongeveer te kloppen. De drie missers zijn één model, Qwen3-Coder-30B, vanaf 16K tokens (sectie 10.3).
- **Een oude referentiemeting verliest daar veel van.** Vanuit de gepubliceerde rijen vielen 16 van 31 binnen ×1.2, met dezelfde toenames. De fout kwam met de referentiemeting mee.
- **Speculatieve decode hangt nog sterker af van de referentiemeting:** 11 van 13 tegenover 3 van 13.
- **De TTFT-nauwkeurigheid is met beide referentiemetingen laag.** Bij lange prompts is de referentiemeting een klein deel van het totaal, dus een betere verandert weinig.

De referentiemetingen verschoven omdat engines en recipes veranderden:

<!-- ANCHOR_DRIFT_TABLE -->

| | TTFT, gepubliceerd → testsessie | TPS, gepubliceerd → testsessie |
| --- | --- | --- |
| T1 Gemma-4-31B | 202 → 113 ms | 10.9 → 11.5 |
| T2 Qwen3-4B | 42 → 28 ms | 50.0 → 65.4 |
| T3 Muse-Glimmer-30B | 765 → 498 ms | 25.2 → 4.3 |
| T4 Gemma-4-26B-A4B | 256 → 208 ms | 32.0 → 37.0 |
| T5 Qwen3.6-35B-A3B | 140 → 174 ms | 69.0 → 73.6 |
| T6 gpt-oss-120b | 220 → 259 ms | 61.1 → 35.8 |
| T7 Gemma-4-31B | 136 → 168 ms | 19.7 → 18.9 |
| T8 Qwen3.5-397B-A17B | 325 → 312 ms | 41.9 → 43.1 |
| T9 GLM-5.3-Flash | 332 → 410 ms | 46.8 → 46.2 |
| T10 Qwen3-Coder-30B-A3B | 66 → 70 ms | 66.8 → 75.6 |

<!-- /ANCHOR_DRIFT_TABLE -->

Vijf configuraties decoderen binnen 7% van hun gepubliceerde rij. Qwen3-4B, Gemma-4-26B en Qwen3-Coder-30B zijn met de engines van nu 31%, 16% en 13% sneller. gpt-oss-120b is op de standaard-engine 1.7 keer zo traag, omdat de gespecialiseerde build van zijn gepubliceerde rij niet meer draait op de huidige driver. Muse-Glimmer-30B is 5.9 keer zo traag: zijn gepubliceerde snelheid is niet te rijmen met de dense BF16-checkpoint die is vastgelegd, en evenmin met onze BF16-meting (sectie 5.2).

### 10.3. Model voor model

Met de referentiemeting uit dezelfde sessie:

<!-- SECOND_BATCH_PRIMARY -->

| | Modellen | Cellen | Binnen ×1.2 | Mediane fout | Onder / binnen / boven het bereik |
| --- | ---: | ---: | ---: | ---: | --- |
| Gewone decode, TPS | 6 | 31 | 90% | ×1.03 | 0 / 25 / 6 |
| Speculatieve decode, TPS | 3 | 13 | 85% | ×1.16 | 2 / 5 / 6 |
| TTFT | 9 | 44 | 11% | ×1.76 | 36 / 2 / 6 |

<!-- /SECOND_BATCH_PRIMARY -->

Hier is de mediane fout de mediaan van de medianen per model, zodat elk model één keer telt. Alle medianen van verhoudingen zijn op een logaritmische schaal genomen. De laatste kolom zet de metingen af tegen het bereik van v1.0. Voor de TTFT vielen 42 van de 44 metingen erbuiten, de meeste eronder. De volgende tabel geeft gemeten ÷ geschat, de cellen binnen ×1.2 en de mediane absolute fout. Een verhouding onder 1 betekent sneller dan geschat voor de TTFT en trager dan geschat voor decode:

<!-- SECOND_BATCH_BY_MODEL -->

| Model | TTFT | Decode |
| --- | --- | --- |
| Gemma-4-31B NVFP4 (T1, T7), dense | ×1.57 · 3 van 8 · 2.3 s | gewoon ×0.98 · 8 van 8 · 0.3 tok/s |
| GLM-5.3-Flash FP8, TP4 (T9), MoE | ×0.79 · 0 van 3 · 1.8 s | speculatief ×0.65 · 1 van 3 · 13.2 tok/s |
| Muse-Glimmer-30B BF16 (T3), dense | ×0.78 · 0 van 4 · 1.9 s | gewoon ×1.00 · 4 van 4 · 0.0 tok/s |
| Qwen3-4B NVFP4 (T2), dense | ×0.74 · 2 van 4 · 0.6 s | gewoon ×0.99 · 4 van 4 · 0.5 tok/s |
| Qwen3.6-35B-A3B FP8 (T5), MoE | ×0.57 · 0 van 5 · 3.0 s | speculatief ×1.16 · 5 van 5 · 8.8 tok/s |
| gpt-oss-120b MXFP4 (T6), MoE | ×0.51 · 0 van 5 · 3.4 s | gewoon ×1.03 · 5 van 5 · 1.1 tok/s |
| Qwen3-Coder-30B-A3B NVFP4 (T10), MoE | ×0.41 · 0 van 5 · 3.9 s | gewoon ×1.24 · 2 van 5 · 11.7 tok/s |
| Qwen3.5-397B-A17B INT4, TP4 (T8), MoE | ×0.31 · 0 van 5 · 12.5 s | gewoon ×1.03 · 5 van 5 · 1.3 tok/s |
| Gemma-4-26B-A4B FP16 (T4), MoE | ×0.24 · 0 van 5 · 12.1 s | speculatief ×1.11 · 5 van 5 · 3.1 tok/s |

<!-- /SECOND_BATCH_BY_MODEL -->

Twee decoderesultaten vallen op:

- **Qwen3-Coder-30B decodeerde op diepte sneller dan geschat,** met 24% bij 16K en 60% bij 64K. Het houdt volledige attention op alle 48 lagen, dus het lezen van de cache is groot naast zijn weinige actieve gewichten, en het MoE-aandeel voor het lezen van de cache van v1.0 (0.39) was voor dit model te laag.
- **GLM-5.3-Flash met speculatie vertraagde veel meer dan geschat:** tot ×0.87 van de schatting bij 1K, ×0.65 bij 8K en ×0.43 bij 32K. Het vertraagde met de context meer dan enige andere configuratie die we hebben gemeten. Zijn antwoorden waren ook vier keer zo lang als die van de andere, en de meting isoleert geen oorzaak.

Bijlage C geeft elke cel.

### 10.4. TTFT-voorspellingsfouten begrijpen {#ttft-errors}

<p><img src="{{ '/papers/how-llm-inference-works/images/second-batch-ttft.svg' | relative_url }}" alt="Drie panelen van de gemeten TTFT gedeeld door de schatting van v1.0, op een logaritmische schaal. Dense modellen: Gemma-4-31B stijgt van ongeveer 0.9 bij 1K tokens tot boven 2 bij 32K op één en twee Sparks, Muse-Glimmer-30B blijft rond 0.8, Qwen3-4B daalt van 1 naar ongeveer 0.5. MoE-modellen: de meeste lijnen zijn vanaf 4K tokens bijna vlak, tussen 0.2 en 0.6; GLM-5.3-Flash stijgt van 0.8 naar 1.4. Cellen boven 20K tokens: de meeste komen binnen de band van een factor 1.2 wanneer één eigen meting bij 16K wordt toegevoegd" width="880"/></p>
<sub><i>Figuur 19. De tweede meetreeks. Gemeten TTFT ÷ de schatting van v1.0 vanuit de referentiemeting uit dezelfde sessie, per promptlengte (a, b), en de cellen boven 20K tokens zonder en met één meting bij 16K (c).</i></sub>

Er zijn twee patronen te zien:

- **Bij vijf modellen ligt de fout dicht bij één factor.** Vanaf 4K tokens verandert ze nauwelijks met de lengte: ×0.77–0.80 voor Muse-Glimmer-30B, ×0.49–0.58 voor gpt-oss-120b, ×0.52–0.58 voor Qwen3.6-35B, ×0.39–0.42 voor Qwen3-Coder-30B en ×0.30–0.34 voor Qwen3.5-397B. Het schattingsmodel gaf voor deze modellen goed weer hoe de TTFT met de prompt schaalt, maar zat er in het absolute niveau naast. Gemma-4-26B blijft tussen ×0.21 en ×0.29.
- **Bij drie verandert ze met de lengte.** Qwen3-4B daalt van ×0.97 bij 1K naar ×0.53 bij 32K. Gemma-4-31B stijgt op één Spark van ×0.89 naar ×2.16: een verdubbeling van zijn prompt van 16K naar 32K kostte 3.3 keer zoveel tijd, waar de schatting 2.6 zei. GLM-5.3-Flash gaat van ×0.63 bij 8K naar ×1.42 bij 32K.

Wat erachter zit:

- **De piek van het gewichtsformaat was geen betrouwbare leidraad voor de MoE-snelheid.** De grootste fouten zitten bij de 16-bits- en INT4-modellen, die v1.0 de laagste piek gaf en die drie tot vier keer zo snel prefillden als het verwachtte. Sectie 11.2 werkt dit verder uit; het is de enige vergelijking die v1.1 verandert.
- **Dense modellen wijken in beide richtingen af.** Van de drie was er één trager dan geschat en waren er twee sneller. Een dense aandeel dat op één model is gefit, beschreef deze drie niet.
- **Gemma-4-31B buigt sterker dan zijn rekenwerk verklaart.** Zijn attention is geteld uit zijn eigen laagvormen; de rest zit mogelijk in de kernel, die we niet hebben geprofileerd. Een herhaling op een andere Spark gaf dezelfde tijden binnen 2%.

### 10.5. Tegenover eenvoudige baselines {#second-batch-baselines}

Op dezelfde cellen, met elke constante uit de eerste meetreeks (aandeel binnen ×1.2 en mediane fout over de cellen):

<!-- SECOND_BATCH_BASELINES -->

| | TTFT | Gewone decode | Speculatieve decode |
| --- | --- | --- | --- |
| v1.0 | 11% · ×1.88 | 90% · ×1.01 | 85% · ×1.15 |
| Constante referentiemeting | 0% · ×17.35 | 81% · ×1.06 | 69% · ×1.16 |
| Lineair in de lengte | 14% · ×1.68 | — | — |
| Ongekalibreerd model op piekrekenkracht | 2% · ×2.36 | — | — |
| Gekalibreerd, zonder referentiemeting | 11% · ×1.92 | 39% · ×1.51 | — |

<!-- /SECOND_BATCH_BASELINES -->

- **TTFT.** Een vaste tijd per prompttoken optellen deed het even goed als v1.0, met een iets kleinere mediane fout. Waar de effectieve snelheid van een model onbekend is, verbeterde het gedetailleerd modelleren van zijn rekenwerk de absolute schatting niet.
- **Gewone decode.** De snelheid bij 128 tokens aanhouden valt al in 81% van de cellen binnen ×1.2. Het gemodelleerde lezen van de cache brengt dat op 90% en de mediane fout van ×1.06 naar ×1.01.
- **Speculatieve decode.** De correctie helpt bescheiden: 85% tegenover 69%.
- **Eenvoudigere varianten.** Zonder communicatie en met één doorloop per prompt, of met altijd volle vensters, haalt v1.0 dezelfde 11% op de TTFT. Met één aandeel voor het lezen van de cache voor dense en MoE-modellen samen vallen alle 31 cellen van gewone decode binnen ×1.2.

Voor decode doet de gemeten referentiemeting het meeste werk. Voor de TTFT kon geen enkele voorspeller die op andere modellen was gefit, de plaats innemen van een langere meting.

### 10.6. Eén meting bij 16K {#one-cell}

Sectie 9.9 stelde voor om aan elke rij één lange TTFT-meting toe te voegen. Hier schaalt de eigen cel van 16K van elke configuratie haar gemodelleerde prefilltoename, en worden de cellen boven 20K tokens van daaruit geschat. 11 van de 14 vallen binnen ×1.2, met een mediane fout van ×1.10. Zonder die cel scoren dezelfde veertien cellen 0 van 14 en ×2.27 (figuur 19, paneel c). T9 heeft geen cel van 16K en blijft buiten beschouwing. De drie missers zijn de Gemma-modellen, waarvan de fout met de lengte verandert. Dit was de beste afzonderlijke toevoeging die we hebben getest, en ze kost één extra meting per configuratie: een cel van 16K met drie verzoeken.

### 10.7. Andere controles

- **Zonder speculatie** zijn T4 en T5 ook nauwkeurig geschat vanuit hun eigen cel van 1K: binnen 15% van 16K tot 64K tokens, en binnen 5% voor T4. Op dezelfde opgevulde prompts maakte speculatie decode 1.24 tot 1.55 keer zo snel.
- **Eén en twee Sparks gedragen zich hetzelfde.** Voor Gemma-4-31B blijven de verhoudingen voor gewone decode op één en twee Sparks bij elke lengte binnen 1% van elkaar, en de TTFT vertoont dezelfde opwaartse curve.
- **Herhaalbaarheid.** T1, op een andere dag opnieuw gemeten op een andere Spark, kwam bij elke lengte met een lange prompt binnen 2% overeen in TTFT en binnen 2.2% in tijd per token.
- **De overbruggingscellen** duurden 0.96 tot 1.14 keer zo lang als de referentiemetingen uit dezelfde sessie.

---

## 11. Beide meetreeksen samen: de versie in de Explorer {#v11}

### 11.1. Wat er verandert met meer modellen

v1.1 is volgens de regels uit sectie 7.4 op alle 20 configuraties gefit. De data omvatten 15 modellen, waarvan vier dense, in plaats van zes en één. Afgezien van de MoE-term verschuiven vier aandelen sterk (sectie 7.3):

- **Het dense FP4-aandeel halveert,** van 0.379 naar 0.179, nu Gemma-4-31B, op één en twee Sparks, en Qwen3-4B ook meetellen.
- **Het attention-aandeel stijgt naar 0.964** van de BF16-piek. Het is een effectieve waarde: met één MoE-snelheid voor alle formaten vangt deze term waarschijnlijk ook een deel op van wat modellen met brede volledige attention van de rest onderscheidt.
- **Het communicatieaandeel bereikt zijn grens van 1.** Configuraties op meerdere Sparks zien er traag uit naast de snelle configuraties op één Spark, en deze term vangt het verschil op. Over hoe goed de verbinding wordt benut, zegt hij niets meer.
- **Het MoE-aandeel voor het lezen van de cache verdubbelt,** van 0.392 naar 0.820, dicht bij de dense waarde. De lage waarde van v1.0 hoorde bij de modellen van de eerste meetreeks.

### 11.2. De MoE-rekensnelheid {#moe-rate}

v1.0 rekende de matrixvermenigvuldigingen van een MoE-model tegen een aandeel van de eigen piek van zijn gewichtsformaat, zodat een FP4-model vier keer zoveel rekenkracht kreeg als een BF16-model. De gemeten configuraties volgden die schaling niet. Dit is de effectieve snelheid die elke configuratie haalt wanneer de term alleen op haar wordt gefit, met de andere aandelen zoals in v1.1:

<!-- MOE_RATE_TABLE -->

| Configuratie | Gewichten | MoE-snelheid alleen op deze configuratie gefit, per Spark | Aandeel van de piek van het formaat |
| --- | --- | ---: | ---: |
| Inkling-2-Mini MXFP8 | MXFP8 | 13 TFLOP/s | 5% |
| GLM-5.3-Flash FP8, TP4 | FP8 | 16 TFLOP/s | 6% |
| DeepSeek-V4.1-Flash-1017 FP8, TP4 | FP8 | 25 TFLOP/s | 10% |
| MiMo-V2.6-Flash-RL FP4, TP4 | FP4 | 26 TFLOP/s | 5% |
| Qwen3.6-35B-A3B FP8 | FP8 | 26 TFLOP/s | 10% |
| Qwen3.8-Flash-Next NVFP4 | NVFP4 | 26 TFLOP/s | 5% |
| MiMo-V2.6-Flash-RL FP4, TP2 | FP4 | 28 TFLOP/s | 6% |
| Qwen3.5-397B-A17B INT4, TP4 | INT4 | 31 TFLOP/s | 25% |
| Gemma-4-26B-A4B FP16 | FP16 | 36 TFLOP/s | 29% |
| MiniMax-M3.1-Flash NVFP4, TP4 | NVFP4 | 41 TFLOP/s | 8% |
| gpt-oss-120b MXFP4 | MXFP4 | 53 TFLOP/s | 11% |
| Qwen3-Coder-30B-A3B NVFP4 | NVFP4 | 58 TFLOP/s | 12% |

<!-- /MOE_RATE_TABLE -->

Acht van de twaalf liggen tussen 25 en 41 TFLOP/s, met FP4-, FP8-, INT4- en 16-bits gewichten allemaal daartussen, terwijl hun aandelen van de piek van het formaat uiteenlopen van 5% tot 29%. Over deze configuraties zegt het gewichtsformaat weinig over de effectieve snelheid. Ze verschillen ook in architectuur, engine en aantal Sparks, dus de tabel isoleert het effect van het formaat niet. Een aannemelijke verklaring is dat veel kleine vermenigvuldigingen op uitgepakte gewichten hun tijd elders doorbrengen dan in de rekeneenheden, maar we hebben dat niet geprofileerd.

v1.1 gebruikt daarom één effectieve snelheid voor elk formaat, 0.240 van de BF16-piek, ofwel 30 TFLOP/s per Spark. Beide vormen, gefit op beide meetreeksen en met elk MoE-model om de beurt weggelaten:

<!-- MOE_FORMS_TABLE -->

| MoE-rekensnelheid | Aandeel cellen binnen ×1.2 | Mediane fout | Middelste 80% van gemeten ÷ voorspeld |
| --- | ---: | ---: | --- |
| een aandeel van de eigen piek van elk formaat (zoals v1.0) | 23% van 86 | ×1.70 | ×0.45 tot ×2.11 |
| één snelheid voor elk formaat (v1.1) | 50% van 86 | ×1.19 | ×0.67 tot ×1.46 |

<!-- /MOE_FORMS_TABLE -->

De winst is niet gelijk verdeeld. Met het model weggelaten is de ene snelheid te laag voor gpt-oss-120b, Qwen3-Coder-30B en MiniMax-M3.1-Flash, allemaal FP4, en veel te hoog voor Inkling-2-Mini, dat FP8 is. FP4-modellen zouden best wat sneller kunnen zijn dan andere, alleen niet met een factor vier. De vorm is gekozen op dezelfde data die deze tabel scoort, dus de volgende modellen die we meten, zijn de eerste onafhankelijke test ervan.

### 11.3. Hoe nauwkeurig v1.1 is {#v11-scores}

Er blijven geen metingen over om v1.1 op te testen, omdat het ze allemaal gebruikt. Het wordt gecontroleerd zoals v1.0 op de eerste meetreeks, met elk model om de beurt weggelaten en met lange prompts achtergehouden:

<!-- CV_TABLE -->

| Test | Maatstaf | Punten | Modellen | Binnen ×1.2 | Gemiddelde over modellen | Mediane fout | Middelste 80% van gemeten ÷ voorspeld |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Lengte (32K en meer vanuit ≤18K) | TTFT, dense | 10 | 4 | 50% | 62% | ×1.21 | ×0.80 tot ×2.12 |
| Lengte (32K en meer vanuit ≤18K) | TTFT, MoE | 28 | 10 | 46% | 48% | ×1.22 | ×0.83 tot ×1.74 |
| Lengte (32K en meer vanuit ≤18K) | TPS, speculatie uit | 28 | 13 | 100% | 100% | ×1.01 | ×0.96 tot ×1.00 |
| Lengte (32K en meer vanuit ≤18K) | TPS, speculatie aan, opgevulde prompts | 13 | 8 | 85% | 81% | ×1.06 | ×0.83 tot ×1.06 |
| Heel model weggelaten | TTFT, dense | 38 | 4 | 16% | 21% | ×1.50 | ×0.55 tot ×1.75 |
| Heel model weggelaten | TTFT, MoE | 86 | 10 | 50% | 42% | ×1.19 | ×0.67 tot ×1.46 |
| Heel model weggelaten | TPS, speculatie uit | 56 | 7 | 100% | 100% | ×1.01 | ×0.97 tot ×1.02 |
| Heel model weggelaten | TPS, speculatie aan, opgevulde prompts | 37 | 8 | 78% | 74% | ×1.11 | ×0.76 tot ×1.14 |

<!-- /CV_TABLE -->

- **Gewone decode zit er in beide tests dichtbij,** nu over zeven modellen die om de beurt zijn weggelaten.
- **Speculatieve decode** valt voor ongeveer vier op de vijf cellen binnen ×1.2.
- **De MoE-TTFT** van een weggelaten model valt in de helft van de cellen binnen ×1.2, met een mediane fout van ×1.19.
- **De dense TTFT** valt in 16% van de cellen binnen ×1.2, met een mediane fout van ×1.50. De vier dense modellen halen effectieve snelheden die te ver uiteenlopen voor één gedeelde waarde.
- **Eén meting bij 16K helpt ook v1.1.** Als de schatting van elk weggelaten model wordt geschaald met zijn eigen cel van 16K, zoals in sectie 10.6, stijgt het aandeel cellen boven 20K tokens binnen ×1.2 van 45% naar 69% (29 cellen, 13 modellen), en daalt de grootste fout van een factor 2.7 naar 1.5.

De bereiken in de Explorer komen uit deze fouten (sectie 7.5).

### 11.4. Grenzen van het bewijs {#threats}

- **Weinig modellen.** Vijftien in totaal, waarvan vier dense, op één apparaat. TTFT-fouten gedragen zich als één factor per model, dus het aantal modellen weegt zwaarder dan het aantal cellen.
- **De scores van v1.1 zijn leave-one-out-scores.** De vergelijkingen zijn gekozen met deze data in beeld, wat zulke scores doorgaans optimistisch maakt ([Varma en Simon, 2006](https://doi.org/10.1186/1471-2105-7-91)). De nauwkeurigheid op andere modellen kan lager uitvallen: v1.0 had 58% van de MoE-TTFT-cellen binnen ×1.2 met een model weggelaten uit de eerste meetreeks, en geen enkele van de MoE-cellen van de tweede meetreeks. Ook de modellen verschillen, dus dat verschil meet niet alleen het optimisme.
- **Twee of drie verzoeken per cel.** Genoeg voor de TTFT bij lange prompts en voor gewone decode, grof voor speculatieve decode (sectie 8.4).
- **De aandelen beschrijven builds van engines.** Veel runs gebruikten ontwikkelbuilds van vLLM en SGLang, die snel veranderen. De tragere SGLang-build van Qwen3.8-27B had geen van zijn vijf punten binnen ×1.2.
- **Eén familie van prompts.** Opgevulde prompts bepalen de workload. Documenten en code veranderen de speculatieve snelheid in verschillende richtingen, en Qwen3.8-Flash-Next prefillde documenten ook trager.
- **Sommige invoer is aangenomen:** chunks van 8,192 tokens voor vier runs die de hunne niet logden, het aandeel van 0.8 bij het lezen van de gewichten, het linkaandeel van 0.9, en BF16 voor 13 geschatte rijen waarvan de runs geen gewichtsformaat vastlegden.
- **Sommige referentiemetingen zijn mogelijk te traag.** 13 van de 147 rijen die bij één en twee gebruikers zijn gemeten, tonen een hogere TTFT bij één gebruiker, wat wijst op een traag eerste verzoek.
- **De ontbinding is niet uniek.** Eenvoudigere vormen scoren op de TTFT even goed (sectie 9.8), en de aandelen voor attention en communicatie laten zien hoe de ene term de fout van een andere kan opvangen.

---

## Deel III — De bevindingen toepassen {#part-applying}

---

## 12. Een deployment doordenken {#putting-together}

### 12.1. Zes vragen, op volgorde {#six-questions}

Noteer bij elke invoer of die is gemeten, uit een bestand gelezen, gefit of aangenomen, en behandel het resultaat als een voorspelling die u nog moet controleren.

1. **Past het?** Gewichten per apparaat tegenover het geheugenbudget. De rest van de pool ÷ (context × cachebytes per token) is het aantal sessies (sectie 6.1).
2. **Wat begrenst decode?** Vergelijk de vaste overhead, gewichtsbytes ÷ bandbreedte, het lezen van de caches van alle gebruikers bij hun context, en de all-reduces (sectie 5.1). Een stap verwerkt één token per gebruiker, of draftlengte + 1 met speculatie.
   - Dense gewichten doen ongeveer 2 × tokens in de stap ÷ bytes per gewicht FLOPs voor elke gelezen byte; vergelijk dat met het ridge point.
   - Expertlagen doen ongeveer 2 × tokens × experts_per_token ÷ (gebruikte experts × bytes per gewicht).
   - Attention: zoals het ontwerp en de kernel bepalen (sectie 5.5).
3. **Hoe lang duurt prefill?** Plaats de prompt in een van de drie regimes van figuur 4 en deel zijn FLOPs door een behaalde snelheid, niet door de piek (sectie 4).
4. **Wat doet belasting?** Vergelijk gebruikers × prefilltijd met antwoordlengte × staptijd. Het grootste van de twee zegt of prefill of decode de grens bepaalt (sectie 6.4).
5. **Loont speculatie?** Tokens per cyclus × gewone staptijd ÷ cyclustijd. Bij dense modellen met weinig gebruikers kost een cyclus nauwelijks meer dan een stap; bij MoE-modellen leest hij de experts van alle voorgestelde tokens (sectie 5.7).
6. **Wat betekent een gepubliceerd cijfer?** Decodesnelheid of een end-to-end-snelheid? Welke aankomsten, welke hits in de prefix-cache, welke limiet op lopende verzoeken (sectie 2)?

### 12.2. Welk getal u kunt vertrouwen, en wat u zelf meet {#decision}

| U hebt nodig | Gebruik | Meet zelf wanneer |
| --- | --- | --- |
| TTFT en TPS bij korte prompts | De meting van de Explorer | Uw build van de engine of uw recipe afwijkt van die van de rij |
| Gewone decodesnelheid bij lange context | De schatting met haar bereik | De rij maanden oud is: één 128/128-run op uw build zet de referentiemeting opnieuw. Verdubbel bij een BF16-cache de gemodelleerde cachegroei |
| Speculatieve decodesnelheid | De schatting als ruwe leidraad voor prompts zoals die van de benchmark | Altijd bij documenten, code of conversatie, met uw eigen prompts |
| TTFT bij lange prompts | De schatting als globale indicatie van de latentie en van hoe die met de promptlengte schaalt, gelezen samen met haar foutbereik, dat eerdere fouten vastlegt en niets garandeert | Altijd voordat u zich vastlegt op een latentiedoel: één opgevulde prompt van 16K op uw configuratie |
| TTFT bij 32K of 64K nadat u ongeveer 16K hebt gemeten | `TTFT_128 + (TTFT_M − TTFT_128) × [prefill_time(N) − prefill_time(128)] ÷ [prefill_time(M) − prefill_time(128)]`, met M de gemeten lengte | Het model sterk omhoog buigt, zoals Gemma-4 deed: meet dan ook de langste prompt |
| Een van deze op B300, RTX PRO 6000 of Thor | De schatting als scenario | Vóór elke beslissing |
| Lange prompts van veel gebruikers | Noch de schattingen, noch de capaciteitskolommen voorspellen dit | Een belastingtest met uw eigen aankomsten |

**Een voorbeeld uit onze test.** Stel dat Qwen3.5-397B op vier DGX Sparks binnen 15 seconden moet beginnen met het beantwoorden van vragen van 32K tokens. Vanuit alleen zijn rij bij 128 tokens schatte v1.0 37 s, wat het model zou hebben uitgesloten. Eén meting bij 16K duurde 5.4 s, en de schatting daarmee schalen gaf 10.9 s. De gemeten waarde bij 32K was 11.3 s. Komt het resultaat dicht bij de grens uit, meet dan ook de volle lengte.

### 12.3. De regime explorer {#regime-explorer}

Vraag 2 vraagt welke van vijf kostenposten het grootst is. De regime explorer beantwoordt die vraag voor klassen van modellen, zodat de lezer kan zien hoe het antwoord verschuift met apparaat, gebruikers en context. Het is een theoretisch hulpmiddel en een andere berekening dan het schattingsmodel: het gaat niet uit van een gemeten rij.

- **Wat het dekt:** vier apparaten, vier archetypen (een dense model van 27B, en MoE-modellen van 35B, 117B en 229B parameters), drie gewichtsformaten, TP-groottes, en speculatie aan of uit.
- **Afgeleid:** de afmetingen van de archetypen, afgerond uit openbare configuraties.
- **Gefit op Spark:** de aandelen voor prefill, communicatie en het lezen van de cache uit v1.0, waarvan het communicatieaandeel nog overlap beschrijft. In v1.1 doet het dat niet meer (sectie 11.1).
- **Aangenomen:** vaste ondergrenzen, decode-efficiënties, efficiënties voor het lezen van de gewichten, linksnelheden met een latentie per hop, een acceptatie van 0.8 met drie voorgestelde tokens van elk 0.06 van een stap, een prefillinterferentie van 0.7, en een FP8-cache.

Elke cel is één belasting (rijen, gelijktijdige gebruikers) bij één contextlengte per gebruiker (kolommen). Het getal is de decodesnelheid per gebruiker. De kleur geeft de grootste gemodelleerde kostenpost aan, een stip markeert een bijna-gelijkspel binnen 15%, en arcering markeert belastingen waarvan de caches niet passen. Een cel selecteren opent de uitsplitsing ervan. Het aantal sessies wordt afgekapt op 256, een weergavegrens en geen eigenschap van het apparaat.

{% include inference-regimes.html %}
<sub><i>Figuur 20. De regime explorer, een theoretisch model van archetypen die voor klassen van modellen staan.</i></sub>

Verander telkens één instelling en kijk wat er verschuift:

| Probeer dit | Waar u op let | Waarom het ertoe doet |
| --- | --- | --- |
| Eén gebruiker, naar rechts naar langere contexten | Het lezen van de cache groeit terwijl de vaste ondergrens blijft, en sommige rijen veranderen van kleur | Een configuratie die bij korte context sneller is, hoeft niet voorop te blijven |
| Korte context, omhoog naar meer gebruikers, dense model | Het lezen van de gewichten wordt gedeeld, dus de totale doorvoer (throughput) stijgt voordat iemands snelheid veel daalt | Betere benutting en snellere antwoorden zijn verschillende doelen |
| Hetzelfde met een MoE-model | De expertvereniging wordt breder, en het gewichtsverkeer stijgt met de batch | Actieve parameters per token bepalen het verkeer bij batching niet |
| Het grote MoE-model op B300 | Overgangen tussen de ondergrens, het lezen van de gewichten en het lezen van de cache | Snel geheugen legt kosten bloot die traag geheugen verbergt |
| Spark tegenover Thor | Gelijke bandbreedte houdt het lezen gelijk terwijl het rekenwerk verschilt | De verhouding in rekenkracht voorspelt de verhouding in snelheid niet |
| BF16 → FP8 → FP4 | Het gewichtsverkeer daalt; het lezen van de cache, ondergrenzen en communicatie hoeven dat niet te doen | Kwantisatie deelt de latentie niet door dezelfde factor als de bytes |
| Meer Sparks, dezelfde workload | Het lezen van de gewichten per apparaat daalt terwijl er kosten voor collectieve bewerkingen verschijnen | Meer apparaten kunnen een model laten passen zonder één verzoek veel sneller te maken |
| Volledige attention tegenover een model met vensters of een hybride model | De hellingen en het gearceerde gebied verschillen | De archetypen verschillen ook in grootte, dus dit toont gecombineerde ontwerpen |
| Speculatie bij kleine en grote batches | De verificatie wordt over meer tokens verdeeld, maar drafts verbreden de vereniging | De vaste acceptatie is een invoer, geen voorspelling voor uw prompts |
| Een gekleurde cel naast een gearceerde | Het geheugen kan opraken voordat of nadat een snelheidsdoel wordt gemist | Een snelheid die voor een onhaalbare cel is berekend, is niet haalbaar |

### 12.4. Drie doorgerekende scenario's

De regime explorer rekent drie scenario's door met zijn archetypen en aannames. Ze zijn berekend, niet gemeten:

{% include inference-regimes-table.html kind="worked" %}

---

## 13. Bewijs per apparaat, en wat volgt {#devices}

| Apparaat | Status van de schattingen bij lange prompts | Waarop ze berusten |
| --- | --- | --- |
| DGX Spark | **gekalibreerd** | Gefit op 20 configuraties van 15 modellen; v1.0 getest op negen modellen waarop het niet is gefit |
| DGX B300 | **scenario** | De eigen rijen bij 128 tokens en de datasheet, met de aandelen van DGX Spark |
| RTX PRO 6000 Blackwell | **scenario** | idem |
| Jetson AGX Thor | **scenario** | idem |

Gekalibreerd betekent niet dat elk van de 77 rijen op DGX Spark met schattingen is gecontroleerd. Het betekent dat de aandelen op dit apparaat zijn gefit en dat de methode erop is getest.

### 13.1. Een vergelijking met gepubliceerde resultaten {#external-comparison}

InferenceX publiceert TTFT's bij één gebruiker bij 8K tokens. Voor die rijen bestaat geen referentiemeting bij 128 tokens, dus de tabel vergelijkt ze met alleen de gemodelleerde prefill, zonder vaste kosten:

<!-- EXTERNAL_TABLE -->

| Configuratie, prompt van 8K tokens, één gebruiker | Gemeten TTFT | Gemodelleerde prefill, v1.0 | Gemeten ÷ gemodelleerd, v1.0 | Gemodelleerde prefill, v1.1 | Gemeten ÷ gemodelleerd, v1.1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| MiniMax-M3, DGX B300, TP4, vLLM | 155.5 ms | 146 ms | 1.06 | 212 ms | 0.73 |
| MiniMax-M3, DGX B300, TP8, vLLM | 144.1 ms | 73 ms | 1.97 | 121 ms | 1.19 |
| DeepSeek-V4-Pro, DGX B300, TP4, SGLang | 353.8 ms | 404 ms | 0.88 | 556 ms | 0.64 |
| Qwen3.5-397B-A17B, RTX PRO 6000, TP4, via PCIe, SGLang | 826.8 ms | 599 ms | 1.38 | 762 ms | 1.09 |

<!-- /EXTERNAL_TABLE -->

Met de aandelen van v1.0 komen de twee B300-rijen op TP4 binnen 6% en 14% uit, en meten de andere twee langer dan gemodelleerd, met een factor 1.4 en 2. Met de aandelen van v1.1 vallen alle vier binnen een factor 1.6, twee langer en twee korter. Omdat de voorspelling de vaste kosten weglaat, betekent een gemeten waarde eronder, zoals bij de twee TP4-rijen, dat de B300 sneller prefillt dan één snelheid die op Spark is gefit toestaat. Vier rijen uit één bron zijn context, geen validatie, en ze spelen geen rol in de fit.

### 13.2. Open vragen {#next}

| Volgende evaluatie | De vraag die ze beantwoordt |
| --- | --- |
| **Eén TTFT bij 16K tokens per rij in de Explorer** | Of de winst uit sectie 10.6 standhoudt over de hele Explorer |
| **MoE-modellen in BF16, FP8 en FP4 bij lange prompts** | Of één rekensnelheid standhoudt voor modellen buiten de fit (sectie 11.2) |
| **Meer dense modellen** | Of enig gedeeld dense aandeel kan werken, of alleen een gemeten aandeel |
| Documenten, code en conversatie met volledige speculatietellers | Hoe acceptatie en cycluskosten variëren met de inhoud |
| Gecontroleerde chunkgrootte, cacheprecisie en TP, met profilering | Bij welke gemodelleerde kostenpost een residu hoort |
| Meerdere lengtes voor de referentiemeting op dezelfde workloads | Welke nauwkeurigheid elke extra meting oplevert |
| Lange prompts op B300, RTX PRO 6000 en Thor | Of aandelen zich überhaupt tussen apparaten laten overdragen |
| Gespreide aankomsten met gemengde lengtes | De data voor een model van lange prompts onder belasting |

Elk ervan wordt eerst met de huidige versie geschat, daarna gemeten, en pas dan aan de fit toegevoegd.

**Reproduceerbaarheid.** De code, de metingen en de gefitte waarden staan in de repository van de studie, `llm-inference-estimator` op GitHub. Elke fit, score, elk bereik en elke gegenereerde tabel in deze paper is daarmee na te rekenen; de commando's staan aan het eind van bijlage C.

---

## 14. Conclusie: wat een benchmark van 128 tokens u vertelt {#conclusion}

**Hij vertelt u hoe snel een configuratie decodeert, ook bij lange prompts,** zolang hij is gedraaid op de build die u gaat gebruiken. Bij decode doen een korte en een lange prompt bijna hetzelfde werk: dezelfde gewichten, dezelfde kernels, hetzelfde netwerk. Het lezen van de cache dat met de context groeit, is daarnaast meestal klein, en eenvoudige geometrie volstaat om het toe te voegen. Op negen modellen waarop het schattingsmodel niet is gefit, vielen 28 van de 31 schattingen voor gewone decode binnen een factor 1.2 wanneer de korte benchmark uit dezelfde sessie kwam, en ongeveer de helft wanneer hij maanden oud was. Benchmarkrijen actueel houden levert meer op dan het model van decode verfijnen.

**Hij vertelt u veel minder over hoe snel een configuratie een lange prompt verwerkt.** Een prompt van 128 tokens is daarvoor te kort: het grootste deel van zijn tijd gaat naar het lezen van de gewichten en naar overhead. Elk model haalt zijn eigen aandeel van het rekenvermogen van de hardware, en noch de korte benchmark, noch de aandelen van andere modellen brengen dat betrouwbaar aan het licht. Het schattingsmodel liet voor de meeste modellen wel zien hoe de TTFT met de prompt schaalt, wat nuttig is om te zien welke kostenpost haar bepaalt. De absolute waarden waren minder nauwkeurig: gefit op zes modellen zat het er op de volgende negen tot vijf keer naast. Gefit op vijftien, met één effectieve snelheid voor mixture-of-experts-modellen, is de mediane fout ongeveer een factor 1.2 voor een mixture-of-experts-model dat buiten de fit is gehouden en 1.5 voor een dense model.

**Eén extra meting helpt meer dan al het andere dat we hebben geprobeerd.** Eén TTFT bij 16K tokens per configuratie bracht 11 van de 14 langere schattingen binnen een factor 1.2, waar dat er eerst geen waren, en de mediane fout van ×2.27 naar ×1.10. Ze herstelde de twee Gemma-modellen niet, waarvan de curve afbuigt. Op grond van dit bewijs raden we haar aan overal waar alleen korte prompts worden gemeten, en we zijn van plan haar aan het protocol van de Explorer toe te voegen.

**Speculatieve decodering moet worden gemeten op de tekst die ze gaat schrijven.** Op documenten en code lieten correcties die uit andere modellen waren gepoold zich niet overdragen, zelfs niet vanuit dezelfde soort prompt; met de eigen documentverhouding van een configuratie vielen 7 van de 8 schattingen voor lange documenten binnen een factor 1.2.

Het schattingsmodel is nuttig voor wat het aantoonbaar doet: context toevoegen aan een actuele decodemeting, laten zien hoe de TTFT groeit en welke kostenpost haar bepaalt, en kiezen welke configuratie u als volgende meet. Het vervangt de meting niet.

---

## Bijlage A. KV-cache per token {#appendix-kv}

Wat elk model per token context opslaat, berekend uit de gepubliceerde configuratie met één byte per waarde (FP8) op één apparaat. De sessiekolommen vermenigvuldigen dat met de lengte. Dit zijn opslaggroottes: wat een decodestap ervan leest, hangt af van het attention-ontwerp (sectie 5.5). Vensters en recurrente toestand voegen per sessie een vaste hoeveelheid toe, die de Explorer apart telt.

| Model | Attention | Bytes per token | Eén sessie van 32K | Eén sessie van 128K |
| --- | --- | --- | --- | --- |
| GLM-4.6 / 4.7 | GQA, volledig | 188,416 | 6.17 GB | 24.70 GB |
| Tencent Hy3 | GQA, volledig | 163,840 | 5.37 GB | 21.47 GB |
| MiniMax-M2 / M2.5 / M2.7 | GQA, volledig | 126,976 | 4.16 GB | 16.64 GB |
| Qwen3-235B-A22B | GQA, volledig | 96,256 | 3.15 GB | 12.62 GB |
| GLM-4.5-Air | GQA, volledig | 94,208 | 3.09 GB | 12.35 GB |
| MiniMax-M3.1-Flash | hybride, met indexkeys | 69,120 | 2.26 GB | 9.06 GB |
| MiniMax-M3 | hybride, met indexkeys | 68,736 | 2.25 GB | 9.01 GB |
| GLM-5 / 5.1 | MLA + sparse attention | 54,912 | 1.80 GB | 7.20 GB |
| GLM-5.2 / 5.3 | MLA + sparse attention | 47,616 | 1.56 GB | 6.24 GB |
| Gemma-4-31B | GQA + sliding window | 40,960 | 1.34 GB | 5.37 GB |
| DeepSeek-V3.1, Kimi-K2.x | MLA (gekopieerd per TP-rank) | 35,136 | 1.15 GB | 4.61 GB |
| Qwen3.6 / 3.8-27B | hybride lineair (1 op 4 lagen volledig) | 32,768 | 1.07 GB | 4.29 GB |
| gpt-oss-120b | GQA, half sliding (128) | 18,432 | 604 MB | 2.42 GB |
| Qwen3.5-397B-A17B | hybride lineair | 15,360 | 503 MB | 2.01 GB |
| Kimi-K3 | MLA-variant | 13,824 | 453 MB | 1.81 GB |
| Qwen3.6-35B-A3B | hybride lineair | 10,240 | 336 MB | 1.34 GB |
| GLM-5.3-Flash | MLA + sparse attention | 5,984 | 196 MB | 784 MB |
| Nemotron-3.5 (Mamba-hybride) | hybride state-space | 4,096 | 134 MB | 537 MB |
| DeepSeek-V4-Flash | gecomprimeerd | 3,440 | 113 MB | 451 MB |
| DeepSeek-V4.1-Flash | gecomprimeerd | 1,600 | 52 MB | 210 MB |

---

<!-- MODEL_SOURCES_START -->
<details markdown="1">
<summary>Bronnen voor de architectuur: vastgepinde configuraties van de uitgevers</summary>

Deze primaire momentopnamen van de configuraties leveren de afmetingen en laagtypen van de modellen. De repository bewaart elke revisie en de hash van elke configuratie. De cache-indeling en de timing blijven aannames over de implementatie; een configuratie alleen valideert ze niet.

| Model | Configuratie van de uitgever bij de vastgelegde revisie |
| --- | --- |
| Amazon-Ergo | [Amazon-FMR/Ergo-bf16 · 173c7520f36a](https://huggingface.co/Amazon-FMR/Ergo-bf16/blob/173c7520f36aca27fd694aeb5835c42b1a182827/config.json) |
| DeepSeek-V3.1 | [deepseek-ai/DeepSeek-V3.1 · c0781d039fb7](https://huggingface.co/deepseek-ai/DeepSeek-V3.1/blob/c0781d039fb7a1ba2abc4add0bdc293e92d2b8db/config.json) |
| DeepSeek V4 Flash 0731 | [deepseek-ai/DeepSeek-V4-Flash-0731 · 7872f01b1d1f](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731/blob/7872f01b1d1fe23eabc4c98b48bffcef5a386062/config.json) |
| DeepSeek-V4-Flash-Vision-Exp | [deepseek-ai/DeepSeek-V4-Flash-Vision-Exp · 6821d6ad3681](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp/blob/6821d6ad3681a4b137b066b76094fa82ebd0a380/config.json) |
| DeepSeek-V4-Pro | [deepseek-ai/DeepSeek-V4-Pro · b5968e9190ef](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro/blob/b5968e9190ef611bbf34a7229255be88a0e937c1/config.json) |
| DeepSeek-V4-Pro-0813 | [deepseek-ai/DeepSeek-V4-Pro-0813 · 72e1d3230f6c](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813/blob/72e1d3230f6c080a530b0a1d46f8eb4602340597/config.json) |
| DeepSeek-V4.1-Flash | [deepseek-ai/DeepSeek-V4.1-Flash · dba1be0a40aa](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/blob/dba1be0a40aa45a94ad051997016db3960a90277/config.json) |
| DeepSeek-V4.1-Flash-1017 | [deepseek-ai/DeepSeek-V4.1-Flash-1017 · 1bae0e108899](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017/blob/1bae0e1088993b9b82de08f59de5be5a34e42170/config.json) |
| DeepSeek-V4.1-Flash-1214 | [deepseek-ai/DeepSeek-V4.1-Flash-1214 · 1589ebaad349](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/blob/1589ebaad349c28fa53ee02584ff0b48c1728522/config.json) |
| ERNIE-5.5-Flash-Preview | [baidu/ERNIE-5.5-Flash-Preview-BF16 · 33a9925b1750](https://huggingface.co/baidu/ERNIE-5.5-Flash-Preview-BF16/blob/33a9925b17506c5ff57accac2b31a6520c951c4e/config.json) |
| Gemma-4-26B-A4B-it | [google/gemma-4-26b-a4b-it · 4d7ae4984b7d](https://huggingface.co/google/gemma-4-26b-a4b-it/blob/4d7ae4984b7db7de8f8457170b3f1a419ee76d52/config.json) |
| Gemma-4-31B-it | [google/gemma-4-31b-it · 842da3794eaa](https://huggingface.co/google/gemma-4-31b-it/blob/842da3794eaa0b77d5f08bae87a17459d91ff475/config.json) |
| GLM-4.5-Air | [zai-org/GLM-4.5-Air · a24ceef6ce4f](https://huggingface.co/zai-org/GLM-4.5-Air/blob/a24ceef6ce4f3536971efe9b778bdaa1bab18daa/config.json) |
| GLM-4.6 | [zai-org/GLM-4.6 · be72194883d9](https://huggingface.co/zai-org/GLM-4.6/blob/be72194883d968d7923a07e2f61681ea9a2826d1/config.json) |
| GLM-4.7 | [zai-org/GLM-4.7 · 602d01efcdd3](https://huggingface.co/zai-org/GLM-4.7/blob/602d01efcdd332c5238ca4bcede555defbe83eb7/config.json) |
| GLM-5 | [zai-org/GLM-5 · c183ef8c61fa](https://huggingface.co/zai-org/GLM-5/blob/c183ef8c61faee82855eca1ed9bb3a9a7ce3b0b2/config.json) |
| GLM-5.1 | [zai-org/GLM-5.1 · 26e1bd6e011f](https://huggingface.co/zai-org/GLM-5.1/blob/26e1bd6e011feb778d25ae34b09b07074139d92d/config.json) |
| GLM-5.2 | [zai-org/GLM-5.2 · cf457fa734ab](https://huggingface.co/zai-org/GLM-5.2/blob/cf457fa734ab149ffef225f80893eb38c6ff5cdc/config.json) |
| GLM-5.3 | [zai-org/GLM-5.3 · aca966e4e027](https://huggingface.co/zai-org/GLM-5.3/blob/aca966e4e02791568aa6a4ced368624b3d897f42/config.json) |
| GLM-5.3-Flash | [zai-org/GLM-5.3-Flash · eb9eb208eb0d](https://huggingface.co/zai-org/GLM-5.3-Flash/blob/eb9eb208eb0d988989d07a6a12d0fdeb5f52574a/config.json) |
| GPT-OSS 120B | [openai/gpt-oss-120b · b5c939de8f75](https://huggingface.co/openai/gpt-oss-120b/blob/b5c939de8f754692c1647ca79fbf85e8c1e70f8a/config.json) |
| Inkling | [thinkingmachines/Inkling · 828496eeae4c](https://huggingface.co/thinkingmachines/Inkling/blob/828496eeae4c243ff1a22f7f28ff83694f2f7bc9/config.json) |
| Inkling-2-Mini | [thinkingmachines/Inkling-2-Mini · 7a67ae2314b4](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6/config.json) |
| Kimi-K2-Thinking | [moonshotai/Kimi-K2-Thinking · a51ccc050d73](https://huggingface.co/moonshotai/Kimi-K2-Thinking/blob/a51ccc050d73dab088bf7b0e2dd9b30ae85a4e55/config.json) |
| Kimi-K2.5 | [moonshotai/Kimi-K2.5 · 4d01dfe0332d](https://huggingface.co/moonshotai/Kimi-K2.5/blob/4d01dfe0332d63057c186e0b262165819efb6611/config.json) |
| Kimi-K2.6 | [moonshotai/Kimi-K2.6 · 7eb5002f6aad](https://huggingface.co/moonshotai/Kimi-K2.6/blob/7eb5002f6aadc958aed6a9177b7ed26bb94011bb/config.json) |
| Kimi K3 | [moonshotai/Kimi-K3 · f831ab668142](https://huggingface.co/moonshotai/Kimi-K3/blob/f831ab66814297da540d832a5235f8e904f29d06/config.json) |
| Kimi-K3.1-Pro | [moonshotai/Kimi-K3.1-Pro · d9e99b0792a5](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/blob/d9e99b0792a5e93b78ea9bea62a68167e36ddd9e/config.json) |
| Laguna-S-2.1 | [poolside/Laguna-S-2.1 · 0f573140834b](https://huggingface.co/poolside/Laguna-S-2.1/blob/0f573140834b11cfac0c2af97a101a7a69a13e22/config.json) |
| MiMo-V2.5-Pro | [XiaomiMiMo/MiMo-V2.5-Pro · 21d1ecfecd7b](https://huggingface.co/XiaomiMiMo/MiMo-V2.5-Pro/blob/21d1ecfecd7bd70f31be25ca49d7edd21f003659/config.json) |
| MiMo-V2.6-Flash-RL | [XiaomiMiMo/MiMo-V2.6-Flash-RL · 5711b2681699](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Flash-RL/blob/5711b268169967567844e1e560e8a3966da959b1/config.json) |
| MiMo-V2.6-Pro-MOPD | [XiaomiMiMo/MiMo-V2.6-Pro-MOPD · adea8e2c5373](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Pro-MOPD/blob/adea8e2c5373181e5a973fa1ecb343cb31af214b/config.json) |
| MiMo-V2.6-Pro-RL | [XiaomiMiMo/MiMo-V2.6-Pro-RL · 73875d00b30a](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Pro-RL/blob/73875d00b30a89ef8cc353a0b60b0e9f9561952d/config.json) |
| MiniMax-M2 | [MiniMaxAI/MiniMax-M2 · 757303d492a5](https://huggingface.co/MiniMaxAI/MiniMax-M2/blob/757303d492a50514c312788b5247a4f696a4c6a3/config.json) |
| MiniMax-M2.5 | [MiniMaxAI/MiniMax-M2.5 · f710177d938e](https://huggingface.co/MiniMaxAI/MiniMax-M2.5/blob/f710177d938eff80b684d42c5aa84b382612f21f/config.json) |
| MiniMax-M2.7 | [MiniMaxAI/MiniMax-M2.7 · d494266a4aff](https://huggingface.co/MiniMaxAI/MiniMax-M2.7/blob/d494266a4affc0d2995ba1fa35c8481cbd84294b/config.json) |
| MiniMax-M3 | [MiniMaxAI/MiniMax-M3 · f0e1c1e04d40](https://huggingface.co/MiniMaxAI/MiniMax-M3/blob/f0e1c1e04d40177e4673a22097036854f536e9c0/config.json) |
| MiniMax-M3.1-Flash | [MiniMaxAI/MiniMax-M3.1-Flash · 2f33a8b9ae49](https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash/blob/2f33a8b9ae49ce7b51c994df97166a7fd059bc2e/config.json) |
| Mistral-Large-4-1T-A52B | [mistralai/Mistral-Large-4-1T-A52B · af26e7869af6](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B/blob/af26e7869af601441d5cdf75a1272469ddc3d059/config.json) |
| Muse-Glimmer-30B | [meta-models/Muse-Glimmer-30B · a4e59da52a7b](https://huggingface.co/meta-models/Muse-Glimmer-30B/blob/a4e59da52a7bc87ae7251dd5545c0dd437c44b68/config.json) |
| Muse-Spark-Open-816B-A42B | [meta-models/Muse-Spark-Open-816B-A42B · 0fb02478b025](https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B/blob/0fb02478b02565b2ce7fc57e6051c91172774ac9/config.json) |
| Nemotron-3-Ultra | [nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16 · 77df655d5e9f](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16/blob/77df655d5e9f8362164ed14dd8b48f8bce657498/config.json) |
| NVIDIA-Nemotron-3.5-Bolt-74B-A9B | [nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16 · e09a4cedb178](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16/blob/e09a4cedb1787db1760375ee5539f222cae0c672/config.json) |
| NVIDIA-Nemotron-3.5-Super-VL-120B-A12B | [nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16 · 1f8953f7f093](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16/blob/1f8953f7f0935358e3605150d22bc15df062061c/config.json) |
| Qwen3-235B-A22B | [Qwen/Qwen3-235B-A22B-Instruct-2507 · ac9c66cc9b46](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507/blob/ac9c66cc9b46af7306746a9250f23d47083d689e/config.json) |
| Qwen3-4B-Instruct-2507 | [Qwen/Qwen3-4B-Instruct-2507 · cdbee75f17c0](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/config.json) |
| Qwen3-Coder-30B-A3B-Instruct | [Qwen/Qwen3-Coder-30B-A3B-Instruct · b2cff646eb4b](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/b2cff646eb4bb1d68355c01b18ae02e7cf42d120/config.json) |
| Qwen3-VL-30B-A3B-Instruct | [Qwen/Qwen3-VL-30B-A3B-Instruct · 9c4b90e1e4ba](https://huggingface.co/Qwen/Qwen3-VL-30B-A3B-Instruct/blob/9c4b90e1e4ba969fd3b5378b57d966d725f1b86c/config.json) |
| Qwen3.5-27B | [Qwen/Qwen3.5-27B · fc05daec18b0](https://huggingface.co/Qwen/Qwen3.5-27B/blob/fc05daec18b0a78c049392ed2e771dde82bdf654/config.json) |
| Qwen3.5-35B-A3B | [Qwen/Qwen3.5-35B-A3B · 59d61f3ce65a](https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/59d61f3ce65a6d9863b86d2e96597125219dc754/config.json) |
| Qwen3.5-397B-A17B | [Qwen/Qwen3.5-397B-A17B · 8472618112ab](https://huggingface.co/Qwen/Qwen3.5-397B-A17B/blob/8472618112abcbd45acbcdc58436aff4233c23f7/config.json) |
| Qwen3.6-27B | [Qwen/Qwen3.6-27B · 6a9e13bd6fc8](https://huggingface.co/Qwen/Qwen3.6-27B/blob/6a9e13bd6fc8f0983b9b99948120bc37f49c13e9/config.json) |
| Qwen3.6-35B-A3B | [Qwen/Qwen3.6-35B-A3B · 995ad96eacd9](https://huggingface.co/Qwen/Qwen3.6-35B-A3B/blob/995ad96eacd98c81ed38be0c5b274b04031597b0/config.json) |
| Qwen3.8-2.4T-A95B | [Qwen/Qwen3.8-2.4T-A95B · 207bd685a7e3](https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B/blob/207bd685a7e3696cfaff12ded7c6a7ea0f88c996/config.json) |
| Qwen3.8-27B | [Qwen/Qwen3.8-27B · 1d4bf0f2ff60](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/config.json) |
| Qwen3.8-Flash-Next | [Qwen/Qwen3.8-Flash-Next · de4b8e4d43b9](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/de4b8e4d43b917e7706784d8bb445c9af86a3540/config.json) |
| Qwen4-35B-A3B | [Qwen/Qwen4-35B-A3B · 849378c8db0d](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/849378c8db0d4537b7c6731738147378729d8920/config.json) |
| Ripple-65B-Preview | [ricursiveAI/Ripple-65B-Preview · 4f872a1ef137](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/4f872a1ef1376a1962c56bab6d874d017be7eb96/config.json) |
| Step-5-Preview | [stepfun-ai/Step-5-Preview · 364b3b03fed2](https://huggingface.co/stepfun-ai/Step-5-Preview/blob/364b3b03fed2477aa0953fe855a2c4c8c48ee3cc/config.json) |
| Tencent-Hy3 | [tencent/Hy3 · a960ebc3da32](https://huggingface.co/tencent/Hy3/blob/a960ebc3da325ba167f069f76c41eb62c9280d22/config.json) |
| Tencent-Hy4-flash | [tencent/Hy4-flash · eccd3123eec7](https://huggingface.co/tencent/Hy4-flash/blob/eccd3123eec73f2040f4c9ed0de1883593470510/config.json) |
| Tencent-Hy4-preview | [tencent/Hy4-preview · 705d81ee5156](https://huggingface.co/tencent/Hy4-preview/blob/705d81ee51566a186d645b74c974d642ef2828fe/config.json) |

</details>
<!-- MODEL_SOURCES_END -->

## Bijlage B. De metingen met lange prompts {#appendix-measurements}

<!-- APPENDIX_B -->


Elke cel uit de eerste meetreeks die het schattingsmodel gebruikt, herhalingen inbegrepen, in de volgorde van de bron. De runrecords bevatten ook cellen die het niet gebruikt: een acceptatieladder van 2 december waarbij 6–27% van de prompttokens uit de cache kwam (sectie 8.3), nog één documentcel en verscheidene herhalingen bij 128 tokens. Eén gebruiker; elke waarde is het gemiddelde van twee of drie verzoeken (hun spreiding staat in sectie 8.4 en in de runrecords). Opgevulde prompts, echte documenten en code worden beschreven in sectie 8.2; een overbruggingscel van 128 tokens is een meting met unieke prefix van de eigen build van de rij (sectie 8.5). Een streepje is een waarde die niet is gemeten, of die is uitgesloten met de oorzaak vastgelegd in het bronrecord. De decodesnelheid is 1000 ÷ de opgeslagen ITL in milliseconden.

| Configuratie | Prompttokens | Antwoordtokens | Speculatie | Prompt | KV-cache | TTFT (ms) | Decode (tok/s) |
| --- | ---: | ---: | --- | --- | --- | ---: | ---: |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | 4,096 | 16 | aan | opgevuld | FP8 | 1,875 | — |
|  | 16,384 | 16 | aan | opgevuld |  | 10,181 | — |
|  | 65,536 | 16 | aan | opgevuld |  | 54,208 | — |
|  | 32,768 | 256 | aan | opgevuld |  | 22,804 | 28.4 |
|  | 1,024 | 256 | aan | opgevuld |  | 504 | 34.2 |
|  | 1,024 | 256 | uit | opgevuld |  | 444 | 11.1 |
|  | 32,768 | 256 | uit | opgevuld |  | 19,708 | 10.6 |
|  | 1,106 | 256 | aan | echt document |  | 543 | 30.8 |
|  | 958 | 256 | aan | code |  | 416 | 26.3 |
|  | 4,335 | 256 | aan | echt document |  | 1,971 | 27.1 |
|  | 17,854 | 256 | aan | echt document |  | 9,631 | 26.5 |
|  | 36,889 | 256 | aan | echt document |  | 22,713 | 30.5 |
|  | 74,518 | 256 | aan | echt document |  | 56,963 | 29.2 |
|  | 4,096 | 256 | aan | opgevuld |  | 1,881 | 32.8 |
|  | 16,384 | 256 | aan | opgevuld |  | 8,953 | 31.9 |
|  | 65,536 | 256 | aan | opgevuld |  | 48,257 | 30.7 |
|  | 4,096 | 256 | uit | opgevuld |  | 1,815 | 11.0 |
|  | 16,384 | 256 | uit | opgevuld |  | 8,938 | 10.8 |
|  | 65,536 | 256 | uit | opgevuld |  | 47,705 | 10.1 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | 128 | 128 | aan | overbrugging, 128 tokens | BF16 | 334 | 36.2 |
|  | 4,096 | 16 | aan | opgevuld |  | 1,859 | — |
|  | 16,384 | 16 | aan | opgevuld |  | 7,072 | — |
|  | 65,536 | 16 | aan | opgevuld |  | 29,184 | — |
|  | 32,768 | 256 | aan | opgevuld |  | 14,693 | 23.6 |
|  | 1,024 | 256 | aan | opgevuld |  | 661 | 26.0 |
|  | 1,024 | 256 | uit | opgevuld |  | — | 16.9 |
|  | 32,768 | 256 | uit | opgevuld |  | 16,627 | 16.8 |
|  | 1,105 | 256 | aan | echt document |  | 1,329 | 22.6 |
|  | 957 | 256 | aan | code |  | 781 | 18.5 |
|  | 4,334 | 256 | aan | echt document |  | 2,847 | 24.0 |
|  | 17,855 | 256 | aan | echt document |  | 10,397 | 22.1 |
|  | 36,889 | 256 | aan | echt document |  | 20,987 | 22.5 |
|  | 74,520 | 256 | aan | echt document |  | 45,193 | 23.4 |
|  | 4,096 | 256 | aan | opgevuld |  | 3,121 | 24.7 |
|  | 16,384 | 256 | aan | opgevuld |  | 7,117 | 24.9 |
|  | 65,536 | 256 | aan | opgevuld |  | 29,245 | 24.4 |
|  | 4,096 | 256 | uit | opgevuld |  | — | 16.8 |
|  | 16,384 | 256 | uit | opgevuld |  | 7,380 | 16.5 |
|  | 65,536 | 256 | uit | opgevuld |  | 28,444 | 16.7 |
|  | 1,105 | 256 | aan | echt document |  | 850 | 23.4 |
|  | 4,096 | 256 | aan | opgevuld |  | 1,836 | 25.8 |
|  | 16,384 | 256 | aan | opgevuld |  | 7,359 | 24.6 |
|  | 17,854 | 256 | aan | echt document |  | 14,902 | 21.3 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | 4,096 | 16 | aan | opgevuld | FP8 | 1,688 | — |
|  | 16,384 | 16 | aan | opgevuld |  | 7,079 | — |
|  | 65,536 | 16 | aan | opgevuld |  | 27,850 | — |
|  | 32,768 | 256 | aan | opgevuld |  | 13,585 | 26.7 |
|  | 1,024 | 256 | aan | opgevuld |  | 619 | 29.6 |
|  | 1,024 | 256 | uit | opgevuld |  | 724 | 30.0 |
|  | 32,768 | 256 | uit | opgevuld |  | 14,492 | 27.9 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | 128 | 128 | aan | overbrugging, 128 tokens | FP8 | 499 | 32.9 |
|  | 4,096 | 16 | aan | opgevuld |  | 2,415 | — |
|  | 16,384 | 16 | aan | opgevuld |  | 10,251 | — |
|  | 65,536 | 16 | aan | opgevuld |  | 53,997 | — |
|  | 32,768 | 256 | aan | opgevuld |  | 22,638 | 22.1 |
|  | 1,024 | 256 | aan | opgevuld |  | 742 | 22.6 |
|  | 1,024 | 256 | uit | opgevuld |  | 789 | 26.5 |
|  | 32,768 | 256 | uit | opgevuld |  | 16,628 | 25.8 |
|  | 1,029 | 256 | aan | echt document |  | 976 | 35.2 |
|  | 850 | 256 | aan | code |  | 692 | 28.6 |
|  | 4,181 | 256 | aan | echt document |  | 2,506 | 39.1 |
|  | 17,249 | 256 | aan | echt document |  | 10,608 | 37.0 |
|  | 35,800 | 256 | aan | echt document |  | 24,846 | 29.9 |
|  | 72,642 | 256 | aan | echt document |  | 61,824 | 32.5 |
|  | 4,096 | 256 | uit | opgevuld |  | 2,458 | 26.6 |
|  | 16,384 | 256 | uit | opgevuld |  | 7,444 | 25.8 |
|  | 65,536 | 256 | uit | opgevuld |  | 40,786 | 24.7 |
|  | 1,029 | 256 | aan | echt document |  | 803 | 34.5 |
|  | 4,096 | 256 | aan | opgevuld |  | 2,432 | 22.6 |
|  | 16,384 | 256 | aan | opgevuld |  | 10,520 | 24.1 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | 128 | 128 | aan | overbrugging, 128 tokens | FP8 | 407 | 54.3 |
|  | 4,096 | 16 | aan | opgevuld |  | 1,679 | — |
|  | 16,384 | 16 | aan | opgevuld |  | 5,357 | — |
|  | 65,536 | 16 | aan | opgevuld |  | 26,401 | — |
|  | 32,768 | 256 | aan | opgevuld |  | 11,403 | 29.0 |
|  | 1,024 | 256 | aan | opgevuld |  | 481 | 37.5 |
|  | 1,029 | 256 | aan | echt document |  | 765 | 49.8 |
|  | 852 | 256 | aan | code |  | 647 | 38.9 |
|  | 4,182 | 256 | aan | echt document |  | 1,482 | 56.2 |
|  | 17,250 | 256 | aan | echt document |  | 5,619 | 48.1 |
|  | 35,800 | 256 | aan | echt document |  | 12,634 | 49.5 |
|  | 72,643 | 256 | aan | echt document |  | 30,548 | 32.7 |
|  | 4,096 | 256 | uit | opgevuld |  | 1,370 | 37.3 |
|  | 16,384 | 256 | uit | opgevuld |  | 4,988 | 36.6 |
|  | 65,536 | 256 | uit | opgevuld |  | 27,928 | 34.8 |
|  | 1,030 | 256 | aan | echt document |  | 499 | 51.0 |
|  | 4,096 | 256 | aan | opgevuld |  | 1,459 | 37.2 |
|  | 16,384 | 256 | aan | opgevuld |  | 5,604 | 37.0 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | 4,096 | 16 | aan | opgevuld | BF16 | 2,680 | — |
|  | 16,384 | 16 | aan | opgevuld |  | 5,786 | — |
|  | 65,536 | 16 | aan | opgevuld |  | 26,533 | — |
|  | 32,768 | 256 | aan | opgevuld |  | 12,319 | 46.7 |
|  | 1,024 | 256 | aan | opgevuld |  | — | 44.2 |
|  | 1,024 | 256 | uit | opgevuld |  | — | 39.4 |
|  | 32,768 | 256 | uit | opgevuld |  | 12,714 | 33.9 |
| DeepSeek-V4.1-Flash-1017, FP8, 4× DGX Spark, TP4, vLLM, DSpark, 5 voorgesteld | 65,536 | 16 | aan | opgevuld | BF16 | 33,752 | — |
|  | 1,024 | 256 | uit | opgevuld |  | 863 | 15.4 |
|  | 32,768 | 256 | uit | opgevuld |  | 16,734 | 15.4 |
|  | 986 | 256 | aan | echt document |  | 1,353 | 49.8 |
|  | 861 | 256 | aan | code |  | 905 | 44.1 |
|  | 3,999 | 256 | aan | echt document |  | 2,559 | 49.8 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | 128 | 128 | uit | overbrugging, 128 tokens | BF16 | 178 | 9.5 |
|  | 1,106 | 256 | uit | echt document |  | 472 | 9.4 |
|  | 958 | 256 | uit | code |  | 465 | 9.4 |
|  | 4,334 | 256 | uit | echt document |  | 1,668 | 9.3 |
|  | 17,853 | 256 | uit | echt document |  | 7,364 | 9.0 |
|  | 36,889 | 256 | uit | echt document |  | 17,619 | 8.9 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | 128 | 128 | uit | opgevuld | BF16 | 123 | 12.7 |
|  | 1,024 | 256 | uit | opgevuld |  | 315 | 12.6 |
|  | 4,096 | 256 | uit | opgevuld |  | 1,286 | 12.5 |
|  | 16,384 | 256 | uit | opgevuld |  | 5,791 | 12.0 |
|  | 17,854 | 256 | uit | echt document |  | 6,421 | 11.9 |
|  | 36,889 | 256 | uit | echt document |  | 15,402 | 11.2 |
|  | 74,520 | 256 | uit | echt document |  | 39,128 | 10.0 |
|  | 32,768 | 256 | uit | opgevuld |  | 13,392 | 11.3 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | 128 | 128 | uit | opgevuld | BF16 | 170 | 8.0 |
|  | 1,024 | 256 | uit | opgevuld |  | 482 | 8.0 |
|  | 4,096 | 256 | uit | opgevuld |  | 1,829 | 8.0 |
|  | 16,384 | 256 | uit | opgevuld |  | 7,961 | 7.8 |
|  | 17,854 | 256 | uit | echt document |  | 8,608 | 7.7 |
|  | 36,890 | 256 | uit | echt document |  | 19,835 | 7.4 |
|  | 74,520 | 256 | uit | echt document |  | 48,340 | 6.9 |

<!-- /APPENDIX_B -->

---

## Bijlage C. Validatiepunten {#appendix-validation}

<!-- APPENDIX_C -->


Elk punt van de leave-one-out-test en de lengtetest uit sectie 9.7, van v1.0. De voorspellingen komen uit de fit zonder de achtergehouden data; de gemeten TTFT is het opgeslagen gemiddelde en de gemeten TPS is 1000 ÷ de opgeslagen ITL. De laatste kolom deelt gemeten door voorspeld. De lengtetest houdt elke cel boven 18K tokens buiten elke fit en evalueert 32K en meer. Bij overdracht worden alle builds en TP-groottes van het model weggelaten. Elke controle gaat uit van de referentiemeting bij 128 tokens van de configuratie, of van de eigen cel bij 128 tokens van de build waar de rij met een andere build is gemeten; lengtecontroles voor gewone decode van speculatieve rijen gaan uit van hun kortste punt met speculatie uit.

**Lengte-extrapolatie**

| Configuratie | Maatstaf | Speculatie | Prompttokens | Prompt | Voorspeld | Gemeten | Gemeten ÷ voorspeld |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 41.0 | 46.7 | ×1.14 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TPS | uit | 32,768 | opgevuld | 36.3 | 33.9 | ×0.93 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 10,894.8 | 12,319.0 | ×1.13 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 22,015.6 | 26,533.0 | ×1.21 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 21.5 | 22.1 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 35,800 | echt document | 33.0 | 29.9 | ×0.91 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 72,642 | echt document | 32.5 | 32.5 | ×1.00 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | uit | 32,768 | opgevuld | 26.0 | 25.8 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | uit | 65,536 | opgevuld | 25.5 | 24.7 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 20,210.4 | 22,638.0 | ×1.12 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 35,800 | echt document | 22,419.4 | 24,846.0 | ×1.11 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 42,087.3 | 53,997.0 | ×1.28 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 72,642 | echt document | 47,093.3 | 61,824.0 | ×1.31 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 35.7 | 29.0 | ×0.81 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 35,800 | echt document | 48.0 | 49.5 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 72,643 | echt document | 47.5 | 32.7 | ×0.69 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 10,329.7 | 11,403.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 35,800 | echt document | 11,448.4 | 12,634.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 21,421.3 | 26,401.0 | ×1.23 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 72,643 | echt document | 23,957.8 | 30,548.0 | ×1.28 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 28.0 | 26.7 | ×0.95 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TPS | uit | 32,768 | opgevuld | 29.1 | 27.9 | ×0.96 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 16,564.1 | 13,585.0 | ×0.82 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 33,119.5 | 27,850.0 | ×0.84 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 36,890 | echt document | 7.4 | 7.4 | ×0.99 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 74,520 | echt document | 6.9 | 6.9 | ×0.99 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TTFT (ms) | uit | 36,890 | echt document | 19,110.8 | 19,835.0 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TTFT (ms) | uit | 74,520 | echt document | 43,015.9 | 48,340.0 | ×1.12 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 32,768 | opgevuld | 31.8 | 28.4 | ×0.89 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 36,889 | echt document | 28.6 | 30.5 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 65,536 | opgevuld | 30.8 | 30.7 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 74,518 | echt document | 27.6 | 29.2 | ×1.06 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | uit | 32,768 | opgevuld | 10.6 | 10.6 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | uit | 65,536 | opgevuld | 10.2 | 10.1 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 32,768 | opgevuld | 11.4 | 11.3 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 36,889 | echt document | 11.3 | 11.2 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 74,520 | echt document | 10.1 | 10.0 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TTFT (ms) | uit | 32,768 | opgevuld | 12,420.2 | 13,392.0 | ×1.08 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TTFT (ms) | uit | 36,889 | echt document | 14,276.5 | 15,402.0 | ×1.08 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TTFT (ms) | uit | 74,520 | echt document | 33,263.5 | 39,128.0 | ×1.18 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | TPS | uit | 36,889 | echt document | 8.9 | 8.9 | ×1.01 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | TTFT (ms) | uit | 36,889 | echt document | 14,308.5 | 17,619.0 | ×1.23 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 32,768 | opgevuld | 24.9 | 23.6 | ×0.95 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 36,889 | echt document | 22.0 | 22.5 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 65,536 | opgevuld | 24.9 | 24.4 | ×0.98 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 74,520 | echt document | 22.0 | 23.4 | ×1.06 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | uit | 32,768 | opgevuld | 16.9 | 16.8 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | uit | 65,536 | opgevuld | 16.9 | 16.7 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 15,532.2 | 14,693.0 | ×0.95 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 36,889 | echt document | 17,819.3 | 20,987.0 | ×1.18 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 31,168.1 | 29,184.0 | ×0.94 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 31,168.1 | 29,245.0 | ×0.94 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 74,520 | echt document | 35,721.0 | 45,193.0 | ×1.27 |

**Overdracht naar een heel model**

| Configuratie | Maatstaf | Speculatie | Prompttokens | Prompt | Voorspeld | Gemeten | Gemeten ÷ voorspeld |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TPS | aan | 1,024 | opgevuld | 39.1 | 44.2 | ×1.13 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 33.8 | 46.7 | ×1.38 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 1,504.1 | 2,680.0 | ×1.78 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 5,320.7 | 5,786.0 | ×1.09 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 10,812.4 | 12,319.0 | ×1.14 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 22,898.9 | 26,533.0 | ×1.16 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 1,024 | opgevuld | 23.4 | 22.6 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 1,029 | echt document | 18.3 | 35.2 | ×1.93 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 1,029 | echt document | 18.3 | 34.5 | ×1.89 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 4,096 | opgevuld | 22.9 | 22.6 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 4,181 | echt document | 17.8 | 39.1 | ×2.19 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 16,384 | opgevuld | 22.1 | 24.1 | ×1.09 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 17,249 | echt document | 17.2 | 37.0 | ×2.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 22.1 | 22.1 | ×1.00 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 35,800 | echt document | 17.3 | 29.9 | ×1.73 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TPS | aan | 72,642 | echt document | 17.6 | 32.5 | ×1.85 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 1,024 | opgevuld | 823.4 | 742.0 | ×0.90 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 1,029 | echt document | 825.8 | 976.0 | ×1.18 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 1,029 | echt document | 825.8 | 803.0 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 2,345.8 | 2,415.0 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 2,345.8 | 2,432.0 | ×1.04 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 4,181 | echt document | 2,388.4 | 2,506.0 | ×1.05 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 9,165.2 | 10,251.0 | ×1.12 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 9,165.2 | 10,520.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 17,249 | echt document | 10,036.0 | 10,608.0 | ×1.06 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 19,347.1 | 22,638.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 35,800 | echt document | 21,585.8 | 24,846.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 42,534.6 | 53,997.0 | ×1.27 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 72,642 | echt document | 48,112.5 | 61,824.0 | ×1.28 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 1,024 | opgevuld | 43.2 | 37.5 | ×0.87 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 1,029 | echt document | 33.7 | 49.8 | ×1.48 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 1,030 | echt document | 33.6 | 51.0 | ×1.52 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 4,096 | opgevuld | 42.1 | 37.2 | ×0.88 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 4,182 | echt document | 32.8 | 56.2 | ×1.71 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 16,384 | opgevuld | 40.7 | 37.0 | ×0.91 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 17,250 | echt document | 31.8 | 48.1 | ×1.51 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 40.7 | 29.0 | ×0.71 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 35,800 | echt document | 31.9 | 49.5 | ×1.55 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TPS | aan | 72,643 | echt document | 32.4 | 32.7 | ×1.01 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 1,024 | opgevuld | 483.8 | 481.0 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 1,029 | echt document | 485.0 | 765.0 | ×1.58 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 1,030 | echt document | 485.3 | 499.0 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 1,245.3 | 1,679.0 | ×1.35 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 1,245.3 | 1,459.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 4,182 | echt document | 1,266.9 | 1,482.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 4,656.4 | 5,357.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 4,656.4 | 5,604.0 | ×1.20 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 17,250 | echt document | 5,092.1 | 5,619.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 9,749.1 | 11,403.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 35,800 | echt document | 10,868.8 | 12,634.0 | ×1.16 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 21,346.4 | 26,401.0 | ×1.24 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | aan | 72,643 | echt document | 24,136.6 | 30,548.0 | ×1.27 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TPS | aan | 1,024 | opgevuld | 28.7 | 29.6 | ×1.03 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TPS | aan | 32,768 | opgevuld | 27.5 | 26.7 | ×0.97 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 1,024 | opgevuld | 927.6 | 619.0 | ×0.67 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 2,477.3 | 1,688.0 | ×0.68 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 9,016.0 | 7,079.0 | ×0.79 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 18,006.0 | 13,585.0 | ×0.75 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 36,272.8 | 27,850.0 | ×0.77 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 1,024 | opgevuld | 8.0 | 8.0 | ×1.00 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 4,096 | opgevuld | 7.9 | 8.0 | ×1.01 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 16,384 | opgevuld | 7.4 | 7.8 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 17,854 | echt document | 7.4 | 7.7 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 36,890 | echt document | 6.8 | 7.4 | ×1.08 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 74,520 | echt document | 5.9 | 6.9 | ×1.17 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 958 | code | 40.4 | 26.3 | ×0.65 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 1,024 | opgevuld | 44.1 | 34.2 | ×0.78 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 1,106 | echt document | 51.9 | 30.8 | ×0.59 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 4,096 | opgevuld | 43.4 | 32.8 | ×0.76 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 4,335 | echt document | 50.8 | 27.1 | ×0.53 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 16,384 | opgevuld | 39.3 | 31.9 | ×0.81 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 17,854 | echt document | 45.3 | 26.5 | ×0.58 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 32,768 | opgevuld | 36.2 | 28.4 | ×0.78 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 36,889 | echt document | 40.8 | 30.5 | ×0.75 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 65,536 | opgevuld | 32.0 | 30.7 | ×0.96 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TPS | aan | 74,518 | echt document | 34.6 | 29.2 | ×0.84 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 1,024 | opgevuld | 12.6 | 12.6 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 4,096 | opgevuld | 12.3 | 12.5 | ×1.02 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 16,384 | opgevuld | 11.2 | 12.0 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 17,854 | echt document | 11.1 | 11.9 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 32,768 | opgevuld | 10.1 | 11.3 | ×1.12 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 36,889 | echt document | 9.9 | 11.2 | ×1.13 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, geen speculatie | TPS | uit | 74,520 | echt document | 8.0 | 10.0 | ×1.25 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | TPS | uit | 958 | code | 9.7 | 9.4 | ×0.97 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | TPS | uit | 1,106 | echt document | 9.7 | 9.4 | ×0.97 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | TPS | uit | 4,334 | echt document | 9.5 | 9.3 | ×0.98 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | TPS | uit | 17,853 | echt document | 8.8 | 9.0 | ×1.02 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, geen speculatie | TPS | uit | 36,889 | echt document | 8.0 | 8.9 | ×1.12 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 957 | code | 23.4 | 18.5 | ×0.79 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 1,024 | opgevuld | 24.8 | 26.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 1,105 | echt document | 30.0 | 22.6 | ×0.75 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 1,105 | echt document | 30.0 | 23.4 | ×0.78 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 4,096 | opgevuld | 24.7 | 24.7 | ×1.00 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 4,096 | opgevuld | 24.7 | 25.8 | ×1.04 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 4,334 | echt document | 29.9 | 24.0 | ×0.80 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 16,384 | opgevuld | 24.2 | 24.9 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 16,384 | opgevuld | 24.2 | 24.6 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 17,854 | echt document | 29.2 | 21.3 | ×0.73 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 17,855 | echt document | 29.2 | 22.1 | ×0.75 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 32,768 | opgevuld | 23.8 | 23.6 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 36,889 | echt document | 28.8 | 22.5 | ×0.78 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 65,536 | opgevuld | 24.0 | 24.4 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TPS | aan | 74,520 | echt document | 29.0 | 23.4 | ×0.81 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 957 | code | 582.7 | 781.0 | ×1.34 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 1,024 | opgevuld | 605.7 | 661.0 | ×1.09 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 1,105 | echt document | 633.6 | 1,329.0 | ×2.10 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 1,105 | echt document | 633.6 | 850.0 | ×1.34 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 1,686.0 | 1,859.0 | ×1.10 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 1,686.0 | 3,121.0 | ×1.85 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 4,096 | opgevuld | 1,686.0 | 1,836.0 | ×1.09 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 4,334 | echt document | 2,094.2 | 2,847.0 | ×1.36 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 7,008.6 | 7,072.0 | ×1.01 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 7,008.6 | 7,117.0 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 16,384 | opgevuld | 7,008.6 | 7,359.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 17,854 | echt document | 7,854.2 | 14,902.0 | ×1.90 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 17,855 | echt document | 7,854.5 | 10,397.0 | ×1.32 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 14,128.8 | 14,693.0 | ×1.04 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 36,889 | echt document | 16,246.0 | 20,987.0 | ×1.29 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 28,448.9 | 29,184.0 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 28,448.9 | 29,245.0 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | aan | 74,520 | echt document | 32,655.1 | 45,193.0 | ×1.38 |

**Lengte-extrapolatie: de tragere SGLang-build van Qwen3.8-27B**

| Configuratie | Maatstaf | Speculatie | Prompttokens | Prompt | Voorspeld | Gemeten | Gemeten ÷ voorspeld |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TTFT (ms) | aan | 32,768 | opgevuld | 12,468.2 | 22,804.0 | ×1.83 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TTFT (ms) | aan | 36,889 | echt document | 14,304.1 | 22,713.0 | ×1.59 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 28,207.1 | 54,208.0 | ×1.92 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TTFT (ms) | aan | 65,536 | opgevuld | 28,207.1 | 48,257.0 | ×1.71 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TTFT (ms) | aan | 74,518 | echt document | 33,187.9 | 56,963.0 | ×1.72 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 12,468.2 | 19,708.0 | ×1.58 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 voorgesteld | TTFT (ms) | uit | 65,536 | opgevuld | 28,207.1 | 47,705.0 | ×1.69 |

**Lengte-extrapolatie: cellen met de andere speculatie-instelling (diagnostisch, niet gescoord)**

| Configuratie | Maatstaf | Speculatie | Prompttokens | Prompt | Voorspeld | Gemeten | Gemeten ÷ voorspeld |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 10,894.8 | 12,714.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 20,210.4 | 16,628.0 | ×0.82 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 65,536 | opgevuld | 42,087.3 | 40,786.0 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 65,536 | opgevuld | 21,421.3 | 27,928.0 | ×1.30 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 16,564.1 | 14,492.0 | ×0.87 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 15,532.2 | 16,627.0 | ×1.07 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | uit | 65,536 | opgevuld | 31,168.1 | 28,444.0 | ×0.91 |

**Overdracht naar een heel model: cellen met de andere speculatie-instelling (diagnostisch, niet gescoord)**

| Configuratie | Maatstaf | Speculatie | Prompttokens | Prompt | Voorspeld | Gemeten | Gemeten ÷ voorspeld |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 10,812.4 | 12,714.0 | ×1.18 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 1,024 | opgevuld | 823.4 | 789.0 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 4,096 | opgevuld | 2,345.8 | 2,458.0 | ×1.05 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 16,384 | opgevuld | 9,165.2 | 7,444.0 | ×0.81 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 19,347.1 | 16,628.0 | ×0.86 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 65,536 | opgevuld | 42,534.6 | 40,786.0 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 4,096 | opgevuld | 1,245.3 | 1,370.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 16,384 | opgevuld | 4,656.4 | 4,988.0 | ×1.07 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 voorgesteld | TTFT (ms) | uit | 65,536 | opgevuld | 21,346.4 | 27,928.0 | ×1.31 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | uit | 1,024 | opgevuld | 927.6 | 724.0 | ×0.78 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 18,006.0 | 14,492.0 | ×0.80 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | uit | 16,384 | opgevuld | 7,008.6 | 7,380.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | uit | 32,768 | opgevuld | 14,128.8 | 16,627.0 | ×1.18 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 voorgesteld | TTFT (ms) | uit | 65,536 | opgevuld | 28,448.9 | 28,444.0 | ×1.00 |

<!-- /APPENDIX_C -->

**De tweede meetreeks: elke gescoorde cel uit sectie 10**

De schattingen zijn die van v1.0, vanuit de referentiemeting uit dezelfde sessie en bij de gemeten promptlengte. De laatste kolom geeft gemeten ÷ geschat wanneer de referentiemeting in plaats daarvan de gepubliceerde rij in de Explorer is.

<!-- SECOND_BATCH_CELLS -->

| Configuratie | Maatstaf | Prompttokens | Voorspeld | Gemeten | Gemeten ÷ voorspeld | Met de gepubliceerde referentiemeting |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 1,029 | 427 | 382 | ×0.89 | ×0.74 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 4,056 | 1,660 | 1,980 | ×1.19 | ×1.13 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 16,384 | 8,620 | 14,723 | ×1.71 | ×1.69 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 32,797 | 22,627 | 48,843 | ×2.16 | ×2.15 |
| T1, Gemma-4-31B NVFP4 | TPS, gewoon | 1,029 | 11.3 | 11.2 | ×0.99 | ×1.05 |
| T1, Gemma-4-31B NVFP4 | TPS, gewoon | 4,056 | 11.2 | 11.1 | ×0.99 | ×1.04 |
| T1, Gemma-4-31B NVFP4 | TPS, gewoon | 16,384 | 11.0 | 10.7 | ×0.98 | ×1.02 |
| T1, Gemma-4-31B NVFP4 | TPS, gewoon | 32,797 | 10.6 | 10.1 | ×0.95 | ×1.00 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 1,036 | 72 | 70 | ×0.97 | ×0.82 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 4,035 | 320 | 281 | ×0.88 | ×0.85 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 16,389 | 3,018 | 1,861 | ×0.62 | ×0.61 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 32,828 | 10,725 | 5,733 | ×0.53 | ×0.53 |
| T2, Qwen3-4B NVFP4 | TPS, gewoon | 1,036 | 64.2 | 63.8 | ×0.99 | ×1.29 |
| T2, Qwen3-4B NVFP4 | TPS, gewoon | 4,035 | 60.6 | 59.9 | ×0.99 | ×1.27 |
| T2, Qwen3-4B NVFP4 | TPS, gewoon | 16,389 | 49.3 | 48.9 | ×0.99 | ×1.22 |
| T2, Qwen3-4B NVFP4 | TPS, gewoon | 32,828 | 39.6 | 39.0 | ×0.99 | ×1.17 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 1,042 | 1,224 | 950 | ×0.78 | ×0.64 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 4,034 | 3,712 | 2,975 | ×0.80 | ×0.75 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 16,367 | 14,844 | 11,763 | ×0.79 | ×0.78 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 32,803 | 31,574 | 24,217 | ×0.77 | ×0.76 |
| T3, Muse-Glimmer-30B BF16 | TPS, gewoon | 1,042 | 4.3 | 4.2 | ×0.99 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, gewoon | 4,034 | 4.3 | 4.3 | ×1.00 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, gewoon | 16,367 | 4.3 | 4.3 | ×1.00 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, gewoon | 32,803 | 4.3 | 4.2 | ×1.00 | ×0.17 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 1,030 | 994 | 352 | ×0.35 | ×0.34 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 4,056 | 3,673 | 767 | ×0.21 | ×0.21 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 16,384 | 15,280 | 3,222 | ×0.21 | ×0.21 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 32,796 | 32,263 | 7,863 | ×0.24 | ×0.24 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 65,505 | 69,306 | 20,185 | ×0.29 | ×0.29 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculatief | 1,030 | 30.8 | 36.6 | ×1.19 | ×1.37 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculatief | 4,056 | 30.7 | 32.2 | ×1.05 | ×1.21 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculatief | 16,384 | 29.2 | 32.3 | ×1.11 | ×1.28 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculatief | 32,796 | 28.4 | 32.0 | ×1.12 | ×1.29 |
| T4, Gemma-4-26B-A4B FP16 | TPS, speculatief | 65,505 | 28.0 | 30.1 | ×1.08 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 1,037 | 474 | 333 | ×0.70 | ×0.75 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 4,041 | 1,496 | 851 | ×0.57 | ×0.58 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 16,381 | 6,315 | 3,351 | ×0.53 | ×0.53 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 32,853 | 14,167 | 7,318 | ×0.52 | ×0.52 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 65,487 | 33,125 | 19,302 | ×0.58 | ×0.58 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculatief | 1,037 | 61.4 | 64.8 | ×1.06 | ×1.13 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculatief | 4,041 | 60.8 | 62.5 | ×1.03 | ×1.10 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculatief | 16,381 | 57.1 | 66.1 | ×1.16 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculatief | 32,853 | 54.8 | 63.6 | ×1.16 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, speculatief | 65,487 | 52.1 | 62.4 | ×1.20 | ×1.27 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 1,035 | 553 | 415 | ×0.75 | ×0.81 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 4,035 | 1,575 | 915 | ×0.58 | ×0.60 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 16,376 | 6,901 | 3,520 | ×0.51 | ×0.51 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 32,822 | 16,550 | 8,157 | ×0.49 | ×0.49 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 65,468 | 41,821 | 21,078 | ×0.50 | ×0.50 |
| T6, gpt-oss-120b MXFP4 | TPS, gewoon | 1,035 | 35.5 | 34.9 | ×0.98 | ×0.58 |
| T6, gpt-oss-120b MXFP4 | TPS, gewoon | 4,035 | 34.9 | 34.7 | ×0.99 | ×0.59 |
| T6, gpt-oss-120b MXFP4 | TPS, gewoon | 16,376 | 32.5 | 33.6 | ×1.03 | ×0.64 |
| T6, gpt-oss-120b MXFP4 | TPS, gewoon | 32,822 | 29.8 | 32.2 | ×1.08 | ×0.71 |
| T6, gpt-oss-120b MXFP4 | TPS, gewoon | 65,468 | 25.5 | 29.8 | ×1.17 | ×0.82 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 1,029 | 325 | 281 | ×0.86 | ×0.96 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 4,055 | 943 | 1,357 | ×1.44 | ×1.49 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 16,383 | 4,429 | 8,685 | ×1.96 | ×1.97 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 32,796 | 11,439 | 27,276 | ×2.38 | ×2.39 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, gewoon | 1,029 | 18.6 | 18.5 | ×0.99 | ×0.95 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, gewoon | 4,055 | 18.5 | 18.3 | ×0.99 | ×0.95 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, gewoon | 16,383 | 18.2 | 17.6 | ×0.97 | ×0.93 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, gewoon | 32,796 | 17.7 | 16.7 | ×0.94 | ×0.91 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 1,037 | 1,252 | 518 | ×0.41 | ×0.41 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 4,040 | 4,380 | 1,366 | ×0.31 | ×0.31 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 16,384 | 17,837 | 5,368 | ×0.30 | ×0.30 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 32,852 | 37,078 | 11,330 | ×0.31 | ×0.31 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 65,488 | 77,364 | 26,643 | ×0.34 | ×0.34 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, gewoon | 1,037 | 43.0 | 43.5 | ×1.01 | ×1.04 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, gewoon | 4,040 | 42.6 | 42.6 | ×1.00 | ×1.03 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, gewoon | 16,384 | 41.0 | 42.6 | ×1.04 | ×1.07 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, gewoon | 32,852 | 39.1 | 40.4 | ×1.03 | ×1.06 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, gewoon | 65,488 | 35.8 | 39.1 | ×1.09 | ×1.12 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 1,019 | 889 | 704 | ×0.79 | ×0.87 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 8,168 | 4,806 | 3,046 | ×0.63 | ×0.64 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 32,817 | 20,075 | 28,450 | ×1.42 | ×1.42 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, speculatief | 1,019 | 38.5 | 33.6 | ×0.87 | ×0.86 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, speculatief | 8,168 | 37.7 | 24.5 | ×0.65 | ×0.64 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, speculatief | 32,817 | 36.6 | 15.7 | ×0.43 | ×0.43 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 1,037 | 256 | 137 | ×0.53 | ×0.54 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 4,035 | 1,004 | 402 | ×0.40 | ×0.40 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 16,391 | 6,451 | 2,518 | ×0.39 | ×0.39 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 32,830 | 19,147 | 7,770 | ×0.41 | ×0.41 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 65,474 | 62,901 | 26,245 | ×0.42 | ×0.42 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, gewoon | 1,037 | 73.2 | 74.2 | ×1.01 | ×1.15 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, gewoon | 4,035 | 66.5 | 71.1 | ×1.07 | ×1.20 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, gewoon | 16,391 | 48.3 | 59.9 | ×1.24 | ×1.35 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, gewoon | 32,830 | 35.4 | 49.5 | ×1.40 | ×1.49 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, gewoon | 65,474 | 23.1 | 37.0 | ×1.60 | ×1.67 |

<!-- /SECOND_BATCH_CELLS -->

**De tabellen reproduceren.** Vanuit een checkout van de repository:

```bash
python3 _tools/llm_estimate.py --dry-run --report    # recompute the fit and every evaluation point
python3 _tools/llm_estimate.py --check               # the Explorer's estimates match the stored data
python3 _tools/llm_estimate.py --audit               # every slow measurement has a recorded cause
python3 _tools/paper_figures/update_inference_tables.py --check   # this paper's tables match
python3 _tools/estimator_validation.py               # Section 10, and the 16K check of Section 11.3
python3 _tools/test_llm_estimate.py                  # regression tests
```

Een verklaarde auditmarkering blijft een waargenomen afwijking; slagen voor de audit is geen statistische garantie voor nauwkeurigheid.

---

## Bijlage D. De termen per laag {#appendix-attention}

Elke laag van een model wordt één keer beschreven, uit zijn `config.json`: query-heads H, KV-heads, keybreedte d_k, valuebreedte d_v, projecties, en het venster of de selectie K. Zowel het prefillrekenwerk als het lezen van de cache in een decodestap worden uit die beschrijving opgeteld. Het zijn afgeleide benaderingen van wat kernels doen, geen gemeten verkeer.

**Prefill.** Over een prompt van N tokens kosten de attention-lagen

```
attention_flops(N) = N² × Σ over layers of pair  +  Σ over layers of per_key × keys(K, N)
keys(K, N) = N² ÷ 2            while N ≤ K
           = K × N − K² ÷ 2    beyond it
```

Attention van één token op één eerder token kost 2 × H × (d_k + d_v) FLOPs: een vermenigvuldig-en-optelbewerking per keydimensie en een per valuedimensie. Een causale prompt heeft ongeveer N² ÷ 2 van zulke paren, dus de ½ heft de 2 op, en een laag met volledige attention draagt pair = H × (d_k + d_v) bij.

**Decode.** Een stap bij context c leest

```
cache_bytes(c) = c × Σ over layers of growing  +  Σ over layers of held × min(c, K)
```

met één byte per waarde in elke schatting in de Explorer en met de vastgelegde precisie voor gemeten runs.

| Laag | pair (groeit met N²) | K en per_key | Lezen van de cache dat met de context groeit | Lezen van de cache dat op K blijft |
| --- | --- | --- | --- | --- |
| Volledige attention (GQA) | H × (d_k + d_v) | — | KV-heads × (d_k + d_v), verdeeld over min(TP, KV-heads) | — |
| Volledige attention (MLA) | H × (d_k + d_v) | — | latent + positionele breedte, op elk apparaat | — |
| Sliding window W | — | W; 2 × H × (d_k + d_v) | — | KV-heads × (d_k + d_v), verdeeld over min(TP, KV-heads) |
| Sparse, berekent zijn index | index-heads × indexbreedte ÷ c_i | top_k; 2 × H × (d_k + d_v) | indexbreedte ÷ c_i, op elk apparaat | keys en values van één token |
| Sparse, hergebruikt de index van een andere laag | — | top_k; 2 × H × (d_k + d_v) | — | keys en values van één token |
| Gecomprimeerd, m tokens per entry, met index | index-heads × indexbreedte ÷ m | twee budgetten: het venster, en top_k × m tokens tegen elk 1/m van de kosten | indexbreedte ÷ m, op elk apparaat | het venster en de geselecteerde entries |
| Gecomprimeerd, m tokens per entry, zonder index | H × (d_k + d_v) ÷ m | het venster | headbreedte ÷ m, op elk apparaat | het venster |
| Lineaire attention, Mamba, Gated DeltaNet | — | — | — | een vaste toestand, binnen de referentiemeting |

c_i is het aantal tokens dat een indexer samenvat tot één key. Bij MLA is d_k de som van de positionele en de niet-positionele querybreedte. De expert- of dense MLP en de projecties van recurrente lagen worden in active_params geteld. De output-head niet, omdat een prefill zijn resultaat alleen voor het laatste token nodig heeft; zijn gewichten worden wel geteld in de bytes van een doorloop (sectie 4.5).

**Families waarvan de lagen verschillen,** zoals aangetroffen in de gepubliceerde checkpoints:

| Model | Wat tussen de lagen verschilt |
| --- | --- |
| Gemma-4-31B, 26B-A4B | Globale lagen: heads van 512 breed, 4 of 2 KV-heads, één matrix voor keys en values. Lagen met venster: heads van 256 breed, 16 of 8 KV-heads |
| MiMo-V2.6-Flash-RL | 4 KV-heads op volledige lagen, 8 op lagen met venster; keys 192 breed, values 128 |
| MiniMax-M3 | Drie gewone lagen met volledige attention, daarna 57 sparse lagen. M3.1-Flash is overal sparse |
| GLM-5.2, GLM-5.3, Tencent-Hy4-preview | 21 van de 78 lagen berekenen een index |
| Mistral-Large-4-1T | 44 van de 72 lagen berekenen een index |
| Laguna-S-2.1 | 72 query-heads op lagen met venster, 48 op volledige lagen |
| ERNIE-5.5-Flash | 37 gecomprimeerde lagen en 6 MLA-lagen op tokenniveau met een index |

---

## Bijlage E. Ontwerpkeuzes {#appendix-decisions}

Elke keuze die een schatting verandert, is met haar reden vastgelegd in `_tools/estimator_data/DECISIONS.md`, dat bij de code van het schattingsmodel hoort. De nummers zijn die van dat bestand:

| | Keuze | Reden |
| --- | --- | --- |
| D1 | Schattingen zijn verschillen ten opzichte van de gemeten 128/128-rij | Behoudt de engine, kernels en indeling van elke configuratie |
| D2 | Datasheetpieken; geen apparaat wordt lager ingeschat vanwege zijn software | De schatting beschrijft de hardware op de efficiëntie van de referentiebuilds (sectie 3.4) |
| D3, D36 | Nauwkeurigheid gerapporteerd als een factor 1.2, in beide richtingen dezelfde | Een rapportageconventie |
| D5 | Prefillcommunicatie als niet-verborgen aandeel van de all-reducetijd | Overlap wordt niet gemeten; het aandeel wordt gefit |
| D8, D9, D17 | TTFT gefit op opgevulde prompts, waarbij elke cel wordt voorspeld vanuit de kortste cel van haar configuratie, soort prompt en speculatie-instelling | Gelijk wordt met gelijk vergeleken |
| D11 | Een resultaat dat meer dan 10% trager is dan verwacht, vraagt om een vastgelegde oorzaak; geldige trage resultaten blijven | Alleen trage punten schrappen trekt de schattingen scheef |
| D12 | Dense prefill gefit op de snelste build van een model op een apparaat | Kalibratie op referentiebuilds |
| D13 | Eén gebruiker | De cellen met meerdere gebruikers zijn data voor een later model |
| D14, D20 | Opgevulde prompts bepalen het speculatieve cijfer; eigen documentcellen een tweede | Een gepoolde documentverhouding laat zich niet overdragen |
| D15 | Eén dense aandeel voor FP4-gewichten, één voor de rest | De formaten halen verschillende aandelen van hun pieken |
| D18, D22, D30 | Bereiken uit de bijbehorende fouten, met de referentiemeting als ondergrens, op andere apparaten volgens beleid verbreed | Sectie 7.5 |
| D19, D37 | Achtergehouden lengtes uitgesloten van elke fit; telkens een heel model weggelaten; scores per model naast scores per cel | Cellen van één model zijn gecorreleerd |
| D21 | Pipelinefasen na elkaar getimed | Eén verzoek gaat door allemaal heen |
| D29 | Het rekenwerk van een chunk opgeteld bij zijn gewichtsdoorloop | Past beter dan ideale overlap (sectie 9.9) |
| D31, D38 | Tokens per cyclus uit enginetellers bij één gebruiker | Andere gebruikers veranderen de acceptatie |
| D32 | FP8-cache in elke schatting; gemeten runs met hun vastgelegde precisie | De capaciteitsberekening van de Explorer gaat uit van FP8 |
| D33 | Doorlopen bytes uit de geserveerde checkpoint waar die bekend is | Gekwantiseerde checkpoints houden sommige projecties in BF16 |
| D34 | De cachetoestand van de referentiemetingen gerapporteerd, niet gecorrigeerd | Voor niet-gemeten rijen bestaat geen gemeten correctie |
| D35 | TTFT gescoord op cellen met de speculatie-instelling van de rij | Het effect ervan op prefill wordt niet gemodelleerd |
| D39 | Vensters en selecties kosten naarmate ze vollopen; cacheaandelen als medianen per klasse | Eén afwijkend paar kan het aandeel niet bepalen |
| D40 | Geen schatting waar de deployment niet in de vergelijkingen past | Sectie 7.7 |
| D41 | Eén MoE-rekensnelheid voor elk gewichtsformaat, vanaf v1.1 | De piek van het formaat voorspelde de effectieve snelheid over de geteste configuraties niet (sectie 11.2) |
| D42 | Attention en het lezen van de cache laag voor laag opgeteld | De lagen van één model verschillen (sectie 4.6) |
| D43 | Een configuratie gaat uit van de 128/128-run uit haar eigen sessie waar die bestaat | Een oudere referentiemeting mengt veranderingen in de engine in de fit |
| D45 | Eén voorspellingsfunctie en één bereikfunctie voor de Explorer en de scores | Wat wordt gescoord, is wat wordt getoond |
| D46 | De gemeten speculatieve verhouding bij 1K bevat de cachegroei tot 1K | Alleen de groei daarna wordt opgeteld |
| D47 | De calculator van de Explorer interpoleert tussen schattingen die om de 2,048 tokens en bij het eerste token van elke nieuwe prefill-chunk zijn berekend | Elke lengte kan worden opgevraagd, binnen 1% van de vergelijkingen |

---

## Bijlage F. De schattingen in de Explorer {#explorer}

- **Promptlengte.** De knoppen **128 · measured, 1K, 4K, 16K, 32K, 64K** schakelen de kolommen TPS en TTFT tussen de metingen bij 128 tokens en de schattingen. Bij langere lengtes worden de twee kolommen gekleurd en hun koppen als schattingen gemarkeerd, en zegt een opmerking boven de tabel dat de cijfers schattingen voor één gebruiker (≈) met een FP8-cache zijn, en dat rijen voor B300, RTX PRO 6000 en Thor scenario's zijn. Max C en de capaciteitskolommen veranderen niet (sectie 6.5).
- **Geschatte cellen** tonen de waarde gemarkeerd met ≈, met het foutbereik eronder.
- **De geopende rij** is één vak. Links staat de reeks bij 128 tokens, **TPS- en TTFT-metingen naar gelijktijdigheid,** met de doelen van de lezer. Daaronder opent de calculator **Prestaties schatten voor langere prompts** met de schatting bij 1K; hij neemt elke promptlengte van 1K tot 64K tokens aan (20000, of 20K) en geeft de TTFT en TPS van één gebruiker met hun foutbereik. Waar de eigen documentverhouding van de configuratie rond 1K is gemeten, geeft hij ook de snelheid voor die workload. Tussen de vijf lengtes van de knoppen interpoleert hij tussen schattingen die om de 2,048 tokens en bij het eerste token van elke nieuwe prefill-chunk zijn berekend (D47). Rechts speelt een snelheidsvoorbeeld tekst af op de TPS van de gekozen rij uit de reeks of de gekozen schatting.

  Het informatieteken naast de calculator geeft de status van het apparaat, elke voorwaarde waarop de schatting berust, en de aannames. Daaronder staan de gemeten grafiek van de TPS per gebruiker en in totaal, de samenvatting van de capaciteit en een geschreven toelichting.
- **Rijen zonder schatting** zeggen op die plek waarom (sectie 7.7).
- **Runpagina's.** Elke run heeft een permanente pagina met dezelfde geopende rij.

Voor het antwoord van 256 tokens dat de schattingen aannemen, duurt het hele antwoord ongeveer TTFT + 255 ÷ TPS.

---

## Bijlage G. Woordenlijst {#glossary}

- **TTFT:** de tijd van het versturen van een verzoek tot het eerste token: wachtrij, prefill en de eerste stap.
- **ITL, TPOT:** de gemiddelde tijd tussen de output-tokens van één verzoek, (laatste − eerste) ÷ (n − 1). De "ITL" per chunk van vLLM is een andere grootheid; zijn TPOT is deze.
- **TPS (Explorer):** decodesnelheid, 1 ÷ ITL, zonder de TTFT. **End-to-end-snelheid:** output-tokens ÷ totale tijd, inclusief de TTFT. **Geaggregeerde doorvoer:** tokens per seconde over alle gebruikers samen.
- **Prefill, decode:** het verwerken van de prompt; het genereren van de tokens na het eerste.
- **Context:** de tokens die een verzoek in zijn cache heeft: de prompt plus het antwoord tot dan toe.
- **Referentiemeting (anchor):** de gemeten waarde bij 128 tokens waar een schatting van uitgaat. **Referentiemeting uit dezelfde sessie:** een referentiemeting die in de sessie van de lange prompts is gedaan. **Gepubliceerde referentiemeting:** de waarde die een Explorer-rij al toonde. **Overbruggingscel met unieke prefix:** een cel van 128 tokens die de prefix-cache niet kan treffen.
- **Nominaal 128/128:** het label van het Explorer-protocol. De engine telde bij herhalingen 61–74 prompttokens.
- **Roofline:** de grens min(piek-FLOP/s, FLOPs per byte × bandbreedte). **Ridge point:** waar de twee delen elkaar raken.
- **Effectief aandeel (e):** het gefitte deel van een datasheetpiek of -bandbreedte waarmee het totaal van het model met de metingen overeenkomt. Geen uitlezing van een profiler.
- **Actieve parameters:** de projectieparameters waarmee één token wordt vermenigvuldigd. **Doorlopen bytes:** de gewichtsbytes die één doorloop leest.
- **KV-cache:** opgeslagen keys en values van eerdere tokens. **Groeiend, vastgehouden:** het deel van wat een stap uit de cache leest dat met de context blijft groeien, en het deel dat stopt bij een venster of selectie.
- **GQA, MLA, sliding window, sparse attention, lineaire attention:** attention-ontwerpen (sectie 5.5).
- **MoE, expertvereniging:** een laag waarin elk token een paar experts gebruikt; de verschillende experts die de tokens van één stap gebruiken.
- **Chunked prefill:** een prompt in delen verwerken, met ander werk ertussen.
- **TP, PP, EP, DP:** matrices, lagen of experts over apparaten verdelen; replica's draaien. **All-reduce:** deelresultaten over apparaten samenvoegen.
- **Speculatieve decodering:** een draft stelt tokens voor die het model in één cyclus verifieert. **Tokens per cyclus (τ):** opgeleverde tokens per cyclus, dat van het model zelf inbegrepen. **MTP:** een voorspellingshead die als draft dient.
- **r, ρ(N):** de tijd per token van een speculatieve configuratie bij ongeveer 1K tokens ÷ haar waarde bij 128 tokens; wat bij langere prompts overblijft nadat de cachegroei is verwijderd.
- **Binnen ×1.2:** gemeten en geschat verschillen hoogstens een factor 1.2.
- **Leave-one-out-score:** de nauwkeurigheid op een model dat met alles wat erop is gemeten buiten de fit is gehouden. **Score op de tweede meetreeks:** de nauwkeurigheid van v1.0 op modellen die niet in zijn data zaten.
- **Foutbereik:** de middelste 80% van eerdere factoren gemeten ÷ geschat voor vergelijkbare schattingen, met minimale breedtes. Op andere apparaten dan DGX Spark wordt het volgens beleid verbreed tot een scenarioband.
- **Max C:** de hoogste gemeten gelijktijdigheid die aan de doelen voldoet. **Residente sessies:** sessies waarvan de cache in het geheugen past.
- **Gesloten, open lus:** gebruikers die opnieuw versturen zodra een antwoord klaar is; aankomsten in een eigen tempo. **De wet van Little:** lopende verzoeken = tempo × tijd.
- **Doorlooptijd:** geheugengrootte ÷ bandbreedte.
- **Unified memory:** CPU en GPU delen één pool (DGX Spark, Thor). **Los:** de GPU heeft zijn eigen geheugen (B300, RTX PRO 6000).

---

## Bronnen

**Hardware**

- NVIDIA, specificaties van [DGX B300](https://www.nvidia.com/en-us/data-center/dgx-b300/) en [HGX platform](https://www.nvidia.com/en-us/data-center/hgx/).
- NVIDIA, [DGX B300 user guide](https://docs.nvidia.com/dgx/dgxb300-user-guide/introduction-to-dgxb300.html) en [HGX AI Factory reference architecture](https://docs.nvidia.com/reference-architectures/hgx-ai-factory/components).
- NVIDIA, [DGX Spark hardware overview](https://docs.nvidia.com/dgx/dgx-spark/hardware.html).
- NVIDIA, [Jetson Thor](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-thor/) en [Introducing NVIDIA Jetson Thor](https://developer.nvidia.com/blog/introducing-nvidia-jetson-thor-the-ultimate-platform-for-physical-ai/).
- NVIDIA, [RTX PRO 6000 Blackwell](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000/).
- NVIDIA Developer Forums, [GB10 measured at 1 PFLOP sparse NVFP4](https://forums.developer.nvidia.com/t/gb10-really-does-hit-1-pflop-nvfp4-2-4-sparse-measured-with-an-open-source-tool-to-reproduce-it/373618).

**Prestatiemodellen voor inferentie**

- J. Kaplan et al., [Scaling Laws for Neural Language Models](https://arxiv.org/abs/2001.08361), 2020.
- J. Hoffmann et al., [Training Compute-Optimal Large Language Models](https://arxiv.org/abs/2203.15556), 2022.
- T. Bohlin, [Practical Grey-box Process Identification](https://link.springer.com/10.1007/1-84628-403-1), Springer, 2006.
- M. C. Kennedy en A. O'Hagan, [Bayesian Calibration of Computer Models](https://doi.org/10.1111/1467-9868.00294), Journal of the Royal Statistical Society B, 2001.
- T. Hoefler, W. Gropp, M. Snir, W. Kramer, [Performance Modeling for Systematic Performance Tuning](https://doi.org/10.1145/2063348.2063356), SC 2011.
- J. Treibig en G. Hager, [Introducing a Performance Model for Bandwidth-Limited Loop Kernels](https://arxiv.org/abs/0905.0792), 2009.
- S. Williams, A. Waterman, D. Patterson, [Roofline: An Insightful Visual Performance Model for Multicore Architectures](https://doi.org/10.1145/1498765.1498785), Communications of the ACM, 2009.
- W. Kwon et al., [Efficient Memory Management for Large Language Model Serving with PagedAttention](https://arxiv.org/abs/2309.06180), SOSP 2023.
- M. Shoeybi et al., [Megatron-LM](https://arxiv.org/abs/1909.08053), architectuurrapport, 2019/2020.
- R. Rabenseifner en P. Adamidis, [Collective Reduction Operation on Cray X1 and Other Platforms](https://www.cug.org/5-publications/proceedings_attendee_lists/2004CD/S04_Proceedings/pages/Authors/Rabenseifner/Rabenseifner.pdf), CUG 2004.

- R. Pope et al., [Efficiently Scaling Transformer Inference](https://arxiv.org/abs/2211.05102), 2022.
- Z. Yuan et al., [LLM Inference Unveiled: Survey and Roofline Model Insights](https://arxiv.org/abs/2402.16363), 2024.
- A. Agrawal et al., [Sarathi-Serve: Taming Throughput-Latency Tradeoff in LLM Inference](https://arxiv.org/abs/2403.02310), OSDI 2024.
- Y. Zhong et al., [DistServe: Disaggregating Prefill and Decoding](https://arxiv.org/abs/2401.09670), OSDI 2024.
- AIConfigurator, [paper](https://arxiv.org/abs/2601.06288) en [repository](https://github.com/ai-dynamo/aiconfigurator).
- A. Agrawal et al., [Vidur: A Large-Scale Simulation Framework for LLM Inference](https://arxiv.org/abs/2405.05465), MLSys 2024.
- [GenZ: an analytical model of LLM inference platforms](https://arxiv.org/abs/2406.01698), arXiv 2406.01698, 2024.
- [LIFE: analytical forecasting of LLM inference performance](https://arxiv.org/abs/2508.00904), arXiv 2508.00904, 2025.
- G.-I. Yu et al., [Orca: A Distributed Serving System for Transformer-Based Generative Models](https://www.usenix.org/conference/osdi22/presentation/yu), OSDI 2022.
- L. Zheng et al., [SGLang: Efficient Execution of Structured Language Model Programs](https://arxiv.org/abs/2312.07104), NeurIPS 2024.
- P. Patel et al., [Splitwise: Efficient Generative LLM Inference Using Phase Splitting](https://arxiv.org/abs/2311.18677), ISCA 2024.

**Mixture of experts, attention en lange context**

- T. Dao et al., [FlashAttention](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html), NeurIPS 2022.
- T. Dao, [FlashAttention-2](https://arxiv.org/abs/2307.08691), 2023; J. Shah et al., [FlashAttention-3](https://arxiv.org/abs/2407.08608), 2024.
- Z. Ye et al., [FlashInfer: Efficient and Customizable Attention Engine for LLM Inference Serving](https://arxiv.org/abs/2501.01005), MLSys 2025.
- J. Ainslie et al., [GQA](https://aclanthology.org/2023.emnlp-main.298/), EMNLP 2023.
- A. Katharopoulos et al., [Transformers are RNNs](https://proceedings.mlr.press/v119/katharopoulos20a.html), ICML 2020.
- A. Gu en T. Dao, [Mamba](https://arxiv.org/abs/2312.00752), 2023/2024.
- S. Yang et al., [Gated Delta Networks](https://arxiv.org/abs/2412.06464), 2024/2025.
- A. Q. Jiang et al., [Mistral 7B](https://arxiv.org/abs/2310.06825), technisch rapport, 2023.
- DeepSeek-AI, [DeepSeek-V2](https://arxiv.org/abs/2405.04434), technisch rapport, 2024.

- [XShare: expert union under batching](https://arxiv.org/abs/2602.07265).
- DeepSeek-AI, [DeepSeek-V3.2 and DeepSeek Sparse Attention](https://arxiv.org/abs/2512.02556).

**Speculatieve decodering**

- Y. Leviathan, M. Kalman, Y. Matias, [Fast Inference from Transformers via Speculative Decoding](https://proceedings.mlr.press/v202/leviathan23a.html), ICML 2023.
- Y. Li et al., [EAGLE-3](https://arxiv.org/abs/2503.01840), 2025.
- R. Sadhukhan et al., [MagicDec](https://arxiv.org/abs/2408.11049), 2024.
- J. Chen, Y. Liang, Z. Liu, [DFlash: Block Diffusion for Flash Speculative Decoding](https://arxiv.org/abs/2602.06036), ICML 2026.
- [DSpark: Confidence-Scheduled Speculative Decoding with Semi-Autoregressive Generation](https://arxiv.org/abs/2607.05147), 2026.
- DeepSeek-AI, [DeepSeek-V3 technical report](https://arxiv.org/abs/2412.19437) (multi-token prediction), 2024.
- [Cascade: utility-driven speculative decoding for mixture-of-experts](https://arxiv.org/abs/2506.20675), 2025.
- [MoESD](https://arxiv.org/abs/2505.19645), 2025.
- NVIDIA, [SPEED-Bench](https://arxiv.org/abs/2604.09557) en [dataset](https://huggingface.co/datasets/nvidia/SPEED-Bench).

**Benchmarks en metingen**

- J. D. C. Little, [A Proof for the Queuing Formula: L = λW](https://doi.org/10.1287/opre.9.3.383), Operations Research, 1961.
- T. Kalibera en R. Jones, [Rigorous Benchmarking in Reasonable Time](https://doi.org/10.1145/2464157.2464160), ISMM 2013.
- T. Hoefler en R. Belli, [Scientific Benchmarking of Parallel Computing Systems](https://doi.org/10.1145/2807591.2807644), SC 2015.
- S. Varma en R. Simon, [Bias in Error Estimation When Using Cross-Validation for Model Selection](https://doi.org/10.1186/1471-2105-7-91), BMC Bioinformatics, 2006.
- W. L. Oberkampf en C. J. Roy, [Verification and Validation in Scientific Computing](https://doi.org/10.1017/CBO9780511760396), Cambridge University Press, 2010.
- T. Hastie, R. Tibshirani, J. Friedman, [The Elements of Statistical Learning](https://hastie.su.domains/ElemStatLearn/), 2e druk, Springer, 2009, hfst. 7.
- NVIDIA, [NVML clock event reasons](https://docs.nvidia.com/deploy/nvml-api/group__nvmlClocksEventReasons.html), [CUTLASS performance measurement guidelines](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_performance_measurement_methodology_guidelines.html) en [Jetson Thor power and performance](https://docs.nvidia.com/jetson/archives/r39.2.1/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonThor.html).
- vLLM, [Per-request acceptance metrics](https://docs.vllm.ai/en/latest/features/speculative_decoding/acceptance_metrics/), engine-documentatie; definities gecontroleerd op 8 december 2026.

- SemiAnalysis, [InferenceX](https://github.com/SemiAnalysisAI/InferenceX) ([methodologie](https://inferencex.semianalysis.com/about)); NVIDIA, [openbare feed met inferentieprestaties](https://developer.nvidia.com/search-data/nv_inference_benchmark.json).
- NVIDIA, [TensorRT Edge-LLM performance benchmarks](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html).
- ggml-org, [llama.cpp DGX Spark benchmarks](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) en [discussie](https://github.com/ggml-org/llama.cpp/discussions/16578).
- MLCommons, [MLPerf Inference](https://mlcommons.org/benchmarks/inference-datacenter/).
- Artificial Analysis, [methodologie](https://artificialanalysis.ai/methodology).
- [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark).
- B. Schroeder, A. Wierman, M. Harchol-Balter, [Open Versus Closed: A Cautionary Tale](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale), NSDI 2006.

**Verwante papers op deze site**

- [Netwerklinksnelheid voor tensorparallelle inferentie op DGX Sparks]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [TP4-inferentie op vier DGX Sparks zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [Keuzegids voor LLM-kwantisatie]({{ '/papers/llm-quantization-selection/' | relative_url }})
- [Schaling van Qwen3.6-27B op een DGX Spark-cluster]({{ '/papers/qwen3.6-27b-dgx-spark-scaling/' | relative_url }})

---

{% include company/block.html name="cta_logo" %}
