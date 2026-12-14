# Connectors: the measured state, and a page behind a bot check

Read this before the first connector call of a web job, and before reaching for a page that Firecrawl
and Tavily could not read.

## Connector state

**Connector state, measured 2026-09-26.** Re-verify it at the
start of every web job by listing the session's tools (in Claude Code, one ToolSearch); this block is a snapshot, not a guarantee.
- **Exa**: `web_search_exa` (`query` plus `objective`; `category:company`, `category:people`),
  `web_fetch_exa` (batched URLs), `agent_run` (a long-running vendor agent). Known-answer
  probes passed, and the fetch reached a state legislature's page a sandbox's egress proxy refused. Plan
  and meter unverified.
- **Firecrawl**: `firecrawl_scrape` is exposed here (it was search-only on 2026-09-04; one page
  returned 200 for 1 credit), plus search, `find_tools` (the Alexandria catalogue), and
  developer and research search. Not exposed here: map, crawl, extract, agent, monitor.
- **Tavily**: search, extract, map, crawl, research. `tavily_extract` rate-limited (429) after
  about ten rapid calls and failed on scanned PDFs; pace to a few calls a minute and batch URLs
  per call.

## A page behind a bot check

- **Read what came back before calling it a capture.** A challenge or login page is a 200 too,
  and a register page may render its first page of results only.
- **A bot check or CAPTCHA closes the route to a machine.** The page is unread, never a zero. Look
  for the custodian's bulk-download page, its documented API or a public GET, or have the
  investigator read the page by hand in their own browser.
