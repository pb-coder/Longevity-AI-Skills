# How weekly workout planning works

This describes the current weekly coach, from a request to the next review.
For commands and file locations, see the [workflow guide](WORKFLOW.md); the
[coach instructions](../workout-coach/SKILL.md) define the detailed behavior.

## From request to workout

1. **Read context.** The coach resolves the person, the requested week, session
   count, available dates and time. A tracker snapshot brings together goals,
   recorded restrictions, comparable training, progression references and
   data coverage. It includes the selected week's saved prescription, if any,
   and the latest applicable prior weekly prescription separately. A planned
   workout is not evidence that it was performed.
2. **Make coaching decisions.** The AI coach chooses the split, exercises,
   order and doses for the person's goals, constraints and available time.
   The snapshot prompts the coach to review the selection at an approximately
   six-week checkpoint, or when no earlier review is recorded, without asking
   the person to count weeks. A change in circumstances can prompt review sooner.
   It considers a small purposeful change, such as replacing an accessory with a
   suitable alternative, and records the decision. Variety can be a reason to
   change; equipment, restrictions, training purpose and available evidence
   decide whether an alternative fits. A review does not require a change.
   A completed change-or-keep decision starts the next checkpoint; a deferred
   review remains due. Reusing or amending the current week does not force a
   new review.
   Place priority work early when useful, accounting for fatigue and
   preferences. An unfamiliar exercise or uncertain equipment setup needs a
   cautious, effort-based starting dose, not a weight calculated from a
   different exercise.
3. **Validate and publish.** The coach drafts a structured week and sends it,
   together with the same snapshot, to the publisher. The publisher checks the
   period, session structure, canonical exercises, explicit exercise
   restrictions, dose format and revision history. It can warn about a dose or
   estimated set budget.
   If valid, it saves a versioned JSON prescription and a Markdown workout in
   the order authored. The JSON is the authoritative plan; Markdown is its
   workout-facing view.
4. **Train, log and review.** Completed workouts are logged separately. On a
   later review, the coach can compare the plan with available logs and current
   circumstances. Missing logs do not prove a session was skipped. The next
   plan should use that evidence rather than assume a previous choice worked.
   The compact coaching snapshot labels unmatched sessions and possible
   substitutions as log-matching estimates; the full historical report retains
   its existing field names for compatibility. Neither confirms an omission.

If the current week's plan still fits, the coach can return it instead of
creating another. A requested revision preserves earlier dated sessions and
their IDs. A stale snapshot requires a refresh; a history conflict or corruption
in the affected week blocks publication, while unrelated corruption produces a
warning. A selected week with unresolved history issues is reported in the
snapshot; an older fallback is not necessarily the current plan. A new block is recorded only
when explicitly started, not automatically at a calendar boundary.

New weekly prescriptions may contain an `exercise_review` record. Existing
weeks remain readable, but an older publisher that does not recognize this field
cannot reliably revise a new prescription. Update the coach and publisher on
each machine before revising those weeks; do not strip the record to bypass a
validation error, as that loses the review history.

## What the checks do—and do not—guarantee

The software prepares evidence and validates the prescription; it does **not**
independently generate the training plan or automatically rotate exercises.
The AI coach still has to interpret the evidence, select appropriate movements,
judge exercise order and review warnings. The review record confirms that a
decision was recorded; it does not guarantee a swap or prove that a change
preserves muscle coverage or is suitable. Validation does not prove that the
exercise selection is scientifically optimal, the prescribed load or estimated
duration is realistic, the equipment exists, or an unrecorded restriction is respected.
Those depend on accurate context and coaching judgment. A passing test suite
checks specified behavior, not the quality of every future plan.

`Bodyweight Squat` and `Glute Bridge` can be used as warm-ups or working sets.
Their weekly working sets must explicitly use `warmup: false`; logged working
sets use `set_role: "working"`. Historical unmarked logs remain unknown and
retain the earlier warm-up interpretation rather than inventing intent.
