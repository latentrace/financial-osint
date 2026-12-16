# Source: Media Cloud: operator guide and Latent Trace assessment

> Code: `wt/sources/mediacloud/`. Catalogue row: `NET-19` in `docs/sources/data_catalogue.csv`.
> Tests:
> private, offline, over frozen fixtures. Built 2026-10-03 and 2026-10-04, after a Northeastern poster that used Media
> Cloud to compare national and state coverage of AI data centers.

## What it is

Media Cloud is an open-source archive of online news. It ingests stories from curated sources
and groups the sources into collections by place: a national collection for each country
("Russian Federation - National", 242 sources) and state or region collections beneath it
("Moskva, Russia - State & Local", "Delaware, United States - State & Local"). The live directory
on 2026-10-03 held 247 collections with "- National" in the name. Each source record carries a
publication country (ISO alpha-3), a state and a primary language when the directory has them,
and often it does not.

Search runs over story text, but the API returns metadata only: the outlet, the URL, the title,
the language, the publication and indexing dates. The text stays with the outlet.

## What it yields, by tier

- **Counts, timelines, term lists, language and outlet mixes** are Media Cloud's measurement of
  its own collections. Cite one with the query, the collection, the window and the run date
  ("Media Cloud, <collection>, <start> to <end>, run <date>: <n>
  stories"). They support a statement about coverage in the indexed sources. They say nothing
  about the underlying facts.
- **A story** is a lead (Tier C as returned). It becomes [Secondary] only after it is read at the
  outlet, with byline and date, which makes it a Tier B report of what was reported.
- Nothing from Media Cloud reaches `data/*.csv` except through a kickoff, and then as a
  documents row for the outlet's article, never for the search.

## Access

REST JSON at `https://search.mediacloud.org/api/`, keyed. Shapes were read live on 2026-10-03
(server version 3.1.16) and match the official Python client (`mediacloud` 5.1.0). This driver
does not install that client; it uses stdlib `urllib` through `wt/sources/_base/rawcache.py`.

- Search (platform `onlinenews-mediacloud`): `search/total-count`, `count-over-time`,
  `story-list` (paged on `pagination_token`), `story`, `languages`, `words`, `sources`.
- Directory (platform `online_news`): `sources/collections/`, `sources/sources/`, by name, by
  collection, paged on `offset`.
- Account: `auth/profile` (groups and the weekly quota), `search/api-params` (the search rate).

Key: the account token, `MEDIACLOUD_API_KEY`, read through `wt.graphdb._env` and sent as
`Authorization: Token ...`, so it never rides in a URL. A missing or refused token is a
KEY-STOP (exit 4).

Limits, as the server reported them: **two searches a minute** and **10,000 searches a week**.
Directory calls fall outside both. The driver spaces searches 31 seconds apart and backs a 429
off a full window, so a run over N collections with K pulls each takes about N x (1 + K) / 2
minutes. `--profile` prints the week's use.

    py -3.13 -m wt.sources.mediacloud.run_mediacloud --probe        # key + egress + known answer
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --profile      # quota and rate
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --directory "Cayman"
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --sources <source id>
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --variants "<Cyrillic form>" <Latin form> <second Latin form> --yo \
        --cs ru-national uk-national us-national \
        --start 2025-01-01 --end 2026-09-30 --with words,languages
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --anchor <node id> --surnames \
        --variants "<Cyrillic form>" --yo --ru-cases --cs ru-national us-national \
        --start 2025-01-01 --end 2026-09-30          # names and aliases from the canon projection
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --plan plan.csv \
        --start 2024-01-01 --end 2026-09-30 --with words   # one row per jurisdiction and language
    py -3.13 -m wt.sources.mediacloud.run_mediacloud ... --fetch-only     # keep the raw cache
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --from-raw <dir> ... # replay, no key
    py -3.13 -m wt.sources.mediacloud.run_mediacloud --resolve-demo       # fixture cache

`--cs` takes numeric collection ids or the aliases in `JURISDICTIONS` (`run_mediacloud.py`):
`us-national`, `us-state-local`, state aliases (`us-de`, `us-fl`, `us-nm`,
`us-nv`, `us-ny`, `us-sd`, `us-tx`, `us-va`, `us-wy`), and national collections for a set of countries. Any other place is one
`--directory` call away.

`--anchor` reads a canon node's name and aliases from the SQLite projection (`work/canon.db`,
built by `wt.sqlite_export`) through its read-only handle. Canon aliases are mostly romanized,
so native-script forms still come from the records, added
with `--variants`. `--plan` takes a CSV of `label,collection,query` rows, one search each, which
is how a jurisdiction gets the spellings of its own languages. A row whose query the server refuses (HTTP 400) is
flagged QUERY-REFUSED and the run goes on; a refused key or a blocked host still stops it.

Each collection is searched on its own, so its count keeps its own denominator. Output lands in
`work/mediacloud/<job>/`: `compare.csv` (matching stories, the collection's total for the window,
matches per million, a flag), and per pull `stories.csv` with `leads.csv`, `timeline.csv`,
`languages.csv`, `words.csv`, `attention.csv`, plus `search_log.csv`, `RUN_DIGEST.md` and a sha256
manifest.

The known-answer probe is one story-list call: a surname in a national collection on a given date
must return a story you already hold. A miss voids the run.

## Read before reporting a count

Each of these was measured on 2026-10-03 or 2026-10-04.

1. **A zero can be structural.** The Mongolia national collection holds seven sources, most of
   them dead feeds (one last published in 2010, another in 2013), and it returned 0 matches out
   of 0 stories for 2025 to 2026. The driver flags a collection with no stories in the window as
   NO-COVERAGE and logs it as structural. A `zero` flag (stories exist, none match) is a
   hypothesis until every spelling has been tried.
2. **The index does not fold letters.** In the Russian national collection the surname spelled
   with ё matched 198 stories, spelled with е matched 523, and the two together 714. A search on
   the "correct" spelling alone would have missed 72 percent. `--yo` adds the е form of any ё
   form, and every other variant has to be listed.
3. **It does not translate or transliterate.** Each romanization and each script is a separate
   search. The spellings come from the registry's own printing, canon aliases, passport
   romanizations and what the press uses (the `languages` and `words` pulls show it).
4. **It does not stem, and a wildcard over-matches.** Russian surnames decline. The genitive
   forms are separate searches. With the five masculine case forms in both spellings
   (`--ru-cases --yo`), the nominative alone missed a quarter of one surname's matches in the Russian
   national collection and more than a third in a second one. A wildcard on the stem matched thousands,
   mostly an unrelated adjective, so it is no substitute. The genitive is also the feminine nominative,
   so a hit can be a woman of that name, and the story is read before it counts.
5. **Coverage per collection is uneven and changes over time.** The Cayman Islands collection
   has 12 sources and the Texas state collection 593; a daily timeline's `total_count` moves
   with ingestion. Compare matches per million, never raw counts, and read the denominator
   column before the numerator. `vitals.mediacloud.org` reports ingestion health.
6. **Directory metadata has gaps.** A source record can carry a language and no country, and
   some carry neither. A blank stays blank in `sources.csv`.
7. **The outlet-attention endpoint rejects `limit`.** `search/sources` returned HTTP 400 with a
   server-side TypeError when `limit` was sent (2026-10-03); the client never sends it.
8. **The `language:` filter is documented but not yet shown to work here.** Media Cloud's query
   guide lists `language:en` (ISO 639-1 codes). A query and the same query with `AND language:en` both
   returned 3 in one collection, which cannot tell. Test it on a query with a
   mixed-language result before relying on it. The same guide lists fuzzy matching (`name~`),
   proximity (`"first last"~5`) and a title field (`article_title:`), none tried yet; fuzzy
   matching could catch romanization drift, and it will pull in namesakes too.

## Terms of use (read 2026-10-04, ledgered as NET-19)

The terms in force since 16 May 2023 allow any lawful use and name academic, nonprofit and
journalistic research as the platform's purpose (2.1). Aggregated outputs, meaning the counts,
related-word lists and charts, may be used, reproduced, distributed and displayed, with
attribution recommended but not required (2.2), so a `compare.csv` table or a term list can go to
a partner as it stands; attribute Media Cloud anyway. Media Cloud grants nothing in the stories
themselves (2.3): reading, holding or quoting an article follows the outlet's own terms.
Automation is fine within the API limits, and a second account to get round them is barred (2.4).
The FAQ gives 4,000 requests a week as the default quota; one account's profile reported 10,000.
