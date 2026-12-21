---
title: 4×25GbE-netwerk en NCCL-latentie-optimalisatie op Jetson AGX Thor
parent: White Papers
nav_order: 24
lang: nl
page_id: jetson-agx-thor-4x25gbe-nccl-latency
date: 2026-12-21
card_tag: "Technische gids"
description: >-
  Een cluster van twee Jetson AGX Thor-nodes: 4×25GbE-bandbreedte-afstemming, AF_XDP-verificatie en
  hardware-interrupt-coalescing die de latentie van kleine NCCL all-reduce-berichten met ongeveer 7× verlaagt.
permalink: /papers/jetson-agx-thor-4x25gbe-nccl-latency/
last_modified_date: 2026-12-21
toc: true
---

> **Publicatiedatum:** december 2026
> **Reikwijdte:** De vier 25GbE-MGBE-interfaces (`mgbe0_0`–`mgbe3_0`) op Jetson AGX Thor, de TCP- en AF_XDP Zero-Copy-prestaties, de status van native RoCE/RDMA en een low-latency-optimalisatiemethode tijdens runtime waarvoor geen wijziging aan DTB of kernelmodule nodig is.
> **Opmerking:** De meetresultaten gelden voor twee Jetson AGX Thor Developer Kits met de software en instellingen uit sectie 2. Beschouw de afstemmingswaarden als uitgangspunt en meet opnieuw op uw eigen hardware en workload.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Managementsamenvatting {#executive-summary}

**Managementsamenvatting:** De 4×25GbE-verbinding tussen twee Jetson AGX Thor Developer Kits is geen enkele 100 Gbps-interface maar vier onafhankelijke 25 Gbps-links. In de standaardconfiguratie bedraagt de TCP-doorvoer op één poort **11.8 Gbps** en de latentie van kleine berichten (ping RTT / 5 KB NCCL all-reduce) ongeveer **0.84 ms**. Met multithreaded NAPI, IRQ-affiniteitsverdeling, DMA-FQ en jumbo frames bereikt de totale TCP-doorvoer over vier poorten **67–69 Gbps**. Zodra echter de hardware-interrupt-coalescingparameters, het werkelijke knelpunt, werden verlaagd, daalde de ping RTT naar **~0.05 ms** en de latentie van een 5 KB NCCL all-reduce van **0.843 ms naar 0.119 ms (~7× verbetering)**.

---

## 1. Inleiding en probleemstelling {#introduction}

Inferentie over meerdere nodes, met name bij workloads die veel synchronisatie vereisen zoals tensorparallellisme (TP), is gevoelig voor een lage latentie van kleine berichten en niet zozeer voor hoge bandbreedte. In verificatietests op twee Jetson AGX Thor Developer Kits vormde de latentie van ~0.84 ms door de standaardinstellingen van de netwerkdriver, in combinatie met de collectieve communicatie (*all-reduce*) die bij elke inferentiestap wordt herhaald, een aanzienlijke vaste wachttijd.

Deze paper documenteert voor ingenieurs en systeemarchitecten de theoretische grenzen van de vier 25GbE-MGBE-interfaces (`mgbe0_0`–`mgbe3_0`) op Jetson AGX Thor, de TCP- en AF_XDP Zero-Copy-prestaties, de status van native RoCE/RDMA en een methode voor low-latency-optimalisatie die tijdens runtime geen wijziging aan DTB of kernelmodule vereist.

---

## 2. Referentiearchitectuur en testomgeving {#test-environment}

Alle tests en metingen zijn uitgevoerd op twee identieke Jetson AGX Thor Developer Kits. De beheerstoegang liep via een apart managementnetwerk (bijvoorbeeld Wi-Fi of een aparte Ethernet-verbinding), onafhankelijk van de 25GbE-datapadinterfaces, zodat de sessie tijdens het sluiten en openen van interfaces in stand bleef.

* **Besturingssysteem en vermogensprofiel:** Jetson Linux R39.2.2, `MAXN`-vermogensmodus, 14 CPU-kernen (vaste klokfrequentie van 2.601 GHz), `iperf3 3.16`.
* **Geheugenstatus:** De nodes hadden ten tijde van de test respectievelijk ~112 GiB en ~110 GiB vrij geheugen (AF_XDP reserveert 4 GiB UMEM voor één poort en 16 GiB voor vier poorten).
* **Topologieopties:** Directe bekabeling (*port-to-port*: `mgbe0↔mgbe0` … `mgbe3↔mgbe3`) of vier onafhankelijke 25GbE-subnetten via een switch.
* **Geanonimiseerd adresplan:** Managementnetwerk `<NODE0_MGMT>` / `<NODE1_MGMT>`; het datapad bestaat uit vier niet-overlappende `/24`-subnetten (`<NETPREFIX>.10/20/30/40.x`).

---

## 3. Theoretische capaciteit en gemeten prestaties {#capacity}

De onderstaande tabel vergelijkt TCP-, AF_XDP Zero-Copy-, ICMP RTT- en NCCL-microbenchmarkmetingen op directe bekabeling en via een switch met de theoretische grenzen [[1]](#ref-r3922-25g) [[2]](#ref-r3922-afxdp):

| Metriek / testscenario | Theoretisch / nominaal | Standaard (niet afgestemd) | Geoptimaliseerd resultaat |
| :--- | :--- | :--- | :--- |
| Fysieke lijncapaciteit | 4 × 25G = 100 Gbps | — | — |
| TCP enkele poort (8 streams, 30 s) | 25 Gbps | 11.80 Gbps | 11.80 Gbps (alleen MTU 9000) |
| TCP enkele poort (Threaded NAPI + TOS + 64 streams) | 25 Gbps | — | 14.32 Gbps |
| TCP enkele poort (DMA-FQ + `-P 24`, 192 streams) | 25 Gbps | — | 16.93 Gbps |
| TCP 4 poorten parallel (directe kabel, na afstemming) | 100 Gbps | — | ~68–69 Gbps (~17 Gbps/poort) |
| TCP 4 poorten parallel (switch, 32 processen / 768 streams) | 100 Gbps | — | 67.18 Gbps (16.63+17.22+16.64+16.69) |
| AF_XDP Zero-Copy enkele poort (UDP) | 25 Gbps | — | TX 24.883 / RX 24.841 Gbps |
| AF_XDP Zero-Copy 4 poorten (UDP, 16 queues) | 100 Gbps | — | TX 99.490 / RX 90.250 Gbps |
| ICMP Ping RTT (direct 25G) | < 100 µs | ~0.84 ms | **~0.05 ms** (na coalescing) |
| NCCL 5 KB All-Reduce | < 100 µs | 0.843 ms | **0.119 ms (~0.12 ms)** |
| NCCL 256 MB All-Reduce (enkele interface) | — | ~165 ms (~1.6 GB/s) | ~165 ms (~1.6 GB/s / ~13 Gbps) |

**Belangrijkste beoordeling:** AF_XDP Zero-Copy bereikt met UDP via zijn eigen UMEM-DMA-pad 99.490 Gbps TX en komt daarmee dicht bij de fysieke capaciteit; uit `rdma link show`, `ibv_devices` en `/sys/class/infiniband/` blijkt echter geen native RoCE/RDMA-apparaat. AF_XDP vervangt dus niet het transport van NCCL of RDMA. Omdat de kernelbuild standaard geen linkaggregatie (*bonding*)-module bevat, kiest het sockettransport van NCCL bovendien één interface (plafond van ~13 Gbps).

---

## 4. Optimalisatiemethode {#methodology}

### 4.1 25GbE inschakelen en jumbo frames (MTU 9000 → 8966) {#jumbo-frames}

Jetson AGX Thor start standaard op **10GbE**-snelheid. Om de 4×25GbE-modus in te schakelen, definieert u `mgbe0-speed-3,mgbe1-speed-3,mgbe2-speed-3,mgbe3-speed-3` in de parameter `ODMDATA` van `jetson-agx-thor-devkit.conf` tijdens de L4T-flashfase en voert u een volledige reflash uit [[1]](#ref-r3922-25g). Controleer de linksnelheden met `ethtool mgbeX_0 | grep -E 'Speed:|Link detected:'`.

De driver begrenst het verzoek `mtu 9000` intern tot **8966**, en deze wijziging wordt alleen geaccepteerd terwijl de interface *down* is. Na aftrek van de IPv4- en ICMP-headers (28 bytes) is de maximale veilige pingpayload **8938 bytes** (`ping -I mgbe0_0 -M do -s 8938`).

### 4.2 Multithreaded NAPI, IRQ-affiniteit en DMA-FQ {#napi-irq-dmafq}

Vier kernoptimalisaties zijn samen toegepast om de TCP-bandbreedte van 11.8 Gbps naar ~67–69 Gbps te brengen:

1. **Threaded NAPI:** De pakketverwerking overhevelen naar kernelthreads (`echo 1 > /sys/class/net/mgbeX_0/threaded`).
2. **CPU-governor en klokken:** Alle kernen op de modus `performance` zetten en `sudo jetson_clocks` uitvoeren.
3. **IRQ-affiniteitsverdeling:** De onderbrekingen `mgbe{port}_0.vm{q}` in `/proc/interrupts` gelijkmatig over de CPU-kernen verdelen (`(port*4+q) % ncpu`).
4. **DMA-FQ (Deferred DMA Unmap):** Nadat is gecontroleerd dat het Ethernet-apparaat het enige in zijn IOMMU-groep is, past u `echo DMA-FQ > /sys/kernel/iommu_groups/$G/type` toe, zonder de driver te unbinden en opnieuw te binden.

### 4.3 Belangrijkste bevinding: MGBE-interrupt-coalescing {#interrupt-coalescing}

De bandbreedte-afstemming verlaagde de latentie van kleine berichten niet. Uit onderzoek bleek dat de standaardwaarden van `ethtool -c mgbe0_0` (DT-binding `nvidia,tegra264-mgbe.yaml`: `RX_RIWT=0x200`, `TX_USECS=0x100`) met de volgende hoge waarden verschijnen:

```text
rx-usecs: 512   rx-frames: 64   tx-usecs: 256   tx-frames: 16
```

De functie `ether_set_coalesce()` in de driver `nvethernet` retourneert `-EINVAL` (*"Coalesce parameters can be changed only if interface is down"*) wanneer `netif_running(dev)` waar is. De geldige MGBE-hardwaregrenzen zijn **rx-usecs: 6–1020**, **tx-usecs: 32–1020** en **rx/tx-frames: 1..ring** (`0` = uitgeschakeld). Vooral `tx-usecs 16` wordt door de driver geweigerd; de minimumwaarde moet **32** zijn. Softwarematige uitstelling (`gro_flush_timeout`, `busy_poll`) heft de latentie van hardware-coalescing niet op.

Zonder aanpassing van de DTB of het bouwen van een kernelmodule wordt de instelling tijdens runtime toegepast terwijl de interfaces down zijn, met het volgende commando (op beide nodes en voor alle vier poorten):

```bash
for i in 0 1 2 3; do
  IFACE=mgbe${i}_0
  sudo nmcli device disconnect "$IFACE"
  sudo ip link set dev "$IFACE" down
  sudo ethtool -C "$IFACE" rx-usecs 16 tx-usecs 32 rx-frames 0 tx-frames 0
  sudo ip link set dev "$IFACE" up
  sudo nmcli device connect "$IFACE"
done
```

> *Opmerking:* Als alternatief levert `rx-usecs 6 tx-usecs 32 rx-frames 1 tx-frames 1` een vergelijkbare latentie op; voor een lage CPU-onderbrekingsbelasting bij veel gelijktijdig verkeer wordt echter **16/32, frames 0/0** als eerste keuze aanbevolen. Om terug te keren naar de standaardinstellingen (*rollback*) past u `rx-usecs 512 tx-usecs 256 rx-frames 64 tx-frames 16` toe terwijl de interface down is.

### 4.4 Persistentie na een herstart {#persistence}

Omdat `ethtool -C` alleen werkt terwijl de interface *down* is, mislukt het in de `up`-dispatcherhooks van NetworkManager. Er zijn twee betrouwbare methoden voor persistentie:

* **Systemd-oneshotservice (aanbevolen):** Een service met `Before=NetworkManager.service` en `Before=network-pre.target` past de `ethtool -C`-parameters toe voordat de interfaces worden geopend.
* **NetworkManager `pre-up.d`-dispatcher:** De waarden worden weggeschreven via `/etc/NetworkManager/dispatcher.d/pre-up.d/10-mgbe-coalesce` voordat de interfaces `mgbe*_0` worden geopend.

---

## 5. Verificatie met NCCL-microbenchmarks {#nccl-verification}

Het effect van de optimalisatie op de communicatie tussen GPU's over meerdere nodes is gemeten door op beide nodes in een PyTorch/NCCL-omgeving microbenchmarks voor `all_reduce` en `send/recv` uit te voeren met de omgevingsvariabelen `NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1` en `NCCL_ALGO=Ring`:

| Berichtgrootte / bewerking | Vóór coalescing | Na coalescing | Verbetering |
| :--- | :--- | :--- | :--- |
| 5 KB All-Reduce | 0.843 ms | **0.119 ms (~0.12 ms)** | **~7.1× sneller** |
| 32 KB All-Reduce | 0.85 ms | ~0.17 ms | ~5.0× sneller |
| 1 MB All-Reduce | 1.39 ms | ~0.78 ms | ~1.8× sneller |
| 256 MB All-Reduce | 165 ms (1.6 GB/s) | ~165 ms (1.6 GB/s) | Overdrachtstijd domineert (winst van ~0.7 ms niet zichtbaar) |
| 5 KB Send / Recv | ~0.81 ms | ~0.10 ms | ~8.1× sneller |

---

## 6. Risico's en verificatiechecklist {#risks}

| Risico / beperking | Gevolg | Maatregel / oplossing |
| :--- | :--- | :--- |
| `ethtool -C` terwijl de interface *up* is | `-EINVAL`-fout, RTT daalt niet | Sluit de interface voordat u de instelling toepast; houd u aan `rx ≥ 6`, `tx ≥ 32` |
| IP-verlies na poort down/up | De betreffende poort is niet bereikbaar | Houd beheer-SSH op een apart netwerk; gebruik `nmcli device connect` / `netplan apply` |
| Interfaces sluiten terwijl containers actief zijn | Het NCCL/GPU-proces blijft hangen | Stop actieve workloads over meerdere nodes vóór de netwerkwijziging |
| Terugkeer naar standaardwaarden na herstart | De waarden 512/256 komen terug | Gebruik een service met `Before=NetworkManager.service` of `pre-up.d` |

---

## Bijlage A — Sjablonen voor persistente configuratie {#appendix-a}

Het volgende `netplan`-sjabloon kan op beide nodes worden toegepast door alleen het laatste octet te wijzigen (bijvoorbeeld `.10` en `.11`) (`match:` is belangrijk voor de koppeling door NetworkManager):

```yaml
network:
  version: 2
  ethernets:
    mgbe0_0: { match: { name: mgbe0_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.10.10/24] }
    mgbe1_0: { match: { name: mgbe1_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.20.10/24] }
    mgbe2_0: { match: { name: mgbe2_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.30.10/24] }
    mgbe3_0: { match: { name: mgbe3_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.40.10/24] }
```

Systemd-service voor persistentie (`/etc/systemd/system/thor-mgbe-coalesce.service`):

```ini
[Unit]
Description=Set Thor MGBE coalescing while interfaces are down (before NetworkManager)
After=systemd-modules-load.service systemd-udevd.service
Before=network-pre.target NetworkManager.service
Wants=network-pre.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/thor-mgbe-coalesce.sh
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
```

---

## Bronnen {#references}

1. <a id="ref-r3922-25g"></a>NVIDIA Jetson Linux R39.2.2 Developer Guide — *Enable 25 Gigabit Ethernet on QSFP Port*: <https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/SD/Kernel/Enable25GbEthernetOnQSFP.html>
2. <a id="ref-r3922-afxdp"></a>NVIDIA Jetson Linux R39.2.2 Developer Guide — *AF_XDP*: <https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/SD/Kernel/AF_XDP.html>
3. <a id="ref-afxdp-src"></a>NVIDIA L4T R39.2.2 AF_XDP-testpakket (`nveth_af_xdp_src.tbz2`): <https://developer.nvidia.com/downloads/embedded/l4t/r39_release_v2.2/nveth_af_xdp_src.tbz2>
