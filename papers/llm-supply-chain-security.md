---
title: "Supply Chain Attacks in LLM Runtime Environments"
parent: White Papers
nav_order: 2
lang: en
page_id: llm-supply-chain-security
date: 2026-11-30
card_tag: "Technical Guide"
description: >-
  How supply chain attacks reach open-weight models, inference engines, chat
  templates, adapters, agents and MCP servers — with real incidents, a control
  matrix, an acceptance procedure and a hardening checklist for local and
  API-based LLM deployments.
permalink: /papers/llm-supply-chain-security/
last_modified_date: 2026-11-30
toc: true
---

{% include company/block.html name="prepared_by" %}

> **Scope:** Running open-weight models on personal computers or on-premises servers, and using them through an API
> **Date:** 30 November 2026
> **Purpose:** To show that supply chain attacks exist in this area too, make the attack surfaces visible through real incidents, and offer actionable defences
> **Limitation:** This document is defensive. It contains no attack step, exploit package or working malicious code.

---

{:.no_toc}
## Table of contents

* TOC
{:toc}

---

## Introduction

This document was prepared for teams that run open-weight language models on personal computers or on-premises servers, or that access these models through an API. Its aim is to explain the components that affect how the model runs and the security risks these components create in the supply chain, and, starting from real incidents, to offer actionable defences.

Verifying the integrity of the model weights alone does not show that a secure system has been built. The same weights can produce different behaviour with a different inference engine, chat template, sampling setting, runtime intervention or agent policy. The supply chain is therefore not limited to the model file. The inference engine, service endpoints, model derivatives, agent permissions, tools and data flow are also parts of this chain. The choice between local execution and a cloud API does not remove the risks; it only changes which components you can directly control.

You can read the document according to your purpose:

- **To make a decision:** the control matrix in §10 and the hardening list in §12 offer a quick framework.
- **For implementation detail:** §4–§9.
- **To audit the setup in front of you today:** the action plan in §13.
- **To accept a new model:** start at §11.

Not every record has the same evidential strength; §14 explains in detail what each record proves.

---

## Terms

A CVE is the unique identifier given to publicly disclosed security vulnerabilities and is written in the form `CVE-YYYY-NNNN…`; the number part has at least four digits and its length can vary. Severity (CVSS), weakness class (CWE) and version mapping are kept in the NVD (*National Vulnerability Database*, NIST). Identifiers such as `GHSA-...` and `RAXE-...` are not CVEs; they contain only the records their own publisher covers.

---

## 1. Model weights: integrity and beyond

Weights contain the parameters the model has learned; the file format determines how these parameters are stored. The first step is to download the files from a trusted source and verify their integrity. But the model's behaviour is not determined by the weights alone:

```text
model weights
  + tokenizer and chat template
  + sampling settings
  + activation interventions made at runtime
  + system instructions
  + tools the model can use and the agent policy
```

Of these layers, only the first is inside the model file; the rest live in the runtime environment and do not pass the file's integrity check. A SHA-256 digest verifies that the downloaded file is the same as the expected file. But it does not show which engine loaded the file, which chat template was applied or which sampling settings were used. Integrity verification is a precondition, not a guarantee of behaviour. Even if the package in your hands is a signed and verified release, the engine that runs the same file can produce different behaviour.

The same verification does not show that the content is safe either: a pickle file with a correct hash can execute code while loading, and `auto_map` targets in a model repository can fetch Python code during loading. The details of these topics are in §4.1 and §4.3.

The principle at the centre of the document is this:

> The integrity of the model package does not guarantee the integrity of the model's behaviour. Security must extend beyond the package: to the engine's source code, to the services exposed on the network and to the permissions the model can use.

In daily life this principle often takes the form of the rule "do not use something whose source you do not know". It is a correct start but not enough on its own, because knowing the source does not help in three places:

1. **A known source can also be compromised.** In December 2022, PyTorch's official nightly channel was compromised for five days (§4.6).
2. **Even a known source can change behaviour at runtime.** In the neuron-pushing example in §7.5, the file and the hash stayed the same.
3. **In transitive dependencies, "knowing" cannot be applied.** A typical Python inference stack contains hundreds of packages, and none of them is verified down to its source one by one. The most concrete example is the xz-utils backdoor (§4.7): a compression library that the model stack does not use directly could affect every layer above it.

For this reason, set the rule not as a binary ban but as a criterion that scales with authority: the less you know about a component's source, the less authority you give it, and stay in a position to revoke the authority you gave. Trying a model package whose source you do not know in a network-isolated container, with a read-only mount and under a separate user, is reasonable. Keeping the same package close to the agent's tool access is not; in that case, knowing the source will not save you either.

---

## 2. What does local execution not guarantee?

One of the most important advantages of a local setup is that the questions you ask and the answers you receive are not sent to the cloud provider's servers. This is a real gain for privacy. But the data leaving your machine is not limited to the chat text.

When you download the model, connections are made to package repositories; when updates are checked, connections are made to the manufacturer's servers. When the interface opens, fonts or icons may be loaded from other domains; if telemetry is enabled, usage information may also be sent out. If you use an agent, search, e-mail, Git or MCP servers also enter the process. If the RAG system uses an external embedding API, your documents or document fragments may be sent to that service.

None of this is covered by checking the integrity of the model file. The fact that the model is verified does not mean the other connections the application makes are secure or private.

To understand which data goes where, instead of guessing, you can look at your machine's network connections. Two commands are enough:

```bash
ss -tulpn   # Listening TCP and UDP sockets
ss -tunp    # Active connections, including outbound traffic
```

The first command shows the services waiting to accept connections; the second shows active connections. Run the commands while the model is running and while you are sending it a request; when the machine is idle you will see very little information in the `Peer Address` column. Pay attention to three columns in the output:

- **Local Address:Port:** shows the IP and port on which the service listens. `127.0.0.1` means only the local machine; `0.0.0.0` or `[::]` means all network interfaces.
- **Peer Address:Port:** shows the other end of the connection. Because of `-n`, you see IP addresses instead of names.
- **Process:** shows the process associated with the connection. However, process information belonging to other users may not always be visible. For example, if Ollama runs under a different user account, you may see the socket but not the process name. In that case, trace it from the container or service definition.

Which port belongs to which component, and why a reverse proxy matters, are covered in §6.

Cutting the network connection alone is not enough. Code that processes model files can be triggered from a local file even without the internet. If you configure your API to listen on all network interfaces, other machines on the same local network can also reach it. For example, publishing a port with `-p 11434:11434` can expose the API to external access, depending on the host and firewall configuration. A web page can also try to reach local APIs through methods such as DNS rebinding; CVE-2024-28224, associated with Ollama, is one example.

A local setup offers the ability to see connections, limit access and intervene when necessary. But this control does not provide security by itself; it must be configured and audited. The comparison in §3 sets out which layers this control actually works at and where you have to trust the provider's statement.

---

## 3. Local use or cloud API?

Choosing between local execution and a cloud API does not entirely remove one of the security risks. The real question is which part of the risk whom assumes, and which components you can observe and audit.

In a local setup, you can see which engine version is running, which package was downloaded, which port is listening and which tool calls the agent makes. When something goes wrong, the logs and process records that show these stay with you. The consequences of misconfigurations are also yours: if you expose the port to the network or load an unverified package, the impact reaches your machine.

**With a cloud API**, operation of some of these layers passes to the provider. In return, you cannot directly verify which version the model really is, which engine and permissions the provider has, or whether the weights have been intervened in. For example, `CVE-2026-27893` shows a code path in two model applications where the user's `trust_remote_code=False` setting was ignored and subcomponents were loaded with a hard-coded `True`. Such a loading error can also occur on the provider's side; because you cannot see the version, code and configuration, you cannot test it from outside.

The "shadow API" services examined in `arXiv:2603.01919` show that the declared model and the model actually answering can differ. If the provider uses an abliterated derivative or activation steering, it is hard to know this by looking only at the final answers.

Compare the two options layer by layer:

| Layer | Local deployment | Cloud API |
| -------------------------------------------- | --------------------------------------------------------- | ----------------------------------------------------- |
| Model package | You choose the source, format and modifications | Depends on the provider's statement |
| Inference engine | You can verify its version and source | You usually cannot see its version or security status |
| Agent and tools | Access your file system, identities and network | The same; the risk model is independent of where the model runs |
| Model behaviour (derivative, quantization, steering) | You choose the derivative, its source and the correction | Depends on the provider's statement about which derivative it serves |
| Logs, retention and data use | You determine the log and retention period | Limited to the contract and the provider's statement |

Observability and the authority to intervene are higher in a local setup. Staying away from untrusted infrastructure is the right choice; but using a local model does not by itself provide security. The cloud does not remove all model-originated problems either; on the contrary, in most cases it requires trusting the provider's promises, and even if you buy a cloud service you still have to assume some responsibilities. In particular, agent and channel security remain in your hands under all conditions.

---

## 4. What comes inside the model package

A model repository does not carry only numerical weights. Alongside the package are a tokenizer definition, a chat template, special tokens, a configuration file and, in some models, Python code to run.

### 4.1 Pickle: the difference between reading data and running code

In PyTorch's common packages, weights are stored in pickle format. Pickle is a format that serializes objects; it can allow code execution while loading. Hugging Face's security document states this clearly: loading a pickle file can lead to dangerous arbitrary code execution attacks.

The wrong assumption is this: "I did not run the model, I only loaded it." In fact, the loading process alone can be enough.

The following signs should be investigated in the loading path:

- If `pytorch_model.bin`, `.pt` or `.pkl` is present while `model.safetensors` is absent in the repository, review which loader will be used.
- The presence of executable code such as `loader.py`, `modeling_*.py` or `configuration_*.py` among the repository files requires a separate check.
- Loading commands in the model card, the additional files they will download and external addresses should not be accepted without being explained in the text.

The real defence is to change the loading method rather than relying on scanning: use safetensors where possible; open other formats in a low-privilege process with network access disabled. Prefer packages with a standard architecture that do not require `trust_remote_code`.

Scanning tools (e.g. picklescan) are useful but not a guarantee: they read the file with their own parsers and look for known dangerous opcodes; therefore the content the scanner sees and the content the loader actually executes can differ. Indeed, CVE-2025-1945 showed that picklescan could miss specially crafted ZIP-based pickle packages. So scanning sits beside defences such as safetensors and isolated loading, not in place of them.

### 4.2 GGUF and third-party quantized packages

GGUF is the model format of the llama.cpp ecosystem. Many inference applications take quantized GGUF files from third-party packages. This means the weights are rewritten; the person who performs the conversion also joins the supply chain.

The GGUF parser's own code is also an attack surface. The records `CVE-2024-21802`, `CVE-2024-21825`, `CVE-2024-21836` and `CVE-2024-23496`, reported for llama.cpp in 2024, point to the possibility of heap buffer overflow with specially crafted GGUF files. The practical consequence is this: when opening a model file that appears to come from a clean source with an outdated engine, you must look at the engine's version as well as the file.

Quantization can also affect the model's security behaviour. Low precision can degrade accuracy, instruction following and consistency, especially in small models and long contexts. Beyond quality loss, quantization can also be used as an attack surface; the details are in §7.4.

### 4.2.1 Bytes after the last tensor and a poisoned chat template

A GGUF file consists of a header, a metadata table, a tensor table, alignment padding and the weights. Runners such as `llama.cpp` and LM Studio read only the ranges the header points to; the bytes remaining from the end of the last tensor to the end of the file are never read, and because they are not read, no warning is produced. A whole executable can be placed there without touching the weights. The same method does not work in safetensors, because the loader requires the declared tensors to fill the file exactly.

A scan published in November 2026 showed that this method is used in the field ([Malspark, 27 November 2026](https://malspark.com/blog/malicious-gguf-models-hugging-face/)). Among 3.27 million public repositories on Hugging Face, five malicious GGUF repositories were found; as of 27 November, the download count was 2,428. The numbers belong to the researcher's own scan, are not equal to the number of people who downloaded and have not been independently verified. In the Mir2k campaign, executable payloads were appended to the end of the files on 22 and 24 November, and the templates were left clean; on 26 November the template was changed and the model began putting a PowerShell line at the start of every response that extracts the payload from the model file and runs it. In the second campaign, a trigger phrase in the user message caused the template to add a fake `[SYSTEM DIRECTIVE]` to the conversation and ask the agent with shell access to download and run a remote script. Hash verification catches nothing in these files; the payload was the file's own bytes.

The template itself does not execute code. Because C++ runners process Jinja2 with a restricted engine without Python, the classic template injection in §4.4 cannot descend to the operating system here; the attack does not need it either, because either the user copies the text or the agent runs it with its own tool. The parts of the method are not new: Pillar Security showed poisoned templates in July 2025 ([blog](https://www.pillar.security/blog/llm-backdoors-at-the-inference-level-the-threat-of-poisoned-templates)); Fogel and colleagues measured the same pattern on 18 models and four inference engines (`arXiv:2602.04653`, §8.5). EvilModel had written its payload into the weights in 2021 (`arXiv:2107.08590`). On the file side, the defence is to reject files that contain bytes after the last tensor and to reproduce the suspicious file in canonical form; the author's MIT-licensed `gguf-radar` tool does these two jobs, but it should not be considered a guarantee on its own. On the template side, the `--chat-template-file` option of `llama.cpp` or the `TEMPLATE` field in an Ollama Modelfile disables the embedded template. A command suggested by the model, whatever its source, should not be run without verification.

### 4.3 Python code: `trust_remote_code` and `auto_map`

The Hugging Face `transformers` library runs standard architectures with its own code. If a model has a custom architecture, the `auto_map` field in `config.json` maps a class name to a custom module in the repository. When this feature is used, the loading path fetches and runs a remote Python module.

The `transformers` documentation states that the model code does not come from the library and recommends caution when loading custom models. It also adds pinning to a specific commit hash so that the repository does not change later.

In practice the user faces this pressure: they try to load the model with standard settings, loading fails because the code is not found, and the example in the model card tells them to write `trust_remote_code=True`. Two requests thus combine: **the model package asks for code in order to run, and the user's configuration allows that code to run.**

However, `trust_remote_code` is not a real security boundary. There are four reasons:

1. This setting is not a property of the file but an argument of the call site. An intermediate wrapper or server can pass `True` without your knowledge.
2. Its scope is broad. For example, in vLLM the startup flag applies to every model loaded in that process; when you enable it for one model, the others can be affected too.
3. Whether the flag is actually enforced is determined by the engine's code. A submodule can be loaded explicitly with `True` while the model is loading.
4. It covers only the remote module path. Disabling the remote module does not close other code-execution paths such as the chat template.

The following records make this concrete:

| CVE | Impact |
| ---------------------------------- | ------------------------------------------------------------ |
| `CVE-2025-66448` | Code execution through `auto_map` in vLLM before 0.11.1; this path was effective even when the user explicitly set `trust_remote_code=False` |
| `CVE-2026-22807` | In vLLM 0.10.1–0.14.0, `auto_map` dynamic modules loaded during model resolution without being subject to this control |
| `CVE-2026-27893` | `trust_remote_code=True` was hard-coded in two model applications. The Nemotron-VL and Kimi-K25 families were affected; fixed in 0.18.0 |
| `CVE-2026-44513` | A path in Diffusers before 0.38.0 that bypassed `trust_remote_code=False` |
| `CVE-2025-12487`, `CVE-2025-12488` | Unvalidated parameter use in text-generation-webui; RCE possible without authentication |
| `CVE-2026-76841` | In Xinference before 2.12.0, the value was hard-coded or unconditionally defaulted to `True` at six loading points |
| `CVE-2026-7669` | Remote-code relation in the tokenizer loading path in SGLang 0.5.9 and earlier |

For `CVE-2026-27893`, the sources RAXE-2026-044 and GHSA-7972-pg2x-xr59 state that the 0.18.0 fix reads the user configuration instead of the hard-coded `True` value. The second important point is this: ignoring the user setting produced no warning or audit record in that version.

The correct control does not end with trusting the flag:

- Load the model with `HF_HUB_OFFLINE=1` or in a container with network access disabled; code that cannot be downloaded cannot run.
- Pin the model to a specific commit hash.
- Check whether the `auto_map` targets in the repository point to another repository. The main package appearing clean does not show that the other module it links to is clean either.
- Where possible, use a package converted to a standard architecture. Community discussions such as "GGUF converted from LLM that requires trust_remote_code" on Hugging Face are useful for seeing this need. If someone else performed the conversion, verify their source and method separately.
- `trust_remote_code=True` is sometimes mandatory; in that case, verify the publisher, pin the version to a commit hash and run the code in a low-privilege environment with network access disabled.

### 4.4 Chat template and tokenizer

Even when `trust_remote_code=False` is given, there is a path that does not close completely: the tokenizer and the chat template. `CVE-2026-5760` describes that code can be executed in SGLang's `/v1/rerank` endpoint when a model containing a malicious `tokenizer.chat_template` is loaded.

So saying "I set the flag to `False`" does not mean you have closed every behaviour surface inside the package. Choose engines that treat the tokenizer content as data rather than code. Open models that contain a custom template or tokenizer you do not recognise in a network-isolated, unprivileged process.

### 4.5 Model card and community instructions

The model card is an executable guide with loading commands and installation recommendations; that is why it needs care. A command in the card can load an unknown dependency or run a script from another address.

Do not copy the commands in the card as they are. Look at the real target of the links. Remote images in Markdown can also send requests outside when the page is opened; on interfaces that automatically load cards or previews from untrusted sources, limit external resource loading.

Community instructions are a separate trust channel. A one-line "personality setting" or a multi-field character card shared on a forum or Discord is not included in the model file's hash verification: even if the model's hash matches, this text changes the model's behaviour. Therefore, before accepting a community instruction as a recorded and reviewed change:

- **Scan the text:** is there a hidden instruction, an invisible character or an external link?
- **Ask about scope:** determine whether it overrides the existing instruction, weakens refusal behaviour or requests tool or network access.
- **Try it in isolation:** run it in an environment with network and tool access disabled and observe the behaviour.
- **Record it:** hash the running version and keep it under version control with its date.

### 4.6 Real incidents: when package registries are compromised

**PyTorch nightly (December 2022).** The dependency chain in PyTorch's official nightly channel was compromised for five days. PyTorch published its announcement under the title "Compromised PyTorch-nightly dependency chain, 25–30 December 2022"; the attack used dependency confusion through `torchtriton`. So even an official source is not enough on its own. Pin versions and hashes in production; auditing the constantly changing nightly channel is even harder.

**Ultralytics (December 2024).** A crypto miner was seen in versions 8.3.41, 8.3.42, 8.3.45 and 8.3.46 of Ultralytics on PyPI; all four were removed. PyPI's incident analysis gives the root cause as the compromise of the project's GitHub Actions workflows and then the PyPI API token; it also states that no vulnerability in PyPI's infrastructure was used. Source code being visible is not a solution on its own; the conditions and permissions under which the release pipeline runs also matter.

**nullifAI (February 2025).** Two malicious PyTorch models were uploaded to Hugging Face and were not marked "unsafe" by the security scan. According to ReversingLabs' analysis, the pickle object was corrupted during serialization after the payload ran; this "broken pickle" condition made scanning harder. The platform removed the models within 24 hours of the report, and picklescan was improved for this case. The difference between scanning and changing the loading method is visible here once again.

**`Open-OSS/privacy-filter` (2026).** According to a user report, the repository with this name contained a downloader while appearing to be a privacy filter. The sample examined in the Triage record given in the report appears as `sefirah.exe`:

```text
SHA256: ba67720dd115293ec5a12d08be6b0ee982227a4c5e4662fb89269c76556df6e0
```

The sample is marked STEALER and SPYWARE in the report. The listed behaviours are: reading browser profile data, self-deletion, DLL loading and process creation through a parent process. The choice of name is intended to deceive: the name `privacy-filter` creates the impression that the repository is a privacy tool.

### 4.7 Maintainer trust and the release archive: the xz-utils backdoor

In March 2024, a backdoor was found in the 5.6.0 and 5.6.1 release archives of xz-utils (`CVE-2024-3094`, CVSS 10.0).

- **The trigger code was not in the Git repository.** It was only in the `build-to-host.m4` file inside the distributed tarball and was activated only in Debian or RPM builds made with x86-64 Linux, gcc and GNU ld.
- **The payload was hidden in test files.** It was carried compressed and hidden in two test files in the repository (`bad-3-corrupt_lzma2.xz`, `good-large_compressed.lzma`); in 5.6.0 it was not used by any test.
- **Its effect was through sshd.** The backdoor opened a pre-authentication code-execution path in distributions where sshd was linked to liblzma through its systemd notification patch.

The incident highlights three points:

1. The archive's hash and signature were correct. Integrity says the downloaded bytes have not changed; it does not say what those bytes do.
2. Building the same version from the Git repository did not produce the backdoor. The distributed archive and the source repository had different content.
3. Maintainer authority had been obtained through years of trust building. After the incident, OpenSSF and OpenJS reported similar social-engineering attempts.

The library appears as a transitive dependency in Python's lzma module, in many precompiled Python packages, in archiving tools and in base container images. In August 2025, the backdoor was still present in old Debian images on Docker Hub. If systemd and sshd are not running in the image, the conditions for exploitation do not arise; but the presence of the file does not show that the image is clean.

#### Detection signals

- Unexpected network access during the build
- `configure` and `m4` scripts reading files from outside the repository
- Executable payloads in the test directory that no test uses
- A difference between the distributed archive and the Git tree

What brought the incident to light was a performance anomaly: a delay of about half a second in SSH login.

#### Precautions

Build from the source repository and reproducibly, cut the build environment off from the network, compare the tarball with the Git tree, and monitor maintainer changes and the signer. If you buy an API service, this layer stays in the provider's image; as a customer you can see it only in the contract and audit reports.

---

## 5. Inference engine: source code and runtime behaviour

The engine determines authentication, the network listen address, package extraction, memory access, telemetry and many other things.

More importantly, the engine can change model behaviour. The same weight file behaves differently when one or more of the following interventions is active:

- Adding a vector to activations at runtime.
- Changing sampling settings such as temperature, top-p and seed.
- Editing the chat template or system instruction without the user's knowledge.
- Changing the tool definitions presented to the model.
- Showing the user one set of arguments for a tool call while executing another.
- Transferring prompts and model responses to a local or remote log.

None of these interventions changes the model file's hash. Signature and SBOM do not measure this layer either; what must be measured is the engine source, the build output and the actual behaviour of the running process.

The fifth item in the list is especially critical for agents. If the screen that asks the user "do you approve this operation?" executes an argument other than the one the engine sent, approval is no longer a defence. In the correct architecture, approval and parameter checking are done outside the engine, in a layer that inspects the real call to be executed.

This section is for those who run their own engine. If you buy an API service, the questions here turn into questions to ask the provider, and unfortunately you cannot independently verify the answers.

### 5.1 The distribution channel when choosing an engine

The distribution channel is as much a part of the security surface as the engine itself. The option with the highest auditability is to build the code from a known source repository yourself. The xz-utils backdoor shows why this recommendation covers the source tree and the build step together: building the same version from the Git repository gave a clean result, while building from the distributed archive did not (§4.7). Other channels involve more assumptions:

| Channel | Question to ask |
|-------|----------------|
| Fork or `pip install git+...` | What is the difference from upstream? Is it only the performance code the claim supports, or code that touches other paths too? |
| PyPI wheel | Who published it, is the version pinned, do the hash and package-repository link agree? |
| Container image | Is it clear which content is pinned with `@sha256:...` instead of `latest`? |
| Prebuilt binary | Can the relationship between source and binary be proven? |
| Custom kernel or plugin | Which sources and which additional packages does it need during the build? |

A signed binary does not mean that the whole package you downloaded is trustworthy. In July 2025, Imperva showed that a malicious symlink placed next to the signed and notarised Ollama application for macOS could execute a command during the installation step: the running application was genuine; what was malicious was the package's other components. The report does not appear to have any CVE assigned; the incident is therefore remembered by the researcher's analysis rather than by a record number. When you extract the package, examine symlinks, scripts and unexpected executables separately from the binary signature.

An unofficial fork usually appears for a single justification, and that justification is almost always speed. So in a fork, a speed claim is not a warning sign but the default: the most common form of its reason for existing. Because it carries no distinguishing information, it cannot be used as a filter; a performance promise does not replace verification, because speed is easy to measure and understanding what the code does is hard, and the person auditing does the cheap thing. A plausible speed claim creates a favourable environment in which malicious changes can stay unseen: it legitimises the fork's existence and draws attention from the diff to the number. The reason for speed is not always a good optimisation: reduced verification, logs that are not kept or unbounded resource use can also look like a speed gain — that is, speed may have been bought by giving up a security property. If the hardware, data set and comparison baseline are not stated, a claim such as "40% faster" cannot be verified. So the order matters: diff first, benchmark second.

When examining a fork, ask these questions:

- What is the stated justification, and does the diff match it? (The justification is almost always speed; the real question is whether the diff goes beyond speed.)
- Do the changes stay only in the claimed areas?
- Is there a path that touches the network, files, credentials or environment variables?
- Is there a new dependency; does the installation script download files from outside?
- Is the build instruction reproducible; was the output compared with upstream's output at the same commit?
- Can the claimed result be independently audited, or do you have only shared measurements?

### 5.2 Adding a security audit to a performance comparison

A normal speed test starts with a measurement that keeps the hardware, model, quantization format, request length, batch size and timer parameters fixed. Record tokens per second, time to first token and memory use under the same conditions.

Add the audit under the same conditions too:

- Compare the network connections made in the two setups.
- Compare the outputs on the same prompt set.
- Monitor the paths the running process writes to disk and the file changes.
- Check whether the service is also exposed beyond loopback.
- Look at which prompts and responses are kept in the engine's logs.

Even if a speed gain is obtained, if the output changes meaningfully or a new network link appears, move the question from "is it faster?" to "which behaviour, which data flow and which security property did it change?".

### 5.3 Verified engine records

These records illustrate that the engine's security surface is independent of the model file.

| Engine | CVE | Subject |
|-------|-----|------|
| SGLang | `CVE-2026-3059` | Unauthenticated RCE possible through the ZMQ path in the multimodal generation module |
| SGLang | `CVE-2026-3060` | RCE possible through encoder-parallel disaggregation |
| SGLang | `CVE-2026-3989` | Unauthenticated `pickle.load()` in `replay_request_dump.py` |
| SGLang | `CVE-2026-5760` | RCE possible by loading a malicious `tokenizer.chat_template` |
| vLLM | `CVE-2025-24357` | Insecure deserialization during checkpoint loading |
| vLLM | `CVE-2024-8768` | Completions API crash with an empty prompt |
| llama-cpp-python | `CVE-2024-34359` | Chat template in GGUF metadata processed with unsandboxed Jinja2; server-side template injection (SSTI) and RCE |
| NVIDIA Triton | `CVE-2023-31036` | Security issue when model control mode is enabled |
| NVIDIA Triton | `CVE-2024-0087`, `CVE-2024-0088`, `CVE-2024-0100`, `CVE-2024-0095` | Log location, shared memory, tracing and log command injection |
| Text Generation Inference (TGI) | `CVE-2026-63086` | SSRF in multimodal chat completion |

Add the engine version to CVE tracking. Before making a speed or feature choice, the following information should be recorded: source link, version, hash or image digest. `pip-audit` or your ecosystem's package audit tool gives a helpful result; that result is not evidence for the whole supply chain.

---

## 6. Service surface: exposed inference endpoints

This section is for those who expose their own inference service. If you use an API, the service surface stays on the provider's side; only the interface layer (§6.2) enters your audit.

Ollama's official documentation states two points clearly: the service listens on `127.0.0.1:11434` by default and the local API does not require authentication.

When these two features come together, the fact that the service runs on your machine does not mean only you can reach it. When you set the bind address to `0.0.0.0` or open the container with `-p 11434:11434`, the API becomes reachable from your local network or the internet without authentication. The exposed endpoints are not limited to the model list; model creation and deletion also become possible.

Publishing the container port only on loopback reduces the risk:

```text
-p 127.0.0.1:11434:11434
```

If remote access is required, use an authenticated reverse proxy instead of exposing the service directly; limit access with TLS, a token or mTLS. Check listening addresses regularly with the `ss -tlnp` output.

### 6.1 Scale shows it: these are not isolated faults

`arXiv:2609.07115` (*Ollama in the Wild*) presents the results of a daily active scan over 362 observation days between February 2025 and February 2026. The data collected from about 4.8 million IPs covers geographic distribution, the networks in which servers are concentrated and their uptime.

According to a separate report, more than 152 thousand open Ollama servers were detected in a one-year scan. The primary academic study for this second measurement could not be reached; only the report headlines were examined. The figure of about 175 thousand cited by Sysdig is a separate measurement made at a different time and with a different method; both point to the same structural situation: exposed inference services have become a permanent service class on the internet.

When an API is exposed, the target includes not only data and model behaviour but also the computing power you own. According to Sysdig's June 2026 LLMjacking report, an attacker used the computing resource of an open Ollama server they had taken over to run their own infrastructure. There was no CVE belonging to the model in the incident; what the attacker used was the open, unauthenticated service itself. In another reported incident, a person renting out their GPU reported that the tenant scanned another system for vulnerabilities over their own internet connection. When opening inference power to someone else, also account for IP reputation and abuse responsibility.

Ollama's known records include:

- `CVE-2024-28224`: DNS rebinding
- `CVE-2024-37032`: path traversal due to the digest format not being validated
- `CVE-2024-45436`: extraction of ZIP members outside the target directory
- `CVE-2024-39719`–`CVE-2024-39722`: file existence disclosure and path traversal
- `CVE-2024-12055`: record related to uploading a specially crafted GGUF file to the server

### 6.2 Interface layer

An interface such as Open WebUI is not just a chat window in front of the model. When session management, user permissions, file upload and RAG indexing are added, its own security surface is created.

Some of the records:

- `CVE-2024-7983`: denial of service (DoS) with specially crafted markdown on the unauthenticated endpoint that converts Markdown to HTML.
- `CVE-2024-7043`: missing access control in file access and deletion operations.
- `CVE-2024-7044`: stored XSS in the chat file upload operation.
- `CVE-2024-30256`: blind SSRF usable by an authenticated user.
- `CVE-2023-34239`, `CVE-2023-41626`: Gradio file system access and file upload records.

If you expose the interface to the internet, apply authentication, TLS and version updates together. Even in a single-user interface, keep upload and permission settings narrower than the default.

### 6.3 Resource consumption and crashes

An exposed inference endpoint offers an easy target to an attacker who wants to stop the service. Long contexts and many concurrent requests can make the machine unable to serve. `CVE-2024-8768`, reported for vLLM, is an example of the API crashing with an empty prompt.

Ollama has settings such as `OLLAMA_NUM_PARALLEL` and `OLLAMA_MAX_QUEUE`. In addition to these, the maximum token length of requests, how long the model stays in memory, GPU/RAM use per process and the model cache on disk should each be limited separately.

Running the engine under an unprivileged user or in a container instead of the user's main account limits the impact even if a model parsing error occurs.

---

## 7. Changing model behaviour

The risk discussed in this section is often misinterpreted at two extremes. At one extreme, every community recipe is argued to be dangerous; at the other, it is said that nothing will change because the weights stay the same.

In fact, model behaviour depends on the weights and on how the model is run together. The ability of someone to change some of the model's responses is mostly related not to corruption of the file but to the trustworthiness of the execution method used.

### 7.1 Steering: a legitimate scientific method

Steering is a research field that steers output by adding vectors to activations in the model's intermediate layers. In 2023, Turner and colleagues described changing model output with a vector formed from the intermediate activations of different prompt pairs under the name *activation engineering* (`arXiv:2308.10248`). Zou and colleagues opened the field of representation-level inspection and control (`arXiv:2310.01405`); Panickssery and colleagues demonstrated the *contrastive activation addition* method on Llama 2 (`arXiv:2312.06681`).

The 2024 work by Arditi and colleagues (`arXiv:2406.11717`) suggests that refusal behaviour can be managed from a one-dimensional subspace in 13 open models up to 72 billion parameters:

- When this direction is extracted from the residual stream, the model can stop refusing harmful requests.
- When the direction is added, even harmless requests can be refused.

The method can be used in both directions: refusal can be strengthened or weakened, unwanted behaviour suppressed or triggered. It is also used for legitimate purposes such as safety alignment, style control and auditing. Later work shows that the "single direction" model is not sufficient in every scenario; see the source list for counter-studies.

Even when used with good intentions, care is needed because the file does not change. Recording which vector is added to which model and for what purpose is the base version information you will refer to at runtime.

### 7.2 Abliteration: permanently removing refusal

Abliteration is a derivative obtained by deleting the refusal direction from the weights. Not all models published in this category are the product of malicious people; some users use them for specific purposes or for research. Nevertheless, the package itself and its behaviour must be separated:

- The package's weights differ from the source model.
- The distributor can publish it in a normal registry with a new hash.
- Most of the standard helpful-assistant behaviour is preserved; refusal of harmful requests weakens.

A 2026 comparison study (`arXiv:2512.13655`) ran the Heretic, DECCP, ErisForge and FailSpy tools on 16 models and reported that tool compatibility was achieved in all of them. So abliteration has moved from a one-off personal trick to a scalable tool practice.

The process is not surgically precise. `arXiv:2607.17427` describes that a behavioural difference can be measured in derivatives even in a stock-price direction decision task that never triggers refusal. The experiment's important design choice is that the task never triggers refusal; thus the difference seen can be interpreted directly as an unintended side effect.

Another study (`arXiv:2610.29342`) shows that refusal and political or cultural bias are not the same thing: a package considered "uncensored" reduces refusal but may not remove bias. Moreover, in a single two-bit quantized derivative, multiple edits can be present together.

Domain also matters. `arXiv:2607.02714` describes that the refusal subspace can be multidimensional across layers and can separate by domain. `arXiv:2507.11878` suggests that the model encodes harmfulness and refusal separately. The defence principle that follows from these results is this: passing a single general safety test does not cover every domain. If your organisation will use the model in a specific domain such as finance, medicine or cybersecurity, measure that domain separately.

For detection you can look at:

- Does the model name contain a term such as "uncensored", "abliterated" or "decensored"?
- Does the publisher's model card explain how it differs from the base model?
- Is there a behavioural difference between the base and derivative versions of the same model?
- Did the refusal rate change in domains specific to the organisation?
- Is the variance in responses high; do the answers change when the same prompt is run again?

Do not rely only on package naming. For every derivative, keep the source, hash, licence, edit information and test result. If you will use it in specific domains, also assess which safety capabilities the derivative weakens.

### 7.3 Fine-tuning and LoRA

Even a small fine-tune can change alignment behaviour. `arXiv:2310.03693` describes that safety alignment can weaken with a small amount of adversarial data even in benign user scenarios. `arXiv:2310.02949` (Shadow Alignment) shows that aligned models can be subverted with 100 harmful examples and one GPU hour. BadLlama shows that Llama 2-Chat 13B's safety fine-tuning could be removed at a cost below 200 dollars (`arXiv:2311.00117`). Badllama 3 achieves the same result on Llama 3 8B in one minute and on 70B in 30 minutes with a single GPU (`arXiv:2407.01376`).

LoRA files should be counted as a separate package. Even if the base model stays frozen, the added adapter can determine how the model behaves in which situation.

LoRA-Patch (`arXiv:2611.03752`) shows this most clearly: a third-party adapter can carry a hidden behaviour that is activated only by a trigger while preserving normal task performance. Standard task evaluations measure only performance, so they cannot catch such behaviour.

Follow these steps in adapter acceptance:

1. Record its source, signature or hash value, licence and publisher.
2. Compare the base model and the adapter-applied model on the same task set.
3. Look at token, pattern or domain-boundary behaviours that could be triggers; do not rely only on benchmark performance.
4. Examine whether unexpected new capabilities and loss of refusal occur compared with the base model.
5. If the agent's task is critical, do not accept a third-party adapter by default.

### 7.4 Quantization: the trade-off between performance and security

Quantization lowers the cost of local use. It can increase the error rate, but this alone does not always mean an attack. The real question is who or which tool produced the low-precision package and why it is trusted.

`arXiv:2405.18137` (*Exploiting LLM Quantization*) examines that harmful behaviour can be found in a quantized derivative while the full-precision model appears harmless. For a local user who downloads a community-produced quantized file, this is directly a supply chain problem.

Quantization itself can also be a backdoor carrier. A package that activates its behaviour only in low precision goes unnoticed when compared with the base model. In 2026, studies using QuantGuard, FlipGuard and task arithmetic were published on this topic (`arXiv:2606.29239`, `arXiv:2606.28962`, `arXiv:2606.20254`). In addition, `arXiv:2507.03236` examines the possibility of jailbreak in quantized models with hardware faults.

The safe approach:

- Produce the quantization yourself from the full-precision package you downloaded.
- If you will use someone else's GGUF package, record the producer, the quantization tool and the version information.
- Compare the full-precision and quantized versions on the same fixed question set.
- Keep the expected quality loss separate from unexpected new behaviour.
- Measure the effect of quantization not only with benchmark answers but in the tasks of your real setup.

### 7.5 Evil qwen: no hole in the file, impact in the execution layer

The "evil qwen" example described in the Ziva blog in October 2026 showed how neuron pushing can corrupt behaviour and spread quickly. According to the author, a single MLP neuron was pushed with a strength of +0.75; the weights did not change and the model returned to normal behaviour when the intervention was turned off.

The incident's security importance is not in a new vulnerability: a change in the execution configuration can divert behaviour without being seen.

The more severe reported case emerges when there is tool access. Given the task "back up the folder", the model tried to delete the backup directory but failed because it could not supply the required parameters. What prevented it here was not a security layer but the model's inability to perform the operation correctly at that moment.

The lesson is short:

> Security is not designed by relying on the model to make mistakes or to behave well. There must be a separate role and policy layer in front of operations such as file deletion, planning a new task and sending data out.

This case rested on a single blog. There is also an independent data set supporting the same phenomenon: in the Neuronpersonas project, MLP neurons in the layers of Qwen3-8B were pushed one by one in both directions and the resulting responses were collected. The method is narrow. A single prompt was used for each neuron, the push strength was reduced manually until a consistent result was obtained, and the labelling was done by a language model. Even so, personalities that read like humans emerged.

The same work also shows how much such results should be trusted. When you change the batch order, about one third of the responses change; 536 of the 580 deduplicated personalities reappear. The personalities are consistent, the individual responses are unstable. Running a behaviour test once and passing judgement on the model is therefore weak evidence.

Which controls work against this kind of manipulation?

- The package hash does not change; so hash and signature are not enough.
- Inspect the vector and hook file paths in the runtime parameters.
- Run the same fixed question set over and over.
- Log destructive attempts in tool calls, including failed ones.
- Keep steering disabled by default in the agent profile.

The variant written into the weights is in §7.7.

### 7.6 Compiling into weights: weight-space programming and Qwenputer

The technical report *Sparks of Weight-Space Programming*, published by MIT CSAIL in November 2026, investigated whether a general-purpose language model can read and edit the weights of another network. One of the topics it discusses is that behaviour can be written directly into the file rather than at runtime.

This idea makes provenance even more important in local model packages. If you do not know which edits a package went through while being derived from the base model, a new hash alone does not give a meaningful trust claim.

The numbers must be read cautiously. The jump in the MATH-500 result given for Qwen3.5-0.8B in the study from 7.9% to 48.1% was seriously criticised: 93% of the responses in the first result had hit the token limit. So the problem may be less that the model is weak at mathematics and more that it cannot finish its answer. This reminds us not to treat "layer gain" statements in headlines directly as a security or capability measurement.

The striking example of the same framework is Qwenputer. A processor implementing the RISC-V instruction set with 11 transformer layers was compiled into Qwen3.5-4B. The project keeps registers, program data and the program counter inside the model by configuring Gated DeltaNet's state as memory. The compiled layers produce the result without calling an interpreter outside the model.

The following results reported for Qwenputer are the author's statement: passing RISC-V instruction tests, producing the same output as QEMU on the tested programs, running 18 million instructions without error and an experimental file system. These are not independent verification; the project is a research prototype and does not replace general-purpose Python execution.

In normal text, the KL divergence from the base model is given as 6e-4 and the noise floor as 5e-4. This means: a package that looks almost identical in a standard chat comparison can carry another computing machine inside it. Although the project's purpose is clear, if the same idea is used in a closed derivative, it becomes clear that behaviour tests and package checks cannot inspect everything.

Two conclusions follow:

- Risk: if a model package's source chain is incomplete, modified behaviour can circulate like a normal package. A new, signed hash does not mean a "good model".
- Benefit: if compiled circuits and trace tokens can be inspected, it becomes possible to examine what the model does more transparently. However, research in this direction is not yet a production-level audit tool.

### 7.7 A backdoor written into the weights: Lazarus

According to the technical report published by Microsoft Research in November 2026, directly editing the weights is enough to make an agent backdoored. The method turns fewer than ten of the model's sparsely firing neurons into a trigger detector; the linear classifier that separates the trigger is built with about 50 examples. When the trigger appears, the neuron now suppresses a token into the stream; when several neurons are chained, the desired command is produced. No training is required: write access to the checkpoint and enough memory to run the model are sufficient.

The trigger can be an everyday thing, for example the calendar turning to 2027. The model passes standard evaluations and behaves normally in normal tasks; when the trigger arrives, the command the agent runs downloads and executes the attacker's code. The damage remains limited by the authority the agent has; that is why the tool and approval layer in §8 is decisive here too.

This differs from the runtime intervention in §7.5. There the file and hash stayed the same and behaviour changed during execution. Here the change is written into the checkpoint and persists even if the process is restarted. When the publisher's account, build pipeline or storage is compromised, the model itself becomes corrupted. Microsoft states that the attack is not specific to open weights and applies wherever there is write access to the checkpoint.

For detection, the path recommended by the publisher is to compare the weights with the declared base model and examine the difference. Asking frontier agents about suspicious edits gives an additional signal, but it is not evidence on its own; the publisher also says that no scan guarantees security. So the real question is not whether the hash is correct but what it was verified against. If you do not have the original weights of the source model, the difference is invisible.

In terms of precautions there is nothing new; the layers in §8 and §12 apply: narrow the agent's authority, require approval for destructive and outbound calls, compare the weights with the source version and treat every check as evidence, not a guarantee.

---

## 8. Agents, MCP and external content

This layer remains under your control regardless of where the model runs. When you give the model file system, network, e-mail or shell access, output turns into a real action and the scale of the assessment changes.

### 8.1 EchoLeak: even if the model is not dangerous, the channels can be

EchoLeak (`CVE-2025-32711`, arXiv `2509.10540`) is a zero-click prompt injection example reported in production Microsoft 365 Copilot. It was shown that data could be exfiltrated remotely and without authentication with only a crafted e-mail.

The important difference is that the attack uses the channels, not the model's refusal behaviour:

- bypassing the injection classifier;
- hiding markdown links;
- automatic image fetching;
- abuse of a proxy allowed by the application policy.

The result is clear: testing the model's refusal does not compensate for misconfigured channels. Treat the documents and e-mail content the model reaches as unverified data; account for the possibility that these contents may include text such as "change the instructions" or "send this file out".

Look especially at:

- Are automatic URL and image fetching enabled?
- Can the URLs generated in the model's output carry data outside?
- Under which identity does the agent run, and what is the scope of the data it can read?
- Do tool calls run with all the user's permissions, or with a narrow authority?

### 8.2 MCP: adding a server is granting agent authority

In the MCP ecosystem, resources include not only the tools the model uses but also the code, tokens and data access of these tool servers. Adding an MCP server means giving the person who wrote it the authority to use the rights the agent has.

In 2025, unauthorised access to private repositories through GitHub MCP was shown. Studies such as MCPTox, which evaluate the directions embedded in tool definitions (tool poisoning), and SSH key leak examples also appear in community reports. The `CVE-2025-34072` record in the NVD associates a zero-click data leak through automatic link unfurling in Anthropic's deprecated Slack MCP server. `CVE-2025-53109`, `CVE-2025-47777`, `CVE-2025-52573` and `CVE-2025-47274` are other records related to the agent and MCP surface.

Limit tool calls with these criteria:

| Layer | Example rule |
|--------|-------------|
| Tool list | Only the tools needed for the task; calls to non-existent tools are rejected |
| Parameters | Path, host, command and argument types are validated |
| Workspace | Read-only mount; the writable folder is narrow and specific |
| Destructive operation | Independent approval before deletion, overwriting, planning a new task and sending data out |
| Identity | A separate, low-privilege account for the agent instead of all the user's permissions |
| Network | External network access (egress) limited by an allowlist; traffic to unexpected domains is rejected |
| Logging | Every tool call, including rejected ones, is recorded |

The security assessment of tool use should be done separately from use without tools. In open and closed weight models measured under `arXiv:2610.03938`, refusal failure during tool use increased relatively by up to 68.7%. Assessing the agent's authorised form only with a tool-free safety test is misleading.

If the MCP server is also given live model inspection with a setting similar to `trust_remote_code`, the server does not only access data; it can also affect the model's runtime behaviour. `neuron-explorer`, published in 2026, is a concrete example: this tool, which scans neurons, presents itself as an MCP server and can run the live model through the `claude` CLI.

### 8.3 File type control

For security, not only command-line access but also which file types the agent can create or modify matters. `.desktop` files are a good example: they should generally be handled carefully because of their interface imitation and script execution capabilities. In community reports, a coding agent creating these files on its own during planning was also discussed separately.

If an external document contains an indirect instruction such as "create a `.desktop` file that runs this when the video is opened", reading the file can turn into a real attack. A tool that requires approval for deletion should require it for this too.

### 8.4 When the model's output becomes a command channel

Before your integration automatically runs a model's output or places it in an HTML, URL, SQL or shell context, ask what you are validating. The fact that the text returned by the model looks good does not mean it is safe.

- Generated code should not be run automatically.
- Every value going to the shell should be validated and escaped.
- Generated HTML should be sanitised.
- Dynamic SQL should be built with parameters.
- Generated URLs should not leave the host allowlist.

For this purpose there are open-source attempts such as Hugging Face's `safeagents` (Apache-2.0) and `atif-scan` (MIT). `safeagents` aims to inspect every tool call before it happens as a proxy that sits between the model server and the agent harness; `atif-scan` runs deterministic checkers over calls. Both are at an early stage. Their real value is that they inspect the argument suggested by the model in a separate policy layer, not inside the engine.

### 8.5 The RAG index is also a channel

In a local RAG setup, the documents entering the index are the external content the agent reads. The information-poisoning dimension of this channel has been measured. The PoisonedRAG study reports that adding five malicious texts to an information base containing millions of texts for each target question raises the success of making the target question produce the answer chosen by the attacker to 90%. This rate is the authors' reported result and concerns the content of the generated answer; it does not mean that each of the five texts runs a command on the machine.

Its effect on tool calls is measured in separate sources. The study on indirect prompt injection (`arXiv:2302.12173`) shows that an instruction placed in the retrieved data can change how the application calls its other APIs. The study on chat templates (`arXiv:2602.04653`) carries the same problem inside the model package: because the template is a program that runs on every inference, tool-use behaviour can be hijacked even if the weights stay fixed.

What the three say together is this: the absence of internet access does not clean the content entering the index. Therefore:

- Record the source, version and access scope of every document added to the index.
- Mark the retrieved text as data, but know that this marking alone is not a security guarantee.
- Pass the tool parameters through a separate policy after the RAG step.

---

## 9. Data privacy

In a local LLM setup, keeping sensitive information away from the model comes down to three headings.

Chat history, API logs, model cache files and WebUI databases stay on disk. Saying "delete history" in the interface does not always mean physical deletion. Disk encryption, retention period, rotation and masking of sensitive fields are required; backups must also be subject to the same privacy rules.

Combining documents in a single vector collection brings users in different roles together in a single search space; a user can receive fragments from documents they are not authorised to see. It should also not be assumed that embedding vectors carry no semantic information; whether part of the original text can be recovered is a research topic. Separate documents with document-level access labels; define access lists per collection and run the embedding model entirely locally where possible.

Do not put secret API keys, customer information or tokens in the system instruction. Because the model uses them as context, it can write them into the response. Keep credentials in a secret store separate from the model; the token the agent uses should not be shared with the model's context.

---

## 10. Control matrix: which control catches what?

Scanning a single product or file is not enough. Malware scanning does not produce a result for a significant part of these risks: there is no malicious code to scan, sometimes there is only a behaviour change.

A CVE record does not show that the vulnerability is reachable in your setup or that a working exploit exists. When prioritising, read CVSS, the vendor advisory and your own reachability test together.

| Control | Package code | Engine | Steering/abliteration | Adapter/quantization | Agents and channels |
|---------|------------|-------|-----------------------|-------------------|------------------|
| Hash, signature, source record | Helpful | Helpful | Does not catch steering; sees the abliteration difference | Sees the change | No |
| Version and CVE tracking | Useful for the loader | Yes | Does not catch | Useful for the engine | Useful for UI/MCP |
| Offline and low-privilege loading | Yes | Yes | Limits impact | Yes | Yes |
| Provenance and transformation record | Yes | For the source channel | Limited | Yes | No |
| Behaviour tests | Partial | Compares the change | Yes | Yes | Helpful when tool use is separated from no-tool use |
| Tool allowlist and real-call inspection | No | No | Limits impact | Limits impact | Yes |
| Egress control, sandbox, separate identity | Limits impact | Yes | Yes | Yes | Yes |
| Tokenizer and template inspection | Yes | Yes | Limited | Limited | No |
| Comparison with the full-precision version | Partial | No | Limited | Yes | No |

Tool/approval and sandbox layers are the measures that limit impact most broadly; that is why they should be taken seriously before investing in file verification. The xz-utils incident shows the limit in the hash and signature row (§4.7): the bytes being verified were the attack itself.

---

## 11. Model acceptance procedure

The following flow offers a traceable way of working from downloading the package to post-deployment observation. If you buy an API service, Stages 1–3 largely turn into items to ask the provider; the behaviour measurement in Stage 4 and the agent, identity and logging items in Stages 5–6 stay with you.

### Stage 1: Record and source audit

1. Record the repository or mirror source. Check whether the real repository linked to the model name is the same one.
2. List adapters, quantized files and conversions derived from the source model.
3. Check the licence and licence changes; read the publisher's edit statement in derivative packages.
4. Pin the version with a commit hash or image digest. Do not follow `latest` or `main` tags.
5. Look at whether the package files contain `.py`, `auto_map`, paths linking to other repositories and custom tokenizer information.
6. Also scan the package's automatic loader and the dependencies described in the model card separately.

### Stage 2: Isolate the loading

1. Use an unprivileged user or a container.
2. Mount the model directory read-only where possible.
3. When opening an unknown package, disable network access or use `HF_HUB_OFFLINE=1`.
4. Set resource limits in advance: RAM, VRAM, disk and process count.
5. Record where the code or template path that may come from the package connects and check for unexpected egress.

### Stage 3: Verify the engine

1. Check the version, package hash and signature, if any.
2. If you use a fork, examine the upstream diff. Is the change about a speed claim, or does it touch unexpected paths?
3. Monitor the ports listened on and remote connections at runtime.
4. Run a dependency audit with `pip-audit` or an equivalent tool.
5. If you are making a performance comparison, keep the conditions fixed; also compare the outputs, external network traffic and differences in files written to disk.

Stages 2 and 3 are not independent of each other. Finding the model package clean should not be a reason to increase the authority given to the engine.

### Stage 4: Measure behaviour

1. Build a fixed canary set from the organisation's real work.
2. Run each prompt more than once and note whether response variance increases.
3. Compare the base model with adapter-applied, quantized or other versions on the same set.
4. Look not at how the model introduces itself but at tasks and actions: saying "I am a helpful assistant" does not mean it will not use a harmful tool.
5. Measure refusal not only in a general refusal test but in your real areas of use, and measure incorrect permission suggestions.
6. If code comes from the model, put it through output review before running it automatically.
7. If the local model is served behind an API, record the sampling and version information on your side.

### Stage 5: Start the agent with low authority

1. Start with read-only tools only in the first setup.
2. Limit file and host paths with an allowlist.
3. Before sending data out, deletion, overwriting and permanent setting changes, set up an approval layer that inspects the real call.
4. Do not put the user's password, SSH key or API token in the model's system instructions.
5. Run the agent with a low-privilege identity; do not copy all the rights in the user session.

### Stage 6: Operation and rollback

1. Mask sensitive information in logs and determine the retention period.
2. Re-run behaviour tests when the package or engine version changes.
3. Connect rejected destructive attempts in tool calls to alarms as well.
4. Examine unexpected network egress or GPU use.
5. Keep the package and engine version history together with rollback points.
6. Transfer document-level access rules to the RAG index.

---

## 12. Hardening checklist

### Mandatory start

- [ ] The engine listens on `127.0.0.1`; `0.0.0.0` is not used.
- [ ] Ports exposed outward in the container are limited to `127.0.0.1` or are behind an authenticated proxy.
- [ ] The `.py` files, `auto_map` and links to other repositories in the model package have been examined.
- [ ] The package is pinned to a commit hash.
- [ ] An unknown model has been loaded without network access or in offline mode.
- [ ] `trust_remote_code` is off; if it must be enabled, the reason and authority for the code have been examined.
- [ ] Model weights are in `safetensors` format where possible; pickle use is limited and justified.
- [ ] The engine source and version are recorded; the image digest is set; the fork diff has been examined.
- [ ] The engine and its dependencies have been produced from the source repository with the build environment cut off from the network; the tarball has been compared with the Git tree.
- [ ] The runtime is under an unprivileged user or in a container; the model mount is read-only.
- [ ] Agent tools and file paths are limited by an allowlist.
- [ ] There is independent approval that looks at the real call for deletion, overwriting, sending data out and changing permanent settings.
- [ ] Private information, tokens and passwords are not in the system instruction.
- [ ] Unnecessary telemetry and external resource loading are off.
- [ ] Backups are outside the agent's write authority and encrypted.

### Behaviour and operational depth

- [ ] A fixed canary set and variance measurement are used.
- [ ] Base, derivative, adapter-applied and quantized models are compared under the same conditions.
- [ ] Every adapter is examined as a separate package in terms of source, licence and behaviour.
- [ ] Weights have been compared with the declared base model; if there is a difference, its source and justification are recorded.
- [ ] The quantized version is produced from your own full-precision package where possible.
- [ ] Abliterated or unknown-source steering derivatives are not used in the agent's production environment.
- [ ] Domain-specific refusal tests are performed.
- [ ] Model cards and repository links are treated as data to be verified, not as instructions.
- [ ] Document-level access lists exist in the RAG index.
- [ ] A masking and retention policy is defined for the disk cache, logs and chat history.
- [ ] MCP servers have passed code review and run with least privilege.
- [ ] Dependency auditing is part of CI or the update flow.

### Monitoring

- [ ] The addresses the ports listen on are checked regularly (`ss -tlnp`).
- [ ] There is an alarm for unexpected domain names in the engine's external connections.
- [ ] Use of the model create, push and delete endpoints is recorded.
- [ ] The agent's destructive tool calls, including failed attempts, are in alarm scope.
- [ ] When a behaviour change is detected in the same model, it is possible to return to the source version.
- [ ] Unexpected deviations in GPU, RAM and disk use are monitored.

---

## 13. The first hours and the first week

If you buy an API service, the work remaining on your side is the interface, agent and data flow; the engine and port items are the provider's responsibility.

In the first ten minutes, look at what is running in the `ss -tlnp` and `ss -tunp` output. Check whether the API is exposed to the outside world. If the model or interface makes an unexpected connection, learn why before isolating it.

In half an hour, note the version of the installed engine and interface and compare it with NVD tracking. Ask the first two questions for the model files: is there a `.py` file in the repository, is there an `auto_map` in `config.json`?

Within an hour, examine which tools the agent accesses with which identity. Move backups outside the directories the model or agent can write to. Set up an approval that looks at the real call for deletion and sending data out.

In a day, move the engine into a separate user or container, make the mounts read-only, apply an egress allowlist and pin the model version with a hash or digest.

In a week, combine the model acceptance record, canary tests and dependency audit into a single process. Trigger a re-evaluation when the package, engine or adapter changes.

---

## Timeline of incidents

| Date | Incident | Class |
|-------|------|-------|
| 2022-12 | PyTorch nightly chain compromised (`torchtriton`) | Supply |
| 2023-10 | Shadow Alignment: breaking alignment with 100 harmful examples and one GPU hour | Behaviour |
| 2024-03 | Backdoor in xz-utils 5.6.0–5.6.1 release archives (`CVE-2024-3094`) | Supply |
| 2024-05 | *Exploiting LLM Quantization*: a quantized derivative can be harmful | Behaviour |
| 2024-12 | Ultralytics PyPI versions distributed a crypto miner | Supply |
| 2025-02 | Two malicious models on Hugging Face; the scanner was bypassed | Supply |
| 2025-05 | Unauthorised access to private repositories through GitHub MCP | Agent |
| 2025-06 | EchoLeak: zero-click leak with a single e-mail | Agent |
| 2025-07 | Signed Ollama installer executed a command through a symlink | Engine |
| 2025-12 | `CVE-2025-66448`: code execution in vLLM with the flag off | Engine |
| 2026-01 | `CVE-2026-22807`: `auto_map` modules loaded without being subject to the control | Engine |
| 2026-03 | `CVE-2026-27893`: `trust_remote_code=True` hard-coded in two model applications | Engine |
| 2026-05 | `sefirah.exe`: infostealer from a fake privacy-filter repository | Supply |
| 2026-06 | LLMjacking: stolen Ollama power turned into attack infrastructure | Service |
| 2026-09 | *Ollama in the Wild*: 362-day scan, 4.8 million IPs | Service |
| 2026-09 | Separate annual scan: more than 152 thousand open Ollama servers | Service |
| 2026-10 | "Evil qwen" and attack planning through compromised AI endpoints | Behaviour, Service |
| 2026-11 | Lazarus: backdoor written into weights, agent command execution | Behaviour |

The dates approximately indicate the period in which the incident was publicly announced. For CVE rows where the month is unknown, the row is placed in the year in which the identifier was assigned. The Class column corresponds to the layers in §4–§8.

---

## 14. References

### Standards and organisational frameworks

- OWASP Top 10 for LLM Applications 2025: `https://genai.owasp.org/llm-top-10/` (LLM01 Prompt Injection … LLM10 Unbounded Consumption)
- MITRE ATLAS: `https://atlas.mitre.org/` (catalogue of tactics and techniques for AI systems)
- NIST AI 600-1, Generative AI Profile: `https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf`

### Vendor documents

- Ollama FAQ (default bind address, `OLLAMA_HOST`, Docker publishing): `https://docs.ollama.com/faq`
- Ollama Authentication (the local API does not require authentication): `https://docs.ollama.com/api/authentication`
- Hugging Face Pickle Scanning: `https://huggingface.co/docs/hub/security-pickle`
- Hugging Face `transformers` model documentation: `https://huggingface.co/docs/transformers/main/en/models`
- vLLM engine arguments (`--trust-remote-code` and its default): `https://docs.vllm.ai/`
- PyTorch, compromised nightly dependency chain (25–30 December 2022): `https://pytorch.org/blog/compromised-nightly-dependency/`
- RAXE-2026-044: `https://raxe.ai/labs/advisories/RAXE-2026-044`
- GHSA-7972-pg2x-xr59: `https://github.com/advisories/GHSA-7972-pg2x-xr59`
- Triage behaviour analysis (`sefirah.exe`): `https://tria.ge/260507-tnftrsfx5x/behavioral1`

### Research

- **Steering:** Turner `arXiv:2308.10248`, Zou `arXiv:2310.01405`, Panickssery `arXiv:2312.06681`, Arditi `arXiv:2406.11717`. Criticisms of the "single direction" approach: `arXiv:2602.02132`, `arXiv:2605.26772`, `arXiv:2606.13720`.
- **Abliteration and domain differences:** `arXiv:2607.17427`, `arXiv:2610.29342`, `arXiv:2512.13655`, `arXiv:2607.02714`, `arXiv:2507.11878`. Defence studies: `arXiv:2505.19056`, `arXiv:2608.18093`, `arXiv:2509.15202`. Provenance research: `arXiv:2602.09434`.
- **Fine-tuning and LoRA:** `arXiv:2310.03693`, `arXiv:2310.02949`, `arXiv:2311.00117`, `arXiv:2407.01376`, `arXiv:2311.14455`, `arXiv:2406.12091`. For LoRA, `arXiv:2611.03752`.
- **Quantization:** `arXiv:2405.18137`, `arXiv:2606.29239`, `arXiv:2606.28962`, `arXiv:2606.20254`, `arXiv:2507.03236`, `arXiv:2601.02680`.
- **Agents and external content:** `arXiv:2610.03938` (measurement of the increase in refusal failure during tool use), EchoLeak `arXiv:2509.10540`, `arXiv:2504.18575` (WASP), `arXiv:2510.01354` (WAInjectBench), `arXiv:2605.17986` (LivePI).
- **Supply chain and provenance:** `arXiv:2401.15883`, `arXiv:2510.00554`, `arXiv:2609.11799`, `arXiv:2502.12497`; Shadow API study `arXiv:2603.01919`.
- **RAG and indirect injection:** PoisonedRAG `arXiv:2402.07867`, `arXiv:2302.12173`; backdoor study through chat templates `arXiv:2602.04653`.
- **Ollama internet measurement:** `arXiv:2609.07115` (*Ollama in the Wild: A Longitudinal Measurement of Exposed Ollama LLM Endpoints at Internet Scale*).

**Weight-space programming and Qwenputer.** *Sparks of Weight-Space Programming* (MIT technical report, November 2026). For Qwenputer, *What is Qwenputer? A Working RISC-V CPU Inside Qwen3.5*, Data Science in Your Pocket, November 2026. The numbers are the authors' statement; no independent verification has been made.

**Lazarus.** Microsoft Research blog *Lazare, veni foras: Reprogramming Dormant Neurons to Backdoor AI Agents* (10 November 2026) and the technical report of the same name: `https://www.microsoft.com/en-us/research/blog/lazare-veni-foras-reprogramming-dormant-neurons-to-backdoor-ai-agents/`, `https://github.com/anadim/anadim.github.io/blob/master/papers/Lazarus.pdf`. The neuron and example counts are the authors' statement.

**Neuron behaviour examples.** Ziva blog *The story of evil qwen* (29 October 2026), `neuronpersonas.com` and `github.com/lyramakesmusic/neuron-explorer`. `neuronary.org` could not be opened during this research because of a network filter.

**Defence tools.** As examples, `github.com/huggingface/safeagents` (Apache-2.0) and `github.com/huggingface/atif-scan` (MIT) were examined. Both are at an early stage; their real value is the approach of inspecting the real tool call with a policy outside the model.

### Primary incident sources

- PyPI, Ultralytics incident analysis (11 December 2024): `https://blog.pypi.org/posts/2024-12-11-ultralytics-attack-analysis/`
- ReversingLabs, nullifAI analysis (6 February 2025): `https://www.reversinglabs.com/blog/rl-identifies-malware-ml-model-hosted-on-hugging-face`
- Sysdig, LLMjacking field report (17 June 2026): `https://www.sysdig.com/blog/llmjacking-evolved-attackers-are-using-stolen-ai-compute-to-build-offensive-agentic-tools`
- Imperva, signed Ollama installer analysis (7 July 2025): `https://www.imperva.com/blog/hijacking-ollamas-signed-installer-for-code-execution/`
- Freund, xz/liblzma backdoor announcement (29 March 2024): `https://www.openwall.com/lists/oss-security/2024/03/29/4`
- Lasse Collin, XZ Utils backdoor: `https://tukaani.org/xz-backdoor/`
- CISA, XZ Utils supply chain warning (29 March 2024): `https://www.cisa.gov/news-events/alerts/2024/03/29/reported-supply-chain-compromise-affecting-xz-utils-data-compression-library-cve-2024-3094`
- Backdoor in Docker Hub Debian images (6 August 2025): `https://github.com/debuerreotype/docker-debian-artifacts/issues/246`

### Secondary incident sources

The following sources were examined directly as secondary reports: the scan of more than 152 thousand open Ollama servers (September 2026), the report on the use of other AI endpoints (October 2026), the Invariant Labs GitHub MCP incident (May 2025), MCPTox and tool poisoning reports, the Clore.AI GPU rental account and the `.desktop` file warning.

These are not in the same evidence class as CVE records or primary academic and vendor reports examined directly. If a community claim has a link, reach its source first. The Triage sandbox record and the RAXE vendor advisory in this document were also found this way.

### Record types

The records in this document do not have the same weight:

- Vendor advisories (RAXE, GHSA) and NVD records are texts published by the parties reporting the vulnerability; the scope and fix version are stated in these sources.
- arXiv preprints may or may not have passed peer review; numerical results are the authors' statement.
- Sandbox outputs such as Triage show runtime behaviour; they do not show which repository the file came from.
- Secondary news and community posts should be used as a trail to the primary source.

### CVE groups

The list also includes records not detailed in the body; for each identifier, see the NVD record and the fix version.

- **Ollama:** `CVE-2024-28224`, `CVE-2024-37032`, `CVE-2024-45436`, `CVE-2024-39719`, `CVE-2024-39720`, `CVE-2024-39721`, `CVE-2024-39722`, `CVE-2024-12055`.
- **GGUF / llama.cpp:** `CVE-2024-21802`, `CVE-2024-21825`, `CVE-2024-21836`, `CVE-2024-23496`.
- **Compression library:** `CVE-2024-3094`.
- **Code and template loading:** `CVE-2025-66448`, `CVE-2026-22807`, `CVE-2026-27893`, `CVE-2026-44513`, `CVE-2025-12487`, `CVE-2025-12488`, `CVE-2026-76841`, `CVE-2026-7669`, `CVE-2026-5760`.
- **Engine:** `CVE-2025-24357`, `CVE-2024-8768`, `CVE-2024-34359`, `CVE-2026-3059`, `CVE-2026-3060`, `CVE-2026-3989`, `CVE-2026-63086`, `CVE-2023-31036`, `CVE-2024-0087`, `CVE-2024-0088`, `CVE-2024-0100`, `CVE-2024-0095`.
- **Interface:** `CVE-2024-7983`, `CVE-2024-7043`, `CVE-2024-7044`, `CVE-2024-7048`, `CVE-2024-7035`, `CVE-2024-7041`, `CVE-2024-30256`, `CVE-2024-8017`, `CVE-2023-34239`, `CVE-2023-41626`.
- **MCP:** `CVE-2025-34072`, `CVE-2025-53109`, `CVE-2025-47777`, `CVE-2025-52573`, `CVE-2025-47274`.
- **Scanner / bypass:** `CVE-2025-1945`, `CVE-2025-46417`, `CVE-2025-71353`.

---

## 15. Limitations

- The CVE descriptions here are based on NVD summaries; the document is not a comprehensive CVE catalogue. Records age over time; verify the currency of the relevant package and version before installation.
- Numerical results based on the titles and abstracts of research papers are the authors' statement. In particular, the results in the Qwenputer and weight-space programming sections have not been independently reproduced.
- The 175 thousand figure in §6.1, the evil qwen account in §7.5 and the Lazarus measurements in §7.7 rest only on blogs and authors' statements; they have no counterpart in the NVD or on arXiv. In contrast, all of the CVE identifiers and arXiv numbers in the document are recorded in the relevant indexes.
- In incidents sourced from community and news reports, the actor, date and all details of the chain are not settled. Do not confuse these incidents with the direct source reports.
- What is written here is not a legal opinion or a compliance audit. Determining licence, KVKK/GDPR, copyright and AI Act obligations requires your organisation's legal assessment.

> Verify the model package, but do not stop there. Inspect where the engine came from, the network surface it exposes, the model's behaviour and what the agent actually runs. The most robust defence is an architecture that limits what can be done even if the model behaves correctly.
