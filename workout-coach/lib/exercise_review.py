"""Scheduling evidence for a periodic, coach-authored exercise review.

The interval is a user-facing planning preference, not a physiological rule.
Published prescriptions are the durable review history; legacy weeks without
review metadata remain valid and lead to an initial assessment.
"""
from __future__ import annotations

from datetime import date, timedelta

from shared.exercise_roles import catalog_excludes_work


REVIEW_INTERVAL_DAYS = 42


def _date(value):
    try:
        parsed = date.fromisoformat(value) if isinstance(value, str) else None
        return parsed if parsed is not None and parsed.isoformat() == value else None
    except ValueError:
        return None


def review_status(as_of: date, week_start: str, published: list[dict], *,
                  existing_week=None, history_incomplete=False) -> dict:
    """Return the review prompt from latest as-of authoritative week revisions.

    `published` must already exclude unreadable and ambiguous revisions, and
    contain only the latest revision known for each week as of `as_of`.
    A deferred event never resets the completed-review clock. A later
    pre-published week cannot suppress a review for an earlier target week.
    """
    target = _date(week_start)
    completed = []
    for record in published:
        doc = record.get('prescription') if isinstance(record, dict) else None
        if not isinstance(doc, dict):
            continue
        start, written = _date(doc.get('week_start')), _date(doc.get('as_of'))
        review = doc.get('exercise_review')
        if not target or not start or start > target or not written or written > as_of or not isinstance(review, dict):
            continue
        reviewed = _date(review.get('reviewed_on'))
        if (review.get('outcome') in ('changed', 'kept') and reviewed
                and reviewed <= written and reviewed <= as_of):
            completed.append(reviewed)
    last = max(completed, default=None)
    next_review = last + timedelta(days=REVIEW_INTERVAL_DAYS) if last else None
    state = 'initial' if last is None else 'due' if as_of >= next_review else 'not_due'
    status = {
        'state': state,
        # Revisiting or amending an existing week does not trigger a rewrite.
        'required': existing_week is None and state in ('initial', 'due'),
        'last_reviewed_on': last.isoformat() if last else None,
        'next_review_on': next_review.isoformat() if next_review else None,
        'interval_days': REVIEW_INTERVAL_DAYS,
    }
    if history_incomplete:
        status['history_incomplete'] = True
    return status


def planned_exercises(doc: dict, catalog: dict) -> set[tuple[str, str]] | None:
    """Working exercise names and variants, or None when not comparable.

    These are prescriptions, not proof of completion. Avoid silently
    declaring a change from malformed or absent history.
    """
    sessions = doc.get('sessions') if isinstance(doc, dict) else None
    if not isinstance(sessions, list) or not sessions:
        return None
    result = set()
    for session in sessions:
        exercises = session.get('exercises') if isinstance(session, dict) else None
        if not isinstance(exercises, list) or not exercises:
            return None
        for exercise in exercises:
            if not isinstance(exercise, dict) or not isinstance(exercise.get('name'), str):
                return None
            sets = exercise.get('sets')
            if not isinstance(sets, list) or not sets or any(not isinstance(item, dict) for item in sets):
                return None
            name = exercise['name'].strip()
            variant = exercise.get('variant') or ''
            if not name or not isinstance(variant, str):
                return None
            meta = catalog.get(name.casefold(), {})
            if any(not item.get('warmup') and not catalog_excludes_work(
                    meta, explicit_work=item.get('warmup') is False) for item in sets):
                result.add((name.casefold(), variant.strip().casefold()))
    return result or None
