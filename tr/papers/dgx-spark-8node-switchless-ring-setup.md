---
title: "DGX Spark 8-Node Switch'siz Halka Kurulum Rehberi"
parent: White Papers
nav_order: 12
lang: tr
page_id: dgx-spark-8node-switchless-ring-setup
date: 2026-12-18
card_tag: "Cluster Kurulumu"
description: >-
  Sekiz DGX Spark'tan yüksek hızlı switch olmadan bir AI cluster'ı kurun: halka kablolama,
  sorunlu bağlantıları bulma, on altı alt ağlı adresleme, RDMA testleri, sparkrun ve sekiz
  Spark'ın tamamında çalışan (TP8) 1.1 trilyon parametreli bir model.
permalink: /papers/dgx-spark-8node-switchless-ring-setup/
last_modified_date: 2026-12-18
toc: true
---

{% include updates.html %}

## İçindekiler

1. [Mimari Özet](#mimari-özet)
2. [Ön Koşullar](#ön-koşullar)
3. [DGX Spark Düğümlerin Hazırlığı](#dgx-spark-düğümlerin-hazırlığı)
   - [Sistem ve Firmware Güncellemeleri](#sistem-ve-firmware-güncellemeleri)
   - [Docker Yapılandırması](#docker-yapılandırması)
4. [Management Ağı (10GbE) Bağlantısı](#management-ağı-10gbe-bağlantısı)
5. [Compute Ağı (200GbE QSFP) Fiziksel Bağlantısı](#compute-ağı-200gbe-qsfp-fiziksel-bağlantısı)
6. [Spark'lara sparkrun Yüklenmesi](#sparklara-sparkrun-yüklenmesi)
   - [Kullanıcı ve SSH Yapılandırması](#kullanıcı-ve-ssh-yapılandırması)
   - [sparkrun Kurulumu](#sparkrun-kurulumu)
7. [Halka Ağının Yapılandırılması](#halka-ağının-yapılandırılması)
8. [Hız ve RDMA Testleri](#hız-ve-rdma-testleri)
9. [sparkrun ile Model Çalıştırma](#sparkrun-ile-model-çalıştırma)
10. [Sonuç ve Doğrulama](#sonuç-ve-doğrulama)
11. [Sorun Giderme](#sorun-giderme)

Bu doküman, sekiz NVIDIA DGX Spark node'undan oluşan switch'siz bir cluster'ın kurulum ve yapılandırma adımlarını baştan sona anlatmaktadır. Node'ların her biri, yüksek hızlı bir ağ switch'i olmadan, iki komşusuna doğrudan bir halka şeklinde bağlanır. Cluster, dağıtık AI iş yüklerini ve model çalıştırmayı yönetmek için **sparkrun** araç setini kullanır.

Doküman; management ağının hazırlanmasını, ConnectX-7 QSFP portlarının halka şeklinde kablolanmasını, halka adreslemesini, RoCEv2/RDMA testlerini, SSH erişimini, bir modelin sekiz Spark'a tensör paralelliğiyle (TP8) dağıtılarak çalıştırılmasını ve cluster sağlık kontrollerini kapsar. Kablolardan oluşan bir halkanın tensör paralel çıkarım için neden yeterli olduğu ve 200 Gb/s switch ile karşılaştırması [Sekiz DGX Spark ile Switch Olmadan TP8 Çıkarım]({{ '/papers/dgx-spark-8node-switchless-ring-tensor-parallel/' | relative_url }}) çalışmasında anlatılmaktadır. Aynı kurulumun dört Spark'lık hâli [DGX Spark HPC Developer Kit Kurulum Rehberi]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }})'nde yer alır.

**Not:** NVIDIA, doğrudan kablolamayı en fazla dört Spark için destekler; beş ve daha fazlası için [cluster rehberi](https://docs.nvidia.com/sync/latest/cluster-assistant.html) switch kullanılmasını söyler. Sekiz Spark'lık halka, burada anlatıldığı gibi elle yapılandırılır. Dörder Spark üzerinde iki model sunmak veya Spark'ları depolamaya 200 Gb/s ile bağlamak için switch kullanan [DGX Spark 8-Node AI Cluster Kurulum Rehberi]({{ '/papers/dgx-spark-8node-cluster-setup/' | relative_url }})'ni izleyin.

## Mimari Özet

| Bileşen | Açıklama |
| :---- | :---- |
| **DGX Spark × 8** | Her birinde iki adet 200GbE QSFP portlu bir ConnectX-7 adaptörü bulunur; halka iki portu da kullanır |
| **QSFP doğrudan bağlantı kablosu × 8** | Komşu her Spark çifti arasında bir kablo |
| **sparkrun** | Cluster yönetimi, SSH mesh ve model çalıştırma araç seti |
| **spark-vllm-docker `setup-cluster.sh`** | ConnectX-7 arayüzlerine halka adreslerini atar |

Her Spark'ın port 0'ı bir sonraki Spark'ın port 1'ine bağlanır; son Spark da halkayı ilk Spark'a bağlayarak kapatır. Her kablo yaklaşık 200 Gb/s RDMA bant genişliği taşır. Her Spark, diğer yedi Spark'ın ikisine kabloyla bağlıdır; tensör paralelliği daha fazlasına ihtiyaç duymaz.

## Ön Koşullar

**Donanım**

* 8× NVIDIA DGX Spark sistemi
* [DGX Spark kullanım kılavuzundaki](https://docs.nvidia.com/dgx/dgx-spark/spark-clustering.html#the-qsfp-ports-and-cables) onaylı listeden, 200 Gb/s Ethernet için 8× QSFP doğrudan bağlantı kablosu
* Cat6 kablolar ve mevcut ağınızda her Spark için boş bir RJ45 portu (management ağı)

**Yazılım ve İşletim Sistemi**

* DGX OS (her Spark sisteminde kurulu)
* İnternet erişimi (paket indirmeleri, güncellemeler, model imajı ve model için)
* Bu dokümanda kullanılan model için her Spark'ta yaklaşık 700 GB boş disk alanı

**Bilgi ve Erişim**

* Linux komut satırı temel bilgisi
* Tüm cihazlara fiziksel erişim (kablo bağlantıları için)

**DGX Spark OS Kurulumu**

DGX Spark OS kurulumu için aşağıdaki videoyu kullanabilirsiniz:

[NVIDIA DGX Spark Kurulumu Part 1](https://www.youtube.com/watch?v=-z8GqGKDyXE)

## **DGX Spark Düğümlerin Hazırlığı**

Fiziksel bağlantılar ve ağ yapılandırmalarına geçmeden önce tüm Spark sistemlerinin güncel yazılım ve firmware sürümlerini kullandığından emin olunmalıdır. Kurulum sırasında karşılaşılan performans problemlerinin önemli bir kısmı eski sürücüler, eksik güncellemeler veya firmware uyumsuzluklarından kaynaklanabilmektedir.

Aşağıdaki işlemler sekiz Spark sisteminin hepsinde uygulanmalıdır.

### **Sistem ve Firmware Güncellemeleri**

İlk olarak işletim sistemi paketleri güncellenir:

```bash
sudo apt update
sudo apt dist-upgrade
```

Daha sonra sistem firmware'leri güncellenir:

```bash
sudo fwupdmgr refresh --force
sudo fwupdmgr upgrade
```

DGX Dashboard üzerinden herhangi bir güncelleme olup olmadığı kontrol edilir, varsa uygulanır:

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/01-dgx-dashboard.png' | relative_url }})

Güncellemelerin tamamlanmasının ardından sistem yeniden başlatılır:

```bash
sudo reboot
```

Güncel olmayan firmware sürümleri, bağlantıların beklenen hıza ulaşmasını engelleyebilir. Bu nedenle kurulumun ilk adımı olarak tüm sistemlerin güncellenmesi önerilir.

### **Docker Yapılandırması**

Sonraki adımlarda kullanılacak container tabanlı araçların sudo gerektirmeden çalıştırılabilmesi için her bir Spark üzerinde Docker post-install işlemleri uygulanır.

Öncelikle mevcut kullanıcı Docker grubuna eklenir:

```bash
sudo groupadd docker
sudo usermod -aG docker $USER
newgrp docker
```

Yapılandırmanın başarılı olduğu aşağıdaki test ile doğrulanabilir:

```bash
docker run hello-world
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/02-docker-hello.png' | relative_url }})

Komutun başarılı şekilde çalışması ve Docker'ın örnek container'ı başlatabilmesi, sonraki adımlarda kullanılacak container tabanlı araçlar için gerekli hazırlığın tamamlandığını gösterir.

**Depolama Sürücüsünün Kontrolü**

Tüm Spark düğümlerinde Docker depolama sürücüsünü kontrol edin. `docker info` çıktısında Storage Driver değeri `overlayfs` olmalıdır. `overlay2` veya farklı bir depolama sürücüsü görünüyorsa Docker'ı containerd snapshotter (`overlayfs`) kullanacak şekilde yapılandırın ve Docker servisini yeniden başlatın; böylece tüm düğümlerde aynı çalışma ortamı sağlanır.

Mevcut depolama sürücüsünü aşağıdaki komutla kontrol edin:

{% raw %}
```bash
docker info -f 'Driver={{.Driver}} DriverStatus={{.DriverStatus}} DockerRootDir={{.DockerRootDir}}'
```
{% endraw %}

Çıktıda sürücü `overlay2` olarak görünüyorsa aşağıdaki yapılandırmayı uygulayın:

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

Aynı kontrol komutunu tekrar çalıştırın ve depolama sürücüsünün `overlayfs` olduğunu doğrulayın.

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/03-docker-storage.png' | relative_url }})

## Management Ağı (10GbE) Bağlantısı

Management ağı için mevcut ağınız kullanılır. Her DGX Spark'ın 10GbE Ethernet portunu Cat6 kablo ile switch'inizin veya router'ınızın bir RJ45 portuna bağlayın. Kablo takıldıktan sonra ilgili portun bağlantı göstergesinin yandığını teyit edin.

Sekiz Spark'ın da aynı management ağında olması gerekir. Bu ağ SSH erişiminin yanında çıkarım motorunun başlangıçtaki el sıkışmasını ve koordinasyonunu da taşır, çünkü tek bir halka kablosu sekiz Spark'ın hepsine ulaşmaz. Bu nedenle model çalışırken ağın kesilmemesi gerekir.

Spark masaüstünde bir terminal açın ve cihazın IP adresi alıp almadığını kontrol edin:

```bash
ip addr show
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/04-ip-addr.png' | relative_url }})

Çıktıda, örnekte olduğu gibi 10GbE arayüzünde (`enP7s7`) bir IP adresi görüyorsanız management ağı üzerinden SSH erişimi sağlanabilir. IP adresi alınmamışsa DGX OS masaüstü üzerinden manuel olarak atayın:

1. Sağ üst köşedeki ağ simgesine tıklayın → Wired Settings seçin
2. İlgili 10GbE bağlantısının yanındaki dişli (⚙) simgesine tıklayın
3. IPv4 sekmesine geçin
4. Method alanını Manual olarak değiştirin
5. Aşağıdaki bilgileri girin:
- Address: 192.168.1.11 (her Spark için farklı ve kendi ağınıza uygun olarak, örneğin .12–.18)
- Netmask: 255.255.255.0
- Gateway: 192.168.1.1 (varsa, yoksa boş bırakın)
- DNS: 1.1.1.1,8.8.8.8
6. Apply butonuna basın ve bağlantıyı kapatıp tekrar açın

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/05-wired-settings.png' | relative_url }})

İnternet erişimi varsa 10GbE management bağlantısı hazırdır. Diğer yedi Spark üzerinde de aynı adımları tekrarlayın ve her birine farklı bir IP adresi atayın.

**Düğümler Arası Erişim Kontrolü**

Management ağı üzerinden tüm Spark'ların birbirini görebildiğini teyit edin. Spark 1 üzerinden diğerlerine ping atın:

```bash
ping -c 4 192.168.1.12
ping -c 4 192.168.1.13
ping -c 4 192.168.1.14
ping -c 4 192.168.1.15
ping -c 4 192.168.1.16
ping -c 4 192.168.1.17
ping -c 4 192.168.1.18
```

Tüm ping'ler başarılıysa management ağı hazırdır ve tüm düğümler birbiriyle iletişim kurabiliyor demektir.

## Compute Ağı (200GbE QSFP) Fiziksel Bağlantısı

Bu kurulumda her Spark, iki ConnectX-7 QSFP portu üzerinden iki komşusuna bağlanır ve sekiz kablodan oluşan bir halka oluşur. Spark'a arkadan bakıldığında **port 0**, RJ45 Ethernet portuna en yakın QSFP portudur; **port 1** ise ondan uzak olanıdır.

**Kablo Planı**

Spark'ları kablolayacağınız sırayla 1'den 8'e kadar numaralandırın; Spark 1 baş düğümdür. Her Spark'ın port 0'ını bir sonraki Spark'ın port 1'ine bağlayın:

| Kablo | Kaynak | Hedef |
| ----- | ----- | ----- |
| 1 | Spark1 Port0 | Spark2 Port1 |
| 2 | Spark2 Port0 | Spark3 Port1 |
| 3 | Spark3 Port0 | Spark4 Port1 |
| 4 | Spark4 Port0 | Spark5 Port1 |
| 5 | Spark5 Port0 | Spark6 Port1 |
| 6 | Spark6 Port0 | Spark7 Port1 |
| 7 | Spark7 Port0 | Spark8 Port1 |
| 8 | Spark8 Port0 | Spark1 Port1 |

![Sekiz Spark'lık halka: port 0'dan bir sonraki Spark'ın port 1'ine, kablo başına iki alt ağ]({{ '/papers/dgx-spark-8node-switchless-ring-setup/images/topology.png' | relative_url }})

Kablolar **sekiz Spark'ın tamamından geçen tek bir halka** oluşturmalıdır. Dörder Spark'lık iki ayrı halka, tek tek Spark'lara bakıldığında doğru görünür ama çalışmaz. Spark'lar üst üste duruyorsa yukarıdan aşağıya şu sırayla numaralandırın; böylece hiçbir kablo iki konumdan fazlasını aşmaz: 1, 8, 2, 7, 3, 6, 4, 5.

**Kablolamadan sonra, tüm kablolar takılıyken sekiz Spark'ı da yeniden başlatın.** DGX OS, açılışta kablosu takılı olmayan ConnectX-7'yi kapatır. Spark çalışırken kablosu takılan bir port 200 Gb/s hızında bağlantı kurar, ancak bir sonraki yeniden başlatmaya kadar yalnızca yaklaşık 13 Gb/s hızında veri gönderebilir.

**Bağlantı Kontrolü**

On altı konnektörden birindeki sorun bütün cluster'ı durdurur; bu nedenle ağı yapılandırmadan önce bağlantıları kontrol edin. Her Spark'ta çalıştırın:

```bash
for i in enp1s0f0np0 enp1s0f1np1; do
  echo "$i link=$(cat /sys/class/net/$i/carrier) speed=$(cat /sys/class/net/$i/speed) changes=$(cat /sys/class/net/$i/carrier_changes)"
done
```

İki port da `link=1 speed=200000` göstermelidir. Komutu bir dakika sonra yeniden çalıştırın: `changes` değeri aynı kalmalıdır. Bağlantı yoksa veya `changes` artmaya devam ediyorsa konnektörleri iki uçta da yerine oturana kadar itin, sorun sürerse kabloyu değiştirin ve kablonun bağladığı iki Spark'ı da yeniden başlatın.

## Spark'lara sparkrun Yüklenmesi

### Kullanıcı ve SSH Yapılandırması

Ağ yapılandırması tamamlandıktan sonra Spark sistemlerinin birbirleriyle şifresiz olarak haberleşebilmesi için tüm node'larda ortak bir kullanıcı oluşturulmalıdır. sparkrun bu kullanıcı üzerinden tüm node'lara SSH ile bağlanır ve cluster yönetim işlemlerini gerçekleştirir.

**Hostname Ayarlama**
Her Spark'a benzersiz bir hostname verin. Bu, SSH known_hosts yönetimi, log analizi ve cluster node takibi için gereklidir:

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

**Ortak Kullanıcı Oluşturma**
Tüm Spark sistemlerinde aynı kullanıcı adı oluşturulmalıdır. Bu dokümanda `nvidia` kullanıcı adı kullanılmaktadır. Aşağıdaki komutları sekiz Spark sisteminin hepsinde çalıştırın:

```bash
sudo useradd -m nvidia
sudo usermod -aG sudo nvidia
sudo passwd nvidia
```

Tüm sistemlerde aynı şifreyi kullanın; bu, yönetim süreçlerini kolaylaştırır. sparkrun SSH mesh kurulumu sırasında ilk bağlantıda bu şifre sorulur, sonrasında anahtar tabanlı kimlik doğrulamaya geçilir.

**Passwordless Sudo Yapılandırması**

sparkrun ve halka kurulum aracı komutları sudo ile çalıştırır. Her seferinde şifre sorulmaması için passwordless sudo ayarlanmalıdır:

```bash
echo "nvidia ALL=(ALL) NOPASSWD:ALL" | sudo tee /etc/sudoers.d/nvidia
sudo chmod 440 /etc/sudoers.d/nvidia
```

![]({{ '/papers/dgx-spark-3node-cluster-setup/images/07-passwordless-sudo.png' | relative_url }})

### sparkrun Kurulumu

Kurulum Spark 1 üzerinde `nvidia` kullanıcısının hesabında yapılır.

```bash
su - nvidia
```

Önce `uv` paketini kurun:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.bashrc
```

Sonra sparkrun'ı kurun:

```bash
uvx sparkrun setup
```

Kurulum sırasında sorulan sorulara şu cevapları verin:

1. Sekiz Spark'ın management IP adreslerini, Spark 1'den başlayarak **kablo sırasıyla** girin
2. Cluster için bir isim verin
3. SSH kullanıcı adı olarak önceki adımda oluşturulan `nvidia` adını girin
4. MESH kurulumu için Y seçin
5. "Configure CX7 networking?" sorusuna **N** deyin. Halka adresleri bir sonraki bölümde atanır; sparkrun'ın kendi halka seçeneği üç Spark içindir.
6. "Add 'nvidia' to the docker group on all hosts?" sorusuna Y deyin
7. "Install sudoers entries?" sorusuna Y deyin
8. "Install earlyoom?" sorusuna Y deyin
9. "Setup complete" mesajı geldiğinde kurulum başarıyla tamamlanmış demektir

## Halka Ağının Yapılandırılması

Halkada her kablo için iki alt ağ gerekir: ConnectX-7 portunun iki PCIe yarısının her biri için bir tane, toplamda on altı alt ağ. NVIDIA'nın [Connect Multiple DGX Sparks](https://build.nvidia.com/spark/connect-multiple-sparks/overview) playbook'unun da kullandığı [spark-vllm-docker](https://github.com/eugr/spark-vllm-docker) kurulum aracı bunları tek seferde atar. Spark 1 üzerinde, sekiz management adresini kablo sırasıyla vererek çalıştırın:

```bash
git clone https://github.com/eugr/spark-vllm-docker.git
cd spark-vllm-docker
./setup-cluster.sh 192.168.1.11 192.168.1.12 192.168.1.13 192.168.1.14 192.168.1.15 192.168.1.16 192.168.1.17 192.168.1.18 --topology ring --dry-run
```

Dry run hiçbir şeyi değiştirmeden planı gösterir. Halka sırasının kablolamanızla eşleştiğini kontrol edin:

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

Ardından yapılandırmayı uygulayın ve aracın kontrollerini çalıştırın:

```bash
./setup-cluster.sh 192.168.1.11 192.168.1.12 192.168.1.13 192.168.1.14 192.168.1.15 192.168.1.16 192.168.1.17 192.168.1.18 --topology ring --yes
./setup-cluster.sh --doctor --dry-run
```

Araç adresleri her Spark'ta `/etc/netplan/98-spark-vllm-docker.yaml` dosyasına yazar, ConnectX-7 arayüzlerinde MTU'yu 9000 yapar ve sekiz Spark arasında şifresiz SSH'ı kurar. Ayrıca bir geri yükleme kaydı tutar: `./setup-cluster.sh --restore` yapılandırmayı geri alır. Kontrolün şu satırla bitmesi gerekir:

```
Doctor: all saved configuration, CX7 links, SSH, and Docker checks passed.
```

Kontrol başarısız olursa Spark'lar büyük olasılıkla kablo sırasına göre girilmemiştir. Bu Spark'lardan bazıları daha önce daha küçük bir halkada kullanıldıysa önce eski baş düğümde `./setup-cluster.sh --restore` komutunu çalıştırın.

## Hız ve RDMA Testleri

Bu adımda her halka kablosunun çalıştığını ve RoCEv2 üzerinden RDMA iletişiminin beklendiği gibi performans verdiğini doğrulayacağız. Testler komşu Spark'lar arasında yapılır.

**IP Ataması Referansı**
Kurulum aracının atadığı IP adresleri aşağıdadır. Sizin management adresleriniz farklı olacaktır; halka adresleri aynı düzeni izler:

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

Her kabloda iki alt ağ bulunur (toplam on altı):

- Kablo 1 (Spark 1 → Spark 2): 10.20.0.0/24 + 10.20.1.0/24
- Kablo 2 (Spark 2 → Spark 3): 10.20.2.0/24 + 10.20.3.0/24
- Kablo 3 (Spark 3 → Spark 4): 10.20.4.0/24 + 10.20.5.0/24
- Kablo 4 (Spark 4 → Spark 5): 10.20.6.0/24 + 10.20.7.0/24
- Kablo 5 (Spark 5 → Spark 6): 10.20.8.0/24 + 10.20.9.0/24
- Kablo 6 (Spark 6 → Spark 7): 10.20.10.0/24 + 10.20.11.0/24
- Kablo 7 (Spark 7 → Spark 8): 10.20.12.0/24 + 10.20.13.0/24
- Kablo 8 (Spark 8 → Spark 1): 10.20.14.0/24 + 10.20.15.0/24

Aşağıdaki testler kablo 1 üzerinden yapılır; diğer yedi kablo için ilgili adreslerle tekrarlayın.

**IP ve MTU Testi**
Spark 1'den Spark 2'ye ping atarak bağlantıyı ve jumbo frame desteğini test edin:

```bash
# On Spark 1:
ping -c 4 10.20.0.12
ping -M do -s 8972 -c 4 10.20.0.12
```

İlk ping normal bağlantıyı, ikinci ping 9000 byte MTU'yu test eder. `-M do` fragmentation'ı engeller; paket düşmezse MTU 9000 uçtan uca çalışıyor demektir.

İkinci alt ağ için de tekrarlayın:

```bash
ping -c 4 10.20.1.12
ping -M do -s 8972 -c 4 10.20.1.12
```

**TCP Throughput Testi (iperf3)**
Ethernet/IP katmanı üzerinden temel bant genişliğini ölçün. Bu test RDMA değildir; CPU'nun da devrede olduğu TCP üzerinden yapılır.

```bash
# On Spark 2 (server):
iperf3 -s
# On Spark 1 (client):
iperf3 -c 10.20.0.12 -P 8 -t 30
```

`-P 8` sekiz paralel akış, `-t 30` otuz saniyelik test süresi anlamına gelir. Beklenen sonuç: toplamda ~100-120 Gbps throughput.

Not: iperf3 kurulu değilse yükleyin:

```bash
sudo apt install iperf3
```

**RDMA Cihazlarını Belirleme**
RDMA cihaz adlarını listeleyin:

```bash
ibdev2netdev
```

Örnek çıktı:

```
rocep1s0f0 port 1 ==> enp1s0f0np0 (Up)
rocep1s0f1 port 1 ==> enp1s0f1np1 (Up)
roceP2p1s0f0 port 1 ==> enP2p1s0f0np0 (Up)
roceP2p1s0f1 port 1 ==> enP2p1s0f1np1 (Up)
```

Dört cihazın da her Spark'ta `Up` olması gerekir: ikisi bir sonraki Spark'a (port 0), ikisi bir önceki Spark'a (port 1) bakar. Adlar Spark'tan Spark'a değişebilir, örneğin `mlx5_0`–`mlx5_3` olabilir; aşağıdaki testlerde ilgili Spark'ın gösterdiği adları kullanın.

**RDMA Write Testi (ib_write_bw)**
RoCEv2 üzerinden RDMA write işleminin bant genişliğini ölçün. Bu test, CPU devreye girmeden yapılan doğrudan bellek transferini ölçer.

**Alt ağ 10.20.0.0/24:**
Spark 2 üzerinde (sunucu):

```bash
ib_write_bw -d rocep1s0f1 -F --report_gbits
```

Spark 1 üzerinde (istemci):

```bash
ib_write_bw -d rocep1s0f0 -F --report_gbits 10.20.0.12
```

Beklenen sonuç: ~100-111 Gbps.

**Alt ağ 10.20.1.0/24:**
Spark 2 üzerinde (sunucu):

```bash
ib_write_bw -d roceP2p1s0f1 -F --report_gbits
```

Spark 1 üzerinde (istemci):

```bash
ib_write_bw -d roceP2p1s0f0 -F --report_gbits 10.20.1.12
```

Beklenen sonuç: ~100-111 Gbps.

İki arayüz de ~100 Gbps veriyorsa her kablo toplamda ~200 Gbps RDMA bant genişliği taşıyor demektir.

**RDMA Read Testi (ib_read_bw)**
RDMA read işleminin bant genişliğini ölçün:

**Alt ağ 10.20.0.0/24:**
Spark 2 üzerinde (sunucu):

```bash
ib_read_bw -d rocep1s0f1 -F --report_gbits
```

Spark 1 üzerinde (istemci):

```bash
ib_read_bw -d rocep1s0f0 -F --report_gbits 10.20.0.12
```

Beklenen sonuç: ~95-110 Gbps.

**Alt ağ 10.20.1.0/24:**
Spark 2 üzerinde (sunucu):

```bash
ib_read_bw -d roceP2p1s0f1 -F --report_gbits
```

Spark 1 üzerinde (istemci):

```bash
ib_read_bw -d roceP2p1s0f0 -F --report_gbits 10.20.1.12
```

Beklenen sonuç: ~95-110 Gbps.

**RDMA Latency Testi (ib_write_lat)**
Spark 2 üzerinde (sunucu):

```bash
ib_write_lat -d rocep1s0f1
```

Spark 1 üzerinde (istemci):

```bash
ib_write_lat -d rocep1s0f0 10.20.0.12
```

Beklenen sonuç: ~1-3 mikrosaniye gecikme.

## sparkrun ile Model Çalıştırma

Bu adımda sparkrun üzerinden çok node'lu bir çıkarım iş yükü çalıştırarak cluster'ın uçtan uca çalıştığını doğrulayacağız.

**Model ve Recipe**
Bu testte Amazon Ergo modeli (1.1 trilyon parametre), vLLM'in bu model için yayımladığı imajla, sekiz Spark'a tensör paralelliğiyle (TP8) dağıtılarak çalıştırılır. Halkada recipe'nin `env` bölümü, tüm iletişimi komşu bağlantılar üzerinde tutan bir grup NCCL ayarı içerir:

- dört RDMA cihazının hepsi (`NCCL_IB_HCA`) ve her eşe ona giden kablo üzerinden ulaşılmasını sağlayan alt ağa göre yönlendirme. Liste iki cihaz adı türünü de içerir; NCCL, bir Spark'ta bulunmayan adları yok sayar;
- halka all-reduce algoritması (`NCCL_ALGO=Ring`), çünkü NCCL'in tree algoritması komşu olmayan Spark'lar arasında bağlantı gerektirir;
- tembel bağlantı (`NCCL_CUMEM_ENABLE=1`, `NCCL_RUNTIME_CONNECT=1`), böylece NCCL başlangıçta bu Spark'lara bağlanmaya hiç çalışmaz;
- başlangıç el sıkışmasının management ağı (`enP7s7`) üzerinden yapılması.

Her ayarın ne işe yaradığı [Dört DGX Spark ile Switch Olmadan TP4 Çıkarım]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}) çalışmasının 8. bölümünde anlatılmaktadır. Aynı blok diğer vLLM ve SGLang recipe'leriyle de çalışır. `--enable-batch-sharded-sampling` gibi all-to-all gerektiren motor seçenekleri halkada çalışmaz.

**Modelin Çalıştırılması**
İmajı **her** Spark'a indirin ve ona sabit bir yerel ad verin:

```bash
docker pull vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc
docker tag vllm/vllm-openai@sha256:76fa1e0c83d260a2c2590af53b7a699037bc1f7c2bbcc34f12a6707aabad16bc ergo-vllm-local:76fa1e0c83d2
```

Her Spark'ta modelin (626 GB) ve taslak modelinin de bulunması gerekir. Bunları bir kez Spark 1'e indirin ve halka kablosu üzerinden Spark 2'ye kopyalayın:

```bash
uvx --from huggingface_hub hf download Amazon-FMR/Ergo
uvx --from huggingface_hub hf download Amazon-FMR/Ergo-dspark
cd ~/.cache/huggingface/hub
rsync -a models--Amazon-FMR--Ergo models--Amazon-FMR--Ergo-dspark 10.20.0.12:.cache/huggingface/hub/
```

Kopyalamayı Spark 2'den Spark 3'e (`10.20.2.13`) ve bu şekilde Spark 8'e kadar tekrarlayın.

Aşağıdaki YAML dosyasını Spark 1 üzerinde *ergo-ring8.yaml* adıyla kaydedin:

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

Ardından host'ları kablo sırasıyla vererek modeli çalıştırın. `--offline`, sparkrun'ın Spark'larda zaten bulunan imajı ve model dosyalarını kullanmasını sağlar:

```bash
sparkrun run ergo-ring8.yaml --tp 8 --offline --hosts 192.168.1.11,192.168.1.12,192.168.1.13,192.168.1.14,192.168.1.15,192.168.1.16,192.168.1.17,192.168.1.18
```

**SSH Authorization Hatası Çözümü**
sparkrun komutu çalıştırıldıktan sonra kendine bağlanırken authorization ile ilgili bir hata alınırsa aşağıdaki komutu çalıştırın ve sparkrun'ı tekrar başlatın:

```bash
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys
```

**Modelin Hazır Olduğunun Doğrulanması**
Spark 1 üzerinde başlatmanın NCCL satırlarını kontrol edin:

{% raw %}
```bash
c=$(docker ps --format '{{.Names}}' | grep sparkrun | head -1)
docker exec $c grep -E "NCCL version|NET/IB : Using|Init COMPLETE|ibv_modify_qp" /tmp/sparkrun_serve.log
```
{% endraw %}

Çıktıda NCCL sürümü (2.31.2), dört RDMA cihazının hepsiyle birlikte `NET/IB : Using` ve `Init COMPLETE` görünmeli, `ibv_modify_qp` satırı olmamalıdır. Model başladığında "Application startup complete." mesajını görürsünüz; artık model kullanıma hazırdır.

**Benchmark Sonuçları**
Bu şekilde ayağa kalkan modelde, halkada [benchmark aracıyla](https://github.com/openzeka/llm-benchmark) yapılan testlerde (yaklaşık 120 token'lık prompt'lar, 128 token'lık cevaplar, her seviyede on tur) elde edilen medyan değerler şöyledir:

| Eşzamanlı İstek | TTFT (ms) | Token/sn | Gecikme (sn) | Verim (RPS) |
| ----- | ----- | ----- | ----- | ----- |
| 1 | 571 | 28.28 | 4.53 | 0.22 |
| 2 | 797 | 21.43 | 5.97 | 0.17 |
| 4 | 982 | 15.87 | 8.06 | 0.12 |
| 8 | 1,209 | 11.06 | 11.57 | 0.09 |

## Sonuç ve Doğrulama

Bu dokümandaki adımları izleyerek aşağıdaki bileşenlerden oluşan, tamamen çalışır durumda bir DGX Spark AI cluster'ı kurulmuş olur:

| Bileşen | Durum | Doğrulama Yöntemi |
| :---- | :---- | :---- |
| Management Ağı (10GbE) | Hazır | Düğümler arası ping başarılı |
| Halka Ağı (8 × 200GbE QSFP) | Hazır | `setup-cluster.sh --doctor` başarılı; ib_write_bw alt ağ başına ~100-111 Gbps |
| RoCEv2 / RDMA | Hazır | ib_write_lat ~1-3 µs |
| sparkrun Cluster | Hazır | sparkrun setup tamamlandı |
| Halkada NCCL | Hazır | Başlatma kaydında dört RDMA cihazı ve `Init COMPLETE` |
| Model Servisi | Hazır | "Application startup complete." mesajı |

**Cluster Sağlık Kontrolü Özeti**

Kurulumun tamamlandığını doğrulamak için aşağıdaki kontrolleri yapabilirsiniz:

1. **Management ağı:** Tüm düğümler birbirine ping atabiliyor mu?
2. **Halka kablolaması:** `setup-cluster.sh --doctor --dry-run` başarılı mı?
3. **Compute ağı:** `ib_write_bw` testinde her alt ağ ~100 Gbps veriyor mu?
4. **MTU:** `ping -M do -s 8972` testi her alt ağda paket kaybı olmadan geçiyor mu?
5. **sparkrun mesh:** Tüm node'lara şifresiz SSH erişimi çalışıyor mu?
6. **Model:** Benchmark sonuçları yukarıdaki tabloyla tutarlı mı?

Tüm kontroller başarılıysa cluster AI iş yükleri için hazırdır.

## Sorun Giderme

**Docker Storage Driver `overlay2` Görünüyor**

`docker info` çıktısında `overlay2` görüyorsanız `/etc/docker/daemon.json` dosyasına `containerd-snapshotter` özelliğini ekleyin ve Docker'ı yeniden başlatın (bkz. Docker Yapılandırması).

**`setup-cluster.sh --doctor` Başarısız**

Sekiz management adresinin kablo sırasıyla (Spark 1 port 0 → Spark 2 port 1 ve devamı) girildiğini ve sekiz kablonun da sağlam takılı olduğunu kontrol edin. `./setup-cluster.sh --restore` ile geri alın, sırayı düzeltin ve kurulumu tekrar çalıştırın.

**`ping -M do` ile Jumbo Frame Testi Başarısız**

Tüm Spark'larda CX7 arayüzlerinin MTU değerinin 9000 olduğundan emin olun: `ip link show`.

**RDMA Bant Genişliği Düşük (Yaklaşık 13 Gbps)**

Spark çalışırken kablosu takılan bir port yalnızca yaklaşık 13 Gbps hızında veri gönderir. Kablolar takılıyken Spark'ı yeniden başlatın ve testi tekrarlayın.

**RDMA Bant Genişliği Düşük (~100 Gbps Altında)**

* Tüm sistem ve firmware güncellemelerinin yapıldığından emin olun (bkz. Sistem ve Firmware Güncellemeleri).
* Kablo bağlantılarının sağlam olduğunu kontrol edin.
* `ibdev2netdev` çıktısı ile arayüz-cihaz eşleşmesini doğrulayın.

**Model Başlatılırken `ibv_modify_qp` Hatalarıyla Takılıyor**

NCCL, komşu olmayan ve aralarında kablo bulunmayan bir Spark'a bağlanmaya çalışıyordur. Recipe'de `NCCL_ALGO: Ring`, `NCCL_CUMEM_ENABLE: '1'` ve `NCCL_RUNTIME_CONNECT: '1'` bulunduğunu kontrol edin: sparkrun varsayılan olarak `NCCL_CUMEM_ENABLE=0` ayarlar ve recipe'deki değerin bunu geçersiz kılması gerekir. Kayıtta `batch_shard.py` da geçiyorsa komuttan `--enable-batch-sharded-sampling` seçeneğini kaldırın.

**Üretim Birkaç Saniyeliğine Duruyor**

Her Spark'ın 10GbE management bağlantısını `sudo dmesg -T | grep enP7s7` ile kontrol edin. Kopan bir bağlantı, geri gelene kadar modeli durdurur.

**sparkrun SSH Authorization Hatası**

sparkrun çalıştırıldığında authorization hatası alırsanız:

```bash
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys
```

Komutu çalıştırın ve sparkrun'ı tekrar başlatın.
