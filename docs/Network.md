# Network

Every host the toolkit contacts, grouped by what you do to make it. None of them is a Latent Trace service. `latentrace.org` is named in the package's metadata as the attribution, and no code path requests it. The lists come from reading the code on 2026-11-13 and 2026-11-16 and from the tests named. "What has been measured", at the end, says which of them a connection log has confirmed.

## What contacts nothing

- **The plugin's three hooks.** `hooks/run-hook.sh` starts `hooks/session_notice.py` or `hooks/commit_claim.py`, and `hooks/run-gate.sh` starts `hooks/injection_gate.py`. The three import only Python's `json`, `os`, `sys` and `importlib` and load two guard files by path, `tools/hooks/pretooluse_guard.py` and `tools/hooks/stop_commit_claim_guard.py`, which import no network module either.
- **Reading the demo graph.** `state.py` on `demo/data/` reads five CSV files.
- **The catalogue server.** `lt mcp catalogue` and the PyPI package `latentrace-financial-osint-mcp` run the same modules, `wt/mcp_catalogue`, which import no network module and nothing outside Python's standard library (`tests/test_mcp_catalogue.py::test_the_package_imports_no_network_module_and_nothing_third_party`).

A test in the maintainers' suite runs each of the three hooks, a read of the demo graph and the catalogue server under Python's audit hooks, and fails on any connection attempt or any new process. Its known answer is a planted lookup of `canary.invalid`, which it catches.

## Installing

| What you do | Host | What it receives | What checks it |
|---|---|---|---|
| Download the wheel | `github.com`, the release page of latentrace/financial-osint | your network address and a request for one file | `SHA256SUMS` and the provenance attestation, as [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) says |
| Add the plugin | `github.com`, the latentrace/financial-osint repository | a git fetch at the tag you name | TLS; the pin holds for as long as the tag is not moved |
| Install the wheel's dependencies | `pypi.org` and `files.pythonhosted.org` | package names and versions | the exact versions the wheel pins |
| Start the catalogue server from its PyPI package, with `uvx` | `pypi.org` and `files.pythonhosted.org`, on the first start | the package's name and version | the exact version the block names; the same file is on the release page, with its checksum and attestation |
| Install with uv on a machine that lacks Python 3.13 | `releases.astral.sh`, where uv fetches a Python build | a request for one file | uv's own handling of its download; the toolkit adds no check |

uv, pip, git, winget, Homebrew and your browser reach their own sources, which this page does not list beyond the row above.

## Running tools and settings

| What you do | Host | What it receives |
|---|---|---|
| `lt doctor` without `--online` | port 7687 on your own machine, to see whether a local graph database is listening (`tools/lt.py`) | a connection attempt and nothing else. It skips every check that would reach the vault (`tests/test_lt.py::test_online_resolution_is_skipped_offline_and_names_the_absent_online`) |
| `lt run`, or `lt doctor --online` | Bitwarden Secrets Manager, through the `bws` program, at the servers its own configuration names | your machine token. Secret names come back, and for `lt run` their values, which go to one command's environment, only the named ones under `--keys` (`tests/test_lt_run_keys.py`) |
| `orient.py` on macOS or Linux | your clone's `origin` remote, which for a fresh clone is the toolkit's repository on GitHub | a request for the default branch's head, then a fetch of that branch when your copy differs, with your own git credentials if the remote asks. On Windows it skips this step |
| The dossier build | `registry.npmjs.org`, or the registry your npm configuration names | a request for docx at the exact version 9.14.0, only when docx is not installed, with install scripts off (`tools/dossier_build/scripts/build_all.sh`) |
| `tools/web_capture.py capture <url>`, in a clone | the page you name and every host it loads from, opened by your own Chrome in a fresh profile with no cookies. The tool's own connections go to `127.0.0.1`, where that Chrome listens for the one capture | what any visit sends: your network address and Chrome's user agent. Each host name also goes to your machine's resolver, so a host with a private address is refused before Chrome reaches it (`tests/test_cdp_capture.py::test_a_host_other_than_127_0_0_1_is_refused_before_any_connection`, `tests/test_cdp_capture.py::test_a_private_host_is_refused_at_the_request_stage`) |

## Source drivers

A driver contacts its source only when you run it. Each request carries your network address and a user agent. The Aleph, CKAN, Connecticut SEEC, Esri, LittleSis and Wayback drivers send one that names the toolkit and the contact you set in `LT_CONTACT` (`wt/sources/_base/rawcache.py`), the EDGAR and Form ADV drivers send the one you set in `LT_SEC_UA`, the Sentinel-2 driver sends a generic name with no contact, and the other drivers send their HTTP library's default, which names neither. The query names whoever you are researching, so a source, or anyone who reads its logs, can learn who is looking up whom.

| Host | Run by | What it receives | Key |
|---|---|---|---|
| `aleph.occrp.org` | the Aleph driver and keyed search | query text | your Aleph key |
| `api.opensanctions.org` | the OpenSanctions screen | the names screened | your OpenSanctions key |
| `api.opencorporates.com` | the OpenCorporates driver, once you set its base URL | company names and numbers | your OpenCorporates key |
| `api.typesafe.ai` | the decide client | the question text | your TypeSafe key |
| `api.gleif.org` | the GLEIF driver | LEIs and names | none |
| `api.govinfo.gov`, `www.govinfo.gov` | the GovInfo driver | search terms | your api.data.gov key |
| `api.open.fec.gov` | the FEC driver | names | your api.data.gov key |
| `api.sam.gov` | the SAM driver | UEIs and names | your SAM key |
| `api.usaspending.gov` | the USAspending driver | recipient names and ids | none |
| `web.archive.org`, `archive.org`, and any web host a snapshot redirects to | the Wayback lookup and its apply step | the addresses you look up | none |
| `www.example.com` | the Wayback lookup's reachability check | one request to a reserved name | none |
| `caselaw.nationalarchives.gov.uk` | the UK Find Case Law driver | case and party search terms | none |
| `ckan.opendata.swiss`, `data.gov.ua` | the CKAN driver | search terms | none |
| `data.sec.gov`, `efts.sec.gov`, `www.sec.gov` | the EDGAR and Form ADV drivers | CIKs and names, with the name and address you set in `LT_SEC_UA`, without which the drivers refuse | none |
| `data.trade.gov` | the consolidated screening list download | one file request, no query | none |
| `sanctionslistservice.ofac.treas.gov`, `www.treasury.gov` | the OFAC list download | file requests, no query | none |
| `efile.fara.gov` | the FARA driver | registrant names and numbers | none |
| `escs.opm.gov`, `www.opm.gov` | the PLUM driver | one data download | none |
| `lda.gov`, `lda.senate.gov` | the LDA driver | registrant and client names | your key, where set |
| `littlesis.org` | the LittleSis driver | names | none |
| `portal.max.gov` | the SF 133 driver | file requests | none |
| `registry.faa.gov` | the FAA registry driver | one archive download | none |
| `search.mediacloud.org` | the Media Cloud driver | query text | your Media Cloud key |
| `sentinel-cogs.s3.us-west-2.amazonaws.com` | the Sentinel-2 driver | which 10 km blocks of which satellite pictures you read, and never the coordinates | none |
| `seec.ct.gov`, `data.ct.gov` | the Connecticut SEEC driver | names | none, or your app token |
| `www.courtlistener.com` | the CourtListener driver | case and party names | your CourtListener token |
| `www.ticaretsicil.gov.tr` | the Turkish gazette kit, which runs in your own signed-in browser | registry numbers and company names | your browser session |
| `pbcmaps.pbcgov.org` | the Esri layer driver, on that layer | map queries | none |

## What this page does not cover

Your AI client sends your questions, and what a skill reads, to its model provider, and the connectors and MCP servers you add reach their own hosts. The toolkit controls none of that.

## What has been measured

Reading the code finds the calls it makes, and a connection log finds the ones it misses. The candidate for release 0.2.0 was installed on 2026-11-21 in a disposable Linux environment, by an account with no credentials, under two logs. Releases 0.2.1 to 0.2.10 were installed the same way, 0.2.1 on 2026-12-03 and the other nine before they were tagged, and their logs showed what is listed below. Python's audit hooks logged each connection, name lookup and new process in every Python process that reads `PYTHONPATH`. A sample of the kernel's TCP table every 20 milliseconds covered everything else, the hooks among them. Each log caught a planted connection before its results were read.

- **Installing.** Building the wheel and installing it with uv reached `pypi.org`, `files.pythonhosted.org` and `releases.astral.sh`, and no other host. The wheel was a local file, so the download from the release page was not in the log.
- **The plugin's three hooks**, started the way `hooks/hooks.json` starts them, **a read of the demo graph**, and **the catalogue server** with each of its three tools called once: no connection and no name lookup.
- **`lt --help`, `lt source list`, `lt run` and `lt doctor`:** no connection leaving the machine. `lt run` refused, with no vault program and no token present. `lt doctor` tried port 7687 on the same machine, as the table above says, and started git three times.
- **No stage reached a Latent Trace host.**

Not measured: a live Claude Code session with the plugin loaded, any source driver, `lt doctor --online`, `orient.py`, the dossier build, the web capture, and any run on Windows or macOS. The sample can miss a connection shorter than its interval, and it reads TCP only. The maintainers' release records for 0.2.0 to 0.2.10 hold each command and what it showed.
