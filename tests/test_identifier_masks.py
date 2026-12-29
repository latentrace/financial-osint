"""Canaries for masked and qualifier-bound identifiers in wt.graph.anchor_taxonomy. Sayari's data model keeps "weak" identifiers apart from strong
ones: a German register number without its court, a masked or partial national ID. The taxonomy
already grades a scheme it does not know as no anchor; a value printed with a mask is the case it
compared as whole, because the digit-type anchors strip every non-digit before comparing. The
values below are fictional, in a fictional scheme with no check digit. the frozen-fixture rule: no canon."""
import pytest

from wt.graph import anchor_taxonomy as at


def _id(value, scheme="ZZ", prop="idNumber"):
    return at.Obs(prop=prop, value=value, scheme=scheme)


def test_two_people_sharing_the_printed_digits_of_a_masked_number_are_not_the_same():
    g = at.grade([_id("19631*****")], [_id("19631*****")], family="Person")
    assert g.direction == at.NONE
    assert "masked:idnumber" in g.flags


def test_a_masked_print_against_its_full_number_is_not_distinct():
    g = at.grade([_id("12345*****")], [_id("1234567890")], family="Person")
    assert g.direction == at.NONE
    assert "masked:idnumber" in g.flags


def test_a_run_of_x_masks_a_digit_type_number():
    g = at.grade([at.Obs(prop="taxNumber", value="12-34XXXXX", scheme="EIN")],
                 [at.Obs(prop="taxNumber", value="12-34XXXXX", scheme="EIN")], family="LegalEntity")
    assert g.direction == at.NONE and "masked:tax" in g.flags


def test_a_masked_value_gives_near_miss_no_index_key_so_it_can_never_link():
    assert at.id_key("Person", "idNumber", "ZZ", "19631*****") is None
    assert at.id_key("Person", "idNumber", "ZZ", "1963112345") is not None


def test_a_bare_german_register_number_resolves_to_no_anchor():
    # HRB numbers repeat across register courts: the court belongs in the scheme
    flags = []
    assert at._resolve(at.Obs(prop="registrationNumber", value="90210", scheme="HRB"),
                       "LegalEntity", flags) is None
    assert flags == ["unmapped:HRB"]


def test_letters_a_scheme_uses_are_not_read_as_a_mask():
    lei = at.Obs(prop="leiCode", value="DEMO00GRAPH000012155")
    assert at.normalize(lei, "LegalEntity") is not None
    # a Spanish foreigner's number opens with one X
    assert at.id_key("Person", "idNumber", "ZZ", "X1234567L") is not None


# A mask printed in another script's form. Each value below graded two people the same at decisive
# before 2026-12-29, because the check knew only the ASCII star, the bullets, the ellipsis and the
# Latin X.
@pytest.mark.parametrize("masked", ["19631\uff0a\uff0a\uff0a\uff0a\uff0a", "19631\u00d7\u00d7\u00d7\u00d7\u00d7",
                                    "19631\u25cb\u25cb\u25cb\u25cb\u25cb", "19631\uff38\uff38\uff38\uff38\uff38",
                                    "19631\u0425\u0425\u0425\u0425\u0425"],
                         ids=["full-width star", "multiplication sign", "white circle", "full-width X", "Cyrillic Ha"])
def test_a_mask_in_another_scripts_form_is_still_a_mask(masked):
    g = at.grade([_id(masked)], [_id(masked)], family="Person")
    assert g.direction == at.NONE and "masked:idnumber" in g.flags
    assert at.id_key("Person", "idNumber", "ZZ", masked) is None
