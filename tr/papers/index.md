---
title: White Papers
nav_order: 3
has_children: true
lang: tr
page_id: papers-index
description: Openzeka teknik white paper listesi.
permalink: /papers/
---

# White Papers

Aşağıdaki teknik white paper'lar {% include company/block.html name="legal_name" %} tarafından yayımlanmaktadır.

| Başlık | Konu | Platform |
| --- | --- | --- |
| [Yerel LLM Kullanım Rehberi](local-llm-guide) | Donanım → model → yazılım karar rehberi | Jetson, RTX PRO, DGX Spark, DGX/HGX |
| [LLM Çalıştırma Alanında Tedarik Zinciri Saldırıları](llm-supply-chain-security) | Açık ağırlıklı modeller, çıkarım motorları, sohbet şablonları, adapter'lar, ajanlar ve MCP sunucuları: gerçek olaylar, kontrol matrisi, model kabul prosedürü ve güçlendirme kontrol listesi | Yerel ve API tabanlı LLM kurulumları (vLLM, SGLang, llama.cpp, Ollama) |
| [LLM Quantization Seçim Rehberi](llm-quantization-selection) | Quantization seçimi: iş yükü × format × GPU mimarisi × checkpoint güvenilirliği; seçim akışı ve vaka örnekleriyle | NVIDIA Ampere → Blackwell (Jetson, RTX, DGX) |
| [LLM Çıkarımında Engram Offloading](conditional-memory-offloading) | Token başına birkaç satırı okunan büyük embedding tabloları: sistem RAM'ine veya NVMe'ye taşınmaları ve ölçülen sonuçlar | DGX Spark, RTX PRO 6000; DGX B300 bellek mimarisi |
| [NVIDIA DGX B300 ve GB300 NVL72 Cluster Mimarisi Karşılaştırması](b300-gb300-cluster-architecture) | İki Blackwell Ultra mimarisinin teknik karşılaştırması, iş yükü bazlı platform seçim rehberi | NVIDIA DGX B300, GB300 NVL72 (Blackwell Ultra) |
| [DGX Spark 2-Node AI Cluster Kurulum Rehberi](dgx-spark-2node-cluster-setup) | Point-to-point topolojisinde cluster kurulumu, RoCEv2/RDMA, sparkrun | 2x NVIDIA DGX Spark (GB10) |
| [DGX Spark 3-Node AI Cluster Kurulum Rehberi](dgx-spark-3node-cluster-setup) | Ring (mesh) topolojisinde cluster kurulumu, RoCEv2/RDMA, sparkrun | 3x NVIDIA DGX Spark (GB10) |
| [DGX Spark 4-Node AI Cluster Kurulum Rehberi](dgx-spark-4node-cluster-setup) | Switch tabanlı cluster kurulumu, RoCEv2/RDMA, sparkrun, NAS | 4x NVIDIA DGX Spark (GB10) |
| [DGX Spark HPC Developer Kit Kurulum Rehberi](dgx-spark-hpc-developer-kit-setup) | Halka şeklinde kablolanan dört DGX Spark'ın switch'siz kurulumu: management ağı, halka adreslemesi, RDMA testleri, sparkrun ve halka NCCL ayarlarıyla bir TP4 modeli | 4× NVIDIA DGX Spark (GB10) |
| [DGX Spark 8-Node AI Cluster Kurulum Rehberi](dgx-spark-8node-cluster-setup) | Switch tabanlı cluster kurulumu, RoCEv2/RDMA, sparkrun, NAS | 8x NVIDIA DGX Spark (GB10) |
| [Qwen3.6-27B DGX Spark Benchmark](qwen3.6-27b-dgx-spark-benchmark) | LLM quantization karşılaştırması (FP8/AWQ/NVFP4 + MTP) | NVIDIA DGX Spark (GB10) |
| [Qwen3.6-27B DGX Spark Cluster Scaling](qwen3.6-27b-dgx-spark-scaling) | Multi-node ölçekleme (TP1/TP2/TP4), SLO temelli kapasite planlama | 1x/2x/4x NVIDIA DGX Spark (GB10) |
| [LMCache ile LLM Çıkarımında KV Cache Taşıma](kv-cache-offloading-lmcache) | Tekrar kullanılan bağlamlar ve GPU belleğine sığmayan KV cache: üç önbellek katmanı (GPU, CPU, NVMe), ölçülen TTFT ve üretim öncesi doğrulanacak ayarlar | NVIDIA DGX Spark (GB10) |
| [DGX Spark'lar Üzerinde Tensör Paralel Çıkarım İçin Ağ Bağlantı Hızı (200G ve 100G)](dgx-spark-link-speed-tensor-parallel) | Tensör paralel çıkarımda 200G ve 100G bağlantı hızının TTFT ve decode hızına etkisi: teori, tahmin, emüle edilmiş 100G ile TP8 ölçümü ve gerçek 100G bağlantılarla TP4 ölçümü | 8× / 4× NVIDIA DGX Spark (GB10) |
| [Dört DGX Spark ile Switch Olmadan TP4 Çıkarım](dgx-spark-switchless-ring-tensor-parallel) | Dört Spark üzerinde çalışan bir TP4 kurulumunu 200G switch’ten doğrudan halka bağlantıya taşımanın adımları, NCCL ayarları ve vLLM ile SGLang için ölçülen ilk token süresi ve cevap üretim hızı. | 4× NVIDIA DGX Spark (GB10) |
| [Jev'e Açık Ağırlıklı İlk Alternatifler](jev-open-weight-alternatives) | Altı açık ağırlıklı typed-decision modelinin tek bir DGX Spark üzerinde karşılaştırılması: doğruluk, kalibrasyon, şık sırasına duyarlılık ve gecikme — ve hangi işe hangi modelin uyduğu | NVIDIA DGX Spark (GB10) |
| [System One'ın Üretimde Kullanılabilirliği](system-one-production-readiness) | 0,6B'den 27B'ye altı tipli karar modeli, tek bir DGX Spark üzerinde: Türkçe doğruluk, kalibrasyon, paraphrase tutarlılığı, çok kipli sınırlar, motor taşınabilirliği ve üretim için güven eşikleri | NVIDIA DGX Spark (GB10) |
| [DeepSeek-V4.1-Flash 4× DGX Spark Dağıtımı](deepseek-v4.1-flash-4spark-deployment) | 763B MoE modelin 4× DGX Spark (GB10) üzerinde TP4 dağıtımı: vLLM build zinciri, 7 SM121 patch'i, Engram-on-disk, DSpark k=5 | 4× NVIDIA DGX Spark (GB10) |
| [DeepSeek-V4.1-Flash 8× DGX Spark TP8 Dağıtımı](deepseek-v4.1-flash-8spark-deployment) | 763B MoE modelin 8× DGX Spark (GB10) üzerinde TP8 dağıtımı: iki yapılandırma (300K Engram-bellekte, 1M Engram-diskte), NCCL optimizasyonu, benchmark sonuçları ve TP4 karşılaştırması | 8× NVIDIA DGX Spark (GB10) |
| [Kimi K3 DGX-B300 Inference Benchmark](kimi-k3-dgx-b300-inference-benchmark) | Inference engine + speculative decoding karşılaştırması (vLLM vs SGLang, direct vs DSpark) | NVIDIA DGX-B300 (8x Blackwell Ultra, TP=8) |
| [LLM Çıkarım Benchmark Gezgini]({{ '/llm-inference-benchmarks/' | relative_url }}) | Etkileşimli benchmark tablosu: cihaz, model ve kuantizasyona göre filtreleyin, kendi hizmet seviyesi eşiklerinizi girin | DGX Spark (GB10), DGX B300, RTX PRO 6000, Jetson Thor |
| [CV Çıkarım Benchmark Gezgini]({{ '/cv-inference-benchmarks/' | relative_url }}) | Etkileşimli görüntü işleme benchmark'ı: bir cihaz ve tespit modeli seçin; sürdürülen FPS'i, kamera eklendikçe nasıl düştüğünü ve hedef FPS'inizde kaç kamera taşıdığını görün | DGX Spark (GB10), Jetson AGX Thor, Jetson Orin Nano, RTX 3060, RTX 3090 |
| [VLM Çıkarım Benchmark Gezgini]({{ '/vlm-inference-benchmarks/' | relative_url }}) | Etkileşimli görüntü-dil modeli benchmark'ı: görüntü boyutunu ve bir kameranın yanıtı için en fazla ne kadar bekleyebileceğini seçin; her yapılandırmanın kaç kameraya yetiştiğini görün | Jetson AGX Thor, DGX Spark, RTX PRO 6000 Blackwell, Jetson AGX Orin 32GB, Jetson Orin NX 16GB |
