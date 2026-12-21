---
title: Jetson AGX Thor'da 4×25GbE Ağ ve NCCL Düşük Gecikme Optimizasyonu
parent: White Papers
nav_order: 24
lang: tr
page_id: jetson-agx-thor-4x25gbe-nccl-latency
date: 2026-12-21
card_tag: "Teknik Rehber"
description: >-
  İki düğümlü Jetson AGX Thor kümesi: 4×25GbE bant genişliği ayarları, AF_XDP doğrulaması ve
  küçük mesajlı NCCL all-reduce gecikmesini ~7× düşüren donanım kesme birleştirme optimizasyonu.
permalink: /papers/jetson-agx-thor-4x25gbe-nccl-latency/
last_modified_date: 2026-12-21
toc: true
---

> **Yayın tarihi:** Aralık 2026
> **Kapsam:** Jetson AGX Thor üzerindeki dört adet 25GbE MGBE arayüzünün (`mgbe0_0`–`mgbe3_0`) teorik sınırları, TCP ve AF_XDP Zero-Copy performansı, native RoCE/RDMA durumu ve çalışma zamanında (runtime) DTB veya çekirdek modülü değişikliği gerektirmeyen düşük gecikme optimizasyon yöntemi.
> **Not:** Ölçüm sonuçları Bölüm 2'de belirtilen yazılım ve ayarlarla iki Jetson AGX Thor Developer Kit'e özgüdür. Ayar değerlerini başlangıç noktası kabul edin ve kendi donanımınız ile iş yükünüzde yeniden ölçün.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Yönetici Özeti {#executive-summary}

**Yönetici Özeti:** İki Jetson AGX Thor Developer Kit arasındaki 4×25GbE bağlantı, tek bir 100 Gbps arayüz değil dört bağımsız 25 Gbps hattından oluşur. Varsayılan yapılandırmada tek port TCP verimi **11,8 Gbps** ve küçük mesaj gecikmesi (ping RTT / 5 KB NCCL all-reduce) **~0,84 ms** düzeyindedir. Çok iş parçacıklı NAPI, IRQ afinite dağıtımı, DMA-FQ ve Jumbo Frame optimizasyonları ile 4 port toplam TCP verimi **67–69 Gbps** bandına çıkmıştır. Ancak asıl darboğaz olan sabit donanım kesme birleştirme (*interrupt coalescing*) parametreleri düşürüldüğünde, ping RTT **~0,05 ms** seviyesine ve 5 KB NCCL all-reduce gecikmesi **0,843 ms'den 0,119 ms'ye (~7× iyileşme)** inmiştir.

---

## 1. Giriş ve Problem Tanımı {#introduction}

Çok düğümlü yapay zeka çıkarımı (multi-node inference), özellikle Tensor Parallelism (TP) gibi sık senkronizasyon gerektiren iş yüklerinde yüksek bant genişliğinden ziyade düşük küçük mesaj gecikmesine (*small-message latency*) duyarlıdır. İki Jetson AGX Thor Developer Kit üzerinde yürütülen doğrulama testlerinde, varsayılan ağ sürücüsü ayarlarıyla oluşan ~0,84 ms'lik gecikme, her bir çıkarım adımında tekrarlanan kolektif iletişim (*all-reduce*) çağrılarıyla birleşerek ciddi bir sabit bekleme süresi yaratmaktadır.

Bu çalışma, Jetson AGX Thor üzerindeki dört adet 25GbE MGBE arayüzünün (`mgbe0_0`–`mgbe3_0`) teorik sınırlarını, TCP ve AF_XDP Zero-Copy performansını, native RoCE/RDMA durumunu ve çalışma zamanında (*runtime*) DTB veya çekirdek modülü değişikliği gerektirmeyen düşük gecikme optimizasyon metodolojisini mühendisler ve sistem mimarları için belgelemektedir.

---

## 2. Referans Mimari ve Test Ortamı {#test-environment}

Tüm testler ve ölçümler, iki özdeş Jetson AGX Thor Developer Kit üzerinde gerçekleştirilmiştir. Yönetim erişimi, 25GbE veri yolu arayüzlerinden bağımsız ayrı bir yönetim ağı (ör. Wi-Fi veya ayrık Ethernet) üzerinden sağlanarak arayüz kapatma/açma işlemlerinde oturum sürekliliği korunmuştur.

* **İşletim Sistemi ve Güç Profili:** Jetson Linux R39.2.2, `MAXN` güç modu, 14 CPU çekirdeği (2,601 GHz sabit saat frekansı), `iperf3 3.16`.
* **Bellek Durumu:** Düğümlerde test anında sırasıyla ~112 GiB ve ~110 GiB kullanılabilir bellek (AF_XDP tek port için 4 GiB, dört port için 16 GiB UMEM ayırmaktadır).
* **Topoloji Seçenekleri:** Doğrudan kablo (*port-to-port*: `mgbe0↔mgbe0` … `mgbe3↔mgbe3`) veya switch üzerinden dört bağımsız 25GbE alt ağı.
* **Anonimleştirilmiş Adres Planı:** Yönetim ağı `<NODE0_MGMT>` / `<NODE1_MGMT>`; veri yolu ise çakışmayan dört adet `/24` alt ağı (`<NETPREFIX>.10/20/30/40.x`) olarak yapılandırılmıştır.

---

## 3. Teorik Kapasite ve Ölçülen Performans Karşılaştırması {#capacity}

Aşağıdaki tablo, doğrudan kablo ve switch'li kurulumlarda elde edilen TCP, AF_XDP Zero-Copy, ICMP RTT ve NCCL mikrobenchmark ölçümlerini teorik sınırlarla karşılaştırmaktadır [[1]](#ref-r3922-25g) [[2]](#ref-r3922-afxdp):

| Metrik / Test Senaryosu | Teorik / Nominal | Varsayılan (Untuned) | Optimize Edilmiş Sonuç |
| :--- | :--- | :--- | :--- |
| Fiziksel hat kapasitesi | 4 × 25G = 100 Gbps | — | — |
| TCP tek port (8 akış, 30 sn) | 25 Gbps | 11,80 Gbps | 11,80 Gbps (sadece MTU 9000) |
| TCP tek port (Threaded NAPI + TOS + 64 akış) | 25 Gbps | — | 14,32 Gbps |
| TCP tek port (DMA-FQ + `-P 24`, 192 akış) | 25 Gbps | — | 16,93 Gbps |
| TCP 4 port paralel (doğrudan kablo, tuning sonrası) | 100 Gbps | — | ~68–69 Gbps (~17 Gbps/port) |
| TCP 4 port paralel (switch, 32 süreç / 768 akış) | 100 Gbps | — | 67,18 Gbps (16,63+17,22+16,64+16,69) |
| AF_XDP Zero-Copy tek port (UDP) | 25 Gbps | — | TX 24,883 / RX 24,841 Gbps |
| AF_XDP Zero-Copy 4 port (UDP, 16 queue) | 100 Gbps | — | TX 99,490 / RX 90,250 Gbps |
| ICMP Ping RTT (doğrudan 25G) | < 100 µs | ~0,84 ms | **~0,05 ms** (coalescing sonrası) |
| NCCL 5 KB All-Reduce | < 100 µs | 0,843 ms | **0,119 ms (~0,12 ms)** |
| NCCL 256 MB All-Reduce (tek arayüz) | — | ~165 ms (~1,6 GB/s) | ~165 ms (~1,6 GB/s / ~13 Gbps) |

**Temel Değerlendirme:** AF_XDP Zero-Copy, UDP tabanlı yerel UMEM DMA yoluyla 99,490 Gbps TX hızına ulaşarak fiziksel kapasiteye yaklaşır; ancak `rdma link show`, `ibv_devices` ve `/sys/class/infiniband/` kontrollerinde herhangi bir native RoCE/RDMA cihazı görülmemiştir. Dolayısıyla AF_XDP, NCCL veya RDMA taşımacılığının yerini tutmaz. Öte yandan, çekirdek derlemesinde varsayılan link aggregation (*bonding*) modülü bulunmadığından NCCL soket taşımacılığı tek arayüz seçer (~13 Gbps tavan).

---

## 4. Optimizasyon Metodolojisi {#methodology}

### 4.1 25GbE Etkinleştirme ve Jumbo Frame (MTU 9000 → 8966) {#jumbo-frames}

Jetson AGX Thor varsayılan olarak **10GbE** hızıyla açılır. 4×25GbE modunun etkinleştirilmesi için L4T flash aşamasında `jetson-agx-thor-devkit.conf` içerisindeki `ODMDATA` parametresine `mgbe0-speed-3,mgbe1-speed-3,mgbe2-speed-3,mgbe3-speed-3` ayarının tanımlanıp tam reflash yapılması gerekir [[1]](#ref-r3922-25g). Bağlantı hızları `ethtool mgbeX_0 | grep -E 'Speed:|Link detected:'` ile doğrulanmalıdır.

Sürücü, `mtu 9000` isteğini dahili olarak **8966** değerine sabitler ve bu değişiklik yalnızca arayüz *down* durumdayken kabul edilir. IPv4 ve ICMP başlıkları (28 bayt) düşüldüğünde maksimum güvenli ping yükü **8938 bayttır** (`ping -I mgbe0_0 -M do -s 8938`).

### 4.2 Çok İş Parçacıklı NAPI, IRQ Afinite ve DMA-FQ {#napi-irq-dmafq}

TCP bant genişliğini 11,8 Gbps'ten ~67–69 Gbps bandına taşımak için dört çekirdek optimizasyonu birlikte uygulanmıştır:

1. **Threaded NAPI:** Paket işleme yükünün çekirdek iş parçacıklarına devredilmesi (`echo 1 > /sys/class/net/mgbeX_0/threaded`).
2. **CPU Governor ve Saatler:** Tüm çekirdeklerin `performance` moduna alınması ve `sudo jetson_clocks` çalıştırılması.
3. **IRQ Afinite Dağıtımı:** `/proc/interrupts` içindeki `mgbe{port}_0.vm{q}` kesmelerinin CPU çekirdeklerine dengeli dağıtılması (`(port*4+q) % ncpu`).
4. **DMA-FQ (Deferred DMA Unmap):** İlgili Ethernet cihazının IOMMU grubunda yalnız kendisinin bulunduğu doğrulandıktan sonra, sürücü unbind/bind işlemi gerekmeden `echo DMA-FQ > /sys/kernel/iommu_groups/$G/type` ayarı uygulanır.

### 4.3 Kritik Bulgu: MGBE Kesme Birleştirme (Interrupt Coalescing) {#interrupt-coalescing}

Bant genişliği ayarları küçük mesaj gecikmesini düşürmemiştir. İnceleme sonucunda `ethtool -c mgbe0_0` varsayılanlarının (DT binding `nvidia,tegra264-mgbe.yaml`: `RX_RIWT=0x200`, `TX_USECS=0x100`) aşağıdaki yüksek değerlerde geldiği görülmüştür:

```text
rx-usecs: 512   rx-frames: 64   tx-usecs: 256   tx-frames: 16
```

`nvethernet` sürücüsündeki `ether_set_coalesce()` fonksiyonu, `netif_running(dev)` durumunda `-EINVAL` (*"Coalesce parameters can be changed only if interface is down"*) döndürür. Geçerli MGBE donanım sınırları **rx-usecs: 6–1020**, **tx-usecs: 32–1020** ve **rx/tx-frames: 1..ring** (`0` = devre dışı) şeklindedir. Özellikle `tx-usecs 16` sürücü tarafından reddedilir; minimum değer **32** olmalıdır. Yazılım tabanlı erteleme (`gro_flush_timeout`, `busy_poll`) donanım coalescing gecikmesini ortadan kaldırmaz.

DTB düzenlemesi veya çekirdek modülü derlemesi gerekmeksizin, arayüzler kapalıyken çalışma zamanında şu komutla uygulanır (her iki düğümde ve dört port için):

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

> *Not:* Alternatif olarak `rx-usecs 6 tx-usecs 32 rx-frames 1 tx-frames 1` benzer gecikme sunar; ancak yüksek eşzamanlı trafikte düşük CPU kesme yükü için **16/32, frames 0/0** birincil tercih olarak önerilir. Varsayılan ayarlara dönmek (*rollback*) için arayüz kapalıyken `rx-usecs 512 tx-usecs 256 rx-frames 64 tx-frames 16` uygulanabilir.

### 4.4 Yeniden Başlatma Sonrası Kalıcılık {#persistence}

`ethtool -C` yalnızca arayüz *down* iken çalıştığı için NetworkManager `up` dispatcher kancalarında başarısız olur. Kalıcılık için iki güvenilir yöntem mevcuttur:

* **Systemd Oneshot Servisi (Önerilen):** `Before=NetworkManager.service` ve `Before=network-pre.target` ile çalışan servis, arayüzler henüz açılmadan önce `ethtool -C` parametrelerini uygular.
* **NetworkManager `pre-up.d` Dispatcher:** `/etc/NetworkManager/dispatcher.d/pre-up.d/10-mgbe-coalesce` üzerinden `mgbe*_0` arayüzleri açılmadan önce değerler yazılır.

---

## 5. NCCL Mikrobenchmark Doğrulaması {#nccl-verification}

Optimizasyonun çok düğümlü GPU iletişimine etkisi, her iki düğümde PyTorch/NCCL ortamında `NCCL_IB_DISABLE=1`, `NCCL_SOCKET_IFNAME=mgbe0_0`, `NCCL_P2P_DISABLE=1` ve `NCCL_ALGO=Ring` değişkenleriyle `all_reduce` ve `send/recv` mikrobenchmarkları çalıştırılarak ölçülmüştür:

| Mesaj Boyutu / İşlem | Coalescing Öncesi | Coalescing Sonrası | İyileşme |
| :--- | :--- | :--- | :--- |
| 5 KB All-Reduce | 0,843 ms | **0,119 ms (~0,12 ms)** | **~7,1× daha hızlı** |
| 32 KB All-Reduce | 0,85 ms | ~0,17 ms | ~5,0× daha hızlı |
| 1 MB All-Reduce | 1,39 ms | ~0,78 ms | ~1,8× daha hızlı |
| 256 MB All-Reduce | 165 ms (1,6 GB/s) | ~165 ms (1,6 GB/s) | Aktarım süresi baskın (~0,7 ms kazanç görünür değil) |
| 5 KB Send / Recv | ~0,81 ms | ~0,10 ms | ~8,1× daha hızlı |

---

## 6. Riskler ve Doğrulama Kontrol Listesi {#risks}

| Risk / Kısıt | Etki | Önlem / Çözüm |
| :--- | :--- | :--- |
| Arayüz *up* iken `ethtool -C` | `-EINVAL` hatası, RTT düşmez | Arayüzü kapatarak uygula; `rx ≥ 6`, `tx ≥ 32` sınırlarına uy |
| Port down/up sonrası IP kaybı | İlgili port erişilemez olur | Yönetim SSH'ını ayrı ağda tut; `nmcli device connect` / `netplan apply` |
| Aktif konteyner varken arayüz kapatma | NCCL/GPU süreci askıda kalır | Ağ değişikliği öncesinde aktif çok düğümlü iş yüklerini durdur |
| Reboot sonrası varsayılana dönüş | 512/256 değerleri geri gelir | `Before=NetworkManager.service` servisi veya `pre-up.d` kullan |

---

## Ek A — Kalıcı Yapılandırma Şablonları {#appendix-a}

Aşağıdaki `netplan` şablonu her iki düğümde yalnızca son oktet (ör. `.10` ve `.11`) değiştirilerek uygulanabilir (`match:` alanı NetworkManager eşleştirmesi için önemlidir):

```yaml
network:
  version: 2
  ethernets:
    mgbe0_0: { match: { name: mgbe0_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.10.10/24] }
    mgbe1_0: { match: { name: mgbe1_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.20.10/24] }
    mgbe2_0: { match: { name: mgbe2_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.30.10/24] }
    mgbe3_0: { match: { name: mgbe3_0 }, mtu: 9000, dhcp4: false, addresses: [<NETPREFIX>.40.10/24] }
```

Systemd kalıcılık servisi (`/etc/systemd/system/thor-mgbe-coalesce.service`):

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

## Kaynakça {#references}

1. <a id="ref-r3922-25g"></a>NVIDIA Jetson Linux R39.2.2 Geliştirici Kılavuzu — *QSFP Portunda 25 Gigabit Ethernet'i Etkinleştirme*: <https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/SD/Kernel/Enable25GbEthernetOnQSFP.html>
2. <a id="ref-r3922-afxdp"></a>NVIDIA Jetson Linux R39.2.2 Geliştirici Kılavuzu — *AF_XDP*: <https://docs.nvidia.com/jetson/archives/r39.2.2/DeveloperGuide/SD/Kernel/AF_XDP.html>
3. <a id="ref-afxdp-src"></a>NVIDIA L4T R39.2.2 AF_XDP Test Paketi (`nveth_af_xdp_src.tbz2`): <https://developer.nvidia.com/downloads/embedded/l4t/r39_release_v2.2/nveth_af_xdp_src.tbz2>
