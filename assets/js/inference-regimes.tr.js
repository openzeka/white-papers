/* Çalışma rejimleri gezgini: "LLM çıkarımı nasıl çalışır?" çalışmasının
   etkileşimli eşlikçisi. Düz JS, derleme adımı yok.
   Kullanıcının gördüğü her metin aşağıdaki S nesnesindedir; işaret
   yorumundan sonraki her şey dilden bağımsızdır, bu yüzden Türkçe ve
   Felemenkçe sürümler yalnızca S değiştirilerek oluşturulur (benchmark
   gezginlerinde olduğu gibi). */
(function () {
  "use strict";
  var S = {
    lang: "en-US",
    ctlDevice: "Cihaz",
    ctlModel: "Örnek mimari",
    ctlWeights: "Ağırlıklar",
    ctlTp: "Tensör paralelliği",
    ctlSpec: "Spekülatif Kod Çözme",
    qBf16: "BF16 (2 B/parametre)",
    qFp8: "FP8 (1 B/parametre)",
    qFp4: "NVFP4 / MXFP4 (≈0.56 B/parametre)",
    specOff: "Kapalı",
    specOn: "MTP, draft_len 3",
    tpNone: "1 (TP yok)",
    tpNodes: " ({n} düğüm)",
    devB300: "DGX B300 (GPU başına)",
    devRtx: "RTX PRO 6000 Blackwell",
    devSpark: "DGX Spark (GB10)",
    devThor: "Jetson AGX Thor (T5000)",
    linkB300: "NVLink 5, yön başına 900 GB/s",
    linkRtx: "PCIe Gen5 x16, ~64 GB/s",
    linkSpark: "ConnectX-7 200 Gb/s ≈ 25 GB/s",
    linkThor: "tek modül",
    modD27: "Yoğun 27B, hibrit attention",
    modM35: "MoE 35B, 3B etkin, hibrit attention",
    modM120: "MoE 117B, 5B etkin, kayan pencereli attention",
    modM229: "MoE 229B, 10B etkin, tam attention",
    shD27: "Yoğun 27B", shM35: "MoE 35B-A3B", shM120: "MoE 117B-A5B", shM229: "MoE 229B-A10B",
    lgFloor: "Sabit ek yük (CPU, kernel başlatma)",
    lgW: "Ağırlık okuma",
    lgKv: "KV cache okuma",
    lgFl: "Hesaplama",
    lgCm: "Ağ iletişimi (all-reduce)",
    lgQ: "KV havuzu dolu: kullanıcılar kuyrukta",
    nFloor: "sabit ek yük", nW: "ağırlık okuma", nKv: "KV okuma", nFl: "hesaplama", nCm: "ağ iletişimi",
    mapNote: "Satırlar eşzamanlı kullanıcı sayısını (C), sütunlar kullanıcı başına bağlam uzunluğunu gösterir. Her hücredeki sayı decode hızıdır, yani TPS (kullanıcı başına saniyede token; 1000 ÷ ms cinsinden adım süresi). Hücrenin rengi, adım süresine modellenen en büyük katkıyı gösterir; bu, ölçülmüş bir darboğaz değil, modelin çıktısıdır. Nokta, en büyük iki katkının birbirinden en fazla %15 farklı olduğu hücreleri işaretler: varsayılan bir verimlilikteki küçük bir değişiklik bu hücrelerin rengini değiştirebilir. Maliyet dökümünü görmek için bir hücreye tıklayın. Kapasite tablosu bu seçimi izler; örnek senaryolar ise sabit ayarlar kullanır.",
    cellTitle: "C={c}, bağlam {l}",
    noFit: "Sığmıyor: cihaz başına {w} GB ağırlık var, bütçe ise {b} GB. TP'yi artırın, daha küçük bir format ya da başka bir cihaz seçin.",
    noLedgerH: "Maliyet dökümü yok",
    noLedger: "Model bu yapılandırmaya sığmıyor.",
    ledgerH: "C {c} · bağlam {l} · {dev}{tp}",
    kpiItl: "Kesintisiz decode: ITL · TPS (bağlam {l})",
    kpiItlLoad: "Yük altında decode: ITL · TPS (1K yanıt, diğer kullanıcıların prefill'leri)",
    kpiTtft: "TTFT ({l} prompt, C {c})",
    kpiE2e: "1K yanıtın tamamı",
    kpiE2eHow: "{ttft} + 1,023 × {itl} ms",
    kpiFit: "Bellekte tutulan oturum sayısı (tahmin, KV belleği)",
    fitNote: "Bellekte tutulan oturum sayısı bir bellek boyutlandırmasıdır: KV havuzunun {l} token'lık oturumlardan kaç tanesini tutabildiğini gösterir{grp}. Bu hızda hizmet verilen kullanıcıların ölçülmüş sayısı değildir.",
    fitGrp: " (TP{g} grubu başına; {g} cihaz birlikte)",
    nearNote: " Bu hücre {other} ile olan sınıra yakın: modellenen en büyük iki katkı birbirinden en fazla %15 farklı olduğundan renk, varsayılan verimliliklere bağlıdır.",
    nearTitle: " · {a} / {b} sınırına yakın",
    largest: "Modellenen en büyük katkı: {n}.",
    whyFloor: "Bu modelde adım başına sabit maliyetler baskın: daha hızlı bir GPU veya daha az bayt pek fark yaratmaz. CUDA grafikleri, daha yeni bir motor veya daha büyük bir batch fark yaratır.",
    whyW: "Bu modelde ağırlık okuma baskın: parametre başına daha az bayt veya daha fazla TP cihazı yardımcı olabilir. Yoğun modelde ağırlıklar kullanıcılar arasında paylaşılır; MoE'de uzman kümelerinin birleşimi batch ile birlikte büyüyebilir.",
    whyKv: "Bu modelde KV cache okuma baskın: her ek kullanıcı ve bağlamdaki her ek token süre ekler. En çok, token başına KV'yi küçültmek (MLA, hibrit tasarımlar, pencereler, FP8 KV) yardımcı olur.",
    whyFl: "Bu modelde aritmetik işlemler baskın: adım sırt noktasını geçmiştir. Yalnızca daha fazla FLOP/s veya adım başına daha az token yardımcı olur.",
    whyCm: "Bu modelde ağ iletişimi baskın: daha az TP rank'ı, daha hızlı bir ara bağlantı veya TP yerine model kopyaları (DP) yardımcı olur.",
    queueNote: " Bu C değerinde KV havuzu yalnızca {n} oturum tutabildiğinden diğer kullanıcılar kuyrukta bekler: TTFT, yer açılmasını beklerken geçen süreyi de içerir.",
    specNote: " MTP ile burada adım başına beklenen token sayısı: {t}.",
    toolNote: "Bu bir ölçüm değil, kuramsal bir modeldir. Kaynakları: her cihaz için üretici verileri (B300 için seyrek olmayan FP4 13.5 PFLOPS; Thor T5000 teknik belgesi); DGX Spark'taki ilk ölçüm grubunda kalibre edilen verimlilikler (tahmin modelinin v1.0 sürümü, Bölüm 7.3): prefill hesaplama verimliliği FP4 ağırlıklı yoğun modelde {dense}, diğer ağırlıklı yoğun modelde {dense8}, MoE'de {moe}; attention verimliliği {attn}; KV okuma verimliliği yoğun modelde {kv}, MoE'de {kvm}; prefill'de örtüşmeyen iletişim payı {net}; ve modellerin herkese açık yapılandırmaları. Kalibre edilmeyip varsayılanlar: adım süresinin alt sınırı, ağırlık okuma verimliliği, decode hesaplama verimliliği (0.5), prefill'in sabit ek yükü, MTP kabul oranı (taslak token başına 0.8) ve diğer kullanıcıların prefill'inin decode'u kesintiye uğratan payı (0.7). Her örnek mimari belirli bir model değil, bir model sınıfıdır: toplam ve etkin parametreleri, katman sayısı, attention yerleşimi ve token başına KV baytı, o sınıftaki modellerin herkese açık yapılandırmalarından yuvarlanmıştır.",
    selLine: "Ayarlar: {dev}{tp} · {mod} · {q}{spec} · C {c} · bağlam {l}",
    selLink: "gezginde değiştirin",
    ax_ctx: "kullanıcı başına bağlam uzunluğu (token)",
    ax_msTok: "çıktı token'ı başına ms",
    ax_ai: "aritmetik yoğunluk (bayt başına FLOP)",
    ax_tflops: "elde edilebilir TFLOP/s",
    ax_c: "eşzamanlılık C",
    ax_tokStep: "adımdaki token sayısı",
    ax_expRead: "okunan uzmanlar",
    ax_prompt: "prompt uzunluğu (token)",
    ax_ttftS: "TTFT (s)",
    ax_out: "çıktı uzunluğu (token)",
    ax_tpsUser: "kullanıcı başına decode token/s",
    ax_users: "eşzamanlı kullanıcı",
    ax_tp: "TP boyutu",
    ax_ttft32: "32K prompt için TTFT (s)",
    ax_speedup: "ITL: kapalı ÷ açık",
    ax_avgCtx: "ortalama bağlam (token)",
    ax_tps: "adım başına token",
    ax_itl: "ITL (ms)",
    itlTotal: "toplam ITL",
    wlDec1: "decode, 1 kullanıcı", wlDec64: "decode, 64 kullanıcı", wlPre128: "prefill 128", wlPre2k: "prefill 2K", wlPre16k: "prefill 16K",
    wlOn: "{dev} üzerinde iş yükleri",
    capStep: "C={c} için bağlama göre decode adım süresi, maliyet bileşenlerine göre üst üste gösterilmiştir ({dev}, {mod}, {q}{tp}{spec}). Haritada başka bir C seçebilirsiniz.",
    capRoof: "Dört cihazın {q} formatındaki roofline eğrileri. İşaretler {dev} cihazının roofline'ı üzerindedir: {mod} için 1 ve 64 kullanıcıyla decode; 128, 2K ve 16K token'lık prefill.",
    capBatch: "{dev} üzerinde 1K bağlamda eşzamanlılığa göre ITL ({q}{spec}). Her model, sığdığı en az sayıda cihazı kullanır. Yoğun modellerin eğrileri yatay kalır; MoE eğrileri uzman kümelerinin birleşimi genişledikçe yükselir.",
    union256: "256 uzman, token başına 8", union256s: "256 uzman, token başına 8",
    union128: "128 uzman, token başına 4", union128s: "128 uzman, token başına 4",
    capUnion: "Adımdaki token sayısına göre, adım başına okunan uzmanların tüm uzmanlara oranı (eşit olasılıklı yönlendirme).",
    wOnly: "KV cache okuması olmadan, C=8",
    capCtx: "C = 1, 8, 32 için bağlama göre ITL ({dev}, {mod}, {q}). KV okuma süresi, ağırlık okuma süresini C=1'de yaklaşık {l1}, C=8'de {l8}, C=32'de {l32} token'da geçer (128K üzerindeki bir değer, bu aralıkta hiç geçmediğini gösterir). KV havuzunun C oturumu tutamadığı noktada eğriler sona erer.",
    capPrefill: "Tek bir istek için prompt uzunluğuna göre TTFT; {mod}, {q}; her cihaz türü modelin sığdığı en az sayıda cihazla. Log–log ölçek: eğimin 1 olması doğrusal, 2 olması karesel büyüme demektir. Bu modelde attention aritmetiği, matris çarpımlarına yaklaşık {n} token'da eşitlenir.",
    tpsIn: "TPS (decode), {l} prompt", tpsInS: "{l} prompt",
    capOut: "C=1'de 1K, 8K ve 32K token'lık prompt'lar için yanıt uzunluğuna göre decode TPS (1 ÷ ITL). TTFT, TPS'ye dahil değildir. Daha uzun yanıtlar ve prompt'lar ortalama bağlamı büyütür; bu yüzden KV cache büyüdükçe akış yavaşlar. Ne kadar yavaşlayacağı, modelin token başına KV baytına bağlıdır.",
    memLim: "bellek sınırı (sığan oturumlar, en fazla 256)", memLimS: "bellek",
    spdLim: "hız sınırı (ITL ≤ 50 ms)", spdLimS: "hız",
    capUsers: "{dev}{tp} üzerinde {mod} {q} ile hizmet verilen kullanıcılar: alttaki eğri belirleyicidir. Eksik bir nokta sıfır anlamına gelir (hiçbir oturum sığmaz veya tek bir kullanıcı bile 20 tok/s'nin altında kalır).",
    capTabH: "{mod}, {q}", capTabSweep: "Tam okuma süresi", capTabMem: "{l}: bellek", capTabSpd: "{l}: hız",
    capTabNoFit: "{n} cihazla bile sığmıyor",
    capTabNoFit1: "tek cihaza sığmıyor",
    capTp: "{mod} {q} için C=1 ve 1K bağlamda TP boyutuna göre ITL. DGX Spark'ta her TP rank'ı Ethernet üzerinden bağlanan ayrı bir düğümdür; B300'de ise NVLink üzerinden bağlanan ayrı bir GPU'dur.",
    capTp32: "Aynı model için 32K token'lık tek bir prompt'un TP boyutuna göre TTFT'si. Gösterimde, Spark'ta kalibre edilen {net} değerindeki örtüşmeyen iletişim payı kullanılır; bu ölçülmüş bir örtüşme oranı değil, etkin bir katsayıdır.",
    spdAt: "{l} bağlamda hızlanma", breakEven: "başabaş",
    capSpec: "{dev} ve {mod} için C'ye göre MTP'nin sağladığı decode hızlanması (draft_len 3; taslak token başına 0.8 kabul oranı, bu gösterimde bağlamdan bağımsız olarak sabit tutulmuştur). Eğrinin şekli bu sabit ve temsili varsayımlardan gelir; ölçülen kabul oranı bağlama ve iş yüküne bağlıdır.",
    capAcc: "DGX Spark'ta tek kullanıcı için ortalama bağlama göre doğrulama adımı başına ölçülen token sayısı. 1K'dan 64K'ya kadar neredeyse yatay.",
    lock: "eşzamanlı", lockL: "eşzamanlı gelen (Gezgin protokolü)", stag: "farklı anlarda", stagL: "farklı anlarda gelen (gerçek kullanıcılar)",
    ttftOf: "TTFT, {m}", itlOf: "ITL, {m}",
    capLoad: "{dev}{tp} üzerinde {mod}: {l} token'lık prompt'lar ve 1K token'lık yanıtlar. KV havuzu {n} oturum tutar; bunun ötesinde TTFT hızla yükselirken ITL artmayı bırakır. Farklı anlarda gelen isteklerin prefill'leri ITL'yi uzatır; eşzamanlı gelişte ise bu maliyet TTFT'ye aktarılır.",
    capLoadItl: "{dev}{tp} üzerinde {mod} ile aynı 32K token'lık prompt'lar ve 1K token'lık yanıtlar için ITL. İstekler farklı anlarda geldiğinde diğer kullanıcıların prefill'leri ortak decode adımını bekletir, bu yüzden ITL yükle birlikte artar; ideal eşzamanlı gelişte iki aşama birbirinden ayrı kalır.",
    wkA: "A · Tek kullanıcı, 32K prompt, 1K yanıt; tek bir DGX Spark üzerinde FP8 yoğun 27B",
    wkB: "B · 32 kullanıcı, 32K prompt; B300 TP2 üzerinde FP8 MoE 229B (10B etkin, tam attention)",
    wkC: "C · 8 kullanıcı, 8K prompt; FP4 MoE 117B (5B etkin): 2× DGX Spark TP2 ile tek bir RTX PRO 6000 karşılaştırması",
    wkBody: "Ortalama bağlam {ctx} iken kesintisiz decode: sabit ek yük {floor} ms, ağırlıklar {w} ms, KV {kv} ms, ağ {cm} ms → ITL ≈ {itl} ms ({tps0} tok/s); en büyük katkı: {dom}. Tek bir prompt'un prefill'i: hesaplama ≈ {pc} (bunun %{att} kadarı attention), ağırlık okuma {wr} ({chk} için), ağ {pn}. Yük altında (diğer kullanıcıların prefill'leri decode'u kesintiye uğratır): TTFT ≈ {ttft}, ITL ≈ {itl2} ms, kullanıcı başına decode TPS ≈ {tps}; tüm kullanıcılar genelinde toplam decode hızı {agg} tok/s (uçtan uca verim değildir). 1K yanıtın tamamı: {ttft} + 1,023 × {itl2} ms ≈ {e2e} (KV havuzu: {bm} oturum).",
    wkRtx: " Tek başına RTX PRO 6000: kesintisiz ITL ≈ {itl} ms ({tps0} tok/s), en büyük katkı: {dom}; yük altında TTFT ≈ {ttft}, ITL ≈ {itl2} ms, decode TPS ≈ {tps}; 1K yanıtın tamamı: {ttft} + 1,023 × {itl2} ms ≈ {e2e}. İki Spark, tek bir Spark'ın iki katı kapasite sağlar; yine de tek RTX kartından {x}× daha yavaş okur ve her katmanda ağ maliyetini öder.",
    chunkOne: "1 parça",
    chunkMany: "{n} parça",
    wkLessonA: "Kısacası: DGX Spark'ta uzun bir prompt çoğunlukla bir TTFT sorunudur. Decode neredeyse hiç değişmez, çünkü 33K token'lık tek bir önbellek 27 GB ağırlığın yanında küçük kalır.",
    wkLessonB: "Kısacası: 32 kullanıcı × 33K token × 124 KB yaklaşık 130 GB önbellek eder. Bunu her adımda okumak etkinleşen ağırlıkları okumaktan uzun sürdüğü için KV okuma, modellenen en büyük maliyet olur. Artık her ek kullanıcı herkesi yavaşlatır; farklı anlarda gelen prefill'ler de bunun üzerine kendi beklemelerini ekler. Sıkıştırılmış attention kullanan bir modelde (token başına yaklaşık 1.6 KB KV) aynı yük ağırlık okumayla sınırlı kalır.",
    wkLessonC: "Kısacası: cihazları teknik özellik tablosuna göre değil, maliyet bileşenlerini tek tek karşılaştırarak değerlendirin. Daha fazla düğüm kapasite kazandırır; bant genişliği yüksek bir kart hız kazandırır."
  };

  /* ═══════════════════════════════════════════════════════════════════════
     Everything below is identical in every language.
     ═══════════════════════════════════════════════════════════════════════ */

  function T(key, o) { return String(S[key]).replace(/\{(\w+)\}/g, function (_, k) { return o && o[k] != null ? o[k] : ""; }); }

  var DEV = {
    b300: { name: S.devB300, sh: "B300", bw: 8.0e12, mem: 288, uni: false, fl: { bf16: 2.25e15, fp8: 4.5e15, fp4: 13.5e15 }, t0: 2.0, t0m: 1.0, pf0: 45, ah: 3e-6, os: 8e-6, lb: 900e9, tps: [1, 2, 4, 8], ew: { bf16: .8, fp8: .8, fp4: .8 }, link: S.linkB300, approx: false },
    rtx: { name: S.devRtx, sh: "RTX PRO 6000", bw: 1.792e12, mem: 96, uni: false, fl: { bf16: .5e15, fp8: 1e15, fp4: 2e15 }, t0: 3.0, t0m: 1.5, pf0: 45, ah: 8e-6, lb: 50e9, tps: [1, 2, 4], ew: { bf16: .8, fp8: .8, fp4: .75 }, link: S.linkRtx, approx: false },
    spark: { name: S.devSpark, sh: "Spark", bw: 273e9, mem: 128, uni: true, fl: { bf16: .125e15, fp8: .25e15, fp4: .5e15 }, t0: 4.0, t0m: 2.0, pf0: 60, ah: 15e-6, lb: 22e9, tps: [1, 2, 4, 8], ew: { bf16: .85, fp8: .85, fp4: .6 }, link: S.linkSpark, approx: true },
    thor: { name: S.devThor, sh: "Thor", bw: 273e9, mem: 128, uni: true, fl: { bf16: .259e15, fp8: .517e15, fp4: 1.035e15 }, t0: 6.0, t0m: 3.0, pf0: 80, ah: 0, lb: 1, tps: [1], ew: { bf16: .8, fp8: .8, fp4: .6 }, link: S.linkThor, approx: false }
  };
  var MOD = {
    d27: { name: S.modD27, sh: S.shD27, P: 27e9, D: 27e9, E: 0, k: 0, e: 0, layers: 64, hid: 5120, A: 98304, kv: 32768, kvh: 4, win: 0, kvw: 0, Aw: 0, moe: false },
    m35: { name: S.modM35, sh: S.shM35, P: 35e9, D: 2.0e9, E: 256, k: 8, e: 0.129e9, layers: 40, hid: 2048, A: 40960, kv: 10240, kvh: 2, win: 0, kvw: 0, Aw: 0, moe: true },
    m120: { name: S.modM120, sh: S.shM120, P: 117e9, D: 1.49e9, E: 128, k: 4, e: 0.902e9, layers: 36, hid: 2880, A: 73728, kv: 18432, kvh: 8, win: 128, kvw: 18432, Aw: 73728, moe: true },
    m229: { name: S.modM229, sh: S.shM229, P: 229e9, D: 2.94e9, E: 256, k: 8, e: 0.883e9, layers: 62, hid: 3072, A: 380928, kv: 126976, kvh: 8, win: 0, kvw: 0, Aw: 0, moe: true }
  };
  /* Fitted on DGX Spark, v1.0 (assets/data/llm-estimates.json,
     "fitted_development"); the file is read at start-up and overrides these
     defaults when it loads, so they only matter if it does not. */
  var FIT = { dense: 0.379, dense8: 0.487, moe: 0.057, attn: 0.271, kv: 0.886, kvm: 0.392, net: 0.008 };
  var BPP = { bf16: 2, fp8: 1, fp4: 0.56 };
  var CTX = [128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072];
  var CS = [1, 2, 4, 8, 16, 32, 64];
  var CHUNK = 8192, KAPPA = 0.7, ALPHA0 = 0.8, KSPEC = 3;
  var ST = { dev: "spark", mod: "m35", q: "fp8", tp: 1, spec: false, C: 8, L: 8192 };

  function fT(n) { return n >= 1024 ? (n / 1024) + "K" : String(n); }
  function fTr(n) { return n >= 1024 ? Math.round(n / 1024) + "K" : String(Math.round(n)); }
  function f1(x) { return !isFinite(x) ? "—" : x >= 1000 ? Math.round(x).toLocaleString(S.lang) : x >= 100 ? String(Math.round(x)) : x >= 10 ? x.toFixed(1) : x.toFixed(2); }
  function fMs(ms) { return ms >= 10000 ? (ms / 1000).toFixed(1) + " s" : ms >= 1000 ? (ms / 1000).toFixed(2) + " s" : f1(ms) + " ms"; }
  function union(n, E, k) { return E ? E * (1 - Math.pow(1 - k / E, n)) : 0; }
  function nAct(m) { return m.moe ? m.D + m.k * m.e : m.P; }
  function wRead(m, n, q) { return (m.moe ? m.D + union(n, m.E, m.k) * m.e : m.P) * BPP[q]; }
  function ar(d, g, bytes) { if (g < 2) return 0; if (d.os && bytes < 4e6) return d.os + bytes / d.lb; return 2 * (g - 1) * d.ah + 2 * (g - 1) / g * bytes / d.lb; }
  function perSeq(m, L, g) { return (L * m.kv + Math.min(L, m.win || 0) * m.kvw) / Math.min(g, m.kvh); }
  function fits(s) { var d = DEV[s.dev], m = MOD[s.mod]; var budget = d.mem * 1e9 * (d.uni ? .85 : .95) * .9; var w = m.P * BPP[s.q] / s.tp; return { ok: w < budget, free: budget - w, w: w, budget: budget }; }
  function fitTP(dev, mod, q) { var t = DEV[dev].tps; for (var i = 0; i < t.length; i++) if (fits({ dev: dev, mod: mod, q: q, tp: t[i] }).ok) return t[i]; return 0; }
  function step(s, B, L, Sx) {
    var d = DEV[s.dev], m = MOD[s.mod], q = s.q, g = s.tp, BW = d.bw;
    var floor = d.t0 + (m.moe ? d.t0m : 0) + 0.02 * B;
    var w = wRead(m, B * Sx, q) / g / (d.ew[q] * BW) * 1e3;
    var kv = B * perSeq(m, L, g) / ((m.moe ? FIT.kvm : FIT.kv) * BW) * 1e3;
    var mat = B * Sx * 2 * nAct(m) / g / (0.5 * d.fl[q]) * 1e3;
    var att = B * Sx * (4 * L * m.A + 4 * Math.min(L, m.win || 0) * m.Aw) / g / (0.5 * d.fl.bf16) * 1e3;
    var ct = mat + att;
    var comm = 2 * m.layers * ar(d, g, B * Sx * m.hid * 2) * 1e3;
    var mem = w + kv, ex = Math.max(0, mat - w) + Math.max(0, att - kv);
    return { floor: floor, w: w, kv: kv, fl: ex, ct: ct, comm: comm, total: floor + mem + ex + comm };
  }
  function etau(L) { var a = ALPHA0; return (1 - Math.pow(a, KSPEC + 1)) / (1 - a); }
  function itl(s, B, L) {
    if (!s.spec) return step(s, B, L, 1).total;
    var v = step(s, B, L, KSPEC + 1).total, dr = KSPEC * 0.06 * step(s, B, L, 1).total;
    return (v + dr) / etau(L);
  }
  function itlParts(s, B, L) {
    var Sx = s.spec ? KSPEC + 1 : 1, p = step(s, B, L, Sx);
    if (!s.spec) return p;
    var e = etau(L), dr = KSPEC * 0.06 * step(s, B, L, 1).total, o = {};
    ["floor", "w", "kv", "fl", "comm"].forEach(function (k) { o[k] = p[k] / e; });
    o.floor += dr / e; o.total = (p.total + dr) / e; o.ct = p.ct / e; return o;
  }
  function prefill(s, N, nb) {
    nb = nb || 1; var d = DEV[s.dev], m = MOD[s.mod], q = s.q, g = s.tp;
    var tok = N * nb, ch = Math.ceil(tok / CHUNK);
    var lin = 2 * nAct(m) * tok / (d.fl[q] * (m.moe ? FIT.moe : (q === "fp4" ? FIT.dense : FIT.dense8)));
    /* A causal window attends min(position, window) keys: N²/2 pairs until it is full, then W more per token. */
    var W = m.win || 0, pairs = N <= W ? N * N / 2 : W * N - W * W / 2;
    var att = nb * (2 * m.A * N * N + 4 * pairs * m.Aw) / (d.fl.bf16 * FIT.attn);
    var ct = (lin + att) / g;
    var wr = ch * wRead(m, Math.min(tok, CHUNK), q) / g / (d.ew[q] * d.bw);
    var comm = g < 2 ? 0 : FIT.net * 2 * m.layers * (ch * 2 * (g - 1) * d.ah + 2 * (g - 1) / g * tok * m.hid * 2 / d.lb);
    return { lin: lin / g, att: att / g, wr: wr, comm: comm, total: (ct + wr + comm) * 1e3 };  /* D29: compute and the chunk weight sweep add */
  }
  function bmax(s, ctx) { var f = fits(s); if (!f.ok) return 0; return Math.max(0, Math.min(256, Math.floor(f.free / perSeq(MOD[s.mod], ctx, s.tp)))); }
  function serve(s, ISL, OSL, C, mode) {
    var d = DEV[s.dev], Bm = bmax(s, ISL + OSL); if (Bm < 1) return null;
    var B = Math.min(C, Bm), Lb = ISL + OSL / 2, td = itl(s, B, Lb), P = prefill(s, ISL, 1).total, TTFT, IT, E2E;
    if (mode === "lock") { TTFT = d.pf0 + prefill(s, ISL, B).total; IT = td; E2E = TTFT + (OSL - 1) * IT; }
    else {
      var stall = (B - 1) * KAPPA * P; TTFT = d.pf0 + P; E2E = TTFT + (OSL - 1) * td;
      for (var i = 0; i < 40; i++) { var sh = TTFT / E2E; TTFT = d.pf0 + P + stall * sh; IT = td + stall * (1 - sh) / (OSL - 1); E2E = TTFT + (OSL - 1) * IT; }
    }
    if (C > Bm) { TTFT += (C / Bm - 1) * E2E; E2E = TTFT + (OSL - 1) * IT; }
    return { TTFT: TTFT, ITL: IT, E2E: E2E, TPS: 1000 / IT, Bm: Bm, B: B, P: P };
  }
  var COL = { floor: "var(--ir-fo)", w: "var(--ir-w)", kv: "var(--ir-kv)", fl: "var(--ir-fl)", comm: "var(--ir-cm)" };
  var NAME = { floor: S.nFloor, w: S.nW, kv: S.nKv, fl: S.nFl, comm: S.nCm };
  var CLS = { floor: "ir-c-floor", w: "ir-c-w", kv: "ir-c-kv", fl: "ir-c-fl", comm: "ir-c-cm" };
  var WHY = { floor: S.whyFloor, w: S.whyW, kv: S.whyKv, fl: S.whyFl, comm: S.whyCm };
  var DC = { b300: "var(--ir-w)", rtx: "var(--ir-fl)", spark: "var(--ir-kv)", thor: "var(--ir-cm)" };
  var MC = { d27: "var(--ir-w)", m35: "var(--ir-fl)", m120: "var(--ir-fo)", m229: "var(--ir-kv)" };
  function topTwo(p) { var k = ["floor", "w", "kv", "fl", "comm"].sort(function (a, b) { return p[b] - p[a]; }); return k; }
  function near(p) { var k = topTwo(p); return p[k[1]] >= 0.85 * p[k[0]] ? k[1] : null; }
  function dominant(p) { var c = { floor: p.floor, w: p.w, kv: p.kv, comm: p.comm, fl: p.fl }; var k = "floor"; for (var x in c) if (c[x] > c[k]) k = x; return k; }
  function lc(t) { return /^[A-Z][a-z]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t; }
  function qName(q) { return q === "fp4" ? "NVFP4" : q.toUpperCase(); }
  function tpTxt(g) { return g > 1 ? " TP" + g : ""; }
  function esc(t) { return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;"); }

  /* ---------- generic SVG chart ---------- */
  function nice(mx) { var p = Math.pow(10, Math.floor(Math.log10(mx))), r = mx / p; return (r <= 1 ? 1 : r <= 2 ? 2 : r <= 2.5 ? 2.5 : r <= 5 ? 5 : 10) * p; }
  function linTicks(mx) { var st = nice(mx / 5), t = []; for (var v = 0; v <= mx + 1e-9; v += st) t.push(+v.toPrecision(6)); return t; }
  function logTicks(a, b) { var t = []; for (var e = Math.floor(Math.log10(a)); e <= Math.ceil(Math.log10(b)); e++) [1, 2, 5].forEach(function (m) { var v = m * Math.pow(10, e); if (v >= a * 0.999 && v <= b * 1.001) t.push(v); }); return t; }
  var CH = [];
  function chart(host, build) {
    var svg = host.querySelector("svg"), tip = host.querySelector(".ir-tip"), pts = [];
    function draw() {
      var W = host.clientWidth, H = host.clientHeight; if (!W || !H) return;
      var c = build(); if (!c) { svg.innerHTML = ""; return; }
      var narrow = W < 520;
      var m = { l: 58, r: narrow ? 12 : (c.rpad || 18), t: 16, b: 46 };
      var all = []; c.series.forEach(function (s) { s.pts.forEach(function (p) { if (isFinite(p[1]) && p[1] > 0) all.push(p); }); });
      var ymax = c.y.max || (all.length ? nice(Math.max.apply(null, all.map(function (p) { return p[1]; })) * 1.05) : 1);
      var ymin = c.y.log ? (c.y.min || Math.max(Math.min.apply(null, all.map(function (p) { return p[1]; })) * 0.8, 1e-9)) : (c.y.min || 0);
      var sx = c.x.log ? function (v) { return m.l + (Math.log(v) - Math.log(c.x.min)) / (Math.log(c.x.max) - Math.log(c.x.min)) * (W - m.l - m.r); } : function (v) { return m.l + (v - c.x.min) / (c.x.max - c.x.min) * (W - m.l - m.r); };
      var sy = c.y.log ? function (v) { return H - m.b - (Math.log(v) - Math.log(ymin)) / (Math.log(ymax) - Math.log(ymin)) * (H - m.t - m.b); } : function (v) { return H - m.b - (v - ymin) / (ymax - ymin) * (H - m.t - m.b); };
      var o = "", yt = c.y.ticks || (c.y.log ? logTicks(ymin, ymax) : linTicks(ymax)), yf = c.y.fmt || f1, xf = c.x.fmt || f1;
      yt.forEach(function (v) { if (v < ymin || v > ymax) return; o += '<line class="ir-grid" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + sy(v) + '" y2="' + sy(v) + '"/><text x="' + (m.l - 7) + '" y="' + (sy(v) + 4) + '" text-anchor="end">' + yf(v) + "</text>"; });
      var xt = c.x.ticks; if (narrow && xt.length > 6) xt = xt.filter(function (_, i) { return i % 2 === 0; });
      xt.forEach(function (v) { o += '<text x="' + sx(v) + '" y="' + (H - m.b + 18) + '" text-anchor="middle">' + xf(v) + "</text>"; });
      o += '<line class="ir-axis" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + (H - m.b) + '" y2="' + (H - m.b) + '"/>';
      o += '<text x="' + ((m.l + W - m.r) / 2) + '" y="' + (H - 8) + '" text-anchor="middle" class="ir-lab">' + esc(c.x.label) + '</text><text x="14" y="' + (m.t + 4) + '" class="ir-lab" transform="rotate(-90 14 ' + (m.t + 4) + ')" text-anchor="end">' + esc(c.y.label) + "</text>";
      pts = [];
      c.series.forEach(function (s) {
        var P = s.pts.filter(function (p) { return isFinite(p[1]) && p[1] > 0 && p[1] <= ymax * 1.0001 && p[1] >= ymin * 0.9999; }); if (!P.length) return;
        if (s.area) {
          var top = s.pts.map(function (p) { return sx(p[0]) + "," + sy(Math.max(p[1], ymin)); });
          var bot = s.base.map(function (p) { return sx(p[0]) + "," + sy(Math.max(p[1], ymin)); }).reverse();
          o += '<polygon points="' + top.concat(bot).join(" ") + '" style="fill:' + s.col + ';fill-opacity:.85;stroke:var(--ir-panel);stroke-width:1"/>';
        } else if (!s.only) {
          o += '<path d="' + P.map(function (p, i) { return (i ? "L" : "M") + sx(p[0]).toFixed(1) + "," + sy(p[1]).toFixed(1); }).join("") + '" style="fill:none;stroke:' + s.col + ";stroke-width:" + (s.wd || 2.2) + ";" + (s.dash ? "stroke-dasharray:6 5" : "") + '"/>';
        }
        if (s.dots || s.only) P.forEach(function (p) { o += '<circle cx="' + sx(p[0]) + '" cy="' + sy(p[1]) + '" r="' + (s.r || 4.5) + '" style="fill:' + s.col + ';stroke:var(--ir-panel);stroke-width:2"/>'; });
        if (s.label && !narrow) { var p = P[P.length - 1], end = sx(p[0]) + 6 > W - 60; o += '<text x="' + Math.min(sx(p[0]) + 6, W - 4) + '" y="' + (sy(p[1]) + 4) + '" class="ir-lab"' + (end ? ' text-anchor="end"' : "") + ">" + esc(s.label) + "</text>"; }
        P.forEach(function (p) { pts.push({ x: sx(p[0]), y: sy(p[1]), t: s.name + ": " + xf(p[0]) + " → " + (c.y.tfmt || yf)(p[1]) }); });
      });
      if (c.extra && !narrow) o += c.extra(sx, sy, W, H, m);
      o += '<circle class="ir-hv" r="6" style="display:none"/>';
      svg.innerHTML = o;
      if (c.legend || (narrow && c.series.some(function (s) { return s.label; }))) {
        var lg = host.parentNode.querySelector(".ir-mlegend");
        if (lg) lg.innerHTML = c.series.filter(function (s) { return s.label || c.legend; }).map(function (s) { return '<span><i style="background:' + s.col + '"></i>' + esc(s.name) + "</span>"; }).join("");
      } else { var lg2 = host.parentNode.querySelector(".ir-mlegend"); if (lg2) lg2.innerHTML = ""; }
    }
    svg.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, b = null, bd = 1e9;
      pts.forEach(function (p) { var dd = (p.x - x) * (p.x - x) + (p.y - y) * (p.y - y); if (dd < bd) { bd = dd; b = p; } });
      var hv = svg.querySelector(".ir-hv");
      if (!b || bd > 2500) { tip.hidden = true; if (hv) hv.style.display = "none"; return; }
      tip.hidden = false; tip.textContent = b.t; var tw = tip.offsetWidth;
      tip.style.left = Math.max(4, Math.min(b.x + 10, r.width - tw - 4)) + "px"; tip.style.top = Math.max(4, b.y - 34) + "px";
      if (hv) { hv.setAttribute("cx", b.x); hv.setAttribute("cy", b.y); hv.style.display = ""; }
    });
    svg.addEventListener("pointerleave", function () { tip.hidden = true; var hv = svg.querySelector(".ir-hv"); if (hv) hv.style.display = "none"; });
    if (window.ResizeObserver) new ResizeObserver(draw).observe(host); else window.addEventListener("resize", draw);
    CH.push(draw);
  }
  var ctxAx = { log: true, min: 128, max: 131072, ticks: CTX, fmt: fT, label: S.ax_ctx };

  /* ---------- the charts, keyed by data-ir-chart ---------- */
  var CHARTS = {
    step: function (cap) {
      if (!fits(ST).ok) return null; var B = ST.C, keys = ["floor", "comm", "w", "kv", "fl"], acc = CTX.map(function (L) { return [L, 0]; }), series = [];
      keys.forEach(function (k) {
        var base = acc.map(function (p) { return [p[0], p[1]]; });
        CTX.forEach(function (L, i) { acc[i][1] += itlParts(ST, B, L)[k]; });
        var mx = Math.max.apply(null, CTX.map(function (L, i) { return acc[i][1] - base[i][1]; }));
        if (mx < 1e-6) return;
        series.push({ name: NAME[k], col: COL[k], area: true, base: base, pts: acc.map(function (p) { return [p[0], p[1]]; }) });
      });
      series.push({ name: S.itlTotal, col: "var(--ir-ink)", wd: 1.5, pts: CTX.map(function (L) { return [L, itlParts(ST, B, L).total]; }) });
      cap(T("capStep", { c: B, dev: DEV[ST.dev].sh, mod: MOD[ST.mod].sh, q: qName(ST.q), tp: ST.tp > 1 ? ", TP" + ST.tp : "", spec: ST.spec ? ", MTP" : "" }));
      return { x: ctxAx, y: { label: S.ax_msTok, fmt: f1 }, series: series, legend: true };
    },
    roofline: function (cap) {
      var q = ST.q, xs = []; for (var e = -0.5; e <= 5; e += 0.05) xs.push(Math.pow(10, e));
      var series = Object.keys(DEV).map(function (k) { var d = DEV[k]; return { name: d.sh, col: DC[k], label: d.sh, pts: xs.map(function (I) { return [I, Math.min(d.fl[q], I * d.bw) / 1e12]; }) }; });
      var d = DEV[ST.dev], m = MOD[ST.mod], pts = [];
      function dec(B) { return B * 2 * nAct(m) / (wRead(m, B, q) + B * 1024 * m.kv); }
      function pre(n) { return 2 * nAct(m) * n / wRead(m, n, q); }
      [[S.wlDec1, dec(1)], [S.wlDec64, dec(64)], [S.wlPre128, pre(128)], [S.wlPre2k, pre(2048)], [S.wlPre16k, pre(16384)]].forEach(function (a) { pts.push({ lab: a[0], I: a[1], y: Math.min(d.fl[q], a[1] * d.bw) / 1e12 }); });
      series.push({ name: T("wlOn", { dev: d.sh }), col: "var(--ir-ink)", only: true, r: 5, pts: pts.map(function (p) { return [p.I, p.y]; }) });
      cap(T("capRoof", { q: qName(q), dev: d.sh, mod: m.sh }));
      var kf = function (v) { return v >= 1000 ? (v / 1000) + "K" : v; };
      return { x: { log: true, min: Math.pow(10, -0.5), max: 1e5, ticks: [1, 10, 100, 1000, 10000, 100000], fmt: kf, label: S.ax_ai }, y: { log: true, min: 0.1, max: 20000, ticks: [1, 10, 100, 1000, 10000], label: S.ax_tflops, fmt: kf, tfmt: f1 }, series: series, rpad: 70,
        extra: function (sx, sy) { return pts.map(function (p, i) { return '<text x="' + (sx(p.I) + 7) + '" y="' + (sy(p.y) + (i % 2 ? 16 : -8)) + '" class="ir-lab">' + esc(p.lab) + "</text>"; }).join(""); } };
    },
    batch: function (cap) {
      var series = [];
      Object.keys(MOD).forEach(function (k) { var m = MOD[k], g = fitTP(ST.dev, k, ST.q); if (!g) return; var s = { dev: ST.dev, mod: k, q: ST.q, tp: g, spec: ST.spec }; series.push({ name: m.sh + tpTxt(g), label: m.sh, col: MC[k], dots: true, pts: CS.map(function (C) { return [C, itl(s, C, 1024)]; }) }); });
      cap(T("capBatch", { dev: DEV[ST.dev].sh, q: qName(ST.q), spec: ST.spec ? ", MTP" : "" }));
      return { x: { log: true, min: 1, max: 64, ticks: CS, label: S.ax_c }, y: { label: S.ax_msTok }, series: series, rpad: 110 };
    },
    union: function (cap) {
      var ns = [1, 2, 4, 8, 16, 32, 64, 128, 256]; cap(S.capUnion);
      return { x: { log: true, min: 1, max: 256, ticks: ns, label: S.ax_tokStep }, y: { max: 1, ticks: [0, .25, .5, .75, 1], fmt: function (v) { return Math.round(v * 100) + "%"; }, label: S.ax_expRead }, rpad: 140, series: [
        { name: S.union256, label: S.union256s, col: "var(--ir-kv)", dots: true, pts: ns.map(function (n) { return [n, union(n, 256, 8) / 256]; }) },
        { name: S.union128, label: S.union128s, col: "var(--ir-w)", dots: true, pts: ns.map(function (n) { return [n, union(n, 128, 4) / 128]; }) }] };
    },
    context: function (cap) {
      if (!fits(ST).ok) return null; var series = [], cols = ["var(--ir-w)", "var(--ir-fl)", "var(--ir-kv)"];
      [1, 8, 32].forEach(function (C, i) { series.push({ name: "C=" + C, label: "C=" + C, col: cols[i], pts: CTX.filter(function (L) { return bmax(ST, L) >= C; }).map(function (L) { return [L, itl(ST, C, L)]; }) }); });
      var s8 = step(ST, 8, 128, 1); series.push({ name: S.wOnly, col: "var(--ir-mute)", dash: true, wd: 1.5, pts: CTX.map(function (L) { return [L, s8.floor + s8.w + s8.comm]; }) });
      var m = MOD[ST.mod]; function Ls(C) { return wRead(m, C, ST.q) / (C * m.kv / Math.min(ST.tp, m.kvh) * ST.tp); }
      cap(T("capCtx", { dev: DEV[ST.dev].sh, mod: m.sh, q: qName(ST.q), l1: fTr(Ls(1)), l8: fTr(Ls(8)), l32: fTr(Ls(32)) }));
      return { x: ctxAx, y: { log: true, label: S.ax_msTok }, series: series, rpad: 60 };
    },
    prefill: function (cap) {
      var Ns = [128, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072], series = [];
      Object.keys(DEV).forEach(function (k) { var g = fitTP(k, ST.mod, ST.q); if (!g) return; var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: false }; series.push({ name: DEV[k].sh + tpTxt(g), label: DEV[k].sh, col: DC[k], dots: true, pts: Ns.map(function (N) { return [N, (DEV[k].pf0 + prefill(s, N, 1).total) / 1000]; }) }); });
      var m = MOD[ST.mod], eff = m.moe ? FIT.moe : (ST.q === "fp4" ? FIT.dense : FIT.dense8), d = DEV[ST.dev];
      var cross = nAct(m) / m.A * (d.fl.bf16 * FIT.attn) / (d.fl[ST.q] * eff);
      cap(T("capPrefill", { mod: m.sh, q: qName(ST.q), n: fTr(cross) }));
      return { x: { log: true, min: 128, max: 131072, ticks: Ns, fmt: fT, label: S.ax_prompt }, y: { log: true, label: S.ax_ttftS, fmt: function (v) { return v < 1 ? String(v) : v.toFixed(0); }, tfmt: function (v) { return fMs(v * 1000); } }, series: series, rpad: 90 };
    },
    output: function (cap) {
      if (!fits(ST).ok) return null; var Os = [16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384], series = [];
      [[1024, "var(--ir-w)"], [8192, "var(--ir-fl)"], [32768, "var(--ir-kv)"]].forEach(function (a) { var I = a[0]; series.push({ name: T("tpsIn", { l: fT(I) }), label: T("tpsInS", { l: fT(I) }), col: a[1], dots: true, pts: Os.filter(function (O) { return bmax(ST, I + O) >= 1; }).map(function (O) { return [O, 1000 / itl(ST, 1, I + O / 2)]; }) }); });
      cap(S.capOut);
      return { x: { log: true, min: 16, max: 16384, ticks: Os.filter(function (_, i) { return i % 2 === 0; }), fmt: fT, label: S.ax_out }, y: { label: S.ax_tpsUser }, series: series, rpad: 70 };
    },
    users: function (cap) {
      if (!fits(ST).ok) return null; var mem = [], spd = [];
      CTX.forEach(function (L) { mem.push([L, bmax(ST, L)]); var lo = 0, hi = 4096; while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (itl(ST, mid, L) <= 50) lo = mid; else hi = mid; } spd.push([L, lo]); });
      cap(T("capUsers", { dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh, q: qName(ST.q) }));
      return { x: ctxAx, y: { log: true, min: 1, max: 4096, ticks: [1, 4, 16, 64, 256, 1024, 4096], label: S.ax_users, fmt: function (v) { return v; } }, series: [
        { name: S.memLim, label: S.memLimS, col: "var(--ir-w)", dots: true, pts: mem },
        { name: S.spdLim, label: S.spdLimS, col: "var(--ir-kv)", dots: true, pts: spd }], rpad: 70 };
    },
    tp: function (cap) {
      var series = []; ["b300", "spark"].forEach(function (k) { var pts = []; [1, 2, 4, 8].forEach(function (g) { var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: ST.spec }; if (!fits(s).ok) return; pts.push([g, itl(s, 1, 1024)]); }); series.push({ name: DEV[k].sh, label: DEV[k].sh, col: DC[k], dots: true, pts: pts }); });
      cap(T("capTp", { mod: MOD[ST.mod].sh, q: qName(ST.q) }));
      return { x: { log: true, min: 1, max: 8, ticks: [1, 2, 4, 8], label: S.ax_tp }, y: { log: true, label: S.ax_msTok }, series: series, rpad: 70 };
    },
    tp32k: function (cap) {
      var series = []; ["b300", "spark"].forEach(function (k) { var pts = []; [1, 2, 4, 8].forEach(function (g) { var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: false }; if (!fits(s).ok) return; pts.push([g, (DEV[k].pf0 + prefill(s, 32768, 1).total) / 1000]); }); series.push({ name: DEV[k].sh, label: DEV[k].sh, col: DC[k], dots: true, pts: pts }); });
      cap(T("capTp32", { net: FIT.net }));
      return { x: { log: true, min: 1, max: 8, ticks: [1, 2, 4, 8], label: S.ax_tp }, y: { log: true, label: S.ax_ttft32, fmt: function (v) { return v < 1 ? String(v) : v.toFixed(0); }, tfmt: function (v) { return fMs(v * 1000); } }, series: series, rpad: 70 };
    },
    spec: function (cap) {
      if (!fits(ST).ok) return null; var series = [], on = Object.assign({}, ST, { spec: true }), off = Object.assign({}, ST, { spec: false });
      [[1024, "var(--ir-w)"], [8192, "var(--ir-fl)"], [32768, "var(--ir-kv)"]].forEach(function (a) { var L = a[0]; series.push({ name: T("spdAt", { l: fT(L) }), label: fT(L), col: a[1], dots: true, pts: CS.filter(function (C) { return bmax(ST, L) >= C; }).map(function (C) { return [C, itl(off, C, L) / itl(on, C, L)]; }) }); });
      series.push({ name: S.breakEven, col: "var(--ir-mute)", dash: true, wd: 1.2, pts: [[1, 1], [64, 1]] });
      cap(T("capSpec", { dev: DEV[ST.dev].sh, mod: MOD[ST.mod].sh }));
      return { x: { log: true, min: 1, max: 64, ticks: CS, label: S.ax_c }, y: { min: 0, max: 3, ticks: [0, .5, 1, 1.5, 2, 2.5, 3], fmt: function (v) { return v + "×"; }, label: S.ax_speedup }, series: series, rpad: 50 };
    },
    load: function (cap) {
      if (!fits(ST).ok) return null; var ISL = 32768, Cs = [1, 2, 4, 8, 16, 32, 64], series = [];
      [["lock", "var(--ir-w)", S.lockL, S.lock], ["stag", "var(--ir-kv)", S.stagL, S.stag]].forEach(function (a) { series.push({ name: T("ttftOf", { m: a[2] }), label: a[3], col: a[1], dots: true, pts: Cs.map(function (C) { var r = serve(ST, ISL, 1024, C, a[0]); return [C, r ? r.TTFT / 1000 : NaN]; }) }); });
      var bm = bmax(ST, ISL + 1024);
      cap(T("capLoad", { l: fT(ISL), dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh, n: bm >= 256 ? "256+" : bm }));
      return { x: { log: true, min: 1, max: 64, ticks: Cs, label: S.ax_c }, y: { log: true, label: S.ax_ttftS, fmt: function (v) { return v < 1 ? String(v) : v.toFixed(0); }, tfmt: function (v) { return fMs(v * 1000); } }, series: series, rpad: 80 };
    },
    loaditl: function (cap) {
      if (!fits(ST).ok) return null; var ISL = 32768, Cs = [1, 2, 4, 8, 16, 32, 64], series = [];
      [["lock", "var(--ir-w)", S.lockL, S.lock], ["stag", "var(--ir-kv)", S.stagL, S.stag]].forEach(function (a) { series.push({ name: T("itlOf", { m: a[2] }), label: a[3], col: a[1], dots: true, pts: Cs.map(function (C) { var r = serve(ST, ISL, 1024, C, a[0]); return [C, r ? r.ITL : NaN]; }) }); });
      cap(T("capLoadItl", { dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh }));
      return { x: { log: true, min: 1, max: 64, ticks: Cs, label: S.ax_c }, y: { label: S.ax_itl }, series: series, rpad: 80 };
    }
  };

  /* ---------- tool: controls, map, ledger ---------- */
  var root, sDev, sMod, sQ, sTp, bSp;
  function syncTp() {
    var d = DEV[ST.dev];
    sTp.innerHTML = d.tps.map(function (g) { return '<option value="' + g + '">' + (g === 1 ? S.tpNone : "TP" + g + (ST.dev === "spark" ? T("tpNodes", { n: g }) : "")) + "</option>"; }).join("");
    if (d.tps.indexOf(ST.tp) < 0) ST.tp = fitTP(ST.dev, ST.mod, ST.q) || d.tps[d.tps.length - 1];
    sTp.value = ST.tp;
  }
  function drawMap() {
    var map = root.querySelector(".ir-map"), f = fits(ST);
    if (!f.ok) { map.style.gridTemplateColumns = "1fr"; map.innerHTML = '<div class="ir-cell ir-c-no ir-nofit">' + T("noFit", { w: f1(f.w / 1e9), b: f1(f.budget / 1e9) }) + "</div>"; return; }
    map.style.gridTemplateColumns = "3.2em repeat(" + CTX.length + ",minmax(0,1fr))";
    var h = "";
    CS.slice().reverse().forEach(function (C) {
      h += '<div class="ir-ax ir-ay">C ' + C + "</div>";
      CTX.forEach(function (L) {
        var Bm = bmax(ST, L), cls, txt;
        if (C > Bm) { cls = "ir-c-q"; txt = Bm < 1 ? "×" : "Q"; } else { var p = itlParts(ST, C, L), nr = near(p), dm = dominant(p); cls = CLS[dm] + (nr ? " ir-near" : ""); txt = f1(1000 / p.total); }
        var ttl = T("cellTitle", { c: C, l: fT(L) }) + (C <= Bm && nr ? T("nearTitle", { a: lc(NAME[dm]), b: lc(NAME[nr]) }) : "");
        h += '<button type="button" class="ir-cell ' + cls + (C === ST.C && L === ST.L ? " ir-sel" : "") + '" data-c="' + C + '" data-l="' + L + '" title="' + ttl + '">' + txt + "</button>";
      });
    });
    h += "<div></div>" + CTX.map(function (L) { return '<div class="ir-ax">' + fT(L) + "</div>"; }).join("");
    map.innerHTML = h;
    Array.prototype.forEach.call(map.querySelectorAll(".ir-cell"), function (b) { b.onclick = function () { ST.C = +b.getAttribute("data-c"); ST.L = +b.getAttribute("data-l"); upd(); }; });
  }
  function drawLedger() {
    var el = root.querySelector(".ir-ledger"), f = fits(ST);
    if (!f.ok) { el.innerHTML = "<h4>" + S.noLedgerH + '</h4><p class="ir-note">' + S.noLedger + "</p>"; return; }
    var Bm = bmax(ST, ST.L);
    if (Bm < 1) { el.innerHTML = "<h4>" + S.noLedgerH + '</h4><p class="ir-note">' + S.noLedger + "</p>"; return; }
    var B = Math.min(ST.C, Math.max(Bm, 1)), p = itlParts(ST, B, ST.L), d = DEV[ST.dev];
    var parts = ["floor", "w", "kv", "fl", "comm"], mx = Math.max.apply(null, parts.map(function (k) { return p[k]; }).concat([1e-9]));
    var sv = serve(ST, ST.L, 1024, ST.C, "stag"), dom = dominant(p), nr = near(p);
    el.innerHTML = "<h4>" + T("ledgerH", { c: ST.C, l: fT(ST.L), dev: d.sh, tp: tpTxt(ST.tp) }) + "</h4>" +
      parts.map(function (k) { return '<div class="ir-lrow"><span><span class="ir-sw" style="background:' + COL[k] + '"></span>' + NAME[k] + '</span><div class="ir-bar" style="width:' + (p[k] / mx * 100).toFixed(1) + "%;background:" + COL[k] + '"></div><b>' + f1(p[k]) + " ms</b></div>"; }).join("") +
      '<div class="ir-kpis"><div class="ir-kpi"><span>' + T("kpiItl", { l: fT(ST.L) }) + "</span><strong>" + fMs(p.total) + " · " + f1(1000 / p.total) + '</strong></div><div class="ir-kpi"><span>' + S.kpiItlLoad + "</span><strong>" + (sv ? fMs(sv.ITL) + " · " + f1(sv.TPS) : "—") + '</strong></div><div class="ir-kpi"><span>' + T("kpiTtft", { l: fT(ST.L), c: ST.C }) + "</span><strong>" + (sv ? fMs(sv.TTFT) : "—") + '</strong></div><div class="ir-kpi"><span>' + S.kpiE2e + "</span><strong>" + (sv ? fMs(sv.E2E) : "—") + "</strong>" + (sv ? '<small>' + T("kpiE2eHow", { ttft: fMs(sv.TTFT), itl: f1(sv.ITL) }) + "</small>" : "") + '</div><div class="ir-kpi"><span>' + S.kpiFit + "</span><strong>" + (Bm >= 256 ? "256+" : Bm) + "</strong></div></div>" +
      '<p class="ir-note ir-fitnote">' + T("fitNote", { l: fT(ST.L), grp: ST.tp > 1 ? T("fitGrp", { g: ST.tp }) : "" }) + "</p>" +
      '<p class="ir-verdict"><b>' + T("largest", { n: NAME[dom] }) + "</b> " + WHY[dom] + (nr ? T("nearNote", { other: lc(NAME[nr]) }) : "") + (ST.C > Bm ? T("queueNote", { n: Bm }) : "") + (ST.spec ? T("specNote", { t: etau(ST.L).toFixed(2) }) : "") + "</p>";
  }
  function selLine() {
    return T("selLine", { dev: DEV[ST.dev].sh, tp: tpTxt(ST.tp), mod: MOD[ST.mod].sh, q: qName(ST.q), spec: ST.spec ? " · MTP" : "", c: ST.C, l: fT(ST.L) });
  }
  function capTable(tbl) {
    var m = MOD[ST.mod], Ls = [8192, 32768, 131072];
    var h = "<thead><tr><th>" + T("capTabH", { mod: m.sh, q: qName(ST.q) }) + '</th><th class="ir-n">' + S.capTabSweep + "</th>" + Ls.map(function (L) { return '<th class="ir-n">' + T("capTabMem", { l: fT(L) }) + '</th><th class="ir-n">' + T("capTabSpd", { l: fT(L) }) + "</th>"; }).join("") + "</tr></thead><tbody>";
    Object.keys(DEV).forEach(function (k) {
      var d = DEV[k], g = fitTP(k, ST.mod, ST.q);
      h += "<tr><td>" + d.sh + (g > 1 ? " ×" + g : "") + '</td><td class="ir-n">' + f1(d.mem * 1e9 / d.bw * 1e3) + " ms</td>";
      if (!g) { h += '<td colspan="6">' + (d.tps[d.tps.length - 1] === 1 ? T("capTabNoFit1") : T("capTabNoFit", { n: d.tps[d.tps.length - 1] })) + "</td></tr>"; return; }
      var s = { dev: k, mod: ST.mod, q: ST.q, tp: g, spec: ST.spec };
      Ls.forEach(function (L) { var bm = bmax(s, L), lo = 0, hi = 4096; while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (itl(s, mid, L) <= 50) lo = mid; else hi = mid; } h += '<td class="ir-n">' + (bm >= 256 ? "256+" : bm) + '</td><td class="ir-n">' + lo + "</td>"; });
      h += "</tr>";
    });
    tbl.innerHTML = h + "</tbody>";
  }
  function worked(el) {
    var ex = [
      { t: S.wkA, k: "A", s: { dev: "spark", mod: "d27", q: "fp8", tp: 1, spec: false }, I: 32768, O: 1024, C: 1 },
      { t: S.wkB, k: "B", s: { dev: "b300", mod: "m229", q: "fp8", tp: 2, spec: false }, I: 32768, O: 1024, C: 32 },
      { t: S.wkC, k: "C", s: { dev: "spark", mod: "m120", q: "fp4", tp: 2, spec: false }, s2: { dev: "rtx", mod: "m120", q: "fp4", tp: 1, spec: false }, I: 8192, O: 1024, C: 8 }];
    var h = "";
    ex.forEach(function (e) {
      var r = serve(e.s, e.I, e.O, e.C, "stag"), B = Math.min(e.C, r ? r.Bm : 1), p = step(e.s, B, e.I + e.O / 2, 1), pf = prefill(e.s, e.I, 1);
      h += "<h4>" + e.t + "</h4><p>" + T("wkBody", { ctx: fT(e.I + e.O / 2), floor: f1(p.floor), w: f1(p.w), kv: f1(p.kv), cm: f1(p.comm), itl: f1(p.total), tps0: f1(1000 / p.total), dom: "<b>" + lc(NAME[dominant(p)]) + "</b>", pc: fMs((pf.lin + pf.att) * 1e3), att: Math.round(pf.att / (pf.lin + pf.att) * 100), chk: Math.ceil(e.I / CHUNK) === 1 ? S.chunkOne : T("chunkMany", { n: Math.ceil(e.I / CHUNK) }), wr: fMs(pf.wr * 1e3), pn: fMs(pf.comm * 1e3), ttft: r ? fMs(r.TTFT) : "—", itl2: r ? f1(r.ITL) : "—", tps: r ? f1(r.TPS) : "—", agg: r ? f1(r.TPS * Math.min(e.C, r.Bm)) : "—", e2e: r ? fMs(r.E2E) : "—", bm: r ? (r.Bm >= 256 ? "256+" : r.Bm) : "—" });
      if (e.s2) { var r2 = serve(e.s2, e.I, e.O, e.C, "stag"), p2 = step(e.s2, Math.min(e.C, r2.Bm), e.I + e.O / 2, 1); h += T("wkRtx", { itl: f1(p2.total), tps0: f1(1000 / p2.total), dom: lc(NAME[dominant(p2)]), ttft: fMs(r2.TTFT), itl2: f1(r2.ITL), tps: f1(r2.TPS), e2e: fMs(r2.E2E), x: f1(DEV.rtx.bw / DEV.spark.bw / 2) }); }
      h += '</p><p class="ir-lesson">' + S["wkLesson" + e.k] + "</p>";
    });
    el.innerHTML = h;
  }
  var EXTRA = [];
  function upd() {
    if (root) { drawMap(); drawLedger(); }
    CH.forEach(function (f) { f(); });
    EXTRA.forEach(function (f) { f(); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-sel]"), function (el) { el.firstChild.nodeValue = selLine() + " — "; });
  }
  function toolNote() {
    var n = root && root.querySelector(".ir-toolnote");
    if (n) n.textContent = T("toolNote", { dense: FIT.dense, dense8: FIT.dense8, moe: FIT.moe, attn: FIT.attn, kv: FIT.kv, kvm: FIT.kvm, net: FIT.net });
  }

  function init() {
    root = document.querySelector(".ir-tool");
    if (root) {
      sDev = root.querySelector("[data-ir-ctl=dev]"); sMod = root.querySelector("[data-ir-ctl=mod]"); sQ = root.querySelector("[data-ir-ctl=q]"); sTp = root.querySelector("[data-ir-ctl=tp]"); bSp = root.querySelector("[data-ir-ctl=spec]");
      root.querySelector("[data-ir-lab=dev]").textContent = S.ctlDevice; root.querySelector("[data-ir-lab=mod]").textContent = S.ctlModel;
      root.querySelector("[data-ir-lab=q]").textContent = S.ctlWeights; root.querySelector("[data-ir-lab=tp]").textContent = S.ctlTp; root.querySelector("[data-ir-lab=spec]").textContent = S.ctlSpec;
      sDev.innerHTML = Object.keys(DEV).map(function (k) { return '<option value="' + k + '">' + DEV[k].name + "</option>"; }).join("");
      sMod.innerHTML = Object.keys(MOD).map(function (k) { return '<option value="' + k + '">' + MOD[k].name + "</option>"; }).join("");
      sQ.innerHTML = '<option value="bf16">' + S.qBf16 + '</option><option value="fp8">' + S.qFp8 + '</option><option value="fp4">' + S.qFp4 + "</option>";
      sDev.value = ST.dev; sMod.value = ST.mod; sQ.value = ST.q; bSp.textContent = S.specOff; syncTp();
      sDev.onchange = function () { ST.dev = sDev.value; ST.tp = fitTP(ST.dev, ST.mod, ST.q) || DEV[ST.dev].tps.slice(-1)[0]; syncTp(); upd(); };
      sMod.onchange = function () { ST.mod = sMod.value; ST.tp = Math.max(ST.tp, fitTP(ST.dev, ST.mod, ST.q) || ST.tp); syncTp(); upd(); };
      sQ.onchange = function () { ST.q = sQ.value; ST.tp = Math.max(ST.tp, fitTP(ST.dev, ST.mod, ST.q) || ST.tp); syncTp(); upd(); };
      sTp.onchange = function () { ST.tp = +sTp.value; upd(); };
      bSp.onclick = function () { ST.spec = !ST.spec; bSp.setAttribute("aria-pressed", ST.spec); bSp.textContent = ST.spec ? S.specOn : S.specOff; upd(); };
      var lg = root.querySelector(".ir-legend");
      lg.innerHTML = [["ir-c-floor", S.lgFloor], ["ir-c-w", S.lgW], ["ir-c-kv", S.lgKv], ["ir-c-fl", S.lgFl], ["ir-c-cm", S.lgCm], ["ir-c-q", S.lgQ]].map(function (a) { return '<span><i class="' + a[0] + '"></i>' + a[1] + "</span>"; }).join("");
      root.querySelector(".ir-mapnote").textContent = S.mapNote;
      toolNote();
    }
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-chart]"), function (fig) {
      var key = fig.getAttribute("data-ir-chart"), fn = CHARTS[key]; if (!fn) return;
      var wrap = fig.parentNode, capEl = wrap.querySelector(".ir-captext") || wrap.querySelector(".ir-cap");
      chart(fig, function () { return fn(function (t) { if (capEl) capEl.textContent = t; }); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-table=capacity]"), function (t) { EXTRA.push(function () { capTable(t); }); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-worked]"), function (t) { worked(t); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-ir-sel]"), function (el) {
      el.textContent = "";
      el.appendChild(document.createTextNode(""));
      var a = document.createElement("a"); a.href = "#regime-explorer"; a.textContent = S.selLink; el.appendChild(a);
    });
    upd();
    if (window.fetch) {
      fetch("/assets/data/llm-estimates.json").then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        var f = j && (j.fitted_development || j.fitted); if (!f) return;
        FIT.dense = f.prefill_compute_efficiency_dense || FIT.dense; FIT.dense8 = f.prefill_compute_efficiency_dense8 || FIT.dense8; FIT.moe = f.prefill_compute_efficiency_moe || FIT.moe;
        FIT.attn = f.attention_compute_efficiency || FIT.attn; var k = f.kv_read_efficiency;
        if (typeof k === "number") { FIT.kv = FIT.kvm = k; } else if (k) { FIT.kv = k.dense || FIT.kv; FIT.kvm = k.moe || FIT.kvm; }
        if (f.network_exposed_share != null) FIT.net = f.network_exposed_share;
        toolNote();
        Array.prototype.forEach.call(document.querySelectorAll("[data-ir-worked]"), function (t) { worked(t); });
        upd();
      }).catch(function () {});
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
