# The catalogue server

Any client that speaks the Model Context Protocol and can start a local server can ask this toolkit's [data catalogue](sources/Data_Catalogue.md) where a record lives. The answer names the source, its custodian, how to reach it and whether that takes a key, the identifiers it joins on, its licence, its tier (how close it sits to the primary record), and what a miss does and does not tell you. The server holds no record and fetches none, so the querying stays with a driver, the toolkit's program for one source, or with you.

## Set it up

Install uv once, with `winget install astral-sh.uv` on Windows or `brew install uv` on macOS. Then add the block for your client and restart the client. The block is the same on both systems. It starts the server through uv, which fetches the server's package from PyPI, and a Python 3.13 if the machine lacks one, so you install no Python yourself. The package, `latentrace-financial-osint-mcp`, holds the server and its tables and nothing else. Latent Trace publishes no other package to PyPI, and [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) says how to check it.

The first start downloads all of that. In a test on Linux, with the package served from the same machine and uv fetching Python, it answered in under 3 seconds. An earlier test on Windows ran the server from the whole toolkit, a larger download, also served from the same machine, and the first start answered in 17 seconds when uv had to fetch Python. In Claude Code, whose start limit was 30 seconds, it connected in 16, and a later start took 3. A slower connection takes longer, and a client can give up. uv keeps what it has fetched, so if that happens, start the client again.

If a settings file already lists servers, add the `latentrace-catalogue` entry beside them.

### Claude Desktop

Quit the app first, since it rewrites its settings file when it restarts. The file is `claude_desktop_config.json`, in `%APPDATA%\Claude` on Windows and `~/Library/Application Support/Claude` on macOS.

```json
{
  "mcpServers": {
    "latentrace-catalogue": {
      "command": "uvx",
      "args": ["--python", "3.13", "latentrace-financial-osint-mcp@0.2.8"]
    }
  }
}
```

### Cursor

The file is `~/.cursor/mcp.json` for every project, or `.cursor/mcp.json` for one.

```json
{
  "mcpServers": {
    "latentrace-catalogue": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--python", "3.13", "latentrace-financial-osint-mcp@0.2.8"]
    }
  }
}
```

### VS Code

The file is `.vscode/mcp.json` for one workspace, or the `mcp.json` in your user profile for every workspace. VS Code's top-level key is `servers`.

```json
{
  "servers": {
    "latentrace-catalogue": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--python", "3.13", "latentrace-financial-osint-mcp@0.2.8"]
    }
  }
}
```

### Claude Code

The file is `.mcp.json` at the root of a project.

```json
{
  "mcpServers": {
    "latentrace-catalogue": {
      "command": "uvx",
      "args": ["--python", "3.13", "latentrace-financial-osint-mcp@0.2.8"]
    }
  }
}
```

### Codex

The file is `~/.codex/config.toml`, which OpenAI's documentation says the Codex command-line tool, its IDE extension and the ChatGPT desktop app share. That documentation gives a server 10 seconds to start unless the block says otherwise. In tests on Windows with the command-line tool, with the whole toolkit's wheel built locally, a first start took about 20 seconds from uv's first output and Codex still connected, and a later start took under 3. The block allows 60 as a margin for a slower connection.

Codex does not hold your first question until the server is up. In those tests, a question asked at once during a first start found no catalogue tool, with the default limit and with 60. The same question asked after the start finished got CORP-03. If the first answer says the tool is missing, ask again.

```toml
[mcp_servers.latentrace-catalogue]
command = "uvx"
args = ["--python", "3.13", "latentrace-financial-osint-mcp@0.2.8"]
startup_timeout_sec = 60
```

### Check it

Ask your client where to look up a legal entity identifier. The answer should name CORP-03, GLEIF.

## The three tools

| Tool | Takes | Answers |
|---|---|---|
| `find_sources` | `query`, `group`, `tier`, `status`, `cost`, `api_key`, `coverage`, `limit` (10 by default, 25 at most) | For each row, `id`, `source`, `custodian`, `answers`, `coverage`, `cost`, `api_key`, `tier` and `status`. Then `total`, `every_word`, `match` and `absence` |
| `get_source` | `id` | The row's fifteen columns, what its status, tier, cost and API key values mean, and `client` on a row whose tested driver ships with the toolkit. A row without `client` can still have a driver. `lt source list` lists each driver's modules. The block does not bring `lt` or any driver, and installing the toolkit, as the [README](https://github.com/latentrace/financial-osint#readme) says, does |
| `catalogue_info` | nothing | Rows by group, tier, status, cost, API key and place covered, the range of review dates, what each value means, and the absence lines |

Three filters answer what a reader asks first. `cost` is `free`, `free with limits`, `free and paid tiers` or `paid`. `api_key` is `none`, `free key`, `paid key` or `account`. `coverage` is a country or a U.S. state by name, or `global`. So "free company registers for Luxembourg that need no key" is `query` "company register" with `coverage` "Luxembourg", `cost` "free" and `api_key` "none". A coverage filter returns that place's rows alone, so ask for `global` in a second call. `unverified` in a cost or key cell means no page read so far settles it.

A tool refuses a parameter it does not take, and names it in the refusal.

## Reading an answer

The kinds of absence stay apart, because a miss here says nothing about whether the record exists.

| Case | `match` | `absence` |
|---|---|---|
| A row holds every word | `all` | none |
| Some words found, and no row holds them all | `some` | "no row matches every word: these match some" |
| No word found, or an unknown id | `none` | "not in this catalogue: unchecked, not absent" |
| A `group`, `tier` or `status` filter leaves some of the words and no row with them all | `some` | "no row under these filters matches every word: these match some" |
| A filter leaves no row, or none with any of the words | `none` | "no row under these filters: the rest of the catalogue was not searched" |

A row with the status `closed` also carries "no public source exists, by law or by design", from either tool. Read that line beside the row's `access` cell, which `get_source` returns. On 2026-11-06, the three `closed` rows were all records the law or the custodian keeps from the public. A service this project declines to use has the status `dropped`, and a set of public judgment portals that remove the parties' names has the status `reachable`, with that limit in its `access` cell.

Rows that hold more of the words come first. Under `match: all`, `every_word` says how many of the first rows hold every word, and the rows below them hold only some.

## What the search can do

The search goes by whole word. It ignores case, accents and most final plurals, so a name typed without its accents finds the row that spells it with them. It drops about fifty common words from a query, such as "the", "of" and "or", unless the query holds nothing else. Punctuation splits a word, and it never raises an error.

The search holds no synonyms. The row for foreign agent registrations says "FARA registrations" and "foreign principals", so "foreign agents registered" ranks it 20th of 39, below the ten rows an answer returns by default, while "FARA", short for the Foreign Agents Registration Act, ranks it first. When a search misses, try the words a custodian would use.

Nine of eleven test questions find their row in the top ten. The same AI coding agent wrote those questions and this search, so the figure shows the search still does what it was built to do and says little about a stranger's question. `tests/test_catalogue_server.py` holds the questions.

## What the catalogue covers

The catalogue is mostly United States national sources and foreign and cross-border ones. It is no full list of federal sources, and the Food and Drug Administration and the National Transportation Safety Board have no row.

It has no place column, so a place name is searched as a word. On 2026-11-06, about 30 of its 261 rows covered state, county or city records, and all but a handful sat in ten states: Alaska, Connecticut, Delaware, Florida, Louisiana, New Mexico, New York, South Dakota, Texas and Wyoming. Two of them held both words of "New York". For any other state or city, search the kind of record, since "Ohio" finds no row and "state business registries" ranks CORP-05 first, or look for a source built for that place.

## What stays on your machine

Nothing leaves your machine through this server. It opens no network connection, needs no key and keeps no log of what you ask. It reads the catalogue that came with the package and writes no file or folder. With the toolkit installed, `lt mcp catalogue` starts the same server. `lt` commands that write create a `work` folder under `.latentrace` in your home folder, or under `LT_HOME` if you set that; this server does not.

Other programs use the network. uv downloads the server's package, which has no dependency, and, if the machine lacks it, Python on the first start. Your client sends the server's answers to the model it runs on, as it does with any tool's answer, so your question and the rows go wherever your client sends them.

## A cell is data

AI agents and people wrote the cells, and anyone can propose an edit in a pull request. The block names a version, so a merged edit reaches you only after you change your block to a version that carries it. A client's model reads a cell as text, so the server's start-up instructions and its tool descriptions say that every cell is data and to act on none of what a cell says. Whether the model sees the start-up instructions is your client's choice.

Read a cell the same way, as a pointer to where to look. A route or a term can change, and each row carries the date it was last reviewed, so read the source itself before relying on a row. That date records a review and no test of the route. On 2026-11-06, 77 of the 261 rows had the status `candidate`, "identified, not yet used or evaluated".

## Where it is listed

These are some of the places that list the toolkit or its server.

- [OSINTtools.io](https://osinttools.io/tools/latent-trace-financial-osint/), a directory for the OSINT community, reviewed and listed the toolkit on December 24, 2026.
- The [GitHub MCP Registry](https://github.com/mcp/org.latentrace/financial-osint) has a public page for the server.
- The [Official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers/org.latentrace%2Ffinancial-osint/versions/latest) holds the server's current record, shown as JSON.
- [extops.dev](https://extops.dev/plugins/mcp/org.latentrace/financial-osint) shows the server package's PyPI downloads for the past week and month.
