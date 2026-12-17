---
title: "LLM çıkarımı nasıl çalışır? Performansı ölçmek ve tahmin etmek"
parent: White Papers
nav_order: 4
lang: tr
page_id: how-llm-inference-works
date: 2026-12-03
card_tag: "Teknik Rehber"
description: >-
  LLM çıkarımında ilk token süresini ve decode hızını neyin belirlediğini açıklayan bir mühendislik
  rehberi. Mekanizmalar adım adım deneysel bir tahmin modeline dönüşüyor; bu model LLM Çıkarım Benchmark
  Gezgini'nin 128 token'lık ölçümlerini 64K token'a kadar prompt'lara genişletiyor. DGX Spark'ta uzun
  prompt ölçümleri ve kalibrasyonda kullanılmayan modellerle yapılan bir test de yer alıyor.
permalink: /papers/how-llm-inference-works/
last_modified_date: 2026-12-16
toc: true
---

> **Yayın tarihi:** Aralık 2026
> **Bu çalışmanın içeriği:** ilk token süresini (time to first token, TTFT) ve decode hızını (TPS) belirleyen mekanizmalar ve her birinin tahmin modelimizdeki karşılığı; DGX Spark'ta uzun prompt ölçümleri; tahmin modelinin, kalibrasyonunda kullanılmayan modellerde testi. Tahmin modeli, [LLM Çıkarım Benchmark Gezgini]({{ '/llm-inference-benchmarks/' | relative_url }})'ndeki her satırı 128 token'lık ölçümünden alıp tek kullanıcılı 1K–64K token'lık prompt'lara genişletiyor.
> **Bu sürümün kapsamı:** Uzun prompt ölçümü bulunan tek cihaz DGX Spark. Tahminler tek kullanıcı, dolgulu bir referans prompt, 256 token'lık yanıt ve FP8 KV cache için geçerli. DGX B300, RTX PRO 6000 Blackwell ve Jetson AGX Thor tahminleri, bu cihazlar ölçülene kadar senaryo niteliğinde.
> **Not:** Ölçümleri açık kaynaklı [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) ile aldık. Cihazların teknik değerleri üretici belgelerinden alındı. Şekil 1–13 ve çalışma rejimleri gezgini, belirtilen varsayımlara dayanan kuramsal örneklerdir; Şekil 14–19 ölçümleri gösterir.

{% include company/block.html name="prepared_by" %}

{% include updates.html %}

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Yönetici Özeti

[LLM Çıkarım Benchmark Gezgini]({{ '/llm-inference-benchmarks/' | relative_url }}) 150'den fazla yapılandırmayı tek bir kısa iş yüküyle ölçüyor: nominal 128 token'lık prompt'lar ve 128 token'lık yanıtlar; ölçüm tek kullanıcıyla başlıyor ve kullanıcı sayısı her adımda ikiye katlanarak standart taramada 64'e kadar çıkıyor. Üretimde ise 16K token'lık belgeler, 32K token'lık kod tabanları ve 64K token'lık ajan geçmişleri gönderiliyor. Bu durumda bir yapılandırmanın yanıt vermeye başlaması ne kadar sürer, yanıtı ne hızda üretir? Kısa bir benchmark bunların ne kadarını söyleyebilir?

**Kısa yanıt.** Kısa bir benchmark, uzun bağlamdaki standart (spekülasyonsuz) decode hızını tahmin etmek için güçlü bir başlangıç noktasıdır; özellikle benchmark ile dağıtım aynı motor derlemesini kullanıyorsa. İlk token süresini tahmin etmek daha zordur, çünkü uzun prompt'larda prefill, kısa bir prompt'un iyi yansıtamadığı etkin hesaplama hızlarına bağlıdır. Tahmin modeli, TTFT'nin prompt uzunluğuyla nasıl ölçeklendiğini modellerin bir kısmında yakalıyor. Tek bir ek 16K token ölçümü de daha uzun prompt'lardaki doğruluğu belirgin biçimde artırıyor.

**Bunu nereden biliyoruz?** DGX Spark'ta üç adımda ilerledik:

1. **İlk ölçüm grubu:** altı modelin on yapılandırması, 74K token'a kadar prompt'lar. Bu verilerle v1.0 adını verdiğimiz bir tahmin modeli kurduk. Model, her satırın ölçülmüş 128 token sonucunu korur ve daha uzun bir prompt'un getirmesi gereken ek süreyi buna ekler.
2. **İkinci ölçüm grubu:** başka dokuz modelin on yapılandırması. v1.0 bunları, hiçbiriyle kalibre edilmeden tahmin etti.
3. **İki grup birlikte** v1.1'i verdi. Gezgin'de bu sürüm kullanılıyor. İkinci grubun ortaya koyduğu bir sonuç yüzünden v1.0'ın tek bir denklemini değiştirdik.

v1.0'ın dokuz yeni modeldeki sonuçları aşağıda. “×1.2 bandında” demek, ölçüm ile tahmin arasındaki farkın hangi yönde olursa olsun en fazla 1.2 kat olması demektir.

| v1.0'ın kalibrasyonunda kullanılmayan modeller için tahmin | Aynı oturumda ölçülen 128 token satırından | Aylar önce yayımlanan satırdan |
| --- | --- | --- |
| Standart decode hızı | 31 hücrenin 28'i ×1.2 bandında | 31'de 16 |
| Spekülatif decode hızı | 13'te 11 | 13'te 3 |
| TTFT, 1K–64K token | 44'te 5 | 44'te 4 |
| 20K token üzerinde TTFT, tek bir 16K ölçümü eklenince | 14'te 11 (eklenmeden 14'te 0) | — |

- **Standart decode hızı, koşulları eşleşen kısa bir benchmark'tan uzun bağlama aktarılabiliyor.** Tahminin büyük kısmı ölçülen satırdan geliyor, bu yüzden satırın yaşı da önemli: bugünkü motor derlemeleriyle bir model yayımlanan satırından %31 daha hızlı, bir başkası 1.7 kat daha yavaş decode etti.
- **TTFT, decode hızı kadar öngörülebilir değil.** Tahmin modeli dokuz modelin beşinde TTFT'nin prompt uzunluğuyla yaklaşık olarak nasıl ölçeklendiğini yakaladı. Ancak modellerin etkin prefill performansı birbirinden farklı olduğu için mutlak değerlerin doğruluğu sınırlı kaldı: tahmin sekiz modelde çoğunlukla fazla uzun (en çok beş kat), bir modelde fazla kısa (en çok 2.4 kat) çıktı. Prompt token'ı başına sabit bir süre eklemek de benzer bir doğruluk verdi.
- **Denediğimiz en iyi iyileştirme tek bir 16K token ölçümü.** Daha uzun prompt'lardaki medyan tahmin hatasını ×2.27'den ×1.10'a indirdi.
- **Spekülatif Kod Çözme (speculative decoding) metne bağlı.** Diğer modellerden elde edilen ortak bir düzeltme, dolgulu prompt'larda işe yaradı. Kalibrasyon dışında bırakılan bir modelin belge ve kod prompt'larında ise aynı türden, diğer modellerin belge ve kodlarından elde edilen ortak bir düzeltme, hiç düzeltme yapmamaktan daha kötü sonuç verdi.

**v1.1'de ne değişti?** v1.0, uzmanlar karması (mixture-of-experts, MoE) modellerinin prefill hızını ağırlık formatının donanımdaki tepe değeriyle ölçekliyordu. Böylece DGX Spark'ta FP4 bir modele, BF16 bir modelin dört katı hesaplama gücü tanınmış oluyordu. Test ettiğimiz yapılandırmalarda bu yaklaşım güvenilir çıkmadı. v1.1 bunun yerine bütün formatlar için tek bir etkin hız kullanıyor. Her model sırayla kalibrasyon dışında bırakıldığında, MoE TTFT tahminlerinden ×1.2 bandına girenlerin payı bu değişiklikle %23'ten %50'ye çıkıyor. Yoğun modellerde pay %16.

**Ölçümler DGX Spark hakkında ne gösteriyor?** (ilk ölçüm grubu, 1–7 Aralık 2026)

- TTFT, 4K token'dan itibaren prompt uzunluğuyla kabaca orantılı büyüdü.
- Standart decode neredeyse hiç yavaşlamadı: 32K token'da token başına süre, 1K'dakinden en fazla %16 yüksekti.
- Spekülatif Kod Çözme 1K token'da yoğun bir modeli 3.08 kat hızlandırdı, bir MoE modelini ise standart hızının 0.85 katına düşürdü.
- İki Spark'tan dörde çıkmak 64K token'da TTFT'yi 2.05 kat, decode'u yalnızca 1.55–1.66 kat hızlandırdı.

**Bu sonuçlarla ne yapmalı?** Standart decode tahminlerini, satırın motor derlemesinin sizin çalıştıracağınız derleme olduğunu kontrol ettikten sonra hata aralıklarıyla birlikte kullanın. Spekülatif tahminleri daha kaba birer gösterge olarak görün. TTFT tahminini, gecikmenin büyüklüğü ve prompt'la nasıl arttığı konusunda yaklaşık bir yol gösterici olarak alın, hata aralığıyla birlikte okuyun. Bir dağıtımı buna göre boyutlandırmadan önce 16K token'lık tek bir prompt ölçün. Tahmin modeli tek kullanıcı içindir: uzun prompt'larda eşzamanlılığı tahmin etmez, Gezgin'in kapasite sütunları da ayrı bir boyutlandırma hesabıdır.

**Nereden okumalı?** Kısım I mekanizmaları açıklıyor ve tahmin modelini bunlardan, her seferinde bir terim ekleyerek kuruyor. Kısım II ölçümleri ve testleri aktarıyor. Kısım III bulguları uygulamaya döküyor. Yalnızca sonuçlarla ilgileniyorsanız [Bölüm 10](#second-batch-test)'dan, yalnızca yöntemle ilgileniyorsanız [Bölüm 7](#estimator)'den başlayabilirsiniz.

---

## 1. Soru ve kapsam {#introduction}

Gezgin'deki her satır aynı protokolle ölçüldü: nominal 128 token'lık prompt'lar, 128 token'lık yanıtlar; tek kullanıcıdan başlayıp her adımda ikiye katlanan, standart taramada 64'e kadar çıkan eşzamanlı kullanıcı sayıları. Bu protokolü kısa ve tekrarlanabilir olduğu için seçtik; model, cihaz, ağırlık formatı, motor, paralellik ve Spekülatif Kod Çözme bileşimlerinin hepsinde çalıştırılabiliyor. Uzun prompt'ları tahmin etmek için seçilmedi.

Her yapılandırmayı bütün prompt uzunluklarında ölçmek pratikte mümkün değil. Yine de her satırda yapılandırmanın gerçek başlangıç süresi ve token başına gerçek süresi zaten var; motorun, kernel'lerin, kuantizasyonun ve paralel yerleşimin etkileri de bunların içinde. Bu çalışmada bu iki sayının nereye kadar yettiğini araştırıyoruz: 128 token'lık bir benchmark 16K token'lık bir sözleşme veya 64K token'lık bir ajan geçmişi hakkında ne söyler, ne söyleyemez ve en ucuz ek ölçüm hangisi olurdu?

### 1.1. Üç ürün {#three-products}

| Ürün | Ne işe yarar? | Neye dayanır? |
| --- | --- | --- |
| Gezgin'deki ölçümler | Bir yapılandırmanın tek kullanıcıdan başlayarak artan kullanıcı sayılarında kısa prompt'lara ne hızda yanıt verdiğini görmek | Ölçüm |
| Uzun prompt tahmin modeli (Bölüm 7) | Ölçülmüş bir satırın 1K–64K token'lık prompt'larda tek kullanıcı TTFT'sini ve decode hızını tahmin etmek | Satırın kendi ölçümü, model geometrisi, teknik belgeler ve DGX Spark'ta kalibre edilen verimlilikler; yeni modellerde test edildi (Bölüm 10) |
| Çalışma rejimleri gezgini (Bölüm 12.3) | Cihaz, model, kullanıcı sayısı ve bağlam değiştikçe hangi maliyetin baskın olduğunu görmek | Teknik belgeler, yuvarlanmış örnek model mimarileri ve belirtilen varsayımlar; kuramsal |

Son ikisi farklı hesaplardır. Tahmin modeli ölçülmüş bir satırdan yola çıkar. Çalışma rejimleri gezgini ise örnek bir mimariden başlar; elinde dayanacağı ölçülmüş bir satır yoktur.

### 1.2. Bu sürümün kapsamı {#scope}

- **Cihaz.** DGX Spark kalibre ve test edildi. B300, RTX PRO 6000 ve Thor tahminleri, bu cihazların kendi 128 token satırlarını ve teknik belgelerindeki değerleri DGX Spark'tan aktarılan verimliliklerle birleştiriyor.
- **İş yükü.** Tek kullanıcı, benchmark'ın kendi sorularından oluşan dolgulu bir prompt, 256 token'lık yanıt ve FP8 KV cache. Teknik belgeler ve kod yalnızca bunlarla ölçülmüş yapılandırmalarda yer alıyor.
- **Modeller.** Dördü yoğun olmak üzere 15 modelin 20 yapılandırması: ilk ölçüm grubunda altı modelin on yapılandırması, ikincisinde başka dokuz modelin on yapılandırması.
- **Kapsam dışı.** Çok kullanıcılı uzun prompt'lar ve uzun bağlamda kapasite.

### 1.3. Kanıtlar nasıl okunmalı? {#evidence-status}

Çalışmadaki her büyüklük beş türden birine girer. Önemli olduğu her yerde hangisi olduğunu belirtiyoruz:

- **Ölçülen:** belirtilen koşullarda gözlenen bir süre veya sayaç değeri.
- **Hesaplanan:** ölçümler, model dosyaları veya teknik belgeler üzerinde yapılan aritmetik.
- **Kalibre edilen:** DGX Spark ölçümlerine göre ayarlanan etkin bir katsayı. İçinde kalibre edildiği modele aittir; profil çıkarma aracıyla okunmuş bir donanım kullanımı değildir.
- **Varsayılan:** kalibrasyona dayanmayan bir girdi veya basitleştirme.
- **Tahmin edilen:** tahmin modelinin veya çalışma rejimleri gezgininin çıktısı.

Puanlar üç tür kontrolden geliyor. **Dışarıda bırakma (leave-one-out)** puanında bir model, kendisiyle yapılmış bütün ölçümlerle birlikte kalibrasyondan çıkarılır; tahmin modeli kalan modellerle yeniden kalibre edilir ve çıkarılan model tahmin edilir. **Uzunluk testi** aynı şeyi uzun prompt'larla yapar. **İkinci grup** puanında ise v1.0, verisinde hiç bulunmayan modellere uygulanır.

### 1.4. Başlıca bulgular {#at-a-glance}

| Bulgu | Kanıt | Bölüm |
| --- | --- | --- |
| **v1.0'ın kalibrasyonunda kullanılmayan dokuz modelde, aynı oturumda ölçülen referansla:** ×1.2 bandında kalan hücreler standart decode'da 31'de 28, spekülatif decode'da 13'te 11, TTFT'de 44'te 5 | ikinci grup, v1.0 | 10.2 |
| **Yayımlanan satırlardan yola çıkınca:** sırasıyla 31'de 16, 13'te 3, 44'te 4 | ikinci grup, v1.0 | 10.2 |
| Yapılandırma başına ölçülmüş tek bir 16K token TTFT'siyle daha uzun 14 hücrenin 11'i ×1.2 bandında; bu ölçüm olmadan hiçbiri | ikinci grup, v1.0 | 10.6 |
| Prompt token'ı başına sabit bir süre eklemek, TTFT'de tahmin modeline yakın bir doğruluk veriyor (×1.2 bandındaki pay %14 ve %11) | ikinci grup, v1.0 | 10.5 |
| MoE prefill hızını ağırlık formatının tepe değeriyle ölçeklemek, test edilen yapılandırmalarda güvenilir bir yaklaşım olmadı; tek bir etkin hız, ×1.2 bandındaki MoE TTFT tahminlerinin payını %23'ten %50'ye çıkarıyor | dışarıda bırakma, iki grup birlikte | 11.2 |
| Kalibrasyonunun dışında bırakılan modellerde v1.1: ×1.2 bandındaki pay standart decode'da %100, spekülatif decode'da %78, TTFT'de MoE modelleri için %50, yoğun modeller için %16 | dışarıda bırakma, iki grup birlikte | 11.3 |
| TTFT, 4K token'dan itibaren prompt uzunluğuyla kabaca orantılı büyüyor; 128 token TTFT'si 4K TTFT'sinin %9–29'u, 64K TTFT'sinin %0.4–1.8'i | ölçüm, 8 yapılandırma, 6'sı 64K'da | 9.1 |
| Standart decode'da 32K token'daki token başına süre 1K'dakinden en fazla %16 yüksek; iki modelde fark yaklaşık %1 içinde | ölçüm, 9 yapılandırma | 9.2 |
| 1K'da spekülatif hızlanma 3.08× (yoğun) ile 0.85× (MoE, iki Spark) arasında değişiyor | ölçüm, 5 yapılandırma | 9.3 |
| İki Spark'tan dörde çıkıldığında 64K token TTFT'si 2.05×, decode 1.55–1.66× hızlanıyor | ölçüm, tek model | 9.4 |
| Belge ve kodda ortak spekülatif düzeltme: %8'i ×1.2 bandında; hiç düzeltme yapılmadığında %27'si | dışarıda bırakma, ilk grup | 9.7 |

### 1.5. Çalışmanın düzeni

**Kısım I (Bölüm 2–7)** mekanizmalardan bir modele gidiyor. Her bölümde bir mekanizmayı açıklıyor, benchmark'ın onun hakkında ne gösterdiğine bakıyor ve **Tahmin modelinde** başlıklı yeşil kutuda onu hangi terimin temsil ettiğini, o terimin neyi dışarıda bıraktığını söylüyoruz. Bölüm 6, tahmin modelinin kapsamadığı bellek ve eşzamanlılık konularını ele alıyor. Bölüm 7 terimleri bir araya getiriyor.

**Kısım II (Bölüm 8–11)** kanıtları veriyor: ölçümler nasıl yapıldı, ne gösteriyor, ilk sürüm kendi verisinde ve yeni modellerde kaç puan aldı, iki ölçüm grubu birlikte kalibre edilince ne değişti.

**Kısım III (Bölüm 12–14)** bulguları uyguluyor: bir dağıtımı adım adım değerlendirme yöntemi, her cihazın arkasındaki kanıt ve sonuç.

**Eklerde** başlıca model ailelerinin önbellek boyutları (A), ilk grubun uzun prompt ölçümleri (B), puanlanan bütün noktalar (C), katman katman denklemler (D), tasarım seçimlerinin kaydı (E), tahminlerin Gezgin'de nasıl göründüğü (F) ve terimler sözlüğü (G) var.

---

## Kısım I — Mekanizmalardan performans modeline {#part-mechanisms}

---

## 2. Ölçüm ve referans {#two-numbers}

> **Mekanizma.** Bir istek iki aşamadan geçer. **Prefill**, prompt'un tamamını işler ve normalde ilk çıktı token'ını üretir. **Decode** kalan token'ları adım adım üretir. TTFT kuyrukta beklemeyi, isteğin işlenmesini ve ilk token dahil prefill'i kapsar. n token'lık bir yanıtta token'lar arası ortalama gecikme ITL = (son token zamanı − ilk token zamanı) ÷ (n − 1), yanıtın tamamı TTFT + (n − 1) × ITL, decode hızı ise TPS = 1 ÷ ITL olur. Spekülatif Kod Çözme'de bir adım birden fazla token üretebilir; o zaman adım ile token aynı şey değildir. Aşamaların ayrımında [Sarathi-Serve, OSDI 2024](https://www.usenix.org/conference/osdi24/presentation/agrawal) çalışmasını izliyoruz.

<p><img src="{{ '/papers/how-llm-inference-works/images/request-timeline.svg' | relative_url }}" alt="Kısa ve uzun iki isteğin zaman çizelgesi: önce kuyrukta bekleme, ardından uzunluğu prompt'la artan ve TTFT'yi belirleyen prefill bloğu, sonra her biri tek token üreten eşit decode adımları; uzun prompt'ta adımlar biraz daha geniş" width="860"/></p>
<sub><i>Şekil 1: Kısa ve uzun prompt ile tek bir istek. Temsili gösterim.</i></sub>

### 2.1. Gezgin'deki TPS neyi ifade eder?

Gezgin'de **TPS, decode hızıdır**: yanıt başladıktan sonra ne hızda aktığını gösterir, TTFT buna dahil değildir. Tek kullanıcıda 72.8 tok/s gösteren satırda (DGX B300 üzerinde MiniMax-M2.5) ölçülen ITL 13.74 ms'dir ve 1 ÷ 0.01374 s = 72.8 eder. Değerler bir hücredeki isteklerin ortalamasından hesaplanır: TTFT, isteklerin TTFT ortalaması; TPS ise 1 ÷ isteklerin ITL ortalamasıdır.

Başka kaynaklarda iki farklı hız yayımlanır ve yalnızca ilki Gezgin'le karşılaştırılabilir:

- **Yalnızca decode:** vLLM'in 1/TPOT (time per output token) değeri, AIPerf'in “output token throughput per user” ve InferenceX'in “interactivity” metrikleri.
- **TTFT dahil, uçtan uca:** AIPerf'in “E2E output token throughput”, InferenceX'in “E2E normalised interactivity” ve [Artificial Analysis API'sinin “output speed”](https://artificialanalysis.ai/methodology#definitions) metrikleri.

### 2.2. 128/128 satırı neyi ölçer?

LLM Benchmark Tool **kapalı çevrimle (closed loop)** çalışır: C kullanıcının her biri, önceki isteği biter bitmez yenisini gönderir. Araç kullanıcı sayısını birden başlayarak ikiye katlar; standart tarama 64'e kadar çıkar (bazı satırlar daha erken durur, birkaçı 256'ya kadar devam eder). Her düzeyde farklı konularda kısa prompt'larla on tur çalıştırır; Gezgin ortalamaları gösterir. Sonraki bölümler için üç özellik önemli:

- **128 token nominal bir değerdir.** Protokolü DGX Spark'ta tekrarladığımızda motor ilk grupta 61–74, araç sürümü her prompt'a benzersiz bir etiket ekleyen ikinci grupta 86–140 prompt token'ı saydı (Bölüm 8.5 ve 8.6).
- **İstekler birlikte başlar.** Her düzey kullanıcılarını aynı anda başlatır; her kullanıcı da bir önceki isteği biter bitmez sonrakini gönderir. Birlikte gönderilen eşit uzunluktaki istekler prefill ve decode aşamalarını genellikle birlikte yürütür. Gerçek trafikte böyle olmaz.
- **Bazı prompt'lar ön-ek önbelleğine (prefix cache) denk gelir.** Aracın ısınma prompt'ları ölçülen kümenin bir parçası olduğu için tek kullanıcılı prompt'ların bir kısmı kısmen önbellekten karşılanır. Bunun ne kadar olduğu motora ve ayarlarına bağlıdır.

Demek ki bir satır, yapılandırmanın tek bir kısa uzunluktaki gerçek çalışma noktasını verir. Sürenin hangi maliyetlere gittiğini veya her maliyetin uzunluk, içerik ya da yükle nasıl değiştiğini söyleyemez. `time(N) = a + b × N + c × N²` gibi basit bir modelde bile N = 128'deki tek değer a, b ve c'yi ayırmaya yetmez: birçok bileşim bu değeri tutturur, 64K'da ise birbirinden uzaklaşır.

### 2.3. Yanıt uzunluğu ve orta nokta

Daha uzun bir yanıt TTFT'yi değil, decode'u değiştirir. Üretilen her token bağlama eklenir, dolayısıyla sonraki token'lar ilklerden biraz daha büyük bir önbellek okur. Önbelleği okumanın maliyeti boyutuyla doğrusal arttığından, yanıt boyunca ortalama maliyet tam ortadaki maliyete eşittir. 16,384 token'lık bir prompt ve 256 token'lık bir yanıtla bağlam 16,384'ten 16,640 token'a çıkar; 16,512 token'da hesaplanan tek bir adım hepsini temsil eder. Aynı kuralla 128/128 satırının bağlamı 128 + 64 = 192 token'dır.

256 token'lık yanıt bütün tahminlerin ortak varsayımıdır ve ölçülen uzun prompt hücreleriyle aynı olsun diye seçilmiştir. Tahminler, binlerce token üretilirken hızın nasıl seyrettiği hakkında bir şey söylemez.

### 2.4. Referans ilkesi {#anchor}

> **Tahmin modelinde.** Her tahmin, satırın **ölçülmüş** 128 token değerinden, yani **referans ölçümden (anchor)** başlar. Üzerine yalnızca modellenen bir maliyetin 128 token ile hedef uzunluk arasında yarattığı **değişimi** ekler:
>
> `TTFT(N) = TTFT_128 + [ prefill_time(N) − prefill_time(128) ]`
>
> `ITL(N)  = ITL_128 + [ cache_read_time(N + 128) − cache_read_time(192) ]`
>
> İki uzunluk arasında sabit kalan her şey fark alınırken birbirini götürür ve ölçüldüğü gibi korunur: motorun ek yükü, kernel başlatmaları, zamanlama, kısa prompt'taki ağırlık okuması, her adımın ağ maliyeti.
{: .oz-est }

<p><img src="{{ '/papers/how-llm-inference-works/images/anchor-estimate.svg' | relative_url }}" alt="Logaritmik eksenlerde prompt uzunluğuna göre TTFT: üretici verileri ve kalibre edilen verimliliklerle hesaplanan salt fiziksel eğri, ölçülen 128 token referansının altından başlar; tahmin referanstan başlar ve fiziğin öngördüğü değişimi ekler, böylece sabit maliyetler ölçüldüğü gibi korunur ve eğriler uzun prompt'larda birbirine yaklaşır; tahminin çevresindeki gölgeli alan hata aralığıdır" width="820"/></p>
<sub><i>Şekil 2: Tahmin, ölçülmüş referansı korur ve üzerine modellenmiş bir değişim ekler. 128 token'daki uyum yöntemin yapısından gelir. Temsili gösterim.</i></sub>

Bu ilkenin bir bedeli var ve çalışma boyunca karşımıza çıkacak:

- **Modelde olmayan, tahminde de yoktur.** Uzunlukla büyüyen ama modelde terimi bulunmayan bir maliyet, fark alınırken götürülemez.
- **Referans kendi koşullarını da getirir.** Motor derlemesi, çalıştırma ayarları ve önbellek isabetleri, ondan yapılan her tahmine geçer. Kalibrasyon dışındaki modellerde 31 standart decode tahmininin 28'i, aynı oturumda ölçülen referansla ×1.2 bandındaydı; yayımlanan satırla 31'de 16'ydı (Bölüm 10.2).
- **Referansın ağırlığı iki metrikte farklıdır.** 64K token'da referans TTFT'nin %0.4–1.8'i kadardır, yani tahminin neredeyse tamamı modellenen artıştır. Standart decode'da ise tahminin neredeyse tamamı referanstan gelir. Aynı yöntemin birinde diğerinden daha isabetli olmasının nedeni budur.

Kısım I'in geri kalanı, köşeli parantezlerin içindeki bu iki farkı ayrıntılı olarak ele alıyor: Bölüm 4 prefill artışını, Bölüm 5 decode artışını.

---

## 3. Bayt mı, işlem mi? Roofline modeli {#roofline}

> **Mekanizma.** [Roofline modeli (Williams, Waterman ve Patterson, 2009)](https://doi.org/10.1145/1498765.1498785), bir işlemin ne kadar hızlı çalışabileceğini iki tavandan alçak olanıyla sınırlar: cihazın yapabildiği aritmetik ve belleğinin sağlayabildiği bayt.
>
> `reachable FLOP/s = min( peak FLOP/s , FLOPs per byte × memory bandwidth )`
>
> İki tavan **sırt noktasında (ridge)**, yani tepe FLOP/s ÷ bant genişliği değerinde buluşur. Bayt başına az FLOP yapan bir işlem sırt noktasının altında kalır ve belleği bekler; çok FLOP yapan ise üstünde kalır ve aritmetiği bekler. Bu sınır bir tavandır, tahmin değildir: başlatma ek yükü, kernel'ler ve iletişim bir işlemi tavanın epey altında tutabilir. [Pope ve arkadaşları](https://arxiv.org/abs/2211.05102) ile [Yuan ve arkadaşları](https://arxiv.org/abs/2402.16363) bu yaklaşımı LLM çıkarımına uygular.

<p><img src="{{ '/papers/how-llm-inference-works/images/roofline-ridge.svg' | relative_url }}" alt="Logaritmik eksenlerde roofline eğrisi: ulaşılan FLOP/s, aritmetik yoğunlukla birlikte bant genişliği doğrusunu izleyerek sırt noktasına kadar yükselir, sonra tepe hesaplama hızında düzleşir. 1, 8 ve 64 kullanıcıda decode eğimli bölgede, binlerce token'lık bir prefill parçası düz bölgededir. Bant genişliği aynı, hesaplama gücü iki kat olan ikinci bir cihazın sırt noktası iki kat sağdadır" width="820"/></p>
<sub><i>Şekil 3: Roofline eğrisi. Temsili gösterim.</i></sub>

### 3.1. Teknik belgelerine göre dört cihaz {#devices-datasheet}

| | DGX B300 (GPU başına) | RTX PRO 6000 Blackwell | DGX Spark (GB10) | Jetson AGX Thor (T5000) |
| --- | --- | --- | --- | --- |
| Bellek | 288 GB HBM3e | 96 GB GDDR7 | 128 GB birleşik LPDDR5X | 128 GB birleşik LPDDR5X |
| Bant genişliği | 8 TB/s | 1.79 TB/s | 273 GB/s | 273 GB/s |
| Yoğun hesaplama gücü, BF16 / FP8 / FP4 | 2.25 / 4.5 / 13.5 PFLOPS | 0.5 / 1.0 / 2.0 PFLOPS | 0.125 / 0.25 / 0.5 PFLOPS | 0.26 / 0.52 / 1.04 PFLOPS |
| Sırt noktası, FP8 (bayt başına FLOP) | ~560 | ~560 | ~920 | ~1,900 |
| Belleğin tamamını bir kez okuma süresi | 36 ms | 54 ms | 469 ms | 469 ms |
| Cihazlar arası bağlantı | NVLink 5, yön başına 900 GB/s | PCIe Gen5 x16, ~64 GB/s | ConnectX-7, 200 Gb/s | — |

**Kaynaklar ve dönüşümler.**

- **DGX B300.** [Teknik belge](https://dam-cdn.nvd.orangelogic.com/AssetLink/625w0j7hnw6f07ui7fo63211mti2v08o.pdf) sekiz GPU için 108 PFLOPS yoğun FP4 verir. GPU başına bellek ve bant genişliğini NVIDIA'nın [kullanıcı kılavuzundan](https://docs.nvidia.com/dgx/dgxb300-user-guide/introduction-to-dgxb300.html) ve [HGX referans mimarisinden](https://docs.nvidia.com/reference-architectures/hgx-ai-factory/components) aldık; ürünün teknik belgesindeki 2.1 TB'lık toplam, bu kaynaklardaki 2.3 TB'tan düşüktür.
- **DGX Spark.** NVIDIA, seyreklik (sparsity) ile FP4'te 1 PFLOP [bildiriyor](https://docs.nvidia.com/dgx/dgx-spark/hardware.html). Yoğun değer bunun yarısıdır ve her daha geniş formatta yeniden yarıya iner. Açık kaynaklı bir mikrobenchmark [seyrek değerin tamamına ulaştı](https://forums.developer.nvidia.com/t/gb10-really-does-hit-1-pflop-nvfp4-2-4-sparse-measured-with-an-open-source-tool-to-reproduce-it/373618).
- **RTX PRO 6000 ve Jetson Thor.** NVIDIA'nın [RTX PRO 6000](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000/) ve [Jetson Thor](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-thor/) sayfaları; Thor için T5000 modülünün FP4'teki yoğun 1,035 TFLOPS değeri.

İlan edilen seyrek FP4 değerinden türettiğimiz format tepe değerleri modelin girdileridir; her format ayrıca ölçülmüş değildir.

**İki cihazı tek bir oran anlatmaz.** Aşağıdaki oranları yuvarlanmış teknik belge değerlerinden hesapladık; hiçbiri uygulamada ölçülmüş bir hızlanma değildir:

| Karşılaştırma | Oran | Ne anlama gelir? |
| --- | --- | --- |
| B300 / Spark bant genişliği | 29.3× | Bant genişliğiyle sınırlı aynı trafikteki üstünlük; sabit maliyetler bunu azaltır |
| RTX PRO 6000 / Spark bant genişliği | 6.6× | İş yükü 96 GB'a sığıyorsa daha hızlı okuma |
| Thor / Spark hesaplama gücü, aynı format | yaklaşık 2.1×, bant genişliği 1× | Prefill hızlanabilir, decode hızlanmayabilir |
| B300 / RTX PRO 6000 hesaplama gücü | BF16 ve FP8'de 4.5×, FP4'te 6.75× | Oran sayı formatına göre değişir |
| B300 / Spark bellek kapasitesi | 2.25× | Sığan veri miktarındaki fark, okuma hızındaki farktan çok daha küçüktür |
| B300 NVLink / Spark Ethernet, tek yön | 36× (900 / 25 GB/s) | Kolektif iletişimin gecikmesi ve topoloji yine de önemlidir |

### 3.2. Decode sırt noktasının altında kalır

Decode, her kullanıcının tek bir yeni token'ını kullandığı bütün ağırlıklarla çarpar. FP8 ağırlıklarda her bayt kullanıcı başına 2 FLOP'a karşılık gelir; yoğun bir katmanın yoğunluğu bu yüzden bayt başına yaklaşık **2 × kullanıcı sayısı** FLOP'tur. B300'ün FP8 sırt noktasına ulaşmak için tek adımda yaklaşık 280, Spark'ınkine ulaşmak için yaklaşık 460 kullanıcı gerekir. Yani küçük batch'lerde decode belleği bekler.

Sırt noktasının altında olmak her zaman bant genişliğiyle sınırlı olmak demek değildir. İki B300 GPU'sunda tek kullanıcıyla çalışan MiniMax-M2.5, teknik belgedeki bant genişliğinde etkin ağırlıklarını yaklaşık 0.7 ms'de okurdu; adımın kendisi ise 13.7 ms sürer. Geri kalanı ek yük, kernel'ler ve iki GPU arasındaki 124 veri alışverişidir (Bölüm 4.7 ve 5.4).

### 3.3. Prefill sırt noktasını aşar

Prefill her ağırlıktan koca bir token parçasını geçirir; yoğunluğu yaklaşık 2 × parçadaki token sayısı ÷ ağırlık başına bayttır. Yoğun katmanlarda yaklaşık iki bin token'lık bir parça, Bölüm 3.1'deki her cihazda sırt noktasını aşmıştır ve aritmetiği bekler. Bir uzman katmanında ise her uzman yalnızca kendisine yönlendirilen token'ları görür, bu yüzden geçiş çok daha geç olur (Bölüm 4.4).

İki metriğin bu kadar farklı davranmasının yapısal nedeni bu. DGX Spark'taki bir yapılandırmanın 128 token satırı çoğunlukla bellek okumalarını ve sabit maliyetleri ölçer. Decode her uzunlukta zaten bu maliyetlerden oluşur; uzun bir prefill ise başka maliyetlerden.

### 3.4. Tavanlardan etkin hızlara {#software-maturity}

> **Tahmin modelinde.** Her tavan, teknik belgedeki değerin e ile gösterdiğimiz bir **etkin payla** çarpımıdır:
>
> `rate of matrix multiplies = TP × peak(weight format) × e_dense     (dense models)`
>
> `rate of matrix multiplies = TP × peak(BF16) × e_moe               (MoE models, any format)`
>
> `rate of attention = TP × peak(BF16) × e_attn`
>
> `rate of cache reads = bandwidth × e_kv`
>
> İlk iki satır sırasıyla yoğun modellerde ve (formatı ne olursa olsun) MoE modellerinde matris çarpımlarının, diğer ikisi attention'ın ve önbellek okumalarının hızını verir. TP, modelin bölündüğü cihaz sayısı (Bölüm 4.7), peak(format) ise o sayı formatında teknik belgenin verdiği FLOP/s değeridir. e_dense iki değer alır: FP4 ağırlıklar için e_dense4, diğer bütün formatlar için e_dense8. Payları DGX Spark'ta kalibre ediyor, diğer cihazlarda olduğu gibi kullanıyoruz. Yoğun INT4 ve AWQ ağırlıkları BF16 tepe değeriyle hesaplıyoruz, çünkü bunların kernel'leri 16 bit çarpar. MoE modellerinde ise her formatta bu değeri kullanıyoruz, çünkü ölçümlerimizde formatın tepe değeri etkin hızı öngörmedi (Bölüm 11.2).
{: .oz-est }

e_dense gibi bir pay yalnızca donanımın özelliği değildir; yazılımı, kernel'leri, modelin boyutlarını ve hesabın nasıl yapıldığını birlikte yansıtır. Özel bir motorda daha hızlı, genel amaçlı bir motorda daha yavaş bir sonuç almak, donanım yeteneğini yazılım olgunluğundan tek başına ayırmaz. Örneğin NVIDIA'nın [TensorRT Edge-LLM sonuçları](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html) bileşen düzeyinde prefill süreleri verir; bunlar istek sunarken ölçülen TTFT değildir.

Motoru henüz olgunlaşmamış bir cihazın değerini düşürmek yerine bütün cihazlarda teknik belge değerlerini koruyoruz. Dolayısıyla bir Thor veya B300 tahmini, bu donanımın DGX Spark derlemelerinin ulaştığı verimlilikle çalıştığı durumu anlatır. Bu verimliliğe ulaşılıp ulaşılamayacağını ancak ölçüm gösterebilir; bu tahminlerin senaryo sayılması bundandır.

---
## 4. Prefill: daha uzun bir prompt TTFT'ye ne ekler? {#prefill}

Prefill, ilk token çıkmadan önce prompt'un tamamını modelden geçirir. Bu bölümde maliyetlerini tek tek ele alıyor, her biri için tahmin modelinin kullandığı terimi veriyor ve sonunda hepsini topluyoruz.

### 4.1. Üç referans bölgesi

> **Mekanizma.** Tam attention kullanan bir modelde TTFT, prompt uzadıkça üç bölgeden geçer. Her bölgede başka bir iş türü baskındır:
>
> 1. **Yatay:** sabit ek yük ve ağırlıkların bir kez okunması. Tek token için de birkaç yüz token için de maliyet aynıdır.
> 2. **Doğrusal:** matris çarpımları, prompt token'ı başına `2 × active_params` FLOP. Prompt iki katına çıkınca bu terim de iki katına çıkar.
> 3. **Karesel:** tam attention, `2 × attn_width × N²` FLOP. Burada attn_width = attention katmanı sayısı × sorgu başlığı sayısı × başlık genişliği. Prompt iki katına çıkınca bu terim dört katına çıkar.
>
> Kayan pencereli, doğrusal ve seyrek attention üçüncü bölgenin büyük kısmını ortadan kaldırır.

<p><img src="{{ '/papers/how-llm-inference-works/images/ttft-three-regions.svg' | relative_url }}" alt="Logaritmik eksenlerde prompt uzunluğuna göre TTFT: 128 token TTFT'sinin bulunduğu kısa prompt'larda yatay; projeksiyon süresi yaklaşık 600 token'da bir ağırlık okumasını geçince eğimi 1; tam attention, yaklaşık 24,000 token'da attention süresi projeksiyon süresine eşitlendikten sonra eğim 2'ye doğru kıvrılıyor; pencereli ve seyrek tasarımlar ise pencereleri veya seçimleri dolduktan sonra projeksiyon çizgisine yakın kalıyor" width="820"/></p>
<sub><i>Şekil 4: Prompt uzunluğuna göre TTFT. Temsili gösterim.</i></sub>

**Sayım kuralı.** [Kaplan ve arkadaşları, 2020](https://arxiv.org/abs/2001.08361) ile [Hoffmann ve arkadaşları, 2022](https://arxiv.org/abs/2203.15556) gibi bir çarpma-toplamayı iki FLOP sayıyoruz. **active_params**, bir token'ın çarpıldığı projeksiyon parametreleridir: yoğun modelde hepsi, uzmanlar karması (MoE) modelinde seçilen uzmanlar ile paylaşılan projeksiyonlar. Embedding tablosundan bir satır okumak çarpma değildir, sayılmaz. Attention sayımı sorgu–anahtar ve olasılık–değer çarpımlarını kapsar, softmax'ı ve normalizasyonları dışarıda bırakır. [FlashAttention](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html) attention'ın bellek trafiğini azaltır ama karesel aritmetiğini değiştirmez.

### 4.2. Bölgeler nerede birleşir?

**Yataydan doğrusala.** Aritmetik, ağırlıkları bir kez okuma süresini `bytes_per_weight × peak_flops ÷ (2 × bandwidth)` token'da geçer. Bölüm 3.1'deki teknik belge değerleriyle, yoğun bir modelde:

| | DGX B300 | RTX PRO 6000 | DGX Spark | Jetson Thor |
| --- | --- | --- | --- | --- |
| Hesaplama süresi = ağırlıkları bir kez okuma süresi (FP8'den FP4'e) | 280–475 token | 280–315 | 460–515 | 950–1,070 |

Bir FP8 ağırlık bir bayt tutar. NVFP4 ağırlık 0.5625 bayttır (dört bit, artı 16 değer başına bir 8 bitlik ölçek), MXFP4 ise 0.53125 bayt (32 değer başına bir ölçek). Yaklaşık bin token'dan uzun yoğun bir prompt her cihazda bu noktayı geçmiştir. Uzmanlar karması (MoE) modellerinin uzman katmanlarında geçiş yaklaşık n_experts ÷ experts_per_token kat daha geç gelir, çünkü her uzman prompt'un yalnızca experts_per_token ÷ n_experts kadarını görür (Bölüm 4.4). 256 uzman, token başına 8 seçim ve FP8 ağırlıklarla bu 32 kat demektir: yalnızca uzman katmanları için, tek bir parçada B300'de yaklaşık 9K, Spark'ta 15K token. Tahminlerdeki 8,192 token'lık parçalarla bir Spark'ın uzman katmanları bu noktaya ulaşmaz.

**Doğrusaldan karesele.** FLOP sayısına bakılırsa attention, matris çarpımlarını yaklaşık `active_params ÷ attn_width` token'da geçer: yoğun bir 70B modelde 100K civarında, 10B etkin parametreli ve geniş tam attention kullanan bir MoE modelinde ise yaklaşık 26K'da. Sürede ise ikinci geçişin yerini, her iş türünün ulaştığı hız belirler. Tahmin modelinin Gezgin'deki sürümünde Spark üzerinde attention yaklaşık 120 TFLOP/s, MoE matris çarpımları ise 30 TFLOP/s hızla çalışıyor. Bu nedenle bir MoE modelinde ikinci geçiş, süre olarak, FLOP sayısının gösterdiğinden yaklaşık dört kat uzun bir prompt'ta gerçekleşir.

### 4.3. 128 token TTFT'sinin içinde ne var?

128 token'lık bir prompt yatay bölgededir; TTFT'si bir prefill hızı değil, başlangıç süresidir. Tablo, ölçülen TTFT'leri checkpoint'i teknik belgedeki bant genişliğinde bir kez okumanın süreceği zamanla yan yana koyuyor:

| Gezgin satırı | Cihaz | Cihaz başına checkpoint | Bir kez okuma | Ölçülen TTFT, 128 token |
| --- | --- | --- | --- | --- |
| gpt-oss-120b MXFP4 | 1× DGX Spark | 65.2 GB | 239 ms | 220 ms |
| Qwen3-Coder-30B NVFP4 | 1× DGX Spark | 18.1 GB | 66 ms | 66 ms |
| Qwen3.6-35B-A3B FP8 | 1× DGX Spark | 37.5 GB | 137 ms | 115 ms |
| DeepSeek-V4-Flash NVFP4, TP2 | 2× DGX Spark | 83.5 GB | 306 ms | 308 ms |
| MiniMax-M2.7 NVFP4, TP2 | 2× DGX Spark | 70.0 GB | 256 ms | 289 ms |
| GLM-5.3-Flash NVFP4, TP2 | 2× DGX Spark | 97.4 GB | 357 ms | 395 ms |
| Qwen3.6-27B FP8 (yoğun) | 1× DGX Spark | 30.9 GB | 113 ms | 271 ms |
| Qwen3.6-35B-A3B BF16 | DGX B300 | 71.9 GB | 9 ms | 54 ms |
| Kimi-K3 MXFP4, TP8 | DGX B300 | 195 GB | 24 ms | 67 ms |

- **Spark'ta MoE: yaklaşık bir checkpoint okuması.** İki süre kabaca %20 içinde uyuşuyor. Yönlendirme eşit olasılıklıysa 128 token neredeyse bütün uzmanlara erişir; ağırlıkların bir kez tamamen okunması bu yüzden akla yatkın bir açıklama. Yine de toplamların tutması bunu kanıtlamaz.
- **Spark'ta yoğun model: okumadan uzun,** çünkü aritmetik de üzerine ekleniyor.
- **B300: okuma, TTFT'nin küçük bir parçası.** Geri kalanı ek yük, iletişim ve hesaplama.
- **Birkaç satır okuma süresinin altında.** Önbellekten karşılanan prompt'lar veya checkpoint'in metin prompt'larında hiç okunmayan parçaları (örneğin görüntü kodlayıcısı) bunu açıklayabilir.

Kalibre edilen modele göre Spark yapılandırmalarımızda aritmetik, 128 token TTFT'sinin yalnızca %10–30'u kadar (Bölüm 9.9). Dolayısıyla bir satırın diğerinden %20 daha hızlı başlaması, uzun bir prompt'u hangisinin daha hızlı işleyeceği hakkında pek bir şey söylemez.

### 4.4. Projeksiyonlar: yoğun katmanlar ve uzmanlar {#moe}

> **Mekanizma.** Yoğun bir katman her prompt token'ını bütün ağırlıklarıyla, tek bir büyük matris çarpımında çarpar. MoE katmanı ise her token'ı uzmanlarından birkaçına gönderir. Uzun bir prompt böylece çok sayıda küçük çarpıma bölünür: her uzmana yaklaşık token sayısı × experts_per_token ÷ n_experts kadar token düşer. Bir adımın hangi uzmanları okuması gerektiğini ise token'larının seçimlerinin **birleşimi** belirler. Yönlendirme eşit olasılıklı ve token'lar arasında bağımsızsa birleşimin beklenen büyüklüğü şudur:
>
> `experts_used(n) = n_experts × (1 − (1 − experts_per_token ÷ n_experts)^n)`
>
> 256 uzman ve token başına 8 seçimle 1 token katmanın %3'üne, 8 token %22'sine, 64 token %87'sine erişir. Binlerce token'lık bir prefill parçası ise neredeyse tamamına erişir.

<p><img src="{{ '/papers/how-llm-inference-works/images/expert-union.svg' | relative_url }}" alt="Üç uzman yerleşiminde, birlikte işlenen konum sayısına göre erişilen uzmanların beklenen payı: tek konumda yüzde birkaçtan birkaç yüz konumda %100'e, logaritmik eksende S biçiminde yükseliyor; token başına 8 seçimli 256 uzmanda 1 konum %3'üne, 8 konum %22'sine, 32 konum %64'üne, 64 konum %87'sine erişiyor; yoğun projeksiyon ağırlıkları her zaman %100" width="820"/></p>
<sub><i>Şekil 5: Eşit olasılıklı yönlendirmede bir adımın eriştiği uzmanların payı. Yukarıdaki formülle hesaplandı.</i></sub>

Sözle anlatırsak: experts_per_token ÷ n_experts, bir token'ın belirli bir uzmanı seçme olasılığıdır. Bunu birden çıkarıp n'inci kuvvetini aldığınızda, n token'dan hiçbirinin o uzmanı seçmeme olasılığını bulursunuz. Formül, bu yönlendirme varsayımları altında birbirinden farklı uzmanları sayar; fiziksel okumaların ölçümü değildir. Dengesiz yönlendirme beklenen birleşimi küçültür, token'lar arasındaki korelasyon da onu ayrıca değiştirir. [MoESD](https://arxiv.org/abs/2505.19645) ve [XShare](https://arxiv.org/abs/2602.07265) iki etkiyi de inceliyor.

> **Tahmin modelinde.** N token'lık bir prompt'un matris çarpımları şu kadar sürer:
>
> `t_proj(N) = 2 × active_params × N ÷ ( TP × peak × e )`
>
> Yoğun modellerde peak, ağırlık formatının tepe değeridir; FP4 için bir pay (Gezgin'deki sürümde 0.179), daha geniş ağırlıklar için başka bir pay (0.517) kullanılır. MoE modellerinde format ne olursa olsun BF16 tepe değerini alırız; pay 0.240'tır, bu da Spark'ta 30 TFLOP/s eder.
>
> **active_params nasıl sayılır?** Modelin yapılandırmasından, katman katman: her katmanın kendi sorgu ve KV başlıkları, anahtar ve değer genişlikleri, yoğun veya uzmanlı MLP'si, paylaşılan uzmanları ve gizil projeksiyonları. Gezgin'in verisindeki 62 modelin 54'ünde bu sayımın toplamı, checkpoint'in bildirdiği parametre sayısıyla %7 içinde uyuşuyor. Kalanların altısında, çarpılmayan, yalnızca içinden satır okunan büyük embedding tabloları var; bir checkpoint her baytta iki FP4 değeri saklıyor, biri de parametre sayısı bildirmiyor.
>
> **Neyi dışarıda bırakır?** Bütün MoE modelleri tek bir payı kullanır. Uzman genişliği, yönlendirme dengesi ve kernel'ler modelden modele değişir; bu farklar artık hatalarda kalır ve TTFT hatasının en büyük kaynağı olduklarını göreceğiz (Bölüm 9.9, 10.4 ve 11.2).
{: .oz-est }

### 4.5. Parçalar ve ağırlık okumaları

> **Mekanizma.** Motorlar uzun prompt'ları bir token bütçesine göre **parçalara (chunk)** böler; böylece aralarda başka kullanıcıların decode adımları çalışabilir ([Sarathi-Serve](https://www.usenix.org/conference/osdi24/presentation/agrawal)). Her parça bütün katmanlardan geçer, yani ağırlıkları yeniden okur. Belleği yavaş bir cihazda bu okuma küçümsenecek gibi değildir: 22 GB'lık bir checkpoint'i okumak, Spark'ın tam bant genişliğinde 80 ms sürer.

Bu okumanın parçanın aritmetiğiyle örtüşüp örtüşmediğini ancak ölçüm gösterir. Roofline'ın ideali tam örtüşmedir: parçanın maliyeti ikisinden uzun olanı kadardır. Öyle olsaydı Spark'ta bir MoE prompt'unun ilk bin token'ı neredeyse hiç ek süre gerektirmezdi, çünkü aritmetiği 128 token referansında zaten bulunan ağırlık okumasının altına sığardı. Oysa ölçülen MoE TTFT'si 128 ile yaklaşık 1K token arasında 0.13–0.36 s arttı. MiMo ve Qwen3.8-Flash-Next'te bu, tam örtüşmenin öngördüğünün iki ila beş katı.

> **Tahmin modelinde.** Her parça, aritmetiğine **ek olarak** ağırlıkların bir kez okunmasını da öder:
>
> `t_sweep(N) = chunks(N) × swept_bytes ÷ ( TP × bandwidth × 0.8 )`
>
> chunks(N), N ÷ parça boyutunun yukarı yuvarlanmış hâlidir. İkisini toplamak roofline'ın kötümser ucudur, ama ölçümlere uzun olanı almaktan daha iyi uydu (Bölüm 9.9). B300'de iki yol neredeyse aynı sonucu verir, çünkü cihaz ağırlıkları milisaniyeler içinde okur. Gezgin'deki bütün tahminlerde parça 8,192 token'dır; ölçülen koşuları ise bir bütçe ayarlanmışsa kendi bütçeleriyle modelliyoruz. 0.8 bir varsayımdır.
>
> **swept_bytes**, modelden bir geçişte okunan bayt sayısıdır ve iki sayımdan büyük olanı alınır. Birincisi, formatlarının genişliğinde projeksiyon ağırlıkları artı BF16 çıktı başlığı. İkincisi, sunulan checkpoint'in boyutu biliniyorsa, girdi embedding tablosu ve görüntü kodlayıcısı çıkarılmış hâliyle o checkpoint. Aradaki fark önemli, çünkü kuantize checkpoint'ler bazı projeksiyonları BF16'da bırakır: NVFP4 Qwen3.8-27B, formatının genişliğine göre 16 GB, sunulduğu hâliyle 23 GB'tır. n-gram embedding'leri gibi yalnızca içinden satır okunan tablolar hesaba katılmaz.
{: .oz-est }

### 4.6. Prefill'de attention {#attention-prefill}

> **Mekanizma.** Bir attention katmanında her token öncekilerle karşılaştırılır. Kaçıyla karşılaştırılacağını katmanın tasarımı belirler:
>
> - **Tam attention:** hepsiyle; nedensel bir prompt'ta yaklaşık N² ÷ 2 çift.
> - **W token'lık kayan pencere:** en fazla W tanesiyle. Maliyet pencere dolana kadar karesel, sonrasında doğrusaldır.
> - **İndeksli seyrek attention:** hafif bir indeks önceki bütün token'ları puanlar, tam genişlikteki attention yalnızca en iyi k tanesini okur ([DeepSeek Sparse Attention](https://arxiv.org/html/2512.02556v1#S2.SS1)). Karesel kısım yalnızca indekste kalır.
> - **Doğrusal attention ve durum uzayı katmanları:** hiçbiriyle. Sabit boyutlu bir durumu güncellerler ([linear attention](https://proceedings.mlr.press/v119/katharopoulos20a.html), [Mamba](https://arxiv.org/abs/2312.00752), [Gated DeltaNet](https://arxiv.org/abs/2412.06464)).

2026 modellerinin çoğu bu tasarımları karıştırır ve bir modelin katmanları aynı biçimde olmak zorunda değildir. Gemma-4-31B'de başlık genişliği 256 olan 50 kayan pencereli katman ve başlık genişliği 512 olan on global katman var. MiniMax-M3 üç sıradan tam attention katmanıyla başlıyor, 57 seyrek katmanla sürüyor. GLM-5.2, 78 katmanının 21'inde yeni bir indeks hesaplıyor, diğerlerinde bunu yeniden kullanıyor. Bir modeli tek bir başlık boyutu ve tek bir attention türüyle anlatmak mümkün değil.

> **Tahmin modelinde.** Attention'ı katman katman topluyoruz:
>
> `t_attn(N) = [ N² × Σ over layers of pair + Σ over layers of per_key × keys(K, N) ] ÷ ( TP × peak(BF16) × e_attn )`
>
> `keys(K, N) = N² ÷ 2 while N ≤ K ;  K × N − K² ÷ 2 beyond it`
>
> - **pair**, prompt'un karesiyle büyümeyi sürdüren kısımdır. Tam attention katmanında sorgu başlığı sayısı × (anahtar genişliği + değer genişliği) kadardır. Seyrek katmanda indeks başlığı sayısı × indeks genişliğinin, indeksin tek bir anahtarda özetlediği token sayısına bölümüdür ve yalnızca indeks hesaplayan katmanlarda sayılır.
> - **K**, pencere boyutu veya seçilen token sayısıdır. **per_key** ise attention uygulanan bir token'ın maliyetidir: 2 × sorgu başlığı sayısı × (anahtar genişliği + değer genişliği). K'dan kısa bir prompt yalnızca sahip olduğu token'ların maliyetini öder.
>
> Her katman türünün terimleri Ek D'de. Boyutları modelin yapılandırma dosyasından alıyoruz; katmanları birbirinden farklı olan ailelerde bunları yayımlanan checkpoint'lerdeki tensör boyutlarıyla da karşılaştırdık. Bütün kernel'ler için tek bir pay kullanıyoruz: Gezgin'deki sürümde e_attn = 0.964. Tepe değerin neredeyse tamamı olan bu payı, başka terimlerin hatalarını da üstlenen bir terim olarak okumak en doğrusu (Bölüm 11.1).
>
> **Neyi dışarıda bırakır?** Yinelemeli durum güncellemelerinin aritmetiğini ve attention kernel'leri arasındaki farkları. Yapılandırması katmanlarının nasıl dizildiğini belirtmeyen bir model için tahmin vermiyoruz; onu sıradan tam attention saymıyoruz.
{: .oz-est }

### 4.7. Cihazlar arası iletişim {#prefill-communication}

> **Mekanizma.** Tensör paralelliği (tensor parallelism, TP) büyük ağırlık matrislerini cihazlara böler; her cihaz aritmetiğin 1/TP'sini yapar, ağırlıkların 1/TP'sini okur. Standart yerleşimde ([Megatron-LM](https://arxiv.org/abs/1909.08053)) cihazlar ardından kısmi sonuçlarını **katman başına iki all-reduce** ile birleştirir. Her ağ adımının belirli bir gecikmesi olan bir halkada, bir iletinin all-reduce işlemi yaklaşık şu kadar sürer:
>
> `2 × (TP − 1) × hop_latency + 2 × (TP − 1) ÷ TP × message_bytes ÷ link_bandwidth`
>
> Bu ifade [Rabenseifner ve Adamidis](https://www.cug.org/5-publications/proceedings_attendee_lists/2004CD/S04_Proceedings/pages/Authors/Rabenseifner/Rabenseifner.pdf) analizini izler. Prefill'de iletiler büyüktür, token sayısı × gizli boyut × 2 bayt: 32K token'lık bir prompt ve 3,072 gizli boyutta her katmanda all-reduce başına yaklaşık 200 MB; bu, 8,192 token'lık her parça için yaklaşık 50 MB'lık tek bir ileti olarak gönderilir. Bu durumda ikinci terim baskındır. Decode'da iletiler birkaç kilobayttır ve birinci terim baskın olur (Bölüm 5.4).

Token başına aktarım süresi de token başına aritmetiğin çoğu da sabittir. Bu yüzden aktarım küçükse veya aritmetikle örtüşüyorsa uzun prompt TTFT'si tek cihazdaki değerinin yaklaşık 1/TP'sine iner; değilse düşüş bir yerde durur ve eğri yataylaşır.

> **Tahmin modelinde.**
>
> `t_comm(N) = e_comm × N × 2 × layers × hidden_size × 2 bytes × 2 × (TP − 1) ÷ TP ÷ ( link_bandwidth × 0.9 )`
>
> layers ve hidden_size modelin katman sayısı ve gizli boyutu, link_bandwidth ise teknik belgedeki tek yönlü bağlantı hızıdır. **e_comm**, aktarımın aritmetikle örtüşmeyen payıdır ve 0 ile 1 arasında kalibre edilir. 0.9 bir varsayımdır. İlk ölçüm grubunda bu pay 0.008 çıktı, yani aktarımın neredeyse tamamı örtüşüyordu. İki grup birlikte alındığında ise üst sınırı olan 1'e dayanıyor ve artık örtüşmeyi ölçmüyor; çok Spark'lı yapılandırmaları modelin geri kalanının beklediğinden yavaş yapan ne varsa onu üstleniyor (Bölüm 11.1).
>
> **Neyi dışarıda bırakır?** Prefill'deki ağ adımı gecikmesini ve Ethernet, PCIe ile NVLink arasında nominal bant genişliğinin ötesindeki farkları. Pipeline aşamaları tek bir istek için art arda çalışır; pipeline paralelliği bu yüzden süreyi bölmez.
{: .oz-est }

### 4.8. Prefill modelinin bütünü {#prefill-model}

> **Tahmin modelinde.**
>
> `prefill_time(N) = t_proj(N) + t_sweep(N) + t_attn(N) + t_comm(N)`
>
> `TTFT(N) = TTFT_128 + prefill_time(N) − prefill_time(128)`
{: .oz-est }

Terimler farklı şeylerle ölçeklenir. Projeksiyonlar ve iletişim N ile, ağırlık okumaları parça sayısıyla, attention ise karesel terimi koruyan katmanlarda N² ile büyür. Tek Spark'ta 16K token'lık bir prompt'la Gemma-4-31B için Gezgin'deki sürüm projeksiyonlara 10.7 s, attention'a 1.0 s, ağırlık okumalarına 0.2 s veriyor (örneğin tamamı Bölüm 7.6'da). Baskın olan projeksiyonlar; tahmin de bu yüzden ancak e_dense kadar iyi olabiliyor. O pay ise başka modellerde kalibre edilip bu modele uygulanıyor.

Kalibrasyon toplamı sınırlar, parçalarını değil. Modelde yer almayan bir nedenle yavaş prefill yapan bir yapılandırma, bu yavaşlığı üstlenebilecek hangi pay varsa onda görünür.

---

## 5. Decode: bağlam, token başına süreyi neden değiştirir? {#decode}

Decode her adımda kullanıcı başına bir token üretir. Bir adımın maliyetinin çoğu prompt'un ne kadar uzun olduğuna bağlı değildir; kısa bir benchmark'ın bu maliyeti yakalayabilmesi bundandır. Bu bölümde bir adımın maliyetlerini açıklıyor, bağlamla büyüyeni diğerlerinden ayırıyor ve tahmin modelinin onun için kullandığı terimleri veriyoruz.

### 5.1. Bir adım, beş maliyet

> **Mekanizma.** Bir decode adımının süresini yaklaşık olarak beş bileşenle yazabiliriz:
>
> ```
> step_time = fixed_overhead                                        scheduling, kernel launches, sampling
>           + weight_bytes ÷ (bandwidth × share)                    the active weights, read once per step
>           + Σ over users of cache_bytes(context) ÷ (bandwidth × share)
>           + arithmetic that does not hide under those reads
>           + 2 × layers × allreduce_time                           tensor parallelism only
> ```
>
> Sırasıyla: sabit ek yük (zamanlama, kernel başlatma, örnekleme), adım başına bir kez okunan etkin ağırlıklar, kullanıcıların önbellek okumaları, bu okumalarla örtüşmeyen aritmetik ve yalnızca tensör paralelliğinde iletişim. Her share, okumanın teknik belgedeki bant genişliğinin ne kadarına ulaştığını gösterir; allreduce_time ise Bölüm 4.7'deki ifadedir. Bant genişliğiyle sınırlı bir cihazda kısa bağlamda ağırlık okuması baskındır ve TPS ≈ ulaşılan bant genişliği ÷ token başına ağırlık baytı olur.

Bu döküm [Pope ve arkadaşları](https://arxiv.org/abs/2211.05102) ile [Yuan ve arkadaşlarını](https://arxiv.org/abs/2402.16363) izler. Sürenin nereye gitmesi gerektiğini anlatır, bir profil çıkarma aracının onu nerede bulduğunu değil: motorlar işlemleri birleştirir, önbellekteki verileri yeniden kullanır, işleri örtüştürür. Aritmetik, bellek okumasıyla aynı işlemin içinde örtüşür, farklı işlemler arasında örtüşmez. Bu nedenle daha kesin bir hesap, her işlem için ikisinden uzun olanı alıp bunları toplar. Bölüm 12.3'teki çalışma rejimleri gezgini varsayılan verimliliklerle bunu yapıyor.

> **Tahmin modelinde.** Beş maliyeti hiçbir zaman birbirinden ayırmıyoruz. Satırın ölçülen ITL'si, 192 token'lık bağlamda bunların toplamını zaten içeriyor. Yalnızca önbellek okumasını modelliyoruz, çünkü prompt'la büyüyen yalnızca odur.
{: .oz-est }

### 5.2. Ölçülen decode hızı ağırlık baytlarını izliyor

Aynı yoğun modelin tek kullanıcılı dört satırı ve checkpoint'i bir kez okumanın sürmesi gereken zaman:

| Gezgin satırı, tek kullanıcı | Checkpoint | Teknik belgedeki bant genişliğinde bir kez okuma | Ölçülen ITL (TPS) |
| --- | --- | --- | --- |
| Qwen3.8-27B NVFP4, 1× DGX Spark, vLLM | 26.4 GB | 97 ms | 103 ms (9.74 tok/s) |
| Qwen3.8-27B FP8, 1× DGX Spark, vLLM | 30.9 GB | 113 ms | 126 ms (7.93 tok/s) |
| Qwen3.8-27B BF16, 1× DGX Spark, vLLM | 55.6 GB | 204 ms | 222 ms (4.50 tok/s) |
| Qwen3.8-27B BF16, DGX B300, vLLM | 55.6 GB | 7 ms | 11.3 ms (88.3 tok/s) |

- **DGX Spark'ta hızı bayt sayısı belirliyor.** BF16, FP8 ve NVFP4 sırasıyla 4.5, 7.9 ve 9.7 tok/s veriyor.
- **Ulaşılan bant genişliği teknik belgedekine yakın.** Checkpoint boyutu ÷ adım süresi, 273 GB/s'nin %90–94'ünü veriyor. Bu bir üst sınır, çünkü bir adım girdi embedding tablosunun tamamını okumaz. Yalnızca tahmin modelinin okunduğunu saydığı baytlarla (NVFP4 derlemesi için 23 GB) pay yaklaşık %82.
- **B300'de sabit maliyetler görünür oluyor.** 11.3 ms'lik adımın yaklaşık 4 ms'si okuma değil. Aynı 4 ms, Spark'ta 100 ms veya daha uzun bir adımın içinde kaybolurdu. Okuma adımın büyük kısmı olmaktan çıkınca daha hızlı belleğin getirisi azalıyor.

Aynı hesapla bir benchmark satırının tutarlılığını da kontrol edebilirsiniz. Yayımlanan satırlardan biri, 59.5 GB'lık BF16 checkpoint'iyle Muse-Glimmer-30B'yi Spark'ta 25.2 tok/s gösteriyor. Bu checkpoint'i bir kez okumak 218 ms sürer, 25.2 tok/s ise token başına 40 ms bırakır. İkisi birden doğru olamaz; aynı modelin bizim BF16 ölçümümüz de 4.3 tok/s verdi (Bölüm 10.2).

### 5.3. Daha çok kullanıcı: uzman birleşimi büyüyor {#expert-union}

Her kullanıcı bir sonraki token için bir decode adımı bekler. Yoğun bir model, kaç kullanıcı birlikte decode yaparsa yapsın aynı ağırlıkları adım başına bir kez okur; bu yüzden bu okuma baskın olduğu sürece ITL neredeyse sabit kalır. MoE modeli ise paylaşılan ağırlıklarını ve token'larının seçtiği uzmanların birleşimini okur (Bölüm 4.4). Şekil 5'in gösterdiği gibi, her ek token ortalamada daha az yeni uzman getirir ve okuma, paylaşılan ve yönlendirilen ağırlıkların tamamını okumanın maliyetine yaklaşır.

<p><img src="{{ '/papers/how-llm-inference-works/images/batching-dense-vs-moe.svg' | relative_url }}" alt="Birlikte decode yapan kullanıcı sayısına göre kullanıcı başına token'lar arası süre, iki eksen de logaritmik. 34B MoE 2.5 ms'den başlıyor ve 256 kullanıcıda 34B yoğun modelin 18 ms'sine yaklaşıyor; 34B yoğun model ardından daha hızlı yükseliyor. MoE, yaklaşık 9 ile 1,024 kullanıcı arasında 10B yoğun modelden daha uzun, bu aralığın dışında daha kısa sürüyor. Yönlendirilen uzmanlar hesaplama sırt noktasına 8,192 kullanıcı civarında ulaşıyor." width="820"/></p>
<sub><i>Şekil 6: Bir MoE modelinde ve iki yoğun modelde batch'in etkisi. MoE modelinde 2B paylaşılan ağırlık ve uzmanlarda 32B ağırlık var; her token katman başına 256 uzmandan 8'ini eşit olasılıkla ve bağımsız olarak seçiyor. Süreler yalnızca projeksiyonları ve adım başına 1 ms ek yükü sayıyor; cihaz tektir, 2 TB/s ve 1,024 TFLOP/s sunar ve kullandığı her ağırlığı adım başına bir kez, ağırlık başına bir baytla okur. Paylaşılan ve yönlendirilen projeksiyonların her biri, okuma ve hesaplama sürelerinden uzun olanı kadar sürüyor. Temsili gösterim.</i></sub>

Toplam ağırlıklar eşitken iki okuma birbirine yaklaşır: 256 kullanıcıda MoE neredeyse her uzmana erişir ve iki 34B model de yaklaşık 18 ms sürer. Bu noktadan sonra yoğun modeli aritmetik sınırlar: yoğun model her ek token için 34B ağırlığın tamamını kullanır, MoE ise yalnızca 3B'sini. Yönlendirilen her uzman ortalamada 32 token'dan birini görür; bu yüzden uzmanlar aynı hesaplama sırt noktasına ancak yaklaşık 32 × 256 = 8,192 kullanıcıda ulaşır. Toplamda daha az, ama etkin olarak daha çok ağırlığı olan 10B yoğun modele karşı sıra iki kez tersine döner: 9 kullanıcı civarında MoE adım başına 10 GB'tan fazla okumaya başlar, 1,024 kullanıcının ötesinde ise 10B model aritmetiğe, MoE'nin bütün projeksiyonlarına harcadığından daha fazla zaman harcar.

Gezgin, her modelin hızının kullanıcı sayısıyla nasıl değiştiğini gösteriyor. DGX B300'de 1'den 16 kullanıcıya çıkıldığında Qwen3.8-27B (BF16, TP1) kullanıcı başına yalnızca 88.3'ten 79.2 tok/s'ye yavaşlıyor, MiniMax-M2.5 (FP8, TP2) ise 72.8'den 40.4'e iniyor. Tablo, MiniMax'ın ölçülen ITL'sini beklenen uzman birleşimi ve ağırlık okumasıyla karşılaştırıyor:

| MiniMax-M2.5, DGX B300, FP8, TP2, kullanıcı sayısına göre | 1 | 2 | 4 | 8 | 16 | 32 |
| --- | --- | --- | --- | --- | --- | --- |
| Ölçülen ITL (ms) | 13.7 | 17.3 | 17.7 | 20.5 | 24.7 | 31.3 |
| Hesaplanan uzman birleşimi, eşit olasılıklı yönlendirme | 3% | 6% | 12% | 22% | 40% | 64% |
| GPU başına hesaplanan ağırlık baytı, FP8 projeksiyonlar ve BF16 çıktı başlığı | 5.5 GB | 8.9 GB | 15.3 GB | 27.1 GB | 46.5 GB | 73.3 GB |

1'den 32 kullanıcıya birleşim, teknik belgedeki bant genişliğinde GPU başına yaklaşık 8.5 ms'lik okuma ekliyor; ölçülen artış ise 17.6 ms. Farkı istek başına yapılan iş, kernel'ler ve iletişim açıklayabilir, ama eşzamanlılık taraması bunları birbirinden ayıramaz. Aynı etki Spekülatif Kod Çözme'de yeniden karşımıza çıkıyor; orada adımdaki ek token'lar yeni kullanıcılardan değil, taslaktan geliyor.

> **Tahmin modelinde.** Birleşimin tek kullanıcılı bir tahminde rolü yoktur. Tek kullanıcıdaki maliyeti referansın içindedir ve tahmin, bunun prompt uzunluğuyla değişmediğini varsayar.
{: .oz-est }

### 5.4. Modeli cihazlara bölmek {#tensor-parallelism}

Tensör paralelliğinde her cihaz ağırlıkların 1/TP'sini okur ve her token katman başına iki all-reduce öder. İletiler küçük olduğu için boyutları değil, gecikmeleri önemlidir. Bir Ethernet halkasında bu gecikme cihaz sayısıyla büyür: ağ adımı başına onlarca mikrosaniye varsayarsak bir all-reduce, TP2'den TP8'e kabaca 0.03–0.2 ms sürer ve her token bunu katman başına iki kez öder.

<p><img src="{{ '/papers/how-llm-inference-works/images/tensor-parallel.svg' | relative_url }}" alt="TP boyutu 1, 2, 4, 8 için iki panel. Solda decode'da token'lar arası süre: alt sınır artı bölünmüş ağırlık okuması TP ile düşüyor; tek adımlı NVLink buna yakın kalıyor; ağ adımı başına gecikmesi olan bir Ethernet halkası daha az düşüyor ve TP8'de yeniden yükseliyor. Sağda uzun prompt prefill süresi: iletişim maliyeti sıfırken 1/TP ile düşüyor; aktarım örtüşmediğinde daha az düşüyor ve yataylaşıyor" width="900"/></p>
<sub><i>Şekil 7: Decode'da ve prefill'de tensör paralelliği. Temsili gösterim.</i></sub>

| Tek kullanıcı, 128/128 | 1× Spark | 2× Spark | 4× Spark | Yorum |
| --- | --- | --- | --- | --- |
| Qwen3.6-27B NVFP4 (yoğun) | 10.0 tok/s | 23.0 (TP2) | 34.3 (TP4) | 1 → 2'de hız iki katı aşıyor, bu da kernel veya yapılandırmanın da değiştiğine işaret ediyor; 2 → 4'te kazanç %49 |
| Gemma-4-31B NVFP4 (yoğun) | 10.9 | 19.7 (TP2) | 32.5 (TP4) | kazançlar %81 ve %65; 128 token TTFT'si 202 → 136 → 280 ms |
| gpt-oss-120b MXFP4 (MoE) | 61.1 | 76.3 (TP2) | — | bölünecek ağırlık az (yaklaşık 2.7 GB etkin); 13 ms'lik adımın çoğunu sabit maliyetler ve iletişim dolduruyor |
| MiniMax-M2.7 NVFP4 (MoE) | — | 28.1 (TP2), 18.0 (PP2) | 31.3 (TP4) | TP4, TP2'ye göre %11 kazandırıyor |

Yoğun modeller ikinci Spark'la büyük kazanç sağlıyor, dörde çıkınca kazanç azalıyor. Etkin ağırlıkları küçük olan MoE modellerinin kazancı daha düşük. Bu ağdaki iki trafik türünün ölçümleri [bağlantı hızı]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }}) ve [switch'siz halka]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }}) çalışmalarında.

**Modeli bölmenin başka yolları.** **Pipeline paralelliği (PP)** her cihaza katmanların bir kısmını verir. İstek yine hepsinden sırayla geçer; bu yüzden PP kapasite ekler, tek isteği hızlandırmaz. **Uzman paralelliği (expert parallelism, EP)** uzmanları bütün olarak farklı cihazlara yerleştirir ve aralarında token alışverişi yapar. **Veri paralelliği (data parallelism, DP)** modelin kopyalarını çalıştırır.

> **Tahmin modelinde.** Bir decode adımındaki iletişim maliyeti prompt uzunluğuna bağlı değildir; aynı yerleşimle ölçülmüş olan referansın içinde kalır. Ağırlıkları ve tam attention önbelleklerini TP'ye bölüyor, pipeline aşamalarını topluyoruz. Uzman paralelliğini temsil etmiyoruz; onu kullanan satırlar için tahmin vermiyoruz (Bölüm 7.7).
{: .oz-est }

### 5.5. KV cache ve attention tasarımı {#attention}

> **Mekanizma.** İşlenen her token **KV cache**'te anahtarlar ve değerler bırakır; decode bu önbelleği her adımda okur. Tam attention'da bir adım önbelleğin hepsini okur. Okuma bu yüzden bağlamla doğrusal büyür ve şu uzunlukta ağırlık okumasını geçer:
>
> `context* = weight_bytes ÷ ( users × cache_bytes_per_token )`
>
> Sonuç kullanıcı başına token sayısıdır. weight_bytes bir adımda ağırlıklardan okunan bayt, cache_bytes_per_token ise bağlamdaki bir token'ın önbelleğe eklediği bayttır; formül ikisinin aynı hızda okunduğunu varsayar ([Pope ve arkadaşları](https://arxiv.org/abs/2211.05102)). **Bir modelin sakladığı ile bir adımın okuduğu aynı şey değildir.** Önbelleğin ne kadarına dokunulacağını attention tasarımı belirler.

<p><img src="{{ '/papers/how-llm-inference-works/images/decode-vs-context.svg' | relative_url }}" alt="İki panel. Solda kullanıcı başına bağlama göre decode adımı süresi, bileşenleri üst üste: sabit alt sınır, ağ ve ağırlık okuması değişmiyor; KV cache okuması doğrusal büyüyüp geçiş bağlamında ağırlık okumasını aşıyor. Sağda beş attention tasarımında bir adımın okuduğu KV baytları: tam attention hızla, sıkıştırılmış gizil gösterim daha az, seyrek attention yavaş artıyor; kayan pencere pencere boyutunda duruyor; doğrusal attention yatay" width="900"/></p>
<sub><i>Şekil 8: Bağlama göre decode. Temsili gösterim.</i></sub>

| Tasarım | Bağlam büyüdükçe bir adım ne okur? |
| --- | --- |
| **Gruplu sorgu attention'ı (grouped-query attention, GQA)** | Geçmişin tamamını. Sorgu başlıkları gruplar hâlinde KV başlıklarını paylaşır, bu da geçmişi küçültür ([Ainslie ve arkadaşları, 2023](https://aclanthology.org/2023.emnlp-main.298/)) |
| **Multi-head latent attention (MLA)** | Sıkıştırılmış bir gizil gösterimin bütün geçmişini ([DeepSeek-V2](https://arxiv.org/abs/2405.04434)) |
| **Kayan pencere** | En fazla pencere kadarını ([Mistral 7B](https://arxiv.org/abs/2310.06825)) |
| **İndeksli seyrek attention** | Bütün geçmiş üzerinde hafif bir indeksi ve sabit sayıda seçilmiş tam kaydı |
| **Doğrusal attention, durum uzayı katmanları** | Sabit boyutlu bir durumu |

Token başına önbellek boyutu 2026 modelleri arasında iki büyüklük mertebesi değişiyor (Ek A). FP8 önbellekte MiniMax-M2.7 token başına 126,976 bayt tutarken DeepSeek-V4.1-Flash 1,600 bayt tutuyor. 32K token'lık bağlamla 32 kullanıcıda bu, ilk modelde yaklaşık 130 GB, ikincide 2 GB'ın altında büyüyen önbellek demek.

128 token'lık bir benchmark bunların neredeyse hiçbirini göstermez. 192 token'lık bağlamda tam bir önbellek de yarı dolu bir pencere de küçük bir indeks de ağırlıkların yanında önemsizdir. 128 token'da TPS'si eşit olan iki modelin bağlam eğimi çok farklı olabilir.

### 5.6. Standart decode modeli {#plain-decode-model}

> **Tahmin modelinde.**
>
> `cache_read_time(c) = [ growing_bytes × c + Σ over layers of held_bytes × min(c, K) ] ÷ ( bandwidth × e_kv )`
>
> `ITL(N) = ITL_128 + cache_read_time(N + 128) − cache_read_time(192) ;  TPS(N) = 1 ÷ ITL(N)`
>
> - c, token cinsinden bağlamdır. **growing_bytes**, bağlama eklenen her token'ın bir adımın okumasına kattığı bayttır: tam attention katmanlarının min(TP, KV başlığı sayısı) cihaza bölünen anahtar ve değerleri ile her cihazın tamamını tuttuğu gizil gösterimler ve indeks anahtarları.
> - **held_bytes × min(c, K)**, K token'lık bir pencerenin veya seçimin okunmasıdır. K'ya ulaşana kadar büyür, sonra durur.
> - İkisini de prefill aritmetiğini veren aynı katman katman tanımdan, değer başına bir bayt alarak topluyoruz: Gezgin'deki bütün tahminler **FP8 önbellek** varsayar. Ölçülen koşuları ise kullandıkları önbellekle modelliyoruz.
> - **e_kv**, Gezgin'deki sürümde yoğun modeller için 0.862, MoE modelleri için 0.820'dir.
>
> **Neyi dışarıda bırakır?** Decode'daki attention aritmetiğini, arama tablolarının okunmasını ve bağlam derinleştikçe olabilecek kernel değişikliklerini. Seyrek seçimi kernel'in gerçekte ne okuduğunu gösteren bir izden değil, yapılandırmadan modelliyoruz.
{: .oz-est }

FP8 varsayımı Gezgin'in her yerinde geçerli, çünkü FP8 önbellek ağırlık formatından bağımsız bir motor ayarıdır. Çalıştırdığımız motorlar, varsayılan ayarlarıyla önbelleği BF16'da tuttu (Bölüm 8.3). Böyle bir dağıtım iki kat bayt okur ve bağlam büyüdükçe tahmindekinin yaklaşık iki katı hızla yavaşlar.

Tek Spark'ta Gemma-4-31B'de bağlamın 192'den 16,512 token'a çıkması, on global katmanda adım başına 0.67 GB, diğer ellisinde pencereler dolana kadar 0.34 GB ekliyor. İkisi birlikte 87 ms'lik bir adımın üzerine 4.3 ms eder. Standart decode'un öngörülebilir olmasının nedeni, düzeltmenin bu kadar küçük olması: yanıtın büyük kısmı zaten ölçülmüş.

### 5.7. Spekülatif Kod Çözme {#speculative}

> **Mekanizma.** Ucuz bir **taslak (draft)** birkaç token önerir, model bunları tek adımda doğrular. Kazanç şöyledir:
>
> `speed-up ≈ plain_step_time × tokens_emitted_per_cycle ÷ cycle_time`
>
> Çevrim süresine taslak üretme, doğrulama ve ek yük girer; üretilen token'lara modelin kendi eklediği token da dahildir. Önerilen token'lardan kaçının kabul edileceği metne bağlıdır. Dağılımı tam olarak koruyan spekülatif örneklemenin analizini [Leviathan ve arkadaşları, ICML 2023](https://proceedings.mlr.press/v202/leviathan23a.html) veriyor.

<p><img src="{{ '/papers/how-llm-inference-works/images/spec-speedup-theory.svg' | relative_url }}" alt="Birlikte decode yapan kullanıcı sayısına göre spekülatif TPS'nin standart TPS'ye oranı: yoğun model, doğrulama yaklaşık 19 kullanıcıda sırt noktasına ulaşana kadar yaklaşık 3 katta kalıyor, sonra 62 kullanıcı civarında 1'in altına düşüyor; MoE modeli 1'in biraz altında başlıyor, doğrulanan sekiz konum uzman birleşimini genişlettiği için birkaç kullanıcıda bir miktar düşüyor, 14 kullanıcı civarında 1'i geçiyor ve standart adımın kendisi de birleşimle büyürken yükseliyor" width="820"/></p>
<sub><i>Şekil 9: Sabit üretilen token sayıları (yoğun için 3.2, MoE için 2.4), taslak maliyetleri ve örnek mimarilerin geometrisiyle hesaplanan hızlanma. Bunlar temsili girdilerdir, sayaçlardan okunmamıştır.</i></sub>

**Metin neden önemli?** Tam örneklemede, h ön ekinden sonra bir token'ın kabul edilme olasılığı şudur:

```
acceptance(h) = Σ_x min( p(x | h), q(x | h) ) = 1 − ½ Σ_x | p(x | h) − q(x | h) |
```

Burada p modelin, q taslağın dağılımıdır. İkisi de her ön ekle değişir; bu yüzden mimari ve prompt uzunluğu kabulü tek başına belirleyemez. Uygulamadaki açgözlü (greedy), ağaç tabanlı veya uyarlamalı yöntemler bu özdeşliğe uymak zorunda değildir.

D taslak token'lık bir zincirde a_i, öncekilerin hepsi kabul edilmişken i'inci token'ın kabul edilme olasılığı olsun. O zaman bir çevrim ortalama 1 + a_1 + a_1 × a_2 + … + a_1 × … × a_D token üretir. Olasılık sabit bir α ise bu (1 − α^(D+1)) ÷ (1 − α) olur. Yararlı bir örnektir ama bir kabul yasası değildir, çünkü her konumda aynı [koşullu kabul olasılığını](https://arxiv.org/html/2211.17192#S3) varsayar. Çalışma rejimleri gezgini bunu α = 0.8 ile kullanıyor.

**Model neden önemli?** Yoğun bir model bütün ağırlıklarını zaten okur; sekiz konumu doğrulamak, tek token üretmenin maliyetini pek aşmaz. MoE modeli ise bu konumların uzmanlarının birleşimini okumak zorundadır, bu da birkaç kat fazla olabilir.

**Başkaları ne bildiriyor?** Evrensel bir eğri yok. [MoESD](https://arxiv.org/abs/2505.19645) ve [Cascade](https://arxiv.org/abs/2506.20675), MoE'de doğrulama maliyetini ek uzmanlarla ilişkilendiriyor. [EAGLE-3](https://arxiv.org/html/2503.01840v3#S4.SS3), bir kurulumda batch büyüdükçe azalan kazançlar bildiriyor: batch 2'de 1.81×, batch 64'te 1.38×. Öne çıkardığı 6.5× ise başka bir model ve benchmark'a ait. [MagicDec](https://arxiv.org/abs/2408.11049), önbellek okumalarının baskın olduğu uzun bağlamda spekülasyonu daha yararlı buluyor. [SPEED-Bench](https://arxiv.org/html/2604.09557v2) ise kabulün konuya göre değiştiğini, örnekleme sıcaklığı arttıkça düştüğünü bildiriyor; taslak üreticilerden biri eğitildiği uzunluğun ötesinde kötüleşirken diğerleri kararlı kalıyor.

**Kolayca karıştırılan üç büyüklük:** kabul oranı (kabul edilen ÷ önerilen token), çevrim başına üretilen token ve hızlanma. İlk ikisini [vLLM'in sayaç tanımları](https://docs.vllm.ai/en/latest/features/speculative_decoding/acceptance_metrics/) veriyor.

### 5.8. Spekülatif decode modeli {#speculative-model}

Gezgin satırlarının %47'si Spekülatif Kod Çözme kullanıyor. Böyle bir satır tek bir taslak, model, motor ve kısa iş yükü bileşiminin net hızını ölçer. Aynı ITL, çok token üreten pahalı bir çevrimden de az token üreten ucuz bir çevrimden de gelebilir. Tahmin modeli bunları ayırmaya çalışmıyor. Bunun yerine iş yükünün değişmesi için, yani benchmark'ın kısa prompt'larından ve 128 token'lık yanıtlarından dolgulu prompt'lara ve 256 token'lık yanıtlara geçiş için, ölçüme dayalı bir düzeltme kullanıyor.

> **Tahmin modelinde.** Yaklaşık 1K ve üzerindeki N için:
>
> `ITL_spec(N) = ITL_128 × r ÷ ρ(N) + [ cache_read_time(max(N + 128, c_r)) − cache_read_time(c_r) ] ÷ τ     for N from about 1K`
>
> - **r**, yaklaşık 1K dolgulu token'da ölçülen ITL'nin 128 token ITL'sine oranıdır. Bu iki iş yükü arasındaki bütün değişimi, önbellek okumasındaki küçük artış dahil, içinde tutar. Yapılandırmanın kendi oranı ölçülmüşse onu, ölçülmemişse ölçülenlerin medyanını kullanıyoruz: Gezgin'deki sürümde 1.18, v1.0'da 1.20. 128 ile 1K token arasında uzunluğun logaritması üzerinde ara değerleme yapıyoruz.
> - **c_r**, r'nin ölçüldüğü bağlamdır; medyan için 1,152 token. Yalnızca bunun ötesindeki önbellek büyümesi eklenir, böylece hiçbir şey iki kez sayılmaz.
> - **τ**, çevrim başına üretilen token sayısıdır; kaydedilmişse motor sayaçlarından alınır, yoksa 2.5 kabul edilir. Önbellek bir kez okunur ve çevrimin bütün token'larına yeter.
> - **ρ(N)**, önbellek büyümesi çıkarıldıktan sonra daha uzun prompt'larda geriye kalan etkidir. 3,000 token veya daha uzun her hücre bir değer verir: yapılandırmanın 1K civarındaki ITL'si bölü hücrenin önbellek büyümesi çıkarılmış ITL'si. Listelenen her uzunlukta bu değerlerin 1 ile sınırlanmış medyanı alınır ve uzunluğun logaritması üzerinde ara değerleme yapılır. Gezgin'deki sürümde 0.91 ile 1 arasındadır. v1.0'ın değerleri Bölüm 9.3'te.
>
> **Neyi dışarıda bırakır?** Kabulü. Oran, benchmark'ın kısa prompt'larından dolgulu prompt'larına geçişteki değişimi tanımlar; içerik, taslak üretme, doğrulama ve yönlendirme bunun içinde birbirine karışır. Bir yapılandırmanın kendi oranı 1K token civarında teknik belgelerle de ölçülmüşse Gezgin, o iş yükünün oranıyla ikinci bir değer verir.
{: .oz-est }

<p><img src="{{ '/papers/how-llm-inference-works/images/spec-vs-length.svg' | relative_url }}" alt="Prompt uzunluğuna göre, satırın kendi 128/128 TPS'sine oranla TPS: standart decode 1K'dan itibaren 1'e yakın kalıyor ve KV okumaları büyüdükçe biraz düşüyor; spekülatif decode 128 token'da 1'den başlayıp yaklaşık 1K token'da yapılandırmanın ölçülen oranına iniyor, sonra ölçümlere dayanan artık düzeltmeyi ve eklenen KV maliyetini izliyor" width="820"/></p>
<sub><i>Şekil 10: Tahmin modeline göre, prompt uzunluğuyla decode hızı. Temsili gösterim.</i></sub>

---

## 6. Bellek, kullanıcılar ve kuyruk {#memory}

Tahmin modeli tek kullanıcıyı kapsıyor. Bu bölümde bir cihazın kaç kullanıcıya hizmet verebileceğini neyin belirlediğini ve uzun prompt'ların yük altında nasıl davrandığını açıklıyoruz, çünkü bu sorular yukarıdaki mekanizmaların doğrudan devamı ve Gezgin bunlar için de değerler veriyor. Buradaki hiçbir şey tahminlere girmez.

### 6.1. Kullanıcı sayısının iki sınırı

> **Mekanizma.** Neyin sığacağını bellek boyutu belirler: ağırlıklar ve her kullanıcının önbelleği. Sığanın ne hızda kullanılabileceğini bant genişliği belirler. Kullanıcı sayısı iki sınırın küçüğüdür:
>
> - **bellek:** ağırlıkların yanına önbelleği sığan oturum sayısı. Büyüyen önbellek baskın hâle geldiğinde bağlamla kabaca ters orantılı olarak düşer;
> - **hız:** decode'un hız hedefini hâlâ tutturduğu kullanıcı sayısı.

<p><img src="{{ '/papers/how-llm-inference-works/images/capacity-two-limits.svg' | relative_url }}" alt="Logaritmik eksenlerde kullanıcı başına bağlama göre kullanıcı sayısı: bellek sınırı bağlamla ters orantılı düşüyor, hız sınırı neredeyse yatay ve yavaşça azalıyor; hizmet verilen kullanıcı sayısı ikisinin küçüğü, kısa bağlamda hız, kesişimden sonra bellek belirliyor" width="820"/></p>
<sub><i>Şekil 11: Kullanıcı sayısının iki sınırı. Temsili gösterim.</i></sub>

İkisi arasındaki gerilimi tek bir sayı özetliyor: cihazın bütün belleğini bir kez okuma süresi. B300'de 36 ms, RTX PRO 6000'de 54 ms, DGX Spark ve Thor'da 469 ms. Bir Spark 100 GB ağırlık ve önbellek tutabilir, ama bunun tamamını okuyan bir adım yaklaşık 0.4 s sürerdi. Birleşik bellekli cihazlarda kapasite bol, bant genişliği kısıtlıdır. RTX PRO 6000'de durum tersidir. B300'de ikisi de bol olduğundan sabit maliyetler daha erken görünür.

Aşağıdaki tablo, çalışma rejimleri gezgininde (Bölüm 12.3) seçilen modeli izler. Her cihazın tam okuma süresini, üç bağlam uzunluğunda da bellek ve hız sınırlarını verir. Hız sınırı, modellenen decode'un token başına 50 ms'yi aşmadığı kullanıcı sayısıdır. Bellek değerleri gösterim için 256 oturumda kesilir:

{% include inference-regimes-table.html kind="capacity" %}

Gerçek kapasite TTFT hedeflerine, zamanlayıcıya ve çalışma alanına da bağlıdır. [PagedAttention (Kwon ve arkadaşları, SOSP 2023)](https://arxiv.org/abs/2309.06180), bellek tahsisinin ve paylaşımın kullanılabilir batch'i nasıl değiştirdiğini gösteriyor.

### 6.2. Önbelleğin sığması, her şeyin sığması demek değildir

Ayrık bir GPU'da ana sistemin işleri kendi RAM'ini kullanır. DGX Spark veya Thor'da ise motor, işletim sistemi ve CPU aynı havuzu paylaşır. Motor açılışta ağırlıklar ve önbellek için bu havuzun sabit bir payını ayırır; tipik ayarlarda 0.75–0.85. İşletim sistemi, taslak modelin arabellekleri, birkaç uzun prompt'un token'lara ayrılması ve prefill çalışma alanı geriye kalana sığmak zorundadır. Uzun prompt testlerimizde bu sorunla doğrudan karşılaştık (Bölüm 8.3).

### 6.3. Kapalı ve açık çevrim {#concurrency}

Benchmark kapalı çevrimdir: kullanıcı, isteği tamamlanınca bir sonrakini gönderir. Düşünme süresi yoksa ve ortalamalar kararlıysa [Little yasası](https://doi.org/10.1287/opre.9.3.383) saniye başına istek = C ÷ uçtan uca süre sonucunu verir. Gerçek trafik açık çevrime daha yakındır; istekler öncekiler bitse de bitmese de gelir ve sistem doyuma yaklaşınca çok farklı davranır ([Schroeder ve arkadaşları](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale)). [MLPerf'in server senaryosu](https://github.com/mlcommons/inference/blob/master/loadgen/loadgen.cc) bu tür gelişler kullanır.

### 6.4. Aynı anda gelen uzun prompt'lar

> **Mekanizma.** Uzun bir prefill cihazın hesaplama gücünü doldurur. Bu yüzden aynı anda gelen prompt'lar birbirini bekler, decode adımlarının arasına düşen prefill'ler de herkesin yanıtını yavaşlatır. Şematik olarak:
>
> `end_to_end = own_prefill + (output_tokens − 1) × decode_step + other_users × their_prefill × unhidden_share`
>
> unhidden_share, başkasının prefill'inin sizi gerçekten kesintiye uğratan payıdır. Kullanıcının ne göreceği parçalamaya, istek kabulüne ve zamanlamaya bağlıdır.

<p><img src="{{ '/papers/how-llm-inference-works/images/load-ttft.svg' | relative_url }}" alt="On yerli bir motorda, birlikte gelen kullanıcı sayısına göre bir istek dalgası boyunca ortalama TTFT: uzun prompt'larda her prefill öndekileri beklediği için düzenli artıyor; kısa prompt'larda, ilk yerin yeniden boşalmasını bekleyen on birinci kullanıcıya kadar düşük kalıyor, sonrasında ortalama TTFT dik biçimde yükseliyor" width="820"/></p>
<sub><i>Şekil 12: Yük altında TTFT, kısa ve uzun prompt'lar. Temsili gösterim.</i></sub>

Bu karşılıklı yavaşlamayı iki tasarım azaltıyor. Parçalı prefill ([Sarathi-Serve](https://arxiv.org/abs/2403.02310)), prefill'in bir kısmını decode'un bellek süresiyle örtüştürür. İki aşamayı ayrı cihazlarda çalıştırmak ([DistServe](https://arxiv.org/abs/2401.09670), [Splitwise](https://arxiv.org/abs/2311.18677)) yavaşlamayı ortadan kaldırır, karşılığında önbelleğin taşınması gerekir. ITL sabitken TTFT sıçrıyorsa sık görülen nedenlerden biri çalışan istek sayısına konan üst sınır, bir diğeri prefill'lerin çekişmesidir. Hangisi olduğunu motorun çalışan ve bekleyen istek sayıları gösterir.

DGX Spark'ta aynı anda gelen dört 16K token'lık prompt, ilk token için tek başına gelen bir prompt'un 2.5–3.0 katı bekledi (Bölüm 9.5).

### 6.5. Gezgin'in kapasite sütunları nedir? {#capacity}

**Max C**, 128 token koşularının TTFT ve TPS hedeflerini tutturduğu en yüksek ölçülmüş eşzamanlılıktır. Sohbet ve agentic **kapasite** sütunları bunu bir boyutlandırma değerine çevirir; bu değer iki sınırın küçüğüdür:

- **Hız:** Max C × bir etkinlik katsayısı. Katsayı, o türden bir kullanıcının ne kadar seyrek istek çalıştırdığını temsil eder; varsayılan değeri sohbette 4, agentic kullanımda 1.5'tir. 128 token'lık prompt'larla tutturulan hedeflerin daha uzun prompt'larda da tutturulacağını varsayar.
- **Bellek:** ayarlanan bağlam uzunluğunda (varsayılan 16K ve 64K token) önbelleği ağırlıkların yanına sığan oturum sayısı. Belleğin birleşik bellekte 0.85'i, ayrık bellekte 0.95'i motora, bunun %90'ı da ağırlıklara ve önbelleğe ayrılır. Ağırlıklar bu bütçeyi zaten aşıyorsa bellek sınırı hesaplanmaz; bunun nedeni genellikle koşunun daha fazla bellek kullanmış ya da modelin bir kısmını başka bir belleğe taşımış (offloading) olmasıdır. Değer o zaman yalnızca hız tarafına dayanır ve satırda bu belirtilir.

Bu sütunlar, varsayımları belirtilmiş bir hesaptır. Ne bir ölçümdür ne de uzun prompt yükü altındaki hizmetin tahmini; prompt uzunluğu ayarıyla da değişmezler.

---

## 7. Tahmin modelinin tamamı {#estimator}

Bölüm 2–5 terimleri tek tek verdi. Burada hepsini bir araya getiriyoruz: bir tahmin ne söyler, nasıl hesaplanır, her sayı nereden gelir, kalibre edilenler nasıl kalibre edildi, hata aralıkları ne anlama gelir ve model hangi durumlarda yanıt vermez.

<p><img src="{{ '/papers/how-llm-inference-works/images/estimator-flow.svg' | relative_url }}" alt="Akış şeması. Ölçülmüş 128 token satırı, model dosyaları ve teknik belge bir kontrole gider: ana sistem belleğine taşıma, uzman paralelliği veya okunamayan bir yerleşim varsa tahmin modeli tahmin vermez, yalnızca nedenini söyler. Yoksa iki dal izlenir: projeksiyonlar, attention, ağırlık okumaları ve iletişimden gelen ek prefill süresi TTFT'yi; önbellek okumasından ve spekülatif satırlarda ölçülmüş bir iş yükü oranından gelen token başına ek süre TPS'yi verir. DGX Spark'ta kalibre edilen yedi verimlilik iki dala da girer" width="880"/></p>
<sub><i>Şekil 13: Tahmin modeli. Mavi kutular ölçülmüş başlangıcı ve iki sonucu gösterir.</i></sub>

### 7.1. Bir tahmin ne söyler? {#prediction-target}

> Uzun prompt verimliliği, tahmin modelinin kalibre edildiği DGX Spark derlemeleriyle aynı olsaydı, bu yapılandırma tek kullanıcı, N token'lık dolgulu bir prompt, 256 token'lık yanıt ve FP8 KV cache ile ne kadar sürede yanıt verirdi?

Bu soruyu dört seçim tanımlıyor:

- **Teknik belgedeki tepe değerler,** her cihaz için (Bölüm 3.4).
- **Referans derlemeler.** Bir modelin iki derlemesi aynı cihazda, aynı paralellik ve ağırlık formatıyla ölçülmüşse yoğun prefill payını, ikisinin de ölçüldüğü uzunluklar arasında TTFT'si en az artan derleme belirler. Yavaş olanın hatalarını, o derlemeyi kullanan birinin karşılaşacağı hatalar olarak puanların yanında ayrıca veriyoruz.
- **Aynı oturumda ölçülen referanslar.** Uzun prompt ölçümü olan bir yapılandırmanın referansı, aynı oturumdaki 128/128 koşusudur; bu koşuların her biri Gezgin'de ayrı bir satır olarak yayımlandı. Böyle bir koşu yoksa aynı çalıştırma ayarlarıyla ölçülmüş satırı kullanıyoruz.
- **Gezgin varsayılanları:** FP8 önbellek, 8,192 token'lık parçalar, 256 token'lık yanıtlar.

### 7.2. Adım adım hesap {#calculation}

Gezgin'in gösterdiği her tahmin bu adımlarla yeniden hesaplanabilir.

1. **Satırı okuyun.** Tek kullanıcıda TTFT_128 ve ITL_128 = 1 ÷ TPS; TP, PP, ağırlık formatı, spekülatif yöntem.
2. **Modelin bu dağıtım için geçerli olup olmadığını kontrol edin** (Bölüm 7.7). Değilse durun ve nedenini belirtin.
3. **Modeli okuyun.** Yapılandırmasından, katman katman: etkin parametreler, attention terimleri, önbelleğin büyüyen ve sabitlenen baytları (Ek D). Checkpoint'in dosya listesinden: okunan baytlar. Yanıtıyla birlikte modelin bağlam penceresini aşan prompt uzunluklarını atlayın.
4. **Prefill süresi,** N'de ve 128'de: `t_proj + t_sweep + t_attn + t_comm` (Bölüm 4.4–4.7).
5. **TTFT(N)** = TTFT_128 + aradaki fark.
6. **Önbellek okuma süresi,** N + 128'de; bundan standart satırlarda 192 token'daki (Bölüm 5.6), spekülatif satırlarda c_r'deki (Bölüm 5.8) süreyi çıkarın.
7. **ITL(N)** standart satırlarda ITL_128 + fark, spekülatif satırlarda `ITL_128 × r ÷ ρ(N) + difference ÷ τ` (Bölüm 5.8; difference, 6. adımdaki fark). TPS(N) = 1 ÷ ITL(N).
8. **Hata aralığı:** Bölüm 7.5'teki çarpanlarla çarpın.

### 7.3. Girdiler ve kalibre edilen değerler {#fitted}

| Girdi | Türü | Hesaba nasıl girer? |
| --- | --- | --- |
| Tek kullanıcıda 128/128 TTFT ve TPS | ölçülen, Gezgin satırı | referans |
| Format başına tepe FLOP/s, bellek ve bağlantı bant genişliği | teknik belge | paydalar |
| Katman boyutları, uzmanlar, attention yerleşimi, önbellek geometrisi | hesaplanan, modelin sabitlenmiş bir sürümdeki yapılandırma dosyası | etkin parametreler, attention terimleri, önbellek baytları |
| Checkpoint boyutu | hesaplanan, sunulan checkpoint'in dosya listesi | okunan baytlar |
| Yedi etkin pay | DGX Spark'ta kalibre edilen | aşağıdaki tablo |
| Spekülatif oran r, artık ρ(N) | r: yapılandırma başına ölçülen, yoksa medyan; ρ(N): kalibre edilen | spekülatif satırlar |
| Çevrim başına token τ | motor sayaçlarıyla ölçülen, yoksa varsayılan 2.5 | spekülatif satırlar |
| Prompt uzunluğu N | okurun seçtiği | — |
| 256 token'lık yanıt, FP8 önbellek, 8,192 token'lık parçalar, ağırlık okuma payı 0.8, bağlantı payı 0.9 | varsayılan | Bölüm 2.3, 4.5, 4.7, 5.6 |

Çalışmanın her aşaması için bir tane olmak üzere iki sürüm var:

| Sürüm | Neyle kalibre edildi? | Neyle kontrol edildi? |
| --- | --- | --- |
| **v1.0** | ilk ölçüm grubu: on yapılandırma, altı model | bir modeli dışarıda bırakmak ve daha uzun prompt'ları tahmin etmek (Bölüm 9.7), ayrıca ikinci ölçüm grubu (Bölüm 10) |
| **v1.1**, Gezgin'deki sürüm | iki grup birlikte: 20 yapılandırma, dördü yoğun 15 model | bir modeli dışarıda bırakmak ve daha uzun prompt'ları tahmin etmek (Bölüm 11.3) |

İki sürümün biri dışında bütün denklemleri aynı. v1.0 MoE matris çarpımlarını ağırlık formatının kendi tepe değerinin bir payıyla hesaplıyor. v1.1 ise format ne olursa olsun BF16 tepe değerinin tek bir payını kullanıyor; test edilen yapılandırmaları bu daha iyi tanımladı (Bölüm 11.2). Kalibre edilen paylar:

<!-- FITTED_TABLE -->

| Etkin pay | Simge | v1.0 (ilk grup) | v1.1 (iki grup birlikte, Gezgin) |
| --- | --- | ---: | ---: |
| Yoğun matris çarpımları, FP4 ağırlıklar: FP4 tepe değerinin payı | e_dense4 | 0.379 | 0.179 |
| Yoğun matris çarpımları, diğer ağırlıklar: kendi hesaplama tepe değerlerinin payı | e_dense8 | 0.487 | 0.517 |
| MoE matris çarpımları: v1.0'da ağırlık formatının, v1.1'de BF16'nın tepe değerinin payı | e_moe | 0.057 | 0.240 |
| Attention: BF16 tepe değerinin payı | e_attn | 0.271 | 0.964 |
| Prefill'de all-reduce süresinin örtüşmeyen payı | e_comm | 0.008 | 1.0 (üst sınır) |
| Önbellek okumaları, yoğun modeller: teknik belgedeki bant genişliğinin payı | e_kv | 0.886 | 0.862 |
| Önbellek okumaları, MoE modelleri: teknik belgedeki bant genişliğinin payı | e_kv | 0.392 | 0.820 |

<!-- /FITTED_TABLE -->

İki e_moe değeri farklı tepe değerlerin payı olduğu için doğrudan karşılaştırılamaz. FP4 ağırlıklarda v1.0'ın 0.057'si 500 TFLOP/s üzerinden 28 TFLOP/s, v1.1'in 0.240'ı 125 TFLOP/s üzerinden 30 TFLOP/s eder. Diğer değişiklikleri Bölüm 11.1'de ele alıyoruz.

### 7.4. Değerler nasıl kalibre ediliyor? {#fitting}

Ortak bir optimizasyon yok, dört ayrı kural var:

- **Prefill payları.** Beş prefill payını, tahmin edilen ÷ ölçülen TTFT'nin logaritmasının karesini ortalamada en aza indirecek şekilde seçiyoruz. Aynı yapılandırma içinde, dolgulu prompt'larda ve tek bir spekülasyon ayarında her hücre, 192 token'ın üzerindeki bu türden en kısa hücreden ve prefill süresindeki modellenen farktan tahmin edilir; böylece her yapılandırma kendisiyle karşılaştırılır. Kullandığımız yöntem sınırlandırılmış bir koordinat araması (yoğun ve attention için 0.02–1, MoE için 0.01–1, iletişim için 0–1). Bu arama, optimumun tek olduğunu kanıtlamaz.
- **Önbellek okuma payları.** Spekülasyon kapalıyken birbirine komşu her prompt uzunluğu çiftinde, tam bant genişliğinde modellenen artış ÷ ölçülen artış payın bir tahminini verir. Yoğun ve MoE modelleri için ayrı ayrı, bu çiftlerin medyanını alıyoruz. Modellenen artışın 0.5 ms'nin altında kaldığı veya ölçümün düşüş gösterdiği çiftler hesaba katılmaz. Medyan, tek bir aykırı çiftin değeri belirlemesini önler.
- **Spekülatif oranlar.** Yapılandırma ve prompt türü başına, 1K civarındaki ortalama ÷ referans. Ölçüm yoksa yapılandırmaların medyanı kullanılır.
- **Artık ρ(N).** Önbellek büyümesi çıkarıldıktan sonra geriye kalanın, uzunluk gruplarındaki medyanı. Üst sınırı 1'dir; uzunluğun logaritması üzerinde ara değerleme yapılır.

**Neden bu kadar az parametre?** On beş modelin yirmi yapılandırması daha fazlasını kaldırmaz. Mimari başına katsayıları denedik; kalibrasyon dışında tutulan verilerde doğruluğu artırmadılar (Bölüm 9.9). Bunun bedeli, koca bir model sınıfının tek bir değeri paylaşması.

**Elle bir kontrol.** Qwen3.8-27B'nin matris çarpımları prompt token'ı başına yaklaşık 48 GFLOP tutuyor. Hızlı derlemede 1K ile 4K arasındaki her token 0.32 ms sürdü; bu 150 TFLOP/s, yani Spark'ın yoğun FP4 tepe değerinin %30'u demek. İki prompt da tek bir parçaya sığdığı için aralarına ağırlık okuması girmiyor; modellenen attention çıkarılınca bu aralıkta projeksiyonlara yaklaşık %33 kalıyor. v1.0'ın bütün uzunluklar üzerindeki kalibrasyonu %38 veriyor.

### 7.5. Hata aralıkları {#error-envelopes}

Her tahmin, geçmiş hatalardan oluşturulmuş bir aralıkla birlikte gelir. Aralık şu soruyu yanıtlar: karşılaştırılabilir tahminlerde ölçülen ÷ tahmin edilen oranı, durumların ortadaki %80'inde hangi iki çarpanın arasında kaldı?

```
lo, hi   = 10th and 90th percentile of measured ÷ estimated, over comparable held-out points
lo, hi   = at least 1 ∓ 0.10 for TTFT, 1 ∓ 0.08 for TPS
other devices:  lo^1.5, hi^1.5
TTFT range = [ max( TTFT(N) × lo , TTFT_128 ) , TTFT(N) × hi ]
TPS range  = [ TPS(N) × lo , TPS(N) × hi ]
```

<!-- RANGE_TABLE -->

| Tahmin | v1.0 | v1.1, Gezgin'de gösterilen | Dayandığı hatalar |
| --- | --- | --- | --- |
| TTFT, MoE | ×0.90 – ×1.38 | ×0.67 – ×1.46 | bir model dışarıda bırakılarak |
| TTFT, yoğun | ×0.90 – ×1.20 | ×0.55 – ×1.75 | v1.0: uzunluk testi, tek yoğun model. v1.1: bir model dışarıda bırakılarak, dört yoğun model |
| TPS, spekülasyon açık, kendi oranı | ×0.87 – ×1.08 | ×0.83 – ×1.08 | uzunluk testi, dolgulu prompt'lar |
| TPS, spekülasyon açık, ortak oran | ×0.78 – ×1.08 | ×0.76 – ×1.14 | bir model dışarıda bırakılarak, dolgulu prompt'lar |
| TPS, spekülasyon kapalı | ×0.92 – ×1.08 | ×0.92 – ×1.08 | uzunluk testi |

<!-- /RANGE_TABLE -->

- **Hangi hatalar karşılaştırılabilir?** Standart TPS aralığını her satırda uzunluk testinden alır. TTFT'de ve ortak oran kullanan spekülatif TPS'de ise uzun prompt verisi olmayan bir satır, kalibrasyon dışında bırakılmış bir modelle aynı durumdadır; aralığı o testten gelir. Kendi ölçülmüş oranı olan spekülatif bir satırda ise geriye yalnızca uzunluk modelinin hatası kalır. v1.0'da tek bir yoğun model vardı, yani yoğun TTFT için böyle bir test yapılamıyordu. Onun yerine uzunluk testini kullandı ve bu aralık başka yoğun modeller için fazlasıyla dar çıktı (Bölüm 10.3).
- **Aralıklar asimetrik,** çünkü hatalar asimetrik.
- **TTFT aralığının alt ucu hiçbir zaman referansın altına inmez.** Bu, koşulları eşleşen iş yükleri için koyduğumuz bir kural: daha uzun bir prompt'un yanıta daha kısa bir prompt'tan erken başlamasını beklemiyoruz.
- **TPS aralıklarını 128 token değerinde kesmiyoruz.** İlk grupta spekülasyonsuz hiçbir uzun prompt hücresi kendi referansından hızlı decode etmedi. Ama aynı derleme başka bir günde yaklaşık %4'e kadar daha hızlı ölçülebiliyor ve spekülatif decode bazı metinlerde gerçekten daha hızlı olabiliyor.
- **Diğer cihazlarda aralık** 1.5 üssüyle genişletilir: ×0.67–×1.46 aralığı ×0.55–×1.76 olur. Bu, senaryolar için koyduğumuz bir kuraldır, ölçülmüş bir belirsizlik değildir. Ortak spekülatif oran ikinci kez genişletilmez.

**Aralık neyi kapsamaz?** Aralık referansa bağlıdır. Standart decode aralığı, koşulları eşleşen bir ölçüme birkaç milisaniye eklemenin hatasını tanımlar; motoru o günden beri değişmiş bir satır hakkında hiçbir şey söylemez. Yayımlanan satırlardan yola çıkınca 31 standart decode ölçümünün yalnızca 11'i v1.0'ın aralığına girdi, aynı oturumda ölçülen referanslarla 25'i (Bölüm 10.2). Aralık içeriği, eşzamanlılığı veya farklı bir önbellek hassasiyetini de kapsamaz. Geçmiş hataların kaydıdır, güven aralığı değildir.

### 7.6. Çözümlü örnek {#worked-example}

Tek DGX Spark üzerinde NVFP4 Gemma-4-31B, uzun prompt'larıyla aynı oturumda ölçülmüş satırıyla, 16,384 prompt token'ında ve Gezgin'deki sürümle:

<!-- WORKED_EXAMPLE -->

| Adım | 128 token'da | 16,384 token'da |
| --- | ---: | ---: |
| Projeksiyonlar: 2 × 29.3B parametre × token sayısı ÷ (500 TFLOP/s × 0.179) | 84 ms | 10,698 ms |
| Attention, 10 tam katman: 327,680 × token sayısı² ÷ (125 TFLOP/s × 0.964) | 0.0 ms | 730 ms |
| Attention, 1,024 token'lık pencereli 50 katman | 0.1 ms | 221 ms |
| Ağırlık okumaları: parça başına 22.4 GB ÷ (273 GB/s × 0.8) | 103 ms | 206 ms |
| **Modellenen prefill** | **187 ms** | **11,854 ms** |
| **TTFT** = ölçülen 113.2 ms + (11,854.2 − 186.5) ms | 113 ms (ölçülen) | **11,781 ms** (aralık 6.4–20.6 s) |
| Token başına eklenen önbellek okuması: (tam katmanlarda 0.67 GB + pencereler dolana kadar 0.34 GB) ÷ (273 GB/s × 0.862) | — | 4.29 ms |
| **TPS** = 1 ÷ (ölçülen 87.03 ms + 4.29 ms) | 11.5 tok/s (ölçülen) | **11.0 tok/s** (aralık 10.1–11.8) |

<!-- /WORKED_EXAMPLE -->

Ölçüm 14.7 s ve 10.7 tok/s verdi. Decode yakındı, çünkü token başına 91 ms'nin 87'si zaten ölçülmüştü. TTFT tahminden %25 uzun çıktı ama aralığın içinde kaldı; 11.8 s'nin neredeyse tamamı modellenmişti. Bu model v1.1'in kalibrasyonuna dahil, dolayısıyla örnek yeni bir modeldeki doğruluğu değil, aritmetiği gösteriyor. Bu modelle kalibre edilmemiş olan v1.0 ise 8.6 s veriyor (Ek C).

### 7.7. Tahmin modeli nerede tahmin vermez? {#applicability}

Denklemler, bir isteğin ağırlıklarını ve önbelleğini TP'ye eşit böler, bunları cihazın kendi belleğinden okur ve pipeline aşamalarından sırayla geçer. Gezgin'deki 158 satırın altısı bu tanıma uymuyor ve uzun prompt tahmini göstermiyor:

| Neden | Satırlar |
| --- | --- |
| Modelin bir kısmı ana sistem belleğinden okunuyor | İkisi de tek RTX PRO 6000 üzerinde: Qwen4-35B-A3B BF16 ve Qwen3.8-Flash-Next NVFP4 |
| Uzmanlar bütün olarak farklı cihazlara yerleştiriliyor (uzman paralelliği) | Sekiz Spark'ta 256K bağlamla GLM-5.2; B300'de EP4 ile Step-5-Preview; DP4 ile Step-5-Preview (650 GB'lık checkpoint'in, her biri tek bir GPU'da duran dört tam kopyası olamaz) |
| Kayıtlı ağırlık formatı ölçülen hızla çelişiyor | Muse-Glimmer-30B, yayımlanan SGLang satırı (Bölüm 5.2); tahmin yeni BF16 satırında veriliyor |

Bazı satırlar ise bir koşulla birlikte gösteriliyor; koşul, Gezgin'deki tahmin hesaplayıcısının yanındaki bilgi işaretinde yazıyor: koşu ağırlık formatını kaydetmediği için BF16 varsayıldı; veri paralel bir dağıtımda isteği tek bir kopyanın karşıladığı varsayılıyor; arama tablolarının süresi hesaba katılmıyor; seyrek attention bir kernel izini değil, yapılandırmayı izliyor.

### 7.8. Neden bu tür bir model? {#why-grey-box}

Sistem tanılama (system identification) terimleriyle bu bir **gri kutu (grey-box) modeldir** ([Bohlin, 2006](https://link.springer.com/10.1007/1-84628-403-1)): yapısı temel ilkelerden gelir, birkaç parametresi ölçümlerle kalibre edilir.

- **Tamamen analitik bir model** yalnızca teknik belgelere ve model boyutlarına ihtiyaç duyar ve donanımın ne yapabileceğini anlatır. Bütün payları 1 aldığımızda, ölçülen referansı koruyarak, bizim modelimiz ilk grupta yaklaşık beş kat, ikincisinde 2.4 kat saptı (Bölüm 9.8 ve 10.5).
- **İşlem düzeyinde bir simülatör,** hedef cihazın profili çıkarılarak elde edilen daha ayrıntılı süre verilerini kullanır. [Vidur](https://arxiv.org/abs/2405.05465) her işlemin profilini çıkarıp tüm zamanlayıcıyı yeniden yürütür; kendi değerlendirmesinde gecikme hatası %9'un altındadır. [AIConfigurator](https://arxiv.org/abs/2601.06288) analitik yapıyı, ölçülmüş işlemlerden oluşan bir veri tabanıyla birleştirir. İkisi de her hedef cihazın profilini ister.
- **Yalnızca ölçümlere dayanan bir regresyonun** eğiminin başka bir modelde tutmasını beklemek için bir neden yoktur. En basiti, prompt token'ı başına sabit bir süre, karşılaştırma yöntemlerimizden biri ve TTFT'de tahmin modeli kadar iyi sonuç verdi.

Bunların arasında başka analitik çerçeveler var. [GenZ](https://arxiv.org/abs/2406.01698) çıkarım platformlarını modeller ve donanım üzerinde doğrulanmıştır; [LIFE](https://arxiv.org/abs/2508.00904) donanım özelliklerinden tahmin üretir. Analitik yapıyı ölçülmüş makine parametreleriyle birleştirmek performans mühendisliğinde eskiden beri uygulanan bir yöntemdir ([Hoefler ve arkadaşları, 2011](https://doi.org/10.1145/2063348.2063356); [Treibig ve Hager](https://arxiv.org/abs/0905.0792)). Kalibrasyondan geriye kalan hatayı model uyuşmazlığı (model discrepancy) olarak ele almak da bilgisayar modellerinin kalibrasyonunda standarttır ([Kennedy ve O'Hagan, 2001](https://doi.org/10.1111/1467-9868.00294)). Bizde bu rolü hata aralıkları üstleniyor.

**Neyi ödünç aldık, neyi biz seçtik?** Mekanizmalar ve sayım formülleri yerleşik bilgidir. Referanstan fark alma, pay sınıfları, referans derlemenin seçimi, ortak spekülatif düzeltme ve aralık kuralları bu çalışmanın seçimleridir.

**İyi bir uyum neyi gösterirdi?** Yalnızca toplamların tuttuğunu. Kernel'ler ve zamanlayıcılar sürekli değişiyor: yineleme düzeyinde batch oluşturma ([Orca](https://www.usenix.org/conference/osdi22/presentation/yu)), sayfalı önbellekler ([PagedAttention](https://arxiv.org/abs/2309.06180)), ön ek paylaşımı ([SGLang](https://arxiv.org/abs/2312.07104)) ve attention kernel'leri ([FlashAttention-2](https://arxiv.org/abs/2307.08691), [FlashAttention-3](https://arxiv.org/abs/2407.08608), [FlashInfer](https://arxiv.org/abs/2501.01005)) burada kalibre edilen payların hepsini değiştirir.

### 7.9. Dış kaynaklar ve ağırlıkları {#sources}

| Kaynak | Ne sağlıyor? | Nasıl kullanılıyor? |
| --- | --- | --- |
| Cihazların teknik belgeleri | bellek, bant genişliği, tepe değerler | sabit girdiler |
| Sabitlenmiş sürümlerdeki model yapılandırmaları ve checkpoint dosya listeleri | model boyutları, önbellek geometrisi, dosya boyutları | sabit girdiler (Ek A) |
| DGX Spark ölçümlerimiz | uzun prompt'larda TTFT ve decode, sayaçlar | kalibrasyon ve değerlendirme (Bölüm 8–11) |
| [NVIDIA'nın performans verileri](https://developer.nvidia.com/search-data/nv_inference_benchmark.json) üzerinden [SemiAnalysis InferenceX](https://github.com/SemiAnalysisAI/InferenceX) | B300 ve RTX PRO 6000'de 8K token'da TTFT | diğer cihazlardaki prefill için bir karşılaştırma (Bölüm 13.1) |
| [llama.cpp DGX Spark benchmark'ları](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) | aynı çipte 0–32K bağlamda decode | önbellek okuma payının başka bir motorla kontrolü (Bölüm 9.2) |
| [NVIDIA SPEED-Bench](https://huggingface.co/datasets/nvidia/SPEED-Bench) | uzun, gerçek belgeler ([makale](https://arxiv.org/abs/2604.09557)) | belge prompt'larının kaynağı (Bölüm 8.2) |
| [TensorRT Edge-LLM benchmark'ları](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html) | Spark ve Thor'da bileşen süreleri | bağlam bilgisi |

Bir tahmine sayı olarak yalnızca teknik belgeler, model dosyaları ve kendi ölçümlerimiz girer.

---

## Kısım II — Ölçümler ne gösteriyor? {#part-evidence}

---

## 8. Ölçüm yöntemi ve veriler {#measurements}

### 8.1. İki ölçüm grubu {#timeline}

| | İlk grup | İkinci grup |
| --- | --- | --- |
| Ölçüm tarihi | 1–7 Aralık 2026 | 9–15 Aralık 2026; bir yapılandırma 30 Kasım'da |
| Yapılandırmalar | biri yoğun altı modelin on yapılandırması | üçü yoğun, başka dokuz modelin on yapılandırması |
| Prompt'lar | dolgulu, teknik belge, kod | dolgulu; T9 dışında her yapılandırmada yaklaşık 16K–18K token'lık bir teknik belge |
| Amacı | tahmin modelini kurmak ve v1.0'ı kalibre etmek | v1.0'ı kalibrasyonunda kullanılmayan modellerde test etmek, ardından ilk grupla birlikte v1.1'i kalibre etmek |

### 8.2. Her ölçüm nasıl yapıldı? {#measurement-method}

Bütün ölçümleri açık kaynaklı [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark) ile, motorun OpenAI uyumlu uç noktası üzerinden aldık. Token sayıları motorun kendi sayımıdır.

**Gezgin satırları, yani referanslar.** Standart taramada 1, 2, 4, 8, 16, 32 ve 64 kullanıcıyla kapalı çevrim; düzey başına on tur, aracın 100 konusundan kısa prompt'lar, 128 token'lık yanıtlar.

**Uzun prompt hücreleri.** Tek kullanıcı, hücre başına iki veya üç istek; ortalamaları veriyoruz. Yalnızca TTFT'yi ölçen hücreler 16 token, decode'u ölçen hücreler 256 token yanıt ister. Üç tür prompt var:

- **Dolgulu prompt'lar.** Aracın 100 sorusundan biri, ardından "Background notes (for reference only):" satırı, sonra hedef uzunluğa ulaşana kadar rastgele sırayla aracın soruları. Soruların toplamı yaklaşık 7K token; daha uzun prompt'lar bunları yeni bir sırayla tekrarlıyor. Model ilk soruyu yanıtlıyor. Bütün tahminlerin referans iş yükü budur: doğal bir metin değil, benchmark'ın kendi içeriğinin uzatılmış hâli.
- **Teknik belgeler.** İlk grupta birkaç uzunlukta; ikinci grupta T9 dışında her yapılandırmada yaklaşık 16K–18K token'lık bir belge. [SPEED-Bench](https://huggingface.co/datasets/nvidia/SPEED-Bench)'in uzun girdi kümelerinden ve kamu malı kitaplardan alınmış uzun metinler; bölüm bölüm özetlenmesi ve verilen bütün sayıların korunması isteniyor.
- **Kod** (yalnızca ilk grup). Yaklaşık 1K token'da, bir kaynak dosyanın ortasını tamamlama.

**Ön-ek önbelleğinin etkisini dışarıda tutmak.** Ön-ek önbelleği, gerçek kullanımda olduğu gibi açık kalıyor. Her uzun prompt isteği kendine özgü bir etiketle başlıyor ve dolgusu yeniden çekiliyor; böylece hiçbir istek, önceki bir istekle sohbet şablonunun açılış token'larından fazlasını paylaşmıyor. Motorların önbellek ve spekülasyon sayaçlarını her hücreden önce ve sonra okuyoruz.

### 8.3. İlk ölçüm grubu {#spark-campaign}

Buradaki yapılandırmalar, Gezgin'in yakın tarihli satırlarının yayımlanan çalıştırma ayarlarıyla yeniden başlatılmış hâlleri; bunlara yoğun modelin iki yeni derlemesi ve Gezgin'de karşılığı bulunmayan bir model sürümü eklendi. Aynı türden çok sayıda modeli kapsamak yerine 2026'nın attention tasarımlarını kapsayacak şekilde seçtik:

| Yapılandırma | Tür | Attention | Referans |
| --- | --- | --- | --- |
| Qwen3.8-27B NVFP4, 1× Spark, SGLang, DFlash2 | yoğun | hibrit doğrusal, her 4 katmandan 1'i tam | Gezgin satırı |
| Qwen3.8-27B NVFP4, 1× Spark, vLLM v0.32 | yoğun | hibrit doğrusal | Gezgin satırı |
| Qwen3.8-27B NVFP4 ve FP8, 1× Spark, vLLM v0.34 | yoğun | hibrit doğrusal | kendi 128 token hücreleri |
| Qwen3.8-Flash-Next NVFP4, 1× Spark, SGLang, MTP | MoE | doğrusal, indeksli seyrek | Gezgin satırı |
| Inkling-2-Mini MXFP8, 1× Spark, vLLM, DSpark | MoE | kayan pencere, bir kısmı tam | Gezgin satırı |
| MiMo-V2.6-Flash-RL FP4, 2× Spark TP2, vLLM, DFlash | MoE | kayan pencere, bir kısmı tam | ilk grupla birlikte ölçülen Gezgin satırı |
| MiMo-V2.6-Flash-RL FP4, 4× Spark TP4, vLLM, DFlash | MoE | kayan pencere, bir kısmı tam | ilk grupla birlikte ölçülen Gezgin satırı |
| MiniMax-M3.1-Flash NVFP4, 4× Spark TP4, vLLM, DSpark | MoE | indeksli seyrek | Gezgin satırı |
| DeepSeek-V4.1-Flash-1017 FP8, 4× Spark TP4, vLLM, DSpark | MoE | sıkıştırılmış ve seyrek | yok; yalnızca kendi hücreleri arasındaki farklarla hesaba giriyor |

Referans olarak kullandığımız Gezgin satırları, uzun hücrelerden yaklaşık bir hafta ile dört ay önce aynı çalıştırma ayarlarıyla ölçülmüştü. İki MiMo yapılandırmasının referansı ise ilk grubun kendi 128/128 koşuları; bunlar da Gezgin'de ayrı satırlar.

Taslak yöntemlerini (DFlash, DSpark, MTP) Bölüm 9.3'te anlatıyoruz. Her koşunun başlatma kaydından alınan ayarları:

<!-- SOFTWARE_TABLE -->

| Yapılandırma | Motor | KV cache | Prefill parçası (token) | Bellek payı | Spekülasyon |
| --- | --- | --- | ---: | ---: | --- |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | SGLang geliştirme derlemesi | FP8 | 8,192 | 0.5 | DFlash2, 8 taslak token |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | SGLang geliştirme derlemesi | BF16 (auto) | 4,096 | 0.85 | MTP, 3 taslak token |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | vLLM geliştirme derlemesi | FP8 | 8,192 | 0.8 | DSpark, 7 taslak token |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | vLLM geliştirme derlemesi | FP8 | varsayılan | 0.85 | DFlash, 7 taslak token |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | vLLM geliştirme derlemesi | FP8 | varsayılan | 0.78 | DFlash, 7 taslak token |
| Inkling-2-Mini MXFP8, vLLM, DSpark | vLLM geliştirme derlemesi | BF16 (auto) | varsayılan | 0.75 | DSpark, 7 taslak token |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | vLLM geliştirme derlemesi | BF16 (auto) | 8,192 | 0.8 | DSpark, 5 taslak token |
| Qwen3.8-27B NVFP4, vLLM v0.32 | vLLM 0.32.0 | BF16 (auto) | varsayılan | 0.7 | yok |
| Qwen3.8-27B NVFP4, vLLM v0.34 | vLLM 0.34.0 | BF16 (auto) | 8,192 | 0.5 | yok |
| Qwen3.8-27B FP8, vLLM v0.34 | vLLM 0.34.0 | BF16 (auto) | 8,192 | 0.5 | yok |

<!-- /SOFTWARE_TABLE -->

“Auto”, modelin aktivasyon türü olan BF16'yı belirtir; bu, adım başına okunan önbellek baytını iki katına çıkarır. “Varsayılan”, koşuda prefill bütçesi ayarlanmadığını ve motorun kendi değerinin kaydedilmediğini gösterir; tahmin modeli orada 8,192 token varsayar. TP4'te MiMo'da dört Spark'tan biri her oturumda aynı motor imajının farklı bir derlemesini çalıştırdı.

**Neyi test ettik?** Her test, 128/128 protokolünün sabit tuttuğu bir şeyi değiştiriyor:

| Test | Ayarlar | Ne için kullanılıyor? |
| --- | --- | --- |
| Farklı uzunluklarda prefill | tek kullanıcı; 1K–64K token; 16 token'lık yanıtlar | prefill payları |
| Uzun bağlamda decode | 1K ve 32K'da tek kullanıcı; 256 token'lık yanıtlar; spekülasyon kapalı | önbellek okuma payları |
| Spekülasyon açık ve kapalı | taslak çıkarılarak yeniden başlatma | taslağın net kazancı |
| Farklı uzunluklarda kabul | spekülasyon açık; 1K–64K; sayaçlar okunuyor | çevrim başına üretilen token |
| ~1K'da prompt türleri | dolgulu, belge, kod | oranın içeriğe ne kadar bağlı olduğu |
| TP2 ve TP4 | iki ve dört Spark'ta aynı model ve çalıştırma ayarları | net ölçekleme |
| Birlikte gelen istekler | dört kullanıcı × 16K; sekiz kullanıcı × 8K | karşılıklı yavaşlama; tahmin modelinde kullanılmıyor |
| Referans kontrolleri | benzersiz ön ekli 128 token hücreleri; bir ve sekiz kullanıcıyla Gezgin protokolü | uzun hücrelerin satırlarla ilişkisi |

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-coverage.svg' | relative_url }}" alt="On yapılandırma ile on iki prompt uzunluğu sütunundan oluşan bir ızgara; her hücre spekülasyon açık, kapalı veya iki durumda da ölçüldüğünü, kayıtlı bir nedenle dışarıda bırakıldığını ya da sonucu olmadığını gösteriyor" width="820"/></p>
<sub><i>Şekil 14: İlk ölçüm grubunda yapılandırma, prompt türü ve uzunluğa göre ölçülenler.</i></sub>

**Önbellek isabetleri.** Sayaçlara göre prompt token'larının bütün hücreler toplamında %3'ü, tek tek hücrelerde %0–27'si önbellekten karşılandı. Sayaçlar ölçülmeyen yoklama isteklerini de içeriyor, bu yüzden isabetleri ölçülen isteklere tek tek dağıtamıyoruz. 2 Aralık'ta farklı uzunluklarda kabulü ölçtüğümüz serinin dokuz hücresinde bu oran %6–27'ydi; sayaçlarını kullanıyor, sürelerini kullanmıyoruz. TP4'teki MiMo'da 16K'da, %27 isabetli kabul hücresinde ilk token 5.39 s sürdü; aynı gün ölçülen ve kullandığımız prefill hücresinde ise %7 isabetle 5.36 s.

**Bellek koruması.** 32K token'da sekiz kullanıcılı ilk hücreler, 1.2 milyon token'lık önbellek havuzunun yalnızca yaklaşık 2 GB'ına ihtiyaç duyuyordu. Yine de ana sistemin belleğini tükettiler ve Spark yanıt vermez oldu. Test düzeneği artık motorun havuzunu ve ana sistemin boş belleğini okuyor, boş bellek 14 GiB'ın altındaysa çok kullanıcılı uzun hücreleri atlıyor, 6 GiB'ın altına inerse hücreyi durduruyor. Qwen3.8-27B'nin spekülasyonsuz vLLM derlemeleri de 32K–64K token'da bir Spark'ı üç kez, günlüklerde hiçbir hata bırakmadan yanıt vermez hâle getirdi. Bu derlemelerin dolgulu 64K hücresi bu yüzden yok.

**Yavaş sonuçların denetimi.** Yavaş bir ölçüm bir payı düşürür ve ona dayanan bütün tahminleri kötümser yapar. Bu nedenle kalibrasyon aracı, şunlardan herhangi birine göre %10'dan fazla yavaş olan her sonucu işaretliyor: kendi sınıfı, modelinin en hızlı derlemesi, yapılandırmasının geri kalanı veya kendi kısa prompt decode'u artı modellenen önbellek okuması. Eşik, oturum içindeki olağan farkın üzerinde, oturumlar arasındaki farkın altında. Her işaret için bir neden ve alınan önlem kaydediliyor. İşaretlenmek dışarıda bırakılmak demek değil: yalnızca yavaş noktaları silmek tahminleri bu kez ters yönde yanlı kılardı. TTFT'leri bir başlatmanın ardından gelen ilk isteklerden alındığı için dört hücreyi dışarıda bıraktık (1K'da Inkling-2-Mini'nin iki hücresi; 1K ve 4K'da spekülasyonsuz Qwen3.8-Flash-Next'in iki hücresi). Yavaş ilk istekler her yerden çıkarılınca puanların nasıl değiştiği Bölüm 9.7'de.

### 8.4. Ölçümler ne kadar değişken? {#variation}

Her hücrede iki veya üç istek var. Tablo en hızlı ile en yavaş arasındaki farkı veriyor:

<!-- SPREAD_TABLE -->

| Yapılandırma | Hücre sayısı | Hücre başına istek | TTFT maks. ÷ min., dolgulu (medyan) | TTFT maks. ÷ min., belge ve kod (medyan) | ITL maks. ÷ min. (medyan) | TTFT farkı en büyük hücre |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 19 | 2–3 | ×1.02 | ×1.20 | ×1.22 | ×1.41 (gerçek belge, 1,008 token, spekülasyon açık) |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 25 | 2–3 | ×1.06 | ×1.14 | ×1.11 | ×10.93 (dolgulu, 4,030 token, spekülasyon kapalı; TTFT kalibrasyon ve doğrulama dışında) |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 10 | 2 | ×1.02 | — | ×1.08 | ×1.50 (dolgulu, 1,014 token, spekülasyon kapalı) |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 23 | 2–3 | ×1.02 | ×1.19 | ×1.27 | ×1.74 (dolgulu, 994 token, spekülasyon kapalı) |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 21 | 2–3 | ×1.02 | ×1.22 | ×1.30 | ×2.19 (gerçek belge, 941 token, spekülasyon açık) |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 7 | 2 | ×1.03 | — | ×1.05 | ×2.44 (dolgulu, 1,016 token, spekülasyon kapalı; TTFT kalibrasyon ve doğrulama dışında) |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | 7 | 2–3 | ×1.02 | ×1.24 | ×1.05 | ×1.95 (gerçek belge, 909 token, spekülasyon açık) |
| Qwen3.8-27B NVFP4, vLLM v0.32 | 7 | 3 | ×1.01 | ×1.13 | ×1.00 | ×1.37 (gerçek belge, 3,826 token, spekülasyon kapalı) |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 10 | 3 | ×1.02 | ×1.14 | ×1.00 | ×1.32 (gerçek belge, 33,683 token, spekülasyon kapalı) |
| Qwen3.8-27B FP8, vLLM v0.34 | 8 | 3 | ×1.02 | ×1.15 | ×1.00 | ×1.28 (gerçek belge, 33,684 token, spekülasyon kapalı) |
| **Tümü** | | | **×1.02** | **×1.15** | | |

<!-- /SPREAD_TABLE -->

Bazı yapılandırmaları birden fazla oturumda da ölçtük. Bir ölçümün tekrar sayılması için checkpoint'in, konteyner imajının, başlatma ve cihaz ayarlarının aynı olması gerekir. Farklı bir imaj, motor sürümü, güç modu veya saat hızı sınırı başka bir yapılandırmadır ve etkisi ölçüm değişkenliği sayılmaz. Bu tekrarlardan:

| Büyüklük | Hücre içinde | Oturumlar arasında | Yorumladığımız en küçük fark |
| --- | --- | --- | --- |
| TTFT, 4K token ve üzeri dolgulu prompt'lar | yaklaşık %1 | tekrarların çoğunda %5'in altında; bir başlatma %12–14 daha yavaş | yaklaşık %5 |
| TTFT, 1K ve 128 token'lık prompt'lar | %2–6 | 128 token hücrelerinde yaklaşık %2 | yaklaşık %15 |
| Standart decode, token başına süre | %0.2 | günler arasında %4'e kadar | yaklaşık %4 |
| Spekülatif decode, token başına süre | dolguluda %12, belgelerde %21 | %1–16 | yaklaşık %20 |

Bunun çoğunu üç mekanizma açıklıyor:

- **Saat hızı ve güç.** Ayarlar sabitken bile sürücü GPU'nun saat hızını yüke, sıcaklığa ve güce göre değiştirir. Varsayılan ayarlardaki bir DGX Spark yaklaşık 0.6 ile 3.0 GHz arasında çalışıyor; sayaçları da ağır yük altında sürenin büyük kısmını güç sınırında geçirdiğini gösteriyor ([NVML clock event reasons](https://docs.nvidia.com/deploy/nvml-api/group__nvmlClocksEventReasons.html)). [Jetson Thor](https://docs.nvidia.com/jetson/archives/r39.2.1/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonThor.html) da kendi güç modu içinde aynı şekilde davranıyor. NVIDIA'nın [ölçüm yönergeleri](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_performance_measurement_methodology_guidelines.html), varsayılan güç ayarlarında sonuçların sabitlenmiş saat hızlarına göre daha çok değiştiğini belirtiyor. Bundan prefill, decode'a göre çok daha fazla etkileniyor.
- **Isınma.** 137 hücrenin 12'si MoE modellerinde olmak üzere 13'ünde, diğerlerinden 1.2 ila 11 kat yavaş bir istek var. Bu hücreler neredeyse her zaman bir başlatmadan sonraki ilk hücre.
- **İçerik.** Spekülatif decode, üretilen metne göre değişir.

Oturumlar arasında üç durumda fark %5'i aştı. SGLang üzerinde Qwen3.8-27B, 16K ve 64K'da ilk oturumda 10.2 s ve 54.2 s, ikincisinde 9.0 s ve 48.3 s sürdü. 47.7 GiB'lık embedding tablosunu diskte tutan Qwen3.8-Flash-Next'in bir 4K hücresinde üç isteğin ikisi yavaştı. TP4'te MiMo ise 4K'da 1.68 s ve 1.46 s verdi.

Uzun prompt TTFT'sinde tahmin modelinin hataları bu değişkenliğin birkaç katı. Standart decode'da ikisi yaklaşık aynı büyüklükte; spekülatif aralığın büyük kısmı ise iki veya üç isteğin gürültüsü. Aralıklar bu değişkenliği bir kez içeriyor, ayrıca onun için genişletilmiyor. Bu çalışmada, [Kalibera ve Jones](https://doi.org/10.1145/2464157.2464160) ile [Hoefler ve Belli](https://doi.org/10.1145/2807591.2807644)'nin yaklaşımına uyarak, tablonun son sütunundan küçük hiçbir farktan sonuç çıkarmıyoruz.

### 8.5. Bir referans hangi koşullarda ölçüldü? {#matched-anchors}

Bir satırın 128 token TTFT'sinde kısmen ön-ek önbelleğinden karşılanmış prompt'lar bulunabilir; prompt'ları da adlarının söylediğinden kısadır. Uzun hücrelerle aynı oturumda, aynı derlemeyle ölçülen benzersiz ön ekli bir 128 token hücresi farkı gösteriyor:

<!-- BRIDGE_TABLE -->

| Yapılandırma | Yayımlanan satır | Gezgin protokolü, ilk grupla birlikte | Benzersiz ön ekli 128 token hücresi | Benzersiz ön ekli ÷ referans |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 302 ms | — | 334 ms | ×1.11 |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 378 ms | 386 ms | 499 ms | ×1.29 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 303 ms | 265 ms | 407 ms | ×1.54 |
| Qwen3.8-27B NVFP4, vLLM v0.32 | 155 ms | — | 178 ms | ×1.15 |

<!-- /BRIDGE_TABLE -->

Benzersiz ön ekli hücreler referanslardan %11–54 daha uzun sürdü. MiMo'da Gezgin'in kendi protokolünü yeniden çalıştırdığımızda ise sonuçlar yayımlanan satırlardan en fazla %13 farklıydı. Tek Spark'ta farkın çoğunu prompt uzunluğu açıklıyor: protokolün prompt'ları 61–74, benzersiz ön ekliler 133–140 token sayıldı. MiMo'da açıklanamayan kısım daha büyük; bunun nedeni önbellekten yararlanma olabilir.

Tahmin modeli her referansı ölçüldüğü gibi alıyor ve 128 token sayıyor. Kalibre edilen prefill hızlarında eksik 60 token yaklaşık 15–30 ms eder. Bölüm 9.9'da TTFT puanlarını, benzersiz ön ekli hücreleri referans alarak tekrarlıyoruz.

### 8.6. İkinci ölçüm grubu {#test-set}

Modelleri üç kurala göre seçtik: hiçbiri ilk grupta yok; her birinin yayımlanmış bir DGX Spark satırı var; hepsi birlikte yöntemin iddia ettiği kapsamı karşılıyor. Yeni modellere öncelik verdik.

| | Karşılık geldiği Gezgin satırı | Kapsadığı durum |
| --- | --- | --- |
| T1 | Gemma-4-31B NVFP4, 1× Spark, vLLM | yoğun, 1,024'lük kayan pencere |
| T2 | Qwen3-4B NVFP4, 1× Spark, vLLM | yoğun, yalnızca tam attention |
| T3 | Muse-Glimmer-30B, 1× Spark, SGLang | yoğun, 2,048'lik kayan pencere, BF16 |
| T4 | Gemma-4-26B, 1× Spark, vLLM, MTP | MoE, 1,024'lük kayan pencere, FP16, spekülatif |
| T5 | Qwen3.6-35B-A3B FP8, 1× Spark, vLLM, MTP | MoE, doğrusal hibrit, spekülatif |
| T6 | gpt-oss-120b MXFP4, 1× Spark, vLLM | MoE, 128'lik kayan pencere |
| T7 | Gemma-4-31B NVFP4, 2× Spark TP2, vLLM | T1'in modeli, iki Spark'ta |
| T8 | Qwen3.5-397B-A17B INT4, 4× Spark TP4, vLLM | MoE, doğrusal hibrit, dört Spark |
| T9 | GLM-5.3-Flash FP8, 4× Spark TP4, SGLang, DFlash2 | MoE, doğrusal ve indeksli seyrek, spekülatif |
| T10 | Qwen3-Coder-30B-A3B NVFP4, 1× Spark, vLLM | MoE, yalnızca tam attention |

T1 ile T7 aynı modeldir ve model başına verilen her değerde tek model sayılır. Bu küme, yöntemin bu seçimdeki modellere nasıl aktarıldığını gösterir. Motor, format ve attention birlikte değiştiği için tek bir özelliğin etkisini ayırmaz.

**Yapılandırma başına tek oturum,** Gezgin'in varsayılanları olan FP8 önbellek ve 8,192 token'lık parçalarla:

- **Referans:** Gezgin protokolü, tek kullanıcı ortalaması. Bu koşuların her biri artık birer Gezgin satırı.
- **Köprü ölçümü:** benzersiz ön ekli, 128 token'lık bir prompt.
- **Dolgulu hücreler:** nominal 1K, 4K, 16K ve 32K token, MoE modellerinde ayrıca 64K; hücre başına üç istek ve tam 256 çıktı token'ı. Yoğun modeller 32K'da duruyor, çünkü ilk grupta 64K'lık yoğun prefill Spark'ları dondurmuştu. Bu nedenle bu gruptaki yoğun modellerin 32K'nın ötesinde ölçümü yok.
- **Tek bir teknik belge:** T9 dışındaki her yapılandırma için yaklaşık 16K–18K token.
- **T4 ve T5 için** ayrıca spekülasyon olmadan yeniden başlatma ve 1K, 16K, 32K, 64K hücrelerinin tekrarı.

T9'u 30 Kasım'da 1K, 8K ve 32K token'da, 1,024 token'lık yanıtlarla ölçtük; tahminlerinde bu yanıt uzunluğunu kullanıyoruz.

| | Motor | Bellek payı | Spekülasyon | Checkpoint sürümü |
| --- | --- | ---: | --- | --- |
| T1 | vLLM, topluluk gecelik derlemesi 0.30.1rc1 | 0.5 | yok | `254f13461ffb` |
| T2 | vLLM 0.34.0 | 0.4 | yok | `7009563e02c4` |
| T3 | SGLang 0.5.20 | 0.5 | yok | `1297fd7dfeac` |
| T4 | vLLM 0.34.0 | 0.6 | MTP, 3 token | `4d7ae4984b7d` |
| T5 | vLLM 0.22.1 | 0.4 | MTP, 3 token | `c653bba46dfa` |
| T6 | vLLM 0.34.0 | 0.7 | yok | `b5c939de8f75` |
| T7 | vLLM, topluluk gecelik derlemesi 0.30.1rc1, TP2 | 0.5 | yok | `254f13461ffb` |
| T8 | vLLM 0.34.0, 200G switch üzerinden TP4 | 0.8 | yok | `5d1728a2094d` |
| T9 | SGLang, TP4; derleme kaydedilmedi | kaydedilmedi | DFlash2, 7 token | `eb9eb208eb0d` |
| T10 | vLLM 0.34.0 | 0.6 | yok | `c24333e4f026` |

**Bu ölçümler hakkında bilinmesi gerekenler:**

- **Hepsi normal hızda çalıştı.** Bazı Spark'lar bir donmadan toparlandıktan sonra, hata bildirmeden normalden iki ila üç kat yavaş çalışıyordu. Bu durumda ölçülen beş yapılandırmayı, hesaplama ve bellek hızını önce kontrol ettiğimiz Spark'larda baştan sona yeniden ölçtük. Yalnızca bu koşuları kullanıyoruz.
- **Hiçbir prompt ön-ek önbelleğinden gelmiyor.** Aracın güncel sürümü her prompt'u benzersiz bir etiketle başlatıyor. Referanslarda 86–140 prompt token'ı sayıldı.
- **Hiçbir hücreyi dışarıda bırakmadık.** Bir hata, kısa kalan bir yanıt, bir düğümün çökmesi veya prompt token'larının %5'inden fazlasının önbellekten gelmesi dışarıda bırakma nedeni olurdu.

---

## 9. İlk ölçüm grubu: davranış ve v1.0'ın puanları {#first-batch}

Bölüm 9.1–9.5, ilk grubun ölçümlerini aktarıyor. Bölüm 9.6–9.9 ise bu veriler üzerine kurulan v1.0'ın, verinin bir kısmı kalibrasyon dışında tutulduğunda nasıl puan aldığını gösteriyor.

### 9.1. Prefill {#measured-prefill}

Prompt uzunluğuna göre TTFT, satırın spekülasyon ayarıyla yapılan tekrarların ortalamaları:

<!-- PREFILL_TABLE -->

| Yapılandırma | 128 (referans) | 1K | 4K | 16K | 32K | 64K | 4K TTFT'sinde referansın payı |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2, spekülasyon açık | 0.23 s | 0.50 s | 1.88 s | 9.57 s | 22.80 s | 51.23 s | 12% |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP, spekülasyon açık | 0.30 s | 0.66 s | 2.27 s | 7.18 s | 14.69 s | 29.21 s | 13% |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark, spekülasyon açık | 0.49 s | 0.62 s | 1.69 s | 7.08 s | 13.59 s | 27.85 s | 29% |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash, spekülasyon açık | 0.39 s | 0.74 s | 2.42 s | 10.39 s | 22.64 s | 54.00 s | 16% |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash, spekülasyon açık | 0.26 s | 0.48 s | 1.57 s | 5.48 s | 11.40 s | 26.40 s | 17% |
| Inkling-2-Mini MXFP8, vLLM, DSpark, spekülasyon açık | 0.36 s | — | 2.68 s | 5.79 s | 12.32 s | 26.53 s | 13% |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 0.12 s | 0.32 s | 1.29 s | 5.79 s | 13.39 s | — | 10% |
| Qwen3.8-27B FP8, vLLM v0.34 | 0.17 s | 0.48 s | 1.83 s | 7.96 s | — | — | 9% |

<!-- /PREFILL_TABLE -->

- **TTFT, 4K token'dan itibaren genel olarak uzunlukla orantılı büyüyor.**
- **Yoğun 27B modelin eğrisi yukarı kıvrılıyor,** çünkü tam attention katmanları karesel terimlerini ekliyor. SGLang derlemesinde her ek prompt token'ı 128 ile 1K arasında 0.30 ms, 1K ile 4K arasında 0.45 ms, 4K ile 16K arasında 0.63 ms, 16K ile 32K arasında 0.81 ms, 32K ile 64K arasında 0.87 ms tuttu.
- **MiniMax-M3.1-Flash ve Qwen3.8-Flash-Next'te eğri neredeyse düz,** 4K'dan 64K'ya prompt token'ı başına yaklaşık 0.40–0.46 ms. Pencereli katmanlarının yanında bazı tam attention katmanlarını da tutan MiMo derlemeleri ve Inkling-2-Mini'nin eğrisi de yukarı kıvrılıyor.
- **128 token'dan yapılan iki kestirme hesap da tutmuyor.** Yoğun 27B modelde 4K için, 128 token TTFT'sini uzunlukla ölçeklemek 7.4 s verir, yani ölçümün dört katını. Aynı değeri korumak ise 0.23 s, yani ölçümün sekizde birini verir.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-ttft-vs-length.svg' | relative_url }}" alt="128'den yaklaşık 74K token'a kadar prompt uzunluğuna göre TTFT'yi gösteren, log-log eksenli on panel; TTFT her yapılandırmanın ölçülen uzunlukları boyunca artıyor, 64K'da ölçülen yapılandırmalar orada yaklaşık 25 ile 60 saniye sürüyor" width="820"/></p>
<sub><i>Şekil 15: DGX Spark'ta prompt uzunluğuna göre ölçülen tek kullanıcı TTFT'si, yapılandırma başına bir panel. Dolu işaretler dolgulu prompt'ları, içi boş işaretler belge ve kodu gösterir; mavi spekülasyon kapalı, turuncu açık; gri işaretler diğer yapılandırmalar.</i></sub>

**Yoğun prefill için referans derleme.** Qwen3.8-27B'nin spekülasyonsuz vLLM v0.34 derlemesi, spekülatif SGLang derlemesinden 1.46–1.70 kat hızlı prefill yapıyor: 32K'da 22.8 s'ye karşı 13.4 s. İkisi farklı NVFP4 checkpoint'leri sunuyor (26.4 ve 21.9 GB); yani farkın içinde motor, spekülasyon ve checkpoint etkileri birlikte var. vLLM derlemesi belgelerde de en uzun prompt'a kadar önde:

| Derleme | 17,854 token | 36,889 token | 74,520 token |
| --- | --- | --- | --- |
| NVFP4, vLLM v0.34 | 6.42 s | 15.4 s | 39.1 s |
| FP8, vLLM v0.34 | 8.61 s | 19.8 s | 48.3 s |
| NVFP4, SGLang, DFlash2 | 9.63 s | 22.7 s | 57.0 s |

İki vLLM derlemesi ağırlık formatlarını da ayırmamızı sağlıyor. 1K'dan 4K'ya artışın tamamını matris çarpımlarına yazarsak FP8, FP8 tepe değerinin yaklaşık %44'üne, NVFP4 ise FP4 tepe değerinin yaklaşık %30'una ulaşıyor. Tahmin modelinde iki ayrı yoğun pay bulunması bundan.

**Spekülasyonun prefill'e etkisi tutarlı değil.** Aynı uzunluklarda, spekülasyon açıkken TTFT ÷ kapalıyken TTFT:

<!-- SPEC_PREFILL_TABLE -->

| Yapılandırma | 1K | 4K | 16K | 32K | 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | ×1.14 | ×1.03 | ×1.07 | ×1.16 | ×1.07 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | — | — | ×0.97 | ×0.88 | ×1.03 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | ×0.85 | — | — | ×0.94 | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | ×0.94 | ×0.99 | ×1.40 | ×1.36 | ×1.32 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | — | ×1.15 | ×1.10 | — | ×0.95 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | — | — | — | ×0.97 | — |

<!-- /SPEC_PREFILL_TABLE -->

TP2'de MiMo'da TTFT 16K token'dan itibaren %32–40, Qwen3.8-27B'de ise %16'ya kadar daha yüksek; bu, taslağın kendi prefill'iyle uyumlu. 1'in altındaki oranlar, çoğu spekülasyonsuz hücrelerde olmak üzere istekler arasındaki farkları yansıtıyor. Etki tutarlı olmadığı için onu modellemiyoruz: her tahmin satırının spekülasyon ayarını koruyor, TTFT de yalnızca o ayarla ölçülmüş hücrelerde puanlanıyor.

### 9.2. Uzun bağlamda decode {#decode-at-depth}

Tek kullanıcı, spekülasyon kapalıyken, yaklaşık 1K token'lık ve yaklaşık 32K token'lık birer prompt'un ardından 256 token üretti. İki vLLM derlemesinde uzun prompt 36,889 token'lık bir belge, v0.32'de kısa prompt 958 token'lık bir koddur:

<!-- DECODE_DEPTH_TABLE -->

| Yapılandırma | KV cache (koşudaki) | 1K civarında ITL, spekülasyon kapalı | 32K civarında ITL, spekülasyon kapalı | Değişim | Modellenen KV okuma artışı |
| --- | --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | FP8 | 89.8 ms | 94.3 ms | +5.0% | +4.3 ms |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | BF16 | 59.0 ms | 59.7 ms | +1.2% | +0.4 ms |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | FP8 | 33.3 ms | 35.8 ms | +7.5% | +2.4 ms |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | FP8 | 37.7 ms | 38.8 ms | +2.9% | +1.7 ms |
| Inkling-2-Mini MXFP8, vLLM, DSpark | BF16 | 25.4 ms | 29.5 ms | +16.1% | +4.9 ms |
| DeepSeek-V4.1-Flash-1017 FP8, TP4, vLLM, DSpark | BF16 | 65.0 ms | 64.9 ms | −0.2% | +0.5 ms |
| Qwen3.8-27B NVFP4, vLLM v0.32 | BF16 | 106.1 ms | 111.9 ms | +5.5% | +9.7 ms |
| Qwen3.8-27B NVFP4, vLLM v0.34 | BF16 | 79.2 ms | 88.7 ms | +12.0% | +8.6 ms |
| Qwen3.8-27B FP8, vLLM v0.34 | BF16 | 124.6 ms | 135.5 ms | +8.7% | +9.7 ms |

<!-- /DECODE_DEPTH_TABLE -->

- **Küçük bir indeks okuyan modeller neredeyse hiç yavaşlamıyor** (Qwen3.8-Flash-Next, DeepSeek-V4.1-Flash); geometrileri de bunu öngörüyor.
- **Yoğun modeldeki yavaşlamayı önbelleğin hassasiyeti belirliyor.** BF16 önbellekli üç vLLM derlemesi 5.8–10.9 ms, FP8 önbellekli SGLang derlemesi 4.5 ms yavaşladı. Her koşunun gerçekten okuduğu baytlarla hesaplayınca, tutarlı çiftleri olan üç derleme bant genişliğinin birbirine yakın paylarını veriyor: 0.79–0.85.
- **Bir çift iki oturuma yayılıyor.** v0.32 hücreleri 3 ve 7 Aralık'ta ölçüldü; arada aynı derlemenin 128 token'daki adımı 3.9 ms kısalmıştı. Çift, ölçüldüğü hâliyle teknik belgedeki tam bant genişliğinin izin verdiğinden bile az yavaşladı; bu kayma düzeltilince 0.89 veriyor. Kalibrasyonda medyan kullanmamızın nedenlerinden biri bu: 15 yoğun çiftin medyanı, teknik belgedeki bant genişliğinin %89'u.
- **MoE decode'u, önbellek baytlarının açıkladığından daha fazla yavaşladı.** Kalibrasyonda kullanılan çiftlerde bu MoE modelleri, baytlarını tam bant genişliğinde okumanın gerektireceğinin 2.2–2.7 katı yavaşladı; medyan pay %39. İkinci grubun modelleri eklenince pay %82'ye çıkıyor. Demek ki düşük değer genel olarak MoE'ye değil, bu modellere aitti.

**Başka bir motorla kontrol.** llama.cpp'nin [yayımlanan tablosunda](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) gpt-oss-120b aynı çipte boş bağlamla 58.7 tok/s, 32K'da 42.8 tok/s veriyor; token başına 6.3 ms fark var. Varsayılan 16 bitlik önbelleğiyle bu, yaklaşık 0.70'lik bir paya karşılık geliyor ve burada MoE modelleri için kalibre ettiğimiz iki değerin arasına düşüyor: v1.0'da 0.39, v1.1'de 0.82. Başka bir motorun attention kernel'leri de başkadır. Bu kontrol, payın nereye kadar aktarılabileceğine bir sınır koyuyor, onu doğrulamıyor.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-decode-vs-context.svg' | relative_url }}" alt="Bağlama göre token başına süredeki yüzde değişimi gösteren on panel; çoğu 64K'ya kadar %10 içinde kalıyor, 16 bit önbellekli yoğun Qwen3.8-27B derlemeleri 74K token'lık belgelerde yaklaşık %16–27 artıyor" width="820"/></p>
<sub><i>Şekil 16: Spekülasyon kapalıyken, bağlama göre token başına decode süresinde ölçülen değişim; her yapılandırmanın en kısa bağlamlı hücresine göre.</i></sub>

### 9.3. Spekülatif Kod Çözme {#measured-speculation}

**1K token'da açık ve kapalı,** taslak açık ve kapalı eşleştirilmiş koşulardan. Çevrim başına token sayıları motor sayaçlarının ortalamasıdır (Qwen3.8-Flash-Next'te motorun günlüğünden alındı); hızlanma iki ITL'nin oranıdır:

<!-- SPEC_ONOFF_TABLE -->

| Yapılandırma | Adım başına token | ITL, spekülasyon kapalı | ITL, spekülasyon açık | Hızlanma |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 4.22 | 89.8 ms | 29.2 ms | 3.08× |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 2.46 | 25.4 ms | 22.6 ms | 1.12× |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 2.45 | 59.0 ms | 38.5 ms | 1.53× |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 2.30 | 33.3 ms | 33.8 ms | 0.99× |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 2.06 | 37.7 ms | 44.3 ms | 0.85× |

<!-- /SPEC_ONOFF_TABLE -->

- **Yoğun model üç kat kazanıyor.** Çevrim başına 4.22 token üretiyor ve bir çevrim, standart bir adımın 1.37 katı sürüyor.
- **MoE modelleri daha az kazanıyor, ikisi hiç kazanmıyor.** Qwen3.8-Flash-Next üç taslak token'la %53, Inkling-2-Mini %12 kazanıyor; TP2'de MiniMax ve MiMo 0.99× ve 0.85×'te kalıyor. Bir çevrim taslak konumlarını birlikte doğrular ve bunların uzman birleşimini okur: yedi taslak artı bir konum için, eşit olasılıklı yönlendirmede bu, katman başına MiniMax'te 4 yerine 128 uzmandan yaklaşık 28'i, MiMo'da 8 yerine 256 uzmandan 57'si demek. [Cascade](https://arxiv.org/abs/2506.20675), MoE doğrulamasını normal bir adımın 2–3 katı olarak ölçtü.

Kullanılan taslak üreticiler şunlar: küçük bir difüzyon modeliyle bir blok token öneren DFlash ve DFlash2 ([DFlash](https://arxiv.org/abs/2602.06036)); onu güvene dayalı zamanlamayla genişleten [DSpark](https://arxiv.org/abs/2607.05147); ve [DeepSeek-V3](https://arxiv.org/abs/2412.19437) ile tanıtılan çoklu token tahmin (MTP) başlıkları.

**Çevrim başına token, uzunlukla düzenli biçimde düşmüyor:**

<!-- TOKENS_PER_STEP_TABLE -->

| Yapılandırma | 1K | 4K | 16K | 32K | 64K |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 4.22 | 4.02 | 3.92 | 3.58 | 4.02 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 2.45 | 2.48 | 2.52 | 2.55 | 2.52 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 2.30 | 2.16 | 2.48 | 2.19 | 2.53 |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 2.06 | 2.09 | 2.57 | 2.27 | 2.56 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 2.39 | 2.16 | 2.73 | 2.16 | 2.58 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 2.46 | — | — | 2.87 | — |

<!-- /TOKENS_PER_STEP_TABLE -->

Bu değerler örneklenen prompt'lara ait. [SPEED-Bench, Ek H](https://arxiv.org/html/2604.09557v2#A8), bir Llama 70B modeli için kullanılan EAGLE-3 taslak üreticisinde, bir iş yükünde çevrim başına token sayısının 1K ile 8K arasında 2.93'ten 1.19'a düştüğünü bildiriyor; bizim ölçtüklerimizde böyle bir düşüş olmadı.

**Yaklaşık 1K token'da, 128 token satırına göre token başına süre.** Bölüm 5.8'deki r oranı budur; prompt türüne göre:

<!-- SPEC_RATIO_TABLE -->

| Yapılandırma | Uzatılmış benchmark prompt'ları | Teknik belgeler | Kod |
| --- | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 1.52 | 1.69 | 1.98 |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 1.16 | 1.31 | 1.63 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 1.18 | — | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 1.22 | 0.79 | 0.96 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 1.35 | 1.00 | 1.30 |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 1.08 | — | — |
| **Medyan** | **1.20** | **1.16** | **1.46** |

<!-- /SPEC_RATIO_TABLE -->

Bütün yapılandırmalar dolgulu prompt'larda kendi satırlarından yavaş decode etti. Belgelerde ise yön değişiyor: iki Spark'taki MiMo belgeleri satırından %27 daha hızlı decode etti; istenen özetin metinden kopyalaması bunun akla yatkın bir açıklaması. Qwen3.8-27B ise token başına %69 daha fazla zaman harcadı. Böyle oranların medyanı hiçbir modeli tanımlamaz. Gezgin bu nedenle yalnızca belgelerle ölçülmüş yapılandırmalarda bir belge değeri gösteriyor.

Modellenen önbellek büyümesi çıkarılınca daha uzun prompt'larda geriye az şey kalıyor. Aşağıdaki çarpanlar çalışma süresinin artıklarıdır, kabul oranı değildir:

<!-- SPEC_RESIDUAL_TABLE -->

| Prompt uzunluğu grubu | Çalışma süresinin artık çarpanı ρ(N) |
| --- | ---: |
| 1,024 | 1.000 |
| 4,096 | 0.998 |
| 16,384 | 0.963 |
| 32,768 | 0.955 |
| 65,536 | 0.974 |

<!-- /SPEC_RESIDUAL_TABLE -->

Uzun belgeler için iki gözlem daha var. Spekülasyon açıkken yoğun 27B model, 1K'dan 74K token'a kadar 26 ile 31 tok/s arasında kaldı; TTFT'si de aynı nominal uzunluktaki dolgulu prompt'lardan en fazla yaklaşık %11 saptı. Qwen3.8-Flash-Next'te ise belgelerin prefill'i, 4K'dan 64K'ya, aynı nominal uzunluktaki dolgulu prompt'lardan %43–55 daha uzun sürdü (Bölüm 8.4'teki yavaş 4K hücresi hariç); 16K'daki bir tekrarda iki katını buldu. Oysa belgeler yalnızca %6–14 daha uzundu. Gerçek metin, modelin diskteki embedding tablosunun muhtemelen çok daha fazla satırına erişiyor.

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-spec-ratio.svg' | relative_url }}" alt="Prompt uzunluğuna göre spekülatif token başına süre oranını gösteren altı panel; dolgulu prompt'lar referansın 1.1 ila 1.8 katında, MiMo'nun belgeleri yaklaşık 1K token'da 1'e yakın veya altında, daha uzun prompt'larda yaklaşık 1.55'e kadar, SGLang'li Qwen3.8-27B'de ise 1'in epey üstünde" width="820"/></p>
<sub><i>Şekil 17: Spekülasyon açıkken ölçülen token başına decode süresi ÷ satırın 128 token'daki değeri, prompt uzunluğuna göre. Dolgulu prompt'lar dolu, belge ve kod içi boş işaretlerle gösterilir; bant 1.2 katlık aralığı gösterir.</i></sub>

### 9.4. İki Spark, dört Spark {#measured-tp}

| MiMo-V2.6-Flash-RL, tek kullanıcı, spekülasyon açık | 2× Spark TP2 | 4× Spark TP4 | Hızlanma |
| --- | --- | --- | --- |
| 4K'da TTFT | 2.42 s | 1.57 s | 1.54× |
| 16K'da TTFT | 10.39 s | 5.48 s | 1.90× |
| 64K'da TTFT | 54.00 s | 26.40 s | 2.05× |
| 1K'da decode | 22.6 tok/s | 37.5 tok/s | 1.66× |
| 128 token'da decode (yayımlanan Gezgin satırları) | 30.8 tok/s | 47.9 tok/s | 1.55× |

Uzun prompt TTFT'si yarıya yaklaşıyor; Şekil 7, aritmetikle örtüşen trafik için bunu gösteriyor. Decode daha az kazanıyor, çünkü her token her katmanda ağın gecikmesini yine ödüyor. Bu çift net ölçeklemeyi ölçüyor: aritmetik, kernel'ler ve iletişim birlikte değişiyor.

### 9.5. Birlikte gelen istekler {#measured-arrivals}

| Yapılandırma | Tek kullanıcı | Birlikte gelen dört kullanıcı × 16K | Sekiz kullanıcı × 8K |
| --- | --- | --- | --- |
| Qwen3.8-27B, 1× Spark, SGLang | 16K'da TTFT 9.57 s; 1K'da ITL 29.2 ms | TTFT 29.0 s; ITL 62.0 ms | TTFT 28.2 s; ITL 86.4 ms (spekülasyonsuz: 20.5 s, 149 ms) |
| Qwen3.8-Flash-Next, 1× Spark | TTFT 7.18 s; ITL 38.5 ms | TTFT 18.8 s; ITL 100 ms | TTFT 20.8 s; ITL 124 ms |
| MiMo-V2.6-Flash-RL, 4× Spark TP4 | TTFT 5.48 s; ITL 26.7 ms | TTFT 13.7 s; ITL 68.8 ms | TTFT 12.2 s; ITL 92.1 ms |
| Inkling-2-Mini, 1× Spark | TTFT 5.79 s; ITL 22.6 ms | TTFT 15.3 s; ITL 54.8 ms | TTFT 14.7 s; ITL 84.4 ms |

Birlikte gelen dört 16K prompt, ilk token için tek bir prompt'un 2.5–3.0 katı bekledi, çünkü tek bir prefill bile hesaplama gücünü dolduruyor. Hepsi decode'a geçtiğinde her biri tek kullanıcı hızının 0.39–0.47'siyle ilerledi. Tek kullanıcı ITL'leri 1K token'da ölçüldüğü için bu son oranlarda yükün ve bağlamın etkisi birlikte bulunuyor.

### 9.6. İki test, tek metrik {#scoring}

İki testte de bazı hücreleri kalibrasyonun dışında tutup sonra tahmin ediyoruz:

- **Uzunluk testi.** Kalibre edilen bütün değerler en fazla 18K token'lık prompt'lardan gelir; nominal 32K ve üzerindeki (30,000 token ve üzeri) prompt'lar tahmin edilir. Soru şu: bir yapılandırmanın kendi kısa prompt'ları uzunlarını öngörmeye yetiyor mu?
- **Tüm modeli dışarıda bırakan aktarım, yani dışarıda bırakma testi.** Her seferinde bir model bütün derlemeleri, boyutları, oranları ve sayaçlarıyla dışarıda bırakılır, kalanlar yeniden kalibre edilir ve modelin yaklaşık 1K token ve üzerindeki (900 ve üzeri) bütün hücreleri yalnızca 128 token referansından tahmin edilir. Gezgin satırlarının neredeyse hepsi bu durumdadır.

Referans, yapılandırmanın Gezgin satırıdır. Satır başka bir derlemeyle ölçülmüşse derlemenin kendi 128 token hücresini kullanıyoruz. Satırı spekülasyonla ölçülmüş bir yapılandırmada standart decode, hem tahmin hem karşılaştırma yöntemleri için, 1K civarındaki kendi spekülasyonsuz hücresinden başlar.

Bir noktanın hatası, ölçülen ile tahmin edilen arasındaki kattır ve iki yönde de aynı sayılır. **×1.2 bandında** olmak, ölçümün tahminin 1/1.2 ile 1.2 katı arasında kalması demektir. Bu bir raporlama kuralıdır, hedef değildir. Aktarım hücrelerinin yaklaşık yarısı tek bir modelden (iki boyutuyla MiMo) geldiği için, noktalar üzerinden hesaplanan payın yanında modeller üzerinden ortalamayı da veriyoruz.

Dışarıda tutulan hücreler kalibrasyona girmiyor, ama denklemleri, eşikleri ve kuralları ilk grubun tamamını görerek seçtik. Bu, böyle puanları genellikle iyimserleştirir ([Varma ve Simon, 2006](https://doi.org/10.1186/1471-2105-7-91)). Bölüm 10, v1.0'ı başka modellerde test ediyor. Oradaki puanlar buradakilerden birden fazla nedenle farklı, çünkü modeller ve yapılandırmalar da farklı.

### 9.7. İlk gruptaki puanlar {#validation}

<!-- RESULTS_TABLE -->

| Test | Metrik | Nokta sayısı | Model sayısı | ×1.2 bandında | Modeller üzerinden ortalama | Medyan hata | Ölçülen ÷ tahmin edilen, ortadaki %80 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Uzunluk (≤18K'dan 32K–74K) | TTFT | 23 | 5 | 65% | 63% | ×1.13 | ×0.94 – ×1.27 |
| Uzunluk | TPS, spekülasyon kapalı | 14 | 5 | 100% | 100% | ×1.01 | ×0.96 – ×1.00 |
| Uzunluk | TPS, spekülasyon açık | 16 | 5 | 88% | 93% | ×1.05 | ×0.85 – ×1.06 |
| Aktarım (tüm model dışarıda) | TTFT, MoE | 53 | 4 | 58% | 50% | ×1.17 | ×0.91 – ×1.38 |
| Aktarım | TPS, spekülasyon kapalı | 18 | 1 | 94% | 94% | ×1.04 | ×0.98 – ×1.14 |
| Aktarım | TPS, spekülasyon açık, dolgulu prompt'lar | 24 | 5 | 75% | 72% | ×1.05 | ×0.78 – ×1.08 |
| Aktarım | TPS, spekülasyon açık, belge ve kod | 26 | 3 | 8% | 8% | ×1.51 | ×0.62 – ×1.91 |

<!-- /RESULTS_TABLE -->

<!-- RESULTS_NOTE -->

Puanlamaya alınmayan, Ek C'de ayrıca verilen sonuçlar: Qwen3.8-27B'nin daha yavaş SGLang derlemesinin 7 TTFT noktası (5'i satırın spekülasyon ayarıyla; bunların 0'ı ×1.2 bandında) ve satırındakinden farklı spekülasyon ayarıyla ölçülen 21 TTFT hücresi; tahmin bu ayarı tanımlamaz. Ne puanlanan ne de listelenenler: 32 yoğun TTFT aktarım tahmini. Tek bir yoğun model ölçüldüğü için onu dışarıda bırakınca kalibre edilecek yoğun veri kalmıyor.

<!-- /RESULTS_NOTE -->

<p><img src="{{ '/papers/how-llm-inference-works/images/measured-vs-predicted.svg' | relative_url }}" alt="0.4'ten 3'e logaritmik ölçekli, yapılandırma başına bir satırlı üç panelli nokta grafiği: TTFT, spekülasyon açık decode, spekülasyon kapalı decode; standart decode 1'in çevresinde toplanıyor, MiMo'nun spekülatif belge noktaları aktarım testinde çoğunlukla 1.5 ile 2.2 arasına düşüyor" width="820"/></p>
<sub><i>Şekil 18: İki testin her noktasında ölçülen ÷ tahmin edilen, v1.0. Daireler uzunluk testini, üçgenler aktarım testini, renkler prompt türünü, içi boş gri işaretler daha yavaş bir derlemeyi gösterir; bant 1.2 katlık aralıktır.</i></sub>

- **Standart decode ölçüme yakın:** uzunluk testinin 14 noktasının tamamı, aktarım testinin 18 noktasının 17'si ×1.2 bandında. Aktarım puanı tek bir modelin üç derlemesine dayanıyor. Banda girmeyen tek noktanın (74,520 token'da ×1.25) nedeni şu: tek yoğun model dışarıda kalınca kalibrasyonda yoğun önbellek payı bulunmuyor ve MoE payı ödünç alınıyor.
- **Spekülatif decode büyük ölçüde tutuyor:** uzunluk testinde, her yapılandırmanın kendi oranıyla dolgulu prompt'larda ve belgelerde %88, dolgulu prompt'larda aktarımda %75. Bunu iş yükü oranı sağlıyor; 128 token hızını olduğu gibi korumak ikisinde de %25 veriyor.
- **TTFT daha zor:** %65 ve %58; bandın dışında kalanlar çoğunlukla tahminden yavaş.
- **Belge ve kod için ortak oran başka modele aktarılamıyor:** %8'i ×1.2 bandında, 128 token hızını değiştirmeden bırakınca %27'si. Nedeni, oranların yönünün modelden modele değişmesi. İlk gruptaki en büyük tahmin hatası bu.

**İki duyarlılık kontrolü.** Her hücreyi en hızlı isteğiyle puanlarsak uzunluk testinde TTFT %65'ten %78'e çıkıyor. Yalnızca hücresinin en hızlısından 1.2 kattan fazla yavaş olan istekleri çıkarırsak aktarımda TTFT %58'den %64'e çıkıyor. Yani hatanın bir kısmını yavaş ilk istekler açıklıyor. Her koşunun kayıtlı önbellek ve parça ayarları yerine Gezgin'in varsayılanlarıyla puanlarsak uzunluk testinde TTFT %61'e iniyor, standart decode'un uzunluk testindeki medyan hatası ×1.01'den ×1.04'e, standart decode'un aktarımdaki payı ise %94'ten %100'e çıkıyor.

### 9.8. Basit yöntemler, bileşen çıkarma ve tasarım seçimleri {#baselines}

**Daha basit tahmin yöntemleri,** aynı noktalarda:

- **Sabit referans:** her uzunlukta 128 token değeri.
- **Uzunlukla doğrusal:** referans artı prompt token'ı başına sabit bir süre. Bu süre uzunluk testinde yapılandırmanın kendi kısa hücrelerinden, aktarımda sınıfındaki diğer yapılandırmaların eğimlerinin medyanından gelir.
- **Tepe hesaplama hızıyla, kalibre edilmemiş model:** tahmin modelinin kendi denklemleri; kalibre edilen bütün paylar 1 alınıyor, iletişim terimi çıkarılıyor. Ağırlık okumalarını aritmetiğe yine eklediği için tam anlamıyla roofline sınırı değildir.

<!-- BASELINE_TABLE -->

| Test | Metrik | Nokta sayısı | Sabit referans | Uzunlukla doğrusal | Tepe hesaplama hızıyla, kalibre edilmemiş model | Tahmin modeli |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Uzunluk | TTFT | 23 | 0% · ×96.86 | 55% · ×1.14 (22 nokta) | 0% · ×5.62 | 65% · ×1.13 |
| Uzunluk | TPS, spekülasyon kapalı | 14 | 93% · ×1.09 | — | — | 100% · ×1.01 |
| Uzunluk | TPS, spekülasyon açık | 16 | 25% · ×1.30 | — | — | 88% · ×1.05 |
| Aktarım | TTFT, MoE | 53 | 0% · ×21.16 | 43% · ×1.23 | 0% · ×5.04 | 58% · ×1.17 |
| Aktarım | TPS, spekülasyon kapalı | 18 | 94% · ×1.05 | — | — | 94% · ×1.04 |
| Aktarım | TPS, spekülasyon açık, dolgulu prompt'lar | 24 | 25% · ×1.24 | — | — | 75% · ×1.05 |
| Aktarım | TPS, spekülasyon açık, belge ve kod | 26 | 27% · ×1.34 | — | — | 8% · ×1.51 |

<!-- /BASELINE_TABLE -->

Her hücrede ×1.2 bandındaki pay ve medyan hata var. Uzunluk testinde doğrusal yöntemin bir noktası eksik, çünkü bir yapılandırmada ihtiyaç duyduğu 18K altı iki dolgulu hücre yok. Bu verilerde tahmin modeli, belge ve kod dışında her yöntemle aynı veya ondan iyi sonuç veriyor. Doğrusal yöntem, yapılandırmanın kendi hücreleri varsa ona yaklaşıyor. Sabit referans da standart decode için zaten güçlü.

**Tahmin modelinden parça çıkarmak;** her varyant yeniden kalibre edildi:

<!-- ABLATION_TABLE -->

| Varyant (yeniden kalibre edildi) | TTFT, uzunluk | TTFT, aktarım | TPS, spek. açık, uzunluk | TPS, spek. açık, aktarım, dolgulu | TPS, spek. kapalı, uzunluk |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Tahmin modeli (v1.0)** | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Hesaplama, ağırlık okumasıyla örtüşüyor: parça başına ikisinin büyüğü | 70% · ×1.15 | 36% · ×1.24 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Attention terimi yok | 57% · ×1.19 | 51% · ×1.18 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Parça başına değil, prompt başına bir ağırlık okuması | 70% · ×1.15 | 60% · ×1.15 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Prefill iletişim terimi yok | 70% · ×1.12 | 64% · ×1.16 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |
| Her koşu FP8 önbellekle modelleniyor | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.06 | 75% · ×1.05 | 100% · ×1.01 |
| Spekülatif artık tablosu yok, ρ(N) = 1 | 65% · ×1.13 | 58% · ×1.17 | 88% · ×1.05 | 75% · ×1.05 | 100% · ×1.01 |

<!-- /ABLATION_TABLE -->

- **Aktarımda en önemli seçim, ağırlık okumalarını aritmetiğe eklemek:** %58; ikisinden uzun olanı almak %36 veriyor. Uzunluk testinde sıralama ters, %65'e karşı %70; nedenini Bölüm 9.9'da inceliyoruz.
- **Attention teriminin katkısı sınırlı:** yedi–sekiz puan.
- **İki terim bu verilerde kendini kanıtlamıyor.** Parça başına değil prompt başına bir ağırlık okuması saymak veya iletişim terimini çıkarmak aynı ya da daha yüksek puan veriyor. Yine de ikisini koruyoruz, çünkü parçalar ağırlıkları gerçekten yeniden okuyor, tensör paralelliği de aktivasyonları gerçekten taşıyor; bu maliyetler daha yavaş bağlantılarda ve daha küçük parçalarda büyür. Yeni modellerde basitleştirilmiş biçim yaklaşık aynı puanı aldı (Bölüm 10.5).
- **Kayıtlı önbellek hassasiyeti ve artık ρ(N) burada hiçbir payı değiştirmiyor.** İkisini, Gezgin'in kapasite hesabıyla ve ölçülen eğilimle tutarlı kalmak için koruyoruz.

**Referansı çıkarmak.** Aynı kalibre edilmiş modelde her satırın ölçülmüş değeri yerine sabitler koyduk: TTFT için medyan bir kayma; decode için sabit bir adım süresi artı ölçeklenmiş ağırlık baytları, ikisi de diğer modellerde kalibre edildi. Bu model TTFT'yi yaklaşık aynı doğrulukta tahmin ediyor: %65 ve %58'e karşı %65 ve %60. Standart decode'da ise çok daha az isabetli: uzunluk testinde %100'e karşı %7 (medyan hata ×2.38), aktarımda %94'e karşı %0 (×3.04). Decode tahminlerini işe yarar kılan referans; TTFT'de ise tahminin neredeyse tamamı modellenen artış.

**Bu verileri görerek yaptığımız seçimler;** her birini geri alıp modeli yeniden kalibre ettik:

<!-- CHOICES_TABLE -->

| v1.0'daki seçim | Alternatif | TTFT, uzunluk | TTFT, aktarım |
| --- | --- | ---: | ---: |
| v1.0 | — | 65% · ×1.13 | 58% · ×1.17 |
| Aritmetik artı ağırlık okuması | ikisinden uzun olanı | 70% · ×1.15 | 36% · ×1.24 |
| Parça başına bir okuma | prompt başına bir okuma | 70% · ×1.15 | 60% · ×1.15 |
| İletişim terimi | yok | 70% · ×1.12 | 64% · ×1.16 |
| Yukarıdaki ikisi birlikte | iletişimsiz, tek okuma | 70% · ×1.15 | 64% · ×1.14 |
| Yoğun prefill'i hızlı derleme belirliyor | bütün derlemeler birlikte kalibre ediliyor | 71% · ×1.11 | 68% · ×1.14 |
| Okunan baytlar checkpoint'ten, her koşunun kendi parçası | baytlar parametre sayısından, 8,192 token'lık parçalar | 65% · ×1.12 | 60% · ×1.14 |
| Önbellek payı: sınıf başına medyan | tek bir en küçük kareler payı | 65% · ×1.13 | 58% · ×1.17 |
| Pencerelerin maliyeti doldukça artıyor | pencereler her zaman dolu | 65% · ×1.14 | 58% · ×1.17 |

<!-- /CHOICES_TABLE -->

TTFT'de daha basit birkaç seçenek de aynı puanı alıyor. Bu seçimleri, örneklem gerektirdiği için değil, her terimin tanıtıldığı yerde verdiğimiz nedenlerle koruduk. Bütün derlemeleri birlikte kalibre etmek biraz daha yüksek puan bile alıyor; ama yoğun FP4 payını 0.38'den 0.25'e düşürürdü ve tahmin artık hızlı derlemeyi tanımlamazdı.

### 9.9. TTFT hataları nereden geliyor, bir ölçüm daha ne kazandırır? {#ttft-error}

**Kısa prompt'larda: toplam mı, örtüşme mi; bir de referansın önbelleği.** Aritmetik ile ağırlık okumasını birleştirmenin iki yolunu, önce Gezgin'deki referanslarla, sonra Bölüm 8.5'teki benzersiz ön ekli hücrelerle karşılaştırıyoruz:

<!-- TTFT_OVERLAP_TABLE -->

| | Nokta sayısı | ×1.2 bandında | Medyan hata | Ölçülen ÷ tahmin edilen, ortadaki %80 |
| --- | ---: | ---: | ---: | --- |
| max(), Gezgin referansları: aktarım, bütün uzunluklar | 53 | 36% | ×1.24 | ×1.05 – ×2.11 |
| max(), Gezgin referansları: aktarım, ~1K prompt'lar | 11 | 9% | ×1.79 | ×1.36 – ×2.51 |
| toplam (v1.0), Gezgin referansları: aktarım, bütün uzunluklar | 53 | 58% | ×1.17 | ×0.91 – ×1.38 |
| toplam (v1.0), Gezgin referansları: aktarım, ~1K prompt'lar | 11 | 55% | ×1.18 | ×0.90 – ×1.58 |
| max(), ölçüm varsa benzersiz ön ekli referanslar: aktarım, bütün uzunluklar | 53 | 45% | ×1.22 | ×1.00 – ×1.79 |
| max(), ölçüm varsa benzersiz ön ekli referanslar: aktarım, ~1K prompt'lar | 11 | 36% | ×1.48 | ×0.99 – ×2.27 |
| toplam (v1.0), ölçüm varsa benzersiz ön ekli referanslar: aktarım, bütün uzunluklar | 53 | 55% | ×1.16 | ×0.79 – ×1.33 |
| toplam (v1.0), ölçüm varsa benzersiz ön ekli referanslar: aktarım, ~1K prompt'lar | 11 | 27% | ×1.26 | ×0.77 – ×1.28 |

<!-- /TTFT_OVERLAP_TABLE -->

Gezgin'deki referanslarla toplam açıkça daha iyi. Benzersiz ön ekli referanslarla ise 1K'da toplam ölçümlerin iki yanına da düşüyor, örtüşen biçim hâlâ fazla kısa tahmin veriyor; yani 1K hatasının bir kısmı referansın önbellek durumundan geliyor. Bütün uzunluklara bakınca toplam yine daha iyi biçim.

**Modeller arasında: model başına bir çarpan.** Dışarıda bırakılan her yapılandırma, neredeyse her uzunlukta tahminin hep aynı tarafında kalıyor:

<!-- TTFT_BY_MODEL_TABLE -->

| Dışarıda bırakılan yapılandırma | Nokta sayısı | ×1.2 bandında | Medyan ölçülen ÷ tahmin edilen, dolgulu | Medyan, belge ve kod |
| --- | ---: | ---: | ---: | ---: |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 4 | 75% | ×1.15 | — |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 13 | 85% | ×1.12 | ×1.10 |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 13 | 62% | ×1.17 | ×1.17 |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 5 | 0% | ×0.75 | — |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 18 | 50% | ×1.04 | ×1.35 |

<!-- /TTFT_BY_MODEL_TABLE -->

MiniMax-M3.1-Flash, diğer modellerin payının öngördüğünden yaklaşık dörtte bir daha az zaman alıyor. MiMo ve Inkling-2-Mini %10–17 daha fazla alıyor. Qwen3.8-Flash-Next ise dolgulu prompt'larda yakın, belgelerde üçte bir daha yavaş. Modele özgü bir kernel verimliliği tam da böyle bir örüntü bırakırdı. MoE payını uzman genişliğine veya her uzmana düşen token sayısına göre ölçeklemek, kalibrasyon dışındaki doğruluğu tutarlı biçimde artırmadı.

**128 token TTFT'si bu çarpan hakkında az şey söylüyor,** çünkü içinde aritmetiğin payı küçük:

<!-- ANCHOR_COMPUTE_TABLE -->

| Yapılandırma | Ölçülen 128 token TTFT'si | Modellenen ağırlık okuması | 128 token için modellenen hesaplama | Hesaplamanın payı |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.8-27B NVFP4, SGLang, DFlash2 | 232 ms | 85 ms | 32 ms | 14% |
| Qwen3.8-Flash-Next NVFP4, SGLang, MTP | 302 ms | 324 ms | 46 ms | 15% |
| MiniMax-M3.1-Flash NVFP4, TP4, vLLM, DSpark | 489 ms | 282 ms | 52 ms | 11% |
| MiMo-V2.6-Flash-RL FP4, TP2, vLLM, DFlash | 386 ms | 399 ms | 64 ms | 17% |
| MiMo-V2.6-Flash-RL FP4, TP4, vLLM, DFlash | 265 ms | 199 ms | 32 ms | 12% |
| Inkling-2-Mini MXFP8, vLLM, DSpark | 358 ms | 122 ms | 36 ms | 10% |
| Qwen3.8-27B NVFP4, vLLM v0.34 | 123 ms | 105 ms | 32 ms | 26% |
| Qwen3.8-27B FP8, vLLM v0.34 | 170 ms | 126 ms | 50 ms | 30% |

<!-- /ANCHOR_COMPUTE_TABLE -->

**Daha uzun tek bir ölçüm söyleyebiliyor.** Burada dışarıda bırakılan her yapılandırmaya kendi dolgulu hücrelerinden birini veriyoruz. Bu hücre, yapılandırmanın modellenen prefill artışını ölçekliyor; sonra kalan bütün hücreleri tahmin ediyoruz:

<!-- ONE_POINT_TABLE -->

| | Nokta sayısı | ×1.2 bandında | Medyan hata | Ölçülen ÷ tahmin edilen, ortadaki %80 |
| --- | ---: | ---: | ---: | --- |
| 4K hücresi kullanılmadı, dolgulu prompt'lar: yalnızca tüm modeli dışarıda bırakan aktarım | 24 | 71% | ×1.14 | ×0.77 – ×1.19 |
| 4K hücresi kullanıldı, dolgulu prompt'lar: ek olarak 4K uzunluğunda kendi dolgulu hücrelerinden biri | 24 | 54% | ×1.17 | ×0.64 – ×1.23 |
| 4K hücresi kullanılmadı, bütün prompt türleri: yalnızca tüm modeli dışarıda bırakan aktarım | 44 | 59% | ×1.17 | ×0.92 – ×1.35 |
| 4K hücresi kullanıldı, bütün prompt türleri: ek olarak 4K uzunluğunda kendi dolgulu hücrelerinden biri | 44 | 52% | ×1.18 | ×0.81 – ×1.26 |
| 16K hücresi kullanılmadı, dolgulu prompt'lar: yalnızca tüm modeli dışarıda bırakan aktarım | 24 | 62% | ×1.16 | ×0.76 – ×1.32 |
| 16K hücresi kullanıldı, dolgulu prompt'lar: ek olarak 16K uzunluğunda kendi dolgulu hücrelerinden biri | 24 | 83% | ×1.07 | ×0.87 – ×1.18 |
| 16K hücresi kullanılmadı, bütün prompt türleri: yalnızca tüm modeli dışarıda bırakan aktarım | 44 | 55% | ×1.17 | ×0.92 – ×1.52 |
| 16K hücresi kullanıldı, bütün prompt türleri: ek olarak 16K uzunluğunda kendi dolgulu hücrelerinden biri | 44 | 70% | ×1.08 | ×0.93 – ×1.44 |

<!-- /ONE_POINT_TABLE -->

16K'da bir hücre, dolgulu prompt'larda ×1.2 bandındaki TTFT payını %62'den %83'e çıkarıyor. 4K'da bir hücre işe yaramıyor: dolgulu prompt'larda payı %71'den %54'e düşürüyor, çünkü uzun prompt'larda baskın olan maliyetler 4K'da henüz küçük. Bu, ilk grup üzerinde bir simülasyondu; Bölüm 10.6 aynısını ikinci grupta tekrarlıyor.

**Uzun prompt'larda: attention payı.** Yalnızca 18K token'a kadar olan hücrelerle kalibrasyon attention payını belirleyemiyor; pay üst sınırı olan 1'e dayanıyor, oysa bütün hücrelerle 0.27 çıkıyor. Uzunluk testinde TTFT puanının tam kalibrasyonun vereceğinden düşük olmasının bir nedeni bu. Hatalar, tam attention katmanları karesel bir terim taşıyan modellerde uzunlukla büyüyor, seyrek indeksli modellerde sabit kalıyor.

---

## 10. İkinci ölçüm grubu: kalibrasyonunda kullanılmayan modellerde v1.0 {#second-batch-test}

### 10.1. Neyi test ediyoruz? {#second-batch-scoring}

v1.0, Kısım I'deki denklemlerle ve yalnızca ilk grupla kalibre edildi. Burada ikinci grubun on yapılandırmasını tahmin ediyor; bunların dokuz modeli o kalibrasyonda hiç yer almadı. Test edilen durum, Gezgin satırlarının neredeyse hepsinin durumu: 128 token'lık bir ölçüm var, uzun bir ölçüm yok. Kalibrasyon ile doğrulama verisini ayırırken model doğrulama ([Oberkampf ve Roy, 2010](https://doi.org/10.1017/CBO9780511760396)) ve istatistiksel öğrenme ([Hastie, Tibshirani ve Friedman, 7. bölüm](https://hastie.su.domains/ElemStatLearn/)) alanlarındaki uygulamayı izliyoruz.

Her hücre için yalnızca referansı farklı iki tahmin yapıyoruz:

- **Aynı oturumdan.** Aynı oturumda, aynı motorla ölçülen 128/128 değeri. Bu, modellenen artışı test eder.
- **Yayımlanan satırdan.** Gezgin'in daha önce gösterdiği değer. Gezgin okurunun elinde olan budur.

Puanlanan hücreler, satırın spekülasyon ayarıyla ölçülmüş en az 900 token'lık dolgulu prompt'lar (bu grubun belgeleri burada puanlanmıyor; v1.1'in kalibrasyonuna giriyorlar): TTFT için 44, decode için 44; decode hücrelerinin 31'i standart, 13'ü spekülatif. Bütün tahminler motorun saydığı prompt ve yanıt uzunluklarını kullanıyor.

### 10.2. İki referans, iki yanıt {#second-batch-results}

<!-- TWO_ANCHORS -->

| | Aynı oturumda ölçülen referans | Yayımlanan satırdan referans |
| --- | --- | --- |
| Standart decode | 31'de 28'i ×1.2 bandında · medyan hata ×1.01 · 25 ölçüm aralıkta | 31'de 16'sı ×1.2 bandında · medyan hata ×1.20 · 11 ölçüm aralıkta |
| Spekülatif decode | 13'te 11'i ×1.2 bandında · medyan hata ×1.15 · 5 ölçüm aralıkta | 13'te 3'ü ×1.2 bandında · medyan hata ×1.23 · 1 ölçüm aralıkta |
| TTFT | 44'te 5'i ×1.2 bandında · medyan hata ×1.88 · 2 ölçüm aralıkta | 44'te 4'ü ×1.2 bandında · medyan hata ×1.87 · 2 ölçüm aralıkta |

<!-- /TWO_ANCHORS -->

“Aralıkta”, v1.0'ın hata aralığına düşen ölçümlerin sayısıdır. Buradaki medyan, hücreler üzerinden alındı.

- **Koşulları eşleşen bir referansla standart decode aktarılabiliyor:** 31 hücrenin 28'i. Değerin çoğunu referans verdiği için modellenen artışın kabaca doğru olması yetiyor. Banda girmeyen üç hücrenin üçü de aynı modele, Qwen3-Coder-30B'ye ait ve 16K token ile üzerindeki uzunluklarda (Bölüm 10.3).
- **Eski bir referansla bunun büyük kısmı kayboluyor.** Yayımlanan satırlardan, aynı artışlarla, 31 hücrenin 16'sı ×1.2 bandında kaldı. Hata referansla birlikte geldi.
- **Spekülatif decode referansa daha da bağlı:** 13'te 11'e karşı 13'te 3.
- **TTFT'nin doğruluğu iki referansla da düşük.** Uzun prompt'larda referans toplamın küçük bir parçası, daha iyi bir referans bu yüzden az şey değiştiriyor.

Referanslar değişti, çünkü motorlar ve çalıştırma ayarları değişti:

<!-- ANCHOR_DRIFT_TABLE -->

| | TTFT, yayımlanan → test oturumu | TPS, yayımlanan → test oturumu |
| --- | --- | --- |
| T1 Gemma-4-31B | 202 → 113 ms | 10.9 → 11.5 |
| T2 Qwen3-4B | 42 → 28 ms | 50.0 → 65.4 |
| T3 Muse-Glimmer-30B | 765 → 498 ms | 25.2 → 4.3 |
| T4 Gemma-4-26B-A4B | 256 → 208 ms | 32.0 → 37.0 |
| T5 Qwen3.6-35B-A3B | 140 → 174 ms | 69.0 → 73.6 |
| T6 gpt-oss-120b | 220 → 259 ms | 61.1 → 35.8 |
| T7 Gemma-4-31B | 136 → 168 ms | 19.7 → 18.9 |
| T8 Qwen3.5-397B-A17B | 325 → 312 ms | 41.9 → 43.1 |
| T9 GLM-5.3-Flash | 332 → 410 ms | 46.8 → 46.2 |
| T10 Qwen3-Coder-30B-A3B | 66 → 70 ms | 66.8 → 75.6 |

<!-- /ANCHOR_DRIFT_TABLE -->

Beş yapılandırmanın decode hızı, yayımlanan satırından en fazla %7 farklı. Qwen3-4B, Gemma-4-26B ve Qwen3-Coder-30B bugünkü motorlarla %31, %16 ve %13 daha hızlı. gpt-oss-120b standart motorda 1.7 kat daha yavaş, çünkü yayımlanan satırında kullanılan özel derleme güncel sürücüde artık çalışmıyor. Muse-Glimmer-30B ise 5.9 kat daha yavaş: yayımlanan hızı, kayıtlardaki yoğun BF16 checkpoint'le ve bizim BF16 ölçümümüzle bağdaşmıyor (Bölüm 5.2).

### 10.3. Model model sonuçlar

Aynı oturumda ölçülen referansla:

<!-- SECOND_BATCH_PRIMARY -->

| | Model sayısı | Hücre sayısı | ×1.2 bandında | Medyan hata | Aralığın altında / içinde / üstünde |
| --- | ---: | ---: | ---: | ---: | --- |
| Standart decode, TPS | 6 | 31 | 90% | ×1.03 | 0 / 25 / 6 |
| Spekülatif decode, TPS | 3 | 13 | 85% | ×1.16 | 2 / 5 / 6 |
| TTFT | 9 | 44 | 11% | ×1.76 | 36 / 2 / 6 |

<!-- /SECOND_BATCH_PRIMARY -->

Buradaki medyan hata, model başına medyanların medyanıdır; böylece her model bir kez sayılır. Oranların bütün medyanlarını logaritmik ölçekte alıyoruz. Son sütun, ölçümlerin v1.0'ın aralığına göre yerini gösteriyor. TTFT'de 44 ölçümün 42'si aralığın dışına, çoğu da altına düştü. Sonraki tabloda ölçülen ÷ tahmin edilen, ×1.2 bandındaki hücreler ve medyan mutlak hata var. 1'in altında bir oran TTFT'de tahminden hızlı, decode'da tahminden yavaş demektir:

<!-- SECOND_BATCH_BY_MODEL -->

| Model | TTFT | Decode |
| --- | --- | --- |
| Gemma-4-31B NVFP4 (T1, T7), yoğun | ×1.57 · 3 / 8 · 2.3 s | standart ×0.98 · 8 / 8 · 0.3 tok/s |
| GLM-5.3-Flash FP8, TP4 (T9), MoE | ×0.79 · 0 / 3 · 1.8 s | spekülatif ×0.65 · 1 / 3 · 13.2 tok/s |
| Muse-Glimmer-30B BF16 (T3), yoğun | ×0.78 · 0 / 4 · 1.9 s | standart ×1.00 · 4 / 4 · 0.0 tok/s |
| Qwen3-4B NVFP4 (T2), yoğun | ×0.74 · 2 / 4 · 0.6 s | standart ×0.99 · 4 / 4 · 0.5 tok/s |
| Qwen3.6-35B-A3B FP8 (T5), MoE | ×0.57 · 0 / 5 · 3.0 s | spekülatif ×1.16 · 5 / 5 · 8.8 tok/s |
| gpt-oss-120b MXFP4 (T6), MoE | ×0.51 · 0 / 5 · 3.4 s | standart ×1.03 · 5 / 5 · 1.1 tok/s |
| Qwen3-Coder-30B-A3B NVFP4 (T10), MoE | ×0.41 · 0 / 5 · 3.9 s | standart ×1.24 · 2 / 5 · 11.7 tok/s |
| Qwen3.5-397B-A17B INT4, TP4 (T8), MoE | ×0.31 · 0 / 5 · 12.5 s | standart ×1.03 · 5 / 5 · 1.3 tok/s |
| Gemma-4-26B-A4B FP16 (T4), MoE | ×0.24 · 0 / 5 · 12.1 s | spekülatif ×1.11 · 5 / 5 · 3.1 tok/s |

<!-- /SECOND_BATCH_BY_MODEL -->

Decode'da iki sonuç dikkat çekiyor:

- **Qwen3-Coder-30B uzun bağlamda tahminden hızlı decode etti;** 16K'da %24, 64K'da %60. Model 48 katmanının hepsinde tam attention kullanıyor. Önbellek okuması, az sayıdaki etkin ağırlığının yanında bu yüzden büyük ve v1.0'ın MoE önbellek okuma payı (0.39) ona düşük geldi.
- **GLM-5.3-Flash spekülasyonla tahminden çok daha fazla yavaşladı:** 1K'da tahminin 0.87, 8K'da 0.65, 32K'da 0.43 katında kaldı. Bağlam büyüdükçe, ölçtüğümüz bütün yapılandırmalardan daha çok yavaşladı. Yanıtları da diğerlerinden dört kat uzundu; ölçüm, bunlardan hangisinin neden olduğunu ayırt etmeye yetmiyor.

Bütün hücreler Ek C'de.

### 10.4. TTFT tahmin hatalarını anlamak {#ttft-errors}

<p><img src="{{ '/papers/how-llm-inference-works/images/second-batch-ttft.svg' | relative_url }}" alt="Logaritmik ölçekte, ölçülen TTFT bölü v1.0'ın tahminini gösteren üç panel. Yoğun modeller: Gemma-4-31B bir ve iki Spark'ta 1K token'da yaklaşık 0.9'dan 32K'da 2'nin üzerine çıkıyor, Muse-Glimmer-30B 0.8 civarında kalıyor, Qwen3-4B 1'den yaklaşık 0.5'e iniyor. MoE modelleri: çizgilerin çoğu 4K token'dan itibaren neredeyse yatay, 0.2 ile 0.6 arasında; GLM-5.3-Flash 0.8'den 1.4'e çıkıyor. 20K token'ın üzerindeki hücreler: yapılandırmanın kendi 16K ölçümlerinden biri eklendiğinde çoğu 1.2 katlık banda giriyor" width="880"/></p>
<sub><i>Şekil 19: İkinci ölçüm grubu. Aynı oturumda ölçülen referanstan, prompt uzunluğuna göre ölçülen TTFT ÷ v1.0'ın tahmini (a, b) ve 20K token'ın üzerindeki hücreler, tek bir 16K ölçümü olmadan ve onunla (c).</i></sub>

İki örüntü görülüyor:

- **Beş modelde hata tek bir çarpana yakın.** 4K token'dan itibaren uzunlukla neredeyse hiç değişmiyor: Muse-Glimmer-30B'de ×0.77–0.80, gpt-oss-120b'de ×0.49–0.58, Qwen3.6-35B'de ×0.52–0.58, Qwen3-Coder-30B'de ×0.39–0.42, Qwen3.5-397B'de ×0.30–0.34. Tahmin modeli bu modellerde TTFT'nin prompt'la nasıl ölçeklendiğini yakaladı, mutlak düzeyini tutturamadı. Gemma-4-26B ×0.21 ile ×0.29 arasında kalıyor.
- **Üç modelde hata uzunlukla değişiyor.** Qwen3-4B 1K'da ×0.97'den 32K'da ×0.53'e iniyor. Gemma-4-31B tek Spark'ta ×0.89'dan ×2.16'ya çıkıyor: prompt 16K'dan 32K'ya iki katına çıkınca TTFT 3.3 katına çıktı, tahmin ise 2.6 katı diyordu. GLM-5.3-Flash 8K'da ×0.63'ten 32K'da ×1.42'ye gidiyor.

Bunların arkasında şunlar var:

- **Ağırlık formatının tepe değeri, MoE hızı için güvenilir bir gösterge çıkmadı.** En büyük hatalar 16 bit ve INT4 modellerde. v1.0 bunlara en düşük tepe değeri vermişti, oysa beklediğinden üç–dört kat hızlı prefill yaptılar. Bölüm 11.2 bunun izini sürüyor; v1.1'in değiştirdiği tek denklem bu.
- **Yoğun modeller iki yönde de ayrışıyor.** Üçünden biri tahminden yavaş, ikisi hızlıydı. Tek bir modelde kalibre edilen yoğun pay bu üçünü tanımlamadı.
- **Gemma-4-31B'nin eğrisi, aritmetiğinin açıkladığından daha fazla kıvrılıyor.** Attention'ını kendi katman boyutlarından sayıyoruz; geri kalanı kernel'de olabilir, ama profilini çıkarmadık. Başka bir Spark'taki tekrar, %2 içinde aynı süreleri verdi.

### 10.5. Basit yöntemlerle karşılaştırma {#second-batch-baselines}

Aynı hücrelerde, bütün sabitler ilk gruptan alınarak (×1.2 bandındaki pay ve hücreler üzerinden medyan hata):

<!-- SECOND_BATCH_BASELINES -->

| | TTFT | Standart decode | Spekülatif decode |
| --- | --- | --- | --- |
| v1.0 | 11% · ×1.88 | 90% · ×1.01 | 85% · ×1.15 |
| Sabit referans | 0% · ×17.35 | 81% · ×1.06 | 69% · ×1.16 |
| Uzunlukla doğrusal | 14% · ×1.68 | — | — |
| Tepe hesaplama hızıyla, kalibre edilmemiş model | 2% · ×2.36 | — | — |
| Kalibre edilmiş, referanssız | 11% · ×1.92 | 39% · ×1.51 | — |

<!-- /SECOND_BATCH_BASELINES -->

- **TTFT.** Prompt token'ı başına sabit bir süre eklemek v1.0 kadar iyi sonuç verdi, medyan hatası biraz daha da küçüktü. Bir modelin etkin hızı bilinmiyorsa aritmetiğini ayrıntılı modellemek mutlak tahmini iyileştirmedi.
- **Standart decode.** 128 token hızını korumak hücrelerin %81'inde zaten ×1.2 bandında kalıyor. Modellenen önbellek okuması bunu %90'a çıkarıyor, medyan hatayı ×1.06'dan ×1.01'e indiriyor.
- **Spekülatif decode.** Düzeltmenin yararı sınırlı: %69'a karşı %85.
- **Daha basit varyantlar.** İletişimsiz ve prompt başına tek ağırlık okumasıyla ya da pencereler her zaman dolu sayılınca v1.0, TTFT'de aynı %11'e ulaşıyor. Yoğun ve MoE modelleri için ortak bir önbellek okuma payıyla 31 standart decode hücresinin hepsi ×1.2 bandında.

Decode'da sonucu büyük ölçüde ölçülmüş referans belirliyor. TTFT'de ise başka modellerde kalibre edilen hiçbir yöntem daha uzun bir ölçümün yerini tutmadı.

### 10.6. Tek bir 16K ölçümü {#one-cell}

Bölüm 9.9, her satıra uzun bir TTFT ölçümü eklemeyi önermişti. Burada her yapılandırmanın kendi 16K hücresi, modellenen prefill artışını ölçekliyor; 20K token'ın üzerindeki hücreleri buna göre tahmin ediyoruz. 14 hücrenin 11'i ×1.2 bandına giriyor, medyan hata ×1.10. Bu ölçüm olmadan aynı on dört hücrenin hiçbiri banda girmiyor (0/14), medyan hata da ×2.27 (Şekil 19, panel c). T9'un 16K hücresi olmadığı için onu dışarıda bıraktık. Banda girmeyen üç hücre, hatası uzunlukla değişen Gemma modellerinin. Denediğimiz tekil eklemeler arasında en iyisi buydu; maliyeti de yapılandırma başına bir ölçüm daha: üç istekten oluşan bir 16K hücresi.

### 10.7. Diğer kontroller

- **Spekülasyonsuz** T4 ve T5'i de kendi 1K hücrelerinden yola çıkarak yakın tahmin ettik: 16K'dan 64K token'a %15 içinde, T4 için %5 içinde. Aynı dolgulu prompt'larda spekülasyon decode'u 1.24–1.55 kat hızlandırdı.
- **Bir ve iki Spark aynı davranıyor.** Gemma-4-31B'de bir ve iki Spark'taki standart decode oranları her uzunlukta birbirine %1'den yakın; TTFT de aynı yukarı kıvrılan eğriyi gösteriyor.
- **Tekrarlanabilirlik.** T1'i başka bir günde, başka bir Spark'ta yeniden ölçtük; her uzun prompt uzunluğunda TTFT %2, token başına süre %2.2 içinde aynı çıktı.
- **Köprü ölçümleri,** aynı oturumda ölçülen referansların 0.96 ila 1.14 katı sürdü.

---

## 11. İki grup birlikte: Gezgin'deki sürüm {#v11}

### 11.1. Daha çok modelle ne değişiyor?

v1.1'i Bölüm 7.4'teki kurallarla 20 yapılandırmanın tamamında kalibre ettik. Veri artık biri yoğun altı model yerine dördü yoğun 15 modeli kapsıyor. MoE terimi dışında dört pay belirgin biçimde değişiyor (Bölüm 7.3):

- **Yoğun FP4 payı yarıya iniyor,** 0.379'dan 0.179'a; artık bir ve iki Spark'taki Gemma-4-31B ile Qwen3-4B de hesaba giriyor.
- **Attention payı,** BF16 tepe değerinin 0.964'üne çıkıyor. Bu etkin bir değer: bütün formatlar için tek bir MoE hızı kullanılınca bu terim, geniş tam attention'lı modelleri diğerlerinden ayıran farkın bir kısmını da muhtemelen üstleniyor.
- **İletişim payı sınırı olan 1'e ulaşıyor.** Birkaç Spark'a yayılan yapılandırmalar, hızlı tek Spark'lıların yanında yavaş görünüyor; farkı bu terim üstleniyor. Artık bağlantının ne kadar iyi kullanıldığı hakkında bir şey söylemiyor.
- **MoE önbellek okuma payı iki katına çıkıyor,** 0.392'den 0.820'ye; yoğun değere yakın. v1.0'ın düşük değeri ilk grubun modellerine aitti.

### 11.2. MoE hesaplama hızı {#moe-rate}

v1.0, bir MoE modelinin matris çarpımlarını ağırlık formatının kendi tepe değerinin bir payıyla hesaplıyordu. Yani FP4 bir modele BF16 bir modelin dört katı hesaplama gücü tanıyordu. Ölçülen yapılandırmalar bu ölçeklemeye uymadı. Aşağıdaki tablo, diğer paylar v1.1'deki gibi tutulup terim tek bir yapılandırmaya göre kalibre edildiğinde her birinin ulaştığı etkin hızı veriyor:

<!-- MOE_RATE_TABLE -->

| Yapılandırma | Ağırlıklar | Yalnızca ona göre kalibre edilen MoE hızı, Spark başına | Formatının tepe değerindeki payı |
| --- | --- | ---: | ---: |
| Inkling-2-Mini MXFP8 | MXFP8 | 13 TFLOP/s | 5% |
| GLM-5.3-Flash FP8, TP4 | FP8 | 16 TFLOP/s | 6% |
| DeepSeek-V4.1-Flash-1017 FP8, TP4 | FP8 | 25 TFLOP/s | 10% |
| MiMo-V2.6-Flash-RL FP4, TP4 | FP4 | 26 TFLOP/s | 5% |
| Qwen3.6-35B-A3B FP8 | FP8 | 26 TFLOP/s | 10% |
| Qwen3.8-Flash-Next NVFP4 | NVFP4 | 26 TFLOP/s | 5% |
| MiMo-V2.6-Flash-RL FP4, TP2 | FP4 | 28 TFLOP/s | 6% |
| Qwen3.5-397B-A17B INT4, TP4 | INT4 | 31 TFLOP/s | 25% |
| Gemma-4-26B-A4B FP16 | FP16 | 36 TFLOP/s | 29% |
| MiniMax-M3.1-Flash NVFP4, TP4 | NVFP4 | 41 TFLOP/s | 8% |
| gpt-oss-120b MXFP4 | MXFP4 | 53 TFLOP/s | 11% |
| Qwen3-Coder-30B-A3B NVFP4 | NVFP4 | 58 TFLOP/s | 12% |

<!-- /MOE_RATE_TABLE -->

On ikisinin sekizi 25 ile 41 TFLOP/s arasında ve bunların içinde FP4, FP8, INT4 ve 16 bit ağırlıkların hepsi var. Oysa formatın tepe değerine göre payları %5'ten %29'a kadar değişiyor. Bu yapılandırmalarda ağırlık formatı etkin hız hakkında az şey söylüyor. Mimari, motor ve Spark sayısı da farklı olduğu için tablo formatın etkisini tek başına ayırmıyor. Akla yatkın bir neden, açılmış ağırlıklar üzerinde yapılan çok sayıda küçük çarpımda sürenin aritmetik birimlerinden başka yerlerde geçmesi; ama bunun profilini çıkarmadık.

v1.1 bu nedenle her format için tek bir etkin hız kullanıyor: BF16 tepe değerinin 0.240'ı, yani Spark başına 30 TFLOP/s. İki biçimi de iki grup birlikte kalibre edip her MoE modelini sırayla dışarıda bıraktık:

<!-- MOE_FORMS_TABLE -->

| MoE hesaplama hızı | ×1.2 bandındaki hücrelerin payı | Medyan hata | Ölçülen ÷ tahmin edilen, ortadaki %80 |
| --- | ---: | ---: | --- |
| her formatın kendi tepe değerinin bir payı (v1.0 gibi) | 86 hücrenin %23'ü | ×1.70 | ×0.45 – ×2.11 |
| her format için tek hız (v1.1) | 86 hücrenin %50'si | ×1.19 | ×0.67 – ×1.46 |

<!-- /MOE_FORMS_TABLE -->

Kazanç her modelde aynı değil. Model dışarıda bırakıldığında tek hız, üçü de FP4 olan gpt-oss-120b, Qwen3-Coder-30B ve MiniMax-M3.1-Flash için fazla düşük, FP8 olan Inkling-2-Mini için ise fazlasıyla yüksek kalıyor. FP4 modeller diğerlerinden gerçekten biraz hızlı olabilir, ama dört kat değil. Bu biçimi, tablonun puanladığı verilerin aynısına bakarak seçtik; ilk bağımsız testi, bundan sonra ölçülecek modeller olacak.

### 11.3. v1.1 ne kadar isabetli? {#v11-scores}

v1.1 bütün ölçümleri kullandığı için onu test edecek ayrı bir ölçüm kalmıyor. Onu, v1.0'ı ilk grupta kontrol ettiğimiz yolla kontrol ediyoruz: her model sırayla dışarıda bırakılarak ve uzun prompt'lar kalibrasyon dışında tutularak:

<!-- CV_TABLE -->

| Test | Metrik | Nokta sayısı | Model sayısı | ×1.2 bandında | Modeller üzerinden ortalama | Medyan hata | Ölçülen ÷ tahmin edilen, ortadaki %80 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Uzunluk (≤18K'dan 32K ve üzeri) | TTFT, yoğun | 10 | 4 | 50% | 62% | ×1.21 | ×0.80 – ×2.12 |
| Uzunluk (≤18K'dan 32K ve üzeri) | TTFT, MoE | 28 | 10 | 46% | 48% | ×1.22 | ×0.83 – ×1.74 |
| Uzunluk (≤18K'dan 32K ve üzeri) | TPS, spekülasyon kapalı | 28 | 13 | 100% | 100% | ×1.01 | ×0.96 – ×1.00 |
| Uzunluk (≤18K'dan 32K ve üzeri) | TPS, spekülasyon açık, dolgulu prompt'lar | 13 | 8 | 85% | 81% | ×1.06 | ×0.83 – ×1.06 |
| Tüm model dışarıda | TTFT, yoğun | 38 | 4 | 16% | 21% | ×1.50 | ×0.55 – ×1.75 |
| Tüm model dışarıda | TTFT, MoE | 86 | 10 | 50% | 42% | ×1.19 | ×0.67 – ×1.46 |
| Tüm model dışarıda | TPS, spekülasyon kapalı | 56 | 7 | 100% | 100% | ×1.01 | ×0.97 – ×1.02 |
| Tüm model dışarıda | TPS, spekülasyon açık, dolgulu prompt'lar | 37 | 8 | 78% | 74% | ×1.11 | ×0.76 – ×1.14 |

<!-- /CV_TABLE -->

- **Standart decode iki testte de ölçüme yakın;** artık yedi model sırayla dışarıda bırakılıyor.
- **Spekülatif decode'da** yaklaşık her beş hücrenin dördü ×1.2 bandında.
- **Dışarıda bırakılan bir modelin MoE TTFT'sinde** hücrelerin yarısı ×1.2 bandında, medyan hata ×1.19.
- **Yoğun TTFT'de** hücrelerin %16'sı ×1.2 bandında, medyan hata ×1.50. Dört yoğun modelin ulaştığı etkin hızlar, tek bir ortak değere sığmayacak kadar farklı.
- **Tek bir 16K ölçümü v1.1'de de işe yarıyor.** Dışarıda bırakılan her modelin tahminini Bölüm 10.6'daki gibi kendi 16K hücresiyle ölçeklediğimizde, 20K token'ın üzerindeki hücrelerde ×1.2 bandının payı %45'ten %69'a çıkıyor (29 hücre, 13 model), en büyük hata da 2.7 kattan 1.5 kata iniyor.

Gezgin'deki aralıklar bu hatalardan geliyor (Bölüm 7.5).

### 11.4. Kanıtların sınırları {#threats}

- **Az model.** Toplam on beş model, dördü yoğun, tek bir cihazda. TTFT hataları model başına tek bir çarpan gibi davrandığı için model sayısı hücre sayısından daha önemli.
- **v1.1'in puanları dışarıda bırakma puanlarıdır.** Denklemleri bu verileri görerek seçtik; bu, böyle puanları genellikle iyimserleştirir ([Varma ve Simon, 2006](https://doi.org/10.1186/1471-2105-7-91)). Başka modellerde doğruluk daha düşük olabilir: v1.0'da, ilk gruptan bir model dışarıda bırakıldığında MoE TTFT hücrelerinin %58'i ×1.2 bandındaydı, ikinci grubun MoE hücrelerinin ise hiçbiri. Modeller de farklı olduğundan aradaki fark yalnızca iyimserliği ölçmüyor.
- **Hücre başına iki veya üç istek.** Uzun prompt TTFT'si ve standart decode için yeterli, spekülatif decode için kaba (Bölüm 8.4).
- **Paylar motor derlemelerini tanımlıyor.** Koşuların çoğunda vLLM ve SGLang'in hızla değişen geliştirme derlemeleri kullanıldı. Qwen3.8-27B'nin daha yavaş SGLang derlemesinde beş noktanın hiçbiri ×1.2 bandında değildi.
- **Tek prompt ailesi.** İş yükünü dolgulu prompt'lar tanımlıyor. Belge ve kod spekülatif hızı farklı yönlerde değiştiriyor, Qwen3.8-Flash-Next'te belgelerin prefill'i de daha yavaştı.
- **Bazı girdiler varsayım:** parça boyutunu kaydetmeyen dört koşuda 8,192 token'lık parçalar, 0.8 ağırlık okuma payı, 0.9 bağlantı payı ve koşusu ağırlık formatını kaydetmemiş 13 tahminli satırda BF16.
- **Bazı referanslar yavaş olabilir.** Bir ve iki kullanıcıda ölçülmüş 147 satırın 13'ünde TTFT tek kullanıcıda daha yüksek; bu, yavaş bir ilk isteğe işaret ediyor.
- **Ayrıştırma tek değil.** Daha basit biçimler TTFT'de aynı puanı alıyor (Bölüm 9.8). Attention ve iletişim payları da bir terimin başka bir terimin hatasını nasıl üstlenebildiğini gösteriyor.

---

## Kısım III — Bulguları uygulamak {#part-applying}

---

## 12. Bir dağıtımı adım adım değerlendirmek {#putting-together}

### 12.1. Sırasıyla altı soru {#six-questions}

Her girdi için ölçülmüş mü, bir dosyadan mı okunmuş, kalibre mi edilmiş, varsayılmış mı not edin. Çıkan sonucu da kontrol edilecek bir tahmin sayın.

1. **Sığıyor mu?** Cihaz başına ağırlıkları bellek bütçesiyle karşılaştırın. Havuzun kalanı ÷ (bağlam × token başına önbellek baytı) oturum sayısını verir (Bölüm 6.1).
2. **Decode'u ne sınırlıyor?** Sabit ek yükü, ağırlık baytları ÷ bant genişliğini, bütün kullanıcıların kendi bağlamlarındaki önbellek okumalarını ve all-reduce'ları karşılaştırın (Bölüm 5.1). Bir adım kullanıcı başına bir token işler; spekülasyonla bu sayı taslak uzunluğu + 1 olur.
   - Yoğun ağırlıklarda okunan her bayta yaklaşık 2 × adımdaki token sayısı ÷ ağırlık başına bayt kadar FLOP düşer; bunu sırt noktasıyla karşılaştırın.
   - Uzman katmanlarında bu yaklaşık 2 × token sayısı × experts_per_token ÷ (kullanılan uzman sayısı × ağırlık başına bayt) olur.
   - Attention'da tasarım ve kernel belirler (Bölüm 5.5).
3. **Prefill ne kadar sürüyor?** Prompt'u Şekil 4'teki üç bölgeden birine yerleştirin ve FLOP sayısını tepe değere değil, gerçekte ulaşılan bir hıza bölün (Bölüm 4).
4. **Yük ne yapıyor?** Kullanıcı sayısı × prefill süresini yanıt uzunluğu × adım süresiyle karşılaştırın. Büyük olan, sınırı prefill'in mi decode'un mu koyduğunu söyler (Bölüm 6.4).
5. **Spekülasyon kazandırıyor mu?** Çevrim başına token × standart adım süresi ÷ çevrim süresi. Az kullanıcılı yoğun modellerde bir çevrimin maliyeti bir adımınkini pek aşmaz; MoE modellerinde ise bütün taslak token'larının uzmanlarını okur (Bölüm 5.7).
6. **Yayımlanan bir değer ne anlama geliyor?** Decode hızı mı, uçtan uca hız mı? İstekler nasıl geldi, ön-ek önbelleği isabeti var mıydı, çalışan istek sayısına sınır konmuş muydu (Bölüm 2)?

### 12.2. Hangi sayıya güvenmeli, neyi ölçmeli? {#decision}

| İhtiyacınız | Kullanın | Ne zaman kendiniz ölçmelisiniz? |
| --- | --- | --- |
| Kısa prompt TTFT'si ve TPS'si | Gezgin'deki ölçüm | Motor derlemeniz veya çalıştırma ayarlarınız satırdakinden farklıysa |
| Uzun bağlamda standart decode hızı | Hata aralığıyla birlikte tahmin | Satır aylar öncesine aitse: kendi derlemenizde tek bir 128/128 koşusu referansı yeniler. Önbellek BF16'da çalışacaksa modellenen önbellek büyümesini iki katına çıkarın |
| Spekülatif decode hızı | Benchmark'takilere benzeyen prompt'lar için kaba bir yol gösterici olarak tahmin | Belge, kod veya sohbet için her zaman, kendi prompt'larınızla |
| Uzun prompt'larda TTFT | Gecikme ve prompt uzunluğuyla ölçeklenmesi için yaklaşık bir yol gösterici olarak tahmin; hata aralığıyla birlikte okunur, bu aralık geçmiş hataları kaydeder, hiçbir şeyi garanti etmez | Bir gecikme hedefi taahhüt etmeden önce her zaman: yapılandırmanızda dolgulu tek bir 16K prompt |
| Yaklaşık 16K ölçüldükten sonra 32K veya 64K'da TTFT | `TTFT_128 + (TTFT_M − TTFT_128) × [prefill_time(N) − prefill_time(128)] ÷ [prefill_time(M) − prefill_time(128)]`; M ölçülen uzunluktur | Modelin eğrisi Gemma-4'teki gibi güçlü biçimde yukarı kıvrılıyorsa: en uzun prompt'u da ölçün |
| B300, RTX PRO 6000 veya Thor'da bunlardan herhangi biri | Senaryo olarak tahmin | Her karardan önce |
| Çok sayıda kullanıcıdan uzun prompt'lar | Ne tahminler ne de kapasite sütunları bunu öngörür | Kendi istek geliş düzeninizle bir yük testi yapın |

**Testimizden bir örnek.** Dört DGX Spark üzerindeki Qwen3.5-397B'nin 32K token'lık sorulara 15 saniye içinde yanıt vermeye başlaması gerektiğini varsayalım. v1.0, yalnızca 128 token satırından 37 s tahmin etti; buna bakılsa yapılandırma elenirdi. Tek bir 16K ölçümü 5.4 s sürdü ve tahmini bununla ölçekleyince 10.9 s çıktı. 32K'da ölçülen değer 11.3 s oldu. Sonuç sınıra yakın düşüyorsa tam uzunluğu da ölçün.

### 12.3. Çalışma rejimleri gezgini {#regime-explorer}

İkinci soru, beş maliyetten hangisinin en büyük olduğunu soruyor. Çalışma rejimleri gezgini bunu model sınıfları için yanıtlıyor; yanıtın cihaz, kullanıcı sayısı ve bağlamla nasıl değiştiğini görebilirsiniz. Kuramsal bir araçtır ve tahmin modelinden farklı bir hesap yapar: ölçülmüş bir satırdan başlamaz.

- **Kapsamı:** dört cihaz, dört örnek mimari (yoğun bir 27B model ile 35B, 117B ve 229B parametreli MoE modelleri), üç ağırlık formatı, TP boyutları, spekülasyon açık veya kapalı.
- **Hesaplanan:** örnek mimarilerin boyutları; herkese açık yapılandırmalardan yuvarlandı.
- **Spark'ta kalibre edilen:** v1.0'ın prefill, iletişim ve önbellek okuma payları. v1.0'ın iletişim payı hâlâ örtüşmeyi tanımlıyor, v1.1'inki artık tanımlamıyor (Bölüm 11.1).
- **Varsayılan:** sabit alt sınırlar, decode verimlilikleri, ağırlık okuma verimlilikleri, ağ adımı başına gecikmesiyle bağlantı hızları, her biri bir adımın 0.06'sına mal olan üç taslak token'ıyla 0.8 kabul oranı, 0.7 prefill etkileşimi ve FP8 önbellek.

Her hücre tek bir yükü (satırlar, eşzamanlı kullanıcı sayısı) kullanıcı başına tek bir bağlam uzunluğunda (sütunlar) gösterir. Sayı, kullanıcı başına decode hızıdır. Renk, modellenen en büyük maliyeti belirtir; nokta %15 içindeki başa baş durumları, taralı hücreler ise önbellekleri belleğe sığmayan yükleri gösterir. Bir hücreyi seçince dökümü açılır. Oturum sayısı 256'da kesilir; bu bir gösterim sınırıdır, cihazın özelliği değildir.

{% include inference-regimes.html %}
<sub><i>Şekil 20: Çalışma rejimleri gezgini, model sınıflarını temsil eden örnek mimarilerin kuramsal modeli.</i></sub>

Her seferinde tek bir ayarı değiştirin ve neyin değiştiğini izleyin:

| Şunu deneyin | Neye bakmalı? | Neden önemli? |
| --- | --- | --- |
| Tek kullanıcı, sağa doğru daha uzun bağlamlar | Sabit alt sınır yerinde dururken önbellek okumaları büyür, bazı satırlar renk değiştirir | Kısa bağlamda daha hızlı olan bir yapılandırma önde kalmayabilir |
| Kısa bağlam, yukarı doğru daha çok kullanıcı, yoğun model | Ağırlık okuması paylaşılır; toplam verim, kimsenin hızı pek düşmeden artar | Kaynakları daha iyi kullanmak ile daha hızlı yanıt vermek ayrı hedeflerdir |
| Aynısı bir MoE modeliyle | Uzman birleşimi genişler, ağırlık trafiği batch'le artar | Token başına etkin parametreler, batch'in trafiğini belirlemez |
| B300'de büyük MoE | Alt sınır, ağırlık okumaları ve önbellek okumaları arasındaki geçişler | Hızlı bellek, yavaş belleğin gizlediği maliyetleri ortaya çıkarır |
| Spark ve Thor | Bant genişliği eşit olduğu için okumalar benzer kalır, aritmetik farklılaşır | Hesaplama gücü oranı, hız oranını öngörmez |
| BF16 → FP8 → FP4 | Ağırlık trafiği düşer; önbellek okumaları, alt sınırlar ve iletişim düşmeyebilir | Kuantizasyon gecikmeyi baytlarla aynı katsayıya bölmez |
| Daha çok Spark, aynı iş yükü | Cihaz başına ağırlık okuması azalır, kolektif iletişim maliyeti ortaya çıkar | Daha çok cihaz, tek isteği pek hızlandırmadan bir modelin sığmasını sağlayabilir |
| Tam attention'lı bir modele karşı pencereli veya hibrit bir model | Eğimler ve taralı alan farklıdır | Örnek mimarilerin boyutları da farklı; bu yüzden görülen, tasarımların birleşik etkisidir |
| Küçük ve büyük batch'lerde spekülasyon | Doğrulama daha çok token'a yayılır, ama taslaklar birleşimi genişletir | Sabit kabul oranı bir girdidir, sizin prompt'larınız için bir tahmin değildir |
| Taralı bir hücrenin yanındaki renkli hücre | Bellek, hız hedefi kaçırılmadan önce de sonra da tükenebilir | Sığmayan bir hücre için hesaplanan hıza ulaşılamaz |

### 12.4. Üç çözümlü senaryo

Çalışma rejimleri gezgini, kendi örnek mimarileri ve varsayımlarıyla üç senaryoyu baştan sona hesaplıyor. Bunlar ölçüm değil, hesaptır:

{% include inference-regimes-table.html kind="worked" %}

---

## 13. Cihazlara göre kanıtlar ve sonraki adımlar {#devices}

| Cihaz | Uzun prompt tahminlerinin durumu | Dayanağı |
| --- | --- | --- |
| DGX Spark | **kalibre edilmiş** | 15 modelin 20 yapılandırmasıyla kalibre edildi; v1.0, kalibrasyonunda kullanılmayan dokuz modelde test edildi |
| DGX B300 | **senaryo** | Kendi 128 token satırları ve teknik belgesi, DGX Spark'ın paylarıyla |
| RTX PRO 6000 Blackwell | **senaryo** | aynı |
| Jetson AGX Thor | **senaryo** | aynı |

Kalibre edilmiş olması, tahmini olan 77 DGX Spark satırının her birinin kontrol edildiği anlamına gelmez. Payların bu cihazda kalibre edildiğini ve yöntemin onun üzerinde test edildiğini söyler.

### 13.1. Yayımlanmış sonuçlarla karşılaştırma {#external-comparison}

InferenceX, 8K token'da tek kullanıcı TTFT'lerini yayımlıyor. O satırlar için 128 token referansı yok; bu yüzden tabloda onları sabit maliyetler olmadan, yalnızca modellenen prefill'le karşılaştırıyoruz:

<!-- EXTERNAL_TABLE -->

| Yapılandırma, 8K token'lık prompt, tek kullanıcı | Ölçülen TTFT | Modellenen prefill, v1.0 | Ölçülen ÷ modellenen, v1.0 | Modellenen prefill, v1.1 | Ölçülen ÷ modellenen, v1.1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| MiniMax-M3, DGX B300, TP4, vLLM | 155.5 ms | 146 ms | 1.06 | 212 ms | 0.73 |
| MiniMax-M3, DGX B300, TP8, vLLM | 144.1 ms | 73 ms | 1.97 | 121 ms | 1.19 |
| DeepSeek-V4-Pro, DGX B300, TP4, SGLang | 353.8 ms | 404 ms | 0.88 | 556 ms | 0.64 |
| Qwen3.5-397B-A17B, RTX PRO 6000, PCIe üzerinden TP4, SGLang | 826.8 ms | 599 ms | 1.38 | 762 ms | 1.09 |

<!-- /EXTERNAL_TABLE -->

v1.0'ın paylarıyla TP4'teki iki B300 satırında fark %6 ve %14; diğer ikisi modellenenden 1.4 ve 2 kat uzun ölçülmüş. v1.1'in paylarıyla dördü de 1.6 katın içinde, ikisi daha uzun, ikisi daha kısa. Tahmin sabit maliyetleri dışarıda bıraktığı için, iki TP4 satırındaki gibi ondan düşük bir ölçüm, B300'ün Spark'ta kalibre edilmiş tek bir hızın izin verdiğinden daha hızlı prefill yaptığı anlamına geliyor. Tek bir kaynaktan dört satır doğrulama değil, bağlam bilgisidir; kalibrasyonda hiçbir rolleri yok.

### 13.2. Açık sorular {#next}

| Sıradaki değerlendirme | Yanıtlayacağı soru |
| --- | --- |
| **Her Gezgin satırında tek bir 16K token TTFT'si** | Bölüm 10.6'daki kazanç Gezgin'in genelinde de geçerli mi? |
| **Uzun prompt'larda BF16, FP8 ve FP4 MoE modelleri** | Tek bir hesaplama hızı, kalibrasyon dışındaki modellerde de tutuyor mu (Bölüm 11.2)? |
| **Daha çok yoğun model** | Ortak bir yoğun pay işe yarayabilir mi, yoksa yalnızca ölçülmüş bir pay mı? |
| Eksiksiz spekülasyon sayaçlarıyla belge, kod ve sohbet | Kabul ve çevrim maliyeti içerikle nasıl değişiyor? |
| Parça boyutu, önbellek hassasiyeti ve TP'nin kontrollü değiştirilmesi, profil çıkararak | Artık hata, modellenen hangi maliyete ait? |
| Aynı iş yüklerinde birkaç referans uzunluğu | Her ek ölçüm ne kadar doğruluk kazandırıyor? |
| B300, RTX PRO 6000 ve Thor'da uzun prompt'lar | Paylar cihazlar arasında hiç aktarılabiliyor mu? |
| Farklı uzunluklarda, farklı anlarda gelen istekler | Yük altındaki uzun prompt'lar için bir modelin ihtiyaç duyduğu veri |

Her birini önce güncel sürümle tahmin edecek, sonra ölçecek, ancak ondan sonra kalibrasyona ekleyeceğiz.

**Yeniden üretilebilirlik.** Kod, ölçümler ve kalibre edilen değerler çalışmanın GitHub'daki deposunda, `llm-inference-estimator` adıyla duruyor. Buradaki her kalibrasyon, puan, aralık ve üretilmiş tablo bunlardan yeniden hesaplanabilir; komutlar Ek C'nin sonunda.

---

## 14. Sonuç: 128 token'lık bir benchmark size ne söyler? {#conclusion}

**Bir yapılandırmanın ne hızda decode ettiğini söyler, uzun prompt'lar dahil;** yeter ki kullanacağınız derlemede çalıştırılmış olsun. Decode'da kısa ve uzun bir prompt neredeyse aynı işi yapar: aynı ağırlıklar, aynı kernel'ler, aynı ağ. Bağlamla büyüyen önbellek okuması genellikle bunların yanında küçüktür ve onu eklemek için basit bir geometri hesabı yeter. Tahmin modelinin kalibrasyonunda kullanılmayan dokuz modelde, kısa benchmark aynı oturumdan geldiğinde 31 standart decode tahmininin 28'i 1.2 kat içindeydi; benchmark aylar öncesine ait olduğunda yaklaşık yarısı. Benchmark satırlarını güncel tutmak, decode modelini inceltmekten daha değerli.

**Uzun bir prompt'u ne hızda işlediği hakkında çok daha az şey söyler.** 128 token'lık bir prompt bunu göstermek için fazla kısadır: sürenin çoğu ağırlıkları okumaya ve ek yüke gider. Her model donanımın aritmetiğinden kendine göre bir pay alır; ne kısa benchmark ne de başka modellerin payları bunu güvenilir biçimde gösterir. Tahmin modeli yine de modellerin çoğunda TTFT'nin prompt'la nasıl ölçeklendiğini gösterdi; hangi maliyetin belirleyici olduğunu görmek için bu yararlı. Mutlak değerleri daha az isabetliydi: altı modelle kalibre edildiğinde, sonraki dokuz modelde en çok beş kata kadar saptı. On beş modelle ve uzmanlar karması modelleri için tek bir etkin hızla kalibre edildiğinde ise medyan hatası, kalibrasyon dışında bırakılan bir uzmanlar karması modelinde yaklaşık 1.2 kat, yoğun bir modelde 1.5 kat oldu.

**Bir ölçüm daha, denediğimiz her şeyden daha çok yardımcı oluyor.** Yapılandırma başına tek bir 16K token TTFT'si, daha uzun 14 tahminin 11'ini 1.2 kat içine getirdi; bu ölçüm olmadan hiçbiri değildi. Medyan hata da ×2.27'den ×1.10'a indi. Eğrisi yukarı kıvrılan iki Gemma modelinde ise sonucu düzeltmedi. Bu kanıtlara dayanarak, yalnızca kısa prompt'ların ölçüldüğü her yerde bu ölçümü öneriyoruz; Gezgin'in protokolüne de eklemeyi planlıyoruz.

**Spekülatif Kod Çözme, yazacağı metinle ölçülmeli.** Belge ve kodda, diğer modellerden elde edilen ortak düzeltmeler aynı prompt türünden olsalar bile aktarılamadı; bir yapılandırmanın kendi belge oranıyla ise 8 uzun belge tahmininin 7'si 1.2 kat içinde kaldı.

Tahmin modeli, yapabildiği gösterilmiş işlerde yararlı: güncel bir decode ölçümüne bağlamı eklemek, TTFT'nin nasıl büyüdüğünü ve hangi maliyetin belirlediğini göstermek, sırada hangi yapılandırmanın ölçüleceğini seçmek. Ölçümün yerini tutmaz.

---

## Ek A. Token başına KV cache {#appendix-kv}

Her modelin bağlamdaki token başına ne sakladığını, yayımlanan yapılandırmasından, değer başına bir bayt (FP8) alarak ve tek cihaz için hesapladık. Oturum sütunları bunu uzunlukla çarpar. Bunlar saklama boyutlarıdır; bir decode adımının bunların ne kadarını okuduğu attention tasarımına bağlıdır (Bölüm 5.5). Pencereler ve yinelemeli durum oturum başına sabit bir miktar ekler; Gezgin bunu ayrıca sayar.

| Model | Attention | Token başına bayt | Bir 32K oturum | Bir 128K oturum |
| --- | --- | --- | --- | --- |
| GLM-4.6 / 4.7 | GQA, tam | 188,416 | 6.17 GB | 24.70 GB |
| Tencent Hy3 | GQA, tam | 163,840 | 5.37 GB | 21.47 GB |
| MiniMax-M2 / M2.5 / M2.7 | GQA, tam | 126,976 | 4.16 GB | 16.64 GB |
| Qwen3-235B-A22B | GQA, tam | 96,256 | 3.15 GB | 12.62 GB |
| GLM-4.5-Air | GQA, tam | 94,208 | 3.09 GB | 12.35 GB |
| MiniMax-M3.1-Flash | hibrit, indeks anahtarlarıyla | 69,120 | 2.26 GB | 9.06 GB |
| MiniMax-M3 | hibrit, indeks anahtarlarıyla | 68,736 | 2.25 GB | 9.01 GB |
| GLM-5 / 5.1 | MLA + seyrek attention | 54,912 | 1.80 GB | 7.20 GB |
| GLM-5.2 / 5.3 | MLA + seyrek attention | 47,616 | 1.56 GB | 6.24 GB |
| Gemma-4-31B | GQA + kayan pencere | 40,960 | 1.34 GB | 5.37 GB |
| DeepSeek-V3.1, Kimi-K2.x | MLA (her TP rank'ına kopyalanır) | 35,136 | 1.15 GB | 4.61 GB |
| Qwen3.6 / 3.8-27B | hibrit doğrusal (4 katmandan 1'i tam) | 32,768 | 1.07 GB | 4.29 GB |
| gpt-oss-120b | GQA, yarısı kayan pencere (128) | 18,432 | 604 MB | 2.42 GB |
| Qwen3.5-397B-A17B | hibrit doğrusal | 15,360 | 503 MB | 2.01 GB |
| Kimi-K3 | MLA türevi | 13,824 | 453 MB | 1.81 GB |
| Qwen3.6-35B-A3B | hibrit doğrusal | 10,240 | 336 MB | 1.34 GB |
| GLM-5.3-Flash | MLA + seyrek attention | 5,984 | 196 MB | 784 MB |
| Nemotron-3.5 (Mamba hybrid) | hibrit durum uzayı | 4,096 | 134 MB | 537 MB |
| DeepSeek-V4-Flash | sıkıştırılmış | 3,440 | 113 MB | 451 MB |
| DeepSeek-V4.1-Flash | sıkıştırılmış | 1,600 | 52 MB | 210 MB |

---

<!-- MODEL_SOURCES_START -->
<details markdown="1">
<summary>Mimari kaynakları: model yayıncılarının sabitlenmiş yapılandırmaları</summary>

Model boyutları ve katman türleri, model yayıncılarının bu yapılandırma dosyalarından geliyor. Depoda her birinin sürümü ve hash'i saklanıyor. Önbellek yerleşimi ve zamanlama ise uygulamaya ilişkin varsayımlardır; bir yapılandırma dosyası bunları tek başına doğrulamaz.

| Model | Yayıncının yapılandırması, kayıtlı sürümde |
| --- | --- |
| Amazon-Ergo | [Amazon-FMR/Ergo-bf16 · 173c7520f36a](https://huggingface.co/Amazon-FMR/Ergo-bf16/blob/173c7520f36aca27fd694aeb5835c42b1a182827/config.json) |
| DeepSeek-V3.1 | [deepseek-ai/DeepSeek-V3.1 · c0781d039fb7](https://huggingface.co/deepseek-ai/DeepSeek-V3.1/blob/c0781d039fb7a1ba2abc4add0bdc293e92d2b8db/config.json) |
| DeepSeek V4 Flash 0731 | [deepseek-ai/DeepSeek-V4-Flash-0731 · 7872f01b1d1f](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731/blob/7872f01b1d1fe23eabc4c98b48bffcef5a386062/config.json) |
| DeepSeek-V4-Flash-Vision-Exp | [deepseek-ai/DeepSeek-V4-Flash-Vision-Exp · 6821d6ad3681](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp/blob/6821d6ad3681a4b137b066b76094fa82ebd0a380/config.json) |
| DeepSeek-V4-Pro | [deepseek-ai/DeepSeek-V4-Pro · b5968e9190ef](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro/blob/b5968e9190ef611bbf34a7229255be88a0e937c1/config.json) |
| DeepSeek-V4-Pro-0813 | [deepseek-ai/DeepSeek-V4-Pro-0813 · 72e1d3230f6c](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813/blob/72e1d3230f6c080a530b0a1d46f8eb4602340597/config.json) |
| DeepSeek-V4.1-Flash | [deepseek-ai/DeepSeek-V4.1-Flash · dba1be0a40aa](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash/blob/dba1be0a40aa45a94ad051997016db3960a90277/config.json) |
| DeepSeek-V4.1-Flash-1017 | [deepseek-ai/DeepSeek-V4.1-Flash-1017 · 1bae0e108899](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017/blob/1bae0e1088993b9b82de08f59de5be5a34e42170/config.json) |
| DeepSeek-V4.1-Flash-1214 | [deepseek-ai/DeepSeek-V4.1-Flash-1214 · 1589ebaad349](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/blob/1589ebaad349c28fa53ee02584ff0b48c1728522/config.json) |
| ERNIE-5.5-Flash-Preview | [baidu/ERNIE-5.5-Flash-Preview-BF16 · 33a9925b1750](https://huggingface.co/baidu/ERNIE-5.5-Flash-Preview-BF16/blob/33a9925b17506c5ff57accac2b31a6520c951c4e/config.json) |
| Gemma-4-26B-A4B-it | [google/gemma-4-26b-a4b-it · 4d7ae4984b7d](https://huggingface.co/google/gemma-4-26b-a4b-it/blob/4d7ae4984b7db7de8f8457170b3f1a419ee76d52/config.json) |
| Gemma-4-31B-it | [google/gemma-4-31b-it · 842da3794eaa](https://huggingface.co/google/gemma-4-31b-it/blob/842da3794eaa0b77d5f08bae87a17459d91ff475/config.json) |
| GLM-4.5-Air | [zai-org/GLM-4.5-Air · a24ceef6ce4f](https://huggingface.co/zai-org/GLM-4.5-Air/blob/a24ceef6ce4f3536971efe9b778bdaa1bab18daa/config.json) |
| GLM-4.6 | [zai-org/GLM-4.6 · be72194883d9](https://huggingface.co/zai-org/GLM-4.6/blob/be72194883d968d7923a07e2f61681ea9a2826d1/config.json) |
| GLM-4.7 | [zai-org/GLM-4.7 · 602d01efcdd3](https://huggingface.co/zai-org/GLM-4.7/blob/602d01efcdd332c5238ca4bcede555defbe83eb7/config.json) |
| GLM-5 | [zai-org/GLM-5 · c183ef8c61fa](https://huggingface.co/zai-org/GLM-5/blob/c183ef8c61faee82855eca1ed9bb3a9a7ce3b0b2/config.json) |
| GLM-5.1 | [zai-org/GLM-5.1 · 26e1bd6e011f](https://huggingface.co/zai-org/GLM-5.1/blob/26e1bd6e011feb778d25ae34b09b07074139d92d/config.json) |
| GLM-5.2 | [zai-org/GLM-5.2 · cf457fa734ab](https://huggingface.co/zai-org/GLM-5.2/blob/cf457fa734ab149ffef225f80893eb38c6ff5cdc/config.json) |
| GLM-5.3 | [zai-org/GLM-5.3 · aca966e4e027](https://huggingface.co/zai-org/GLM-5.3/blob/aca966e4e02791568aa6a4ced368624b3d897f42/config.json) |
| GLM-5.3-Flash | [zai-org/GLM-5.3-Flash · eb9eb208eb0d](https://huggingface.co/zai-org/GLM-5.3-Flash/blob/eb9eb208eb0d988989d07a6a12d0fdeb5f52574a/config.json) |
| GPT-OSS 120B | [openai/gpt-oss-120b · b5c939de8f75](https://huggingface.co/openai/gpt-oss-120b/blob/b5c939de8f754692c1647ca79fbf85e8c1e70f8a/config.json) |
| Inkling | [thinkingmachines/Inkling · 828496eeae4c](https://huggingface.co/thinkingmachines/Inkling/blob/828496eeae4c243ff1a22f7f28ff83694f2f7bc9/config.json) |
| Inkling-2-Mini | [thinkingmachines/Inkling-2-Mini · 7a67ae2314b4](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/7a67ae2314b44ef05c87fd1d4d311c58aaeb18f6/config.json) |
| Kimi-K2-Thinking | [moonshotai/Kimi-K2-Thinking · a51ccc050d73](https://huggingface.co/moonshotai/Kimi-K2-Thinking/blob/a51ccc050d73dab088bf7b0e2dd9b30ae85a4e55/config.json) |
| Kimi-K2.5 | [moonshotai/Kimi-K2.5 · 4d01dfe0332d](https://huggingface.co/moonshotai/Kimi-K2.5/blob/4d01dfe0332d63057c186e0b262165819efb6611/config.json) |
| Kimi-K2.6 | [moonshotai/Kimi-K2.6 · 7eb5002f6aad](https://huggingface.co/moonshotai/Kimi-K2.6/blob/7eb5002f6aadc958aed6a9177b7ed26bb94011bb/config.json) |
| Kimi K3 | [moonshotai/Kimi-K3 · f831ab668142](https://huggingface.co/moonshotai/Kimi-K3/blob/f831ab66814297da540d832a5235f8e904f29d06/config.json) |
| Kimi-K3.1-Pro | [moonshotai/Kimi-K3.1-Pro · d9e99b0792a5](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/blob/d9e99b0792a5e93b78ea9bea62a68167e36ddd9e/config.json) |
| Laguna-S-2.1 | [poolside/Laguna-S-2.1 · 0f573140834b](https://huggingface.co/poolside/Laguna-S-2.1/blob/0f573140834b11cfac0c2af97a101a7a69a13e22/config.json) |
| MiMo-V2.5-Pro | [XiaomiMiMo/MiMo-V2.5-Pro · 21d1ecfecd7b](https://huggingface.co/XiaomiMiMo/MiMo-V2.5-Pro/blob/21d1ecfecd7bd70f31be25ca49d7edd21f003659/config.json) |
| MiMo-V2.6-Flash-RL | [XiaomiMiMo/MiMo-V2.6-Flash-RL · 5711b2681699](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Flash-RL/blob/5711b268169967567844e1e560e8a3966da959b1/config.json) |
| MiMo-V2.6-Pro-MOPD | [XiaomiMiMo/MiMo-V2.6-Pro-MOPD · adea8e2c5373](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Pro-MOPD/blob/adea8e2c5373181e5a973fa1ecb343cb31af214b/config.json) |
| MiMo-V2.6-Pro-RL | [XiaomiMiMo/MiMo-V2.6-Pro-RL · 73875d00b30a](https://huggingface.co/XiaomiMiMo/MiMo-V2.6-Pro-RL/blob/73875d00b30a89ef8cc353a0b60b0e9f9561952d/config.json) |
| MiniMax-M2 | [MiniMaxAI/MiniMax-M2 · 757303d492a5](https://huggingface.co/MiniMaxAI/MiniMax-M2/blob/757303d492a50514c312788b5247a4f696a4c6a3/config.json) |
| MiniMax-M2.5 | [MiniMaxAI/MiniMax-M2.5 · f710177d938e](https://huggingface.co/MiniMaxAI/MiniMax-M2.5/blob/f710177d938eff80b684d42c5aa84b382612f21f/config.json) |
| MiniMax-M2.7 | [MiniMaxAI/MiniMax-M2.7 · d494266a4aff](https://huggingface.co/MiniMaxAI/MiniMax-M2.7/blob/d494266a4affc0d2995ba1fa35c8481cbd84294b/config.json) |
| MiniMax-M3 | [MiniMaxAI/MiniMax-M3 · f0e1c1e04d40](https://huggingface.co/MiniMaxAI/MiniMax-M3/blob/f0e1c1e04d40177e4673a22097036854f536e9c0/config.json) |
| MiniMax-M3.1-Flash | [MiniMaxAI/MiniMax-M3.1-Flash · 2f33a8b9ae49](https://huggingface.co/MiniMaxAI/MiniMax-M3.1-Flash/blob/2f33a8b9ae49ce7b51c994df97166a7fd059bc2e/config.json) |
| Mistral-Large-4-1T-A52B | [mistralai/Mistral-Large-4-1T-A52B · af26e7869af6](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B/blob/af26e7869af601441d5cdf75a1272469ddc3d059/config.json) |
| Muse-Glimmer-30B | [meta-models/Muse-Glimmer-30B · a4e59da52a7b](https://huggingface.co/meta-models/Muse-Glimmer-30B/blob/a4e59da52a7bc87ae7251dd5545c0dd437c44b68/config.json) |
| Muse-Spark-Open-816B-A42B | [meta-models/Muse-Spark-Open-816B-A42B · 0fb02478b025](https://huggingface.co/meta-models/Muse-Spark-Open-816B-A42B/blob/0fb02478b02565b2ce7fc57e6051c91172774ac9/config.json) |
| Nemotron-3-Ultra | [nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16 · 77df655d5e9f](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Ultra-550B-A55B-BF16/blob/77df655d5e9f8362164ed14dd8b48f8bce657498/config.json) |
| NVIDIA-Nemotron-3.5-Bolt-74B-A9B | [nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16 · e09a4cedb178](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-BF16/blob/e09a4cedb1787db1760375ee5539f222cae0c672/config.json) |
| NVIDIA-Nemotron-3.5-Super-VL-120B-A12B | [nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16 · 1f8953f7f093](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16/blob/1f8953f7f0935358e3605150d22bc15df062061c/config.json) |
| Qwen3-235B-A22B | [Qwen/Qwen3-235B-A22B-Instruct-2507 · ac9c66cc9b46](https://huggingface.co/Qwen/Qwen3-235B-A22B-Instruct-2507/blob/ac9c66cc9b46af7306746a9250f23d47083d689e/config.json) |
| Qwen3-4B-Instruct-2507 | [Qwen/Qwen3-4B-Instruct-2507 · cdbee75f17c0](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/config.json) |
| Qwen3-Coder-30B-A3B-Instruct | [Qwen/Qwen3-Coder-30B-A3B-Instruct · b2cff646eb4b](https://huggingface.co/Qwen/Qwen3-Coder-30B-A3B-Instruct/blob/b2cff646eb4bb1d68355c01b18ae02e7cf42d120/config.json) |
| Qwen3-VL-30B-A3B-Instruct | [Qwen/Qwen3-VL-30B-A3B-Instruct · 9c4b90e1e4ba](https://huggingface.co/Qwen/Qwen3-VL-30B-A3B-Instruct/blob/9c4b90e1e4ba969fd3b5378b57d966d725f1b86c/config.json) |
| Qwen3.5-27B | [Qwen/Qwen3.5-27B · fc05daec18b0](https://huggingface.co/Qwen/Qwen3.5-27B/blob/fc05daec18b0a78c049392ed2e771dde82bdf654/config.json) |
| Qwen3.5-35B-A3B | [Qwen/Qwen3.5-35B-A3B · 59d61f3ce65a](https://huggingface.co/Qwen/Qwen3.5-35B-A3B/blob/59d61f3ce65a6d9863b86d2e96597125219dc754/config.json) |
| Qwen3.5-397B-A17B | [Qwen/Qwen3.5-397B-A17B · 8472618112ab](https://huggingface.co/Qwen/Qwen3.5-397B-A17B/blob/8472618112abcbd45acbcdc58436aff4233c23f7/config.json) |
| Qwen3.6-27B | [Qwen/Qwen3.6-27B · 6a9e13bd6fc8](https://huggingface.co/Qwen/Qwen3.6-27B/blob/6a9e13bd6fc8f0983b9b99948120bc37f49c13e9/config.json) |
| Qwen3.6-35B-A3B | [Qwen/Qwen3.6-35B-A3B · 995ad96eacd9](https://huggingface.co/Qwen/Qwen3.6-35B-A3B/blob/995ad96eacd98c81ed38be0c5b274b04031597b0/config.json) |
| Qwen3.8-2.4T-A95B | [Qwen/Qwen3.8-2.4T-A95B · 207bd685a7e3](https://huggingface.co/Qwen/Qwen3.8-2.4T-A95B/blob/207bd685a7e3696cfaff12ded7c6a7ea0f88c996/config.json) |
| Qwen3.8-27B | [Qwen/Qwen3.8-27B · 1d4bf0f2ff60](https://huggingface.co/Qwen/Qwen3.8-27B/blob/1d4bf0f2ff6012fd82039f2fa52739d0dd7c60c0/config.json) |
| Qwen3.8-Flash-Next | [Qwen/Qwen3.8-Flash-Next · de4b8e4d43b9](https://huggingface.co/Qwen/Qwen3.8-Flash-Next/blob/de4b8e4d43b917e7706784d8bb445c9af86a3540/config.json) |
| Qwen4-35B-A3B | [Qwen/Qwen4-35B-A3B · 849378c8db0d](https://huggingface.co/Qwen/Qwen4-35B-A3B/blob/849378c8db0d4537b7c6731738147378729d8920/config.json) |
| Ripple-65B-Preview | [ricursiveAI/Ripple-65B-Preview · 4f872a1ef137](https://huggingface.co/ricursiveAI/Ripple-65B-Preview/blob/4f872a1ef1376a1962c56bab6d874d017be7eb96/config.json) |
| Step-5-Preview | [stepfun-ai/Step-5-Preview · 364b3b03fed2](https://huggingface.co/stepfun-ai/Step-5-Preview/blob/364b3b03fed2477aa0953fe855a2c4c8c48ee3cc/config.json) |
| Tencent-Hy3 | [tencent/Hy3 · a960ebc3da32](https://huggingface.co/tencent/Hy3/blob/a960ebc3da325ba167f069f76c41eb62c9280d22/config.json) |
| Tencent-Hy4-flash | [tencent/Hy4-flash · eccd3123eec7](https://huggingface.co/tencent/Hy4-flash/blob/eccd3123eec73f2040f4c9ed0de1883593470510/config.json) |
| Tencent-Hy4-preview | [tencent/Hy4-preview · 705d81ee5156](https://huggingface.co/tencent/Hy4-preview/blob/705d81ee51566a186d645b74c974d642ef2828fe/config.json) |

</details>
<!-- MODEL_SOURCES_END -->

## Ek B. Uzun prompt ölçümleri {#appendix-measurements}

<!-- APPENDIX_B -->


Tahmin modelinin ilk gruptan kullandığı bütün hücreler, tekrarlar dahil, kaynaktaki sırasıyla. Koşu kayıtlarında kullanılmayan hücreler de var: 2 Aralık'ta farklı uzunluklarda kabulü ölçen ve prompt token'larının %6–27'si önbellekten karşılanan seri (Bölüm 8.3), bir belge hücresi daha ve birkaç 128 token tekrarı. Tek kullanıcı; her değer iki veya üç isteğin ortalaması (aralarındaki fark Bölüm 8.4'te ve koşu kayıtlarında). Dolgulu, gerçek belgeli ve kodlu prompt'ları Bölüm 8.2'de anlatıyoruz; 128 token'lık köprü ölçümü, satırın kendi derlemesinde benzersiz ön ekle alınan ölçümdür (Bölüm 8.5). Çizgi, değerin ölçülmediğini veya nedeni kaynak kaydında tutularak dışarıda bırakıldığını gösterir. Decode hızı, 1000 ÷ milisaniye cinsinden kayıtlı ITL'dir.

| Yapılandırma | Prompt token sayısı | Yanıt token sayısı | Spekülasyon | Prompt | KV cache | TTFT (ms) | Decode (tok/s) |
| --- | ---: | ---: | --- | --- | --- | ---: | ---: |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | 4,096 | 16 | açık | dolgulu | FP8 | 1,875 | — |
|  | 16,384 | 16 | açık | dolgulu |  | 10,181 | — |
|  | 65,536 | 16 | açık | dolgulu |  | 54,208 | — |
|  | 32,768 | 256 | açık | dolgulu |  | 22,804 | 28.4 |
|  | 1,024 | 256 | açık | dolgulu |  | 504 | 34.2 |
|  | 1,024 | 256 | kapalı | dolgulu |  | 444 | 11.1 |
|  | 32,768 | 256 | kapalı | dolgulu |  | 19,708 | 10.6 |
|  | 1,106 | 256 | açık | gerçek belge |  | 543 | 30.8 |
|  | 958 | 256 | açık | kod |  | 416 | 26.3 |
|  | 4,335 | 256 | açık | gerçek belge |  | 1,971 | 27.1 |
|  | 17,854 | 256 | açık | gerçek belge |  | 9,631 | 26.5 |
|  | 36,889 | 256 | açık | gerçek belge |  | 22,713 | 30.5 |
|  | 74,518 | 256 | açık | gerçek belge |  | 56,963 | 29.2 |
|  | 4,096 | 256 | açık | dolgulu |  | 1,881 | 32.8 |
|  | 16,384 | 256 | açık | dolgulu |  | 8,953 | 31.9 |
|  | 65,536 | 256 | açık | dolgulu |  | 48,257 | 30.7 |
|  | 4,096 | 256 | kapalı | dolgulu |  | 1,815 | 11.0 |
|  | 16,384 | 256 | kapalı | dolgulu |  | 8,938 | 10.8 |
|  | 65,536 | 256 | kapalı | dolgulu |  | 47,705 | 10.1 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | 128 | 128 | açık | 128 token'lık köprü ölçümü | BF16 | 334 | 36.2 |
|  | 4,096 | 16 | açık | dolgulu |  | 1,859 | — |
|  | 16,384 | 16 | açık | dolgulu |  | 7,072 | — |
|  | 65,536 | 16 | açık | dolgulu |  | 29,184 | — |
|  | 32,768 | 256 | açık | dolgulu |  | 14,693 | 23.6 |
|  | 1,024 | 256 | açık | dolgulu |  | 661 | 26.0 |
|  | 1,024 | 256 | kapalı | dolgulu |  | — | 16.9 |
|  | 32,768 | 256 | kapalı | dolgulu |  | 16,627 | 16.8 |
|  | 1,105 | 256 | açık | gerçek belge |  | 1,329 | 22.6 |
|  | 957 | 256 | açık | kod |  | 781 | 18.5 |
|  | 4,334 | 256 | açık | gerçek belge |  | 2,847 | 24.0 |
|  | 17,855 | 256 | açık | gerçek belge |  | 10,397 | 22.1 |
|  | 36,889 | 256 | açık | gerçek belge |  | 20,987 | 22.5 |
|  | 74,520 | 256 | açık | gerçek belge |  | 45,193 | 23.4 |
|  | 4,096 | 256 | açık | dolgulu |  | 3,121 | 24.7 |
|  | 16,384 | 256 | açık | dolgulu |  | 7,117 | 24.9 |
|  | 65,536 | 256 | açık | dolgulu |  | 29,245 | 24.4 |
|  | 4,096 | 256 | kapalı | dolgulu |  | — | 16.8 |
|  | 16,384 | 256 | kapalı | dolgulu |  | 7,380 | 16.5 |
|  | 65,536 | 256 | kapalı | dolgulu |  | 28,444 | 16.7 |
|  | 1,105 | 256 | açık | gerçek belge |  | 850 | 23.4 |
|  | 4,096 | 256 | açık | dolgulu |  | 1,836 | 25.8 |
|  | 16,384 | 256 | açık | dolgulu |  | 7,359 | 24.6 |
|  | 17,854 | 256 | açık | gerçek belge |  | 14,902 | 21.3 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | 4,096 | 16 | açık | dolgulu | FP8 | 1,688 | — |
|  | 16,384 | 16 | açık | dolgulu |  | 7,079 | — |
|  | 65,536 | 16 | açık | dolgulu |  | 27,850 | — |
|  | 32,768 | 256 | açık | dolgulu |  | 13,585 | 26.7 |
|  | 1,024 | 256 | açık | dolgulu |  | 619 | 29.6 |
|  | 1,024 | 256 | kapalı | dolgulu |  | 724 | 30.0 |
|  | 32,768 | 256 | kapalı | dolgulu |  | 14,492 | 27.9 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | 128 | 128 | açık | 128 token'lık köprü ölçümü | FP8 | 499 | 32.9 |
|  | 4,096 | 16 | açık | dolgulu |  | 2,415 | — |
|  | 16,384 | 16 | açık | dolgulu |  | 10,251 | — |
|  | 65,536 | 16 | açık | dolgulu |  | 53,997 | — |
|  | 32,768 | 256 | açık | dolgulu |  | 22,638 | 22.1 |
|  | 1,024 | 256 | açık | dolgulu |  | 742 | 22.6 |
|  | 1,024 | 256 | kapalı | dolgulu |  | 789 | 26.5 |
|  | 32,768 | 256 | kapalı | dolgulu |  | 16,628 | 25.8 |
|  | 1,029 | 256 | açık | gerçek belge |  | 976 | 35.2 |
|  | 850 | 256 | açık | kod |  | 692 | 28.6 |
|  | 4,181 | 256 | açık | gerçek belge |  | 2,506 | 39.1 |
|  | 17,249 | 256 | açık | gerçek belge |  | 10,608 | 37.0 |
|  | 35,800 | 256 | açık | gerçek belge |  | 24,846 | 29.9 |
|  | 72,642 | 256 | açık | gerçek belge |  | 61,824 | 32.5 |
|  | 4,096 | 256 | kapalı | dolgulu |  | 2,458 | 26.6 |
|  | 16,384 | 256 | kapalı | dolgulu |  | 7,444 | 25.8 |
|  | 65,536 | 256 | kapalı | dolgulu |  | 40,786 | 24.7 |
|  | 1,029 | 256 | açık | gerçek belge |  | 803 | 34.5 |
|  | 4,096 | 256 | açık | dolgulu |  | 2,432 | 22.6 |
|  | 16,384 | 256 | açık | dolgulu |  | 10,520 | 24.1 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | 128 | 128 | açık | 128 token'lık köprü ölçümü | FP8 | 407 | 54.3 |
|  | 4,096 | 16 | açık | dolgulu |  | 1,679 | — |
|  | 16,384 | 16 | açık | dolgulu |  | 5,357 | — |
|  | 65,536 | 16 | açık | dolgulu |  | 26,401 | — |
|  | 32,768 | 256 | açık | dolgulu |  | 11,403 | 29.0 |
|  | 1,024 | 256 | açık | dolgulu |  | 481 | 37.5 |
|  | 1,029 | 256 | açık | gerçek belge |  | 765 | 49.8 |
|  | 852 | 256 | açık | kod |  | 647 | 38.9 |
|  | 4,182 | 256 | açık | gerçek belge |  | 1,482 | 56.2 |
|  | 17,250 | 256 | açık | gerçek belge |  | 5,619 | 48.1 |
|  | 35,800 | 256 | açık | gerçek belge |  | 12,634 | 49.5 |
|  | 72,643 | 256 | açık | gerçek belge |  | 30,548 | 32.7 |
|  | 4,096 | 256 | kapalı | dolgulu |  | 1,370 | 37.3 |
|  | 16,384 | 256 | kapalı | dolgulu |  | 4,988 | 36.6 |
|  | 65,536 | 256 | kapalı | dolgulu |  | 27,928 | 34.8 |
|  | 1,030 | 256 | açık | gerçek belge |  | 499 | 51.0 |
|  | 4,096 | 256 | açık | dolgulu |  | 1,459 | 37.2 |
|  | 16,384 | 256 | açık | dolgulu |  | 5,604 | 37.0 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | 4,096 | 16 | açık | dolgulu | BF16 | 2,680 | — |
|  | 16,384 | 16 | açık | dolgulu |  | 5,786 | — |
|  | 65,536 | 16 | açık | dolgulu |  | 26,533 | — |
|  | 32,768 | 256 | açık | dolgulu |  | 12,319 | 46.7 |
|  | 1,024 | 256 | açık | dolgulu |  | — | 44.2 |
|  | 1,024 | 256 | kapalı | dolgulu |  | — | 39.4 |
|  | 32,768 | 256 | kapalı | dolgulu |  | 12,714 | 33.9 |
| DeepSeek-V4.1-Flash-1017, FP8, 4× DGX Spark, TP4, vLLM, DSpark, 5 taslak token | 65,536 | 16 | açık | dolgulu | BF16 | 33,752 | — |
|  | 1,024 | 256 | kapalı | dolgulu |  | 863 | 15.4 |
|  | 32,768 | 256 | kapalı | dolgulu |  | 16,734 | 15.4 |
|  | 986 | 256 | açık | gerçek belge |  | 1,353 | 49.8 |
|  | 861 | 256 | açık | kod |  | 905 | 44.1 |
|  | 3,999 | 256 | açık | gerçek belge |  | 2,559 | 49.8 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | 128 | 128 | kapalı | 128 token'lık köprü ölçümü | BF16 | 178 | 9.5 |
|  | 1,106 | 256 | kapalı | gerçek belge |  | 472 | 9.4 |
|  | 958 | 256 | kapalı | kod |  | 465 | 9.4 |
|  | 4,334 | 256 | kapalı | gerçek belge |  | 1,668 | 9.3 |
|  | 17,853 | 256 | kapalı | gerçek belge |  | 7,364 | 9.0 |
|  | 36,889 | 256 | kapalı | gerçek belge |  | 17,619 | 8.9 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | 128 | 128 | kapalı | dolgulu | BF16 | 123 | 12.7 |
|  | 1,024 | 256 | kapalı | dolgulu |  | 315 | 12.6 |
|  | 4,096 | 256 | kapalı | dolgulu |  | 1,286 | 12.5 |
|  | 16,384 | 256 | kapalı | dolgulu |  | 5,791 | 12.0 |
|  | 17,854 | 256 | kapalı | gerçek belge |  | 6,421 | 11.9 |
|  | 36,889 | 256 | kapalı | gerçek belge |  | 15,402 | 11.2 |
|  | 74,520 | 256 | kapalı | gerçek belge |  | 39,128 | 10.0 |
|  | 32,768 | 256 | kapalı | dolgulu |  | 13,392 | 11.3 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | 128 | 128 | kapalı | dolgulu | BF16 | 170 | 8.0 |
|  | 1,024 | 256 | kapalı | dolgulu |  | 482 | 8.0 |
|  | 4,096 | 256 | kapalı | dolgulu |  | 1,829 | 8.0 |
|  | 16,384 | 256 | kapalı | dolgulu |  | 7,961 | 7.8 |
|  | 17,854 | 256 | kapalı | gerçek belge |  | 8,608 | 7.7 |
|  | 36,890 | 256 | kapalı | gerçek belge |  | 19,835 | 7.4 |
|  | 74,520 | 256 | kapalı | gerçek belge |  | 48,340 | 6.9 |

<!-- /APPENDIX_B -->

---

## Ek C. Doğrulama noktaları {#appendix-validation}

<!-- APPENDIX_C -->


Bölüm 9.7'deki dışarıda bırakma ve uzunluk testlerinin bütün noktaları, v1.0 ile. Tahminler, o noktaların dışarıda tutulduğu kalibrasyondan gelir; ölçülen TTFT kayıtlı ortalama, ölçülen TPS ise 1000 ÷ kayıtlı ITL'dir. Son sütun ölçüleni tahmin edilene böler. Uzunluk testi 18K token'ın üzerindeki bütün hücreleri her kalibrasyondan gizler, 32K ve üzerini değerlendirir. Aktarım, modelin bütün derlemelerini ve TP boyutlarını gizler. Her kontrol yapılandırmanın 128 token referansından, satır başka bir derlemeyle ölçülmüşse derlemenin kendi 128 token hücresinden başlar; spekülatif satırların standart decode uzunluk kontrolleri ise spekülasyon kapalı en kısa noktalarından başlar.

**Uzunluk ekstrapolasyonu**

| Yapılandırma | Metrik | Spekülasyon | Prompt token sayısı | Prompt | Tahmin edilen | Ölçülen | Ölçülen ÷ tahmin edilen |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TPS | açık | 32,768 | dolgulu | 41.0 | 46.7 | ×1.14 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TPS | kapalı | 32,768 | dolgulu | 36.3 | 33.9 | ×0.93 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 10,894.8 | 12,319.0 | ×1.13 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 22,015.6 | 26,533.0 | ×1.21 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 32,768 | dolgulu | 21.5 | 22.1 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 35,800 | gerçek belge | 33.0 | 29.9 | ×0.91 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 72,642 | gerçek belge | 32.5 | 32.5 | ×1.00 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | kapalı | 32,768 | dolgulu | 26.0 | 25.8 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | kapalı | 65,536 | dolgulu | 25.5 | 24.7 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 20,210.4 | 22,638.0 | ×1.12 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 35,800 | gerçek belge | 22,419.4 | 24,846.0 | ×1.11 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 42,087.3 | 53,997.0 | ×1.28 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 72,642 | gerçek belge | 47,093.3 | 61,824.0 | ×1.31 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 32,768 | dolgulu | 35.7 | 29.0 | ×0.81 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 35,800 | gerçek belge | 48.0 | 49.5 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 72,643 | gerçek belge | 47.5 | 32.7 | ×0.69 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 10,329.7 | 11,403.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 35,800 | gerçek belge | 11,448.4 | 12,634.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 21,421.3 | 26,401.0 | ×1.23 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 72,643 | gerçek belge | 23,957.8 | 30,548.0 | ×1.28 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TPS | açık | 32,768 | dolgulu | 28.0 | 26.7 | ×0.95 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TPS | kapalı | 32,768 | dolgulu | 29.1 | 27.9 | ×0.96 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 16,564.1 | 13,585.0 | ×0.82 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 33,119.5 | 27,850.0 | ×0.84 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 36,890 | gerçek belge | 7.4 | 7.4 | ×0.99 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 74,520 | gerçek belge | 6.9 | 6.9 | ×0.99 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TTFT (ms) | kapalı | 36,890 | gerçek belge | 19,110.8 | 19,835.0 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TTFT (ms) | kapalı | 74,520 | gerçek belge | 43,015.9 | 48,340.0 | ×1.12 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 32,768 | dolgulu | 31.8 | 28.4 | ×0.89 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 36,889 | gerçek belge | 28.6 | 30.5 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 65,536 | dolgulu | 30.8 | 30.7 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 74,518 | gerçek belge | 27.6 | 29.2 | ×1.06 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | kapalı | 32,768 | dolgulu | 10.6 | 10.6 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | kapalı | 65,536 | dolgulu | 10.2 | 10.1 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 32,768 | dolgulu | 11.4 | 11.3 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 36,889 | gerçek belge | 11.3 | 11.2 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 74,520 | gerçek belge | 10.1 | 10.0 | ×0.99 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TTFT (ms) | kapalı | 32,768 | dolgulu | 12,420.2 | 13,392.0 | ×1.08 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TTFT (ms) | kapalı | 36,889 | gerçek belge | 14,276.5 | 15,402.0 | ×1.08 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TTFT (ms) | kapalı | 74,520 | gerçek belge | 33,263.5 | 39,128.0 | ×1.18 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | TPS | kapalı | 36,889 | gerçek belge | 8.9 | 8.9 | ×1.01 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | TTFT (ms) | kapalı | 36,889 | gerçek belge | 14,308.5 | 17,619.0 | ×1.23 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 32,768 | dolgulu | 24.9 | 23.6 | ×0.95 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 36,889 | gerçek belge | 22.0 | 22.5 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 65,536 | dolgulu | 24.9 | 24.4 | ×0.98 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 74,520 | gerçek belge | 22.0 | 23.4 | ×1.06 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | kapalı | 32,768 | dolgulu | 16.9 | 16.8 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | kapalı | 65,536 | dolgulu | 16.9 | 16.7 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 15,532.2 | 14,693.0 | ×0.95 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 36,889 | gerçek belge | 17,819.3 | 20,987.0 | ×1.18 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 31,168.1 | 29,184.0 | ×0.94 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 31,168.1 | 29,245.0 | ×0.94 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 74,520 | gerçek belge | 35,721.0 | 45,193.0 | ×1.27 |

**Tüm modeli dışarıda bırakan aktarım**

| Yapılandırma | Metrik | Spekülasyon | Prompt token sayısı | Prompt | Tahmin edilen | Ölçülen | Ölçülen ÷ tahmin edilen |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TPS | açık | 1,024 | dolgulu | 39.1 | 44.2 | ×1.13 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TPS | açık | 32,768 | dolgulu | 33.8 | 46.7 | ×1.38 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 1,504.1 | 2,680.0 | ×1.78 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 5,320.7 | 5,786.0 | ×1.09 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 10,812.4 | 12,319.0 | ×1.14 |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 22,898.9 | 26,533.0 | ×1.16 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 1,024 | dolgulu | 23.4 | 22.6 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 1,029 | gerçek belge | 18.3 | 35.2 | ×1.93 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 1,029 | gerçek belge | 18.3 | 34.5 | ×1.89 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 4,096 | dolgulu | 22.9 | 22.6 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 4,181 | gerçek belge | 17.8 | 39.1 | ×2.19 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 16,384 | dolgulu | 22.1 | 24.1 | ×1.09 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 17,249 | gerçek belge | 17.2 | 37.0 | ×2.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 32,768 | dolgulu | 22.1 | 22.1 | ×1.00 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 35,800 | gerçek belge | 17.3 | 29.9 | ×1.73 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TPS | açık | 72,642 | gerçek belge | 17.6 | 32.5 | ×1.85 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 1,024 | dolgulu | 823.4 | 742.0 | ×0.90 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 1,029 | gerçek belge | 825.8 | 976.0 | ×1.18 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 1,029 | gerçek belge | 825.8 | 803.0 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 2,345.8 | 2,415.0 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 2,345.8 | 2,432.0 | ×1.04 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 4,181 | gerçek belge | 2,388.4 | 2,506.0 | ×1.05 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 9,165.2 | 10,251.0 | ×1.12 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 9,165.2 | 10,520.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 17,249 | gerçek belge | 10,036.0 | 10,608.0 | ×1.06 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 19,347.1 | 22,638.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 35,800 | gerçek belge | 21,585.8 | 24,846.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 42,534.6 | 53,997.0 | ×1.27 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 72,642 | gerçek belge | 48,112.5 | 61,824.0 | ×1.28 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 1,024 | dolgulu | 43.2 | 37.5 | ×0.87 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 1,029 | gerçek belge | 33.7 | 49.8 | ×1.48 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 1,030 | gerçek belge | 33.6 | 51.0 | ×1.52 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 4,096 | dolgulu | 42.1 | 37.2 | ×0.88 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 4,182 | gerçek belge | 32.8 | 56.2 | ×1.71 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 16,384 | dolgulu | 40.7 | 37.0 | ×0.91 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 17,250 | gerçek belge | 31.8 | 48.1 | ×1.51 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 32,768 | dolgulu | 40.7 | 29.0 | ×0.71 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 35,800 | gerçek belge | 31.9 | 49.5 | ×1.55 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TPS | açık | 72,643 | gerçek belge | 32.4 | 32.7 | ×1.01 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 1,024 | dolgulu | 483.8 | 481.0 | ×0.99 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 1,029 | gerçek belge | 485.0 | 765.0 | ×1.58 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 1,030 | gerçek belge | 485.3 | 499.0 | ×1.03 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 1,245.3 | 1,679.0 | ×1.35 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 1,245.3 | 1,459.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 4,182 | gerçek belge | 1,266.9 | 1,482.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 4,656.4 | 5,357.0 | ×1.15 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 4,656.4 | 5,604.0 | ×1.20 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 17,250 | gerçek belge | 5,092.1 | 5,619.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 9,749.1 | 11,403.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 35,800 | gerçek belge | 10,868.8 | 12,634.0 | ×1.16 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 21,346.4 | 26,401.0 | ×1.24 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | açık | 72,643 | gerçek belge | 24,136.6 | 30,548.0 | ×1.27 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TPS | açık | 1,024 | dolgulu | 28.7 | 29.6 | ×1.03 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TPS | açık | 32,768 | dolgulu | 27.5 | 26.7 | ×0.97 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 1,024 | dolgulu | 927.6 | 619.0 | ×0.67 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 2,477.3 | 1,688.0 | ×0.68 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 9,016.0 | 7,079.0 | ×0.79 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 18,006.0 | 13,585.0 | ×0.75 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 36,272.8 | 27,850.0 | ×0.77 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 1,024 | dolgulu | 8.0 | 8.0 | ×1.00 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 4,096 | dolgulu | 7.9 | 8.0 | ×1.01 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 16,384 | dolgulu | 7.4 | 7.8 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 17,854 | gerçek belge | 7.4 | 7.7 | ×1.04 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 36,890 | gerçek belge | 6.8 | 7.4 | ×1.08 |
| Qwen3.8-27B, FP8, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 74,520 | gerçek belge | 5.9 | 6.9 | ×1.17 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 958 | kod | 40.4 | 26.3 | ×0.65 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 1,024 | dolgulu | 44.1 | 34.2 | ×0.78 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 1,106 | gerçek belge | 51.9 | 30.8 | ×0.59 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 4,096 | dolgulu | 43.4 | 32.8 | ×0.76 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 4,335 | gerçek belge | 50.8 | 27.1 | ×0.53 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 16,384 | dolgulu | 39.3 | 31.9 | ×0.81 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 17,854 | gerçek belge | 45.3 | 26.5 | ×0.58 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 32,768 | dolgulu | 36.2 | 28.4 | ×0.78 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 36,889 | gerçek belge | 40.8 | 30.5 | ×0.75 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 65,536 | dolgulu | 32.0 | 30.7 | ×0.96 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TPS | açık | 74,518 | gerçek belge | 34.6 | 29.2 | ×0.84 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 1,024 | dolgulu | 12.6 | 12.6 | ×1.00 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 4,096 | dolgulu | 12.3 | 12.5 | ×1.02 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 16,384 | dolgulu | 11.2 | 12.0 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 17,854 | gerçek belge | 11.1 | 11.9 | ×1.07 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 32,768 | dolgulu | 10.1 | 11.3 | ×1.12 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 36,889 | gerçek belge | 9.9 | 11.2 | ×1.13 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.34, spekülasyon yok | TPS | kapalı | 74,520 | gerçek belge | 8.0 | 10.0 | ×1.25 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | TPS | kapalı | 958 | kod | 9.7 | 9.4 | ×0.97 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | TPS | kapalı | 1,106 | gerçek belge | 9.7 | 9.4 | ×0.97 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | TPS | kapalı | 4,334 | gerçek belge | 9.5 | 9.3 | ×0.98 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | TPS | kapalı | 17,853 | gerçek belge | 8.8 | 9.0 | ×1.02 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, vLLM v0.32, spekülasyon yok | TPS | kapalı | 36,889 | gerçek belge | 8.0 | 8.9 | ×1.12 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 957 | kod | 23.4 | 18.5 | ×0.79 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 1,024 | dolgulu | 24.8 | 26.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 1,105 | gerçek belge | 30.0 | 22.6 | ×0.75 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 1,105 | gerçek belge | 30.0 | 23.4 | ×0.78 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 4,096 | dolgulu | 24.7 | 24.7 | ×1.00 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 4,096 | dolgulu | 24.7 | 25.8 | ×1.04 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 4,334 | gerçek belge | 29.9 | 24.0 | ×0.80 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 16,384 | dolgulu | 24.2 | 24.9 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 16,384 | dolgulu | 24.2 | 24.6 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 17,854 | gerçek belge | 29.2 | 21.3 | ×0.73 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 17,855 | gerçek belge | 29.2 | 22.1 | ×0.75 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 32,768 | dolgulu | 23.8 | 23.6 | ×0.99 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 36,889 | gerçek belge | 28.8 | 22.5 | ×0.78 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 65,536 | dolgulu | 24.0 | 24.4 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TPS | açık | 74,520 | gerçek belge | 29.0 | 23.4 | ×0.81 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 957 | kod | 582.7 | 781.0 | ×1.34 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 1,024 | dolgulu | 605.7 | 661.0 | ×1.09 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 1,105 | gerçek belge | 633.6 | 1,329.0 | ×2.10 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 1,105 | gerçek belge | 633.6 | 850.0 | ×1.34 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 1,686.0 | 1,859.0 | ×1.10 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 1,686.0 | 3,121.0 | ×1.85 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 4,096 | dolgulu | 1,686.0 | 1,836.0 | ×1.09 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 4,334 | gerçek belge | 2,094.2 | 2,847.0 | ×1.36 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 7,008.6 | 7,072.0 | ×1.01 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 7,008.6 | 7,117.0 | ×1.02 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 16,384 | dolgulu | 7,008.6 | 7,359.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 17,854 | gerçek belge | 7,854.2 | 14,902.0 | ×1.90 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 17,855 | gerçek belge | 7,854.5 | 10,397.0 | ×1.32 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 14,128.8 | 14,693.0 | ×1.04 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 36,889 | gerçek belge | 16,246.0 | 20,987.0 | ×1.29 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 28,448.9 | 29,184.0 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 28,448.9 | 29,245.0 | ×1.03 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | açık | 74,520 | gerçek belge | 32,655.1 | 45,193.0 | ×1.38 |

**Uzunluk ekstrapolasyonu: Qwen3.8-27B'nin daha yavaş SGLang derlemesi**

| Yapılandırma | Metrik | Spekülasyon | Prompt token sayısı | Prompt | Tahmin edilen | Ölçülen | Ölçülen ÷ tahmin edilen |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TTFT (ms) | açık | 32,768 | dolgulu | 12,468.2 | 22,804.0 | ×1.83 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TTFT (ms) | açık | 36,889 | gerçek belge | 14,304.1 | 22,713.0 | ×1.59 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 28,207.1 | 54,208.0 | ×1.92 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TTFT (ms) | açık | 65,536 | dolgulu | 28,207.1 | 48,257.0 | ×1.71 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TTFT (ms) | açık | 74,518 | gerçek belge | 33,187.9 | 56,963.0 | ×1.72 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 12,468.2 | 19,708.0 | ×1.58 |
| Qwen3.8-27B, NVFP4, 1× DGX Spark, TP1, SGLang, DFlash2, 8 taslak token | TTFT (ms) | kapalı | 65,536 | dolgulu | 28,207.1 | 47,705.0 | ×1.69 |

**Uzunluk ekstrapolasyonu: diğer spekülasyon ayarıyla ölçülen hücreler (tanı amaçlı, puanlanmadı)**

| Yapılandırma | Metrik | Spekülasyon | Prompt token sayısı | Prompt | Tahmin edilen | Ölçülen | Ölçülen ÷ tahmin edilen |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 10,894.8 | 12,714.0 | ×1.17 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 20,210.4 | 16,628.0 | ×0.82 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 65,536 | dolgulu | 42,087.3 | 40,786.0 | ×0.97 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 65,536 | dolgulu | 21,421.3 | 27,928.0 | ×1.30 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 16,564.1 | 14,492.0 | ×0.87 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 15,532.2 | 16,627.0 | ×1.07 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | kapalı | 65,536 | dolgulu | 31,168.1 | 28,444.0 | ×0.91 |

**Tüm modeli dışarıda bırakan aktarım: diğer spekülasyon ayarıyla ölçülen hücreler (tanı amaçlı, puanlanmadı)**

| Yapılandırma | Metrik | Spekülasyon | Prompt token sayısı | Prompt | Tahmin edilen | Ölçülen | Ölçülen ÷ tahmin edilen |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: |
| Inkling-2-Mini, MXFP8, 1× DGX Spark, TP1, vLLM, DSpark, 7 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 10,812.4 | 12,714.0 | ×1.18 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 1,024 | dolgulu | 823.4 | 789.0 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 4,096 | dolgulu | 2,345.8 | 2,458.0 | ×1.05 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 16,384 | dolgulu | 9,165.2 | 7,444.0 | ×0.81 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 19,347.1 | 16,628.0 | ×0.86 |
| MiMo-V2.6-Flash-RL, FP4, 2× DGX Spark, TP2, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 65,536 | dolgulu | 42,534.6 | 40,786.0 | ×0.96 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 4,096 | dolgulu | 1,245.3 | 1,370.0 | ×1.10 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 16,384 | dolgulu | 4,656.4 | 4,988.0 | ×1.07 |
| MiMo-V2.6-Flash-RL, FP4, 4× DGX Spark, TP4, vLLM, DFlash, 7 taslak token | TTFT (ms) | kapalı | 65,536 | dolgulu | 21,346.4 | 27,928.0 | ×1.31 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | kapalı | 1,024 | dolgulu | 927.6 | 724.0 | ×0.78 |
| MiniMax-M3.1-Flash, NVFP4, 4× DGX Spark, TP4, vLLM, DSpark, 7 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 18,006.0 | 14,492.0 | ×0.80 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | kapalı | 16,384 | dolgulu | 7,008.6 | 7,380.0 | ×1.05 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | kapalı | 32,768 | dolgulu | 14,128.8 | 16,627.0 | ×1.18 |
| Qwen3.8-Flash-Next, NVFP4, 1× DGX Spark, TP1, SGLang, MTP, 3 taslak token | TTFT (ms) | kapalı | 65,536 | dolgulu | 28,448.9 | 28,444.0 | ×1.00 |

<!-- /APPENDIX_C -->

**İkinci ölçüm grubu: Bölüm 10'da puanlanan bütün hücreler**

Tahminler v1.0'a ait; aynı oturumda ölçülen referanstan ve ölçülen prompt uzunluğunda. Son sütun, referans olarak yayımlanan Gezgin satırı alındığında ölçülen ÷ tahmin edilen oranını veriyor.

<!-- SECOND_BATCH_CELLS -->

| Yapılandırma | Metrik | Prompt token sayısı | Tahmin edilen | Ölçülen | Ölçülen ÷ tahmin edilen | Yayımlanan referansla |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 1,029 | 427 | 382 | ×0.89 | ×0.74 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 4,056 | 1,660 | 1,980 | ×1.19 | ×1.13 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 16,384 | 8,620 | 14,723 | ×1.71 | ×1.69 |
| T1, Gemma-4-31B NVFP4 | TTFT (ms) | 32,797 | 22,627 | 48,843 | ×2.16 | ×2.15 |
| T1, Gemma-4-31B NVFP4 | TPS, standart | 1,029 | 11.3 | 11.2 | ×0.99 | ×1.05 |
| T1, Gemma-4-31B NVFP4 | TPS, standart | 4,056 | 11.2 | 11.1 | ×0.99 | ×1.04 |
| T1, Gemma-4-31B NVFP4 | TPS, standart | 16,384 | 11.0 | 10.7 | ×0.98 | ×1.02 |
| T1, Gemma-4-31B NVFP4 | TPS, standart | 32,797 | 10.6 | 10.1 | ×0.95 | ×1.00 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 1,036 | 72 | 70 | ×0.97 | ×0.82 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 4,035 | 320 | 281 | ×0.88 | ×0.85 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 16,389 | 3,018 | 1,861 | ×0.62 | ×0.61 |
| T2, Qwen3-4B NVFP4 | TTFT (ms) | 32,828 | 10,725 | 5,733 | ×0.53 | ×0.53 |
| T2, Qwen3-4B NVFP4 | TPS, standart | 1,036 | 64.2 | 63.8 | ×0.99 | ×1.29 |
| T2, Qwen3-4B NVFP4 | TPS, standart | 4,035 | 60.6 | 59.9 | ×0.99 | ×1.27 |
| T2, Qwen3-4B NVFP4 | TPS, standart | 16,389 | 49.3 | 48.9 | ×0.99 | ×1.22 |
| T2, Qwen3-4B NVFP4 | TPS, standart | 32,828 | 39.6 | 39.0 | ×0.99 | ×1.17 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 1,042 | 1,224 | 950 | ×0.78 | ×0.64 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 4,034 | 3,712 | 2,975 | ×0.80 | ×0.75 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 16,367 | 14,844 | 11,763 | ×0.79 | ×0.78 |
| T3, Muse-Glimmer-30B BF16 | TTFT (ms) | 32,803 | 31,574 | 24,217 | ×0.77 | ×0.76 |
| T3, Muse-Glimmer-30B BF16 | TPS, standart | 1,042 | 4.3 | 4.2 | ×0.99 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, standart | 4,034 | 4.3 | 4.3 | ×1.00 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, standart | 16,367 | 4.3 | 4.3 | ×1.00 | ×0.17 |
| T3, Muse-Glimmer-30B BF16 | TPS, standart | 32,803 | 4.3 | 4.2 | ×1.00 | ×0.17 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 1,030 | 994 | 352 | ×0.35 | ×0.34 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 4,056 | 3,673 | 767 | ×0.21 | ×0.21 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 16,384 | 15,280 | 3,222 | ×0.21 | ×0.21 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 32,796 | 32,263 | 7,863 | ×0.24 | ×0.24 |
| T4, Gemma-4-26B-A4B FP16 | TTFT (ms) | 65,505 | 69,306 | 20,185 | ×0.29 | ×0.29 |
| T4, Gemma-4-26B-A4B FP16 | TPS, spekülatif | 1,030 | 30.8 | 36.6 | ×1.19 | ×1.37 |
| T4, Gemma-4-26B-A4B FP16 | TPS, spekülatif | 4,056 | 30.7 | 32.2 | ×1.05 | ×1.21 |
| T4, Gemma-4-26B-A4B FP16 | TPS, spekülatif | 16,384 | 29.2 | 32.3 | ×1.11 | ×1.28 |
| T4, Gemma-4-26B-A4B FP16 | TPS, spekülatif | 32,796 | 28.4 | 32.0 | ×1.12 | ×1.29 |
| T4, Gemma-4-26B-A4B FP16 | TPS, spekülatif | 65,505 | 28.0 | 30.1 | ×1.08 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 1,037 | 474 | 333 | ×0.70 | ×0.75 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 4,041 | 1,496 | 851 | ×0.57 | ×0.58 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 16,381 | 6,315 | 3,351 | ×0.53 | ×0.53 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 32,853 | 14,167 | 7,318 | ×0.52 | ×0.52 |
| T5, Qwen3.6-35B-A3B FP8 | TTFT (ms) | 65,487 | 33,125 | 19,302 | ×0.58 | ×0.58 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, spekülatif | 1,037 | 61.4 | 64.8 | ×1.06 | ×1.13 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, spekülatif | 4,041 | 60.8 | 62.5 | ×1.03 | ×1.10 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, spekülatif | 16,381 | 57.1 | 66.1 | ×1.16 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, spekülatif | 32,853 | 54.8 | 63.6 | ×1.16 | ×1.23 |
| T5, Qwen3.6-35B-A3B FP8 | TPS, spekülatif | 65,487 | 52.1 | 62.4 | ×1.20 | ×1.27 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 1,035 | 553 | 415 | ×0.75 | ×0.81 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 4,035 | 1,575 | 915 | ×0.58 | ×0.60 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 16,376 | 6,901 | 3,520 | ×0.51 | ×0.51 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 32,822 | 16,550 | 8,157 | ×0.49 | ×0.49 |
| T6, gpt-oss-120b MXFP4 | TTFT (ms) | 65,468 | 41,821 | 21,078 | ×0.50 | ×0.50 |
| T6, gpt-oss-120b MXFP4 | TPS, standart | 1,035 | 35.5 | 34.9 | ×0.98 | ×0.58 |
| T6, gpt-oss-120b MXFP4 | TPS, standart | 4,035 | 34.9 | 34.7 | ×0.99 | ×0.59 |
| T6, gpt-oss-120b MXFP4 | TPS, standart | 16,376 | 32.5 | 33.6 | ×1.03 | ×0.64 |
| T6, gpt-oss-120b MXFP4 | TPS, standart | 32,822 | 29.8 | 32.2 | ×1.08 | ×0.71 |
| T6, gpt-oss-120b MXFP4 | TPS, standart | 65,468 | 25.5 | 29.8 | ×1.17 | ×0.82 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 1,029 | 325 | 281 | ×0.86 | ×0.96 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 4,055 | 943 | 1,357 | ×1.44 | ×1.49 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 16,383 | 4,429 | 8,685 | ×1.96 | ×1.97 |
| T7, Gemma-4-31B NVFP4, TP2 | TTFT (ms) | 32,796 | 11,439 | 27,276 | ×2.38 | ×2.39 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, standart | 1,029 | 18.6 | 18.5 | ×0.99 | ×0.95 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, standart | 4,055 | 18.5 | 18.3 | ×0.99 | ×0.95 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, standart | 16,383 | 18.2 | 17.6 | ×0.97 | ×0.93 |
| T7, Gemma-4-31B NVFP4, TP2 | TPS, standart | 32,796 | 17.7 | 16.7 | ×0.94 | ×0.91 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 1,037 | 1,252 | 518 | ×0.41 | ×0.41 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 4,040 | 4,380 | 1,366 | ×0.31 | ×0.31 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 16,384 | 17,837 | 5,368 | ×0.30 | ×0.30 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 32,852 | 37,078 | 11,330 | ×0.31 | ×0.31 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TTFT (ms) | 65,488 | 77,364 | 26,643 | ×0.34 | ×0.34 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, standart | 1,037 | 43.0 | 43.5 | ×1.01 | ×1.04 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, standart | 4,040 | 42.6 | 42.6 | ×1.00 | ×1.03 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, standart | 16,384 | 41.0 | 42.6 | ×1.04 | ×1.07 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, standart | 32,852 | 39.1 | 40.4 | ×1.03 | ×1.06 |
| T8, Qwen3.5-397B-A17B INT4, TP4 | TPS, standart | 65,488 | 35.8 | 39.1 | ×1.09 | ×1.12 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 1,019 | 889 | 704 | ×0.79 | ×0.87 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 8,168 | 4,806 | 3,046 | ×0.63 | ×0.64 |
| T9, GLM-5.3-Flash FP8, TP4 | TTFT (ms) | 32,817 | 20,075 | 28,450 | ×1.42 | ×1.42 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, spekülatif | 1,019 | 38.5 | 33.6 | ×0.87 | ×0.86 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, spekülatif | 8,168 | 37.7 | 24.5 | ×0.65 | ×0.64 |
| T9, GLM-5.3-Flash FP8, TP4 | TPS, spekülatif | 32,817 | 36.6 | 15.7 | ×0.43 | ×0.43 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 1,037 | 256 | 137 | ×0.53 | ×0.54 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 4,035 | 1,004 | 402 | ×0.40 | ×0.40 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 16,391 | 6,451 | 2,518 | ×0.39 | ×0.39 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 32,830 | 19,147 | 7,770 | ×0.41 | ×0.41 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TTFT (ms) | 65,474 | 62,901 | 26,245 | ×0.42 | ×0.42 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, standart | 1,037 | 73.2 | 74.2 | ×1.01 | ×1.15 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, standart | 4,035 | 66.5 | 71.1 | ×1.07 | ×1.20 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, standart | 16,391 | 48.3 | 59.9 | ×1.24 | ×1.35 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, standart | 32,830 | 35.4 | 49.5 | ×1.40 | ×1.49 |
| T10, Qwen3-Coder-30B-A3B NVFP4 | TPS, standart | 65,474 | 23.1 | 37.0 | ×1.60 | ×1.67 |

<!-- /SECOND_BATCH_CELLS -->

**Tabloları yeniden üretmek.** Deponun bir kopyasından:

```bash
python3 _tools/llm_estimate.py --dry-run --report    # recompute the fit and every evaluation point
python3 _tools/llm_estimate.py --check               # the Explorer's estimates match the stored data
python3 _tools/llm_estimate.py --audit               # every slow measurement has a recorded cause
python3 _tools/paper_figures/update_inference_tables.py --check   # this paper's tables match
python3 _tools/estimator_validation.py               # Section 10, and the 16K check of Section 11.3
python3 _tools/test_llm_estimate.py                  # regression tests
```

Denetimde işaretlenen bir sonucun nedeni açıklanmış olsa da gözlenmiş bir uyuşmazlık olarak kalır; denetimden geçmek istatistiksel bir doğruluk garantisi değildir.

---

## Ek D. Katman katman terimler {#appendix-attention}

Bir modelin her katmanını `config.json` dosyasından bir kez tanımlıyoruz: sorgu başlığı sayısı H, KV başlıkları, anahtar genişliği d_k, değer genişliği d_v, projeksiyonlar ve pencere veya seçim boyutu K. Prefill aritmetiğini de bir decode adımının önbellek okumalarını da bu tanımdan topluyoruz. Bunlar kernel'lerin yaptığı işin hesaplanmış yaklaşık değerleridir, ölçülmüş trafik değildir.

**Prefill.** N token'lık bir prompt'ta attention katmanlarının maliyeti:

```
attention_flops(N) = N² × Σ over layers of pair  +  Σ over layers of per_key × keys(K, N)
keys(K, N) = N² ÷ 2            while N ≤ K
           = K × N − K² ÷ 2    beyond it
```

Bir token'ın önceki tek bir token'a attention uygulaması 2 × H × (d_k + d_v) FLOP tutar: her anahtar boyutu ve her değer boyutu için birer çarpma-toplama. Nedensel bir prompt'ta yaklaşık N² ÷ 2 böyle çift vardır; ½ ile 2 birbirini götürür ve bir tam attention katmanının katkısı pair = H × (d_k + d_v) olur.

**Decode.** c bağlamında bir adım şu kadar okur:

```
cache_bytes(c) = c × Σ over layers of growing  +  Σ over layers of held × min(c, K)
```

Gezgin'deki bütün tahminlerde değer başına bir bayt, ölçülen koşularda kaydedilen hassasiyet alınır.

| Katman | pair (N² ile büyür) | K ve per_key | Bağlamla büyüyen önbellek okuması | K'da sabitlenen önbellek okuması |
| --- | --- | --- | --- | --- |
| Tam attention (GQA) | H × (d_k + d_v) | — | KV başlıkları × (d_k + d_v), min(TP, KV başlıkları) cihaza bölünür | — |
| Tam attention (MLA) | H × (d_k + d_v) | — | gizil + konum genişliği, her cihazda | — |
| Kayan pencere W | — | W; 2 × H × (d_k + d_v) | — | KV başlıkları × (d_k + d_v), min(TP, KV başlıkları) cihaza bölünür |
| Seyrek, kendi indeksini hesaplar | indeks başlıkları × indeks genişliği ÷ c_i | top_k; 2 × H × (d_k + d_v) | indeks genişliği ÷ c_i, her cihazda | tek token'ın anahtar ve değerleri |
| Seyrek, başka bir katmanın indeksini kullanır | — | top_k; 2 × H × (d_k + d_v) | — | tek token'ın anahtar ve değerleri |
| Sıkıştırılmış, kayıt başına m token, indeksli | indeks başlıkları × indeks genişliği ÷ m | iki bütçe: pencere ve her biri maliyetin 1/m'siyle top_k × m token | indeks genişliği ÷ m, her cihazda | pencere ve seçilen kayıtlar |
| Sıkıştırılmış, kayıt başına m token, indekssiz | H × (d_k + d_v) ÷ m | pencere | başlık genişliği ÷ m, her cihazda | pencere |
| Doğrusal attention, Mamba, Gated DeltaNet | — | — | — | sabit bir durum, referansın içinde |

c_i, bir indeksleyicinin tek anahtarda özetlediği token sayısıdır. MLA'da d_k, konuma bağlı ve bağlı olmayan sorgu genişliklerinin toplamıdır. Uzmanlı veya yoğun MLP ile yinelemeli katmanların projeksiyonları active_params içinde sayılır. Çıktı başlığı sayılmaz, çünkü prefill onun sonucuna yalnızca son token için ihtiyaç duyar; ağırlıkları ise bir ağırlık okumasının baytlarına dahildir (Bölüm 4.5).

**Katmanları birbirinden farklı aileler,** yayımlanan checkpoint'lerde görüldüğü gibi:

| Model | Katmanlar arasında ne değişiyor? |
| --- | --- |
| Gemma-4-31B, 26B-A4B | Global katmanlar: 512 genişlikte başlıklar, 4 veya 2 KV başlığı, anahtar ve değerler için tek matris. Pencereli katmanlar: 256 genişlikte başlıklar, 16 veya 8 KV başlığı |
| MiMo-V2.6-Flash-RL | Tam katmanlarda 4, pencerelilerde 8 KV başlığı; anahtar genişliği 192, değer genişliği 128 |
| MiniMax-M3 | Üç sıradan tam attention katmanı, ardından 57 seyrek katman. M3.1-Flash baştan sona seyrek |
| GLM-5.2, GLM-5.3, Tencent-Hy4-preview | 78 katmanın 21'i indeks hesaplıyor |
| Mistral-Large-4-1T | 72 katmanın 44'ü indeks hesaplıyor |
| Laguna-S-2.1 | Pencereli katmanlarda 72, tam katmanlarda 48 sorgu başlığı |
| ERNIE-5.5-Flash | 37 sıkıştırılmış katman ve token düzeyinde indeksli 6 MLA katmanı |

---

## Ek E. Tasarım seçimleri {#appendix-decisions}

Bir tahmini değiştiren her seçim, nedeniyle birlikte tahmin modelinin kodunun yanındaki `_tools/estimator_data/DECISIONS.md` dosyasına kaydediliyor. Numaralar o dosyadakilerle aynı:

| | Seçim | Neden |
| --- | --- | --- |
| D1 | Tahminler, ölçülmüş 128/128 satırından alınan farklardır | Her yapılandırmanın motorunu, kernel'lerini ve yerleşimini korur |
| D2 | Teknik belgedeki tepe değerler; hiçbir cihazın değeri yazılımı yüzünden düşürülmez | Tahmin, referans derlemelerin verimliliğindeki donanımı tanımlar (Bölüm 3.4) |
| D3, D36 | Doğruluk, iki yönde aynı sayılan 1.2 katlık aralıkla raporlanır | Raporlama kuralı |
| D5 | Prefill iletişimi, all-reduce süresinin örtüşmeyen payı olarak alınır | Örtüşme ölçülmedi; pay kalibre ediliyor |
| D8, D9, D17 | TTFT dolgulu prompt'larda kalibre edilir; her hücre, yapılandırmasının, prompt türünün ve spekülasyon ayarının en kısa hücresinden tahmin edilir | Benzer benzerle karşılaştırılır |
| D11 | Beklenenden %10'dan fazla yavaş bir sonuç için neden kaydedilir; geçerli yavaş sonuçlar kalır | Yalnızca yavaş noktaları silmek tahminleri yanlı kılar |
| D12 | Yoğun prefill, modelin o cihazdaki en hızlı derlemesiyle kalibre edilir | Referans derlemeye göre kalibrasyon |
| D13 | Tek kullanıcı | Çok kullanıcılı hücreler, ileride kurulacak bir modelin verisi |
| D14, D20 | Spekülatif değeri dolgulu prompt'lar, ikinci bir değeri yapılandırmanın kendi belge hücreleri belirler | Ortak bir belge oranı başka modele aktarılamıyor |
| D15 | FP4 ağırlıklar için bir yoğun pay, diğerleri için bir pay | Formatlar tepe değerlerinin farklı paylarına ulaşıyor |
| D18, D22, D30 | Aralıklar eşleşen hatalardan gelir, referansın altına inmez, diğer cihazlarda kuralla genişletilir | Bölüm 7.5 |
| D19, D37 | Dışarıda tutulan uzunluklar hiçbir kalibrasyona girmez; her seferinde bir modelin tamamı dışarıda bırakılır; hücre başına puanların yanında model başına puanlar verilir | Aynı modelin hücreleri birbiriyle ilişkili |
| D21 | Pipeline aşamalarının süreleri art arda toplanır | Bir istek hepsinden geçer |
| D29 | Parçanın aritmetiği, ağırlık okumasına eklenir | İdeal örtüşmeden daha iyi uyuyor (Bölüm 9.9) |
| D31, D38 | Çevrim başına token, tek kullanıcılı motor sayaçlarından alınır | Başka kullanıcılar kabulü değiştirir |
| D32 | Her tahminde FP8 önbellek; ölçülen koşularda kaydedilen hassasiyet | Gezgin'in kapasite hesabı FP8 varsayıyor |
| D33 | Okunan baytlar, biliniyorsa sunulan checkpoint'ten | Kuantize checkpoint'ler bazı projeksiyonları BF16'da tutar |
| D34 | Referansların önbellek durumu raporlanır, düzeltilmez | Ölçülmemiş satırlar için ölçülmüş bir düzeltme yok |
| D35 | TTFT, satırın spekülasyon ayarıyla ölçülmüş hücrelerde puanlanır | Spekülasyonun prefill'e etkisi modellenmiyor |
| D39 | Pencerelerin ve seçimlerin maliyeti doldukça artar; önbellek payları sınıf başına medyandır | Tek bir aykırı çift payı belirleyemez |
| D40 | Dağıtım denklemlere uymuyorsa tahmin verilmez | Bölüm 7.7 |
| D41 | v1.1'den itibaren her ağırlık formatı için tek MoE hesaplama hızı | Formatın tepe değeri, test edilen yapılandırmalarda etkin hızı öngörmedi (Bölüm 11.2) |
| D42 | Attention ve önbellek okumaları katman katman toplanır | Bir modelin katmanları farklı olabilir (Bölüm 4.6) |
| D43 | Varsa yapılandırmanın kendi oturumundaki 128/128 koşusu referans alınır | Eski bir referans, motor değişikliklerini kalibrasyona karıştırır |
| D45 | Gezgin ve puanlar için tek bir tahmin ve tek bir aralık fonksiyonu | Puanlanan ne ise gösterilen de odur |
| D46 | 1K'da ölçülen spekülatif oran, 1K'ya kadarki önbellek büyümesini içerir | Yalnızca ötesindeki büyüme eklenir |
| D47 | Gezgin'in hesaplayıcısı, her 2,048 token'da bir ve her yeni prefill parçasının ilk token'ında hesaplanan tahminler arasında ara değer bulur | Herhangi bir uzunluk sorulabilir; sonuç denklemlerden en fazla %1 sapar |

---

## Ek F. Gezgin'de tahminler {#explorer}

- **Prompt uzunluğu.** **128 · ölçüm, 1K, 4K, 16K, 32K, 64K** düğmeleri TPS ve TTFT sütunlarını 128 token ölçümleri ile tahminler arasında değiştirir. Daha uzun bir uzunlukta iki sütun renklendirilir ve başlıkları tahmin olarak işaretlenir; tablonun üstündeki not da değerlerin FP8 önbellekle tek kullanıcı tahmini (≈) olduğunu, B300, RTX PRO 6000 ve Thor satırlarının ise senaryo olduğunu belirtir. Max C ve kapasite sütunları değişmez (Bölüm 6.5).
- **Tahmin hücreleri** değeri ≈ işaretiyle, altında hata aralığıyla gösterir.
- **Açılan satır** tek bir kutudur. Solda okurun hedefleriyle birlikte 128 token taraması, **Eşzamanlılığa göre TPS ve TTFT ölçümleri,** yer alır. Altındaki **Daha uzun istemler için performans tahmini** hesaplayıcısı 1K tahminiyle açılır; 1K ile 64K token arasındaki herhangi bir istem uzunluğunu (20000 ya da 20K) alır ve tek kullanıcının TTFT ve TPS tahminini hata aralıklarıyla verir; yapılandırmanın kendi belge oranı 1K civarında ölçülmüşse o iş yükünün hızını da gösterir. Düğmelerdeki beş uzunluğun arasında, her 2,048 token'da bir ve her yeni prefill parçasının ilk token'ında hesaplanan tahminler arasında ara değer bulur (D47). Sağdaki hız önizlemesi metni seçili tarama satırının ya da tahminin TPS'siyle akıtır.

  Hesaplayıcının yanındaki bilgi işareti cihazın durumunu, tahminin dayandığı koşulları ve varsayımları gösterir. Altında kullanıcı başına ve toplam TPS'nin ölçüm grafiği, kapasite özeti ve yazılı bir açıklama yer alır.
- **Tahmini olmayan satırlar** bunun nedenini tahminin yerinde söyler (Bölüm 7.7).
- **Koşu sayfaları.** Her koşunun, aynı açılmış satırı gösteren kalıcı bir sayfası vardır.

Tahminlerin varsaydığı 256 token'lık yanıtın tamamı yaklaşık TTFT + 255 ÷ TPS sürer.

---

## Ek G. Terimler sözlüğü {#glossary}

- **TTFT:** isteğin gönderilmesinden ilk token'a kadar geçen süre: kuyruk, prefill ve ilk adım.
- **ITL, TPOT:** bir isteğin çıktı token'ları arasındaki ortalama süre, (son − ilk) ÷ (n − 1). vLLM'in akış parçası başına verdiği “ITL” başka bir büyüklüktür; buradakinin karşılığı onun TPOT'udur.
- **TPS (Gezgin):** decode hızı, 1 ÷ ITL, TTFT hariç. **Uçtan uca hız:** çıktı token'ları ÷ toplam süre, TTFT dahil. **Toplam verim:** bütün kullanıcılar için saniye başına token.
- **Prefill, decode:** prompt'un işlenmesi; ilkinden sonraki token'ların üretilmesi.
- **Bağlam:** bir isteğin önbelleğinde tuttuğu token'lar: prompt artı o ana kadarki yanıt.
- **Referans (anchor):** bir tahminin başladığı, ölçülmüş 128 token değeri. **Aynı oturumda ölçülen referans:** uzun prompt'ların oturumunda ölçülen. **Yayımlanan referans:** bir Gezgin satırının zaten gösterdiği değer. **Benzersiz ön ekli köprü ölçümü:** ön-ek önbelleğine denk gelemeyen bir 128 token hücresi.
- **Nominal 128/128:** Gezgin protokolünün etiketi. Tekrar koşularında motor 61–74 prompt token'ı saydı.
- **Roofline:** min(tepe FLOP/s, bayt başına FLOP × bant genişliği) sınırı. **Sırt noktası (ridge):** iki kısmının birleştiği yer.
- **Etkin pay (e):** teknik belgedeki tepe değerin veya bant genişliğinin, modelin toplamını ölçümlere uyduran kalibre edilmiş oranı. Profil çıkarma aracının okuması değildir.
- **Etkin parametreler:** bir token'ın çarpıldığı projeksiyon parametreleri. **Okunan baytlar:** modelden bir geçişte okunan ağırlık baytları.
- **KV cache:** geçmiş token'ların saklanmış anahtar ve değerleri. **Büyüyen, sabitlenen:** bir adımın önbellek okumasının bağlamla büyümeyi sürdüren kısmı ve bir pencere veya seçimde duran kısmı.
- **GQA, MLA, kayan pencere, seyrek attention, doğrusal attention:** attention tasarımları (Bölüm 5.5).
- **MoE, uzman birleşimi:** her token'ın birkaç uzman kullandığı katman; bir adımdaki token'ların kullandığı birbirinden farklı uzmanlar.
- **Parçalı prefill:** bir prompt'un, araya başka işler girecek biçimde parça parça işlenmesi.
- **TP, PP, EP, DP:** matrisleri, katmanları veya uzmanları cihazlara bölmek; kopyalar çalıştırmak. **All-reduce:** kısmi sonuçların cihazlar arasında birleştirilmesi.
- **Spekülatif Kod Çözme:** bir taslak token önerir, model bunları tek çevrimde doğrular. **Çevrim başına token (τ):** modelin kendi token'ı dahil, çevrim başına üretilen token. **MTP:** taslak olarak kullanılan bir tahmin başlığı.
- **r, ρ(N):** spekülatif bir yapılandırmanın yaklaşık 1K token'daki token başına süresi ÷ 128 token değeri; daha uzun prompt'larda önbellek büyümesi çıkarılınca geriye kalan.
- **×1.2 bandında:** ölçülen ile tahmin edilen arasında en fazla 1.2 kat fark var.
- **Dışarıda bırakma (leave-one-out) puanı:** kendisiyle ölçülmüş her şeyle birlikte kalibrasyon dışında bırakılan bir modeldeki doğruluk. **İkinci grup puanı:** v1.0'ın, verisinde bulunmayan modellerdeki doğruluğu.
- **Hata aralığı:** karşılaştırılabilir tahminlerde geçmiş ölçülen ÷ tahmin edilen çarpanlarının ortadaki %80'i, en az belirli bir genişlikle. DGX Spark dışındaki cihazlarda bir kuralla genişletilip senaryo bandına dönüşür.
- **Max C:** hedefleri tutturan en yüksek ölçülmüş eşzamanlılık. **Bellekte tutulan oturumlar:** önbelleği belleğe sığan oturumlar.
- **Kapalı, açık çevrim:** yanıtı bitince yeniden istek gönderen kullanıcılar; kendi hızında gelen istekler. **Little yasası:** devam eden istek sayısı = hız × süre.
- **Tam okuma süresi:** bellek boyutu ÷ bant genişliği.
- **Birleşik bellek (unified memory):** CPU ve GPU tek havuzu paylaşır (DGX Spark, Thor). **Ayrık bellek:** GPU'nun kendi belleği vardır (B300, RTX PRO 6000).

---

## Kaynaklar

**Donanım**

- NVIDIA, [DGX B300](https://www.nvidia.com/en-us/data-center/dgx-b300/) ve [HGX platform](https://www.nvidia.com/en-us/data-center/hgx/) teknik özellikleri.
- NVIDIA, [DGX B300 user guide](https://docs.nvidia.com/dgx/dgxb300-user-guide/introduction-to-dgxb300.html) ve [HGX AI Factory reference architecture](https://docs.nvidia.com/reference-architectures/hgx-ai-factory/components).
- NVIDIA, [DGX Spark hardware overview](https://docs.nvidia.com/dgx/dgx-spark/hardware.html).
- NVIDIA, [Jetson Thor](https://www.nvidia.com/en-us/autonomous-machines/embedded-systems/jetson-thor/) ve [Introducing NVIDIA Jetson Thor](https://developer.nvidia.com/blog/introducing-nvidia-jetson-thor-the-ultimate-platform-for-physical-ai/).
- NVIDIA, [RTX PRO 6000 Blackwell](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000/).
- NVIDIA Developer Forums, [GB10 measured at 1 PFLOP sparse NVFP4](https://forums.developer.nvidia.com/t/gb10-really-does-hit-1-pflop-nvfp4-2-4-sparse-measured-with-an-open-source-tool-to-reproduce-it/373618).

**Çıkarım performans modelleri**

- J. Kaplan et al., [Scaling Laws for Neural Language Models](https://arxiv.org/abs/2001.08361), 2020.
- J. Hoffmann et al., [Training Compute-Optimal Large Language Models](https://arxiv.org/abs/2203.15556), 2022.
- T. Bohlin, [Practical Grey-box Process Identification](https://link.springer.com/10.1007/1-84628-403-1), Springer, 2006.
- M. C. Kennedy ve A. O'Hagan, [Bayesian Calibration of Computer Models](https://doi.org/10.1111/1467-9868.00294), Journal of the Royal Statistical Society B, 2001.
- T. Hoefler, W. Gropp, M. Snir, W. Kramer, [Performance Modeling for Systematic Performance Tuning](https://doi.org/10.1145/2063348.2063356), SC 2011.
- J. Treibig ve G. Hager, [Introducing a Performance Model for Bandwidth-Limited Loop Kernels](https://arxiv.org/abs/0905.0792), 2009.
- S. Williams, A. Waterman, D. Patterson, [Roofline: An Insightful Visual Performance Model for Multicore Architectures](https://doi.org/10.1145/1498765.1498785), Communications of the ACM, 2009.
- W. Kwon et al., [Efficient Memory Management for Large Language Model Serving with PagedAttention](https://arxiv.org/abs/2309.06180), SOSP 2023.
- M. Shoeybi et al., [Megatron-LM](https://arxiv.org/abs/1909.08053), mimari rapor, 2019/2020.
- R. Rabenseifner ve P. Adamidis, [Collective Reduction Operation on Cray X1 and Other Platforms](https://www.cug.org/5-publications/proceedings_attendee_lists/2004CD/S04_Proceedings/pages/Authors/Rabenseifner/Rabenseifner.pdf), CUG 2004.

- R. Pope et al., [Efficiently Scaling Transformer Inference](https://arxiv.org/abs/2211.05102), 2022.
- Z. Yuan et al., [LLM Inference Unveiled: Survey and Roofline Model Insights](https://arxiv.org/abs/2402.16363), 2024.
- A. Agrawal et al., [Sarathi-Serve: Taming Throughput-Latency Tradeoff in LLM Inference](https://arxiv.org/abs/2403.02310), OSDI 2024.
- Y. Zhong et al., [DistServe: Disaggregating Prefill and Decoding](https://arxiv.org/abs/2401.09670), OSDI 2024.
- AIConfigurator, [paper](https://arxiv.org/abs/2601.06288) ve [repository](https://github.com/ai-dynamo/aiconfigurator).
- A. Agrawal et al., [Vidur: A Large-Scale Simulation Framework for LLM Inference](https://arxiv.org/abs/2405.05465), MLSys 2024.
- [GenZ: an analytical model of LLM inference platforms](https://arxiv.org/abs/2406.01698), arXiv 2406.01698, 2024.
- [LIFE: analytical forecasting of LLM inference performance](https://arxiv.org/abs/2508.00904), arXiv 2508.00904, 2025.
- G.-I. Yu et al., [Orca: A Distributed Serving System for Transformer-Based Generative Models](https://www.usenix.org/conference/osdi22/presentation/yu), OSDI 2022.
- L. Zheng et al., [SGLang: Efficient Execution of Structured Language Model Programs](https://arxiv.org/abs/2312.07104), NeurIPS 2024.
- P. Patel et al., [Splitwise: Efficient Generative LLM Inference Using Phase Splitting](https://arxiv.org/abs/2311.18677), ISCA 2024.

**Uzmanlar karması, attention ve uzun bağlam**

- T. Dao et al., [FlashAttention](https://proceedings.neurips.cc/paper_files/paper/2022/hash/67d57c32e20fd0a7a302cb81d36e40d5-Abstract-Conference.html), NeurIPS 2022.
- T. Dao, [FlashAttention-2](https://arxiv.org/abs/2307.08691), 2023; J. Shah et al., [FlashAttention-3](https://arxiv.org/abs/2407.08608), 2024.
- Z. Ye et al., [FlashInfer: Efficient and Customizable Attention Engine for LLM Inference Serving](https://arxiv.org/abs/2501.01005), MLSys 2025.
- J. Ainslie et al., [GQA](https://aclanthology.org/2023.emnlp-main.298/), EMNLP 2023.
- A. Katharopoulos et al., [Transformers are RNNs](https://proceedings.mlr.press/v119/katharopoulos20a.html), ICML 2020.
- A. Gu ve T. Dao, [Mamba](https://arxiv.org/abs/2312.00752), 2023/2024.
- S. Yang et al., [Gated Delta Networks](https://arxiv.org/abs/2412.06464), 2024/2025.
- A. Q. Jiang et al., [Mistral 7B](https://arxiv.org/abs/2310.06825), teknik rapor, 2023.
- DeepSeek-AI, [DeepSeek-V2](https://arxiv.org/abs/2405.04434), teknik rapor, 2024.

- [XShare: expert union under batching](https://arxiv.org/abs/2602.07265).
- DeepSeek-AI, [DeepSeek-V3.2 and DeepSeek Sparse Attention](https://arxiv.org/abs/2512.02556).

**Spekülatif Kod Çözme**

- Y. Leviathan, M. Kalman, Y. Matias, [Fast Inference from Transformers via Speculative Decoding](https://proceedings.mlr.press/v202/leviathan23a.html), ICML 2023.
- Y. Li et al., [EAGLE-3](https://arxiv.org/abs/2503.01840), 2025.
- R. Sadhukhan et al., [MagicDec](https://arxiv.org/abs/2408.11049), 2024.
- J. Chen, Y. Liang, Z. Liu, [DFlash: Block Diffusion for Flash Speculative Decoding](https://arxiv.org/abs/2602.06036), ICML 2026.
- [DSpark: Confidence-Scheduled Speculative Decoding with Semi-Autoregressive Generation](https://arxiv.org/abs/2607.05147), 2026.
- DeepSeek-AI, [DeepSeek-V3 technical report](https://arxiv.org/abs/2412.19437) (çoklu token tahmini), 2024.
- [Cascade: utility-driven speculative decoding for mixture-of-experts](https://arxiv.org/abs/2506.20675), 2025.
- [MoESD](https://arxiv.org/abs/2505.19645), 2025.
- NVIDIA, [SPEED-Bench](https://arxiv.org/abs/2604.09557) ve [dataset](https://huggingface.co/datasets/nvidia/SPEED-Bench).

**Benchmark'lar ve ölçüm**

- J. D. C. Little, [A Proof for the Queuing Formula: L = λW](https://doi.org/10.1287/opre.9.3.383), Operations Research, 1961.
- T. Kalibera ve R. Jones, [Rigorous Benchmarking in Reasonable Time](https://doi.org/10.1145/2464157.2464160), ISMM 2013.
- T. Hoefler ve R. Belli, [Scientific Benchmarking of Parallel Computing Systems](https://doi.org/10.1145/2807591.2807644), SC 2015.
- S. Varma ve R. Simon, [Bias in Error Estimation When Using Cross-Validation for Model Selection](https://doi.org/10.1186/1471-2105-7-91), BMC Bioinformatics, 2006.
- W. L. Oberkampf ve C. J. Roy, [Verification and Validation in Scientific Computing](https://doi.org/10.1017/CBO9780511760396), Cambridge University Press, 2010.
- T. Hastie, R. Tibshirani, J. Friedman, [The Elements of Statistical Learning](https://hastie.su.domains/ElemStatLearn/), 2. baskı, Springer, 2009, 7. bölüm.
- NVIDIA, [NVML clock event reasons](https://docs.nvidia.com/deploy/nvml-api/group__nvmlClocksEventReasons.html), [CUTLASS performance measurement guidelines](https://docs.nvidia.com/cutlass/latest/media/docs/cpp/gemm_performance_measurement_methodology_guidelines.html) ve [Jetson Thor power and performance](https://docs.nvidia.com/jetson/archives/r39.2.1/DeveloperGuide/SD/PlatformPowerAndPerformance/JetsonThor.html).
- vLLM, [Per-request acceptance metrics](https://docs.vllm.ai/en/latest/features/speculative_decoding/acceptance_metrics/), motor belgeleri; tanımlar 8 Aralık 2026'da kontrol edildi.

- SemiAnalysis, [InferenceX](https://github.com/SemiAnalysisAI/InferenceX) ([methodology](https://inferencex.semianalysis.com/about)); NVIDIA, [public inference performance feed](https://developer.nvidia.com/search-data/nv_inference_benchmark.json).
- NVIDIA, [TensorRT Edge-LLM performance benchmarks](https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/performance/performance-benchmarks.html).
- ggml-org, [llama.cpp DGX Spark benchmarks](https://github.com/ggml-org/llama.cpp/blob/master/benches/dgx-spark/dgx-spark.md) ve [discussion](https://github.com/ggml-org/llama.cpp/discussions/16578).
- MLCommons, [MLPerf Inference](https://mlcommons.org/benchmarks/inference-datacenter/).
- Artificial Analysis, [methodology](https://artificialanalysis.ai/methodology).
- [LLM Benchmark Tool](https://github.com/openzeka/llm-benchmark).
- B. Schroeder, A. Wierman, M. Harchol-Balter, [Open Versus Closed: A Cautionary Tale](https://www.usenix.org/conference/nsdi-06/open-versus-closed-cautionary-tale), NSDI 2006.

**Bu sitedeki ilgili çalışmalar**

- [DGX Spark'lar Üzerinde Tensör Paralel Çıkarım İçin Ağ Bağlantı Hızı (200G ve 100G)]({{ '/papers/dgx-spark-link-speed-tensor-parallel/' | relative_url }})
- [Dört DGX Spark ile Switch Olmadan TP4 Çıkarım]({{ '/papers/dgx-spark-switchless-ring-tensor-parallel/' | relative_url }})
- [LLM Quantization Seçim Rehberi]({{ '/papers/llm-quantization-selection/' | relative_url }})
- [Qwen3.6-27B DGX Spark Cluster Scaling]({{ '/papers/qwen3.6-27b-dgx-spark-scaling/' | relative_url }})

---

{% include company/block.html name="cta_logo" %}
