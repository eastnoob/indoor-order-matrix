"""Compare category counts and the quality of separately matched original furniture."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict
from itertools import product
import json
import math

import numpy as np

from . import group_form_scale as base
from . import group_form_scale_v4 as v4
from . import group_form_scale_v5 as v5
from .group_form_scale_scene_input import FORM_SELECTION


ALGORITHM = "category-jaccard-and-matched-member-similarity/v3"
CALIBRATION = "provisional"
CATEGORY_CHANNEL = "group_category_count_similarity"
PAIRED_CHANNEL = "group_paired_furniture_similarity"
CATEGORY_SCALE = "group-form-scale.category-count-jaccard/v1"
PAIRED_SCALE = "group-form-scale.paired-furniture-similarity-trial/v1"
MEMBER_HEIGHT = "group-form-scale.selected-height/v1"
MEMBER_EXTENT = "group-form-scale.selected-horizontal-extents/v1"
MEMBER_DIMENSIONS = "selected-member-up-min-area-extents/v1"
CATEGORY_METHOD = v5.CATEGORY_METHOD
ASSIGNMENT_METHOD = "within-category-maximum-same-nominal-model-then-edge-sum/v1"
EDGE_METHOD = ("qualified occurrence-bound nominal identity gates same-model unit edges; "
               "otherwise eligible same-category edges use H/L/W similarity times one minus "
               "surface-moment distance, with explicit geometry bounds/v2")


def _model_key(family):
    """Require a separately attested model identity and its occurrence type link."""
    model = family.get("nominal_model_id")
    type_ref = family.get("type_ref")
    if (family["family_id"] is not None and isinstance(model, str) and model and model.strip() == model
            and isinstance(type_ref, str) and type_ref and type_ref in family["source_refs"]):
        return model, type_ref
    return None


def _effective_identity_key(member, namespace):
    """Require occurrence-bound evidence that one effective variant covers its extents."""
    if (member is None or not isinstance(namespace, str) or not namespace.strip()
            or not isinstance(member.type_ref, str) or not member.type_ref.strip()
            or not isinstance(member.variant_ref, str) or not member.variant_ref.strip()):
        return None
    fact = member.provenance.get("geometry_qualification")
    if (not isinstance(fact, Mapping) or fact.get("source_namespace") != namespace
            or fact.get("original_member_id") != member.member_id
            or fact.get("variant_qualified") is not True
            or fact.get("variant_ref") != member.variant_ref
            or fact.get("variant_covers_extents") is not True
            or not isinstance(fact.get("variant_evidence"), str)
            or not fact["variant_evidence"].strip()
            or not isinstance(fact.get("source_refs"), (list, tuple))
            or tuple(fact["source_refs"]) != tuple(member.source_refs)):
        return None
    return member.type_ref, member.variant_ref


def plan_requests(groups, members, *, source_namespace, numeric_mode, pairs=None, numeric_pairs=()):
    """Share the exact eligible cross-model geometry scope between IFC and the package."""
    groups = {group.id: group for group in groups}
    if numeric_pairs:
        raise ValueError("v7 uses pairs to select scope")
    families, family_signatures, family_pairs, _, _ = v4.plan_requests(
        groups.values(), members, source_namespace=source_namespace, numeric_mode="labels", pairs=pairs)
    if numeric_mode not in v4.NUMERIC_MODES:
        raise ValueError(f"numeric_mode must be one of {v4.NUMERIC_MODES}")
    facts = {key: v5._category_fact(members.get(key), source_namespace) for key in families}
    signatures, buckets = {}, {}
    for gid, group in groups.items():
        signatures[gid] = v5._category_signature(group, facts)
        buckets[gid] = {category: [] for category in signatures[gid]["counts"]}
        for key in sorted(group.member_refs):
            category = facts[key]["category_id"]
            if category is not None:
                buckets[gid][category].append(key)

    # Nominal model identity controls assignment priority; effective variants control identity fallback.
    models = {key: {"family_id": _model_key(fact)} for key, fact in families.items()}
    identities = {key: _effective_identity_key(members.get(key), source_namespace) for key in families}
    cases, needed = {}, set()
    for (a, b), family in family_pairs.items():
        proof = v5._count_proof(signatures[a], signatures[b])
        blocks = {category: v5._block(buckets[a][category], buckets[b][category], models, identities)
                  for category in sorted(buckets[a].keys() & buckets[b].keys())}
        cases[a, b] = proof, family, blocks
        if numeric_mode != "labels":
            for block in blocks.values():
                for edge in block.eligible:
                    # A strict identity edge can use its occurrence-bound proof without preparing
                    # geometry when both source members have no Analysis substitute at all.
                    if edge in block.equivalent and not any(
                            getattr(members.get(key), "meshes", ()) for key in edge):
                        continue
                    needed.update(edge)
    return facts, signatures, families, family_signatures, cases, needed


def _edge(row, left, right, *, same_identity, measure, prepared, memo):
    """Report a point or sound bounds for one eligible same-category pairing."""
    base_facts = {"member_a": row["member_a"], "member_b": row["member_b"]}
    if not measure:
        if same_identity:
            return {**base_facts, "value": 1., "lower_bound": 1., "upper_bound": 1.,
                    "basis": "qualified_effective_variant"}
        return {**base_facts, "value": None, "lower_bound": 0., "upper_bound": 1.,
                "basis": "geometry_not_requested"}

    # Each factor is in [0, 1]. Either known factor alone can narrow the upper bound.
    form = v4._member_distance(left, right, prepared, memo, True)
    row["cF"] = form
    extent = v4._size_weight(row)
    row["extent_weight"] = extent
    row["extent_conclusion"] = "measured" if extent is not None else "unknown"
    shape = None if form["value"] is None else 1. - form["value"]
    upper = (1. if extent is None else extent) * (1. if shape is None else shape)
    complete = extent is not None and shape is not None
    value = upper if complete or upper == 0. else None
    # A qualified identity supplies a point only when available geometry has not contradicted it.
    if same_identity and value is None and upper == 1.:
        value = 1.
        upper = 1.
        row["extent_conclusion"] = "identity_fallback"
        basis = "qualified_effective_variant"
    else:
        basis = "extents_and_form" if complete else "geometry_bound"
    return {**base_facts, "value": value, "lower_bound": 0. if value is None else value,
            "upper_bound": upper, "basis": basis,
            "extent_similarity": extent, "form_distance": form["value"]}


def _match_category(category, block, edges):
    """Bound the optimum among matchings with the most confirmed same-model edges."""
    lower = {edge: score["lower_bound"] for edge, score in edges.items()}
    upper = {edge: score["upper_bound"] for edge, score in edges.items()}
    # The rectangular solver places a model match ahead of every possible geometry gain.
    chosen, _ = v5._solve(block, lower)
    ceiling, _ = v5._solve(block, upper) if lower != upper else (chosen, None)
    minimum = math.fsum(lower[edge] for edge in chosen)
    maximum = math.fsum(upper[edge] for edge in ceiling)
    # When assignments tie on the lower bound, the upper solution may still be uncertain.
    exact = minimum == maximum and all(edges[edge]["value"] is not None for edge in chosen)
    assignment_unique = bool(exact and _assignment_is_unique(block, lower, chosen))
    return {"category_id": category, "count": len(chosen),
            "lower_sum": minimum, "upper_sum": maximum, "exact": exact,
            "assignment_unique": assignment_unique,
            "matches": [{"category_id": category, **edges[edge]} for edge in chosen]}


def _assignment_is_unique(block, values, chosen):
    """Check whether the selected maximum-priority assignment is the only optimum."""
    optimum = math.fsum(values.get(edge, 0.) for edge in chosen)
    selected = set(chosen)
    # Forbid each chosen edge in turn; an equal-valued feasible alternative proves
    # that the member-level correspondence is a candidate rather than a confirmation.
    penalty = -(len(block.left) + len(block.right) + 2.)
    for forbidden in chosen:
        trial = dict(values)
        trial[forbidden] = penalty
        try:
            alternative, _ = v5._solve(block, trial)
        except ValueError:
            continue
        if set(alternative) == selected:
            continue
        score = math.fsum(trial.get(edge, 0.) for edge in alternative)
        if math.isclose(score, optimum, rel_tol=1e-12, abs_tol=1e-12):
            return False
    return True


def _scores(proof, category_results, a, b, refs, *, measure):
    """Keep the matched denominator separate from both group counts and evidence coverage."""
    left, right = proof["a"], proof["b"]
    na, nb = left["member_count"], right["member_count"]
    scope_complete = left["member_scope_complete"] and right["member_scope_complete"]
    categories_complete = scope_complete and not (left["unknown_members"] or right["unknown_members"])
    known_overlap = sum((Counter(left["counts"]) & Counter(right["counts"])).values())
    overlap = known_overlap if categories_complete else None
    union = na + nb - overlap if overlap is not None else None
    if union:
        category = base._quantity(overlap / union, CATEGORY_SCALE, refs)
    elif union == 0:
        category = base._quantity(None, CATEGORY_SCALE, refs, status="invalid",
                                  reason="the category union of two empty original groups is empty")
    else:
        category = base._quantity(None, CATEGORY_SCALE, refs, status="not_available",
                                  reason="original scope or category membership is unresolved")

    matches = [row for result in category_results for row in result["matches"]]
    lower = math.fsum(result["lower_sum"] for result in category_results)
    upper = math.fsum(result["upper_sum"] for result in category_results)
    exact = bool(overlap) and all(result["exact"] for result in category_results)
    assignment_unique = bool(exact and all(result["assignment_unique"] for result in category_results))
    if exact:
        status, value, reason, state = "computed", lower / overlap, None, "computed"
    elif overlap == 0:
        status, value, reason, state = "not_available", None, "no confirmed shared category to pair", "not_applicable"
    elif overlap is None:
        status, value, reason, state = "not_available", None, "original scope or category membership is unresolved", "category_unresolved"
    elif not measure:
        status, value, reason, state = "not_evaluated", None, "geometry has not been requested", "not_evaluated"
    else:
        status, value, reason, state = "partial", None, "some eligible same-category comparisons lack geometry evidence", "bounded"

    matches_confirmed = bool(exact and assignment_unique)
    paired = {**base._quantity(value, PAIRED_SCALE, refs, status=status, reason=reason),
              "state": state, "pair_count": overlap, "known_pair_count": known_overlap,
              "original_count_a": na, "original_count_b": nb,
              "coverage_a": overlap / na if overlap is not None and na else None,
              "coverage_b": overlap / nb if overlap is not None and nb else None,
              "lower_bound": lower / overlap if state == "bounded" else None,
              "upper_bound": upper / overlap if state == "bounded" else None,
              "matches": matches, "score_confirmed": bool(exact),
              "assignment_unique": assignment_unique, "matches_confirmed": matches_confirmed,
              "unmatched_a": sorted(a.keys() - {row["member_a"] for row in matches}) if matches_confirmed or overlap == 0 else None,
              "unmatched_b": sorted(b.keys() - {row["member_b"] for row in matches}) if matches_confirmed or overlap == 0 else None,
              "most_different": min(matches, key=lambda row: row["value"]) if matches_confirmed else None}
    return category, paired


def _pair(desc_a, desc_b, case, *, prepared, memo, measure):
    """Compare one original group pair and keep the full member evidence grid."""
    a = {row["member_id"]: row for row in desc_a["members"]}
    b = {row["member_id"]: row for row in desc_b["members"]}
    proof, family, blocks = case
    ids = dict(group_a=desc_a["group_id"], group_b=desc_b["group_id"])
    refs = list(dict.fromkeys(desc_a["source_refs"] + desc_b["source_refs"]))
    relations, edges = [], {category: {} for category in blocks}
    for left, right in product(a.values(), b.values()):
        category = left["category"]["category_id"]
        block = blocks.get(category)
        edge = left["member_id"], right["member_id"]
        eligible = block is not None and edge in block.eligible
        same_identity = eligible and edge in block.equivalent
        row = v5._relation(left, right, block, eligible and measure, None)
        row["cF"]["scale_id"] = v4.FORM_DISTANCE_SCALE
        row["paired_eligible"] = row.pop("composition_eligible")
        if same_identity:
            row.update(extent_weight=None, extent_conclusion="not_evaluated",
                       extent_reason="qualified effective variant supports identity fallback")
        row["paired_similarity"] = None
        if eligible:
            reading = _edge(row, left, right, same_identity=same_identity, measure=measure,
                            prepared=prepared, memo=memo)
            row["paired_similarity"] = reading
            edges[category][edge] = reading
        relations.append({**ids, **row})
    results = [_match_category(category, block, edges[category]) for category, block in blocks.items()]
    category, paired = _scores(proof, results, a, b, refs, measure=measure)
    return {**ids, "composition": {**base._composition(list(a.values()), list(b.values())),
                                    "category_composition": proof, "family_composition": family,
                                    "category_count_overlap": {"known": paired["known_pair_count"],
                                                               "exact": paired["pair_count"]}},
            "category_count_similarity": category, "paired_furniture_similarity": paired, "relations": relations}


def calculate_group_form_scale_v7(groups, members, *, up, recipe, source_namespace, numeric_mode,
                                   pairs=None, numeric_pairs=(), runtime=None, reuse=True, prior_memo=None,
                                   source_fingerprint=None):
    """Compute each v7 score from its own evidence on the same original targets."""
    groups = tuple(sorted(groups, key=lambda group: group.id))
    up = np.asarray(up, dtype=float)
    if (not isinstance(recipe, base.FormScaleRecipe) or up.shape != (3,) or not np.isfinite(up).all()
            or abs(float(np.linalg.norm(up)) - 1.) > 1e-12):
        raise ValueError("a validated recipe and finite unit up vector are required")
    up = up / np.linalg.norm(up)
    facts, signatures, families, family_signatures, cases, needed = plan_requests(
        groups, members, source_namespace=source_namespace, numeric_mode=numeric_mode,
        pairs=pairs, numeric_pairs=numeric_pairs)
    memo = v4.MetricMemo(reuse=reuse, runtime=runtime, prior=prior_memo if source_fingerprint else None)
    rows, prepared = {}, {}
    selected = False
    for key, fact in facts.items():
        member = members.get(key)
        selection = member.provenance.get("geometry_qualification") if member else None
        opted_in = isinstance(selection, Mapping) and selection.get("version") == FORM_SELECTION
        # Equal coordinates do not authorize reuse across a changed source policy.
        metric_source = ((source_fingerprint, selection["selection_policy"], selection["representation_identifier"])
                         if opted_in else source_fingerprint)
        rows[key], prepared[key] = v4._prepare(
            key, member, families[key], key in needed, up, recipe, metric_source, memo)
        if opted_in:
            selected = True
            # The legacy scale IDs explicitly name Analysis. Publish the actual
            # representation on each selected member before constructing pairs.
            rows[key]["representation_identifier"] = selection["representation_identifier"]
            for dim in v4.DIMS:
                rows[key][dim]["scale_id"] = MEMBER_HEIGHT if dim == "H" else MEMBER_EXTENT
        rows[key]["category"] = fact
    descriptions = {}
    for group in groups:
        keys = sorted(group.member_refs)
        member_rows = [rows[key] for key in keys]
        descriptions[group.id] = dict(group_id=group.id, member_ids=keys, member_count=len(keys), members=member_rows,
                                      source_refs=[group.source_id] if group.source_id else [],
                                      provenance=base._plain(group.provenance),
                                      type_counts=base._composition(member_rows, member_rows)["type_counts_a"],
                                      family_signature=family_signatures[group.id], category_signature=signatures[group.id])
    outputs = {}
    for (a, b), case in cases.items():
        identity = json.dumps([a, b], ensure_ascii=False, separators=(",", ":"))
        outputs[identity] = _pair(descriptions[a], descriptions[b], case, prepared=prepared,
                                  memo=memo, measure=numeric_mode != "labels")
    return {"groups": descriptions, "pairs": outputs, "recipe": asdict(recipe),
            "diagnostics": {"algorithm": ALGORITHM, "category_method": CATEGORY_METHOD,
                            "assignment_method": ASSIGNMENT_METHOD, "edge_method": EDGE_METHOD,
                            "dimension_method": MEMBER_DIMENSIONS if selected else base.DIMENSION_METHOD,
                            "numeric_mode": numeric_mode,
                            "calibration": CALIBRATION, "surface_moment_order": v4.DEGREE}}
