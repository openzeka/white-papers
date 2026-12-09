---
title: TP4-inferentie op vier DGX Sparks zonder switch
parent: White Papers
nav_order: 15
lang: nl
page_id: dgx-spark-switchless-ring-tensor-parallel
date: 2026-11-30
card_tag: "Technische gids"
description: >-
  Vier DGX Sparks kunnen met vier rechtstreeks aangesloten kabels tensorparallelle inferentie uitvoeren.
  Deze gids laat zien waarom NCCL voor een ring-all-reduce alleen verbindingen met de buren nodig heeft,
  hoe u dat instelt met de bestaande images en hoe de ring in metingen met vLLM en SGLang
  presteert ten opzichte van een 200G-switch op identiek geconfigureerde Sparks.
permalink: /papers/dgx-spark-switchless-ring-tensor-parallel/
last_modified_date: 2026-12-09
toc: true
---

> **Publicatiedatum:** november 2026
> **Reikwijdte:** Waarom tensorparallelle inferentie (TP) op vier DGX Sparks alleen verbindingen tussen buren vereist, hoe u de ring bekabelt en configureert en met welke NCCL-instellingen het dataverkeer binnen die ring blijft. We vergelijken de ring met een 200 Gb/s-switch op identiek geconfigureerde Sparks, met DeepSeek-V4.1-Flash op vLLM en GLM-5.3-Flash op SGLang, beide met TP4.
> **Opmerking:** De meetresultaten gelden voor de modellen, engines, versies en instellingen uit sectie 4. De theorie in deel I en de werkwijze in deel III gelden ook voor andere modellen en engines die aan de voorwaarden van sectie 8.6 voldoen.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Managementsamenvatting

- **Onderzoeksvraag.** In de [DGX Spark HPC Developer Kit](https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/) van NVIDIA is elke Spark rechtstreeks verbonden met zijn twee buren. Zo vormen vier Sparks een ring zonder switch. Kan één groot model met tensorparallellisme over die vier Sparks draaien, en hoe verhoudt de snelheid zich tot die van een cluster met switch?
- **Waarom dit werkt.** Bij tensorparallellisme tellen de Sparks hun deelresultaten twee keer per laag bij elkaar op in een *all-reduce*. Voor de grote overdrachten van prefill voert NCCL, de bibliotheek die dit uitvoert, ook via een switch al een *ring-all-reduce* uit: elke Spark verstuurt alleen naar de volgende Spark in een logische ring, en de switch stuurt elke stap door naar die buur. Een fysieke ring van vier kabels geeft elk van die stappen een rechtstreekse 200G-kabel met dezelfde snelheid. De kleine overdrachten van decode bereiken de volgende Spark via één kabel, zonder switch ertussen. **De ring introduceert dus geen netwerkknelpunt, niet bij prefill en niet bij decode.**
- **Grenzen van de ring.** Tussen Spark 1 en 3 en tussen Spark 2 en 4 ligt geen kabel. Bewerkingen die een verbinding met de tegenoverliggende Spark vereisen, lopen daardoor vast. Dat geldt voor de boom-all-reduce van NCCL en voor het all-to-all-verkeer bij expertparallellisme tussen Sparks.
- **Benodigdheden.** Vier kabels, een herstart, het adresplan uit de netwerkhandleiding van NVIDIA en een blok omgevingsvariabelen in de startconfiguratie waarmee NCCL de ring volgt. **De bestaande images, NCCL-bibliotheek en code van engine en model zijn direct bruikbaar.** Beide geteste images bevatten NCCL 2.30.7, met alle benodigde instellingen.
- **Eerdere oplossingen.** Andere projecten pasten NCCL aan, bouwden de bibliotheek opnieuw en laadden die in de container in plaats van de meegeleverde versie. De eerste oplossing gebruikte slechts één PCIe-helft per kabel en haalde daarmee ongeveer de helft van de beschikbare snelheid. Wij benutten alle vier de RDMA-apparaten van elke Spark en de volledige kabelsnelheid met de NCCL-versie uit het image (bijlage A).
- **Meetresultaten.** We vergeleken de ring met een 200 Gb/s-switch met dezelfde software, images, modelbestanden en startconfiguraties. Hieronder staat de mediaan van drie rondes.
  - **DeepSeek-V4.1-Flash op vLLM:** bij prompts van 1K / 8K / 32K tokens bedroeg de tijd tot het eerste token (TTFT) op de ring 0.87 / 3.91 / 15.78 s en via de switch 0.89 / 3.92 / 15.94 s. De decodesnelheid verschilde hoogstens 8%.
  - **GLM-5.3-Flash op SGLang:** de TTFT bedroeg op de ring 0.69 / 3.04 / 29.71 s en via de switch 0.68 / 2.99 / 28.51 s. De decodesnelheid verschilde hoogstens 6%.
  - **Equivalente transmissietijd bij een prompt van 32K tokens:** voor het prefillverkeer van het hoofdknooppunt kwamen we bij DeepSeek uit op 1.74 s op de ring en 1.73 s via de switch. Bij GLM was dat in beide gevallen 1.53 s. Het netwerk deed op beide topologieën hetzelfde werk.
- **Toepasbaarheid.** Alleen de netwerkinstellingen op de hosts en de NCCL-instellingen veranderen. De werkwijze geldt voor engines die verkeer tussen knooppunten via NCCL afhandelen en voldoen aan sectie 8.6. Dezelfde aanpassing werkte voor vLLM en SGLang.
- **Wanneer u nog een switch nodig hebt.** 200 Gb/s-verbindingen naar opslag en andere systemen, expertparallellisme over Sparks of het hergroeperen van Sparks tussen taken (sectie 10).
- **Conclusie.** Voor TP4 op vier DGX Sparks introduceert de ring van rechtstreekse kabels geen netwerkknelpunt. De gemeten verschillen van enkele procenten gaan beide kanten op: het is meetvariatie, geen prijs van de ring. Een switch is niet nodig.

---

## 1. Inleiding

Eén DGX Spark heeft 128 GB gedeeld geheugen. Grotere modellen worden verdeeld over meerdere Sparks die via hun ConnectX-7-netwerkadapters met elkaar communiceren, meestal via een switch. Bij **tensorparallellisme** wordt elke modellaag over alle Sparks verdeeld. Voor elk token wisselen ze dus herhaaldelijk gegevens uit en bij elke inferentiestap wachten ze op het netwerk.

Op SC26 kondigde NVIDIA de [DGX Spark HPC Developer Kit](https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/) aan. Daarin is elke Spark via ConnectX-7 rechtstreeks met zijn twee buren verbonden. Voor zo’n ring van vier Sparks hoeft u geen switch aan te schaffen of in te stellen. In [Connect Multiple DGX Sparks](https://build.nvidia.com/spark/connect-multiple-sparks/overview) beschrijft NVIDIA de bekabeling en adressering. De volgende stap ontbreekt nog in de handleidingen. De [NCCL-handleiding](https://build.nvidia.com/spark/nccl/overview) behandelt drie Sparks in een ring en vier via een switch. De [vLLM-clusterhandleiding](https://build.nvidia.com/spark/vllm-cluster/overview) noemt een switch als vereiste voor vier Sparks. In deze paper laten we zien hoe u tensorparallelle inferentie over alle vier de Sparks in de ring uitvoert en wat dat voor de prestaties betekent.

Op het eerste gezicht lijkt een ring trager. Via een switch kan elke Spark rechtstreeks met alle andere communiceren. In de ring kan Spark 1 Spark 3 niet bereiken. Doorslaggevend is hoe tensorparallellisme het netwerk gebruikt. In [Netwerklinksnelheid voor tensorparallelle inferentie op DGX Sparks]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) lieten we zien dat een tragere verbinding kan volstaan doordat het netwerk tussen de bursts van een NCCL-ring-all-reduce grotendeels vrij is. Hier kijken we naar een andere eigenschap van hetzelfde algoritme. Elke Spark stuurt uitsluitend gegevens naar zijn buur. Daardoor verwerkt een ring van kabels hetzelfde verkeer met dezelfde linksnelheid als een switch.

Deel I (secties 2–3) beschrijft het netwerk van de Spark, hoe de logische ring van de all-reduce samenvalt met de bekabeling en waarom het boomalgoritme daar niet werkt. Deel II (secties 4–5) vergelijkt beide topologieën met twee modellen en twee inferentie-engines. Deel III (secties 6–9) laat stap voor stap zien hoe u een werkende TP4-installatie met switch omzet naar een ring en weer terug. Secties 10–12 bespreken de conclusies. Bijlage A vergelijkt onze werkwijze met eerdere oplossingen, waarvan sommige maar de helft van de kabelsnelheid benutten.

---

# Deel I: Theorie

## 2. Het netwerk van de DGX Spark

### 2.1. De ConnectX-7-adapter en zijn twee PCIe-verbindingen

Elke DGX Spark heeft een ConnectX-7-netwerkadapter met twee QSFP-poorten, elk met een nominale linksnelheid van 200 Gb/s. Aan de achterzijde van de Spark ligt **poort 0** het dichtst bij de gewone RJ45-ethernetpoort. **Poort 1** ligt verder weg.

Twee afzonderlijke PCIe Gen5-verbindingen van elk vier lanes (×4) verbinden de adapter met de GB10-chip. Beide poorten zijn via beide verbindingen bereikbaar. Linux ziet de adapter eenmaal per PCIe-verbinding. Elke poort verschijnt dus als twee netwerkinterfaces met elk een eigen RDMA-apparaat.

| Poort | Netwerkinterfaces | RDMA-apparaten |
|---|---|---|
| Poort 0 | `enp1s0f0np0`, `enP2p1s0f0np0` | `rocep1s0f0`, `roceP2p1s0f0` |
| Poort 1 | `enp1s0f1np1`, `enP2p1s0f1np1` | `rocep1s0f1`, `roceP2p1s0f1` |

De namen kunnen per Spark verschillen. Op een van onze Sparks met switch heten de RDMA-apparaten bijvoorbeeld `mlx5_1` en `mlx5_3`. Met `ibdev2netdev` ziet u op elke host welke namen bij elkaar horen. Met `ib_write_bw` maten we op één PCIe-helft afzonderlijk ongeveer **111 Gb/s**. Als beide helften van een poort tegelijk zenden, haalt elk ongeveer 98 Gb/s, samen circa **196 Gb/s** per poort in elke richting. NCCL, de bibliotheek waarmee inferentie-engines tussen Sparks communiceren, ziet elk RDMA-apparaat als een afzonderlijk netwerkpad. Voor de volledige poortsnelheid zijn beide helften nodig. Het verkeer loopt via RDMA over Ethernet (RoCE v2). De adapters verplaatsen gegevens rechtstreeks tussen de geheugengebieden van de applicaties, buiten de netwerkstack van het besturingssysteem om.

### 2.2. Twee manieren om vier Sparks te verbinden

In een gebruikelijk **cluster met switch** ([DGX Spark-cluster met vier knooppunten installeren]({{ '/papers/dgx-spark-4node-cluster-setup/' | relative_url }})) is één poort van elke Spark aangesloten op een eigen 200G-switchpoort. Per PCIe-helft delen de vier Sparks één subnet. Elke Spark kan elke andere rechtstreeks bereiken met maximaal ongeveer 196 Gb/s.

In de **ring** zijn beide poorten van elke Spark in gebruik. Poort 0 van elke Spark is rechtstreeks verbonden met poort 1 van de volgende. De vierde Spark sluit de ring door weer op de eerste aan te sluiten.

| Kabel | Van | Naar |
|---|---|---|
| 1 | Spark 1, poort 0 | Spark 2, poort 1 |
| 2 | Spark 2, poort 0 | Spark 3, poort 1 |
| 3 | Spark 3, poort 0 | Spark 4, poort 1 |
| 4 | Spark 4, poort 0 | Spark 1, poort 1 |

Dit is de directe ring met vier Sparks uit de [bekabelingshandleiding van NVIDIA](https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices). Elke kabel vormt een punt-tot-puntverbinding met twee subnetten, één per PCIe-helft. De ring telt dus acht subnetten. Op elke Spark zijn alle vier de RDMA-apparaten in gebruik. Twee zijn verbonden met de volgende Spark en twee met de vorige.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/topology.png' | relative_url }}" alt="Vier Sparks in een ring, telkens van poort 0 naar poort 1 van de volgende Spark, met twee subnetten per kabel en zonder verbinding tussen tegenoverliggende Sparks" width="820"/></p>
<sub><i>Figuur 1. De ring van vier Sparks. Links staan de kabelvolgorde en de twee subnetten per kabel (10.20.x.0/24). De pijlen geven de richting van het all-reduce-verkeer aan. Rechts is te zien dat tegenoverliggende Sparks geen onderlinge verbinding hebben.</i></sub>

### 2.3. Welke Sparks zijn vanuit de ring bereikbaar?

Er ligt geen kabel tussen Spark 1 en 3 of tussen Spark 2 en 4. RDMA-verkeer kan evenmin via een tussenliggende Spark lopen. De host routeert RoCE niet en ook met IP-forwarding ingeschakeld konden we de tegenoverliggende Spark in onze tests niet bereiken. Bewerkingen die rechtstreeks gegevens met die Spark moeten uitwisselen, lopen daardoor vast, meestal al bij het opstarten.

Dit heeft nog twee gevolgen. Er is geen snel subnet dat alle vier de Sparks delen. De initiële uitwisseling van verbindingsgegevens door NCCL en de inferentie-engine (de *bootstrap*) verloopt daarom via de 10GbE-beheerpoort `enP7s7`. Alle vier de beheerpoorten moeten op hetzelfde LAN zijn aangesloten. Verder valt bij één defecte kabel de hele tensorparallelle groep uit, net als bij een defecte switchpoort.

---

## 3. Hoe tensorparallellisme het netwerk gebruikt

### 3.1. Deelresultaten optellen met een all-reduce

Bij tensorparallellisme op vier Sparks (TP4) krijgt elke Spark een kwart van elke gesplitste gewichtsmatrix. Tweemaal per laag moeten de vier deelresultaten worden opgeteld voordat de volgende laag kan beginnen. Dat gebeurt na het attentionblok en na het feedforward- of Mixture-of-Experts-blok. Deze bewerking heet een **all-reduce**. Elke Spark draagt een blok bij en ontvangt de volledige som. Sectie 3 van de [paper over linksnelheid]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) werkt de blokgroottes in detail uit.

### 3.2. Ring-all-reduce: wie stuurt naar wie?

Bij een **ring-all-reduce** plaatst NCCL de Sparks in een logische ring. Elk blok wordt in evenveel segmenten verdeeld als er Sparks zijn. De eerste fase heet *reduce-scatter*. Bij elke stap stuurt elke Spark één segment naar zijn opvolger, die het bij zijn eigen exemplaar van dat segment optelt. Na drie stappen heeft elk van de vier Sparks de volledige som van één segment. In de tweede fase, *all-gather*, gaan de voltooide segmenten nogmaals de ring rond tot elke Spark de volledige som heeft.

<p><img src="{{ '/papers/dgx-spark-link-speed-tensor-parallel/images/ring-allreduce-steps.png' | relative_url }}" alt="Ring-all-reduce op vier Sparks, met drie ringstappen voor reduce-scatter en drie voor all-gather" width="820"/></p>
<sub><i>Figuur 2. Ring-all-reduce op vier Sparks. Bij elke stap zendt elke Spark naar zijn opvolger en ontvangt hij van zijn voorganger.</i></sub>

In elk van de 2 × (N − 1) = 6 stappen stuurt iedere Spark één segment, een kwart van zijn blok, **uitsluitend naar de volgende Spark**. Hij ontvangt één segment van zijn voorganger. Over de hele all-reduce verstuurt elke Spark 1.5× zijn blokgrootte. Dat is het kleinst mogelijke gemiddelde verzendvolume per rank ([Patarasuk & Yuan, 2009](https://www.cs.fsu.edu/~xyuan/paper/09jpdc.pdf)).

### 3.3. Waarom de logische ring op de fysieke ring past

Voor de ring-all-reduce hoeft Spark 1 nooit rechtstreeks met Spark 3 te communiceren. Elke overdracht gaat naar de opvolger. In de fysieke ring uit sectie 2.2 zit die opvolger aan het andere uiteinde van de kabel op poort 0. Elke overdracht heeft dus een eigen rechtstreekse verbinding. De tegenoverliggende Sparks spelen daarbij geen rol.

Ook het datavolume en de linksnelheid blijven gelijk. In beide topologieën verstuurt elke Spark per all-reduce 1.5× zijn blokgrootte via één poort, met maximaal circa 196 Gb/s. Via een switch voert NCCL de grote all-reduces als precies deze ring uit (sectie 3.4): elke Spark verstuurt al alleen naar zijn logische buur, en de switch stuurt elke stap naar die buur door. De switch kan geen stap weghalen en het aantal verzonden bytes niet verminderen. Elke stap is één overdracht tussen buren, met of zonder switch ertussen. **Voor dit verkeer biedt de rechtstreekse kabel dus alles wat de switch biedt**, en het weglaten van de switch neemt niets weg.

Op de ring volgt het verkeer een vaste richting. Bijna alle gegevens verlaten de Spark via poort 0 en komen bij de volgende Spark binnen op poort 1 (sectie 5.4). In de andere richting blijft elke kabel vrijwel ongebruikt.

### 3.4. Waarom we NCCL op de ring vastzetten

NCCL kiest op DGX Sparks bij elke all-reduce tussen een ring en een **boom**. Bij de *dubbele binaire boom* lopen de deelsommen langs twee bomen omhoog en gaat het resultaat weer omlaag ([NCCL 2.4: dubbele binaire bomen](https://developer.nvidia.com/blog/massively-scale-deep-learning-training-nccl-2-4/)). NCCL schat de tijd per algoritme door bij een vaste latentie de overdrachtstijd op te tellen (aantal bytes gedeeld door effectieve bandbreedte) en kiest het snelste algoritme ([Understanding NCCL Tuning](https://developer.nvidia.com/blog/understanding-nccl-tuning-to-accelerate-gpu-to-gpu-communication)). De ring vergt 2 × (N − 1) opeenvolgende stappen, zes op vier Sparks. De boom vergt ongeveer 2 × log₂ N stappen, vier op vier Sparks, maar sommige Sparks versturen meer gegevens. De boom kan dus sneller zijn bij kleine overdrachten, waar vaste vertragingen zwaar wegen. Bij grote overdrachten kan de ring sneller zijn doordat de transmissietijd doorslaggevend wordt.

<p><img src="{{ '/papers/dgx-spark-link-speed-tensor-parallel/images/allreduce-ring-vs-tree.png' | relative_url }}" alt="Ring en dubbele binaire boom op vier Sparks, met het verzendvolume per Spark" width="820"/></p>
<sub><i>Figuur 3. Ring- en boom-all-reduce op vier Sparks. In de boom wisselt Spark 1 gegevens uit met Spark 3. In de fysieke ring ligt tussen die twee geen kabel.</i></sub>

Op de fysieke ring werkt de boom niet. Bij vier Sparks koppelt NCCL rank 0 aan rank 2 (in ons opstartlogboek: `Trees [0] 2/-1/-1->0->-1`). Die Sparks liggen tegenover elkaar. Als NCCL bij het opstarten de boomverbindingen opent, verloopt de verbindingstime-out en blijft de start hangen. Beperk NCCL daarom tot de ring (`NCCL_ALGO=Ring`) en voorkom dat NCCL de boomverbindingen opent (sectie 8).

Voor de grote prefilloverdrachten, die de verwerkingstijd van een prompt bepalen, verandert het afdwingen van de ring niets: NCCL kiest daarvoor ook via een switch de ring. Onze tellers laten dat zien. Elke Spark verstuurde per prompttoken op beide topologieën evenveel prefillverkeer (sectie 5.4), en in het cluster van vier Sparks met switch uit de paper over linksnelheid lag het gemeten verkeer per Spark binnen 2% van het volume van de ring-all-reduce, terwijl de vier Sparks op 0.02% na evenveel bytes verstuurden. Tijdens decode zijn de overdrachten enkele kilobytes groot en bepalen vaste vertragingen de duur, niet de linksnelheid; via een switch kan NCCL een deel ervan als boom uitvoeren, terwijl op de ring elke stap één kabel passeert. Binnen de ring past NCCL het protocol nog steeds aan de omvang aan. In een GLM-5.3-Flash-run gebruikte NCCL voor decodeoverdrachten van 8–152 KB het protocol LL met lage latentie en voor prefill het protocol SIMPLE, dat de volledige bandbreedte benut.

### 3.5. Prefill en decode op de ring

Sectie 4 van de [paper over linksnelheid]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) laat zien dat grote prefilloverdrachten de verbinding in bursts vullen en **bandbreedtegebonden** zijn. Tijdens decode gaat het om kilobytes per stap en zijn de overdrachten **latentiegebonden**. Voor de ring verwachten we daarom het volgende.

- **Prefill.** Dezelfde ring-all-reduce draait als via de switch: evenveel bytes, tussen dezelfde buren, in hetzelfde aantal stappen, met dezelfde linksnelheid. De tijd tot het eerste token zou dus gelijk moeten blijven.
- **Decode.** Per stap gaat het om kilobytes, ver onder wat beide topologieën kunnen vervoeren, dus de linksnelheid speelt geen rol. Elke stap passeert op de ring één kabel en via een switch twee kabels plus de switch. Ook hier heeft geen van beide topologieën een knelpunt.

Volgens het ontwerp neemt de ring dus niets weg van tensorparallelle inferentie. De metingen in deel II toetsen die verwachting.

---

# Deel II: Metingen

## 4. Proefopzet

### 4.1. Alleen de topologie wijzigen

Voor beide topologieën gebruikten we identiek geconfigureerde DGX Sparks met dezelfde software (kernel 6.17.0-1029-nvidia, driver 580.173.02), images, modelbestanden en startconfiguraties, op het NCCL-blok uit sectie 8.1 na. Vóór elke run moest de GPU van elke Spark bij een BF16-matrixvermenigvuldiging minstens 80 TFLOPS halen en maakten we het swapgeheugen leeg.

### 4.2. Configuratie

| Onderdeel | Waarde |
|---|---|
| Systemen | 4× NVIDIA DGX Spark (GB10, 128 GB gedeeld geheugen), kernel 6.17.0-1029-nvidia, driver 580.173.02 |
| Ring | Vier QSFP112-direct-attach-kabels, poort 0 naar poort 1 van de volgende Spark, acht /24-subnetten, MTU 9000 |
| Switch | MikroTik CRS804, één 200G-poort per Spark (poort 1 op elke Spark), MTU 9000 |
| Model 1 · engine | **DeepSeek-V4.1-Flash-1017 · vLLM 0.28.1rc1**, NCCL 2.30.7, multiprocessing-launcher (zonder Ray) |
| Model 2 · engine | **GLM-5.3-Flash (FP8) · SGLang 0.5.22.dev7**, NCCL 2.30.7 |
| Parallellisme | TP4: één modelinstantie verdeeld over alle vier de Sparks |
| DeepSeek-instellingen | Speculative decoding met DSpark (5 tokens), maximaal 8,192 tokens per batch per verwerkingsstap, context van 300K tokens, maximaal 8 gelijktijdige verzoeken |
| GLM-instellingen | Speculative decoding met DFlash2 (draftmodel van 1B parameters, blokgrootte 8), Triton-attention, FP8-KV-cache, context van 262K tokens, maximaal 8 actieve verzoeken |

### 4.3. Testprogramma

| Test | Verzoeken | Tokens in prompt → uitvoer | Doel |
|---|---|---|---|
| P1 | 1 | 1,024 → 1,024 | Korte prompt |
| P2 | 1 | 8,192 → 1,024 | Gangbare lange prompt |
| P3 | 1 | 32,768 → 1,024 | Lang document |
| P4 | 4 tegelijk ingediend | 4 × 8,192 → 1,024 | Meerdere gelijktijdige verzoeken |
| Korte prompts | 1, 2, 4 en 8 tegelijk, telkens 10 rondes | 68–86 → 128 | Veel korte chatverzoeken, het gevoeligst voor de vertraging per stap bij kleine overdrachten |

Elke test van P1–P4 begon met één opwarmronde, die niet meetelt, gevolgd door drie meetrondes. Per model en topologie levert dat 3 gemeten verzoeken op voor elk van P1, P2 en P3 en 12 voor P4 (vier per ronde). De test met korte prompts begon met één opwarmverzoek en draaide daarna tien meetrondes bij elk van 1, 2, 4 en 8 gelijktijdige verzoeken: 10 × (1 + 2 + 4 + 8) = **150 gemeten verzoeken** per model en topologie. Elk verzoek werd voltooid met zijn volledige uitvoer.

### 4.4. Tools en promptinhoud {#test-tools}

**P1–P4** werden verstuurd door de voorganger van [netinfermon](https://github.com/openzeka/netinfermon), onze opensourcetool die een LLM-benchmark uitvoert en tegelijk het RDMA-verkeer van de netwerkadapter van de Spark op dezelfde klok registreert. Het testplan is het plan dat netinfermon als linksnelheidsplan meelevert, met dezelfde vaste seed op beide topologieën, zodat beide precies dezelfde prompts kregen.

- **Inhoud:** elke prompt begint met één van 100 vragen uit verschillende vakgebieden, die het model elk vragen als expert te antwoorden (een historicus, een hydroloog, een nefroloog, een taalkundige enzovoort), gevolgd door achtergrondnotities, tekst uit de overige vragen, tot de beoogde lengte van 1K, 8K of 32K tokens. De lengte wordt bepaald met de eigen tokenizer van de server.
- **Uitvoer:** precies 1,024 tokens per verzoek. Het verzoek zet de minimale en maximale uitvoerlengte op dezelfde waarde en negeert het einde-van-reekstoken, zodat elke decodemeting evenveel tokens omvat. De uitvoerlengte van elk verzoek werd gecontroleerd.

**De test met korte prompts** gebruikte de [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark), de tool achter onze LLM Inference Explorer, met dezelfde 100 vragen zonder aanvulling: gemeten 68–86 invoertokens en precies 128 uitvoertokens.

### 4.5. De prefix-cache buiten de meting houden {#prefix-cache}

vLLM en SGLang bewaren de KV-cache van eerdere verzoeken en hergebruiken die wanneer een nieuwe prompt met dezelfde tokens begint (*prefix-cache*). Een prompt die uit die cache wordt bediend, slaat het grootste deel van zijn prefill over, en zijn TTFT meet dan noch de GPU's noch het netwerk. Elk gemeten verzoek moest daarom zijn volledige prefill uitvoeren:

- **Een nieuw gestart model** voor elk model en elke topologie, zodat de cache leeg begon.
- **Lange prompts (P1–P4):** de achtergrondnotities worden voor elk verzoek in een nieuwe willekeurige volgorde samengesteld, zodat twee verzoeken hoogstens hun openingsvraag kunnen delen. In P1–P3 begon geen enkel gemeten verzoek met dezelfde vraag als een eerder verzoek; in P4 kon hoogstens de openingsvraag, minder dan 2% van een prompt van 8K tokens, worden hergebruikt.
- **Korte prompts:** elke prompt begint met een tag die uniek is voor het verzoek, gevormd uit de ID van de run en het verzoeknummer, zodat geen enkel verzoek zelfs zijn eerste token met een ander deelt.
- **Opwarmrondes** tellen niet mee.

De resultaten bevestigen dit. Een prompt die uit de cache komt, levert zijn eerste token in een fractie van de normale tijd; een prompt van 8K tokens zou ruim onder een seconde nodig hebben in plaats van 3–4 s. Geen van de gemeten P1–P3-verzoeken was meer dan 7% sneller dan de mediaan van zijn test.

### 4.6. Meetwaarden

- **TTFT (time to first token):** de tijd tussen het verzenden van het verzoek en de ontvangst van het eerste token. Bij P4 meten we tot het moment waarop ook het laatste van de vier verzoeken zijn eerste token heeft ontvangen.
- **Decodesnelheid:** het aantal tokens per seconde na het eerste token, per verzoek.
- **Netwerkverkeer:** we lazen de RDMA-tellers van de adapter op het hoofdknooppunt uit met een resolutie van milliseconden en gebruikten dezelfde klok als voor de verzoeken. Ook [netinfermon](https://github.com/openzeka/netinfermon) registreert het verkeer op deze manier.
- **Medianen:** voor P1–P4 gebruikten we drie meetrondes. Bij P4 rapporteren we de tijd tot het laatste eerste token van de middelste ronde, gerangschikt naar die tijd, en de mediane decodesnelheid per verzoek. Voor korte prompts gebruikten we tien rondes per aantal gelijktijdige verzoeken.

---

## 5. Resultaten voor ring en switch

### 5.1. Tijd tot het eerste token

| TTFT, mediaan (s) | DeepSeek-V4.1-Flash · vLLM, ring | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, ring | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| P1: 1K | 0.87 | 0.89 | 0.69 | 0.68 |
| P2: 8K | 3.91 | 3.92 | 3.04 | 2.99 |
| P3: 32K | 15.78 | 15.94 | 29.71 | 28.51 |
| P4: 4 × 8K, laatste eerste token | 15.64 | 15.47 | 20.33 | 24.12 |

Bij afzonderlijke prompts van 1K tot 32K tokens verschillen de twee topologieën voor beide modellen hoogstens 5%. Geen van de twee is consequent sneller. Bij DeepSeek was de ring iets sneller met één prompt en de switch met vier gelijktijdige prompts; bij GLM was de switch iets sneller met één prompt en de ring met vier. Zulke kleine verschillen, in beide richtingen, zijn meetvariatie. Sectie 5.5 bespreekt P4 voor GLM.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/ttft.png' | relative_url }}" alt="Mediane tijd tot het eerste token voor DeepSeek-V4.1-Flash op vLLM en GLM-5.3-Flash op SGLang, op de ring en via de switch" width="820"/></p>
<sub><i>Figuur 4. Mediane tijd tot het eerste token op de ring en via de switch. Bij P4 telt het moment waarop ook het laatste verzoek zijn eerste token ontvangt.</i></sub>

### 5.2. Decodesnelheid

| Decode, mediaan (tokens/s per verzoek) | DeepSeek-V4.1-Flash · vLLM, ring | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, ring | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| P1: 1K | 33.0 | 34.8 | 34.3 | 34.7 |
| P2: 8K | 29.5 | 31.9 | 26.0 | 24.6 |
| P3: 32K | 27.9 | 28.6 | 16.5 | 15.8 |
| P4: 4 × 8K | 12.9 | 12.6 | 12.1 | 11.5 |

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/decode.png' | relative_url }}" alt="Mediane decodesnelheid per verzoek op de ring en via de switch voor DeepSeek-V4.1-Flash op vLLM en GLM-5.3-Flash op SGLang" width="820"/></p>
<sub><i>Figuur 5. Mediane decodesnelheid per verzoek op de ring en via de switch.</i></sub>

De decodesnelheid verschilde bij DeepSeek hoogstens 8% en bij GLM hoogstens 6%. Welke topologie sneller was, hing af van model en prompt: de switch bij de kortere DeepSeek-prompts, de ring bij de langere GLM-prompts.

### 5.3. Korte prompts bij meer gelijktijdige verzoeken

| 68–86 → 128 tokens | DeepSeek-V4.1-Flash · vLLM, ring | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, ring | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| 1 verzoek: TTFT p50 (ms) / decode (tokens/s) | 343 / 31.5 | 339 / 32.6 | 377 / 46.6 | 386 / 44.0 |
| 2 verzoeken | 437 / 21.1 | 440 / 21.7 | 473 / 32.5 | 464 / 30.2 |
| 4 verzoeken | 619 / 13.0 | 611 / 12.9 | 644 / 19.7 | 680 / 19.2 |
| 8 verzoeken | 821 / 8.8 | 827 / 8.6 | 938 / 14.6 | 930 / 14.2 |

Bij invoer van 68–86 tokens zijn alle overdrachten klein. Daardoor is deze test het gevoeligst voor de vertragingen per stap uit sectie 3.4. De TTFT verschilde bij beide modellen hoogstens 6%, zonder dat een topologie consequent voorlag. Bij DeepSeek verschilde de decodesnelheid hoogstens 5%. Bij GLM was de ring met één en twee verzoeken tot 8% sneller. Met vier en acht verzoeken bleef het verschil binnen 3%. Zelfs hier, waar de vertraging per stap het zwaarst weegt, is de ring niet langzamer.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/short-prompts.png' | relative_url }}" alt="TTFT en decodesnelheid voor korte prompts bij 1, 2, 4 en 8 gelijktijdige verzoeken, op de ring en via de switch" width="820"/></p>
<sub><i>Figuur 6. Korte prompts (68–86 → 128 tokens) bij 1, 2, 4 en 8 gelijktijdige verzoeken. Boven staat de TTFT p50, onder de mediane decodesnelheid per verzoek, telkens voor ring en switch.</i></sub>

### 5.4. Verkeer op de ring

De verkeerstellers laten zien waarom geen verschil te verwachten is: het netwerk deed op beide topologieën hetzelfde werk. Per prompttoken verstuurde elke Spark tijdens prefill op beide topologieën evenveel gegevens, 1.29 MB bij DeepSeek en 1.14 MB bij GLM. Ook de bijbehorende transmissietijd kwam overeen.

| Equivalente transmissietijd voor prefill (s) | DeepSeek, ring | DeepSeek, switch | GLM, ring | GLM, switch |
|---|---|---|---|---|
| P2: 8K | 0.43 | 0.43 | 0.38 | 0.38 |
| P3: 32K | 1.74 | 1.73 | 1.53 | 1.53 |
| P4: 4 × 8K | 1.73 | 1.73 | 1.53 | 1.53 |

*De equivalente transmissietijd is het aantal bits dat het hoofdknooppunt tijdens prefill verstuurde, gedeeld door de referentiesnelheid van 195 Gb/s uit het testplan.* Op beide topologieën kwam dit overeen met slechts 5–12% van de prefilltijd. Een groot deel van de tijd tussen de overdrachten gebruiken de GPU’s voor berekeningen.

Op de ring verstuurde het hoofdknooppunt 98.0% (DeepSeek) en 98.7% (GLM) van zijn bytes via poort 0 naar de volgende Spark, verdeeld over beide PCIe-helften (figuur 7). Bij de switch liep dat verkeer via poort 1, de enige aangesloten poort. Hier is de logische ring uit sectie 3.3 dus terug te zien in de fysieke bekabeling.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/port-share.png' | relative_url }}" alt="Verdeling van de door het hoofdknooppunt verzonden bytes over beide poorten, op de ring en via de switch" width="820"/></p>
<sub><i>Figuur 7. Aandeel van elke poort in de door het hoofdknooppunt verzonden bytes tijdens P1–P4. Op de ring loopt bijna al het verkeer via poort 0 naar de volgende Spark.</i></sub>

Ook het verloop in de tijd is vergelijkbaar (figuur 8). Tijdens prefill zien we in vensters van 5 ms bursts van 170–185 Gb/s. Tussen de bursts rekenen de GPU’s. Tijdens de daaropvolgende decodefase is het verkeer gering.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/prefill.png' | relative_url }}" alt="Uitgaand verkeer van het hoofdknooppunt bij één prompt van 8K tokens, op de ring en via de switch" width="820"/></p>
<sub><i>Figuur 8. Uitgaand verkeer van het hoofdknooppunt bij één verzoek van 8K tokens (DeepSeek-V4.1-Flash, vLLM, P2, eerste meetronde, vensters van 5 ms). Boven de ring, onder de switch.</i></sub>

### 5.5. Waar wijkt de meting af van de verwachting?

Eén uitkomst valt op. Bij GLM duurde P4 op de ring 20.33 s en via de switch 24.12 s. De afzonderlijke rondes geven meer inzicht.

| GLM-5.3-Flash · SGLang, P4: tijd tot het laatste eerste token (s) | Ronde 1 | Ronde 2 | Ronde 3 | Mediaan |
|---|---|---|---|---|
| Ring | 11.9 | 20.3 | 20.5 | 20.33 |
| Switch | 11.6 | 24.1 | 24.1 | 24.12 |

Op beide topologieën vallen de rondes in twee groepen uiteen. Als SGLang de vier prompts van 8K tokens samen verwerkt, duurt het ongeveer 12 s. Verwerkt SGLang ze na elkaar terwijl eerdere verzoeken al tokens genereren, dan duurt het 20–24 s. Hoe de vier verzoeken bij de scheduler binnenkomen, kan bepalen welke situatie zich voordoet. Beide topologieën hadden één snelle en twee langzame rondes en voor beide bedroeg de equivalente transmissietijd tijdens prefill 1.53 s. Dit patroon past bij een invloed van de scheduler op de tijd tot het laatste eerste token. Bij DeepSeek op vLLM zagen we dat patroon niet. Daar duurde P4 op beide topologieën steeds 15.3 tot 16.1 s.

---

# Deel III: De ring opbouwen

## 6. Voor u de bekabeling wijzigt

Dit deel zet een bestaande installatie met switch over naar een ring. Om een nieuwe DGX Spark HPC Developer Kit vanaf nul op te zetten, van de voorbereiding van de nodes tot een draaiend model, volgt u de [Installatiehandleiding voor de DGX Spark HPC Developer Kit]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }}).

Als u een TP4-installatie met switch omzet naar een ring, verandert u de bekabeling, het adresplan op de hosts en het NCCL-blok van de startconfiguratie. **U kunt het image, de modelbestanden en de engine-instellingen behouden.** Controleer vooraf de volgende vier punten.

- **De NCCL-versie die de engine daadwerkelijk laadt** moet subnetbewuste routering ondersteunen. Start de configuratie met switch met `NCCL_DEBUG=INFO` en zoek de versieregel in het logboek. Beide geteste images laden **2.30.7**.

  ```
  NCCL INFO NCCL version 2.30.7+cuda13.3
  ```

  Ga hiervoor uitsluitend af op het opstartlogboek. De variabele `NCCL_VERSION` in het image en de uitvoer van `torch.cuda.nccl.version()` kunnen naar een andere bibliotheek verwijzen. Zo bevat het SGLang-image ook versie 2.28.3, waarin deze instelling ontbreekt, maar laadt het versie 2.30.7. NVIDIA bouwt in zijn NCCL-handleiding versie 2.31.2 voor een ring van drie Sparks. De oudste bruikbare versie hebben we niet vastgesteld.
- **Alleen all-reduce, all-gather en reduce-scatter** mogen verkeer tussen Sparks veroorzaken (sectie 8.6). Gebruik dus geen expertparallellisme tussen Sparks.
- **Sluit alle vier de beheerpoorten (`enP7s7`) aan op hetzelfde LAN.** U moet vanaf Spark 1 via SSH bij de andere Sparks kunnen als gebruiker met sudo-rechten.
- Zorg voor **vier QSFP112-direct-attach-kabels** uit de [lijst van NVIDIA](https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices) en maak op elke Spark een back-up van `/etc/netplan/`.

## 7. De ring stap voor stap opbouwen

### 7.1. Kabels aansluiten en opnieuw opstarten

1. Stop de inferentieservice op alle vier de Sparks.
2. Nummer de Sparks van 1 tot en met 4. Spark 1 is het hoofdknooppunt.
3. Verbind **poort 0 van elke Spark met poort 1 van de volgende** en poort 0 van Spark 4 weer met poort 1 van Spark 1 (zie de tabel in sectie 2.2). Poort 0 zit naast de RJ45-poort.
4. **Start de vier Sparks opnieuw op met alle kabels aangesloten.** Sluit u een kabel aan terwijl de Spark draait, dan verzendt die poort tot de volgende herstart slechts ongeveer 13 Gb/s.

### 7.2. Adressen toewijzen

Voer op Spark 1 de volgende opdrachten uit. Geef de vier beheeradressen op in de volgorde van de bekabeling.

```bash
git clone https://github.com/eugr/spark-vllm-docker.git
cd spark-vllm-docker
./setup-cluster.sh <spark1> <spark2> <spark3> <spark4> --topology ring --dry-run
./setup-cluster.sh <spark1> <spark2> <spark3> <spark4> --topology ring --yes
./setup-cluster.sh --doctor --dry-run
```

De eerste opdracht toont het adresplan. De tweede schrijft op elke Spark de configuratie naar `/etc/netplan/98-spark-vllm-docker.yaml` en stelt onderling SSH-verkeer zonder wachtwoord in. Het plan omvat acht /24-subnetten uit 10.20.0.0/16, twee per kabel. Bij de derde opdracht moeten alle controles slagen. Lukt dat niet, controleer dan eerst de volgorde van de Sparks. NVIDIA gebruikt hetzelfde script voor de [handmatige installatie](https://build.nvidia.com/spark/connect-multiple-sparks/overview). Wij gebruikten commit `e8969e2`, die de ConnectX-7-interfaces standaard op MTU 9000 instelt, en voerden alle metingen met die MTU uit. In het ringvoorbeeld van NVIDIA staat `--mtu 1500`.

**Waarom jumboframes?** Op een storingsarme punt-tot-puntverbinding kan de adapter bij een grotere RoCE-payload een lange prefilloverdracht met minder pakketten afhandelen. Per nuttige byte zijn dan minder headerbytes nodig en de adapter hoeft minder pakketten per seconde te verwerken. Een Ethernet-MTU van 9000 biedt op de ConnectX-7 ruimte voor een [RoCE-pad-MTU](https://docs.nvidia.com/holoscan/sensor-bridge/support/notes) tot 4,096 bytes. Op onze Sparks meldde `ibv_devinfo` dit ook als actieve MTU. Een kort bericht dat al in één pakket past, profiteert hier niet van. We controleerden de jumboframeverbinding op alle acht subnetten, maten circa 196 Gb/s in één richting op een kabel en draaiden beide modellen met deze instelling. Ook met jumboframes werkt de ring dus, naast de MTU van 1500 bytes uit het voorbeeld van NVIDIA.

### 7.3. Verbindingen controleren

Test elke kabel met beide PCIe-helften tegelijk. Voer voor kabel 1 (Spark 1 → Spark 2) eerst op **Spark 2** het volgende uit.

```bash
ip -4 -br addr show | grep np1          # note the two port-1 addresses
ib_write_bw -d rocep1s0f1   -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18515 &
ib_write_bw -d roceP2p1s0f1 -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18516 &
```

Voer vervolgens op **Spark 1** deze opdrachten uit met de adressen van Spark 2.

```bash
ib_write_bw -d rocep1s0f0   -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18515 <spark2-enp1s0f1np1-address> &
ib_write_bw -d roceP2p1s0f0 -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18516 <spark2-enP2p1s0f1np1-address>
```

Elke helft hoort ongeveer **98 Gb/s** te halen, samen circa 196 Gb/s per kabel. Herhaal dit voor kabels 2–4. Controleer vooraf de RDMA-apparaatnamen met `ibdev2netdev`. Zowel de namen als de GID-index kunnen per apparaat verschillen. Hier selecteert `-x 3` de IPv4-vermelding voor RoCE v2.

## 8. Het model op de ring starten

### 8.1. Het NCCL-blok

**Vervang in de sectie `env` van de startconfiguratie voor de switch de regels die de netwerkpaden voor NCCL, Gloo en de socketinterfaces kiezen door het onderstaande blok.** Behoud de overige instellingen voor het model en de engine.

```yaml
  NCCL_NET: IB
  NCCL_IB_DISABLE: '0'
  NCCL_IB_HCA: rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1
  NCCL_IB_ROCE_VERSION_NUM: '2'
  NCCL_IB_ADDR_FAMILY: AF_INET
  NCCL_NET_PLUGIN: none
  NCCL_SOCKET_IFNAME: enP7s7
  GLOO_SOCKET_IFNAME: enP7s7
  TP_SOCKET_IFNAME: enP7s7
  NCCL_NVLS_ENABLE: '0'
  NCCL_CROSS_NIC: '1'
  NCCL_IB_MERGE_NICS: '0'
  NCCL_IB_SUBNET_AWARE_ROUTING: '1'
  NCCL_ALGO: Ring
  NCCL_CUMEM_ENABLE: '1'
  NCCL_RUNTIME_CONNECT: '1'
  NCCL_IGNORE_CPU_AFFINITY: '1'
  NCCL_DEBUG: INFO
  NCCL_DEBUG_SUBSYS: INIT,NET
```

Stel voor SGLang ook `MN_IF_NAME: enP7s7` in. Verwijder uit de configuratie voor de switch alle overige `NCCL_IB_*`-regels waarvoor dit blok geen waarde opgeeft, zoals een vaste `NCCL_IB_GID_INDEX` of `NCCL_IB_ADDR_RANGE`.

### 8.2. Volledige startconfiguratie voor DeepSeek-V4.1-Flash op vLLM

Hieronder staat de volledige ringconfiguratie die we gebruikten met de launcher [sparkrun](https://github.com/spark-arena/sparkrun). Het image `vllm-dsv41` is hetzelfde vLLM-image als bij onze switchconfiguratie. Vul hier uw eigen image in.

{% raw %}
```yaml
recipe_version: '1'
model: deepseek-ai/DeepSeek-V4.1-Flash-1017
runtime: vllm-distributed
min_nodes: 4
container: vllm-dsv41:latest
defaults:
  port: 8000
  host: 0.0.0.0
  tensor_parallel: 4
  gpu_memory_utilization: 0.80
  max_model_len: 300000
  max_num_seqs: 8
  max_num_batched_tokens: 8192
  block_size: 128
  served_model_name: deepseek-v4.1-flash-1017
env:
  NCCL_NET: IB
  NCCL_IB_DISABLE: '0'
  NCCL_IB_HCA: rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1
  NCCL_IB_ROCE_VERSION_NUM: '2'
  NCCL_IB_ADDR_FAMILY: AF_INET
  NCCL_NET_PLUGIN: none
  NCCL_SOCKET_IFNAME: enP7s7
  GLOO_SOCKET_IFNAME: enP7s7
  TP_SOCKET_IFNAME: enP7s7
  NCCL_NVLS_ENABLE: '0'
  NCCL_CROSS_NIC: '1'
  NCCL_IB_MERGE_NICS: '0'
  NCCL_IB_SUBNET_AWARE_ROUTING: '1'
  NCCL_ALGO: Ring
  NCCL_CUMEM_ENABLE: '1'
  NCCL_RUNTIME_CONNECT: '1'
  NCCL_IGNORE_CPU_AFFINITY: '1'
  NCCL_DEBUG: INFO
  NCCL_DEBUG_SUBSYS: INIT,NET
  DSV41_ENGRAM_DISK: '1'
  DSV41_ENGRAM_DISK_THREADS: '32'
  DSV41_ENGRAM_DISK_CHUNK: '16'
  VLLM_USE_BREAKABLE_CUDAGRAPH: '1'
  MAX_JOBS: '2'
  FLASHINFER_NVCC_THREADS: '1'
  VLLM_USE_FLASHINFER_SAMPLER: '0'
  OMP_NUM_THREADS: '1'
  HF_HUB_OFFLINE: '1'
  TRANSFORMERS_OFFLINE: '1'
  VLLM_ENGINE_READY_TIMEOUT_S: '3600'
  PYTORCH_CUDA_ALLOC_CONF: expandable_segments:True
  VLLM_USE_RUST_FRONTEND: '0'
  VLLM_HAS_FLASHINFER_CUBIN: '1'
  TORCH_CUDA_ARCH_LIST: 12.1a
  FLASHINFER_CUDA_ARCH_LIST: 12.1a
  FLASHINFER_DISABLE_VERSION_CHECK: '1'
command: |
  vllm serve {model} \
    --served-model-name {served_model_name} \
    --host {host} --port {port} \
    --trust-remote-code \
    --tensor-parallel-size {tensor_parallel} \
    --gpu-memory-utilization {gpu_memory_utilization} \
    --max-model-len {max_model_len} \
    --max-num-seqs {max_num_seqs} \
    --max-num-batched-tokens {max_num_batched_tokens} \
    --block-size {block_size} \
    --engram-config '{{"cpu_offload": false}}' \
    --default-chat-template-kwargs '{{"thinking": false}}' \
    --tool-call-parser deepseek_v41 \
    --enable-auto-tool-choice \
    --reasoning-parser deepseek_v41 \
    --limit-mm-per-prompt '{{"image":4}}' \
    --mm-processor-cache-gb 1 \
    --speculative-config '{{"method":"dspark","num_speculative_tokens":5,"draft_sample_method":"probabilistic","rejection_sample_method":"block","enable_adaptive_verification":false}}' \
    --compilation-config '{{"cudagraph_mode":"FULL_AND_PIECEWISE","cudagraph_capture_sizes":[5,6,10,12,15,18,20,24,25,30,35,36,40,42,48]}}' \
    --distributed-executor-backend mp
```
{% endraw %}

Sla dit op Spark 1 op als `deepseek-v4.1-flash-ring.yaml` en start de configuratie met de beheeradressen. Zet het hoofdknooppunt vooraan.

```bash
sparkrun run deepseek-v4.1-flash-ring.yaml --hosts <spark1>,<spark2>,<spark3>,<spark4>
```

### 8.3. Volledige startconfiguratie voor GLM-5.3-Flash op SGLang

{% raw %}
```yaml
pre_exec:
  - "sed -i 's/aux_hidden_state = hidden_states + residual$/aux_hidden_state = hidden_states + residual if residual is not None else hidden_states/' /opt/sglang/lib/python3.12/site-packages/sglang/srt/models/glm5_next.py"
  - "grep -q 'residual is not None else hidden_states' /opt/sglang/lib/python3.12/site-packages/sglang/srt/models/glm5_next.py"
recipe_version: "2"
model: zai-org/GLM-5.3-Flash
runtime: sglang
container: sglang-glm53-dflash2:pr36708
min_nodes: 4
max_nodes: 4
defaults:
  port: 8000
  host: 0.0.0.0
  tensor_parallel: 4
  gpu_memory_utilization: 0.80
  max_model_len: 262144
  max_running_requests: 8
  served_model_name: glm-5.3-flash
  attention_backend: triton
  cuda_graph_backend_decode: disabled
  cuda_graph_max_bs_decode: 16
  speculative_dflash_block_size: 8
  kv_cache_dtype: fp8_e4m3
  reasoning_parser: glm45
  tool_call_parser: glm47
  speculative_algorithm: DFLASH
  speculative_draft_model_path: incoai/GLM-5.3-Flash-DFlash2
  speculative_draft_attention_backend: fa4
env:
  HF_HUB_OFFLINE: "1"
  TRANSFORMERS_OFFLINE: "1"
  PYTORCH_CUDA_ALLOC_CONF: "expandable_segments:True"
  TORCH_CUDA_ARCH_LIST: "12.1a"
  CUTE_DSL_ARCH: "sm_121a"
  NCCL_NET: "IB"
  NCCL_IB_DISABLE: "0"
  NCCL_IB_HCA: "rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1"
  NCCL_IB_ROCE_VERSION_NUM: "2"
  NCCL_IB_ADDR_FAMILY: "AF_INET"
  NCCL_NET_PLUGIN: "none"
  NCCL_SOCKET_IFNAME: "enP7s7"
  GLOO_SOCKET_IFNAME: "enP7s7"
  TP_SOCKET_IFNAME: "enP7s7"
  MN_IF_NAME: "enP7s7"
  NCCL_NVLS_ENABLE: "0"
  NCCL_CROSS_NIC: "1"
  NCCL_IB_MERGE_NICS: "0"
  NCCL_IB_SUBNET_AWARE_ROUTING: "1"
  NCCL_MAX_NCHANNELS: "4"
  NCCL_MIN_NCHANNELS: "4"
  NCCL_IGNORE_CPU_AFFINITY: "1"
  NCCL_ALGO: "Ring"
  NCCL_CUMEM_ENABLE: "1"
  NCCL_RUNTIME_CONNECT: "1"
  NCCL_DEBUG: "INFO"
  NCCL_DEBUG_SUBSYS: "INIT,NET"
command: |
  python3 -m sglang.launch_server \
    --model-path {model} \
    --served-model-name {served_model_name} \
    --host {host} --port {port} \
    --trust-remote-code \
    --tp-size {tensor_parallel} \
    --attention-backend {attention_backend} \
    --cuda-graph-backend-decode {cuda_graph_backend_decode} \
    --cuda-graph-max-bs-decode {cuda_graph_max_bs_decode} \
    --mem-fraction-static {gpu_memory_utilization} \
    --context-length {max_model_len} \
    --max-running-requests {max_running_requests} \
    --kv-cache-dtype {kv_cache_dtype} \
    --speculative-algorithm {speculative_algorithm} \
    --speculative-draft-model-path {speculative_draft_model_path} \
    --speculative-dflash-block-size {speculative_dflash_block_size} \
    --speculative-draft-attention-backend {speculative_draft_attention_backend} \
    --tool-call-parser {tool_call_parser} \
    --reasoning-parser {reasoning_parser}
```
{% endraw %}

Sla dit op als `glm-5.3-flash-ring.yaml` en start de configuratie op dezelfde manier. De regels onder `pre_exec` verhelpen een probleem met speculative decoding bij deze combinatie van SGLang en GLM-5.3-Flash. Ze zijn ook nodig in de configuratie met switch. Ook de vier NCCL-kanalen hebben we uit die configuratie overgenomen.

### 8.4. De opstart controleren

Voer dit uit op Spark 1.

{% raw %}
```bash
c=$(docker ps --format '{{.Names}}' | grep sparkrun | head -1)
docker exec $c grep -E "NCCL version|NET/IB : Using|Init COMPLETE|ibv_modify_qp" /tmp/sparkrun_serve.log
```
{% endraw %}

Controleer in het logboek de NCCL-versie, de vermelding van alle vier de RDMA-apparaten bij `NET/IB : Using`, de handshake via `enP7s7` en de melding `Init COMPLETE`. Er horen geen regels met `ibv_modify_qp` te staan. Blijft de start na de initialisatie hangen met time-outs voor `ibv_modify_qp`, dan probeert NCCL mogelijk de tegenoverliggende Spark te bereiken. Controleer of de container de waarden voor `NCCL_ALGO`, `NCCL_CUMEM_ENABLE` en `NCCL_RUNTIME_CONNECT` heeft ontvangen. Verstuur daarna een testverzoek.

### 8.5. Wat doet elke instelling?

| Variabele | Waarde | Functie | Zonder deze instelling |
|---|---|---|---|
| `NCCL_IB_HCA` | Alle vier de RDMA-apparaten | Laat NCCL beide helften van beide kabels gebruiken | Slechts één kabel of één helft per kabel wordt gebruikt |
| `NCCL_IB_SUBNET_AWARE_ROUTING` | `1` | Kiest voor elke buur het lokale apparaat op diens subnet en dus de juiste kabel | NCCL kan apparaten koppelen waartussen geen kabel ligt |
| `NCCL_IB_MERGE_NICS` | `0` | Houdt de twee PCIe-helften als afzonderlijke apparaten beschikbaar | Een samengevoegd apparaat bestrijkt subnetten naar verschillende buren. De eerste all-reduce kan vastlopen |
| `NCCL_CROSS_NIC` | `1` | Laat de ring via het ene apparaat verzenden en via het andere ontvangen (poort 0 uit, poort 1 in) | De ring kan afwijken van de bekabeling |
| `NCCL_ALGO` | `Ring` | Beperkt de all-reduce tot het ringalgoritme | NCCL kan de boom kiezen, waarvoor de tegenoverliggende Spark bereikbaar moet zijn |
| `NCCL_CUMEM_ENABLE`, `NCCL_RUNTIME_CONNECT` | `1`, `1` | Opent een verbinding pas zodra een bewerking die voor het eerst nodig heeft | NCCL opent bij de start de verbindingen voor elk algoritme, ook die naar de tegenoverliggende Spark in de boom. De start loopt vast |
| `NCCL_IB_ROCE_VERSION_NUM`, `NCCL_IB_ADDR_FAMILY` | `2`, `AF_INET` | Kiest per apparaat het IPv4-adres voor RoCE v2 zonder een GID-index vast te leggen | Een vaste index kan op sommige apparaten naar het verkeerde adres wijzen |
| `NCCL_SOCKET_IFNAME`, `GLOO_SOCKET_IFNAME`, `TP_SOCKET_IFNAME` | `enP7s7` | Laat de initiële handshake via het beheer-LAN lopen | Geen enkel ConnectX-7-subnet bereikt alle vier de Sparks |
| `NCCL_NET`, `NCCL_IB_DISABLE`, `NCCL_NET_PLUGIN` | `IB`, `0`, `none` | Schakelt het ingebouwde RDMA-transport van NCCL in | — |
| `NCCL_DEBUG`, `NCCL_DEBUG_SUBSYS` | `INFO`, `INIT,NET` | Registreert de versie en het gebruikte apparaat per communicatiepartner | Alleen van invloed op de logboekuitvoer |

Vooral de twee instellingen voor uitgestelde verbindingen zijn belangrijk. De sparkrun-launcher stelt bij vLLM en SGLang `NCCL_CUMEM_ENABLE=0` in. Via een switch kan dat zonder problemen. Op de ring opent NCCL dan bij de start de boomverbinding naar de tegenoverliggende Spark, zelfs met `NCCL_ALGO=Ring`. De waarde in de startconfiguratie overschrijft die van de launcher. Controleer bij een andere launcher welke waarden deze instelt. We namen `NCCL_IGNORE_CPU_AFFINITY` en `NCCL_NVLS_ENABLE` over uit de switchconfiguraties. Hun afzonderlijke invloed op de ring hebben we niet gemeten.

### 8.6. Voor welke engines en images werkt dit?

Voor de ring wijzigen alleen het hostnetwerk en de omgevingsvariabelen van NCCL. U kunt deze aanpak gebruiken met elke engine en elk image waarvoor het volgende geldt.

1. Collectieve bewerkingen tussen knooppunten lopen via NCCL, zoals bij [vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/distributed/device_communicators/custom_all_reduce.py) en [SGLang](https://github.com/sgl-project/sglang/blob/main/python/sglang/srt/distributed/parallel_state.py) op meerdere knooppunten.
2. De daadwerkelijk geladen NCCL-versie ondersteunt subnetbewuste routering (sectie 6).
3. De launcher laat toe dat de startconfiguratie de NCCL-omgevingsvariabelen instelt.
4. Alleen all-reduce, all-gather en reduce-scatter lopen over de verbindingen tussen Sparks. Gebruik bij Mixture-of-Experts-modellen gewoon tensorparallellisme, zoals bij beide geteste modellen.

Juist om dit te toetsen gebruikten we twee engines, vLLM voor DeepSeek-V4.1-Flash en SGLang voor GLM-5.3-Flash. Beide draaiden in hun eigen ongewijzigde image. In de startconfiguratie veranderde alleen het NCCL-blok. Geen van deze voorwaarden is specifiek voor een engine of een startprogramma. Bij een engine die met MPI wordt gestart, zoals TensorRT-LLM, moet ook de eigen handshake van MPI over het beheernetwerk lopen (`OMPI_MCA_btl_tcp_if_include=enP7s7` en `UCX_NET_DEVICES=enP7s7`, zoals in de NCCL-playbook van NVIDIA).

## 9. Terug naar de switch

Voer op Spark 1 vanuit dezelfde checkout de volgende opdracht uit.

```bash
./setup-cluster.sh --restore
```

Hiermee herstelt u de oorspronkelijke netwerkconfiguratie op alle vier de Sparks. Weigert het script omdat een beheerd bestand zoals `~/.ssh/authorized_keys` sinds de installatie is gewijzigd, herstel de configuratie dan handmatig op elke Spark.

```bash
sudo rm /etc/netplan/98-spark-vllm-docker.yaml
sudo cp <backup>/*.yaml /etc/netplan/
sudo netplan apply
```

Sluit vervolgens poort 1 van elke Spark weer aan op de bijbehorende switchpoort. Start de vier Sparks opnieuw op met de kabels aangesloten, zet de startconfiguratie voor de switch terug en controleer de verbindingen met `ib_write_bw` voordat u het model start.

---

## 10. Hebt u nog een switch nodig? {#still-need-a-switch}

Voor het meest voorkomende gebruik van een cluster van vier Sparks, **één model dat met tensorparallellisme over alle vier Sparks wordt geserveerd, is de ring voldoende**. De ring introduceert geen netwerkknelpunt voor TP4, omdat de all-reduces ook via een switch al als ring tussen naburige Sparks lopen (secties 3 en 5), en een bestaande installatie met switch gaat over met ongewijzigde images, modelbestanden en engine-instellingen (sectie 8).

De ring verbindt elke Spark alleen met zijn twee buren en gebruikt beide poorten van elke Spark. Voor workloads die meer nodig hebben, blijft een switch nodig. Gerangschikt naar hoe vaak ze voorkomen:

| Workload | Ring | Switch | Waarom |
|---|---|---|---|
| Eén model, TP4 over alle vier Sparks (vLLM, SGLang) | ✓ | ✓ | Tensorparallellisme stuurt elke overdracht naar een naburige Spark, en de ring verbindt die rechtstreeks (sectie 3.3). |
| 200 Gb/s-toegang vanaf de Sparks tot opslag of andere systemen | ✗ | ✓ | Beide ConnectX-7-poorten van elke Spark zijn in gebruik voor de ring. Netwerkopslag, een ander cluster of een ander systeem is daarom alleen bereikbaar via de beheerpoort van 10 Gb/s. Het laden of kopiëren van modelgewichten vanaf netwerkopslag is dan beperkt tot ongeveer een twintigste van wat een 200 Gb/s-verbinding toelaat. Via een switch bereikt dezelfde poort die het inferentieverkeer draagt ook de opslag. |
| Expertparallellisme over Sparks | ✗ | ✓ | Expertparallellisme plaatst verschillende experts van een Mixture-of-Experts-model op verschillende Sparks en stuurt tokens tussen elk paar Sparks (all-to-all). Tussen Spark 1 en 3 en tussen Spark 2 en 4 ligt op de ring geen verbinding, en de Spark ertussen stuurt RDMA-verkeer niet door (sectie 2.3). Serveer zulke modellen op de ring met gewoon tensorparallellisme, zoals beide geteste modellen. |
| Sparks hergroeperen tussen taken, of meerdere modellen op wisselende groepen Sparks | ✗ | ✓ | Op de ring bepaalt de bekabeling welke Sparks kunnen samenwerken. Groepen van twee kunnen alleen uit buren bestaan (Spark 1 en 2, of 3 en 4, nooit 1 en 3), en elke andere indeling vraagt om nieuwe bekabeling en nieuwe adressen. Via een switch is elke groep een software-instelling. |
| Gescheiden prefill en decode | ✗ | ✓ | Bij gescheiden serving verwerken sommige Sparks de prompts en genereren andere de antwoorden, en de KV-cache van elk verzoek gaat tussen hen over. Op de ring werkt die overdracht alleen tussen buren; via een switch tussen elke twee Sparks. |
| Images waarvan de NCCL geen subnetbewuste routering ondersteunt | na een NCCL-update | ✓ | Zonder subnetbewuste routering kan NCCL niet de kabel kiezen die naar elke peer leidt (sectie 6). De NCCL in het image moet worden bijgewerkt voordat het op de ring draait; via een switch draait het image ongewijzigd. |

Kortom: als het cluster één model tegelijk met tensorparallellisme over zijn vier Sparks serveert, zoals de meeste installaties met vier Sparks, kunt u de switch weglaten. Als het gegevens op volle snelheid naar opslag of andere systemen moet verplaatsen, expertparallelle of gescheiden serving gebruikt, of zijn Sparks tussen wisselende workloads deelt, plan dan een switch in.

---

## 11. Grenzen en aandachtspunten

We maten twee modellen op twee inferentie-engines, beide met TP4 op vier Sparks en MTU 9000. De volgende situaties vielen buiten de tests.

- Pipelineparallellisme.
- Ringen met meer dan vier Sparks.
- Een afzonderlijke vergelijking van de boom-all-reduce via de switch met het afgedwongen ringalgoritme. De decodemetingen in sectie 5.2 laten het gezamenlijke effect zien.

### Veelgemaakte fouten bij het opbouwen van de ring

- ✗ **Kabels aansluiten op draaiende Sparks.** De verbinding komt op, maar de poort verstuurt tot de volgende herstart slechts ongeveer 13 Gb/s.
- ✗ **De Sparks in de verkeerde volgorde aan het installatiescript doorgeven.** De adressen komen dan niet overeen met de bekabeling en de controle mislukt.
- ✗ **Alleen `NCCL_ALGO=Ring` instellen en `NCCL_CUMEM_ENABLE=0` van de launcher laten staan.** NCCL opent dan bij het opstarten alsnog de boomverbinding naar de tegenoverliggende Spark en loopt vast.
- ✗ **De NCCL-versie aflezen uit de image-omgeving of uit PyTorch.** Alleen het opstartlogboek vermeldt de daadwerkelijk geladen bibliotheek.
- ✗ **RDMA-apparaatnamen overnemen van een andere Spark.** Controleer ze op elke host met `ibdev2netdev`.
- ✗ **Expertparallellisme over Sparks verdelen.** Het bijbehorende all-to-all-verkeer vereist een verbinding met de tegenoverliggende Spark.

### Controlelijst voor het omzetten van een TP4-installatie naar een ring

- ☐ Vermeldt het opstartlogboek bij de switchconfiguratie een NCCL-versie die subnetbewuste routering ondersteunt (2.30.7 in onze images)?
- ☐ Gebruikt de engine tussen knooppunten alleen all-reduce, all-gather en reduce-scatter?
- ☐ Zitten de vier beheerpoorten op hetzelfde LAN en zijn de andere Sparks vanaf Spark 1 via SSH bereikbaar?
- ☐ Hebt u een back-up van de netplanbestanden en de startconfiguratie voor de switch?
- ☐ Zijn de vier Sparks opnieuw opgestart met alle ringkabels aangesloten?
- ☐ Slagen alle controles van de doctor-opdracht van het installatiescript en haalt `ib_write_bw` met beide helften samen ongeveer 196 Gb/s per kabel?
- ☐ Bevat de startconfiguratie het NCCL-blok uit sectie 8.1 met de apparaatnamen van deze host?
- ☐ Vermeldt het opstartlogboek alle vier de apparaten en voor elke rank `Init COMPLETE`, zonder time-outs voor queue pairs?

---

## 12. Conclusie

Bij een ring-all-reduce stuurt NCCL elke byte uitsluitend naar de volgende Spark. Verbindt u vier DGX Sparks in een ring, telkens van poort 0 naar poort 1, dan heeft elke overdracht een rechtstreekse kabel met de volledige snelheid van een switchpoort. Een verbinding tussen tegenoverliggende Sparks is overbodig. Om NCCL de fysieke ring te laten volgen, selecteert u alle vier de RDMA-apparaten, schakelt u subnetbewuste routering in, houdt u de apparaten afzonderlijk en dwingt u het ringalgoritme af. Door verbindingen pas te openen zodra ze nodig zijn, voorkomt u dat NCCL de tegenoverliggende Spark voor de boom probeert te bereiken.

De ring van rechtstreekse kabels introduceert geen netwerkknelpunt voor TP4-inferentie. Via een switch voert NCCL de grote prefill-all-reduces al uit als een ring waarin elke Spark alleen naar zijn buur verstuurt; de fysieke ring geeft elk van die stappen een rechtstreekse kabel met dezelfde snelheid, en de kleine decodeoverdrachten bereiken de volgende Spark via één kabel. De tellers bevestigen het: op beide topologieën evenveel prefillverkeer per prompttoken en dezelfde transmissietijd. Met DeepSeek-V4.1-Flash op vLLM en GLM-5.3-Flash op SGLang verschilden de tijden tot het eerste token en de decodesnelheden enkele procenten, in beide richtingen. Die verschillen zijn meetvariatie, geen prijs van de ring. Beide engines draaiden met de NCCL-versie uit hun image; er is geen image opnieuw gebouwd en geen NCCL gepatcht.

Voor tensorparallelle inferentie op vier DGX Sparks, ook in de DGX Spark HPC Developer Kit van NVIDIA, is een switch dus overbodig.

---

## Bijlage A: Vergelijking met andere oplossingen zonder switch

Al voordat NVIDIA de ring in zijn handleiding beschreef, draaiden diverse communityprojecten vier DGX Sparks zonder switch. Ze moesten allemaal de twee problemen uit secties 2.3 en 3.4 oplossen. NCCL mag geen verbinding met de tegenoverliggende Spark proberen te openen en moet voor elke buur het RDMA-apparaat kiezen dat op de juiste kabel uitkomt. De projecten verschillen in hun aanpak en in de mate waarin ze de kabelsnelheid benutten.

- **[alexellis/switchless-nccl](https://github.com/alexellis/switchless-nccl)** past NCCL 2.30.7 aan en bouwt de volledige bibliotheek opnieuw voor de GB10. De inferentiecontainer laadt deze in plaats van de meegeleverde versie (`LD_PRELOAD`, `VLLM_NCCL_SO_PATH`). De patches slaan bij de start de verbindingsstap voor de boom en PAT over (`NCCL_SWITCHLESS_RING_ONLY`), laten elk RDMA-apparaat zijn adres bekendmaken zodat NCCL de juiste kabel naar elke buur kiest, en weigeren te starten met samengevoegde netwerkapparaten. **De eerste versie gebruikt één RDMA-apparaat per poort, dus één PCIe-helft per kabel.** De all-reduce haalde ongeveer 111 Gb/s, circa de helft van de 196 Gb/s met beide helften (sectie 2.1). Het bijbehorende project [alexellis/glm-5.3-flash-4x-dgx-spark-switchless](https://github.com/alexellis/glm-5.3-flash-4x-dgx-spark-switchless) draait GLM-5.3-Flash met vLLM en TP4 op zo’n ring.
- **[ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10](https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10)** breidt de patch uit naar alle vier de RDMA-apparaten, met elke PCIe-helft op een eigen subnet. Bij een all-reduce van 1 GiB steeg de gemeten snelheid van 111.6 naar 193.1 Gb/s. De prefillsnelheid bij vLLM met TP4 nam met 26–34% toe. Dat laat zien wat het gebruik van een halve kabel kost bij een workload waarin prefill zwaar weegt. Ook deze versie laadt een aangepaste NCCL-bibliotheek vooraf. De auteurs melden dat overdrachten naar de tegenoverliggende Spark en all-to-all-verkeer nog steeds mislukken.
- De patch die de boomverbinding bij de start overslaat, komt uit **SparkRing**, dat ook een eigen transportlaag heeft, en uit het eerdere project **nccl-spark-switchless**.
- **[dgx-spark-networking](https://forums.developer.nvidia.com/t/385049)** levert eigen RoCE-collectieven voor gebruik zonder switch en NCCL-profielen voor inferentie op meerdere Sparks, op basis van een aangepaste NCCL 2.30.7. Volgens de auteur kan een lange prefill de uitvoerstroom van verzoeken die al tokens genereren tijdelijk onderbreken.
- **[eugr/spark-vllm-docker](https://github.com/eugr/spark-vllm-docker)** heeft een ringmodus met de ongewijzigde NCCL-bibliotheek. Deze gebruikt subnetbewuste routering, afzonderlijke netwerkapparaten, het afgedwongen ringalgoritme en alle vier de RDMA-apparaten. Het script `setup-cluster.sh --topology ring` stelt de acht subnetten in. Ook NVIDIA gebruikt dit script voor de handmatige ringinstallatie. Onze werkwijze bouwt hierop voort.

| | switchless-nccl, eerste versie | ondigo-fork | Deze paper |
|---|---|---|---|
| RDMA-apparaten per Spark | 2 (één PCIe-helft per kabel) | 4 | 4 |
| Netwerksnelheid per kabel | **Ongeveer de helft** (~111 Gb/s bij all-reduce) | Volledig (~193 Gb/s bij all-reduce) | **Volledig** (~196 Gb/s per richting) |
| NCCL | Gepatcht, opnieuw gebouwd en vooraf geladen | Gepatcht, opnieuw gebouwd en vooraf geladen | **Meegeleverd in het image (2.30.7)** |
| Wijzigingen aan het image | Vooraf laden bij elk image en elke update | Vooraf laden bij elk image en elke update | **Geen**, alleen omgevingsvariabelen in de startconfiguratie |
| Boomverbinding vermijden | Patch slaat deze bij de start over | Patch slaat deze bij de start over | Uitgestelde verbindingen in NCCL en afgedwongen ring (sectie 8.5) |
| Geteste engines | vLLM | vLLM | **vLLM en SGLang** |
| Vergelijking met switch | Nee | Nee | **Ja** |

Net als de aangepaste fork benut onze aanpak de volledige kabelsnelheid. U kunt de bestaande images gebruiken zonder NCCL te patchen, opnieuw te bouwen of vooraf te laden. Ook bij een image-update is geen extra stap nodig. Daarnaast hebben we de ring met twee engines vergeleken met een switch.

De communityprojecten gebruikten hun eigen meetinstrumenten en instellingen. Een rechtstreekse cijfervergelijking met onze resultaten ligt daarom niet voor de hand. Bij onze eigen all-reduce-controle op de ring (PyTorch, vier NCCL-kanalen) maten we met de instellingen uit sectie 8 bij 64 MiB–1 GiB een busbandbreedte van 145–150 Gb/s.

---

## Bijlage B: Reproduceerbaarheid

| Onderdeel | Waarde |
|---|---|
| Testprogramma, P1–P4 | de voorganger van [netinfermon](https://github.com/openzeka/netinfermon), met het linksnelheidsplan van netinfermon: verstuurt streamingverzoeken, registreert het tijdstip van elk token vanaf het eerste en leest de RDMA-tellers op dezelfde klok uit |
| Testprogramma, korte prompts | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Model 1 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` |
| Engine 1 | vLLM 0.28.1rc1, NCCL 2.30.7; `--tensor-parallel-size 4`, `--max-num-batched-tokens 8192`, `--max-num-seqs 8`, `--max-model-len 300000`, `--block-size 128`, `--gpu-memory-utilization 0.80`; speculative decoding: DSpark, 5 tokens |
| Model 2 | `zai-org/GLM-5.3-Flash` (FP8), draftmodel `incoai/GLM-5.3-Flash-DFlash2` |
| Engine 2 | SGLang 0.5.22.dev7 met pull request #36708, NCCL 2.30.7 geïnstalleerd met PyTorch; `--tp-size 4`, `--max-running-requests 8`, `--context-length 262144`, `--kv-cache-dtype fp8_e4m3`, `--mem-fraction-static 0.8`, `--attention-backend triton`; speculative decoding: `--speculative-algorithm DFLASH`, blokgrootte 8 |
| Ringinstallatie | [eugr/spark-vllm-docker](https://github.com/eugr/spark-vllm-docker) `setup-cluster.sh --topology ring`, commit `e8969e2`; MTU 9000 |
| NCCL op de ring | Secties 8.1–8.3 |
| NCCL via de switch | Twee RDMA-apparaten op poort 1, RoCE v2 |
| Testplan | P1–P4 volgens sectie 4.3: één opwarmronde en drie meetrondes, vaste vragen en seed, geschudde vultekst, 1,024 uitvoertokens. Korte vragen: 68–86 invoertokens met unieke prefixtags, 128 uitvoertokens, tien rondes bij telkens 1, 2, 4 en 8 gelijktijdige verzoeken |
| Prefix-cache | nieuw gestart model per model en topologie; lange prompts met achtergrondnotities in een nieuwe willekeurige volgorde per verzoek; korte prompts met een unieke tag vooraan; opwarmrondes tellen niet mee (sectie 4.5) |
| Voorcontrole | BF16-matrixvermenigvuldiging ≥ 80 TFLOPS op elke Spark, swapgeheugen leeggemaakt, nieuwe modelinstantie |

---

## Begrippenlijst

- **All-reduce:** Collectieve bewerking waarbij de bijdragen van alle apparaten worden opgeteld en elk apparaat de volledige som ontvangt.
- **Bandbreedtegebonden / latentiegebonden:** Bij een grote overdracht bepaalt vooral de beschikbare bandbreedte de duur. Bij een kleine overdracht wegen vaste vertragingen zwaarder.
- **Bootstrap:** Initiële handshake waarbij NCCL en de inferentie-engine verbindingsgegevens uitwisselen tussen de Sparks.
- **ConnectX-7:** De ingebouwde netwerkadapter van NVIDIA in de DGX Spark.
- **Decode:** Fase waarin het model het antwoord genereert, één voorwaartse doorgang per keer.
- **Direct-attach-kabel (DAC):** Koperen kabel met vaste connectoren die twee poorten rechtstreeks verbindt.
- **Expertparallellisme:** Verdeling van de experts van een Mixture-of-Experts-model over apparaten die via all-to-all-overdrachten tokens uitwisselen.
- **GID:** Adresvermelding die een RDMA-apparaat gebruikt voor RoCE. Elk ConnectX-7-apparaat heeft per IP-adres één RoCE v2-vermelding.
- **Uitgestelde verbinding (lazy connection):** NCCL opent de verbinding met een communicatiepartner pas zodra een bewerking die voor het eerst nodig heeft.
- **NCCL:** Communicatiebibliotheek van NVIDIA voor GPU’s, die de inferentie-engine onder meer gebruikt voor all-reduce.
- **Prefill:** Fase waarin het model de prompt verwerkt voordat het eerste uitvoertoken verschijnt.
- **RDMA:** Remote direct memory access. De netwerkadapter leest en schrijft rechtstreeks in het geheugen van de applicatie.
- **Ring-all-reduce:** All-reduce waarbij elk apparaat datasegmenten uitsluitend naar zijn opvolger in een ring stuurt. In totaal verstuurt elk apparaat 2 × (N − 1) / N maal zijn eigen datavolume.
- **RoCE v2:** RDMA over Converged Ethernet, versie 2. RDMA-pakketten worden ingekapseld in UDP/IP en via Ethernet verzonden.
- **Subnetbewuste routering:** NCCL bereikt een communicatiepartner via het lokale apparaat dat op hetzelfde subnet zit als het apparaat aan de andere kant.
- **Ring zonder switch:** Gesloten lus waarin elke Spark rechtstreeks op zijn twee buren is aangesloten.
- **Tensorparallellisme (TP):** Verdeling van de tensorbewerkingen van een model over meerdere apparaten die na elke stap hun deelresultaten combineren.
- **Boom-all-reduce:** All-reduce waarbij deelsommen via een boomstructuur naar de wortel gaan en het eindresultaat langs de boom terugloopt.
- **TTFT (time to first token):** Tijd tussen het verzenden van een verzoek en de ontvangst van het eerste token van het antwoord.

---

## Bronnen

**Hardware en handleidingen van NVIDIA:**

- NVIDIA DGX Spark — <https://www.nvidia.com/en-us/products/workstations/dgx-spark/>
- DGX Spark HPC Developer Kit (aankondiging op SC26) — <https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/>
- Connect Multiple DGX Sparks: overzicht — <https://build.nvidia.com/spark/connect-multiple-sparks/overview>
- Connect Multiple DGX Sparks: bekabeling — <https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices>
- NCCL handleiding voor DGX Spark — <https://build.nvidia.com/spark/nccl/overview>
- vLLM cluster handleiding voor DGX Spark — <https://build.nvidia.com/spark/vllm-cluster/overview>
- MikroTik CRS804 DDQ — <https://mikrotik.com/product/crs804_ddq>

**Modellen en software:**

- GLM-5.3-Flash — <https://huggingface.co/zai-org/GLM-5.3-Flash>
- vLLM — <https://github.com/vllm-project/vllm>
- SGLang — <https://github.com/sgl-project/sglang>
- NCCL — <https://github.com/NVIDIA/nccl>
- NCCL omgevingsvariabelen — <https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/env.html>
- spark-vllm-docker (installatiescript voor de ring) — <https://github.com/eugr/spark-vllm-docker>
- sparkrun — <https://github.com/spark-arena/sparkrun>
- perftest (`ib_write_bw`) — <https://github.com/linux-rdma/perftest>
- LLM Benchmark Tool — <https://github.com/openzeka/llm-benchmark>
- netinfermon (inferentiebenchmark met registratie van RDMA-verkeer) — <https://github.com/openzeka/netinfermon>

**Andere oplossingen zonder switch:**

- switchless-nccl — <https://github.com/alexellis/switchless-nccl>
- GLM-5.3-Flash op 4× DGX Spark zonder switch — <https://github.com/alexellis/glm-5.3-flash-4x-dgx-spark-switchless>
- SWITCHLESS-NCCL-RING-4-GB10 — <https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10>
- dgx-spark-networking (NVIDIA Developer Forum) — <https://forums.developer.nvidia.com/t/385049>

**All-reduce-algoritmen:**

- Massively Scale Your Deep Learning Training with NCCL 2.4 (dubbele binaire bomen) — <https://developer.nvidia.com/blog/massively-scale-deep-learning-training-nccl-2-4/>
- Understanding NCCL Tuning to Accelerate GPU-to-GPU Communication — <https://developer.nvidia.com/blog/understanding-nccl-tuning-to-accelerate-gpu-to-gpu-communication>
- Patarasuk & Yuan, Bandwidth Optimal All-reduce Algorithms for Clusters of Workstations — <https://www.cs.fsu.edu/~xyuan/paper/09jpdc.pdf>

**Verwante papers:**

- [Netwerklinksnelheid voor tensorparallelle inferentie op DGX Sparks (200G vs 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [Installatie van een DGX Spark-cluster met vier knooppunten]({{ '/papers/dgx-spark-4node-cluster-setup/' | relative_url }})
- [Installatiehandleiding voor de DGX Spark HPC Developer Kit]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }})
- [DeepSeek-V4.1-Flash op 4× DGX Spark]({{ '/papers/deepseek-v4.1-flash-4spark-deployment/' | relative_url }})

---

{% include company/block.html name="cta_logo" %}

**Samen uw DGX Spark-cluster ontwerpen?** Voor een cluster met of zonder switch dat past bij uw modellen en workloads: {% include company/block.html name="contact_cta" %}
