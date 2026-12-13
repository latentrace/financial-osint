"""The catalogue server on the real public table: known answers with a bar, the kinds of absence, and the join to the drivers.

The same agent wrote these questions and this search, so the bar is a check that the search still does what it was built
to do, and no measure of how it does on a stranger's question. The two misses are gaps in the rows' own words. A synonym
table would hide them, so the server holds none, and its tool description tells a client to try other words."""
import csv
import re
import tomllib
from pathlib import Path

import pytest

from tools import data_catalogue
from wt.mcp_catalogue import server

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "catalogue_server.md"
TOP, BAR = 10, 9
KNOWN = [("owners of Cayman companies", "XBRD-14"),
         ("legal entity identifier", "CORP-03"),
         ("public company filings SEC", "CORP-01"),
         ("federal court docket", "LEGAL-02"),
         ("ultimate parents of a company", "CORP-03"),
         ("Delaware courts opinions", "LEGAL-19"),
         ("UK company directors", "XBRD-02"),
         ("campaign contributions", "INFL-02"),
         ("sanctions list", "LEGAL-04"),
         ("money given to federal candidates", "INFL-02"),
         ("foreign agents registered", "INFL-01")]


@pytest.fixture(scope="module")
def cat():
    return server.Catalogue.load()


def rank(catalogue, query, want):
    """Where a row sits among all that a query finds, 1 first; None when it finds no such row."""
    order = [r["id"] for r in catalogue.find_sources(query, limit=len(catalogue.rows))["rows"]]
    return order.index(want) + 1 if want in order else None


def test_the_known_answers_clear_the_bar(cat):
    ranks = {query: rank(cat, query, want) for query, want in KNOWN}
    hits = [query for query, r in ranks.items() if r is not None and r <= TOP]
    assert len(hits) >= BAR, ranks


@pytest.mark.parametrize("query,want", [("GLEIF", "CORP-03"), ("GLÉIF", "CORP-03")])
def test_a_spelling_with_or_without_its_marks_finds_the_row(cat, query, want):
    assert rank(cat, query, want) == 1


def test_a_word_no_row_holds_answers_none(cat):
    answer = cat.find_sources("Narnia")
    assert answer["match"] == "none" and answer["absence"] == server.NOT_HERE and answer["rows"] == []


def test_a_partial_hit_never_reads_as_a_find(cat):
    answer = cat.find_sources("Narnia land register")
    assert answer["match"] == "some" and answer["every_word"] == 0 and answer["absence"] == server.PARTIAL
    assert answer["total"] > 0


def test_the_closed_row_says_no_public_source_exists_from_either_tool(cat):
    row = cat.find_sources("owners of Cayman companies")["rows"][0]
    assert row["id"] == "XBRD-14" and row["status_meaning"] == data_catalogue.STATUSES["closed"]
    assert cat.get_source("XBRD-14")["status_meaning"] == data_catalogue.STATUSES["closed"]


def test_closed_holds_only_records_kept_from_the_public(cat):
    """A closed row tells a client's model that no public source exists, so a new one needs a person to read its cells."""
    assert sorted(r["id"] for r in cat.rows if r["status"] == "closed") == ["XBRD-12", "XBRD-13", "XBRD-14"]


@pytest.mark.parametrize("rid", ["NET-17", "NET-33", "NET-35"])
def test_a_service_declined_by_design_reads_as_dropped(cat, rid):
    row = cat.get_source(rid)
    assert row["status"] == "dropped" and row["status_meaning"] == data_catalogue.STATUSES["dropped"]
    assert row["access"].startswith("Declined by design")



def test_every_status_and_tier_on_the_table_has_a_meaning(cat):
    for row in cat.rows:
        assert data_catalogue.STATUSES.get(row["status"]), row["id"]
        assert data_catalogue.TIERS.get(row["tier"]), row["id"]


def test_the_table_is_the_fifteen_columns():
    header, rows = data_catalogue.load()
    assert header == data_catalogue.PUBLIC_FIELDS and len(header) == 15
    assert data_catalogue.validate(header, rows) == []


def test_a_blank_url_stays_blank(cat):
    blanks = [r for r in cat.rows if not r["url"]]
    assert blanks and cat.get_source(blanks[0]["id"])["url"] == ""


def test_each_client_row_names_a_driver_that_ships(cat):
    with open(ROOT / "docs" / "sources" / "catalogue_clients.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows
    for row in rows:
        assert row["id"] in cat.by_id, row["id"]
        assert (ROOT / "wt" / "sources" / row["driver"]).is_dir(), row["driver"]
    assert cat.get_source(rows[0]["id"])["client"]["driver"] == rows[0]["driver"]


def test_the_page_names_the_wheel_this_pyproject_builds():
    """A release moves the version, and the page's five blocks must move with it: four JSON and Codex's TOML."""
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    name, version = project["name"].replace("-", "_"), project["version"]
    address = "https://github.com/latentrace/financial-osint/releases/download/v%s/%s-%s-py3-none-any.whl" % (version, name, version)
    assert PAGE.read_text(encoding="utf-8").count(address) == 5


def test_the_page_gives_the_same_command_for_every_client():
    text = PAGE.read_text(encoding="utf-8")
    commands = re.findall(r'"command": "(\S+)",\s+"args": (\[[^\]]+\])', text)
    assert len(commands) == 4 and len(set(commands)) == 1
    assert commands[0][0] == "uvx" and '"lt", "mcp", "catalogue"' in commands[0][1]
