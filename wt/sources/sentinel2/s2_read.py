"""Range reads of the public Sentinel-2 archive on AWS (catalogue row NET-63): the scenes that hold a
place, the cloud over the place itself, and the pixels around it.

The pictures are the archive's own cloud-optimised GeoTIFFs, read with the standard library and numpy.
The host sees which 10 km block of which scene was read, never the coordinates, and every request
carries a generic client name with no contact, so a look at a place does not say who is looking.

What the archive holds: level L2A scenes (surface colour, 10 m to a pixel) from April 2017 over Europe
and from December 2018 elsewhere, a pass over most land every two to five days, always at about the same
time of the morning. A listing cut short, a TIFF laid out another way or a block of the wrong size raises
SchemaMismatch and stops the run.
"""
import json
import math
import re
import struct
import time
import urllib.error
import urllib.parse
import zlib

import numpy as np

from wt.sources._base.rawcache import RETRY_STATUSES, SchemaMismatch, default_fetch

BUCKET = "https://sentinel-cogs.s3.us-west-2.amazonaws.com"
PREFIX = "sentinel-s2-l2a-cogs"
CLIENT_NAME = "Mozilla/5.0 (compatible; research-client)"
SCENE_RE = re.compile(r"^S2[A-Z]_(\d{1,2})([C-HJ-NP-X])([A-Z]{2})_(\d{4})(\d{2})(\d{2})_\d+_L2A$")
BANDS = "CDEFGHJKLMNPQRSTUVWX"
# Scene classification (SCL.tif): 3 cloud shadow, 8 and 9 cloud, 10 thin cirrus, 0 no data.
CLOUD_CLASSES = (3, 8, 9, 10)
HEAD = 65536


class SceneMissing(RuntimeError):
    """The archive lists a scene and does not hold this file for it. Unread, which is not cloudy."""


class Archive:
    """GETs, whole or by byte range. Inject ``fetch(url, timeout, headers=...) -> (status, bytes)`` in tests."""

    def __init__(self, fetch=None, timeout=60, tries=4, sleep=time.sleep):
        self._fetch, self.timeout, self.tries, self._sleep = fetch or default_fetch, timeout, tries, sleep

    def get(self, url, start=None, length=None):
        headers = {"User-Agent": CLIENT_NAME}
        if start is not None:
            headers["Range"] = "bytes=%d-%d" % (start, start + length - 1)
        for attempt in range(self.tries):
            try:
                status, data = self._fetch(url, self.timeout, headers=headers)   # EgressBlocked propagates
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                status, data = "%s" % e, b""
            if status in (200, 206):
                return data if start is None or status == 206 else data[start:start + length]
            if status == 404:
                raise SceneMissing("not in the archive: %s" % url)
            if isinstance(status, int) and status not in RETRY_STATUSES:
                break
            self._sleep(1.5 * (attempt + 1))
        raise RuntimeError("no answer (%s) from %s" % (status, url))


# --------------------------------------------------------------------------- #
# Where a place falls: UTM metres and the 100 km grid square that names a scene.
# --------------------------------------------------------------------------- #
def zone_for(lat, lon):
    """The UTM zone, with the grid's exceptions for south-west Norway and Svalbard."""
    if 56 <= lat < 64 and 3 <= lon < 12:
        return 32
    if lat >= 72 and 0 <= lon < 42:
        return 31 if lon < 9 else 33 if lon < 21 else 35 if lon < 33 else 37
    return int((lon + 180) // 6) % 60 + 1


def utm(lat, lon):
    """(zone, easting, northing) on WGS 84, by the Krueger series to the third order (under a millimetre)."""
    zone = zone_for(lat, lon)
    a, f = 6378137.0, 1 / 298.257223563
    n = f / (2 - f)
    scale = 0.9996 * a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    alpha = (n / 2 - 2 * n ** 2 / 3 + 5 * n ** 3 / 16, 13 * n ** 2 / 48 - 3 * n ** 3 / 5, 61 * n ** 3 / 240)
    phi, lam, e = math.radians(lat), math.radians(lon - (zone * 6 - 183)), 2 * math.sqrt(n) / (1 + n)
    t = math.sinh(math.atanh(math.sin(phi)) - e * math.atanh(e * math.sin(phi)))
    xi, eta = math.atan2(t, math.cos(lam)), math.atanh(math.sin(lam) / math.hypot(1, t))
    east = eta + sum(c * math.cos(2 * j * xi) * math.sinh(2 * j * eta) for j, c in enumerate(alpha, 1))
    north = xi + sum(c * math.sin(2 * j * xi) * math.cosh(2 * j * eta) for j, c in enumerate(alpha, 1))
    return zone, 5e5 + scale * east, scale * north + (0 if lat >= 0 else 1e7)


def tile_for(lat, lon):
    """(zone, band, square) of the scene tile that holds a place: (18, "S", "UJ") for Baltimore's harbor."""
    if not (-80 <= lat <= 84 and -180 <= lon <= 180):
        raise ValueError("outside the grid: %s, %s" % (lat, lon))
    zone, east, north = utm(lat, lon)
    column = ("ABCDEFGH", "JKLMNPQR", "STUVWXYZ")[(zone - 1) % 3][int(east // 1e5) - 1]
    row = "ABCDEFGHJKLMNPQRSTUV"[(int(north // 1e5) + (0 if zone % 2 else 5)) % 20]
    return zone, BANDS[min(int((lat + 80) // 8), 19)], column + row


# --------------------------------------------------------------------------- #
# The archive's listing and one scene's record.
# --------------------------------------------------------------------------- #
def scene_names(archive, tile, year, month):
    """Every scene listed for a tile in a month. Read by pattern: the keys are plain letters and digits,
    so no XML parser is handed a fetched document."""
    prefix = "%s/%d/%s/%s/%d/%d/" % ((PREFIX,) + tuple(tile) + (year, month))
    text = archive.get("%s/?list-type=2&delimiter=/&prefix=%s" % (BUCKET, urllib.parse.quote(prefix))).decode("utf-8")
    if "<ListBucketResult" not in text or "<IsTruncated>false</IsTruncated>" not in text:
        raise SchemaMismatch("not a whole listing: %s" % prefix)
    return sorted(re.findall(r"<CommonPrefixes><Prefix>%s(\w+)/</Prefix>" % re.escape(prefix), text, re.ASCII))


def scene_url(name, file=""):
    """The address of a scene, or of one of its files, from its own id."""
    m = SCENE_RE.match(name)
    if not m:
        raise ValueError("not a scene id: %r" % name)
    zone, band, square, year, month, _day = m.groups()
    return "%s/%s/%d/%s/%s/%s/%d/%s/%s" % (BUCKET, PREFIX, int(zone), band, square, year, int(month), name, file)


def scene_time(archive, name):
    """The capture time the archive gives, as YYYY-MM-DDTHH:MM:SSZ."""
    when = json.loads(archive.get(scene_url(name, name + ".json")))["properties"]["datetime"]
    return when[:19] + "Z"


# --------------------------------------------------------------------------- #
# One image file, read by the block.
# --------------------------------------------------------------------------- #
_TYPES = {1: "B", 3: "H", 4: "I", 12: "d"}      # the numeric tag types these files use


class Cog:
    """The full-resolution image of a tiled, DEFLATE-packed GeoTIFF."""

    def __init__(self, archive, url):
        self.archive, self.url, self.head = archive, url, archive.get(url, 0, HEAD)
        if self.head[:4] != b"II*\0":
            raise SchemaMismatch("not a little-endian TIFF: %s" % url)
        t = self.tags = self._directory(struct.unpack("<I", self.head[4:8])[0])
        try:
            self.width, self.height, self.tw, self.th = t[256][0], t[257][0], t[322][0], t[323][0]
            self.res, self.x0, self.y0 = t[33550][0], t[33922][3], t[33922][4]
            self.samples, self.predictor = t.get(277, (1,))[0], t.get(317, (1,))[0]
            layout = (t[259][0] in (8, 32946), self.predictor in (1, 2), t.get(284, (1,))[0] == 1,
                      set(t[258]) <= {8, 16} and len(set(t[258])) == 1)
        except KeyError as e:
            raise SchemaMismatch("TIFF tag %s is absent: %s" % (e, url)) from e
        if not all(layout):
            raise SchemaMismatch("a TIFF layout this reader does not know: %s" % url)
        self.dtype = np.dtype({8: "u1", 16: "<u2"}[t[258][0]])

    def _bytes(self, start, length):
        held = start + length <= len(self.head)
        return self.head[start:start + length] if held else self.archive.get(self.url, start, length)

    def _directory(self, start):
        """The first directory's numeric tags. The full-resolution image comes first in these files."""
        count = struct.unpack("<H", self._bytes(start, 2))[0]
        raw, tags = self._bytes(start + 2, 12 * count), {}
        for i in range(count):
            tag, kind, n = struct.unpack("<HHI", raw[12 * i:12 * i + 8])
            if kind not in _TYPES:
                continue
            value, layout = raw[12 * i + 8:12 * i + 12], "<%d%s" % (n, _TYPES[kind])
            if struct.calcsize(layout) > 4:
                value = self._bytes(struct.unpack("<I", value)[0], struct.calcsize(layout))
            tags[tag] = struct.unpack(layout, value[:struct.calcsize(layout)])
        return tags

    def _block(self, index):
        shape = (self.th, self.tw, self.samples)
        if not self.tags[325][index]:
            return np.zeros(shape, self.dtype)
        size = self.th * self.tw * self.samples * self.dtype.itemsize
        data = zlib.decompressobj().decompress(self.archive.get(self.url, self.tags[324][index],
                                                                self.tags[325][index]), size + 1)
        if len(data) != size:
            raise SchemaMismatch("a block of the wrong size in %s" % self.url)
        block = np.frombuffer(data, self.dtype).reshape(shape)
        return np.cumsum(block, axis=1, dtype=block.dtype) if self.predictor == 2 else block

    def around(self, east, north, half_m):
        """(pixels, [column, row, width, height]) of the square centred on a point. Past the edge is zero."""
        half = int(round(half_m / self.res))
        col, row = int((east - self.x0) // self.res) - half, int((self.y0 - north) // self.res) - half
        side, across = 2 * half, math.ceil(self.width / self.tw)
        out = np.zeros((side, side, self.samples), self.dtype)
        for ty in range(max(row, 0) // self.th, (min(row + side, self.height) - 1) // self.th + 1):
            for tx in range(max(col, 0) // self.tw, (min(col + side, self.width) - 1) // self.tw + 1):
                top, left = ty * self.th, tx * self.tw
                r1, r2 = max(row, top), min(row + side, top + self.th, self.height)
                c1, c2 = max(col, left), min(col + side, left + self.tw, self.width)
                out[r1 - row:r2 - row, c1 - col:c2 - col] = self._block(ty * across + tx)[r1 - top:r2 - top,
                                                                                          c1 - left:c2 - left]
        return out, [col, row, side, side]


def cloud_over(archive, name, east, north, half_m):
    """(cloud or shadow share, no-data share) of the square itself. A scene's own cloud figure is for 100 km."""
    classes = Cog(archive, scene_url(name, "SCL.tif")).around(east, north, half_m)[0]
    return float(np.isin(classes, CLOUD_CLASSES).mean()), float((classes == 0).mean())
