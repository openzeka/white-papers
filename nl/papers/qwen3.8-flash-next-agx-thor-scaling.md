---
title: Qwen3.8-Flash-Next NVFP4 opschalen op NVIDIA Jetson AGX Thor
parent: White Papers
nav_order: 25
lang: nl
page_id: qwen3.8-flash-next-agx-thor-scaling
date: 2026-12-21
card_tag: "LLM-schaling"
description: >-
  Schaalstudie van Qwen3.8-Flash-Next NVFP4 op NVIDIA Jetson AGX Thor: NEXTN
  (MTP-3) en DFlash2 op één apparaat vergeleken met 2×Thor TP=2, PLE in het
  GPU-geheugen en capaciteitsplanning tot 16 gelijktijdige gebruikers.
permalink: /papers/qwen3.8-flash-next-agx-thor-scaling/
last_modified_date: 2026-12-21
toc: true
---

# Qwen3.8-Flash-Next NVFP4 opschalen op NVIDIA Jetson AGX Thor

### Vergelijkende prestatiestudie: NEXTN op één apparaat, DFlash2 op één apparaat en 2×Thor TP=2

> **Publicatiedatum:** december 2026
> **Reikwijdte:** Vergelijkende prestatiestudie van Qwen3.8-Flash-Next NVFP4 op NVIDIA Jetson AGX Thor: NEXTN (MTP-3) op één apparaat, DFlash2 op één apparaat en 2×Thor TP=2.
> **Opmerking:** De hoofdcijfers komen uit een vaste benchmark met 128 invoer- en 128 uitvoertokens; de ad-hocwaarnemingen met lange uitvoer in bijlage C zijn niet rechtstreeks vergelijkbaar met de hoofdtabellen.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Testplatform: 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110, 128 GB unified memory), 4×25GbE directe verbinding · Model: Qwen3.8-Flash-Next-NVFP4 · Engine: SGLang 0.5.23 (`lmsysorg/sglang:latest`) · Rapportdatum: december 2026*

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Managementsamenvatting {#executive-summary}

Grote taalmodellen draaien in desktop- of edge-omgevingen in plaats van datacenterracks wordt steeds kritischer voor dataprivacy, lage infrastructuurkosten en lokale snelheid. Deze whitepaper onderzoekt hoe het **Qwen3.8-Flash-Next NVFP4**-model, met ~180B totaal (6B actieve) parameters, opschaalt op het compacte maar hoogwaardige **NVIDIA Jetson AGX Thor**-platform aan de hand van drie systematische opstellingen.

Alle opstellingen zijn gemeten met dezelfde benchmark van 128 invoer- en 128 uitvoertokens; A en B dekken de niveaus $c = 1, 2, 4, 8$, terwijl C daarnaast $c = 16$ dekt:

| Code | Opstelling | Belangrijkste verschil |
|---|---|---|
| **A** | Eén apparaat (Node 0), TP=1, **NEXTN (MTP-3)**, PLE-file-offloading | Uitgangsbasis (speculatieve decodering in de checkpoint) |
| **B** | Eén apparaat (Node 0), TP=1, **DFlash2**-draft, PLE-file-offloading | Enige verschil met A is de externe block-diffusion-drafter |
| **C** | **2×Thor TP=2**, DFlash2, **PLE in GPU**, MGBE-coalescing | Schaling over meerdere nodes + verwijderen van NVMe-offloading |

### Belangrijkste bevindingen {#key-findings}

1. **Speculatieve versnelling op één apparaat (A → B):** Overstappen op DFlash2 verhoogde de snelheid per gebruiker op één Thor bij elk gelijktijdigheidsniveau met **19–23%** en verlaagde de latentie tussen tokens (ITL) met **16–24%**. Bij $c=8$ sprong de gemiddelde tijd tot het eerste token (TTFT) echter van 680 ms naar **1302 ms** (p90: **2227 ms**).
2. **Winst van multi-node + PLE in GPU (B → C):** Twee Thors via 25GbE met TP=2 koppelen en de PLE-tabel van 47.7 GiB van NVMe naar het GPU-geheugen verplaatsen, verhoogde de totale uitvoer bij $c=8$ naar **120.5 → 162.3 tok/s (+34.7%)** en verwijderde de TTFT-piek in B volledig (**1302 → 569 ms**).
3. **Gebruikerservaring behouden bij dubbele gelijktijdigheid:** Studie C bereikt **219.2 tok/s** totale uitvoer bij $c=16$ en levert **14.13 tok/s** per gebruiker (66.5 ms ITL). Dit laat zien dat de gebruikerservaring van één apparaat bij $c=8$ (13.33 tok/s) bij dubbele gelijktijdigheid behouden blijft.
4. **Workloadafhankelijkheid:** DFlash2 biedt een duidelijk voordeel bij korte/standaardverzoeken en Engelstalige codegeneratie, terwijl de NEXTN in de checkpoint een hogere acceptatieverhouding en snelheid liet zien bij lange Turkse tekstgeneratie (zie bijlage C).

### Snelle beslisgids {#quick-decision-guide}

| Doelscenario | Aanbevolen opstelling | Gemeten prestaties |
|---|---|---|
| Eén gebruiker, laagste latentie | **C** (TP=2 + DFlash2) | $c=1$: 48.7 tok/s · 18.5 ms ITL |
| Interactief team (per gebruiker $\ge 20$ tok/s) | **C** ($c \approx 8$) | 21.1 tok/s · 44.0 ms ITL · 162.3 tok/s totaal |
| Maximale capaciteit (per gebruiker $\ge 14$ tok/s) | **C** ($c \approx 16$) | 14.1 tok/s · 66.5 ms ITL · 219.2 tok/s totaal |
| Lange Turkse tekstgeneratie | **NEXTN** of **DFlash2**, afhankelijk van de workload | Zie sectie 8 en bijlage C |

---

## 1. Inleiding: waarom Jetson AGX Thor en multi-node? {#introduction}

Nieuwere generaties sparse grote taalmodellen overschrijden honderd miljarden totale parameters, terwijl ze per token slechts enkele miljarden actieve parameters gebruiken en zo een sterke balans tussen kwaliteit en efficiëntie bieden. **Qwen3.8-Flash-Next** heeft een architectuur van een 125B-body + 51B PLE-tabel (Engram) + 4B MTP-head, met **6B actieve parameters**, 48 lagen (36 GDN + 12 QSA) en een context van 262,144 tokens. De NVFP4-gekwantiseerde checkpointgrootte is **135.2 GB**.

Een model van deze schaal draaien vereist traditioneel meerdere datacenter-GPU's, terwijl de **NVIDIA Jetson AGX Thor** deze grens naar desktop- en edge-omgevingen brengt met 128 GB unified LPDDR5X-geheugen en de SM110-architectuur in een compacte vormfactor. Het model van 135.2 GB past echter niet volledig in het geheugen van één Thor-node, dus de PLE-tabel moet naar NVMe-schijf worden geoffload. Twee Thor-nodes met een directe 25GbE-verbinding onder **Tensor Parallelism (TP=2)** combineren maakt het mogelijk zowel deze geheugenmuur te overwinnen als productieprestaties voor meerdere gebruikers te bereiken met een compacte cluster van twee nodes.

Deze studie zoekt op metingen gebaseerde antwoorden op drie technische vragen:

1. Wat is het prestatieverschil tussen **NEXTN (MTP-3)** in de checkpoint en het externe **DFlash2**-draftmodel op één Jetson AGX Thor? *(Studie A vs. B)*
2. Wat levert het op om de PLE-tabel met **TP=2** over twee Thors te verdelen in plaats van deze van NVMe te lezen, en om de 25GbE-netwerklatentie te optimaliseren? *(Studie B vs. C)*
3. Hoe schaalt de opstelling met twee nodes bij toenemende gelijktijdigheid ($c = 1 \dots 16$)? *(Studie C)*

**Buiten bereik:** Gedetailleerde netwerkhardware- en OS-afstemming (behandeld in een aparte installatiehandleiding voor het netwerk), uitgebreide modelkwaliteitsbenchmarks (MMLU enz.), langcontexttests en metingen van stroomverbruik / tokens per watt (tok/s/W) vallen buiten het bereik van deze studie.

---

## 2. Architectuuroverzicht en testomgeving {#architecture}

### 2.1 Systeemtopologie: één apparaat vs. 2×Thor TP=2 {#topology}

```text
[Study A & B: Single Device (TP=1)]             [Study C: 2×Thor Multi-Node (TP=2)]
┌────────────────────────────────┐            ┌──────────────────┐   4×25GbE (mgbe0_0)   ┌──────────────────┐
│  Node 0 (Jetson AGX Thor)      │            │  Node 0 (Rank 0) │ ◄═══════════════════► │  Node 1 (Rank 1) │
│  128 GB Unified Memory         │            │  API + TP Shard  │  RTT ~0.05 ms         │  TP Shard        │
│  ├─ Body Weights (~83 GB)      │            │  ├─ Body (1/2)   │  NCCL 5KB ~0.119 ms   │  ├─ Body (1/2)   │
│  ├─ Draft / MTP + KV Pool      │            │  ├─ PLE (~24 GB) │                       │  ├─ PLE (~24 GB) │
│  └─ PLE: NVMe File-Offload ◄───┼── NVMe I/O │  └─ KV (~1M tok) │                       │  └─ KV (~1M tok) │
│          (~47.7 GiB mmap)      │            └──────────────────┘                       └──────────────────┘
└────────────────────────────────┘            * PLE entirely in GPU memory, no NVMe I/O bottleneck.
```

### 2.2 Hardware- en softwarespecificaties {#hardware}

| Component | Specificatie |
|---|---|
| Apparaat | 2 × NVIDIA Jetson AGX Thor Developer Kit (Jetson T5000) |
| GPU-architectuur | NVIDIA Thor, **SM110** (Compute Capability 11.0) |
| Geheugen | 128 GB unified LPDDR5X, 256-bit, **273 GB/s** (~122 GiB bruikbaar door het OS) |
| Besturingssysteem | L4T R39.2.2, Ubuntu 24.04.5 |
| Interconnect | 4 × 25GbE-MGBE-poorten, directe kabel tussen de twee nodes |
| Noderollen | **Node 0 (Rank 0 + API)** en **Node 1 (Rank 1)**; TP-datapad `mgbe0_0` (`192.168.10.10` / `192.168.10.11`) |
| Container / engine | `lmsysorg/sglang:latest` (SGLang 0.5.23), `--runtime nvidia --gpus all --ipc host --network host --shm-size 16g` |

### 2.3 Algemene inferentie-instellingen {#inference-settings}

Kernparameters van SGLang die alle drie de studies gemeen hebben:

```bash
--quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass
--page-size 64 --chunked-prefill-size 4096 --context-length 262144
--mem-fraction-static 0.85
--reasoning-parser qwen3
-e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
```

* **NVFP4-backend:** Op SM110 selecteert SGLang automatisch de FlashInfer CUTLASS MoE-backend.
* **Veiligheidsmarge voor geheugen:** Omdat bij pogingen met `--mem-fraction-static 0.90` GPU-hangs op Thor werden waargenomen, is in alle tests **0.85** gebruikt.
* **Prefill-CUDA-graph:** In de TP=2-opstelling kan de prefill-graphcapturefase vastlopen bij `num_tokens=4096`, daarom wordt `--cuda-graph-backend-prefill disabled` gebruikt; decode-CUDA-graphs blijven actief.

### 2.4 PLE-tabel (Engram) en geheugenbudget {#memory-budget}

De PLE-tabel van het model is een sparse FP8-structuur van ~47.7 GiB (`ple_table_320001536x160_float8_e4m3fn_*.bin`).

* **Op één apparaat (studies A en B):** Body-gewichten (~83 GB) + PLE (~48 GB) overschrijden het 122 GiB bruikbare geheugen. De PLE draait daarom met bestandsgebaseerde offloading op NVMe (`--ple-offload-embedding --ple-offload-backend file`, `SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8`). Het oude sparse bestand moet bij elke start worden verwijderd (schrijven naar een vol bestand gaat met ~17 MB/s, terwijl schrijven naar een leeg bestand in de orde van GB/s ligt). In deze opstelling werd de KV-pool toegewezen als **201,536 tokens** in studie A en **357,824 tokens** in studie B (met de bf16 mamba-state).
* **Bij TP=2 (studie C):** PLE-rijen worden over de twee nodes verdeeld (~24 GB/rank) en volledig in het GPU-geheugen gehouden. De totale belasting inclusief PLE is ~75.2 GB/rank + ~0.7 GB draft. NVMe-I/O verdwijnt volledig, de opstarttijd daalt tot ongeveer de helft en de KV-pool blijft op **~1.0–1.08M tokens**. *(Opmerking: hoewel de KV-pool bij TP=2 met PLE-file-offloading tot ~4.4M tokens zou kunnen groeien, is de PLE in deze studie vanwege het latentievoordeel in het GPU-geheugen gehouden.)*

### 2.5 Componenten van speculatieve decodering {#speculative-decoding}

| Methode | Technische details |
|---|---|
| **NEXTN (MTP-3)** | Gebruikt de `mtp.*`-head in de checkpoint (bf16, 31 tensors); vereist geen extern model. Instellingen: `--speculative-num-steps 3 --speculative-eagle-topk 1 --speculative-num-draft-tokens 4`. |
| **DFlash2** | `incoai/Qwen3.8-Flash-Next-DFlash2` (1.21 GB / 603M parameters, Apache-2.0) is een block-diffusion-drafter. Het legt hyper-connection (hc)-gemiddelde verborgen toestanden (12,800 features) vast uit lagen `[5, 15, 25, 35, 45]` van het doelmodel. |

Om DFlash2 met SGLang 0.5.23 te laten werken, wordt een patch van 53 regels op `qwen4_exp.py` toegepast en read-only in de container gebind-mount (de volledige patch staat in **bijlage B**). De waarschuwing `block_size mismatch: 4 vs 8` in de startlog is onschadelijk (`set_block_size(4)` wordt automatisch toegepast).

### 2.6 Netwerkvereiste voor multi-node {#network-prerequisite}

De TP=2-prestatie hangt rechtstreeks af van de latentie van kleine berichten (all-reduce) over de 25GbE-verbinding. Het gemeten effect van de netwerkoptimalisaties op beide nodes (jumbo MTU 8966, threaded NAPI, IRQ-affiniteit, DMA-FQ, `jetson_clocks` en **MGBE interrupt-coalescing:** `rx-usecs 16`, `tx-usecs 32`, `rx-frames 0`, `tx-frames 0`) staat hieronder:

| Netwerkmetriek | Voor optimalisatie | Na optimalisatie |
|---|---:|---:|
| Ping-RTT (directe 25GbE) | ~0.84 ms | **~0.05 ms** |
| NCCL 5 KB all-reduce | 0.843 ms | **0.119 ms** |
| 4-poorts parallelle TCP (`iperf3`) | — | ~68–69 Gbps |

Tijdens TP=2 draait NCCL over TCP-sockets zonder RDMA (`NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1`, `GLOO_SOCKET_IFNAME=mgbe0_0`).

---

## 3. Benchmarkmethodologie {#methodology}

### 3.1 Meetopstelling {#measurement-setup}

| Parameter | Waarde |
|---|---|
| Invoer- / uitvoerlengte | ~128 invoertokens (124–133 gem.) / **128 uitvoertokens** (`force_output_length: true`) |
| Willekeurigheid / herhalingen | Seed = 0 · 1 opwarmronde + **10 meetronden** |
| Gelijktijdigheid ($c$) | A en B: $c \in \{1, 2, 4, 8\}$ · C: $c \in \{1, 2, 4, 8, 16\}$ |
| Foutpercentage | **0%** op alle niveaus (A: 150/150, B: 150/150, C: 310/310 geldige verzoeken) |

### 3.2 Metriekdefinities {#metric-definitions}

* **TTFT (ms):** Tijd tot het eerste token (gemiddelde en p90).
* **ITL (ms):** Latentie tussen opeenvolgende tokens (gemiddelde).
* **Latentie (s):** Totale responstijd per verzoek (gemiddelde).
* **TPS (token/s):** Gegenereerde tokens per seconde per verzoek (snelheid per gebruiker).
* **Decode-TPS (token/s):** Pure generatiesnelheid na het eerste token.
* **Totale TPS:** Direct berekend uit ruwe verzoeklogs (`requests.csv`) op basis van een wall-clock-span: $\text{Totale TPS} = \frac{\sum \text{output\_tokens}}{t_{\text{last}} - t_{\text{first}}}$. De benaderende formule $\text{TPS} \times c$ is niet gebruikt.
* **Totale RPS:** Voltooide verzoeken per seconde op dezelfde wall-clockbasis: $\text{Totale RPS} = \frac{\text{aantal verzoeken}}{t_{\text{last}} - t_{\text{first}}}$.

### 3.3 Experimentontwerp en causaliteit {#experimental-design}

* **A → B (geïsoleerde vergelijking):** Zelfde apparaat, dezelfde PLE-file-offloading, dezelfde `max-running-requests=8`; de enige variabele is de speculatieve methode (NEXTN → DFlash2).
* **B → C (pakketwinst):** Bevat tegelijk TP=2, het verplaatsen van PLE naar de GPU, MGBE-coalescing en `max-running-requests` 8 → 24. Het verschil B → C moet daarom worden geïnterpreteerd als de totale winst van het **schaalpakket**, niet van één component.
* **Basisverificatiecontroles:** In alle drie de opstellingen zijn Turkse chat, wiskunde (`18×22=396`), de scheiding van `reasoning_content` en de stabiliteit van de uitvoer met zowel de aanbevolen sampling (`temperature=0.7, top_p=0.8, presence_penalty=1.5`) als greedy (`temperature=0`) instellingen geverifieerd.

---

## 4. Studie A — Eén apparaat, NEXTN (MTP-3) {#study-a}

**Samenvatting opstelling:** Op Node 0 werd het model `RadixArk/Qwen3.8-Flash-Next-NVFP4` gedraaid met PLE-file-offloading op NVMe, `--speculative-algorithm NEXTN` (MTP-3) en `--max-running-requests 8 --max-mamba-cache-size 40` (volledige opdracht in bijlage A.1).

**Opstartwaarnemingen:** Laden van gewichten ~447 s, totale tijd tot gereed ~13–16 min; KV-pool **201,536 tokens**; geheugengebruik tijdens de service 110–112 GiB / 122 GiB.

| $c$ | TPS (per gebruiker) | Decode-TPS | ITL gem. | TTFT gem. | TTFT p90 | Latentie gem. | Totale TPS | Totale RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 35.58 | 38.48 | 26.18 ms | 288.6 ms | 308.8 ms | 3.62 s | 35.4 | 0.28 |
| 2 | 27.13 | 29.69 | 34.14 ms | 425.8 ms | 533.7 ms | 4.77 s | 53.1 | 0.42 |
| 4 | 18.95 | 20.36 | 49.77 ms | 511.3 ms | 590.1 ms | 6.84 s | 73.7 | 0.58 |
| 8 | 13.33 | 14.27 | 71.53 ms | 680.5 ms | 839.6 ms | 9.77 s | 102.1 | 0.80 |

---

## 5. Studie B — Eén apparaat, DFlash2 {#study-b}

**Samenvatting opstelling (verschillen met A):** De `qwen4_exp.py`-patch werd in de container gemount; de NEXTN-flags werden verwijderd en het draftmodel `incoai/Qwen3.8-Flash-Next-DFlash2` werd ingeschakeld (`--linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16 --speculative-algorithm DFLASH --speculative-num-draft-tokens 4`). PLE-file-offloading en gelijktijdigheidslimieten bleven gelijk aan A (volledige opdracht in bijlage A.2).

**Opstartwaarnemingen:** Totale opstarttijd ~14 min; `DFlash2DraftModel` laadde 1.17 GB; dankzij de bf16 mamba-state steeg de KV-pool naar **357,824 tokens**.

| $c$ | TPS (per gebruiker) | Decode-TPS | ITL gem. | TTFT gem. | TTFT p90 | Latentie gem. | Totale TPS | Totale RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 42.45 | 46.01 | 21.89 ms | 252.3 ms | 275.8 ms | 3.04 s | 42.2 | 0.33 |
| 2 | 33.29 | 36.40 | 27.74 ms | 349.5 ms | 363.5 ms | 3.88 s | 65.0 | 0.51 |
| 4 | 22.86 | 24.89 | 40.65 ms | 487.0 ms | 584.3 ms | 5.66 s | 88.7 | 0.69 |
| 8 | 16.02 | 18.75 | 54.61 ms | **1302.3 ms** | **2226.8 ms** | 8.24 s | 120.5 | 0.94 |

**Waarneming:** Bij $c=8$ springt de gemiddelde TTFT naar 1302 ms (p90: 2227 ms). Dit gedrag kan wijzen op resourceconcurrentie tussen het DFlash2-draftmodel en prefill op één apparaat, en op I/O-druk van PLE-NVMe-file-offloading; de exacte oorzaak is echter niet met afzonderlijke experimenten geïsoleerd.

---

## 6. Studie C — 2×Thor TP=2 + DFlash2 + PLE in GPU {#study-c}

**Samenvatting opstelling:** Twee Thor-nodes werden via 25GbE gekoppeld met `--tp-size 2 --nnodes 2`. De PLE-file-offloading-flags werden verwijderd en de PLE-tabel werd over beide GPU's verdeeld. Voor hoge gelijktijdigheid werden `--max-running-requests 24 --max-mamba-cache-size 96 --mamba-radix-cache-strategy extra_buffer_lazy` en `--cuda-graph-backend-prefill disabled` toegevoegd (volledige opdracht in bijlage A.3).

**Opstartwaarnemingen:** Nu de NVMe-PLE-belasting wegviel, bereikte de service in ~390 s (≈6.5 min) de status `health=200`. De KV-pool werd toegewezen als **~1.0–1.08M tokens**.

| $c$ | TPS (per gebruiker) | Decode-TPS | ITL gem. | TTFT gem. | TTFT p90 | Latentie gem. | Totale TPS | Totale RPS |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 48.69 | 54.05 | 18.54 ms | 274.9 ms | 300.3 ms | 2.63 s | 48.6 | 0.38 |
| 2 | 37.05 | 40.84 | 24.75 ms | 340.1 ms | 358.3 ms | 3.49 s | 71.5 | 0.56 |
| 4 | 28.35 | 31.43 | 32.23 ms | 477.7 ms | 552.3 ms | 4.57 s | 110.8 | 0.87 |
| 8 | 21.07 | 23.18 | 44.01 ms | 568.6 ms | 820.1 ms | 6.16 s | 162.3 | 1.27 |
| 16 | 14.13 | 15.38 | 66.54 ms | 740.4 ms | 958.1 ms | 9.20 s | 219.2 | 1.71 |

---

## 7. Vergelijkende resultaten en schaalanalyse {#comparison}

### 7.1 Visuele vergelijking {#visual-comparison}

**TPS — gelijktijdigheid:** Het linkerpaneel toont de uitvoersnelheid per gebruiker en het rechterpaneel de totale doorvoer op basis van wall-clocktijd.

![TPS-vergelijking]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/comparison-charts/tps-vs-concurrency.png' | relative_url }})

**TTFT — gelijktijdigheid:** Lijnen tonen de gemiddelde TTFT en gearceerde gebieden het gemiddelde $\rightarrow$ p90-bereik.

![TTFT-vergelijking]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/comparison-charts/ttft-vs-concurrency.png' | relative_url }})

### 7.2 Overzichtstabel {#summary-table}

| $c$ | A: TP1 + NEXTN | B: TP1 + DFlash2 | C: TP2 + DFlash2 |
|---:|---|---|---|
| 1 | 35.58 · 26.18 · 289 · **35.4** | 42.45 · 21.89 · 252 · **42.2** | **48.69 · 18.54 · 275 · 48.6** |
| 2 | 27.13 · 34.14 · 426 · 53.1 | 33.29 · 27.74 · 350 · 65.0 | **37.05 · 24.75 · 340 · 71.5** |
| 4 | 18.95 · 49.77 · 511 · 73.7 | 22.86 · 40.65 · 487 · 88.7 | **28.35 · 32.23 · 478 · 110.8** |
| 8 | 13.33 · 71.53 · 681 · 102.1 | 16.02 · 54.61 · **1302** · 120.5 | **21.07 · 44.01 · 569 · 162.3** |
| 16 | — | — | 14.13 · 66.54 · 740 · **219.2** |

*(Celformaat: TPS per gebruiker (tok/s) · ITL gem. (ms) · TTFT gem. (ms) · totale uitvoer-TPS (tok/s).)*

### 7.3 Relatieve veranderingen {#relative-changes}

| Overgang | $c=1$ (TPS / ITL / TTFT / Totaal) | $c=4$ (TPS / ITL / TTFT / Totaal) | $c=8$ (TPS / ITL / TTFT / Totaal) |
|---|---|---|---|
| **A → B** *(DFlash2)* | +19.3% / −16.4% / −12.6% / +19.2% | +20.7% / −18.3% / −4.8% / +20.4% | +20.2% / −23.7% / **+91.4%** / +18.1% |
| **B → C** *(TP=2-pakket)* | +14.7% / −15.3% / +8.9% / +15.2% | +24.0% / −20.7% / −1.9% / +24.9% | +31.5% / −19.4% / **−56.3%** / +34.7% |
| **A → C** *(end-to-end)* | **+36.8%** / −29.2% / −4.7% / +37.4% | **+49.6%** / −35.2% / −6.6% / +50.3% | **+58.1%** / −38.5% / −16.4% / **+59.0%** |

### 7.4 Samenvatting capaciteitsplanning (studie C) {#capacity-planning}

| Gelijktijdigheid ($c$) | TPS per gebruiker | ITL gem. | TTFT gem. / p90 | Totale TPS | Geschikt gebruiksscenario |
|---:|---:|---:|---:|---:|---|
| 1 | 48.7 | 18.5 ms | 275 / 300 ms | 48.6 | Eén gebruiker, directe respons |
| 4 | 28.4 | 32.2 ms | 478 / 552 ms | 110.8 | Klein team, hoge vloeiendheid |
| 8 | 21.1 | 44.0 ms | 569 / 820 ms | 162.3 | SLA-doel van $\ge 20$ tok/s per gebruiker |
| 16 | 14.1 | 66.5 ms | 740 / 958 ms | 219.2 | Hoge dichtheid, maximale totale uitvoer |

---

## 8. Discussie en beperkingen {#discussion}

### 8.1 Technische interpretatie van de resultaten {#interpretation}

* **Speculatieve methode en taal-/taakafhankelijkheid:** In de standaardtest van 128/128 verhoogde DFlash2 de snelheid per gebruiker met ~20% met behulp van verborgen toestanden die uit 5 lagen werden vastgelegd. Ad-hoctests met lange uitvoer (bijlage C) laten echter zien dat deze winst workloadafhankelijk is: DFlash2 is zeer sterk in Engelstalige codegeneratie (~45.9 tok/s, 85% acceptatie), terwijl de NEXTN in de checkpoint een hogere snelheid gaf bij lange Turkse tekstgeneratie (25.5 vs. 17.0 tok/s). DFlash2 moet daarom niet zonder meer als superieur voor elke workload worden beschouwd.
* **Synergie van TP=2 en PLE in GPU:** Terwijl de PLE-tabel van 47.7 GiB op één apparaat van NVMe wordt gelezen, verhoogde het verplaatsen van PLE naar de GPU bij TP=2 en het verlagen van de NCCL all-reduce-latentie van 0.84 ms naar 0.12 ms met 25GbE MGBE-coalescing zowel de totale uitvoer met +34.7% als het herstellen van de TTFT-stabiliteit (1302 → 569 ms), vooral bij hoge gelijktijdigheid ($c=8$).
* **Wachtrijgedrag:** In studie C stijgt bij de overgang $c=8 \rightarrow 16$ de totale uitvoer met +35% terwijl de snelheid per gebruiker met 33% daalt; `max-running-requests=24` vormde in dit bereik geen knelpunt.

### 8.2 Beperkingen {#limitations}

1. **Synthetische en korte workload:** De hoofdvergelijking is uitgevoerd met vaste verzoeken van 128/128 tokens (`force_output_length=true`). Acceptatieverhoudingen en TTFT kunnen verschillen bij lange thinking-, meerronde-agentic- of langcontextworkloads.
2. **Multivariabele overgang B → C:** Omdat TP=2, PLE in GPU, coalescing en `max-running-requests=24` samen veranderden, kan de afzonderlijke bijdrage van elke component niet uit deze dataset worden geïsoleerd.
3. **TTFT-piek van B bij $c=8$:** Observationeel; er is geen herhaalbaarheidstest uitgevoerd.
4. **Eén seed en 10 ronden:** Hoewel de staartverdeling met p90 wordt gerapporteerd, zouden langere belastingstests de variantie verduidelijken.
5. **Vergelijking met data-parallelisme (2× replica op één apparaat):** Twee onafhankelijke DFlash2-servers op één apparaat achter een router (DP=2) zijn in deze studie niet gemeten. Met een ruwe projectie zou dit bij $c=16$ in totaal rond ~240 tok/s kunnen liggen; de latentie voor één gebruiker zou echter onder die van C blijven (48.7 tok/s).
6. **Stroomverbruik:** Metingen van tokens per watt (tok/s/W) en vermogensprofielen zijn in deze fase niet uitgevoerd.

---

## 9. Conclusie, architectuuradviezen en roadmap {#conclusion}

Deze studie laat zien dat twee compacte **NVIDIA Jetson AGX Thor**-nodes die met een directe 25GbE-verbinding worden gekoppeld, een NVFP4-model van ~180B parameters kunnen draaien op een niveau dat in productie bruikbaar is.

* **Productieaanbeveling (algemeen en voor meerdere gebruikers):** **Studie C (2×Thor TP=2 + DFlash2 + PLE in GPU)** is de sterkste opstelling en biedt zowel de hoogste snelheid voor één gebruiker en de laagste ITL (48.7 tok/s, 18.5 ms) als 219 tok/s totale capaciteit bij 16 gelijktijdige gebruikers met stabiele TTFT.
* **Workloads gedomineerd door lange Turkse tekst:** Omdat de acceptatieverhouding van DFlash2 bij lange Turkse tekst daalt, wordt aanbevolen om voor productieomgevingen met dit profiel een combinatie van **TP=2 + NEXTN (MTP-3)** te overwegen.
* **Volgende onderzoeksstappen:**
  1. De bijdragen van componenten isoleren met target-only (DFlash uitgeschakeld) en NEXTN-runs op TP=2,
  2. Het capaciteitsplafond in studie C meten bij $c=24$ en $c=32$,
  3. Twee onafhankelijke replica's op één apparaat (DP=2 + router) met dezelfde benchmark vergelijken met TP=2,
  4. Langcontext- (32K–128K) en tokens-per-watt- (tok/s/W) efficiëntietests toevoegen.

---

## Bijlage A — Startopdrachten en configuratieverschillen {#appendix-a}

De volgende opdrachten gaan uit van deze omgevingsvariabelen voor lokale mappen:
`MODEL_DIR` (modelmap), `DFLASH_DIR` (DFlash2-map), `HF_CACHE` (Hugging Face-cache), `PLE_DIR` (NVMe PLE-map), `PATCH_FILE` (pad naar de gepatchte `qwen4_exp.py`).

### A.1 Studie A — Eén apparaat NEXTN (MTP-3) {#appendix-a1}

```bash
# On Node 0
sudo docker rm -f q38next 2>/dev/null || true
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
mkdir -p "$PLE_DIR" && rm -f "$PLE_DIR"/ple_table_*.bin

sudo docker run -d --name q38next \
  --runtime nvidia --gpus all --ipc host --network host --shm-size 16g \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8 \
  -v "$HF_CACHE":/root/.cache/huggingface \
  -v "$PLE_DIR":/ple \
  lmsysorg/sglang:latest \
  sglang serve \
    --model-path RadixArk/Qwen3.8-Flash-Next-NVFP4 \
    --tp 1 \
    --quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass \
    --page-size 64 --chunked-prefill-size 4096 --context-length 262144 \
    --speculative-algorithm NEXTN \
    --speculative-num-steps 3 --speculative-eagle-topk 1 --speculative-num-draft-tokens 4 \
    --max-running-requests 8 --max-mamba-cache-size 40 \
    --reasoning-parser qwen3 \
    --ple-offload-embedding --ple-offload-backend file --ple-offload-dir /ple \
    --mem-fraction-static 0.85 \
    --host 0.0.0.0 --port 8000
```

### A.2 Studie B — Eén apparaat DFlash2 {#appendix-a2}

Verschillen ten opzichte van studie A:

```bash
# Additional bind-mount (patched qwen4_exp.py):
  -v "$PATCH_FILE":/sgl-workspace/sglang/python/sglang/srt/models/qwen4_exp.py:ro \

# Instead of the NEXTN flags:
    --linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16 \
    --speculative-algorithm DFLASH \
    --speculative-draft-model-path incoai/Qwen3.8-Flash-Next-DFlash2 \
    --speculative-draft-model-quantization unquant \
    --speculative-num-draft-tokens 4 \
```

### A.3 Studie C — 2×Thor TP=2 + DFlash2 + PLE in GPU {#appendix-a3}

```bash
ENVS=" -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e NCCL_IB_DISABLE=1 -e NCCL_SOCKET_IFNAME=mgbe0_0 -e NCCL_P2P_DISABLE=1 \
  -e NCCL_DEBUG=WARN -e GLOO_SOCKET_IFNAME=mgbe0_0"

FLAGS=" --model-path /models/qwen38-next \
  --served-model-name RadixArk/Qwen3.8-Flash-Next-NVFP4-DFlash2-TP2 \
  --tp-size 2 --nnodes 2 --dist-init-addr 192.168.10.10:20000 \
  --quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass \
  --page-size 64 --chunked-prefill-size 4096 --context-length 262144 \
  --linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16 \
  --speculative-algorithm DFLASH \
  --speculative-draft-model-path /models/qwen38-dflash2 \
  --speculative-draft-model-quantization unquant \
  --speculative-num-draft-tokens 4 \
  --max-running-requests 24 --max-mamba-cache-size 96 \
  --mamba-radix-cache-strategy extra_buffer_lazy \
  --reasoning-parser qwen3 --mem-fraction-static 0.85 \
  --cuda-graph-backend-prefill disabled --host 0.0.0.0 --port 8000"

MOUNTS=" -v $MODEL_DIR:/models/qwen38-next:ro \
  -v $DFLASH_DIR:/models/qwen38-dflash2:ro \
  -v $PATCH_FILE:/sgl-workspace/sglang/python/sglang/srt/models/qwen4_exp.py:ro"

DOCKER="docker run -d --name q38next --runtime nvidia --gpus all --ipc host --network host \
  --shm-size 16g --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined"

# Node 0 (Rank 0 / API) — mount HF_CACHE if the model uses a symlink:
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
sudo $DOCKER $ENVS $MOUNTS -v "$HF_CACHE":"$HF_CACHE":ro \
  lmsysorg/sglang:latest sglang serve $FLAGS --node-rank 0

# Node 1 (Rank 1):
sudo sh -c 'sync; echo 3 > /proc/sys/vm/drop_caches'
sudo $DOCKER $ENVS $MOUNTS \
  lmsysorg/sglang:latest sglang serve $FLAGS --node-rank 1
```

---

## Bijlage B — DFlash2-patch voor het vastleggen van verborgen toestanden (`qwen38-dflash2-capture.patch`) {#appendix-b}

De patch die op `python/sglang/srt/models/qwen4_exp.py` in SGLang 0.5.23 is toegepast, staat hieronder. *(Opmerking: de instructie `assert not shards_rows` in de patch is ook geldig bij TP=2, omdat op deze laaguitvoer geen rijverdeling wordt toegepast, waardoor `shards_rows` `False` blijft.)*

```diff
diff --git a/python/sglang/srt/models/qwen4_exp.py b/python/sglang/srt/models/qwen4_exp.py
index ab9fc38..695a41c 100644
--- a/python/sglang/srt/models/qwen4_exp.py
+++ b/python/sglang/srt/models/qwen4_exp.py
@@ -2106,6 +2106,14 @@ class Qwen4ExpModel(Qwen3_5ForCausalLM):
                 )
 
             normalized_input = norms.output
+            if i in getattr(self, "_dflash_completed_layer_ids", ()):
+                # DFlash2 was trained on completed, zero-based layer outputs,
+                # averaged over the four hyper-connection streams.
+                assert not shards_rows, "DFlash2 capture is validated for TP1/CP1"
+                assert hidden_states.shape[-1] == self.hc_count * self.hidden_size
+                aux_hidden_states.append(
+                    hidden_states.unflatten(-1, (self.hc_count, self.hidden_size)).mean(dim=-2)
+                )
 
         if breakable_ple:
             _breakable_commit_ple_batch(batch=ple_batch)
@@ -2135,6 +2143,8 @@ class Qwen4ExpModel(Qwen3_5ForCausalLM):
                 if capture is not None and capture.need_capture()
                 else None
             )
+        if getattr(self, "_dflash_completed_layer_ids", ()):
+            return hidden_states, aux_hidden_states
         if not forward_batch.forward_mode.is_idle():
             return hidden_states, hc_hidden_states
 
@@ -2179,6 +2189,8 @@ class Qwen4ExpVLModel(Qwen4ExpModel):
         )
         if isinstance(model_output, PPProxyTensors):
             return model_output
+        if getattr(self, "_dflash_completed_layer_ids", ()):
+            return model_output
         if isinstance(model_output, tuple):
             hidden_states, self.last_hc_hidden_states = model_output
             return hidden_states
@@ -2216,6 +2228,15 @@ class Qwen4ExpForConditionalGeneration(Qwen3VLForConditionalGeneration):
             self.visual.deepstack_visual_indexes if self.visual is not None else []
         )
 
+    def set_dflash_layers_to_capture(self, layer_ids):
+        assert self.pp_group.is_last_rank
+        assert list(layer_ids) == [5, 15, 25, 35, 45], layer_ids
+        self.capture_aux_hidden_states = True
+        self.model._dflash_completed_layer_ids = tuple(layer_ids)
+        for layer in self.model.layers:
+            layer._is_layer_to_capture = False
+        print("Q38_DFLASH_CAPTURE completed_layers=[5,15,25,35,45] hc_mean=True features=12800", flush=True)
+
     def get_embed_and_head(self):
         embed = self.model.embed_tokens.weight if self.pp_group.is_first_rank else None
         head = self.lm_head.weight if self.pp_group.is_last_rank else None
```

---

## Bijlage C — Workloadafhankelijkheid: ad-hocwaarnemingen bij lange uitvoer {#appendix-c}

De onderstaande metingen zijn uitgevoerd met prompt- en uitvoerlengtes die afwijken van de hoofdbenchmark van 128/128 (136–400 tokens); ze **moeten niet rechtstreeks met de hoofdtabellen worden vergeleken** en dienen alleen als referentie om te tonen hoe de speculatieve acceptatieverhouding varieert met taal en taaktype.

### Eén apparaat: NEXTN vs. DFlash2 {#appendix-c-single}

| Workload | NEXTN (MTP-3) | DFlash2 |
|---|---|---|
| Lange Turkse tekst (400 tokens) | **2.9 accept / 25.5 tok/s** | 1.38 accept / 17.0 tok/s |
| Engelse code (250 tokens) | niet gemeten (~28 verwacht) | **3.55 (85%) / 45.9 tok/s** |
| Wiskunde met thinking ingeschakeld (136 tokens) | — | 2.62 accept / ~35 tok/s |

### 2×Thor TP=2 + PLE in GPU + DFlash2 (waarnemingen bij lange uitvoer) {#appendix-c-tp2}

| Scenario | Gemeten snelheid |
|---|---:|
| $c=1$ lange Turkse tekst (400 tokens) | 25.11 tok/s |
| $c=1$ Engelse code | 57.61 tok/s |
| $c=1$ Turkse wiskunde (thinking) | 45.51 tok/s |
| $c=4$ / $c=8$ / $c=16$ totaal (gemengd lang) | 67.13 / 106.49 / 145.57 tok/s |

---

## Bijlage D — Woordenlijst van flags en omgevingsvariabelen {#appendix-d}

| Parameter / variabele | Omschrijving |
|---|---|
| `--tp-size 2 --nnodes 2 --node-rank 0\|1` | Tensorparallelisme over 2 nodes; 25GbE-bootstrap via `dist-init-addr` |
| `--quantization modelopt_fp4 --fp4-gemm-backend flashinfer_cutlass` | NVFP4-gewichten en de SM110-compatibele FlashInfer CUTLASS MoE-backend |
| `--page-size 64 --chunked-prefill-size 4096 --context-length 262144` | QSA-paginaformaat, prefill-chunkgrootte en context van 256K |
| `--speculative-algorithm NEXTN` / `DFLASH` | MTP-3 in de checkpoint of externe DFlash2-speculatieve decodering |
| `--linear-attn-verify-backend triton --mamba-ssm-dtype bfloat16` | GDN-lineaire aandacht en bf16 mamba-state tijdens DFlash2-verificatie |
| `--ple-offload-embedding --ple-offload-backend file --ple-offload-dir /ple` | Offloadt de PLE-/Engram-tabel op één apparaat naar NVMe |
| `SGLANG_QWEN4_PLE_FILE_RSS_BUDGET_GB=8` | Host-RSS-budget voor PLE-file-offloading (8 GiB) |
| `--max-running-requests 8` / `24` | Bovengrens voor gelijktijdige verzoeken |
| `--max-mamba-cache-size 40` / `96` | Capaciteit van de GDN-/mamba-cache |
| `--mamba-radix-cache-strategy extra_buffer_lazy` | Mamba-/radix-cachestrategie voor hoge gelijktijdigheid |
| `--mem-fraction-static 0.85` | Statische GPU-geheugenfractie (bij 0.90 werden hangs op Thor waargenomen) |
| `--reasoning-parser qwen3` | Scheidt thinking-uitvoer in het veld `reasoning_content` |
| `--cuda-graph-backend-prefill disabled` | Voorkomt vastlopen van prefill-graphcapture; decode-graphs blijven ingeschakeld |
| `NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1` | NCCL-communicatie via een 25GbE-TCP-socket zonder RDMA |
| `GLOO_SOCKET_IFNAME=mgbe0_0` | Stuurt het Gloo-controleplan via dezelfde 25GbE-interface |
| `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` | Vermindert geheugenfragmentatie |

---

## Bronnen {#references}

* Modelkaart: `RadixArk/Qwen3.8-Flash-Next-NVFP4`
* Draftmodel: `incoai/Qwen3.8-Flash-Next-DFlash2`
* SGLang Qwen3.8-Flash-Next Cookbook: `docs.sglang.io/cookbook/autoregressive/Qwen/Qwen3.8-Flash-Next`
* Script voor grafiekproductie: `whitepaper-assets/make_charts.edited.py`
