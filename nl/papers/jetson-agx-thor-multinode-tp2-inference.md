---
title: Multi-node LLM-inferentie op Jetson AGX Thor
parent: White Papers
nav_order: 26
lang: nl
page_id: jetson-agx-thor-multinode-tp2-inference
date: 2026-12-24
card_tag: "LLM-deployment"
description: >-
  DeepSeek-V4-Flash-Vision-Exp en GLM-5.3-Flash draaien met
  tensorparallellisme (TP=2) op twee Jetson AGX Thor-modules via 4×25GbE
  zonder RDMA: installatie, SM110-patchstack, gemeten prestaties en
  capaciteitsgrenzen.
permalink: /papers/jetson-agx-thor-multinode-tp2-inference/
last_modified_date: 2026-12-25
toc: true
---

# Multi-node LLM-inferentie op Jetson AGX Thor

### DeepSeek-V4-Flash-Vision-Exp en GLM-5.3-Flash met TP=2 op 2× AGX Thor — praktische installatie en prestatie-whitepaper zonder RDMA

> **Publicatiedatum:** december 2026
> **Platform:** 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110), 4×25GbE directe verbinding
> **Gerelateerde studies:** [4×25GbE-netwerk en NCCL-latentie-optimalisatie op Jetson AGX Thor]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }}) · [Qwen3.8-Flash-Next NVFP4 opschalen op NVIDIA Jetson AGX Thor]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/' | relative_url }})

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Versie: 2.1 · Testplatform: 2 × NVIDIA Jetson AGX Thor Developer Kit (SM110), 4×25GbE directe verbinding · Rapportdatum: december 2026*

---

{:.no_toc}
## Inhoudsopgave {#contents}

* TOC
{:toc}

---

> **Managementsamenvatting:** In de eerdere netwerkoptimalisatiestudie had MGBE interrupt-coalescing de latentie van kleine berichten op de 4×25GbE-verbinding tussen twee Jetson AGX Thor-modules verlaagd van ~0,84 ms naar ~0,12 ms (NCCL 5 KB all-reduce); omdat Thor geen RDMA heeft, bleef de vraag echter open of Tensor Parallelism (TP=2) in de praktijk rendabel zou zijn. Deze studie beantwoordt die vraag: twee grote MoE-modellen die niet op één Thor passen — **DeepSeek-V4-Flash-Vision-Exp** (156,3 GiB) en **GLM-5.3-Flash** (164,6 GiB / 176,71 GB) — werden op twee Thors met **pure TP=2** als vLLM-inferentie-engine uitgerold en via een OpenAI-compatibele API gemeten.
>
> **Belangrijkste bevindingen:**
> - **TP=2 werkt en kan dienen zonder RDMA:** In de OpenAI API-benchmark bereikte DeepSeek-V4 **28,75 tok/s** per gebruiker bij C1 en **89,92 tok/s** totaal bij C8; GLM-5.3-Flash bereikte **26,62 tok/s** bij C1 en **63,30 tok/s** totaal bij C8 (in de laboratoriummeting met vaste Turkse prompt bereikte GLM-5.3-Flash **29,1–29,9 tok/s** bij C1 en **150,8–159,9 tok/s** totaal bij C8).
> - **Niet bandbreedte maar latentie is bepalend op het netwerk:** Live TP=2-verkeer gebruikt bij vier gelijktijdige verzoeken slechts **~0,6 Gbps** (~2,4% van een 25 Gbps-link). De belangrijkste bijdrage van 4×25GbE aan TP is de latentie van kleine berichten, die door interrupt-coalescing tot ~0,12 ms is verlaagd.
> - **De echte technische drempel is SM110-softwareondersteuning en het geheugenbudget:** Geen van beide modellen draait op standaard vLLM/SGLang-images; DeepSeek vereist een community-runtime, terwijl GLM een lokale patchstack in drie groepen vereist. Van de 122,8 GiB bruikbaar geheugen per node worden 87,4 GiB (DeepSeek) en 102,1 GiB (GLM) toegewezen aan gewichten en KV-cache; de twee modellen kunnen niet tegelijk draaien.

### Samenvatting van de inferentieserver-metingen (OpenAI API; 128 uitvoertokens, 10 ronden + 1 opwarmronde, inactieve server) {#measurement-summary}

| Model | Configuratie | C1 per gebruiker (tok/s) | C1 totaal (tok/s) | C4 totaal (tok/s) | C8 totaal (tok/s) | C16 totaal (tok/s) |
|---|---|---:|---:|---:|---:|---:|
| **DeepSeek-V4-Flash-Vision-Exp** | TP=2 | **28,75** | 28,55 | 54,82 | **89,92** | — |
| **GLM-5.3-Flash** | TP=2 | **26,62** | 25,94 | 49,79 | **63,30** | — |
| Qwen3.8-Flash-Next (referentie) | TP=2 | **48,69** | 48,60 | 110,78 | 162,32 | **219,17** |

> *Opmerking:* Laboratoriummetingen van GLM-5.3-Flash onder andere omstandigheden (vaste Turkse prompt van 123 tokens, streaming) geven **29,1–29,9 tok/s** bij C1 en **150,8–159,9 tok/s** totaal bij C8. De verschillen in omstandigheden tussen de twee meetsets worden uitgelegd in §6.5 en §7.4.

---

## 1. Inleiding en reikwijdte {#introduction}

Toen de netwerkoptimalisatiestudie begon, bestond er nog geen gemeten referentie voor TP=2 over twee Jetson AGX Thor-modules via 4×25GbE zonder RDMA; in communitydiscussies werden door het ontbreken van RoCE/RDMA alleen Data Parallelism (DP) of Pipeline Parallelism (PP) als zinvol beschouwd. Met threaded NAPI, IRQ-affiniteit, DMA-FQ, jumbo frames en vooral **MGBE interrupt-coalescing (`rx-usecs 16 / tx-usecs 32`)** werd de latentie van 5 KB NCCL all-reduce echter verlaagd van **0,843 ms naar 0,119 ms** (~7× verbetering). De Qwen3.8-Flash-Next-schaalstudie toonde vervolgens aan dat één model onder deze netwerkinstellingen met 2×Thor TP=2 kan worden geserveerd. Deze whitepaper past die aanpak toe en breidt die uit naar twee grote MoE-modellen die niet op één Thor passen, en beantwoordt de vraag: **kunnen deze modellen met pure TP=2 op dit twee-node cluster worden geserveerd; hoe worden ze geïnstalleerd, hoe snel draaien ze en waar liggen de knelpunten?**

**Bijdragen:**
- **Twee werkende TP=2-configuraties:** DeepSeek-V4-Flash-Vision-Exp (tekst + visie, 1M-context) en GLM-5.3-Flash (tekst, tool calling, 128K-context).
- **End-to-end installatiehandleiding:** Modelplaatsing (lokale kopie en NFSv3), SM110-runtime/patchstack, startvolgorde, verificatie en probleemoplossing.
- **Gestandaardiseerde prestatiemeting:** C1–C16-schaalanalyse van de twee modellen en de Qwen3.8-Flash-Next-referentie met dezelfde open-source [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark).

**Buiten reikwijdte:** Aanvankelijke netwerkinstallatiestappen (zie de eerdere netwerkstudie), Pipeline Parallel (PP), Expert Parallel (EP), vergelijkingen van speculatieve decodering, meer dan twee nodes, training en beoordeling van de uitvoerkwaliteit van modellen.

### Gebruikte meetreeksen {#measurement-datasets}

| Afkorting | Definitie |
|---|---|
| **API-meting** | Verzoeken naar de OpenAI-compatibele API met dezelfde benchmarkclient: 1 opwarmronde + 10 meetronden, `seed=0`, geforceerd 128 uitvoertokens, inactieve server (`papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/`). |
| **Labnotities** | Metingen met vaste prompt en streaming uit de eigen ontwikkeling/testprocessen van de modellen. |
| **Netwerkmetingen** | `iperf3`, `ping`, NCCL-microbenchmark en live interfacetellers. |

---

## 2. Systeem, omgeving en vereisten {#system-prerequisites}

### 2.1 Hardware en software {#hardware-software}

| Component | Waarde |
|---|---|
| Nodes | 2 × NVIDIA Jetson AGX Thor Developer Kit (compute capability **11.0 / SM110**) |
| CPU | 14 cores; `performance` governor; `jetson_clocks` actief |
| Geheugen | 128 GB LPDDR5X; **122,8 GiB** zichtbaar voor Linux/GPU; ~273 GB/s bandbreedte |
| Opslag | 936 GB NVMe (per node) |
| OS / L4T | Ubuntu 24.04.5 LTS / L4T **R39.2.2**, kernel `6.8.12-1029-tegra` |
| Vermogensprofiel | **MAXN** (op beide nodes) |
| Data-netwerk | 4×25GbE MGBE (`mgbe0_0`–`mgbe3_0`), directe kabel port-naar-port, 25 Gbps-link, MTU 8966 |
| Managementnetwerk | Wi-Fi / LAN (`192.168.1.0/24`); SSH, API-toegang en benchmarkclient |
| CUDA / PyTorch | DeepSeek: CUDA 13.0 / PyTorch 2.13 · GLM: CUDA 13.2 / PyTorch 2.14 |

### 2.2 Topologie: data-plane en management-plane {#topology}

Tussen de twee nodes bevinden zich vier onafhankelijke 25GbE-links. **Al het tensor-parallelle verkeer loopt via `mgbe0_0`**; `mgbe1_0`–`mgbe3_0` worden alleen gebruikt voor bulkgegevensoverdracht (modelkopie, image-overdracht). Door managementverkeer (SSH, API, benchmark) op een apart netwerk te houden, voorkomen we dat storingen op de data-interfaces of configuratiewijzigingen de managementsessie beïnvloeden.

![Topologie]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/topology.png' | relative_url }})

*Figuur 1 — TP=2-configuratie met twee nodes: rank 0 API + TP-shard 0, rank 1 headless TP-shard 1. (SVG: `papers/jetson-agx-thor-multinode-tp2-inference/assets/topology.svg`)*

### 2.3 Netwerkvereiste {#network-prerequisite}

De onderstaande waarden zijn verkregen in de eerdere netwerkoptimalisatiestudie en live geverifieerd. **Zonder deze instellingen kan TP=2 weliswaar draaien, maar de latentie stijgt merkbaar.**

| Maatstaf | Standaard (niet afgestemd) | Geoptimaliseerde waarde |
|---|---|---|
| Interrupt-coalescing (`mgbe0_0`) | rx-usecs 512 / tx-usecs 256 | **rx-usecs 16 / tx-usecs 32**, rx/tx-frames 0 |
| Ping RTT (direct 25G) | ~0,84 ms | **0,084 ms** gem. (min 0,056 / max 0,113) |
| Jumbo-ping (8938 B, `-M do`) | — | 0,135 ms, zonder verlies |
| NCCL 5 KB all-reduce | 0,843 ms | **~0,119 ms** |
| NCCL 256 MB all-reduce (enkele interface) | — | ~165 ms (~1,6 GB/s ≈ 13 Gbps) |
| `iperf3` enkele poort (afgestemd, multistream) | ~11,8 Gbps | **~14,3–16,9 Gbps** |
| `iperf3` 4 poorten parallel | — | **~68–69 Gbps** (~17 Gbps/poort) |
| Live TP=2-verkeer (4 gelijktijdige verzoeken) | — | **~0,6 Gbps rx / ~0,6 Gbps tx** |

De persistentieservices (`thor-net-tune.service` en `thor-mgbe-coalesce.service`) moeten op beide nodes actief (`enabled`) zijn.

### 2.4 Adresseringsplan en shellvariabelen {#addressing}

De onderstaande waarden horen bij de referentielabomgeving van deze studie; pas ze aan uw eigen omgeving aan (zie bijlage A voor een samenvatting).

```bash
# Management network (SSH and API access)
NODE0=192.168.1.111          # rank 0: API + TP0
NODE1=192.168.1.110          # rank 1: headless TP1
SSH_USER=openzeka

# 25G data path (TP traffic and master address)
DATA_IP0=192.168.10.10       # rank 0 mgbe0_0
DATA_IP1=192.168.10.11       # rank 1 mgbe0_0
DATA_IF=mgbe0_0
MASTER_PORT_DSV4=29679
MASTER_PORT_GLM=29501
API_PORT=8000
```

| Interface | rank 0 (`NODE0`) | rank 1 (`NODE1`) | Gebruik |
|---|---|---|---|
| `mgbe0_0` | `192.168.10.10/24` | `192.168.10.11/24` | TP all-reduce, Gloo, master |
| `mgbe1_0` | `192.168.20.10/24` | `192.168.20.11/24` | Bulkkopie |
| `mgbe2_0` | `192.168.30.10/24` | `192.168.30.11/24` | Bulkkopie |
| `mgbe3_0` | `192.168.40.10/24` | `192.168.40.11/24` | Bulkkopie |

> **Keuze van master-IP:** `--master-addr`, NCCL/Gloo en vLLM-rendezvousverkeer moeten via het `mgbe0_0`-datapad lopen. Het managementnetwerk gebruiken verhoogt de latentie en kan ertoe leiden dat NCCL de verkeerde interface kiest.

---

## 3. TP=2-mechanica: netwerklatentie en de SM110-drempel {#tp2-mechanics}

### 3.1 Synchronisatiekosten per token {#sync-cost}

Bij tensorparallellisme worden de gewichten van elke transformerlaag over twee nodes verdeeld en worden bij elke forward pass per laag twee keer **all-reduce**-bewerkingen uitgevoerd. Bij een model met 43 lagen betekent dit, inclusief extra synchronisaties, **~90 kleine collectieve bewerkingen** per token. Omdat Thor geen RDMA heeft en de standaardkernel geen bonding-module bevat, voert NCCL deze communicatie uit via een TCP-socket op één interface (`mgbe0_0`).

- **Vóór coalescing:** 90 × 0,843 ms ≈ **75,9 ms/stap** alleen al aan communicatielatentie.
- **Na coalescing:** 90 × 0,119 ms ≈ **10,7 ms/stap** (~7× verbetering).

Bandbreedte vormt echter geen knelpunt: live TP=2-verkeer bedraagt slechts ~0,6 Gbps. De belangrijkste bijdrage van de 4×25GbE-hardware aan TP is daarom niet de ruwe bandbreedte, maar de lage latentie van kleine berichten.

### 3.2 De echte technische drempel: SM110-kernel- en backendondersteuning {#sm110-support}

Geen van beide modellen draait op standaard vLLM- of SGLang-images. Het kernprobleem is niet de configuratie, maar **het ontbreken van voor SM110 (`sm_110a`) gecompileerde attention- en MoE-kernels**:

| Component | Standaardstatus (vLLM / SGLang) | Oplossing in deze studie |
|---|---|---|
| DeepSeek-V4 attention (FlashMLA sparse) | Alleen SM90/SM100; SGLang 0.5.23 `flash_mla`-cubins bevatten geen `sm_110a` | Community-runtime: draagbare sparse-MLA-fallback op basis van SDPA/einsum |
| DeepSeek-V4 MoE (MXFP4) | `flashinfer_mxfp4` geeft `NotImplementedError` op SM110 | `--moe-backend marlin` |
| DeepSeek-V4 visie | Standaardversie ondersteunt alleen `model_type == "deepseek_v41"` | `vl_model.py` + `--hf-overrides` met `DeepseekV4ForConditionalGeneration` |
| GLM-5.3-Flash sparse MLA + DeepGEMM | SM110-gates uitgeschakeld | `_flashmla_C` (`sm_110a`) en `deep_gemm` 2.8.1 (`sm110f`) gecompileerd; MQA-logitspad ingeschakeld |
| GLM-5.3-Flash ModelOpt mixed checkpoint | Upstream laden onvolledig | vLLM PR #68299 + #66882-patches |
| GLM-5.3-Flash aandacht met gemengd formaat | Uitvoer raakt beschadigd wanneer de KDA-projectie als MXFP8 wordt geladen | BF16-attention-dequantisatiepatch (136 modules) |

Controleer vóór het downloaden van een nieuw model of de doelimage `sm_110a`-cubins bevat met:

```bash
docker run --rm --entrypoint bash "$IMG" -lc '
  SP=$(python3 -c "import sys;print([p for p in sys.path if \"site-packages\" in p][0])")
  for so in $SP/flash_mla/*.so; do
    echo "-- $so"; cuobjdump -lelf "$so" | grep -o -E "sm_[0-9]+[a-z]?" | sort | uniq -c
  done'
```

### 3.3 Gemeenschappelijk startpatroon {#launch-pattern}

De gemeenschappelijke netwerkomgevingsvariabelen die bij beide modellen in de container worden doorgegeven, zijn:

```bash
NCCL_IB_DISABLE=1            # No RDMA; socket transport
NCCL_SOCKET_IFNAME=mgbe0_0   # TP traffic only on the 25G data path
GLOO_SOCKET_IFNAME=mgbe0_0   # Control plane on the same interface
NCCL_P2P_DISABLE=1           # No inter-node P2P access
NCCL_DEBUG=WARN
```

- **Rank 0** (`DATA_IP0`): Engine + OpenAI-compatibele HTTP-API (`:8000`).
- **Rank 1** (`DATA_IP1`): Zelfde opdracht + `--headless` (opent geen API).
- **Startvolgorde:** Bij DeepSeek-V4 eerst rank 0, dan rank 1; bij GLM-5.3-Flash eerst rank 1, 2 s later rank 0. De eerste start kan 7,5–10 min duren.

---

## 4. Gedeelde installatie stap voor stap {#shared-setup}

### 4.1 Stap 0 — Netwerkverificatie {#step0-network}

```bash
# On both nodes
ip -br addr show | grep mgbe
for i in 0 1 2 3; do ethtool mgbe${i}_0 | grep -E 'Speed:|Link detected:'; done
for i in 0 1 2 3; do ethtool -c mgbe${i}_0 | grep -E 'rx-usecs:|tx-usecs:'; done
ping -I mgbe0_0 -c 20 -i 0.01 "$DATA_IP1"    # from rank 0; expect avg < 0.15 ms
```

### 4.2 Stap 1 — Geheugenbudget en modelkeuze {#step1-memory}

De onderstaande waarden zijn berekend over de **122,8 GiB** totaal geheugen dat per node zichtbaar is voor Linux/GPU:

| Model | Schijfgrootte | GPU-gewichten per node* | KV-cache | Totaal (per node) | Resterend van 122,8 GiB |
|---|---:|---:|---:|---:|---:|
| DeepSeek-V4-Flash-Vision-Exp | 156,3 GiB (~167,8 GB) | **79,37 GiB** | 8,00 GiB (vast) | **87,37 GiB** | 35,43 GiB |
| GLM-5.3-Flash-FP4-Local | 164,6 GiB (176,71 GB) | **92,17 GiB** | 9,88 GiB | **102,05 GiB** | 20,75 GiB |

*\*De reden dat de totale gewichtvoetafdruk per node van GLM-5.3-Flash groter is dan de helft van de schijfgrootte, is dat 136 attention-modules tijdens het laden naar BF16 worden gedequantiseerd en het DFlash2-draftmodel van 2,2 GB wordt toegevoegd.*

![Geheugen- en netwerkmarge]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/memory-network-headroom.png' | relative_url }})

*Figuur 2 — Links het geheugenbudget per node, rechts het live bandbreedtegebruik van TP=2 via `mgbe0_0`.*

Tijdens de service brengen OS, runtime en JIT-cache het vrije systeem-RAM naar ~21–24 GiB bij DeepSeek en ~10–12 GiB bij GLM. De twee modellen kunnen niet tegelijk draaien; sluit bij het wisselen van model eerst de vorige container en controleer of het GPU-geheugen is vrijgegeven.

### 4.3 Stap 2 — Modellbestanden op de nodes plaatsen {#step2-model-files}

**Optie A — Lokale kopie op beide nodes (GLM-pad):** Als er voldoende schijfruimte is, is dit de snelste methode. Kopieer via het 25G-data-IP (`-L` zet symlinks om naar echte bestanden):

```bash
rsync -aL --info=progress2 "$MODEL_DIR/" "$SSH_USER@$DATA_IP1:$MODEL_DIR/"
du -sb "$MODEL_DIR" && find "$MODEL_DIR" -type f | wc -l
```

Met ~15,6 Gbps in één stream wordt een model van 165 GiB in ~1,5–2 minuten gekopieerd.

**Optie B — Eén kopie delen met NFSv3 (DeepSeek-pad):** Als één node onvoldoende schijfruimte heeft, kan het model op de andere node worden bewaard en met NFSv3 worden gedeeld (de Tegra-kernel ondersteunt voor `nfsd` alleen v3):

```bash
# On the model server (rank 1)
echo "$MODEL_DIR 192.168.10.0/24(ro,async,no_subtree_check,no_root_squash)" | sudo tee -a /etc/exports
sudo exportfs -ra
cat /proc/fs/nfsd/versions            # should show +3

# On the client (rank 0)
sudo mkdir -p /mnt/dsv4-model
echo "$DATA_IP1:$MODEL_DIR /mnt/dsv4-model nfs nfsvers=3,rsize=1048576,wsize=1048576,hard,timeo=600,retrans=2,_netdev 0 0" | sudo tee -a /etc/fstab
sudo mount /mnt/dsv4-model
```

De NFSv3-leessnelheid via `mgbe0_0` is gemeten op **~1,6 GB/s**; de gewichten van het 156,3 GiB-model werden in 33 seconden geladen. `no_root_squash` mag alleen in een geïsoleerd labnetwerk worden gebruikt.

### 4.4 Stap 3 — Runtime-image en JIT-cache {#step3-runtime}

- **Image-overdracht:** Grote Docker-images (bijv. 35,8 GB) moeten via het 25G-data-IP worden overgedragen in plaats van via het managementnetwerk:
  ```bash
  sudo docker save "$IMG" | ssh "$SSH_USER@$DATA_IP1" "sudo docker load"
  ```
- **JIT-cache:** Bind-mount hostmappen (`/root/.cache/flashinfer`, `/root/.cache/vllm`, `/root/.tilelang`) in de container om TileLang/FlashInfer-builds te bewaren; volgende starts worden dan korter.
- Containers draaien offline met `HF_HUB_OFFLINE=1`.

### 4.5 Stap 4 — Starten, statuscontrole en afsluiten {#step4-launch}

```bash
# Health wait (over the management IP; can take 7.5–10 min)
for i in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' -m 3 "http://$NODE0:$API_PORT/health")
  echo "$(date +%T) health=$code"
  [ "$code" = "200" ] && break
  sleep 10
done

# Model list
curl -s "http://$NODE0:$API_PORT/v1/models" | python3 -m json.tool

# Shutdown (on both nodes)
sudo docker rm -f <container-name>
```

> **Opmerking over de paginacache:** Om na grote bestandsschrijfacties op Thor vóór het starten de paginacache vrij te geven, kunt u `sync && echo 3 | sudo tee /proc/sys/vm/drop_caches` gebruiken; wacht echter tot `sync` is voltooid als de vuile cache omvangrijk is.

### 4.6 Stap 5 — Gemeenschappelijk benchmarkprotocol {#step5-benchmark}

De OpenAI API-metingen waarin de drie modellen worden vergeleken, zijn met dezelfde benchmarkclient volgens het volgende protocol uitgevoerd:

| Parameter | Waarde |
|---|---|
| Eindpunt | `POST /v1/chat/completions` (streaming) |
| Prompt / uitvoer | `prompts.txt` (doel ~128 invoertokens) / geforceerd **128 uitvoertokens** (`ignore_eos`) |
| Gelijktijdigheid | 1, 2, 4, 8 (plus 16 voor de Qwen-referentie) |
| Ronden en fouten | 1 opwarmronde + **10 meetronden**, `seed=0`, inactieve server · **0% fout** (150 / 150 / 310 verzoeken) |

**Metrieken:**
- **TPS per gebruiker:** `output_tokens / latency` (inclusief TTFT).
- **Decode TPS:** Decodesnelheid exclusief TTFT ($\approx 1000 / \text{ITL}$).
- **Totale TPS:** `totale uitvoertokens / makespan` (berekend uit ruwe `requests.csv`; de kolom `RPS` in de benchmarkuitvoer geeft snelheid per stream en is niet als totale doorvoer gebruikt).

*Tokenizer-verschil:* Dezelfde promptset levert door tokenizer-verschillen gemiddeld 145–153 invoertokens op voor DeepSeek, 78–86 voor GLM en 125–133 voor Qwen. Een vergelijking tussen modellen is daarom een vergelijking onder "hetzelfde protocol"; de betrouwbaarste analyse is de gelijktijdigheidscurve van elk model afzonderlijk.

De metingen en de resultaten van de [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) zijn ook beschikbaar in de [LLM Inference Benchmark Explorer]({{ '/llm-inference-benchmarks/' | relative_url }}).

---

## 5. Model A — DeepSeek-V4-Flash-Vision-Exp {#model-deepseek}

**Status:** Draait op 2× Thor met TP=2; tekst- en visie-inferentie geverifieerd.
**Eindpunt:** `http://$NODE0:8000/v1` · Modelnaam: `DeepSeek-V4-Flash-Vision-Exp` · Container: `dsv4-vision`.

### 5.1 Modelkaart en componenten {#deepseek-model-card}

| Veld | Waarde |
|---|---|
| Model | `deepseek-ai/DeepSeek-V4-Flash-Vision-Exp` (305B totaal / 13B actieve parameters) |
| Grootte en opslag | **156,3 GiB** (~167,8 GB, 48 shards); rank 1 lokaal, rank 0 NFSv3 (`/mnt/dsv4-model`) |
| Architectuur | `DeepseekV4ForCausalLM`, 43 lagen, 256 routed / 6 actief / 1 shared expert, 64 attention-heads |
| Precisie | FP8 (e4m3, 128×128 blok, UE8M0-schaal) + FP4-expertgewichten |
| Context en visie | 1.048.576 tokens (1M, YaRN-factor 16); 32-laags vision-encoder (patch 14, max 384 tokens) |
| Runtime-image | `registry.lazycat.cloud/catdogai/deepseek-v4-flash-vision:runtime-0.3.1-arm64` (vLLM `0.28.1rc1`, PyTorch 2.13, CUDA 13.0) |
| Parallellisme en communicatie | Pure TP=2 (`--pipeline-parallel-size 1`, EP uitgeschakeld); `mgbe0_0`, master `:29679` |

Het basistekstmodel gebruikt de klasse `DeepseekV4ForCausalLM`; de runtimepatch voegt de wrapper `DeepseekV4ForConditionalGeneration` toe voor visieondersteuning (§3.2, §5.2).

### 5.2 Waarom is de community-runtime nodig? {#deepseek-runtime}

Standaard vLLM- en SGLang-images missen de `flash_mla`-cubins (`sm_110a`) en MXFP4 FlashInfer-ondersteuning voor SM110, en de visieklasse wordt alleen voor `deepseek_v41` geladen. De gebruikte community-runtime (`manateelazycat/DeepSeek-V4-Flash-Vision-Runtime` v0.3.1) bevat deze patches:

- **`patch_flashmla.py`:** Leidt de `FLASHMLA_SPARSE_DSV4`-backend op SM110 om naar een draagbare sparse-MLA-fallback op basis van PyTorch SDPA/einsum.
- **`patch_cutlass_e8m0.py` & `patch_o_proj_sm110.py` & `patch_indexer_sm110.py`:** Cutlass block-FP8-schaalconversie, gegroepeerde FP8 O-projectie en Lightning Indexer SM110-oplossingen.
- **`vl_model.py`:** `DeepseekV4ForConditionalGeneration`-visieondersteuning.

De kernel-testsuite in de image (`/opt/dsv4-thor-tests/test_thor_kernels.py`) slaagde 5/5. Omdat de community-image geen officiële ondersteuning biedt, moet u in productie de image-digest vastzetten en de broncode controleren.

### 5.3 Installatie en start {#deepseek-launch}

Omdat het oorspronkelijke runtime-entrypoint poort `19038` vastzet, wordt op beide nodes een gecorrigeerd entrypointbestand (`dsv4-entrypoint.sh`) met `--port 8000` in de container bind-gemount.

```bash
#!/bin/bash
# Usage: bash run-dsv4.sh 0 (rank 0, first) | bash run-dsv4.sh 1 (rank 1, second)
set -euo pipefail
RANK="${1:?usage: $0 0|1}"
IMG="${IMG:-registry.lazycat.cloud/catdogai/deepseek-v4-flash-vision:runtime-0.3.1-arm64}"
HOST_HOME="${HOST_HOME:-/home/$SSH_USER}"
MODEL_ROOT="${MODEL_ROOT:-$HOST_HOME/dsv4-model}"
DATA_IP0="${DATA_IP0:-192.168.10.10}"
DATA_IF="${DATA_IF:-mgbe0_0}"
MASTER_PORT="${MASTER_PORT:-29679}"

[ "$RANK" = "0" ] && MODEL_DIR=/mnt/dsv4-model || MODEL_DIR="$MODEL_ROOT"

sudo docker rm -f dsv4-vision >/dev/null 2>&1 || true
sudo docker run -d --name dsv4-vision \
  --runtime nvidia --gpus all --ipc host --network host --shm-size 16g \
  --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  -e DSV4_NODE_RANK="$RANK" \
  -e DSV4_MASTER_ADDR="$DATA_IP0" -e DSV4_MASTER_PORT="$MASTER_PORT" \
  -e DSV4_SOCKET_IFNAME= \
  -e NCCL_SOCKET_IFNAME="$DATA_IF" -e GLOO_SOCKET_IFNAME="$DATA_IF" \
  -e NCCL_IB_DISABLE=1 -e PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
  -e DSV4_SERVED_MODEL_NAME=DeepSeek-V4-Flash-Vision-Exp \
  -e HF_HUB_OFFLINE=1 \
  -v "$MODEL_DIR":/model:ro \
  -v "$HOST_HOME/dsv4-entrypoint.sh":/usr/local/bin/deepseek-v4-vision-entrypoint:ro \
  -v "$HOST_HOME/dsv4-cache/flashinfer":/root/.cache/flashinfer:rw \
  -v "$HOST_HOME/dsv4-cache/vllm":/root/.cache/vllm:rw \
  -v "$HOST_HOME/dsv4-cache/tilelang":/root/.tilelang:rw \
  "$IMG"
```

> **Kritische opmerking (Gloo-valkuil):** Als `DSV4_SOCKET_IFNAME` niet leeg is, zet het entrypoint `GLOO_SOCKET_IFNAME` op `=mgbe0_0`; Gloo accepteert het voorvoegsel `=` niet en crasht met `Unable to find address for: =mgbe0_0`. Laat `DSV4_SOCKET_IFNAME` daarom **leeg** en geef `NCCL_SOCKET_IFNAME` en `GLOO_SOCKET_IFNAME` rechtstreeks als `mgbe0_0` door.

### 5.4 Vastgezette instellingen en starttijden {#deepseek-settings}

Door de validatie van het entrypoint zijn `--max-model-len 1048576` en `--max-num-seqs 8` verplicht. Overige kerninstellingen: `--max-num-batched-tokens 512`, `--kv-cache-dtype fp8`, `--kv-cache-memory-bytes 8589934592` (vast 8 GiB), `--attention-backend FLASHMLA_SPARSE_DSV4`, `--linear-backend cutlass`, `--moe-backend marlin`, `--compilation-config` (`FULL_DECODE_ONLY`, capture `[1,2,4]`), `--no-enable-prefix-caching`, `--limit-mm-per-prompt '{"image":1}'`, `--speculative-config` (standaard DSpark, K=3).

- **Eerste (koude) start:** ~10 min (gewichten laden 33 s, de rest JIT-compilatie + CUDA Graph-capture).
- **Volgende start met JIT-cache:** ~7,5 min.
- **Geheugen:** 79,37 GiB GPU-gewichten/rank, 8 GiB KV, ~21–24 GiB vrij systeem-RAM.

### 5.5 Prestaties {#deepseek-performance}

**OpenAI API-meting (128 uitvoertokens, 10 ronden, inactief; gemiddeld 145–153 invoertokens):**

| C | TPS per gebruiker | Totale TPS | TTFT gem. (ms) | TTFT p90 (ms) | ITL gem. (ms) | Decode TPS | Latentie gem. (s) | Geslaagde verzoeken |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **28,75** | 28,55 | 398,6 | 425,0 | 32,15 | 31,34 | 4,48 | 10/10 |
| 2 | 15,18 | 29,98 | 553,1 | 611,7 | 62,46 | 16,13 | 8,49 | 20/20 |
| 4 | 14,06 | 54,82 | 746,6 | 937,0 | 66,21 | 15,22 | 9,16 | 40/40 |
| 8 | 11,57 | **89,92** | 880,6 | 1125,0 | 80,97 | 12,49 | 11,17 | 80/80 |

- **Schaling:** Bij C8 bereikt de totale snelheid 89,92 tok/s, een **3,15×** toename ten opzichte van C1.
- **C2-anomalie:** Bij C2 verdubbelt de ITL bijna van 32,15 ms naar 62,46 ms terwijl de totale snelheid vlak blijft (28,55 → 29,98 tok/s). Dit toont aan dat de batching-efficiëntie bij lage batchgroottes op het Marlin + TCP-TP-pad beperkt is.
- **Extra verificaties (andere runs):** Tekstuitvoer van 400 tokens 24,55 tok/s; afbeelding van 640×320 (244 prompt → 124 uitvoertokens) 18,2 s.

### 5.6 Beperkingen {#deepseek-limitations}

- De community-runtime biedt geen officiële ondersteuning; `max-num-seqs=8`, 8 GiB KV en 1M-context zijn vastgezet.
- Lange context (1M) en visiedoorvoer bij hoge gelijktijdigheid zijn in deze studie niet gemeten.

---

## 6. Model B — GLM-5.3-Flash {#model-glm}

**Status:** Draait op 2× Thor met TP=2; tekst, streaming en tool calling geverifieerd.
**Eindpunt:** `http://$NODE0:8000/v1` · Modelnaam: `glm-5.3-flash-dflash2` · Container: `glm53`.

### 6.1 Modelkaart en componenten {#glm-model-card}

| Veld | Waarde |
|---|---|
| Model | `nvidia/GLM-5.3-Flash-FP4-Local` — **164,6 GiB** (176,71 GB), ModelOpt mixed (MXFP8 + FP8_PB_WO + NVFP4 + W4A16_NVFP4) |
| Draft | `incoai/GLM-5.3-Flash-DFlash2` — 2,2 GB (standaard draftmodel in de installatie) |
| Opslag | Lokale kopie op beide nodes (`/models/glm53` en `/models/glm53-dflash2`) |
| Image | `glm53-thor:dev` (basis: `narandill/mjolnir-vllm:v0.35.0rc0.dev`, vLLM 0.34, PyTorch 2.14, CUDA 13.2) |
| Attention / MoE | `FLASHMLA_SPARSE` (KV `fp8_ds_mla`, 32 → 64 head pad) / `FlashInferCuteDSLExperts [w=nvfp4, a=nvfp4]` |
| Limieten en modus | `--language-model-only`, `--enforce-eager`, `--max-model-len 131072` (128K), `--max-num-seqs 8`, `--gpu-memory-utilization 0.88` |
| Parallellisme en communicatie | Pure TP=2 (`mp`, `--nnodes 2`); `mgbe0_0`, master `:29501` |

### 6.2 SM110-patchstack {#glm-patches}

Omdat de basisimage vLLM 0.34 GLM-5.3-Flash op SM110 niet ondersteunt, is de image `glm53-thor:dev` met drie patchgroepen gebouwd:

1. **SM110 Sparse MLA + DeepGEMM MQA-logits:** vLLM PR #66897, FlashMLA PR #43 en DeepGEMM PR #58. `_flashmla_C` (`sm_110a`) en `deep_gemm` 2.8.1 (`sm110f` JIT) zijn gecompileerd; `support_deep_gemm` is uitgeschakeld gelaten zodat alleen het MQA-logitspad wordt gebruikt.
2. **ModelOpt Mixed Checkpoint:** Upstream vLLM PR #68299 en #66882.
3. **BF16 Attention Dequantization (`patch_attn_bf16.py`):** Omdat de uitvoer beschadigd raakte (`####`, `i-i-i`) wanneer de gemengde KDA-laag `in_proj_qkvbfg_a` als MXFP8 werd geladen, zijn 136 attention-modules tijdens het laden naar BF16 geconverteerd.

**Toepassingsvolgorde:** `apply_vllm_sm110_patches.py` → `patch_flashmla_dtype.py` → `unpatch_deepgemm_gemm.py` → `revert_kv_layout_patches.py` → `vllm-68299.diff` → `vllm-66882.diff` → `patch_attn_bf16.py`.

### 6.3 Installatie en start {#glm-launch}

Het model en de draftbestanden worden met `rsync -aL` via 25G naar beide nodes gekopieerd. De image wordt gecommit en via 25G naar de andere node overgedragen. De geverifieerde startvolgorde is **eerst rank 1 (`NODE1`), dan 2 s later rank 0 (`NODE0`)**:

```bash
# RANK=1 -> NODE1 (first);  RANK=0 -> NODE0 (2 seconds later)
docker run -d --name glm53 --runtime nvidia --gpus all --ipc host --network host \
  --shm-size 16g --ulimit memlock=-1 --ulimit stack=67108864 \
  --security-opt seccomp=unconfined --security-opt apparmor=unconfined \
  -v "$MODEL_DIR":/models/glm53:ro \
  -v "$DRAFT_DIR":/models/glm53-dflash2:ro \
  -e NCCL_IB_DISABLE=1 -e NCCL_SOCKET_IFNAME=mgbe0_0 -e GLOO_SOCKET_IFNAME=mgbe0_0 \
  -e NCCL_P2P_DISABLE=1 -e NCCL_DEBUG=WARN \
  -e VLLM_KV_CACHE_LAYOUT=BLHNC -e VLLM_ENGINE_READY_TIMEOUT_S=3600 \
  -e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1 \
  --entrypoint vllm "$IMG" serve /models/glm53 \
  --served-model-name glm-5.3-flash-dflash2 --host 0.0.0.0 --port 8000 \
  --trust-remote-code --tokenizer-mode glm5_next \
  --tensor-parallel-size 2 --distributed-executor-backend mp \
  --nnodes 2 --node-rank "$RANK" --master-addr "$DATA_IP0" --master-port 29501 \
  --attention-backend FLASHMLA_SPARSE --moe-backend auto --kv-cache-dtype fp8 \
  --max-model-len 131072 --max-num-seqs 8 --max-num-batched-tokens 8192 \
  --gpu-memory-utilization 0.88 --enforce-eager --disable-flashinfer-autotune \
  --language-model-only \
  --speculative-config '{"method":"dflash","model":"/models/glm53-dflash2","num_speculative_tokens":7,"kv_cache_dtype":"bfloat16"}' \
  --enable-auto-tool-choice --tool-call-parser glm47 --reasoning-parser glm47
# For rank 1, add: --headless
```

### 6.4 Starttijd, geheugen en API-gedrag {#glm-startup}

- **Koude start:** ~8–10 min (gewichten laden + BF16-dequant ~200 s, draft ~0,6 s, TileLang/warmup ~2–3 min, KV-mmap ~1 min).
- **Geheugen:** 92,17 GiB GPU-gewichten; 9,88 GiB KV (391.444 tokens; 2,99× gelijktijdigheidscapaciteit bij 128K-context); ~10–12 GiB vrij systeem-RAM.
- **KV-vereiste voor draft:** Omdat het draftmodel geen MLA gebruikt, is `"kv_cache_dtype":"bfloat16"` verplicht in `--speculative-config`.
- **Reasoning-gedrag:** Reasoning staat in het model altijd aan; `--reasoning-parser glm47` scheidt de velden `reasoning` en `content`. Korte `max_tokens`-waarden (bijv. 128) kunnen de uitvoer binnen `reasoning` afkappen en `content` leeg laten; gebruik `max_tokens >= 700` in functionele tests.

### 6.5 Prestaties {#glm-performance}

**OpenAI API-meting — 128K-configuratie (128 uitvoertokens, 10 ronden, inactief; gemiddeld 78–86 invoertokens):**

| C | TPS per gebruiker | Totale TPS | TTFT gem. (ms) | TTFT p90 (ms) | ITL gem. (ms) | Decode TPS | Latentie gem. (s) | Geslaagde verzoeken |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **26,62** | 25,94 | 403,2 | 474,2 | 35,65 | 28,05 | 4,93 | 10/10 |
| 2 | 19,27 | 37,35 | 620,1 | 682,6 | 48,39 | 20,66 | 6,77 | 20/20 |
| 4 | 13,49 | 49,79 | 816,8 | 912,1 | 70,83 | 14,12 | 9,82 | 40/40 |
| 8 | 8,50 | **63,30** | 4571,9 | 7757,5 | 87,52 | 11,43 | 15,69 | 80/80 |

- **Schaling:** De totale snelheid neemt bij C8 met **2,44×** toe ten opzichte van C1 (1,92× bij C4). De eerdere 32K-configuratie mat 19,00 / 17,30 / 14,13 per gebruiker bij C1–C4; de gecorrigeerde run is sneller bij C1–C2 en vergelijkbaar bij C4, dus de eerdere ±5%-overeenkomst geldt niet meer.

**Laboratoriummeetset** (vaste Turkse prompt van 123 tokens, 128 uitvoertokens, `temperature=0`, `ignore_eos`, streaming, inactieve server):

| Metriek | C1 | C2 | C4 | C8 |
|---|---:|---:|---:|---:|
| Totaal (tok/s) | **29,06–29,86** | 53,41–54,70 | 91,47–98,63 | **150,76–159,86** |
| Per gebruiker (tok/s) | 29,07–29,87 | 26,71–27,36 | 23,34–25,58 | 19,40–20,38 |
| TTFT gem. (ms) | 393–405 | 631–643 | 831–879 | 1317–1413 |

- **Externe 2×DGX Spark NVFP4-referentie (128/128, vLLM, andere benchmarkopzet):** C1 25,95 tok/s (TTFT 395 ms), C4 14,47 tok/s, C8 11,88 tok/s (TTFT 4300 ms). In de laboratoriumrun presteerde 2× Thor in het bereik C1–C8 beter dan deze referentie.
- **Verschil tussen de API-meting (26,62) en de laboratoriummeting (29,1–29,9) voor GLM-5.3-Flash:** De twee sets gebruiken verschillende promptsets (~80 versus vaste 123 tokens), verschillende reasoning-tokenverdelingen en verschillende meetmethoden (gemiddelde over 10 ronden versus herhaald bereik), daarom worden ze apart gerapporteerd.

### 6.6 Beperkingen {#glm-limitations}

- Door `--enforce-eager` is CUDA Graph uitgeschakeld; er is ruimte voor verbetering van de decodeprestaties.
- `--language-model-only` schakelt de visietoren uit; 128K-prestaties bij lange context zijn niet apart gemeten.

---

## 7. Vergelijking, beslisgids en discussie {#comparison}

### 7.1 Vergelijking van de drie modellen (OpenAI API-meting) {#three-model-comparison}

| Model | C1 per gebruiker | C1 totaal | C4 totaal | C8 totaal | C16 totaal | C1 TTFT | C1 ITL |
|---|---:|---:|---:|---:|---:|---:|---:|
| DeepSeek-V4-Flash-Vision-Exp | 28,75 | 28,55 | 54,82 | **89,92** | — | 398,6 ms | 32,15 ms |
| GLM-5.3-Flash | 26,62 | 25,94 | 49,79 | 63,30 | — | 403,2 ms | 35,65 ms |
| Qwen3.8-Flash-Next (ref.) | **48,69** | 48,60 | 110,78 | 162,32 | **219,17** | 274,9 ms | 18,54 ms |

![Totale en per-gebruiker doorvoer]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/throughput-vs-concurrency.png' | relative_url }})

*Figuur 3 — OpenAI API-meting: uitvoersnelheid per gebruiker (links) en totaal (rechts).*

![TTFT en ITL]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/assets/latency-vs-concurrency.png' | relative_url }})

*Figuur 4 — TTFT (gemiddelde lijn, band gemiddelde→p90) en gemiddelde ITL.*

### 7.2 Belangrijkste conclusies {#key-takeaways}

1. **TP=2 zonder RDMA is in de praktijk rendabel:** Met de juiste interrupt-coalescing-instelling (16/32) kunnen modellen van 156–165 GiB die niet op één Thor passen, op twee nodes op productiesnelheden worden geserveerd.
2. **Het knelpunt is niet bandbreedte maar latentie en SM110-softwareondersteuning:** Live TP-verkeer blijft rond ~0,6 Gbps, terwijl modelspecifieke kernel-/patchstacks voor SM110 verplicht zijn.
3. **Schaling verschilt per architectuur:** De totale snelheidstoename C8/C1 is 3,15× voor DeepSeek, 2,44× voor GLM en 3,34× voor Qwen (4,51× bij C16). De ITL-sprong bij C2 voor DeepSeek (32 → 62 ms) weerspiegelt de batching-limiet van Marlin + TCP-TP, terwijl de ITL-toename bij C8 voor GLM (88 ms) de kosten van de eager-modus weerspiegelt.
4. **Het geheugenbudget verhindert gelijktijdige modellen:** Per node wordt 71–83% van de 122,8 GiB geheugen door één model verbruikt.
5. **De snelheidsvolgorde weerspiegelt architectuur- en precisieverschillen:** De volgorde Qwen > DeepSeek > GLM weerspiegelt verschillen in parametergrootte, precisieformaat en invoertokenlengte, niet de modelkwaliteit.

### 7.3 Beslisgids: welke configuratie, wanneer? {#decision-guide}

| Behoefte / scenario | Aanbevolen configuratie | Aandachtspunten |
|---|---|---|
| Visueel begrip + zeer lange context (1M), grote MoE | **DeepSeek-V4-Flash-Vision-Exp** (TP=2) | Community-runtime (geen officiële ondersteuning); KV vast op 8 GiB en `max_num_seqs=8` |
| Tekst, tool calling, 128K-context | **GLM-5.3-Flash** (TP=2) | `--enforce-eager` actief; reasoning altijd aan; visietoren uitgeschakeld |
| Hoogste C1-snelheid en hoge gelijktijdigheid | **Qwen3.8-Flash-Next** (TP=2, ref.) | De installatie uit de [Qwen3.8-Flash-Next-schaalstudie]({{ '/papers/qwen3.8-flash-next-agx-thor-scaling/' | relative_url }}) is van toepassing |
| Als het model op één Thor past | **Enkele node of 2 onafhankelijke replica's (DP)** | Geen netwerklatentie; twee replica's geven 2× totale doorvoer |
| Twee grote modellen tegelijk serveren | **Niet mogelijk op dezelfde twee nodes** | Het geheugenbudget per node is krap voor één groot model |

### 7.4 Meetbeperkingen {#measurement-limitations}

- De gemeten configuraties draaiden met de standaard speculatieve-decoderingsinstelling van de modellen (`--speculative-config`); de basisprestaties met speculatieve decodering uitgeschakeld vallen buiten het bereik van deze studie.
- Per model is één meetsessie (10 ronden) uitgevoerd; vermogens-/thermische throttling onder langdurige belasting is niet gecontroleerd.
- De promptset levert bij verschillende tokenizers verschillende invoerlengtes op.
- Lange context (128K–1M), visiedoorvoer, tool-calling-belasting en PP/EP-alternatieven vallen buiten het bereik van deze studie.
- Bij GLM-5.3-Flash is het verschil tussen de API-meting (26,62 tok/s) en de laboratoriummeting (29,1–29,9 tok/s) niet per component geanalyseerd.

---

## 8. Probleemoplossing: fout → oplossingstabel {#troubleshooting}

| Symptoom / fout | Oorzaak | Oplossing |
|---|---|---|
| `RuntimeError: Unable to find address for: =mgbe0_0` (Gloo) | Als `DSV4_SOCKET_IFNAME` is ingesteld, zet het entrypoint `=` voor `GLOO_SOCKET_IFNAME` | Laat `DSV4_SOCKET_IFNAME` leeg; geef `NCCL_SOCKET_IFNAME` en `GLOO_SOCKET_IFNAME` als gewone `mgbe0_0` door (§5.3) |
| Start blijft hangen / NCCL kiest de verkeerde interface | `NCCL_SOCKET_IFNAME` ontbreekt of master staat op het management-IP | Gebruik de interface `mgbe0_0` en het adres `DATA_IP0`; controleer met `ip route get $DATA_IP1` |
| DeepSeek API opent op `19038`, `8000` is gesloten | Het oorspronkelijke entrypoint zet de poort vast op `19038` | Bind-mount de entrypointkopie met `--port 8000` |
| DeepSeek `max_model_len` / `max_num_seqs`-fout | Runtimevalidatie zet deze waarden vast | Behoud `1048576` en `8` |
| `No valid attention backend ... kv_cache_dtype=fp8_ds_mla, use_mla=False` | Het DFlash2-draftmodel is geen MLA | Voeg `"kv_cache_dtype":"bfloat16"` toe aan `SPEC_CONFIG` |
| GLM-uitvoer beschadigd (`####`, `i-i-i`-herhalingen) | KDA-attentionprojectie geladen als MXFP8 | Pas de patch `patch_attn_bf16.py` toe (136 modules naar BF16) |
| `NotImplementedError` (flashinfer_mxfp4) / FlashMLA niet ondersteund | De image mist de `sm_110a`-kernel | Gebruik de gepatchte runtime/image; controleer vóór het downloaden met `cuobjdump -lelf` (§3.2) |
| GLM `content` leeg bij korte `max_tokens` | Reasoning staat altijd aan; uitvoer wordt afgekapt in het veld `reasoning` | Gebruik `max_tokens >= 700` in tests |
| Eerste start duurt ~10 min | TileLang/FlashInfer JIT-compilatie + CUDA Graph-capture | Volg met `docker logs -f`; bind-mount JIT-cachemappen |
| `drop_caches` blokkeert lang | Vuile paginacache na grote schrijfacties | Start de container niet voordat `sync` is voltooid |
| Benchmarkresultaten schommelen / GPU loopt vast | Parallelle GPU/NCCL-tests draaien terwijl de service actief is | Meet op een inactieve server; voer zware geheugentests uit met de service gestopt |
| NCCL 5 KB all-reduce ~0,8 ms, TTFT hoog | Interrupt-coalescing niet toegepast (`512/256`) | Controleer `ethtool -c mgbe0_0` → `16/32` en de status van `thor-mgbe-coalesce.service` |
| Geen schijfruimte voor het model op rank 0 | Onvoldoende vrije lokale NVMe-ruimte | Bewaar het model op rank 1 en deel het met NFSv3 (§4.3) |

---

## 9. Conclusie en routekaart {#conclusion}

### 9.1 Conclusie {#conclusion-summary}

Grote MoE-modellen die niet op één Jetson AGX Thor passen, kunnen met **pure TP=2 zonder RDMA** op twee Thors worden geserveerd wanneer de netwerklatentie is geoptimaliseerd (interrupt-coalescing 16/32). De configuraties DeepSeek-V4-Flash-Vision-Exp (C1 28,75 / C8 totaal 89,92 tok/s) en GLM-5.3-Flash (C1 26,62 / C8 totaal 63,30 tok/s; lab C8 150,8–159,9 tok/s) bevestigen dit. Drie factoren bepalen het succes: **lage latentie van kleine berichten**, **SM110-specifieke kernel-/patchondersteuning** en **strak geheugenbudgetbeheer**.

### 9.2 Aanbevolen vervolgstappen {#next-steps}

- **GLM-5.3-Flash:** 128K-meting bij lange context; CUDA Graph- en `--async-scheduling`-tests met `--enforce-eager` verwijderd.
- **DeepSeek-V4:** Analyse van de oorzaak van de ITL-sprong bij C2 (32 → 62 ms); metingen bij lange context (32K–1M) en visiedoorvoer.
- **Gemeenschappelijk:** `NCCL_ALGO=Ring` A/B-test; vergelijking DP versus TP=2 voor modellen die op één node passen; vermogens-/thermische profilering onder langdurige belasting.

### 9.3 Checklist voor onboarding van een nieuw model {#onboarding-checklist}

1. **Grootte:** Kies TP=2 als het model niet op één node past (kies DP als het past).
2. **SM110-ondersteuning:** Controleer `sm_110a`-cubins en MoE-backendcompatibiliteit in de image met `cuobjdump -lelf`.
3. **Geheugen en schijf:** Controleer dat gewichten/rank + KV binnen 122,8 GiB passen; plan een lokale kopie of NFSv3.
4. **Netwerk:** Controleer de vier 25G-poorten, MTU 8966, coalescing 16/32 en de voorwaarde ping < 0,15 ms.
5. **Verificatie:** Voer `/health`, `/v1/models`, smoketests en de inactieve C1–C8 OpenAI API-benchmark uit en archiveer met `requests.csv`.

---

## Bijlage A — Referentielabwaarden {#appendix-a}

| Variabele / item | Referentiewaarde |
|---|---|
| `NODE0` (rank 0, API) / `NODE1` (rank 1, headless) | `192.168.1.111` / `192.168.1.110` (`SSH_USER=openzeka`) |
| `mgbe0_0`-datapad | rank 0: `192.168.10.10/24` · rank 1: `192.168.10.11/24` |
| Coalescing en services | `rx-usecs 16, tx-usecs 32` · `thor-net-tune.service`, `thor-mgbe-coalesce.service` |
| DeepSeek-V4 | Image: `deepseek-v4-flash-vision:runtime-0.3.1-arm64` · Poort: `29679` · Container: `dsv4-vision` |
| GLM-5.3-Flash | Image: `glm53-thor:dev` · Poort: `29501` · Container: `glm53` · `MAX_MODEL_LEN=131072` |

## Bijlage B — Smoketests (curl) {#appendix-b}

```bash
# Health and model list
curl -s "http://$NODE0:8000/health" && echo
curl -s "http://$NODE0:8000/v1/models" | python3 -m json.tool

# DeepSeek-V4 — text
curl -s "http://$NODE0:8000/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "model":"DeepSeek-V4-Flash-Vision-Exp",
  "messages":[{"role":"user","content":"18*22 kac?"}],
  "max_tokens":200
}'

# DeepSeek-V4 — vision (data URI)
curl -s "http://$NODE0:8000/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "model":"DeepSeek-V4-Flash-Vision-Exp",
  "messages":[{"role":"user","content":[
    {"type":"text","text":"Gorselde ne yaziyor?"},
    {"type":"image_url","image_url":{"url":"data:image/png;base64,<BASE64>"}}
  ]}],
  "max_tokens":256
}'

# GLM-5.3-Flash — text (max_tokens high because of reasoning)
curl -s "http://$NODE0:8000/v1/chat/completions" -H 'Content-Type: application/json' -d '{
  "model":"glm-5.3-flash-dflash2",
  "messages":[{"role":"user","content":"2+2 kac? Turkce kisaca cevapla."}],
  "max_tokens":1024,
  "temperature":0,
  "stream":false
}'
```

## Bijlage C — Woordenlijst voor flags en omgevingsvariabelen {#appendix-c}

| Variabele / flag | Geldt voor | Betekenis |
|---|---|---|
| `NCCL_IB_DISABLE=1` | Beide modellen | RDMA/IB uitgeschakeld; sockettransport verplicht |
| `NCCL_SOCKET_IFNAME=mgbe0_0` | Beide modellen | NCCL 25G-datapadinterface |
| `GLOO_SOCKET_IFNAME=mgbe0_0` | Beide modellen | Gloo-besturingsvlakinterface (zonder `=`-voorvoegsel) |
| `NCCL_P2P_DISABLE=1` | Beide modellen | P2P tussen nodes uitgeschakeld |
| `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1` | Beide modellen / GLM | Offline werking |
| `VLLM_KV_CACHE_LAYOUT=BLHNC` | GLM | Hybride KDA/MLA KV-indeling |
| `VLLM_ENGINE_READY_TIMEOUT_S=3600` | GLM | Time-out voor lange starts |
| `DSV4_SOCKET_IFNAME` | DeepSeek | **Leeg laten** (Gloo-valkuil, §5.3) |
| `--tensor-parallel-size 2 --nnodes 2` | vLLM | Pure TP=2 over twee nodes |
| `--distributed-executor-backend mp` | vLLM | Multiprocesdistributie |
| `--headless` | vLLM (rank 1) | Deelnemen als worker zonder de API te openen |
| `--speculative-config` | vLLM | Standaard draftconfiguratie in de installatie |
| `--attention-backend` | vLLM | DeepSeek: `FLASHMLA_SPARSE_DSV4`; GLM: `FLASHMLA_SPARSE` |
| `--moe-backend` | vLLM | DeepSeek: `marlin`; GLM: `auto` (FlashInfer CuteDSL NVFP4) |
| `--enforce-eager` | GLM | CUDA Graph uitgeschakeld |
| `--language-model-only` | GLM | Visietoren uitgeschakeld |

## Bijlage D — Bronnen en gegevenskaart {#appendix-d}

**Externe bronnen**
- DeepSeek-V4-Flash-Vision-Exp: https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp
- DeepSeek-V4-Flash-Vision Runtime (community, SM110-gepatcht): https://huggingface.co/manateelazycat/DeepSeek-V4-Flash-Vision-Runtime
- FlashMLA: https://github.com/deepseek-ai/FlashMLA
- GLM-5.3-Flash-FP4-Local: https://huggingface.co/nvidia/GLM-5.3-Flash-FP4-Local
- GLM-5.3-Flash DFlash2 draft: https://huggingface.co/incoai/GLM-5.3-Flash-DFlash2
- vLLM PR #66897, #68299, #66882; FlashMLA PR #43; DeepGEMM PR #58
- NVIDIA Jetson Linux Developer Guide (`nvidia,tegra264-mgbe.yaml`)
- LLM Benchmark Tool: https://github.com/openzeka/llm-benchmark

**Projectgegevens en grafiekbestanden**
- `papers/jetson-agx-thor-multinode-tp2-inference/assets/make_charts.py` en `papers/jetson-agx-thor-multinode-tp2-inference/assets/*.png` (4 figuren)
- `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/DeepSeek-V4-Flash-Vision-Exp_results_TP2/`, `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/glm-5.3-flash-dflash2/`, `papers/jetson-agx-thor-multinode-tp2-inference/assets/raw/Qwen3.8-Flash-Next-NVFP4-DFlash2-TP2/` (ruwe CSV/JSON-benchmarkuitvoer)
