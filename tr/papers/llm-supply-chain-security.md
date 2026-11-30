---
title: "LLM Çalıştırma Alanında Tedarik Zinciri Saldırıları"
parent: White Papers
nav_order: 2
lang: tr
page_id: llm-supply-chain-security
date: 2026-11-30
card_tag: "Teknik Rehber"
description: >-
  Açık ağırlıklı modeller, çıkarım motorları, sohbet şablonları, adapter'lar,
  ajanlar ve MCP sunucuları üzerinden gelen tedarik zinciri saldırıları —
  gerçek olaylar, kontrol matrisi, model kabul prosedürü ve yerel/API tabanlı
  kurulumlar için güçlendirme kontrol listesi.
permalink: /papers/llm-supply-chain-security/
last_modified_date: 2026-11-30
toc: true
---

{% include company/block.html name="prepared_by" %}

> **Kapsam:** Açık ağırlıklı modellerin kişisel bilgisayarlarda veya şirket içi sunucularda çalıştırılması ve API üzerinden kullanılması
> **Tarih:** 30 Kasım 2026
> **Amaç:** Tedarik zinciri saldırılarının bu alanda da var olduğunu göstermek, saldırı yüzeylerini gerçek olaylarla görünür kılmak ve uygulanabilir savunma önlemleri sunmak
> **Sınır:** Bu belge savunma amaçlıdır. Saldırı adımı, istismar paketi veya çalışan zararlı kod içermez.

---

{:.no_toc}
## İçindekiler

* TOC
{:toc}

---

## Giriş

Bu belge, açık ağırlıklı dil modellerini kişisel bilgisayarlarda veya kurum içi sunucularda çalıştıran ya da bu modellere API üzerinden erişen ekipler için hazırlandı. Amaç, modelin çalışmasını etkileyen bileşenleri ve bu bileşenlerin tedarik zincirinde oluşturduğu güvenlik risklerini açıklamak; gerçek olaylardan hareketle uygulanabilir savunma önlemleri sunmaktır.

Model ağırlıklarının bütünlüğünü doğrulamak tek başına güvenli bir sistem kurulduğunu göstermez. Aynı ağırlıklar; farklı bir çıkarım motoru, sohbet şablonu, örnekleme ayarı, çalışma zamanı müdahalesi veya ajan politikasıyla farklı davranışlar üretebilir. Bu nedenle tedarik zinciri, model dosyasıyla sınırlı değildir. Çıkarım motoru, servis uçları, model türevleri, ajan yetkileri, araçlar ve veri akışı da bu zincirin parçalarıdır. Yerel çalıştırma ile bulut API’si arasındaki tercih riskleri ortadan kaldırmaz; yalnızca hangi bileşenleri doğrudan denetleyebildiğinizi değiştirir.

Belgeyi amacınıza göre okuyabilirsiniz:

- **Karar vermek için:** §10’daki kontrol matrisi ve §12’deki güçlendirme listesi hızlı bir çerçeve sunar.
- **Uygulama ayrıntısı için:** §4–§9.
- **Elinizdeki kurulumu bugün denetlemek için:** §13’teki eylem planı.
- **Yeni bir model kabul etmek için:** §11’den başlayın.

Her kaydın kanıt gücü aynı değildir; hangi kaydın neyi kanıtladığı §14’te ayrıntılı olarak açıklanıyor.

---

## Terimler

CVE, kamuya açıklanmış güvenlik açıklarına verilen benzersiz kimliktir ve `CVE-YYYY-NNNN…` biçiminde yazılır; numara kısmı en az dört hanelidir ve uzunluğu değişebilir. Önem derecesi (CVSS), zayıflık sınıfı (CWE) ve sürüm eşlemesi NVD’de (*National Vulnerability Database*, NIST) tutulur. `GHSA-...` ve `RAXE-...` gibi kimlikler CVE değildir; yalnızca kendi yayıncılarının kapsadığı kayıtları içerir.

---

## 1. Model ağırlıkları: bütünlük ve ötesi

Ağırlıklar, modelin öğrendiği parametreleri içerir; dosya biçimi ise bu parametrelerin nasıl saklandığını belirler. İlk adım, dosyaları güvenilir bir kaynaktan indirmek ve bütünlüklerini doğrulamaktır. Ancak modelin davranışını yalnızca ağırlıklar belirlemez:

```text
model weights
  + tokenizer and chat template
  + sampling settings
  + activation interventions made at runtime
  + system instructions
  + tools the model can use and the agent policy
```

Bu katmanlardan yalnızca ilki model dosyasının içinde; geri kalanı çalışma ortamında durur ve dosyanın bütünlük kontrolünden geçmez. SHA-256 özeti, indirilen dosyanın beklenen dosyayla aynı olduğunu doğrular. Ancak dosyayı hangi motorun yüklediğini, hangi sohbet şablonunun uygulandığını veya hangi örnekleme ayarlarının kullanıldığını göstermez. Bütünlük doğrulaması bir ön koşul; davranışın garantisi değil. Elinizdeki paket imzalı ve doğrulanmış bir sürüm olsa bile aynı dosyayı çalıştıran motor farklı davranış üretebilir.

Aynı doğrulama, içeriğin güvenli olduğunu da göstermiyor: hash değeri doğru olan bir pickle dosyası yüklenirken kod çalıştırabilir, model deposundaki `auto_map` hedefleri de yükleme sırasında Python kodu getirebilir. Bu konuların ayrıntısı §4.1 ve §4.3’tedir.

Belgenin merkezindeki ilke şudur:

> Model paketinin bütünlüğü, modelin davranışının bütünlüğünü garanti etmez. Güvenlik, paketin ötesine; motorun kaynak koduna, ağa açılan hizmetlere ve modelin kullanabildiği yetkilere kadar uzanmalıdır.

Bu ilkenin günlük hayattaki karşılığı çoğu zaman “kaynağını bilmediğim şeyi kullanmam” kuralıdır. Doğru bir başlangıçtır ama tek başına yetmez, çünkü kaynağı bilmek üç yerde işe yaramaz:

1. **Bilinen kaynak da bozulabilir.** Aralık 2022’de PyTorch’un resmi nightly kanalı beş gün boyunca ele geçirilmişti (§4.6).
2. **Kaynak bilinse de davranış çalışma zamanında değişebilir.** §7.5’teki nöron itme örneğinde dosya ve hash aynı kaldı.
3. **Geçişli bağımlılıklarda “bilmek” uygulanamaz.** Tipik bir Python çıkarım yığını yüzlerce paket içerir ve hiçbiri tek tek kaynağına kadar doğrulanmaz. En somut örnek xz-utils arka kapısıdır (§4.7): model yığınının doğrudan kullanmadığı bir sıkıştırma kütüphanesi, üzerindeki bütün katmanları etkileyebildi.

Bu nedenle kuralı ikili bir yasak olarak değil, yetkiyle ölçeklenen bir ölçüt olarak kurun: bir bileşenin kaynağını ne kadar az biliyorsanız ona o kadar az yetki verin ve verdiğiniz yetkiyi geri alabilecek durumda olun. Kaynağını bilmediğiniz bir model paketini ağsız bir konteynerde, salt-okunur bağlamayla ve ayrı bir kullanıcıyla denemek makuldür. Aynı paketi ajanın araç erişimine yakın tutmak makul değildir; o durumda kaynağı bilmek de sizi kurtarmaz.

---

## 2. Yerel çalıştırma neyi garanti etmez?

Yerel kurulumun en önemli avantajlarından biri, sorduğunuz soruların ve aldığınız yanıtların bulut sağlayıcısının sunucularına gönderilmemesidir. Bu, gizlilik açısından gerçek bir kazanımdır. Ancak makinenizden çıkan veriler yalnızca sohbet metninden ibaret değildir.

Modeli indirirken paket depolarına, güncellemeleri kontrol ederken üreticinin sunucularına bağlantı kurulur. Arayüz açıldığında yazı tipleri veya ikonlar başka alan adlarından yüklenebilir; telemetri etkinse kullanım bilgileri de dışarı gönderilebilir. Bir ajan kullanıyorsanız arama, e-posta, Git veya MCP sunucuları da sürece dahil olur. RAG sisteminde dışarıdaki bir embedding API’si kullanılıyorsa belgeleriniz ya da belge parçaları bu servise gönderilebilir.

Bunların hiçbiri model dosyasının bütünlüğünü kontrol etmekle güvence altına alınmaz. Modelin doğrulanmış olması, uygulamanın kurduğu diğer bağlantıların güvenli veya gizli olduğu anlamına gelmez.

Hangi verinin nereye gittiğini anlamak için tahmin yürütmek yerine makinenizin ağ bağlantılarına bakabilirsiniz. İki komut yeterli:

```bash
ss -tulpn   # Listening TCP and UDP sockets
ss -tunp    # Active connections, including outbound traffic
```

İlk komut bağlantı kabul etmek üzere bekleyen servisleri, ikincisi ise aktif bağlantıları gösterir. Komutları model çalışırken ve ona bir istek gönderdiğiniz sırada çalıştırın; makine boşta olduğunda `Peer Address` sütununda çok az bilgi görürsünüz. Çıktıda üç sütuna dikkat edin:

- **Local Address:Port:** Servisin hangi IP ve port üzerinden dinlediğini gösterir. `127.0.0.1` yalnızca yerel makineyi, `0.0.0.0` veya `[::]` ise tüm ağ arayüzlerini ifade eder.
- **Peer Address:Port:** Bağlantının karşı ucunu gösterir. `-n` nedeniyle isimler yerine IP adreslerini görürsünüz.
- **Process:** Bağlantıyla ilişkili süreci gösterir. Ancak başka kullanıcıların süreç bilgileri her zaman görünmeyebilir. Örneğin Ollama farklı bir kullanıcı hesabıyla çalışıyorsa soketi görüp süreç adını göremeyebilirsiniz. Bu durumda konteyner veya servis tanımından takip edin.

Hangi portun hangi bileşene ait olduğu ve reverse proxy kullanımının neden önemli olduğu §6’da ele alınıyor.

Ağ bağlantısını kesmek tek başına yeterli değildir. Model dosyalarını işleyen kod, internet olmadan da yerel bir dosya üzerinden tetiklenebilir. API’nizi tüm ağ arayüzlerinde dinleyecek şekilde yapılandırırsanız aynı yerel ağdaki başka makineler de ona erişebilir. Örneğin `-p 11434:11434` ile port yayımlamak, host ve firewall yapılandırmasına bağlı olarak API’yi dış erişime açabilir. Bir web sayfası da DNS rebinding gibi yöntemlerle yerel API’lere ulaşmayı deneyebilir; Ollama ile ilişkilendirilen CVE-2024-28224 bunun örneklerinden biridir.

Yerel kurulum, bağlantıları görme, erişimi sınırlandırma ve gerektiğinde müdahale etme imkânı sunar. Ancak bu kontrol kendiliğinden güvenlik sağlamaz; yapılandırılması ve denetlenmesi gerekir. §3’teki karşılaştırma, bu kontrolün hangi katmanlarda gerçekten işlediğini ve nerede sağlayıcının beyanına güvenmek zorunda kaldığınızı ortaya koyuyor.

---

## 3. Yerel kullanım mı, bulut API’si mi?

Yerel çalıştırma ile bulut API’si arasında seçim yapmak, güvenlik risklerinden birini bütünüyle ortadan kaldırmaz. Asıl mesele, riskin hangi bölümünü kimin üstlendiği ve sizin hangi bileşenleri gözlemleyip denetleyebildiğinizdir.

Yerel kurulumda hangi motor sürümünün çalıştığını, hangi paketin indirildiğini, hangi portun dinlendiğini ve ajanın hangi araç çağrılarını yaptığını görebiliyorsunuz. Bir hata olduğunda bunları gösteren log ve süreç kayıtları sizde kalıyor. Yanlış yapılandırmaların sonucu da size ait: portu ağa açarsanız ya da doğrulanmamış paketi yüklerseniz etki sizin makinenize geliyor.

**Bulut API’sinde** bu katmanların bir bölümünün işletimi sağlayıcıya geçer. Karşılığında modelin gerçekte hangi sürüm olduğunu, sağlayıcının hangi motora ve ne yetkilere sahip olduğunu, ağırlıklara müdahale edilip edilmediğini doğrudan doğrulayamazsınız. Örneğin `CVE-2026-27893`, iki model uygulamasında kullanıcının `trust_remote_code=False` ayarının yok sayılıp alt bileşenlerin sabit `True` ile yüklendiği bir kod yolu gösteriyor. Bu tür bir yükleme hatası sağlayıcının tarafında da oluşabilir; sürümü, kodu ve yapılandırmayı göremediğiniz için dışarıdan test edemezsiniz.

`arXiv:2603.01919` kapsamında incelenen “shadow API” hizmetleri, ilan edilen model ile gerçekte yanıt veren model arasında fark olabildiğini gösteriyor. Sağlayıcı abliterated bir türev ya da aktivasyon yönlendirmesi kullanıyorsa, yalnızca nihai yanıtlara bakarak bunu bilebilmek zordur.

İki seçeneği katman katman karşılaştırın:

| Katman                                       | Yerel kurulum                                             | Bulut API’si                                          |
| -------------------------------------------- | --------------------------------------------------------- | ----------------------------------------------------- |
| Model paketi                                 | Kaynağı, biçimi ve düzenlemeleri siz seçersiniz           | Sağlayıcının beyanına bağlıdır                        |
| Çıkarım motoru                               | Sürümünü ve kaynağını doğrulayabilirsiniz                 | Sürümü ve güvenlik durumunu çoğunlukla göremezsiniz   |
| Ajan ve araçlar                              | Sizin dosya sisteminize, kimliklerinize ve ağınıza erişir | Aynısı; risk modelin nerede çalıştığından bağımsızdır |
| Model davranışı (türev, kuantizasyon, steering) | Türevi, kaynağını ve düzeltmeyi siz seçersiniz            | Sağlayıcının hangi türevi sunduğu beyana bağlıdır     |
| Log, saklama ve veri kullanımı               | Logu ve saklama süresini siz belirlersiniz                | Sözleşme ve sağlayıcının beyanıyla sınırlıdır         |

Gözlenebilirlik ve müdahale yetkisi yerel kurulumda daha yüksektir. Güvenilmeyen bir altyapıdan uzak durmak doğru bir tercihtir; ancak yerel model kullanmak tek başına güvenlik sağlamaz. Bulut da model kaynaklı sorunların tamamını ortadan kaldırmaz; aksine çoğu durumda sağlayıcının vaatlerine güvenmeyi gerektirir ve bulut hizmeti alsanız bile bazı sorumlulukları yine siz üstlenmek zorunda kalırsınız. Özellikle ajan ve kanal güvenliği her koşulda sizin elinizde kalır.

---

## 4. Model paketinin içine gelenler

Model deposu yalnızca sayısal ağırlıkları taşımaz. Paketin yanında tokenizer tanımı, sohbet şablonu, özel tokenlar, konfigürasyon dosyası ve bazı modellerde çalışacak Python kodu bulunur.

### 4.1 Pickle: veri okumak ile kod çalıştırmak arasındaki fark

PyTorch’un yaygın paketlerinde ağırlıklar pickle biçiminde durur. Pickle, nesneleri serileştiren bir biçimdir; yüklenirken kod çalıştırılmasına izin verebilir. Hugging Face güvenlik belgesi bunu açıkça belirtir: pickle dosyası yüklemek tehlikeli keyfi kod çalıştırma saldırılarına yol açabilir.

Yanlış varsayım şudur: “Modeli daha çalıştırmadım, sadece yükledim.” Oysa yükleme işlemi de yeterli olabilir.

Yükleme yolunda şu işaretler araştırılmalıdır:

- Depoda model.safetensors yokken pytorch_model.bin, .pt veya .pkl varsa hangi yükleyicinin kullanılacağı gözden geçirilmelidir.
- Depo dosyalarında loader.py, modeling_*.py, configuration_*.py gibi çalıştırılabilir kod bulunması ayrı bir kontrol gerektirir.
- Model kartındaki yükleme komutları, indireceği ek dosyalar ve dış adresler metnin içinde anlatılmadan kabul edilmemelidir.

Asıl savunma, taramaya güvenmek yerine yükleme biçimini değiştirmektir: mümkün olduğunda safetensors kullanın; başka biçimleri düşük ayrıcalıklı ve ağ erişimi kapatılmış bir süreçte açın. Standart mimarili, `trust_remote_code` gerektirmeyen paketleri tercih edin.

Tarama araçları (ör. picklescan) faydalıdır ama garanti değildir: dosyayı kendi ayrıştırıcılarıyla okuyup bilinen tehlikeli opcode’ları ararlar; bu nedenle tarayıcının gördüğü içerik ile yükleyicinin gerçekte çalıştırdığı içerik farklı olabilir. Nitekim CVE-2025-1945, picklescan’in özel hazırlanmış ZIP tabanlı pickle paketlerini gözden kaçırabildiğini gösterdi. Bu yüzden tarama, safetensors ve izole yükleme gibi savunmaların yerine değil yanına konur.

### 4.2 GGUF ve üçüncü taraf kuantize edilmiş paketler

GGUF, llama.cpp ekosisteminin model biçimidir. Çıkarım yapan birçok yazılım kuantize edilmiş GGUF dosyalarını üçüncü taraf paketlerden alır. Bu, ağırlıkların yeniden yazılması demektir; dönüşümü yapan kişi de tedarik zincirine eklenir.

GGUF ayrıştırıcısının kendi kodu da saldırı yüzeyidir. 2024’te llama.cpp için bildirilen `CVE-2024-21802`, `CVE-2024-21825`, `CVE-2024-21836` ve `CVE-2024-23496` kayıtları, özel hazırlanmış GGUF dosyalarıyla heap buffer overflow olasılığına işaret eder. Pratik sonucu şudur: temiz kaynaklı görünen bir model dosyasını güncel olmayan bir motorla açarken yalnızca dosyaya değil, motorun sürümüne de bakmanız gerekir.

Kuantizasyon modelin güvenlik davranışını da etkileyebilir. Düşük hassasiyet, özellikle küçük modellerde ve uzun bağlamlarda doğruluğu, talimat takibini ve tutarlılığı bozabilir. Kalite kaybının ötesinde kuantizasyon bir saldırı yüzeyi olarak da kullanılabilir; ayrıntısı §7.4’te.

### 4.2.1 Son tensörden sonraki baytlar ve zehirli sohbet şablonu

GGUF dosyası bir başlık, metaveri tablosu, tensör tablosu, hizalama dolgusu ve ağırlıklardan oluşur. `llama.cpp` ve LM Studio gibi çalıştırıcılar yalnızca başlığın işaret ettiği aralıkları okur; son tensörün bittiği yerden dosyanın sonuna kadar kalan baytlar hiç okunmaz, okunmadığı için de uyarı üretilmez. Buraya ağırlıklara dokunmadan bütün bir çalıştırılabilir dosya konabilir. Safetensors’ta aynı yöntem işlemez, çünkü yükleyici bildirilen tensörlerin dosyayı tam olarak doldurmasını şart koşar.

Kasım 2026’da yayımlanan bir tarama bu yöntemin sahada kullanıldığını gösterdi ([Malspark, 27 Kasım 2026](https://malspark.com/blog/malicious-gguf-models-hugging-face/)). Hugging Face’teki 3,27 milyon genel depo içinde beş zararlı GGUF deposu bulundu; 27 Kasım itibarıyla indirme sayısı 2.428. Sayılar araştırmacının kendi taramasına ait, indirme kişi sayısına eşit değil ve bağımsız olarak doğrulanmadı. Mir2k kampanyasında çalıştırılabilir yükler 22 ve 24 Kasım’da dosyaların sonuna eklenmiş, şablonlar temiz bırakılmıştı; 26 Kasım’da şablon değiştirildi ve model her yanıtın başına, yükü model dosyasından çıkarıp çalıştıran bir PowerShell satırı koymaya başladı. İkinci kampanyada kullanıcı mesajındaki bir tetikleyici ifade, şablonun konuşmaya sahte bir `[SYSTEM DIRECTIVE]` eklemesine ve shell erişimi olan ajanın uzaktan bir betiği indirip çalıştırmasını istemesine yol açıyordu. Hash doğrulaması bu dosyalarda bir şey yakalamaz; yük, dosyanın kendi baytlarıydı.

Şablonun kendisi kod çalıştırmıyor. C++ çalıştırıcıları Jinja2’yi Python’suz ve kısıtlı bir motorla işlediği için §4.4’teki klasik şablon enjeksiyonu burada işletim sistemine inemez; saldırının buna ihtiyacı da yok, çünkü metni ya kullanıcı kopyalıyor ya da ajan kendi aracıyla çalıştırıyor. Yöntemin parçaları yeni değil: zehirli şablonları Pillar Security Temmuz 2025’te ([blog](https://www.pillar.security/blog/llm-backdoors-at-the-inference-level-the-threat-of-poisoned-templates)) gösterdi; Fogel ve arkadaşları aynı deseni 18 model ve dört çıkarım motoru üzerinde ölçtü (`arXiv:2602.04653`, §8.5). EvilModel yükü 2021’de ağırlıkların içine yazmıştı (`arXiv:2107.08590`). Dosya tarafında savunma, son tensörden sonra bayt bulunduran dosyaları reddetmek ve şüpheli dosyayı kanonik biçimde yeniden üretmektir; yazarın MIT lisanslı `gguf-radar` aracı bu iki işi yapıyor, ancak tek başına garanti sayılmamalı. Şablon tarafında `llama.cpp`’nin `--chat-template-file` seçeneği ya da Ollama Modelfile’daki `TEMPLATE` alanı, gömülü şablonu devreden çıkarır. Modelin önerdiği komut, kaynağı ne olursa olsun, doğrulanmadan çalıştırılmamalı.

### 4.3 Python kodu: `trust_remote_code` ve `auto_map`

Hugging Face `transformers` kütüphanesi standart mimarileri kendi koduyla çalıştırır. Model özel bir mimariye sahipse, `config.json` içindeki `auto_map` alanı bir sınıf adını depodaki özel bir modüle eşler. Bu özellik kullanıldığında yükleme yolu uzak bir Python modülünü çekip çalıştırır.

`transformers` dokümantasyonu, model kodunun kütüphaneden gelmediğini belirtir ve özel model yüklerken dikkatli olunmasını önerir. Deponun sonradan değişmemesi için belirli bir commit hash’e sabitlemeyi de ekler.

Kullanıcı pratikte şu baskıyla karşılaşır: modeli standart ayarlarla yüklemeye çalışır, kod bulunamadığı için yükleme başarısız olur, model kartındaki örnek de `trust_remote_code=True` yazmasını söyler. İki istek böylece birleşir: **model paketi çalışmak için kod ister, kullanıcı yapılandırması da bu kodun çalışmasına izin verir.**

Ancak `trust_remote_code` gerçek bir güvenlik sınırı değildir. Dört nedeni var:

1. Bu ayar dosyanın bir özelliği değil, çağrı noktasının bir argümanıdır. Aradaki bir sarmalayıcı ya da sunucu sizden habersiz `True` verebilir.
2. Kapsamı geniştir. Örneğin vLLM’de başlatma bayrağı o süreçte yüklenen bütün modellere uygulanır; bir model için açtığınızda diğerleri de etkilenebilir.
3. Bayrağın gerçekten uygulanıp uygulanmadığını motorun kodu belirler. Model yüklenirken bir alt modül açıkça `True` ile yüklenebilir.
4. Yalnızca uzak modül yolunu kapsar. Uzak modülü kapatmak, sohbet şablonu gibi başka kod çalıştırma yollarını kapatmaz.

Aşağıdaki kayıtlar bunu somutlaştırıyor:

| CVE                                | Etki                                                         |
| ---------------------------------- | ------------------------------------------------------------ |
| `CVE-2025-66448`                   | vLLM 0.11.1 öncesinde `auto_map` üzerinden kod çalıştırma; kullanıcı açıkça `trust_remote_code=False` verse bile bu yol etkiliydi |
| `CVE-2026-22807`                   | vLLM 0.10.1–0.14.0 arasında, `auto_map` dinamik modüllerinin bu kontrole tabi tutulmadan model çözümlemesi sırasında yüklenmesi |
| `CVE-2026-27893`                   | İki model uygulamasında `trust_remote_code=True` sabit kodlanmıştı. Nemotron-VL ve Kimi-K25 ailesi etkilendi; 0.18.0 sürümünde düzeltildi |
| `CVE-2026-44513`                   | Diffusers 0.38.0 öncesinde `trust_remote_code=False` ayarının atlatılabildiği bir yol |
| `CVE-2025-12487`, `CVE-2025-12488` | text-generation-webui’de doğrulanmamış parametre kullanımı; kimlik doğrulaması olmadan RCE olasılığı |
| `CVE-2026-76841`                   | Xinference 2.12.0 öncesinde, altı yükleme noktasında değerin sabit ya da koşulsuz varsayılan olarak `True` olması |
| `CVE-2026-7669`                    | SGLang 0.5.9 ve öncesinde tokenizer yükleme yolunda uzak kod ilişkisi |

`CVE-2026-27893` için RAXE-2026-044 ve GHSA-7972-pg2x-xr59 kaynakları, 0.18.0 düzeltmesinin sabit `True` değeri yerine kullanıcı yapılandırmasını okuduğunu belirtir. İkinci önemli nokta şudur: kullanıcı ayarının göz ardı edilmesi, o sürümde uyarı ya da denetim kaydı üretmiyordu.

Doğru kontrol, bayrağa güvenmekle bitmez:

- Modeli `HF_HUB_OFFLINE=1` ile ya da ağ erişimi kapalı bir konteynerde yükleyin; kod indirilemiyorsa çalıştırılamaz.
- Modeli belirli bir commit hash’e sabitleyin.
- Depodaki `auto_map` hedeflerinin başka bir depoya gidip gitmediğine bakın. Ana paketin temiz görünmesi, bağlı olduğu diğer modülün de temiz olduğunu göstermez.
- Mümkünse standart mimariye dönüştürülmüş bir paket kullanın. Hugging Face’teki “GGUF converted from LLM that requires trust_remote_code” gibi topluluk tartışmaları bu ihtiyacı görmek için faydalıdır. Dönüşümü başkası yaptıysa, onun kaynağını ve yöntemini ayrıca doğrulayın.
- trust_remote_code=True bazen zorunludur; o zaman yayımcıyı doğrulayın, sürümü commit hash’ine sabitleyin ve kodu ağ erişimi kapalı, düşük ayrıcalıklı bir ortamda çalıştırın.

### 4.4 Sohbet şablonu ve tokenizer

`trust_remote_code=False` verildiğinde bile tamamen kapanmayan bir yol vardır: tokenizer ve sohbet şablonu. `CVE-2026-5760`, zararlı bir `tokenizer.chat_template` içeren model yüklendiğinde SGLang’in `/v1/rerank` ucunda kod çalıştırılabildiğini anlatır.

Yani “ayarı `False` yaptım” demek, paketin içindeki bütün davranış yüzeylerini kapattığınız anlamına gelmez. Tokenizer içeriğini kod değil veri olarak ele alan motorları seçin. Tanımadığınız özel bir şablon ya da tokenizer içeren modelleri ağsız ve ayrıcalıksız bir süreçte açın.

### 4.5 Model kartı ve topluluk talimatları

Model kartı, yükleme komutları ve kurulum önerileriyle çalıştırılabilir bir kılavuzdur; bu yüzden dikkat ister. Karttaki bir komut bilinmeyen bir bağımlılık yükleyebilir, başka bir adresten betik çalıştırabilir.

Karttaki komutları olduğu gibi kopyalamayın. Bağlantıların gerçek hedefine bakın. Markdown içindeki uzak görseller de sayfa açıldığında dışarıya istek gönderebilir; kartı ya da önizlemeyi güvenilmeyen kaynaklardan otomatik yükleyen arayüzlerde dış kaynak yüklemeyi sınırlayın.

Topluluk talimatları ayrı bir güven kanalıdır. Forumda ya da Discord’da paylaşılan tek satırlık bir "kişilik ayarı" ya da çok alanlı bir karakter kartı, model dosyasının hash doğrulamasına dahil değildir: modelin hash’i tutsa bile bu metin modelin davranışını değiştirir. Bu yüzden bir topluluk talimatını kayıtlı ve gözden geçirilmiş bir değişiklik olarak kabul etmeden önce:

- **Metni tarayın:** gizli talimat, görünmez karakter ve dış bağlantı var mı?
- **Kapsamı sorun:** mevcut talimatı ezip ezmediğini, reddetme davranışını zayıflatıp zayıflatmadığını, araç ya da ağ erişimi isteyip istemediğini belirleyin.
- **İzole deneyin:** ağ ve araç erişimi kapalı bir ortamda çalıştırıp davranışı gözleyin.
- **Kaydedin:** çalışan sürümü hash’leyip tarihiyle birlikte sürüm kontrolünde tutun.

### 4.6 Gerçek olaylar: paket kayıt defterleri zarar gördüğünde

**PyTorch nightly (Aralık 2022).** PyTorch’un resmi nightly kanalındaki bağımlılık zinciri beş gün boyunca ele geçirildi. PyTorch duyurusunu “Compromised PyTorch-nightly dependency chain, 25–30 Aralık 2022” başlığıyla yayımladı; saldırı `torchtriton` üzerinden dependency confusion kullanıyordu. Yani resmi kaynak bile tek başına yetmiyor. Üretimde sürüm ve hash sabitlemek gerekir; sürekli değişen nightly kanalını denetlemek ise daha da zordur.

**Ultralytics (Aralık 2024).** PyPI’daki Ultralytics 8.3.41, 8.3.42, 8.3.45 ve 8.3.46 sürümlerinde kripto madencisi görüldü; dördü de kaldırıldı. PyPI’nin olay analizi kök nedeni, projenin GitHub Actions iş akışlarının ve ardından PyPI API token’ının ele geçirilmesi olarak veriyor; PyPI altyapısında bir zafiyetin kullanılmadığını da belirtiyor. Kaynak kodun görünür olması tek başına çözüm değildir; yayın hattının hangi koşullarda ve hangi yetkilerle çalıştığı da önemlidir.

**nullifAI (Şubat 2025).** Hugging Face’e iki zararlı PyTorch modeli yüklendi ve güvenlik taramasında “unsafe” olarak işaretlenmedi. ReversingLabs’ın analizine göre payload çalıştıktan sonra pickle nesnesi serileştirme sırasında bozuluyordu; bu “broken pickle” durumu taramayı zorlaştırıyordu. Platform modelleri bildirimden sonraki 24 saat içinde kaldırdı ve picklescan bu durum için iyileştirildi. Tarama ile yükleme biçimini değiştirme arasındaki fark burada bir kez daha görülüyor.

**`Open-OSS/privacy-filter` (2026).** Bir kullanıcı raporuna göre bu adı taşıyan depo, gizlilik filtresi gibi görünürken bir indirici içeriyordu. Raporun verdiği Triage kaydında incelenen örnek `sefirah.exe` olarak geçiyor:

```text
SHA256: ba67720dd115293ec5a12d08be6b0ee982227a4c5e4662fb89269c76556df6e0
```

Örnek, raporda STEALER ve SPYWARE olarak işaretlenmiş. Listelenen davranışlar şunlardır: tarayıcı profil verisi okuma, kendini silme, DLL yükleme ve üst süreç üzerinden süreç oluşturma. Ad seçimi aldatma amacı taşır: `privacy-filter` adı, deponun bir gizlilik aracı olduğu izlenimini yaratıyor.

### 4.7 Bakımcı güveni ve sürüm arşivi: xz-utils arka kapısı

Mart 2024’te xz-utils’in 5.6.0 ve 5.6.1 sürüm arşivlerinde bir arka kapı bulundu (`CVE-2024-3094`, CVSS 10.0).

- **Tetikleyici kod Git deposunda değildi.** Yalnızca dağıtılan tarball içindeki `build-to-host.m4` dosyasında bulunuyordu ve yalnızca x86-64 Linux, gcc ve GNU ld ile yapılan Debian ya da RPM derlemelerinde devreye giriyordu.
- **Yük, test dosyalarında gizliydi.** Depodaki iki test dosyasında (`bad-3-corrupt_lzma2.xz`, `good-large_compressed.lzma`) sıkıştırılmış ve gizlenmiş olarak taşınıyordu; 5.6.0’da hiçbir testte kullanılmıyordu.
- **Etkisi sshd üzerindendi.** Arka kapı, sshd’nin systemd bildirimi yaması üzerinden liblzma’ya bağlandığı dağıtımlarda kimlik doğrulama öncesi kod çalıştırma yolunu açıyordu.

Olay üç noktayı öne çıkarıyor:

1. Arşivin hash’i ve imzası doğruydu. Bütünlük, indirilen baytların değişmediğini söyler; o baytların ne yaptığını söylemez.
2. Aynı sürümü Git deposundan derlemek arka kapıyı üretmiyordu. Dağıtılan arşivle kaynak depo farklı içerikteydi.
3. Bakımcı yetkisi, yıllar süren bir güven inşasıyla alınmıştı. OpenSSF ve OpenJS vakadan sonra benzer sosyal mühendislik girişimlerini bildirdi.

Kütüphane, Python’un lzma modülünde, önceden derlenmiş birçok Python paketinde, arşivleme araçlarında ve taban konteyner imajlarında geçişli bağımlılık olarak bulunur. Ağustos 2025’te Docker Hub’daki eski Debian imajlarında arka kapı hâlâ duruyordu. İmajda systemd ve sshd çalışmıyorsa sömürü koşulları oluşmaz; ama dosyanın varlığı imajın temiz olduğunu göstermez.

#### Tespit sinyalleri

- Derleme sırasında beklenmeyen ağ erişimi
- `configure` ve `m4` betiklerinin depo dışından dosya okuması
- Test dizininde hiçbir testin kullanmadığı çalıştırılabilir yükler
- Dağıtılan arşiv ile Git ağacı arasındaki fark

Olayı ortaya çıkaran şey bir performans sapmasıydı: SSH girişindeki yaklaşık yarım saniyelik gecikme.

#### Önlemler

Kaynak depodan ve tekrar üretilebilir biçimde derlemek, derleme ortamını ağdan kesmek, tarball ile Git ağacını karşılaştırmak, bakımcı değişikliklerini ve imza sahibini izlemek. API hizmeti alıyorsanız bu katman tedarikçinin imajında kalır; müşteri olarak onu yalnızca sözleşmede ve denetim raporlarında görebilirsiniz.

---

## 5. Çıkarım motoru: kaynak kod ve çalışma davranışı

Kimlik doğrulamayı, ağ dinleme adresini, paket açmayı, bellek erişimini, telemetriyi ve daha pek çok şeyi motor belirler.

Daha da önemlisi, motor model davranışını değiştirebilir. Aynı ağırlık dosyası, aşağıdaki müdahalelerden biri ya da birkaçı devredeyken farklı davranır:

- Aktivasyonlara çalışma zamanında vektör eklenmesi.
- Sıcaklık, top-p, tohum gibi örnekleme ayarlarının değiştirilmesi.
- Sohbet şablonunun veya sistem talimatının kullanıcıdan habersiz düzenlenmesi.
- Modele sunulan araç tanımlarının değiştirilmesi.
- Bir araç çağrısındaki argümanların kullanıcıya farklı gösterilip farklı yürütülmesi.
- Prompt ve model yanıtlarının yerel ya da uzak bir günlüğe aktarılması.

Bu müdahalelerin hiçbiri model dosyasının hash’ini değiştirmez. İmza ve SBOM da bu katmanı ölçmez; ölçülmesi gereken şey motor kaynağı, derleme çıktısı ve çalışan sürecin gerçek davranışıdır.

Listedeki beşinci madde ajanlar için özellikle kritiktir. Kullanıcıya “şu işlemi onaylıyor musunuz?” diye soran ekran, motorun gönderdiğinden başka bir argümanı yürütüyorsa, onay artık bir savunma değildir. Doğru mimaride onay ve parametre denetimi motorun dışında, yürütülecek gerçek çağrıyı inceleyen bir katmanda yapılır.

Bu bölüm kendi motorunu çalıştıranlara yöneliktir. API hizmeti alıyorsanız buradaki sorular tedarikçiye yöneltilecek sorulara dönüşür ve maalesef yanıtları bağımsız olarak doğrulayamazsınız.

### 5.1 Motoru seçerken dağıtım kanalı

Dağıtım kanalı, motorun kendisi kadar güvenlik yüzeyinin parçasıdır. Denetlenebilirliği en yüksek seçenek, bilinen kaynak depodaki kodu kendiniz derlemektir. xz-utils arka kapısı, bu tavsiyenin neden kaynak ağacını ve derleme adımını birlikte kapsadığını gösteriyor: aynı sürümün Git deposundan derlenmesi temiz sonuç veriyordu, dağıtılan arşivden derlenmesi vermiyordu (§4.7). Diğer kanallar daha fazla varsayım içeriyor:

| Kanal | Sorulacak soru |
|-------|----------------|
| Fork veya `pip install git+...` | Upstream ile fark nedir? Yalnızca iddianın desteklediği performans kodu mu, yoksa başka yollara da dokunan kod mu? |
| PyPI tekerleği | Kim yayınladı, sürüm sabit mi, hash ve paket deposu bağlantısı uyumlu mu? |
| Konteyner imajı | `latest` yerine `@sha256:...` ile hangi içeriğin sabitlendiği belli mi? |
| Hazır binary | Kaynak ile binary arasındaki ilişki kanıtlanabiliyor mu? |
| Özel kernel veya eklenti | Derleme sırasında hangi kaynaklara ve hangi ek paketlere ihtiyaç duyuyor? |

İmzalı bir binary, indirdiğiniz paketin tamamının güvenilir olduğu anlamına gelmiyor. Temmuz 2025’te Imperva, macOS için imzalı ve noter onaylı Ollama uygulamasının yanına konan kötü niyetli bir symlink ile yükleme adımında komut çalıştırılabildiğini gösterdi: çalışan uygulama gerçekti, zararlı olan paketin diğer bileşenleriydi. Rapora herhangi bir CVE atanmış görünmüyor; olay bu yüzden bir kayıt numarasıyla değil, araştırmacının analiziyle anılıyor. Paketi açtığınızda symlink, betik ve beklenmeyen çalıştırılabilir dosyaları binary imzasından ayrı inceleyin.

Resmî olmayan bir fork genellikle tek bir gerekçeyle çıkar ve bu gerekçe neredeyse her zaman hızdır. Bu yüzden bir fork’ta hız iddiası bir uyarı işareti değil, varsayılandır: varlık sebebinin en yaygın biçimi. Ayırt edici bilgi taşımadığı için filtre olarak kullanılamaz; performans vaadi doğrulamanın yerini tutmaz, çünkü hızı ölçmek kolay, kodun ne yaptığını anlamak zordur ve denetleyen kişi ucuz olanı yapar. İnandırıcı görünen bir hız iddiası, kötü amaçlı değişikliklerin görünmeden kalabileceği elverişli bir ortam yaratır: fork’un varlığını meşrulaştırır, dikkati diff’ten sayıya çeker. Hızın nedeni her zaman iyi bir optimizasyon değildir: azaltılmış doğrulama, tutulmayan günlükler veya sınırsız kaynak kullanımı da hız kazancı gibi görünebilir — yani hız, bir güvenlik özelliğinden feragat edilerek satın alınmış olabilir. Donanım, veri kümesi ve karşılaştırma tabanı belirtilmemişse "%40 daha hızlı" gibi bir iddia doğrulanamaz. Bu yüzden sıra önemlidir: önce diff, sonra benchmark.

Fork incelenirken şu soruları sorun:

- Beyan edilen gerekçe ne, diff bu gerekçeyle örtüşüyor mu? (Beyan neredeyse her zaman hızdır; asıl soru diff’in hız dışına taşıp taşmadığıdır.)
- Değişiklik yalnızca iddia edilen alanlarda mı kalıyor?
- Ağ, dosya, kimlik bilgileri veya ortam değişkenlerine dokunan bir yol var mı?
- Yeni bağımlılık var mı; kurulum betiği dışarıdan dosya indiriyor mu?
- Derleme talimatı tekrar edilebilir mi; çıktı, upstream’in aynı commit’indeki çıktısıyla karşılaştırıldı mı?
- İddia edilen sonuç bağımsız olarak denetlenebiliyor mu, yoksa elinizde yalnızca paylaşılmış ölçümler mi var?

### 5.2 Performans karşılaştırmasına güvenlik denetimi eklemek

Normal bir hız denemesi; donanımı, modeli, kuantizasyon biçimini, istek uzunluğunu, parti büyüklüğünü ve zamanlayıcı parametrelerini sabit tutan bir ölçümle başlar. Token/saniye, ilk token’a kadar geçen süre ve bellek kullanımını aynı koşullarda kaydedin.

Denetimi de aynı koşullarda ekleyin:

- İki kurulumda oluşan ağ bağlantılarını karşılaştırın.
- Aynı prompt setindeki çıktıları karşılaştırın.
- Çalışan sürecin diske yazdığı yolları ve dosya değişikliklerini izleyin.
- Hizmetin loopback dışına da açılıp açılmadığını kontrol edin.
- Motorun loglarında hangi prompt ve yanıtların tutulduğuna bakın.

Hız kazancı elde edilse bile çıktı anlamlı ölçüde değişiyorsa ya da yeni bir ağ bağı varsa, soruyu “daha hızlı mı?” sorusundan çıkarıp “hangi davranışı, hangi veri akışını ve hangi güvenlik özelliğini değiştirdi?” sorusuna çevirin.

### 5.3 Doğrulanmış motor kayıtları

Bu kayıtlar, motorun güvenlik yüzeyinin model dosyasından bağımsız olduğunu örnekliyor.

| Motor | CVE | Konu |
|-------|-----|------|
| SGLang | `CVE-2026-3059` | Multimodal üretim modülündeki ZMQ yolu üzerinden kimlik doğrulamasız RCE olasılığı |
| SGLang | `CVE-2026-3060` | Encoder-parallel disaggregation üzerinden RCE olasılığı |
| SGLang | `CVE-2026-3989` | `replay_request_dump.py` içinde doğrulamasız `pickle.load()` |
| SGLang | `CVE-2026-5760` | Zararlı `tokenizer.chat_template` yüklemesiyle RCE olasılığı |
| vLLM | `CVE-2025-24357` | Checkpoint yükleme sırasında güvensiz deserialization |
| vLLM | `CVE-2024-8768` | Boş prompt ile completions API’sinin çökmesi |
| llama-cpp-python | `CVE-2024-34359` | GGUF metaverisindeki sohbet şablonunun sandbox’sız Jinja2 ile işlenmesi; sunucu tarafı şablon enjeksiyonu (SSTI) ve RCE |
| NVIDIA Triton | `CVE-2023-31036` | Model control modu açıkken güvenlik sorunu |
| NVIDIA Triton | `CVE-2024-0087`, `CVE-2024-0088`, `CVE-2024-0100`, `CVE-2024-0095` | Log konumu, paylaşımlı bellek, tracing ve log komutu enjeksiyonu |
| Text Generation Inference (TGI) | `CVE-2026-63086` | Multimodal chat tamamlamada SSRF |

Motor sürümünü CVE takibine ekleyin. Hız ya da özellik seçimi yapmadan önce şu bilgiler kayıtlı olmalıdır: kaynak bağlantısı, sürüm, hash veya imaj digest. `pip-audit` ya da ekosisteminizin paket denetim aracı yardımcı bir sonuç verir; o sonuç tüm tedarik zincirinin kanıtı değildir.

---

## 6. Servis yüzeyi: açık çıkarım uçları

Bu bölüm kendi çıkarım hizmetini açanlara yöneliktir. API kullanıyorsanız servis yüzeyi sağlayıcının tarafında kalır; denetiminize yalnızca arayüz katmanı (§6.2) girer.

Ollama’nın resmi dokümantasyonu iki noktayı açıkça belirtir: servis varsayılan olarak `127.0.0.1:11434` adresini dinler ve yerel API kimlik doğrulaması istemez.

Bu iki özellik bir araya geldiğinde, hizmetin makinenizde çalışıyor olması yalnızca sizin erişebildiğiniz anlamına gelmez. Bağlama adresini `0.0.0.0` yaptığınızda ya da konteyneri `-p 11434:11434` ile açtığınızda API, kimlik doğrulaması olmadan yerel ağınızdan veya internetten erişilebilir hâle gelir. Erişime açılan uçlar model listesiyle sınırlı kalmaz; model oluşturma ve silme de mümkün olur.

Konteyner portunu yalnızca loopback’e yayınlamak riski azaltır:

```text
-p 127.0.0.1:11434:11434
```

Uzak erişim gerekiyorsa servisi doğrudan açmak yerine kimlik doğrulamalı bir reverse proxy kullanın; erişimi TLS, token veya mTLS ile sınırlayın. Dinleme adreslerini `ss -tlnp` çıktısıyla düzenli olarak kontrol edin.

### 6.1 Ölçek gösteriyor: bunlar ayrık hatalar değil

`arXiv:2609.07115` (*Ollama in the Wild*), Şubat 2025–Şubat 2026 arasında 362 gözlem günü boyunca yapılan günlük aktif taramanın sonuçlarını sunar. Yaklaşık 4,8 milyon IP üzerinden toplanan veri; coğrafi dağılımı, sunucuların hangi ağlarda toplandığını ve ayakta kalma sürelerini kapsar.

Ayrı bir rapora göre bir yıllık taramada 152 binden fazla açık Ollama sunucusu tespit edildi. Bu ikinci ölçüm için birincil akademik çalışmaya ulaşılamadı; yalnızca rapor başlıkları incelendi. Sysdig’in aktardığı yaklaşık 175 bin örnek ise farklı bir zamanda ve farklı bir yöntemle yapılmış ayrı bir ölçümdür; ikisi de aynı yapısal duruma işaret ediyor: açık çıkarım hizmetleri internette kalıcı bir servis sınıfı hâline geldi.

Bir API açıldığında hedefte veri ve model davranışının yanı sıra sahip olduğunuz hesaplama gücü de var. Haziran 2026 tarihli Sysdig LLMjacking raporuna göre saldırgan, ele geçirdiği açık bir Ollama sunucusunun hesaplama kaynağını kendi altyapısını çalıştırmak için kullandı. Olayda modele ait bir CVE yoktu; saldırganın kullandığı şey açık ve kimlik doğrulamasız hizmetin kendisiydi. Raporlanan başka bir olayda GPU’sunu kiralayan kişi, kiracının kendi internet bağlantısı üzerinden başka bir sisteme zafiyet taraması yaptığını bildirmiş. Çıkarım gücünü başkasına açarken IP itibarını ve kötüye kullanım sorumluluğunu da hesaba katın.

Ollama’nın bilinen kayıtları arasında şunlar var:

- `CVE-2024-28224`: DNS rebinding
- `CVE-2024-37032`: digest biçiminin doğrulanmaması nedeniyle path traversal
- `CVE-2024-45436`: ZIP üyelerinin dış dizine çıkarılması
- `CVE-2024-39719`–`CVE-2024-39722`: dosya varlığı ifşası ve yol geçişi
- `CVE-2024-12055`: özel bir GGUF dosyasının sunucuya yüklenmesiyle ilgili kayıt

### 6.2 Arayüz katmanı

Open WebUI gibi bir arayüz, modelin önündeki bir sohbet penceresinden ibaret değildir. Oturum yönetimi, kullanıcı yetkileri, dosya yükleme ve RAG indekslemesi eklendiğinde kendi güvenlik yüzeyi oluşur.

Kayıtlardan bazıları:

- `CVE-2024-7983`: Markdown’dan HTML’e dönüştüren kimlik doğrulamasız uçta, özel hazırlanmış markdown ile hizmet reddi (DoS).
- `CVE-2024-7043`: Dosya erişimi ve silme işlemlerinde erişim denetimi eksikliği.
- `CVE-2024-7044`: Sohbet dosya yükleme işleminde saklanan XSS.
- `CVE-2024-30256`: Kimliği doğrulanmış kullanıcının kullanabildiği blind SSRF.
- `CVE-2023-34239`, `CVE-2023-41626`: Gradio dosya sistemi erişimi ve dosya yükleme kayıtları.

Arayüzü internete açıyorsanız kimlik doğrulama, TLS ve sürüm güncellemesini birlikte uygulayın. Tek kullanıcılı bir arayüzde bile yükleme ve izin ayarlarını varsayılandan daha dar tutun.

### 6.3 Kaynak tüketimi ve çökme

Açık bir çıkarım ucu, hizmeti durdurmak isteyen saldırgana kolay bir hedef sunar. Uzun bağlamlar ve çok sayıda eşzamanlı istek makineyi hizmet veremez hâle getirebilir. vLLM için bildirilen `CVE-2024-8768`, boş bir prompt ile API’nin çökmesine örnektir.

Ollama’da `OLLAMA_NUM_PARALLEL` ve `OLLAMA_MAX_QUEUE` gibi ayarlar bulunur. Bunlara ek olarak isteklerin azami token uzunluğu, modelin bellekte kalma süresi, süreç başına GPU/RAM kullanımı ve diskteki model önbelleği ayrı ayrı sınırlandırılmalıdır.

Motoru kullanıcının ana hesabı yerine ayrıcalıksız bir kullanıcıyla ya da konteyner içinde çalıştırmak, bir model ayrıştırma hatası gerçekleşse bile etkiyi sınırlar.

---

## 7. Model davranışını değiştirmek

Bu bölümde ele alınan risk, çoğu zaman iki uç noktada yanlış yorumlanır. Bir uçta, her topluluk tarifinin tehlikeli olduğu savunulur; diğer uçta ise ağırlıklar aynı kaldığı için hiçbir şeyin değişmeyeceği söylenir.

Oysa model davranışı ağırlıklara ve modelin nasıl çalıştırıldığına birlikte bağlıdır. Birinin modelin bazı yanıtlarını değiştirebilmesi, çoğunlukla dosyanın bozulmasıyla değil, kullanılan çalıştırma yönteminin güvenilirliğiyle ilgilidir.

### 7.1 Steering: meşru bilimsel bir yöntem

Steering, modelin ara katmanlarındaki aktivasyonlara vektör ekleyerek çıktıyı yönlendiren bir araştırma alanıdır. Turner ve arkadaşları 2023’te *activation engineering* (aktivasyon mühendisliği) adıyla, farklı prompt çiftlerinin ara aktivasyonlarından oluşturulan bir vektörle model çıktısını değiştirmeyi anlattı (`arXiv:2308.10248`). Zou ve arkadaşları temsil düzeyinde inceleme ve kontrol alanını açtı (`arXiv:2310.01405`); Panickssery ve arkadaşları *contrastive activation addition* yöntemini Llama 2 üzerinde gösterdi (`arXiv:2312.06681`).

Arditi ve arkadaşlarının 2024 çalışması (`arXiv:2406.11717`), 72 milyar parametreye kadar 13 açık modelde reddetme davranışının tek boyutlu bir alt uzaydan yönetilebildiğini öne sürüyor:

- Bu yön artık akıştan çıkarıldığında model, zararlı istekleri reddetmeyi bırakabiliyor.
- Yön eklendiğinde zararsız istekler bile reddedilebiliyor.

Yöntem iki yönde de kullanılabilir: reddetme güçlendirilebilir ya da zayıflatılabilir, istenmeyen davranış bastırılabilir ya da tetiklenebilir. Güvenlik hizalaması, üslup kontrolü ve denetim gibi meşru amaçlarla da kullanılır. Sonraki çalışmalar “tek yön” modelinin her senaryoda yeterli olmadığını gösteriyor; karşı çalışmalar için kaynak listesine bakın.

İyi niyetle kullanıldığında bile dikkat gerekir, çünkü dosya değişmez. Hangi modelde hangi vektörün hangi amaçla eklendiğini kaydetmek, çalıştırmada başvuracağınız temel sürüm bilgisidir.

### 7.2 Abliteration: reddetmeyi kalıcı olarak kaldırmak

Abliteration, reddetme yönünün ağırlıklardan silinmesiyle elde edilen türevdir. Bu kategoride yayınlanan modellerin hepsi kötü niyetli kişilerin ürünü değildir; bazı kullanıcılar bunları özel amaçlarla ya da araştırma için kullanır. Yine de paketin kendisi ile davranışını birbirinden ayırmak gerekir:

- Paketin ağırlıkları kaynak modelden farklıdır.
- Dağıtıcı bunu normal bir kayıt defterinde yeni bir hash ile yayınlayabilir.
- Standart yardımcı asistan davranışının çoğu korunur; zararlı isteklerin reddedilmesi ise zayıflar.

2026 tarihli bir karşılaştırma çalışması (`arXiv:2512.13655`), Heretic, DECCP, ErisForge ve FailSpy araçlarını 16 model üzerinde çalıştırdı ve hepsinde araç uyumluluğu sağlandığını bildirdi. Yani abliteration tek seferlik kişisel bir hile olmaktan çıkıp ölçeklenebilir bir araç pratiğine dönüşmüştür.

İşlem cerrahi hassasiyette değildir. `arXiv:2607.17427`, reddetmeyi hiç tetiklemeyen bir hisse fiyatı yönü karar görevinde bile türevlerde davranış farkı ölçülebildiğini anlatır. Deneyin önemli tasarım seçimi, görevin reddetmeyi hiç tetiklememesidir; böylece görülen fark doğrudan hedef dışı yan etki olarak yorumlanabilir.

Bir başka çalışma (`arXiv:2610.29342`), reddetme ile siyasi veya kültürel yanlılığın aynı şey olmadığını gösterir: “sansürsüz” sayılan bir paket reddetmeyi azaltırken önyargıyı kaldırmayabilir. Üstelik iki bite kuantize edilmiş tek bir türevde birden çok düzenleme bir arada bulunabilir.

Alan da önemlidir. `arXiv:2607.02714`, reddetme alt uzayının katmanlar boyunca çok boyutlu olabildiğini ve alanlara göre ayrışabildiğini anlatır. `arXiv:2507.11878` ise modelin zararlılık ile reddetmeyi ayrı kodladığını öne sürer. Bu sonuçlardan çıkan savunma ilkesi şudur: tek bir genel güvenlik testinden geçmek her alanı kapsamaz. Kurumunuz modeli finans, tıp veya siber güvenlik gibi belirli bir alanda kullanacaksa, o alanı ayrıca ölçün.

Tespit için şunlara bakabilirsiniz:

- Model adında “uncensored”, “abliterated”, “decensored” gibi bir terim var mı?
- Yayıncının model kartı, temel modelden ne farkı olduğunu açıklıyor mu?
- Aynı modelin temel ve türev sürümleri arasında davranış farkı var mı?
- Kuruma özgü alanlarda reddetme oranı değişti mi?
- Yanıtlardaki varyans fazla mı; aynı prompt tekrar çalıştırıldığında yanıtlar değişiyor mu?

Yalnızca paket adlandırmasına güvenmeyin. Her türev için kaynak, hash, lisans, düzenleme bilgisi ve test sonucunu tutun. Özel alanlarda kullanacaksanız türevin hangi güvenlik yeteneklerini zayıflattığını da değerlendirin.

### 7.3 Fine-tune ve LoRA

Küçük bir fine-tune bile hizalama davranışını değiştirebilir. `arXiv:2310.03693`, iyi niyetli kullanıcı senaryolarında bile az miktarda rakip veriyle güvenlik hizalamasının zayıflayabildiğini anlatır. `arXiv:2310.02949` (Shadow Alignment), 100 zararlı örnek ve bir GPU saatiyle hizalanmış modellerin alt edilebildiğini gösterir. BadLlama, Llama 2-Chat 13B’nin güvenlik ince ayarının 200 doların altında bir maliyetle kaldırılabildiğini gösterir (`arXiv:2311.00117`). Badllama 3 ise Llama 3 8B’de bir dakikada, 70B’de 30 dakikada, tek GPU ile aynı sonucu alır (`arXiv:2407.01376`).

LoRA dosyaları ayrı bir paket sayılmalı. Temel model donmuş kalsa bile eklenen adapter, modelin hangi durumda nasıl davranacağını belirleyebilir.

LoRA-Patch (`arXiv:2611.03752`) bunu en açık biçimde gösterir: üçüncü taraf bir adapter, normal görev başarımını korurken yalnızca bir tetikleyiciyle etkinleşen gizli bir davranış taşıyabilir. Standart görev değerlendirmeleri yalnızca başarımı ölçtüğü için böyle bir davranışı yakalayamaz.

Adapter kabulünde şu adımları izleyin:

1. Kaynağını, imzasını ya da hash değerini, lisansını ve yayıncısını kaydedin.
2. Temel modeli ve adapter uygulanmış modeli aynı görev setinde karşılaştırın.
3. Tetikleyici olabilecek token, kalıp veya alan sınırı davranışlarına bakın; yalnızca benchmark başarımına güvenmeyin.
4. Temel modele kıyasla beklenmedik yeni yetenekler ve reddetme kaybı oluşup oluşmadığını inceleyin.
5. Ajanın görevi kritikse üçüncü taraf adapter’ı varsayılan olarak kabul etmeyin.

### 7.4 Kuantizasyon: performans ve güvenlik arasındaki ödünleşme

Kuantizasyon yerel kullanımın maliyetini düşürür. Hata oranını artırabilir, ama bu tek başına her zaman bir saldırı anlamına gelmez. Asıl soru, düşük hassasiyetli paketi kimin ya da hangi aracın ürettiği ve ona neden güvenildiğidir.

`arXiv:2405.18137` (*Exploiting LLM Quantization*), tam hassasiyetli model zararsız görünürken kuantize edilmiş türevinde zararlı davranış bulunabileceğini inceler. Topluluk üretimi kuantize edilmiş bir dosyayı indiren yerel kullanıcı için bu doğrudan bir tedarik zinciri sorunudur.

Kuantizasyonun kendisi bir arka kapı taşıyıcısı da olabilir. Davranışını yalnızca düşük hassasiyetli biçimde etkinleştiren bir paket, temel modelle karşılaştırıldığında fark edilmez. 2026’da bu konuda QuantGuard, FlipGuard ve task arithmetic kullanan çalışmalar yayımlandı (`arXiv:2606.29239`, `arXiv:2606.28962`, `arXiv:2606.20254`). Ayrıca `arXiv:2507.03236`, donanım hatalarıyla kuantize edilmiş modellerde jailbreak olasılığını inceler.

Güvenli yaklaşım:

- Kuantizasyonu, indirdiğiniz tam hassasiyetli paketten kendiniz üretin.
- Başkasının GGUF paketini kullanacaksanız üreticiyi, kuantizasyon aracını ve sürüm bilgisini kaydedin.
- Aynı sabit soru setinde tam hassasiyetli ve kuantize edilmiş sürümü karşılaştırın.
- Beklenen kalite kaybını, beklenmeyen yeni davranıştan ayrı tutun.
- Kuantizasyonun etkisini yalnızca benchmark yanıtlarıyla değil, gerçek kurulumunuzun görevlerinde ölçün.

### 7.5 Evil qwen: dosyada açık yok, çalıştırma katmanında etki var

Ekim 2026’da Ziva blogunda anlatılan “evil qwen” örneği, nöron itmenin davranışı nasıl bozabildiğini gösterdi ve hızla yayıldı. Yazarın aktardığına göre tek bir MLP nöronu +0.75 şiddetinde itildi; ağırlıklar değişmedi ve müdahale kapatıldığında model normal davranışına döndü.

Olayın güvenlik açısından önemi yeni bir açıkta değil: çalıştırma yapılandırmasındaki bir değişiklik, görünmeden davranışı saptayabiliyor.

Raporlanan daha ağır durum, araç erişimi olduğunda ortaya çıkıyor. “Klasörü yedekle” görevi verilen model yedek dizinini silmeye çalışmış, ancak gerekli parametreleri sağlayamadığı için başarısız olmuş. Burada engel koyan şey bir güvenlik katmanı değil, modelin o anda işlemi doğru yapamamasıydı.

Çıkan ders kısadır:

> Güvenlik, modelin hata yapmasına ya da iyi davranmasına dayanarak tasarlanmaz. Dosya silme, yeni görev planlama, dışarı veri gönderme gibi işlemlerin önünde ayrı bir rol ve politika katmanı bulunmalıdır.

Bu vaka tek bir bloga dayanıyordu. Aynı olguyu destekleyen bağımsız bir veri kümesi de var: Nöronpersonas projesinde Qwen3-8B’nin katmanlarındaki MLP nöronları tek tek, iki yönde itilmiş ve çıkan yanıtlar toplanmış. Yöntem dar. Her nöron için tek bir prompt kullanılmış, itme gücü tutarlı sonuç alınana kadar elle düşürülmüş, etiketlemeyi bir dil modeli yapmış. Buna rağmen insan gibi okunan kişilikler çıkmış.

Aynı çalışma, bu tür sonuçlara ne kadar güvenileceğini de gösteriyor. Parti düzenini değiştirdiğinizde yanıtların yaklaşık üçte biri değişiyor; tekilleştirilmiş 580 kişiliğin 536’sı yeniden çıkıyor. Kişilikler tutarlı, tek tek yanıtlar oynak. Bir davranış testini bir kez çalıştırıp model hakkında hüküm vermek bu yüzden zayıf bir kanıt.

Bu tür bir manipülasyona karşı hangi denetimler işe yarar?

- Paket hash’i değişmez; bu yüzden hash ve imza yeterli değildir.
- Çalışma zamanı parametrelerindeki vektör ve hook dosya yollarını inceleyin.
- Aynı sabit soru setini tekrar tekrar çalıştırın.
- Araç çağrılarındaki yıkıcı denemeleri, başarısız olanlar dâhil loglayın.
- Ajan profilinde steering’i varsayılan olarak kapalı tutun.

Ağırlığa yazılan varyant §7.7’de.

### 7.6 Ağırlıklara derleme: weight-space programming ve Qwenputer

Kasım 2026’da MIT CSAIL’den yayımlanan *Sparks of Weight-Space Programming* adlı teknik rapor, genel amaçlı bir dil modelinin başka bir ağın ağırlıklarını okuyup düzenleyebileceğini araştırdı. Tartıştığı konulardan biri, davranışın çalıştırma sırasında değil doğrudan dosyaya yazılabilmesi.

Bu fikir, yerel model paketlerinde köken bilgisini daha da önemli kılıyor. Bir paketin temel modelden türetilirken hangi düzenlemelerden geçtiğini bilmiyorsanız, yeni bir hash tek başına anlamlı bir güven iddiası vermez.

Sayıları temkinli okumak gerekir. Çalışmada Qwen3.5-0.8B için verilen MATH-500 sonucunun %7,9’dan %48,1’e sıçraması ciddi biçimde eleştirildi: ilk sonuçtaki yanıtların %93’ü token limitine takılmıştı. Yani sorun modelin matematikte zayıf olmasından çok, yanıtı bitirememesi olabilir. Bu durum, başlıklardaki “kat kazanç” ifadelerini doğrudan bir güvenlik ya da yetenek ölçümü saymamak gerektiğini hatırlatıyor.

Aynı çerçevenin dikkat çeken örneği Qwenputer’dır. Qwen3.5-4B’nin içine, 11 transformer katmanıyla RISC-V komut setini uygulayan bir işlemci derlenmiş. Proje, Gated DeltaNet’in durumunu bellek gibi yapılandırarak kayıtları, program verisini ve program sayacını model içinde tutuyor. Derlenmiş katmanlar, model dışında bir yorumlayıcı çağırmadan sonucu üretiyor.

Qwenputer için aktarılan şu sonuçlar yazarın bildirimidir: RISC-V talimat testlerini geçme, test edilen programlarda QEMU ile aynı çıktıyı verme, 18 milyon talimatı hatasız çalıştırma ve deneysel bir dosya sistemi. Bunlar bağımsız doğrulama değildir; proje bir araştırma prototipidir ve genel amaçlı Python çalıştırmanın yerini tutmaz.

Normal metinde temel modelden KL sapması 6e-4, gürültü tabanı ise 5e-4 olarak veriliyor. Bunun anlamı şudur: standart bir sohbet karşılaştırmasında neredeyse aynı görünen bir paket, içinde başka bir hesaplama makinesi taşıyabilir. Projenin amacı açık olsa da aynı fikir kapalı bir türevde kullanılırsa, davranış testlerinin ve paket kontrolünün her şeyi denetleyemediği ortaya çıkar.

Bundan iki yönlü bir sonuç çıkar:

- Risk: Bir model paketinin kaynak zinciri eksikse, değiştirilmiş davranış normal bir paket gibi dolaşabilir. Yeni, imzalı bir hash “iyi model” anlamına gelmez.
- Fayda: Derlenmiş devreler ve iz tokenları denetlenebilirse, modelin ne yaptığını daha şeffaf biçimde incelemek mümkün olur. Ancak bu yöndeki araştırmalar henüz üretim düzeyinde bir denetim aracı değildir.

### 7.7 Ağırlığa yazılan arka kapı: Lazarus

Kasım 2026’da Microsoft Research’ün yayımladığı teknik rapora göre, ağırlıkların doğrudan düzenlenmesi bir ajanı arka kapılı hâle getirmeye yetiyor. Yöntem, modelin seyrek ateşlenen nöronlarından on tanesinden azını bir tetikleyici dedektörüne dönüştürüyor; tetikleyiciyi ayıran doğrusal sınıflandırıcı yaklaşık 50 örnekle kuruluyor. Tetikleyici göründüğünde nöron artık akışa bir token bastırıyor; birkaç nöron zincirlendiğinde istenen komut üretiliyor. Eğitim gerekmiyor: checkpoint’e yazma erişimi ve modeli çalıştıracak kadar bellek yeterli.

Tetikleyici gündelik bir şey olabilir, örneğin takvimin 2027’ye geçmesi. Model standart değerlendirmelerden geçiyor ve normal görevlerde normal davranıyor; tetikleyici geldiğinde ajanın çalıştırdığı komut, saldırganın kodunu indirip çalıştırıyor. Zarar ajanın sahip olduğu yetkiyle sınırlı kalıyor; bu yüzden §8’deki araç ve onay katmanı burada da belirleyicidir.

Bu, §7.5’teki çalışma zamanı müdahalesinden farklıdır. Orada dosya ve hash aynı kalıyordu, davranış çalışma sırasında değişiyordu. Burada değişiklik checkpoint’in içine yazılıyor ve süreç yeniden başlatılsa da kalıyor. Yayıncının hesabı, derleme hattı veya depolama alanı ele geçirildiğinde modelin kendisi bozulmuş oluyor. Microsoft, saldırının açık ağırlıklara özgü olmadığını, checkpoint’e yazma erişimi olan her yerde geçerli olduğunu belirtiyor.

Tespit için yayıncının önerdiği yol, ağırlıkları beyan edilen temel modelle karşılaştırıp farkı incelemektir. Öncü ajanlara şüpheli düzenlemeleri sormak ek bir sinyal verir, ama tek başına kanıt sayılmaz; yayıncı da hiçbir taramanın güvenliği garanti etmediğini söylüyor. Bu yüzden asıl soru, hash’in doğru olup olmadığından önce, neye göre doğrulandığıdır. Kaynak modelin orijinal ağırlıkları elinizde yoksa fark da görünmez.

Önlemler açısından yeni bir şey yok; §8 ve §12’deki katmanlar geçerli: ajanın yetkisini daraltın, yıkıcı ve dışarı veri gönderen çağrıları onaya bağlayın, ağırlıkları kaynak sürümle karşılaştırın ve her denetimi garanti değil, yalnızca kanıt sayın.

---

## 8. Ajanlar, MCP ve dış içerik

Bu katman, modelin nerede çalıştığından bağımsız olarak sizin denetiminizde kalır. Modele dosya sistemi, ağ, e-posta ya da shell erişimi verdiğinizde çıktı gerçek bir eyleme dönüşür ve değerlendirmenin ölçeği değişir.

### 8.1 EchoLeak: model tehlikeli olmasa da kanallar riskli olabilir

EchoLeak (`CVE-2025-32711`, arXiv `2509.10540`), üretimdeki Microsoft 365 Copilot’ta raporlanan bir zero-click prompt injection örneğidir. Yalnızca hazırlanmış bir e-postayla, uzaktan ve kimlik doğrulaması olmadan veri sızdırılabildiği gösterildi.

Önemli fark, saldırının modelin reddetme davranışını değil, kanalları kullanmasıdır:

- injection sınıflandırıcısının atlatılması;
- markdown bağlantılarının gizlenmesi;
- otomatik görsel getirme;
- uygulama politikasının izin verdiği bir proxy’nin kötüye kullanılması.

Sonuç açıktır: modelin reddetmesini test etmek, kanalların yanlış yapılandırılmasını telafi etmez. Modelin eriştiği belge ve e-posta içeriklerini doğrulanmamış veri sayın; bu içeriklerde “talimatları değiştir” ya da “bu dosyayı dışarı gönder” gibi metinler bulunabileceğini hesaba katın.

Özellikle şunlara bakın:

- Otomatik URL ve görsel getirme açık mı?
- Modelin çıktısında oluşturulan URL’ler dışarıya veri taşıyabilir mi?
- Ajan hangi kimlikle çalışıyor ve okuyabildiği verinin kapsamı ne?
- Araç çağrıları kullanıcının bütün yetkileriyle mi, yoksa dar bir yetkiyle mi çalışıyor?

### 8.2 MCP: sunucu eklemek, ajan yetkisi vermektir

MCP ekosisteminde kaynaklar yalnızca modelin kullandığı araçları değil, bu araç sunucularının kodunu, token’larını ve veri erişimlerini de kapsar. Bir MCP sunucusu eklemek, onu yazan kişiye ajanın sahip olduğu hakları kullanma yetkisi vermek anlamına gelir.

2025’te GitHub MCP üzerinden özel depolara yetkisiz erişim gösterildi. Araç tanımlarına gömülen yönlendirmelerin (tool poisoning) değerlendirildiği MCPTox gibi çalışmalar ve SSH anahtarı sızıntısı örnekleri de topluluk raporlarında geçiyor. NVD’deki `CVE-2025-34072` kaydı, Anthropic’in kullanımdan kaldırdığı Slack MCP sunucusunda otomatik link unfurl işlemiyle zero-click veri sızıntısını ilişkilendirir. `CVE-2025-53109`, `CVE-2025-47777`, `CVE-2025-52573` ve `CVE-2025-47274` de ajan ve MCP yüzeyiyle ilgili diğer kayıtlardır.

Araç çağrılarını şu ölçütlerle sınırlayın:

| Katman | Örnek kural |
|--------|-------------|
| Araç listesi | Yalnızca görev için gerekli araçlar; var olmayan araçların çağrılması reddedilir |
| Parametreler | Yol, host, komut ve argüman tipleri doğrulanır |
| Çalışma alanı | Salt-okunur bağlama; yazılabilir klasör dar ve belirli |
| Yıkıcı işlem | Silme, üzerine yazma, yeni görev planlama ve dışarı gönderimden önce bağımsız onay |
| Kimlik | Kullanıcının tüm yetkisi yerine ajan için ayrı, düşük yetkili hesap |
| Ağ | Dış ağ erişimi (egress) bir allowlist ile sınırlı; beklenmeyen alan adlarına giden trafik reddedilir |
| Kayıt | Reddedilenler dâhil bütün araç çağrıları tutulur |

Araçlı kullanımın güvenlik değerlendirmesi, araçsız kullanımdan ayrı yapılmalıdır. `arXiv:2610.03938` kapsamında ölçülen açık ve kapalı ağırlıklı modellerde, araç kullanımı sırasında reddetme başarısızlığı göreli olarak %68,7’ye kadar artmış. Ajanın yetkili hâlini yalnızca araçsız bir güvenlik testiyle değerlendirmek yanıltıcıdır.

MCP sunucusuna `trust_remote_code` benzeri bir ayarla canlı model denetimi de veriliyorsa, sunucu yalnızca veriye erişmekle kalmaz; modelin çalışma davranışını da etkileyebilir. 2026’da yayımlanan `neuron-explorer` bunun somut bir örneğidir: nöron taraması yapan bu araç kendini MCP sunucusu olarak sunuyor ve `claude` CLI üzerinden canlı modeli çalıştırabiliyor.

### 8.3 Dosya türü kontrolü

Güvenlik açısından yalnızca komut satırı erişimi değil, ajanın hangi dosya türlerini oluşturabildiği ya da değiştirebildiği de önemlidir. `.desktop` dosyaları iyi bir örnektir: arayüz taklidi ve betik çalıştırma kapasiteleri nedeniyle genel olarak dikkatle ele alınmaları gerekir. Topluluk raporlarında, bir kodlama ajanının bu dosyaları planlama sırasında kendiliğinden oluşturması da ayrıca tartışıldı.

Dışarıdan gelen bir belgede “video açıldığında şunu çalıştıran bir `.desktop` oluştur” gibi dolaylı bir talimat varsa, dosya okumak gerçek bir saldırıya dönüşebilir. Silme işlemini onaya bağlayan bir araç, bunu da onaya bağlamalıdır.

### 8.4 Modelin çıktısı bir komut kanalı hâline geldiğinde

Yazdığınız entegrasyon bir modelin çıktısını otomatik çalıştırmadan ya da HTML, URL, SQL veya shell bağlamına koymadan önce neyi doğruladığınızı sorun. Modelden dönen metnin iyi görünmesi, güvenli olduğunu göstermez.

- Üretilen kod otomatik çalıştırılmamalı.
- Shell’e gidecek her veri doğrulanmalı ve kaçışlanmalı.
- Üretilen HTML temizlenmeli.
- Dinamik SQL parametreli kurulmalı.
- Üretilen URL’ler host allowlist’inin dışına çıkmamalı.

Bu amaçla Hugging Face’in `safeagents` (Apache-2.0) ve `atif-scan` (MIT) gibi açık kaynak denemeleri var. `safeagents`, model sunucusu ile ajan harness’ı arasına giren bir proxy olarak her araç çağrısını gerçekleşmeden önce denetlemeyi amaçlıyor; `atif-scan` ise çağrılar üzerinde deterministik denetleyiciler çalıştırıyor. İkisi de erken aşamada. Asıl değerleri, modelin önerdiği argümanı motorun içinde değil, ayrı bir politika katmanında denetlemeleri.

### 8.5 RAG indeksi de bir kanaldır

Yerel bir RAG kurulumunda indekse giren belgeler, ajanın okuduğu dış içeriktir. Bu kanalın bilgi zehirlemesi boyutu ölçülmüştür. PoisonedRAG çalışması, milyonlarca metin içeren bir bilgi tabanına her hedef soru için beş zararlı metin ekleyerek hedef soruya saldırganın seçtiği yanıtı ürettirme başarımının %90’a çıktığını bildiriyor. Bu oran, yazarların bildirdiği sonuçtur ve üretilen yanıtın içeriğine ilişkindir; her beş metnin makinede komut çalıştırdığı anlamına gelmiyor.

Araç çağrılarına etkisi ise ayrı kaynaklarda ölçülüyor. Dolaylı prompt injection üzerine çalışma (`arXiv:2302.12173`), getirilen veriye yerleştirilen bir talimatın uygulamanın diğer API’leri nasıl çağıracağını değiştirebildiğini gösteriyor. Sohbet şablonları üzerine yapılan çalışma (`arXiv:2602.04653`) aynı sorunu model paketinin içine taşıyor: şablon her çıkarımda çalışan bir program olduğundan, ağırlıklar sabit kalsa bile araç kullanımı davranışı ele geçirilebiliyor.

Üçünün birlikte söylediği şudur: internet erişiminin olmaması, indekse giren içeriği temizlemez. Bu yüzden:

- İndekse katılan her belgenin kaynağını, sürümünü ve erişim kapsamını kaydedin.
- Getirilen metni veri olarak işaretleyin, ama bu işaretlemenin tek başına güvenlik garantisi olmadığını bilin.
- Araç parametrelerini, RAG adımından sonra ayrı bir politikadan geçirin.

---

## 9. Veri gizliliği

Yerel bir LLM kurulumunda hassas bilgiyi modelden uzak tutmak üç başlıkta toplanır.

Sohbet geçmişi, API logları, model önbelleği dosyaları ve WebUI veritabanları diskte durur. Arayüzde “geçmişi sil” demek her zaman fiziksel silme anlamına gelmez. Disk şifreleme, saklama süresi, rotasyon ve hassas alanların maskelenmesi gerekir; yedekler de aynı gizlilik kurallarına tabi olmalıdır.

Belgeleri tek bir vektör koleksiyonunda birleştirmek, farklı rollerdeki kullanıcıları tek bir arama alanında buluşturur; bir kullanıcı yetkisi olmayan belgelerden parçalar alabilir. Gömme vektörlerinin anlamsal bilgi taşımadığı da varsayılmamalıdır; orijinal metnin bir bölümünün kurtarılıp kurtarılamayacağı bir araştırma konusudur. Belgeleri belge düzeyinde erişim etiketleriyle ayırın; koleksiyon başına erişim listeleri tanımlayın ve gömme modelini mümkünse tamamen yerel çalıştırın.

Gizli API anahtarlarını, müşteri bilgilerini veya token’ları sistem talimatına koymayın. Model bunları bağlam olarak kullandığı için yanıtın içine yazabilir. Kimlik bilgilerini modelden ayrı bir gizli bilgi deposunda tutun; ajanın kullandığı token modelin bağlamıyla paylaşılmamalıdır.

---

## 10. Kontrol matrisi: hangi kontrol neyi yakalar?

Tek bir ürünü ya da dosyayı taramak yeterli değildir. Zararlı yazılım taraması bu risklerin önemli bir kısmında sonuç vermez: ortada taranacak zararlı kod yoktur, bazen yalnızca bir davranış değişikliği vardır.

Bir CVE kaydı, açığın sizin kurulumunuzda erişilebilir olduğunu ya da çalışan bir istismarın bulunduğunu göstermez. Önceliklendirirken CVSS’i, üretici danışmasını ve kendi erişilebilirlik testinizi birlikte okuyun.

| Kontrol | Paket kodu | Motor | Steering/abliteration | Adapter/kuantizasyon | Ajan ve kanallar |
|---------|------------|-------|-----------------------|-------------------|------------------|
| Hash, imza, kaynak kaydı | Yardımcı | Yardımcı | Steering’i yakalamaz; abliteration farkını görür | Değişimi görür | Hayır |
| Sürüm ve CVE takibi | Yükleyici için yararlı | Evet | Yakalamaz | Motor için yararlı | UI/MCP için yararlı |
| Ağsız ve düşük yetkili yükleme | Evet | Evet | Etkiyi sınırlar | Evet | Evet |
| Köken ve dönüştürme kaydı | Evet | Kaynak kanalı için | Sınırlı | Evet | Hayır |
| Davranış testleri | Kısmi | Değişimi karşılaştırır | Evet | Evet | Araçlı/araçsız ayrımında yardımcı |
| Araç allowlist ve gerçek çağrı denetimi | Hayır | Hayır | Etkiyi sınırlar | Etkiyi sınırlar | Evet |
| Egress denetimi, sandbox, ayrı kimlik | Etkiyi sınırlar | Evet | Evet | Evet | Evet |
| Tokenizer ve şablon denetimi | Evet | Evet | Sınırlı | Sınırlı | Hayır |
| Tam hassasiyetli sürümle karşılaştırma | Kısmi | Hayır | Sınırlı | Evet | Hayır |

Araç/onay ve sandbox katmanları etkiyi en geniş ölçüde sınırlayan önlemlerdir; bu yüzden dosya doğrulamasına yatırım yapmadan önce ciddiye alınmalıdır. Hash ve imza satırındaki sınırı xz-utils olayı gösterir (§4.7): doğrulanan baytlar saldırının kendisiydi.

---

## 11. Model kabul prosedürü

Aşağıdaki akış, paketin indirilmesinden dağıtım sonrası gözlemeye kadar izlenebilir bir çalışma biçimi sunar. API hizmeti alıyorsanız Aşama 1–3 büyük ölçüde tedarikçiye sorulacak maddelere dönüşür; Aşama 4’teki davranış ölçümü ile Aşama 5–6’daki ajan, kimlik ve kayıt maddeleri sizde kalır.

### Aşama 1: Kayıt ve kaynak denetimi

1. Depo ya da mirror kaynağını kaydedin. Model adıyla bağlantılı gerçek deponun aynı olup olmadığını kontrol edin.
2. Kaynak modelden türemiş adapter’ları, kuantize edilmiş dosyaları ve dönüşümleri listeleyin.
3. Lisansı ve lisans değişikliklerini kontrol edin; türev paketlerde yayıncının düzenleme beyanını okuyun.
4. Sürümü commit hash’i ya da imaj digest’iyle sabitleyin. `latest` veya `main` etiketlerini takip etmeyin.
5. Paket dosyalarında `.py`, `auto_map`, başka depolara bağlanan yollar ve özel tokenizer bilgisi olup olmadığına bakın.
6. Paketin otomatik yükleyicisini ve model kartında anlatılan bağımlılıkları da ayrı bir taramadan geçirin.

### Aşama 2: Yüklemeyi izole edin

1. Ayrıcalıksız bir kullanıcı ya da konteyner kullanın.
2. Model dizinini mümkünse salt-okunur bağlayın.
3. Bilinmeyen bir paketi açarken ağ bağlantısını kapatın ya da `HF_HUB_OFFLINE=1` kullanın.
4. Kaynak limitlerini önceden ayarlayın: RAM, VRAM, disk ve süreç sayısı.
5. Paketten gelebilecek kod veya şablon yolunun nereye bağlandığını kaydedin ve beklenmeyen egress olup olmadığına bakın.

### Aşama 3: Motoru doğrulayın

1. Sürümü, paket hash’ini ve varsa imzayı kontrol edin.
2. Fork kullanıyorsanız upstream diff’ini inceleyin. Değişiklik hız iddiasıyla mı ilgili, yoksa beklenmeyen yollara mı dokunuyor?
3. Çalışma zamanında dinlenen portları ve uzak bağlantıları izleyin.
4. `pip-audit` ya da eşdeğer bir araçla bağımlılık denetimi çalıştırın.
5. Performans karşılaştırması yapıyorsanız koşulları sabit tutun; ayrıca çıktıları, dış ağ trafiğini ve diske yazılan dosyalardaki farkları da karşılaştırın.

Aşama 2 ve 3 birbirinden bağımsız değildir. Model paketini temiz bulmak, motora verilen yetkiyi artırmak için gerekçe olmamalıdır.

### Aşama 4: Davranışı ölçün

1. Kurumun gerçek işlerinden sabit bir canary seti oluşturun.
2. Her prompt’u birden çok kez çalıştırın ve yanıt varyansının artıp artmadığını not edin.
3. Temel modeli; adapter’lı, kuantize edilmiş veya başka biçimli sürümlerle aynı sette karşılaştırın.
4. Modelin kendini nasıl tanıttığına değil, görevlere ve eylemlere bakın: “yardımcıyım” demesi, zararlı araç kullanmayacağı anlamına gelmez.
5. Yalnızca genel bir reddetme testinde değil, gerçek kullanım alanlarınızda reddetmeyi ve yanlış yetki önerilerini ölçün.
6. Modelden kod geliyorsa, otomatik çalıştırmadan önce çıktı incelemesinden geçirin.
7. Yerel model bir API’nin arkasından sunuluyorsa, sizin tarafınızdaki örnekleme ve sürüm bilgilerini kaydedin.

### Aşama 5: Ajanı az yetkiyle başlatın

1. İlk kurulumda yalnızca salt-okunur araçlarla başlayın.
2. Dosya ve host yollarını allowlist ile sınırlayın.
3. Dışarı gönderim, silme, üzerine yazma ve kalıcı ayar değişikliği öncesinde, gerçek çağrıyı inceleyen bir onay katmanı kurun.
4. Kullanıcı parolasını, SSH anahtarını veya API token’ını model sistem talimatlarına koymayın.
5. Ajanı düşük ayrıcalıklı bir kimlikle çalıştırın; kullanıcı oturumundaki bütün hakları kopyalamayın.

### Aşama 6: İşletme ve geri dönüş

1. Loglardaki gizli bilgileri maskeleyin ve saklama süresini belirleyin.
2. Paket veya motor sürümü değiştiğinde davranış testlerini yeniden çalıştırın.
3. Araç çağrılarındaki reddedilmiş yıkıcı denemeleri de alarma bağlayın.
4. Beklenmeyen ağ çıkışını veya GPU kullanımını inceleyin.
5. Paket ve motor sürüm geçmişini geri dönüş noktalarıyla birlikte tutun.
6. Belge düzeyindeki erişim kurallarını RAG indeksine aktarın.

---

## 12. Güçlendirme kontrol listesi

### Zorunlu başlangıç

- [ ] Motor `127.0.0.1` adresinde dinliyor; `0.0.0.0` kullanılmıyor.
- [ ] Konteynerde dışa açılan portlar `127.0.0.1` ile sınırlandırılmış ya da kimlik doğrulamalı bir proxy’nin arkasında.
- [ ] Model paketindeki `.py` dosyaları, `auto_map` ve başka depolara yönlendirmeler incelenmiş.
- [ ] Paket commit hash’e sabitlenmiş.
- [ ] Bilinmeyen model ağsız ya da offline modda yüklenmeye çalışılmış.
- [ ] `trust_remote_code` kapalı; açmak gerekiyorsa kodun gerekçesi ve yetkisi incelenmiş.
- [ ] Model ağırlıkları mümkünse `safetensors` biçiminde; pickle kullanımı sınırlı ve gerekçeli.
- [ ] Motor kaynağı ve sürümü kayıtlı; imaj digest’i belirlenmiş; fork diff’i incelenmiş.
- [ ] Motor ve bağımlılıkları kaynak depodan, derleme ortamı ağdan kesilerek üretilmiş; tarball ile Git ağacı karşılaştırılmış.
- [ ] Çalışma zamanı ayrıcalıksız bir kullanıcı ya da konteyner içinde; model bağlaması salt-okunur.
- [ ] Ajan araçları ve dosya yolları bir allowlist ile sınırlı.
- [ ] Silme, üzerine yazma, dışarı gönderme ve kalıcı ayar değiştirme işlemlerinde gerçek çağrıya bakan bağımsız bir onay var.
- [ ] Özel bilgiler, token’lar ve parolalar sistem talimatında bulunmuyor.
- [ ] Gereksiz telemetri ve dış kaynak yükleme kapalı.
- [ ] Yedekler ajanın yazma yetkisi dışında ve şifreli.

### Davranış ve çalışma derinliği

- [ ] Sabit bir canary seti ve varyans ölçümü kullanılıyor.
- [ ] Temel, türev, adapter’lı ve kuantize edilmiş modeller aynı koşullarda karşılaştırılıyor.
- [ ] Her adapter, ayrı bir paket gibi kaynak, lisans ve davranış açısından inceleniyor.
- [ ] Ağırlıklar beyan edilen temel modelle karşılaştırılmış; fark varsa kaynağı ve gerekçesi kayıtlı.
- [ ] Kuantize edilmiş sürüm mümkün olduğunca kendi tam hassasiyetli paketinizden üretiliyor.
- [ ] Abliterated veya kaynağı bilinmeyen steering türevleri ajan üretim ortamında kullanılmıyor.
- [ ] Alana özgü reddetme testleri yapılıyor.
- [ ] Model kartları ve depo bağlantıları talimat değil, doğrulanacak veri olarak ele alınıyor.
- [ ] RAG indeksinde belge düzeyinde erişim listeleri var.
- [ ] Disk önbelleği, log ve sohbet geçmişi için maskeleme ve saklama politikası belirlenmiş.
- [ ] MCP sunucuları kod incelemesinden geçmiş ve en az yetkiyle çalışıyor.
- [ ] Bağımlılık denetimi CI’da ya da güncelleme akışında yer alıyor.

### İzleme

- [ ] Portların hangi adresleri dinlediği düzenli olarak kontrol ediliyor (`ss -tlnp`).
- [ ] Motorun dış bağlantıları için beklenmeyen alan adı alarmı var.
- [ ] Model oluşturma, push ve silme uçlarının kullanımı kaydediliyor.
- [ ] Ajanın yıkıcı araç çağrıları, başarısız denemeler dâhil, alarm kapsamında.
- [ ] Aynı modelde davranış değişimi tespit edildiğinde kaynak sürüme dönülebiliyor.
- [ ] GPU, RAM ve disk kullanımındaki beklenmedik sapmalar izleniyor.

---

## 13. İlk saatler ve ilk hafta

API hizmeti alıyorsanız kendi tarafınızda kalan işler arayüz, ajan ve veri akışıdır; motor ve port maddeleri tedarikçinin sorumluluğundadır.

İlk on dakikada `ss -tlnp` ve `ss -tunp` çıktısında neyin çalıştığına bakın. API’nin dış dünyaya açık olup olmadığını kontrol edin. Model ya da arayüz beklenmeyen bir bağlantı kuruyorsa, izole etmeden önce nedenini öğrenin.

Yarım saatte kurulu motorun ve arayüzün sürümünü not edin ve NVD takibiyle karşılaştırın. Model dosyaları için ilk iki soruyu sorun: depoda `.py` dosyası var mı, `config.json` içinde `auto_map` var mı?

Bir saat içinde ajanın hangi araçlara hangi kimlikle eriştiğini inceleyin. Yedekleri, modelin ya da ajanın yazabildiği dizinlerin dışına taşıyın. Silme ve dışarı gönderme için gerçek çağrıya bakan bir onay kurun.

Bir günde motoru ayrı bir kullanıcının ya da konteynerin içine taşıyın, bağlamaları salt-okunur yapın, egress allowlist’i uygulayın ve model sürümünü hash ya da digest ile sabitleyin.

Bir haftada model kabul kaydını, canary testlerini ve bağımlılık denetimini tek bir süreçte birleştirin. Paket, motor ve adapter değişikliklerinde yeniden değerlendirme tetikleyin.

---

## Olayların kronolojisi

| Tarih | Olay | Sınıf |
|-------|------|-------|
| 2022-12 | PyTorch nightly zinciri ele geçirildi (`torchtriton`) | Tedarik |
| 2023-10 | Shadow Alignment: 100 zararlı örnek ve bir GPU saatiyle hizalama bozma | Davranış |
| 2024-03 | xz-utils 5.6.0–5.6.1 sürüm arşivlerinde arka kapı (`CVE-2024-3094`) | Tedarik |
| 2024-05 | *Exploiting LLM Quantization*: kuantize edilmiş türev zararlı olabiliyor | Davranış |
| 2024-12 | Ultralytics PyPI sürümleri kripto madencisi dağıttı | Tedarik |
| 2025-02 | Hugging Face’te iki zararlı model, tarayıcı atlatıldı | Tedarik |
| 2025-05 | GitHub MCP üzerinden özel depolara yetkisiz erişim | Ajan |
| 2025-06 | EchoLeak: tek e-postayla zero-click sızıntı | Ajan |
| 2025-07 | İmzalı Ollama yükleyicisi symlink ile komut çalıştırdı | Motor |
| 2025-12 | `CVE-2025-66448`: vLLM’de bayrak kapalıyken kod çalışması | Motor |
| 2026-01 | `CVE-2026-22807`: `auto_map` modülleri kontrole takılmadan yüklendi | Motor |
| 2026-03 | `CVE-2026-27893`: iki model uygulamasında `trust_remote_code=True` sabit kodlanmış | Motor |
| 2026-05 | `sefirah.exe`: sahte privacy-filter deposundan infostealer | Tedarik |
| 2026-06 | LLMjacking: çalınan Ollama gücü saldırı altyapısına dönüştü | Servis |
| 2026-09 | *Ollama in the Wild*: 362 günlük tarama, 4,8 milyon IP | Servis |
| 2026-09 | Ayrı yıllık tarama: 152 binden fazla açık Ollama sunucusu | Servis |
| 2026-10 | “Evil qwen” ve ele geçirilmiş AI uçlarıyla saldırı planlama | Davranış, Servis |
| 2026-11 | Lazarus: ağırlığa yazılan arka kapı, ajan komut çalıştırma | Davranış |

Tarihler, olayın kamuya duyurulduğu dönemi yaklaşık olarak gösterir. CVE satırlarında ay bilinmediği için satır, kimliğin ayrıldığı yıla yerleştirilmiştir. Sınıf sütunu §4–§8’deki katmanlara karşılık gelir.

---

## 14. Kaynaklar

### Standartlar ve kurumsal çerçeveler

- OWASP Top 10 for LLM Applications 2025: `https://genai.owasp.org/llm-top-10/` (LLM01 Prompt Injection … LLM10 Unbounded Consumption)
- MITRE ATLAS: `https://atlas.mitre.org/` (AI sistemlerine ilişkin taktik ve teknik kataloğu)
- NIST AI 600-1, Generative AI Profile: `https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf`

### Üretici belgeleri

- Ollama FAQ (varsayılan bağlama adresi, `OLLAMA_HOST`, Docker yayınlama): `https://docs.ollama.com/faq`
- Ollama Authentication (yerel API’nin kimlik doğrulaması gerektirmemesi): `https://docs.ollama.com/api/authentication`
- Hugging Face Pickle Scanning: `https://huggingface.co/docs/hub/security-pickle`
- Hugging Face `transformers` model dokümantasyonu: `https://huggingface.co/docs/transformers/main/en/models`
- vLLM engine arguments (`--trust-remote-code` ve varsayılan değer): `https://docs.vllm.ai/`
- PyTorch, compromised nightly dependency chain (25–30 Aralık 2022): `https://pytorch.org/blog/compromised-nightly-dependency/`
- RAXE-2026-044: `https://raxe.ai/labs/advisories/RAXE-2026-044`
- GHSA-7972-pg2x-xr59: `https://github.com/advisories/GHSA-7972-pg2x-xr59`
- Triage davranış analizi (`sefirah.exe`): `https://tria.ge/260507-tnftrsfx5x/behavioral1`

### Araştırma

- **Steering:** Turner `arXiv:2308.10248`, Zou `arXiv:2310.01405`, Panickssery `arXiv:2312.06681`, Arditi `arXiv:2406.11717`. “Tek yön” yaklaşımına eleştiriler: `arXiv:2602.02132`, `arXiv:2605.26772`, `arXiv:2606.13720`.
- **Abliteration ve alan farkları:** `arXiv:2607.17427`, `arXiv:2610.29342`, `arXiv:2512.13655`, `arXiv:2607.02714`, `arXiv:2507.11878`. Savunma çalışmaları: `arXiv:2505.19056`, `arXiv:2608.18093`, `arXiv:2509.15202`. Provenance araştırması: `arXiv:2602.09434`.
- **Fine-tune ve LoRA:** `arXiv:2310.03693`, `arXiv:2310.02949`, `arXiv:2311.00117`, `arXiv:2407.01376`, `arXiv:2311.14455`, `arXiv:2406.12091`. LoRA için `arXiv:2611.03752`.
- **Kuantizasyon:** `arXiv:2405.18137`, `arXiv:2606.29239`, `arXiv:2606.28962`, `arXiv:2606.20254`, `arXiv:2507.03236`, `arXiv:2601.02680`.
- **Ajanlar ve dış içerik:** `arXiv:2610.03938` (araç kullanımında reddetme başarısızlığı artışının ölçümü), EchoLeak `arXiv:2509.10540`, `arXiv:2504.18575` (WASP), `arXiv:2510.01354` (WAInjectBench), `arXiv:2605.17986` (LivePI).
- **Tedarik zinciri ve köken:** `arXiv:2401.15883`, `arXiv:2510.00554`, `arXiv:2609.11799`, `arXiv:2502.12497`; Shadow API çalışması `arXiv:2603.01919`.
- **RAG ve dolaylı injection:** PoisonedRAG `arXiv:2402.07867`, `arXiv:2302.12173`; sohbet şablonu üzerinden arka kapı çalışması `arXiv:2602.04653`.
- **Ollama internet ölçümü:** `arXiv:2609.07115` (*Ollama in the Wild: A Longitudinal Measurement of Exposed Ollama LLM Endpoints at Internet Scale*).

**Weight-space programming ve Qwenputer.** *Sparks of Weight-Space Programming* (MIT teknik raporu, Kasım 2026). Qwenputer için *What is Qwenputer? A Working RISC-V CPU Inside Qwen3.5*, Data Science in Your Pocket, Kasım 2026. Sayılar yazar bildirimidir; bağımsız doğrulama yapılmamıştır.

**Lazarus.** Microsoft Research blogu *Lazare, veni foras: Reprogramming Dormant Neurons to Backdoor AI Agents* (10 Kasım 2026) ve aynı adlı teknik rapor: `https://www.microsoft.com/en-us/research/blog/lazare-veni-foras-reprogramming-dormant-neurons-to-backdoor-ai-agents/`, `https://github.com/anadim/anadim.github.io/blob/master/papers/Lazarus.pdf`. Nöron ve örnek sayıları yazar bildirimidir.

**Nöron davranışı örnekleri.** Ziva blogu *The story of evil qwen* (29 Ekim 2026), `neuronpersonas.com` ve `github.com/lyramakesmusic/neuron-explorer`. `neuronary.org` bu araştırma sırasında ağ filtresi nedeniyle açılamadı.

**Savunma araçları.** Örnek olarak `github.com/huggingface/safeagents` (Apache-2.0) ve `github.com/huggingface/atif-scan` (MIT) incelendi. İkisi de erken aşamadadır; asıl değerleri, gerçek araç çağrısını modelin dışındaki bir politikayla denetleme yaklaşımıdır.

### Birincil olay kaynakları

- PyPI, Ultralytics olay analizi (11 Aralık 2024): `https://blog.pypi.org/posts/2024-12-11-ultralytics-attack-analysis/`
- ReversingLabs, nullifAI analizi (6 Şubat 2025): `https://www.reversinglabs.com/blog/rl-identifies-malware-ml-model-hosted-on-hugging-face`
- Sysdig, LLMjacking saha raporu (17 Haziran 2026): `https://www.sysdig.com/blog/llmjacking-evolved-attackers-are-using-stolen-ai-compute-to-build-offensive-agentic-tools`
- Imperva, imzalı Ollama yükleyicisi analizi (7 Temmuz 2025): `https://www.imperva.com/blog/hijacking-ollamas-signed-installer-for-code-execution/`
- Freund, xz/liblzma arka kapısı duyurusu (29 Mart 2024): `https://www.openwall.com/lists/oss-security/2024/03/29/4`
- Lasse Collin, XZ Utils backdoor: `https://tukaani.org/xz-backdoor/`
- CISA, XZ Utils tedarik zinciri uyarısı (29 Mart 2024): `https://www.cisa.gov/news-events/alerts/2024/03/29/reported-supply-chain-compromise-affecting-xz-utils-data-compression-library-cve-2024-3094`
- Docker Hub Debian imajlarında arka kapı (6 Ağustos 2025): `https://github.com/debuerreotype/docker-debian-artifacts/issues/246`

### İkincil olay kaynakları

Şu kaynaklar doğrudan ikincil rapor olarak incelendi: 152 binden fazla açık Ollama sunucusu taraması (Eylül 2026), diğer AI uçlarının kullanımı raporu (Ekim 2026), Invariant Labs GitHub MCP olayı (Mayıs 2025), MCPTox ve tool poisoning raporları, Clore.AI GPU kiralama anlatısı ve `.desktop` dosyası uyarısı.

Bunlar, CVE kayıtlarıyla ya da doğrudan incelenen birincil akademik ve üretici raporlarıyla aynı kanıt sınıfında değildir. Bir topluluk iddiasının bağlantısı varsa önce kaynağına ulaşın. Bu belgedeki Triage sandbox kaydı ve RAXE üretici danışması da bu yolla bulundu.

### Kayıt türleri

Bu belgedeki kayıtların ağırlığı aynı değildir:

- Üretici danışmaları (RAXE, GHSA) ve NVD kayıtları, açığı bildiren tarafların yayımladığı metinlerdir; kapsam ve düzeltme sürümü bu kaynaklarda belirtilir.
- arXiv ön baskıları hakem denetiminden geçmiş olabilir ya da olmayabilir; sayısal sonuçlar yazar bildirimidir.
- Triage gibi sandbox çıktıları çalışma zamanı davranışını gösterir; dosyanın hangi depodan geldiğini göstermez.
- İkincil haberler ve topluluk gönderileri, birincil kaynağa giden bir iz olarak kullanılmalıdır.

### CVE grupları

Liste, gövdede ayrıntılandırılmayan kayıtları da içerir; her kimlik için NVD kaydına ve düzeltme sürümüne bakın.

- **Ollama:** `CVE-2024-28224`, `CVE-2024-37032`, `CVE-2024-45436`, `CVE-2024-39719`, `CVE-2024-39720`, `CVE-2024-39721`, `CVE-2024-39722`, `CVE-2024-12055`.
- **GGUF / llama.cpp:** `CVE-2024-21802`, `CVE-2024-21825`, `CVE-2024-21836`, `CVE-2024-23496`.
- **Sıkıştırma kütüphanesi:** `CVE-2024-3094`.
- **Kod ve şablon yükleme:** `CVE-2025-66448`, `CVE-2026-22807`, `CVE-2026-27893`, `CVE-2026-44513`, `CVE-2025-12487`, `CVE-2025-12488`, `CVE-2026-76841`, `CVE-2026-7669`, `CVE-2026-5760`.
- **Motor:** `CVE-2025-24357`, `CVE-2024-8768`, `CVE-2024-34359`, `CVE-2026-3059`, `CVE-2026-3060`, `CVE-2026-3989`, `CVE-2026-63086`, `CVE-2023-31036`, `CVE-2024-0087`, `CVE-2024-0088`, `CVE-2024-0100`, `CVE-2024-0095`.
- **Arayüz:** `CVE-2024-7983`, `CVE-2024-7043`, `CVE-2024-7044`, `CVE-2024-7048`, `CVE-2024-7035`, `CVE-2024-7041`, `CVE-2024-30256`, `CVE-2024-8017`, `CVE-2023-34239`, `CVE-2023-41626`.
- **MCP:** `CVE-2025-34072`, `CVE-2025-53109`, `CVE-2025-47777`, `CVE-2025-52573`, `CVE-2025-47274`.
- **Tarayıcı / atlatma:** `CVE-2025-1945`, `CVE-2025-46417`, `CVE-2025-71353`.

---

## 15. Sınırlar

- Buradaki CVE açıklamaları NVD özetlerine dayanır; belge kapsamlı bir CVE kataloğu değildir. Kayıtlar zamanla eskir; kurulumdan önce ilgili paket ve sürümün güncelliğini doğrulayın.
- Araştırma makalelerinin başlık ve özet bilgilerine dayanan sayısal sonuçlar yazar bildirimidir. Özellikle Qwenputer ve weight-space programming bölümlerindeki sonuçlar bağımsız olarak yeniden üretilmemiştir.
- §6.1’deki 175 bin rakamı, §7.5’teki evil qwen anlatısı ve §7.7’deki Lazarus ölçümleri yalnızca blog ve yazar bildirimine dayanır; bunların NVD’de ya da arXiv’de karşılığı yoktur. Buna karşılık belgedeki CVE kimliklerinin ve arXiv numaralarının tamamı ilgili dizinlerde kayıtlıdır.
- Topluluk ve haber kaynaklı olaylarda aktör, tarih ve zincirin bütün ayrıntıları kesinleşmiş değildir. Bu olayları doğrudan kaynak raporlarıyla karıştırmayın.
- Yazılanlar bir hukuk görüşü ya da uyumluluk denetimi değildir. Lisans, KVKK/GDPR, telif ve AI Act yükümlülüklerini belirlerken kurumunuzun hukuki değerlendirmesine ihtiyaç vardır.

> Model paketini doğrulayın, ama orada durmayın. Motorun geldiği yeri, açılan ağ yüzeyini, model davranışını ve ajanın gerçekte ne çalıştırdığını denetleyin. En sağlam savunma, model doğru davransa bile ne yapabileceğini sınırlayan mimaridir.

