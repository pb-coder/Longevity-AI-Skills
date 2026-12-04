"""Explicit work for movements that can also be warm-ups.

Old logs did not encode set intent, so an unmarked row retains the catalog's
historical warm-up classification. Only an explicit role changes that result.
"""

import re
from functools import lru_cache

_WARMUP_MARKER_RE = re.compile(r"\(\s*warm[\s-]?up\s*\)", re.IGNORECASE)
_WARMUP_WORD_RE = re.compile(r"\bwarm[\s-]?up\b", re.IGNORECASE)
_WARMUP_NEGATED_RE = re.compile(
    r"\b(?:no|without|skip(?:ped|ping)?|don'?t|not?)\s+warm[\s-]?up\b",
    re.IGNORECASE,
)


def notes_has_warmup(notes) -> bool:
    """Interpret the established warm-up marker without matching negations."""
    if not notes:
        return False
    text = str(notes)
    if _WARMUP_MARKER_RE.search(text):
        return True
    if _WARMUP_NEGATED_RE.search(text):
        return False
    return bool(_WARMUP_WORD_RE.search(text))


def notes_conflict_working(notes) -> bool:
    """Detect an explicit warm-up label, not a passing contextual mention."""
    if not notes:
        return False
    text = str(notes).strip()
    return bool(_WARMUP_MARKER_RE.search(text)
                or re.match(r"^warm[\s-]?up(?:$|\s*[,;:]|\s+(?:set|only)\b)", text, re.IGNORECASE))


DUAL_USE_EXERCISES = {
    # Primary, synergists, catalog pattern when explicitly used for work.
    "bodyweight squat": ("quads", ("glutes",), "Squat Pattern (Compound)"),
    "glute bridge": ("glutes", ("hamstrings",), "Compound"),
}


@lru_cache(maxsize=4)
def _excluded_explicit_strength_names(path: str, mtime_ns: int, size: int) -> frozenset[str]:
    # Read categories from the shared catalog, rather than maintaining a
    # second list of wellness/cardio exercises in the monthly writer.
    from .exercises_database import parse_database, entry_canonical_name
    data = parse_database()
    return frozenset(
        entry_canonical_name(entry).casefold()
        for category in ("CARDIO", "WELLNESS", "WARMUP")
        for entries in (data["muscles"].get(category, {}).get("sections", {}).values())
        for entry in entries
        if entry_canonical_name(entry).casefold() not in DUAL_USE_EXERCISES
    )


def explicit_strength_exercise(name) -> bool:
    """Whether an explicitly working exercise may identify strength work."""
    from .exercises_database import DATABASE_PATH
    stat = DATABASE_PATH.stat()
    return str(name or "").strip().casefold() not in _excluded_explicit_strength_names(
        str(DATABASE_PATH), stat.st_mtime_ns, stat.st_size)


def catalog_excludes_work(meta: dict, *, explicit_work: bool = False) -> bool:
    """Whether catalog classification excludes an otherwise valid set."""
    if meta.get("is_cardio") or meta.get("is_wellness"):
        return True
    return bool(meta.get("is_warmup") and not (meta.get("is_dual_use") and explicit_work))


def explicitly_planned_work(slot: dict) -> bool:
    """A weekly set's explicit ``warmup: false`` distinguishes dual use."""
    return any(isinstance(item, dict) and item.get("warmup") is False
               for item in slot.get("structured_sets") or [])
