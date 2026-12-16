"""One USAspending award-detail record, read into OCDS 1.1.5 field names and codes and into FollowTheMoney properties.

Pure: no network and no file read. The table it follows is inputs/crosswalks/usaspending_ocds_ftm.csv, and the reasons
are in docs/Procurement_Crosswalk.md. The result uses the Open Contracting Data Standard's names and codes. It is not
OCDS data: it carries no `ocid`, which needs a registered prefix, so never call it that.

    map_award(record)          -> {"ocds": {path: value}, "ftm": {"Contract": {...}, "ContractAward": {...}}, "kept": {...}}
    single_bid(mapped_record)  -> SingleBid(answer, reason): True, False, or None when the record cannot say

`ftm` holds the literal properties only. Contract:authority and ContractAward:supplier are links to entities, and which
entity a printed name is belongs to entity resolution, so the parties stay under `ocds` as printed.
"""
from typing import NamedTuple

# FPDS Extent Competed -> the closed OCDS `method` codelist. F (competed under simplified acquisition) is left out on
# purpose: the code does not say who was invited. D and CDO are readings of two definitions, not an official mapping.
METHOD_BY_EXTENT = {"A": "open", "D": "selective", "CDO": "selective",
                    "B": "direct", "C": "direct", "E": "direct", "G": "direct", "NDO": "direct"}
COMPETED = ("open", "selective")


class SingleBid(NamedTuple):
    """`answer` is True, False or None; `reason` says what decided it, or what was missing."""
    answer: bool | None
    reason: str


def _text(value):
    return "" if value is None else str(value).strip()


def _agency(block):
    """The sub-agency that acted, or its department where no sub-agency is named."""
    for tier in ("subtier_agency", "toptier_agency"):
        node = (block or {}).get(tier) or {}
        if _text(node.get("name")):
            return {k: v for k, v in (("name", _text(node["name"])), ("id", _text(node.get("code")))) if v}
    return {}


def _count(value):
    """A count of offers of one or more, or None. Zero offers on a signed award is not a count."""
    text = _text(value)
    return int(text) if text.isascii() and text.isdigit() and int(text) > 0 else None


def map_award(record, value_withheld=False):
    """Map one record of GET /api/v2/awards/<generated id>/. `value_withheld` drops the contract value whatever the
    record prints, for an award whose value the agency has not disclosed."""
    award_id = _text(record.get("generated_unique_award_id"))
    if not award_id:
        raise ValueError("the record names no generated_unique_award_id, so it has no key")
    latest = record.get("latest_transaction_contract_data") or {}
    period = record.get("period_of_performance") or {}
    recipient = record.get("recipient") or {}
    piid, signed = _text(record.get("piid")), _text(record.get("date_signed"))
    start, end = _text(period.get("start_date")), _text(period.get("end_date"))
    extent = _text(latest.get("extent_competed"))
    method = METHOD_BY_EXTENT.get(extent, "")
    details = _text(latest.get("extent_competed_description"))
    rationale = _text(latest.get("other_than_full_and_open_description"))
    runs, pays = _agency(record.get("awarding_agency")), _agency(record.get("funding_agency"))
    supplier = {k: v for k, v in (("name", _text(recipient.get("recipient_name"))),
                                  ("uei", _text(recipient.get("recipient_uei")))) if v}
    items = [{"scheme": scheme, "id": code} for scheme, code in
             (("PSC", _text(latest.get("product_or_service_code"))), ("NAICS", _text(latest.get("naics")))) if code]
    ceiling = "" if value_withheld else _text(record.get("base_and_all_options"))
    solicitation = _text(latest.get("solicitation_identifier"))

    ocds = {
        "awards/id": award_id,
        "contracts/id": piid,
        "tender/id": solicitation,
        "tender/procuringEntity": runs,
        "buyer": pays if pays != runs else {},
        "awards/suppliers": [supplier] if supplier else [],
        "tender/procurementMethod": method,
        "tender/procurementMethodDetails": details,
        "tender/procurementMethodRationale": rationale,
        "tender/numberOfTenderers": _count(latest.get("number_of_offers_received")),
        "awards/date": signed,
        "contracts/dateSigned": signed,
        "contracts/period": {k: v for k, v in (("startDate", start), ("endDate", end)) if v},
        "contracts/value": {"amount": ceiling, "currency": "USD"} if ceiling else {},
        "awards/items/classification": items,
    }
    contract = {
        "name": [piid],
        "procedureNumber": [solicitation],
        "method": [method, details, rationale],
        "contractDate": [signed],
        "classification": ["%s %s" % (i["scheme"], i["id"]) for i in items],
    }
    award = {
        "date": [signed], "startDate": [start], "endDate": [end],
        "amount": [ceiling], "currency": ["USD" if ceiling else ""],
    }
    return {
        "ocds": {k: v for k, v in ocds.items() if v},
        "ftm": {"Contract": _filled(contract), "ContractAward": _filled(award)},
        "kept": {k: v for k, v in (("total_obligation", _text(record.get("total_obligation"))),
                                   ("extent_competed", extent)) if v},
    }


def _filled(props):
    out = {k: [v for v in vals if v] for k, vals in props.items()}
    return {k: v for k, v in out.items() if v}


def single_bid(mapped):
    """Did a contract opened to competition draw one offer? Takes the output of map_award. An order carries its parent
    contract's competition fields, so read the level where the competition took place before using a True."""
    method = mapped["ocds"].get("tender/procurementMethod")
    offers = mapped["ocds"].get("tender/numberOfTenderers")
    if method == "direct":
        return SingleBid(False, "the method is direct: the award was not opened to competition")
    if method not in COMPETED:
        return SingleBid(None, "no answer: the record gives no method this table can read")
    if offers is None:
        return SingleBid(None, "no answer: the record gives no count of offers")
    return SingleBid(offers == 1, "method %s, offers received %d" % (method, offers))
