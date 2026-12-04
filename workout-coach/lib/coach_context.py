"""Planning projection of a weekly tracker snapshot.

The full snapshot remains available for detailed review. This projection keeps
prescriptions, restrictions, progression and reference evidence intact.
"""
from __future__ import annotations

from datetime import date, timedelta

# Only fields used in planning belong in this view. New report fields stay
# out until explicitly selected, including fields with private profile details.
_PLANNING_FIELDS = frozenset({
    "today", "weekly_plan", "observation_coverage", "existing_week", "prior_week",
    "exercise_fit", "data_source", "capabilities", "auto_cardio_enabled",
    "monthly_sessions", "weekly_volume_per_muscle", "estimated_1rm",
    "progression_summary", "stale_exercises", "unknown_exercises", "adherence",
    "next_dose", "block", "rotation_candidates", "muscle_priority_tiers",
    "muscle_volume_targets", "strength_sessions_per_week", "last_session_type",
    "last_session_type_reason", "volume_landmark_unit", "deloads",
    "auto_deload_candidates", "cardio_last_28d", "cardio_hr_zones_28d",
    "swim_summary", "sleep_summary", "nutrition_phase", "daily_activity_28d",
    "energy_28d", "recovery", "training_load", "training_load_by_modality",
    "hr_at_volume_divergence", "bodyweight_latest", "bodyweight_trend_kg_per_week",
    "bodyweight_trend", "waist_latest", "waist_trend_cm_per_4w", "body_fat_latest",
    "body_fat_trend_pct_per_4w", "lean_mass_latest", "lean_mass_trend_kg_per_4w",
    "vo2max_latest", "vo2max_trend_per_4w", "session_target_min",
    "target_working_sets", "session_time_model", "hr_recovery", "acwr",
    "sleep_regularity",
})


# The legacy ledger measures matches in a potentially incomplete log. Its
# original names imply attendance or refusal, which cannot be inferred. Keep
# numeric observations while naming this model-facing projection precisely.
_LOG_LABELS = {
    "sessions_performed": "sessions_matched_to_logs",
    "workouts_never_done": "workout_indices_without_log_match",
    "missed_sessions": "sessions_without_log_match",
    "sessions_missed": "windows_without_session_log_match",
    "missed_workouts": "workouts_without_log_match",
    "missed": "unmatched",
    "sets_performed": "logged_sets_for_planned_exercises",
    "performed_sets": "logged_sets_for_exercise",
    "ever_logged": "seen_in_loaded_logs",
    "consecutive_unperformed": "consecutive_windows_without_logged_sets",
    "prescriptions_tested": "windows_with_session_log_match",
    "tested_count": "windows_with_session_log_match",
    "tested": "session_log_matched",
    "tested_prescribed_sets": "sets_prescribed_in_matched_sessions",
    "sets_prescribed_tested": "sets_prescribed_in_matched_sessions",
    "completion_rate": "logged_set_match_rate",
    "tested_completion_rate": "matched_sessions_logged_set_rate",
    "closed_completion_rate": "closed_logged_set_match_rate",
    "isolation_completion_rate": "isolation_logged_set_match_rate",
    "compound_completion_rate": "compound_logged_set_match_rate",
    "benched": "exercise_review_candidates",
    "bench_blocked": "exercise_review_candidates_limited_coverage",
    "never_performed": "not_logged_in_matched_sessions",
    "substitutions": "possible_substitutions",
}


def _log_observations(value):
    if isinstance(value, list):
        return [_log_observations(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = {}
    for key, item in value.items():
        if key == "bench_prompt":
            if isinstance(item, dict):
                result["exercise_review_prompt"] = {
                    k: item[k] for k in ("exercise", "n_awaiting_answer") if k in item
                }
            continue
        if key == "reason" and "disposition" in value and "exercise" in value:
            continue  # The legacy reason asserts an omission as a fact.
        if key == "blocked_reason":
            continue  # Legacy fixed route floors are not mandatory.
        result[_LOG_LABELS.get(key, key)] = _log_observations(item)
    return result


def _flat_slots_cover_sessions(block: dict) -> bool:
    """Remove grouped duplication only when every grouped field survives."""
    sessions, slots = block.get("sessions"), block.get("slots")
    if not isinstance(sessions, dict) or not isinstance(slots, list):
        return False
    for session_type, entries in sessions.items():
        if not isinstance(entries, list):
            return False
        for entry in entries:
            if not isinstance(entry, dict) or not any(
                isinstance(slot, dict) and slot.get("session_type") == session_type
                and all(slot.get(k) == v for k, v in entry.items())
                for slot in slots
            ):
                return False
    return True


def coach_context(snapshot: dict) -> dict:
    """Return a compact planning projection without mutating the snapshot."""
    result = {key: value for key, value in snapshot.items() if key in _PLANNING_FIELDS}
    weekly = result.get("weekly_plan")
    if isinstance(weekly, dict):
        existing = result.get("existing_week") or {}
        result["weekly_plan"] = {**weekly, "observed_revision": existing.get("revision", 0)}
    adherence = result.get("adherence")
    if isinstance(adherence, dict):
        result["adherence"] = {
            **_log_observations(adherence),
            "interpretation": (
                "Counts and rates compare prescriptions with available logs; "
                "matching can be uncertain and logs can be incomplete. An unmatched "
                "session or set is not proof of a missed workout, refusal, or "
                "substitution. Confirm before changing exercise selection."
            ),
        }
    rotation = result.get("rotation_candidates")
    if isinstance(rotation, dict):
        # A same-pattern sibling is not a validated way to infer a starting
        # weight for an unfamiliar movement. Keep the candidate identities,
        # but suppress transfer coefficients, derived kg and confidence in
        # this model-facing view. The full legacy report remains unchanged;
        # same-exercise comparable `next_dose` references are unaffected.
        omitted = {"derivation", "novelty_discount", "compound_cap", "target_reps", "coach_candidates"}
        safe = {key: value for key, value in rotation.items() if key not in omitted}
        # Candidate identities for the coach are selected independently of
        # speculative sibling-load calculations. Older inputs without this
        # projection still receive the conservative sanitization below.
        if isinstance(rotation.get("coach_candidates"), list):
            safe["candidates"] = rotation["coach_candidates"]
        if isinstance(safe.get("candidates"), list):
            safe["candidates"] = [
                {**{k: v for k, v in entry.items() if k not in {
                    "load_kg", "ref", "ref_e1rm_kg", "ref_last", "transfer", "confidence", "note"
                }}, "load_basis": "bodyweight" if entry.get("load_basis") == "bodyweight" else "effort_based"}
                if isinstance(entry, dict) else entry for entry in safe["candidates"]
            ]
        safe["starting_load_guidance"] = (
            "For unfamiliar movements or uncertain setups, use a conservative "
            "effort-based first dose; no cross-exercise starting load is established."
        )
        result["rotation_candidates"] = safe
    block = result.get("block")
    if isinstance(block, dict):
        # These fields encode legacy mandatory core/deload rules and an old
        # publication command, not instructions for the weekly coach. The
        # underlying cadence observations remain available as review prompts.
        omitted = {"core_spec", "persist_with", "deload_prescribed", "deload_reason", "deload_source"}
        if _flat_slots_cover_sessions(block):
            omitted.add("sessions")
        result["block"] = {key: value for key, value in block.items() if key not in omitted}
        if "pending_reconciliation" in result["block"]:
            result["block"]["possible_exercise_substitutions"] = result["block"].pop("pending_reconciliation")
        for field in ("slots",):
            if isinstance(result["block"].get(field), list):
                result["block"][field] = [
                    {("possibly_performed_instead" if k == "performed_instead" else k): v
                     for k, v in slot.items()} if isinstance(slot, dict) else slot
                    for slot in result["block"][field]
                ]
        if isinstance(result["block"].get("sessions"), dict):
            result["block"]["sessions"] = {
                key: [{("possibly_performed_instead" if k == "performed_instead" else k): v
                       for k, v in slot.items()} if isinstance(slot, dict) else slot
                      for slot in entries] if isinstance(entries, list) else entries
                for key, entries in result["block"]["sessions"].items()
            }
    sessions = result.get("monthly_sessions")
    try:
        as_of = date.fromisoformat(result["today"])
    except (KeyError, TypeError, ValueError):
        as_of = None
    if isinstance(sessions, list) and as_of:
        start = (as_of - timedelta(days=27)).isoformat()
        # Keep malformed dates instead of silently losing potentially relevant data.
        recent = []
        for entry in sessions:
            try:
                day = date.fromisoformat(entry.get("date"))
            except (AttributeError, TypeError, ValueError):
                recent.append(entry)
            else:
                if day.isoformat() >= start:
                    recent.append(entry)
        result["monthly_sessions"] = recent
        result["monthly_sessions_coverage"] = {
            "start_date": start, "end_date": as_of.isoformat(),
            "omitted_older_count": len(sessions) - len(recent),
            "note": "Summaries are limited to the last 28 days; see the full weekly snapshot for older history.",
        }
    return result
