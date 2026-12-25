---
title: De 4×25GbE-poorten van de Jetson AGX Thor bonden zonder een kernelbuild, en NCCL ze laten gebruiken
parent: White Papers
nav_order: 27
lang: nl
page_id: jetson-agx-thor-4x25gbe-bonding-nccl
date: 2026-12-25
card_tag: "Technische gids"
description: >-
  De Linux-bondingmodule op de Jetson AGX Thor bouwen en laden vanuit de kernelheaders, de vier
  25GbE-poorten in één link combineren en NCCL zo instellen dat de overdrachten over alle vier de
  poorten lopen: gemeten netwerk- en NCCL-resultaten, en het effect op een TP=2-model.
permalink: /papers/jetson-agx-thor-4x25gbe-bonding-nccl/
last_modified_date: 2026-12-25
toc: true
---

> **Publicatiedatum:** december 2026
> **Reikwijdte:** De Linux-bondingmodule op de Jetson AGX Thor bouwen en laden zonder de kernel te flashen of opnieuw te bouwen, de vier 25GbE-MGBE-poorten combineren in één gebondende link, de instellingen waarmee NCCL over alle vier de poorten stuurt, en de gemeten resultaten.
> **Opmerking:** De meetresultaten gelden voor twee Jetson AGX Thor Developer Kits met de software en instellingen uit sectie 2. Beschouw de instellingen als uitgangspunt en meet opnieuw op uw eigen hardware en workload.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Samenvatting voor management {#executive-summary}

**Samenvatting voor management:** Op de Jetson AGX Thor zijn de vier 25GbE-poorten vier afzonderlijke interfaces, en de socket-overdracht van NCCL verstuurt via één ervan. De kernel bevat de bondingmodule niet, maar de module kan vanuit de kernelheaders worden gebouwd en tijdens runtime worden geladen; flashen of een kernelbuild is niet nodig. Met de vier poorten in één gebondende link haalt gewone TCP **65–66 Gbit/s** met 4 of meer verbindingen, tegen 17.2 Gbit/s op één poort. NCCL verdeelt zijn verkeer gelijkmatig over de vier poorten, maar bij de standaardinstellingen blijven grote overdrachten op ongeveer **1.9 GB/s**. Met één helperthread en meerdere sockets per thread haalt NCCL ongeveer **3.4 GB/s** op een build die een recente bugfix bevat. Het aantal threads verhogen maakt NCCL juist langzamer. Voor een TP=2-inferentiewerklast maakte de snellere NCCL-overdracht geen meetbaar verschil: de snelheid van het model bleef bij korte en bij lange prompts binnen 4%.

## 1. Beginpunt en probleem {#starting-point}

Twee Jetson AGX Thor Developer Kits zijn verbonden met vier directe kabels, poort tegen poort. Standaard heeft elke poort een eigen adres in een eigen subnet. De socket-overdracht van NCCL kiest één interface en gebruikt die voor elke overdracht. Alle vier de interfaces opnemen in `NCCL_SOCKET_IFNAME` verandert daar niets aan: NCCL meldt alle vier als bruikbaar, maar verstuurt alles via de eerste, en het aantal kanalen verhogen verdeelt het verkeer evenmin.

Op de testnodes droeg één poort 17.2 Gbit/s met acht parallelle TCP-streams, en NCCL zette 64 MB over in 30.9 ms (2.17 GB/s).

## 2. Testomgeving {#test-environment}

| Onderdeel | Waarde |
|---|---|
| Nodes | 2 × Jetson AGX Thor Developer Kit (compute capability 11.0), 14 CPU-cores |
| Besturingssysteem | Ubuntu 24.04.5 LTS, L4T R39.2.2, kernel `6.8.12-1029-tegra` |
| Vermogen | MAXN, kloksen vastgezet met `jetson_clocks` |
| Datanetwerk | 4 × 25GbE MGBE (`mgbe0_0`–`mgbe3_0`), directe kabels, poort tegen poort |
| Adressen na het bonden | Node 0: `bond0` = 192.168.10.10, node 1: `bond0` = 192.168.10.11 |
| Beheernetwerk | een apart wifi- of LAN-netwerk voor SSH en de API |
| Tools | `iperf3` 3.16, NCCL-microbenchmark geschreven met PyTorch 2.14 |

De instellingen voor interrupt-coalescing uit [4×25GbE-netwerk en NCCL-latentie-optimalisatie op Jetson AGX Thor]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }}) waren tijdens deze tests al op beide nodes toegepast. Daarom ligt de hier gemeten latentie voor kleine berichten dicht bij de afgestemde waarde uit dat paper.

## 3. De bondingmodule bouwen zonder een kernelbuild {#bonding-module}

De standaardkernel heeft geen bondingmodule, en de configuratie laat niet toe die in de kernel te bouwen. De kernelconfiguratie dwingt modulehandtekeningen niet af, waardoor een apart gebouwde module kan worden geladen. De kernel meldt er vervolgens een "module verification failed"-waarschuwing voor. De module werkt ondanks de waarschuwing.

De module wordt gebouwd vanuit de map `drivers/net/bonding` van de Linux 6.8.12-bronnen, tegen de geïnstalleerde kernelheaders.

```bash
# Fetch the bonding sources and the three headers into one directory, then build
# against the installed kernel headers.
make -C /lib/modules/$(uname -r)/build M=$PWD modules

# Load the module.
sudo insmod bonding.ko
lsmod | grep bonding
```

Twee details uit de build:

- De kernelheaders op het apparaat bevatten een nieuwere header `bonding.h` dan de 6.8.12-bronnen. De build stopt op een conflicterende declaratie van `bond_xdp_check`. De functie in `bond_main.c` hernoemen lost dat op.
- De build duurt enkele minuten. Er zijn `gcc` en `make` voor nodig, die op het apparaat zijn geïnstalleerd.

## 4. De vier poorten in één link combineren {#bonding-setup}

De poorten worden gecombineerd met NetworkManager. De bond krijgt het adres van de voormalige eerste poort, zodat het masteradres van een draaiende TP=2-opstelling gelijk blijft.

```bash
# On node 0 (node 1 uses 192.168.10.11).
sudo nmcli con add type bond con-name bond0 ifname bond0 \
  bond.options "mode=balance-rr,miimon=100" \
  ipv4.method manual ipv4.addresses 192.168.10.10/24 ipv6.method disabled
for n in 0 1 2 3; do
  sudo nmcli con add type ethernet con-name bond0-p$n ifname mgbe${n}_0 \
    master bond0 slave-type bond
done
sudo nmcli con up bond0
for n in 0 1 2 3; do sudo nmcli con up bond0-p$n; done
```

Instellingen en bijwerkingen:

- **Modus.** `balance-rr` verstuurt opeenvolgende pakketten via verschillende poorten. Met `802.3ad` en het standaard hashbeleid ging het NCCL-verkeer naar één poort.
- **MTU.** De bond aanmaken zet de MTU terug naar 1500 op de bond en naar 1466 op de poorten. Jumbo-frames moeten daarna opnieuw worden ingesteld: 8966 op de bond, wat 8932 op de poorten geeft.
- **Pakketverlies bij het opstarten.** Een ping-run direct nadat de bond was aangemaakt, liet pakketverlies zien. Nadat de link tot rust was gekomen, lieten runs met 100 pings geen verlies zien en ongeveer 0.07 ms.
- **Herstarts van NetworkManager.** De modus van een actieve bond wijzigen, of de bond verwijderen, liet NetworkManager op beide nodes herstarten. De beheerverbinding via wifi viel elke keer enkele seconden uit en kwam terug.
- **Achtergebleven profielen.** Elke herhaalde installatie laat verbindingsprofielen achter. Tijdens deze tests verzamelden zich ongeveer 20 profielbestanden op elke node.

## 5. Netwerkmetingen {#network-measurements}

Alle metingen zijn van node 1 naar node 0 over `bond0` gedaan.

| Meting | Resultaat |
|---|---|
| `iperf3`, 8 verbindingen, MTU 1500 | 45.6 Gbit/s |
| `iperf3`, 8 verbindingen, jumbo-frames | 65.3 Gbit/s |
| `iperf3`, 2 verbindingen, jumbo-frames | 54.2 Gbit/s |
| `iperf3`, 4 verbindingen, jumbo-frames | 64.9 Gbit/s |
| `iperf3`, 16 verbindingen, jumbo-frames | 66.0 Gbit/s |
| Ping, 100 pakketten | geen verlies, ongeveer 0.07 ms |
| Ping met pakketten van 8938 bytes, beide richtingen | geen verlies |

NCCL-verkeer wordt gelijkmatig over de vier poorten verdeeld: tijdens een lange overdracht droeg elke poort ongeveer 1 GB in 3 seconden.

## 6. Instellingen waarmee NCCL de vier poorten gebruikt {#nccl-settings}

Drie instellingen zijn van belang.

**De interfacenaam.** `NCCL_SOCKET_IFNAME=bond0` laat NCCL de gebondende link gebruiken. Het verkeer wordt daarna door de bond over de vier poorten verdeeld.

**Sockets en helperthreads.** De socket-overdracht van NCCL verstuurt normaal vanaf de hoofdthread via één socket. `NCCL_SOCKET_NTHREADS` en `NCCL_NSOCKS_PERTHREAD` voegen helperthreads en sockets toe. Deze instellingen moeten op beide nodes gelijk zijn.

**De NCCL-versie.** In uitgebrachte NCCL-versies kan de modus met helperthreads verkeerde resultaten geven of hangen (NCCL-issue #2499). De fix is op 18 december 2026 in de ontwikkelingtak van NCCL opgenomen en maakt op het moment van schrijven geen deel uit van een release. Voor deze test is een ontwikkelingsmomentopname met de fix gebouwd:

```bash
make -j14 src.build CUDA_HOME=/usr/local/cuda \
  NVCC_GENCODE='-gencode=arch=compute_110,code=sm_110'
```

De resulterende bibliotheek is in de containerimage over de geïnstalleerde NCCL gekopieerd. Tijdens de tests meldde NCCL versie 2.33.1.

```bash
-e NCCL_SOCKET_IFNAME=bond0
-e NCCL_SOCKET_NTHREADS=1 -e NCCL_NSOCKS_PERTHREAD=4
```

## 7. NCCL-metingen {#nccl-measurements}

Elke waarde komt uit één run; de standaardinstelling en de instelling 1×4 zijn twee keer gedraaid. Doorvoer in GB/s, alle all-reduce-overdrachten over `bond0` met jumbo-frames.

| Instelling (threads × sockets per thread) | 1 MB | 16 MB | 64 MB | 256 MB |
|---|---|---|---|---|
| Standaard | 1.62 / 1.57 | 1.94 / 1.88 | 1.89 / 1.92 | 1.87 / 1.95 |
| 1 × 2 | 1.97 | 3.48 | 3.47 | 3.26 |
| 1 × 4 | 1.56 / 1.71 | 3.41 / 3.45 | 3.46 / 3.43 | 3.32 |
| 1 × 8 | 1.59 | 2.80 | 3.16 | 3.19 |
| 2 × 2 | 1.52 / 1.58 | 1.87 / 2.78 | 3.31 / 3.32 | 3.34 / 3.09 |
| 2 × 4 | 1.51 | 1.43 | 1.75 | 2.96 |
| 4 × 1 | 1.39 | 1.32 | 1.18 | 1.41 |
| 4 × 4 | 1.56 | 0.72 | 0.65 | 0.66 |
| 8 × 2 | 1.50 | 0.39 | 0.67 | 0.49 |

- **Eén helperthread geeft de hoogste doorvoer.** Met 1×2 of 1×4 duurt een overdracht van 64 MB ongeveer 3.4 GB/s, 1.8 keer de standaardinstelling.
- **Meer helperthreads vertragen de overdracht.** 4×4 en 8×2 zijn langzamer dan de standaardinstelling.
- **Kleine berichten veranderen niet.** Een overdracht van 4 KB duurde met elke instelling 106–132 µs.
- **Correctheid.** Elke run vergeleek de gereduceerde tensor met een verwachte waarde, met wisselende berichtgroottes. In geen van de negen instellingen is een verkeerde waarde gevonden.
- **Nog steeds onder gewone TCP.** De beste waarde ligt op ongeveer 43% van de 8 GB/s die gewone TCP op dezelfde link haalde.

Ter vergelijking is de Gloo-backend van PyTorch op dezelfde link met zijn standaardinstellingen gemeten. Hij had 808 µs nodig voor een overdracht van 4 KB op de GPU en 1.03 GB/s voor 64 MB, beide langzamer dan NCCL.

## 8. Effect op een TP=2-inferentiewerklast {#inference-workload}

GLM-5.3-Flash draaide met TP=2 op de twee nodes over `bond0`, met NCCL 2.33.1. Korte prompts zijn gemeten met de opensource [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark): 128 inputtokens, 128 outputtokens, één warming-up en 10 meetrondes, geen mislukte verzoeken. Totale outputdoorvoer in tokens per seconde:

| Gelijktijdigheid | Standaard, één poort, NCCL 2.31.2 (24 december) | 1×2, NCCL 2.33.1 | 1×4, NCCL 2.33.1 |
|---|---|---|---|
| 1 | 25.9 | 26.9 | 26.5 |
| 2 | 37.3 | 36.1 | 37.3 |
| 4 | 49.8 | 51.5 | 52.1 |
| 8 | 63.3 | 64.3 | 63.9 |

De tijd tot de eerste token lag bij alle drie de runs in hetzelfde bereik: 403–429 ms bij gelijktijdigheid 1, en 4.5–4.6 s bij gelijktijdigheid 8.

Lange prompts zijn met een apart script gemeten: een chatprompt, 16 outputtokens, drie herhalingen per lengte met telkens een andere tekst. Tussen de twee runs is de service met de standaardinstelling herstart.

| Promptlengte | 1×4 | Standaard |
|---|---|---|
| ongeveer 14,000 tokens | 12.15 / 11.06 / 10.77 s | 12.30 / 11.48 / 11.45 s |
| ongeveer 28,000 tokens | 22.16 / 23.34 / 21.95 s | 24.10 / 23.18 / 23.43 s |

- **Geen meetbaar verschil.** Voor 14,000 en 28,000 tokens is het gemiddelde verschil kleiner dan 4%, en de bereiken van de herhalingen overlappen.
- **Prefill-doorvoer** was in beide runs ongeveer 1,200–1,300 tokens per seconde.
- **Korte prompts van ongeveer 7,000 tokens zijn niet vergelijkbaar.** De herhalingen van deze runs liepen sterk uiteen (3.3 tot 11.1 s met 1×4, 6.8 tot 19.4 s met de standaardinstelling). De oorzaak is niet gevonden.
- **De standaardrun is een referentie van een andere dag.** Die is op één poort met een oudere NCCL-versie genomen.

De overdrachtssnelheid van NCCL is tussen de twee instellingen bijna verdubbeld, en de snelheid van het model veranderde niet. De overdrachtssnelheid van NCCL is voor deze werklast dus niet de beperking.

## 9. Grenzen en aandachtspunten {#limits}

- **Niet persistent.** De bond en de module komen niet terug na een herstart. Een service die voor `bond0` is geconfigureerd, start pas als de bond opnieuw is ingesteld.
- **Instabiliteit van NetworkManager.** De bond opnieuw configureren liet NetworkManager tijdens deze tests meerdere keren herstarten. Controleer de verbinding na elke wijziging.
- **Uitgebrachte NCCL-versies.** De modus met helperthreads is getest met een ontwikkelingsbuild die de fix voor #2499 bevat. Hij is niet met een uitgebrachte versie getest.
- **TCP-hertzendingen en CPU-belasting zijn niet gemeten** tijdens NCCL-overdrachten. Welke van de twee de instelling 4×4 begrenst, is daarom niet bekend.
- **Pakketvolgorde die door elkaar raakt, is gemeld** voor de standaard netwerkdriver op de Jetson AGX Thor (NVIDIA-forumtopic 388914). Het is hier niet gemeten.
- **Enkele runs.** De meeste NCCL-waarden komen uit één run. Waarden die 20–30% uit elkaar liggen, vallen binnen de run-tot-run-variatie die op deze nodes is gezien.

## 10. Problemen oplossen {#troubleshooting}

| Symptoom | Oorzaak en oplossing |
|---|---|
| `No supported CUDA architectures found` bij het bouwen van NCCL | Stel `NVCC_GENCODE` in voor compute capability 11.0, zoals in sectie 6. |
| NCCL gebruikt één poort ondanks vier opgegeven namen | Gebruik de gebondende link met `NCCL_SOCKET_IFNAME=bond0`. |
| NCCL is langzamer met meer threads | Gebruik één helperthread. Meer threads vertraagden in deze tests elke overdracht. |
| Een service die voor `mgbe0_0` is geconfigureerd, verbindt niet | De poort heeft in de bond geen eigen adres. Stel de interfacenaam in op `bond0`, of verwijder de bond. |
| De container stopt meteen met een `sleep`-melding | De image start standaard met `sleep`. Start hem met `--entrypoint vllm`. |
| Jumbo-frames werken niet meer | De bond aanmaken heeft de MTU teruggezet. Stel op de bond opnieuw 8966 in. |
| Ping toont pakketverlies | Direct na een wijziging is dat korte tijd te verwachten. Blijft het bestaan, controleer dan de staat van de bond en de poortprofielen. |

## 11. Verwijzingen {#references}

- [4×25GbE-netwerk en NCCL-latentie-optimalisatie op Jetson AGX Thor]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }})
- [Multi-Node LLM-inferentie op de Jetson AGX Thor]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/' | relative_url }})
- [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark)
- NCCL-issue #2499 en pull request #2507: <https://github.com/NVIDIA/nccl/issues/2499>
- NVIDIA Developer Forums, topic 347821 (limiet per poort op de 25GbE-poorten): <https://forums.developer.nvidia.com/t/347821>
- NVIDIA Developer Forums, topic 388914 (pakketvolgorde): <https://forums.developer.nvidia.com/t/388914>
