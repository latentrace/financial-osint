"""wt.sources.sentinel2 (catalogue row NET-63): dated satellite pictures of one place.

No test makes a request. The images are small GeoTIFFs built here with the archive's own layout (tiled,
DEFLATE, horizontal predictor), so every pixel the reader returns can be checked against the array that
went in.
"""
import csv
import json
import struct
import sys
import zlib

import numpy as np
import pytest

from wt.sources._base.rawcache import EgressBlocked, SchemaMismatch
from wt.sources.sentinel2 import run_sentinel2 as rk
from wt.sources.sentinel2 import s2_read as sr

PLACE = (39.2170, -76.5290)       # the Key Bridge, Baltimore, which fell on 2024-03-26
CLEAR, CLOUDY, LATER, ABSENT = ("S2B_18SUJ_20240404_0_L2A", "S2A_18SUJ_20240409_0_L2A",
                                "S2B_18SUJ_20240414_0_L2A", "S2A_18SUJ_20240419_0_L2A")


def tiff(pixels, x0, y0, res, tile=16, predictor=2, empty=()):
    """The bytes of a tiled GeoTIFF holding `pixels`; a block named in `empty` is left out of the file."""
    height, width, samples = pixels.shape
    blocks = []
    for top in range(0, height, tile):
        for left in range(0, width, tile):
            block = np.zeros((tile, tile, samples), pixels.dtype)
            part = pixels[top:top + tile, left:left + tile]
            block[:part.shape[0], :part.shape[1]] = part
            if predictor == 2:
                block = np.diff(block, axis=1, prepend=np.zeros((tile, 1, samples), pixels.dtype))
            blocks.append(b"" if len(blocks) in empty else zlib.compress(block.tobytes()))
    tags = {256: ("H", [width]), 257: ("H", [height]), 258: ("H", [pixels.itemsize * 8] * samples), 259: ("H", [8]),
            277: ("H", [samples]), 284: ("H", [1]), 317: ("H", [predictor]), 322: ("H", [tile]), 323: ("H", [tile]),
            324: ("I", [0] * len(blocks)), 325: ("I", [len(b) for b in blocks]),
            33550: ("d", [res, res, 0]), 33922: ("d", [0, 0, 0, x0, y0, 0])}
    packed = {t: struct.calcsize("<%d%s" % (len(v), k)) for t, (k, v) in tags.items()}
    extra_at = 8 + 2 + 12 * len(tags) + 4
    at = extra_at + sum(n for n in packed.values() if n > 4)
    for i, block in enumerate(blocks):
        tags[324][1][i], at = at, at + len(block)
    entries, extra = b"", b""
    for t, (kind, values) in sorted(tags.items()):
        value = struct.pack("<%d%s" % (len(values), kind), *values)
        if len(value) > 4:
            value, extra = struct.pack("<I", extra_at + len(extra)), extra + value
        entries += struct.pack("<HHI", t, {"H": 3, "I": 4, "d": 12}[kind], len(values)) + value.ljust(4, b"\0")
    return b"II*\0" + struct.pack("<IH", 8, len(tags)) + entries + b"\0\0\0\0" + extra + b"".join(blocks)


class Bucket:
    """A stand-in for the archive: whole files, or the byte range asked for."""

    def __init__(self, files):
        self.files, self.asked = files, []

    def __call__(self, url, timeout, headers=None):
        self.asked.append((url, headers))
        if url not in self.files:
            return 404, b""
        if "Range" not in headers:
            return 200, self.files[url]
        first, last = map(int, headers["Range"][len("bytes="):].split("-"))
        return 206, self.files[url][first:last + 1]


def archive(files):
    return sr.Archive(fetch=Bucket(files), sleep=lambda s: None)


def listing(names, tile="18/S/UJ", month="2024/4", truncated="false"):
    prefix = "sentinel-s2-l2a-cogs/%s/%s/" % (tile, month)
    return ("<?xml version='1.0'?><ListBucketResult><Prefix>%s</Prefix><IsTruncated>%s</IsTruncated>%s</ListBucketResult>"
            % (prefix, truncated, "".join("<CommonPrefixes><Prefix>%s%s/</Prefix></CommonPrefixes>" % (prefix, n)
                                          for n in names))).encode()


def month_url(tile="18/S/UJ", month="2024/4"):
    return "%s/?list-type=2&delimiter=/&prefix=sentinel-s2-l2a-cogs/%s/%s/" % (sr.BUCKET, tile, month)


def scene(name, when, tone=90, scl=4):
    """The three files of one scene, centred near PLACE."""
    _zone, east, north = sr.utm(*PLACE)
    x0, y0 = east // 10 * 10 - 480, north // 10 * 10 + 480
    classes = np.full((48, 48, 1), scl, "u1")
    return {sr.scene_url(name, name + ".json"): json.dumps({"properties": {"datetime": when + ".123000Z"}}).encode(),
            sr.scene_url(name, "SCL.tif"): tiff(classes, x0, y0, 20),
            sr.scene_url(name, "TCI.tif"): tiff(np.full((96, 96, 3), tone, "u1"), x0, y0, 10)}


def april():
    files = {month_url(): listing([LATER, CLEAR, CLOUDY, ABSENT])}
    files.update(scene(CLEAR, "2024-04-04T16:02:33"))
    files.update(scene(CLOUDY, "2024-04-09T16:02:31", scl=9))
    files.update(scene(LATER, "2024-04-14T16:02:35", tone=40))
    return files


# --------------------------------------------------------------------------- #
# Where a place falls.
# --------------------------------------------------------------------------- #
def test_utm_matches_the_published_position_of_the_cn_tower():
    """43 38 33.24 N, 79 23 13.7 W is zone 17, 630084 m east, 4833438 m north."""
    zone, east, north = sr.utm(43 + 38 / 60 + 33.24 / 3600, -(79 + 23 / 60 + 13.7 / 3600))
    assert zone == 17 and abs(east - 630084) < 1 and abs(north - 4833438) < 1


@pytest.mark.parametrize("lat, lon, tile", [
    (39.2170, -76.5290, (18, "S", "UJ")), (48.8584, 2.2945, (31, "U", "DQ")), (35.6586, 139.7454, (54, "S", "UE")),
    (-33.8688, 151.2093, (56, "H", "LH")), (-23.5505, -46.6333, (23, "K", "LP")), (21.3069, -157.8583, (4, "Q", "FJ")),
    (-0.1807, -78.4678, (17, "M", "QV")), (60.3913, 5.3221, (32, "V", "KN")), (78.2232, 15.6267, (33, "X", "WG"))])
def test_the_tile_that_holds_a_place(lat, lon, tile):
    """Nine places, both hemispheres and the Norway and Svalbard exceptions. On 2026-12-30 each tile's own
    file was read from the archive and its extent held the place."""
    assert sr.tile_for(lat, lon) == tile


def test_a_place_off_the_grid_is_refused():
    with pytest.raises(ValueError):
        sr.tile_for(86.0, 10.0)


# --------------------------------------------------------------------------- #
# The requests.
# --------------------------------------------------------------------------- #
def test_a_request_does_not_say_who_is_looking():
    a = archive({"u": b"0123456789"})
    assert a.get("u", 2, 3) == b"234"
    (_url, headers), = a._fetch.asked
    assert headers == {"User-Agent": sr.CLIENT_NAME, "Range": "bytes=2-4"}
    assert "@" not in sr.CLIENT_NAME and "latent" not in sr.CLIENT_NAME.lower()


def test_a_busy_answer_is_asked_again_and_an_absent_file_is_not():
    answers, asked = [(503, b""), (200, b"held")], []

    def busy(url, timeout, headers=None):
        asked.append(url)
        return answers[len(asked) - 1]
    assert sr.Archive(fetch=busy, sleep=lambda s: None).get("u") == b"held" and len(asked) == 2
    gone = archive({})
    with pytest.raises(sr.SceneMissing):
        gone.get("u")
    assert len(gone._fetch.asked) == 1


def test_a_scene_id_gives_its_own_address():
    assert sr.scene_url(CLEAR, "TCI.tif") == (
        "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/18/S/UJ/2024/4/%s/TCI.tif" % CLEAR)
    assert "/4/Q/FJ/2026/7/" in sr.scene_url("S2B_4QFJ_20260703_0_L2A")
    for bad in ("../../secret", "S2A_18SUJ_20240404_0_L1C", ""):
        with pytest.raises(ValueError):
            sr.scene_url(bad)


def test_a_listing_is_whole_or_it_stops_the_run():
    tile = (18, "S", "UJ")
    assert sr.scene_names(archive({month_url(): listing([LATER, CLEAR])}), tile, 2024, 4) == [CLEAR, LATER]
    for text in (listing([CLEAR], truncated="true"), b"<html>maintenance</html>"):
        with pytest.raises(SchemaMismatch):
            sr.scene_names(archive({month_url(): text}), tile, 2024, 4)


# --------------------------------------------------------------------------- #
# The pixels.
# --------------------------------------------------------------------------- #
def noise(height, width, samples, dtype):
    return np.random.default_rng(7).integers(0, np.iinfo(dtype).max, (height, width, samples), dtype, endpoint=True)


@pytest.mark.parametrize("dtype, samples", [("u1", 3), ("u1", 1), ("<u2", 1)])
@pytest.mark.parametrize("predictor", [1, 2])
@pytest.mark.parametrize("head", [65536, 64])
def test_a_window_across_four_blocks_is_the_pixels_that_went_in(monkeypatch, dtype, samples, predictor, head):
    monkeypatch.setattr(sr, "HEAD", head)
    pixels = noise(40, 56, samples, np.dtype(dtype))
    cog = sr.Cog(archive({"u": tiff(pixels, 1000, 9000, 10, predictor=predictor)}), "u")
    got, window = cog.around(1165, 8835, 60)      # the point is inside pixel column 16, row 16
    assert window == [10, 10, 12, 12]
    assert np.array_equal(got, pixels[10:22, 10:22])


def test_past_the_edge_and_in_an_empty_block_the_picture_is_zero():
    pixels = noise(32, 32, 1, np.dtype("u1")) // 2 + 1
    cog = sr.Cog(archive({"u": tiff(pixels, 0, 320, 10, empty=(3,))}), "u")
    corner, window = cog.around(5, 315, 30)
    assert window == [-3, -3, 6, 6] and not corner[:3].any() and not corner[:, :3].any()
    assert np.array_equal(corner[3:, 3:], pixels[:3, :3])
    middle, _ = cog.around(160, 160, 40)
    assert not middle[4:, 4:].any() and np.array_equal(middle[:4, :4], pixels[12:16, 12:16])


def test_a_file_laid_out_another_way_stops_the_run():
    good = tiff(noise(16, 16, 1, np.dtype("u1")), 0, 160, 10)
    lzw = good.replace(struct.pack("<HHIHH", 259, 3, 1, 8, 0), struct.pack("<HHIHH", 259, 3, 1, 5, 0))
    untiled = good.replace(struct.pack("<HH", 322, 3), struct.pack("<HH", 321, 3))
    assert lzw != good and untiled != good
    for bad in (b"<html>", lzw, untiled):
        with pytest.raises(SchemaMismatch):
            sr.Cog(archive({"u": bad}), "u")


def test_a_block_that_unpacks_to_another_size_stops_the_run():
    pixels = np.zeros((16, 16, 1), "u1")
    good, bomb = zlib.compress(bytes(256)), zlib.compress(bytes(300))
    whole = tiff(pixels, 0, 160, 10, predictor=1)
    assert whole.endswith(good)
    swapped = whole[:-len(good)] + bomb
    swapped = swapped.replace(struct.pack("<HHII", 325, 4, 1, len(good)), struct.pack("<HHII", 325, 4, 1, len(bomb)))
    with pytest.raises(SchemaMismatch):
        sr.Cog(archive({"u": swapped}), "u").around(80, 80, 20)


# --------------------------------------------------------------------------- #
# The driver.
# --------------------------------------------------------------------------- #
def drive(tmp_path, files, *extra):
    argv = ["--lat", str(PLACE[0]), "--lon", str(PLACE[1]), "--half", "200", "--outdir", str(tmp_path)] + list(extra)
    return rk.main(argv, archive=archive(files))


DATES = ("--start", "2024-04-04", "--end", "2024-04-30")


@pytest.fixture
def image():
    """Pillow draws the sheet and comes with the render extra. The release job's lock leaves it out, so these skip there."""
    return pytest.importorskip("PIL.Image")


def test_the_list_is_in_time_order_and_an_unread_scene_is_not_a_cloudy_one(tmp_path, capsys):
    assert drive(tmp_path, april(), *DATES) == 0
    with open(tmp_path / "scenes.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [(r["scene"], r["read"], r["cloud"]) for r in rows] == [
        (CLEAR, "yes", "0.0"), (CLOUDY, "yes", "1.0"), (LATER, "yes", "0.0"), (ABSENT, "no", "")]
    assert "4 listed, 2 clear, 1 unread" in capsys.readouterr().out
    assert not (tmp_path / "sheet.png").exists()


def test_the_dates_bound_the_list(tmp_path, capsys):
    assert drive(tmp_path, april(), "--start", "2024-04-05", "--end", "2024-04-14") == 0
    assert "2 listed, 1 clear, 0 unread" in capsys.readouterr().out


def test_the_sheet_shows_the_clear_scenes_and_keeps_a_record_of_each(tmp_path, image):
    assert drive(tmp_path, april(), *DATES, "--sheet") == 0
    record = json.loads((tmp_path / "sheet.json").read_text(encoding="utf-8"))
    assert record["credit"] == "Contains modified Copernicus Sentinel data 2024" and record["tile"] == "18SUJ"
    assert [(p["scene"], p["time"]) for p in record["pictures"]] == [(CLEAR, "2024-04-04T16:02:33Z"),
                                                                     (LATER, "2024-04-14T16:02:35Z")]
    first, second = (p["pixels_sha256"] for p in record["pictures"])
    assert first == rk.hashlib.sha256(bytes([90]) * (40 * 40 * 3)).hexdigest() and first != second
    sheet = image.open(tmp_path / "sheet.png")
    assert sheet.getpixel((100, 100)) == (90, 90, 90) and sheet.getpixel((8 + 488 + 100, 100)) == (40, 40, 40)


def test_named_scenes_are_drawn_cloudy_or_not_without_dates(tmp_path, image):
    assert drive(tmp_path, april(), "--scenes", CLOUDY + "," + ABSENT) == 0
    assert [p["scene"] for p in json.loads((tmp_path / "sheet.json").read_text(encoding="utf-8"))["pictures"]] == [CLOUDY]


@pytest.mark.parametrize("other", ["S2A_17SUJ_20240404_0_L2A", "S2A_18HUJ_20240404_0_L2A", "S2A_18SUJ_20240404", ""])
def test_a_scene_on_another_grid_is_refused_before_it_is_read(tmp_path, other):
    """The same metres mean another place in another zone or hemisphere, and the picture would look ordinary."""
    a = archive(april())
    with pytest.raises(SystemExit) as stop:
        rk.main(["--lat", str(PLACE[0]), "--lon", str(PLACE[1]), "--outdir", str(tmp_path), "--scenes", CLEAR + "," + other],
                archive=a)
    assert stop.value.code == 2 and a._fetch.asked == [] and not (tmp_path / "sheet.png").exists()


def test_a_neighbouring_square_of_the_same_grid_is_accepted(tmp_path, image):
    """Squares overlap, so a place near an edge is in two of them."""
    beside = "S2B_18SUH_20240404_0_L2A"
    assert drive(tmp_path, scene(beside, "2024-04-04T16:02:47"), "--scenes", beside) == 0


def test_a_sheet_with_nothing_clear_is_an_error_and_writes_no_picture(tmp_path, image):
    assert drive(tmp_path, april(), "--start", "2024-04-09", "--end", "2024-04-09", "--sheet") == 2
    assert not (tmp_path / "sheet.png").exists() and (tmp_path / "scenes.csv").exists()


@pytest.mark.parametrize("second, absent, code, left", [
    (("--start", "2024-04-09", "--end", "2024-04-09", "--sheet"), None, 2, 1),      # nothing clear to draw
    (DATES, None, 0, 1),                                                             # a list, no sheet asked for
    (("--scenes", CLEAR), sr.scene_url(CLEAR, "TCI.tif"), 2, 1),                     # the picture is not in the archive
    (DATES, month_url(), 2, 3),                                                      # no list: the last run stays whole
])
def test_an_earlier_sheet_never_stands_beside_a_new_list(tmp_path, image, second, absent, code, left):
    """Every run writes the list again, so a sheet left from the run before would describe another request."""
    assert drive(tmp_path, april(), *DATES, "--sheet") == 0
    assert drive(tmp_path, {u: b for u, b in april().items() if u != absent}, *second) == code
    assert sorted(p.name for p in tmp_path.iterdir()) == ["scenes.csv", "sheet.json", "sheet.png"][:left]


@pytest.mark.parametrize("after, code", [(45, 0), (150, 2)])
def test_the_control_passes_only_when_the_span_is_gone(after, code, capsys):
    def picture(span):
        pixels = np.full((96, 96, 3), 40, "u1")
        pixels[25:27, 71:73] = span       # the four pixels at E 368025, N 4341935
        pixels[73:75, 23:25] = 180        # the approach that still stands, at E 367545, N 4341455
        return tiff(pixels, 367300, 4342200, 10)
    files = {sr.scene_url(rk.PROBE_BEFORE, "TCI.tif"): picture(140), sr.scene_url(rk.PROBE_AFTER, "TCI.tif"): picture(after)}
    assert rk.main(["--probe"], archive=archive(files)) == code
    out = capsys.readouterr().out
    assert ("PASS" if code == 0 else "MISS") in out and "Key Bridge" in out


def test_a_sheet_without_pillow_says_what_to_install_before_any_request(tmp_path, monkeypatch, capsys):
    """Pillow comes with the render extra, so an ordinary install lacks it. The list needs only numpy."""
    monkeypatch.setitem(sys.modules, "PIL", None)
    a = archive(april())
    argv = ["--lat", str(PLACE[0]), "--lon", str(PLACE[1]), "--half", "200", "--outdir", str(tmp_path), *DATES]
    assert rk.main(argv + ["--sheet"], archive=a) == 2 and a._fetch.asked == []
    said = capsys.readouterr().out
    assert "render extra" in said and "requirements-render.txt" in said
    assert rk.main(argv, archive=a) == 0 and (tmp_path / "scenes.csv").exists()


def test_a_blocked_host_and_a_broken_listing_have_their_own_exit_codes(tmp_path):
    def blocked(url, timeout, headers=None):
        raise EgressBlocked("HTTP 403 on " + url)
    argv = ["--lat", str(PLACE[0]), "--lon", str(PLACE[1]), "--outdir", str(tmp_path)] + list(DATES)
    assert rk.main(argv, archive=sr.Archive(fetch=blocked)) == 3
    assert rk.main(argv, archive=archive({month_url(): listing([CLEAR], truncated="true")})) == 2


def test_no_answer_and_an_absent_control_are_reported_and_not_a_traceback(tmp_path, capsys):
    argv = ["--lat", str(PLACE[0]), "--lon", str(PLACE[1]), "--outdir", str(tmp_path)] + list(DATES)
    silent = sr.Archive(fetch=lambda url, timeout, headers=None: (503, b""), sleep=lambda s: None)
    assert rk.main(argv, archive=silent) == 2 and "NO-READ: no answer (503)" in capsys.readouterr().out
    assert rk.main(["--probe"], archive=archive({})) == 2 and "NO-READ: not in the archive" in capsys.readouterr().out


@pytest.mark.parametrize("argv", [["--start", "2024-04-01", "--end", "2024-04-02"], ["--lat", "1", "--lon", "1"],
                                  ["--lat", "1", "--lon", "1", "--start", "2024-04-02", "--end", "2024-04-01"]])
def test_a_place_and_dates_in_order_are_required(argv):
    with pytest.raises(SystemExit):
        rk.main(argv, archive=archive({}))
