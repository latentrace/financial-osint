"""The catalogue's table and its closed lists, read by the server beside this file and by tools/data_catalogue.py.

One copy of each list: the tool that checks the table and the server that answers from it import the same names. The
module needs nothing outside the standard library and no other module of this repository, so the folder works under any
package name. The two tables sit in a `data` folder beside this file when the folder is packaged on its own, and in
docs/sources/ of the tree that holds it otherwise."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = HERE / "data" if (HERE / "data").is_dir() else HERE.parents[1] / "docs" / "sources"
CSV_PATH = SOURCES / "data_catalogue.csv"
CLIENTS_PATH = SOURCES / "catalogue_clients.csv"

# The columns a reader gets, in order. The private table's six ranking columns are not among them.
PUBLIC_FIELDS = ["id", "group", "source", "custodian", "url", "answers", "keys", "access", "cost", "api_key",
                 "coverage", "licence", "tier", "status", "reviewed"]

# Record classes, in the order of docs/Investigation_Records_Map.md, then the support layers.
GROUPS = [
    ("OFFL", "Officials, ethics and the revolving door"),
    ("CORP", "Corporate identity and control"),
    ("INFL", "Money toward influence"),
    ("GOVM", "Government money toward firms"),
    ("LEGAL", "Litigation, enforcement, sanctions and clemency"),
    ("XBRD", "Foreign registries, offshore data and foreign investment"),
    ("ASSET", "Assets and movement"),
    ("CHAIN", "Public ledgers, bridges and chain analytics"),
    ("LEGIS", "Legislative, regulatory and official publications"),
    ("NET", "Discovery layers, archives and research infrastructure"),
    ("SECT", "Sector adapters"),
]
GROUP_TITLES = dict(GROUPS)

STATUSES = {
    "tested-client": "a deterministic client in the repo with a test and a known-answer probe",
    "per-job": "reached by a script written for one job (a story or a known-answer probe), not yet a tested client",
    "connector": "a connector or MCP server available in session",
    "manual": "read by a person at a browser; the capture is hashed and held",
    "held": "key or account held, nothing wired to it yet",
    "reachable": "public and keyless, not yet used in a job",
    "candidate": "identified, not yet used or evaluated",
    "requested": "access applied for and not yet granted",
    "on-trigger": "evaluated and parked until a story needs it",
    "watch": "on a watchlist; do not start",
    "dropped": "evaluated and dropped",
    "closed": "no public source exists, by law or by design",
}
TIERS = {
    "A": "a primary record at its own custodian",
    "A-mirror": "a copy of primary records held by another host",
    "B": "an identified organization's data or reporting",
    "C": "aggregated or model-written; leads only",
    "n/a": "a tool or channel, not a record",
}
# The three facts a reader asks first. Each is a closed list. A cost or
# a key is the least a reader needs to get the record; `unverified` marks a fact no custodian page read
# so far settles, and is never a guess at the likely answer.
COSTS = {
    "free": "every route the row describes costs nothing",
    "free with limits": "free, under a cap or condition the row states: a daily or monthly quota, "
                        "non-commercial use only, or fees past a free allowance",
    "free and paid tiers": "a free route exists and more is sold: extracts, downloads, an API or a "
                           "higher tier",
    "paid": "no free route to the record",
    "varies": "one row for many custodians, whose terms differ",
    "closed": "no public route",
    "not applicable": "nothing to price: no source exists yet, or the source is declined and not read",
    "unverified": "not settled by the row or by the custodian's pages read so far",
}
API_KEYS = {
    "none": "no key and no account",
    "free key": "an API key the custodian issues at no charge",
    "paid key": "an API key sold with a plan or by the call",
    "account": "a sign-in, a membership or an approved application, and no API key",
    "varies": "one row for many custodians, whose terms differ",
    "not applicable": "nothing to reach: no source exists yet, or the source is declined and not read",
    "unverified": "the row names a key or an account, or may need one; whether it is free is not settled",
}
US = "United States"


def load(path=CSV_PATH):
    with open(path, "r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        rows = list(reader)
    return header, rows


def coverage_places(text):
    """The places one coverage cell names, a state as `United States: <state>`."""
    places = []
    for part in text.split("; "):
        if part.startswith(US + ": "):
            places += [f"{US}: {s}" for s in part[len(US) + 2:].split(", ")]
        else:
            places.append(part)
    return places
