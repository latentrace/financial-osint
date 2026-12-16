"""Canaries for tools/data_catalogue.py: the ranking rules reject a
row whose priority contradicts its status, value or queue; the render sorts by priority, then
queue, then value; and the committed catalogue passes the rules and matches a fresh render.
Rule and sort canaries use inline rows only; no live data (the catalogue CSV is not canon).

--claim-check reports an id that two open branches added for
different sources. Its known-answer cases are frozen snapshots under tests/fixtures/catalogue_claims/
(the id and source columns of the real branches, see the README there); the git reader runs on a
throwaway repository built here, never on this one."""
import csv
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "catalogue_claims"


def _dc():
    spec = importlib.util.spec_from_file_location("data_catalogue", ROOT / "tools" / "data_catalogue.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _row(**kw):
    base = {"id": "CORP-01", "group": "CORP", "source": "Registry", "custodian": "Agency",
            "url": "", "answers": "Who owns it.", "keys": "", "access": "Keyless API.",
            "cost": "free", "api_key": "none", "coverage": "United States",
            "licence": "", "tier": "A", "status": "tested-client", "value": "H",
            "effort": "S", "priority": "P1", "queue": "", "next_step": "Keep.", "evidence": "",
            "reviewed": "2026-09-30"}
    base.update(kw)
    if base["status"] == "closed" and "cost" not in kw:
        base["cost"] = "closed"
    return base


def _problems(*rows):
    dc = _dc()
    return dc.validate(dc.FIELDS, list(rows))


def test_a_consistent_row_passes():
    assert _problems(_row()) == []


def test_p1_requires_a_live_source_of_high_value():
    assert any("P1 needs" in p for p in _problems(_row(status="candidate")))
    assert any("P1 needs" in p for p in _problems(_row(value="M")))


def test_p2_requires_a_queue_position_and_access_in_hand():
    probs = _problems(_row(status="candidate", priority="P2"))
    assert any("queue position" in p for p in probs)
    probs = _problems(_row(status="requested", priority="P2", queue="1"))
    assert any("access in hand" in p for p in probs)


def test_queue_positions_are_unique_and_only_on_p2():
    a = _row(id="CORP-01", status="candidate", priority="P2", queue="1")
    b = _row(id="CORP-02", status="candidate", priority="P2", queue="1")
    assert any("already used" in p for p in _problems(a, b))
    assert any("only P2" in p for p in _problems(_row(queue="3")))


def test_closed_dropped_and_low_value_rows_sit_in_p4():
    assert any("belongs in P4" in p for p in _problems(_row(status="closed", priority="P3")))
    assert any("value L" in p for p in _problems(_row(status="candidate", value="L",
                                                        priority="P3")))
    assert _problems(_row(status="closed", value="M", priority="P4")) == []


def test_ids_match_their_group_and_are_unique():
    assert any("prefix" in p for p in _problems(_row(id="INFL-01")))
    assert any("duplicate" in p for p in _problems(_row(), _row()))


def test_per_job_covers_a_known_answer_probe_and_counts_as_live():
    # a source a probe's script reads, its capture held, is
    # per-job and live, not reachable ("not yet used in a job"); LEGAL-49 was the case.
    dc = _dc()
    assert "per-job" in dc.LIVE
    assert "known-answer probe" in dc.STATUSES["per-job"]
    assert _problems(_row(status="per-job", priority="P2", queue="1")) == []


def test_unknown_vocabulary_is_named():
    probs = _problems(_row(status="live", tier="Z"))
    assert any("status 'live'" in p for p in probs)
    assert any("tier 'Z'" in p for p in probs)


def test_render_sorts_by_priority_then_queue_then_value():
    dc = _dc()
    rows = [
        _row(id="CORP-01", source="Zeta", status="candidate", value="M", priority="P3"),
        _row(id="CORP-02", source="Beta", status="candidate", priority="P2", queue="2"),
        _row(id="CORP-03", source="Alpha", status="candidate", priority="P2", queue="1"),
        _row(id="CORP-04", source="Omega"),
    ]
    section = dc.render(rows).split("## Corporate identity and control", 1)[1]
    order = [section.index(f"| {i} |") for i in ("CORP-04", "CORP-03", "CORP-02", "CORP-01")]
    assert order == sorted(order)


def test_the_committed_catalogue_passes_the_rules():
    dc = _dc()
    header, rows = dc.load()
    assert dc.validate(header, rows) == []


def test_the_committed_markdown_matches_a_fresh_render():
    dc = _dc()
    _, rows = dc.load()
    assert dc.MD_PATH.read_text(encoding="utf-8") == dc.render(rows), \
        "run python3 tools/data_catalogue.py after editing docs/sources/data_catalogue.csv"


# --- --claim-check: an id two open branches added for different sources ---------------------------

def _snap(name):
    return _dc().rows_from_text((FIXTURES / name).read_text(encoding="utf-8"))


def _claims(dc, **snapshots):
    """{label: {id: source}} of the rows each frozen snapshot added over the 4a213a7 base."""
    base = _snap("main_4a213a7.csv")
    return {label: dc.added_rows(base, _snap(name)) for label, name in snapshots.items()}


def _collisions(conflicts):
    return {c["id"]: {label for label, _ in c["claimants"]} for c in conflicts}


def test_an_added_row_is_an_id_the_base_lacks():
    dc = _dc()
    base = [_row(id="NET-01", source="Archive"), _row(id="NET-02", source="Index")]
    branch = [_row(id="NET-01", source="Archive, renamed"), _row(id="NET-02", source="Index"),
              _row(id="NET-03", source="New")]
    assert dc.added_rows(base, branch) == {"NET-03": "New"}


def test_two_branches_that_add_one_id_for_different_sources_collide():
    dc = _dc()
    claims = {"claude/a": {"NET-02": "Alpha", "NET-03": "Gamma"}, "claude/b": {"NET-02": "Beta"}}
    found = dc.claim_conflicts(claims)
    assert [c["id"] for c in found] == ["NET-02"]
    assert found[0]["claimants"] == [("claude/a", "Alpha"), ("claude/b", "Beta")]


def test_one_source_under_one_id_is_not_a_collision():
    # a stacked branch carries its parent's row; spacing and case in a source name do not make two sources
    dc = _dc()
    claims = {"claude/a": {"NET-04": "Delta  Index"}, "claude/b": {"NET-04": "delta index"}}
    assert dc.claim_conflicts(claims) == []


def test_an_id_the_base_took_for_another_source_collides_with_the_branch_that_adds_it():
    dc = _dc()
    claims = {"claude/late": {"NET-05": "Late"}, "claude/landed": {"NET-09": "Landed"}}
    base = {"NET-05": "Echo", "NET-09": "Landed"}
    found = dc.claim_conflicts(claims, base, base_label="origin/main")
    assert [c["id"] for c in found] == ["NET-05"]         # NET-09 is the same row on both sides: landed
    assert found[0]["claimants"] == [("origin/main", "Echo"), ("claude/late", "Late")]


def test_a_row_that_landed_under_another_id_is_not_a_claim():
    # The landed-branch case: claude/example-landed-pass2
    # was squash-merged and its branch kept. Its tip still says GOVM-91 for the procurement row, which
    # main carries as GOVM-92 (GOVM-91 is an import-tables row from another job). Not a collision.
    dc = _dc()
    eia = "An energy agency's import tables"
    zakupki = "A procurement portal and its buyers' own portals"
    base = {"GOVM-91": eia, "GOVM-92": zakupki, "LEGAL-91": "A court system's case search"}
    stale = {"GOVM-91": zakupki, "LEGAL-91": "A court system's case search"}
    assert dc.claim_conflicts({"claude/example-landed": stale}, base, "origin/main") == []
    assert dc.pending_claims({"claude/example-landed": stale, "claude/open": {"NET-30": "New"}}, base) == {
        "claude/open": {"NET-30": "New"}}
    # a different source on the same id is still a collision: only a source main holds counts as landed
    assert [c["id"] for c in dc.claim_conflicts({"claude/open": {"GOVM-91": "Something new"}}, base)] == ["GOVM-91"]
    report = "\n".join(dc.claim_report({"claude/example-landed": stale}, base, "origin/main", considered=1))
    assert "claude/example-landed" not in report and "no collision" in report


def test_next_free_ids_stand_above_the_base_and_every_open_claim():
    dc = _dc()
    nxt = dc.next_free({"NET-28": "x", "LEGAL-50": "y"}, {"claude/a": {"NET-30": "z"}})
    assert nxt["NET"] == "NET-31" and nxt["LEGAL"] == "LEGAL-51" and nxt["CORP"] == "CORP-01"


def test_two_frozen_snapshots_that_share_an_added_id_are_reported():
    # PR 295 (ckan-mcp-recon) and PR 296 (media-meta), as pushed on 2026-10-21: both add NET-28 and NET-29
    dc = _dc()
    claims = _claims(dc, ckan="pr295_a3f82cd.csv", media="pr296_b0ac0ca.csv")
    assert set(claims["ckan"]) == {"NET-28", "NET-29", "XBRD-57"}
    found = {c["id"]: dict(c["claimants"]) for c in dc.claim_conflicts(claims)}
    assert set(found) == {"NET-28", "NET-29"}
    assert found["NET-28"]["ckan"].startswith("CKAN open-data portals")
    assert found["NET-28"]["media"].startswith("Embedded media metadata")


def test_the_real_2026_10_21_collisions_would_have_been_reported():
    """The known answer. Open on 2026-10-21 from origin/main 4a213a7: PR 291 and PR 293 (as first pushed,
    7a4d6bb) both took LEGAL-47, PR 294 (as first pushed, 5375925) took LEGAL-47 and NET-28 to NET-36, PR 295
    and PR 296 both took NET-28 and NET-29. Each of 293 and 294 renumbered by hand afterward."""
    dc = _dc()
    claims = _claims(dc, pr291="pr291_c8ef526.csv", pr293="pr293_7a4d6bb.csv", pr294="pr294_5375925.csv",
                     pr295="pr295_a3f82cd.csv", pr296="pr296_b0ac0ca.csv")
    found = _collisions(dc.claim_conflicts(claims))
    assert found == {"LEGAL-47": {"pr291", "pr293", "pr294"},
                     "NET-28": {"pr294", "pr295", "pr296"},
                     "NET-29": {"pr294", "pr295", "pr296"}}
    # the pairs as first reported, with 294 left out
    pair = lambda *keys: _collisions(dc.claim_conflicts({k: claims[k] for k in keys}))  # noqa
    assert pair("pr291", "pr293") == {"LEGAL-47": {"pr291", "pr293"}}
    assert pair("pr295", "pr296") == {"NET-28": {"pr295", "pr296"}, "NET-29": {"pr295", "pr296"}}
    # the probe cuts both ways: ids only one branch took (LEGAL-48 and LEGAL-49 from 293, XBRD-57,
    # NET-30 to NET-36) are not reported, and branches that took different ids are clean together
    assert dc.claim_conflicts({k: claims[k] for k in ("pr291", "pr295")}) == []
    # 293 took LEGAL-47 to LEGAL-49 and 294 took NET-28 to NET-36, so the next ids stand above those
    assert dc.next_free(_snap_ids("main_4a213a7.csv"), claims) == {
        **dc.next_free({}, {}), "LEGAL": "LEGAL-50", "NET": "NET-37", "XBRD": "XBRD-58"}


def _snap_ids(name):
    return _dc().id_sources(_snap(name))


def test_the_report_names_each_collision_with_both_sources_and_prints_ascii():
    dc = _dc()
    claims = _claims(dc, pr295="pr295_a3f82cd.csv", pr296="pr296_b0ac0ca.csv")
    claims["pr296"]["NET-29"] = "InVID – WeVerify plugin"            # a dash that is not ASCII
    lines = dc.claim_report(claims, _snap_ids("main_4a213a7.csv"), "origin/main", considered=5)
    text = "\n".join(lines)
    assert "COLLISION NET-28" in text and "COLLISION NET-29" in text and "COLLISION XBRD" not in text
    assert "pr295: CKAN open-data portals" in text and "pr296: Embedded media metadata" in text
    assert "2 collision(s)" in text and "next id" in text and "NET-30" in text
    assert all(ord(ch) < 128 for ch in text)
    clean = "\n".join(dc.claim_report({"pr295": claims["pr295"]}, {}, "origin/main", considered=5))
    assert "no collision" in clean and "COLLISION" not in clean


def test_a_header_without_id_and_source_is_not_a_catalogue():
    dc = _dc()
    with pytest.raises(ValueError):
        dc.rows_from_text("<<<<<<< HEAD\nid,source\n")


needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not on PATH")


def _git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def _clone(tmp_path, origin, name):
    path = tmp_path / name
    _git("clone", str(origin), str(path), cwd=tmp_path)
    for k, v in (("user.email", "t@example.org"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git("config", k, v, cwd=path)
    return path


def _write_catalogue(dc, clone, extra):
    path = clone / "docs" / "sources" / "data_catalogue.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [_row(id="CORP-01", group="CORP", source="Registry"),
            _row(id="NET-01", group="NET", source="Archive")] + [
        _row(id=i, group=i.split("-")[0], source=s) for i, s in extra]
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=dc.FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _push_branch(dc, clone, name, extra, text=None):
    _git("checkout", "-b", name, "origin/main", cwd=clone)
    if text is None:
        _write_catalogue(dc, clone, extra)
    else:
        (clone / "docs" / "sources" / "data_catalogue.csv").write_text(text, encoding="utf-8")
    (clone / f"{name.split('/')[-1]}.md").write_text("x\n", encoding="utf-8")
    _git("add", "-A", cwd=clone)
    _git("commit", "-m", name, cwd=clone)
    _git("push", "origin", name, cwd=clone)


def _build_origin_with_branches(tmp_path):
    dc = _dc()
    origin = tmp_path / "origin.git"
    _git("init", "--bare", "-b", "main", str(origin), cwd=tmp_path)
    clone = _clone(tmp_path, origin, "clone")
    _write_catalogue(dc, clone, [])
    _git("add", "-A", cwd=clone)
    _git("commit", "-m", "base", cwd=clone)
    _git("push", "origin", "HEAD:main", cwd=clone)
    _git("fetch", "origin", cwd=clone)
    _push_branch(dc, clone, "claude/a", [("NET-02", "Alpha"), ("NET-03", "Gamma")])
    _push_branch(dc, clone, "claude/b", [("NET-02", "Beta"), ("NET-04", "Delta")])
    _push_branch(dc, clone, "claude/c", [("NET-04", "Delta")])             # a copy of b's row: one source
    _push_branch(dc, clone, "claude/late", [("NET-05", "Late")])
    _push_branch(dc, clone, "claude/landed", [("NET-09", "Landed")])
    _push_branch(dc, clone, "claude/broken", [], text="<<<<<<< HEAD\nid,source\n")
    _git("checkout", "-b", "claude/docs-only", "origin/main", cwd=clone)
    (clone / "n.md").write_text("n\n", encoding="utf-8")
    _git("add", "-A", cwd=clone)
    _git("commit", "-m", "docs only", cwd=clone)
    _git("push", "origin", "claude/docs-only", cwd=clone)
    # this checkout: its pushed branch holds a row it has since renumbered, so the stale remote ref must not count
    _push_branch(dc, clone, "claude/mine", [("NET-06", "Stale mine")])
    _write_catalogue(dc, clone, [("NET-02", "Mine")])                      # uncommitted, as a job leaves it
    # main moves on while the branches are open: NET-05 for another source, and NET-09 as claude/landed has it
    peer = _clone(tmp_path, origin, "peer")
    _write_catalogue(dc, peer, [("NET-05", "Echo"), ("NET-09", "Landed")])
    _git("add", "-A", cwd=peer)
    _git("commit", "-m", "main moves", cwd=peer)
    _git("push", "origin", "HEAD:main", cwd=peer)
    _git("fetch", "origin", "--prune", cwd=clone)
    return dc, origin, clone


@pytest.fixture(scope="module")
def _origin_template(tmp_path_factory):
    """The origin, its eight branches, the clone and the peer, built once for the module."""
    base = tmp_path_factory.mktemp("catalogue_origin")
    _build_origin_with_branches(base)
    return base


@pytest.fixture
def origin_with_branches(tmp_path, _origin_template):
    """A test's own copy of the built tree, with each clone's remote pointed at the copied origin."""
    shutil.copytree(_origin_template, tmp_path, dirs_exist_ok=True)
    origin, clone = tmp_path / "origin.git", tmp_path / "clone"
    for checkout in (clone, tmp_path / "peer"):
        _git("remote", "set-url", "origin", str(origin), cwd=checkout)
    return _dc(), origin, clone


@needs_git
def test_claim_check_reads_open_branches_from_refs_and_this_checkout(tmp_path, origin_with_branches):
    dc, _origin, clone = origin_with_branches
    lines, collisions = dc.claim_check(repo=clone)
    text = "\n".join(lines)
    found = {c["id"]: dict(c["claimants"]) for c in collisions}
    assert set(found) == {"NET-02", "NET-05"}                    # not NET-04 (one source), NET-09 (landed), NET-06
    assert found["NET-02"]["claude/a"] == "Alpha" and found["NET-02"]["claude/b"] == "Beta"
    assert found["NET-02"]["this checkout (claude/mine)"] == "Mine"
    assert found["NET-05"] == {"origin/main": "Echo", "claude/late": "Late"}
    assert "claude/docs-only" not in text
    # the claimants themselves: this checkout stands in for its own pushed ref (stale: it holds NET-06), a
    # branch that does not touch the catalogue claims nothing, and the unreadable one claims nothing
    _base, claims, _notes, considered = dc.open_claims(repo=clone)
    assert set(claims) == {"claude/a", "claude/b", "claude/c", "claude/late", "claude/landed",
                           "this checkout (claude/mine)"}
    assert considered == 7                                       # a b c late landed broken docs-only; not mine
    assert "UNREAD claude/broken" in text                        # named, not skipped silently
    assert "next id above" in text and "NET-10" in text
    assert all(ord(ch) < 128 for ch in text)


@needs_git
def test_claim_check_exit_codes_and_the_window(tmp_path, capsys, origin_with_branches):
    dc, origin, clone = origin_with_branches
    assert dc.main(["--claim-check", "--repo", str(clone)]) == 1
    assert "COLLISION NET-02" in capsys.readouterr().out
    # a window that holds no branch is a zero about the window, said so and not passed off as clean
    lines, collisions = dc.claim_check(repo=clone, since="2999-01-01")
    assert collisions == [] and any("READ 0" in ln for ln in lines)
    # a repository with no claude/* refs at all cannot answer: exit 2
    bare = tmp_path / "bare_origin.git"
    _git("init", "--bare", "-b", "main", str(bare), cwd=tmp_path)
    lone = _clone(tmp_path, bare, "lone")
    _write_catalogue(dc, lone, [])
    _git("add", "-A", cwd=lone)
    _git("commit", "-m", "base", cwd=lone)
    _git("push", "origin", "HEAD:main", cwd=lone)
    _git("fetch", "origin", cwd=lone)
    assert dc.main(["--claim-check", "--repo", str(lone)]) == 2
    out = capsys.readouterr().out
    assert "no origin/claude/* refs" in out and "--fetch" in out


@needs_git
def test_claim_check_fetch_reads_a_branch_pushed_from_elsewhere(tmp_path, origin_with_branches):
    dc, origin, clone = origin_with_branches
    peer = tmp_path / "peer"
    _push_branch(dc, peer, "claude/elsewhere", [("NET-02", "Elsewhere")])
    stale, _ = dc.claim_check(repo=clone)
    assert "claude/elsewhere" not in "\n".join(stale)
    fresh, collisions = dc.claim_check(repo=clone, fetch=True)
    assert "claude/elsewhere" in "\n".join(fresh)
    assert "claude/elsewhere" in {label for c in collisions if c["id"] == "NET-02" for label, _ in c["claimants"]}


# --- two branches that each re-render cannot merge clean into a stale render ---

def test_the_render_carries_one_digest_line_that_follows_the_rows():
    dc = _dc()
    rows = [_row(id="CORP-01", group="CORP", source="Registry"),
            _row(id="NET-01", group="NET", source="Archive")]
    text = dc.render(rows)
    digests = [line for line in text.splitlines() if line.startswith("<!-- Render digest ")]
    assert len(digests) == 1 and "python3 tools/data_catalogue.py" in digests[0]
    assert dc.render(list(reversed(rows))) == text                  # CSV order does not move it
    more = dc.render(rows + [_row(id="NET-02", group="NET", source="Beta", priority="P3")])
    assert digests[0] not in more.splitlines()                      # another catalogue, another digest


@needs_git
def test_two_branches_that_each_re_render_conflict_instead_of_merging_stale(tmp_path):
    """Two branches each add rows in
    a different group and re-render. Their Markdown hunks sit on different lines and the one line both
    change, the total, comes out the same, so git merges them clean and main keeps a render short of the
    CSV. Here each branch adds one P3 row (outside the shared P1 and P2 tables) in its own group."""
    dc = _dc()
    repo = tmp_path / "repo"
    _git("init", "-b", "main", str(repo), cwd=tmp_path)
    for k, v in (("user.email", "t@example.org"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git("config", k, v, cwd=repo)
    csv_path = repo / "docs" / "sources" / "data_catalogue.csv"
    md_path = repo / "docs" / "sources" / "Data_Catalogue.md"
    csv_path.parent.mkdir(parents=True)

    def commit(rows, message):
        with open(csv_path, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=dc.FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        md_path.write_text(dc.render(rows), encoding="utf-8", newline="\n")
        _git("add", "-A", cwd=repo)
        _git("commit", "-m", message, cwd=repo)

    p3 = {"priority": "P3", "status": "assessed", "value": "M"}
    base = [_row(id="CORP-01", group="CORP", source="Registry"),
            _row(id="LEGAL-01", group="LEGAL", source="Docket"),
            _row(id="ASSET-01", group="ASSET", source="Fleet"),
            _row(id="NET-01", group="NET", source="Archive")]
    commit(base, "base")
    _git("checkout", "-b", "face", cwd=repo)
    commit(base[:1] + [_row(id="CORP-02", group="CORP", source="Alpha", **p3)] + base[1:], "first")
    _git("checkout", "-b", "coffer", "main", cwd=repo)
    commit(base + [_row(id="NET-02", group="NET", source="Beta", **p3)], "second")

    merge = subprocess.run(["git", "merge", "--no-edit", "face"], cwd=repo, capture_output=True, text=True)
    if merge.returncode == 0:
        stale = md_path.read_text(encoding="utf-8") != dc.render(
            dc.rows_from_text(csv_path.read_text(encoding="utf-8")))
        pytest.fail(f"the second catalogue branch merged clean; merged render stale: {stale}")
    unmerged = subprocess.run(["git", "diff", "--name-only", "--diff-filter=U"], cwd=repo,
                              capture_output=True, text=True, check=True).stdout.split()
    assert unmerged == ["docs/sources/Data_Catalogue.md"]           # the CSV merged; the render did not
    merged = dc.rows_from_text(csv_path.read_text(encoding="utf-8"))
    assert {r["id"] for r in merged} == {"CORP-01", "CORP-02", "LEGAL-01", "ASSET-01", "NET-01", "NET-02"}
    assert "python3 tools/data_catalogue.py" in md_path.read_text(encoding="utf-8")   # the fix, in the hunk


# --- the public mode, chosen by the header the tool reads -----------------

DROPPED = ("value", "effort", "priority", "queue", "next_step", "evidence")


def _public(**kw):
    return {k: v for k, v in _row(**kw).items() if k not in DROPPED}


def _public_rows():
    return [_public(id="NET-02", group="NET", source="Index", tier="B", status="reachable"),
            _public(id="CORP-02", group="CORP", source="Beta", tier="C", status="manual", licence="Commercial."),
            _public(id="CORP-03", group="CORP", source="Alpha", tier="A", status="closed", keys="company number"),
            _public(id="CORP-01", group="CORP", source="Zeta", tier="A", status="candidate"),
            _public(id="NET-01", group="NET", source="Archive", tier="A-mirror", status="candidate", url="")]


def test_the_public_columns_are_the_private_columns_less_the_six_that_rank_the_beat():
    dc = _dc()
    assert dc.PUBLIC_FIELDS == [f for f in dc.FIELDS if f not in DROPPED]
    assert dc.PUBLIC_FIELDS == ["id", "group", "source", "custodian", "url", "answers", "keys", "access",
                                "cost", "api_key", "coverage", "licence", "tier", "status", "reviewed"]


def test_the_public_table_passes_on_its_fifteen_columns():
    dc = _dc()
    assert dc.validate(dc.PUBLIC_FIELDS, _public_rows()) == []


@pytest.mark.parametrize("change, why", [
    ({"source": " "}, "source is empty"),
    ({"status": "live"}, "status 'live'"),
    ({"tier": "Z"}, "tier 'Z'"),
    ({"id": "INFL-01"}, "prefix"),
    ({"reviewed": "soon"}, "reviewed must be"),
    ({"group": "NOPE", "id": "NOPE-01"}, "unknown group"),
])
def test_the_public_rules_name_each_breach(change, why):
    dc = _dc()
    assert any(why in p for p in dc.validate(dc.PUBLIC_FIELDS, [_public(**change)]))


def test_the_public_rules_catch_a_duplicate_id():
    dc = _dc()
    assert any("duplicate" in p for p in dc.validate(dc.PUBLIC_FIELDS, [_public(), _public()]))


# --- cost, api_key and coverage, each from a closed list -----------------

@pytest.mark.parametrize("change, why", [
    ({"cost": "cheap"}, "cost 'cheap'"),
    ({"cost": ""}, "cost is empty"),
    ({"api_key": "token"}, "api_key 'token'"),
    ({"coverage": "Atlantis"}, "'Atlantis' is not global"),
    ({"coverage": "United States: Wakanda"}, "Wakanda is not a U.S. state"),
    ({"coverage": "Global"}, "'Global' is not global"),
    ({"coverage": ""}, "coverage is empty"),
    ({"cost": "closed"}, "cost closed and status closed go together"),
    ({"status": "closed", "cost": "free"}, "cost closed and status closed go together"),
])
def test_the_three_reader_facts_come_from_closed_lists_in_both_modes(change, why):
    dc = _dc()
    assert any(why in p for p in dc.validate(dc.PUBLIC_FIELDS, [_public(**change)])), why
    private = dict(change, priority="P4", value="L") if change.get("status") == "closed" else change
    assert any(why in p for p in _problems(_row(**private))), why


@pytest.mark.parametrize("coverage", ["global", "unverified", "Luxembourg", "United States", "United States: Delaware",
                                      "United States: Florida, New Mexico", "Hungary; Bulgaria",
                                      "Türkiye; United States: Texas"])
def test_a_coverage_cell_takes_a_place_a_state_a_list_or_global(coverage):
    dc = _dc()
    assert dc.coverage_problem(coverage) is None
    assert dc.validate(dc.PUBLIC_FIELDS, [_public(coverage=coverage)]) == []


def test_the_page_opens_with_how_to_read_a_row_and_the_ways_in():
    dc = _dc()
    for rows in ([_row()], _public_rows()):
        heads = [ln for ln in dc.render(rows).split("\n") if ln.startswith("## ")]
        assert heads[:4] == ["## How to read a row", "## At a glance", "## Find a source by country",
                             "## What costs money and what needs a key"]
    text = dc.render(_public_rows())
    for value, meaning in list(dc.COSTS.items()) + list(dc.API_KEYS.items()):
        assert f"| {value} | {meaning} |" in text
    assert "[Corporate identity and control](#corporate-identity-and-control)" in text


def test_a_section_runs_global_then_the_united_states_then_states_then_other_countries():
    dc = _dc()
    rows = [_public(id="CORP-01", coverage="Luxembourg", cost="free and paid tiers", api_key="account"),
            _public(id="CORP-02", coverage="United States: Delaware", cost="paid"),
            _public(id="CORP-03", coverage="United States", api_key="free key"),
            _public(id="CORP-04", coverage="global"),
            _public(id="CORP-05", coverage="Cyprus; Czechia")]
    text = dc.render(rows)
    corp = text.split("\n## Corporate identity and control", 1)[1].split("\n## ", 1)[0]
    order = [corp.index(f"| {i} |") for i in ("CORP-04", "CORP-03", "CORP-02", "CORP-05", "CORP-01")]
    assert order == sorted(order)
    heads = [ln for ln in corp.split("\n") if ln.startswith("### ")]
    assert heads == ["### Corporate identity and control: " + h for h in dc.COVERAGE_HEADS[:4]]
    assert "5 sources. Cost: 3 free, 1 free and paid tiers, 1 paid. Key or account needed: 1 free key, 1 account." in corp
    assert "| CORP-01 | Registry · Agency | Who owns it. | Luxembourg | free and paid tiers | account |" in corp
    index = text.split("## Find a source by country", 1)[1].split("\n## ", 1)[0]
    for line in ("| Luxembourg | 1 | CORP-01 |", "| Cyprus | 1 | CORP-05 |", "| Czechia | 1 | CORP-05 |",
                 "| United States: Delaware | 1 | CORP-02 |", "| global | 1 | CORP-04 |"):
        assert line in index, line
    paid = text.split("## What costs money and what needs a key", 1)[1].split("\n## ", 1)[0]
    assert "| Paid, with no free route | CORP-02 |" in paid and "| Needs a free API key | CORP-03 |" in paid


def test_not_applicable_is_a_value_for_a_row_with_nothing_to_price():
    dc = _dc()
    assert "not applicable" in dc.COSTS and "not applicable" in dc.API_KEYS
    assert dc.validate(dc.PUBLIC_FIELDS, [_public(status="dropped", cost="not applicable", api_key="not applicable")]) == []
    _, rows = dc.load()
    marked = {r["id"] for r in rows if "not applicable" in (r["cost"], r["api_key"])}
    assert marked == {"CORP-12", "NET-17", "ASSET-11"}, marked


def test_every_committed_row_states_cost_key_and_coverage():
    dc = _dc()
    _, rows = dc.load()
    for r in rows:
        assert r["cost"] in dc.COSTS and r["api_key"] in dc.API_KEYS and dc.coverage_problem(r["coverage"]) is None, r["id"]


def test_a_private_table_that_lost_a_column_is_still_refused():
    # Trap 3: only the fifteen public columns, exactly, choose the public mode.
    dc = _dc()
    lost_one = [f for f in dc.FIELDS if f != "value"]
    assert any(p.startswith("header:") for p in dc.validate(lost_one, [_row()]))
    assert any(p.startswith("header:") for p in dc.validate(dc.PUBLIC_FIELDS[:-1], [_public()]))
    assert any(p.startswith("header:") for p in dc.validate(list(reversed(dc.PUBLIC_FIELDS)), [_public()]))


def test_the_public_render_orders_by_group_then_tier_then_id():
    dc = _dc()
    text = dc.render(_public_rows())
    corp = text.split("## Corporate identity and control", 1)[1].split("\n## ", 1)[0]
    order = [corp.index(f"| {i} |") for i in ("CORP-01", "CORP-03", "CORP-02")]
    assert order == sorted(order)
    assert text.index("## Corporate identity and control") < text.index("## Discovery layers")


def test_the_public_render_names_nothing_of_the_private_ranking():
    dc = _dc()
    text = dc.render(_public_rows())
    for word in ("Priority", "Next step", "Evidence", "Build next", "Access_Register", "Value is", "mission"):
        assert word not in text, word
    for row in ("| Tier | Meaning |", "| Status | Meaning |", "## At a glance", "## Closed doors"):
        assert row in text
    assert "Keys: company number." in text and "Licence: Commercial." in text


def test_a_keys_cell_that_ends_in_a_stop_does_not_print_two():
    dc = _dc()
    text = dc.render([_public(id="CORP-01", keys="the filer's own number.")])
    assert "Keys: the filer's own number. |" in text


def test_the_private_render_is_the_private_render():
    dc = _dc()
    text = dc.render([_row()])
    assert "## Build next" in text and "| Priority | Meaning |" in text


def test_the_public_render_carries_one_digest_line_that_follows_the_rows():
    dc = _dc()
    rows = _public_rows()
    text = dc.render(rows)
    digests = [line for line in text.splitlines() if line.startswith("<!-- Render digest ")]
    assert len(digests) == 1
    assert dc.render(list(reversed(rows))) == text
    assert digests[0] not in dc.render(rows + [_public(id="NET-03", group="NET", source="Beta")]).splitlines()


def _public_tree(tmp_path, rows):
    """A throwaway tree holding the tool and a public table, as a clone of the public repository does."""
    dc = _dc()
    for rel in ("tools/data_catalogue.py", "wt/__init__.py", "wt/paths.py", "wt/mcp_catalogue/__init__.py",
                "wt/mcp_catalogue/table.py"):
        dest = tmp_path / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / rel).read_bytes())
    table = tmp_path / "docs" / "sources" / "data_catalogue.csv"
    table.parent.mkdir(parents=True)
    with open(table, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=dc.PUBLIC_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return table


def _tool(root, *args):
    return subprocess.run([sys.executable, "-P", str(root / "tools" / "data_catalogue.py"), *args],
                          capture_output=True, text=True)


def test_the_tool_writes_and_checks_a_public_tree(tmp_path):
    table = _public_tree(tmp_path, _public_rows())
    assert _tool(tmp_path, "--check").returncode == 1            # no page yet
    wrote = _tool(tmp_path)
    assert wrote.returncode == 0, wrote.stdout + wrote.stderr
    page = tmp_path / "docs" / "sources" / "Data_Catalogue.md"
    assert b"\r" not in page.read_bytes()
    check = _tool(tmp_path, "--check")
    assert check.returncode == 0 and "OK 5 sources" in check.stdout, check.stdout + check.stderr
    table.write_text(table.read_text(encoding="utf-8").replace("Beta", "Gamma"), encoding="utf-8", newline="")
    stale = _tool(tmp_path, "--check")
    assert stale.returncode == 1 and "STALE" in stale.stdout


def test_a_public_tree_with_a_rule_breach_fails_the_check(tmp_path):
    _public_tree(tmp_path, [_public(status="live")])
    out = _tool(tmp_path, "--check")
    assert out.returncode == 1 and "RULE" in out.stdout and "status 'live'" in out.stdout
