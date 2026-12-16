"""USASpending.gov API client (open, no key).

Confirmed request shape (intro tutorial): POST /api/v2/search/spending_by_award/
with filters{award_type_codes, agencies[{type,tier,name}], recipient_search_text}
+ fields. Recipient lookup via autocomplete. Endpoints/agency names/contract codes
are CONFIG (confirm at --validate) because DoD was renamed to DoW in 2026 — we
query each agency name and combine, so awards on both sides of the rename count.

Not exercised in the build sandbox (no api.usaspending.gov egress). First live run
is the validation gate: a known recipient, by its UEI, must resolve.
"""
import re
import time
from typing import NamedTuple
import requests
from wt.sources._base import BaseClient, linear_backoff
from wt.sources.usa.usa_resolver import Recipient
from wt.sources.usa.usa_geo import SPENDING_BY_GEOGRAPHY, geography_body, parse_geography

BASE = "https://api.usaspending.gov"
# Recipient resolution endpoint. The autocomplete endpoint returns names but a
# NULL uei for every row (confirmed live at the --validate gate), so it cannot
# feed the UEI-authoritative resolver. The recipient-profile search returns the
# real UEI, so resolution uses it. Autocomplete kept only for reference.
RECIPIENT_AUTOCOMPLETE = "/api/v2/autocomplete/recipient/"   # no UEI — unused
RECIPIENT_SEARCH = "/api/v2/recipient/"
RECIPIENT_PAGES = 2                          # up to 200 UEI-deduped candidates
SPENDING_BY_AWARD = "/api/v2/search/spending_by_award/"
AWARD_DETAIL = "/api/v2/awards/"              # + <generated_unique_award_id>/
AWARD_ID = re.compile(r"(?:CONT|ASST)_[A-Z]+_[A-Za-z0-9_.\-]+")
# DoD toptier name(s) — both sides of the 2026 rename. Confirm at --validate.
AGENCY_NAMES = ["Department of Defense", "Department of War"]
CONTRACT_CODES = ["A", "B", "C", "D"]      # definitive contract / PO / DO / BPA call
# Grant award-type codes (block, formula, project grants; cooperative agreements).
# PRIOR KNOWLEDGE (2026-09-08): proven live on a known recipient before any
# cohort row -- a 4xx on the body is a STOP, never an edit made in the dark.
GRANT_CODES = ["02", "03", "04", "05"]
AWARD_FIELDS = ["Award ID", "Recipient Name", "Recipient UEI", "Start Date",
                "End Date", "Award Amount", "Awarding Agency", "Awarding Sub Agency",
                "Award Type"]
_RNAME = ("recipientname", "name", "legalentityname")
_RUEI = ("uei", "recipientuei")


class AwardSet(NamedTuple):
    """spending_by_award rows plus whether the page cap cut them (a capped total
    is a FLOOR, never the recipient's history) and the pages fetched."""
    rows: list
    capped: bool
    pages: int


class UsaClient(BaseClient):
    def __init__(self, min_interval=0.4, session=None, timeout=60):
        # min_interval 0.4: polite; no documented hard key limit. sleep/clock
        # go through this module's ``time`` global at call time (tests patch
        # ``usa_client.time``), exactly as the pre-port inline loop did.
        super().__init__(session or requests.Session(), min_interval, timeout,
                         tries=4, retry_statuses=(429, 502, 503),
                         backoff=linear_backoff(2),
                         headers={"Content-Type": "application/json"},
                         sleep=lambda d: time.sleep(d),
                         clock=lambda: time.monotonic())

    def _post(self, path, body, tries=4):
        return self._request("post", BASE + path, json=body, tries=tries,
                             fail_message=f"USASpending POST failed: {path}")

    @staticmethod
    def _g(rec, subs):
        nk = {"".join(c for c in k.lower() if c.isalnum()): v for k, v in rec.items()}
        return str(next((v for k, v in nk.items() if any(s in k for s in subs)), "") or "").strip()

    def recipients_by_name(self, name):
        """UEI-bearing recipient candidates for a name (resolver input).

        Uses the recipient-profile search (RECIPIENT_SEARCH); the autocomplete
        endpoint returns a null UEI for every row. Results carry one row per
        recipient_level (C/P/R) for the same UEI; sorted by award $ desc, we keep
        the first row per UEI so the gate sees one candidate per distinct
        recipient (no spurious ambiguity) and drop rows without a UEI.
        """
        out, seen = [], set()
        for page in range(1, RECIPIENT_PAGES + 1):
            data = self._post(RECIPIENT_SEARCH,
                              {"keyword": name, "award_type": "all",
                               "sort": "amount", "order": "desc",
                               "limit": 100, "page": page})
            results = data.get("results", []) if isinstance(data, dict) else (data or [])
            for r in results:
                if not isinstance(r, dict):
                    continue
                uei = self._g(r, _RUEI)
                if not uei or uei.upper() in seen:
                    continue
                seen.add(uei.upper())
                out.append(Recipient(uei=uei, name=self._g(r, _RNAME),
                                      recipient_id=str(r.get("id", "")),
                                      parent_uei=self._g(r, ("parentuei",))))
            meta = data.get("page_metadata", {}) if isinstance(data, dict) else {}
            if not results or not meta.get("hasNext"):
                break
        return out

    def dod_awards(self, recipient_name):
        """All DoW/DoD contract rows for a recipient name, across both agency names."""
        rows, seen = [], set()
        for agency in AGENCY_NAMES:
            page = 1
            while True:
                body = {"filters": {"award_type_codes": CONTRACT_CODES,
                                    "agencies": [{"type": "awarding", "tier": "toptier",
                                                  "name": agency}],
                                    "recipient_search_text": [recipient_name]},
                        "fields": AWARD_FIELDS, "sort": "Award Amount",
                        "order": "desc", "limit": 100, "page": page}
                data = self._post(SPENDING_BY_AWARD, body)
                batch = data.get("results", []) if isinstance(data, dict) else []
                for r in batch:
                    key = r.get("Award ID") or r.get("generated_internal_id")
                    if key and key not in seen:
                        seen.add(key)
                        rows.append(r)
                meta = data.get("page_metadata", {}) if isinstance(data, dict) else {}
                if not batch or not meta.get("hasNext"):
                    break
                page += 1
        return rows

    def awards(self, recipient_name, agencies=None, codes=CONTRACT_CODES,
               max_pages=None):
        """Additive (2026-09-08): the dod_awards body with the
        agency filter OPTIONAL (None = every awarding agency), the award-type
        codes a parameter (GRANT_CODES for grants), and an optional page cap.
        Sorted by award amount desc, so a capped total is the top-N floor.
        dod_awards itself is untouched."""
        rows, seen = [], set()
        capped, pages = False, 0
        for agency in (list(agencies) if agencies else [None]):
            page = 1
            while True:
                filters = {"award_type_codes": list(codes),
                           "recipient_search_text": [recipient_name]}
                if agency:
                    filters["agencies"] = [{"type": "awarding", "tier": "toptier",
                                            "name": agency}]
                body = {"filters": filters, "fields": AWARD_FIELDS,
                        "sort": "Award Amount", "order": "desc",
                        "limit": 100, "page": page}
                data = self._post(SPENDING_BY_AWARD, body)
                pages += 1
                batch = data.get("results", []) if isinstance(data, dict) else []
                for r in batch:
                    key = r.get("Award ID") or r.get("generated_internal_id")
                    if key and key not in seen:
                        seen.add(key)
                        rows.append(r)
                meta = data.get("page_metadata", {}) if isinstance(data, dict) else {}
                if not batch or not meta.get("hasNext"):
                    break
                if max_pages and page >= max_pages:
                    capped = True
                    break
                page += 1
        return AwardSet(rows=rows, capped=capped, pages=pages)

    def geography(self, geo_layer="state", scope="place_of_performance", fiscal_year=None,
                  codes=CONTRACT_CODES, recipient_search_text=None, agencies=None, states=None,
                  geo_layer_filters=None, spending_level=None):
        """obligations by state, county, congressional district or country
        from spending_by_geography. One POST, one answer (the endpoint does not page); the GeoSet keeps
        the request body and the API's messages beside the rows. ``codes`` defaults to the contract
        award types (GRANT_CODES for grants, None for every type). See usa_geo for what the numbers mean."""
        body = geography_body(geo_layer=geo_layer, scope=scope, fiscal_year=fiscal_year,
                              award_type_codes=codes, recipient_search_text=recipient_search_text,
                              agencies=agencies, states=states, geo_layer_filters=geo_layer_filters,
                              spending_level=spending_level)
        return parse_geography(self._post(SPENDING_BY_GEOGRAPHY, body), body)

    def award_detail(self, generated_id):
        """One award's full record by its generated_unique_award_id (CONT_AWD_...). A bare PIID is refused: it can
        repeat under different parent awards. usa_ocds.map_award reads the answer."""
        if not AWARD_ID.fullmatch(generated_id or ""):
            raise ValueError("award_detail takes a generated award id such as CONT_AWD_..., not %r" % (generated_id,))
        return self._get(BASE + AWARD_DETAIL + generated_id + "/",
                         fail_message=f"USASpending GET failed: {AWARD_DETAIL}{generated_id}/")
