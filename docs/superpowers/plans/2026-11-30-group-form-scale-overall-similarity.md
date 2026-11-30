# Furniture Group Overall Similarity Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish numeric evidence from decisive category counts and extents in the final furniture-group indicator and use same-category form for the remaining refinement.

**Architecture:** Add an opt-in v6 pair output on top of the v5 kernel. Keep the legacy and evidence channels readable, show composition and overall similarity as the v6 headline scores, and relay the saved scoring basis and scoped form evidence in the views.

**Tech Stack:** Python 3.12 and pytest via Pixi, the existing IFC runner and static HTML/Matplotlib views, and the existing isolated JJ workspace.

**Spec:** [家具组综合相似度输出设计](../specs/2026-11-30-group-form-scale-overall-similarity-design.md)

## Global Constraints

- Targets are original furniture-group pairs. Numeric scores stay on [0, 1]. Only opted-in v6 adds the new channel.
- Retain v5 class/family evidence, numerical requests and member identities. Dedicated viewers read the saved evidence. Preserve prior JJ and output artifacts.

## Review Focus

- Decisive counts or extents can publish a real score with zero form work.
- Partial shape contributes only measured original-member mass. Failed shape is visible alongside the available composition basis.
- Missing composition is distinguishable from zero. Proven count difference may give a strict upper bound.
- Every view displays the correct v6 metric title, score, and state. Earlier artifacts retain their original score labels.
- Exhaustive replay compares the new channel as well as both underlying evidence scores.

## Tasks

- [x] **Publish.** Add `overall_similarity(pair)` as the v6 output function in `features/group_form_scale_v6.py`. First exercise the new pair channel in `test/test_group_form_scale_v6.py` for early stopping, scoped adjustment, missing evidence and cache identity. In `features/group_form_scale_evidence_package.py`, reuse the v5 kernel and bind the distinct v6 schema, channel and output function identity. Verify the focused tests.
- [x] **Read and display.** Exercise v6 readback and the two exact headline keys in the same test file. Extend the IFC runner and its exhaustive comparison, the result/plan readback and both static renderers. Cover previous raw view versions and preserve the existing shape evidence in the pair details.
- [x] **Replay and review.** Run concentrated Pixi tests and real IFC cold, warm and exhaustive comparisons. Build the interactive plan and static figures, check real G01 pair readings, and record receipts in the implementation ledger and architecture. Obtain independent review and save the changes as a local JJ checkpoint.

[Implementation and real IFC receipts](../../project/evidence/group-form-scale-implementation-v1.md#overall-similarity-v6-trial)
