/* ── Benchmark Table — vanilla JS, zero dependencies ── */
(function () {
  "use strict";

  /* ──────────────────────────────────────────────────────────────────────
     UI STRINGS — the ONLY block that differs between benchmark-table.js and
     benchmark-table.tr.js. Everything below this object is byte-identical in
     both files. When changing behaviour, edit one file and copy the body
     across; when changing wording, edit only this object.
     ────────────────────────────────────────────────────────────────────── */
  var S = {
    lang: "tr",

    loading: "Benchmark verileri yükleniyor…",
    loadFailed: "Benchmark verileri yüklenemedi: ",

    /* Controls */
    concurrency: "Eşzamanlılık (Concurrency)",
    device: "Cihaz",
    model: "Model",
    quant: "Kuantizasyon",
    engine: "Inference Engine",
    mtp: "Spekülatif Kod Çözme",
    all: "Tümü",
    showAll: "Tümünü Göster",
    searchModels: "Model ara…",
    noMtp: "Kapalı",
    withMtp: "Açık",
    measured: "Ölçüm",
    measuredWithin: function (m) { return "Son " + m + " ay"; },
    resetFilters: "Tüm Filtreleri Sıfırla",

    minTps: "Min. TPS",
    minParams: "Min. Parametre",
    maxTtft: "Maks. TTFT",
    noLimit: "Sınırsız",
    paramsAll: "Tüm boyutlar",
    minChatUsers: "Min. Chat Kullanıcı Kapasitesi (kişi)",
    minAgenticUsers: "Min. Agentic Kullanıcı Kapasitesi (kişi)",
    atC: function (c) { return " (C=" + c + ")"; },

    /* Performance targets / assumptions */
    targetsHeading: "Performans Hedefleri ve Kapasite Varsayımları",
    targetsIntro: "Bu değerler kabul edilebilir performansı ve kapasitenin nasıl tahmin edileceğini belirler. Satır gizlemezler; her satırın Maks C ve kapasite değerlerini, TPS ve TTFT sütunlarının yeşil ve kırmızı renklendirmesini yeniden hesaplarlar.",
    ttftThreshold: "Maksimum TTFT Hedefi (ms)",
    tpsThreshold: "Minimum TPS Hedefi (tok/s)",
    chatMultiplier: "Chat Kullanım Çarpanı",
    agenticMultiplier: "Agentic Kullanım Çarpanı",
    groupSpeed: "Hız sınırı",
    groupSpeedIntro: "Her isteğin ne kadar hızlı olması gerektiği. Maks C, iki hedefi birden karşılayan en yüksek ölçülmüş eşzamanlılıktır; çarpanlar onu kişi sayısına çevirir.",
    groupMemory: "KV cache bellek sınırı",
    groupMemoryIntro: "Model ağırlıklarının yanında kalan KV cache'e, aşağıdaki uzunlukta kaç kullanıcı oturumunun sığdığı.",
    chatContext: "Chat Bağlam Uzunluğu (token)",
    agenticContext: "Agentic Bağlam Uzunluğu (token)",
    engineMemDiscrete: "Engine Bellek Tahsisi — Ayrık GPU (%)",
    engineMemUnified: "Engine Bellek Tahsisi — Birleşik Bellek (%)",
    weightsKvShare: "Ağırlık ve KV Cache Payı (%)",

    /* Table */
    colModel: "Model",
    colParams: "Para\u00ADmetre",
    colIntel: "Zekâ Endeksi",
    colDevice: "Cihaz",
    colQuant: "Kuanti\u00ADzasyon",
    colTps: "TPS",
    colTtft: "TTFT",
    colMaxC: "Maks C",
    colChat: "Chat Kapasi\u00ADtesi",
    colAgentic: "Agentic Kapasi\u00ADtesi",
    colTp: "TP", colDp: "DP", colPp: "PP",
    colEngine: "Infe\u00ADrence Engine",
    colMtp: "Spekü\u00ADlatif Kod Çözme",
    colDate: "Tarih",
    measuredOn: function (d) { return "Benchmark ölçüm tarihi: " + d; },
    measuredUnknown: "Ölçüm tarihi kayıtlı değil",
    yes: "Evet",
    users: "kişi",
    matching: "Eşleşen Yapılandırmalar",
    matchingCount: function (shown, total) {
      return "<strong>" + total + "</strong> yapılandırmadan <strong>" + shown + "</strong> tanesi";
    },
    noMatch: "Mevcut filtrelerle eşleşen yapılandırma yok.",
    targetMet: "Hedef karşılanıyor — bu değer mevcut performans hedefinizi karşılıyor.",
    targetNotMet: "Hedef karşılanmıyor — bu değer mevcut performans hedefinizi karşılamıyor.",
    viewDetails: "Ayrıntıları Göster — bu yapılandırmanın tüm eşzamanlılık taramasını, grafiğini ve ek bilgilerini gösterir.",

    /* Capacity: which of the two limits set the number */
    legendLead: "Kapasiteyi belirleyen:",
    legendPerf: "hız hedefleri",
    legendMem: "KV cache belleği",
    legendShortCtx: "oturum, modelin bağlam penceresinden uzun",
    capPerf: function (mem, ctx) { return "Hız hedefleri belirliyor. KV cache belleği " + ctx + " tokenlık " + mem + " oturum alırdı."; },
    capMem: function (perf, ctx) { return "KV cache belleği belirliyor: bu kadar " + ctx + " tokenlık oturum sığıyor. Hız hedefleri " + perf + " kişiye izin verirdi."; },
    capTie: function (ctx) { return "Hız hedefleri ve KV cache belleği (" + ctx + " tokenlık oturumlar) aynı sayıya izin veriyor."; },
    capUnchecked: function (why) { return "Hız hedefleri belirliyor. " + why; },
    whyUnsupported: "Bu modelin cache düzeni henüz modellenmediği için KV cache bellek sınırı hesaplanmıyor; bu değer yalnızca hız ölçümlerine dayanır.",
    whyWeights: "Bu çalıştırma için KV cache bellek sınırı hesaplanamıyor: model ağırlıkları tek başına bu tahminin kullanılabilir varsaydığı bellekten büyük. Çalıştırma yine de sığdığına göre, genellikle engine'e bu standart tahsisten daha fazla bellek verilmiş ya da modelin veya KV cache'in bir kısmı CPU belleğinde ya da diskte tutulmuştur. Bu yüzden değer yalnızca hız ölçümlerine dayanır.",
    whyUnknown: "Donanım ya da ağırlık hassasiyeti bellek tablosunda olmadığı için KV cache bellek sınırı hesaplanamıyor; bu değer yalnızca hız ölçümlerine dayanır.",
    capShortCtx: function (len, ctx) { return ctx + " tokenlık bir oturum, bu modelin " + len + " tokenlık bağlam penceresinden — tutabileceği en fazla tokendan — uzun; model bu uzunlukta oturumlara hizmet veremez. Bir değer görmek için daha kısa bir bağlam uzunluğu seçin."; },
    capCeiling: function (c) { return " Hız değeri bir alt sınırdır: çalıştırma, test edilen en yüksek seviye olan C=" + c + " noktasında da hedeflerinizi karşıladı."; },
    maxcAtLeast: function (c) { return "En az " + c + ": çalıştırma, test edilen en yüksek seviye olan C=" + c + " noktasında da hedeflerinizi karşıladı; gerçek üst sınıra ulaşılmadı."; },
    capHeading: "Kapasite tahmini ayrıntıları",
    explainedHeading: "Benchmark sonuçlarının değerlendirmesi",
    capChatRow: function (ctx) { return "Chat"; },
    capAgenticRow: function (ctx) { return "Agentic"; },
    capUsers: function (n) { return n + " kişi"; },
    capByPerf: "hız hedefleri belirliyor",
    capByMem: "KV cache belleği belirliyor",
    capByTie: "hız hedefleri ve KV cache belleği aynı",
    capByContext: "modelin bağlam penceresinden uzun",
    capSpeedAllows: function (n, atLeast) { return "Hız hedefleri " + (atLeast ? "en az " : "") + n + " kişiye izin veriyor"; },
    capMemFits: function (n) { return "KV cache belleğine " + n + " oturum sığıyor"; },
    capMemNa: "KV cache belleği hesaplanmadı",
    capKvSummary: function (kv, w, unit, prec) { return "Model ağırlıkları yüklendikten sonra (" + unit + " başına " + w + " GB), KV cache için " + unit + " başına yaklaşık " + kv + " GB kalıyor; KV cache'in " + prec + " olarak saklandığı varsayılır."; },
    capWeightsEstimated: "Bu çalıştırmanın yüklediği checkpoint kayıtlı değil; ağırlık boyutu parametre sayısından tahmin edildi.",
    capShortCtxLine: function (len) { return "Bu modelin bağlam penceresi " + len + " token; varsayımlarda ayarlanan uzunlukta bir oturumu tutamaz."; },
    unitGpu: "GPU",
    unitNode: "düğüm",
    unitModule: "modül",

    /* Expanded row */
    detailC: "Eşzaman\u00ADlılık (C)", detailTtft: "İlk Token Süresi (TTFT)", detailTps: "Saniye Başına Token (TPS)", detailStatus: "Hedefe uygun",
    statusMet: "Evet",
    maxcTag: "Maks C",
    maxcTagTitle: "Hedeflerinizi karşılayan en yüksek ölçülmüş seviye: bu satırın Maks C değeri.",
    rowTargetsLabel: "Seçilen hedefler",
    rowTargetsTip: function (ttft, tps) { return "<strong>Seçilen hedefler</strong><p>Ölçülen her seviye bunlarla karşılaştırılır: ilk tokene kadar en fazla bu kadar milisaniye ve istek başına en az bu kadar token/s. Varsayılan değerler " + ttft + " ms ve " + tps + " tok/s.</p><p>Bir değer yazıp Enter'a basın: Maks C, kapasite değerleri, açıklama ve grafik buna göre güncellenir; ↺ varsayılan değerleri geri getirir.</p>"; },
    rowTargetDefault: function (v, unit) { return "Varsayılan: " + v + " " + unit; },
    rowTargetsReset: "Varsayılan hedeflere dön",
    sweepNote: "Hedefleri kullanımınıza göre değiştirin; Maks C ve kapasite değerleri buna göre güncellenir. Bir hedefi karşılamayan seviye, başarısız bir çalıştırma değil, hedefinizin altında kalan bir ölçümdür.",
    notes: "Notlar:",
    downloadChart: "Grafiği İndir",
    chartFileSuffix: "-grafik.png",
    tpsAxis: "TPS (tok/s)",
    aggAxis: "Toplam TPS (tok/s)",
    aggLabel: "Toplam TPS",
    leftAxis: " — sol eksen",
    rightAxis: " — sağ eksen",
    xTitle: "Eşzamanlılık C (aynı anda istek) — 128 tokenlık istem",

    /* TPS speed preview */
    previewHeading: "Bu hız nasıl görünür",
    previewSubtitle: function (n) { return "örnek metin yaklaşık " + n + " token/s hızında"; },
    previewStopped: "durduruldu — TPS hedefi 0",
    previewRowHeading: "Bu hız nasıl görünür",
    previewRowSub: function (c, n) { return "▶ C=" + c + " · 128 token · " + n + " tok/s"; },
    previewPick: "Metin, çerçeveli satırın ya da tahminin TPS değerinde akar. Hızı karşılaştırmak için başka bir satıra tıklayın ya da daha uzun bir istem için tahmin alın.",
    previewRowLabel: function (c) { return "C=" + c + " için ölçülen hızı izle"; },
    previewDisclaimer: "Bu gösterim, seçilen TPS değerini görselleştirmek için hazırlanmış yaklaşık bir simülasyondur. Gerçek yanıt deneyimi TTFT, çıktı uzunluğu ve uygulama davranışına göre değişebilir.",
    sampleText: "Bir büyük dil modelini kendi donanımınızda çalıştırmak, yanıt hızının hızlandırıcıya, kuantizasyon biçimine ve sistemi aynı anda kaç kişinin kullandığına bağlı olması demektir. Düşük token hızlarında metin kelime kelime belirir ve bekleme fark edilir hâle gelir; arayüz sesli düşünüyormuş gibi hissettirir. Hız arttıkça yanıt, çoğu kişinin okuyabileceğinden daha çabuk gelir ve deneyim tümüyle karakter değiştirir: cevabın kurulmasını izlemek yerine yalnızca okursunuz. Bu iki uç arasında bir yerde, sohbet asistanının beklenen bir makine olmaktan çıkıp size ayak uyduran bir araca dönüştüğü nokta vardır. O noktanın tam olarak nerede olduğu göreve bağlıdır. Kısa bir cevaba göz atmak, uzun bir teknik açıklamayı okumaya kıyasla çok daha az hıza tahammül eder; kimsenin izlemediği arka plan işi ise daha da azına.\n\nİlk token'a kadar geçen süre, ardından gelen hız kadar önemlidir. Hemen başlayıp sonra düzenli akan bir yanıt orta bir hızda bile çabuk tepki veriyormuş gibi hissettirir; ilk kelimeden önceki uzun bir duraklama ise hızlı bir akışı bile yavaş gösterir. Uzun istemler bu duraklamayı uzatır, çünkü yanıt başlamadan önce istemin tamamı işlenmelidir: binlerce token'lık bir belgenin yanıtı, kısa bir soruya göre belirgin biçimde daha geç başlar. Eşzamanlılık durumu yeniden değiştirir. Aynı sistemi birkaç kişi aynı anda kullandığında her biri kapasitenin bir payını alır; bu yüzden sistemin ürettiği toplam metin artsa bile, bir kişinin gördüğü hız birlikte çalışan istek sayısı arttıkça düşer. Bu nedenle bir yapılandırma seçmek, her yanıtın ne kadar hızlı olması gerektiğine, insanların başlamasını ne kadar bekleyeceğine ve aynı anda kaç kişinin kullanacağına karar vermek demektir.",

    /* Estimates at longer prompts */
    promptLength: "İstem uzunluğu",
    lengthMeasured: "128 · ölçüm",
    estColSuffix: function (len) { return " · " + len; },
    estBadge: "tahmin",
    estModeNote: function (len) { return "İstem uzunluğu " + len + ", tek kullanıcı: TPS ve TTFT, FP8 KV önbelleği varsayılarak hata aralıklarıyla birlikte tahmindir (≈). B300, RTX PRO 6000 ve Thor satırları senaryodur: DGX Spark üzerinde kalibre edilen verimlilikleri kullanırlar, bu yüzden aralıkları daha geniştir. Max C ve kapasite bu ayarla değişmez: kapasite zaten varsayımlarda ayarlanan bağlam uzunluklarındaki sohbet ve ajan oturumları için bir tahmindir."; },
    concDisabled: "Tahminler tek kullanıcı (C = 1) içindir. Eşzamanlılık düzeylerini karşılaştırmak için 128'i seçin.",
    at128: "128",
    at128Title: "128 tokenlık istemlerle eşzamanlılığa göre ölçüldü; daha uzun istemler için tahmin edilmez.",
    estCellTitle: function (len, lo, hi, unit, basis) { return "C = 1 · " + len + " tokenlık istem · tahmin, hata aralığı " + lo + "–" + hi + " " + unit + ". " + basis; },
    estBasisValidated: "DGX Spark üzerinde kalibre edilmiş deneysel tahmin; bu satırda kayıtlı yapılandırma için geçerlidir. Düz decode, eşleşen kısa ölçümlerden iyi taşındı; daha eski bir motor sürümüyle ölçülen ya da spekülatif decoding kullanan satırlarda sapma çok daha büyük olabilir. TTFT kaba bir göstergedir: bir gecikme hedefine göre boyutlandırmadan önce uzun bir istem ölçün.",
    estBasisTransferred: "Senaryo · bu cihaz, kendi veri sayfası tepe değerleriyle DGX Spark üzerinde kalibre edilen tahmin verimliliklerini kullanır; ölçülene kadar aralıkları daha geniştir.",
    estNone: "Bu yapılandırma için bu istem uzunluğunda henüz tahmin yok.",
    estWithheld: "Bu satır için uzun istem tahmini yok",
    estWhy: { precision_conflict: "Ölçülen hızı kayıtlı ağırlık formatıyla uyuşmuyor; tahmin yanlış model boyutundan başlardı.", offload: "Modelin bir bölümü ana bellekten okunuyor; tahmin aracı bunu modellemez.", expert_parallel: "Uzmanları bütün olarak farklı cihazlara yerleştirilmiş (uzman paralelliği); tahmin aracı bunu modellemez.", layout: "Tahmin aracı bu modelin attention düzenini okuyamıyor." },
    estIf: { replica: "İsteği veri paralel kopyalardan yalnızca birinin karşıladığı varsayılır.", precision: "BF16 ağırlıklar varsayılır: çalıştırma ağırlık formatını kaydetmedi.", lookup: "Bu model ayrıca büyük gömme tablolarına bakar; bu okumaların süresi hesaba katılmaz.", sparse: "Bu modelin seyrek attention’ı kernel izinden değil, yapılandırmasından modellenmiştir." },
    estNote: function (out) { return "Bu satırın ölçülen 128 token değerlerinden, veri sayfası tepe değerlerinden ve iyi optimize edilmiş yazılım için DGX Spark üzerinde kalibre edilen verimliliklerden tahmin edilir: tek kullanıcı, benchmark’ın uzatılmış istemleri, " + out + " çıktı tokenı ve kapasite hesabındaki gibi FP8 KV cache (BF16 cache, uzun bağlamlarda decode hızını yaklaşık iki kat daha hızlı düşürür). Max C ve kapasite istem uzunluğuyla değişmez: kapasite zaten varsayımlarda ayarlanan bağlam uzunluklarındaki (varsayılan 16K ve 64K) sohbet ve ajan oturumları için bir tahmindir; bu bağlamların gerektirdiği KV belleğinden ve hız hedefleri, daha uzun istemlere de taşınan kullanılabilirlik sınırları olarak kabul edilen Max C’den hesaplanır."; },
    estPaperLink: "Nasıl tahmin ediliyor",
    estSpecNote: function (ratio, own) { var p = Math.round(Math.abs(1 - 1 / ratio) * 100); return "Benchmark’ın dolgu eklenmiş istemlerinde yaklaşık 1K token uzunluğunda spekülatif decode, 128 tokena göre %" + p + " " + (ratio >= 1 ? "daha yava\u015f" : "daha h\u0131zl\u0131") + (own ? " (bu yapılandırmada)" : " (ölçülen yapılandırmaların medyanı)") + ". Uzunluk düzeltmesi ampiriktir; kabul oranını doğrulama ve taslak üretme maliyetinden ayırmaz."; },
    estDocsNote: function (ratio) { var p = ratio >= 1 ? Math.round((1 - 1 / ratio) * 100) : Math.round((1 / ratio - 1) * 100); return "Tahmin, bu yapılandırmada ölçülen teknik belge iş yükümüzün hızını da verir: uzun teknik makalelerin ve kılavuzların bölüm bölüm özetleri; bu iş yükü 128 tokendakinden yaklaşık %" + p + " daha " + (ratio >= 1 ? "yavaş" : "hızlı") + ". İçerik, modele ve taslağına göre hızı iki yönde de değiştirebilir.";},
    sweepCaption: "Eşzamanlılığa göre TPS ve TTFT ölçümleri",
    sweepSub: "Sabit 128 tokenlık istemler · 128 giriş, 128 çıkış",
    concChartTitle: "Eşzamanlılığa göre kullanıcı başına ve toplam TPS ölçümleri",
    concChartSub: "Sabit 128 tokenlık istemler · 128 giriş, 128 çıkış",
    calcTitle: "Daha uzun istemler için performans tahmini",
    calcSub: function (out) { return "Tek kullanıcı · " + out + " çıkış tokenı"; },
    calcLabel: "İstem uzunluğu",
    calcUnit: "token",
    calcPlaceholder: "ör. 20000",
    calcGo: "Tahmin et",
    calcEmpty: "Tek kullanıcı için TTFT ve TPS tahmini almak üzere bir istem uzunluğu girin ya da seçin.",
    calcInvalid: "20000 ya da 20K gibi bir token sayısı girin (1K = 1\u202f024).",
    calcTooShort: function (min) { return "Tahminler " + min + " tokendan başlar. 128 tokenlık ölçüm yukarıdaki tabloda."; },
    calcTooLong: function (max, ctx) { return ctx ? "Bu modelin bağlam penceresi, yanıtla birlikte en fazla " + max + " tokenlık istemlere yer bırakır." : "Tahminler en fazla " + max + " token içindir."; },
    calcResult: function (len) { return len + " token"; },
    estCellTip: function (lo, hi, unit) { return "Tahmin · hata aralığı " + lo + "–" + hi + " " + unit; },
    estDocsTip: function (v) { return "teknik belgeler ≈ " + v + " tok/s"; },
    previewEstSub: function (len, n) { return "▶ C=1 · " + len + " token · " + n + " tok/s"; },
    previewEstLabel: function (len) { return len + " tokenlık istemdeki hızı oynat"; },
    tipConc: function (c) { return "C = " + c + " · 128 tokenlık istem"; },

    /* Tooltips */
    tip: {
      model: "<strong>Model</strong><p>Sunulan büyük dil modeli.</p><p>Bir satır kurulumun tamamını anlatır; bu yüzden aynı model farklı donanım, biçim, engine ya da paralellikle birkaç satırda görünür.</p>",
      params: "<strong>Parametre Sayısı</strong><p>Modelin yayımlanan toplam ağırlık sayısı.</p><p>Uzman karışımı (MoE) modellerde, her token için etkin olan kısım değil toplam gösterilir; çünkü tamamı bellekte tutulur.</p>",
      intel: "<strong>Zekâ Endeksi</strong><p>ai-leaderboard.dev’in 0–100 arası yetenek puanı: %60 agentic kodlama (12 kodlama ve agent benchmark’ı), %40 bilimsel bilgi (7 akıl yürütme, bilim ve bilgi işi benchmark’ı). Yüksek olan iyidir. Modelin test edilmediği benchmark’lar, test edildiklerinden tahmin edilir.</p><p>Bu çalıştırmayı değil modeli tanımlar; bu yüzden modelin her satırı aynı değeri gösterir. Birden fazla akıl yürütme seviyesi puanlanmışsa en yüksek olanı gösterilir; tire, puan bulunmadığı anlamına gelir.</p><p>Kaynak: ai-leaderboard.dev.</p>",
      device: "<strong>Cihaz</strong><p>Çalıştırmanın kullandığı donanım ve modeli birlikte sunan birim sayısı.</p><p>4× DGX Spark, tek bir modeli tek sistem olarak sunan dört makine demektir.</p><p>2× Thor, tek bir modeli tek sistem olarak sunan iki Jetson AGX Thor modülü demektir.</p>",
      quant: "<strong>Kuantizasyon</strong><p>Ağırlıkların saklandığı sayı biçimi.</p><p>Ağırlık başına daha az bit, daha az bellek ve genellikle daha çok hız demektir; kalitede bir miktar risk taşır. BF16 ve FP16 tam hassasiyettir, FP8 ve MXFP8 8 bit, NVFP4, MXFP4, FP4, INT4 ve AWQ 4 bit kullanır.</p>",
      tps: "<strong>TPS — saniyedeki token</strong><p>Seçili eşzamanlılıkta tek bir isteğin yanıtının üretilme hızı. Bir token kabaca bir kelimenin dörtte üçüdür.</p><p>Toplam değil, istek başınadır: C=8'de sekiz isteğin her biri bu hızı alır. 128 tokenlık istem ve yanıtlarla on turun ortalamasıdır. Yüksek olması iyidir.</p>",
      ttft: "<strong>TTFT — ilk token süresi</strong><p>Seçili eşzamanlılıkta bir isteğin ilk token'ı için beklediği süre, milisaniye cinsinden.</p><p>128 tokenlık istemlerle on turun ortalamasıdır. Daha uzun istemler daha uzun sürer; İstem uzunluğu düğmeleri ve açılan satırdaki hesaplayıcı tahminleri gösterir. Düşük olması iyidir.</p>",
      maxc: "<strong>Maks C — desteklenen en yüksek eşzamanlılık</strong><p>TTFT ve TPS hedeflerinizin ikisinin birden karşılandığı en yüksek ölçülmüş eşzamanlılık. Kişileri değil, aynı anda çalışan istekleri sayar.</p><p>Hedeflerinizi izler: birini sıkılaştırırsanız Maks C düşebilir. 0, hiçbir ölçülmüş seviyenin geçmediği anlamına gelir.</p><p>Artı işareti (64+), test edilen en yüksek seviyenin bile geçtiğini gösterir; gerçek üst sınır ölçülenden yüksektir.</p>",
      chat: "<strong>Chat Kapasitesi</strong><p>Bu yapılandırmayı sohbet için aynı anda kabaca kaç kişinin kullanabileceği — iki tahminden küçük olanı:</p><p><strong>Hız:</strong> Maks C × Chat Kullanım Çarpanı; chat kullanıcıları zamanlarının çoğunu okuyup yazarak geçirir.<br><strong>Bellek:</strong> KV cache'e Chat Bağlam Uzunluğunda kaç oturumun sığdığı.</p><p>Artı işareti (256+), hedeflerinizi hiç kaçırmamış bir çalıştırmanın hız değerini işaretler: hız sınırına ulaşılmadığı için bu bir alt sınırdır.</p><p>Simge, değeri hangisinin belirlediğini gösterir. Ölçülmüş bir kullanıcı sayısı değil, tahmindir.</p>",
      agentic: "<strong>Agentic Kapasitesi</strong><p>Modelin çok adımlı görevleri ve araç çağrılarını yürüttüğü agentic iş için bu yapılandırmayı aynı anda kabaca kaç kişinin kullanabileceği — iki tahminden küçük olanı:</p><p><strong>Hız:</strong> Maks C × Agentic Kullanım Çarpanı; bir ajan çalışırken istek göndermeyi sürdürdüğü için chat'tekinden düşüktür.<br><strong>Bellek:</strong> KV cache'e Agentic Bağlam Uzunluğunda kaç oturumun sığdığı.</p><p>Artı işareti (256+), hedeflerinizi hiç kaçırmamış bir çalıştırmanın hız değerini işaretler: hız sınırına ulaşılmadığı için bu bir alt sınırdır.</p><p>Simge, değeri hangisinin belirlediğini gösterir. Ölçülmüş bir kullanıcı sayısı değil, tahmindir.</p>",
      par: "<strong>Paralellik — TP / DP / PP</strong><p>Modelin GPU'lara ya da makinelere nasıl bölündüğü.</p><p><strong>TP</strong> her katmanın içindeki işi böler, <strong>PP</strong> farklı katmanları farklı cihazlara yerleştirir, <strong>DP</strong> ise her biri kendi isteklerine hizmet eden tam kopyalar çalıştırır. — kullanılmadığı anlamına gelir.</p>",
      engine: "<strong>Inference Engine</strong><p>Modeli yükleyip istekleri zamanlayan sunucu yazılımı; örneğin vLLM ya da SGLang.</p><p>Hıza donanım kadar etki eder: aynı model aynı donanımda engine'ler arasında ölçülebilir biçimde farklılaşabilir.</p>",
      mtp: "<strong>Spekülatif Kod Çözme</strong><p>Model birkaç token ilerisini taslak olarak üretip tek geçişte doğrular; kabul edilen token'lar korunur, böylece aynı çıktı daha erken gelir.</p><p>Evet, çalıştırmanın bunu kullandığı anlamına gelir. Mekanizma — MTP, bir taslak model ya da DSpark — ve kaç token ileri gidildiği satırın notlarında yazar.</p>",
      date: "<strong>Tarih</strong><p>Benchmark'ın ölçüldüğü tarih (yıl ve ay); modelin yayımlandığı tarih değil. Biliniyorsa gün, tarihin üzerine gelince görünür. Sıralamak için başlığa tıklayın; ilk tıklama en yeniyi üste getirir.</p>",

      fConcurrency: "<strong>Eşzamanlılık</strong><p>Aynı anda işlenen istek sayısı — kişi sayısı değil, bir yük seviyesi.</p><p>TPS ve TTFT sütunlarının hangi ölçümü göstereceğini seçer. Bu seviyede ölçülmemiş satırlar gizlenir.</p>",
      fModel: "<strong>Model filtresi</strong><p>Yalnızca seçilen modelleri gösterir. Yan yana karşılaştırmak için birkaçını seçin.</p>",
      fMinParams: "<strong>Minimum Parametre</strong><p>Toplam parametre sayısı bundan küçük olan modelleri gizler.</p><p>Buradaki modeller 4B ile 2,8T arasında değiştiği için ölçek logaritmiktir.</p>",
      fDevice: "<strong>Cihaz filtresi</strong><p>Yalnızca seçilen donanımdaki çalıştırmaları gösterir. Cihazları doğrudan karşılaştırmak için birkaçını seçin.</p>",
      fQuant: "<strong>Kuantizasyon filtresi</strong><p>Yalnızca seçilen ağırlık biçimlerini gösterir. İkisini karşılaştırmak için FP8 ile NVFP4'ü birlikte seçin.</p>",
      fMtp: "<strong>Spekülatif Kod Çözme filtresi</strong><p>Spekülatif kod çözmenin açık, kapalı ya da her iki hâlini gösterir. Ne kazandırdığını görmek için ikisini birden seçin.</p>",
      fDate: "<strong>Ölçüm filtresi</strong><p>Yalnızca bugünden geriye seçilen süre içinde yapılmış ölçümleri gösterir. Ölçüt benchmark tarihidir, modelin yayımlanma tarihi değil. Bir süre seçiliyken tarihi kayıtlı olmayan ölçümler gizlenir.</p>",
      fMinTps: "<strong>Minimum TPS</strong><p>Seçili eşzamanlılıkta istek başına hızı bundan düşük olan yapılandırmaları gizler.</p>",
      fMaxTtft: "<strong>Maksimum TTFT</strong><p>Seçili eşzamanlılıkta ilk token'ı bundan uzun süren yapılandırmaları gizler.</p>",
      fMinChat: "<strong>Minimum Chat Kapasitesi</strong><p>Tahmini chat kullanıcısı sayısı bundan az olan yapılandırmaları gizler. Kişi olarak sayılır.</p>",
      fMinAgentic: "<strong>Minimum Agentic Kapasitesi</strong><p>Tahmini agentic kullanıcı sayısı bundan az olan yapılandırmaları gizler. Kişi olarak sayılır.</p>",

      aTps: "<strong>Minimum TPS Hedefi</strong><p>Kabul ettiğiniz en düşük istek başına hız, saniyede token cinsinden.</p><p>Yükseltmek Maks C'yi ve kapasite değerlerini düşürebilir.</p>",
      aTtft: "<strong>Maksimum TTFT Hedefi</strong><p>İlk token için kabul ettiğiniz en uzun bekleme, milisaniye cinsinden.</p><p>Düşürmek Maks C'yi ve kapasite değerlerini düşürebilir.</p>",
      aChat: "<strong>Chat Kullanım Çarpanı</strong><p>Her biri zamanının çoğunu okuyup yazarak geçirdiği için bir istek yuvasını ortalama kaç chat kullanıcısının paylaştığı. Varsayılan 4, bir kullanıcının isteğinin zamanın yaklaşık dörtte birinde çalıştığı anlamına gelir.</p><p>Hafif kullanım için yükseltin, yoğun kullanım için düşürün.</p>",
      aAgentic: "<strong>Agentic Kullanım Çarpanı</strong><p>Aynı değer, agentic kullanıcılar için. Varsayılan 1,5, ajan çağrılarını art arda yaptığı için isteğinin zamanın yaklaşık üçte ikisinde çalıştığı anlamına gelir.</p><p>Neredeyse kesintisiz çalışan ajanlar için düşürün.</p>",
      aChatCtx: "<strong>Chat Bağlam Uzunluğu</strong><p>Bir chat oturumunun tuttuğu token sayısı: geçmişi, yapıştırılan metin ve yanıtlar.</p><p>Bellek sınırı, bu uzunlukta kaç oturumun KV cache'e sığdığını sayar; değeri iki katına çıkarmak bu sayıyı kabaca yarıya indirir.</p>",
      aAgenticCtx: "<strong>Agentic Bağlam Uzunluğu</strong><p>Aynı değer, agentic bir oturum için. Bu oturum araç çağrılarını ve sonuçlarını da tuttuğundan genellikle birkaç kat daha uzundur.</p>",
      aEngineDiscrete: "<strong>Engine Bellek Tahsisi — Ayrık GPU</strong><p>Her GPU'nun belleğinden inference engine'e verilen pay; vLLM'deki <code>gpu_memory_utilization</code>.</p><p>DGX B300 ve RTX PRO 6000 için geçerlidir.</p>",
      aEngineUnified: "<strong>Engine Bellek Tahsisi — Birleşik Bellek</strong><p>CPU ile GPU'nun tek bir bellek havuzunu paylaştığı sistemlerde aynı pay. İşletim sistemi de bu havuzda çalıştığı için varsayılan daha düşüktür.</p><p>DGX Spark ve Jetson Thor için geçerlidir.</p>",
      aShare: "<strong>Ağırlık ve KV Cache Payı</strong><p>Engine belleğinin ağırlıkları ve KV cache'i tutan kısmı; kalanı aktivasyonlar için çalışma belleğidir.</p><p>KV cache = bellek × tahsis × bu pay − ağırlıklar.</p>",
      reset: "<strong>Tüm Filtreleri Sıfırla</strong><p>Bütün filtreleri temizler; hedefleri ve varsayımları varsayılana döndürür.</p>",

      fLength: "<strong>İstem uzunluğu</strong><p>TPS ve TTFT sütunlarının gösterildiği istem uzunluğu. 128 ölçümlerimizi gösterir.</p><p>Daha uzun değerler, ≈ ile işaretli, tek kullanıcı için tahminleri gösterir. Her biri satırın kendi 128 tokenlık ölçümünden başlar ve daha uzun bir istemin getirdiği ek işi, donanımın veri sayfası değerlerinden ve modelin mimarisinden hesaplayarak ekler.</p><p>Max C, 128 tokenlık ölçüm olarak kalır. Kapasite sütunları bir boyutlandırma hesabıdır ve bu ayarla değişmez.</p>",
      estTps: "<strong>TPS — tahmin</strong><p>Tek kullanıcı, seçilen istem uzunluğu ve 256 çıktı token’ı için tahmini kod çözme hızı; benchmark'ın kendi istemleri gibi uzatılmış istemler için geçerlidir. Uzunlukla nasıl değiştiğini önbellek büyümesi ve ampirik spekülatif düzeltme belirler.</p><p>Kabul oranı taslak–hedef model çiftine, belirli bağlama ve örnekleme ayarlarına bağlıdır; uzunlukla azalması gerekmez. Bu kestirici herhangi bir istemin kabul oranını tahmin etmez. Bir yapılandırma belgelerle de ölçüldüyse, açılan satırındaki hesaplayıcı o hızı da verir. Aralık tüm bağlamları değil, referans iş yükünü tanımlar.</p><p>Spekülasyon yokken aralığın üst ucu 1K civarında 128 token TPS'sini aşabilir, çünkü aynı hata çarpanları her uzunlukta uygulanır: kod çözme daha uzun bir istemde kendiliğinden hızlanmaz, aralığın o tarafı ölçüm oturumları arasındaki farkları yansıtır. Spekülatif kod çözmede daha yüksek bir TPS gerçek olabilir, çünkü kabul oranı içeriğe bağlıdır.</p>",
      estTtft: "<strong>TTFT — tahmin</strong><p>İstem seçilen uzunlukta olduğunda ilk token için tahmini bekleme süresi, milisaniye cinsinden. Önce istemin tamamı işlenmelidir, bu yüzden TTFT uzunlukla birlikte artar; dikkat (attention) baskın hale geldiğinde orantılıdan daha hızlı artar.</p><p>Ölçüm değil, tahmindir: tek kullanıcı, 128 tokenlık testle aynı türde ama daha uzun bir istem ve 256 çıktı token'ı. Olası aralığı görmek için değerin üzerine gelin.</p>"
    }
  };

  /* ══════════════════════════════════════════════════════════════════════
     Everything below this line is language-independent.
     ══════════════════════════════════════════════════════════════════════ */

  var DEFAULT_CONFIG = {
    ttft_threshold_ms: 1000,
    tps_threshold: 20,
    chat_multiplier: 4,
    agentic_multiplier: 1.5,
    chat_context_tokens: 16384,
    agentic_context_tokens: 65536,
    engine_memory_discrete: 0.95,
    engine_memory_unified: 0.85,
    weights_kv_share: 0.9
  };

  var rawData = null;
  var fileConfig = {};
  var config = {};
  var state = {
    devices: [],
    quants: [],
    mtp: "all",
    /* Months back from today that the Measured filter keeps; 0 = all. */
    measured: 0,
    concurrency: 1,
    /* Prompt length the TPS and TTFT columns show: 128 is the measurement,
       anything else an estimate for one user (see estMode). */
    length: 128,
    /* The opened row's calculator: the prompt length the reader asked for,
       or null (it then follows the Prompt length buttons). */
    calcLen: null
  };
  var sortCol = "tps";
  var sortDir = "desc";
  var expanded = {};
  var chartInstances = {};
  var logoPath = null;
  var repaint = {};
  /* Set from data-bt-only: the id of the one run a permanent result page shows.
     The row is then drawn opened, with no filters, targets or collapsing. */
  var only = null;
  /* Prompt-length estimates, from the file named by data-bt-estimates. Null
     when the page names none (openzeka.com's embed) or it fails to load: the
     length control and the estimate block are then simply not drawn. */
  var estimates = null;


  var allDevices = [];
  var allModels = [];
  var allQuants = [];
  var allConcurrency = [];

  var DEVICE_ORDER = {
    "Thor": 0,
    "2× Thor": 1,
    "1× DGX Spark": 2,
    "2× DGX Spark": 3,
    "3× DGX Spark": 4,
    "4× DGX Spark": 5,
    "8× DGX Spark": 6,
    "RTX PRO 6000": 7,
    "DGX B300": 8
  };

  function init(src) {
    var containers = document.querySelectorAll("[data-bt-src]");
    if (containers.length === 0) return;
    var container = containers[0];
    var dataSource = src || container.getAttribute("data-bt-src");
    only = container.getAttribute("data-bt-only");

    /* Logo path: an explicit data-bt-logo wins, so a CMS that keeps images and
       scripts in separate folders can point at the real location. Otherwise
       fall back to the directory this script was loaded from. */
    logoPath = container.getAttribute("data-bt-logo");
    if (!logoPath) {
      var scripts = document.querySelectorAll("script[src]");
      for (var i = 0; i < scripts.length; i++) {
        var s = scripts[i].getAttribute("src");
        if (s && s.indexOf("benchmark-table") > -1) {
          var slash = s.lastIndexOf("/");
          /* No slash means the script sits beside the page, so keep the path
             relative — substring(0, -1) would resolve logo.png to the site root. */
          logoPath = slash > -1 ? s.substring(0, slash) + "/logo.png" : "logo.png";
          break;
        }
      }
    }
    if (!logoPath) logoPath = "logo.png";

    container.innerHTML = '<div class="bt-loading">' + escapeHTML(S.loading) + "</div>";

    var estSrc = container.getAttribute("data-bt-estimates");
    var estLoad = estSrc ? fetch(estSrc)
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (e) { return e && e.rows && e.lengths ? e : null; })
      .catch(function () { return null; }) : Promise.resolve(null);

    fetch(dataSource)
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (data) {
        return estLoad.then(function (est) { estimates = est; return data; });
      })
      .then(function (data) {
        rawData = data;
        fileConfig = {};
        for (var k in DEFAULT_CONFIG) {
          if (DEFAULT_CONFIG.hasOwnProperty(k)) fileConfig[k] = DEFAULT_CONFIG[k];
        }
        if (data.config) {
          for (var k2 in data.config) {
            if (data.config.hasOwnProperty(k2)) fileConfig[k2] = data.config[k2];
          }
        }
        resetConfig();
        deriveFilterOptions();

        /* Register Chart.js plugins if available */
        if (typeof Chart !== "undefined" && typeof ChartDataLabels !== "undefined") {
          Chart.register(ChartDataLabels);
        }

        buildUI(container);
        if (only) return;
        /* Carried over by the site's language switcher (window.ozCarry), so
           switching language keeps the reader's filters, targets and open rows. */
        if (window.ozCarry && window.ozCarry.bt) restore(container, window.ozCarry.bt);
        handleHashOnLoad(container);
        window.addEventListener("hashchange", function () {
          handleHashChange(container);
        });
      })
      .catch(function (err) {
        container.innerHTML =
          '<div class="bt-error">' + escapeHTML(S.loadFailed) +
          escapeHTML(err.message) + "</div>";
      });
  }

  function resetConfig() {
    config = {};
    for (var k in fileConfig) {
      if (fileConfig.hasOwnProperty(k)) config[k] = fileConfig[k];
    }
  }

  /* ── Utilities ── */

  function escapeHTML(s) {
    if (s === null || s === undefined) return "";
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmt(n, decimals) {
    if (n === null || n === undefined) return "—";
    if (decimals === undefined) decimals = 2;
    return Number(n).toFixed(decimals);
  }

  /* The Parameters column prints entry.params verbatim, exactly as the Model
     and Quantization columns print theirs. Nothing rounds or reformats it — the
     value in benchmarks.json is the value on screen, so a wrong figure is fixed
     by editing the data, not this file.

     Sorting and the size filter still need a number, so the written value is
     read back once per comparison. "27B" -> 2.7e10, "1.65T" -> 1.65e12. A bare
     number is taken as a literal parameter count, and anything unrecognised
     returns null, which sorts last and is never hidden by the size filter —
     a malformed entry stays visible instead of silently vanishing. */
  function parseParams(v) {
    if (typeof v === "number") return isFinite(v) ? v : null;
    if (typeof v !== "string") return null;
    var m = v.match(/(\d+(?:\.\d+)?)\s*([KMBT]?)/i);
    if (!m) return null;
    var num = parseFloat(m[1]);
    if (!isFinite(num)) return null;
    var unit = (m[2] || "B").toUpperCase();
    var mult = unit === "T" ? 1e12 : unit === "M" ? 1e6 : unit === "K" ? 1e3 : 1e9;
    return num * mult;
  }

  /* Labels the size slider — a threshold the user picked, not a model's figure,
     so this one is computed. */
  function formatThreshold(n) {
    if (n === null || n === undefined) return "—";
    var b = n / 1e9;
    if (b >= 1000) return (b / 1000).toFixed(2) + "T";
    return Math.round(b) + "B";
  }

  /* The slider is an index, not a parameter count: a linear scale over this
     range would spend nine tenths of its travel above 300B, where only a
     handful of models live. Index 0 is the off position. */
  var PARAM_SLIDER_STEPS = 100;
  var PARAM_SLIDER_MIN_B = 4;
  var PARAM_SLIDER_MAX_B = 5000;

  function sliderToParams(idx) {
    if (idx <= 0) return 0;
    var t = (idx - 1) / (PARAM_SLIDER_STEPS - 1);
    return PARAM_SLIDER_MIN_B * Math.pow(PARAM_SLIDER_MAX_B / PARAM_SLIDER_MIN_B, t) * 1e9;
  }

  /* An info affordance carrying its own tooltip copy. The copy comes from S,
     never from data, so it is safe to store as markup. */
  function tip(html) {
    return '<button type="button" class="bt-tip" aria-label="info" data-tip="' +
      escapeHTML(html) + '">i</button>';
  }

  function getMetricAtC(entry, c, metric) {
    for (var i = 0; i < entry.data_points.length; i++) {
      if (entry.data_points[i].c === c) return entry.data_points[i][metric];
    }
    return null;
  }

  /* ── Prompt-length estimates ──
     At 128 the table is exactly the measurement, as before. At a longer
     length the TPS and TTFT columns show the estimate for one user instead;
     Max C and the capacity columns stay the 128-token measurement. */
  function estMode() {
    return !!estimates && !only && state.length !== 128;
  }

  function curC() {
    return estMode() ? 1 : state.concurrency;
  }

  function estPoint(entry, n) {
    var r = estimates && estimates.rows[entry.id];
    if (!r || !r.points) return null;
    for (var i = 0; i < r.points.length; i++) if (r.points[i].n === n) return r.points[i];
    return null;
  }

  /* The value a TPS or TTFT cell shows, filters on and sorts by. */
  function shown(entry, metric) {
    if (!estMode()) return getMetricAtC(entry, state.concurrency, metric);
    var p = estPoint(entry, state.length);
    return p && p[metric] != null ? p[metric] : null;
  }

  function estBasis(entry) {
    var r = estimates && estimates.rows[entry.id];
    return r && r.basis === "validated" ? S.estBasisValidated : S.estBasisTransferred;
  }

  /* Why a row has no long-prompt estimate, or null when it has one: the
     estimator withholds deployments its equations do not describe. */
  function estWithheld(entry) {
    var r = estimates && estimates.rows[entry.id];
    return r && r.status === "withheld" ? S.estWithheld + ". " + (S.estWhy[r.reason] || "") : null;
  }

  function estCell(entry, metric) {
    var p = estPoint(entry, state.length);
    if (!p || p[metric] == null) {
      return '<td class="bt-num bt-est-none" title="' + escapeHTML(estWithheld(entry) || S.estNone) + '"><span class="bt-muted">—</span></td>';
    }
    var isT = metric === "ttft_ms";
    var f = isT ? function (v) { return fmtInt(v); } : function (v) { return fmt(v, 1); };
    var lo = p[isT ? "ttft_lo" : "tps_lo"], hi = p[isT ? "ttft_hi" : "tps_hi"];
    var title = S.estCellTitle(fmtTokens(state.length), lo != null ? f(lo) : "?", hi != null ? f(hi) : "?",
      isT ? "ms" : "tok/s", estBasis(entry));
    var r = estimates.rows[entry.id], pending = r.basis !== "validated";
    return '<td class="bt-num bt-est' + (pending ? ' bt-est-pending' : '') + '" title="' + escapeHTML(title) + '">≈\u202f' + f(p[metric]) +
      '<small class="bt-est-range">' + f(lo) + '–' + f(hi) + '</small></td>';
  }

  function paperUrl() {
    if (!estimates || !estimates.paper) return null;
    var translated = (estimates.paper_languages || ["en"]).indexOf(S.lang) >= 0;
    return (translated && S.lang !== "en" ? "/" + S.lang : "") + estimates.paper;
  }

  /* ── Charts ──
     The opened row's measured chart is drawn by chartCard() + chartOptions():
     card, title block, legend, axis styling, tooltip and download button.
     Colours keep one meaning: TPS blue, TTFT purple, aggregate TPS orange.
     Long-prompt estimates are not charted: the opened row's calculator
     (calcBox) gives them one length at a time. */
  var BT_COLORS = {
    tps: "#2196F3", ttft: "#7E57C2", agg: "#FF6D00", target: "#555555",
    grid: "#eef0f3", axis: "#525f7a", meets: "#2e7d32", misses: "#d32f2f"
  };

  function rowLabel(entry) {
    var dev = entry.device;
    var par = [];
    if (entry.tp != null && entry.tp !== 1) par.push("TP=" + entry.tp);
    if (entry.dp != null && entry.dp !== 1) par.push("DP=" + entry.dp);
    if (entry.pp != null && entry.pp !== 1) par.push("PP=" + entry.pp);
    if (par.length) dev += " (" + par.join(", ") + ")";
    var parts = [entry.model, dev, entry.quantization, entry.engine];
    if (entry.mtp) parts.push(S.colMtp);
    return parts.join(" · ");
  }

  function swatch(kind, color) {
    if (kind === "line") return '<span class="bt-sw bt-sw-line" style="background:' + color + '"></span>';
    if (kind === "dash") return '<span class="bt-sw bt-sw-dash" style="border-color:' + color + '"></span>';
    if (kind === "band") return '<span class="bt-sw bt-sw-band" style="background:' + color + '"></span>';
    if (kind === "dot") return '<span class="bt-sw bt-sw-dot" style="background:' + color + '"></span>';
    if (kind === "dotted") return '<span class="bt-sw bt-sw-dotted" style="border-color:' + color + '"></span>';
    if (kind === "ring") return '<span class="bt-sw bt-sw-ring" style="border-color:' + color + '"></span>';
    return '<span class="bt-sw bt-sw-target" style="border-color:' + color + '"></span>';
  }

  function chartCard(entry, kind, o) {
    var id = escapeHTML(entry.id) + "-" + kind;
    var h = '<div class="bt-chart-card bt-fam" id="bt-chart-card-' + id + '">';
    h += '<div class="bt-fam-top"><div class="bt-fam-heads">';
    h += '<div class="bt-fam-title">' + escapeHTML(o.title) + "</div>";
    h += '<div class="bt-fam-sub">' + escapeHTML(o.sub) + "</div>";
    h += "</div>";
    h += '<div class="bt-fam-actions">';
    h += '<button type="button" class="bt-fam-dl" data-download="' + id + '" title="' + escapeHTML(S.downloadChart) +
      '" aria-label="' + escapeHTML(S.downloadChart) + '">&#8595; PNG</button></div>';
    h += "</div>";
    h += '<div class="bt-fam-legend">' + o.legend.map(function (l) {
      return '<span class="bt-fam-item' + (l[0] === "target" ? " bt-fam-target" : "") + '">' + swatch(l[0], l[1]) + escapeHTML(l[2]) + "</span>";
    }).join("") + "</div>";
    h += '<div class="bt-fam-canvas"><canvas id="bt-chart-' + id + '"></canvas></div>';
    h += '<div class="bt-fam-footer"><span class="bt-fam-row">' + escapeHTML(rowLabel(entry)) + "</span>";
    h += '<span class="bt-fam-logo-box"><img src="' + (logoPath || "logo.png") + '" alt="OpenZeka" class="bt-fam-logo"></span></div>';
    h += "</div>";
    return h;
  }

  function fontFamily() {
    var c = document.querySelector(".bt-container");
    return (c && getComputedStyle(c).fontFamily) || "sans-serif";
  }

  function axis(title, color, extra) {
    var f = fontFamily();
    var a = {
      grid: { color: BT_COLORS.grid },
      border: { color: "#d5dae1" },
      ticks: { color: color || BT_COLORS.axis, font: { family: f, size: 11 } },
      title: { display: !!title, text: title || "", color: color || BT_COLORS.axis,
               font: { family: f, size: 12, weight: "600" }, padding: { top: 6, bottom: 2 } }
    };
    for (var k in extra) if (extra.hasOwnProperty(k)) a[k] = extra[k];
    return a;
  }

  /* Hover: the nearest plotted point, within a generous radius. Every
     dataset is drawn, so nothing invisible can win the hover and leave the
     tooltip empty. */
  function chartOptions(scales, tooltip, extra) {
    var f = fontFamily();
    var o = {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      layout: { padding: { top: 10, right: 10, bottom: 0, left: 0 } },
      interaction: { mode: "nearest", intersect: false, axis: "xy" },
      scales: scales,
      plugins: {
        legend: { display: false },
        datalabels: { display: false },
        tooltip: {
          backgroundColor: "rgba(26,26,46,0.94)",
          titleFont: { family: f, size: 12, weight: "600" },
          bodyFont: { family: f, size: 12 },
          padding: 8, boxPadding: 4, usePointStyle: true,
          callbacks: tooltip.callbacks,
          filter: tooltip.filter
        }
      }
    };
    for (var k in extra) if (extra.hasOwnProperty(k)) o.plugins[k] = extra[k];
    /* Headroom above the highest point on every y-axis, so no point or value
       label touches the top edge. */
    for (var sk in scales) if (scales.hasOwnProperty(sk) && sk.charAt(0) === "y" && scales[sk].grace == null) scales[sk].grace = "12%";
    return o;
  }

  /* A box heading in the one style every box of the opened row uses. */
  function boxHead(title, sub, tipHtml, link) {
    return '<div class="bt-box-head"><div class="bt-fam-title">' + escapeHTML(title) + (tipHtml ? " " + tip(tipHtml) : "") + "</div>" +
      (sub ? '<div class="bt-fam-sub">' + escapeHTML(sub) + (link ? " · " + link : "") + "</div>" : "") + "</div>";
  }

  /* The speed preview of one table, under it in the same box. */
  function previewBox() {
    return '<div class="bt-detail-preview"><div class="bt-tps-preview-head"><span class="bt-tps-preview-title">' +
      escapeHTML(S.previewRowHeading) + '</span><span class="bt-preview-sub" data-rowsub></span></div>' +
      '<div class="bt-preview-text" data-rowtext></div>' +
      '<p class="bt-preview-note">' + escapeHTML(S.previewPick) + "</p></div>";
  }

  /* The status cell of either table: which target a level misses, not
     PASS/FAIL. */
  function statusCell(ttftOk, tpsOk, tag) {
    var passes = ttftOk && tpsOk, why = [];
    if (!ttftOk) why.push("TTFT");
    if (!tpsOk) why.push("TPS");
    return '<td class="' + (passes ? "bt-detail-pass" : "bt-detail-miss") + '" title="' +
      escapeHTML(passes ? S.targetMet : S.targetNotMet) + '">' +
      (passes ? "✓ " + escapeHTML(S.statusMet) + (tag || "") : "✗ " + why.join(" + ")) + "</td>";
  }

  /* A length as the site writes it: 16K where it is a whole number of K
     (1K = 1,024), otherwise the digits. */
  function lenLabel(n) {
    return n >= 1024 && n % 1024 === 0 ? fmtTokens(n) : fmtInt(n);
  }

  /* What the reader typed, as a token count: 20000, 20 000, 20,000 or 20K
     (K = 1,024, as on the length buttons). null when empty, NaN when it is
     not a number. */
  function parseLen(v) {
    v = String(v == null ? "" : v).replace(/[\s,_\u202f]/g, "").toLowerCase();
    if (!v) return null;
    var k = /k$/.test(v);
    if (k) v = v.slice(0, -1);
    if (!k && /^\d{1,3}(\.\d{3})+$/.test(v)) v = v.replace(/\./g, "");
    if (!/^\d+(\.\d+)?$/.test(v)) return NaN;
    return Math.round(parseFloat(v) * (k ? 1024 : 1));
  }

  /* The estimate at any length (D47 in the estimator's decisions): the
     listed point where the length is one of the Prompt length buttons'
     lengths, otherwise linear interpolation of TTFT and of 1/TPS between
     the estimates written every 2,048 tokens, with the row's range factors
     and the lower TTFT edge never below the measured 128-token TTFT. */
  function estimateAt(entry, n) {
    var r = estimates && estimates.rows[entry.id];
    if (!r || !r.curve) return null;
    var p = estPoint(entry, n);
    if (p) return p;
    var L = estimates.curve_lengths, c = r.curve, last = c.ttft.length - 1;
    if (last < 1 || n < L[0] || n > L[last]) return null;
    var i = 0;
    while (i < last - 1 && L[i + 1] < n) i++;
    var t = (n - L[i]) / (L[i + 1] - L[i]);
    function lin(a) { return a[i] + (a[i + 1] - a[i]) * t; }
    function inv(a) { return 1 / (1 / a[i] + (1 / a[i + 1] - 1 / a[i]) * t); }
    var ttft = lin(c.ttft), tps = inv(c.tps), g = r.range;
    var out = { n: n, ttft_ms: ttft, ttft_lo: Math.max(ttft * g.ttft[0], g.ttft_min), ttft_hi: ttft * g.ttft[1],
      tps: tps, tps_lo: tps * g.tps[0], tps_hi: tps * g.tps[1] };
    if (c.tps_docs) out.tps_docs = inv(c.tps_docs);
    return out;
  }

  /* The length the calculator shows: the reader's own, else the length the
     table is set to, else the shortest estimated length, so an opened row
     starts with an estimate on screen. */
  function calcLen() {
    if (state.calcLen != null) return state.calcLen;
    if (!estimates) return null;
    return state.length > 128 ? state.length : estimates.lengths[0];
  }

  /* The calculator's answer for one length: one line with both estimates
     and their error ranges, pickable for the speed preview like a row of
     the sweep. The targets judge measured levels only, so an estimate is
     neither coloured nor marked against them. */
  function calcResult(entry, n) {
    function msg(t) { return '<p class="bt-calc-msg">' + escapeHTML(t) + "</p>"; }
    if (n == null) return msg(S.calcEmpty);
    if (isNaN(n)) return msg(S.calcInvalid);
    var r = estimates.rows[entry.id], L = estimates.curve_lengths, max = L[r.curve.ttft.length - 1];
    if (n < L[0]) return msg(S.calcTooShort(fmtInt(L[0])));
    if (n > max) return msg(S.calcTooLong(fmtInt(max), max < L[L.length - 1]));
    var p = estimateAt(entry, n);
    if (!p) return msg(S.estNone);
    var docs = entry.mtp && r.docs && p.tps_docs != null;
    function val(k, v, unit, lo, hi, extra) {
      return '<span class="bt-calc-val"><span class="bt-calc-k">' + k + '</span> <strong>≈\u202f' + v + " " + unit +
        '</strong> <small class="bt-calc-range" title="' + escapeHTML(S.estCellTip(lo, hi, unit)) + '">' + lo + "–" + hi + "</small>" + (extra || "") + "</span>";
    }
    return '<div class="bt-calc-res" role="button" tabindex="0" data-tps="' + p.tps + '" data-est-len="' + n +
      '" aria-label="' + escapeHTML(S.previewEstLabel(lenLabel(n))) + '">' +
      '<span class="bt-calc-len">' + escapeHTML(S.calcResult(lenLabel(n))) + "</span>" +
      val("TTFT", fmtInt(p.ttft_ms), "ms", fmtInt(p.ttft_lo), fmtInt(p.ttft_hi)) +
      val("TPS", fmt(p.tps, 1), "tok/s", fmt(p.tps_lo, 1), fmt(p.tps_hi, 1),
        docs ? '<small class="bt-calc-docs">' + escapeHTML(S.estDocsTip(fmt(p.tps_docs, 1))) + "</small>" : "") + "</div>";
  }

  /* The estimate calculator under the measured sweep: the reader asks for a
     prompt length and gets one estimate, instead of a second table. The
     basis and the notes live in the heading's ⓘ; a row the estimator does
     not cover says why in its place. */
  function calcBox(entry) {
    var r = estimates && estimates.rows[entry.id];
    if (!r) return "";
    var out = estimates.output_tokens || 256;
    var head = '<div class="bt-calc-head"><span class="bt-calc-title">' + escapeHTML(S.calcTitle) + "</span>";
    if (r.status === "withheld") {
      return '<div class="bt-calc">' + head + '</div><p class="bt-est-withheld"><strong>' + escapeHTML(S.estWithheld) + ".</strong> " +
        escapeHTML(S.estWhy[r.reason] || "") + "</p></div>";
    }
    if (!r.curve) return "";
    var url = paperUrl();
    var notes = "<p>" + escapeHTML(estBasis(entry)) + "</p>";
    (r.conditions || []).forEach(function (c) { if (S.estIf[c]) notes += "<p>" + escapeHTML(S.estIf[c]) + "</p>"; });
    if (entry.mtp && r.main) notes += "<p>" + escapeHTML(S.estSpecNote(r.main.ratio, r.main.basis === "own") +
      (r.docs ? " " + S.estDocsNote(r.docs.ratio) : "")) + "</p>";
    notes += "<p>" + escapeHTML(S.estNote(out)) + "</p>";
    head += " " + tip(notes) + '<span class="bt-calc-sub">' + escapeHTML(S.calcSub(out)) +
      (url ? ' · <a class="bt-box-link" href="' + escapeHTML(url) + '">' + escapeHTML(S.estPaperLink) + "</a>" : "") + "</span></div>";
    var max = estimates.curve_lengths[r.curve.ttft.length - 1];
    var v = calcLen();
    var id = "bt-calc-" + entry.id.replace(/[^A-Za-z0-9_-]/g, "-");
    var h = '<div class="bt-calc">' + head;
    h += '<form class="bt-calc-form" novalidate><label for="' + id + '">' + escapeHTML(S.calcLabel) + "</label>" +
      '<input id="' + id + '" class="bt-calc-input" type="text" inputmode="numeric" autocomplete="off" spellcheck="false" placeholder="' +
      escapeHTML(S.calcPlaceholder) + '" value="' + (v != null && !isNaN(v) ? escapeHTML(lenLabel(v)) : "") + '">' +
      '<span class="bt-calc-unit">' + escapeHTML(S.calcUnit) + "</span>" +
      '<button type="submit" class="bt-btn bt-calc-go">' + escapeHTML(S.calcGo) + "</button>" +
      '<span class="bt-calc-picks">' + estimates.lengths.filter(function (n) { return n <= max; }).map(function (n) {
        return '<button type="button" class="bt-btn' + (n === v ? " bt-active" : "") + '" data-calc-len="' + n + '">' + escapeHTML(fmtTokens(n)) + "</button>";
      }).join("") + "</span></form>";
    h += '<div class="bt-calc-result" aria-live="polite">' + calcResult(entry, v) + "</div></div>";
    return h;
  }


  /* One definition of "meets the target" per metric, driving every coloured
     cell in both tables as well as Max C. A minimum of 20 tok/s is met by
     exactly 20, and a maximum of 1000 ms is met by exactly 1000, so both
     bounds are inclusive. They used to disagree: a cell could be green while
     its own sweep row read FAIL. */
  function ttftMeets(ttft) {
    return ttft != null && ttft <= config.ttft_threshold_ms;
  }

  function tpsMeets(tps) {
    return tps != null && tps >= config.tps_threshold;
  }

  function meetsTargets(dp) {
    return ttftMeets(dp.ttft_ms) && tpsMeets(dp.tps);
  }

  function getMaxC(entry) {
    var maxC = 0;
    for (var i = 0; i < entry.data_points.length; i++) {
      var dp = entry.data_points[i];
      if (meetsTargets(dp) && dp.c > maxC) maxC = dp.c;
    }
    return maxC;
  }

  function highestTestedC(entry) {
    var c = 0;
    for (var i = 0; i < entry.data_points.length; i++) {
      if (entry.data_points[i].c > c) c = entry.data_points[i].c;
    }
    return c;
  }

  /* ── Capacity: the smaller of two independent estimates ──

     Speed side, unchanged: floor(Max C × usage multiplier).
     Memory side: how many full-length sessions fit in the KV cache. It carries
     no multiplier — chat and agentic differ only in their context length.

     One GPU (or Spark node) stands for all of them, because the weights and
     the cache are split evenly across the run's tp × pp devices; each of the
     dp copies serves its own users, so the result is multiplied by dp. The
     memory tables come from benchmarks.json; the per-model KV sizes are the
     entry's kv_* fields, generated by _tools/kv_geometry.py from the model's
     config.json. The weights are the served checkpoint's size (weights_gb)
     when the row records it, else parameters × bytes per parameter. */

  function deviceBase(device) {
    return String(device).replace(/^\d+×\s*/, "");
  }

  /* Everything the memory side needs that does not depend on context length:
     the KV budget on one device, or the reason there is none. */
  function memoryBudget(entry) {
    var mem = rawData.memory;
    if (!mem || entry.kv_bytes_per_token == null) return { status: "unsupported" };
    var base = deviceBase(entry.device);
    var gb = mem.memory_gb ? mem.memory_gb[base] : null;
    var bpp = mem.weight_bytes_per_param ? mem.weight_bytes_per_param[entry.quantization] : null;
    var params = parseParams(entry.params);
    var measured = entry.weights_gb != null;
    var total = measured ? entry.weights_gb * 1e9 : bpp && params !== null ? params * bpp : null;
    if (!gb || total === null) return { status: "unknown" };
    var tp = entry.tp || 1, pp = entry.pp || 1, dp = entry.dp || 1;
    /* Bytes per stored KV value: 1 = FP8, assumed for every row. An FP8 cache
       is an engine setting, available whatever precision the weights use. */
    var perValue = mem.kv_cache_bytes_per_value || 1;
    var unified = (mem.unified_memory || []).indexOf(base) > -1;
    var alloc = unified ? config.engine_memory_unified : config.engine_memory_discrete;
    /* Both reserves come off the physical memory before the weights do. */
    var budget = gb * 1e9 * alloc * config.weights_kv_share;
    var weights = total / (tp * pp);
    return {
      status: budget - weights > 0 ? "ok" : "weights",
      base: base, gb: gb, alloc: alloc, weights: weights, kv: budget - weights,
      tp: tp, pp: pp, dp: dp, perValue: perValue, measured: measured,
      /* GQA heads divide across TP down to one head per GPU; a cache with no
         kv_heads (MLA and other compressed layouts) is copied to every GPU. */
      split: entry.kv_heads ? Math.min(tp, entry.kv_heads) : 1
    };
  }

  /* One session on one device. The KV cache splits over min(tp, kv_heads);
     single-head index keys cannot split and sit on every GPU; the fixed
     recurrent state of linear-attention layers splits over all tp GPUs and is
     already in the precision the engine keeps it in. */
  function sessionBytes(entry, b, ctx) {
    var kv = (entry.kv_bytes_per_token * ctx + entry.kv_window_bytes) * b.perValue / b.split;
    var copied = (entry.kv_replicated_bytes_per_token || 0) * ctx * b.perValue;
    return (kv + copied) / b.pp + (entry.kv_state_bytes || 0) / (b.tp * b.pp);
  }

  /* The single source for every capacity figure on screen: the cell, its
     title, the sort, the minimum-capacity filters and the row breakdown. */
  function capacity(entry, kind) {
    var maxC = getMaxC(entry);
    var ctx = config[kind + "_context_tokens"];
    var b = memoryBudget(entry);
    var r = {
      kind: kind, maxC: maxC, ctx: ctx, budget: b, window: entry.model_context_length,
      perf: Math.floor(maxC * config[kind + "_multiplier"]),
      mem: null, session: null, limit: "perf",
      ceiling: maxC > 0 && maxC === highestTestedC(entry),
      /* A session longer than the model's own context window cannot be
         served at all, whatever the hardware. */
      tooLong: entry.model_context_length != null && ctx > entry.model_context_length
    };
    if (b.status === "ok") {
      r.session = sessionBytes(entry, b, ctx);
      r.mem = Math.floor(b.kv / r.session) * b.dp;
    }
    if (r.tooLong) {
      r.shown = 0;
      r.limit = "context";
    } else if (r.mem === null) {
      /* No memory figure: the speed estimate stands on its own, and the
         title and breakdown say why. */
      r.shown = r.perf;
    } else {
      r.shown = Math.min(r.perf, r.mem);
      r.limit = r.perf < r.mem ? "perf" : r.mem < r.perf ? "mem" : "tie";
    }
    /* Speed set the figure but the run never failed the targets: the true
       figure is at least this, so the cell marks it with a plus. */
    r.atLeast = r.ceiling && r.limit === "perf";
    return r;
  }

  function getChatUsers(entry) {
    return capacity(entry, "chat").shown;
  }

  function getAgenticUsers(entry) {
    return capacity(entry, "agentic").shown;
  }

  /* 16384 -> "16K", 1048576 -> "1M": the power-of-two convention context
     lengths are quoted in. */
  function fmtTokens(n) {
    if (n >= 1048576 && n % 1048576 === 0) return n / 1048576 + "M";
    if (n >= 1024 && n % 1024 === 0) return n / 1024 + "K";
    return String(n);
  }

  /* Digit groups separated by a thin space, which reads the same in English
     and Turkish — a comma or a dot would each mean a decimal in one of them. */
  function fmtInt(n) {
    return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "\u202f");
  }

  function fmtGB(bytes) {
    var g = bytes / 1e9;
    return g >= 100 ? g.toFixed(0) : g >= 10 ? g.toFixed(1) : g.toFixed(2);
  }

  function limitWhy(r) {
    return r.budget.status === "weights" ? S.whyWeights :
      r.budget.status === "unknown" ? S.whyUnknown : S.whyUnsupported;
  }

  var CAP_ICON = {
    perf: '<path d="M9.5 1 3 9h4.2L6.5 15 13 7H8.8z" fill="currentColor"/>',
    mem: '<rect x="2" y="4.5" width="12" height="7" rx="1" fill="none" stroke="currentColor" stroke-width="1.5"/>' +
      '<path d="M5 11.5V14M8 11.5V14M11 11.5V14M5 2v2.5M8 2v2.5M11 2v2.5" stroke="currentColor" stroke-width="1.4"/>',
    shortctx: '<path d="M8 1.8 15 14.2H1z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/>' +
      '<path d="M8 6.2v3.9M8 11.5v1.1" stroke="currentColor" stroke-width="1.6"/>'
  };

  function capIcon(name, label) {
    return '<svg class="bt-cap-icon bt-cap-' + name + '" viewBox="0 0 16 16" width="16" height="16" role="img" aria-label="' +
      escapeHTML(label) + '">' + CAP_ICON[name] + "</svg>";
  }

  function capIcons(r) {
    var h = "";
    if (r.limit === "perf" || r.limit === "tie") h += capIcon("perf", S.legendPerf);
    if (r.limit === "mem" || r.limit === "tie") h += capIcon("mem", S.legendMem);
    if (r.limit === "context") h += capIcon("shortctx", S.legendShortCtx);
    return h;
  }

  function capTitle(r) {
    var ctx = fmtTokens(r.ctx);
    if (r.limit === "context") return S.capShortCtx(fmtTokens(r.window), ctx);
    var t = r.mem === null ? S.capUnchecked(limitWhy(r)) :
      r.limit === "perf" ? S.capPerf(r.mem, ctx) :
      r.limit === "mem" ? S.capMem(r.perf, ctx) : S.capTie(ctx);
    if (r.ceiling && r.limit !== "mem") t += S.capCeiling(r.maxC);
    return t;
  }

  function capCell(entry, kind) {
    var r = capacity(entry, kind);
    var shown = r.limit === "context" ? '<span class="bt-muted">—</span>' : r.shown + (r.atLeast ? "+" : "");
    return '<td class="bt-num bt-cap" title="' + escapeHTML(capTitle(r)) + '">' + shown + capIcons(r) + "</td>";
  }

  /* The context-window marker only appears once a context length long enough
     to trigger it is chosen, so its legend entry only appears then too. */
  function capLegend(entries) {
    var tooLong = entries.some(function (e) {
      return capacity(e, "chat").tooLong || capacity(e, "agentic").tooLong;
    });
    return '<span class="bt-cap-legend"><span class="bt-cap-legend-lead">' + escapeHTML(S.legendLead) + "</span>" +
      '<span class="bt-cap-legend-item">' + capIcon("perf", S.legendPerf) + escapeHTML(S.legendPerf) + "</span>" +
      '<span class="bt-cap-legend-item">' + capIcon("mem", S.legendMem) + escapeHTML(S.legendMem) + "</span>" +
      (tooLong ? '<span class="bt-cap-legend-item">' + capIcon("shortctx", S.legendShortCtx) +
        escapeHTML(S.legendShortCtx) + "</span>" : "") +
      "</span>";
  }

  /* The explanation, left of the capacity box. The whitepapers site writes one per
     row into the page at build time (a hidden [data-bt-explained] element per
     id), so the text is in the HTML for search engines and agents; the widget
     only moves it into view. A page without them — the openzeka.com embed —
     shows the capacity box alone. */
  /* The row's explanation. The page carries it as static text at the default
     targets (for search engines and /llms-full.txt, from _plugins/visibility.rb)
     plus the sentence templates; the widget rewrites it from those templates
     for the targets and assumptions in force, with the figures in bold. Without
     the templates (an older page) the static text is shown as it is. */
  function explanation(entry) {
    var el = document.querySelector('[data-bt-explained="' + CSS.escape(entry.id) + '"]');
    if (!el) return "";
    var d = sentenceData();
    if (!d) return el.innerHTML;
    var html = '<ul class="bt-explained-list">' +
      explainParts(entry, d).map(function (p) { return "<li>" + p + "</li>"; }).join("") + "</ul>";
    var link = el.querySelector("a");
    if (link && link.parentNode) html += "<p>" + link.parentNode.innerHTML + "</p>";
    return html;
  }

  var sentences;
  function sentenceData() {
    if (sentences !== undefined) return sentences;
    var el = document.querySelector("script[data-bt-sentences]");
    try { sentences = el ? JSON.parse(el.textContent) : null; } catch (e) { sentences = null; }
    if (sentences && !sentences.t) sentences = null;
    return sentences;
  }

  /* Half up on the value as written (its shortest decimal form), digit by
     digit: 30.15 -> 30.2. toFixed() rounds the binary value (30.1), and the
     build's round_half_up() in _plugins/visibility.rb is this function's twin,
     so the text matches the page's static copy. */
  function roundHalfUp(x, dec) {
    var f = Number(x), s = String(Math.abs(f));
    if (s.indexOf("e") > -1) return f.toFixed(dec);
    var parts = s.split("."), whole = parts[0], frac = parts[1] || "", out;
    if (frac.length <= dec) {
      while (frac.length < dec) frac += "0";
      out = dec ? whole + "." + frac : whole;
    } else {
      var digits = (whole + frac.slice(0, dec)).split("").map(Number);
      if (Number(frac.charAt(dec)) >= 5) {
        var i = digits.length - 1;
        for (; i >= 0; i--) {
          if (digits[i] === 9) digits[i] = 0;
          else { digits[i] += 1; break; }
        }
        if (i < 0) digits.unshift(1);
      }
      var n = digits.join("");
      out = dec ? n.slice(0, n.length - dec) + "." + n.slice(n.length - dec) : n;
    }
    return f < 0 && /[1-9]/.test(out) ? "-" + out : out;
  }

  /* A port of num() in _plugins/visibility.rb: Turkish groups with a dot and
     uses a decimal comma; English and Dutch use 1,024 and 1.5. */
  function numL(x, lang, dec) {
    if (x === null || x === undefined) return "";
    var v = !dec ? roundHalfUp(x, 0) : roundHalfUp(x, dec).replace(/\.?0+$/, "");
    var neg = v.charAt(0) === "-";
    if (neg) v = v.slice(1);
    var parts = v.split(".");
    var tr = lang === "tr";
    var whole = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, tr ? "." : ",");
    return (neg ? "-" : "") + whole + (parts[1] ? (tr ? "," : ".") + parts[1] : "");
  }

  /* Templates are site copy; values are escaped, and arrive as HTML. */
  function fillT(t, vars) {
    var out = escapeHTML(t || "");
    for (var k in vars) if (vars.hasOwnProperty(k)) out = out.split("%" + k + "%").join(vars[k]);
    return out;
  }

  function bold(v) { return "<strong>" + escapeHTML(v) + "</strong>"; }

  /* The visible explanation leaves out the long-prompt estimates the
     page's static copy ends with: the estimate table
     beside the sweep already shows them. The static copy keeps them for
     search engines and /llms-full.txt. */
  function explainParts(entry, d) {
    return explainCore(entry, d);
  }

  /* A port of llm_text() in _plugins/visibility.rb without its estimate
     sentences (est_parts) — same sentences, same choices — computed with the
     targets in force. "_set" templates say "your
     chosen speed targets" once either target differs from the file's. */
  function explainCore(entry, d) {
    var t = d.t, lang = d.lang;
    var par = [["TP", entry.tp], ["DP", entry.dp], ["PP", entry.pp]]
      .filter(function (x) { return x[1] != null && x[1] !== 1; })
      .map(function (x) { return x[0] + "=" + x[1]; }).join(", ");
    var c1 = null;
    entry.data_points.forEach(function (p) { if (p.c === 1) c1 = p; });
    var params = lang === "tr" ? String(entry.params).replace(/(\d)\.(\d)/g, "$1,$2") : entry.params;
    var out = [fillT(t.llm_run, {
      model: escapeHTML(entry.model), params: escapeHTML(params), quant: escapeHTML(entry.quantization),
      engine: escapeHTML(entry.engine), device: escapeHTML(entry.device),
      spec: entry.mtp ? escapeHTML(t.llm_spec) : "",
      par: par ? fillT(t.llm_par, { par: escapeHTML(par) }) : "",
      ttft: c1 ? bold(numL(c1.ttft_ms, lang)) : "", tps: c1 ? bold(numL(c1.tps, lang, 1)) : ""
    })];
    var set = config.ttft_threshold_ms !== fileConfig.ttft_threshold_ms ||
      config.tps_threshold !== fileConfig.tps_threshold;
    var sfx = set && t.basis_both_set ? "_set" : "";
    var tv = { ttft_t: bold(numL(config.ttft_threshold_ms, lang)), tps_t: bold(numL(config.tps_threshold, lang, 1)) };
    var ch = capacity(entry, "chat"), ag = capacity(entry, "agentic");
    function n(k) {
      return k.atLeast ? fillT(t.cap_min_n, { n: bold(numL(k.shown, lang)) }) : bold(numL(k.shown, lang));
    }
    if (getMaxC(entry) === 0) {
      out.push(fillT(t["cap_none" + sfx], tv));
      return out;
    }
    var speedOnly = [ch, ag].some(function (k) { return k.limit !== "context" && k.mem === null; });
    var basis = fillT(t[(speedOnly ? "basis_speed" : "basis_both") + sfx], tv);
    if (ag.limit === "context") out.push(fillT(t.cap_chat_only, { basis: basis, chat: n(ch) }));
    else if (ch.shown === ag.shown && ch.atLeast === ag.atLeast) out.push(fillT(t.cap_same, { basis: basis, chat: n(ch) }));
    else out.push(fillT(t.cap_range, { basis: basis, chat: n(ch), agentic: n(ag) }));
    if (ch.atLeast || ag.atLeast) out.push(escapeHTML(t.cap_min));
    var cs = {};
    entry.data_points.forEach(function (p) { cs[p.c] = true; });
    if (Object.keys(cs).length === 1 && cs[1]) out.push(escapeHTML(t.cap_single));
    return out;
  }

  /* The two speed targets as a second header row of the sweep, each under
     the column it judges: the sweep is checked against them, and on a run's
     own page (no targets panel) this is the only place to change them. Same
     config as the panel, so changing either changes both. */
  function sweepTargets() {
    var changed = config.ttft_threshold_ms !== fileConfig.ttft_threshold_ms ||
      config.tps_threshold !== fileConfig.tps_threshold;
    function field(key, min, step, label, unit) {
      return '<input type="number" data-row-target="' + key + '" value="' + shownTarget(key) +
        '" min="' + min + '" step="' + step + '" size="4" inputmode="numeric" aria-label="' + escapeHTML(label) +
        '" title="' + escapeHTML(S.rowTargetDefault(fileConfig[key], unit)) + '">';
    }
    return '<tr class="bt-sweep-targets"><th></th>' +
      /* Each field spans its column with the number centred, so a target sits
         right above that column's figures; the sign sits inside the field. */
      '<th class="bt-sweep-target"><span class="bt-sweep-sign">≤</span>' +
        field("ttft_threshold_ms", 0, 100, S.ttftThreshold, "ms") + "</th>" +
      '<th class="bt-sweep-target"><span class="bt-sweep-sign">≥</span>' +
        field("tps_threshold", 1, 1, S.tpsThreshold, "tok/s") + "</th>" +
      /* The tip gives the defaults; ↺ appears once a target differs. */
      '<th class="bt-sweep-targets-label">← ' + escapeHTML(S.rowTargetsLabel) +
      tip(S.rowTargetsTip(fileConfig.ttft_threshold_ms, fileConfig.tps_threshold)) +
      (changed ? ' <button type="button" class="bt-sweep-reset" title="' + escapeHTML(S.rowTargetsReset) +
        '" aria-label="' + escapeHTML(S.rowTargetsReset) + '">↺</button>' : "") + "</th></tr>";
  }

  /* Applied on Enter or when the field is left, not on every keystroke:
     renderTable() rebuilds the row, which would throw the cursor out of the
     field halfway through typing "1500". Focus is put back afterwards. */
  function wireRowTargets(entry, container) {
    var sel = '.bt-sweep[data-row="' + CSS.escape(entry.id) + '"]';
    var boxes = container.querySelectorAll(sel);
    function refocus(i, q) {
      var nb = container.querySelectorAll(sel)[i];
      var el = nb && nb.querySelector(q);
      if (el) el.focus({ preventScroll: true });
    }
    boxes.forEach(function (box, bi) {
      box.querySelectorAll("input[data-row-target]").forEach(function (input) {
        var key = input.getAttribute("data-row-target");
        function apply() {
          if (!document.contains(input)) return;
          var v = parseFloat(input.value);
          if (isNaN(v) || v < 1 || v !== Math.floor(v)) { input.value = shownTarget(key); return; }
          if (v === config[key]) return;
          setSpeedTarget(container, key, v);
          renderTable(container);
          refocus(bi, '[data-row-target="' + key + '"]');
        }
        input.addEventListener("change", apply);
        input.addEventListener("keydown", function (e) {
          if (e.key === "Enter") { e.preventDefault(); apply(); }
        });
      });
      var reset = box.querySelector(".bt-sweep-reset");
      if (reset) reset.addEventListener("click", function () {
        setSpeedTarget(container, "ttft_threshold_ms", fileConfig.ttft_threshold_ms);
        setSpeedTarget(container, "tps_threshold", fileConfig.tps_threshold);
        renderTable(container);
        refocus(bi, '[data-row-target="ttft_threshold_ms"]');
      });
    });
  }


  /* One speed target changed from inside a row: keep the targets panel's
     field, and its speed preview, in step with it. */
  function setSpeedTarget(container, key, v) {
    config[key] = v;
    var field = container.querySelector("#bt-assump-" + key);
    if (field) field.value = shownTarget(key);
    var body = container.querySelector("#bt-targets-body");
    if (key === "tps_threshold" && body && !body.hidden) startPreview(container);
  }

  function detailPair(entry) {
    var expl = explanation(entry);
    if (!expl) return capBreakdown(entry);
    return '<div class="bt-detail-pair"><div class="bt-detail-pair-col"><div class="bt-explained">' +
      '<div class="bt-capacity-title">' + escapeHTML(S.explainedHeading) + "</div>" + expl + "</div></div>" +
      '<div class="bt-detail-pair-col">' + capBreakdown(entry) + "</div></div>";
  }

  /* A short, plain summary of both capacity cells for the expanded row: the
     figure, which limit set it, what each limit allows, and one sentence of
     context. The method itself is explained on the page, not here. */
  function capBreakdown(entry) {
    var rows = [capacity(entry, "chat"), capacity(entry, "agentic")];
    var b = rows[0].budget;
    var html = '<div class="bt-capacity"><div class="bt-capacity-title">' + escapeHTML(S.capHeading) + "</div>";
    html += '<div class="bt-capacity-grid">';
    rows.forEach(function (r) {
      var label = r.kind === "chat" ? S.capChatRow(fmtTokens(r.ctx)) : S.capAgenticRow(fmtTokens(r.ctx));
      var by = r.limit === "context" ? S.capByContext :
        r.limit === "mem" ? S.capByMem : r.limit === "tie" ? S.capByTie : S.capByPerf;
      var detail = S.capSpeedAllows(r.perf, r.ceiling) + " · " +
        (r.mem === null ? S.capMemNa : S.capMemFits(r.mem));
      html += '<span class="bt-cap-label">' + escapeHTML(label) + "</span>";
      html += '<span class="bt-cap-result" title="' + escapeHTML(capTitle(r)) + '">' +
        "<strong>" + (r.limit === "context" ? "—" : escapeHTML(S.capUsers(r.atLeast ? r.shown + "+" : "~" + r.shown))) + "</strong>" +
        capIcons(r) + ' <span class="bt-cap-by">' + escapeHTML(by) + "</span>" +
        '<span class="bt-cap-detail">' + escapeHTML(detail) + "</span></span>";
    });
    html += "</div>";

    var notes = [];
    if (b.status === "ok") {
      var unit = b.base === "DGX Spark" ? S.unitNode : b.base === "Thor" ? S.unitModule : S.unitGpu;
      notes.push(S.capKvSummary(fmtGB(b.kv), fmtGB(b.weights), unit, b.perValue === 2 ? "BF16" : "FP8"));
      if (!b.measured) notes.push(S.capWeightsEstimated);
    } else {
      notes.push(limitWhy(rows[0]));
      if (b.status === "weights" && !b.measured) notes.push(S.capWeightsEstimated);
    }
    if (rows[0].tooLong || rows[1].tooLong) notes.push(S.capShortCtxLine(fmtTokens(entry.model_context_length)));
    html += notes.map(function (l) { return '<p class="bt-capacity-note">' + escapeHTML(l) + "</p>"; }).join("");
    html += "</div>";
    return html;
  }


  function deriveFilterOptions() {
    var dSet = {}, mSet = {}, qSet = {}, cSet = {};
    for (var i = 0; i < rawData.benchmarks.length; i++) {
      var b = rawData.benchmarks[i];
      dSet[b.device] = true;
      mSet[b.model] = true;
      qSet[b.quantization] = true;
      for (var j = 0; j < b.data_points.length; j++) {
        cSet[b.data_points[j].c] = true;
      }
    }
    allDevices = Object.keys(dSet).sort(function (a, b) {
      return (DEVICE_ORDER[a] != null ? DEVICE_ORDER[a] : 99) -
             (DEVICE_ORDER[b] != null ? DEVICE_ORDER[b] : 99);
    });
    allModels = Object.keys(mSet).sort();
    allQuants = Object.keys(qSet).sort();
    allConcurrency = Object.keys(cSet).map(Number).sort(function (a, b) { return a - b; });
  }

  /* ── UI Construction ── */

  function buildUI(container) {
    container.className = "bt-container";

    if (only) {
      container.innerHTML = '<div class="bt-table-wrap bt-single" id="bt-table-wrap"></div>' +
        '<div class="bt-tooltip" id="bt-tooltip" role="tooltip" hidden></div>';
      wireTooltips(container);
      renderTable(container);
      return;
    }

    var html = "";
    html += '<div class="bt-controls">';
    html += buildTargets();
    html += buildFilters();
    html += "</div>";
    html += '<div class="bt-results-count bt-results-split" id="bt-results-count"></div>';
    html += '<div class="bt-table-wrap" id="bt-table-wrap"></div>';
    html += '<div class="bt-tooltip" id="bt-tooltip" role="tooltip" hidden></div>';

    container.innerHTML = html;

    wireTargets(container);
    wireFilters(container);
    wireTooltips(container);
    wirePreview(container);
    renderTable(container);
  }

  function row(label, tipHtml, body, extraClass) {
    return '<div class="bt-filter-row' + (extraClass ? " " + extraClass : "") + '">' +
      '<span class="bt-filter-label">' + escapeHTML(label) + tip(tipHtml) + "</span>" +
      body + "</div>";
  }

  function buildFilters() {
    var html = '<div class="bt-filters" id="bt-filters">';


    var dev = '<div class="bt-filter-buttons" id="bt-filter-devices">';
    dev += '<button type="button" class="bt-btn bt-active" data-device="__all">' + escapeHTML(S.showAll) + "</button>";
    allDevices.forEach(function (d) {
      dev += '<button type="button" class="bt-btn" data-device="' + escapeHTML(d) + '">' + escapeHTML(d) + "</button>";
    });
    dev += "</div>";
    html += row(S.device, S.tip.fDevice, dev);

    /* Size sits beside the search box rather than on its own row: both answer
       "which models am I looking at", and the two together still fit one row. */
    var mod = '<div class="bt-model-row">';
    mod += '<div class="bt-model-filter">';
    mod += '<input type="text" class="bt-model-search" id="bt-model-search" placeholder="' + escapeHTML(S.searchModels) + '">';
    mod += '<div class="bt-model-list" id="bt-model-list">';
    mod += '<label class="bt-model-option"><input type="checkbox" id="bt-model-all" checked> ' + escapeHTML(S.all) + "</label>";
    allModels.forEach(function (m) {
      mod += '<label class="bt-model-option"><input type="checkbox" class="bt-model-cb" data-model="' + escapeHTML(m) + '" checked> ' + escapeHTML(m) + "</label>";
    });
    mod += "</div></div>";
    mod += '<div class="bt-perf-item"><span class="bt-filter-label bt-inline-label">' +
      escapeHTML(S.minParams) + tip(S.tip.fMinParams) + "</span>" +
      '<div class="bt-slider-group bt-slider-perf"><span class="bt-slider-value" id="bt-min-params-val"></span>' +
      '<input type="range" id="bt-min-params" min="0" max="' + PARAM_SLIDER_STEPS +
      '" value="0" step="1"></div></div>';
    mod += "</div>";
    html += row(S.model, S.tip.fModel, mod);

    var qua = '<div class="bt-filter-buttons" id="bt-filter-quants">';
    qua += '<button type="button" class="bt-btn bt-active" data-quant="__all">' + escapeHTML(S.showAll) + "</button>";
    allQuants.forEach(function (q) {
      qua += '<button type="button" class="bt-btn" data-quant="' + escapeHTML(q) + '">' + escapeHTML(q) + "</button>";
    });
    qua += "</div>";
    html += row(S.quant, S.tip.fQuant, qua);

    var mtp = '<div class="bt-filter-buttons" id="bt-filter-mtp">';
    mtp += '<button type="button" class="bt-btn bt-active" data-mtp="all">' + escapeHTML(S.all) + "</button>";
    mtp += '<button type="button" class="bt-btn" data-mtp="none">' + escapeHTML(S.noMtp) + "</button>";
    mtp += '<button type="button" class="bt-btn" data-mtp="with">' + escapeHTML(S.withMtp) + "</button>";
    mtp += "</div>";
    html += row(S.mtp, S.tip.fMtp, mtp);

    var mea = '<div class="bt-filter-buttons" id="bt-filter-measured">';
    mea += '<button type="button" class="bt-btn bt-active" data-measured="0">' + escapeHTML(S.all) + "</button>";
    MEASURED_WINDOWS.forEach(function (m) {
      mea += '<button type="button" class="bt-btn" data-measured="' + m + '">' + escapeHTML(S.measuredWithin(m)) + "</button>";
    });
    mea += "</div>";
    html += row(S.measured, S.tip.fDate, mea);

    /* Concurrency leads — it frames every number in the table — and the two
       performance sliders read against it, so they share a row. */
    if (estimates) {
      var len = '<div class="bt-filter-buttons" id="bt-filter-length">';
      [128].concat(estimates.lengths).forEach(function (n) {
        len += '<button type="button" class="bt-btn' + (n === state.length ? " bt-active" : "") +
          '" data-len="' + n + '">' + escapeHTML(n === 128 ? S.lengthMeasured : fmtTokens(n)) + "</button>";
      });
      len += "</div>";
      html += row(S.promptLength, S.tip.fLength, len, "bt-filter-row-length");
    }

    var perf = '<div class="bt-filter-row bt-filter-row-perf">';
    perf += '<span class="bt-filter-label">' + escapeHTML(S.concurrency) + tip(S.tip.fConcurrency) + "</span>";
    perf += '<div class="bt-filter-buttons" id="bt-filter-concurrency">';
    allConcurrency.forEach(function (c) {
      perf += '<button type="button" class="bt-btn' + (c === 1 ? " bt-active" : "") +
        '" data-conc="' + c + '">C=' + c + "</button>";
    });
    perf += "</div>";
    if (estimates) perf += '<span class="bt-conc-note" id="bt-conc-note" hidden>' + escapeHTML(S.concDisabled) + "</span>";
    /* label and slider travel together so the row wraps cleanly */
    perf += '<div class="bt-perf-item"><span class="bt-filter-label bt-inline-label">' +
      escapeHTML(S.minTps) + tip(S.tip.fMinTps) + "</span>" +
      '<div class="bt-slider-group bt-slider-perf"><span class="bt-slider-value" id="bt-min-tps-val"></span>' +
      '<input type="range" id="bt-min-tps" min="0" max="300" value="0" step="1"></div></div>';
    perf += '<div class="bt-perf-item"><span class="bt-filter-label bt-inline-label">' +
      escapeHTML(S.maxTtft) + tip(S.tip.fMaxTtft) + "</span>" +
      '<div class="bt-slider-group bt-slider-perf"><span class="bt-slider-value" id="bt-max-ttft-val"></span>' +
      '<input type="range" id="bt-max-ttft" min="100" max="10000" value="10000" step="100"></div></div>';
    perf += "</div>";
    html += perf;

    html += row(S.minChatUsers, S.tip.fMinChat,
      '<div class="bt-slider-group"><span class="bt-slider-value" id="bt-min-chat-val"></span>' +
      '<input type="range" id="bt-min-chat" min="0" max="200" value="0" step="1"></div>');

    html += row(S.minAgenticUsers, S.tip.fMinAgentic,
      '<div class="bt-slider-group"><span class="bt-slider-value" id="bt-min-agentic-val"></span>' +
      '<input type="range" id="bt-min-agentic" min="0" max="100" value="0" step="1"></div>');

    html += '<div class="bt-filter-row bt-reset-row">' +
      '<button type="button" class="bt-reset" id="bt-reset">' + escapeHTML(S.resetFilters) + "</button>" +
      tip(S.tip.reset) + "</div>";

    html += "</div>";
    return html;
  }

  /* Targets sit apart from filters on purpose: filters decide which rows are
     shown, targets decide what counts as acceptable and how capacity is
     estimated. */
  function buildTargets() {
    var html = '<div class="bt-targets" id="bt-targets">';
    html += '<button type="button" class="bt-targets-toggle" id="bt-targets-toggle" aria-expanded="false">' +
      '<span class="bt-arrow">&#9654;</span> ' + escapeHTML(S.targetsHeading) + "</button>";
    html += '<div class="bt-targets-body" id="bt-targets-body" hidden>';
    html += '<p class="bt-targets-intro">' + escapeHTML(S.targetsIntro) + "</p>";
    html += '<div class="bt-targets-group"><div class="bt-targets-group-title">' + escapeHTML(S.groupSpeed) + "</div>";
    html += '<p class="bt-targets-group-intro">' + escapeHTML(S.groupSpeedIntro) + "</p>";
    html += '<div class="bt-targets-grid">';
    html += targetItem(S.ttftThreshold, "ttft_threshold_ms", S.tip.aTtft, "");
    html += targetItem(S.tpsThreshold, "tps_threshold", S.tip.aTps, "");
    html += targetItem(S.chatMultiplier, "chat_multiplier", S.tip.aChat, "");
    html += targetItem(S.agenticMultiplier, "agentic_multiplier", S.tip.aAgentic, "");
    html += "</div>";
    /* The preview streams at the TPS target, so it belongs with the speed
       settings rather than after the memory ones. */
    html += '<div class="bt-tps-preview">';
    html += '<div class="bt-tps-preview-head"><span class="bt-tps-preview-title">' + escapeHTML(S.previewHeading) +
      '</span><span class="bt-preview-sub" id="bt-preview-sub"></span></div>';
    html += '<div class="bt-preview-text" id="bt-preview-text"></div>';
    html += '<p class="bt-preview-note">' + escapeHTML(S.previewDisclaimer) + "</p>";
    html += "</div>";
    html += "</div>";
    html += '<div class="bt-targets-group"><div class="bt-targets-group-title">' + escapeHTML(S.groupMemory) + "</div>";
    html += '<p class="bt-targets-group-intro">' + escapeHTML(S.groupMemoryIntro) + "</p>";
    html += '<div class="bt-targets-grid">';
    html += contextItem(S.chatContext, "chat_context_tokens", S.tip.aChatCtx);
    html += contextItem(S.agenticContext, "agentic_context_tokens", S.tip.aAgenticCtx);
    html += targetItem(S.engineMemDiscrete, "engine_memory_discrete", S.tip.aEngineDiscrete, "");
    html += targetItem(S.engineMemUnified, "engine_memory_unified", S.tip.aEngineUnified, "");
    html += targetItem(S.weightsKvShare, "weights_kv_share", S.tip.aShare, "");
    html += "</div></div>";
    html += "</div>";
    html += "</div>";
    return html;
  }

  /* A millisecond target and a tokens-per-second target are whole positive
     counts; the multipliers are genuinely fractional (1.5 by default). */
  var WHOLE_NUMBER_TARGETS = { ttft_threshold_ms: true, tps_threshold: true };

  /* Stored as fractions (0.95) because that is how an engine takes them, and
     shown as percentages (95) because that is how a person reads them. */
  var PERCENT_TARGETS = { engine_memory_discrete: true, engine_memory_unified: true, weights_kv_share: true };

  var NUMBER_TARGETS = ["ttft_threshold_ms", "tps_threshold", "chat_multiplier", "agentic_multiplier",
    "engine_memory_discrete", "engine_memory_unified", "weights_kv_share"];
  var CONTEXT_TARGETS = ["chat_context_tokens", "agentic_context_tokens"];

  /* Powers of two, the sizes context lengths are actually configured in. A
     free number would invite values no deployment uses. */
  var CONTEXT_CHOICES = [4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288, 1048576];

  function shownTarget(key) {
    return PERCENT_TARGETS[key] ? String(Math.round(config[key] * 1000) / 10) : String(config[key]);
  }

  function targetItem(label, key, tipHtml, extra) {
    var whole = WHOLE_NUMBER_TARGETS[key] || PERCENT_TARGETS[key];
    return '<div class="bt-target-item">' +
      '<label for="bt-assump-' + key + '">' + escapeHTML(label) + tip(tipHtml) + "</label>" +
      '<input type="number" id="bt-assump-' + key + '" value="' + shownTarget(key) +
      '" step="' + (whole ? "1" : "0.1") + '" min="' + (whole ? "1" : "0") + '"' +
      (PERCENT_TARGETS[key] ? ' max="100"' : "") +
      (whole ? ' inputmode="numeric"' : "") + ">" +
      extra + "</div>";
  }

  function contextItem(label, key, tipHtml) {
    var choices = CONTEXT_CHOICES.slice();
    if (choices.indexOf(config[key]) === -1) choices.push(config[key]);
    choices.sort(function (a, b) { return a - b; });
    var html = '<div class="bt-target-item">' +
      '<label for="bt-assump-' + key + '">' + escapeHTML(label) + tip(tipHtml) + "</label>" +
      '<select id="bt-assump-' + key + '">';
    choices.forEach(function (n) {
      html += '<option value="' + n + '"' + (n === config[key] ? " selected" : "") + ">" +
        fmtTokens(n) + " (" + fmtInt(n) + ")</option>";
    });
    return html + "</select></div>";
  }

  /* ── Wiring ── */

  function wireTargets(container) {
    var toggle = container.querySelector("#bt-targets-toggle");
    var body = container.querySelector("#bt-targets-body");
    toggle.addEventListener("click", function () {
      var open = body.hidden;
      body.hidden = !open;
      toggle.classList.toggle("bt-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      /* the preview only animates while it is on screen */
      if (open) startPreview(container); else stopPreview();
    });

    NUMBER_TARGETS.forEach(function (key) {
      var input = container.querySelector("#bt-assump-" + key);
      input.addEventListener("input", function () {
        var v = parseFloat(input.value);
        if (isNaN(v)) return;
        if (PERCENT_TARGETS[key]) {
          if (v <= 0 || v > 100) return;
          v = v / 100;
        } else if (WHOLE_NUMBER_TARGETS[key]) {
          if (v < 1 || v !== Math.floor(v)) return;
        } else if (v < 0) {
          return;
        }
        config[key] = v;
        renderTable(container);
      });
      /* Snap the field back once the reader leaves it, so it can never sit
         there showing a number the table is not actually using. */
      input.addEventListener("change", function () {
        if (input.value !== shownTarget(key)) input.value = shownTarget(key);
      });
    });

    CONTEXT_TARGETS.forEach(function (key) {
      var select = container.querySelector("#bt-assump-" + key);
      select.addEventListener("change", function () {
        config[key] = parseInt(select.value, 10);
        renderTable(container);
      });
    });
  }

  function syncSliderLabels(container) {
    var c = curC();
    var tps = container.querySelector("#bt-min-tps").value;
    var ttft = parseInt(container.querySelector("#bt-max-ttft").value, 10);
    container.querySelector("#bt-min-tps-val").textContent = tps + S.atC(c);
    container.querySelector("#bt-max-ttft-val").textContent =
      (ttft >= 10000 ? S.noLimit : ttft + " ms") + S.atC(c);
    container.querySelector("#bt-min-chat-val").textContent =
      container.querySelector("#bt-min-chat").value + " " + S.users;
    container.querySelector("#bt-min-agentic-val").textContent =
      container.querySelector("#bt-min-agentic").value + " " + S.users;
    var pIdx = parseInt(container.querySelector("#bt-min-params").value, 10);
    container.querySelector("#bt-min-params-val").textContent =
      pIdx <= 0 ? S.paramsAll : "≥ " + formatThreshold(sliderToParams(pIdx));
  }

  function wireButtonGroup(container, attr, stateKey) {
    var selector = "[data-" + attr + "]";
    var buttons = container.querySelectorAll(selector);
    var allBtn = container.querySelector(selector + "[data-" + attr + '="__all"]');

    function paint() {
      buttons.forEach(function (b) { b.classList.remove("bt-active"); });
      if (state[stateKey].length === 0) {
        if (allBtn) allBtn.classList.add("bt-active");
      } else {
        state[stateKey].forEach(function (v) {
          var el = container.querySelector(selector + "[data-" + attr + '="' + CSS.escape(v) + '"]');
          if (el) el.classList.add("bt-active");
        });
      }
    }

    if (allBtn) {
      allBtn.addEventListener("click", function () {
        state[stateKey] = [];
        paint();
        renderTable(container);
      });
    }

    buttons.forEach(function (btn) {
      if (btn.getAttribute("data-" + attr) === "__all") return;
      btn.addEventListener("click", function () {
        var val = btn.getAttribute("data-" + attr);
        var idx = state[stateKey].indexOf(val);
        if (idx > -1) state[stateKey].splice(idx, 1);
        else state[stateKey].push(val);
        paint();
        renderTable(container);
      });
    });

    return paint;
  }

  function wireFilters(container) {
    repaint.device = wireButtonGroup(container, "device", "devices");
    repaint.quant = wireButtonGroup(container, "quant", "quants");

    var searchInput = container.querySelector("#bt-model-search");
    var modelList = container.querySelector("#bt-model-list");
    var allCb = container.querySelector("#bt-model-all");
    var modelCbs = container.querySelectorAll(".bt-model-cb");

    searchInput.addEventListener("input", function () {
      var term = searchInput.value.toLowerCase();
      modelList.querySelectorAll(".bt-model-option").forEach(function (label) {
        if (label.querySelector("#bt-model-all")) { label.style.display = ""; return; }
        label.style.display = term === "" || label.textContent.toLowerCase().indexOf(term) > -1 ? "" : "none";
      });
    });

    /* "All" is a select-all / clear-all toggle. Unchecking it empties the
       selection so the user can then tick just the models they want. */
    allCb.addEventListener("change", function () {
      var checked = allCb.checked;
      modelCbs.forEach(function (cb) { cb.checked = checked; });
      renderTable(container);
    });

    modelCbs.forEach(function (cb) {
      cb.addEventListener("change", function () {
        var allChecked = true;
        modelCbs.forEach(function (c) { if (!c.checked) allChecked = false; });
        allCb.checked = allChecked;
        renderTable(container);
      });
    });

    container.querySelectorAll("[data-mtp]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        container.querySelectorAll("[data-mtp]").forEach(function (b) { b.classList.remove("bt-active"); });
        btn.classList.add("bt-active");
        state.mtp = btn.getAttribute("data-mtp");
        renderTable(container);
      });
    });

    container.querySelectorAll("[data-measured]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.measured = +btn.getAttribute("data-measured");
        paintMeasured(container);
        renderTable(container);
      });
    });

    container.querySelectorAll("[data-conc]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        container.querySelectorAll("[data-conc]").forEach(function (b) { b.classList.remove("bt-active"); });
        btn.classList.add("bt-active");
        state.concurrency = parseInt(btn.getAttribute("data-conc"), 10);
        syncSliderLabels(container);
        renderTable(container);
      });
    });

    container.querySelectorAll("[data-len]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.length = parseInt(btn.getAttribute("data-len"), 10);
        /* the opened row's calculator follows the length chosen here */
        state.calcLen = null;
        paintLength(container);
        syncSliderLabels(container);
        renderTable(container);
      });
    });

    ["#bt-min-tps", "#bt-max-ttft", "#bt-min-chat", "#bt-min-agentic", "#bt-min-params"].forEach(function (sel) {
      container.querySelector(sel).addEventListener("input", function () {
        syncSliderLabels(container);
        renderTable(container);
      });
    });

    container.querySelector("#bt-reset").addEventListener("click", function () {
      resetAll(container);
    });

    syncSliderLabels(container);
  }

  /* The length buttons, and the concurrency buttons they override: an
     estimate is for one user, so concurrency is set aside, not mixed in. */
  function paintLength(container) {
    container.querySelectorAll("[data-len]").forEach(function (b) {
      b.classList.toggle("bt-active", b.getAttribute("data-len") === String(state.length));
    });
    var est = estMode();
    container.querySelectorAll("[data-conc]").forEach(function (b) {
      b.disabled = est;
      b.classList.toggle("bt-disabled", est);
    });
    var note = container.querySelector("#bt-conc-note");
    if (note) note.hidden = !est;
  }

  function paintMeasured(container) {
    container.querySelectorAll("[data-measured]").forEach(function (b) {
      b.classList.toggle("bt-active", +b.getAttribute("data-measured") === state.measured);
    });
  }

  /* One reset for everything. A separate "reset assumptions" action would make
     the user reason about which of two buttons they need. */
  function resetAll(container) {
    state.devices = [];
    state.quants = [];
    state.mtp = "all";
    state.measured = 0;
    paintMeasured(container);
    state.concurrency = 1;
    state.length = 128;
    paintLength(container);
    repaint.device();
    repaint.quant();

    container.querySelectorAll("[data-mtp]").forEach(function (b) {
      b.classList.toggle("bt-active", b.getAttribute("data-mtp") === "all");
    });
    container.querySelectorAll("[data-conc]").forEach(function (b) {
      b.classList.toggle("bt-active", b.getAttribute("data-conc") === "1");
    });

    container.querySelector("#bt-model-search").value = "";
    container.querySelector("#bt-model-all").checked = true;
    container.querySelectorAll(".bt-model-cb").forEach(function (cb) { cb.checked = true; });
    container.querySelectorAll(".bt-model-option").forEach(function (l) { l.style.display = ""; });

    container.querySelector("#bt-min-tps").value = 0;
    container.querySelector("#bt-max-ttft").value = 10000;
    container.querySelector("#bt-min-chat").value = 0;
    container.querySelector("#bt-min-agentic").value = 0;
    container.querySelector("#bt-min-params").value = 0;

    resetConfig();
    NUMBER_TARGETS.forEach(function (k) {
      container.querySelector("#bt-assump-" + k).value = shownTarget(k);
    });
    CONTEXT_TARGETS.forEach(function (k) {
      container.querySelector("#bt-assump-" + k).value = String(config[k]);
    });

    /* The preview is driven by the TPS input, not by config, so it has to be
       told the value changed — otherwise it keeps streaming at the old rate
       and the panel looks like it did not reset. */
    if (container.querySelector("#bt-targets-body").hidden) stopPreview();
    else startPreview(container);

    expanded = {};
    syncSliderLabels(container);
    renderTable(container);
  }

  /* ── Tooltips ── */

  function wireTooltips(container) {
    var tipEl = container.querySelector("#bt-tooltip");
    var openBtn = null;
    /* Touch browsers send a synthetic mouseover before the click, so by the
       time the click lands the bubble is already open and a plain toggle would
       close what the tap was meant to open. Only a second tap should close. */
    var openedByTap = false;

    function show(btn) {
      tipEl.innerHTML = btn.getAttribute("data-tip");
      tipEl.hidden = false;
      /* Positioned against the viewport rather than the container: the
         container is not a positioned ancestor, so absolute coordinates
         resolved against something further up the tree and the bubble landed
         well above the icon. */
      var r = btn.getBoundingClientRect();
      var w = tipEl.offsetWidth, h = tipEl.offsetHeight;
      var left = Math.min(Math.max(8, r.left), window.innerWidth - w - 8);
      var top = r.bottom + 8;
      /* flip above the icon when there is no room below */
      if (top + h > window.innerHeight - 8 && r.top - h - 8 > 0) top = r.top - h - 8;
      tipEl.style.left = left + "px";
      tipEl.style.top = top + "px";
      openBtn = btn;
    }

    function hide() {
      tipEl.hidden = true;
      openBtn = null;
      openedByTap = false;
    }

    /* The bubble is position:fixed, so it does not travel with the page. A
       tooltip held open by keyboard focus or a tap would sit still while its
       icon scrolled away, so re-anchor it — and drop it once the icon leaves
       the viewport, where there is nothing left to point at. */
    var reanchorQueued = false;
    function reanchor() {
      if (!openBtn || tipEl.hidden || reanchorQueued) return;
      reanchorQueued = true;
      requestAnimationFrame(function () {
        reanchorQueued = false;
        if (!openBtn || tipEl.hidden) return;
        var r = openBtn.getBoundingClientRect();
        if (r.bottom < 0 || r.top > window.innerHeight) { hide(); return; }
        show(openBtn);
      });
    }
    /* capture, so a scroll inside the table wrapper counts too */
    window.addEventListener("scroll", reanchor, { capture: true, passive: true });
    window.addEventListener("resize", reanchor);

    /* Tap toggles on touch devices; hover and keyboard focus cover the rest. */
    container.addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest(".bt-tip") : null;
      if (btn) {
        e.preventDefault();
        e.stopPropagation();
        if (openBtn === btn && openedByTap) hide();
        else { show(btn); openedByTap = true; }
        return;
      }
      if (!e.target.closest || !e.target.closest("#bt-tooltip")) hide();
    });

    container.addEventListener("mouseover", function (e) {
      var btn = e.target.closest ? e.target.closest(".bt-tip") : null;
      if (btn && openBtn !== btn) { show(btn); openedByTap = false; }
    });
    container.addEventListener("mouseout", function (e) {
      var btn = e.target.closest ? e.target.closest(".bt-tip") : null;
      if (btn && openBtn === btn) hide();
    });
    container.addEventListener("focusin", function (e) {
      if (e.target.classList && e.target.classList.contains("bt-tip")) show(e.target);
    });
    container.addEventListener("focusout", function (e) {
      if (e.target.classList && e.target.classList.contains("bt-tip")) hide();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") hide();
    });
  }

  /* ── TPS speed preview ── */

  function wirePreview(container) {
    container.querySelector("#bt-assump-tps_threshold").addEventListener("input", function () {
      if (!container.querySelector("#bt-targets-body").hidden) startPreview(container);
    });
  }

  function startPreview(container) {
    /* config, not the input: a half-typed or rejected value would otherwise
       demonstrate a speed the table is not using. */
    var v = config.tps_threshold;
    var sub = container.querySelector("#bt-preview-sub");
    var el = container.querySelector("#bt-preview-text");
    /* A target of zero means no speed to demonstrate: stop rather than
       silently substituting some other rate. */
    if (isNaN(v) || v <= 0) {
      stopStream(el);
      sub.textContent = S.previewStopped;
      el.textContent = "";
      el.classList.remove("bt-streaming");
      return;
    }
    sub.textContent = S.previewSubtitle(Math.round(v * 10) / 10);
    stream(el, v);
  }

  function stopPreview() {
    stopStream(document.querySelector("#bt-preview-text"));
  }

  function stopStream(el) {
    if (!el) return;
    if (el.btTimer) { clearTimeout(el.btTimer); el.btTimer = null; }
    el.classList.remove("bt-streaming");
  }

  /* Speed preview inside an expanded row. It plays the picked sweep row or
     the calculator's estimate; it opens on an estimate the reader asked
     for, else on the concurrency the table is showing. */
  function wireRowPreview(entry, container) {
    var any = container.querySelector('.bt-sweep[data-row="' + CSS.escape(entry.id) + '"]');
    if (!any) return;
    var box = any.closest(".bt-od-box");
    var textEl = box.querySelector("[data-rowtext]");
    var subEl = box.querySelector("[data-rowsub]");
    if (!textEl || !subEl) return;

    function pick(el) {
      box.querySelectorAll("tr.bt-dp-row, .bt-calc-res").forEach(function (r) { r.classList.remove("bt-dp-active"); });
      el.classList.add("bt-dp-active");
      var tps = parseFloat(el.getAttribute("data-tps"));
      var len = el.getAttribute("data-est-len");
      /* The same figure, to the same decimals, as the picked row's TPS cell
         or the estimate, in a chip framed like it: the link is visible. */
      subEl.textContent = len ? S.previewEstSub(lenLabel(parseInt(len, 10)), "≈ " + fmt(tps, 1)) :
        S.previewRowSub(el.getAttribute("data-c"), fmt(tps, 2));
      /* Match the colour of the measured TPS it came from, so the heading
         does not read as approval of a speed the table just marked amber.
         An estimate is not judged against the targets. */
      subEl.classList.toggle("bt-sub-miss", !len && !tpsMeets(tps));
      if (isNaN(tps) || tps <= 0) { stopStream(textEl); textEl.textContent = ""; return; }
      stream(textEl, tps);
    }

    function wire(el) {
      el.addEventListener("click", function () { pick(el); });
      el.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " " || e.key === "Spacebar") { e.preventDefault(); pick(el); }
      });
    }
    box.querySelectorAll("tr.bt-dp-row").forEach(wire);

    var form = box.querySelector(".bt-calc-form");
    if (form) {
      var input = form.querySelector(".bt-calc-input");
      var res = box.querySelector(".bt-calc-result");
      var run = function () {
        var n = parseLen(input.value);
        state.calcLen = n == null || isNaN(n) ? null : n;
        form.querySelectorAll("[data-calc-len]").forEach(function (b) {
          b.classList.toggle("bt-active", parseInt(b.getAttribute("data-calc-len"), 10) === n);
        });
        res.innerHTML = calcResult(entry, n);
        var el = res.querySelector(".bt-calc-res");
        if (el) { wire(el); pick(el); }
      };
      form.addEventListener("submit", function (e) { e.preventDefault(); run(); });
      form.querySelectorAll("[data-calc-len]").forEach(function (b) {
        b.addEventListener("click", function () { input.value = b.textContent; run(); });
      });
    }

    /* The estimate shown by default (1K) is not played: the preview opens on
       it only when the reader asked for a length, here or with the Prompt
       length buttons. */
    var calcEl = box.querySelector(".bt-calc-res"), start = null;
    if (calcEl) wire(calcEl);
    if (calcEl && (state.calcLen != null || estMode())) start = calcEl;
    else box.querySelectorAll("tr.bt-dp-row").forEach(function (tr) {
      if (tr.getAttribute("data-c") === String(state.concurrency)) start = tr;
    });
    if (!start) start = box.querySelector("tr.bt-dp-row");
    if (start) pick(start);
  }


  /* One emitted piece is a whole word, but this page defines a token as
     roughly three quarters of a word, so a word is about 1.33 tokens.
     Releasing words at the token rate ran a third too fast. */
  var WORDS_PER_TOKEN = 0.75;

  /* Approximate token streaming: chop the sample into word-sized pieces and
     reveal them at the selected rate, in an endless loop: at its end the
     sample starts again as the next paragraph, so the box never empties.
     Not a real tokenizer — but the average rate it plays at is the rate on
     the label. */
  function stream(el, tps) {
    stopStream(el);
    /* Every filter, sort or target change rebuilds the table markup, which
       detaches the preview box of any expanded row. Without this guard the
       timer chain below keeps running against that orphaned node for the life
       of the page — one more chain per re-render, none ever collected. */
    if (!document.contains(el)) return;
    var pieces = S.sampleText.match(/\S+\s*/g) || [];
    var wordsPerSec = tps * WORDS_PER_TOKEN;
    if (!(wordsPerSec > 0) || !pieces.length) return;
    var interval = 1000 / wordsPerSec;

    /* Show the first word at once, then time everything after it, so the box
       never sits blank waiting for the first tick at low rates. */
    el.textContent = pieces[0];
    el.classList.add("bt-streaming");
    var i = 1;
    var base = 1;
    var t0 = Date.now();

    function step() {
      /* Same reason as above: the node may have been replaced since the last
         tick, and this is the only place that can notice. */
      if (!document.contains(el)) { el.btTimer = null; return; }
      /* Release however many words the elapsed time has earned, rather than a
         fixed count per tick. A whole number of words against a 16 ms floor
         snapped the rate to multiples of 62.5/s — 70 tok/s played at 125.
         Reading the clock also self-corrects when the browser throttles
         timers, and the cap drops the backlog of a backgrounded tab instead
         of dumping it. */
      var due = base + Math.floor((Date.now() - t0) / 1000 * wordsPerSec);
      if (due > i + 240) { base -= due - i - 240; due = i + 240; }
      while (i < due) {
        var k = i % pieces.length;
        if (k === 0) {
          /* The sample starts again as a new paragraph. The node keeps at
             most about two rounds: the box only shows the tail. */
          if (el.textContent.length > 2 * S.sampleText.length) el.textContent = el.textContent.slice(S.sampleText.length);
          el.textContent += "\n\n";
        }
        el.textContent += pieces[k];
        i++;
      }
      /* the box is a fixed size, so follow the tail instead of growing */
      el.scrollTop = el.scrollHeight;
      el.btTimer = setTimeout(step, Math.max(16, interval));
    }
    el.btTimer = setTimeout(step, Math.max(16, interval));
  }

  /* ── Filtering ── */

  function getFilteredEntries(container) {
    if (only) return rawData.benchmarks.filter(function (e) { return e.id === only; });
    var minTps = parseInt(container.querySelector("#bt-min-tps").value, 10);
    var maxTtft = parseInt(container.querySelector("#bt-max-ttft").value, 10);
    var minChat = parseInt(container.querySelector("#bt-min-chat").value, 10);
    var minAgentic = parseInt(container.querySelector("#bt-min-agentic").value, 10);
    var minParams = sliderToParams(parseInt(container.querySelector("#bt-min-params").value, 10));

    /* "All" checked means no model filter at all. Once it is off we filter to
       exactly the ticked models — including when that is none, which must show
       an empty table rather than every row. */
    var allCb = container.querySelector("#bt-model-all");
    var modelCbs = container.querySelectorAll(".bt-model-cb");
    var filterByModel = !allCb.checked;
    var selectedModels = [];
    if (filterByModel) {
      modelCbs.forEach(function (cb) {
        if (cb.checked) selectedModels.push(cb.getAttribute("data-model"));
      });
    }

    return rawData.benchmarks.filter(function (entry) {
      if (state.devices.length > 0 && state.devices.indexOf(entry.device) === -1) return false;
      if (state.quants.length > 0 && state.quants.indexOf(entry.quantization) === -1) return false;
      if (filterByModel && selectedModels.indexOf(entry.model) === -1) return false;
      var ep = parseParams(entry.params);
      if (minParams > 0 && ep !== null && ep < minParams) return false;
      if (state.mtp === "none" && entry.mtp) return false;
      if (state.mtp === "with" && !entry.mtp) return false;
      if (state.measured && !measuredWithin(entry, state.measured)) return false;

      var tps = shown(entry, "tps");
      var ttft = shown(entry, "ttft_ms");
      /* A row with no estimate at the chosen length stays listed (as a dash)
         unless a speed filter is set, which it could not be judged against. */
      if (tps === null) {
        if (!estMode() || minTps > 0 || maxTtft < 10000) return false;
      } else {
        if (tps < minTps) return false;
        if (ttft !== null && maxTtft < 10000 && ttft > maxTtft) return false;   /* 10000 = no limit */
      }

      if (getChatUsers(entry) < minChat) return false;
      if (getAgenticUsers(entry) < minAgentic) return false;

      return true;
    });
  }

  /* The Intelligence Index is null for models ai-leaderboard.dev does not
     track, or has too few scores for. Render that as the same em dash the
     TP/DP/PP columns use for "not applicable", rather than a 0 that would sort
     and read as a real score. */
  function idxCell(v) {
    return v == null ? '<span class="bt-muted">—</span>' : fmt(v, 1);
  }

  /* The benchmark date ("measured": YYYY-MM-DD, or YYYY-MM where only the
     month is known). A month-only date counts as its last day, so a window
     never drops a run that may lie inside it. */
  var MEASURED_WINDOWS = [1, 3, 6, 12];
  function measuredEnd(entry) {
    var m = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(entry.measured || "");
    if (!m) return null;
    return m[3] ? new Date(+m[1], +m[2] - 1, +m[3], 23, 59, 59) : new Date(+m[1], +m[2], 0, 23, 59, 59);
  }
  function measuredWithin(entry, months) {
    var end = measuredEnd(entry);
    if (!end) return false;
    var cut = new Date(); cut.setMonth(cut.getMonth() - months);
    return end >= cut;
  }
  function dateCell(entry) {
    var d = entry.measured;
    if (!d) return '<td class="bt-num bt-date bt-muted" title="' + escapeHTML(S.measuredUnknown) + '">—</td>';
    return '<td class="bt-num bt-date" title="' + escapeHTML(S.measuredOn(d)) + '">' + escapeHTML(d.slice(0, 7)) + "</td>";
  }

  /* ── Rendering ── */

  function renderTable(container) {
    var entries = getFilteredEntries(container);

    entries.sort(function (a, b) {
      var va, vb;
      if (sortCol === "tps") {
        va = shown(a, "tps");
        vb = shown(b, "tps");
        if (va === null) va = -1;
        if (vb === null) vb = -1;
      } else if (sortCol === "ttft") {
        va = shown(a, "ttft_ms");
        vb = shown(b, "ttft_ms");
        if (va === null) va = 99999;
        if (vb === null) vb = 99999;
      } else if (sortCol === "params") {
        va = parseParams(a.params); vb = parseParams(b.params);
        if (va === null) va = -1;
        if (vb === null) vb = -1;
      } else if (sortCol === "intelligence_index") {
        /* Null means no score is available, which is not the
           same as zero. Sink those rows to the bottom in both directions, so
           flipping the sort never parks the blanks at the top. */
        va = a[sortCol]; vb = b[sortCol];
        if (va == null && vb == null) return 0;
        if (va == null) return 1;
        if (vb == null) return -1;
      } else if (sortCol === "measured") {
        /* ISO dates sort as strings; undated rows sink in both directions. */
        va = a.measured; vb = b.measured;
        if (!va && !vb) return 0;
        if (!va) return 1;
        if (!vb) return -1;
        return sortDir === "asc" ? va.localeCompare(vb) : vb.localeCompare(va);
      } else if (sortCol === "maxc") {
        va = getMaxC(a); vb = getMaxC(b);
      } else if (sortCol === "chat") {
        va = getChatUsers(a); vb = getChatUsers(b);
      } else if (sortCol === "agentic") {
        va = getAgenticUsers(a); vb = getAgenticUsers(b);
      } else if (sortCol === "tp") {
        va = a.tp || 0; vb = b.tp || 0;
      } else if (sortCol === "dp") {
        va = a.dp || 0; vb = b.dp || 0;
      } else if (sortCol === "pp") {
        va = a.pp || 0; vb = b.pp || 0;
      } else if (sortCol === "device") {
        va = DEVICE_ORDER[a.device] != null ? DEVICE_ORDER[a.device] : 99;
        vb = DEVICE_ORDER[b.device] != null ? DEVICE_ORDER[b.device] : 99;
      } else {
        va = a[sortCol] || ""; vb = b[sortCol] || "";
        return sortDir === "asc"
          ? String(va).localeCompare(String(vb))
          : String(vb).localeCompare(String(va));
      }
      return sortDir === "asc" ? va - vb : vb - va;
    });

    var countEl = container.querySelector("#bt-results-count");
    if (countEl) {
      countEl.innerHTML = '<span class="bt-count"><span class="bt-count-label">' + escapeHTML(S.matching) + "</span> " +
        S.matchingCount(entries.length, rawData.benchmarks.length) + "</span>" + capLegend(entries) +
        (estMode() ? '<span class="bt-est-mode-note">' + escapeHTML(S.estModeNote(fmtTokens(state.length))) + "</span>" : "");
    }

    var wrap = container.querySelector("#bt-table-wrap");
    if (entries.length === 0) {
      wrap.innerHTML = '<div class="bt-empty">' + escapeHTML(S.noMatch) + "</div>";
      return;
    }

    var c = curC();
    var est = estMode();
    var lenTxt = fmtTokens(state.length);
    var cols = [
      { key: "measured",     label: S.colDate,    t: S.tip.date,    sortable: true,  num: true },
      { key: "model",        label: S.colModel,   t: S.tip.model,   sortable: true,  num: false, left: true },
      { key: "params",       label: S.colParams,  t: S.tip.params,  sortable: true,  num: true },
      { key: "intelligence_index", label: S.colIntel, t: S.tip.intel, sortable: true, num: true },
      { key: "device",       label: S.colDevice,  t: S.tip.device,  sortable: true,  num: false, left: true },
      { key: "quantization", label: S.colQuant,   t: S.tip.quant,   sortable: true,  num: false },
      { key: "tps",          label: S.colTps + (est ? S.estColSuffix(lenTxt) : " @ C=" + c),  t: est ? S.tip.estTps : S.tip.tps,  sortable: true, num: true, est: est },
      { key: "ttft",         label: S.colTtft + (est ? S.estColSuffix(lenTxt) : " @ C=" + c), t: est ? S.tip.estTtft : S.tip.ttft, sortable: true, num: true, est: est },
      { key: "maxc",         label: S.colMaxC,    t: S.tip.maxc,    sortable: true,  num: true, at128: est },
      { key: "chat",         label: S.colChat,    t: S.tip.chat,    sortable: true,  num: true, at128: est },
      { key: "agentic",      label: S.colAgentic, t: S.tip.agentic, sortable: true,  num: true, at128: est },
      { key: "tp",           label: S.colTp,      t: S.tip.par,     sortable: true,  num: true  },
      { key: "dp",           label: S.colDp,      t: S.tip.par,     sortable: true,  num: true  },
      { key: "pp",           label: S.colPp,      t: S.tip.par,     sortable: true,  num: true  },
      { key: "engine",       label: S.colEngine,  t: S.tip.engine,  sortable: true,  num: false, left: true },
      { key: "mtp",          label: S.colMtp,     t: S.tip.mtp,     sortable: true,  num: false },
      { key: "expand",       label: "",           t: null,          sortable: false, num: false }
    ];

    var html = '<table class="bt-table"><thead><tr>';
    cols.forEach(function (col, i) {
      var classes = [];
      if (col.sortable) {
        classes.push("bt-sortable");
        if (sortCol === col.key) classes.push(sortDir === "asc" ? "bt-sorted-asc" : "bt-sorted-desc");
      } else {
        classes.push("bt-no-sort");
      }
      if (col.num) classes.push("bt-th-num");
      /* The four columns whose values are names, not numbers. Flagged on the
         column definition rather than matched by position, so reordering the
         table cannot silently re-align the wrong column. */
      if (col.left) classes.push("bt-th-left");
      if (col.est) classes.push("bt-th-est");
      html += '<th class="' + classes.join(" ") + '" data-col="' + col.key + '">' +
        escapeHTML(col.label) +
        (col.est ? ' <span class="bt-est-badge">≈ ' + escapeHTML(S.estBadge) + "</span>" : "") +
        (col.at128 ? ' <span class="bt-at128" title="' + escapeHTML(S.at128Title) + '">' + escapeHTML(S.at128) + "</span>" : "") +
        (col.t ? tip(col.t) : "") + "</th>";
    });
    html += "</tr></thead><tbody>";

    entries.forEach(function (entry) {
      var maxC = getMaxC(entry);
      var tps = getMetricAtC(entry, c, "tps");
      var ttft = getMetricAtC(entry, c, "ttft_ms");
      var isExpanded = only ? true : !!expanded[entry.id];

      html += only ? '<tr class="bt-row" data-id="' + escapeHTML(entry.id) + '">' :
        '<tr class="bt-row" data-id="' + escapeHTML(entry.id) + '" tabindex="0" role="button" aria-expanded="' +
        (isExpanded ? "true" : "false") + '" title="' + escapeHTML(S.viewDetails) + '">';

      html += dateCell(entry);
      /* A break opportunity after every hyphen: the Model column is the only
         one that may wrap, and only when the whole table does not fit its box
         (fitNames below; .bt-names-wrap in the stylesheet). */
      html += '<td class="bt-left bt-model">' + escapeHTML(entry.model).replace(/-/g, "-<wbr>") + "</td>";
      html += '<td class="bt-num">' + escapeHTML(entry.params) + "</td>";
      html += '<td class="bt-num">' + idxCell(entry.intelligence_index) + "</td>";
      html += '<td class="bt-left bt-device">' + escapeHTML(entry.device) + "</td>";
      html += "<td>" + escapeHTML(entry.quantization) + "</td>";

      if (est) {
        html += estCell(entry, "tps") + estCell(entry, "ttft_ms");
      } else {
        var tpsCls = "bt-num", tpsTitle = "";
        if (tps !== null) {
          var tpsOk = tpsMeets(tps);
          tpsCls += tpsOk ? " bt-good" : " bt-miss";
          tpsTitle = ' title="' + escapeHTML(tpsOk ? S.targetMet : S.targetNotMet) + '"';
        }
        html += '<td class="' + tpsCls + '"' + tpsTitle + ">" + fmt(tps, 2) + "</td>";

        var ttftCls = "bt-num", ttftTitle = "";
        if (ttft !== null) {
          var ttftOk = ttftMeets(ttft);
          ttftCls += ttftOk ? " bt-good" : " bt-miss";
          ttftTitle = ' title="' + escapeHTML(ttftOk ? S.targetMet : S.targetNotMet) + '"';
        }
        html += '<td class="' + ttftCls + '"' + ttftTitle + ">" + (ttft !== null ? fmt(ttft, 0) : "—") + "</td>";
      }

      /* A plus when even the highest tested level met the targets: the real
         maximum was not reached, so Max C is a minimum. */
      var maxCOpen = maxC > 0 && maxC === highestTestedC(entry);
      html += maxCOpen ?
        '<td class="bt-num" title="' + escapeHTML(S.maxcAtLeast(maxC)) + '">' + maxC + "+</td>" :
        '<td class="bt-num">' + (maxC > 0 ? maxC : '<span class="bt-muted">0</span>') + "</td>";
      html += capCell(entry, "chat");
      html += capCell(entry, "agentic");
      html += '<td class="bt-num">' + (entry.tp != null && entry.tp !== 1 ? entry.tp : '<span class="bt-muted">—</span>') + "</td>";
      html += '<td class="bt-num">' + (entry.dp != null && entry.dp !== 1 ? entry.dp : '<span class="bt-muted">—</span>') + "</td>";
      html += '<td class="bt-num">' + (entry.pp != null && entry.pp !== 1 ? entry.pp : '<span class="bt-muted">—</span>') + "</td>";
      html += '<td class="bt-left">' + escapeHTML(entry.engine) + "</td>";
      html += entry.mtp ? '<td class="bt-mtp-yes">' + escapeHTML(S.yes) + "</td>" : '<td class="bt-muted">—</td>';
      html += '<td class="bt-expand-cell">' + (only ? "" : isExpanded ? "&#9660;" : "&#9654;") + "</td>";
      html += "</tr>";

      if (isExpanded) {
        html += '<tr class="bt-detail-row"><td colspan="' + cols.length + '">';
        html += '<div class="bt-detail-content bt-visible">';
        /* Opened row: every element in a box of one style
           with one heading style that says what it shows and whether it is
           measured or estimated. Top: one box, the measured sweep with the
           estimate calculator under it on the left, and the speed preview of
           the framed row or estimate on the right. Bottom: the measured
           chart beside capacity and the results explained. */
        html += '<div class="bt-od-top">';
        html += '<div class="bt-box bt-od-box">' + boxHead(S.sweepCaption, S.sweepSub, "<p>" + escapeHTML(S.sweepNote) + "</p>");
        html += '<div class="bt-od-split"><div class="bt-od-left"><div class="bt-sweep" data-row="' + escapeHTML(entry.id) + '">';
        html += '<table class="bt-detail-table bt-od-table"><thead><tr>';
        html += "<th>" + escapeHTML(S.detailC) + "</th><th>" + escapeHTML(S.detailTtft) +
                "</th><th>" + escapeHTML(S.detailTps) + '</th><th class="bt-sweep-status">' + escapeHTML(S.detailStatus) + "</th>";
        html += "</tr>" + sweepTargets() + "</thead><tbody>";

        entry.data_points.forEach(function (dp) {
          /* Focusable and Enter/Space-activated, so it has to announce itself
             as a control. The label carries the concurrency, because one
             shared title on every row tells a screen reader nothing. */
          html += '<tr class="bt-dp-row" data-tps="' + dp.tps + '" data-c="' + dp.c +
            '" tabindex="0" role="button" aria-label="' +
            escapeHTML(S.previewRowLabel(dp.c)) + '">';
          /* Colour each metric on its own, so a missed level shows which of
             the two caused it. The status cell and the title say the same in
             words, because colour alone would not. */
          var dpTtftOk = ttftMeets(dp.ttft_ms);
          var dpTpsOk = tpsMeets(dp.tps);
          html += "<td>" + dp.c + "</td>";
          html += '<td class="' + (dpTtftOk ? "bt-dp-good" : "bt-dp-miss") + '" title="' +
            escapeHTML(dpTtftOk ? S.targetMet : S.targetNotMet) + '">' +
            (dp.ttft_ms != null ? fmt(dp.ttft_ms, 0) : "—") + "</td>";
          html += '<td class="bt-dp-tps ' + (dpTpsOk ? "bt-dp-good" : "bt-dp-miss") + '" title="' +
            escapeHTML(dpTpsOk ? S.targetMet : S.targetNotMet) + '">' +
            fmt(dp.tps, 2) + "</td>";
          html += statusCell(dpTtftOk, dpTpsOk, dp.c === maxC ?
            ' <span class="bt-maxc-tag" title="' + escapeHTML(S.maxcTagTitle) + '">' + escapeHTML(S.maxcTag) + "</span>" : "") + "</tr>";
        });

        html += "</tbody></table></div>";
        html += calcBox(entry) + "</div>";
        /* The speed preview plays the framed row or estimate beside it, in
           the same box, so the number turns into something the reader can
           feel and the link to that row is visible. */
        html += previewBox() + "</div></div>";
        html += "</div>";

        /* Bottom: the measured chart on the left, filling the height of the
           capacity box and the explanation stacked on the right. */
        var expl = explanation(entry);
        html += '<div class="bt-od-bottom">';
        html += '<div class="bt-od-col bt-od-chart">' + chartCard(entry, "conc", {
          title: S.concChartTitle,
          sub: S.concChartSub,
          legend: [["line", BT_COLORS.tps, S.tpsAxis + S.leftAxis], ["line", BT_COLORS.agg, S.aggAxis + S.rightAxis]]
        }) + "</div>";
        html += '<div class="bt-od-col bt-od-side">' + capBreakdown(entry) +
          (expl ? '<div class="bt-explained bt-explained-full"><div class="bt-capacity-title">' +
            escapeHTML(S.explainedHeading) + "</div>" + expl + "</div>" : "") + "</div>";
        html += "</div>";

        if (entry.notes) {
          html += '<div class="bt-detail-notes"><strong>' + escapeHTML(S.notes) + "</strong> " + escapeHTML(entry.notes) + "</div>";
        }

        html += "</div></td></tr>";
      }
    });

    html += "</tbody></table>";
    wrap.innerHTML = html;
    syncWrapWidth(wrap);

    wrap.querySelectorAll("th[data-col]").forEach(function (th) {
      if (th.classList.contains("bt-no-sort")) return;
      th.addEventListener("click", function (e) {
        if (e.target.closest(".bt-tip")) return;
        var col = th.getAttribute("data-col");
        if (sortCol === col) sortDir = sortDir === "asc" ? "desc" : "asc";
        else { sortCol = col; sortDir = col === "measured" ? "desc" : "asc"; }
        renderTable(container);
      });
    });

    /* The whole row is the control, not just the arrow at the end. */
    function toggleRow(id) {
      expanded[id] = !expanded[id];
      /* Chart.js keeps a live registry entry and resize hook per instance, so
         a chart whose row just closed has to be told to let go. */
      if (!expanded[id]) destroyChart(id);
      if (expanded[id]) history.replaceState(null, "", "#" + id);
      else history.replaceState(null, "", window.location.pathname + window.location.search);
      renderTable(container);
      var back = container.querySelector('[data-id="' + CSS.escape(id) + '"]');
      if (back) back.focus();
    }

    if (!only) wrap.querySelectorAll("tr.bt-row").forEach(function (tr) {
      tr.addEventListener("click", function (e) {
        if (e.target.closest("a, button, input, label")) return;
        toggleRow(tr.getAttribute("data-id"));
      });
      tr.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " " || e.key === "Spacebar") {
          e.preventDefault();
          toggleRow(tr.getAttribute("data-id"));
        }
      });
    });

    entries.forEach(function (entry) {
      if (only || expanded[entry.id]) {
        renderChart(entry, container);
        wireRowPreview(entry, container);
        wireRowTargets(entry, container);
      }
    });

    wrap.querySelectorAll("[data-download]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.preventDefault();
        e.stopPropagation();
        downloadChart(btn.getAttribute("data-download"), container);
      });
    });
  }

  /* The visible width of the table's scroll box, for the opened row's
     content (see .bt-detail-content in the stylesheet). */
  function syncWrapWidth(wrap) {
    if (!wrap) return;
    fitNames(wrap);
    wrap.style.setProperty("--bt-wrap-w", wrap.clientWidth + "px");
  }

  /* The table is fitted to its box in steps, each taken only when the one
     before still overflows: first everything on one line; then model names
     may break after a hyphen (.bt-names-wrap); then device names may wrap
     and long header words may break at their soft hyphens (.bt-fit-tight).
     Measured, not set by window width, so it holds for every language, font
     and browser zoom. */
  function fitNames(wrap) {
    var t = wrap.querySelector("table.bt-table");
    if (!t) return;
    var over = function () { return t.offsetWidth > wrap.clientWidth + 1; };
    wrap.classList.remove("bt-names-wrap", "bt-fit-tight");
    if (!over()) return;
    wrap.classList.add("bt-names-wrap");
    if (over()) wrap.classList.add("bt-fit-tight");
  }

  if (typeof window !== "undefined") {
    window.addEventListener("resize", function () {
      syncWrapWidth(document.querySelector(".bt-container #bt-table-wrap"));
    });
  }

  /* ── Chart Rendering ── */

  function fmtLen(n) {
    return n % 1024 === 0 ? fmtTokens(n) : fmtInt(n);
  }

  function fmtNum(v) {
    return String(Number(v.toFixed(2)));
  }

  /* Measured by concurrency at the fixed 128-token prompt. Two y-axes on
     purpose (per-request TPS left, aggregate right) — the one chart that
     keeps them; the estimate charts never do. */
  function renderChart(entry, container) {
    var canvas = container.querySelector("#bt-chart-" + CSS.escape(entry.id + "-conc"));
    if (!canvas) return;
    if (typeof Chart === "undefined") return;

    if (chartInstances[entry.id]) chartInstances[entry.id].destroy();

    var tpsData = entry.data_points.map(function (dp) { return { x: dp.c, y: dp.tps }; });
    var aggData = entry.data_points.map(function (dp) { return { x: dp.c, y: dp.tps * dp.c }; });
    var cs = entry.data_points.map(function (dp) { return dp.c; });

    var opts = chartOptions({
      x: axis(S.xTitle, null, {
        type: "category", labels: cs,
        ticks: { color: BT_COLORS.axis, font: { family: fontFamily(), size: 11 },
                 callback: function (v, i) { return "C=" + cs[i]; } }
      }),
      y: axis(S.tpsAxis, BT_COLORS.tps, { position: "left", beginAtZero: true }),
      y_agg: axis(S.aggAxis, BT_COLORS.agg, { position: "right", beginAtZero: true, grid: { drawOnChartArea: false } })
    }, {
      callbacks: {
        title: function (items) { return items.length ? S.tipConc(cs[items[0].dataIndex]) : ""; },
        label: function (ctx) {
          return ctx.datasetIndex === 0 ? "TPS: " + ctx.parsed.y.toFixed(2) + " tok/s" :
            S.aggLabel + ": " + Math.round(ctx.parsed.y) + " tok/s";
        }
      }
    }, {
      datalabels: {
        /* Where the two lines cross, the labels at one C can collide: the
           per-request TPS label always shows, the aggregate one hides when it
           would overlap ("auto"). Both values stay in the tooltip. */
        display: function (ctx) { return ctx.datasetIndex === 0 ? true : "auto"; },
        /* Per-request TPS labelled above its points, aggregate below, kept
           inside the plot so the last label never runs into the right axis. */
        align: function (ctx) {
          if (ctx.dataIndex === ctx.dataset.data.length - 1) return ctx.datasetIndex === 0 ? "top" : "left";
          return ctx.datasetIndex === 0 ? "top" : "bottom";
        },
        anchor: "center",
        offset: 5,
        clamp: true,
        color: function (ctx) { return ctx.datasetIndex === 0 ? BT_COLORS.tps : BT_COLORS.agg; },
        font: { family: fontFamily(), weight: "600", size: 10 },
        formatter: function (value, ctx) {
          if (value === null || value.y == null) return "";
          return ctx.datasetIndex === 0 ? value.y.toFixed(1) : Math.round(value.y);
        }
      }
    });
    /* Both series at one C sit on one vertical: the tooltip shows the pair. */
    opts.interaction = { mode: "index", intersect: false };

    chartInstances[entry.id] = new Chart(canvas, {
      type: "line",
      /* No target line here: the sweep table above checks every level
         against the reader's targets. */
      data: {
        datasets: [
          { label: "TPS", data: tpsData, yAxisID: "y", borderColor: BT_COLORS.tps, backgroundColor: BT_COLORS.tps,
            borderWidth: 2, pointRadius: 5, pointHoverRadius: 7, pointHitRadius: 10, tension: 0 },
          { label: S.aggLabel, data: aggData, yAxisID: "y_agg", borderColor: BT_COLORS.agg, backgroundColor: BT_COLORS.agg,
            borderWidth: 2, pointRadius: 5, pointHoverRadius: 7, pointHitRadius: 10, tension: 0 }
        ]
      },
      options: opts
    });
  }

  function destroyChart(entryId) {
    if (chartInstances[entryId]) {
      chartInstances[entryId].destroy();
      delete chartInstances[entryId];
    }
  }

  /* Each card downloads itself, logo and row label included, without its
     own download button. */
  var EXPORT_W = 1000, EXPORT_PLOT_H = 520;
  function downloadChart(cardId, container) {
    var card = container.querySelector("#bt-chart-card-" + CSS.escape(cardId));
    if (!card) return;
    var name = cardId + S.chartFileSuffix;
    var chart = typeof Chart !== "undefined" && card.querySelector("canvas") ? Chart.getChart(card.querySelector("canvas")) : null;
    /* The canvas holds the chart at screen resolution; html2canvas would only
       enlarge that bitmap. For the export the chart is redrawn at 4× pixel
       density, matching html2canvas's scale, then put back. */
    var screenDpr = chart ? chart.options.devicePixelRatio : undefined;
    /* The download has one shape whatever the card's shape on screen:
       the card is laid out at a fixed width and plot height
       while it is captured, then put back. */
    var plot = card.querySelector(".bt-fam-canvas");
    var saved = [card.getAttribute("style"), plot ? plot.getAttribute("style") : null];
    function redraw(exporting) {
      if (exporting) {
        card.style.cssText += ";width:" + EXPORT_W + "px;height:auto;flex:none;max-width:none";
        if (plot) plot.style.cssText += ";height:" + EXPORT_PLOT_H + "px;min-height:0;flex:none";
      } else {
        if (saved[0] == null) card.removeAttribute("style"); else card.setAttribute("style", saved[0]);
        if (plot) { if (saved[1] == null) plot.removeAttribute("style"); else plot.setAttribute("style", saved[1]); }
      }
      if (!chart) return;
      chart.options.devicePixelRatio = exporting ? 4 : screenDpr;
      chart.resize();
      chart.draw();
    }
    redraw(true);

    if (typeof html2canvas === "undefined") {
      var canvas = card.querySelector("canvas");
      if (canvas) {
        var link = document.createElement("a");
        link.download = name;
        link.href = canvas.toDataURL("image/png");
        link.click();
      }
      redraw(false);
      return;
    }

    html2canvas(card, {
      backgroundColor: "#ffffff", scale: 4,
      ignoreElements: function (el) {
        return el.classList && (el.classList.contains("bt-fam-dl") || el.classList.contains("bt-fam-target"));
      }
    }).then(function (canvas) {
      redraw(false);
      var link = document.createElement("a");
      link.download = name;
      link.href = canvas.toDataURL("image/png");
      link.click();
    }, function () { redraw(false); });
  }

  /* ── Carrying the view across a language switch ── */

  /* Everything the reader has set, as plain data. The site's language switcher
     stores it before leaving and hands it to the other language's page as
     window.ozCarry.bt; restore() puts it back. */
  var SLIDERS = ["#bt-min-tps", "#bt-max-ttft", "#bt-min-chat", "#bt-min-agentic", "#bt-min-params"];

  function snapshot() {
    var container = document.querySelector(".bt-container");
    if (!container || only || !rawData) return null;
    var sliders = {};
    SLIDERS.forEach(function (sel) { sliders[sel] = container.querySelector(sel).value; });
    var models = null;
    if (!container.querySelector("#bt-model-all").checked) {
      models = [];
      container.querySelectorAll(".bt-model-cb").forEach(function (cb) {
        if (cb.checked) models.push(cb.getAttribute("data-model"));
      });
    }
    var open = [];
    for (var id in expanded) if (expanded.hasOwnProperty(id) && expanded[id]) open.push(id);
    return {
      devices: state.devices.slice(), quants: state.quants.slice(), mtp: state.mtp, measured: state.measured,
      concurrency: state.concurrency, length: state.length, calcLen: state.calcLen, sortCol: sortCol, sortDir: sortDir, expanded: open,
      config: JSON.parse(JSON.stringify(config)), sliders: sliders, models: models,
      search: container.querySelector("#bt-model-search").value,
      targetsOpen: !container.querySelector("#bt-targets-body").hidden
    };
  }

  function restore(container, s) {
    try {
      state.devices = s.devices || []; state.quants = s.quants || [];
      state.mtp = s.mtp || "all"; state.concurrency = s.concurrency || 1;
      state.measured = MEASURED_WINDOWS.indexOf(s.measured) > -1 ? s.measured : 0;
      paintMeasured(container);
      state.length = estimates && s.length && estimates.lengths.indexOf(s.length) > -1 ? s.length : 128;
      paintLength(container);
      state.calcLen = typeof s.calcLen === "number" && s.calcLen > 0 ? s.calcLen : null;
      if (s.sortCol) { sortCol = s.sortCol; sortDir = s.sortDir || "desc"; }
      repaint.device(); repaint.quant();
      container.querySelectorAll("[data-mtp]").forEach(function (b) {
        b.classList.toggle("bt-active", b.getAttribute("data-mtp") === state.mtp);
      });
      container.querySelectorAll("[data-conc]").forEach(function (b) {
        b.classList.toggle("bt-active", b.getAttribute("data-conc") === String(state.concurrency));
      });
      SLIDERS.forEach(function (sel) {
        if (s.sliders && s.sliders[sel] != null) container.querySelector(sel).value = s.sliders[sel];
      });
      var allCb = container.querySelector("#bt-model-all");
      allCb.checked = !s.models;
      container.querySelectorAll(".bt-model-cb").forEach(function (cb) {
        cb.checked = !s.models || s.models.indexOf(cb.getAttribute("data-model")) > -1;
      });
      var search = container.querySelector("#bt-model-search");
      search.value = s.search || "";
      search.dispatchEvent(new Event("input"));
      if (s.config) for (var k in s.config) if (config.hasOwnProperty(k)) config[k] = s.config[k];
      NUMBER_TARGETS.forEach(function (k) { container.querySelector("#bt-assump-" + k).value = shownTarget(k); });
      CONTEXT_TARGETS.forEach(function (k) {
        var sel = container.querySelector("#bt-assump-" + k);
        if (!sel.querySelector('option[value="' + config[k] + '"]')) {
          var o = document.createElement("option");
          o.value = config[k]; o.textContent = fmtTokens(config[k]) + " (" + fmtInt(config[k]) + ")";
          sel.appendChild(o);
        }
        sel.value = String(config[k]);
      });
      if (s.targetsOpen && container.querySelector("#bt-targets-body").hidden) {
        container.querySelector("#bt-targets-toggle").click();
      }
      expanded = {};
      (s.expanded || []).forEach(function (id) { expanded[id] = true; });
      syncSliderLabels(container);
      renderTable(container);
    } catch (e) { /* a stale or foreign snapshot: keep the defaults */ }
  }

  /* ── Deep Linking ── */

  function handleHashOnLoad(container) {
    var hash = window.location.hash.substring(1);
    if (!hash) return;
    var found = rawData.benchmarks.some(function (b) { return b.id === hash; });
    if (found) {
      expanded[hash] = true;
      renderTable(container);
      setTimeout(function () {
        var row = container.querySelector('[data-id="' + CSS.escape(hash) + '"]');
        if (row) row.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 200);
    }
  }

  function handleHashChange(container) {
    var hash = window.location.hash.substring(1);
    /* A hash that is not one of our entry ids belongs to something else on the
       page — a just-the-docs heading anchor, for example. Leave the table alone
       rather than collapsing whatever the reader has open. */
    if (hash && !rawData.benchmarks.some(function (b) { return b.id === hash; })) {
      return;
    }
    for (var id in expanded) {
      if (expanded.hasOwnProperty(id) && expanded[id] && id !== hash) {
        expanded[id] = false;
        destroyChart(id);
      }
    }
    if (hash) {
      var found = rawData.benchmarks.some(function (b) { return b.id === hash; });
      if (found) expanded[hash] = true;
    }
    renderTable(container);
    if (hash) {
      setTimeout(function () {
        var row = container.querySelector('[data-id="' + CSS.escape(hash) + '"]');
        if (row) row.scrollIntoView({ behavior: "smooth", block: "center" });
      }, 200);
    }
  }

  /* ── Bootstrap ── */

  if (typeof window !== "undefined") {
    window.BenchmarkTable = { init: init, snapshot: snapshot };
  }

  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", function () {
      init();
    });
  }
})();
