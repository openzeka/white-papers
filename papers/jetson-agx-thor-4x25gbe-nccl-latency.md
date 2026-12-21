---
title: 4×25GbE Networking and NCCL Low-Latency Optimization on Jetson AGX Thor
parent: White Papers
nav_order: 24
lang: en
page_id: jetson-agx-thor-4x25gbe-nccl-latency
date: 2026-12-21
card_tag: "Technical Guide"
description: >-
  Two-node Jetson AGX Thor cluster: 4×25GbE bandwidth tuning, AF_XDP verification, and
  hardware interrupt coalescing that cuts small-message NCCL all-reduce latency by about 7×.
permalink: /papers/jetson-agx-thor-4x25gbe-nccl-latency/
last_modified_date: 2026-12-21
toc: true
---

> **Publication date:** December 2026
> **Scope:** The four 25GbE MGBE interfaces (`mgbe0_0`–`mgbe3_0`) on Jetson AGX Thor, TCP and AF_XDP Zero-Copy performance, native RoCE/RDMA status, and a runtime low-latency optimization method that requires no DTB or kernel-module change.
> **Note:** The measured results apply to two Jetson AGX Thor Developer Kits with the software and settings in Section 2. Treat the tuning values as a starting point and re-measure on your own hardware and workload.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Table of contents

* TOC
{:toc}

---

## Executive Summary {#executive-summary}

**Executive Summary:** The 4×25GbE link between two Jetson AGX Thor Developer Kits is not a single 100 Gbps interface but four independent 25 Gbps links. In the default configuration, single-port TCP throughput is **11.8 Gbps** and small-message latency (ping RTT / 5 KB NCCL all-reduce) is around **0.84 ms**. With multi-threaded NAPI, IRQ affinity distribution, DMA-FQ and Jumbo Frame optimizations, total four-port TCP throughput reaches the **67–69 Gbps** range. However, when the hardware interrupt coalescing parameters that form the real bottleneck were lowered, ping RTT fell to **~0.05 ms** and 5 KB NCCL all-reduce latency fell from **0.843 ms to 0.119 ms (~7× improvement)**.

---

## 1. Introduction and Problem Definition {#introduction}

Multi-node inference, especially in workloads that require frequent synchronization such as Tensor Parallelism (TP), is sensitive to low small-message latency rather than high bandwidth. In validation tests run on two Jetson AGX Thor Developer Kits, the ~0.84 ms latency produced by the default network driver settings, combined with the collective communication (*all-reduce*) calls repeated at every inference step, created a significant fixed wait time.

This study documents for engineers and system architects the theoretical limits of the four 25GbE MGBE interfaces (`mgbe0_0`–`mgbe3_0`) on Jetson AGX Thor, TCP and AF_XDP Zero-Copy performance, the status of native RoCE/RDMA, and a low-latency optimization methodology that does not require a DTB or kernel-module change at runtime.

---

## 2. Reference Architecture and Test Environment {#test-environment}

All tests and measurements were performed on two identical Jetson AGX Thor Developer Kits. Management access was provided over a separate management network (e.g. Wi-Fi or a separate Ethernet connection) independent of the 25GbE data-path interfaces, so session continuity was preserved during interface down/up operations.

* **Operating System and Power Profile:** Jetson Linux R39.2.2, `MAXN` power mode, 14 CPU cores (2.601 GHz fixed clock frequency), `iperf3 3.16`.
* **Memory Status:** At test time the nodes had ~112 GiB and ~110 GiB of available memory, respectively (AF_XDP allocates 4 GiB of UMEM for one port and 16 GiB for four ports).
* **Topology Options:** Direct cabling (*port-to-port*: `mgbe0↔mgbe0` … `mgbe3↔mgbe3`) or four independent 25GbE subnets through a switch.
* **Anonymized Address Plan:** Management network `<NODE0_MGMT>` / `<NODE1_MGMT>`; the data path is four non-overlapping `/24` subnets (`<NETPREFIX>.10/20/30/40.x`).

---

## 3. Theoretical Capacity and Measured Performance Comparison {#capacity}

The table below compares TCP, AF_XDP Zero-Copy, ICMP RTT and NCCL microbenchmark measurements from direct-cable and switched setups against the theoretical limits [[1]](#ref-r3922-25g) [[2]](#ref-r3922-afxdp):

| Metric / Test Scenario | Theoretical / Nominal | Default (Untuned) | Optimized Result |
| :--- | :--- | :--- | :--- |
| Physical line capacity | 4 × 25G = 100 Gbps | — | — |
| TCP single port (8 streams, 30 s) | 25 Gbps | 11.80 Gbps | 11.80 Gbps (MTU 9000 only) |
| TCP single port (Threaded NAPI + TOS + 64 streams) | 25 Gbps | — | 14.32 Gbps |
| TCP single port (DMA-FQ + `-P 24`, 192 streams) | 25 Gbps | — | 16.93 Gbps |
| TCP 4 ports in parallel (direct cable, after tuning) | 100 Gbps | — | ~68–69 Gbps (~17 Gbps/port) |
| TCP 4 ports in parallel (switch, 32 processes / 768 streams) | 100 Gbps | — | 67.18 Gbps (16.63+17.22+16.64+16.69) |
| AF_XDP Zero-Copy single port (UDP) | 25 Gbps | — | TX 24.883 / RX 24.841 Gbps |
| AF_XDP Zero-Copy 4 ports (UDP, 16 queues) | 100 Gbps | — | TX 99.490 / RX 90.250 Gbps |
| ICMP Ping RTT (direct 25G) | < 100 µs | ~0.84 ms | **~0.05 ms** (after coalescing) |
| NCCL 5 KB All-Reduce | < 100 µs | 0.843 ms | **0.119 ms (~0.12 ms)** |
| NCCL 256 MB All-Reduce (single interface) | — | ~165 ms (~1.6 GB/s) | ~165 ms (~1.6 GB/s / ~13 Gbps) |

**Key Assessment:** AF_XDP Zero-Copy reaches 99.490 Gbps TX over its native UMEM DMA path with UDP, approaching physical capacity; however, `rdma link show`, `ibv_devices` and `/sys/class/infiniband/` show no native RoCE/RDMA device. AF_XDP therefore does not replace NCCL or RDMA transport. On the other hand, the kernel build has no link aggregation (*bonding*) module by default, so NCCL socket transport selects a single interface (~13 Gbps ceiling).

---

## 4. Optimization Methodology {#methodology}

### 4.1 Enabling 25GbE and Jumbo Frames (MTU 9000 → 8966) {#jumbo-frames}

Jetson AGX Thor boots at **10GbE** speed by default. Enabling 4×25GbE mode requires defining `mgbe0-speed-3,mgbe1-speed-3,mgbe2-speed-3,mgbe3-speed-3` in the `ODMDATA` parameter inside `jetson-agx-thor-devkit.conf` during the L4T flash stage and performing a full reflash [[1]](#ref-r3922-25g). Link speeds should be verified with `ethtool mgbeX_0 | grep -E 'Speed:|Link detected:'`.

The driver clamps the `mtu 9000` request internally to **8966**, and this change is accepted only while the interface is *down*. After subtracting the IPv4 and ICMP headers (28 bytes), the maximum safe ping payload is **8938 bytes** (`ping -I mgbe0_0 -M do -s 8938`).

### 4.2 Multi-Threaded NAPI, IRQ Affinity and DMA-FQ {#napi-irq-dmafq}

Four core optimizations were applied together to move TCP bandwidth from 11.8 Gbps to ~67–69 Gbps:

1. **Threaded NAPI:** Offloading packet processing to kernel threads (`echo 1 > /sys/class/net/mgbeX_0/threaded`).
2. **CPU Governor and Clocks:** Setting all cores to the `performance` mode and running `sudo jetson_clocks`.
3. **IRQ Affinity Distribution:** Balancing the `mgbe{port}_0.vm{q}` interrupts in `/proc/interrupts` across CPU cores (`(port*4+q) % ncpu`).
4. **DMA-FQ (Deferred DMA Unmap):** After verifying that the Ethernet device is the only one in its IOMMU group, setting `echo DMA-FQ > /sys/kernel/iommu_groups/$G/type`, with no driver unbind/bind required.

### 4.3 Key Finding: MGBE Interrupt Coalescing {#interrupt-coalescing}

The bandwidth tuning did not lower small-message latency. Investigation showed that the `ethtool -c mgbe0_0` defaults (DT binding `nvidia,tegra264-mgbe.yaml`: `RX_RIWT=0x200`, `TX_USECS=0x100`) come up at the following high values:

```text
rx-usecs: 512   rx-frames: 64   tx-usecs: 256   tx-frames: 16
```

The `ether_set_coalesce()` function in the `nvethernet` driver returns `-EINVAL` (*"Coalesce parameters can be changed only if interface is down"*) when `netif_running(dev)` is true. The valid MGBE hardware limits are **rx-usecs: 6–1020**, **tx-usecs: 32–1020**, and **rx/tx-frames: 1..ring** (`0` = disabled). In particular, `tx-usecs 16` is rejected by the driver; the minimum value must be **32**. Software-based deferral (`gro_flush_timeout`, `busy_poll`) does not eliminate the hardware coalescing latency.

Without any DTB edit or kernel-module build, the setting is applied at runtime while the interfaces are down with the following command (on both nodes and for all four ports):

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

> *Note:* Alternatively, `rx-usecs 6 tx-usecs 32 rx-frames 1 tx-frames 1` delivers similar latency; however, for low CPU interrupt load under high concurrent traffic, **16/32, frames 0/0** is recommended as the primary choice. To return to the default settings (*rollback*), apply `rx-usecs 512 tx-usecs 256 rx-frames 64 tx-frames 16` while the interface is down.

### 4.4 Persistence Across Reboots {#persistence}

Because `ethtool -C` works only while the interface is *down*, it fails in NetworkManager `up` dispatcher hooks. Two reliable persistence methods are available:

* **Systemd Oneshot Service (Recommended):** A service with `Before=NetworkManager.service` and `Before=network-pre.target` applies the `ethtool -C` parameters before the interfaces are brought up.
* **NetworkManager `pre-up.d` Dispatcher:** The values are written via `/etc/NetworkManager/dispatcher.d/pre-up.d/10-mgbe-coalesce` before the `mgbe*_0` interfaces are brought up.

---

## 5. NCCL Microbenchmark Verification {#nccl-verification}

The effect of the optimization on multi-node GPU communication was measured by running `all_reduce` and `send/recv` microbenchmarks in a PyTorch/NCCL environment on both nodes with the environment variables `NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1` and `NCCL_ALGO=Ring`:

| Message Size / Operation | Before Coalescing | After Coalescing | Improvement |
| :--- | :--- | :--- | :--- |
| 5 KB All-Reduce | 0.843 ms | **0.119 ms (~0.12 ms)** | **~7.1× faster** |
| 32 KB All-Reduce | 0.85 ms | ~0.17 ms | ~5.0× faster |
| 1 MB All-Reduce | 1.39 ms | ~0.78 ms | ~1.8× faster |
| 256 MB All-Reduce | 165 ms (1.6 GB/s) | ~165 ms (1.6 GB/s) | Transfer time dominates (~0.7 ms gain not visible) |
| 5 KB Send / Recv | ~0.81 ms | ~0.10 ms | ~8.1× faster |

---

## 6. Risks and Verification Checklist {#risks}

| Risk / Constraint | Impact | Mitigation / Solution |
| :--- | :--- | :--- |
| `ethtool -C` while the interface is *up* | `-EINVAL` error, RTT does not drop | Bring the interface down before applying; respect `rx ≥ 6`, `tx ≥ 32` limits |
| IP loss after port down/up | The affected port becomes unreachable | Keep management SSH on a separate network; use `nmcli device connect` / `netplan apply` |
| Bringing interfaces down with active containers | NCCL/GPU process hangs | Stop active multi-node workloads before the network change |
| Reverting to defaults after reboot | 512/256 values return | Use a `Before=NetworkManager.service` service or `pre-up.d` |

---

## Appendix A — Persistent Configuration Templates {#appendix-a}

The following `netplan` template can be applied on both nodes by changing only the last octet (e.g. `.10` and `.11`) (`match:` matters for NetworkManager matching):

```yaml
network:
  version: 2
  ethernets:
    mgbe0_0: { match: { name: mgbe0_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.10.10/24] }
    mgbe1_0: { match: { name: mgbe1_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.20.10/24] }
    mgbe2_0: { match: { name: mgbe2_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.30.10/24] }
    mgbe3_0: { match: { name: mgbe3_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.40.10/24] }
```

Systemd persistence service (`/etc/systemd/system/thor-mgbe-coalesce.service`):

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

## References {#references}

1. <a id="ref-r3922-25g"></a>NVIDIA Jetson Linux R39.2.2 Developer Guide — *Enable 25 Gigabit Ethernet on QSFP Port*: <https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/SD/Kernel/Enable25GbEthernetOnQSFP.html>
2. <a id="ref-r3922-afxdp"></a>NVIDIA Jetson Linux R39.2.2 Developer Guide — *AF_XDP*: <https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/SD/Kernel/AF_XDP.html>
3. <a id="ref-afxdp-src"></a>NVIDIA L4T R39.2.2 AF_XDP Test Package (`nveth_af_xdp_src.tbz2`): <https://developer.nvidia.com/downloads/embedded/l4t/r39_release_v2.2/nveth_af_xdp_src.tbz2>
