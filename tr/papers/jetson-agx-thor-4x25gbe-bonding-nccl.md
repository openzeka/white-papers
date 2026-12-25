---
title: Jetson AGX Thor'da Çekirdek Derlemesi Olmadan 4×25GbE Portlarını Tek Bağda Toplamak ve NCCL'in Bunları Kullanmasını Sağlamak
parent: White Papers
nav_order: 27
lang: tr
page_id: jetson-agx-thor-4x25gbe-bonding-nccl
date: 2026-12-25
card_tag: "Teknik Rehber"
description: >-
  Jetson AGX Thor'da Linux bağ birleştirme (bonding) modülünü çekirdek başlıklarıyla derleyip yüklemek,
  dört 25GbE portunu tek bağda toplamak ve NCCL iletimlerinin dört port üzerinden gitmesini sağlamak:
  ölçülen ağ ve NCCL sonuçları ile bir TP=2 modele etkisi.
permalink: /papers/jetson-agx-thor-4x25gbe-bonding-nccl/
last_modified_date: 2026-12-25
toc: true
---

> **Yayın tarihi:** Aralık 2026
> **Kapsam:** Jetson AGX Thor'da cihaza yeniden görüntü yazmadan veya çekirdeği yeniden derlemeden Linux bağ birleştirme modülünü derleyip yüklemek, dört 25GbE MGBE portunu tek bir birleşik bağda toplamak, NCCL'in dört port üzerinden gönderim yapmasını sağlayan ayarlar ve ölçülen sonuçlar.
> **Not:** Ölçüm sonuçları Bölüm 2'de belirtilen yazılım ve ayarlarla iki Jetson AGX Thor Developer Kit'e özgüdür. Ayarları başlangıç noktası kabul edin ve kendi donanımınız ile iş yükünüzde yeniden ölçün.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Yönetici Özeti {#executive-summary}

**Yönetici Özeti:** Jetson AGX Thor'da dört 25GbE portu dört ayrı arayüzdür ve NCCL'in soket üzerinden iletimi bunlardan yalnızca birini kullanır. Çekirdek, bağ birleştirme (bonding) modülünü içermez; ancak modül çekirdek başlıklarından derlenip çalışma zamanında yüklenebilir. Cihaza yeniden görüntü yazmak veya çekirdeği yeniden derlemek gerekmez. Dört port tek bir birleşik bağda toplanınca düz TCP, 4 veya daha fazla bağlantıyla **65–66 Gbit/s** hızına ulaşıyor; aynı ölçüm tek portta 17.2 Gbit/s. NCCL trafiğini dört porta eşit dağıtıyor, ancak varsayılan ayarları büyük iletimleri yaklaşık **1.9 GB/s** düzeyinde tutuyor. Tek bir yardımcı iş parçacığı ve iş parçacığı başına birkaç soketle, düzeltmeyi içeren bir derlemede NCCL yaklaşık **3.4 GB/s** hızına ulaşıyor. İş parçacığı sayısını artırmak ise NCCL'i yavaşlatıyor. Bir TP=2 çıkarım iş yükünde NCCL iletiminin hızlanması ölçülebilir bir fark yaratmadı: model hızı kısa ve uzun promptlarda %4'in altında sapmayla aynı kaldı.

## 1. Başlangıç noktası ve problem {#starting-point}

İki Jetson AGX Thor Developer Kit, porttan porta olacak şekilde dört doğrudan kabloyla birbirine bağlı. Varsayılan durumda her port kendi alt ağında kendi adresine sahiptir. NCCL'in soket üzerinden iletimi bir arayüz seçer ve her iletimi o arayüzden yapar. `NCCL_SOCKET_IFNAME` içinde dört arayüzün tamamını listelemek bunu değiştirmez: NCCL dördünü de kullanılabilir olarak bildirir, ancak her şeyi ilk arayüzden gönderir; kanal sayısını artırmak da trafiği dağıtmaz.

Test düğümlerinde tek port, sekiz paralel TCP akışıyla 17.2 Gbit/s taşıdı ve NCCL 64 MB'ı 30.9 ms'de iletti (2.17 GB/s).

## 2. Test ortamı {#test-environment}

| Öğe | Değer |
|---|---|
| Düğümler | 2 × Jetson AGX Thor Developer Kit (compute capability 11.0), 14 CPU çekirdeği |
| İşletim sistemi | Ubuntu 24.04.5 LTS, L4T R39.2.2, çekirdek `6.8.12-1029-tegra` |
| Güç | MAXN, `jetson_clocks` ile sabitlenmiş saatler |
| Veri ağı | 4 × 25GbE MGBE (`mgbe0_0`–`mgbe3_0`), doğrudan kablolar, porttan porta |
| Birleştirme sonrası adresler | Düğüm 0: `bond0` = 192.168.10.10, düğüm 1: `bond0` = 192.168.10.11 |
| Yönetim ağı | SSH ve API için ayrı bir Wi-Fi veya LAN ağı |
| Araçlar | `iperf3` 3.16, PyTorch 2.14 ile yazılmış NCCL mikrobenchmark'ı |

[Jetson AGX Thor'da 4×25GbE Ağ ve NCCL Düşük Gecikme Optimizasyonu]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }}) yazısında anlatılan kesme birleştirme ayarları, bu testler sırasında iki düğümde de uygulanmıştı. Bu nedenle burada ölçülen küçük mesaj gecikmesi, o yazıdaki ayarlanmış değere yakın çıktı.

## 3. Çekirdek derlemesi olmadan bağ birleştirme modülünü derlemek {#bonding-module}

Hazır gelen çekirdekte bağ birleştirme modülü yoktur ve yapılandırması bunun çekirdeğe dahil olarak derlenmesine izin vermez. Çekirdek yapılandırması modül imzalarını zorunlu tutmadığı için ayrı derlenen bir modül yüklenebiliyor. Çekirdek bu modül için "module verification failed" uyarısı veriyor. Uyarıya rağmen modül çalışıyor.

Modül, Linux 6.8.12 kaynaklarının `drivers/net/bonding` dizininden, kurulu çekirdek başlıklarına karşı derlenir.

```bash
# Fetch the bonding sources and the three headers into one directory, then build
# against the installed kernel headers.
make -C /lib/modules/$(uname -r)/build M=$PWD modules

# Load the module.
sudo insmod bonding.ko
lsmod | grep bonding
```

Derlemeden iki ayrıntı:

- Cihazdaki çekirdek başlıkları, 6.8.12 kaynaklarından daha yeni bir `bonding.h` başlığı içeriyor. Derleme, `bond_xdp_check` işlevine ilişkin çakışan bir bildirimle duruyor. İşlevin `bond_main.c` içindeki adını değiştirmek sorunu çözüyor.
- Derleme birkaç dakika sürüyor. Cihazda kurulu olan `gcc` ve `make` gerekiyor.

## 4. Dört portu tek bağda toplamak {#bonding-setup}

Portlar NetworkManager ile birleştiriliyor. Bağ, eski ilk portun adresini alıyor; böylece çalışan bir TP=2 kurulumunun ana adresi aynı kalıyor.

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

Ayarlar ve yan etkiler:

- **Kip.** `balance-rr`, ardışık paketleri farklı portlardan gönderiyor. `802.3ad` kipinde ve varsayılan hash ilkesiyle NCCL trafiği tek porta gitti.
- **MTU.** Bağın oluşturulması MTU'yu bağda 1500'a, portlarda 1466'ya düşürüyor. Jumbo çerçeveler daha sonra yeniden ayarlanmalı: bağda 8966, bu da portlarda 8932 veriyor.
- **Başlangıçta paket kaybı.** Bağ oluşturulduktan hemen sonra yapılan bir ping testi paket kaybı gösterdi. Bağ oturduktan sonra 100 paketlik ping testlerinde kayıp yoktu ve süre yaklaşık 0.07 ms oldu.
- **NetworkManager yeniden başlamaları.** Etkin bir bağın kipini değiştirmek ya da bağı silmek, NetworkManager'ın iki düğümde de yeniden başlamasına yol açtı. Her seferinde Wi-Fi üzerinden yönetim bağlantısı birkaç saniye kesildi ve geri geldi.
- **Artakalan profiller.** Her tekrarlanan kurulum bağlantı profilleri geride bırakıyor. Bu testler sırasında her düğümde yaklaşık 20 profil dosyası birikti.

## 5. Ağ ölçümleri {#network-measurements}

Tüm ölçümler düğüm 1'den düğüm 0'a `bond0` üzerinden alındı.

| Ölçüm | Sonuç |
|---|---|
| `iperf3`, 8 bağlantı, MTU 1500 | 45.6 Gbit/s |
| `iperf3`, 8 bağlantı, jumbo çerçeve | 65.3 Gbit/s |
| `iperf3`, 2 bağlantı, jumbo çerçeve | 54.2 Gbit/s |
| `iperf3`, 4 bağlantı, jumbo çerçeve | 64.9 Gbit/s |
| `iperf3`, 16 bağlantı, jumbo çerçeve | 66.0 Gbit/s |
| Ping, 100 paket | kayıp yok, yaklaşık 0.07 ms |
| 8938 baytlık paketlerle ping, iki yön | kayıp yok |

NCCL trafiği dört porta eşit dağılıyor: uzun bir iletim sırasında her port 3 saniyede yaklaşık 1 GB taşıdı.

## 6. NCCL'in dört portu kullanmasını sağlayan ayarlar {#nccl-settings}

Üç ayar önemli.

**Arayüz adı.** `NCCL_SOCKET_IFNAME=bond0`, NCCL'in birleşik bağı kullanmasını sağlıyor. Trafiği daha sonra bağ, dört porta dağıtıyor.

**Soketler ve yardımcı iş parçacıkları.** NCCL'in soket üzerinden iletimi normalde ana iş parçacığından tek bir soketle gönderim yapar. `NCCL_SOCKET_NTHREADS` ve `NCCL_NSOCKS_PERTHREAD` yardımcı iş parçacıkları ve soketler ekler. Bu ayarlar iki düğümde de aynı olmalıdır.

**NCCL sürümü.** Yayımlanmış NCCL sürümlerinde yardımcı iş parçacıklı kip yanlış sonuç verebilir veya takılabilir (NCCL issue #2499). Düzeltme, 18 Aralık 2026'da NCCL geliştirme dalına girdi ve bu yazının yazıldığı sırada bir yayımın parçası değil. Bu test için düzeltmeyi içeren bir geliştirme sürümü derlendi:

```bash
make -j14 src.build CUDA_HOME=/usr/local/cuda \
  NVCC_GENCODE='-gencode=arch=compute_110,code=sm_110'
```

Ortaya çıkan kitaplık, kapsayıcı imajında kurulu NCCL'in üzerine kopyalandı. Testler sırasında NCCL sürümünü 2.33.1 olarak bildirdi.

```bash
-e NCCL_SOCKET_IFNAME=bond0
-e NCCL_SOCKET_NTHREADS=1 -e NCCL_NSOCKS_PERTHREAD=4
```

## 7. NCCL ölçümleri {#nccl-measurements}

Her değer tek bir koşudan gelir; varsayılan ayar ve 1×4 ayarı iki kez koşuldu. Verim GB/s cinsinden; tümü `bond0` üzerinde jumbo çerçevelerle all-reduce.

| Ayar (iş parçacığı × iş parçacığı başına soket) | 1 MB | 16 MB | 64 MB | 256 MB |
|---|---|---|---|---|
| Varsayılan | 1.62 / 1.57 | 1.94 / 1.88 | 1.89 / 1.92 | 1.87 / 1.95 |
| 1 × 2 | 1.97 | 3.48 | 3.47 | 3.26 |
| 1 × 4 | 1.56 / 1.71 | 3.41 / 3.45 | 3.46 / 3.43 | 3.32 |
| 1 × 8 | 1.59 | 2.80 | 3.16 | 3.19 |
| 2 × 2 | 1.52 / 1.58 | 1.87 / 2.78 | 3.31 / 3.32 | 3.34 / 3.09 |
| 2 × 4 | 1.51 | 1.43 | 1.75 | 2.96 |
| 4 × 1 | 1.39 | 1.32 | 1.18 | 1.41 |
| 4 × 4 | 1.56 | 0.72 | 0.65 | 0.66 |
| 8 × 2 | 1.50 | 0.39 | 0.67 | 0.49 |

- **Tek yardımcı iş parçacığı en yüksek verimi veriyor.** 1×2 veya 1×4 ile 64 MB'lık bir iletim yaklaşık 3.4 GB/s oluyor; bu, varsayılanın 1.8 katı.
- **Daha fazla yardımcı iş parçacığı iletimi yavaşlatıyor.** 4×4 ve 8×2, varsayılan ayardan daha yavaş.
- **Küçük mesajlar değişmiyor.** 4 KB'lık bir iletim tüm ayarlarda 106–132 µs sürdü.
- **Doğruluk.** Her koşu, azaltılan tensörü beklenen değerle karşılaştırdı; mesaj boyutları değişiyordu. Dokuz ayarın hiçbirinde yanlış değer bulunmadı.
- **Düz TCP'nin hâlâ altında.** En iyi değer, düz TCP'nin aynı bağda ulaştığı 8 GB/s'nin yaklaşık %43'ü.

Karşılaştırma için PyTorch'un Gloo arka ucu, aynı bağda varsayılan ayarlarıyla ölçüldü. GPU belleğindeki 4 KB'lık bir iletimi 808 µs'de, 64 MB'ı 1.03 GB/s ile tamamladı; ikisi de NCCL'den yavaş.

## 8. Bir TP=2 çıkarım iş yüküne etkisi {#inference-workload}

GLM-5.3-Flash, iki düğümde `bond0` üzerinden TP=2 ile çalıştırıldı; NCCL sürümü 2.33.1 idi. Kısa promptlar açık kaynaklı [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) ile ölçüldü: 128 giriş token, 128 çıkış token, bir ısınma ve 10 ölçüm turu, hatalı istek yok. Saniye başına token cinsinden toplam çıkış verimi:

| Eşzamanlılık | Varsayılan, tek port, NCCL 2.31.2 (24 Aralık) | 1×2, NCCL 2.33.1 | 1×4, NCCL 2.33.1 |
|---|---|---|---|
| 1 | 25.9 | 26.9 | 26.5 |
| 2 | 37.3 | 36.1 | 37.3 |
| 4 | 49.8 | 51.5 | 52.1 |
| 8 | 63.3 | 64.3 | 63.9 |

İlk token süresi üç koşuda da aynı aralıkta oldu: eşzamanlılık 1'de 403–429 ms ve eşzamanlılık 8'de 4.5–4.6 s.

Uzun promptlar ayrı bir betikle ölçüldü: bir sohbet promptu, 16 çıkış tokeni, her uzunlukta üç tekrar ve her seferinde farklı bir metin. İki koşu arasında servis varsayılan ayarla yeniden başlatıldı.

| Prompt uzunluğu | 1×4 | Varsayılan |
|---|---|---|
| yaklaşık 14,000 token | 12.15 / 11.06 / 10.77 s | 12.30 / 11.48 / 11.45 s |
| yaklaşık 28,000 token | 22.16 / 23.34 / 21.95 s | 24.10 / 23.18 / 23.43 s |

- **Ölçülebilir fark yok.** 14,000 ve 28,000 token için ortalama fark %4'ün altında ve tekrarların aralıkları örtüşüyor.
- **Prefill verimi**, iki koşuda da yaklaşık saniyede 1,200–1,300 token oldu.
- **Yaklaşık 7,000 tokenlik kısa promptlar karşılaştırılamaz.** Bu koşuların tekrarları geniş bir aralıkta değişti (1×4 ile 3.3–11.1 s, varsayılan ayarla 6.8–19.4 s). Nedeni bulunamadı.
- **Varsayılan koşu, başka bir günden alınmış bir referanstır.** Tek portta ve daha eski bir NCCL sürümüyle alındı.

İki ayar arasında NCCL'in iletim hızı neredeyse iki katına çıktı ve model hızı değişmedi. Bu nedenle bu iş yükünde NCCL'in iletim hızı sınırı belirlemiyor.

## 9. Sınırlar ve dikkat edilmesi gerekenler {#limits}

- **Kalıcı değil.** Bağ ve modül yeniden başlatmadan sonra geri gelmiyor. `bond0` için yapılandırılmış bir servis, bağ yeniden kurulana kadar başlamıyor.
- **NetworkManager kararsızlığı.** Bağı yeniden yapılandırmak, bu testler sırasında NetworkManager'ın birkaç kez yeniden başlamasına yol açtı. Her değişiklikten sonra bağlantıyı denetleyin.
- **Yayımlanmış NCCL sürümleri.** Yardımcı iş parçacıklı kip, #2499 için düzeltmeyi içeren bir geliştirme derlemesiyle test edildi. Yayımlanmış bir sürümle test edilmedi.
- **TCP yeniden gönderimleri ve CPU yükü ölçülmedi** NCCL iletimleri sırasında. Bu nedenle 4×4 ayarını iki durumdan hangisinin sınırladığı bilinmiyor.
- **Paket sırasının karıştığı bildirilmiş** Jetson AGX Thor'daki hazır ağ sürücüsü için (NVIDIA forum konusu 388914). Bu burada ölçülmedi.
- **Tek koşular.** NCCL değerlerinin çoğu tek koşudan geliyor. Aralarında %20–30 fark olan değerler, bu düğümlerde görülen koşular arası değişimin içinde.

## 10. Sorun giderme {#troubleshooting}

| Belirti | Neden ve çözüm |
|---|---|
| NCCL derlenirken `No supported CUDA architectures found` | Bölüm 6'daki gibi `NVCC_GENCODE`'u compute capability 11.0 için ayarlayın. |
| Dört ad verildiği hâlde NCCL tek port kullanıyor | Birleşik bağı `NCCL_SOCKET_IFNAME=bond0` ile kullanın. |
| NCCL daha fazla iş parçacığıyla daha yavaş | Tek yardımcı iş parçacığı kullanın. Bu testlerde daha fazla iş parçacığı her iletimi yavaşlattı. |
| `mgbe0_0` için yapılandırılmış bir servis bağlanmıyor | Portun bağ içinde kendi adresi yok. Arayüz adını `bond0` yapın ya da bağı kaldırın. |
| Kapsayıcı `sleep` iletisiyle hemen kapanıyor | İmaj varsayılan olarak `sleep` ile başlıyor. `--entrypoint vllm` ile başlatın. |
| Jumbo çerçeveler çalışmayı bırakıyor | Bağın oluşturulması MTU'yu sıfırladı. Bağda yeniden 8966 ayarlayın. |
| Ping paket kaybı gösteriyor | Bir değişiklikten hemen sonra kısa süreli kayıp beklenir. Sürerse bağ durumunu ve port profillerini denetleyin. |

## 11. Kaynaklar {#references}

- [Jetson AGX Thor'da 4×25GbE Ağ ve NCCL Düşük Gecikme Optimizasyonu]({{ '/papers/jetson-agx-thor-4x25gbe-nccl-latency/' | relative_url }})
- [Jetson AGX Thor'da Multi-Node LLM Çıkarımı]({{ '/papers/jetson-agx-thor-multinode-tp2-inference/' | relative_url }})
- [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark)
- NCCL issue #2499 ve pull request #2507: <https://github.com/NVIDIA/nccl/issues/2499>
- NVIDIA Developer Forums, konu 347821 (25GbE portlarında port başına sınır): <https://forums.developer.nvidia.com/t/347821>
- NVIDIA Developer Forums, konu 388914 (paket sırasının karışması): <https://forums.developer.nvidia.com/t/388914>
