"""ArcGIS REST layer parsing: pure functions, no I/O (catalogue ASSET-12).

An ArcGIS layer answers with JSON. Its metadata (``<layer>?f=json``) names the fields, the object-id
field, the record limit, the coded-value domains and, when the publisher keeps it, the last edit time.
Its query endpoint (``<layer>/query``) answers a count, a list of object ids or a page of features. An
error comes back as ``{"error": {...}}``, often with HTTP 200, so every payload is checked here.

Built after ezesri (github.com/stiles/ezesri at 07b7276, read as data,
not run or installed): object ids first, features fetched by id, coded values decoded, epoch milliseconds
turned into dates. Two things ezesri does not do are done here: the records returned are reconciled
against the ids asked for, and an owner query is built only from name tokens of letters and digits, so
no quote or wildcard from a name reaches the custodian's SQL.
"""
import re
from datetime import datetime, timezone

from wt.sources._base.names import core_tokens, norm_keys, screen_joined_keys
from wt.sources._base.rawcache import SchemaMismatch

LAYER_URL = re.compile(r"^https://[^/\s]+/[^\s?#]*/(?:FeatureServer|MapServer)/\d+$")
FIELD_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]*$")
TOKEN = re.compile(r"^[a-z0-9]{2,}$")
OWNER_HINT = re.compile(r"OWN|OWNER|NAME1|NAME_1|TAXPAYER", re.I)
PARCEL_HINT = re.compile(r"APN|PARCEL|PIN$|^PIN|FOLIO|PCN|PARID|PARCELID", re.I)
SITUS_HINT = re.compile(r"SITUS|SITE_?ADDR|PROP_?ADDR|ADDRESS", re.I)


class EsriError(RuntimeError):
    """The layer answered with an ArcGIS error object (its own code and message)."""

    def __init__(self, code, message):
        super().__init__("ArcGIS error %s: %s" % (code, (message or "")[:120]))
        self.code = code


def check(payload, what):
    """The payload if it is a JSON object without an ArcGIS error; EsriError or SchemaMismatch otherwise."""
    if not isinstance(payload, dict):
        raise SchemaMismatch("esri %s: payload is not a JSON object" % what)
    err = payload.get("error")
    if err:
        raise EsriError(err.get("code") if isinstance(err, dict) else "?",
                        err.get("message") if isinstance(err, dict) else str(err))
    return payload


def is_layer_url(url):
    return isinstance(url, str) and bool(LAYER_URL.match(url))


def epoch_ms_to_iso(value):
    """An ArcGIS date (epoch milliseconds, UTC) as an ISO date, or an ISO date-time when it has a time."""
    if value in (None, ""):
        return ""
    try:
        dt = datetime.fromtimestamp(float(value) / 1000.0, tz=timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return str(value)
    if (dt.hour, dt.minute, dt.second) == (0, 0, 0):
        return dt.strftime("%Y-%m-%d")
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def summarize(info):
    """The facts of a layer's metadata the driver uses. SchemaMismatch when it is not a layer."""
    check(info, "layer metadata")
    fields = info.get("fields")
    if not isinstance(fields, list) or not info.get("name"):
        raise SchemaMismatch("esri layer metadata: no name or no field list")
    oid = info.get("objectIdField") or next(
        (f.get("name") for f in fields if f.get("type") == "esriFieldTypeOID"), "")
    if not oid:
        raise SchemaMismatch("esri layer metadata: no object-id field")
    edit = (info.get("editingInfo") or {}).get("lastEditDate")
    return {
        "name": info.get("name"),
        "type": info.get("type", ""),
        "geometry_type": info.get("geometryType", ""),
        "object_id_field": oid,
        "max_record_count": int(info.get("maxRecordCount") or 1000),
        "capabilities": info.get("capabilities", ""),
        "supports_pagination": bool((info.get("advancedQueryCapabilities") or {}).get("supportsPagination")),
        "last_edit": epoch_ms_to_iso(edit) if edit else "",
        "fields": [{"name": f.get("name", ""), "type": f.get("type", ""), "alias": f.get("alias", "")}
                   for f in fields],
    }


def codebook(info):
    """{field: {code as text: label}} for every coded-value domain on the layer."""
    book = {}
    for f in info.get("fields") or []:
        dom = f.get("domain") or {}
        if dom.get("type") == "codedValue":
            book[f.get("name")] = {str(c.get("code")): c.get("name", "") for c in dom.get("codedValues") or []}
    return book


def decode(attrs, info, book):
    """(row, unmapped): dates as ISO, coded values as their labels; a code with no label is kept as
    it came and named in ``unmapped`` as (field, code)."""
    types = {f.get("name"): f.get("type") for f in info.get("fields") or []}
    row, unmapped = {}, []
    for k, v in attrs.items():
        if types.get(k) == "esriFieldTypeDate":
            row[k] = epoch_ms_to_iso(v)
        elif k in book and v is not None:
            label = book[k].get(str(v))
            if label is None:
                unmapped.append((k, str(v)))
                row[k] = "" if v is None else str(v)
            else:
                row[k] = label
        else:
            row[k] = "" if v is None else str(v)
    return row, unmapped


def suggest_entry(url, summary):
    """A draft registry entry from a layer's metadata, for a person to review before it is pinned.
    The probe is left empty on purpose: it is built from a record the desk holds."""
    names = [f["name"] for f in summary["fields"] if FIELD_NAME.match(f["name"] or "")]
    text = [f["name"] for f in summary["fields"]
            if f["type"] == "esriFieldTypeString" and FIELD_NAME.match(f["name"] or "")]
    return {
        "id": "",
        "custodian": "",
        "url": url,
        "catalogue": "ASSET-12",
        "object_id_field": summary["object_id_field"],
        "owner_fields": [n for n in text if OWNER_HINT.search(n)],
        "parcel_field": next((n for n in names if PARCEL_HINT.search(n)), ""),
        "situs_fields": [n for n in text if SITUS_HINT.search(n)],
        "probe": {"where": "", "field": "", "contains": ""},
        "read": "",
        "last_edit_at_read": summary["last_edit"],
    }


def query_tokens(name):
    """The core tokens of a name the owner query may send: letters and digits only, two or more of
    them each, longest first. Legal forms and stop words are already gone (names.core_tokens)."""
    toks = sorted((t for t in core_tokens(name) if TOKEN.match(t)), key=lambda t: (-len(t), t))
    return toks


def owner_where(fields, tokens):
    """One SQL WHERE over the owner fields: every token in the same field, any field. Field names are
    checked against FIELD_NAME and tokens against TOKEN, so the text holds no quote but the delimiters."""
    if not fields or not tokens:
        raise ValueError("an owner query needs at least one owner field and one token")
    for f in fields:
        if not FIELD_NAME.match(f):
            raise ValueError("not a plain field name: %r" % f)
    for t in tokens:
        if not TOKEN.match(t):
            raise ValueError("not a query token: %r" % t)
    per_field = ["(%s)" % " AND ".join("UPPER(%s) LIKE '%%%s%%'" % (f, t.upper()) for t in tokens)
                 for f in fields]
    return " OR ".join(per_field)


def classify(name, owner_values):
    """``exact`` when an owner value and the name share a normalized key, ``joined`` when they have the
    same letters with other word breaks, ``tokens`` when the name's core tokens all sit in one owner
    value's, else None (a server substring hit that is not the name)."""
    keys, joined = set(norm_keys(name)), screen_joined_keys(name)
    want = core_tokens(name)
    best = None
    for v in owner_values:
        if not v:
            continue
        if keys & set(norm_keys(v)):
            return "exact"
        if joined & screen_joined_keys(v):
            best = "joined"
        elif best is None and want and want <= core_tokens(v):
            best = "tokens"
    return best


def missing_ids(requested, features, oid_field):
    """The requested object ids no returned feature carries."""
    got = set()
    for feat in features:
        attrs = feat.get("attributes") or {}
        if oid_field in attrs:
            got.add(str(attrs[oid_field]))
    return [i for i in requested if str(i) not in got]
