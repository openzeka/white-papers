---
title: Installatiehandleiding voor de DGX Spark HPC Developer Kit
parent: White Papers
nav_order: 10
lang: nl
page_id: dgx-spark-hpc-developer-kit-setup
date: 2026-12-02
card_tag: "Clusterinstallatie"
description: >-
  Installatie van een AI-cluster zonder switch voor de DGX Spark HPC Developer Kit:
  vier DGX Sparks in een ring bekabeld, managementnetwerk, ringadressering, RDMA-tests,
  sparkrun en een TP4-model met de NCCL-instellingen voor de ring.
permalink: /papers/dgx-spark-hpc-developer-kit-setup/
last_modified_date: 2026-12-02
toc: true
---

## Inhoudsopgave

- [Architectuuroverzicht](#architectuuroverzicht)
- [Vereisten](#vereisten)
- [Voorbereiding van de DGX Spark-nodes](#voorbereiding-van-de-dgx-spark-nodes)
  - [Updates van systeem en firmware](#updates-van-systeem-en-firmware)
  - [Docker-configuratie](#docker-configuratie)
- [Aansluiting van het managementnetwerk (10GbE)](#aansluiting-van-het-managementnetwerk-10gbe)
- [Fysieke aansluiting van het compute-netwerk (200GbE QSFP)](#fysieke-aansluiting-van-het-compute-netwerk-200gbe-qsfp)
- [sparkrun installeren op de Spark-nodes](#sparkrun-installeren-op-de-spark-nodes)
  - [Configuratie van gebruiker en SSH](#configuratie-van-gebruiker-en-ssh)
  - [Installatie van sparkrun](#installatie-van-sparkrun)
- [Configuratie van het ringnetwerk](#configuratie-van-het-ringnetwerk)
- [Snelheidstests en RDMA-tests](#snelheidstests-en-rdma-tests)
- [Modellen draaien met sparkrun](#modellen-draaien-met-sparkrun)
- [Resultaten en verificatie](#resultaten-en-verificatie)
- [Probleemoplossing](#probleemoplossing)

<div class="product-card" markdown="1">
<div class="product-card-image">
<img src="{{ '/papers/dgx-spark-hpc-developer-kit-setup/images/dgx-spark-hpc-developer-kit-500x500.webp' | relative_url }}" alt="NVIDIA DGX Spark HPC Developer Kit" />
</div>
<div class="product-card-body">
<h3>NVIDIA DGX Spark HPC Developer Kit</h3>
<p>4 DGX Spark-nodes, rechtstreeks in een ring bekabeld, 200GbE RoCEv2 RDMA zonder snelle switch en sparkrun-clusterbeheer voor tensorparallelle AI-inferentie.</p>
{% include company/product-button.html product="dgx-spark-hpc-developer-kit" %}
</div>
</div>

Dit document beschrijft de volledige installatie- en configuratiestappen voor de DGX Spark HPC Developer Kit: vier NVIDIA DGX Spark-nodes, elk rechtstreeks met zijn twee buren verbonden in een ring, zonder snelle netwerkswitch. Het cluster gebruikt de **sparkrun**-toolkit om gedistribueerde AI-workloads en de uitvoering van modellen te beheren.

Het document behandelt de voorbereiding van het managementnetwerk, de ringbekabeling van de ConnectX-7 QSFP-poorten, de ringadressering, RoCEv2/RDMA-tests, SSH-toegang, het draaien van een model met tensorparallellisme over alle vier Sparks (TP4) en de statuscontroles van het cluster. Waarom een ring van vier kabels volstaat voor tensorparallelle inferentie, en hoe die zich verhoudt tot een 200 Gb/s-switch, leest u in [TP4-inferentie op vier DGX Sparks zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}).

## Architectuuroverzicht

| Component | Beschrijving |
| :---- | :---- |
| **DGX Spark × 4** | Elk met een ConnectX-7-adapter met twee 200GbE QSFP-poorten; de ring gebruikt ze allebei |
| **DGX Spark Bundle Cable × 4** | Eén kabel tussen elk paar naburige Sparks |
| **sparkrun** | Toolkit voor clusterbeheer, SSH-mesh en het draaien van modellen |
| **spark-vllm-docker `setup-cluster.sh`** | Wijst de ringadressen toe aan de ConnectX-7-interfaces |

Poort 0 van elke Spark wordt verbonden met poort 1 van de volgende Spark, en de laatste Spark sluit de ring naar de eerste. Elke kabel draagt ongeveer 200 Gb/s RDMA-bandbreedte. Tussen Spark 1 en Spark 3, en tussen Spark 2 en Spark 4, ligt geen kabel; tensorparallellisme heeft die verbindingen niet nodig.

## Vereisten

**Hardware**

* 4× NVIDIA DGX Spark-systemen
* 4× DGX Spark Bundle Cable (meegeleverd met de kit)
* Cat6-kabels en per Spark een vrije RJ45-poort op uw bestaande netwerk (managementnetwerk)

**Software en besturingssysteem**

* DGX OS (vooraf geïnstalleerd op elk Spark-systeem)
* Internettoegang (voor pakketten, updates en het image van het model)

**Kennis en toegang**

* Basiskennis van de Linux-opdrachtregel
* Fysieke toegang tot alle apparaten (voor het aansluiten van de kabels)

**Installatie van DGX Spark OS**

U kunt de volgende video gebruiken voor de installatie van DGX Spark OS:

[NVIDIA DGX Spark Kurulumu Part 1](https://www.youtube.com/watch?v=-z8GqGKDyXE)

## **Voorbereiding van de DGX Spark-nodes**

Zorg ervoor dat alle Spark-systemen de nieuwste software- en firmwareversies draaien voordat u verdergaat met de fysieke verbindingen en de netwerkconfiguratie. Een aanzienlijk deel van de prestatieproblemen die tijdens de installatie optreden, komt voort uit verouderde drivers, ontbrekende updates of incompatibele firmware.

De volgende stappen moeten op alle vier de Spark-systemen worden uitgevoerd.

### **Updates van systeem en firmware**

Werk eerst de pakketten van het besturingssysteem bij:

```bash
sudo apt update
sudo apt dist-upgrade
```

Werk daarna de systeemfirmware bij:

```bash
sudo fwupdmgr refresh --force
sudo fwupdmgr upgrade
```

Controleer in het DGX Dashboard of er updates beschikbaar zijn en installeer deze als dat het geval is:

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/01-dgx-dashboard.png' | relative_url }})

Start het systeem opnieuw op nadat de updates zijn voltooid:

```bash
sudo reboot
```

Verouderde firmwareversies kunnen de verbindingen onder hun verwachte snelheid houden. Daarom wordt aanbevolen om als eerste stap alle systemen bij te werken.

### **Docker-configuratie**

Om de containergebaseerde tools die in de volgende stappen worden gebruikt zonder sudo te kunnen draaien, worden op elke Spark de post-installatiestappen van Docker uitgevoerd.

Voeg eerst de huidige gebruiker toe aan de Docker-groep:

```bash
sudo groupadd docker
sudo usermod -aG docker $USER
newgrp docker
```

Controleer de configuratie met de volgende test:

```bash
docker run hello-world
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/02-docker-hello.png' | relative_url }})

Als de opdracht met succes wordt uitgevoerd en Docker de voorbeeldcontainer kan starten, is bevestigd dat de benodigde voorbereiding voor de containergebaseerde tools in de volgende stappen voltooid is.

**De storage driver controleren**

Controleer de storage driver van Docker op alle Spark-nodes. De uitvoer van `docker info` moet als Storage Driver `overlayfs` tonen. Toont deze `overlay2` of een andere storage driver, configureer Docker dan om de containerd-snapshotter (`overlayfs`) te gebruiken en start de Docker-service opnieuw, zodat alle nodes dezelfde runtime-omgeving hebben.

Controleer de huidige storage driver met de volgende opdracht:

{% raw %}
```bash
docker info -f 'Driver={{.Driver}} DriverStatus={{.DriverStatus}} DockerRootDir={{.DockerRootDir}}'
```
{% endraw %}

Als de uitvoer `overlay2` toont, past u de volgende configuratie toe:

```bash
sudo tee /etc/docker/daemon.json >/dev/null <<'EOF'
{
  "features": {
    "containerd-snapshotter": true
  }
}
EOF

sudo systemctl restart docker
```

Voer dezelfde controleopdracht opnieuw uit en bevestig dat de storage driver `overlayfs` is.

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/03-docker-storage.png' | relative_url }})

## Aansluiting van het managementnetwerk (10GbE)

De kit bevat geen switch: het managementnetwerk gebruikt uw bestaande netwerk. Sluit de 10GbE-ethernetpoort van elke DGX Spark met een Cat6-kabel aan op een RJ45-poort van uw switch of router. Controleer na het aansluiten of de linkindicator van de poort brandt.

Alle vier Sparks moeten in hetzelfde managementnetwerk zitten. Naast SSH-toegang loopt ook de opstarthandshake van de inferentie-engine over dit netwerk, omdat geen enkele ringkabel alle vier Sparks bereikt.

Open een terminal op het bureaublad van de Spark en controleer of het apparaat een IP-adres heeft gekregen:

```bash
ip addr show
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/04-ip-addr.png' | relative_url }})

Als u, zoals in het voorbeeld, een IP-adres op de 10GbE-interface (`enP7s7`) ziet, is SSH-toegang via het managementnetwerk beschikbaar. Als er geen IP-adres is toegewezen, wijs er dan handmatig een toe via het bureaublad van DGX OS:

1. Klik op het netwerkpictogram in de rechterbovenhoek → selecteer Wired Settings
2. Klik op het tandwielpictogram (⚙) naast de betreffende 10GbE-verbinding
3. Ga naar het tabblad IPv4
4. Wijzig Method in Manual
5. Voer de volgende gegevens in:
- Address: 192.168.1.153 (verschillend voor elke Spark, bijv. .148, .157, .166 — pas dit aan uw netwerk aan)
- Netmask: 255.255.255.0
- Gateway: 192.168.1.1 (indien beschikbaar, laat het veld anders leeg)
- DNS: 1.1.1.1,8.8.8.8
6. Klik op Apply en schakel de verbinding uit en weer in

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/05-wired-settings.png' | relative_url }})

Als er internettoegang is, is de 10GbE-managementverbinding gereed. Herhaal dezelfde stappen op de andere drie Spark-systemen en wijs elk daarvan een ander IP-adres toe.

**Controle van de verbinding tussen de nodes**

Controleer of alle Spark-systemen elkaar via het managementnetwerk kunnen zien. Ping vanaf Spark 1 de andere Sparks:

```bash
ping -c 4 192.168.1.148
ping -c 4 192.168.1.157
ping -c 4 192.168.1.166
```

Als alle pings slagen, is het managementnetwerk gereed en kunnen alle nodes met elkaar communiceren.

## Fysieke aansluiting van het compute-netwerk (200GbE QSFP)

In deze opstelling is elke Spark via zijn twee ConnectX-7 QSFP-poorten verbonden met zijn twee buren, zodat een ring van vier kabels ontstaat. Gezien vanaf de achterkant van een Spark is **poort 0** de QSFP-poort die het dichtst bij de RJ45-ethernetpoort zit, en **poort 1** de poort die verder weg zit.

**Kabelplan**

Nummer de Sparks van 1 tot en met 4 in de volgorde waarin u ze bekabelt; Spark 1 is het hoofdknooppunt. Verbind poort 0 van elke Spark met poort 1 van de volgende:

| Kabel | Bron | Bestemming |
| ----- | ----- | ----- |
| 1 | Spark1 Port0 | Spark2 Port1 |
| 2 | Spark2 Port0 | Spark3 Port1 |
| 3 | Spark3 Port0 | Spark4 Port1 |
| 4 | Spark4 Port0 | Spark1 Port1 |

![De ring van vier Sparks: poort 0 naar poort 1 van de volgende Spark, twee subnetten per kabel]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/topology.png' | relative_url }})

**Start na het bekabelen alle vier Sparks opnieuw op, met alle kabels al aangesloten.** DGX OS schakelt een ConnectX-7 uit die bij het opstarten geen kabel heeft. Een poort die zijn kabel krijgt terwijl de Spark draait, maakt verbinding op 200 Gb/s, maar verzendt tot de volgende herstart slechts ongeveer 13 Gb/s.

## sparkrun installeren op de Spark-nodes

### Configuratie van gebruiker en SSH

Nadat de netwerkconfiguratie is voltooid, moet op alle nodes een gemeenschappelijke gebruiker worden aangemaakt, zodat de Spark-systemen zonder wachtwoord met elkaar kunnen communiceren. sparkrun gebruikt deze gebruiker om via SSH verbinding te maken met alle nodes en de clusterbeheertaken uit te voeren.

**Hostnamen instellen**
Geef elke Spark een unieke hostnaam. Dit is essentieel voor het beheer van SSH known_hosts, voor loganalyse en om de nodes van het cluster te kunnen volgen:

```bash
# On Spark 1:
sudo hostnamectl set-hostname spark1

# On Spark 2:
sudo hostnamectl set-hostname spark2

# On Spark 3:
sudo hostnamectl set-hostname spark3

# On Spark 4:
sudo hostnamectl set-hostname spark4
```

**Een gedeelde gebruiker aanmaken**
Op alle Spark-systemen moet dezelfde gebruikersnaam worden aangemaakt. In dit document wordt de gebruikersnaam `nvidia` gebruikt. Voer de volgende opdrachten uit op alle vier de Spark-systemen:

```bash
sudo useradd -m nvidia
sudo usermod -aG sudo nvidia
sudo passwd nvidia
```

Gebruik op alle systemen hetzelfde wachtwoord — dat vereenvoudigt het beheer. Tijdens het opzetten van de SSH-mesh door sparkrun wordt dit wachtwoord bij de eerste verbinding gevraagd; daarna neemt authenticatie op basis van sleutels het over.

**Sudo zonder wachtwoord configureren**

sparkrun en het hulpprogramma voor de ring voeren opdrachten uit met sudo. Om te voorkomen dat er telkens om een wachtwoord wordt gevraagd, moet sudo zonder wachtwoord worden geconfigureerd:

```bash
echo "nvidia ALL=(ALL) NOPASSWD:ALL" | sudo tee /etc/sudoers.d/nvidia
sudo chmod 440 /etc/sudoers.d/nvidia
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/07-passwordless-sudo.png' | relative_url }})

### Installatie van sparkrun

De installatie wordt op Spark 1 uitgevoerd onder het gebruikersaccount `nvidia`.

```bash
su - nvidia
```

Installeer eerst het pakket `uv`:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc
```

Installeer daarna sparkrun:

```bash
uvx sparkrun setup
```

Beantwoord de vragen tijdens de installatie:

1. Voer de management-IP-adressen van de vier Sparks in **in de volgorde van de bekabeling**, met Spark 1 eerst
2. Geef het cluster een naam
3. Voer `nvidia` in als SSH-gebruikersnaam (aangemaakt in de vorige stap)
4. Kies Y voor de MESH-installatie
5. Antwoord **N** op "Configure CX7 networking?". De ringadressen worden in de volgende sectie toegewezen: de eigen ringoptie van sparkrun is bedoeld voor drie Sparks.
6. Antwoord Y op "Add 'nvidia' to the docker group on all hosts?"
7. Antwoord Y op "Install sudoers entries?"
8. Antwoord Y op "Install earlyoom?"
9. Wanneer het bericht "Setup complete" verschijnt, is de installatie met succes voltooid

## Configuratie van het ringnetwerk

De ring heeft twee subnetten per kabel nodig, één voor elk van de twee PCIe-helften van een ConnectX-7-poort, dus in totaal acht. Het installatiehulpprogramma van [spark-vllm-docker](https://github.com/eugr/spark-vllm-docker), dat ook de playbook [Connect Multiple DGX Sparks](https://build.nvidia.com/spark/connect-multiple-sparks/overview) van NVIDIA gebruikt, wijst ze in één keer toe. Voer op Spark 1 uit, met de vier managementadressen in de volgorde van de bekabeling:

```bash
git clone https://github.com/eugr/spark-vllm-docker.git
cd spark-vllm-docker
./setup-cluster.sh 192.168.1.153 192.168.1.148 192.168.1.157 192.168.1.166 --topology ring --dry-run
```

De dry run toont het plan zonder iets te wijzigen. Controleer of de ringvolgorde overeenkomt met uw bekabeling:

```
Topology: ring; MTU: 9000; current user: nvidia
Cabling: port 0 of each listed node -> port 1 of the next, including the closing cable.
Ring order: 192.168.1.153 -> 192.168.1.148 -> 192.168.1.157 -> 192.168.1.166 -> 192.168.1.153

192.168.1.153:
  enp1s0f0np0: 10.20.0.11/24
  enP2p1s0f0np0: 10.20.1.11/24
  enp1s0f1np1: 10.20.6.11/24
  enP2p1s0f1np1: 10.20.7.11/24
...
Dry run complete; no persistent configuration was changed.
```

Pas daarna de configuratie toe en voer de controles van het hulpprogramma uit:

```bash
./setup-cluster.sh 192.168.1.153 192.168.1.148 192.168.1.157 192.168.1.166 --topology ring --yes
./setup-cluster.sh --doctor --dry-run
```

Het hulpprogramma schrijft de adressen op elke Spark naar `/etc/netplan/98-spark-vllm-docker.yaml`, stelt MTU 9000 in op de ConnectX-7-interfaces en richt SSH zonder wachtwoord in tussen alle vier Sparks. Het houdt ook een herstellogboek bij: `./setup-cluster.sh --restore` maakt de configuratie ongedaan. De controle moet eindigen met:

```
Doctor: all saved configuration, CX7 links, SSH, and Docker checks passed.
```

Mislukt de controle, dan zijn de Sparks waarschijnlijk niet in de volgorde van de bekabeling opgegeven.

## Snelheidstests en RDMA-tests

In deze stap controleren we of elke ringkabel werkt en of de RDMA-communicatie via RoCEv2 naar verwachting presteert. De tests worden uitgevoerd tussen naburige Spark-systemen.

**Referentie voor IP-toewijzing**
Hieronder staan de IP-adressen die het installatiehulpprogramma heeft toegewezen. Uw managementadressen zijn anders; de ringadressen volgen hetzelfde patroon:

| Spark | Management (enP7s7) | enp1s0f0np0 | enp1s0f1np1 | enP2p1s0f0np0 | enP2p1s0f1np1 |
| ----- | ----- | ----- | ----- | ----- | ----- |
| Spark 1 | 192.168.1.153 | 10.20.0.11 | 10.20.6.11 | 10.20.1.11 | 10.20.7.11 |
| Spark 2 | 192.168.1.148 | 10.20.2.12 | 10.20.0.12 | 10.20.3.12 | 10.20.1.12 |
| Spark 3 | 192.168.1.157 | 10.20.4.13 | 10.20.2.13 | 10.20.5.13 | 10.20.3.13 |
| Spark 4 | 192.168.1.166 | 10.20.6.14 | 10.20.4.14 | 10.20.7.14 | 10.20.5.14 |

Elke kabel heeft twee subnetten (in totaal acht):

- Kabel 1 (Spark 1 → Spark 2): 10.20.0.0/24 + 10.20.1.0/24
- Kabel 2 (Spark 2 → Spark 3): 10.20.2.0/24 + 10.20.3.0/24
- Kabel 3 (Spark 3 → Spark 4): 10.20.4.0/24 + 10.20.5.0/24
- Kabel 4 (Spark 4 → Spark 1): 10.20.6.0/24 + 10.20.7.0/24

De onderstaande tests gebruiken kabel 1; herhaal ze voor de andere drie kabels met de bijbehorende adressen.

**IP- en MTU-test**
Test vanaf Spark 1 de connectiviteit en jumboframes door Spark 2 te pingen:

```bash
# On Spark 1:
ping -c 4 10.20.0.12
ping -M do -s 8972 -c 4 10.20.0.12
```

De eerste ping test de basisconnectiviteit; de tweede test een MTU van 9000 bytes. `-M do` verhindert fragmentatie — als het pakket niet wegvalt, werkt MTU 9000 end-to-end.

Herhaal dit voor het tweede subnet:

```bash
ping -c 4 10.20.1.12
ping -M do -s 8972 -c 4 10.20.1.12
```

**TCP-doorvoertest (iperf3)**
Meet de basisbandbreedte over de Ethernet/IP-laag. Deze test is geen RDMA — hij gebruikt TCP, waarbij de CPU betrokken is.

```bash
# On Spark 2 (server):
iperf3 -s
# On Spark 1 (client):
iperf3 -c 10.20.0.12 -P 8 -t 30
```

`-P 8` betekent acht parallelle streams, `-t 30` een testduur van dertig seconden. Verwacht resultaat: in totaal ~100-120 Gbps doorvoer.

Opmerking: installeer iperf3 als het nog niet is geïnstalleerd:

```bash
sudo apt install iperf3
```

**RDMA-apparaten identificeren**
Toon de namen van de RDMA-apparaten:

```bash
ibdev2netdev
```

Voorbeelduitvoer:

```
rocep1s0f0 port 1 ==> enp1s0f0np0 (Up)
rocep1s0f1 port 1 ==> enp1s0f1np1 (Up)
roceP2p1s0f0 port 1 ==> enP2p1s0f0np0 (Up)
roceP2p1s0f1 port 1 ==> enP2p1s0f1np1 (Up)
```

Alle vier apparaten moeten op elke Spark `Up` zijn: twee zijn gericht op de volgende Spark (poort 0) en twee op de vorige (poort 1).

**RDMA-schrijftest (ib_write_bw)**
Meet de bandbreedte van RDMA-schrijfbewerkingen via RoCEv2. Hiermee wordt directe geheugenoverdracht zonder betrokkenheid van de CPU getest.

**Subnet 10.20.0.0/24:**
Op Spark 2 (server):

```bash
ib_write_bw -d rocep1s0f1 -F --report_gbits
```

Op Spark 1 (client):

```bash
ib_write_bw -d rocep1s0f0 -F --report_gbits 10.20.0.12
```

Verwacht resultaat: ~100-111 Gbps.

**Subnet 10.20.1.0/24:**
Op Spark 2 (server):

```bash
ib_write_bw -d roceP2p1s0f1 -F --report_gbits
```

Op Spark 1 (client):

```bash
ib_write_bw -d roceP2p1s0f0 -F --report_gbits 10.20.1.12
```

Verwacht resultaat: ~100-111 Gbps.

Als beide interfaces ~100 Gbps leveren, draagt elke kabel in totaal ~200 Gbps RDMA-bandbreedte.

**RDMA-leestest (ib_read_bw)**
Meet de bandbreedte van RDMA-leesbewerkingen:

**Subnet 10.20.0.0/24:**
Op Spark 2 (server):

```bash
ib_read_bw -d rocep1s0f1 -F --report_gbits
```

Op Spark 1 (client):

```bash
ib_read_bw -d rocep1s0f0 -F --report_gbits 10.20.0.12
```

Verwacht resultaat: ~95-110 Gbps.

**Subnet 10.20.1.0/24:**
Op Spark 2 (server):

```bash
ib_read_bw -d roceP2p1s0f1 -F --report_gbits
```

Op Spark 1 (client):

```bash
ib_read_bw -d roceP2p1s0f0 -F --report_gbits 10.20.1.12
```

Verwacht resultaat: ~95-110 Gbps.

**RDMA-latentietest (ib_write_lat)**
Op Spark 2 (server):

```bash
ib_write_lat -d rocep1s0f1
```

Op Spark 1 (client):

```bash
ib_write_lat -d rocep1s0f0 10.20.0.12
```

Verwacht resultaat: een latentie van ~1-3 microseconden.

## Modellen draaien met sparkrun

In deze stap draaien we via sparkrun een inferentieworkload over meerdere nodes om te controleren of het cluster end-to-end werkt.

**Model en recipe**
Voor deze test draait het model DeepSeek-V4.1-Flash-1017 met vLLM, met tensorparallellisme over alle vier Sparks (TP4). Op de ring bevat de sectie `env` van het recipe een blok NCCL-instellingen dat alle communicatie op de verbindingen tussen buren houdt:

- alle vier RDMA-apparaten (`NCCL_IB_HCA`), met subnetbewuste routering, zodat elke peer wordt bereikt via de kabel die ernaartoe leidt;
- de ring-all-reduce (`NCCL_ALGO=Ring`), omdat het boomalgoritme van NCCL een verbinding tussen Spark 1 en Spark 3 nodig zou hebben;
- lui verbinden (`NCCL_CUMEM_ENABLE=1`, `NCCL_RUNTIME_CONNECT=1`), zodat NCCL bij het opstarten nooit probeert de tegenoverliggende Spark te bereiken;
- de opstarthandshake via het managementnetwerk (`enP7s7`).

Wat elke instelling doet, staat in sectie 8 van [TP4-inferentie op vier DGX Sparks zonder switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}). Hetzelfde blok werkt ook met andere recipes voor vLLM en SGLang.

**Het model draaien**
Sla het volgende YAML-bestand op Spark 1 op als *deepseek-v4.1-flash-ring.yaml*:

{% raw %}
```yaml
recipe_version: '1'
model: deepseek-ai/DeepSeek-V4.1-Flash-1017
runtime: vllm-distributed
min_nodes: 4
container: registry.cordata.ai/spark-cluster/vllm-dsv41:latest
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

Start daarna het model:

```bash
sparkrun run deepseek-v4.1-flash-ring.yaml
```

**SSH-autorisatiefout oplossen**
Als u na het uitvoeren van de opdracht een autorisatiegerelateerde fout krijgt wanneer sparkrun verbinding probeert te maken met zichzelf, gebruik dan de volgende opdracht en voer sparkrun opnieuw uit:

```bash
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys
```

**Controleren of het model gereed is**
Controleer op Spark 1 de NCCL-regels van het opstarten:

{% raw %}
```bash
c=$(docker ps --format '{{.Names}}' | grep sparkrun | head -1)
docker exec $c grep -E "NCCL version|NET/IB : Using|Init COMPLETE|ibv_modify_qp" /tmp/sparkrun_serve.log
```
{% endraw %}

De uitvoer moet de NCCL-versie (2.30.7), `NET/IB : Using` met alle vier RDMA-apparaten en `Init COMPLETE` tonen, en geen regels met `ibv_modify_qp`. Wanneer het model start, ziet u het bericht "Application startup complete."; dit geeft aan dat het model klaar is voor gebruik.

**Benchmarkresultaten**
De mediane waarden uit tests op de ring met de [benchmarktool](https://github.com/openzeka/llm-benchmark) (prompts van 128 tokens, antwoorden van 128 tokens, tien rondes per niveau) op het op deze manier uitgerolde model zijn als volgt:

| Gelijktijdige verzoeken | TTFT (ms) | Token/s | Latentie (s) | Doorvoer (RPS) |
| ----- | ----- | ----- | ----- | ----- |
| 1 | 343 | 29.37 | 4.36 | 0.23 |
| 2 | 437 | 19.83 | 6.46 | 0.16 |
| 4 | 619 | 12.22 | 10.47 | 0.10 |
| 8 | 821 | 8.25 | 15.51 | 0.07 |

## Resultaten en verificatie

Door de stappen in dit document te volgen, wordt een volledig functioneel DGX Spark AI-cluster opgezet dat uit de volgende componenten bestaat:

| Component | Status | Verificatiemethode |
| :---- | :---- | :---- |
| Managementnetwerk (10GbE) | Gereed | Ping tussen de nodes geslaagd |
| Ringnetwerk (4 × 200GbE QSFP) | Gereed | `setup-cluster.sh --doctor` geslaagd; ib_write_bw ~100-111 Gbps per subnet |
| RoCEv2 / RDMA | Gereed | ib_write_lat ~1-3 µs |
| sparkrun-cluster | Gereed | sparkrun setup voltooid |
| NCCL op de ring | Gereed | Alle vier RDMA-apparaten en `Init COMPLETE` in het opstartlogboek |
| Modelservice | Gereed | Bericht "Application startup complete." |

**Samenvatting van de statuscontrole van het cluster**

U kunt de volgende controles uitvoeren om te verifiëren dat de installatie voltooid is:

1. **Managementnetwerk:** Kunnen alle nodes elkaar pingen?
2. **Ringbekabeling:** Slaagt `setup-cluster.sh --doctor --dry-run`?
3. **Compute-netwerk:** Levert elk subnet ~100 Gbps in de test `ib_write_bw`?
4. **MTU:** Slaagt de test `ping -M do -s 8972` zonder pakketverlies op elk subnet?
5. **sparkrun-mesh:** Werkt SSH-toegang zonder wachtwoord naar alle nodes?
6. **Model:** Komen de benchmarkresultaten overeen met de tabel hierboven?

Als alle controles slagen, is het cluster gereed voor AI-workloads.

## Probleemoplossing

**De storage driver van Docker toont `overlay2`**

Als u `overlay2` ziet in de uitvoer van `docker info`, voeg dan de feature `containerd-snapshotter` toe aan het bestand `/etc/docker/daemon.json` en start Docker opnieuw (zie Docker-configuratie).

**`setup-cluster.sh --doctor` mislukt**

Controleer of de vier managementadressen in de volgorde van de bekabeling zijn opgegeven (Spark 1 poort 0 → Spark 2 poort 1, enzovoort) en of alle vier kabels goed vastzitten. Maak de configuratie ongedaan met `./setup-cluster.sh --restore`, corrigeer de volgorde en voer de installatie opnieuw uit.

**Jumboframetest met `ping -M do` mislukt**

Controleer of de MTU-waarden van de CX7-interfaces op alle Sparks op 9000 zijn ingesteld: `ip link show`.

**Lage RDMA-bandbreedte (ongeveer 13 Gbps)**

Een poort die is bekabeld terwijl de Spark draaide, verzendt slechts ongeveer 13 Gbps. Start de Spark opnieuw op met de kabels aangesloten en herhaal de test.

**Lage RDMA-bandbreedte (onder ~100 Gbps)**

* Controleer of alle systeem- en firmware-updates zijn toegepast (zie Updates van systeem en firmware).
* Controleer of de kabels goed vastzitten.
* Controleer de toewijzing van interfaces aan apparaten met de uitvoer van `ibdev2netdev`.

**Het opstarten van het model blijft hangen met `ibv_modify_qp`-fouten**

NCCL probeert verbinding te maken met de tegenoverliggende Spark, waarnaar geen kabel loopt. Controleer of het recipe `NCCL_ALGO: Ring`, `NCCL_CUMEM_ENABLE: '1'` en `NCCL_RUNTIME_CONNECT: '1'` bevat: sparkrun stelt standaard `NCCL_CUMEM_ENABLE=0` in, en de waarde in het recipe moet die overschrijven.

**SSH-autorisatiefout bij sparkrun**

Als u bij het uitvoeren van sparkrun een autorisatiefout krijgt:

```bash
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys
```

Voer de bovenstaande opdracht uit en voer sparkrun opnieuw uit.

---

<div class="product-card" markdown="1">
<div class="product-card-image">
<img src="{{ '/papers/dgx-spark-hpc-developer-kit-setup/images/dgx-spark-hpc-developer-kit-500x500.webp' | relative_url }}" alt="NVIDIA DGX Spark HPC Developer Kit" />
</div>
<div class="product-card-body">
<h3>NVIDIA DGX Spark HPC Developer Kit</h3>
<p>4 DGX Spark-nodes, rechtstreeks in een ring bekabeld, 200GbE RoCEv2 RDMA zonder snelle switch en sparkrun-clusterbeheer voor tensorparallelle AI-inferentie.</p>
{% include company/product-button.html product="dgx-spark-hpc-developer-kit" %}
</div>
</div>
