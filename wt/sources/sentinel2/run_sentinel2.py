"""Sentinel-2 driver: dated satellite pictures of one place. Lead-emit-only: NO canon write.
Catalogue row NET-63. The reads are in s2_read.py.

Modes:
  --probe                     the known-answer control. The Key Bridge in Baltimore fell on
                              2024-03-26 (NTSB investigation DCA24MM031). Its main span stands on 2024-03-25
                              and is gone on 2024-04-14, the clear pictures on either side. The span is
                              measured against the approach on the south-west shore, which still stood.
  --lat --lon --start --end   the list: every scene of the place between two dates (YYYY-MM-DD), with its
                              time and the share of the picture under cloud, to scenes.csv.
     [--sheet]                the list, then the clear scenes side by side in sheet.png, and the record
                              behind each picture in sheet.json.
     [--scenes ID,ID]         the sheet of these scenes only, cloudy or not; no dates needed. A scene of
                              another UTM zone or hemisphere is refused: its metres are another place.
  --half M                    half the picture's width, in metres (default 500).
  --max-cloud SHARE           what counts as clear (default 0.05).
  --outdir DIR                default work/sentinel2. A folder holds one run: a new list removes the last
                              run's sheet, so a sheet to keep goes in a folder of its own.

What a picture can say. One pixel is 10 m: a building, a cleared field, a new road or a ship shows; a
person, a car or a sign does not. A change falls between two clear dates and is never dated to a day.
The picture shows what changed and does not show who did it. Look at the same place in earlier years
before calling a change new, because yearly work looks new every year. Look once at several kilometres
(--half 3000) before saying nothing else happened there: a picture 1 km wide shows nothing of the ground
beside it.

A scene that could not be read is listed as unread and is never counted as cloudy. The cloud share is
the archive's own mask, which misses thin cloud: look at the picture before reading it. The pictures are the
archive's own colours, enlarged by whole pixels with no sharpening; the credit line on the sheet is the
wording the Copernicus legal notice requires. A sheet needs Pillow (the render extra, or requirements-render.txt in a clone);
a list does not.
Exit codes: 2 a control MISS, a SCHEMA-MISMATCH, a NO-READ (the archive gave no answer, or lacks a file the
picture needs) or a sheet that cannot be drawn; 3 EGRESS-STOP.
"""
import argparse
import csv
import datetime
import hashlib
import json
import pathlib
from concurrent.futures import ThreadPoolExecutor

from wt import paths
from wt.sources._base.rawcache import EgressBlocked, SchemaMismatch
from wt.sources.sentinel2 import s2_read as sr

OUTDIR = paths.WORK / "sentinel2"
FIELDS = ("time", "scene", "cloud", "no_data", "read", "note")
WORKERS = 8
MOST = 24
SIDE = 480          # the width a picture is enlarged toward, in screen pixels
# The control: two scenes, the lost span and the standing approach (UTM 18N metres), and the share of the
# approach's brightness the span has. Read on the 13 clear dates from February to August 2024, that share is
# 0.75 to 1.02 before the bridge fell and 0.16 to 0.37 after.
PROBE_BEFORE, PROBE_AFTER = "S2B_18SUJ_20240325_0_L2A", "S2B_18SUJ_20240414_0_L2A"
PROBE_SPAN, PROBE_APPROACH = (368025, 4341935), (367545, 4341455)
PROBE_STANDS, PROBE_GONE = 0.65, 0.45


def day(name):
    return datetime.date(*map(int, sr.SCENE_RE.match(name).group(4, 5, 6)))


def same_grid(name, lat, lon):
    """Whether a scene is cut on the place's own grid: its UTM zone and its side of the equator."""
    m = sr.SCENE_RE.match(name)
    return bool(m) and (int(m.group(1)), m.group(2) >= "N") == (sr.zone_for(lat, lon), lat >= 0)


def months(start, end):
    first, last = start.year * 12 + start.month - 1, end.year * 12 + end.month - 1
    return [(m // 12, m % 12 + 1) for m in range(first, last + 1)]


def look(archive, name, east, north, half_m):
    """One row for one scene. An absent file leaves the row unread, with no cloud figure."""
    row = dict.fromkeys(FIELDS, "")
    row.update(scene=name, read="yes")
    try:
        row["time"] = sr.scene_time(archive, name)
        row["cloud"], row["no_data"] = (round(v, 3) for v in sr.cloud_over(archive, name, east, north, half_m))
    except sr.SceneMissing as e:
        row.update(read="no", note=str(e))
    return row


def survey(archive, lat, lon, start, end, half_m):
    """A row for every scene the archive lists for the place between two dates, oldest first."""
    tile, (_zone, east, north) = sr.tile_for(lat, lon), sr.utm(lat, lon)
    with ThreadPoolExecutor(WORKERS) as pool:
        listed = pool.map(lambda ym: sr.scene_names(archive, tile, *ym), months(start, end))
        names = [n for found in listed for n in found if sr.SCENE_RE.match(n) and start <= day(n) <= end]
        rows = list(pool.map(lambda n: look(archive, n, east, north, half_m), names))
    return sorted(rows, key=lambda r: (day(r["scene"]), r["time"], r["scene"]))


def clear(rows, max_cloud):
    return [r for r in rows if r["read"] == "yes" and r["no_data"] <= 0.01 and r["cloud"] <= max_cloud]


def shoot(archive, row, east, north, half_m):
    """(pixels, record) of one scene's true-colour picture."""
    url = sr.scene_url(row["scene"], "TCI.tif")
    pixels, window = sr.Cog(archive, url).around(east, north, half_m)
    return pixels, {"scene": row["scene"], "time": row["time"], "url": url, "window": window, "cloud": row["cloud"],
                    "no_data": row["no_data"], "pixels_sha256": hashlib.sha256(pixels.tobytes()).hexdigest()}


def credit(rows):
    return "Contains modified Copernicus Sentinel data " + ", ".join(sorted({r["scene"].split("_")[2][:4] for r in rows}))


def pillow():
    """Pillow's three drawing modules, or None where it is not installed: only a sheet needs them."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    return Image, ImageDraw, ImageFont


def draw(shots, path, credit_line):
    """The contact sheet: each picture under its own time and scene id, a cross on the place, a 100 m bar."""
    Image, ImageDraw, ImageFont = pillow()
    font, pad, caption = ImageFont.load_default(16), 8, 46
    zoom = max(1, SIDE // shots[0][0].shape[0])
    side, cols = shots[0][0].shape[0] * zoom, min(4, len(shots))
    sheet = Image.new("RGB", (cols * (side + pad) + pad, -(-len(shots) // cols) * (side + caption + pad) + pad + 24), "white")
    ink = ImageDraw.Draw(sheet)
    for i, (pixels, rec) in enumerate(shots):
        x, y = pad + i % cols * (side + pad), pad + i // cols * (side + caption + pad)
        sheet.paste(Image.fromarray(pixels[..., :3]).resize((side, side), Image.Resampling.NEAREST), (x, y))
        ink.text((x, y + side + 4), rec["time"][:16].replace("T", " ") + " UTC", "black", font)
        ink.text((x, y + side + 24), rec["scene"], "black", font)
        cx, cy = x + side // 2, y + side // 2
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ink.line([(cx + 5 * dx, cy + 5 * dy), (cx + 14 * dx, cy + 14 * dy)], "yellow", 2)
        ink.line([(x + 6, y + side - 8), (x + 6 + 10 * zoom, y + side - 8)], "white", 4)
    ink.text((pad, sheet.height - 24), credit_line + ". White bar 100 m, north up.", "black", font)
    sheet.save(path)


def write_sheet(archive, rows, lat, lon, half_m, outdir):
    _zone, east, north = sr.utm(lat, lon)
    with ThreadPoolExecutor(WORKERS) as pool:
        shots = list(pool.map(lambda r: shoot(archive, r, east, north, half_m), rows))
    draw(shots, outdir / "sheet.png", credit(rows))
    record = {"lat": lat, "lon": lon, "half_m": half_m, "tile": "%d%s%s" % sr.tile_for(lat, lon), "credit": credit(rows),
              "made": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
              "processing": "true-colour file (TCI) as the archive serves it, enlarged by whole pixels",
              "pictures": [rec for _pixels, rec in shots]}
    (outdir / "sheet.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")


def probe(archive):
    """(passed, before, after): the main span's brightness as a share of the standing approach's."""
    shares = []
    for name in (PROBE_BEFORE, PROBE_AFTER):
        cog = sr.Cog(archive, sr.scene_url(name, "TCI.tif"))
        span, approach = (float(cog.around(e, n, 10)[0].mean()) for e, n in (PROBE_SPAN, PROBE_APPROACH))
        shares.append(span / approach if approach else 0.0)
    return shares[0] >= PROBE_STANDS and shares[1] <= PROBE_GONE, shares[0], shares[1]


def run(args, archive):
    if args.probe:
        passed, before, after = probe(archive)
        print("control %s: the Key Bridge's main span has %.2f of the standing approach's brightness on %s and %.2f on %s"
              % ("PASS" if passed else "MISS", before, day(PROBE_BEFORE), after, day(PROBE_AFTER)))
        return 0 if passed else 2
    if (args.sheet or args.scenes) and pillow() is None:
        print("no sheet: Pillow is not installed. Install the toolkit's render extra, or requirements-render.txt in a clone. "
              "The list alone needs no Pillow.")
        return 2
    outdir = pathlib.Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    if args.scenes:
        _zone, east, north = sr.utm(args.lat, args.lon)
        rows = [look(archive, n, east, north, args.half) for n in args.scenes]
        chosen = [r for r in rows if r["read"] == "yes"]
    else:
        rows = survey(archive, args.lat, args.lon, args.start, args.end, args.half)
        chosen = clear(rows, args.max_cloud)
    for name in ("sheet.png", "sheet.json"):        # the last run's sheet never stands beside this run's list
        (outdir / name).unlink(missing_ok=True)
    with open(outdir / "scenes.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print("%-20s %-28s cloud %-6s no data %-6s %s" % (r["time"], r["scene"], r["cloud"], r["no_data"], r["note"]))
    unread = sum(r["read"] == "no" for r in rows)
    print("%d listed, %d %s, %d unread -> %s" % (len(rows), len(chosen), "drawn" if args.scenes else "clear", unread,
                                                 outdir / "scenes.csv"))
    if not (args.sheet or args.scenes):
        return 0
    if not 0 < len(chosen) <= MOST:
        print("no sheet: %d pictures, and a sheet holds 1 to %d. Change the dates, --max-cloud or --scenes."
              % (len(chosen), MOST))
        return 2
    write_sheet(archive, chosen, args.lat, args.lon, args.half, outdir)
    print("sheet -> %s" % (outdir / "sheet.png"))
    return 0


def main(argv=None, archive=None):
    ap = argparse.ArgumentParser(description="Dated Sentinel-2 pictures of one place (lead-emit-only).")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--start", type=datetime.date.fromisoformat)
    ap.add_argument("--end", type=datetime.date.fromisoformat)
    ap.add_argument("--sheet", action="store_true")
    ap.add_argument("--scenes", metavar="ID,ID")
    ap.add_argument("--half", type=float, default=500)
    ap.add_argument("--max-cloud", type=float, default=0.05)
    ap.add_argument("--outdir", default=str(OUTDIR))
    args = ap.parse_args(argv)
    if not args.probe:
        if args.lat is None or args.lon is None:
            ap.error("--lat and --lon name the place")
        if not args.scenes and not (args.start and args.end and args.start <= args.end):
            ap.error("--start and --end give the dates, oldest first")
        if args.half < 20:
            ap.error("--half is at least 20 m, two pixels")
        args.scenes = [n.strip() for n in args.scenes.split(",")] if args.scenes else []
        strays = [n for n in args.scenes if not same_grid(n, args.lat, args.lon)]
        if strays:
            ap.error("--scenes: %r is not a scene on the place's grid, zone %d"
                     % (strays[0], sr.zone_for(args.lat, args.lon)))
    try:
        return run(args, archive or sr.Archive())
    except EgressBlocked as e:
        print("EGRESS-STOP: %s" % e)
        return 3
    except (SchemaMismatch, ValueError) as e:
        print("SCHEMA-MISMATCH: %s" % e)
        return 2
    except RuntimeError as e:
        print("NO-READ: %s" % e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
