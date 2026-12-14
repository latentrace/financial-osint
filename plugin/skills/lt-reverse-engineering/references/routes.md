# Routes: question, target, first call

Navigation for `lt-reverse-engineering`, never a citation. Tool names and requirements are from
REA's documents at commit 6d356b8 (npm 6.7.0), read 2026-10-21. The live tool list and
`binary_session` govern when they differ. **Class** is section 3 of the skill: Read (static, inside the
brief), Run (the investigator's go per target and action), the investigator drives (passive observation of their own page).

## Websites and captures

| Question on the desk | Target held | First call, then | Class | Can establish | Limits to carry |
|---|---|---|---|---|---|
| Which third parties does this page load or contact? | A page the investigator opened in their browser | `list_browser_targets`, then `inspect_web_page` or `observe_web_session` | The investigator drives | Page structure, scripts, and network requests during the attach window | Passive capture omits credential headers, storage values and raw bodies. Coverage is the attach window only. REA performed no action |
| What does the site do when a user clicks or searches? | A declared scenario | `capture_browser_scenario` (connect or launch mode) | Run | DOM, accessibility and network for the declared actions | Connect mode navigates the page first and can clear its state. Scenario records have no initiator stacks |
| What API sits behind a registry portal? (driver design) | A HAR the investigator saved from their own session | `inspect_web_network_capture` with `detail: "summary"`, then `inspect_analysis_view` kind `api-surface` (and `environment-manifest`) | Read | Request lines grouped by method, origin and path template, with record ordinals and observed query-parameter names | Templates and parameters are inferences. Nothing is replayed. Absence in unselected records is unknown. The API is then called only by a driver under its catalogue row, through a kickoff |
| Saved packet capture: who talked to whom? | A pcap | `inspect_pcap_capture` (summary), or `inspect_packet_fields` then `inspect_packet_capture` | Read | Endpoints, DNS, TLS SNI, protocol counts, selected fields | Reads the recording only. Page exhaustion is not network completeness. Needs tshark and capinfos |

## Apps and installed software

| Question on the desk | Target held | First call, then | Class | Can establish | Limits to carry |
|---|---|---|---|---|---|
| What does an Android app declare and contain? (permissions, SDKs, endpoints in code) | An APK from its store listing | `inspect_android_package`, then `search_android_classes`, `inspect_android_method`, `trace_android_references` | Read | Package identity, manifest declarations, classes, decompiled methods, incoming static references | Needs a JADX 0.7.1 MCP JAR and a JDK 17 or newer, separate installs. Reflection, dynamic loading and unresolved calls stay unknown. Decompiled text is not execution |
| App strings, locales, version facts | An APK | `decode_android_resources` | Read | Decoded manifest, string tables, locales, version | Needs a caller-supplied Apktool |
| What is inside an Electron or desktop JavaScript app? | An ASAR or extracted app directory | `analyze_javascript_application` with `detail: "summary"` | Read | Modules, imports, source maps, routes, IPC, native add-on links | Does not run the app. A module present is not a module executed |
| What is this installed program made of? | An installation directory | `inspect_desktop_application` | Read | Runtime candidates, supporting files, component markers, next probes | Bounded directory and header reads. Markers are candidates |
| Which vendor built this Windows binary? | A PE file | `inspect_pe_resources` | Read | Resource tree, version-info entries, icon references, with file ranges and hashes | Version-info strings are the builder's own claims, leads for entity resolution |
| Build provenance of a Go or Rust binary | An ELF, PE or thin Mach-O | `inspect_go_binary` or `inspect_rust_binary` | Read | Compiler version, module paths and versions, build settings, cargo-auditable crates | Missing metadata is null, not proof of another language. A rustc commit read from a path is an inference |
| Packaged Python or archive contents | A PyInstaller executable, ZIP, IPA, DMG | `open_binary`, then `inspect_artifact` (summary first) | Read | Member inventory with hashes, entry scripts, Python version | DMG inventory can mount through `hdiutil` on macOS |
| What does one native function do? | An executable or library | `open_binary`, then `analyze_function` | Read | Pseudocode, assembly, callers, callees, strings, references | Needs Ghidra, Hopper or IDA. Pseudocode is a decompiler's reconstruction. The engine parses hostile input with the user's rights |
| What changed between two releases? | Two held versions | `compare_artifacts`, `compare_application_versions`, `find_changed_behavior` | Read | Added, removed and changed members, functions, exports | Static differences are candidates, not proof of changed behavior. Scopes must match for an equality claim |

## Money, data and models

| Question on the desk | Target held | First call, then | Class | Can establish | Limits to carry |
|---|---|---|---|---|---|
| What does a contract in a money trail expose? | Deployed bytecode saved from the chain, raw or hex | `inspect_evm_interface` with `detail: "summary"` | Read | Dispatch selectors, byte offsets, inferred arguments and mutability | Offline: no chain lookup. Selectors and argument types are inferred candidates. Candidate coverage is not interface completeness. A proxy's bytecode shows the proxy, not the logic it delegates to |
| What does an obtained database hold? | A SQLite file and its sibling WAL | `inspect_sqlite_database`, schema first, then one table and selected columns | Read | Tables, columns, indexes, views, triggers, sampled rows | Row samples are unordered and can be truncated. Use a quiescent copy. Needs Node 24.15 or later inside REA |
| What does a model file declare? (the model-risk register work) | A GGUF or safetensors file | `inspect_model_artifact`, `hash: "full"` when identity matters | Read | Declared metadata, tensor names, types and totals | Declared architecture is not behavior. Header hashing leaves full-file identity unknown |
| What is in a device firmware image? | A firmware image | `inspect_firmware_regions`, then `extract_firmware` into a new directory | Read | Regions, extraction results, native-analysis handoffs | Needs Binwalk or Unblob on Linux. Extraction writes files, so the output directory is under `work/<job>/` |

## Always available inside a connected session

`binary_session` (availability, effect flags, catalog identity), `get_evidence_bundle` (reuse what is
retained), `inspect_analysis_view` (page a retained record), `record_unknown` (log an open question
with its supporting and contradicting evidence), `export_evidence_bundle` (write the session's record
to `work/<job>/evidence/` before closing), `close_binary`.
