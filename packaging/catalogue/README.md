# Latent Trace Financial OSINT: the catalogue server

<!-- mcp-name: org.latentrace/financial-osint -->

A local server that tells an AI client where a public record lives. Ask it for a company register, a sanctions list, a court docket or a lobbying disclosure, and it names the source, its custodian, how to reach it, what it costs, whether it takes an API key, the identifiers it joins on and its licence. It speaks the Model Context Protocol over stdio.

It holds no record and fetches none. A search that finds no row means the record is unchecked here, and it may still exist. The server opens no network connection, needs no key and writes no file. Your client sends its answers to the model it runs on, as it does with any tool's answer.

## Set it up

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then add this block to your client's settings and restart the client:

```json
{
  "mcpServers": {
    "latentrace-catalogue": {
      "command": "uvx",
      "args": ["--python", "3.13", "latentrace-financial-osint-mcp@0.2.10"]
    }
  }
}
```

VS Code's top-level key is `servers`. The [setup page](https://github.com/latentrace/financial-osint/blob/main/docs/catalogue_server.md) has the block for each client, the three tools and what the search can do.

## What this package is

This package is the catalogue server alone, with no dependency. The [Latent Trace toolkit](https://github.com/latentrace/financial-osint), which adds the method, the schema, the guardrails and the source drivers, installs from its GitHub release page and is not on PyPI.

Each release of this package is built by the toolkit's release workflow, and the same file is attached to the GitHub release. [SECURITY.md](https://github.com/latentrace/financial-osint/blob/main/SECURITY.md) says how to check it and how to report a vulnerability.

The code is under the Apache License 2.0. The two tables in `data/` are under CC BY 4.0, copyright 2026 Latent Trace. Check every source yourself: a route or a term can change after a row was reviewed.
