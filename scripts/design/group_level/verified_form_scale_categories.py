"""Optional reviewed category vocabulary for designated exact-revision runners."""

import json
from pathlib import Path

if __package__.count(".") == 3:
    from ....adapters.ifc_form_scale import validate_category_mapping
else:
    from adapters.ifc_form_scale import validate_category_mapping


VERIFIED_CATEGORY_MAPS = {
    "1c97e93d5c6f6e2f2430816aca2d2f72bb44fed1ac98afa3aed567ae905cc077": {
        "CHAIR_CozyChair": "chair", "CHAIR_NormalChair": "chair", "TABLE_StandardCaffeeTable": "table",
    },
}


def category_mapping_for_revision(namespace, *, path=None):
    """Return only a vocabulary attesting the requested source content revision."""
    payload = (json.loads(Path(path).read_text(encoding="utf-8")) if path is not None else
               {"source_sha256": namespace, "categories": VERIFIED_CATEGORY_MAPS.get(namespace, {})})
    return validate_category_mapping(payload, namespace)
