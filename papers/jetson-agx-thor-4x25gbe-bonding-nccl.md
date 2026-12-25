---
title: Bonding the 4×25GbE Ports on Jetson AGX Thor Without a Kernel Build, and Making NCCL Use Them
parent: White Papers
nav_order: 27
lang: en
page_id: jetson-agx-thor-4x25gbe-bonding-nccl
date: 2026-12-25
card_tag: "Technical Guide"
description: >-
  Build and load the Linux bonding module on Jetson AGX Thor from the kernel headers, combine the
  four 25GbE ports into one link, and set NCCL so that its transfers run over all four ports: measured
  network and NCCL results, and the effect on a TP=2 model.
permalink: /papers/jetson-agx-thor-4x25gbe-bonding-nccl/
last_modified_date: 2026-12-25
toc: true
---

> **Publication date:** December 2026
> **Scope:** Building the Linux bonding module on Jetson AGX Thor without flashing or rebuilding the kernel, combining the four 25GbE MGBE ports into one bonded link, the settings that let NCCL send over all four ports, and the measured results.
> **Note:** The measured results apply to two Jetson AGX Thor Developer Kits with the software and settings in Section 2. Treat the settings as a starting point and re-measure on your own hardware and workload.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## Table of contents

* TOC
{:toc}

---

## Executive Summary {#executive-summary}

**Executive Summary:** On Jetson AGX Thor the four 25GbE ports are four separate interfaces, and NCCL's socket transport sends through one of them. The kernel does not include the bonding module, but the module can be built from the kernel headers and loaded at runtime; no flash or kernel rebuild is needed. With the four ports in one bonded link, plain TCP reaches **65–66 Gbit/s** with 4 or more connections, against 17.2 Gbit/s on a single port. NCCL spreads its traffic evenly over the four ports, but its default settings keep large transfers at about **1.9 GB/s**. With one helper thread and several sockets per thread, NCCL reaches about **3.4 GB/s** on a build that contains a recent bug fix. Raising the thread count slows NCCL down instead. For a TP=2 inference workload the faster NCCL transfer made no measurable difference: the model's speed stayed within 4% with short and with long prompts.

## 1. Starting point and problem {#starting-point}

Two Jetson AGX Thor Developer Kits are connected with four direct cables, port to port. By default each port has its own address on its own subnet. NCCL's socket transport selects one interface and uses it for every transfer. Listing all four interfaces in `NCCL_SOCKET_IFNAME` does not change this: NCCL reports all four as usable but sends everything through the first one, and raising the channel count does not spread the traffic either.

On the test nodes a single port carried 17.2 Gbit/s with eight parallel TCP streams, and NCCL transferred 64 MB in 30.9 ms (2.17 GB/s).

## 2. Test environment {#test-environment}

| Item | Value |
|---|---|
| Nodes | 2 × Jetson AGX Thor Developer Kit (compute capability 11.0), 14 CPU cores |
| OS | Ubuntu 24.04.5 LTS, L4T R39.2.2, kernel `6.8.12-1029-tegra` |
| Power | MAXN, clocks fixed with `jetson_clocks` |
| Data network | 4 × 25GbE MGBE (`mgbe0_0`–`mgbe3_0`), direct cables, port to port |
| Addresses after bonding | Node 0: `bond0` = 192.168.10.10, node 1: `bond0` = 192.168.10.11 |
| Management network | separate Wi-Fi or LAN network for SSH and the API |
| Tools | `iperf3` 3.16, NCCL microbenchmark written with PyTorch 2.14 |

The interrupt coalescing settings described in [4×25GbE Networking and NCCL Low-Latency Optimization on Jetson AGX Thor]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }}) were already applied on both nodes during these tests. That is why the small-message latency measured here is close to the tuned value in that paper.

## 3. Building the bonding module without a kernel build {#bonding-module}

The stock kernel has no bonding module, and its configuration does not allow it to be built in. The kernel configuration does not force module signatures, so a module built separately can be loaded. The kernel then reports a "module verification failed" warning for it. The module works despite the warning.

The module is built from the `drivers/net/bonding` directory of the Linux 6.8.12 sources, against the installed kernel headers.

```bash
# Fetch the bonding sources and the three headers into one directory, then build
# against the installed kernel headers.
make -C /lib/modules/$(uname -r)/build M=$PWD modules

# Load the module.
sudo insmod bonding.ko
lsmod | grep bonding
```

Two details from the build:

- The kernel headers on the device contain a newer `bonding.h` header than the 6.8.12 sources. The build stops with a conflicting declaration of `bond_xdp_check`. Renaming the function in `bond_main.c` resolves it.
- The build takes a few minutes. It needs `gcc` and `make`, which are installed on the device.

## 4. Combining the four ports into one link {#bonding-setup}

The ports are combined with NetworkManager. The bond takes the address of the former first port, so the master address of a running TP=2 setup stays the same.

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

Settings and side effects:

- **Mode.** `balance-rr` sends consecutive packets over different ports. With `802.3ad` and the default hash policy, NCCL traffic went to a single port.
- **MTU.** Creating the bond resets the MTU to 1500 on the bond and to 1466 on the ports. Jumbo frames must be set again afterwards: 8966 on the bond, which gives 8932 on the ports.
- **Packet loss at start-up.** A ping run right after the bond was created showed packet loss. After the link settled, 100-ping runs showed no loss and about 0.07 ms.
- **NetworkManager restarts.** Changing the mode of an active bond, or deleting it, made NetworkManager restart on both nodes. The management connection over Wi-Fi dropped for a few seconds each time and came back.
- **Left-over profiles.** Each repeated setup leaves connection profiles behind. About 20 profile files collected on each node during these tests.

## 5. Network measurements {#network-measurements}

All measurements were taken from node 1 to node 0 over `bond0`.

| Measurement | Result |
|---|---|
| `iperf3`, 8 connections, MTU 1500 | 45.6 Gbit/s |
| `iperf3`, 8 connections, jumbo frames | 65.3 Gbit/s |
| `iperf3`, 2 connections, jumbo frames | 54.2 Gbit/s |
| `iperf3`, 4 connections, jumbo frames | 64.9 Gbit/s |
| `iperf3`, 16 connections, jumbo frames | 66.0 Gbit/s |
| Ping, 100 packets | no loss, about 0.07 ms |
| Ping with 8938-byte packets, both directions | no loss |

NCCL traffic is spread evenly over the four ports: during a long transfer each port carried about 1 GB in 3 seconds.

## 6. Settings that let NCCL use the four ports {#nccl-settings}

Three settings matter.

**The interface name.** `NCCL_SOCKET_IFNAME=bond0` makes NCCL use the bonded link. The traffic is then spread over the four ports by the bond.

**Sockets and helper threads.** NCCL's socket transport normally sends from the main thread over one socket. `NCCL_SOCKET_NTHREADS` and `NCCL_NSOCKS_PERTHREAD` add helper threads and sockets. These settings must be the same on both nodes.

**The NCCL version.** In released NCCL versions the helper-thread mode can return wrong results or hang (NCCL issue #2499). The fix was merged into the NCCL development branch on 18 December 2026 and is not part of a release at the time of writing. A development snapshot that contains the fix was built for this test:

```bash
make -j14 src.build CUDA_HOME=/usr/local/cuda \
  NVCC_GENCODE='-gencode=arch=compute_110,code=sm_110'
```

The resulting library was copied into the container image over the installed NCCL. During the tests NCCL reported version 2.33.1.

```bash
-e NCCL_SOCKET_IFNAME=bond0
-e NCCL_SOCKET_NTHREADS=1 -e NCCL_NSOCKS_PERTHREAD=4
```

## 7. NCCL measurements {#nccl-measurements}

Each value comes from one run; the default setting and the 1×4 setting were run twice. Throughput in GB/s, all-reduce over `bond0` with jumbo frames.

| Setting (threads × sockets per thread) | 1 MB | 16 MB | 64 MB | 256 MB |
|---|---|---|---|---|
| Default | 1.62 / 1.57 | 1.94 / 1.88 | 1.89 / 1.92 | 1.87 / 1.95 |
| 1 × 2 | 1.97 | 3.48 | 3.47 | 3.26 |
| 1 × 4 | 1.56 / 1.71 | 3.41 / 3.45 | 3.46 / 3.43 | 3.32 |
| 1 × 8 | 1.59 | 2.80 | 3.16 | 3.19 |
| 2 × 2 | 1.52 / 1.58 | 1.87 / 2.78 | 3.31 / 3.32 | 3.34 / 3.09 |
| 2 × 4 | 1.51 | 1.43 | 1.75 | 2.96 |
| 4 × 1 | 1.39 | 1.32 | 1.18 | 1.41 |
| 4 × 4 | 1.56 | 0.72 | 0.65 | 0.66 |
| 8 × 2 | 1.50 | 0.39 | 0.67 | 0.49 |

- **One helper thread gives the highest throughput.** With 1×2 or 1×4, a 64 MB transfer takes about 3.4 GB/s, 1.8 times the default.
- **More helper threads slow the transfer down.** 4×4 and 8×2 are slower than the default setting.
- **Small messages do not change.** A 4 KB transfer took 106–132 µs with every setting.
- **Correctness.** Each run compared the reduced tensor against an expected value, with changing message sizes. No wrong value was found in any of the nine settings.
- **Still below plain TCP.** The best value is about 43% of the 8 GB/s that plain TCP reached on the same link.

For comparison, the Gloo backend of PyTorch was measured on the same link with its default settings. It took 808 µs for a 4 KB transfer on the GPU and 1.03 GB/s for 64 MB, both slower than NCCL.

## 8. Effect on a TP=2 inference workload {#inference-workload}

GLM-5.3-Flash ran with TP=2 on the two nodes over `bond0`, with NCCL 2.33.1. Short prompts were measured with the open-source [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark): 128 input tokens, 128 output tokens, one warm-up and 10 measured rounds, no failed requests. Total output throughput in tokens per second:

| Concurrency | Default, single port, NCCL 2.31.2 (24 December) | 1×2, NCCL 2.33.1 | 1×4, NCCL 2.33.1 |
|---|---|---|---|
| 1 | 25.9 | 26.9 | 26.5 |
| 2 | 37.3 | 36.1 | 37.3 |
| 4 | 49.8 | 51.5 | 52.1 |
| 8 | 63.3 | 64.3 | 63.9 |

Time to first token was in the same range for all three runs: 403–429 ms at concurrency 1, and 4.5–4.6 s at concurrency 8.

Long prompts were measured with a separate script: a chat prompt, 16 output tokens, three repetitions per length with a different text each time. The service was restarted with the default setting between the two runs.

| Prompt length | 1×4 | Default |
|---|---|---|
| about 14,000 tokens | 12.15 / 11.06 / 10.77 s | 12.30 / 11.48 / 11.45 s |
| about 28,000 tokens | 22.16 / 23.34 / 21.95 s | 24.10 / 23.18 / 23.43 s |

- **No measurable difference.** For 14,000 and 28,000 tokens the mean difference is below 4%, and the ranges of the repetitions overlap.
- **Prefill throughput** was about 1,200–1,300 tokens per second in both runs.
- **Short prompts of about 7,000 tokens are not comparable.** The repetitions of these runs varied widely (3.3 to 11.1 s with 1×4, 6.8 to 19.4 s with the default setting). The cause was not found.
- **The default run is a reference from another day.** It was taken on a single port with an older NCCL version.

The transfer rate of NCCL nearly doubled between the two settings, and the model's speed did not change. The transfer rate of NCCL is therefore not the limit for this workload.

## 9. Limits and points of attention {#limits}

- **Not persistent.** The bond and the module do not come back after a reboot. A service that is configured for `bond0` does not start until the bond is set up again.
- **NetworkManager instability.** Reconfiguring the bond restarted NetworkManager several times during these tests. Check the connection after every change.
- **Released NCCL versions.** The helper-thread mode was tested with a development build that contains the fix for #2499. It was not tested with a released version.
- **TCP retransmissions and CPU load were not measured** during NCCL transfers. Which of the two limits the 4×4 setting is therefore not known.
- **Packet reordering has been reported** for the stock network driver on Jetson AGX Thor (NVIDIA forum topic 388914). It was not measured here.
- **Single runs.** Most NCCL values come from one run. Values about 20–30% apart are within the run-to-run variation seen on these nodes.

## 10. Troubleshooting {#troubleshooting}

| Symptom | Cause and solution |
|---|---|
| `No supported CUDA architectures found` when building NCCL | Set `NVCC_GENCODE` for compute capability 11.0, as in Section 6. |
| NCCL uses one port although four names are given | Use the bonded link with `NCCL_SOCKET_IFNAME=bond0`. |
| NCCL is slower with more threads | Use one helper thread. More threads slowed every transfer down in these tests. |
| A service configured for `mgbe0_0` does not connect | The port has no address of its own in the bond. Set the interface name to `bond0`, or remove the bond. |
| The container exits at once with a `sleep` message | The image starts `sleep` by default. Start it with `--entrypoint vllm`. |
| Jumbo frames stop working | Creating the bond reset the MTU. Set 8966 on the bond again. |
| Ping shows packet loss | Right after a change this is expected for a short time. If it persists, check the bond state and the port profiles. |

## 11. References {#references}

- [4×25GbE Networking and NCCL Low-Latency Optimization on Jetson AGX Thor]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }})
- [Multi-Node LLM Inference on Jetson AGX Thor]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/' | relative_url }})
- [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark)
- NCCL issue #2499 and pull request #2507: <https://github.com/NVIDIA/nccl/issues/2499>
- NVIDIA Developer Forums, topic 347821 (per-port limit on the 25GbE ports): <https://forums.developer.nvidia.com/t/347821>
- NVIDIA Developer Forums, topic 388914 (packet reordering): <https://forums.developer.nvidia.com/t/388914>
