---
title: "Switchyard + mini-swe-agent: 50 SWE-bench Verified Görevi Üzerinde Başarı–Maliyet Karşılaştırması"
parent: White Papers
nav_order: 29
lang: tr
page_id: switchyard-mini-swe-agent-swebench
date: 2026-12-30
card_tag: "LLM Benchmark"
description: >-
  50 SWE-bench Verified görevinin ücretli API modeli (DeepSeek-V4.1-Flash-1214)
  ile DGX Spark üzerindeki yerel model (Muse-Glimmer-1.5-30B-NVFP4) arasında
  NVIDIA NeMo Switchyard ve mini-swe-agent ile yönlendirilmesi: big-only,
  small-only, auto ve plan-execute kollarının başarı, maliyet ve süre
  karşılaştırması.
permalink: /papers/switchyard-mini-swe-agent-swebench/
last_modified_date: 2026-12-30
toc: true
---

> **Yayın tarihi:** Aralık 2026
> **Kapsam:** 50 SWE-bench Verified görevi üzerinde mini-swe-agent ile dört NVIDIA NeMo Switchyard yönlendirme yapılandırmasının karşılaştırması: big-only, small-only, auto ve plan-execute; başarı, maliyet, süre ve yönlendirme davranışı.
> **Not:** Her kol 50 görevi tek bir görev seti üzerinde bir kez çalıştırdı; sonuçlar %95 Wilson güven aralıkları ve eşleşmeli McNemar testleriyle raporlanmıştır.

{% include updates.html %}

{% include company/block.html name="prepared_by" %}

*Test düzeneği: 50 SWE-bench Verified görevi · Harness: mini-swe-agent 3.1.0 · Yönlendirici: NVIDIA NeMo Switchyard 0.5.0 · Rapor tarihi: Aralık 2026*

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Özet {#executive-summary}

Bu çalışma, standart bir yazılım mühendisliği ajanı yürütücüsü (harness) olan **mini-swe-agent** ve endüstri standardı **SWE-bench Verified** kıyaslama seti üzerinde, **NVIDIA NeMo Switchyard**'ın iki farklı model arasında istek bazlı yönlendirme (routing) yapmasının başarı oranı, maliyet ve çalışma süresi üzerindeki etkisini incelemektedir. Kurulumda **DeepSeek-V4.1-Flash-1214** token başına ücretlendirilen harici bir API modeli olarak; **Muse-Glimmer-1.5-30B-NVFP4** ise yerel ağda ve yerel donanımda (DGX Spark) barındırılan, token başına API ücreti bulunmayan yerel model olarak konumlandırılmıştır. Aynı **50 görev** üzerinde dört farklı yapılandırma (kol) test edilmiştir: yalnızca güçlü model (`big-only`), yalnızca yerel küçük model (`small-only`) ve Switchyard'ın iki yönlendirme stratejisi (`auto`, `plan-execute`).

**50 görevlik deneyin özet sonuçları:**

| Kol | Çözülen görev | Başarı | %95 güven aralığı | Süre | Tahmini maliyet* | Tasarruf |
|---|---:|---:|---|---:|---:|---:|
| `big-only` (yalnızca güçlü API) | 48/50 | **%96.0** | 86.5–98.9 | 75.5 dk | **$4.26** | %0 |
| `small-only` (yalnızca yerel Muse) | 39/50 | %78.0 | 64.8–87.2 | 207.7 dk | **$0.08** | %98.0 |
| `auto` (efficient-first) | 41/50 | %82.0 | 69.2–90.2 | 187.7 dk | $1.86 | %56.3 |
| **`plan-execute` (capable-first + sticky)** | **45/50** | **%90.0** | 78.6–95.7 | 82.0 dk | **$1.60** | **%62.5** |

*\* 50 görevlik koşu başına tahmini **toplam maliyet**: DeepSeek API resmi off-peak (yoğun olmayan saat) fiyatları (girdi $0.15/M, çıktı $0.60/M; cache-miss) ile Muse için yerel elektrik tüketimi tahmininin (~$0.03–0.08) toplamıdır. Ayrıntılı maliyet modeli ve yoğun saat (peak) duyarlılık analizi §3.4 ve §5.3'te yer almaktadır.*

**Temel bulgu:** Bu model çifti ve ajan mimarisi için en dengeli strateji **`plan-execute`** olarak öne çıkmaktadır. Yalnızca güçlü model kullanılan referans kola göre sadece 3 görev daha az çözer (45/50'ye karşılık 48/50; fark istatistiksel olarak anlamlı değildir, McNemar $p = 0.250$), buna karşın toplam maliyeti **%62.5 oranında azaltır** ($1.60 vs. $4.26) ve çalışma süresini neredeyse korur (82.0 vs. 75.5 dk). Buna karşılık `auto` (`efficient-first`) stratejisi hem daha düşük başarı (%82.0) hem `plan-execute`'tan **daha yüksek maliyet** ($1.86) hem de çok daha uzun çalışma süresi (187.7 dk) ürettiği için bu model çiftinde önerilmemektedir. `small-only` en düşük maliyeti ($0.08) sunsa da başarı oranını %78.0'e düşürür ve süreyi 207.7 dakikaya çıkarır.

**Öne çıkan çıkarımlar:**
- **Yerel LLM, pahalı API'nin yerini almak zorunda değildir; onu tamamlar.** API'yi yalnızca planlama ve yüksek katma değerli kararlar için kullanıp uygulama yükünü yerel modele devretmek, API'den tamamen vazgeçmeden büyük tasarruf sağlar.
- **Paralı API kullanmak zorunda olsak bile tasarruf büyüktür.** `plan-execute` ile toplam maliyet %62.5 (yalnızca API faturası bazında %63.2) azalırken başarı yalnızca 3 görev geriler (45/50 vs 48/50; istatistiksel olarak anlamlı değil, $p = 0.250$) ve süre pratikte değişmez.
- **Tasarrufun koşulu doğru iş bölümüdür.** Yerel model daha fazla ham token harcar (2.5 kattan fazla); bu API faturasına yansımaz, ancak süre ve yerel donanım yükü olarak ortaya çıkar. Planlama/uygulama ayrımı, API'yi "beyin", yerel modeli "uygulama gücü" olarak kullanmanın en verimli yoludur.
- **Otomatik "ucuz başla" yeterli değildir.** `auto` gibi `efficient-first` stratejiler, yerel modelin zayıf kaldığı görevlerde bağlamı şişirip hem başarıyı hem tasarrufu eritir; yönlendirme politikası ve eşik kalibrasyonu en az model seçimi kadar belirleyicidir.
- **Yerel modelin maliyeti token değil, altyapıdır.** DGX Spark'ta 50 görevlik koşunun elektrik maliyeti ~$0.03–0.08 düzeyindeyken API faturası $1.56–4.26 arasındadır. Donanım amortismanı ve bakım eklense bile, yüksek kullanım hacminde yerel model desteği güçlü bir maliyet kaldıracıdır.

---

## 1. Araştırma Sorusu ve Yaklaşım {#research-question}

Bu çalışmada üç temel soruya yanıt aranmaktadır:

1. **Başarı:** Switchyard yönlendirmesi kullanan karma kollar, tek başına güçlü API modelinin sunduğu başarı düzeyini koruyabiliyor mu?
2. **Maliyet:** DeepSeek harici API, Muse ise yerel model olarak modellendiğinde API harcaması ve toplam operasyonel maliyet ne ölçüde düşüyor?
3. **Davranış ve hız:** Switchyard istekleri modeller arasında nasıl dağıtıyor ve bu kararların toplam koşu süresine etkisi nedir?

Bu soruları yanıtlamak amacıyla kontrollü ve bütüncül bir deney tasarlanmıştır. SWE-bench Verified test kümesinden depo (repo) dağılımı korunarak tabakalı örnekleme ile **50 görev** seçilmiştir. Dört kolun tamamı aynı 50 görev üzerinde, özdeş istemler (prompt), aynı adım sınırı ve aynı değerlendirme prosedürüyle çalıştırılmıştır. Böylece gözlemlenen tüm farklar doğrudan model ve yönlendirme stratejisine atfedilebilir.

---

## 2. Switchyard Nedir? {#what-is-switchyard}

**NVIDIA NeMo Switchyard**, yapay zeka ajanlarının ve LLM uygulamalarının yaptığı her istek için en uygun modeli dinamik olarak seçen, Apache 2.0 lisanslı açık kaynaklı bir **akıllı LLM yönlendiricidir (router)**. Temel amacı görev başarısı, maliyet ve gecikme arasında en iyi dengeyi kurmaktır: tüm istekleri pahalı bir API'ye göndermek ya da yalnızca yerel bir modele güvenip karmaşık adımlarda kalite kaybı yaşamak yerine, trafiği belirlenen stratejilere göre güçlü (capable) ve verimli (efficient) modeller arasında dağıtır.

Bu çalışmada kullanılan **`switchyard-server`**, Switchyard'ın tek başına çalışabilen Rust tabanlı proxy sunucusudur. OpenAI Chat Completions/Responses, Anthropic Messages ve Amazon Bedrock Converse formatlarını destekler; çekirdek yönlendirme algoritmaları `libsy` kütüphanesinde yer alır. Yapılandırması üç katmandan oluşur:

- **`llm_clients` (LLM istemcileri):** Sağlayıcılara (ücretli API ya da yerel model sunucusu) nasıl erişileceğini tanımlar.
- **`targets` (hedefler):** Bu istemciler üzerindeki belirli modelleri adlandırır.
- **`routes` (rotalar):** Uygulamaya tek bir `model` adı gibi görünen; arka planda hangi yönlendirme stratejisinin uygulanacağını belirleyen kurallardır.

**Nasıl çalışır?** İstemci OpenAI uyumlu bir endpoint'e istek gönderir; `model` alanında gerçek bir model adı değil, bir **route id'si** (ör. `plan-execute`) bulunur. Switchyard seçilen rotanın algoritmasına göre — istek geçmişindeki araç (tool) sonuçlarını, hata/tekrar sinyallerini ve üretim yoğunluğunu değerlendirerek — her tur için karşılık gelen hedef modeli seçer ve isteği o modele iletir. Her istekte seçilen model ve token kullanımı routing log'una yazılır; karar nedenleri `/v1/stats` uç noktasındaki sayaçlardan izlenir.

Switchyard'daki başlıca rota türleri şunlardır: `passthrough` (tek hedefe sabit yönlendirme), `stage_router` (araç sonuçlarına dayalı uyarlanabilir yönlendirme: `efficient_first` ya da `capable_first` + `efficient_sticky`), `auto` (Stage router'ın sabit ön ayarı), `llm_classifier` / `composite` (hakem modeliyle sınıflandırma) ve `advisor` / `escalation` gibi uzmanlaşmış stratejiler. Uyarlanabilir stratejilerde `hold_turns` ve `efficient_sticky` gibi mekanizmalar tier kararının sonraki turlarda korunmasını sağlar; bunun için istemcinin aynı göreve ait isteklerde `x-switchyard-session-id` (veya Switchyard'ın tanıdığı harness'a özgü bir oturum başlığı) göndermesi gerekir.

Bu çalışmada Switchyard 0.5.0 sürümü yerel değerlendirme sunucusu olarak kullanılmıştır; dört deney kolu (sabit güçlü API, sabit yerel model, `efficient_first` Stage yönlendirmesi ve Plan/Execute) aynı Switchyard yapılandırması üzerinden tanımlanmıştır. Ayrıntılı kavram açıklamaları §3'te, deney düzeneği §4'te ve resmi doküman bağlantıları §9'da yer almaktadır.

---

## 3. Temel Kavramlar ve Metodoloji {#concepts-methodology}

Bu bölüm, deney sonuçlarının doğru yorumlanabilmesi için kullanılan bileşenleri, maliyet modelini ve istatistiksel yöntemleri özetlemektedir.

### 3.1 Ajan Yürütücüsü (Harness) ve Görev Döngüsü
**Harness**, dil modeline bir yazılım mühendisliği görevi tanımlayan, modelin ürettiği komutları çalıştıran ve sonuçları modele geri besleyen yürütme katmanıdır. Bu çalışmada **mini-swe-agent** kullanılmıştır. Sistem, modelden yalnızca `bash` aracı aracılığıyla komut üretmesini bekler; bu komutları Docker konteyneri içindeki `/testbed` dizininde çalıştırır ve çıktıyı tekrar modele iletir. Döngü, model `git diff` ile bir yama (patch) üretip görevi sonlandırana kadar doğrusal olarak devam eder ve her adım konuşma geçmişine eklenir.

Her görev boyunca HTTP başlığı olarak `x-switchyard-session-id: <instance_id>` gönderilir. Bu başlık, Switchyard'ın aynı göreve ait ardışık istekleri tek bir **oturum** olarak izlemesini sağlar; oturum takibi olmadan *tier hold* ve *Plan/Execute* durum mekanizmaları çalışamaz.

### 3.2 Model Çifti: Güçlü API ve Yerel Model
- **Capable (güçlü) model — harici API:** `deepseek-ai/DeepSeek-V4.1-Flash-1214` (DeepSeek API'deki adıyla `deepseek-flash`). Başarı üst sınırını temsil eder ve token bazlı ücretlendirilir.
- **Efficient (verimli/küçük) model — yerel model:** `meta-models/Muse-Glimmer-1.5-30B-NVFP4`. 29.6B parametreli yoğun (dense) bir görsel-dil modeli olup 1,048,576 token bağlam penceresine sahiptir; araç çağırma (tool calling) ve hata toparlama odaklı eğitilmiştir. Bu deneyde NVFP4 ağırlıklarıyla yerel DGX Spark sunucusunda (`192.168.1.166`, GB10, vLLM) DFlash2 spekülatif çözücü eşliğinde servis edilmiştir. **Token başına API ücreti sıfırdır**; operasyonel maliyeti yalnızca elektrik tüketimi ve donanım amortismanından oluşur.

İki model arasındaki temel ödünleşim şudur: yerel model API maliyeti yaratmaz, ancak daha sınırlı akıl yürütme kapasitesi nedeniyle görevi tamamlamak için daha fazla tur atabilir ve toplamda çok daha fazla bağlam (token) tüketebilir.

### 3.3 Yönlendirici (Router) ve Switchyard Stratejileri
Switchyard, OpenAI Chat Completions uyumlu bir **vekil sunucu (proxy)** olarak çalışır. Ajandan gelen her isteği analiz ederek arka plandaki uygun modele yönlendirir. Deneyde karşılaştırılan dört rota aşağıda özetlenmiştir:

| Rota | Tür | Davranış |
|---|---|---|
| `big-only` | `passthrough` | Tüm istekleri doğrudan güçlü modele iletir (üst referans). |
| `small-only` | `passthrough` | Tüm istekleri doğrudan yerel küçük modele iletir (alt referans). |
| `auto` | `stage_router`, `efficient_first` | İstek geçmişindeki araç (tool) çıktılarını değerlendirir. Belirgin bir sinyal yoksa **küçük modelde** kalır; hata, tekrar veya uzun keşif sinyalleri güçlendiğinde güçlü modele geçer. |
| `plan-execute` | `stage_router`, `capable_first`, `efficient_sticky` | İlk aşamada (planlama) **güçlü modeli** kullanır; başarılı düzenleme/yazma sinyalleri alındığında yerel küçük modele devreder ve oturum sonuna kadar **orada tutar** (`sticky`). |

**Stage router**, karar mekanizmasını iki eksende işletir: *recovery* sinyalleri (hata şiddeti, aynı hatada döngüye girme, üretim olmadan uzayan keşif adımları) isteği güçlü modele iterken; *progress* sinyalleri (dosya düzenleme ve yazma yoğunluğu) küçük modele geçişi tetikler. `hold_turns` parametresi bir katmana geçildikten sonra en az kaç tur o katmanda kalınacağını belirler; `efficient_sticky` ise küçük modele geçildikten sonra oturum bitene kadar geri dönüşü engeller.

Switchyard'ın `/v1/stats` çıktısındaki karar sayaçları şu anlamlara gelir:
- **fall_open:** Yeterli sinyal oluşmadığı için stratejinin varsayılan katmanı seçilmiştir.
- **dimensions:** Sinyal puanı belirlenen eşiği aşmış ve işaret ettiği katman seçilmiştir.
- **capable_hold / efficient_hold:** Önceki karar nedeniyle mevcut katman korunmuştur.
- **override:** Kritik hata gibi zorlayıcı bir durum nedeniyle doğrudan güçlü modele geçilmiştir.

### 3.4 Token Muhasebesi ve Maliyet Modeli

Her istekte yönlendirme kayıtlarına (routing log) üç temel token metriği yazılır: **prompt** (modele gönderilen bağlam), **completion** (modelin ürettiği çıktı; `reasoning` token'ları ayrıca raporlanır) ve **cached** (önbellekten okunan girdi). Toplam ham token hesabında `prompt + completion` toplamı esas alınmıştır.

**Maliyet varsayımları (30 Aralık 2026 itibarıyla):**
- **DeepSeek API (harici):** Resmi DeepSeek API fiyatlandırması (`Models & Pricing`, `deepseek-flash` = DeepSeek-V4.1-Flash-1214) baz alınmıştır:
  - **Off-peak (yoğun olmayan saatler):** Girdi cache-miss **$0.15 / 1M token**, girdi cache-hit $0.003 / 1M, çıktı **$0.60 / 1M**.
  - **Peak (yoğun saatler):** Girdi cache-miss **$0.30 / 1M token**, girdi cache-hit $0.006 / 1M, çıktı **$1.20 / 1M**.
  - Peak saatleri Pazartesi–Cuma 01:00–04:00 ve 06:00–10:00 UTC (Çin resmi tatilleri hariç) olarak tanımlanmıştır; off-peak ücretler peak fiyatlarının yarısıdır. OpenRouter üzerindeki `deepseek/deepseek-v4.1-flash-1214` tarifesi de (girdi $0.15/M, çıktı $0.60/M) off-peak seviyesiyle örtüşmektedir.
  - Yönlendirme kayıtlarında `cached_tokens = 0` gözlendiği için tüm DeepSeek girdileri **cache-miss** tarifesinden hesaplanmıştır (prompt önbelleklemenin olası etkisi §7'de tartışılmıştır).
- **Muse-Glimmer (yerel):** Token başına API ücreti **$0**'dır. Marjinal maliyet olarak yalnızca **elektrik tüketimi** eklenmiştir. Tom's Hardware donanım incelemesine göre DGX Spark 240 W USB-C güç kaynağına sahiptir; NVIDIA GB10 SoC için 140 W güç bütçesi ayrılmıştır; sistem başsız (headless) boşta ~35 W, GPU ağırlıklı yük altında ise prizden tipik olarak ~160 W çeker. Yerel ölçümde `nvidia-smi` yalnızca GB10 çipini ~12 W boşta / ~35 W vLLM yükü altında raporlamıştır; sistemin tamamını kapsayan muhafazakâr bir üst sınır olarak **160 W priz gücü** ve $0.15/kWh elektrik tarifesi kullanılmıştır. Bu varsayımla 50 görevlik koşunun elektrik maliyeti ~$0.03–0.08 aralığındadır. Donanım mevcut yerel ağda yer aldığı için satın alma/amortisman maliyeti marjinal hesaba dahil edilmemiş, kısıtlar bölümünde ayrıca ele alınmıştır.
- **Toplam maliyet** = DeepSeek API harcaması + yerel elektrik tahmini.
- **Tasarruf** = 1 − (kol maliyeti / big-only maliyeti).
- **Peak duyarlılığı:** Aynı token tüketimi peak saat tarifesiyle de hesaplanmıştır; bu senaryoda DeepSeek API maliyeti iki katına çıkarken yerel elektrik sabit kalır.

Bu yaklaşım, Switchyard'ın kendi benchmark metodolojisiyle uyumludur: başarı oranı, güçlü modele kıyasla elde edilen maliyet tasarrufuyla birlikte değerlendirilir; değerlendirme (grading) ve genel altyapı giderleri kapsam dışı bırakılır. Ek olarak, yerel modelin yüksek token tüketimi API faturasına yansımasa da gecikme ve donanım kapasitesi açısından kritik olduğundan **ham token sayıları** her zaman ayrı raporlanmıştır.

### 3.5 İstatistiksel Değerlendirme
- **Başarı oranı:** Çözülen görev sayısının toplam görev sayısına (50) oranıdır.
- **%95 Wilson güven aralığı:** 50 görevlik örneklemin getirdiği istatistiksel belirsizliği yansıtır.
- **McNemar exact testi:** Aynı 50 görev üzerinde iki kolun farklı sonuç ürettiği (A çözdü/B çözemedi ve tersi) eşleşmeli çiftleri karşılaştırır. Bağımlı örneklem yapısı için en uygun anlamlılık testidir.

---

## 4. Deney Düzeneği {#experimental-setup}

![Sistem mimarisi]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig0_system.png' | relative_url }})

*Şekil 1 — Deneyin sistem mimarisi: aynı 50 görev dört route ile koşulur; Switchyard her istekte modeli seçer ve routing log'una yazar; çıktı patch'leri resmi SWE-bench harness'ıyla değerlendirilir.*

### 4.1 Modeller ve Sunucu Altyapısı

| Rol | Model | Sunucu / Donanım | Bağlam | Örnekleme |
|---|---|---|---|---|
| Capable (API) | `deepseek-ai/DeepSeek-V4.1-Flash-1214` | vLLM, `192.168.1.194:8000` (maliyet modelinde DeepSeek API fiyatlarıyla) | 1,048,576 | Endpoint varsayılanı |
| Efficient (yerel) | `meta-models/Muse-Glimmer-1.5-30B-NVFP4` | vLLM, `192.168.1.166:8000`, yerel DGX Spark (GB10, aarch64, 121 GB RAM) | 1,048,576 | Modelin `generation_config.json` ayarları: `temperature=1.0`, `top_p=0.95`, `top_k=64`; DFlash2 drafter |

Ajan yürütücüsü üzerinden harici `temperature`, `top_p` veya `top_k` parametreleri **gönderilmemiş**, her iki modelin kendi önerilen varsayılan ayarları korunmuştur. Switchyard her iki arka uca OpenAI Chat Completions (`openai_chat`) arayüzüyle bağlanır. Muse Glimmer, `muse_glimmer` araç çağırma ve akıl yürütme ayrıştırıcılarıyla (parser) servis edilerek araç çağrılarının `tool_calls`, düşünme metinlerinin ise `reasoning` alanında yapısal olarak dönmesi sağlanmıştır.

### 4.2 Yürütücü ve Veri Seti
- **Yürütücü:** `mini-swe-agent` 3.1.0 (Python 3.12 sanal ortamı, `swebench` 5.0.2).
- **Görev seti:** SWE-bench Verified test kümesinden `seed=42` ile **depo tabakalı 50 görev** seçilmiştir (`data/all50_instances.json`). Tüm kollar bu özdeş görev seti üzerinde çalıştırılmıştır.
  - Depo dağılımı: `django/django` (22), `sympy/sympy` (8), `sphinx-doc/sphinx` (5), `matplotlib/matplotlib` (4), `scikit-learn/scikit-learn` (4), `astropy/astropy` (3), `pydata/xarray` (2), `pytest-dev/pytest` (1), `pylint-dev/pylint` (1).

![Repo dağılımı]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig9_repo_mix.png' | relative_url }})

*Şekil 2 — 50 görevin repo dağılımı (donut): django ağırlıklı tabakalı örneklem, tüm kollar aynı 50 görevi koşar.*

- **Çalışma ve değerlendirme ortamı:** Resmi SWE-bench Docker imajları yerel x86_64 makinede (16 çekirdek, 23 GB RAM) `workers=2` eşzamanlılığıyla çalıştırılmıştır. Değerlendirme yine aynı makinede resmi `swebench.harness.run_evaluation` (`SWE-bench/SWE-bench_Verified`) aracıyla gerçekleştirilmiştir.
- **Kayıt ve izleme:** Her kol için ayrı `routing.jsonl`, `stats.json`, `preds.json` ve yörünge (trajectory) dosyaları ile koşu başlangıç/bitiş zaman damgaları kaydedilmiştir.

### 4.3 Dört Deney Kolu

| Kol | Rota Yapılandırması | Tasarım Amacı |
|---|---|---|
| `big-only` | `passthrough` → capable | API maliyetini gözetmeden ulaşılabilir en yüksek başarıyı ölçmek. |
| `small-only` | `passthrough` → efficient | Sıfır API maliyetiyle elde edilebilecek temel başarı ve süreyi ölçmek. |
| `auto` | `stage_router`, `efficient_first`, `confidence=0.5`, `recent_turn_window=5`, `hold_turns=2` | Yerel modelle başlayıp yalnızca zorlanma sinyalleri oluştuğunda güçlü API'ye yükseltmek. |
| `plan-execute` | `stage_router`, `capable_first`, `confidence=0.0`, `hold_turns=0`, `efficient_sticky=true`, planning prompt | Planlamayı güçlü API'ye yaptırıp uygulama aşamasını yerel modele devretmek. |

---

## 5. Bulgular (50 Görev) {#findings}

### 5.1 Genel Performans Tablosu

| Kol | Çözülen | Başarı | %95 GA | Süre (dk) | Çağrı (küçük/büyük) | Prompt token | Completion token | DeepSeek API ($, off-peak) | Yerel elektrik ($) | Toplam maliyet ($, off-peak) | Tasarruf | Çözülen görev başına maliyet |
|---|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `big-only` | **48/50** | %96.0 | 86.5–98.9 | 75.5 | 0 / 1269 | 26,345,346 | 506,209 | $4.2555 | $0.0000 | **$4.2555** | %0 | $0.0887 |
| `small-only` | 39/50 | %78.0 | 64.8–87.2 | 207.7 | 2135 / 0 | 67,503,620 | 725,276 | $0.0000 | $0.0831 | **$0.0831** | %98.0 | $0.0021 |
| `auto` | 41/50 | %82.0 | 69.2–90.2 | 187.7 | 1886 / 262 | 76,131,272 | 756,627 | $1.7829 | $0.0751 | $1.8580 | %56.3 | $0.0453 |
| `plan-execute` | 45/50 | %90.0 | 78.6–95.7 | 82.0 | 828 / 724 | 36,877,851 | 511,271 | $1.5638 | $0.0328 | **$1.5966** | **%62.5** | $0.0355 |

*Notlar:*
- DeepSeek API maliyeti, resmi off-peak tarifesi üzerinden yalnızca **DeepSeek token'ları** için hesaplanmıştır (Muse token başına ücret $0). Elektrik hariç tutulduğunda **yalnızca API tasarrufu**: `small-only` %100, `auto` %58.1 ve `plan-execute` %63.2'dir.
- Yerel elektrik tahmini `160 W × koşu süresi × $0.15/kWh` formülüyle hesaplanmıştır (`big-only` kolunda Muse kullanılmadığı için $0'dır). Donanım amortismanı hariçtir.
- Tabloda `prompt + completion` toplamı esas alınmıştır; ayrı raporlanan `reasoning` token miktarları şöyledir: `big-only` 307,869; `small-only` 415,848; `auto` 441,245; `plan-execute` 287,368.

![Başarı oranları]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig1_success_ci.png' | relative_url }})

*Şekil 3 — Başarı oranları ve %95 Wilson güven aralıkları. plan-execute (45/50) big-only'ye (48/50) yakınken; auto (41/50) ve small-only (39/50) belirgin biçimde düşüktür.*

### 5.2 Maliyet–Başarı Dengesi

![Maliyet vs başarı]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig2_cost_vs_success.png' | relative_url }})

*Şekil 4 — Sol üst köşe "daha ucuz ve daha başarılı" bölgesidir. Noktalar off-peak toplam maliyeti (DeepSeek API + yerel elektrik), yatay çubuklar DeepSeek API'nin peak saat fiyatına (2×) kadar maliyet artışını, dikey çubuklar başarı için %95 güven aralığını gösterir. plan-execute, dört kol arasında başarıyı düşürme ile maliyeti azaltma arasında en dengeli noktadır; auto'dan hem daha başarılı hem daha ucuzdur.*

Bu görselleştirme, Switchyard'ın kendi benchmark sayfasındaki "güçlü modele göre maliyet tasarrufuna karşı doğruluk" sunumunun deneyimize uyarlanmış halidir; referans noktası `big-only` olup tüm tasarruf oranları bu kola göre hesaplanmıştır.

### 5.3 Maliyet Senaryoları ve Fiyat Duyarlılığı

![Maliyet senaryoları]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig3_cost_scenarios.png' | relative_url }})

*Şekil 5 — DeepSeek API off-peak ve peak saat fiyatlarıyla 50 görevlik tahmini maliyet. Muse yerel olduğu için API maliyeti $0'dır; yalnızca elektrik tahmini vardır. Peak saatlerde DeepSeek API maliyeti iki katına çıkar, ancak tasarruf yüzdeleri neredeyse değişmez (plan-execute %62.5 → %62.9).*

| Kol | API ($ off-peak) | API ($ peak) | Yerel elektrik ($) | Toplam ($ off-peak) | Toplam ($ peak) | Tasarruf (off-peak) | Tasarruf (peak) | API-only tasarruf |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `big-only` | $4.2555 | $8.5111 | $0.0000 | $4.2555 | $8.5111 | %0 | %0 | %0 |
| `small-only` | $0.0000 | $0.0000 | $0.0831 | $0.0831 | $0.0831 | %98.0 | %99.0 | %100 |
| `auto` | $1.7829 | $3.5659 | $0.0751 | $1.8580 | $3.6410 | %56.3 | %57.2 | %58.1 |
| `plan-execute` | $1.5638 | $3.1276 | $0.0328 | $1.5966 | $3.1604 | %62.5 | %62.9 | %63.2 |

Maliyet yapısını belirleyen temel unsur, kollarda harcanan DeepSeek token miktarıdır. Dikkat çekici bir bulgu olarak `plan-execute`, güçlü modele `auto`'dan çok daha fazla çağrı yapmasına rağmen (724 vs. 262) bu çağrılar çok daha kısa bağlamlarla gerçekleşir (9.35M vs. 11.38M prompt token). Bunun sonucunda `plan-execute` hem daha düşük API maliyeti ($1.56 vs. $1.78) hem de daha yüksek başarı (45 vs. 41) elde eder. `small-only` kolunda ise API maliyeti sıfırdır ve toplam gider yalnızca elektrik tüketiminden oluşur.

### 5.4 Ham Token Tüketimi: Yerel Modelin Operasyonel Bedeli

![Token tüketimi]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig4_tokens.png' | relative_url }})

*Şekil 6 — Route'ların ham token tüketimi (milyon). Yerel Muse daha fazla tur attığı için small-only/auto kollarında toplam ham token sayısı big-only'den yüksektir (ör. auto 76.9M, big-only 26.9M). Bu tokenlar API faturasına yansımaz (Muse yerel), ancak süreyi ve yerel donanım yükünü artırır.*

| Kol | Ham prompt+completion token | `big-only`'e göre oran | DeepSeek API maliyeti (off-peak) | Toplam maliyet (off-peak) |
|---|---:|---:|---:|---:|
| `big-only` | 26,851,555 | 1.00× | $4.2555 | $4.2555 |
| `small-only` | 68,228,896 | 2.54× | $0.0000 | $0.0831 |
| `auto` | 76,887,899 | 2.86× | $1.7829 | $1.8580 |
| `plan-execute` | 37,389,122 | 1.39× | $1.5638 | $1.5966 |

Bu veriler, API ücreti bulunmayan yerel modelin gizli bir operasyonel maliyeti olduğunu ortaya koymaktadır: küçük model, görevi tamamlamak için 2.5 kattan fazla ham token işleyebilir. Bu durum doğrudan gecikmeyi, yerel GPU kullanımını ve enerji tüketimini artırır. Yine de 50 görevlik ölçekte yerel elektrik maliyeti $0.03–0.08 bandında kalırken DeepSeek API faturası $1.56–4.26 aralığındadır.

### 5.5 Yönlendirme (Routing) Davranışı

![Routing donutları]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig5_routing_donuts.png' | relative_url }})

*Şekil 7 — Routing dağılımı (donut): auto ve plan-execute kollarında yerel Muse ile DeepSeek API arasındaki çağrı ve token payı.*

![Routing karar nedenleri]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig6_routing_decisions.png' | relative_url }})

*Şekil 8 — Routing karar nedenleri (donut): fall_open, capable_hold, efficient_hold, override ve dimensions sayaçlarının dağılımı.*

| Kol | Küçük model çağrısı | Güçlü model çağrısı | Küçük model token payı | Karar dağılımı |
|---|---:|---:|---:|---|
| `auto` | 1886 (%87.8) | 262 (%12.2) | %85.0 | `fall_open` 1325; `capable_hold` 173; `efficient_hold` 86; `override` 17; `dimensions` 547 (72 capable / 475 efficient) |
| `plan-execute` | 828 (%53.4) | 724 (%46.6) | %74.3 | `fall_open` 192 (capable); `efficient_hold` 778; `dimensions` 582 (532 capable / 50 efficient) |

İki yönlendirme stratejisinin davranışı belirgin biçimde ayrışmaktadır:
- **`auto`**, isteklerin %87.8'ini yerel modele yönlendirir. İsteklerin büyük kısmında (1325 kez) eşik aşan bir sinyal oluşmadığı için `fall_open` devreye girer ve küçük modelde kalınır; güçlü modele yalnızca %12.2 oranında geçilir. Küçük model zorlandıkça daha fazla tur atar ve bağlam hızla büyür (yerel modelde 64.8M prompt token — `big-only`'nin toplamının yaklaşık 2.5 katı). DeepSeek'e görece az çağrı gitse de bu çağrılar şişmiş bağlamlarla yapıldığı için API maliyeti $1.78'e tırmanır.
- **`plan-execute`**, planlama aşamasında güçlü API'yi devreye alır (724 çağrı, %46.6), ardından `efficient_sticky` mekanizmasıyla yerel modele geçerek oturum sonuna kadar orada kalır (778 `efficient_hold`). Küçük model daha net bir planla, daha az turda ve daha küçük bağlamlarla çalışır (27.5M prompt token). Sonuç olarak daha yüksek başarı (45/50), daha düşük maliyet ($1.60) ve çok daha kısa süre (82.0 dk) elde edilir.

### 5.6 Çalışma Süresi

![Süre]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig7_duration.png' | relative_url }})

*Şekil 9 — 50 görevin toplam duvar saati süresi (dakika, workers=2; Docker image indirme ve resmi değerlendirme hariç).*

- `big-only` 75.5 dk; `plan-execute` 82.0 dk (**+%8.6**, pratikte benzer süre).
- `small-only` 207.7 dk (**2.75×**); `auto` 187.7 dk (**2.49×**). Yerel modelin daha fazla tur atması ve görece yavaş yanıt üretmesi bu iki kolda duvar saati süresini ciddi biçimde uzatmaktadır.

Özetle `plan-execute`, maliyet tasarrufunu neredeyse hiçbir süre cezası ödemeden sağlarken; `auto` hem başarı hem maliyet hem de hız açısından geride kalmaktadır.

### 5.7 Hata Analizi ve Eşleşmeli Karşılaştırma

![Sonuç dağılımı]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig10_outcomes_donuts.png' | relative_url }})

*Şekil 10 — Sonuç dağılımı (donut): her kol için çözülen vs çözülemeyen görev payı.*

![Başarısızlık matrisi]({{ '/papers/switchyard-mini-swe-agent-swebench/images/tr/fig8_failure_matrix.png' | relative_url }})

*Şekil 11 — En az bir kolda çözülemeyen 14 görev ve kolların sonucu. Kalan 36 görev dört kolda da çözüldü.*

| Kol | Çözülemeyen | Çözülemeyen Görevler |
|---|---:|---|
| `big-only` | 2 | `django-11477`, `django-14376` |
| `small-only` | 11 | `astropy-14369`, `django-11087`, `django-11477`, `django-15037`, `matplotlib-23299`, `pydata-xarray-7229`, `pylint-4551`, `sphinx-7462`, `sympy-11618`, `sympy-17318`, `sympy-21930` |
| `auto` | 9 | `astropy-14369`, `django-11087`, `django-11477`, `matplotlib-23299`, `pydata-xarray-7229`, `scikit-learn-10908`, `sphinx-8056`, `sympy-11618`, `sympy-21930` |
| `plan-execute` | 5 | `astropy-14369`, `django-11477`, `django-14376`, `matplotlib-23299`, `sphinx-7462` |

**Eşleşmeli farklar ve McNemar exact testi:**

| Karşılaştırma | Yalnızca A çözdü | Yalnızca B çözdü | McNemar exact $p$ | Yorum |
|---|---:|---:|---:|---|
| `big-only` vs `small-only` | 10 | 1 | **0.0117** | `big-only` istatistiksel olarak anlamlı biçimde üstün |
| `big-only` vs `auto` | 8 | 1 | **0.0391** | `big-only` istatistiksel olarak anlamlı biçimde üstün |
| `big-only` vs `plan-execute` | 3 | 0 | 0.2500 | İstatistiksel olarak anlamlı fark yok |
| `small-only` vs `auto` | 2 | 4 | 0.6875 | Anlamlı fark yok |
| `small-only` vs `plan-execute` | 1 | 7 | 0.0703 | `plan-execute` lehine güçlü eğilim |
| `auto` vs `plan-execute` | 2 | 6 | 0.2891 | Anlamlı fark yok (`plan-execute` lehine) |

50 görevlik örneklem boyutu nedeniyle istatistiksel güç sınırlıdır; dolayısıyla anlamlılık çıkmaması ($p > 0.05$) iki kol arasında gerçek bir fark olmadığı anlamına gelmez. `plan-execute` ile `big-only` arasındaki tek fark, `big-only`'nin çözdüğü 3 görevin (`astropy-14369`, `matplotlib-23299`, `sphinx-7462`) `plan-execute` tarafından çözülememesidir; `plan-execute`, `big-only`'nin çözemediği hiçbir görevi ek olarak çözememiştir. `auto` ise `big-only`'nin çözemediği `django-14376` görevini çözmüş, buna karşılık 8 görevde başarısız olmuştur.

**Değerlendirme notları:**
- `big-only` kolunda `django__django-11099` ilk çalıştırmada Docker `exit 125` altyapı hatası nedeniyle boş yama üretmiş; aynı ayarlarla yeniden çalıştırılıp değerlendirildiğinde başarıyla çözülmüştür.
- `small-only` kolunda `pylint-dev__pylint-4551` değerlendirmesi `no_tests_collected` durumu nedeniyle belirsiz kalmış ve başarısız sayılmıştır.
- Diğer tüm kollarda altyapı hatası, boş yama veya değerlendirme aksaklığı yaşanmamıştır.

---

## 6. Tartışma {#discussion}

### 6.1 `auto` Neden Hem Daha Başarısız Hem Daha Pahalı?
`auto` stratejisinin temel fikri "ucuz modelle başla, gerekirse güçlü modele yükselt" yaklaşımıdır. Ancak `mini-swe-agent` trafiğinde Switchyard'ın araç-sinyali tabanlı karar mekanizması sıkça `fall_open` durumuna düşmektedir (2148 isteğin 1325'inde). Yerel küçük model zorlandığında çoğu zaman keskin bir "kritik hata" üretmek yerine uzun ve dağınık bir arama/deneme döngüsüne girer. Bu davranış yönlendiricinin erken uyarı almasını zorlaştırır; küçük model 1886 istek boyunca bağlamı şişirir (64.8M prompt token). Sonrasında güçlü modele yapılan 262 çağrı da bu büyümüş bağlamlarla gerçekleştiği için DeepSeek API maliyeti $1.78'e ulaşır. Ortaya çıkan tablo daha düşük başarı (41/50), `plan-execute`'tan daha yüksek maliyet ve 2.3 kat daha uzun çalışma süresidir. Bu bulgu, Switchyard dokümantasyonundaki şu tespiti doğrulamaktadır: *verimli model görev için yeterince güçlü değilse, yönlendirici başarıyı kurtarmak adına geç veya sık yükseltme yapmak zorunda kalır ve maliyet avantajı erir.*

### 6.2 `plan-execute` Neden Daha Etkili?
`plan-execute`, bilişsel olarak en kritik aşamayı (problemi anlama ve çözüm planı oluşturma) başlangıçta güçlü API'ye bırakır. Güçlü modelin oluşturduğu plan konuşma geçmişinde kaldığı için yerel model çok daha odaklı ve temiz bir bağlamla uygulama aşamasına geçer. `efficient_sticky` mekanizması küçük modele geçildikten sonra gereksiz geri dönüşleri engelleyerek hem bağlam büyümesini kontrol altında tutar hem de API maliyetini sınırlar. Sonuç olarak DeepSeek'e 724 çağrı gitmesine karşın toplam prompt token miktarı 9.35M'de kalır (`auto`'daki 262 çağrının 11.38M prompt token tükettiği göz önüne alındığında bu fark oldukça çarpıcıdır). Böylece `big-only`'ye yakın başarı en yüksek maliyet verimliliğiyle birleşir.

### 6.3 Strateji Seçimi İçin Ödünleşim Özeti
- **Başarı öncelikliyse:** `big-only` (48/50, $4.26). Ancak `plan-execute` ile arasındaki 3 görevlik fark istatistiksel olarak anlamlı değildir.
- **Maliyet–başarı–hız dengesi:** **`plan-execute`** (45/50, $1.60, %62.5 tasarruf, `big-only` ile benzer süre). Bu model çiftinde `auto`'yu üç kriterde de geride bırakır.
- **Sıfır API maliyeti öncelikliyse:** `small-only` (39/50, $0.08 toplam maliyet, %98.0 tasarruf), ancak belirgin bir başarı ve süre bedeli vardır.
- **`auto`:** Mevcut model çifti ve varsayılan eşiklerle önerilmez.

Bu bulgular Switchyard'ın resmi benchmark gözlemleriyle paraleldir: yerel/ucuz model tek başına yeterli olmadığında, planlama ve yükseltme stratejisinin tasarımı belirleyici hale gelir.

---

## 7. Kısıtlar ve Metodolojik Notlar {#limitations}

1. **Örneklem boyutu:** 50 görev, SWE-bench Verified'ın 500 görevlik setinden tabakalı olarak seçilmiştir. Mutlak başarı oranlarının güven aralıkları geniştir; bulgular eşleşmeli farklar ve güven aralıklarıyla birlikte yorumlanmalıdır.
2. **Tekrar sayısı:** Her kol her görev üzerinde tek kez çalıştırılmıştır. Çoklu tekrar yapılmadığı için koşular arası stokastik varyans ölçülmemiştir.
3. **Model çifti ve hiperparametreler:** Deney tek bir yerel model (`Muse-Glimmer-1.5-30B-NVFP4`) ve tek bir güçlü model (`DeepSeek-V4.1-Flash-1214`) ile yapılmıştır. `auto` kolu varsayılan eşik (`0.5`) ve pencere (`5`) ayarlarıyla test edilmiş, ek kalibrasyon uygulanmamıştır.
4. **Nicemleme ve örnekleme:** Muse-Glimmer için NVFP4 (4-bit) ağırlıkları kullanılmıştır; BF16 referans modeline göre kalite ve hız farkları oluşabilir. Ayrıca örnekleme ayarları model varsayılanlarında (`temperature=1.0` vb.) bırakıldığı için tekrarlar arasında doğal varyasyon beklenebilir.
5. **API fiyatlandırması:** DeepSeek API ücretleri 30 Aralık 2026 tarihli resmi `Models & Pricing` sayfasından alınmıştır; tarifeler ve peak saat aralıkları zaman içinde değişebilir. Ana hesaplamada off-peak fiyatlar ($0.15/M girdi, $0.60/M çıktı), duyarlılık analizinde ise 2× peak fiyatlar kullanılmıştır.
6. **Prompt önbellekleme (cache) etkisi:** Yönlendirme kayıtlarında `cached_tokens = 0` olduğundan tüm DeepSeek girdileri cache-miss üzerinden fiyatlandırılmıştır. Gerçek üretim ortamında DeepSeek API'nin prompt önbellekleme özelliği devreye girdiğinde cache-hit girdi ücreti $0.003/M (off-peak) düzeyine düşer; bu da `big-only` maliyetini ve göreceli tasarruf oranlarını önemli ölçüde değiştirebilir.
7. **Yerel donanım güç tüketimi ve amortisman:** Muse için elektrik maliyeti **160 W priz gücü** ve $0.15/kWh tarifesiyle tahmin edilmiştir (~$0.03–0.08 / 50 görev). Tom's Hardware incelemesine göre DGX Spark 240 W USB-C adaptöre sahip olup GB10 SoC için 140 W bütçeler, boşta ~35 W ve GPU ağırlıklı yükte prizden ~160 W çeker (`nvidia-smi` yalnızca çip bazında ~12 W boşta / ~35 W vLLM yükü göstermiştir). Güç kaynağının tam 240 W kapasitesi kullanılsa dahi 50 görevlik elektrik maliyeti $0.13'ün altında kalır. Donanım satın alma/amortisman, bakım ve soğutma giderleri bu marjinal hesaba dahil değildir; kullanım yoğunluğuna göre gerçek birim maliyeti artırabilir.
8. **Gecikme koşulları:** Duvar saati süreleri tek bir donanım kurulumunda (23 GB RAM'li yerel makine, `workers=2`; DGX Spark üzerinde Muse) ölçülmüştür. Farklı donanım veya eşzamanlılık ayarları süreleri değiştirecektir.
9. **Değerlendirme kapsamı:** Maliyet hesabı yalnızca model/API ve yerel elektrik giderlerini kapsar; SWE-bench değerlendirme maliyeti, Docker altyapısı ve insan emeği hariç tutulmuştur. Değerlendirmedeki bir altyapı kaynaklı yeniden koşu ve bir belirsiz test durumu §5.7'de belgelenmiştir.

---

## 8. Sonuç ve Öneriler {#conclusion}

- **50 SWE-bench Verified görevi üzerinde Switchyard `plan-execute` (`capable-first` + `efficient_sticky`)**, yalnızca güçlü API kullanılan referans kola yakın bir başarıyı (45/50 vs. 48/50; istatistiksel olarak anlamlı fark yok) korurken toplam maliyeti **%62.5 azaltır** ($1.60 vs. $4.26; API-only %63.2) ve süre açısından neredeyse hiç kayıp yaratmaz (82.0 vs. 75.5 dk).
- **`auto` (`efficient-first`)**, bu model çifti için uygun değildir: 41/50 başarı, $1.86 maliyet ve 187.7 dakikalık süresiyle `plan-execute`'un her boyutta gerisinde kalır. Mevcut yürütücüde stage-router sinyalleri çoğunlukla eşiği aşamadığından (`fall_open` %62) yerel modelin bağlamı kontrolsüz biçimde büyümektedir.
- **`small-only`**, en düşük toplam maliyeti ($0.08; sıfır API ücreti) sunar ancak başarıyı %78.0'e düşürür ve süreyi 2.75 kat uzatır; yalnızca API bütçesinin kesinlikle sıfır olması gereken veya başarı toleransı yüksek senaryolarda düşünülmelidir.
- **Gelecek çalışmalar:** Çoklu tekrarlarla varyans analizi, daha geniş örneklem boyutu, gerçek DeepSeek API faturalaması üzerinden prompt cache ölçümü, prizden doğrudan enerji ve donanım amortisman analizi, `auto` stratejisi için eşik/pencere kalibrasyonu ile farklı verimli modellerin ve BF16 Muse sürümünün karşılaştırılması önerilmektedir.

**Pratik ve stratejik çıkarımlar:** API bütçesi olan ekipler bile yerel LLM desteğini "API'nin tamamen alternatifi" olarak değil, **API harcamasını yüksek katma değerli adımlara yoğunlaştıran bir mimari kaldıraç** olarak konumlandırmalıdır. `capable-first` planlama + `efficient_sticky` uygulama deseni, güçlü modelin yalnızca zorunlu olduğu yerlerde kullanılmasını sağlar; bu yaklaşım, yüksek hacimli yazılım bakım/geliştirme iş akışlarında hem API faturasını hem de toplam gecikmeyi kontrol altında tutar. Yatırımın geri dönüşü; görev dağılımı, yönlendirme eşiği, gerçek prompt-cache isabet oranı ve yerel donanım kullanım yoğunluğuna bağlı olarak izlenmeli; yerel modelin token verimliliği ve donanım amortismanı düzenli olarak ölçülmelidir.

---

## 9. Kaynaklar {#references}

- **DeepSeek API — Models & Pricing:** https://api-docs.deepseek.com/quick_start/pricing (erişim: 30 Aralık 2026; `deepseek-flash` = DeepSeek-V4.1-Flash-1214; off-peak girdi $0.15/M cache-miss, $0.003/M cache-hit, çıktı $0.60/M; peak 2×).
- **OpenRouter model listesi:** `deepseek/deepseek-v4.1-flash-1214` — girdi $0.15/M, çıktı $0.60/M, cache-read $0.003/M (erişim: 30 Aralık 2026).
- **NVIDIA NeMo Switchyard — Benchmarks:** https://github.com/NVIDIA-NeMo/Switchyard/blob/main/docs/benchmarks.md (güçlü modele göre maliyet tasarrufuna karşı doğruluk metodolojisi; değerlendirme ve altyapı giderleri hariç).
- **Switchyard — Stage Router ve Plan/Execute:** `docs/routing_algorithms/stage_router_routing.md`.
- **Tom's Hardware — NVIDIA DGX Spark incelemesi, "Power, efficiency, heat, and noise":** https://www.tomshardware.com/pc-components/gpus/nvidia-dgx-spark-review/4 (erişim: 30 Aralık 2026; 240 W USB-C PSU, NVIDIA GB10 SoC için 140 W bütçe, başsız boşta ~35 W, GPU ağırlıklı yükte prizden ~160 W).
- **Muse-Glimmer-1.5-30B model kartı ve vLLM recipe:** HuggingFace `meta-models/Muse-Glimmer-1.5-30B`, `GETTING_STARTED.md`, `recipes.vllm.ai/meta-models/Muse-Glimmer-1.5-30B`.
- **SWE-bench Verified / harness:** `princeton-nlp/SWE-bench_Verified`, değerlendirme şeması `SWE-bench/SWE-bench_Verified`.
