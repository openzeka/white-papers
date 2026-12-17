---
title: DGX Spark 8-Node Switchless Ring Setup Guide
parent: White Papers
nav_order: 12
lang: en
page_id: dgx-spark-8node-switchless-ring-setup
date: 2026-12-18
card_tag: "Cluster Setup"
description: >-
  Build an AI cluster from eight DGX Sparks without a high-speed switch: ring cabling,
  finding bad links, sixteen-subnet addressing, RDMA tests, sparkrun and a
  1.1-trillion-parameter model running across all eight Sparks (TP8).
permalink: /papers/dgx-spark-8node-switchless-ring-setup/
last_modified_date: 2026-12-18
toc: true
---

{% include updates.html %}

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Prerequisites](#prerequisites)
- [DGX Spark Node Preparation](#dgx-spark-node-preparation)
  - [System and Firmware Updates](#system-and-firmware-updates)
  - [Docker Configuration](#docker-configuration)
- [Management Network (10GbE) Connection](#management-network-10gbe-connection)
- [Compute Network (200GbE QSFP) Physical Connection](#compute-network-200gbe-qsfp-physical-connection)
- [Installing sparkrun on Spark Nodes](#installing-sparkrun-on-spark-nodes)
  - [User and SSH Configuration](#user-and-ssh-configuration)
  - [sparkrun Installation](#sparkrun-installation)
- [Ring Network Configuration](#ring-network-configuration)
- [Speed and RDMA Tests](#speed-and-rdma-tests)
- [Running Models with sparkrun](#running-models-with-sparkrun)
- [Results and Verification](#results-and-verification)
- [Troubleshooting](#troubleshooting)

This document describes the end-to-end installation and configuration steps for a switchless cluster of eight NVIDIA DGX Spark nodes, each cabled directly to its two neighbours in a ring, with no high-speed network switch. The cluster uses the **sparkrun** toolkit to manage distributed AI workloads and model execution.

The document covers the preparation of the management network, the ring cabling of the ConnectX-7 QSFP ports, the ring addressing, RoCEv2/RDMA tests, SSH access, running a model with tensor parallelism across all eight Sparks (TP8), and cluster health checks. Why a ring of cables is enough for tensor-parallel inference, and how it compares with a 200 Gb/s switch, is explained in [TP8 Inference on an 8× DGX Spark Cluster Without a Switch]({{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/' | relative_url }}). The same setup with four Sparks is described in the [DGX Spark HPC Developer Kit Setup Guide]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }}).

**Note:** NVIDIA supports direct cabling for up to four Sparks; for five or more, its [cluster guide](https://docs.nvidia.com/sync/latest/cluster-assistant.html) says to use a switch. A ring of eight is configured by hand, as described here. To serve two models on four Sparks each, or to connect the Sparks to storage at 200 Gb/s, follow the [DGX Spark 8-Node AI Cluster Setup Guide]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }}), which uses a switch.

## Architecture Overview

| Component | Description |
| :---- | :---- |
| **DGX Spark × 8** | Each has a ConnectX-7 adapter with two 200GbE QSFP ports; the ring uses both |
| **QSFP direct-attach cable × 8** | One cable between each pair of neighbouring Sparks |
| **sparkrun** | Cluster management, SSH mesh and model execution toolkit |
| **spark-vllm-docker `setup-cluster.sh`** | Writes the ring addresses of the ConnectX-7 interfaces |

Each Spark's port 0 is cabled to the next Spark's port 1, and the last Spark closes the ring back to the first. Every cable carries about 200 Gb/s of RDMA bandwidth. Each Spark is cabled to two of the other seven; tensor parallelism does not need more.

## Prerequisites

**Hardware**

* 8× NVIDIA DGX Spark systems
* 8× QSFP direct-attach cables for 200 Gb/s Ethernet, from the approved list in the [DGX Spark user guide](https://docs.nvidia.com/dgx/dgx-spark/spark-clustering.html#the-qsfp-ports-and-cables)
* Cat6 cables and a free RJ45 port per Spark on your existing network (management network)

**Software and Operating System**

* DGX OS (pre-installed on each Spark system)
* Internet access (for package downloads, updates, the model image and the model)
* About 700 GB of free disk space on every Spark for the model used in this document

**Knowledge and Access**

* Basic Linux command-line knowledge
* Physical access to all devices (for cable connections)

**DGX Spark OS Installation**

You can use the following video for DGX Spark OS installation:

[NVIDIA DGX Spark Kurulumu Part 1](https://www.youtube.com/watch?v=-z8GqGKDyXE)

## **DGX Spark Node Preparation**

Before proceeding to physical connections and network configuration, ensure that all Spark systems are running the latest software and firmware versions. A significant portion of performance issues encountered during installation stem from outdated drivers, missing updates, or firmware incompatibilities.

The following steps must be applied on all eight Spark systems.

### **System and Firmware Updates**

First, update the operating system packages:

```bash
sudo apt update
sudo apt dist-upgrade
```

Then update the system firmware:

```bash
sudo fwupdmgr refresh --force
sudo fwupdmgr upgrade
```

Check the DGX Dashboard for any available updates and apply them if present:

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/01-dgx-dashboard.png' | relative_url }})

After updates are complete, reboot the system:

```bash
sudo reboot
```

Outdated firmware versions can keep the connections below their expected speed. Therefore, updating all systems as the first step is recommended.

### **Docker Configuration**

To allow container-based tools used in subsequent steps to run without sudo, Docker post-install procedures are applied on each Spark.

First, add the current user to the Docker group:

```bash
sudo groupadd docker
sudo usermod -aG docker $USER
newgrp docker
```

Verify the configuration with the following test:

```bash
docker run hello-world
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/02-docker-hello.png' | relative_url }})

Successful execution of the command and Docker's ability to launch the example container confirms that the necessary preparation for container-based tools in subsequent steps is complete.

**Checking the Storage Driver**

Check the Docker storage driver on all Spark nodes. The `docker info` output should show the Storage Driver value `overlayfs`. If `overlay2` or a different storage driver is shown, configure Docker to use the containerd snapshotter (`overlayfs`) and restart the Docker service, so that all nodes have the same runtime environment.

Check the current storage driver with the following command:

{% raw %}
```bash
docker info -f 'Driver={{.Driver}} DriverStatus={{.DriverStatus}} DockerRootDir={{.DockerRootDir}}'
```
{% endraw %}

If the output shows `overlay2`, apply the following configuration:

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

Run the same check command again and confirm that the storage driver is `overlayfs`.

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/03-docker-storage.png' | relative_url }})

## Management Network (10GbE) Connection

The management network uses your existing network. Connect each DGX Spark's 10GbE Ethernet port to an RJ45 port of your switch or router with a Cat6 cable. After plugging in, verify that the port's link indicator is lit.

All eight Sparks must be on the same management network. Besides SSH access, this network carries the startup handshake and the coordination of the inference engine, because no single ring cable reaches all eight Sparks. It must therefore stay up while a model is running.

Open a terminal on the Spark desktop and check whether the device has obtained an IP address:

```bash
ip addr show
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/04-ip-addr.png' | relative_url }})

If you see an IP address on the 10GbE interface (`enP7s7`) as in the example, SSH access over the management network is available. If no IP address is assigned, assign one manually via the DGX OS desktop:

1. Click the network icon in the top right corner → select Wired Settings
2. Click the gear (⚙) icon next to the relevant 10GbE connection
3. Switch to the IPv4 tab
4. Change the Method to Manual
5. Enter the following information:
- Address: 192.168.1.11 (different for each Spark, e.g. .12 to .18 — adjust to your network)
- Netmask: 255.255.255.0
- Gateway: 192.168.1.1 (if available, otherwise leave blank)
- DNS: 1.1.1.1,8.8.8.8
6. Click Apply and toggle the connection off and back on

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/05-wired-settings.png' | relative_url }})

If internet access is available, the 10GbE management connection is ready. Repeat the same steps on the other seven Spark systems, assigning a different IP address to each.

**Inter-node Access Check**

Verify that all Spark systems can see each other over the management network. From Spark 1, ping the others:

```bash
ping -c 4 192.168.1.12
ping -c 4 192.168.1.13
ping -c 4 192.168.1.14
ping -c 4 192.168.1.15
ping -c 4 192.168.1.16
ping -c 4 192.168.1.17
ping -c 4 192.168.1.18
```

If all pings are successful, the management network is ready and all nodes can communicate with each other.

## Compute Network (200GbE QSFP) Physical Connection

In this setup, each Spark connects to its two neighbours through its two ConnectX-7 QSFP ports, forming a ring of eight cables. Seen from the back of a Spark, **port 0** is the QSFP port closest to the RJ45 Ethernet port and **port 1** is the one farther away.

**Cable Plan**

Number the Sparks 1 to 8 in the order you cable them; Spark 1 is the head node. Connect port 0 of each Spark to port 1 of the next one:

| Cable | Source | Destination |
| ----- | ----- | ----- |
| 1 | Spark1 Port0 | Spark2 Port1 |
| 2 | Spark2 Port0 | Spark3 Port1 |
| 3 | Spark3 Port0 | Spark4 Port1 |
| 4 | Spark4 Port0 | Spark5 Port1 |
| 5 | Spark5 Port0 | Spark6 Port1 |
| 6 | Spark6 Port0 | Spark7 Port1 |
| 7 | Spark7 Port0 | Spark8 Port1 |
| 8 | Spark8 Port0 | Spark1 Port1 |

![The eight-Spark ring: port 0 to the next Spark's port 1, two subnets per cable]({{ '/papers/dgx-spark-8node-switchless-ring-setup/images/topology.png' | relative_url }})

The cables must make **one loop through all eight Sparks**. Two separate loops of four look correct on every single Spark, but do not work. If the Sparks are stacked, number them in this order from top to bottom, so that no cable spans more than two positions: 1, 8, 2, 7, 3, 6, 4, 5.

**Reboot all eight Sparks after cabling, with every cable already in place.** DGX OS powers down a ConnectX-7 that has no cable at boot. A port that receives its cable while the Spark is running comes up at 200 Gb/s, but sends at only about 13 Gb/s until the next reboot.

**Link Check**

One bad connection among the sixteen plugs stops the whole cluster, so check them before configuring the network. Run on every Spark:

```bash
for i in enp1s0f0np0 enp1s0f1np1; do
  echo "$i link=$(cat /sys/class/net/$i/carrier) speed=$(cat /sys/class/net/$i/speed) changes=$(cat /sys/class/net/$i/carrier_changes)"
done
```

Both ports must show `link=1 speed=200000`. Run the command again after a minute: `changes` must stay the same. If a link is down or `changes` keeps rising, push the plugs in at both ends until they click, replace the cable if that does not help, and reboot both Sparks it connects.

## Installing sparkrun on Spark Nodes

### User and SSH Configuration

After the network configuration is complete, a common user must be created on all nodes so that the Spark systems can communicate with each other without passwords. sparkrun uses this user to SSH into all nodes and perform cluster management operations.

**Setting Hostnames**
Assign a unique hostname to each Spark. This is essential for SSH known_hosts management, log analysis, and cluster node tracking:

```bash
# On Spark 1:
sudo hostnamectl set-hostname spark1

# On Spark 2:
sudo hostnamectl set-hostname spark2

# On Spark 3:
sudo hostnamectl set-hostname spark3

# On Spark 4:
sudo hostnamectl set-hostname spark4

# ... and so on, up to spark8
```

**Creating a Shared User**
The same username must be created on all Spark systems. This document uses the `nvidia` username. Run the following commands on all eight Spark systems:

```bash
sudo useradd -m nvidia
sudo usermod -aG sudo nvidia
sudo passwd nvidia
```

Use the same password on all systems — it simplifies management. During sparkrun SSH mesh setup, this password is prompted on first connection, after which key-based authentication takes over.

**Passwordless Sudo Configuration**

sparkrun and the ring setup helper run commands with sudo. To prevent password prompts each time, passwordless sudo must be configured:

```bash
echo "nvidia ALL=(ALL) NOPASSWD:ALL" | sudo tee /etc/sudoers.d/nvidia
sudo chmod 440 /etc/sudoers.d/nvidia
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/07-passwordless-sudo.png' | relative_url }})

### sparkrun Installation

The installation is performed under the `nvidia` user account on Spark 1.

```bash
su - nvidia
```

First, install the `uv` package:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc
```

Then install sparkrun:

```bash
uvx sparkrun setup
```

Answer the prompts during installation:

1. Enter the management IP addresses of the eight Sparks **in cable order**, Spark 1 first
2. Provide a name for the cluster
3. Enter `nvidia` as the SSH username (created in the previous step)
4. Select Y for MESH setup
5. Answer **N** to "Configure CX7 networking?". The ring addresses are written in the next section: sparkrun's own ring option is for three Sparks.
6. Answer Y to "Add 'nvidia' to the docker group on all hosts?"
7. Answer Y to "Install sudoers entries?"
8. Answer Y to "Install earlyoom?"
9. When the "Setup complete" message appears, the installation is successfully finished

## Ring Network Configuration

The ring needs two subnets per cable, one for each of the two PCIe halves of a ConnectX-7 port, so sixteen subnets in total. The setup helper of [spark-vllm-docker](https://github.com/eugr/spark-vllm-docker), which NVIDIA's [Connect Multiple DGX Sparks](https://build.nvidia.com/spark/connect-multiple-sparks/overview) playbook also uses, writes them in one pass. On Spark 1, with the eight management addresses in cable order:

```bash
git clone https://github.com/eugr/spark-vllm-docker.git
cd spark-vllm-docker
./setup-cluster.sh 192.168.1.11 192.168.1.12 192.168.1.13 192.168.1.14 192.168.1.15 192.168.1.16 192.168.1.17 192.168.1.18 --topology ring --dry-run
```

The dry run shows the plan without changing anything. Check that the ring order matches your cabling:

```
Topology: ring; MTU: 9000; current user: nvidia
Cabling: port 0 of each listed node -> port 1 of the next, including the closing cable.
Ring order: 192.168.1.11 -> 192.168.1.12 -> 192.168.1.13 -> 192.168.1.14 -> 192.168.1.15 -> 192.168.1.16 -> 192.168.1.17 -> 192.168.1.18 -> 192.168.1.11

192.168.1.11:
  enp1s0f0np0: 10.20.0.11/24
  enP2p1s0f0np0: 10.20.1.11/24
  enp1s0f1np1: 10.20.14.11/24
  enP2p1s0f1np1: 10.20.15.11/24
...
Dry run complete; no persistent configuration was changed.
```

Then apply the configuration and run the helper's checks:

```bash
./setup-cluster.sh 192.168.1.11 192.168.1.12 192.168.1.13 192.168.1.14 192.168.1.15 192.168.1.16 192.168.1.17 192.168.1.18 --topology ring --yes
./setup-cluster.sh --doctor --dry-run
```

The helper writes the addresses to `/etc/netplan/98-spark-vllm-docker.yaml` on every Spark, sets MTU 9000 on the ConnectX-7 interfaces and sets up passwordless SSH between all eight Sparks. It also records a restore journal: `./setup-cluster.sh --restore` undoes the configuration. The check must end with:

```
Doctor: all saved configuration, CX7 links, SSH, and Docker checks passed.
```

If it fails, the Sparks were most likely listed out of cable order. If some of these Sparks were in a smaller ring before, run `./setup-cluster.sh --restore` on the old head node first.

## Speed and RDMA Tests

In this step, we will verify that every ring cable works and that RDMA communication over RoCEv2 performs as expected. The tests are performed between neighbouring Spark systems.

**IP Assignment Reference**
The IP addresses written by the setup helper are shown below. Your management addresses differ; the ring addresses follow the same pattern:

| Spark | Management (enP7s7) | enp1s0f0np0 | enp1s0f1np1 | enP2p1s0f0np0 | enP2p1s0f1np1 |
| ----- | ----- | ----- | ----- | ----- | ----- |
| Spark 1 | 192.168.1.11 | 10.20.0.11 | 10.20.14.11 | 10.20.1.11 | 10.20.15.11 |
| Spark 2 | 192.168.1.12 | 10.20.2.12 | 10.20.0.12 | 10.20.3.12 | 10.20.1.12 |
| Spark 3 | 192.168.1.13 | 10.20.4.13 | 10.20.2.13 | 10.20.5.13 | 10.20.3.13 |
| Spark 4 | 192.168.1.14 | 10.20.6.14 | 10.20.4.14 | 10.20.7.14 | 10.20.5.14 |
| Spark 5 | 192.168.1.15 | 10.20.8.15 | 10.20.6.15 | 10.20.9.15 | 10.20.7.15 |
| Spark 6 | 192.168.1.16 | 10.20.10.16 | 10.20.8.16 | 10.20.11.16 | 10.20.9.16 |
| Spark 7 | 192.168.1.17 | 10.20.12.17 | 10.20.10.17 | 10.20.13.17 | 10.20.11.17 |
| Spark 8 | 192.168.1.18 | 10.20.14.18 | 10.20.12.18 | 10.20.15.18 | 10.20.13.18 |

Each cable has two subnets (sixteen in total):

- Cable 1 (Spark 1 → Spark 2): 10.20.0.0/24 + 10.20.1.0/24
- Cable 2 (Spark 2 → Spark 3): 10.20.2.0/24 + 10.20.3.0/24
- Cable 3 (Spark 3 → Spark 4): 10.20.4.0/24 + 10.20.5.0/24
- Cable 4 (Spark 4 → Spark 5): 10.20.6.0/24 + 10.20.7.0/24
- Cable 5 (Spark 5 → Spark 6): 10.20.8.0/24 + 10.20.9.0/24
- Cable 6 (Spark 6 → Spark 7): 10.20.10.0/24 + 10.20.11.0/24
- Cable 7 (Spark 7 → Spark 8): 10.20.12.0/24 + 10.20.13.0/24
- Cable 8 (Spark 8 → Spark 1): 10.20.14.0/24 + 10.20.15.0/24

The tests below use cable 1; repeat them for the other seven cables with the corresponding addresses.

**IP and MTU Test**
From Spark 1, test connectivity and jumbo frames by pinging Spark 2:

```bash
# On Spark 1:
ping -c 4 10.20.0.12
ping -M do -s 8972 -c 4 10.20.0.12
```

The first ping tests basic connectivity; the second tests 9000-byte MTU. `-M do` prevents fragmentation — if the packet doesn't drop, MTU 9000 is working end-to-end.

Repeat for the second subnet:

```bash
ping -c 4 10.20.1.12
ping -M do -s 8972 -c 4 10.20.1.12
```

**TCP Throughput Test (iperf3)**
Measure the basic bandwidth over the Ethernet/IP layer. This test is not RDMA — it uses TCP with CPU involvement.

```bash
# On Spark 2 (server):
iperf3 -s
# On Spark 1 (client):
iperf3 -c 10.20.0.12 -P 8 -t 30
```

`-P 8` means eight parallel streams, `-t 30` means a thirty-second test duration. Expected result: ~100-120 Gbps total throughput.

Note: Install iperf3 if it's not already installed:

```bash
sudo apt install iperf3
```

**Identifying RDMA Devices**
List the RDMA device names:

```bash
ibdev2netdev
```

Example output:

```
rocep1s0f0 port 1 ==> enp1s0f0np0 (Up)
rocep1s0f1 port 1 ==> enp1s0f1np1 (Up)
roceP2p1s0f0 port 1 ==> enP2p1s0f0np0 (Up)
roceP2p1s0f1 port 1 ==> enP2p1s0f1np1 (Up)
```

All four devices must be `Up` on every Spark: two face the next Spark (port 0) and two the previous one (port 1). The names can differ between Sparks, for example `mlx5_0` to `mlx5_3`; use the names that the Spark shows in the tests below.

**RDMA Write Test (ib_write_bw)**
Measure the bandwidth of RDMA write operations over RoCEv2. This tests direct memory transfer without CPU involvement.

**Subnet 10.20.0.0/24:**
On Spark 2 (server):

```bash
ib_write_bw -d rocep1s0f1 -F --report_gbits
```

On Spark 1 (client):

```bash
ib_write_bw -d rocep1s0f0 -F --report_gbits 10.20.0.12
```

Expected result: ~100-111 Gbps.

**Subnet 10.20.1.0/24:**
On Spark 2 (server):

```bash
ib_write_bw -d roceP2p1s0f1 -F --report_gbits
```

On Spark 1 (client):

```bash
ib_write_bw -d roceP2p1s0f0 -F --report_gbits 10.20.1.12
```

Expected result: ~100-111 Gbps.

If both interfaces deliver ~100 Gbps, each cable carries a total of ~200 Gbps RDMA bandwidth.

**RDMA Read Test (ib_read_bw)**
Measure the bandwidth of RDMA read operations:

**Subnet 10.20.0.0/24:**
On Spark 2 (server):

```bash
ib_read_bw -d rocep1s0f1 -F --report_gbits
```

On Spark 1 (client):

```bash
ib_read_bw -d rocep1s0f0 -F --report_gbits 10.20.0.12
```

Expected result: ~95-110 Gbps.

**Subnet 10.20.1.0/24:**
On Spark 2 (server):

```bash
ib_read_bw -d roceP2p1s0f1 -F --report_gbits
```

On Spark 1 (client):

```bash
ib_read_bw -d roceP2p1s0f0 -F --report_gbits 10.20.1.12
```

Expected result: ~95-110 Gbps.

**RDMA Latency Test (ib_write_lat)**
On Spark 2 (server):

```bash
ib_write_lat -d rocep1s0f1
```

On Spark 1 (client):

```bash
ib_write_lat -d rocep1s0f0 10.20.0.12
```

Expected result: ~1-3 microsecond latency.

## Running Models with sparkrun

In this step, we will run a multi-node inference workload via sparkrun to verify that the cluster works end-to-end.

**Model and Recipe**
This test uses the Amazon Ergo model (1.1 trillion parameters) with vLLM's own image for it, with tensor parallelism across all eight Sparks (TP8). On the ring, the recipe's `env` section carries a block of NCCL settings that keeps all communication on the neighbour links:

- all four RDMA devices (`NCCL_IB_HCA`), with subnet-aware routing so that each peer is reached over the cable that leads to it. The list holds both kinds of device names, and NCCL ignores the ones a Spark does not have;
- the ring all-reduce (`NCCL_ALGO=Ring`), because NCCL's tree algorithm would need Sparks that are not neighbours to be connected;
- lazy connection (`NCCL_CUMEM_ENABLE=1`, `NCCL_RUNTIME_CONNECT=1`), so that NCCL never tries to reach those Sparks at startup;
- the startup handshake over the management network (`enP7s7`).

What each setting does is explained in Section 8 of [TP4 Inference on a 4× DGX Spark Cluster Without a Switch]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}). The same block works with other vLLM and SGLang recipes. Engine options that need an all-to-all, such as `--enable-batch-sharded-sampling`, do not work on a ring.

**Running the Model**
Pull the image on **every** Spark and give it a fixed local name:

```bash
docker pull vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc
docker tag vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc ergo-vllm-local:76fa1e0c83d2
```

Every Spark also needs the model (626 GB) and its draft model. Download them once, on Spark 1, and copy them to Spark 2 over the ring cable:

```bash
uvx --from huggingface_hub hf download Amazon-FMR/Ergo
uvx --from huggingface_hub hf download Amazon-FMR/Ergo-dspark
cd ~/.cache/huggingface/hub
rsync -a models--Amazon-FMR--Ergo models--Amazon-FMR--Ergo-dspark 10.20.0.12:.cache/huggingface/hub/
```

Repeat the copy from Spark 2 to Spark 3 (`10.20.2.13`), and so on up to Spark 8.

Save the following YAML file as *ergo-ring8.yaml* on Spark 1:

{% raw %}
```yaml
model: Amazon-FMR/Ergo
runtime: vllm-distributed
container: ergo-vllm-local:76fa1e0c83d2
max_nodes: 8

env:
  MAX_JOBS: "2"
  FLASHINFER_NVCC_THREADS: "1"
  OMP_NUM_THREADS: "1"
  TORCH_CUDA_ARCH_LIST: "12.1a"
  FLASHINFER_CUDA_ARCH_LIST: "12.1a"
  NCCL_MAX_NCHANNELS: "4"
  NCCL_MIN_NCHANNELS: "4"
  NCCL_IB_QPS_PER_CONNECTION: "1"
  NCCL_NET: IB
  NCCL_IB_DISABLE: "0"
  NCCL_IB_HCA: rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1,mlx5_0,mlx5_1,mlx5_2,mlx5_3
  NCCL_IB_ROCE_VERSION_NUM: "2"
  NCCL_IB_ADDR_FAMILY: AF_INET
  NCCL_NET_PLUGIN: none
  NCCL_SOCKET_IFNAME: enP7s7
  GLOO_SOCKET_IFNAME: enP7s7
  TP_SOCKET_IFNAME: enP7s7
  NCCL_NVLS_ENABLE: "0"
  NCCL_CROSS_NIC: "1"
  NCCL_IB_MERGE_NICS: "0"
  NCCL_IB_SUBNET_AWARE_ROUTING: "1"
  NCCL_ALGO: Ring
  NCCL_CUMEM_ENABLE: "1"
  NCCL_RUNTIME_CONNECT: "1"
  NCCL_IGNORE_CPU_AFFINITY: "1"
  NCCL_DEBUG: INFO
  NCCL_DEBUG_SUBSYS: INIT,NET
  HF_HUB_OFFLINE: "1"
  TRANSFORMERS_OFFLINE: "1"
  VLLM_NO_USAGE_STATS: "1"
executor_config:
  entrypoint: ""

defaults:
  port: 8000
  host: 0.0.0.0
  served_model_name: Amazon-FMR/Ergo
  tensor_parallel: 8
  gpu_memory_utilization: 0.74
  max_model_len: 262144
  max_num_seqs: 8
  kv_cache_dtype: auto
  max_num_batched_tokens: 2048
  speculative_config: '{"method":"dspark","model":"Amazon-FMR/Ergo-dspark","revision":"dd6ea892381880c614a3b6167efb37ebd6dc781f","num_speculative_tokens":8,"attention_backend":"FLASH_ATTN","draft_sample_method":"probabilistic","rejection_sample_method":"block","enable_adaptive_verification":false}'

command: |
  vllm serve {model} \
    --served-model-name {served_model_name} \
    --host {host} --port {port} \
    --tensor-parallel-size {tensor_parallel} \
    --distributed-executor-backend mp \
    --enable-expert-parallel \
    --disable-custom-all-reduce \
    --attention-backend FLASH_ATTN \
    --kv-cache-dtype {kv_cache_dtype} \
    --enable-ep-weight-filter \
    --tool-call-parser ergo --reasoning-parser ergo \
    --tool-strict-level function --enable-auto-tool-choice \
    --max-model-len {max_model_len} \
    --max-num-seqs {max_num_seqs} \
    --max-num-batched-tokens {max_num_batched_tokens} \
    --gpu-memory-utilization {gpu_memory_utilization} \
    --draft-kv-pool \
    --speculative-config '{speculative_config}'
```
{% endraw %}

Then run the model, with the hosts in cable order. `--offline` makes sparkrun use the image and the model files that are already on the Sparks:

```bash
sparkrun run ergo-ring8.yaml --tp 8 --offline --hosts 192.168.1.11,192.168.1.12,192.168.1.13,192.168.1.14,192.168.1.15,192.168.1.16,192.168.1.17,192.168.1.18
```

**SSH Authorization Error Fix**
If you encounter an authorization-related error when sparkrun tries to connect to itself after running the command, use the following command and re-run sparkrun:

```bash
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys
```

**Verifying the Model is Ready**
Check the NCCL lines of the launch on Spark 1:

{% raw %}
```bash
c=$(docker ps --format '{{.Names}}' | grep sparkrun | head -1)
docker exec $c grep -E "NCCL version|NET/IB : Using|Init COMPLETE|ibv_modify_qp" /tmp/sparkrun_serve.log
```
{% endraw %}

The output must show the NCCL version (2.31.2), `NET/IB : Using` with all four RDMA devices, and `Init COMPLETE`, and no `ibv_modify_qp` lines. When the model starts, you will see an "Application startup complete." message, indicating the model is ready for use.

**Benchmark Results**
Median values obtained on the ring with the [benchmark tool](https://github.com/openzeka/llm-benchmark) (about 120-token prompts, 128-token answers, ten rounds per level) on the model deployed in this manner are as follows:

| Concurrent Requests | TTFT (ms) | Token/s | Latency (s) | Throughput (RPS) |
| ----- | ----- | ----- | ----- | ----- |
| 1 | 571 | 28.28 | 4.53 | 0.22 |
| 2 | 797 | 21.43 | 5.97 | 0.17 |
| 4 | 982 | 15.87 | 8.06 | 0.12 |
| 8 | 1,209 | 11.06 | 11.57 | 0.09 |

## Results and Verification

By following the steps in this document, a fully functional DGX Spark AI cluster consisting of the following components is set up:

| Component | Status | Verification Method |
| :---- | :---- | :---- |
| Management Network (10GbE) | Ready | Inter-node ping successful |
| Ring Network (8 × 200GbE QSFP) | Ready | `setup-cluster.sh --doctor` passed; ib_write_bw ~100-111 Gbps per subnet |
| RoCEv2 / RDMA | Ready | ib_write_lat ~1-3 µs |
| sparkrun Cluster | Ready | sparkrun setup completed |
| NCCL on the ring | Ready | All four RDMA devices and `Init COMPLETE` in the launch log |
| Model Service | Ready | "Application startup complete." message |

**Cluster Health Check Summary**

You can perform the following checks to verify that the installation is complete:

1. **Management network:** Can all nodes ping each other?
2. **Ring cabling:** Does `setup-cluster.sh --doctor --dry-run` pass?
3. **Compute network:** Does each subnet deliver ~100 Gbps in the `ib_write_bw` test?
4. **MTU:** Does the `ping -M do -s 8972` test pass without packet loss on every subnet?
5. **sparkrun mesh:** Does passwordless SSH access work to all nodes?
6. **Model:** Are benchmark results consistent with the table above?

If all checks pass, the cluster is ready for AI workloads.

## Troubleshooting

**Docker Storage Driver Shows `overlay2`**

If you see `overlay2` in the `docker info` output, add the `containerd-snapshotter` feature to the `/etc/docker/daemon.json` file and restart Docker (see Docker Configuration).

**`setup-cluster.sh --doctor` Fails**

Check that the eight management addresses were given in cable order (Spark 1 port 0 → Spark 2 port 1, and so on) and that all eight cables are seated. Undo with `./setup-cluster.sh --restore`, correct the order and run the setup again.

**Jumbo Frame Test with `ping -M do` Fails**

Ensure that the MTU values of the CX7 interfaces on all Sparks are set to 9000: `ip link show`.

**Low RDMA Bandwidth (About 13 Gbps)**

A port that was cabled while the Spark was running sends at only about 13 Gbps. Reboot the Spark with the cables in place and repeat the test.

**Low RDMA Bandwidth (Below ~100 Gbps)**

* Ensure all system and firmware updates have been applied (see System and Firmware Updates).
* Check that cable connections are secure.
* Verify the interface-device mapping with the `ibdev2netdev` output.

**Model Launch Hangs at Startup with `ibv_modify_qp` Errors**

NCCL is trying to connect to a Spark that is not a neighbour and has no cable to it. Check that the recipe contains `NCCL_ALGO: Ring`, `NCCL_CUMEM_ENABLE: '1'` and `NCCL_RUNTIME_CONNECT: '1'`: sparkrun sets `NCCL_CUMEM_ENABLE=0` by default, and the recipe's value must override it. If the log also names `batch_shard.py`, remove `--enable-batch-sharded-sampling` from the command.

**Generation Pauses for Some Seconds**

Check the 10GbE management link of every Spark with `sudo dmesg -T | grep enP7s7`. A link that drops pauses the model until it returns.

**sparkrun SSH Authorization Error**

If you encounter an authorization error when running sparkrun:

```bash
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys
```

Run the command above and re-run sparkrun.
