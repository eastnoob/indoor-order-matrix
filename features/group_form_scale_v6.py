"""Publish the trial original-group similarity from already qualified evidence."""

import math


CHANNEL = "group_overall_similarity"
SCALE = "group-form-scale.overall-similarity-trial/v1"
METHOD = "composition times one minus the category form distances weighted by confirmed original-member mass"


def overall_similarity(pair):
    """Publish the available group score and explain which evidence contributed."""
    composition = pair["composition_similarity"]
    form = pair["form"]
    proof = pair["composition"]["category_composition"]
    count_a, count_b = (proof[side]["member_count"] for side in ("a", "b"))
    larger_count = max(count_a, count_b)
    used = [item for item in form["categories"] if item["status"] == "computed"]
    states = {item["extent_conclusion"] for item in pair["composition"]["assignment"]["categories"].values()}
    details = dict(
        value=composition["value"], status=composition["status"], reason=composition["reason"],
        basis=None, upper_bound=None, form_status=form["status"], form_reason=form["reason"],
        used_form_categories=[], form_penalty=None,
    )
    if composition["status"] == "not_evaluated":
        return details
    if composition["value"] is None:
        if (composition["status"] == "not_available" and proof["conclusion"] == "different"
                and all(proof[side]["member_scope_complete"] for side in ("a", "b"))):
            # The maximum common count follows from the category union's minimum required size.
            overlap = min(count_a, count_b, count_a + count_b - proof["minimum_common_count"])
            details.update(basis="category_count_bound", upper_bound=overlap / larger_count, status="partial")
        return details
    if used:
        # Unresolved categories contribute no form penalty. Each confirmed category
        # is weighted against the original groups, even during a partial review.
        penalty = math.fsum(
            min(len(item["member_ids_a"]), len(item["member_ids_b"])) / larger_count * item["value"]
            for item in used
        )
        details.update(value=composition["value"] * (1. - penalty), basis="composition_and_form",
                       used_form_categories=[item["category_id"] for item in used], form_penalty=penalty)
    elif proof["conclusion"] == "different":
        details["basis"] = "category_counts"
    elif proof["conclusion"] == "same" and "different" in states:
        details["basis"] = "extents"
    elif proof["conclusion"] == "same" and states == {"equivalent"}:
        details["basis"] = "effective_specification"
    else:
        details["basis"] = "composition"
    # Keep a usable point value when form review is incomplete, and expose that state.
    if form["status"] in {"partial", "not_available", "invalid"}:
        details.update(status="partial", reason=form["reason"])
    return details
