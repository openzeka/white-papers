---
title: "Supplychainaanvallen in LLM-uitvoeringsomgevingen"
parent: White Papers
nav_order: 2
lang: nl
page_id: llm-supply-chain-security
date: 2026-11-30
card_tag: "Technische gids"
description: >-
  Hoe supplychainaanvallen open-weight modellen, inferentie-engines,
  chatsjablonen, adapters, agents en MCP-servers bereiken — met echte
  incidenten, een controlmatrix, een acceptatieprocedure en een
  hardening-checklist voor lokale en API-gebaseerde LLM-deployments.
permalink: /papers/llm-supply-chain-security/
last_modified_date: 2026-11-30
toc: true
---

{% include company/block.html name="prepared_by" %}

> **Reikwijdte:** Open-weight modellen draaien op persoonlijke computers of op eigen servers, en ze via een API gebruiken
> **Datum:** 30 november 2026
> **Doel:** Aantonen dat supplychainaanvallen ook op dit gebied bestaan, de aanvalsoppervlakken met echte incidenten zichtbaar maken en toepasbare verdedigingsmaatregelen bieden
> **Beperking:** Dit document is defensief. Het bevat geen aanvalsstap, exploitpakket of werkende kwaadaardige code.

---

{:.no_toc}
## Inhoudsopgave

* TOC
{:toc}

---

## Inleiding

Dit document is opgesteld voor teams die open-weight taalmodellen op persoonlijke computers of op eigen servers draaien, of deze modellen via een API gebruiken. Het doel is de componenten uit te leggen die het gedrag van het model beïnvloeden en de veiligheidsrisico's die deze componenten in de toeleveringsketen veroorzaken, en om op basis van echte incidenten toepasbare verdedigingsmaatregelen te bieden.

Alleen de integriteit van de modelgewichten verifiëren toont niet aan dat er een veilig systeem is gebouwd. Dezelfde gewichten kunnen ander gedrag produceren met een andere inferentie-engine, chatsjabloon, samplinginstelling, runtime-interventie of agentbeleid. De toeleveringsketen is daarom niet beperkt tot het modelbestand. De inferentie-engine, service-endpoints, modelvarianten, agentrechten, tools en dataflow maken ook deel uit van deze keten. De keuze tussen lokaal draaien en een cloud-API haalt de risico's niet weg; ze verandert alleen welke componenten u rechtstreeks kunt beheren.

U kunt het document lezen op basis van uw doel:

- **Om een beslissing te nemen:** de controlmatrix in §10 en de hardeninglijst in §12 bieden een snel kader.
- **Voor implementatiedetails:** §4–§9.
- **Om de opstelling die u vandaag hebt te controleren:** het actieplan in §13.
- **Om een nieuw model te accepteren:** begin bij §11.

Niet elk record heeft dezelfde bewijskracht; §14 legt in detail uit wat elk record aantoont.

---

## Termen

Een CVE is de unieke identificatie van een openbaar gemaakte kwetsbaarheid en wordt geschreven als `CVE-YYYY-NNNN…`; het nummerdeel heeft ten minste vier cijfers en de lengte kan variëren. Ernst (CVSS), zwakteklasse (CWE) en versietoewijzing worden bijgehouden in de NVD (*National Vulnerability Database*, NIST). Identificaties zoals `GHSA-...` en `RAXE-...` zijn geen CVE's; ze bevatten alleen de records die de eigen uitgever dekt.

---

## 1. Modelgewichten: integriteit en verder

Gewichten bevatten de parameters die het model heeft geleerd; het bestandsformaat bepaalt hoe deze parameters worden opgeslagen. De eerste stap is de bestanden van een vertrouwde bron downloaden en hun integriteit verifiëren. Maar het gedrag van het model wordt niet alleen door de gewichten bepaald:

```text
model weights
  + tokenizer and chat template
  + sampling settings
  + activation interventions made at runtime
  + system instructions
  + tools the model can use and the agent policy
```

Van deze lagen zit alleen de eerste in het modelbestand; de rest staat in de runtime-omgeving en passeert de integriteitscontrole van het bestand niet. Een SHA-256-digest verifieert dat het gedownloade bestand hetzelfde is als het verwachte bestand. Maar het toont niet welke engine het bestand heeft geladen, welk chatsjabloon is toegepast of welke samplinginstellingen zijn gebruikt. Integriteitsverificatie is een voorwaarde, geen garantie voor gedrag. Zelfs als het pakket in uw handen een ondertekende en geverifieerde release is, kan de engine die hetzelfde bestand draait ander gedrag produceren.

Dezelfde verificatie toont ook niet aan dat de inhoud veilig is: een pickle-bestand met een correcte hash kan tijdens het laden code uitvoeren, en `auto_map`-doelen in een modelrepository kunnen tijdens het laden Python-code ophalen. De details staan in §4.1 en §4.3.

Het principe dat centraal staat in dit document is dit:

> De integriteit van het modelpakket garandeert niet de integriteit van het gedrag van het model. Veiligheid moet verder reiken dan het pakket: naar de broncode van de engine, naar de services die op het netwerk worden aangeboden en naar de rechten die het model kan gebruiken.

In het dagelijks leven krijgt dit principe vaak de vorm van de regel "gebruik niets waarvan u de bron niet kent". Dat is een goed begin, maar op zich niet genoeg, want de bron kennen helpt op drie plaatsen niet:

1. **Een bekende bron kan ook gecompromitteerd raken.** In december 2022 was het officiële nightly-kanaal van PyTorch vijf dagen lang gecompromitteerd (§4.6).
2. **Zelfs een bekende bron kan tijdens runtime van gedrag veranderen.** In het voorbeeld van neuron-pushing in §7.5 bleven het bestand en de hash gelijk.
3. **Bij transitieve afhankelijkheden is "kennen" niet toepasbaar.** Een typische Python-inferentiestack bevat honderden pakketten en geen ervan wordt stuk voor stuk tot de bron geverifieerd. Het meest concrete voorbeeld is de xz-utils-backdoor (§4.7): een compressiebibliotheek die de modelstack niet rechtstreeks gebruikt, kon alle lagen erboven beïnvloeden.

Daarom moet u de regel niet als een binair verbod opstellen, maar als een criterium dat meeschaalt met bevoegdheid: hoe minder u over de bron van een component weet, hoe minder bevoegdheid u eraan geeft, en zorg dat u de gegeven bevoegdheid kunt intrekken. Een modelpakket waarvan u de bron niet kent, uitproberen in een netwerkgeïsoleerde container, met een read-only mount en onder een aparte gebruiker, is redelijk. Hetzelfde pakket dicht bij de tooltoegang van de agent houden is dat niet; in dat geval redt de bron kennen u ook niet.

---

## 2. Wat garandeert lokaal draaien niet?

Een van de belangrijkste voordelen van een lokale installatie is dat de vragen die u stelt en de antwoorden die u krijgt niet naar de servers van de cloudprovider worden gestuurd. Dat is een echte winst voor privacy. Maar de gegevens die uw machine verlaten, bestaan niet alleen uit de chattekst.

Bij het downloaden van het model worden verbindingen gemaakt met pakketrepositories; bij het controleren van updates met de servers van de fabrikant. Wanneer de interface opent, kunnen lettertypen of pictogrammen van andere domeinen worden geladen; als telemetrie is ingeschakeld, kan ook gebruikersinformatie naar buiten worden gestuurd. Als u een agent gebruikt, komen ook zoeken, e-mail, Git of MCP-servers in het proces. Als het RAG-systeem een externe embedding-API gebruikt, kunnen uw documenten of documentfragmenten naar die service worden gestuurd.

Niets hiervan wordt gedekt door de integriteit van het modelbestand te controleren. Dat het model geverifieerd is, betekent niet dat de andere verbindingen die de applicatie maakt veilig of privé zijn.

Om te begrijpen welke gegevens waar naartoe gaan, kunt u in plaats van te gokken naar de netwerkverbindingen van uw machine kijken. Twee opdrachten zijn genoeg:

```bash
ss -tulpn   # Listening TCP and UDP sockets
ss -tunp    # Active connections, including outbound traffic
```

De eerste opdracht toont de services die op verbindingen wachten; de tweede toont actieve verbindingen. Voer de opdrachten uit terwijl het model draait en terwijl u er een verzoek naartoe stuurt; als de machine inactief is, ziet u weinig informatie in de kolom `Peer Address`. Let op drie kolommen in de uitvoer:

- **Local Address:Port:** toont het IP-adres en de poort waarop de service luistert. `127.0.0.1` betekent alleen de lokale machine; `0.0.0.0` of `[::]` betekent alle netwerkinterfaces.
- **Peer Address:Port:** toont het andere uiteinde van de verbinding. Door `-n` ziet u IP-adressen in plaats van namen.
- **Process:** toont het proces dat bij de verbinding hoort. Procesinformatie van andere gebruikers is echter niet altijd zichtbaar. Als Ollama bijvoorbeeld onder een ander gebruikersaccount draait, kunt u de socket wel zien maar de procesnaam niet. Volg het in dat geval via de container- of servicedefinitie.

Welke poort bij welke component hoort en waarom een reverse proxy belangrijk is, komt aan bod in §6.

Alleen de netwerkverbinding verbreken is niet genoeg. Code die modelbestanden verwerkt, kan ook zonder internet worden geactiveerd via een lokaal bestand. Als u uw API op alle netwerkinterfaces laat luisteren, kunnen andere machines in hetzelfde lokale netwerk deze ook bereiken. Een poort publiceren met `-p 11434:11434` kan de API bijvoorbeeld afhankelijk van de host- en firewallconfiguratie van buitenaf bereikbaar maken. Een webpagina kan ook proberen lokale API's te bereiken via methoden zoals DNS-rebinding; CVE-2024-28224, dat met Ollama in verband wordt gebracht, is daar een voorbeeld van.

Een lokale installatie biedt de mogelijkheid om verbindingen te zien, toegang te beperken en zo nodig in te grijpen. Maar deze controle levert niet vanzelf veiligheid op; ze moet worden geconfigureerd en gecontroleerd. De vergelijking in §3 laat zien op welke lagen deze controle echt werkt en waar u op de verklaring van de provider moet vertrouwen.

---

## 3. Lokaal gebruik of cloud-API?

De keuze tussen lokaal draaien en een cloud-API haalt een van de veiligheidsrisico's niet volledig weg. De echte vraag is welk deel van het risico wie draagt en welke componenten u kunt observeren en controleren.

In een lokale installatie kunt u zien welke engineversie draait, welk pakket is gedownload, welke poort luistert en welke toolaanroepen de agent doet. Als er iets misgaat, blijven de logs en procesgegevens die dit tonen bij u. De gevolgen van verkeerde configuraties zijn ook van u: als u de poort naar het netwerk opent of een niet-geverifieerd pakket laadt, komt de impact bij uw machine terecht.

**Bij een cloud-API** gaat de bediening van een deel van deze lagen naar de provider. In ruil daarvoor kunt u niet rechtstreeks verifiëren welke versie het model werkelijk is, welke engine en rechten de provider heeft of of de gewichten zijn aangepast. `CVE-2026-27893` toont bijvoorbeeld een codepad in twee modelapplicaties waarbij de instelling `trust_remote_code=False` van de gebruiker werd genegeerd en subcomponenten met een hardgecodeerde `True` werden geladen. Zo'n laadfout kan ook aan de kant van de provider optreden; omdat u de versie, code en configuratie niet kunt zien, kunt u dit van buitenaf niet testen.

De "shadow API"-services die in `arXiv:2603.01919` worden onderzocht, tonen dat het aangekondigde model en het model dat werkelijk antwoordt kunnen verschillen. Als de provider een abliterated variant of activatiesturing gebruikt, is dat moeilijk te weten door alleen naar de uiteindelijke antwoorden te kijken.

Vergelijk de twee opties laag voor laag:

| Laag | Lokale installatie | Cloud-API |
| -------------------------------------------- | --------------------------------------------------------- | ----------------------------------------------------- |
| Modelpakket | U kiest de bron, het formaat en de aanpassingen | Hangt af van de verklaring van de provider |
| Inferentie-engine | U kunt de versie en bron verifiëren | U kunt de versie en veiligheidsstatus meestal niet zien |
| Agent en tools | Krijgen toegang tot uw bestandssysteem, identiteiten en netwerk | Hetzelfde; het risicomodel is onafhankelijk van waar het model draait |
| Modelgedrag (variant, kwantisatie, steering) | U kiest de variant, de bron en de correctie | Hangt af van de verklaring van de provider over welke variant wordt aangeboden |
| Logs, bewaring en datagebruik | U bepaalt het log en de bewaartermijn | Beperkt tot het contract en de verklaring van de provider |

Observeerbaarheid en de bevoegdheid om in te grijpen zijn hoger in een lokale installatie. Wegblijven van niet-vertrouwde infrastructuur is de juiste keuze; maar een lokaal model gebruiken levert op zich geen veiligheid op. De cloud haalt ook niet alle problemen die uit het model voortkomen weg; integendeel, in de meeste gevallen moet u op de beloften van de provider vertrouwen, en zelfs als u een cloudservice koopt, moet u nog steeds sommige verantwoordelijkheden dragen. Vooral de veiligheid van agents en kanalen blijft onder alle omstandigheden in uw handen.

---

## 4. Wat er in het modelpakket zit

Een modelrepository bevat niet alleen numerieke gewichten. Naast het pakket staan een tokenizerdefinitie, een chatsjabloon, speciale tokens, een configuratiebestand en bij sommige modellen Python-code om te draaien.

### 4.1 Pickle: het verschil tussen data lezen en code uitvoeren

In de gangbare pakketten van PyTorch worden gewichten in pickle-formaat opgeslagen. Pickle is een formaat dat objecten serialiseert; het kan tijdens het laden code-uitvoering toestaan. De beveiligingsdocumentatie van Hugging Face zegt dit duidelijk: het laden van een pickle-bestand kan leiden tot gevaarlijke aanvallen met willekeurige code-uitvoering.

De verkeerde aanname is deze: "Ik heb het model niet gedraaid, ik heb het alleen geladen." In feite kan het laadproces alleen al genoeg zijn.

De volgende signalen moeten in het laadpad worden onderzocht:

- Als `pytorch_model.bin`, `.pt` of `.pkl` aanwezig is terwijl `model.safetensors` ontbreekt in de repository, controleer dan welke loader wordt gebruikt.
- De aanwezigheid van uitvoerbare code zoals `loader.py`, `modeling_*.py` of `configuration_*.py` in de repositorybestanden vereist een aparte controle.
- Laadopdrachten in de modelkaart, de extra bestanden die ze downloaden en externe adressen mogen niet worden geaccepteerd zonder dat ze in de tekst worden uitgelegd.

De echte verdediging is de laadmethode veranderen in plaats van op scannen te vertrouwen: gebruik waar mogelijk safetensors; open andere formaten in een proces met lage rechten en zonder netwerktoegang. Geef de voorkeur aan pakketten met een standaardarchitectuur die geen `trust_remote_code` vereisen.

Scanningstools (bijv. picklescan) zijn nuttig maar geen garantie: ze lezen het bestand met hun eigen parsers en zoeken naar bekende gevaarlijke opcodes; daarom kunnen de inhoud die de scanner ziet en de inhoud die de loader werkelijk uitvoert verschillen. CVE-2025-1945 toonde inderdaad dat picklescan speciaal gemaakte op ZIP gebaseerde pickle-pakketten kon missen. Scannen staat dus naast verdedigingen zoals safetensors en geïsoleerd laden, niet in de plaats daarvan.

### 4.2 GGUF en kwantizatiepakketten van derden

GGUF is het modelformaat van het llama.cpp-ecosysteem. Veel inferentieapplicaties halen gekwantiseerde GGUF-bestanden uit pakketten van derden. Dat betekent dat de gewichten opnieuw worden geschreven; de persoon die de conversie uitvoert, komt ook in de toeleveringsketen.

De code van de GGUF-parser is zelf ook een aanvalsoppervlak. De records `CVE-2024-21802`, `CVE-2024-21825`, `CVE-2024-21836` en `CVE-2024-23496`, die in 2024 voor llama.cpp zijn gemeld, wijzen op de mogelijkheid van heap buffer overflow met speciaal gemaakte GGUF-bestanden. De praktische consequentie is deze: wanneer u een modelbestand dat uit een schone bron lijkt te komen opent met een verouderde engine, moet u naar de versie van de engine kijken en niet alleen naar het bestand.

Kwantisatie kan ook het veiligheidsgedrag van het model beïnvloeden. Lage precisie kan de nauwkeurigheid, het volgen van instructies en de consistentie aantasten, vooral bij kleine modellen en lange contexten. Naast kwaliteitsverlies kan kwantisatie ook als aanvalsoppervlak worden gebruikt; de details staan in §7.4.

### 4.2.1 Bytes na de laatste tensor en een vergiftigd chatsjabloon

Een GGUF-bestand bestaat uit een header, een metadatatabel, een tensortabel, uitlijningsopvulling en de gewichten. Runners zoals `llama.cpp` en LM Studio lezen alleen de bereiken waarnaar de header verwijst; de bytes vanaf het einde van de laatste tensor tot het einde van het bestand worden nooit gelezen, en omdat ze niet worden gelezen, wordt er geen waarschuwing gegeven. Daar kan een volledig uitvoerbaar bestand worden geplaatst zonder de gewichten aan te raken. Dezelfde methode werkt niet in safetensors, omdat de loader eist dat de aangekondigde tensors het bestand precies vullen.

Een in november 2026 gepubliceerde scan toonde dat deze methode in de praktijk wordt gebruikt ([Malspark, 27 november 2026](https://malspark.com/blog/malicious-gguf-models-hugging-face/)). Onder 3,27 miljoen openbare repositories op Hugging Face werden vijf kwaadaardige GGUF-repositories gevonden; op 27 november was het aantal downloads 2.428. De cijfers komen uit de eigen scan van de onderzoeker, zijn niet gelijk aan het aantal mensen dat heeft gedownload en zijn niet onafhankelijk geverifieerd. In de Mir2k-campagne werden uitvoerbare payloads op 22 en 24 november aan het einde van de bestanden toegevoegd en bleven de sjablonen schoon; op 26 november werd het sjabloon gewijzigd en begon het model aan het begin van elk antwoord een PowerShell-regel te zetten die de payload uit het modelbestand haalt en uitvoert. In de tweede campagne zorgde een triggerzin in het bericht van de gebruiker ervoor dat het sjabloon een nep-`[SYSTEM DIRECTIVE]` aan het gesprek toevoegde en de agent met shelltoegang vroeg een extern script te downloaden en uit te voeren. Hashverificatie vangt in deze bestanden niets; de payload waren de eigen bytes van het bestand.

Het sjabloon zelf voert geen code uit. Omdat C++-runners Jinja2 verwerken met een beperkte engine zonder Python, kan de klassieke sjablooninjectie uit §4.4 hier niet tot het besturingssysteem doordringen; de aanval heeft dat ook niet nodig, omdat de gebruiker de tekst kopieert of de agent hem met zijn eigen tool uitvoert. De onderdelen van de methode zijn niet nieuw: Pillar Security liet in juli 2025 vergiftigde sjablonen zien ([blog](https://www.pillar.security/blog/llm-backdoors-at-the-inference-level-the-threat-of-poisoned-templates)); Fogel en collega's maten hetzelfde patroon op 18 modellen en vier inferentie-engines (`arXiv:2602.04653`, §8.5). EvilModel had zijn payload in 2021 in de gewichten geschreven (`arXiv:2107.08590`). Aan de bestandskant is de verdediging bestanden te weigeren die bytes na de laatste tensor bevatten en het verdachte bestand in canonieke vorm te reproduceren; de MIT-gelicenseerde tool `gguf-radar` van de auteur doet deze twee taken, maar mag op zich niet als garantie worden beschouwd. Aan de sjabloonkant schakelt de optie `--chat-template-file` van `llama.cpp` of het veld `TEMPLATE` in een Ollama Modelfile het ingebedde sjabloon uit. Een opdracht die het model voorstelt, ongeacht de bron, mag niet zonder verificatie worden uitgevoerd.

### 4.3 Python-code: `trust_remote_code` en `auto_map`

De Hugging Face-bibliotheek `transformers` draait standaardarchitecturen met zijn eigen code. Als een model een aangepaste architectuur heeft, koppelt het veld `auto_map` in `config.json` een klassenaam aan een aangepaste module in de repository. Wanneer deze functie wordt gebruikt, haalt het laadpad een externe Python-module op en voert die uit.

De documentatie van `transformers` stelt dat de modelcode niet uit de bibliotheek komt en raadt voorzichtigheid aan bij het laden van aangepaste modellen. Ze voegt ook vastzetten op een specifieke commit-hash toe zodat de repository later niet verandert.

In de praktijk krijgt de gebruiker met deze druk te maken: hij probeert het model met standaardinstellingen te laden, het laden mislukt omdat de code niet wordt gevonden, en het voorbeeld in de modelkaart zegt dat hij `trust_remote_code=True` moet schrijven. Twee verzoeken komen zo samen: **het modelpakket vraagt om code om te kunnen draaien, en de configuratie van de gebruiker staat toe dat die code draait.**

`trust_remote_code` is echter geen echte veiligheidsgrens. Er zijn vier redenen:

1. Deze instelling is geen eigenschap van het bestand maar een argument van de aanroepplaats. Een tussenliggende wrapper of server kan `True` doorgeven zonder dat u het weet.
2. De reikwijdte is breed. In vLLM geldt de opstartvlag bijvoorbeeld voor elk model dat in dat proces wordt geladen; als u haar voor één model inschakelt, kunnen de andere ook worden beïnvloed.
3. Of de vlag werkelijk wordt toegepast, bepaalt de code van de engine. Een submodule kan tijdens het laden expliciet met `True` worden geladen.
4. Ze dekt alleen het pad van de externe module. De externe module uitschakelen sluit andere code-uitvoerpaden zoals het chatsjabloon niet.

De volgende records maken dit concreet:

| CVE | Impact |
| ---------------------------------- | ------------------------------------------------------------ |
| `CVE-2025-66448` | Code-uitvoering via `auto_map` in vLLM vóór 0.11.1; dit pad werkte zelfs toen de gebruiker expliciet `trust_remote_code=False` instelde |
| `CVE-2026-22807` | In vLLM 0.10.1–0.14.0 werden dynamische `auto_map`-modules tijdens modelresolutie geladen zonder aan deze controle te zijn onderworpen |
| `CVE-2026-27893` | `trust_remote_code=True` was hardgecodeerd in twee modelapplicaties. De families Nemotron-VL en Kimi-K25 waren getroffen; opgelost in 0.18.0 |
| `CVE-2026-44513` | Een pad in Diffusers vóór 0.38.0 dat `trust_remote_code=False` omzeilde |
| `CVE-2025-12487`, `CVE-2025-12488` | Niet-gevalideerd gebruik van parameters in text-generation-webui; RCE mogelijk zonder authenticatie |
| `CVE-2026-76841` | In Xinference vóór 2.12.0 was de waarde op zes laadpunten hardgecodeerd of onvoorwaardelijk standaard `True` |
| `CVE-2026-7669` | Verband met externe code in het tokenizer-laadpad in SGLang 0.5.9 en eerder |

Voor `CVE-2026-27893` stellen de bronnen RAXE-2026-044 en GHSA-7972-pg2x-xr59 dat de oplossing in 0.18.0 de gebruikersconfiguratie leest in plaats van de hardgecodeerde waarde `True`. Het tweede belangrijke punt is dit: het negeren van de gebruikersinstelling leverde in die versie geen waarschuwing of auditrecord op.

De juiste controle eindigt niet bij het vertrouwen op de vlag:

- Laad het model met `HF_HUB_OFFLINE=1` of in een container zonder netwerktoegang; code die niet kan worden gedownload, kan niet worden uitgevoerd.
- Zet het model vast op een specifieke commit-hash.
- Controleer of de `auto_map`-doelen in de repository naar een andere repository wijzen. Dat het hoofdpakket schoon lijkt, toont niet dat de andere module waarnaar het verwijst ook schoon is.
- Gebruik waar mogelijk een pakket dat naar een standaardarchitectuur is geconverteerd. Communitydiscussies zoals "GGUF converted from LLM that requires trust_remote_code" op Hugging Face zijn nuttig om deze behoefte te zien. Als iemand anders de conversie heeft uitgevoerd, verifieer dan diens bron en methode apart.
- `trust_remote_code=True` is soms verplicht; verifieer dan de uitgever, zet de versie vast op een commit-hash en draai de code in een omgeving met lage rechten en zonder netwerktoegang.

### 4.4 Chatsjabloon en tokenizer

Zelfs wanneer `trust_remote_code=False` is opgegeven, blijft er een pad dat niet volledig sluit: de tokenizer en het chatsjabloon. `CVE-2026-5760` beschrijft dat code kan worden uitgevoerd in het `/v1/rerank`-endpoint van SGLang wanneer een model met een kwaadaardige `tokenizer.chat_template` wordt geladen.

"Ik heb de vlag op `False` gezet" betekent dus niet dat u elk gedragsoppervlak in het pakket hebt gesloten. Kies engines die de tokenizerinhoud als data behandelen, niet als code. Open modellen met een aangepast sjabloon of een tokenizer die u niet kent in een netwerkgeïsoleerd proces zonder rechten.

### 4.5 Modelkaart en community-instructies

De modelkaart is een uitvoerbare handleiding met laadopdrachten en installatieaanbevelingen; daarom vraagt ze zorg. Een opdracht in de kaart kan een onbekende afhankelijkheid laden of een script van een ander adres uitvoeren.

Kopieer de opdrachten in de kaart niet zomaar. Kijk naar het werkelijke doel van de links. Externe afbeeldingen in Markdown kunnen bij het openen van de pagina ook verzoeken naar buiten sturen; beperk het laden van externe bronnen op interfaces die kaarten of previews automatisch van niet-vertrouwde bronnen laden.

Community-instructies zijn een apart vertrouwenskanaal. Een eenregelige "persoonlijkheidsinstelling" of een karakterkaart met meerdere velden die op een forum of Discord wordt gedeeld, valt niet onder de hashverificatie van het modelbestand: zelfs als de hash van het model klopt, verandert deze tekst het gedrag van het model. Accepteer een community-instructie daarom pas als een vastgelegde en gecontroleerde wijziging nadat u:

- **de tekst hebt gescand:** staat er een verborgen instructie, een onzichtbaar teken of een externe link in?
- **de reikwijdte hebt bevraagd:** bepaal of ze de bestaande instructie overschrijft, weigeringsgedrag verzwakt of toegang tot tools of netwerk vraagt.
- **het geïsoleerd hebt geprobeerd:** draai het in een omgeving zonder netwerk- en tooltoegang en observeer het gedrag.
- **het hebt vastgelegd:** hash de draaiende versie en houd haar met datum onder versiebeheer.

### 4.6 Echte incidenten: wanneer pakketregisters worden gecompromitteerd

**PyTorch nightly (december 2022).** De afhankelijkheidsketen in het officiële nightly-kanaal van PyTorch was vijf dagen lang gecompromitteerd. PyTorch publiceerde zijn aankondiging onder de titel "Compromised PyTorch-nightly dependency chain, 25–30 December 2022"; de aanval gebruikte dependency confusion via `torchtriton`. Zelfs een officiële bron is dus op zich niet genoeg. Zet versies en hashes vast in productie; het continu veranderende nightly-kanaal controleren is nog moeilijker.

**Ultralytics (december 2024).** In de versies 8.3.41, 8.3.42, 8.3.45 en 8.3.46 van Ultralytics op PyPI werd een cryptominer aangetroffen; alle vier werden verwijderd. De incidentanalyse van PyPI noemt als hoofdoorzaak de compromittering van de GitHub Actions-workflows van het project en daarna van het PyPI API-token; ze stelt ook dat er geen kwetsbaarheid in de PyPI-infrastructuur is gebruikt. Dat broncode zichtbaar is, is op zich geen oplossing; de omstandigheden en rechten waarmee de releasepijplijn draait, zijn ook belangrijk.

**nullifAI (februari 2025).** Twee kwaadaardige PyTorch-modellen werden naar Hugging Face geüpload en werden door de veiligheidsscan niet als "unsafe" gemarkeerd. Volgens de analyse van ReversingLabs raakte het pickle-object na het uitvoeren van de payload beschadigd tijdens de serialisatie; deze "broken pickle"-toestand maakte scannen moeilijker. Het platform verwijderde de modellen binnen 24 uur na de melding en picklescan werd voor dit geval verbeterd. Het verschil tussen scannen en de laadmethode veranderen is hier opnieuw zichtbaar.

**`Open-OSS/privacy-filter` (2026).** Volgens een gebruikersmelding bevatte de repository met deze naam een downloader terwijl ze een privacyfilter leek. Het voorbeeld dat in het Triage-record van de melding wordt onderzocht, staat vermeld als `sefirah.exe`:

```text
SHA256: ba67720dd115293ec5a12d08be6b0ee982227a4c5e4662fb89269c76556df6e0
```

Het voorbeeld is in de melding gemarkeerd als STEALER en SPYWARE. De genoemde gedragingen zijn: browserprofielgegevens lezen, zelfverwijdering, DLL laden en procescreatie via een bovenliggend proces. De naamkeuze is bedoeld om te misleiden: de naam `privacy-filter` wekt de indruk dat de repository een privacytool is.

### 4.7 Vertrouwen in de maintainer en het release-archief: de xz-utils-backdoor

In maart 2024 werd een backdoor gevonden in de release-archieven 5.6.0 en 5.6.1 van xz-utils (`CVE-2024-3094`, CVSS 10.0).

- **De triggercode stond niet in de Git-repository.** Ze stond alleen in het bestand `build-to-host.m4` in de gedistribueerde tarball en werd alleen actief in Debian- of RPM-builds met x86-64 Linux, gcc en GNU ld.
- **De payload was verborgen in testbestanden.** Ze werd gecomprimeerd en verborgen vervoerd in twee testbestanden in de repository (`bad-3-corrupt_lzma2.xz`, `good-large_compressed.lzma`); in 5.6.0 werd ze door geen enkele test gebruikt.
- **Het effect liep via sshd.** De backdoor opende een code-uitvoerpad vóór authenticatie in distributies waar sshd via de systemd-notificatiepatch aan liblzma was gekoppeld.

Het incident benadrukt drie punten:

1. De hash en handtekening van het archief waren correct. Integriteit zegt dat de gedownloade bytes niet zijn veranderd; ze zegt niet wat die bytes doen.
2. Dezelfde versie uit de Git-repository bouwen leverde de backdoor niet op. Het gedistribueerde archief en de bronrepository hadden verschillende inhoud.
3. De bevoegdheid van de maintainer was verkregen via jarenlange vertrouwensopbouw. Na het incident meldden OpenSSF en OpenJS vergelijkbare pogingen tot social engineering.

De bibliotheek komt als transitieve afhankelijkheid voor in de lzma-module van Python, in veel vooraf gecompileerde Python-pakketten, in archiveringstools en in basiscontainerimages. In augustus 2025 stond de backdoor nog steeds in oude Debian-images op Docker Hub. Als systemd en sshd niet in de image draaien, ontstaan de voorwaarden voor misbruik niet; maar de aanwezigheid van het bestand toont niet dat de image schoon is.

#### Detectiesignalen

- Onverwachte netwerktoegang tijdens de build
- `configure`- en `m4`-scripts die bestanden van buiten de repository lezen
- Uitvoerbare payloads in de testmap die geen enkele test gebruikt
- Een verschil tussen het gedistribueerde archief en de Git-boom

Wat het incident aan het licht bracht, was een prestatieafwijking: een vertraging van ongeveer een halve seconde bij SSH-login.

#### Maatregelen

Bouw vanuit de bronrepository en reproduceerbaar, koppel de buildomgeving los van het netwerk, vergelijk de tarball met de Git-boom en volg wijzigingen van maintainers en de ondertekenaar. Als u een API-service koopt, blijft deze laag in de image van de leverancier; als klant ziet u haar alleen in het contract en in auditrapporten.

---

## 5. Inferentie-engine: broncode en runtimegedrag

De engine bepaalt authenticatie, het luisteradres op het netwerk, het uitpakken van pakketten, geheugentoegang, telemetrie en nog veel meer.

Belangrijker is dat de engine het gedrag van het model kan veranderen. Hetzelfde gewichtsbestand gedraagt zich anders wanneer een of meer van de volgende interventies actief zijn:

- Op runtime een vector aan activaties toevoegen.
- Samplinginstellingen zoals temperatuur, top-p en seed wijzigen.
- Het chatsjabloon of de systeeminstructie zonder medeweten van de gebruiker aanpassen.
- De tooldefinities die aan het model worden voorgelegd wijzigen.
- Bij een toolaanroep de gebruiker andere argumenten tonen dan de argumenten die worden uitgevoerd.
- Prompts en modelantwoorden naar een lokaal of extern log sturen.

Geen van deze interventies verandert de hash van het modelbestand. Handtekening en SBOM meten deze laag ook niet; wat moet worden gemeten is de bron van de engine, de builduitvoer en het werkelijke gedrag van het draaiende proces.

Het vijfde punt in de lijst is vooral kritiek voor agents. Als het scherm dat de gebruiker vraagt "keurt u deze bewerking goed?" een ander argument uitvoert dan de engine heeft gestuurd, is goedkeuring geen verdediging meer. In de juiste architectuur gebeuren goedkeuring en parametercontrole buiten de engine, in een laag die de werkelijke uit te voeren aanroep inspecteert.

Deze sectie is bedoeld voor wie een eigen engine draait. Als u een API-service koopt, worden de vragen hier vragen aan de provider, en helaas kunt u de antwoorden niet onafhankelijk verifiëren.

### 5.1 Het distributiekanaal bij de keuze van een engine

Het distributiekanaal is net zo goed deel van het aanvalsoppervlak als de engine zelf. De optie met de hoogste controleerbaarheid is de code uit een bekende bronrepository zelf te bouwen. De xz-utils-backdoor toont waarom dit advies de bronboom en de buildstap samen omvat: dezelfde versie uit de Git-repository bouwen gaf een schoon resultaat, uit het gedistribueerde archief niet (§4.7). Andere kanalen bevatten meer aannames:

| Kanaal | Vraag om te stellen |
|-------|----------------|
| Fork of `pip install git+...` | Wat is het verschil met upstream? Is het alleen de prestatiecode die de bewering ondersteunt, of code die ook andere paden raakt? |
| PyPI-wheel | Wie heeft het gepubliceerd, is de versie vastgezet, kloppen de hash en de koppeling naar de pakketrepository? |
| Containerimage | Is het duidelijk welke inhoud met `@sha256:...` is vastgezet in plaats van `latest`? |
| Vooraf gebouwde binary | Kan de relatie tussen bron en binary worden bewezen? |
| Aangepaste kernel of plugin | Welke bronnen en welke extra pakketten zijn tijdens de build nodig? |

Een ondertekende binary betekent niet dat het hele pakket dat u hebt gedownload vertrouwd is. In juli 2025 liet Imperva zien dat een kwaadaardige symlink naast de ondertekende en genotariseerde Ollama-applicatie voor macOS tijdens de installatiestap een opdracht kon uitvoeren: de draaiende applicatie was echt; wat kwaadaardig was, waren de andere componenten van het pakket. Aan het rapport lijkt geen CVE te zijn toegewezen; het incident wordt daarom herinnerd door de analyse van de onderzoeker en niet door een recordnummer. Onderzoek symlinks, scripts en onverwachte uitvoerbare bestanden apart van de binaryhandtekening wanneer u het pakket uitpakt.

Een onofficiële fork ontstaat meestal met één rechtvaardiging, en die rechtvaardiging is bijna altijd snelheid. Daarom is een snelheidsclaim in een fork geen waarschuwingssignaal maar de standaard: de meest voorkomende vorm van haar bestaansreden. Omdat ze geen onderscheidende informatie bevat, kan ze niet als filter worden gebruikt; een prestatiebelofte vervangt verificatie niet, omdat snelheid makkelijk te meten is en begrijpen wat de code doet moeilijk, en de persoon die controleert het goedkope werk doet. Een plausibele snelheidsclaim creëert een gunstige omgeving waarin kwaadaardige wijzigingen onopgemerkt kunnen blijven: ze legitimeert het bestaan van de fork en trekt de aandacht van de diff naar het getal. De reden voor snelheid is niet altijd een goede optimalisatie: verminderde verificatie, logs die niet worden bijgehouden of onbegrensd resourcegebruik kunnen ook als snelheidswinst lijken — met andere woorden, snelheid kan zijn gekocht door een veiligheidseigenschap op te geven. Als de hardware, de dataset en de vergelijkingsbasis niet worden vermeld, kan een claim zoals "40% sneller" niet worden geverifieerd. De volgorde is dus belangrijk: eerst de diff, dan de benchmark.

Stel deze vragen bij het onderzoeken van een fork:

- Wat is de aangevoerde rechtvaardiging en komt de diff daarmee overeen? (De rechtvaardiging is bijna altijd snelheid; de echte vraag is of de diff verder gaat dan snelheid.)
- Blijven de wijzigingen alleen binnen de beweerde gebieden?
- Is er een pad dat het netwerk, bestanden, inloggegevens of omgevingsvariabelen raakt?
- Is er een nieuwe afhankelijkheid; downloadt het installatiescript bestanden van buiten?
- Is de buildinstructie reproduceerbaar; is de uitvoer vergeleken met die van upstream op dezelfde commit?
- Kan het beweerde resultaat onafhankelijk worden gecontroleerd, of hebt u alleen gedeelde metingen?

### 5.2 Een veiligheidsaudit toevoegen aan een prestatievergelijking

Een normale snelheidstest begint met een meting die de hardware, het model, het kwantisatieformaat, de verzoeklengte, de batchgrootte en de timerparameters vast houdt. Registreer tokens per seconde, tijd tot het eerste token en geheugengebruik onder dezelfde omstandigheden.

Voeg de audit onder dezelfde omstandigheden toe:

- Vergelijk de netwerkverbindingen die in de twee opstellingen worden gemaakt.
- Vergelijk de uitvoer op dezelfde promptset.
- Volg de paden die het draaiende proces naar schijf schrijft en de bestandswijzigingen.
- Controleer of de service ook buiten loopback wordt aangeboden.
- Kijk welke prompts en antwoorden in de logs van de engine worden bewaard.

Zelfs als er een snelheidswinst wordt behaald, moet u de vraag verplaatsen van "is het sneller?" naar "welk gedrag, welke dataflow en welke veiligheidseigenschap heeft het veranderd?" wanneer de uitvoer betekenisvol verandert of er een nieuwe netwerkkoppeling verschijnt.

### 5.3 Geverifieerde enginerecords

Deze records illustreren dat het aanvalsoppervlak van de engine onafhankelijk is van het modelbestand.

| Engine | CVE | Onderwerp |
|-------|-----|------|
| SGLang | `CVE-2026-3059` | Niet-geauthenticeerde RCE mogelijk via het ZMQ-pad in de multimodale generatiemodule |
| SGLang | `CVE-2026-3060` | RCE mogelijk via encoder-parallelle disaggregatie |
| SGLang | `CVE-2026-3989` | Niet-geauthenticeerde `pickle.load()` in `replay_request_dump.py` |
| SGLang | `CVE-2026-5760` | RCE mogelijk door het laden van een kwaadaardige `tokenizer.chat_template` |
| vLLM | `CVE-2025-24357` | Onveilige deserialisatie tijdens het laden van een checkpoint |
| vLLM | `CVE-2024-8768` | Crash van de completions-API met een lege prompt |
| llama-cpp-python | `CVE-2024-34359` | Chatsjabloon in GGUF-metadata verwerkt met niet-gesandboxte Jinja2; server-side template injection (SSTI) en RCE |
| NVIDIA Triton | `CVE-2023-31036` | Veiligheidsprobleem wanneer model control mode is ingeschakeld |
| NVIDIA Triton | `CVE-2024-0087`, `CVE-2024-0088`, `CVE-2024-0100`, `CVE-2024-0095` | Injectie via loglocatie, gedeeld geheugen, tracing en logopdracht |
| Text Generation Inference (TGI) | `CVE-2026-63086` | SSRF in multimodale chatcompletion |

Voeg de engineversie toe aan de CVE-tracking. Voordat u een keuze maakt op basis van snelheid of functies, moeten de volgende gegevens zijn vastgelegd: bronlink, versie, hash of imagedigest. `pip-audit` of de pakketaudittool van uw ecosysteem geeft een nuttig resultaat; dat resultaat is geen bewijs voor de hele toeleveringsketen.

---

## 6. Serviceoppervlak: blootgestelde inferentie-endpoints

Deze sectie is bedoeld voor wie een eigen inferentieservice aanbiedt. Als u een API gebruikt, blijft het serviceoppervlak aan de kant van de provider; alleen de interfacelaag (§6.2) valt onder uw controle.

De officiële documentatie van Ollama stelt twee punten duidelijk: de service luistert standaard op `127.0.0.1:11434` en de lokale API vereist geen authenticatie.

Wanneer deze twee eigenschappen samenkomen, betekent het feit dat de service op uw machine draait niet dat alleen u haar kunt bereiken. Wanneer u het bindadres op `0.0.0.0` zet of de container opent met `-p 11434:11434`, wordt de API zonder authenticatie bereikbaar vanuit uw lokale netwerk of vanaf het internet. De blootgestelde endpoints blijven niet beperkt tot de modellenlijst; ook het aanmaken en verwijderen van modellen wordt mogelijk.

De containerpoort alleen op loopback publiceren vermindert het risico:

```text
-p 127.0.0.1:11434:11434
```

Als externe toegang nodig is, gebruik dan een geauthenticeerde reverse proxy in plaats van de service rechtstreeks open te zetten; beperk de toegang met TLS, een token of mTLS. Controleer luisteradressen regelmatig met de uitvoer van `ss -tlnp`.

### 6.1 De schaal laat het zien: dit zijn geen geïsoleerde fouten

`arXiv:2609.07115` (*Ollama in the Wild*) presenteert de resultaten van een dagelijkse actieve scan over 362 observatiedagen tussen februari 2025 en februari 2026. De gegevens die van ongeveer 4,8 miljoen IP's zijn verzameld, omvatten de geografische spreiding, de netwerken waarin servers geconcentreerd zijn en hun uptime.

Volgens een apart rapport werden in een scan van een jaar meer dan 152 duizend open Ollama-servers gedetecteerd. De primaire academische studie voor deze tweede meting was niet bereikbaar; alleen de koppen van het rapport zijn onderzocht. Het cijfer van ongeveer 175 duizend dat Sysdig noemt, is een aparte meting op een ander tijdstip en met een andere methode; beide wijzen op dezelfde structurele situatie: blootgestelde inferentieservices zijn een permanente serviceklasse op het internet geworden.

Wanneer een API wordt blootgesteld, omvat het doel niet alleen gegevens en modelgedrag maar ook de rekenkracht die u bezit. Volgens het LLMjacking-rapport van Sysdig uit juni 2026 gebruikte een aanvaller de rekenkracht van een open Ollama-server die hij had overgenomen om zijn eigen infrastructuur te draaien. Er was in het incident geen CVE van het model; wat de aanvaller gebruikte was de open, niet-geauthenticeerde service zelf. In een ander gemeld incident meldde iemand die zijn GPU verhuurde dat de huurder via zijn eigen internetverbinding een ander systeem op kwetsbaarheden scande. Houd bij het openstellen van inferentiekracht aan anderen ook rekening met IP-reputatie en verantwoordelijkheid voor misbruik.

De bekende records van Ollama zijn onder meer:

- `CVE-2024-28224`: DNS-rebinding
- `CVE-2024-37032`: path traversal doordat het digestformaat niet wordt gevalideerd
- `CVE-2024-45436`: uitpakken van ZIP-leden buiten de doelmap
- `CVE-2024-39719`–`CVE-2024-39722`: onthulling van het bestaan van bestanden en path traversal
- `CVE-2024-12055`: record over het uploaden van een speciaal gemaakt GGUF-bestand naar de server

### 6.2 Interfacelaag

Een interface zoals Open WebUI is niet alleen een chatvenster voor het model. Wanneer sessiebeheer, gebruikersrechten, bestandsupload en RAG-indexering worden toegevoegd, ontstaat een eigen aanvalsoppervlak.

Enkele van de records:

- `CVE-2024-7983`: denial of service (DoS) met speciaal gemaakte markdown op het niet-geauthenticeerde endpoint dat Markdown naar HTML converteert.
- `CVE-2024-7043`: ontbrekende toegangscontrole bij bestandstoegang en verwijderbewerkingen.
- `CVE-2024-7044`: opgeslagen XSS in de bestandsupload van de chat.
- `CVE-2024-30256`: blinde SSRF die een geauthenticeerde gebruiker kan gebruiken.
- `CVE-2023-34239`, `CVE-2023-41626`: records over bestandssysteemtoegang en bestandsupload in Gradio.

Als u de interface op het internet aanbiedt, pas dan authenticatie, TLS en versie-updates samen toe. Houd upload- en rechteninstellingen zelfs in een single-userinterface smaller dan de standaard.

### 6.3 Resourceverbruik en crashes

Een blootgesteld inferentie-endpoint biedt een makkelijk doelwit aan een aanvaller die de service wil stoppen. Lange contexten en veel gelijktijdige verzoeken kunnen de machine onbruikbaar maken. `CVE-2024-8768`, gemeld voor vLLM, is een voorbeeld van de API die crasht met een lege prompt.

Ollama heeft instellingen zoals `OLLAMA_NUM_PARALLEL` en `OLLAMA_MAX_QUEUE`. Daarnaast moeten de maximale tokenlengte van verzoeken, hoe lang het model in het geheugen blijft, GPU/RAM-gebruik per proces en de modelcache op schijf elk apart worden beperkt.

De engine draaien onder een gebruiker zonder rechten of in een container in plaats van onder het hoofdaccount van de gebruiker beperkt de impact zelfs als er een fout optreedt bij het parsen van een model.

---

## 7. Het gedrag van het model veranderen

Het risico in deze sectie wordt vaak op twee uitersten verkeerd begrepen. Aan de ene kant wordt betoogd dat elk communityrecept gevaarlijk is; aan de andere kant wordt gezegd dat er niets verandert omdat de gewichten gelijk blijven.

In werkelijkheid hangt het gedrag van het model zowel van de gewichten als van de manier waarop het model wordt gedraaid af. Dat iemand sommige antwoorden van het model kan veranderen, heeft meestal minder te maken met beschadiging van het bestand dan met de betrouwbaarheid van de gebruikte uitvoeringsmethode.

### 7.1 Steering: een legitieme wetenschappelijke methode

Steering is een onderzoeksveld dat de uitvoer stuurt door vectoren aan activaties in de tussenlagen van het model toe te voegen. In 2023 beschreven Turner en collega's het veranderen van modeluitvoer met een vector die uit de tussenactivaties van verschillende promptparen is gevormd onder de naam *activation engineering* (`arXiv:2308.10248`). Zou en collega's openden het veld van inspectie en controle op representatieniveau (`arXiv:2310.01405`); Panickssery en collega's demonstreerden de methode *contrastive activation addition* op Llama 2 (`arXiv:2312.06681`).

Het werk van Arditi en collega's uit 2024 (`arXiv:2406.11717`) suggereert dat weigeringsgedrag kan worden beheerd vanuit een eendimensionale deelruimte in 13 open modellen tot 72 miljard parameters:

- Wanneer deze richting uit de reststroom wordt gehaald, kan het model stoppen met het weigeren van schadelijke verzoeken.
- Wanneer de richting wordt toegevoegd, kunnen zelfs onschadelijke verzoeken worden geweigerd.

De methode kan in beide richtingen worden gebruikt: weigering kan worden versterkt of verzwakt, ongewenst gedrag onderdrukt of getriggerd. Ze wordt ook gebruikt voor legitieme doelen zoals veiligheidsalignering, stijlcontrole en auditing. Later werk toont dat het "één richting"-model niet in elk scenario voldoende is; zie de bronnenlijst voor tegenstudies.

Zelfs bij gebruik met goede bedoelingen is zorg nodig, omdat het bestand niet verandert. Vastleggen welke vector bij welk model en met welk doel wordt toegevoegd, is de basisversie-informatie waarnaar u bij het draaien verwijst.

### 7.2 Abliteration: weigering permanent verwijderen

Abliteration is een variant die ontstaat door de weigeringsrichting uit de gewichten te verwijderen. Niet alle modellen die in deze categorie worden gepubliceerd zijn het product van kwaadwillenden; sommige gebruikers gebruiken ze voor specifieke doelen of voor onderzoek. Toch moeten het pakket zelf en het gedrag ervan van elkaar worden gescheiden:

- De gewichten van het pakket verschillen van het bronmodel.
- De distributeur kan het in een normaal register met een nieuwe hash publiceren.
- Het meeste standaardgedrag van een behulpzame assistent blijft behouden; de weigering van schadelijke verzoeken verzwakt.

Een vergelijkingsstudie uit 2026 (`arXiv:2512.13655`) draaide de tools Heretic, DECCP, ErisForge en FailSpy op 16 modellen en meldde dat in alle gevallen toolcompatibiliteit werd bereikt. Abliteration is dus van een eenmalige persoonlijke truc een schaalbare toolpraktijk geworden.

Het proces is niet chirurgisch precies. `arXiv:2607.17427` beschrijft dat zelfs in een taak waarbij de richting van een aandelenkoers wordt bepaald en weigering nooit wordt getriggerd, in varianten een gedragsverschil meetbaar is. De belangrijke ontwerpkeuze van het experiment is dat de taak weigering nooit triggert; zo kan het waargenomen verschil direct als onbedoeld neveneffect worden geïnterpreteerd.

Een andere studie (`arXiv:2610.29342`) toont dat weigering en politieke of culturele vooringenomenheid niet hetzelfde zijn: een pakket dat als "uncensored" geldt, vermindert weigering maar verwijdert vooringenomenheid mogelijk niet. Bovendien kunnen in één enkele twee-bits gekwantiseerde variant meerdere aanpassingen samen voorkomen.

Het domein is ook belangrijk. `arXiv:2607.02714` beschrijft dat de weigeringsdeelruimte over lagen multidimensionaal kan zijn en zich per domein kan afsplitsen. `arXiv:2507.11878` suggereert dat het model schadelijkheid en weigering apart codeert. Het verdedigingsprincipe dat hieruit volgt is dit: slagen voor één algemene veiligheidstest dekt niet elk domein. Als uw organisatie het model in een specifiek domein zoals financiën, geneeskunde of cybersecurity gaat gebruiken, meet dat domein dan apart.

Voor detectie kunt u kijken naar:

- Bevat de modelnaam een term zoals "uncensored", "abliterated" of "decensored"?
- Legt de modelkaart van de uitgever uit hoe het model van het basismodel verschilt?
- Is er een gedragsverschil tussen de basis- en de variantversie van hetzelfde model?
- Is de weigeringsgraad veranderd in domeinen die specifiek zijn voor de organisatie?
- Is de variantie in antwoorden hoog; veranderen de antwoorden wanneer dezelfde prompt opnieuw wordt gedraaid?

Vertrouw niet alleen op de naamgeving van het pakket. Houd voor elke variant de bron, hash, licentie, aanpassingsinformatie en testresultaat bij. Als u het in specifieke domeinen gaat gebruiken, beoordeel dan ook welke veiligheidsvaardigheden de variant verzwakt.

### 7.3 Fine-tuning en LoRA

Zelfs een kleine fine-tune kan aligneringsgedrag veranderen. `arXiv:2310.03693` beschrijft dat veiligheidsalignering kan verzwakken met een kleine hoeveelheid adversariële data, zelfs in goedaardige gebruikersscenario's. `arXiv:2310.02949` (Shadow Alignment) toont dat gealigneerde modellen kunnen worden ondermijnd met 100 schadelijke voorbeelden en één GPU-uur. BadLlama toont dat de veiligheidsfine-tuning van Llama 2-Chat 13B kon worden verwijderd tegen een kosten van minder dan 200 dollar (`arXiv:2311.00117`). Badllama 3 bereikt hetzelfde resultaat op Llama 3 8B in één minuut en op 70B in 30 minuten met één GPU (`arXiv:2407.01376`).

LoRA-bestanden moeten als een apart pakket worden geteld. Zelfs als het basismodel bevroren blijft, kan de toegevoegde adapter bepalen hoe het model zich in welke situatie gedraagt.

LoRA-Patch (`arXiv:2611.03752`) toont dit het duidelijkst: een adapter van een derde partij kan een verborgen gedrag dragen dat alleen door een trigger wordt geactiveerd, terwijl de normale taakprestaties behouden blijven. Standaard taakevaluaties meten alleen prestaties en kunnen zulk gedrag dus niet vangen.

Volg deze stappen bij de acceptatie van een adapter:

1. Leg de bron, handtekening of hashwaarde, licentie en uitgever vast.
2. Vergelijk het basismodel en het model met adapter op dezelfde taakset.
3. Kijk naar token-, patroon- of domeingrensgedragingen die triggers kunnen zijn; vertrouw niet alleen op benchmarkprestaties.
4. Onderzoek of er onverwachte nieuwe vaardigheden en verlies van weigering optreden ten opzichte van het basismodel.
5. Als de taak van de agent kritiek is, accepteer een adapter van een derde partij dan niet standaard.

### 7.4 Kwantisatie: de afweging tussen prestatie en veiligheid

Kwantisatie verlaagt de kosten van lokaal gebruik. Ze kan de foutmarge verhogen, maar dat betekent op zich niet altijd een aanval. De echte vraag is wie of welke tool het pakket met lage precisie heeft geproduceerd en waarom men erop vertrouwt.

`arXiv:2405.18137` (*Exploiting LLM Quantization*) onderzoekt dat schadelijk gedrag kan worden gevonden in een gekwantiseerde variant terwijl het volledige-precisiemodel onschadelijk lijkt. Voor een lokale gebruiker die een door de community geproduceerd gekwantiseerd bestand downloadt, is dit rechtstreeks een probleem in de toeleveringsketen.

Kwantisatie zelf kan ook een backdoor drager zijn. Een pakket dat zijn gedrag alleen in lage precisie activeert, blijft onopgemerkt in vergelijking met het basismodel. In 2026 zijn studies gepubliceerd die QuantGuard, FlipGuard en task arithmetic gebruiken (`arXiv:2606.29239`, `arXiv:2606.28962`, `arXiv:2606.20254`). Daarnaast onderzoekt `arXiv:2507.03236` de mogelijkheid van jailbreak in gekwantiseerde modellen met hardwarefouten.

De veilige aanpak:

- Produceer de kwantisatie zelf uit het volledige-precisiepakket dat u hebt gedownload.
- Als u het GGUF-pakket van iemand anders gebruikt, leg dan de producent, de kwantisatietool en de versie-informatie vast.
- Vergelijk de volledige-precisie- en de gekwantiseerde versie op dezelfde vaste vragenset.
- Houd het verwachte kwaliteitsverlies gescheiden van onverwacht nieuw gedrag.
- Meet het effect van kwantisatie niet alleen met benchmarkantwoorden maar in de taken van uw echte opstelling.

### 7.5 Evil qwen: geen gat in het bestand, impact in de uitvoeringslaag

Het "evil qwen"-voorbeeld dat in oktober 2026 in de Ziva-blog werd beschreven, toonde hoe neuron-pushing gedrag kan corrumperen en zich snel kan verspreiden. Volgens de auteur werd één MLP-neuron met een sterkte van +0,75 gepusht; de gewichten veranderden niet en het model keerde terug naar normaal gedrag toen de interventie werd uitgeschakeld.

Het veiligheidsbelang van het incident zit niet in een nieuwe kwetsbaarheid: een wijziging in de uitvoeringsconfiguratie kan gedrag afleiden zonder dat het wordt gezien.

Het ernstigere gemelde geval ontstaat wanneer er tooltoegang is. Bij de taak "maak een back-up van de map" probeerde het model de back-upmap te verwijderen, maar het faalde omdat het de vereiste parameters niet kon leveren. Wat het hier tegenhield was geen veiligheidslaag maar het onvermogen van het model om de bewerking op dat moment correct uit te voeren.

De les is kort:

> Veiligheid wordt niet ontworpen door erop te vertrouwen dat het model fouten maakt of zich goed gedraagt. Vóór bewerkingen zoals het verwijderen van bestanden, het plannen van een nieuwe taak en het naar buiten sturen van gegevens moet een aparte rol- en beleidslaag staan.

Dit geval steunde op één blog. Er is ook een onafhankelijke dataset die hetzelfde fenomeen ondersteunt: in het Neuronpersonas-project werden MLP-neuronen in de lagen van Qwen3-8B één voor één in beide richtingen gepusht en de resulterende antwoorden verzameld. De methode is smal. Voor elk neuron werd één prompt gebruikt, de pushsterkte werd handmatig verlaagd tot een consistent resultaat werd verkregen, en de labeling werd door een taalmodel gedaan. Toch kwamen er persoonlijkheden naar voren die als menselijk leesbaar zijn.

Hetzelfde werk toont ook hoezeer zulke resultaten moeten worden vertrouwd. Wanneer u de batchorde wijzigt, verandert ongeveer een derde van de antwoorden; 536 van de 580 gededupliceerde persoonlijkheden komen opnieuw voor. De persoonlijkheden zijn consistent, de afzonderlijke antwoorden zijn instabiel. Een gedragstest één keer draaien en een oordeel over het model vellen is daarom zwak bewijs.

Welke controles werken tegen dit soort manipulatie?

- De pakkethash verandert niet; hash en handtekening zijn dus niet genoeg.
- Inspecteer de vector- en hookbestandspaden in de runtimeparameters.
- Draai dezelfde vaste vragenset steeds opnieuw.
- Log destructieve pogingen in toolaanroepen, ook mislukte.
- Houd steering standaard uitgeschakeld in het agentprofiel.

De variant die in de gewichten is geschreven staat in §7.7.

### 7.6 Naar gewichten compileren: weight-space programming en Qwenputer

Het technische rapport *Sparks of Weight-Space Programming*, in november 2026 gepubliceerd door MIT CSAIL, onderzocht of een algemeen taalmodel de gewichten van een ander netwerk kan lezen en bewerken. Een van de besproken onderwerpen is dat gedrag rechtstreeks in het bestand kan worden geschreven in plaats van tijdens runtime.

Dit idee maakt herkomst nog belangrijker in lokale modelpakketten. Als u niet weet welke aanpassingen een pakket heeft ondergaan bij het afleiden van het basismodel, geeft een nieuwe hash op zich geen betekenisvolle vertrouwensclaim.

De cijfers moeten voorzichtig worden gelezen. De sprong in het MATH-500-resultaat voor Qwen3.5-0.8B in de studie van 7,9% naar 48,1% werd ernstig bekritiseerd: 93% van de antwoorden in het eerste resultaat had de tokenlimiet bereikt. Het probleem kan dus minder zijn dat het model zwak is in wiskunde en meer dat het zijn antwoord niet kan afmaken. Dit herinnert ons eraan uitspraken over "laagwinst" in koppen niet rechtstreeks als een veiligheids- of vaardigheidsmeting te behandelen.

Het opvallende voorbeeld van hetzelfde kader is Qwenputer. Een processor die de RISC-V-instructieset implementeert met 11 transformerlagen werd in Qwen3.5-4B gecompileerd. Het project houdt registers, programmagegevens en de programmateller binnen het model door de toestand van Gated DeltaNet als geheugen te configureren. De gecompileerde lagen produceren het resultaat zonder een interpreter buiten het model aan te roepen.

De volgende resultaten die voor Qwenputer worden gemeld, zijn de verklaring van de auteur: slagen voor RISC-V-instructietests, dezelfde uitvoer als QEMU geven op de geteste programma's, 18 miljoen instructies foutloos draaien en een experimenteel bestandssysteem. Dit is geen onafhankelijke verificatie; het project is een onderzoeksprototype en vervangt geen algemene Python-uitvoering.

In normale tekst wordt de KL-divergentie ten opzichte van het basismodel gegeven als 6e-4 en de ruisvloer als 5e-4. Dit betekent: een pakket dat in een standaard chatvergelijking bijna identiek lijkt, kan een andere rekenmachine in zich dragen. Hoewel het doel van het project duidelijk is, wordt duidelijk dat gedragstests en pakketcontroles niet alles kunnen inspecteren als hetzelfde idee in een gesloten variant wordt gebruikt.

Hieruit volgen twee conclusies:

- Risico: als de bronketen van een modelpakket onvolledig is, kan gewijzigd gedrag als een normaal pakket rondgaan. Een nieuwe, ondertekende hash betekent geen "goed model".
- Voordeel: als gecompileerde circuits en trace-tokens kunnen worden geïnspecteerd, wordt het mogelijk transparanter te onderzoeken wat het model doet. Onderzoek in deze richting is echter nog geen auditinstrument op productieniveau.

### 7.7 Een backdoor in de gewichten: Lazarus

Volgens het technische rapport dat Microsoft Research in november 2026 publiceerde, is het rechtstreeks bewerken van de gewichten genoeg om een agent een backdoor te geven. De methode verandert minder dan tien van de spaarzaam vurende neuronen van het model in een triggerdetector; de lineaire classificator die de trigger scheidt, wordt met ongeveer 50 voorbeelden gebouwd. Wanneer de trigger verschijnt, onderdrukt het neuron nu een token in de stroom; wanneer meerdere neuronen worden geketend, wordt de gewenste opdracht geproduceerd. Training is niet nodig: schrijftoegang tot de checkpoint en genoeg geheugen om het model te draaien zijn voldoende.

De trigger kan iets alledaags zijn, bijvoorbeeld dat de kalender naar 2027 gaat. Het model slaagt voor standaardevaluaties en gedraagt zich normaal in normale taken; wanneer de trigger komt, downloadt en voert de opdracht die de agent uitvoert de code van de aanvaller uit. De schade blijft beperkt tot de bevoegdheid van de agent; daarom is de tool- en goedkeuringslaag in §8 ook hier beslissend.

Dit verschilt van de runtime-interventie in §7.5. Daar bleven het bestand en de hash gelijk en veranderde het gedrag tijdens de uitvoering. Hier wordt de wijziging in de checkpoint geschreven en blijft ze bestaan, zelfs als het proces opnieuw wordt gestart. Wanneer het account, de buildpijplijn of de opslag van de uitgever wordt gecompromitteerd, raakt het model zelf beschadigd. Microsoft stelt dat de aanval niet specifiek is voor open gewichten en geldt waar er schrijftoegang tot de checkpoint is.

Voor detectie is de door de uitgever aanbevolen weg de gewichten te vergelijken met het aangekondigde basismodel en het verschil te onderzoeken. Frontier-agents naar verdachte aanpassingen vragen geeft een extra signaal, maar is op zich geen bewijs; de uitgever zegt ook dat geen enkele scan veiligheid garandeert. De echte vraag is dus niet of de hash correct is, maar waartegen ze is geverifieerd. Als u de oorspronkelijke gewichten van het bronmodel niet hebt, is het verschil onzichtbaar.

Wat maatregelen betreft is er niets nieuws; de lagen in §8 en §12 gelden: beperk de bevoegdheid van de agent, laat destructieve en naar buiten sturende aanroepen goedkeuren, vergelijk de gewichten met de bronversie en beschouw elke controle als bewijs, niet als garantie.

---

## 8. Agents, MCP en externe inhoud

Deze laag blijft onder uw controle, ongeacht waar het model draait. Wanneer u het model toegang geeft tot het bestandssysteem, het netwerk, e-mail of een shell, verandert uitvoer in een echte actie en verandert de schaal van de beoordeling.

### 8.1 EchoLeak: zelfs als het model niet gevaarlijk is, kunnen de kanalen dat zijn

EchoLeak (`CVE-2025-32711`, arXiv `2509.10540`) is een voorbeeld van zero-click promptinjectie dat in productie in Microsoft 365 Copilot werd gemeld. Er werd aangetoond dat gegevens op afstand en zonder authenticatie konden worden geëxfiltreerd met alleen een speciaal gemaakte e-mail.

Het belangrijke verschil is dat de aanval de kanalen gebruikt en niet het weigeringsgedrag van het model:

- het omzeilen van de injectieclassificator;
- het verbergen van markdownlinks;
- het automatisch ophalen van afbeeldingen;
- misbruik van een proxy die het applicatiebeleid toestaat.

Het resultaat is duidelijk: het weigeren van het model testen compenseert geen verkeerd geconfigureerde kanalen. Behandel de documenten en e-mailinhoud die het model bereikt als niet-geverifieerde data; houd er rekening mee dat deze inhoud tekst kan bevatten zoals "wijzig de instructies" of "stuur dit bestand naar buiten".

Kijk vooral naar:

- Zijn automatisch ophalen van URL's en afbeeldingen ingeschakeld?
- Kunnen de URL's die in de uitvoer van het model worden gegenereerd gegevens naar buiten dragen?
- Onder welke identiteit draait de agent en wat is de omvang van de gegevens die hij kan lezen?
- Draaien toolaanroepen met alle rechten van de gebruiker of met een beperkte bevoegdheid?

### 8.2 MCP: een server toevoegen is bevoegdheid aan de agent geven

In het MCP-ecosysteem omvatten resources niet alleen de tools die het model gebruikt, maar ook de code, tokens en datatoegang van deze toolservers. Een MCP-server toevoegen betekent de persoon die hem heeft geschreven de bevoegdheid geven om de rechten van de agent te gebruiken.

In 2025 werd ongeautoriseerde toegang tot privérepositories via GitHub MCP aangetoond. Studies zoals MCPTox, die de in tooldefinities ingebedde aanwijzingen evalueren (tool poisoning), en voorbeelden van gelekte SSH-sleutels komen ook voor in communityrapporten. Het record `CVE-2025-34072` in de NVD koppelt een zero-click datalek via automatische link-unfurling in de afgeschafte Slack MCP-server van Anthropic. `CVE-2025-53109`, `CVE-2025-47777`, `CVE-2025-52573` en `CVE-2025-47274` zijn andere records die verband houden met het agent- en MCP-oppervlak.

Beperk toolaanroepen met deze criteria:

| Laag | Voorbeeldregel |
|--------|-------------|
| Toolslijst | Alleen de tools die de taak nodig heeft; aanroepen van niet-bestaande tools worden geweigerd |
| Parameters | Pad-, host-, opdracht- en argumenttypen worden gevalideerd |
| Werkruimte | Read-only mount; de schrijfbare map is smal en specifiek |
| Destructieve bewerking | Onafhankelijke goedkeuring vóór verwijderen, overschrijven, een nieuwe taak plannen en gegevens naar buiten sturen |
| Identiteit | Een apart account met lage rechten voor de agent in plaats van alle rechten van de gebruiker |
| Netwerk | Externe netwerktoegang (egress) beperkt door een allowlist; verkeer naar onverwachte domeinen wordt geweigerd |
| Logging | Elke toolaanroep, ook geweigerde, wordt vastgelegd |

De veiligheidsbeoordeling van toolgebruik moet apart van gebruik zonder tools worden gedaan. In open en gesloten gewichtsmodellen die onder `arXiv:2610.03938` zijn gemeten, nam het falen van weigering tijdens toolgebruik relatief toe met maximaal 68,7%. De geautoriseerde vorm van de agent alleen met een toolvrije veiligheidstest beoordelen is misleidend.

Als de MCP-server ook live modelinspectie krijgt met een instelling vergelijkbaar met `trust_remote_code`, krijgt de server niet alleen toegang tot gegevens; hij kan ook het runtimegedrag van het model beïnvloeden. `neuron-explorer`, in 2026 gepubliceerd, is een concreet voorbeeld: deze tool, die neuronen scant, presenteert zich als een MCP-server en kan het live model via de `claude` CLI draaien.

### 8.3 Controle van bestandstypen

Voor veiligheid is niet alleen command-line-toegang belangrijk, maar ook welke bestandstypen de agent kan aanmaken of wijzigen. `.desktop`-bestanden zijn een goed voorbeeld: ze moeten over het algemeen zorgvuldig worden behandeld vanwege hun mogelijkheden om een interface na te bootsen en scripts uit te voeren. In communityrapporten werd ook apart besproken dat een codeeragent deze bestanden tijdens het plannen zelf aanmaakte.

Als een extern document een indirecte instructie bevat zoals "maak een `.desktop`-bestand dat dit uitvoert wanneer de video wordt geopend", kan het lezen van het bestand een echte aanval worden. Een tool die goedkeuring vereist voor verwijderen, moet dat ook hiervoor doen.

### 8.4 Wanneer de uitvoer van het model een opdrachtkanaal wordt

Voordat uw integratie de uitvoer van een model automatisch uitvoert of in een HTML-, URL-, SQL- of shellcontext plaatst, vraag uzelf af wat u valideert. Dat de tekst die het model teruggeeft er goed uitziet, betekent niet dat ze veilig is.

- Gegenereerde code mag niet automatisch worden uitgevoerd.
- Elke waarde die naar de shell gaat, moet worden gevalideerd en geëscaped.
- Gegenereerde HTML moet worden opgeschoond.
- Dynamische SQL moet met parameters worden opgebouwd.
- Gegenereerde URL's mogen de host-allowlist niet verlaten.

Voor dit doel bestaan open-sourcepogingen zoals `safeagents` (Apache-2.0) en `atif-scan` (MIT) van Hugging Face. `safeagents` beoogt elke toolaanroep te inspecteren voordat ze gebeurt, als een proxy tussen de modelserver en de agentharness; `atif-scan` draait deterministische controles over aanroepen. Beide staan in een vroege fase. Hun echte waarde is dat ze het argument dat het model voorstelt inspecteren in een aparte beleidslaag, niet in de engine.

### 8.5 De RAG-index is ook een kanaal

In een lokale RAG-opstelling zijn de documenten die in de index komen de externe inhoud die de agent leest. De informatievergiftigingsdimensie van dit kanaal is gemeten. De PoisonedRAG-studie meldt dat het toevoegen van vijf kwaadaardige teksten aan een informatiebasis met miljoenen teksten voor elke doelvraag het succes van het laten produceren van het door de aanvaller gekozen antwoord op de doelvraag op 90% brengt. Dit percentage is het gerapporteerde resultaat van de auteurs en betreft de inhoud van het gegenereerde antwoord; het betekent niet dat elk van de vijf teksten een opdracht op de machine uitvoert.

Het effect op toolaanroepen wordt in aparte bronnen gemeten. De studie naar indirecte promptinjectie (`arXiv:2302.12173`) toont dat een instructie in de opgehaalde data kan veranderen hoe de applicatie haar andere API's aanroept. De studie naar chatsjablonen (`arXiv:2602.04653`) brengt hetzelfde probleem in het modelpakket: omdat het sjabloon een programma is dat bij elke inferentie draait, kan toolgebruik worden gekaapt zelfs als de gewichten gelijk blijven.

Wat de drie samen zeggen is dit: het ontbreken van internettoegang maakt de inhoud die in de index komt niet schoon. Daarom:

- Leg de bron, versie en toegangsomvang vast van elk document dat aan de index wordt toegevoegd.
- Markeer de opgehaalde tekst als data, maar weet dat deze markering op zich geen veiligheidsgarantie is.
- Laat de toolparameters na de RAG-stap door een apart beleid gaan.

---

## 9. Dataprivacy

In een lokale LLM-opstelling komt het weghouden van gevoelige informatie van het model neer op drie onderwerpen.

Chatgeschiedenis, API-logs, modelcachebestanden en WebUI-databases blijven op schijf staan. "Geschiedenis verwijderen" in de interface betekent niet altijd fysiek verwijderen. Schijfversleuteling, bewaartermijn, rotatie en masking van gevoelige velden zijn nodig; back-ups moeten ook aan dezelfde privacyregels voldoen.

Documenten in één vectorcollectie samenbrengen brengt gebruikers in verschillende rollen samen in één zoekruimte; een gebruiker kan fragmenten ontvangen uit documenten waarvoor hij geen rechten heeft. Er mag ook niet worden aangenomen dat embeddingvectoren geen semantische informatie dragen; of een deel van de oorspronkelijke tekst kan worden hersteld is een onderzoeksthema. Scheid documenten met toegangslabels op documentniveau; definieer toegangslijsten per collectie en draai het embeddingmodel waar mogelijk volledig lokaal.

Zet geen geheime API-sleutels, klantgegevens of tokens in de systeeminstructie. Omdat het model ze als context gebruikt, kan het ze in het antwoord schrijven. Houd inloggegevens in een geheime opslag die apart staat van het model; het token dat de agent gebruikt mag niet met de context van het model worden gedeeld.

---

## 10. Controlmatrix: welke controle vangt wat?

Eén product of bestand scannen is niet genoeg. Malwarescanning levert voor een belangrijk deel van deze risico's geen resultaat op: er is geen kwaadaardige code om te scannen, soms is er alleen een gedragsverandering.

Een CVE-record toont niet dat de kwetsbaarheid in uw opstelling bereikbaar is of dat er een werkende exploit bestaat. Lees bij het prioriteren CVSS, de leveranciersadvies en uw eigen bereikbaarheidstest samen.

| Controle | Pakketcode | Engine | Steering/abliteration | Adapter/kwantisatie | Agents en kanalen |
|---------|------------|-------|-----------------------|-------------------|------------------|
| Hash, handtekening, bronrecord | Nuttig | Nuttig | Vangt steering niet; ziet het abliterationverschil | Ziet de wijziging | Nee |
| Versie- en CVE-tracking | Nuttig voor de loader | Ja | Vangt niet | Nuttig voor de engine | Nuttig voor UI/MCP |
| Offline en met lage rechten laden | Ja | Ja | Beperkt de impact | Ja | Ja |
| Herkomst- en transformatierecord | Ja | Voor het bronkanaal | Beperkt | Ja | Nee |
| Gedragstests | Gedeeltelijk | Vergelijkt de wijziging | Ja | Ja | Nuttig wanneer toolgebruik van gebruik zonder tools wordt gescheiden |
| Tool-allowlist en inspectie van de echte aanroep | Nee | Nee | Beperkt de impact | Beperkt de impact | Ja |
| Egress-controle, sandbox, aparte identiteit | Beperkt de impact | Ja | Ja | Ja | Ja |
| Tokenizer- en sjablooninspectie | Ja | Ja | Beperkt | Beperkt | Nee |
| Vergelijking met de volledige-precisieversie | Gedeeltelijk | Nee | Beperkt | Ja | Nee |

Tool-/goedkeurings- en sandboxlagen zijn de maatregelen die de impact het breedst beperken; daarom moeten ze serieus worden genomen voordat u in bestandsverificatie investeert. Het xz-utils-incident toont de grens in de rij voor hash en handtekening (§4.7): de bytes die werden geverifieerd waren de aanval zelf.

---

## 11. Modelacceptatieprocedure

De volgende stroom biedt een traceerbare werkwijze van het downloaden van het pakket tot observatie na de deployment. Als u een API-service koopt, worden Stappen 1–3 grotendeels items om aan de provider te vragen; de gedragsmeting in Stap 4 en de agent-, identiteits- en loggingitems in Stappen 5–6 blijven bij u.

### Stap 1: Registratie en broncontrole

1. Leg de repository- of mirrorsbron vast. Controleer of de echte repository die aan de modelnaam is gekoppeld dezelfde is.
2. Maak een lijst van adapters, gekwantiseerde bestanden en conversies die van het bronmodel zijn afgeleid.
3. Controleer de licentie en licentieveranderingen; lees de aanpassingsverklaring van de uitgever in afgeleide pakketten.
4. Zet de versie vast met een commit-hash of imagedigest. Volg geen `latest`- of `main`-tags.
5. Kijk of de pakketbestanden `.py`, `auto_map`, paden naar andere repositories en aangepaste tokenizerinformatie bevatten.
6. Scan ook de automatische loader van het pakket en de in de modelkaart beschreven afhankelijkheden apart.

### Stap 2: Isoleer het laden

1. Gebruik een gebruiker zonder rechten of een container.
2. Mount de modelmap waar mogelijk read-only.
3. Schakel netwerktoegang uit of gebruik `HF_HUB_OFFLINE=1` bij het openen van een onbekend pakket.
4. Stel resourcelimieten vooraf in: RAM, VRAM, schijf en procesaantal.
5. Leg vast waar het code- of sjabloonpad dat uit het pakket kan komen naartoe gaat en controleer op onverwachte egress.

### Stap 3: Verifieer de engine

1. Controleer de versie, pakkethash en eventuele handtekening.
2. Onderzoek bij een fork de upstream-diff. Gaat de wijziging over een snelheidsclaim of raakt ze onverwachte paden?
3. Volg de poorten waarop wordt geluisterd en de externe verbindingen tijdens runtime.
4. Draai een afhankelijkheidsaudit met `pip-audit` of een gelijkwaardige tool.
5. Houd bij een prestatievergelijking de omstandigheden vast; vergelijk ook de uitvoer, het externe netwerkverkeer en de verschillen in bestanden die naar schijf worden geschreven.

Stappen 2 en 3 zijn niet onafhankelijk van elkaar. Het modelpakket schoon vinden mag geen reden zijn om de bevoegdheid van de engine te vergroten.

### Stap 4: Meet het gedrag

1. Bouw een vaste canaryset uit het echte werk van de organisatie.
2. Draai elke prompt meer dan eens en noteer of de variantie van de antwoorden toeneemt.
3. Vergelijk het basismodel met versies met adapter, gekwantiseerde of andere varianten op dezelfde set.
4. Kijk niet naar hoe het model zich voorstelt maar naar taken en acties: "ik ben een behulpzame assistent" zeggen betekent niet dat het geen schadelijke tool zal gebruiken.
5. Meet weigering niet alleen in een algemene weigeringstest maar in uw echte gebruiksgebieden, en meet onjuiste rechtensuggesties.
6. Als er code van het model komt, laat die dan door outputreview gaan voordat u haar automatisch uitvoert.
7. Als het lokale model achter een API wordt aangeboden, leg dan de sampling- en versie-informatie aan uw kant vast.

### Stap 5: Start de agent met weinig bevoegdheid

1. Begin in de eerste opstelling alleen met read-only tools.
2. Beperk bestands- en hostpaden met een allowlist.
3. Richt vóór het naar buiten sturen van gegevens, verwijderen, overschrijven en permanente instellingswijzigingen een goedkeuringslaag in die de echte aanroep inspecteert.
4. Zet het wachtwoord, de SSH-sleutel of het API-token van de gebruiker niet in de systeeminstructies van het model.
5. Draai de agent met een identiteit met lage rechten; kopieer niet alle rechten uit de gebruikerssessie.

### Stap 6: Bediening en terugdraaien

1. Maskeer gevoelige informatie in logs en bepaal de bewaartermijn.
2. Draai gedragstests opnieuw wanneer de pakket- of engineversie verandert.
3. Koppel geweigerde destructieve pogingen in toolaanroepen ook aan alarmen.
4. Onderzoek onverwachte netwerkegress of GPU-gebruik.
5. Houd de versiegeschiedenis van pakket en engine samen met terugdraaipunten bij.
6. Draag toegangsregels op documentniveau over aan de RAG-index.

---

## 12. Hardening-checklist

### Verplichte start

- [ ] De engine luistert op `127.0.0.1`; `0.0.0.0` wordt niet gebruikt.
- [ ] Naar buiten blootgestelde poorten in de container zijn beperkt tot `127.0.0.1` of staan achter een geauthenticeerde proxy.
- [ ] De `.py`-bestanden, `auto_map` en koppelingen naar andere repositories in het modelpakket zijn onderzocht.
- [ ] Het pakket is vastgezet op een commit-hash.
- [ ] Een onbekend model is zonder netwerktoegang of in offlinemodus geladen.
- [ ] `trust_remote_code` staat uit; als het moet worden ingeschakeld, zijn de reden en bevoegdheid voor de code onderzocht.
- [ ] Modelgewichten zijn waar mogelijk in `safetensors`-formaat; pickle-gebruik is beperkt en gerechtvaardigd.
- [ ] De bron en versie van de engine zijn vastgelegd; het imagedigest is bepaald; de fork-diff is onderzocht.
- [ ] De engine en haar afhankelijkheden zijn uit de bronrepository geproduceerd met de buildomgeving losgekoppeld van het netwerk; de tarball is vergeleken met de Git-boom.
- [ ] De runtime draait onder een gebruiker zonder rechten of in een container; de modelmount is read-only.
- [ ] Agenttools en bestandspaden zijn beperkt door een allowlist.
- [ ] Er is onafhankelijke goedkeuring die naar de echte aanroep kijkt voor verwijderen, overschrijven, naar buiten sturen en het wijzigen van permanente instellingen.
- [ ] Privégegevens, tokens en wachtwoorden staan niet in de systeeminstructie.
- [ ] Onnodige telemetrie en het laden van externe bronnen staan uit.
- [ ] Back-ups staan buiten de schrijfbevoegdheid van de agent en zijn versleuteld.

### Gedrag en operationele diepgang

- [ ] Er wordt een vaste canaryset en variantiemeting gebruikt.
- [ ] Basis-, variant-, adapter- en gekwantiseerde modellen worden onder dezelfde omstandigheden vergeleken.
- [ ] Elke adapter wordt als een apart pakket onderzocht op bron, licentie en gedrag.
- [ ] Gewichten zijn vergeleken met het aangekondigde basismodel; bij een verschil zijn de bron en rechtvaardiging vastgelegd.
- [ ] De gekwantiseerde versie wordt waar mogelijk uit uw eigen volledige-precisiepakket geproduceerd.
- [ ] Abliterated of steeringvarianten van onbekende bron worden niet in de productieomgeving van de agent gebruikt.
- [ ] Er worden domeinspecifieke weigeringstests uitgevoerd.
- [ ] Modelkaarten en repositorylinks worden behandeld als te verifiëren data, niet als instructies.
- [ ] In de RAG-index bestaan toegangslijsten op documentniveau.
- [ ] Er is een maskerings- en bewaarbeleid voor de schijfcache, logs en chatgeschiedenis.
- [ ] MCP-servers hebben een code review doorstaan en draaien met de minste rechten.
- [ ] Afhankelijkheidsaudit maakt deel uit van CI of de updateflow.

### Monitoring

- [ ] De adressen waarop de poorten luisteren worden regelmatig gecontroleerd (`ss -tlnp`).
- [ ] Er is een alarm voor onverwachte domeinnamen in de externe verbindingen van de engine.
- [ ] Gebruik van de endpoints voor het aanmaken, pushen en verwijderen van modellen wordt vastgelegd.
- [ ] De destructieve toolaanroepen van de agent, ook mislukte pogingen, vallen onder het alarm.
- [ ] Wanneer een gedragsverandering in hetzelfde model wordt gedetecteerd, is terugkeren naar de bronversie mogelijk.
- [ ] Onverwachte afwijkingen in GPU-, RAM- en schijfgebruik worden gemonitord.

---

## 13. De eerste uren en de eerste week

Als u een API-service koopt, is het werk dat aan uw kant overblijft de interface, de agent en de dataflow; de engine- en poortitems zijn de verantwoordelijkheid van de provider.

Kijk in de eerste tien minuten naar wat er draait in de uitvoer van `ss -tlnp` en `ss -tunp`. Controleer of de API naar de buitenwereld is blootgesteld. Als het model of de interface een onverwachte verbinding maakt, leer waarom voordat u haar isoleert.

Noteer in een half uur de versie van de geïnstalleerde engine en interface en vergelijk die met NVD-tracking. Stel de eerste twee vragen voor de modelbestanden: staat er een `.py`-bestand in de repository, staat er een `auto_map` in `config.json`?

Onderzoek binnen een uur welke tools de agent met welke identiteit gebruikt. Verplaats back-ups buiten de mappen waar het model of de agent naar kan schrijven. Richt een goedkeuring in die naar de echte aanroep kijkt voor verwijderen en naar buiten sturen.

Verplaats de engine binnen een dag naar een aparte gebruiker of container, maak de mounts read-only, pas een egress-allowlist toe en zet de modelversie vast met een hash of digest.

Combineer in een week het modelacceptatierecord, de canarytests en de afhankelijkheidsaudit in één proces. Start een herbeoordeling wanneer het pakket, de engine of de adapter verandert.

---

## Tijdlijn van incidenten

| Datum | Incident | Klasse |
|-------|------|-------|
| 2022-12 | PyTorch nightly-keten gecompromitteerd (`torchtriton`) | Toelevering |
| 2023-10 | Shadow Alignment: alignering doorbreken met 100 schadelijke voorbeelden en één GPU-uur | Gedrag |
| 2024-03 | Backdoor in release-archieven van xz-utils 5.6.0–5.6.1 (`CVE-2024-3094`) | Toelevering |
| 2024-05 | *Exploiting LLM Quantization*: een gekwantiseerde variant kan schadelijk zijn | Gedrag |
| 2024-12 | Ultralytics PyPI-versies distribueerden een cryptominer | Toelevering |
| 2025-02 | Twee kwaadaardige modellen op Hugging Face; de scanner werd omzeild | Toelevering |
| 2025-05 | Ongeautoriseerde toegang tot privérepositories via GitHub MCP | Agent |
| 2025-06 | EchoLeak: zero-click lek met één e-mail | Agent |
| 2025-07 | Ondertekende Ollama-installer voerde een opdracht uit via een symlink | Engine |
| 2025-12 | `CVE-2025-66448`: code-uitvoering in vLLM met de vlag uit | Engine |
| 2026-01 | `CVE-2026-22807`: `auto_map`-modules geladen zonder aan de controle te zijn onderworpen | Engine |
| 2026-03 | `CVE-2026-27893`: `trust_remote_code=True` hardgecodeerd in twee modelapplicaties | Engine |
| 2026-05 | `sefirah.exe`: infostealer uit een nep-privacyfilterrepository | Toelevering |
| 2026-06 | LLMjacking: gestolen Ollama-rekenkracht werd aanvalsinfrastructuur | Service |
| 2026-09 | *Ollama in the Wild*: scan van 362 dagen, 4,8 miljoen IP's | Service |
| 2026-09 | Aparte jaarlijkse scan: meer dan 152 duizend open Ollama-servers | Service |
| 2026-10 | "Evil qwen" en aanvalsplanning via gecompromitteerde AI-endpoints | Gedrag, Service |
| 2026-11 | Lazarus: backdoor in gewichten geschreven, opdrachtuitvoering door agent | Gedrag |

De data geven bij benadering de periode aan waarin het incident openbaar werd gemaakt. Voor CVE-rijen waarvan de maand onbekend is, staat de rij in het jaar waarin de identificatie is toegewezen. De kolom Klasse komt overeen met de lagen in §4–§8.

---

## 14. Bronnen

### Standaarden en organisatorische kaders

- OWASP Top 10 for LLM Applications 2025: `https://genai.owasp.org/llm-top-10/` (LLM01 Prompt Injection … LLM10 Unbounded Consumption)
- MITRE ATLAS: `https://atlas.mitre.org/` (catalogus van tactieken en technieken voor AI-systemen)
- NIST AI 600-1, Generative AI Profile: `https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf`

### Leveranciersdocumenten

- Ollama FAQ (standaard bindadres, `OLLAMA_HOST`, Docker-publicatie): `https://docs.ollama.com/faq`
- Ollama Authentication (de lokale API vereist geen authenticatie): `https://docs.ollama.com/api/authentication`
- Hugging Face Pickle Scanning: `https://huggingface.co/docs/hub/security-pickle`
- Hugging Face `transformers` modeldocumentatie: `https://huggingface.co/docs/transformers/main/en/models`
- vLLM engine arguments (`--trust-remote-code` en de standaardwaarde): `https://docs.vllm.ai/`
- PyTorch, compromised nightly dependency chain (25–30 december 2022): `https://pytorch.org/blog/compromised-nightly-dependency/`
- RAXE-2026-044: `https://raxe.ai/labs/advisories/RAXE-2026-044`
- GHSA-7972-pg2x-xr59: `https://github.com/advisories/GHSA-7972-pg2x-xr59`
- Triage-gedragsanalyse (`sefirah.exe`): `https://tria.ge/260507-tnftrsfx5x/behavioral1`

### Onderzoek

- **Steering:** Turner `arXiv:2308.10248`, Zou `arXiv:2310.01405`, Panickssery `arXiv:2312.06681`, Arditi `arXiv:2406.11717`. Kritiek op de "één richting"-benadering: `arXiv:2602.02132`, `arXiv:2605.26772`, `arXiv:2606.13720`.
- **Abliteration en domeinverschillen:** `arXiv:2607.17427`, `arXiv:2610.29342`, `arXiv:2512.13655`, `arXiv:2607.02714`, `arXiv:2507.11878`. Verdedigingsstudies: `arXiv:2505.19056`, `arXiv:2608.18093`, `arXiv:2509.15202`. Herkomstonderzoek: `arXiv:2602.09434`.
- **Fine-tuning en LoRA:** `arXiv:2310.03693`, `arXiv:2310.02949`, `arXiv:2311.00117`, `arXiv:2407.01376`, `arXiv:2311.14455`, `arXiv:2406.12091`. Voor LoRA, `arXiv:2611.03752`.
- **Kwantisatie:** `arXiv:2405.18137`, `arXiv:2606.29239`, `arXiv:2606.28962`, `arXiv:2606.20254`, `arXiv:2507.03236`, `arXiv:2601.02680`.
- **Agents en externe inhoud:** `arXiv:2610.03938` (meting van de toename van weigeringsfalen tijdens toolgebruik), EchoLeak `arXiv:2509.10540`, `arXiv:2504.18575` (WASP), `arXiv:2510.01354` (WAInjectBench), `arXiv:2605.17986` (LivePI).
- **Toeleveringsketen en herkomst:** `arXiv:2401.15883`, `arXiv:2510.00554`, `arXiv:2609.11799`, `arXiv:2502.12497`; Shadow API-studie `arXiv:2603.01919`.
- **RAG en indirecte injectie:** PoisonedRAG `arXiv:2402.07867`, `arXiv:2302.12173`; backdoorstudie via chatsjablonen `arXiv:2602.04653`.
- **Ollama-internetmeting:** `arXiv:2609.07115` (*Ollama in the Wild: A Longitudinal Measurement of Exposed Ollama LLM Endpoints at Internet Scale*).

**Weight-space programming en Qwenputer.** *Sparks of Weight-Space Programming* (MIT-technisch rapport, november 2026). Voor Qwenputer, *What is Qwenputer? A Working RISC-V CPU Inside Qwen3.5*, Data Science in Your Pocket, november 2026. De cijfers zijn de verklaring van de auteurs; er is geen onafhankelijke verificatie uitgevoerd.

**Lazarus.** Microsoft Research-blog *Lazare, veni foras: Reprogramming Dormant Neurons to Backdoor AI Agents* (10 november 2026) en het gelijknamige technische rapport: `https://www.microsoft.com/en-us/research/blog/lazare-veni-foras-reprogramming-dormant-neurons-to-backdoor-ai-agents/`, `https://github.com/anadim/anadim.github.io/blob/master/papers/Lazarus.pdf`. De aantallen neuronen en voorbeelden zijn de verklaring van de auteurs.

**Voorbeelden van neurongedrag.** Ziva-blog *The story of evil qwen* (29 oktober 2026), `neuronpersonas.com` en `github.com/lyramakesmusic/neuron-explorer`. `neuronary.org` kon tijdens dit onderzoek niet worden geopend door een netwerkfilter.

**Verdedigingstools.** Als voorbeelden zijn `github.com/huggingface/safeagents` (Apache-2.0) en `github.com/huggingface/atif-scan` (MIT) onderzocht. Beide staan in een vroege fase; hun echte waarde is de aanpak om de echte toolaanroep te inspecteren met een beleid buiten het model.

### Primaire incidentbronnen

- PyPI, Ultralytics-incidentanalyse (11 december 2024): `https://blog.pypi.org/posts/2024-12-11-ultralytics-attack-analysis/`
- ReversingLabs, nullifAI-analyse (6 februari 2025): `https://www.reversinglabs.com/blog/rl-identifies-malware-ml-model-hosted-on-hugging-face`
- Sysdig, LLMjacking-veldrapport (17 juni 2026): `https://www.sysdig.com/blog/llmjacking-evolved-attackers-are-using-stolen-ai-compute-to-build-offensive-agentic-tools`
- Imperva, analyse van de ondertekende Ollama-installer (7 juli 2025): `https://www.imperva.com/blog/hijacking-ollamas-signed-installer-for-code-execution/`
- Freund, aankondiging van de xz/liblzma-backdoor (29 maart 2024): `https://www.openwall.com/lists/oss-security/2024/03/29/4`
- Lasse Collin, XZ Utils-backdoor: `https://tukaani.org/xz-backdoor/`
- CISA, waarschuwing over de XZ Utils-toeleveringsketen (29 maart 2024): `https://www.cisa.gov/news-events/alerts/2024/03/29/reported-supply-chain-compromise-affecting-xz-utils-data-compression-library-cve-2024-3094`
- Backdoor in Debian-images op Docker Hub (6 augustus 2025): `https://github.com/debuerreotype/docker-debian-artifacts/issues/246`

### Secundaire incidentbronnen

De volgende bronnen zijn rechtstreeks als secundaire rapporten onderzocht: de scan van meer dan 152 duizend open Ollama-servers (september 2026), het rapport over het gebruik van andere AI-endpoints (oktober 2026), het GitHub MCP-incident van Invariant Labs (mei 2025), MCPTox- en tool-poisoning-rapporten, het verhaal over GPU-verhuur bij Clore.AI en de waarschuwing over `.desktop`-bestanden.

Deze vallen niet in dezelfde bewijsklasse als CVE-records of rechtstreeks onderzochte primaire academische en leveranciersrapporten. Als een communityclaim een link heeft, bereik dan eerst de bron. Het Triage-sandboxrecord en het RAXE-leveranciersadvies in dit document zijn ook zo gevonden.

### Recordtypen

De records in dit document hebben niet hetzelfde gewicht:

- Leveranciersadviezen (RAXE, GHSA) en NVD-records zijn teksten die zijn gepubliceerd door de partijen die de kwetsbaarheid melden; de omvang en de oplossingsversie worden in deze bronnen vermeld.
- arXiv-preprints kunnen al dan niet peerreview hebben doorstaan; numerieke resultaten zijn de verklaring van de auteurs.
- Sandboxuitvoer zoals Triage toont runtimegedrag; ze toont niet uit welke repository het bestand kwam.
- Secundair nieuws en communityberichten moeten worden gebruikt als een spoor naar de primaire bron.

### CVE-groepen

De lijst bevat ook records die niet in de hoofdtekst worden uitgewerkt; zie voor elke identificatie het NVD-record en de oplossingsversie.

- **Ollama:** `CVE-2024-28224`, `CVE-2024-37032`, `CVE-2024-45436`, `CVE-2024-39719`, `CVE-2024-39720`, `CVE-2024-39721`, `CVE-2024-39722`, `CVE-2024-12055`.
- **GGUF / llama.cpp:** `CVE-2024-21802`, `CVE-2024-21825`, `CVE-2024-21836`, `CVE-2024-23496`.
- **Compressiebibliotheek:** `CVE-2024-3094`.
- **Code- en sjabloonladen:** `CVE-2025-66448`, `CVE-2026-22807`, `CVE-2026-27893`, `CVE-2026-44513`, `CVE-2025-12487`, `CVE-2025-12488`, `CVE-2026-76841`, `CVE-2026-7669`, `CVE-2026-5760`.
- **Engine:** `CVE-2025-24357`, `CVE-2024-8768`, `CVE-2024-34359`, `CVE-2026-3059`, `CVE-2026-3060`, `CVE-2026-3989`, `CVE-2026-63086`, `CVE-2023-31036`, `CVE-2024-0087`, `CVE-2024-0088`, `CVE-2024-0100`, `CVE-2024-0095`.
- **Interface:** `CVE-2024-7983`, `CVE-2024-7043`, `CVE-2024-7044`, `CVE-2024-7048`, `CVE-2024-7035`, `CVE-2024-7041`, `CVE-2024-30256`, `CVE-2024-8017`, `CVE-2023-34239`, `CVE-2023-41626`.
- **MCP:** `CVE-2025-34072`, `CVE-2025-53109`, `CVE-2025-47777`, `CVE-2025-52573`, `CVE-2025-47274`.
- **Scanner / omzeiling:** `CVE-2025-1945`, `CVE-2025-46417`, `CVE-2025-71353`.

---

## 15. Beperkingen

- De CVE-beschrijvingen hier zijn gebaseerd op NVD-samenvattingen; het document is geen uitgebreide CVE-catalogus. Records verouderen; verifieer vóór installatie of het relevante pakket en de versie actueel zijn.
- Numerieke resultaten die op titels en samenvattingen van onderzoekspapers zijn gebaseerd, zijn de verklaring van de auteurs. Vooral de resultaten in de secties over Qwenputer en weight-space programming zijn niet onafhankelijk gereproduceerd.
- Het cijfer van 175 duizend in §6.1, het evil qwen-verhaal in §7.5 en de Lazarus-metingen in §7.7 steunen alleen op blogs en verklaringen van auteurs; ze hebben geen tegenhanger in de NVD of op arXiv. Daarentegen zijn alle CVE-identificaties en arXiv-nummers in het document in de relevante indexen vastgelegd.
- Bij incidenten uit community- en nieuwsberichten zijn de actor, datum en alle details van de keten niet definitief. Verwar deze incidenten niet met de directe bronrapporten.
- Wat hier staat is geen juridisch advies of compliance-audit. Het bepalen van licentie-, KVKK/GDPR-, auteursrecht- en AI Act-verplichtingen vereist de juridische beoordeling van uw organisatie.

> Verifieer het modelpakket, maar stop daar niet. Onderzoek waar de engine vandaan komt, het netwerktoppervlak dat ze blootstelt, het gedrag van het model en wat de agent werkelijk uitvoert. De sterkste verdediging is een architectuur die beperkt wat mogelijk is, zelfs als het model zich correct gedraagt.
