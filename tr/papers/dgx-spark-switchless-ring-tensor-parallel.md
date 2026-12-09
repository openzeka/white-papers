---
title: Dört DGX Spark ile Switch Olmadan TP4 Çıkarım
parent: White Papers
nav_order: 15
lang: tr
page_id: dgx-spark-switchless-ring-tensor-parallel
date: 2026-11-30
card_tag: "Teknik Rehber"
description: >-
  Dört DGX Spark'ı doğrudan kablolarla birbirine bağlayarak tek bir modeli nasıl çalıştırabilirsiniz?
  Halka all-reduce sırasında komşu Spark'lar arasındaki bağlantıların neden yeterli olduğunu açıklıyor,
  imajı yeniden derlemeden uygulanabilen NCCL ayarlarını gösteriyor ve aynı yapılandırmadaki
  Spark'larda vLLM ve SGLang ile halkanın performansını 200G switch ile karşılaştırıyoruz.
permalink: /papers/dgx-spark-switchless-ring-tensor-parallel/
last_modified_date: 2026-12-09
toc: true
---

> **Yayın tarihi:** Kasım 2026
> **Kapsam:** Dört Spark üzerinde tensör paralel (TP) çıkarım sırasında hangi düğümler veri alışverişi yapar? Buradan yola çıkarak Spark'ların switch olmadan nasıl kablolanacağını, her porta hangi adreslerin verileceğini ve NCCL'in yalnızca halkadaki bağlantıları kullanması için gereken ayarları açıklıyoruz. Aynı şekilde yapılandırılmış Spark'larda, vLLM ile DeepSeek-V4.1-Flash'ı ve SGLang ile GLM-5.3-Flash'ı TP4'te çalıştırarak halkayı 200 Gb/s switch ile karşılaştırıyoruz.
> **Not:** Ölçümler Bölüm 4'teki modeller, çıkarım motorları, sürümler ve ayarlar için geçerlidir. I. Kısım'da açıklanan çalışma ilkesi ve III. Kısım'daki kurulum adımları, Bölüm 8.6'daki koşulları sağlayan başka model ve motorlara da uygulanabilir. Bu yapılandırmalarda performansı ayrıca ölçmek gerekir.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Yönetici Özeti

- **Soru.** NVIDIA'nın [DGX Spark HPC Developer Kit](https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/) ürününde dört Spark bir halka oluşturuyor. Arada switch yok; her Spark yalnızca iki komşusuna bağlı. Tek bir büyük modeli bu dört Spark'a paylaştırıp çalıştırabilir miyiz? Çalıştırırsak ilk token için ne kadar bekleriz, yanıt hangi hızda gelir?
- **Komşu bağlantıları neden yeterli?** Tensör paralelliğinde Spark'lar her katmanda iki kez *all-reduce* işlemiyle kısmi sonuçlarını toplar. Bu işlemi yapan NCCL kütüphanesi, prefill sırasındaki büyük aktarımlarda switch kullanılırken de zaten *halka all-reduce* uygular: her Spark mantıksal bir halkada yalnızca sıradaki Spark'a veri gönderir, switch de her adımı o komşuya iletir. Dört kablodan oluşan fiziksel halka bu adımların her biri için aynı hızda doğrudan bir 200G kablo sağlar. Decode sırasındaki küçük aktarımlar ise sıradaki Spark'a arada switch olmadan tek kabloyla ulaşır. **Bu nedenle halka ne prefill'de ne de decode'da bir ağ darboğazı oluşturur.**
- **Halkanın sınırı.** Spark 1 ile Spark 3 arasında kablo yoktur. Aynı durum Spark 2 ile Spark 4 için de geçerlidir. NCCL'in bu kurulumda oluşturduğu ağaç all-reduce ve Spark'lar arasında uzman paralelliğinde kullanılan all-to-all işlemi, karşıdaki Spark'a doğrudan erişim gerektirdiği için çalışmaz.
- **Kurulum.** Dört kabloyu takıp Spark'ları yeniden başlatın. Adresleri NVIDIA'nın ağ rehberindeki gibi verin ve modelin çalıştırma reçetesine NCCL'in halka bağlantılarını seçmesini sağlayan ortam değişkenlerini ekleyin. **İmajları yeniden derlemek, yamalı NCCL yüklemek ya da motorun veya modelin kodunu değiştirmek gerekmiyor.** İki imajla da gelen NCCL 2.30.7 bu ayarların tamamını destekliyor.
- **Önceki kurulumlardan farkı.** Topluluğun geliştirdiği bazı çözümlerde NCCL'e yama uygulamak, kütüphaneyi yeniden derlemek ve container'da imajla gelen sürümün yerine yüklemek gerekiyordu. İlk sürümlerden biri port başına iki PCIe bağlantısından yalnızca birini kullanıyordu. Bu da kablonun sağlayabildiği bant genişliğini yaklaşık yarıya indiriyordu. Biz imajla gelen NCCL ile her Spark'ın dört RDMA cihazını da kullanarak kablo başına tam bant genişliğine ulaştık (Ek A).
- **Ölçümler.** Aynı yazılım, imajlar, model dosyaları ve çalıştırma reçeteleriyle halkayı 200 Gb/s switch ile karşılaştırdık. Aşağıdaki değerler üç ölçüm turunun medyanıdır:
  - **vLLM üzerinde DeepSeek-V4.1-Flash:** 1K / 8K / 32K token'lık prompt'larda ilk token süresi (TTFT) halkada 0,87 / 3,91 / 15,78 s, switch üzerinden 0,89 / 3,92 / 15,94 s oldu. Decode hızındaki fark %8'i geçmedi.
  - **SGLang üzerinde GLM-5.3-Flash:** TTFT halkada 0,69 / 3,04 / 29,71 s, switch üzerinden 0,68 / 2,99 / 28,51 s oldu. Decode hızındaki fark %6'yı geçmedi.
  - **Prefill trafiği ağı ne kadar meşgul ediyor?** 32K token'lık bir prompt için baş düğümün gönderdiği veriyi referans bağlantı hızında taşımak DeepSeek'te halkada 1,74 s, switch'te 1,73 s sürerdi. GLM'de bu süre her iki topolojide de 1,53 s idi. Ağ iki topolojide de aynı işi yaptı.
- **Çıkarım motoru.** Halkaya geçmek için yalnızca düğümlerin ağ ayarlarını ve NCCL ortam değişkenlerini değiştirdik. Aynı değişiklik hem vLLM'de hem SGLang'de çalıştı. Düğümler arasında NCCL kullanan ve Bölüm 8.6'daki koşulları sağlayan diğer motorlara da uygulanabilir.
- **Switch'in hâlâ gerektiği durumlar.** Depolamaya ve başka sistemlere 200 Gb/s bağlantı, Spark'lar arasında uzman paralelliği veya Spark'ların işler arasında yeniden gruplanması (Bölüm 10).
- **Sonuç.** Dört DGX Spark üzerinde TP4 için doğrudan kablolardan oluşan halka bir ağ darboğazı oluşturmaz. Ölçülen birkaç yüzdelik farklar iki yönde de görülüyor; bunlar halkanın bir maliyeti değil, ölçüm değişkenliğidir. Switch gerekmiyor.

---

## 1. Giriş

Bir DGX Spark'ta 128 GB birleşik bellek bulunur. Bu belleğe sığmayan modeller birkaç Spark'a paylaştırılabilir. Böyle bir kurulumda Spark'lar genellikle ConnectX-7 ağ adaptörleri üzerinden bir switch'e bağlanır. **Tensör paralelliğinde** her katmanın hesabı Spark'lara bölünür. Bu nedenle tek bir token üretilirken bile Spark'lar defalarca veri alışverişi yapar. Bir sonraki hesap adımı bu aktarımın tamamlanmasını bekler.

NVIDIA'nın SC26'da duyurduğu [DGX Spark HPC Developer Kit](https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/) dört Spark'tan oluşuyor. Her Spark, ConnectX-7 üzerinden iki komşusuna doğrudan bağlanıyor. Ayrıca switch satın almaya veya kurmaya gerek kalmıyor. NVIDIA'nın [Connect Multiple DGX Sparks](https://build.nvidia.com/spark/connect-multiple-sparks/overview) rehberinde bu dört Spark'ın nasıl kablolanacağı ve arayüzlere hangi adreslerin verileceği anlatılıyor. Çıkarıma gelince, [NCCL rehberinde](https://build.nvidia.com/spark/nccl/overview) üç Spark için halka, dört Spark için switch kullanılıyor. [vLLM cluster rehberinde](https://build.nvidia.com/spark/vllm-cluster/overview) de dört Spark için switch şartı var. Bu çalışmada ağ kurulumunun bittiği yerden devam ediyoruz: modeli halkanın dört Spark'ına paylaştırıp çalıştırıyor ve switch'i kaldırmanın çıkarım hızına etkisini ölçüyoruz.

Switch kullanıldığında her Spark diğer üçüne de doğrudan erişebilir. Halkada ise örneğin Spark 1'in Spark 3'e doğrudan bağlantısı yoktur. İlk bakışta bunun çıkarımı yavaşlatması beklenebilir. Önceki [bağlantı hızı çalışmamızda]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) NCCL'in halka all-reduce sırasında aktarımlar arasında hattı boş bıraktığını ve bu sayede daha yavaş bir bağlantının da yeterli olabildiğini göstermiştik. Burada önemli olan, aynı aktarımların *nereye* gittiği. Her Spark yalnızca komşusuna veri gönderdiğinden aynı trafik dört doğrudan kablo üzerinden de aynı hızda taşınabilir.

I. Kısım'da (Bölüm 2–3) DGX Spark'ın ağ yapısını, halka all-reduce sırasında verinin hangi kablodan geçtiğini ve NCCL'in ağaç algoritmasının bu kablo düzeninde neden çalışmadığını açıklıyoruz. II. Kısım'da (Bölüm 4–5) iki model ve iki çıkarım motoruyla halkayı ve switch'i karşılaştırıyoruz. III. Kısım'da (Bölüm 6–9) switch ile çalışan bir TP4 kurulumunu adım adım halkaya taşıyor ve yeniden switch'e nasıl dönüleceğini gösteriyoruz. Bölüm 10–12 ölçümlerin cluster tasarımı açısından ne anlama geldiğini ele alıyor. Ek A'da ise yöntemi, kablo başına bant genişliğinin yalnızca yarısını kullanabilen ilk sürümler de dahil olmak üzere, önceki switch'siz kurulumlarla karşılaştırıyoruz.

---

# I. Kısım: Teori

## 2. DGX Spark Ağı

### 2.1. ConnectX-7 adaptörü ve iki PCIe bağlantısı

Her DGX Spark'ta iki QSFP portlu bir ConnectX-7 ağ adaptörü bulunur. Her portun nominal bağlantı hızı 200 Gb/s'dir. Spark'a arkadan baktığınızda RJ45 Ethernet portuna en yakın QSFP portu **port 0**, diğeri **port 1**'dir.

ConnectX-7, GB10 yongasına her biri dört hatlı (×4) iki ayrı PCIe Gen5 bağlantısıyla erişir. İki QSFP portu da bu bağlantıların ikisini kullanabilir. Linux adaptörü her PCIe bağlantısında ayrı gördüğü için bir fiziksel port iki ağ arayüzü olarak görünür. Her arayüzün kendi RDMA cihazı vardır:

| Port | Ağ arayüzleri | RDMA cihazları |
|---|---|---|
| Port 0 | `enp1s0f0np0`, `enP2p1s0f0np0` | `rocep1s0f0`, `roceP2p1s0f0` |
| Port 1 | `enp1s0f1np1`, `enP2p1s0f1np1` | `rocep1s0f1`, `roceP2p1s0f1` |

Cihaz adları her Spark'ta aynı olmayabilir. Örneğin switch'e bağlı Spark'larımızdan birinde RDMA cihazlarının adları `mlx5_1` ve `mlx5_3` idi. Hangi ağ arayüzünün hangi RDMA cihazına karşılık geldiğini her düğümde `ibdev2netdev` ile kontrol edebilirsiniz. `ib_write_bw` ölçümünde tek PCIe bağlantısı yaklaşık **111 Gb/s** taşıdı. Aynı portun iki PCIe bağlantısını birlikte kullandığımızda her birinde yaklaşık 98 Gb/s, portun tamamında ise yön başına yaklaşık **196 Gb/s** ölçtük. Spark'lar arasındaki veri aktarımını yürüten NCCL kütüphanesi her RDMA cihazını ayrı bir yol olarak görür. Portun tam hızına ulaşmak için bu iki yolu birlikte kullanması gerekir. Aktarım Ethernet üzerinde RoCE v2 ile yapılır: ağ adaptörü veriyi gönderen uygulamanın belleğinden okur ve işletim sisteminin ağ yığınından geçmeden alıcı uygulamanın belleğine yazar.

### 2.2. Dört Spark'ı bağlamanın iki yolu

Alışılmış **switch'li** cluster'da ([4 Düğümlü DGX Spark Cluster Kurulumu]({{ '/papers/dgx-spark-4node-cluster-setup/' | relative_url }})) her Spark'ın bir portu switch üzerindeki ayrı bir 200G porta bağlanır. Dört Spark, her PCIe bağlantısı için ortak bir alt ağ kullanır. Her Spark diğerlerinin her birine doğrudan, yaklaşık 196 Gb/s'ye kadar çıkan bir hızla erişebilir.

**Halkada** ise her Spark'ın iki portu da kullanılır ve arada switch yoktur. Her Spark'ın 0 numaralı portu sıradaki Spark'ın 1 numaralı portuna bağlanır. Son Spark ilkine bağlanarak halkayı kapatır:

| Kablo | Gönderen | Alıcı |
|---|---|---|
| 1 | Spark 1, port 0 | Spark 2, port 1 |
| 2 | Spark 2, port 0 | Spark 3, port 1 |
| 3 | Spark 3, port 0 | Spark 4, port 1 |
| 4 | Spark 4, port 0 | Spark 1, port 1 |

NVIDIA'nın [kablolama rehberinde](https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices) dört Spark için tarif edilen doğrudan halka budur. Her kablo iki komşuyu birbirine bağlar. Aynı kabloyu kullanan iki PCIe bağlantısının her birine ayrı bir alt ağ verildiğinden halkada toplam sekiz alt ağ kullanılır. Bir Spark'ın dört RDMA cihazından ikisi sonraki Spark'a, diğer ikisi önceki Spark'a erişir.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/topology.png' | relative_url }}" alt="Dört Spark'lık halkada port 0'dan sonraki Spark'ın port 1'ine bağlantı, kablo başına iki alt ağ ve karşı köşelerdeki Spark'lar arasındaki eksik bağlantılar" width="820"/></p>
<sub><i>Şekil 1: Dört Spark'lık halka. Solda kablo sırası ve her kablonun iki alt ağı (10.20.x.0/24) görülüyor. Oklar all-reduce trafiğinin yönünü gösteriyor. Sağda karşı köşelerdeki Spark'lar arasında bağlantı olmadığı görülüyor.</i></sub>

### 2.3. Hangi Spark'lar birbirine erişemez?

Spark 1 ile Spark 3 ve Spark 2 ile Spark 4 arasında kablo yoktur. Aradaki Spark da RoCE paketlerini karşıya iletmez. Testlerde Spark'larda IP yönlendirmeyi açtığımızda da karşıdaki Spark'a RDMA üzerinden erişemedik. Bu nedenle doğrudan karşıya veri göndermesi gereken bir işlem halkada tamamlanamaz. Tipik belirti, servis başlatılırken bağlantının kurulamamasıdır.

Bu kablo düzeni başlatmayı da etkiler. Dört Spark'ın ortak kullandığı yüksek hızlı bir alt ağ yoktur. Bu yüzden NCCL ve çıkarım motoru başlangıçta bağlantı bilgilerini (*bootstrap*) 10GbE yönetim portu `enP7s7` üzerinden paylaşır. Dört yönetim portunu da aynı yerel ağa bağlamak gerekir. Ayrıca halkada tek bir kablonun arızalanması, switch'li kurulumda bir Spark'ın switch portunu kaybetmesi gibi, TP grubunu çalışamaz hâle getirir.

---

## 3. Tensör Paralelliği Ağı Nasıl Kullanır?

### 3.1. Kısmi sonuçlar ve all-reduce

TP4'te bölünen her ağırlık matrisi dört Spark'a paylaştırılır. Her katmanda iki noktada kısmi sonuçların toplanması gerekir: attention bloğunun çıkışında ve ileri besleme ya da Mixture-of-Experts bloğunun çıkışında. Hesap ancak bu toplam hazır olduğunda devam edebilir. Bu işlemin adı **all-reduce**'dur. Her Spark kendi hesapladığı bloğu toplama katar ve sonuçta toplamın tamamını alır. Bu blokların boyutunun nasıl hesaplandığı [bağlantı hızı çalışmasının]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) 3. bölümünde açıklanıyor.

### 3.2. Halka all-reduce sırasında hangi Spark kime veri gönderir?

NCCL'in **halka all-reduce** algoritmasında Spark'lar mantıksal bir halka oluşturur. Her Spark, elindeki veri bloğunu Spark sayısı kadar parçaya böler. İlk aşamada (*reduce-scatter*) her düğüm bir parçayı sıradaki komşusuna gönderir. Komşu, gelen parçaya aynı konum için kendi hesapladığı değerleri ekler. Üç adım sonunda dört parçanın da toplamı hazırdır, ancak her biri ayrı bir Spark'tadır. İkinci aşamada (*all-gather*) bu dört parça halkada bir kez daha dolaşır. Böylece her Spark sonucun tamamını elde eder.

<p><img src="{{ '/papers/dgx-spark-link-speed-tensor-parallel/images/ring-allreduce-steps.png' | relative_url }}" alt="Dört Spark arasında adım adım halka all-reduce: önce üç adımda reduce-scatter, ardından üç adımda all-gather" width="820"/></p>
<sub><i>Şekil 2: Dört Spark arasında halka all-reduce. Her adımda her Spark sıradaki Spark'a veri gönderir ve bir önceki Spark'tan veri alır.</i></sub>

Dört Spark için bu işlem 2 × (N − 1) = 6 adım sürer. Her adımda her Spark, bloğunun dörtte birini **yalnızca sıradaki Spark'a** gönderir ve bir önceki Spark'tan aynı boyutta bir parça alır. Altı adım boyunca gönderdiği toplam veri, kendi blok boyutunun 1,5 katıdır. Bu, all-reduce için düğüm başına gereken en düşük ortalama veri miktarıdır ([Patarasuk ve Yuan, 2009](https://www.cs.fsu.edu/~xyuan/paper/09jpdc.pdf)).

### 3.3. Mantıksal halka neden fiziksel halkaya uyar?

Spark 1'in Spark 3'e doğrudan erişememesi halka all-reduce için sorun yaratmaz. Spark 1'in veri göndermesi gereken düğüm Spark 2'dir. Bölüm 2.2'deki düzende Spark 2 zaten Spark 1'in 0 numaralı portuna bağlıdır. Diğer üç Spark için de aynı ilişki geçerlidir: algoritmanın her adımında alıcı, kablonun öteki ucundaki komşudur.

Switch kullanmak gönderilecek veri miktarını da azaltmaz. Her iki topolojide de bir Spark, her all-reduce için blok boyutunun 1,5 katı kadar veriyi tek porttan, yaklaşık 196 Gb/s'ye kadar çıkan hızda gönderir. NCCL, switch üzerinden de büyük all-reduce işlemlerini bu halkayla yürütür (Bölüm 3.4): her Spark zaten yalnızca mantıksal komşusuna veri gönderir, switch de her adımı ona iletir. Switch bir adımı ortadan kaldıramaz. Her adım, arada switch olsun ya da olmasın, iki komşu arasındaki tek bir aktarımdır. **Bu trafik için switch'in sağlayacağı bağlantı iki komşu arasındaki kabloda zaten vardır**; switch'i kaldırmak hiçbir şey eksiltmez.

Halkada trafik belirli bir yönde akar. Her Spark gönderdiği verinin neredeyse tamamını 0 numaralı porttan sıradaki Spark'a yollar; veriyi ise 1 numaralı porttan alır (Bölüm 5.4). Her kablonun ters yönü neredeyse boş kalır.

### 3.4. Halka mı ağaç mı? Burada neden halka seçiliyor?

NCCL her all-reduce çağrısında halka ve **ağaç** algoritmalarından hangisinin daha hızlı olacağını tahmin eder. NCCL'in kullandığı [çift ikili ağaçta](https://developer.nvidia.com/blog/massively-scale-deep-learning-training-nccl-2-4/) kısmi toplamlar iki ağacın köklerine doğru ilerler, sonuç da köklerden dallara dağıtılır. [NCCL'in süre tahmininde](https://developer.nvidia.com/blog/understanding-nccl-tuning-to-accelerate-gpu-to-gpu-communication) sabit gecikmeye, gönderilecek baytların etkin bant genişliğinde ne kadar sürede taşınacağı eklenir. Halkada 2 × (N − 1) ardışık adım vardır; dört Spark için bu sayı altıdır. Ağaçta ise yaklaşık 2 × log₂ N, yani dört adım yeterlidir. Buna karşılık ağaçta bazı Spark'lar halkadakinden daha fazla veri gönderir. Bu yüzden küçük aktarımlarda adım sayısının azlığı ağaca, büyük aktarımlarda işin düğümlere eşit dağılması halkaya avantaj sağlayabilir.

<p><img src="{{ '/papers/dgx-spark-link-speed-tensor-parallel/images/allreduce-ring-vs-tree.png' | relative_url }}" alt="Dört Spark arasında halka ve çift ikili ağaç all-reduce; her Spark'ın gönderdiği veri miktarı" width="820"/></p>
<sub><i>Şekil 3: Dört Spark arasında halka ve ağaç all-reduce. Ağaçta Spark 1, halkada doğrudan kabloyla bağlı olmadığı Spark 3 ile veri alışverişi yapar.</i></sub>

NCCL'in dört Spark için kurduğu ağaç, 0 ve 2 numaralı rank arasında doğrudan bağlantı gerektirir. Başlatma kaydındaki `Trees [0] 2/-1/-1->0->-1` satırı bu eşleşmeyi gösterir. Bu iki rank halkada karşı köşelerde olduğundan bağlantı isteği zaman aşımına uğrar ve servis başlatılamaz. Bunun için iki ayar gerekir: NCCL'in halka algoritmasını seçmesi (`NCCL_ALGO=Ring`) ve başlangıçta ağaca ait bağlantıları kurmaya çalışmaması (Bölüm 8).

Bir prompt'un ne kadar süreceğini belirleyen büyük prefill aktarımlarında halkayı zorunlu tutmak hiçbir şeyi değiştirmez: NCCL bu aktarımlar için switch üzerinden de halkayı seçer. Sayaçlarımız bunu gösteriyor. Her Spark prompt token'ı başına iki topolojide de aynı miktarda prefill trafiği gönderdi (Bölüm 5.4). Bağlantı hızı çalışmasındaki dört Spark'lı switch'li cluster'da Spark başına ölçülen trafik halka all-reduce'un öngördüğü miktarın %2 yakınındaydı ve dört Spark'ın gönderdiği bayt sayıları arasındaki fark %0,02'yi geçmedi. Decode sırasındaki aktarımlar birkaç kilobayttır; süreyi bağlantı hızı değil sabit gecikmeler belirler. Switch kullanılırken NCCL bunların bir kısmını ağaçla yürütebilir; halkada ise her adım tek bir kablodan geçer. Halka seçiliyken de NCCL aktarım protokolünü veri boyutuna göre belirler. Bir GLM-5.3-Flash koşusunda 8–152 KB boyutundaki decode aktarımlarında düşük gecikmeli LL, prefill aktarımlarında ise tam bant genişliğini kullanan SIMPLE protokolü kullanıldı.

### 3.5. Halkada prefill ve decode

[Bağlantı hızı çalışmasının]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) 4. bölümünde gösterildiği gibi prefill, hattı kısa sürelerle dolduran büyük bloklar gönderir. Bu aktarımları **bant genişliği** sınırlar. Decode ise adım başına kilobaytlar düzeyinde veri gönderir ve küçük aktarımlarda **gecikme** belirleyicidir. Buradan iki sonuç çıkar:

- **Prefill sırasında** switch'te de halkada da aynı halka all-reduce çalışır: aynı miktarda veri, aynı komşular arasında, aynı sayıda adımda ve aynı bağlantı hızında taşınır. Bu nedenle ilk token süresinin değişmemesi beklenir.
- **Decode** sırasında adım başına yalnızca kilobaytlar taşınır. Bu, iki topolojinin de taşıyabileceğinin çok altındadır; bağlantı hızının bir etkisi yoktur. Her adım halkada tek bir kablodan, switch'li kurulumda ise iki kablodan ve switch'ten geçer. Burada da iki topolojide de bir darboğaz yoktur.

Yani tasarım gereği halka, tensör paralel çıkarımdan hiçbir şey eksiltmez. II. Kısım'daki ölçümler bu beklentiyi sınar.

---

# II. Kısım: Ölçüm

## 4. Test Tasarımı

### 4.1. Topolojiyi değiştirmek

Her iki topolojide de aynı şekilde yapılandırılmış DGX Spark'ları kullandık. Çekirdek (6.17.0-1029-nvidia), sürücü (580.173.02), imajlar ve model dosyaları aynıydı. Modeli başlatan reçetelerde yalnızca Bölüm 8.1'deki NCCL bloğunu değiştirdik. Her koşudan önce swap'i temizledik ve her Spark'ın BF16 matris çarpımında en az 80 TFLOPS'a ulaştığını doğruladık.

### 4.2. Kurulum

| Bileşen | Değer |
|---|---|
| Sistemler | 4× NVIDIA DGX Spark (GB10, 128 GB birleşik bellek), çekirdek 6.17.0-1029-nvidia, sürücü 580.173.02 |
| Halka | Dört QSFP112 doğrudan bağlantı kablosu, her Spark'ın 0 numaralı portundan sıradaki Spark'ın 1 numaralı portuna, sekiz /24 alt ağ, MTU 9000 |
| Switch | MikroTik CRS804, Spark başına bir 200G port (her Spark'ın 1 numaralı portu), MTU 9000 |
| Model 1 · motor | **DeepSeek-V4.1-Flash-1017 · vLLM 0.28.1rc1**, NCCL 2.30.7, multiprocessing başlatıcı (Ray kullanılmadı) |
| Model 2 · motor | **GLM-5.3-Flash (FP8) · SGLang 0.5.22.dev7**, NCCL 2.30.7 |
| Paralellik | TP4: dört Spark üzerinde tek model örneği |
| DeepSeek ayarları | DSpark spekülatif kod çözme (5 token), geçiş başına en fazla 8.192 token'lık batch, 300K bağlam, en fazla 8 eşzamanlı istek |
| GLM ayarları | DFlash2 spekülatif kod çözme (1B taslak model, blok boyutu 8), Triton attention, FP8 KV cache, 262K bağlam, en fazla 8 etkin istek |

### 4.3. Test planı

| Test | İstekler | Prompt → çıktı token sayısı | Amaç |
|---|---|---|---|
| P1 | 1 | 1.024 → 1.024 | Kısa bir prompt |
| P2 | 1 | 8.192 → 1.024 | Tipik bir uzun prompt |
| P3 | 1 | 32.768 → 1.024 | Uzun bir belge |
| P4 | Aynı anda gelen 4 istek | 4 × 8.192 → 1.024 | Birden fazla eşzamanlı istek |
| Kısa prompt'lar | Aynı anda 1, 2, 4 ve 8 istek, her düzeyde 10 tur | 68–86 → 128 | Çok sayıda kısa sohbet isteği; küçük aktarımlardaki adım gecikmesine en duyarlı test |

P1–P4 testlerinin her birinde önce bir ısınma turu çalıştırdık; bu tur sonuçlara katılmadı. Ardından üç ölçüm turu geldi. Böylece her model ve topoloji için P1, P2 ve P3'ün her birinde 3, P4'te ise 12 ölçülmüş istek (turda dört) elde ettik. Kısa prompt testinde bir ısınma isteğinin ardından 1, 2, 4 ve 8 eşzamanlı istek düzeylerinin her birinde on ölçüm turu çalıştı: model ve topoloji başına 10 × (1 + 2 + 4 + 8) = **150 ölçülmüş istek**. Her istek çıktısının tamamını üreterek tamamlandı.

### 4.4. Araçlar ve prompt içeriği {#test-tools}

**P1–P4** isteklerini, bir LLM benchmark'ı çalıştırırken Spark'ın ağ adaptöründeki RDMA trafiğini aynı saat üzerinden kaydeden açık kaynaklı aracımız [netinfermon](https://github.com/openzeka/netinfermon)'un önceki sürümü gönderdi. Test planı, netinfermon'un bağlantı hızı planı olarak sunduğu plandır. İki topolojide de aynı sabit rastgele sayı tohumu kullanıldığı için ikisi de tam olarak aynı prompt'ları aldı.

- **İçerik:** Her prompt, farklı alanlardan 100 sorudan biriyle başlar. Her soru modelden bir uzman gibi yanıt vermesini ister (bir tarihçi, bir hidrolog, bir nefrolog, bir dilbilimci gibi). Sorunun ardından, diğer sorulardan alınan metinlerden oluşan arka plan notları gelir ve prompt'u 1K, 8K veya 32K token'lık hedef uzunluğa tamamlar. Uzunluk, sunucunun kendi tokenizer'ı ile ayarlanır.
- **Çıktı:** Her istekte tam 1.024 token. İstek en kısa ve en uzun çıktı uzunluğunu aynı değere ayarlar ve dizi sonu token'ını yok sayar. Böylece her decode ölçümü aynı sayıda token'ı kapsar. Her isteğin çıktı uzunluğu kontrol edildi.

**Kısa prompt testinde**, LLM Inference Explorer'ın arkasındaki araç olan [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) kullanıldı. Aynı 100 soru dolgu olmadan gönderildi: ölçülen girdi 68–86 token, çıktı tam 128 token.

### 4.5. Ön-ek önbelleğini ölçümün dışında tutmak {#prefix-cache}

vLLM ve SGLang önceki isteklerin KV cache'ini saklar ve yeni bir prompt aynı token'larla başladığında onu yeniden kullanır (*ön-ek önbelleği (prefix cache)*). Önbellekten karşılanan bir prompt prefill'in büyük kısmını atlar; o zaman TTFT ne GPU'ları ne de ağı ölçer. Bu yüzden her ölçülen isteğin prefill'in tamamını yapması gerekiyordu:

- **Her model ve topoloji için yeni başlatılmış bir model:** önbellek boş başladı.
- **Uzun prompt'lar (P1–P4):** Arka plan notları her istek için yeni bir rastgele sırayla bir araya getirilir. Bu nedenle iki istek en fazla baştaki soruyu paylaşabilir. P1–P3'te hiçbir ölçülen istek, daha önceki bir istekle aynı soruyla başlamadı. P4'te en fazla baştaki soru, yani 8K'lık bir prompt'un %2'sinden azı yeniden kullanılabilirdi.
- **Kısa prompt'lar:** Her prompt, koşunun kimliği ve istek numarasından oluşan, o isteğe özgü bir etiketle başlar. Böylece hiçbir istek ilk token'ını bile başka bir istekle paylaşmaz.
- **Isınma turları** sonuçlara katılmaz.

Sonuçlar da bunu doğruluyor. Önbellekten karşılanan bir prompt ilk token'ını normal süresinin çok küçük bir bölümünde döndürür; 8K'lık bir prompt 3–4 s yerine bir saniyenin çok altında yanıt verirdi. Ölçülen P1–P3 isteklerinin hiçbiri kendi testinin medyanından %7'den fazla hızlı değildi.

### 4.6. Ölçülen değerler

- **İlk token'a kadar geçen süre (TTFT):** İsteği gönderdiğimiz anda ölçüme başlarız. Tek istekte ilk token geldiğinde, P4'te ise dört isteğin sonuncusu da ilk token'ını aldığında ölçümü bitiririz.
- **Decode hızı:** İlk token'dan sonra istek başına saniyede üretilen token sayısı.
- **Ağ trafiği:** Baş düğümdeki Spark'ın adaptöründeki RDMA sayaçlarını milisaniye çözünürlüğünde okuduk. İsteklerin ve sayaç okumalarının zamanını aynı saatle kaydettik ([netinfermon](https://github.com/openzeka/netinfermon) da aynı yöntemle kayıt alır).
- **Medyanlar:** P1–P4 için üç ölçüm turu kullanılır. P4'te ilk token süresi için tur değerlerinin medyanı, decode hızı için istek başına hızların medyanı alınır. Kısa prompt testinde her eşzamanlılık düzeyinde 10 tur çalıştırılır.

---

## 5. Sonuçlar: Halka ve Switch Karşılaştırması

### 5.1. İlk token süresi

| Medyan TTFT (s) | DeepSeek-V4.1-Flash · vLLM, halka | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, halka | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| P1: 1K | 0,87 | 0,89 | 0,69 | 0,68 |
| P2: 8K | 3,91 | 3,92 | 3,04 | 2,99 |
| P3: 32K | 15,78 | 15,94 | 29,71 | 28,51 |
| P4: 4 × 8K, son isteğin ilk token'ına kadar geçen süre | 15,64 | 15,47 | 20,33 | 24,12 |

Her iki modelde de tek başına gönderilen 1K–32K token'lık prompt'larda TTFT farkı %5'i geçmedi. Bir topoloji her durumda daha hızlı değildi. DeepSeek'te tek istekte ilk token halkada biraz daha erken gelirken dört istek birlikte gönderildiğinde son isteğin ilk token'ı switch'te biraz daha erken geldi. GLM'de ise tek istekte switch, dört istekte halka biraz önde oldu. İki yönde de görülen bu kadar küçük farklar ölçüm değişkenliğidir. GLM'in dört eşzamanlı istekteki sonucunu Bölüm 5.5'te inceliyoruz.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/ttft.png' | relative_url }}" alt="vLLM üzerinde DeepSeek-V4.1-Flash ve SGLang üzerinde GLM-5.3-Flash için halkada ve switch'te medyan ilk token süresi" width="820"/></p>
<sub><i>Şekil 4: Halka ve switch için medyan ilk token süresi (P4'te son isteğin ilk token'ına kadar geçen süre).</i></sub>

### 5.2. Decode hızı

| Medyan decode hızı (istek başına token/s) | DeepSeek-V4.1-Flash · vLLM, halka | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, halka | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| P1: 1K | 33,0 | 34,8 | 34,3 | 34,7 |
| P2: 8K | 29,5 | 31,9 | 26,0 | 24,6 |
| P3: 32K | 27,9 | 28,6 | 16,5 | 15,8 |
| P4: 4 × 8K | 12,9 | 12,6 | 12,1 | 11,5 |

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/decode.png' | relative_url }}" alt="vLLM üzerinde DeepSeek-V4.1-Flash ve SGLang üzerinde GLM-5.3-Flash için halkada ve switch'te istek başına medyan decode hızı" width="820"/></p>
<sub><i>Şekil 5: Halkada ve switch'te istek başına medyan decode hızı.</i></sub>

Decode hızındaki fark DeepSeek'te en fazla %8, GLM'de %6 oldu. Hangi topolojinin daha hızlı olduğu modele ve prompt'a göre değişti: DeepSeek'in kısa prompt'larında switch, GLM'in uzun prompt'larında halka daha hızlıydı.

### 5.3. Daha fazla eşzamanlı istekle kısa prompt'lar

| 68–86 → 128 token | DeepSeek-V4.1-Flash · vLLM, halka | DeepSeek-V4.1-Flash · vLLM, switch | GLM-5.3-Flash · SGLang, halka | GLM-5.3-Flash · SGLang, switch |
|---|---|---|---|---|
| 1 istek: TTFT p50 (ms) / decode (token/s) | 343 / 31,5 | 339 / 32,6 | 377 / 46,6 | 386 / 44,0 |
| 2 istek | 437 / 21,1 | 440 / 21,7 | 473 / 32,5 | 464 / 30,2 |
| 4 istek | 619 / 13,0 | 611 / 12,9 | 644 / 19,7 | 680 / 19,2 |
| 8 istek | 821 / 8,8 | 827 / 8,6 | 938 / 14,6 | 930 / 14,2 |

68–86 token’lık girdilerde ağ yalnızca küçük aktarımlar taşır. Bu nedenle Bölüm 3.4'te açıklanan adım başına gecikmeye en duyarlı test budur. İki modelde de TTFT farkı %6'yı geçmedi ve hiçbir topoloji sürekli önde değildi. DeepSeek'te decode hızı farkı %5'in altında kaldı. GLM'de halka bir ve iki istekte %8'e kadar daha hızlıydı; dört ve sekiz istekte fark %3'ü geçmedi. Adım başına gecikmenin en çok önem taşıdığı bu testte bile halka daha yavaş değil.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/short-prompts.png' | relative_url }}" alt="Halka ve switch'te 1, 2, 4 ve 8 eşzamanlı kısa istek için TTFT ve decode hızı" width="820"/></p>
<sub><i>Şekil 6: Aynı anda 1, 2, 4 ve 8 kısa istekte (68–86 → 128 token) halka ve switch karşılaştırması: üstte TTFT p50, altta istek başına medyan decode hızı.</i></sub>

### 5.4. Halkadaki trafik

Trafik sayaçları neden bir fark beklenmediğini gösteriyor: ağ iki topolojide de aynı işi yaptı. Prefill sırasında bir Spark'ın prompt token'ı başına gönderdiği veri miktarı her iki topolojide de aynıydı: DeepSeek'te 1,29 MB, GLM'de 1,14 MB. Bu veriyi bağlantının referans hızında taşımak için gereken süreler de birbirine yakındı:

| Prefill trafiğinin eşdeğer aktarım süresi (s) | DeepSeek, halka | DeepSeek, switch | GLM, halka | GLM, switch |
|---|---|---|---|---|
| P2: 8K | 0,43 | 0,43 | 0,38 | 0,38 |
| P3: 32K | 1,74 | 1,73 | 1,53 | 1,53 |
| P4: 4 × 8K | 1,73 | 1,73 | 1,53 | 1,53 |

*Eşdeğer aktarım süresi: Baş düğümün prefill sırasında gönderdiği bit sayısının test planındaki 195 Gb/s referans hıza bölümü.* Her iki topolojide de bu değer prefill süresinin yalnızca %5–12'sine karşılık geldi. Aktarımlar arasındaki sürenin büyük bölümünde GPU'lar hesaplama yapar.

Halkada baş düğüm, gönderdiği verinin DeepSeek'te %98,0'ını, GLM'de %98,7'sini 0 numaralı porttan sıradaki Spark'a iletti. Her iki PCIe bağlantısı da bu trafiği taşıdı (Şekil 7). Switch'li kurulumda ise yalnızca 1 numaralı port bağlıydı ve aynı trafik bu porttan geçti. Ölçüm, Bölüm 3.3'te anlatılan mantıksal halkanın fiziksel kablolarda nasıl çalıştığını gösteriyor.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/port-share.png' | relative_url }}" alt="Baş düğümün gönderdiği baytların halka ve switch'te portlara göre dağılımı" width="820"/></p>
<sub><i>Şekil 7: P1–P4 ölçümlerinde baş düğümün gönderdiği baytların portlara göre dağılımı. Halkada verinin neredeyse tamamı 0 numaralı porttan sıradaki Spark'a gidiyor.</i></sub>

Trafiğin zamana göre seyri iki topolojide de benzer (Şekil 8). Prefill sırasında 5 ms'lik pencerelerde 170–185 Gb/s'ye ulaşan kısa aktarımlar arasında GPU'lar hesaplama yapar. Decode aşamasına geçildiğinde trafik düşük kalır.

<p><img src="{{ '/papers/dgx-spark-switchless-ring-tensor-parallel/images/prefill.png' | relative_url }}" alt="Halka ve switch üzerinde 8K token'lık tek bir prompt işlenirken baş düğümden gönderilen trafik" width="820"/></p>
<sub><i>Şekil 8: Baş düğümün 8K token'lık tek istekte gönderdiği trafik (DeepSeek-V4.1-Flash, vLLM, P2, ilk ölçüm turu, 5 ms'lik aralıklar). Üstte halka, altta switch.</i></sub>

### 5.5. Ölçümler beklentiden nerede ayrılıyor?

P4'te GLM için ölçülen ilk token süreleri diğer sonuçlardan ayrılıyor. Dört isteğin de ilk token'ını alması halkada 20,33 s, switch'te 24,12 s sürdü. Medyanları yorumlamak için üç turdaki sürelere ayrı ayrı bakmak gerekir:

| GLM-5.3-Flash · SGLang, P4 son isteğin ilk token'ına kadar geçen süre (s) | Tur 1 | Tur 2 | Tur 3 | Medyan |
|---|---|---|---|---|
| Halka | 11,9 | 20,3 | 20,5 | 20,33 |
| Switch | 11,6 | 24,1 | 24,1 | 24,12 |

Her iki topolojide de bir hızlı, iki yavaş tur var. SGLang dört 8K prompt'u birlikte işlediğinde son isteğin ilk token'ı yaklaşık 12 s içinde geldi. Kalan prompt'lar, ilk istekler yanıt üretmeye başladıktan sonra sırayla işlendiğinde bu süre 20–24 s'ye çıktı. İsteklerin zamanlayıcıya hangi anda ulaştığı bu ayrımı etkileyebilir. Prefill trafiğinin eşdeğer aktarım süresi iki topolojide de 1,53 s idi. Bu sonuçlar, son isteğin bekleme süresinde motorun zamanlamasının rol oynadığı açıklamasıyla uyumlu. vLLM üzerinde DeepSeek'te böyle bir ayrım görülmedi; iki topolojide de P4 turları 15,3–16,1 s sürdü.

---

# III. Kısım: Halkanın Kurulması

## 6. Kablolamayı Değiştirmeden Önce

Bu bölüm mevcut switch'li bir kurulumu halkaya taşır. Yeni bir DGX Spark HPC Developer Kit'i düğüm hazırlığından çalışan bir modele kadar sıfırdan kurmak için [DGX Spark HPC Developer Kit Kurulum Rehberi]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }})'ni izleyin.

Switch'li bir TP4 kurulumunu halkaya taşımak için üç şey değişir: kablolar, düğümlerin ağ adresleri ve çalıştırma reçetesindeki NCCL bloğu. **İmaj, model dosyaları ve motor ayarları olduğu gibi kalır.** Önce şu dört koşulu kontrol edin:

- **Motorun çalışma anında yüklediği NCCL**, alt ağa göre yönlendirmeyi desteklemelidir. Switch'li kurulumu `NCCL_DEBUG=INFO` ile başlatıp kayıtta sürüm satırını bulun. Test ettiğimiz iki imaj da **2.30.7** yüklüyor:

  ```
  NCCL INFO NCCL version 2.30.7+cuda13.3
  ```

  Sürümü başlatma kaydından okuyun. İmajdaki `NCCL_VERSION` değişkeni ve PyTorch'un `torch.cuda.nccl.version()` çıktısı, gerçekte yüklenenden farklı bir kütüphaneyi gösterebilir. SGLang imajında bu ayarı desteklemeyen NCCL 2.28.3 de var. Başlatma kaydı ise NCCL 2.30.7'nin yüklendiğini gösterdi. NVIDIA'nın NCCL rehberi üç Spark'lık halka için 2.31.2 derliyor. Çalışan en eski sürümü belirlemedik.
- Spark'lar arasında **yalnızca all-reduce, all-gather ve reduce-scatter** kullanılabilir (Bölüm 8.6). Spark'lar arasında uzman paralelliği kullanılmamalıdır.
- **Dört yönetim portu da (`enP7s7`) aynı yerel ağda olmalı.** Spark 1'den diğerlerine sudo çalıştırabilen bir kullanıcıyla SSH erişimi bulunmalıdır.
- NVIDIA'nın [onaylı listesinden](https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices) **dört QSFP112 doğrudan bağlantı kablosu** ve her Spark'ın `/etc/netplan/` dizininin yedeği gerekir.

## 7. Adım Adım Halka Kurulumu

### 7.1. Kabloları bağlama ve yeniden başlatma

1. Çıkarım servisini dört Spark'ta da durdurun.
2. Spark'ları 1'den 4'e kadar numaralandırın. Spark 1 baş düğümdür.
3. **Her Spark'ın 0 numaralı portunu sıradaki Spark'ın 1 numaralı portuna** bağlayın. Spark 4'ün 0 numaralı portunu Spark 1'in 1 numaralı portuna bağlayarak halkayı kapatın (Bölüm 2.2'deki tablo). Port 0, RJ45 portuna en yakın olandır.
4. **Tüm kablolar takılıyken dört Spark'ı da yeniden başlatın.** Spark çalışırken kablosu takılan bir port, bir sonraki yeniden başlatmaya kadar yalnızca yaklaşık 13 Gb/s hızda veri gönderebilir.

### 7.2. Halkaya IP adreslerinin atanması

Spark 1 üzerinde, dört yönetim adresini kablo sırasına göre girin:

```bash
git clone https://github.com/eugr/spark-vllm-docker.git
cd spark-vllm-docker
./setup-cluster.sh <spark1> <spark2> <spark3> <spark4> --topology ring --dry-run
./setup-cluster.sh <spark1> <spark2> <spark3> <spark4> --topology ring --yes
./setup-cluster.sh --doctor --dry-run
```

İlk komut yapacağı değişiklikleri gösterir. Plan doğruysa ikinci komutu çalıştırın. Betik her Spark'ta `/etc/netplan/98-spark-vllm-docker.yaml` dosyasına 10.20.0.0/16 aralığından sekiz /24 alt ağın adreslerini yazar (kablo başına iki alt ağ) ve Spark'lar arasında parolasız SSH erişimini kurar. Üçüncü komutun sonunda tüm kontrollerin geçtiğini görmelisiniz. Hata alırsanız önce adreslerin kablo sırasıyla verildiğini kontrol edin. NVIDIA'nın [el ile kurulum rehberi](https://build.nvidia.com/spark/connect-multiple-sparks/overview) de aynı betiği kullanır. Testlerde kullandığımız `e8969e2` revizyonu ConnectX-7 arayüzlerinde varsayılan olarak MTU 9000 ayarlıyor. Tüm ölçümleri bu değerle yaptık. NVIDIA rehberinde halka için `--mtu 1500` kullanılıyor.

**Neden jumbo frame kullandık?** Paket kaybının düşük olduğu doğrudan bağlantıda, bir RoCE paketine daha fazla veri sığdığında uzun bir prefill aktarımı daha az paketle tamamlanır. Böylece hem aynı miktarda veri için gönderilen paket başlıklarının toplam boyutu hem de adaptörün saniyede işlemesi gereken paket sayısı azalır. Ethernet MTU'su 9000 olduğunda ConnectX-7 üzerinde [RoCE yol MTU'su](https://docs.nvidia.com/holoscan/sensor-bridge/support/notes) 4.096 bayta kadar çıkabilir. `ibv_devinfo` testteki Spark'larda etkin MTU'yu bu değer olarak gösterdi. Tek pakete zaten sığan kısa bir iletide paket sayısı değişmez. Halkanın sekiz alt ağında da jumbo paketlerin geçtiğini doğruladık, tek kabloda bir yönde yaklaşık 196 Gb/s ölçtük ve iki modeli de bu ayarla çalıştırdık. Böylece dört Spark'lık halka için rehberdeki 1500 baytlık örneğin ötesine geçebildik.

### 7.3. Bağlantıların kontrolü

Her kabloyu iki PCIe bağlantısı aynı anda çalışırken test edin. Birinci kablo (Spark 1 → Spark 2) için önce **Spark 2** üzerinde:

```bash
ip -4 -br addr show | grep np1          # note the two port-1 addresses
ib_write_bw -d rocep1s0f1   -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18515 &
ib_write_bw -d roceP2p1s0f1 -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18516 &
```

Ardından **Spark 1** üzerinde Spark 2'nin adreslerini kullanın:

```bash
ib_write_bw -d rocep1s0f0   -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18515 <spark2-enp1s0f1np1-address> &
ib_write_bw -d roceP2p1s0f0 -x 3 -q 4 -s 1048576 -D 8 --report_gbits -p 18516 <spark2-enP2p1s0f1np1-address>
```

Önce her düğümde `ibdev2netdev` ile RDMA cihazlarının adlarını doğrulayın. GID indeksi de cihazdan cihaza değişebilir. Burada `-x 3`, IPv4 RoCE v2 girdisini seçer. İki PCIe bağlantısı aynı anda veri gönderirken her birinde yaklaşık **98 Gb/s**, kablonun tamamında yaklaşık 196 Gb/s görmelisiniz. Testi 2–4 numaralı kablolarda da tekrarlayın.

## 8. Modeli Halka Üzerinde Çalıştırma

### 8.1. NCCL bloğu

**Reçetenin `env` bölümünde**, ağ yolunu seçen NCCL, Gloo ve soket arayüzü ayarlarını aşağıdaki blokla değiştirin. Modele ve motora özgü diğer ayarları koruyun.

```yaml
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
```

SGLang için ayrıca `MN_IF_NAME: enP7s7` ayarlayın. Switch'li reçeteden kalan ve bu blokta tanımlanmayan diğer `NCCL_IB_*` satırlarını kaldırın. Sabit `NCCL_IB_GID_INDEX` veya `NCCL_IB_ADDR_RANGE` bunlara örnektir.

### 8.2. Tam reçete: vLLM üzerinde DeepSeek-V4.1-Flash

Aşağıda çalışmada [sparkrun](https://github.com/spark-arena/sparkrun) başlatıcısıyla kullanılan halka reçetesinin tamamı yer alıyor. `vllm-dsv41`, switch'li kurulumdaki vLLM imajıdır ve değiştirilmemiştir. Kendi kurulumunuzdaki imajı kullanın.

{% raw %}
```yaml
recipe_version: '1'
model: deepseek-ai/DeepSeek-V4.1-Flash-1017
runtime: vllm-distributed
min_nodes: 4
container: vllm-dsv41:latest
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

Spark 1 üzerinde reçeteyi `deepseek-v4.1-flash-ring.yaml` adıyla kaydedin. Önce baş düğüm gelecek şekilde yönetim adresleriyle başlatın:

```bash
sparkrun run deepseek-v4.1-flash-ring.yaml --hosts <spark1>,<spark2>,<spark3>,<spark4>
```

### 8.3. Tam reçete: SGLang üzerinde GLM-5.3-Flash

{% raw %}
```yaml
pre_exec:
  - "sed -i 's/aux_hidden_state = hidden_states + residual$/aux_hidden_state = hidden_states + residual if residual is not None else hidden_states/' /opt/sglang/lib/python3.12/site-packages/sglang/srt/models/glm5_next.py"
  - "grep -q 'residual is not None else hidden_states' /opt/sglang/lib/python3.12/site-packages/sglang/srt/models/glm5_next.py"
recipe_version: "2"
model: zai-org/GLM-5.3-Flash
runtime: sglang
container: sglang-glm53-dflash2:pr36708
min_nodes: 4
max_nodes: 4
defaults:
  port: 8000
  host: 0.0.0.0
  tensor_parallel: 4
  gpu_memory_utilization: 0.80
  max_model_len: 262144
  max_running_requests: 8
  served_model_name: glm-5.3-flash
  attention_backend: triton
  cuda_graph_backend_decode: disabled
  cuda_graph_max_bs_decode: 16
  speculative_dflash_block_size: 8
  kv_cache_dtype: fp8_e4m3
  reasoning_parser: glm45
  tool_call_parser: glm47
  speculative_algorithm: DFLASH
  speculative_draft_model_path: incoai/GLM-5.3-Flash-DFlash2
  speculative_draft_attention_backend: fa4
env:
  HF_HUB_OFFLINE: "1"
  TRANSFORMERS_OFFLINE: "1"
  PYTORCH_CUDA_ALLOC_CONF: "expandable_segments:True"
  TORCH_CUDA_ARCH_LIST: "12.1a"
  CUTE_DSL_ARCH: "sm_121a"
  NCCL_NET: "IB"
  NCCL_IB_DISABLE: "0"
  NCCL_IB_HCA: "rocep1s0f0,roceP2p1s0f0,rocep1s0f1,roceP2p1s0f1"
  NCCL_IB_ROCE_VERSION_NUM: "2"
  NCCL_IB_ADDR_FAMILY: "AF_INET"
  NCCL_NET_PLUGIN: "none"
  NCCL_SOCKET_IFNAME: "enP7s7"
  GLOO_SOCKET_IFNAME: "enP7s7"
  TP_SOCKET_IFNAME: "enP7s7"
  MN_IF_NAME: "enP7s7"
  NCCL_NVLS_ENABLE: "0"
  NCCL_CROSS_NIC: "1"
  NCCL_IB_MERGE_NICS: "0"
  NCCL_IB_SUBNET_AWARE_ROUTING: "1"
  NCCL_MAX_NCHANNELS: "4"
  NCCL_MIN_NCHANNELS: "4"
  NCCL_IGNORE_CPU_AFFINITY: "1"
  NCCL_ALGO: "Ring"
  NCCL_CUMEM_ENABLE: "1"
  NCCL_RUNTIME_CONNECT: "1"
  NCCL_DEBUG: "INFO"
  NCCL_DEBUG_SUBSYS: "INIT,NET"
command: |
  python3 -m sglang.launch_server \
    --model-path {model} \
    --served-model-name {served_model_name} \
    --host {host} --port {port} \
    --trust-remote-code \
    --tp-size {tensor_parallel} \
    --attention-backend {attention_backend} \
    --cuda-graph-backend-decode {cuda_graph_backend_decode} \
    --cuda-graph-max-bs-decode {cuda_graph_max_bs_decode} \
    --mem-fraction-static {gpu_memory_utilization} \
    --context-length {max_model_len} \
    --max-running-requests {max_running_requests} \
    --kv-cache-dtype {kv_cache_dtype} \
    --speculative-algorithm {speculative_algorithm} \
    --speculative-draft-model-path {speculative_draft_model_path} \
    --speculative-dflash-block-size {speculative_dflash_block_size} \
    --speculative-draft-attention-backend {speculative_draft_attention_backend} \
    --tool-call-parser {tool_call_parser} \
    --reasoning-parser {reasoning_parser}
```
{% endraw %}

Reçeteyi `glm-5.3-flash-ring.yaml` adıyla kaydedip vLLM örneğindeki gibi başlatın. `pre_exec` satırları, bu SGLang sürümünde GLM-5.3-Flash'ın spekülatif kod çözme sırasında karşılaştığı bir sorunu giderir. Aynı düzeltme switch'li reçetede de vardır. Switch kullanılan reçetede olduğu gibi burada da NCCL dört kanal kullanır.

### 8.4. Başlatma kaydının kontrolü

Spark 1 üzerinde:

{% raw %}
```bash
c=$(docker ps --format '{{.Names}}' | grep sparkrun | head -1)
docker exec $c grep -E "NCCL version|NET/IB : Using|Init COMPLETE|ibv_modify_qp" /tmp/sparkrun_serve.log
```
{% endraw %}

Başlatma kaydında önce NCCL sürümünü, ardından `NET/IB : Using` satırında dört RDMA cihazını bulun. İlk bağlantı için `enP7s7` arayüzü seçilmiş olmalı ve kayıtta `Init COMPLETE` görünmelidir. `ibv_modify_qp` zaman aşımı görürseniz NCCL'in karşıdaki Spark'a bağlanmaya çalışması olasıdır. `NCCL_ALGO`, `NCCL_CUMEM_ENABLE` ve `NCCL_RUNTIME_CONNECT` değerlerinin container'a aktarıldığını doğrulayın. Ardından bir test isteği gönderin.

### 8.5. Her ayarın işlevi

| Değişken | Değer | İşlevi | Kullanılmazsa |
|---|---|---|---|
| `NCCL_IB_HCA` | Dört RDMA cihazının tamamı | NCCL her kabloda iki PCIe bağlantısını birlikte kullanabilir | Tek kablo veya her kablonun yalnızca bir yarısı kullanılabilir |
| `NCCL_IB_SUBNET_AWARE_ROUTING` | `1` | Her komşu için onunla aynı alt ağdaki yerel cihazı, yani komşuya giden kabloyu seçer | NCCL aralarında kablo olmayan cihazları eşleştirebilir |
| `NCCL_IB_MERGE_NICS` | `0` | İki PCIe bağlantısını ayrı cihazlar olarak tutar | Birleştirilen cihazlar farklı komşulara giden alt ağları kapsar; ilk all-reduce takılabilir |
| `NCCL_CROSS_NIC` | `1` | Halkanın bir cihazdan gönderip diğerinden almasını sağlar (çıkış port 0, giriş port 1) | Mantıksal halka kablo düzeniyle örtüşmeyebilir |
| `NCCL_ALGO` | `Ring` | Yalnızca halka all-reduce kullanılır | NCCL karşıdaki Spark'a erişim gerektiren ağacı seçebilir |
| `NCCL_CUMEM_ENABLE`, `NCCL_RUNTIME_CONNECT` | `1`, `1` | Bağlantıyı ancak bir işlem ilgili komşuya ilk kez ihtiyaç duyduğunda açar | NCCL başlangıçta ağaçtaki karşı Spark dahil tüm algoritmaların kullanacağı bağlantıları açmaya çalışır ve başlatma işlemi takılır |
| `NCCL_IB_ROCE_VERSION_NUM`, `NCCL_IB_ADDR_FAMILY` | `2`, `AF_INET` | Sabit GID indeksi yerine her cihazın RoCE v2 IPv4 adresini seçer | Sabit indeks bazı cihazlarda yanlış adresi gösterebilir |
| `NCCL_SOCKET_IFNAME`, `GLOO_SOCKET_IFNAME`, `TP_SOCKET_IFNAME` | `enP7s7` | İlk bağlantı bilgilerini yönetim ağı üzerinden paylaşır | Tüm Spark'lara ulaşan tek bir ConnectX-7 alt ağı yoktur |
| `NCCL_NET`, `NCCL_IB_DISABLE`, `NCCL_NET_PLUGIN` | `IB`, `0`, `none` | NCCL'in yerleşik RDMA aktarımını kullanır | — |
| `NCCL_DEBUG`, `NCCL_DEBUG_SUBSYS` | `INFO`, `INIT,NET` | Sürümü ve her komşu için kullanılan cihazı kayda geçirir | Yalnızca kayıt amaçlıdır |

Özellikle bağlantıların ihtiyaç anında açılmasını sağlayan iki ayarı birlikte kontrol edin. sparkrun hem vLLM hem SGLang için `NCCL_CUMEM_ENABLE=0` ayarını ekler. Switch'te bu sorun yaratmaz. Halkada ise `NCCL_ALGO=Ring` seçilmiş olsa bile NCCL başlangıçta ağacın karşı köşeye giden bağlantısını kurmaya çalışır. Reçetedeki değer sparkrun'ın ayarının önüne geçer. Başka bir başlatıcı kullanıyorsanız container'a hangi değeri aktardığını doğrulayın. `NCCL_IGNORE_CPU_AFFINITY` ve `NCCL_NVLS_ENABLE` switch'li reçetelerde de vardı. Bu iki ayarın halkadaki etkisini ayrı ölçmedik.

### 8.6. Hangi motor ve imajlarda kullanılabilir?

Halkaya geçerken düğümlerin ağ ayarlarını ve NCCL ortam değişkenlerini değiştiriyoruz. Çıkarım motoru aynı kaldığından yöntem aşağıdaki koşulları karşılayan motor ve imajlara uygulanabilir:

1. Düğümler arası kolektif işlemler, çok düğümlü vLLM ve SGLang kurulumlarında olduğu gibi NCCL üzerinden geçmelidir ([vLLM](https://github.com/vllm-project/vllm/blob/main/vllm/distributed/device_communicators/custom_all_reduce.py), [SGLang](https://github.com/sgl-project/sglang/blob/main/python/sglang/srt/distributed/parallel_state.py)).
2. Gerçekte yüklenen NCCL alt ağa göre yönlendirmeyi desteklemelidir (Bölüm 6).
3. Başlatıcı, reçetedeki NCCL ortam değişkenlerinin uygulanmasına izin vermelidir.
4. Spark'lar arasında yalnızca all-reduce, all-gather ve reduce-scatter kullanılmalıdır. Test edilen iki modelde olduğu gibi Mixture-of-Experts modellerini standart tensör paralelliğiyle sunun.

Ağ değişikliğinin tek bir motora özgü olup olmadığını görmek için iki farklı motor seçtik. DeepSeek-V4.1-Flash'ı vLLM, GLM-5.3-Flash'ı SGLang ile çalıştırdık. Her iki motorda da imajı olduğu gibi kullandık, yalnızca NCCL bloğunu değiştirdik. Bu koşulların hiçbiri belirli bir motora veya başlatıcıya özgü değildir. TensorRT-LLM gibi MPI ile başlatılan bir motorda MPI'ın kendi el sıkışması da yönetim ağı üzerinden yapılmalıdır (NVIDIA'nın NCCL playbook'unda olduğu gibi `OMPI_MCA_btl_tcp_if_include=enP7s7` ve `UCX_NET_DEVICES=enP7s7`).

## 9. Switch'e Geri Dönüş

Spark 1 üzerinde kurulumda kullandığınız depo dizininden çalıştırın:

```bash
./setup-cluster.sh --restore
```

Bu komut dört Spark'ın da ilk ağ yapılandırmasını geri yükler. `~/.ssh/authorized_keys` gibi betiğin yönettiği bir dosya kurulumdan sonra değiştiği için işlem reddedilirse her Spark'ta kendi yedeğini kullanarak elle geri yükleyin:

```bash
sudo rm /etc/netplan/98-spark-vllm-docker.yaml
sudo cp <backup>/*.yaml /etc/netplan/
sudo netplan apply
```

Ardından her Spark'ın 1 numaralı portunu yeniden kendi switch portuna bağlayın. Dört Spark'ı kablolar takılıyken yeniden başlatın, switch'li reçeteyi geri yükleyin ve servisi başlatmadan önce bağlantıları `ib_write_bw` ile kontrol edin.

---

## 10. Switch'e Hâlâ İhtiyacınız Var mı? {#still-need-a-switch}

Dört Spark'lık bir cluster'ın en yaygın kullanımında, yani **tek bir model dört Spark'a tensör paralelliğiyle dağıtılarak sunulduğunda, halka yeterlidir**. Halka TP4 için bir ağ darboğazı oluşturmaz, çünkü all-reduce işlemleri switch üzerinden de komşu Spark'lar arasında halka olarak çalışır (Bölüm 3 ve 5). Switch'li bir kurulum da imajları, model dosyaları ve motor ayarları değişmeden halkaya taşınır (Bölüm 8).

Halka her Spark'ı yalnızca iki komşusuna bağlar ve her Spark'ın iki portunu da kullanır. Bundan fazlasına ihtiyaç duyan iş yükleri için switch hâlâ gerekir. Ne kadar sık karşılaşıldıklarına göre sıralandığında:

| İş yükü | Halka | Switch | Neden |
|---|---|---|---|
| Tek model, dört Spark'ta TP4 (vLLM, SGLang) | ✓ | ✓ | Tensör paralelliği her aktarımı komşu Spark'a gönderir; halka da bu Spark'ları doğrudan birbirine bağlar (Bölüm 3.3). |
| Spark'lardan depolamaya veya başka sistemlere 200 Gb/s erişim | ✗ | ✓ | Her Spark'ın iki ConnectX-7 portu da halkada kullanıldığından ağ depolamasına, başka bir cluster'a ya da başka bir sisteme yalnızca 10 Gb/s'lik yönetim portu üzerinden erişilebilir. Model ağırlıklarını ağ depolamasından yüklemek veya kopyalamak, 200 Gb/s'lik bir bağlantının izin verdiği hızın yaklaşık yirmide biriyle sınırlı kalır. Switch'li kurulumda çıkarım trafiğini taşıyan port depolamaya da erişir. |
| Spark'lar arasında uzman paralelliği | ✗ | ✓ | Uzman paralelliği, bir Mixture-of-Experts modelinin farklı uzmanlarını farklı Spark'lara yerleştirir ve token'ları her Spark çifti arasında gönderir (all-to-all). Halkada Spark 1 ile Spark 3 ve Spark 2 ile Spark 4 arasında bağlantı yoktur, aradaki Spark da RDMA trafiğini iletmez (Bölüm 2.3). Bu modelleri halkada, test edilen iki modelde olduğu gibi standart tensör paralelliğiyle sunun. |
| Spark'ları işler arasında yeniden gruplamak veya değişen Spark gruplarında birden fazla model çalıştırmak | ✗ | ✓ | Halkada hangi Spark'ların birlikte çalışabileceğini kablolama belirler. İki Spark'lık gruplar yalnızca komşulardan oluşabilir (Spark 1 ile 2 ya da 3 ile 4; hiçbir zaman 1 ile 3). Başka her gruplama yeniden kablolama ve yeni adresler gerektirir. Switch'li kurulumda ise her grup yalnızca bir yazılım ayarıdır. |
| Ayrıştırılmış prefill ve decode | ✗ | ✓ | Ayrıştırılmış sunumda prompt'lar bazı Spark'larda işlenir, cevaplar başka Spark'larda üretilir ve her isteğin KV cache'i bu Spark'lar arasında taşınır. Halkada bu aktarım yalnızca komşular arasında mümkündür; switch'li kurulumda herhangi iki Spark arasında yapılabilir. |
| NCCL'i alt ağa göre yönlendirmeyi desteklemeyen imajlar | NCCL güncellendikten sonra | ✓ | Alt ağa göre yönlendirme olmadan NCCL, her eşe giden kabloyu seçemez (Bölüm 6). İmajdaki NCCL, halkada çalışmadan önce güncellenmelidir; switch'li kurulumda imaj olduğu gibi çalışır. |

Kısacası cluster aynı anda tek bir modeli dört Spark'a tensör paralelliğiyle dağıtarak sunacaksa, ki dört Spark'lık kurulumların çoğu böyledir, switch'e gerek yoktur. Depolamaya veya başka sistemlere tam hızda veri taşıyacak, uzman paralelliği ya da ayrıştırılmış sunum kullanacak veya Spark'larını değişen iş yükleri arasında paylaştıracaksa switch'i de planlayın.

---

## 11. Sınırlar ve Dikkate Alınması Gerekenler

Ölçümler, MTU 9000 ile dört Spark üzerinde TP4 kullanan iki modeli ve iki çıkarım motorunu kapsıyor. Aşağıdaki durumlar test kapsamı dışında kaldı.

- Pipeline paralelliği;
- Dörtten fazla Spark'tan oluşan halkalar;
- Switch üzerinde ağaç all-reduce ile zorunlu halka all-reduce algoritmasının tek başına karşılaştırılması. Bölüm 5.2'deki decode sonuçları bunların da dahil olduğu toplam etkiyi gösteriyor.

### Halka kurarken sık yapılan hatalar

- ✗ **Kabloları Spark'lar çalışırken takmak:** Portlar etkinleşir ancak bir sonraki yeniden başlatmaya kadar yalnızca yaklaşık 13 Gb/s hızla veri gönderebilir.
- ✗ **Kurulum betiğinde Spark'ları kablo sırasından farklı sırada vermek:** Adresler fiziksel bağlantılarla eşleşmez ve doğrulama başarısız olur.
- ✗ **Başlatıcıdan gelen `NCCL_CUMEM_ENABLE=0` ayarını koruyarak yalnızca `NCCL_ALGO=Ring` seçmek:** NCCL başlangıçta ağacın karşı köşeye giden bağlantısını açmaya çalışır ve başlatma işlemi takılır.
- ✗ **NCCL sürümünü imajın ortam değişkeninden veya PyTorch'tan okumak:** Yalnızca başlatma kaydı hangi kütüphanenin yüklendiğini gösterir.
- ✗ **Başka bir Spark'ın RDMA cihaz adlarını kopyalamak:** Her düğümde `ibdev2netdev` ile doğrulayın.
- ✗ **Spark'lar arasında uzman paralelliği kullanmak:** All-to-all trafiği karşıdaki Spark'a erişim gerektirir.

### TP4 kurulumunu halkaya taşımak için kontrol listesi

- ☐ Switch'li kurulumun başlatma kaydı alt ağa göre yönlendirmeyi destekleyen bir NCCL sürümü gösteriyor mu (imajlarımızda 2.30.7)?
- ☐ Motorun düğümler arası kolektif işlemlerinde yalnızca all-reduce, all-gather ve reduce-scatter mı kullanılıyor?
- ☐ Dört yönetim portu aynı yerel ağda mı ve Spark 1 diğerlerine SSH ile erişebiliyor mu?
- ☐ Netplan dosyalarının ve switch'li reçetenin yedeği alındı mı?
- ☐ Dört Spark da halka kabloları takılıyken yeniden başlatıldı mı?
- ☐ Kurulum betiğinin doctor kontrolü başarılı mı ve `ib_write_bw` her kabloda iki yarı birlikte yaklaşık 196 Gb/s gösteriyor mu?
- ☐ Reçetede Bölüm 8.1'deki NCCL bloğu, bu düğümün cihaz adlarıyla yer alıyor mu?
- ☐ Başlatma kaydında dört cihazın tamamı ve her rank için `Init COMPLETE` görülüyor mu? Başlatma queue pair zaman aşımına uğramadan tamamlanıyor mu?

---

## 12. Sonuç

NCCL'in halka all-reduce algoritmasında bir Spark'ın veri göndereceği tek düğüm sıradaki komşusudur. Dört DGX Spark'ı birinin 0 numaralı portu diğerinin 1 numaralı portuna gelecek şekilde bağladığımızda, algoritmanın her adımı için switch portuyla aynı hızda bir kablo bulunur. Karşı köşelerdeki Spark'lar arasında doğrudan bağlantı gerekmez. Bunun çalışması için NCCL'e dört RDMA cihazını da tanıtın, komşuya giden cihazı alt ağa göre seçmesini sağlayın ve cihazları ayrı tutun. Halka algoritmasını seçip bağlantıları ihtiyaç anında açacak şekilde ayarladığınızda NCCL başlangıçta ağacın karşı köşeye giden bağlantısını kurmaya çalışmaz.

Doğrudan kablolardan oluşan halka, TP4 çıkarımında bir ağ darboğazı oluşturmaz. NCCL, switch üzerinden de büyük prefill all-reduce işlemlerini her Spark'ın yalnızca komşusuna veri gönderdiği bir halka olarak yürütür. Fiziksel halka bu adımların her birine aynı hızda doğrudan bir kablo sağlar; küçük decode aktarımları da sıradaki Spark'a tek kabloyla ulaşır. Sayaçlar bunu doğruluyor: iki topolojide de prompt token'ı başına aynı prefill trafiği ve aynı aktarım süresi. vLLM üzerinde DeepSeek-V4.1-Flash ve SGLang üzerinde GLM-5.3-Flash ile ilk token süreleri ve decode hızları birkaç yüzde farklılaştı; farklar iki yönde de görüldü. Bu farklar halkanın bir maliyeti değil, ölçüm değişkenliğidir. İki motor da imajla gelen NCCL ile çalıştı; hiçbir imaj yeniden derlenmedi, NCCL'e yama uygulanmadı.

NVIDIA'nın DGX Spark HPC Developer Kit ürünü dahil, dört DGX Spark üzerinde tensör paralel çıkarım için switch gerekmiyor.

---

## Ek A: Diğer Switch'siz Kurulumlar ve Yöntemimizin Farkı

NVIDIA'nın rehberinde dört Spark'lık halka anlatılmadan önce de bu bağlantıyı kullanan topluluk projeleri vardı. Hepsi Bölüm 2.3 ve 3.4'teki iki sorunu çözmek zorundaydı: NCCL'in karşıdaki Spark'a bağlanmasını önlemek ve her komşu için doğru kabloya bağlı RDMA cihazını seçmek. Projeler bu iki soruna getirdikleri çözümler ve kabloda kullanabildikleri bant genişliği bakımından ayrılıyor.

- **[alexellis/switchless-nccl](https://github.com/alexellis/switchless-nccl)** NCCL 2.30.7'yi yamalayıp GB10 için tam bir kütüphane olarak yeniden derler. Bu kütüphane çıkarım container'ına imajla gelen sürümün yerine yüklenir (`LD_PRELOAD`, `VLLM_NCCL_SO_PATH`). Yamalar başlangıçta ağaç ve PAT bağlantılarının kurulmasını önler (`NCCL_SWITCHLESS_RING_ONLY`), NCCL'in her komşu için doğru kabloyu seçebilmesi amacıyla her RDMA cihazının adresini duyurmasını sağlar ve birleştirilmiş ağ cihazlarıyla çalışmayı reddeder. **İlk sürüm her portta tek RDMA cihazı, yani kablo başına tek PCIe bağlantısı kullanır.** Bu da aktarım hızını tek PCIe bağlantısının kapasitesiyle sınırlar. All-reduce ile yaklaşık 111 Gb/s ölçülmüştür; iki yarı birlikte kullanıldığında kablonun taşıdığı 196 Gb/s'nin yaklaşık yarısıdır (Bölüm 2.1). Eşlik eden [alexellis/glm-5.3-flash-4x-dgx-spark-switchless](https://github.com/alexellis/glm-5.3-flash-4x-dgx-spark-switchless) deposu, GLM-5.3-Flash'ı böyle bir halkada vLLM ile TP4'te çalıştırır.
- **[ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10](https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10)** bu yamayı her PCIe bağlantısı ayrı bir alt ağda olacak şekilde dört RDMA cihazına genişletir. Projenin ölçümlerinde 1 GiB all-reduce bant genişliği 111,6 Gb/s'den 193,1 Gb/s'ye, vLLM'in TP4 prefill hızı ise %26–34 oranında yükselmiştir. Bu sonuçlar yarı hızlı halkanın prefill ağırlıklı bir iş yüküne etkisini gösterir. Bu yöntemde de yamalı NCCL kütüphanesini önceden yüklemek gerekir. Proje, karşı köşeye veri aktarımının ve all-to-all işlemlerinin hâlâ çalışmadığını belirtir.
- Başlangıçta ağacın bağlantı adımını atlayan yamanın kökeni, kendi aktarım katmanı da bulunan **SparkRing** ile ondan önceki **nccl-spark-switchless** projesine dayanır.
- **[dgx-spark-networking](https://forums.developer.nvidia.com/t/385049)**, yamalı NCCL 2.30.7 üzerine kurulu, çok Spark'lı çıkarım için switch'siz RoCE kolektif işlemleri ve NCCL profilleri sunar. Projenin yazarı, uzun prefill işlemlerinin o sırada decode aşamasında olan isteklerin çıktı akışını duraklatabildiğini bildiriyor.
- **[eugr/spark-vllm-docker](https://github.com/eugr/spark-vllm-docker)** yama gerektirmeyen bir NCCL halka modu sunar. Alt ağa göre yönlendirme ve ayrı ağ cihazları kullanılır, NCCL halka algoritmasına sabitlenir ve dört RDMA cihazı da kullanıma açılır. `setup-cluster.sh --topology ring` sekiz alt ağın adreslerini yazar. NVIDIA'nın el ile halka kurulumunda kullandığı yardımcı betik de budur. Buradaki yöntem bu çalışmayı temel alır.

| | switchless-nccl, ilk sürüm | ondigo fork'u | Bu çalışma |
|---|---|---|---|
| Spark başına RDMA cihazı | 2 (kablo başına bir PCIe bağlantısı) | 4 | 4 |
| Kablo başına ağ hızı | **Yaklaşık yarı hız** (~111 Gb/s all-reduce) | Tam hız (~193 Gb/s all-reduce) | **Tam hız** (yön başına ~196 Gb/s) |
| NCCL | Yamalı, yeniden derlenip önceden yükleniyor | Yamalı, yeniden derlenip önceden yükleniyor | **İmajla gelen sürüm (2.30.7)** |
| İmaj değişiklikleri | Her imaj ve güncellemede kütüphaneyi önceden yükleme | Her imaj ve güncellemede kütüphaneyi önceden yükleme | **Yok**; yalnızca reçetenin ortam değişkenleri |
| Ağaç bağlantısını önleme | Yama başlangıçta bu adımı atlar | Yama başlangıçta bu adımı atlar | NCCL'in kendi ertelenmiş bağlantı özelliği ve zorunlu halka seçimi (Bölüm 8.5) |
| Test edilen motorlar | vLLM | vLLM | **vLLM ve SGLang** |
| Switch ile karşılaştırma | Hayır | Hayır | **Evet** |

Bu yöntemle de yamalı fork'ta olduğu gibi kablonun iki PCIe bağlantısı birlikte kullanılabilir. Fark, NCCL'in nasıl devreye alındığıdır. Burada imajla gelen kütüphane yeterlidir. NCCL'e yama uygulamak, kütüphaneyi yeniden derlemek veya imaja özel bir sürümü önceden yüklemek gerekmez. Aynı reçete halka ayarlarıyla çalışır; imaj güncellendiğinde ek bir yükleme adımı yoktur. Halka ile switch arasındaki performans farkını iki ayrı çıkarım motoruyla ölçtük.

Yukarıdaki topluluk sonuçları projelerin kendi araçları ve ayarlarıyla elde edildiğinden buradaki ölçümlerle bire bir karşılaştırılmamalıdır. Bölüm 8'deki ayarlarla halkada yaptığımız all-reduce kontrolünde (PyTorch, dört NCCL kanalı), 64 MiB–1 GiB aralığında 145–150 Gb/s veri yolu bant genişliği ölçüldü.

---

## Ek B: Tekrarlanabilirlik

| Bileşen | Değer |
|---|---|
| Test sürücüsü, P1–P4 | netinfermon'un bağlantı hızı planını çalıştıran önceki [netinfermon](https://github.com/openzeka/netinfermon) sürümü: istekleri akış modunda gönderir, ilk token'ın ve sonraki her token'ın zamanını kaydeder ve RDMA sayaçlarını aynı saat üzerinden okur |
| Test sürücüsü, kısa prompt'lar | [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) |
| Model 1 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` |
| Motor 1 | vLLM 0.28.1rc1, NCCL 2.30.7; `--tensor-parallel-size 4`, `--max-num-batched-tokens 8192`, `--max-num-seqs 8`, `--max-model-len 300000`, `--block-size 128`, `--gpu-memory-utilization 0.80`; spekülatif kod çözme: DSpark, 5 token |
| Model 2 | `zai-org/GLM-5.3-Flash` (FP8), spekülatif taslak model `incoai/GLM-5.3-Flash-DFlash2` |
| Motor 2 | #36708 numaralı pull request ile SGLang 0.5.22.dev7, PyTorch ile yüklenen NCCL 2.30.7; `--tp-size 4`, `--max-running-requests 8`, `--context-length 262144`, `--kv-cache-dtype fp8_e4m3`, `--mem-fraction-static 0.8`, `--attention-backend triton`; spekülatif kod çözme: `--speculative-algorithm DFLASH`, blok boyutu 8 |
| Halka kurulumu | [eugr/spark-vllm-docker](https://github.com/eugr/spark-vllm-docker) `setup-cluster.sh --topology ring`, commit `e8969e2`; MTU 9000 |
| Halkada NCCL | Bölüm 8.1–8.3 |
| Switch'te NCCL | 1 numaralı portun iki RDMA cihazı; RoCE v2 |
| Plan | Bölüm 4.3’teki P1–P4: bir ısınma ve üç ölçüm turu, sabit soru kümesi ve rastgele sayı tohumu, karıştırılmış dolgu, 1.024 çıktı token’ı. Kısa sorular: benzersiz başlangıç etiketli 68–86 girdi token’ı, 128 çıktı token’ı, 1, 2, 4 ve 8 eşzamanlı istek için onar tur |
| Ön-ek önbelleği | Her model ve topoloji için yeni başlatılmış model; uzun prompt'larda her istek için yeni rastgele sırayla dizilmiş arka plan notları; kısa prompt'larda başta isteğe özgü etiket; ısınma turları sonuçlara katılmaz (Bölüm 4.5) |
| Ön kontrol | Her Spark'ta BF16 matris çarpımı ≥ 80 TFLOPS, swap temiz, yeni model örneği |

---

## Sözlük (Terimler)

- **All-reduce:** Cihazlardaki kısmi değerleri toplayıp toplamı her cihaza dağıtan kolektif işlem.
- **Bant genişliğiyle sınırlı / gecikmeyle sınırlı:** Bir aktarımın süresi bağlantının baytları ne kadar hızlı taşıdığıyla belirleniyorsa bant genişliğiyle sınırlıdır (büyük aktarımlar), sabit gecikmelerle belirleniyorsa gecikmeyle sınırlıdır (küçük aktarımlar).
- **Bootstrap:** NCCL ile çıkarım motorunun başlangıçta Spark'lar arasında bağlantı bilgilerini paylaşması.
- **ConnectX-7:** DGX Spark'a yerleşik NVIDIA ağ adaptörü.
- **Decode:** Cevabı, her seferinde bir ileri yayılımla üreten aşama.
- **Doğrudan bağlantı kablosu (DAC):** İki portu doğrudan birbirine bağlayan, uçları sabit bakır kablo.
- **Uzman paralelliği:** Mixture-of-Experts modelinin uzmanlarını farklı cihazlara yerleştirme. Cihazlar daha sonra all-to-all aktarımlarıyla token alışverişi yapar.
- **GID:** RDMA cihazının RoCE için kullandığı adres girdisi. Her ConnectX-7 cihazında IP adresi başına bir RoCE v2 girdisi bulunur.
- **Ertelenmiş bağlantı:** NCCL'in bir komşuya bağlantıyı ancak o komşuyla ilk veri alışverişi gerektiğinde açması.
- **NCCL:** NVIDIA'nın GPU'lar arası iletişim kütüphanesi; çıkarım motoru all-reduce için bunu kullanır.
- **Prefill:** İlk çıktı token'ından önce prompt'u işleyen aşama.
- **RDMA:** Uzaktan doğrudan bellek erişimi. Ağ adaptörü uygulama belleğini doğrudan okur ve yazar.
- **Halka all-reduce:** Her cihazın kendi verisini parçalara bölüp yalnızca bir sonraki komşusuna gönderdiği all-reduce algoritması. Her cihaz toplamda kendi verisinin 2 × (N − 1) / N katını gönderir.
- **RoCE v2:** RDMA over Converged Ethernet, sürüm 2. RDMA paketlerinin Ethernet üzerinden UDP/IP içinde taşınması.
- **Alt ağa göre yönlendirme:** Her komşuya, kendisiyle aynı alt ağdaki yerel cihaz üzerinden erişilen NCCL modu.
- **Switch'siz halka:** Spark'ların switch kullanmadan kapalı bir halka biçiminde iki komşusuna doğrudan bağlanması.
- **Tensör paralelliği (TP):** Modelin tensör işlemlerini birden fazla cihaza paylaştıran yöntem. Cihazlar her adımdan sonra kısmi sonuçları birleştirir.
- **Ağaç all-reduce:** Kısmi toplamların cihazlardan oluşan bir ağaçta köke doğru ilerlediği ve sonucun aşağıya dağıtıldığı all-reduce algoritması.
- **İlk token'a kadar geçen süre (TTFT):** İsteğin gönderilmesiyle yanıtın ilk token'ının alınması arasında geçen süre.

---

## Kaynaklar

**Donanım ve NVIDIA rehberleri:**

- NVIDIA DGX Spark — <https://www.nvidia.com/en-us/products/workstations/dgx-spark/>
- DGX Spark HPC Developer Kit (SC26 duyurusu) — <https://blogs.nvidia.com/blog/dgx-spark-hpc-developer-kit-sc26/>
- Birden fazla DGX Spark'ı bağlama: genel bakış — <https://build.nvidia.com/spark/connect-multiple-sparks/overview>
- Birden fazla DGX Spark'ı bağlama: kablolama — <https://build.nvidia.com/spark/connect-multiple-sparks/cable-devices>
- DGX Spark için NCCL rehberi — <https://build.nvidia.com/spark/nccl/overview>
- DGX Spark için vLLM cluster rehberi — <https://build.nvidia.com/spark/vllm-cluster/overview>
- MikroTik CRS804 DDQ — <https://mikrotik.com/product/crs804_ddq>

**Modeller ve yazılım:**

- GLM-5.3-Flash — <https://huggingface.co/zai-org/GLM-5.3-Flash>
- vLLM — <https://github.com/vllm-project/vllm>
- SGLang — <https://github.com/sgl-project/sglang>
- NCCL — <https://github.com/NVIDIA/nccl>
- NCCL ortam değişkenleri — <https://docs.nvidia.com/deeplearning/nccl/user-guide/docs/env.html>
- spark-vllm-docker (halka kurulum betiği) — <https://github.com/eugr/spark-vllm-docker>
- sparkrun — <https://github.com/spark-arena/sparkrun>
- perftest (`ib_write_bw`) — <https://github.com/linux-rdma/perftest>
- LLM Benchmark Tool — <https://github.com/openzeka/llm-benchmark>
- netinfermon (RDMA trafiğini kaydeden çıkarım benchmark'ı) — <https://github.com/openzeka/netinfermon>

**Diğer switch'siz kurulumlar:**

- switchless-nccl — <https://github.com/alexellis/switchless-nccl>
- Switch olmadan 4× DGX Spark üzerinde GLM-5.3-Flash — <https://github.com/alexellis/glm-5.3-flash-4x-dgx-spark-switchless>
- SWITCHLESS-NCCL-RING-4-GB10 — <https://github.com/ondigo-winder/SWITCHLESS-NCCL-RING-4-GB10>
- dgx-spark-networking (NVIDIA Geliştirici Forumu) — <https://forums.developer.nvidia.com/t/385049>

**All-reduce algoritmaları:**

- Massively Scale Your Deep Learning Training with NCCL 2.4 (çift ikili ağaçlar) — <https://developer.nvidia.com/blog/massively-scale-deep-learning-training-nccl-2-4/>
- Understanding NCCL Tuning to Accelerate GPU-to-GPU Communication — <https://developer.nvidia.com/blog/understanding-nccl-tuning-to-accelerate-gpu-to-gpu-communication>
- Patarasuk & Yuan, Bandwidth Optimal All-reduce Algorithms for Clusters of Workstations — <https://www.cs.fsu.edu/~xyuan/paper/09jpdc.pdf>

**İlgili çalışmalar:**

- [DGX Spark'lar Üzerinde Tensör Paralel Çıkarım İçin Ağ Bağlantı Hızı (200G ve 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [4 Düğümlü DGX Spark Cluster Kurulumu]({{ '/papers/dgx-spark-4node-cluster-setup/' | relative_url }})
- [DGX Spark HPC Developer Kit Kurulum Rehberi]({{ '/papers/dgx-spark-hpc-developer-kit-setup/' | relative_url }})
- [4× DGX Spark Üzerinde DeepSeek-V4.1-Flash]({{ '/papers/deepseek-v4.1-flash-4spark-deployment/' | relative_url }})

---

{% include company/block.html name="cta_logo" %}

**DGX Spark cluster'ınızı birlikte planlayalım.** Modellerinize ve iş yükünüze uygun, switch'li veya switch'siz bir cluster tasarımı için {% include company/block.html name="contact_cta" %}
