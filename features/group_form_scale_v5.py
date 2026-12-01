"""Category-first Form + Scale evidence for pairs of original furniture groups."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from itertools import product
import json
import math

import numpy as np

from . import group_form_scale as base
from . import group_form_scale_v4 as v4


CATEGORY_FACT = "form_scale_category"
CATEGORY_METHOD = "source-qualified-category-count-feasibility/v1"
ALGORITHM = "category-first-analysis-surface-moments/v2"
ASSIGNMENT_METHOD = "within-category-maximum-same-family-then-extents/v1"
FORM_DISTANCE_SCALE = "group-form-scale.category-form-distance-order4/v1"
FORM_SIMILARITY_SCALE = "group-form-scale.category-form-similarity-trial/v1"
COMPOSITION_SCALE = "group-form-scale.category-composition-similarity-trial/v1"
CALIBRATION = "provisional"


def validate_dimension_policy(policy):
    """Require sourced, explicit and separate size decisions and measurement uncertainty."""
    if policy is None:
        return None
    keys = ("close", "different", "uncertainty")
    if (not isinstance(policy, Mapping) or set(policy) != {*keys, "source"}
            or any(isinstance(policy[key], bool) or not isinstance(policy[key], (int, float))
                   or not math.isfinite(policy[key]) for key in keys)
            or not 0 <= policy["close"] < policy["different"] <= 1
            or not 0 <= policy["uncertainty"] <= 1
            or not isinstance(policy["source"], str) or not policy["source"].strip()):
        raise ValueError("dimension_policy requires sourced close, different and uncertainty on [0, 1]")
    return dict(policy)


def _category_fact(member, namespace):
    """Use a source-bound category assertion without deriving a class from a label or mesh."""
    raw = member.provenance.get(CATEGORY_FACT) if member is not None else None
    if isinstance(raw, Mapping):
        fact = base._plain(raw)
        category = fact.get("category_id")
        if fact.get("status") in {"missing", "conflict"}:
            return {**fact, "category_id": None}
        if (fact.get("status") == "qualified" and namespace and fact.get("source_namespace") == namespace
                and fact.get("member_id") == member.member_id
                and isinstance(category, str) and category and category == category.strip()
                and isinstance(fact.get("method"), str) and fact["method"].strip()
                and isinstance(fact.get("source_refs"), list) and fact["source_refs"]
                and all(isinstance(ref, str) and ref.strip() for ref in fact["source_refs"])):
            return fact
        return {**fact, "category_id": None, "status": "conflict",
                "reason": "category evidence is unqualified or bound to a different source or occurrence"}
    return {"category_id": None, "status": "missing", "reason": "no qualified original category evidence"}


def _category_signature(group, facts):
    """Count each original member once and retain uncertainty independently of original count."""
    ids = sorted(group.member_refs)
    counts = Counter(facts[key]["category_id"] for key in ids)
    counts.pop(None, None)
    return {"counts": dict(sorted(counts.items())), "member_count": len(ids),
            "member_scope_complete": group.provenance.get("member_scope_complete") is not False,
            "unknown_members": [key for key in ids if facts[key]["category_id"] is None]}


def _count_proof(a, b):
    """Test if any completion of the unknown categories could make the counts agree."""
    minimum = sum((Counter(a["counts"]) | Counter(b["counts"])).values())
    if not a["member_scope_complete"] or not b["member_scope_complete"]:
        conclusion, reason = "unknown", "original member scope is incomplete"
    elif a["member_count"] != b["member_count"]:
        conclusion, reason = "different", "original member counts differ"
    elif minimum > a["member_count"]:
        conclusion, reason = "different", "confirmed categories cannot fit in a common complete count"
    elif a["unknown_members"] or b["unknown_members"]:
        conclusion, reason = "unknown", "unclassified original members can fit multiple category counts"
    else:
        conclusion, reason = "same", "complete confirmed category counts agree"
    return dict(a=a, b=b, conclusion=conclusion, reason=reason, minimum_common_count=minimum)


def _effective_extent_key(member, namespace):
    """Only an explicitly qualified effective variant with extent coverage may skip measurements."""
    if member is not None and member.type_ref and member.variant_ref:
        fact = member.provenance.get("geometry_qualification")
        if (isinstance(fact, Mapping) and fact.get("original_member_id") == member.member_id
                and fact.get("source_namespace", namespace) == namespace
                and isinstance(fact.get("source_refs"), (tuple, list))
                and member.source_refs and tuple(fact["source_refs"]) == member.source_refs
                and fact.get("variant_qualified") is True
                and fact.get("variant_ref") == member.variant_ref and fact.get("variant_evidence")
                and fact.get("variant_covers_extents") is True):
            return member.type_ref, member.variant_ref
    return None


@dataclass(frozen=True)
class _Block:
    """Store the original members and admissible family edges of a shared category."""

    left: tuple
    right: tuple
    families_a: tuple
    families_b: tuple
    eligible: frozenset
    equivalent: frozenset


def _block(ids_a, ids_b, families, specifications):
    """Filter potential assignments before requesting any member measurements."""
    left, right = tuple(ids_a), tuple(ids_b)
    fa = tuple(families[key]["family_id"] for key in left)
    fb = tuple(families[key]["family_id"] for key in right)
    maximum = v4._same_count(fa, fb)
    eligible = frozenset((a, b) for i, a in enumerate(left) for j, b in enumerate(right)
                         if v4._eligible(fa, fb, i, j, maximum))
    equivalent = frozenset((a, b) for a, b in eligible
                           if specifications[a] is not None and specifications[a] == specifications[b])
    return _Block(left, right, fa, fb, eligible, equivalent)


def _composition_scope(proof, blocks):
    """Check whether known categories suffice or could fully saturate assignment priority."""
    a, b = proof["a"], proof["b"]
    if not a["member_scope_complete"] or not b["member_scope_complete"]:
        return False, False
    if not a["unknown_members"] and not b["unknown_members"]:
        return True, False
    same_family_capacity = sum(v4._same_count(block.families_a, block.families_b) for block in blocks.values())
    return False, same_family_capacity == min(a["member_count"], b["member_count"])


def _extent_requests(blocks, enabled):
    """Use the same pair-local extent request for preparation and evidence publication."""
    if not enabled:
        return {}
    return {category: {key for edge in block.eligible - block.equivalent for key in edge}
            for category, block in blocks.items() if not _all_edges_can_match(block, block.equivalent)}


def plan_requests(groups, members, *, source_namespace, numeric_mode, pairs=None, numeric_pairs=(),
                  dimension_policy=None):
    """Plan semantic comparison, extent preparation and unknown-category shape fallback."""
    groups = tuple(groups)
    by_id = {group.id: group for group in groups}
    if numeric_mode not in v4.NUMERIC_MODES:
        raise ValueError(f"numeric_mode must be one of {v4.NUMERIC_MODES}")
    families, family_signatures, family_pairs, _, _ = v4.plan_requests(
        groups, members, source_namespace=source_namespace, numeric_mode="labels", pairs=pairs)
    if numeric_pairs:
        raise ValueError("v5 applies the evidence gates to every selected pair; use pairs to select scope")
    facts = {key: _category_fact(members.get(key), source_namespace) for key in families}
    signatures = {gid: _category_signature(group, facts) for gid, group in by_id.items()}
    specifications = {key: _effective_extent_key(members.get(key), source_namespace) for key in facts}
    buckets = {}
    for gid, group in by_id.items():
        by_category = {category: [] for category in signatures[gid]["counts"]}
        for key in sorted(group.member_refs):
            category = facts[key]["category_id"]
            if category is not None:
                by_category[category].append(key)
        buckets[gid] = by_category

    cases, dimensions, fallback_surface = {}, set(), set()
    for (a, b), family in family_pairs.items():
        proof = _count_proof(signatures[a], signatures[b])
        blocks = {category: _block(buckets[a][category], buckets[b][category], families, specifications)
                  for category in sorted(buckets[a].keys() & buckets[b].keys())}
        cases[a, b] = proof, family, blocks
        if numeric_mode == "labels":
            continue
        complete_categories, can_saturate = _composition_scope(proof, blocks)
        requests = _extent_requests(blocks, complete_categories or can_saturate)
        dimensions.update(key for requested in requests.values() for key in requested)
        for category, block in blocks.items():
            if (proof["conclusion"] == "unknown" or
                    (proof["conclusion"] == "same" and dimension_policy is not None and category in requests)):
                fallback_surface.update((*block.left, *block.right))
    return facts, signatures, families, family_signatures, cases, dimensions, fallback_surface


def _solve(block, values):
    """Solve one rectangular assignment with verified family priority."""
    matrix = np.asarray([[values.get((a, b), 0.) for b in block.right] for a in block.left])
    rows, cols, same = v4.composition_assignment(matrix, block.families_a, block.families_b)
    edges = [(block.left[i], block.right[j]) for i, j in zip(rows, cols)]
    return edges, same


def _all_edges_can_match(block, allowed):
    """Test whether an admissible maximum-family matching can use only supported edges."""
    if not allowed:
        return False
    edges, _ = _solve(block, dict.fromkeys(allowed, 1.))
    return all(edge in allowed for edge in edges)


def _size_evidence(row, policy, equivalent):
    """Read extent similarity and classify only when a sourced decision interval allows it."""
    ratios = [row[f"r{dim}"]["value"] for dim in v4.DIMS]
    deltas = [1. - min(ratio, 1. / ratio) for ratio in ratios if ratio is not None]
    delta = max(deltas, default=None)
    state = "unknown"
    if policy is not None and delta is not None:
        if delta - policy["uncertainty"] >= policy["different"]:
            state = "different"
        elif len(deltas) == len(ratios) and delta + policy["uncertainty"] <= policy["close"]:
            state = "close"
    if equivalent:
        if state == "different":
            return None, "conflict", "measured extents conflict with the qualified specification"
        return 1., "equivalent", "qualified effective specification covers the extents"
    reason = ("one or more qualified extents are missing" if len(deltas) != len(ratios) else
              "no sourced size decision policy" if policy is None else
              "extent interval does not establish closeness or difference" if state == "unknown" else
              "sourced extent interval supports the conclusion")
    return v4._size_weight(row), state, reason


def _relation(a, b, block, measure, policy):
    """Keep the canonical Cartesian explanations while computing ratios on admitted edges."""
    left, right = a["category"]["category_id"], b["category"]["category_id"]
    relation = "unknown" if None in (left, right) else "same" if left == right else "different"
    af, bf = a["family"]["family_id"], b["family"]["family_id"]
    a_id, b_id = a["member_id"], b["member_id"]
    edge = (a_id, b_id)
    same_category = relation == "same"
    eligible = same_category and edge in block.eligible
    refs = list(dict.fromkeys(a["source_refs"] + b["source_refs"]))
    reason = ("category is unknown" if relation == "unknown" else "known categories differ"
              if relation == "different" else "no compatible size request for this edge")
    row = dict(member_a=a_id, member_b=b_id, source_refs_a=a["source_refs"], source_refs_b=b["source_refs"],
               category_a=left, category_b=right, category_relation=relation,
               family_relation="unknown" if None in (af, bf) else "same" if af == bf else "different",
               composition_eligible=eligible, cF=base._quantity(
                   None, FORM_DISTANCE_SCALE, refs, status="not_evaluated", reason=(
                       "category did not enter shape review" if same_category else reason)))
    observed = eligible and measure
    a_dims = a if observed else v4._empty_dimensions(a["source_refs"], "not_evaluated", reason)
    b_dims = b if observed else v4._empty_dimensions(b["source_refs"], "not_evaluated", reason)
    for dim in v4.DIMS:
        row[f"{dim}_A"], row[f"{dim}_B"] = a_dims[dim], b_dims[dim]
        row[f"r{dim}"] = (base._ratio(a_dims[dim], b_dims[dim]) if observed else
                          base._quantity(None, base.RATIO_SCALE, refs, status="not_evaluated", reason=reason))
    row["extent_weight"], row["extent_conclusion"], row["extent_reason"] = (
        _size_evidence(row, policy, edge in block.equivalent) if eligible
        else (None, "not_evaluated", reason))
    return row


def _composition_block(block, relations):
    """Solve size contribution separately from the decision to request shape."""
    known, uncertain = {}, set()
    states = {}
    for edge in block.eligible:
        row = relations[edge]
        weight, state = row["extent_weight"], row["extent_conclusion"]
        states[edge] = state
        if weight is None:
            uncertain.add(edge)
        else:
            known[edge] = weight
    close = {edge for edge, state in states.items() if state in {"close", "equivalent"}}
    if _all_edges_can_match(block, {edge for edge, state in states.items() if state == "equivalent"}):
        decision, reason = "equivalent", "verified equivalent specifications cover a family-priority assignment"
    elif close == block.eligible:
        decision, reason = "close", "every admissible family-priority assignment is supported as close"
    elif not _all_edges_can_match(block, {edge for edge, state in states.items() if state != "different"}):
        decision, reason = "different", "every admissible family-priority assignment contains a proven extent difference"
    elif _all_edges_can_match(block, close):
        decision, reason = "unknown", "admissible family-priority assignments disagree about extent closeness"
    else:
        decision, reason = "unknown", "no admissible family-priority assignment has a complete extent proof"

    # Missing dimensions may be irrelevant when certified weights already lock the optimum.
    selected, same_count = _solve(block, known)
    lower = math.fsum(known.get(edge, 0.) for edge in selected)
    if uncertain:
        upper_values = {**known, **dict.fromkeys(uncertain, 1.)}
        possible, _ = _solve(block, upper_values)
        upper = math.fsum(upper_values[edge] for edge in possible)
    else:
        upper = lower
    complete = lower == upper and all(edge in known for edge in selected)
    matches = [dict(member_a=a, member_b=b, same_family=relations[a, b]["family_relation"] == "same",
                    edge_similarity=known[a, b], basis=states[a, b]) for a, b in selected if complete]
    return dict(extent_conclusion=decision, extent_reason=reason, contribution=lower if complete else None, matches=matches,
                maximum_same_family_count=same_count)


def _shape_block(block, relations, a, b, prepared, memo, recipe):
    """Compare all confirmed members of one requested category with equal member mass."""
    costs = []
    for left, right in product(block.left, block.right):
        # Admission is categorical. Family and size do not enter the shape distance.
        row = relations[left, right]
        cost = v4._member_distance(a[left], b[right], prepared, memo, True)
        row["cF"] = {**cost, "scale_id": FORM_DISTANCE_SCALE}
        costs.append(cost)
    if any(cost["value"] is None for cost in costs):
        status, reason = v4._failure(costs, "one or more required same-category surfaces are missing")
        return {"value": None, "status": status, "reason": reason, "transport_plan": None}
    memo.runtime["form_transports"] = memo.runtime.get("form_transports", 0) + 1
    matrix = np.asarray([cost["value"] for cost in costs]).reshape(len(block.left), len(block.right))
    result = base._balanced_transport(matrix, recipe)
    if result["status"] != "computed":
        return {**result, "value": None, "status": "invalid"}
    return {**result, "value": min(1., result["value"])}


def _shape_result(a, b, proof, blocks, scope, prepared, relations, memo, recipe, refs, stop):
    """Keep scoped category results and publish a scalar only for full original coverage."""
    results = []
    for category in scope:
        block = blocks[category]
        scored = _shape_block(block, relations, a, b, prepared, memo, recipe)
        similarity = None if scored["value"] is None else 1. - scored["value"]
        results.append(dict(category_id=category, member_ids_a=list(block.left),
                            member_ids_b=list(block.right), similarity=similarity, **scored))
    computed = [item for item in results if item["status"] == "computed"]
    covered_a = sorted(key for item in computed for key in item["member_ids_a"])
    covered_b = sorted(key for item in computed for key in item["member_ids_b"])
    coverage = dict(member_ids_a=covered_a, member_ids_b=covered_b,
                    original_member_count_a=len(a), original_member_count_b=len(b),
                    uncovered_a=sorted(a.keys() - set(covered_a)), uncovered_b=sorted(b.keys() - set(covered_b)))
    requested = {item["category_id"]: item for item in results}
    for side, members in (("a", a), ("b", b)):
        reasons = {}
        for key in coverage[f"uncovered_{side}"]:
            category = members[key]["category"]["category_id"]
            reasons[key] = (stop or ("category is unknown" if category is None else
                                     requested[category]["reason"] if category in requested else
                                     "category was outside the requested same-category review"))
        coverage[f"uncovered_reasons_{side}"] = reasons
    value = None
    if stop:
        status, reason = "not_evaluated", stop
    elif not computed:
        invalid = next((item for item in results if item["status"] == "invalid"), None)
        status, reason = (("invalid", invalid["reason"]) if invalid else
                          ("not_available", "no usable confirmed same-category form result"))
    elif proof["conclusion"] != "same" or coverage["uncovered_a"] or coverage["uncovered_b"]:
        status, reason = "partial", "computed form covers only part of the original groups"
    else:
        status, reason = "computed", None
        # Complete groups have equal category proportions, so use the original member mass.
        value = min(1., math.fsum(item["value"] * len(item["member_ids_a"]) for item in computed) / len(a))
    form = {**base._quantity(value, FORM_DISTANCE_SCALE, refs, status=status, reason=reason),
            "route": "category_balanced_member_transport", "categories": results, "coverage": coverage,
            "form_trigger": None if stop else "category_count_unresolved" if proof["conclusion"] == "unknown"
            else "extent_close", "requested_categories": list(scope)}
    similarity = base._quantity(None if value is None else 1. - value, FORM_SIMILARITY_SCALE,
                                refs, status=status, reason=reason)
    return form, similarity


def _pair(desc_a, desc_b, case, *, shape_tasks, prepared, memo, recipe, policy, measure):
    """Compare one pair of original groups without letting shape drive composition."""
    a = {row["member_id"]: row for row in desc_a["members"]}
    b = {row["member_id"]: row for row in desc_b["members"]}
    proof, family, blocks = case
    complete_labels, can_saturate = _composition_scope(proof, blocks)
    ids = dict(group_a=desc_a["group_id"], group_b=desc_b["group_id"])
    refs = list(dict.fromkeys(desc_a["source_refs"] + desc_b["source_refs"]))
    # Use each pair's own extent request so a wider scope cannot change its decisions.
    extent_members = _extent_requests(blocks, measure and (complete_labels or can_saturate))
    relations = {}
    for left, right in product(a, b):
        category = a[left]["category"]["category_id"]
        requested = extent_members.get(category, ())
        relations[left, right] = {**ids, **_relation(a[left], b[right], blocks.get(category),
                                                   left in requested and right in requested, policy)}
    category_results = ({category: _composition_block(block, relations) for category, block in blocks.items()}
                        if measure else {})
    decisions = {item["extent_conclusion"] for item in category_results.values()}
    contributions = [item["contribution"] for item in category_results.values()]
    total = math.fsum(contributions) if all(value is not None for value in contributions) else None
    # A unit-weight, all-same-family assignment saturates both objectives. No unknown edge can change its score.
    saturated = can_saturate and total == min(len(a), len(b))
    score = None
    if not measure:
        status, reason = "not_evaluated", "label-only request"
    elif not a or not b:
        status, reason = "invalid", "composition requires two nonempty original groups"
    elif total is None or not (complete_labels or saturated):
        status, reason = "not_available", "a complete contribution needs qualified categories and extent evidence"
    else:
        status, reason = "computed", None
        score = min(1., total / max(len(a), len(b)))
    matches = [match for item in category_results.values() for match in item["matches"]]
    covered_a = {match["member_a"] for match in matches}
    covered_b = {match["member_b"] for match in matches}
    assignment = dict(method=ASSIGNMENT_METHOD, categories=category_results, matches=matches,
                      maximum_same_family_count=sum(item["maximum_same_family_count"] for item in category_results.values()),
                      same_family_count=sum(match["same_family"] for match in matches),
                      unmatched_a=sorted(key for key in a.keys() - covered_a
                                         if a[key]["category"]["category_id"] is not None
                                         and a[key]["category"]["category_id"] not in blocks),
                      unmatched_b=sorted(key for key in b.keys() - covered_b
                                         if b[key]["category"]["category_id"] is not None
                                         and b[key]["category"]["category_id"] not in blocks))
    if status == "computed":
        assignment.update(unmatched_a=sorted(a.keys() - covered_a), unmatched_b=sorted(b.keys() - covered_b))
    if not measure:
        scope, stop = (), "label-only request"
    elif proof["conclusion"] == "different":
        scope, stop = (), "category counts are proven different"
    elif proof["conclusion"] == "unknown":
        scope, stop = tuple(blocks), None
    elif "different" in decisions:
        scope, stop = (), "extent evidence can distinguish the original groups"
    elif "unknown" in decisions:
        scope, stop = (), "extent closeness is unproven"
    elif "close" in decisions:
        scope = tuple(category for category, item in category_results.items() if item["extent_conclusion"] == "close")
        stop = None
    else:
        scope, stop = (), "effective extent specifications resolve the original groups"
    for category in scope:
        block = blocks[category]
        for key in (*block.left, *block.right):
            if key in shape_tasks:
                prepared[key] = shape_tasks.pop(key)()
    form, similarity = _shape_result(a, b, proof, blocks, scope, prepared, relations, memo, recipe, refs, stop)
    return {**ids, "composition": {**base._composition(list(a.values()), list(b.values())),
                                    "category_composition": proof, "family_composition": family,
                                    "assignment": assignment},
            "form": form, "form_similarity": similarity, "relations": list(relations.values()),
            "composition_similarity": base._quantity(score, COMPOSITION_SCALE, refs, status=status, reason=reason)}


def calculate_group_form_scale_v5(groups, members, *, up, recipe, source_namespace, numeric_mode,
                                   pairs=None, numeric_pairs=(), runtime=None, reuse=True, prior_memo=None,
                                   source_fingerprint=None, dimension_policy=None):
    """Run semantic and numerical stages with independent, versioned original-group outputs."""
    groups = tuple(sorted(groups, key=lambda group: group.id))
    policy = validate_dimension_policy(dimension_policy)
    up = np.asarray(up, dtype=float)
    if (not isinstance(recipe, base.FormScaleRecipe) or up.shape != (3,) or not np.isfinite(up).all()
            or abs(float(np.linalg.norm(up)) - 1.) > 1e-12):
        raise ValueError("a validated recipe and finite unit up vector are required")
    up = up / np.linalg.norm(up)
    facts, signatures, families, family_signatures, cases, dimensions, fallback = plan_requests(
        groups, members, source_namespace=source_namespace, numeric_mode=numeric_mode,
        pairs=pairs, numeric_pairs=numeric_pairs, dimension_policy=policy)
    memo = v4.MetricMemo(reuse=reuse, runtime=runtime, prior=prior_memo if source_fingerprint else None)
    rows, prepared, shape_tasks = {}, {}, {}
    for key, fact in facts.items():
        rows[key], prepared[key] = v4._prepare(
            key, members.get(key), families[key], key in dimensions or key in fallback,
            up, recipe, source_fingerprint, memo, shape_tasks=shape_tasks,
            measure=key in dimensions)
        rows[key]["category"] = fact
    descriptions = {}
    for group in groups:
        ids = sorted(group.member_refs)
        member_rows = [rows[key] for key in ids]
        descriptions[group.id] = dict(group_id=group.id, member_ids=ids, member_count=len(ids), members=member_rows,
                                      source_refs=[group.source_id] if group.source_id else [],
                                      provenance=base._plain(group.provenance),
                                      type_counts=base._composition(member_rows, member_rows)["type_counts_a"],
                                      family_signature=family_signatures[group.id], category_signature=signatures[group.id])
    outputs = {}
    for (a, b), case in cases.items():
        identity = json.dumps([a, b], ensure_ascii=False, separators=(",", ":"))
        outputs[identity] = _pair(descriptions[a], descriptions[b], case, shape_tasks=shape_tasks, prepared=prepared,
                                  memo=memo, recipe=recipe, policy=policy, measure=numeric_mode != "labels")
    return {"groups": descriptions, "pairs": outputs, "recipe": asdict(recipe),
            "diagnostics": {"algorithm": ALGORITHM, "category_method": CATEGORY_METHOD,
                            "family_method": v4.FAMILY_METHOD, "assignment_method": ASSIGNMENT_METHOD,
                            "dimension_method": base.DIMENSION_METHOD, "dimension_policy": policy,
                            "numeric_mode": numeric_mode, "calibration": CALIBRATION,
                            "surface_moment_order": v4.DEGREE}}
