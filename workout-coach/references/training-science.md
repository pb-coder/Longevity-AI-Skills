# Training Science Reference

Use this reference for principles and evidence. The [weekly coach instructions](../SKILL.md) define the current workflow. The gate thresholds, strict set floors, fixed rotation cadence and mandatory review language in earlier programming examples describe the historical dated workflow. Use the person's goals, constraints and comparable performance to choose the week's intended dose.

## Quick Lookup

| When analyzing...                  | Consult |
|------------------------------------|---------|
| Weekly sets per muscle group       | §1 Volume |
| Whether sets are effective         | §2 Proximity to Failure |
| Session pacing / density           | §3 Rest Periods |
| Load appropriateness               | §4 Rep Ranges |
| Exercise quality / ROM choices     | §5 Lengthened Position |
| Weight/rep trends over time        | §6 Progressive Overload |
| Injury risk / load progression     | §7 Tendon-Muscle Mismatch |
| Push vs pull balance               | §8 Push-Pull Balance |
| Recovery state / session timing    | §9 HRV-Guided Training, §18 Recovery Signals |
| Cardio prescription / VO2 max      | §10 Cardio & Longevity |
| Fatigue management / periodization | §11 Deload Protocol |
| Diet, meds, demographics           | §12 User Context |
| Data gaps in the tracker           | §13 Tracker Blind Spots |
| Choosing a training split           | §14 Split Selection |
| Week-to-week progression within a block | §15 Mesocycle Structure |
| Set structure and exercise order   | §16 Set Structure and Exercise Order |
| Regional coverage within a muscle  | §17 Exercise Variation |
| Recovery score / sleep / resting HR | §18 Recovery Signals |
| Per-session HR interpretation       | §19 Per-Session HR |
| Daily activity / NEAT context       | §20 Daily Activity |
| Sleep depth and consistency         | §21 Sleep Depth & Consistency |
| Cold / ice bath timing vs strength  | §22 Cold Exposure & Hypertrophy |
| Vegan protein dose / leucine threshold | §23 Vegan Protein & Leucine |
| Core / abdominal programming        | §24 Core Training |
| Planning workouts / programming    | §1-§11, §14-§24 combined |
| Break, layoff, illness or a deliberately reduced dose | `detraining-and-minimal-dose.md` |
| No gym / bodyweight-only period, and what it cannot train | `no-equipment-training.md` |

---

## §1 Volume

Weekly hard sets are a useful planning estimate, not a precise biological dose: compound exercises train several muscles and individual response varies. More weekly volume can increase hypertrophy on average, with diminishing returns and substantial uncertainty about individual optima. The 2026 ACSM overview supports volume as a factor, not a universal minimum, maximum, or fixed per-session ceiling ([position stand](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/)).

Start with a dose consistent with recent tolerable training, available time and goals. Adjust gradually in light of performance, recovery, adherence and preference. `VOLUME_LANDMARKS` and fractional set credits in the tracker are rough decision aids; neither establishes an individual's minimum effective or maximum recoverable volume. Distribute work across sessions when useful for quality and logistics, rather than treating any set-count boundary as mandatory.

## §2 Proximity to Failure

Challenging sets across a range of loads can build muscle; training to momentary failure on every set is not necessary. Effort targets such as leaving 1–3 reps in reserve can be practical starting points, not guarantees of equal outcomes for every set or person ([ACSM 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/)). The tracker does not record RIR or RPE, so effort and the reason for a performance change cannot be inferred reliably from load and reps alone.

## §3 Rest Periods

>60s rest = small hypertrophic benefit via preserved volume load. No difference between 90s and 3min+ (Singer 2024, Bayesian meta-analysis). Old NSCA 30-60s recommendation outdated.

Practical: 90s-3min compounds, 60-90s isolation. Self-selected rest likely adequate.

## §4 Rep Ranges

A broad range of loads can build muscle when sets are sufficiently challenging. Heavier loads and practice of the intended lift are useful for maximal strength; practical rep ranges also depend on technique, available equipment, time and preference ([ACSM 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/)). Avoid treating a specific rep boundary as a biological switch between hypertrophy and endurance.

## §5 Lengthened Position

Some studies favor loading a muscle at longer lengths, but results vary by exercise, muscle and measurement site; this does not establish a universal ranking of exercises. A squat-versus-hip-thrust trial in untrained adults found similar glute growth over nine weeks despite different mechanics ([Plotkin et al. 2023](https://pubmed.ncbi.nlm.nih.gov/37877099/)). Evidence for regional effects remains uncertain and should not be generalized into a blanket rule ([review](https://pubmed.ncbi.nlm.nih.gov/40570881/)).

The catalog's ◆ marker describes a proposed lengthened-position emphasis, not proof of superiority. Choose a tolerable range of motion and a movement suited to the target, goal, equipment and preference. Hip thrusts, preacher curls and other shorter-position exercises remain valid options.

## §6 Progressive Overload

Use comparable training history to progress as ability permits: more reps at a given load, a manageable load increase, improved technique or an appropriate change in volume can all be useful. There is no universal weekly kilogram increment. Avoid increasing load, volume and unfamiliarity aggressively at once; a few unchanged sessions do not by themselves prove a plateau, especially without comparable effort and setup.

Bodyweight goals and rates belong to the person's agreed nutrition phase and individual context. Flat scale weight alone does not establish inadequate nutrition or failed training.

## §7 Tendon-Muscle Adaptation

Muscle and tendon adaptations may follow different time courses, but this does not establish a fixed injury threshold or a mandatory block duration. Progress loading and new movements gradually, consider symptoms and prior tolerance, and adjust when the person's report or circumstances warrant it. A sudden change in workload is context to review, not proof of injury risk or a diagnosis.

## §8 Push-Pull Balance

Include pushing and pulling appropriate to the person's goals, constraints and overall program. A universal ratio of strength or sets is not established; compare movement patterns, actual tolerance and priorities instead of enforcing a fixed pull-to-push ratio.

## §9 HRV-Guided Training

RMSSD 7-day rolling average. Morning, supine, before coffee.

Individual HRV trends can provide context, but do not diagnose overreaching or independently determine whether someone should train. Measurement conditions and other recovery information matter.

**Source note.** Health Export Kit carries no HRV (`capabilities.hrv` is False), so this lever is unavailable to the coach. The recovery score runs without it.

## §10 Cardio & Longevity

For general health, the [WHO adult guideline](https://www.who.int/europe/news-room/fact-sheets/item/physical-activity) recommends 150–300 minutes of moderate aerobic activity, 75–150 minutes of vigorous activity, or an equivalent combination per week, plus muscle strengthening on two or more days. These are population recommendations, not a requirement for 150 minutes specifically in a named heart-rate zone. Some activity is beneficial when a person is not yet meeting the recommendation; build up in a way that fits their situation.

A [2022 meta-analysis](https://pmc.ncbi.nlm.nih.gov/articles/PMC8891239/) found concurrent aerobic and strength training did not generally impair whole-muscle hypertrophy or maximal strength compared with strength training alone; the impact on explosive strength was more sensitive to same-session scheduling. The studies do not establish a universal 3–6-hour separation rule. Choose timing and modality for the person's priorities, fatigue, recovery and preferences.

### §10.1 VO2max interpretation

Wearable VO2max values are estimates with measurement uncertainty. Interpret repeated observations, measurement conditions and actual activity together; a flat or declining estimate alone does not establish a cause or require harder training. Goals and reasonable changes depend on the person.

## §11 Deload

A lighter week can be planned for accumulated fatigue, a demanding training phase, travel, preference or a return after interruption. Its timing and reduction should fit the individual; a 4–6-week calendar is a review prompt, not a proven requirement. Neither lack of a scheduled deload nor a tendon-adaptation study proves injury risk.

Evidence is limited and protocols differ. A small 2026 within-person study in untrained young men found similar quadriceps growth with scheduled reduced-volume weeks and continuous training; it does not establish a mandatory cadence ([Pancar et al.](https://www.nature.com/articles/s41598-026-40612-5)). A 2024 trial of a full week off found similar hypertrophy but some smaller strength gains compared with continuous training, and is not equivalent to every reduced-volume deload ([Coleman et al.](https://pubmed.ncbi.nlm.nih.gov/38274324/)).

Use performance across comparable sessions, reported fatigue, symptoms, life circumstances and training history together. A single bad session, wearable score or elapsed number of weeks is not enough on its own. Recorded `deloads` and `auto_deload_candidates` are history and imperfect prompts, respectively.

## §12 User Context

Do not store private person profiles in committed reference docs. Load
person-specific context from `<Person>/data/profile.csv`,
`<Person>/data/longevity/*.md`, and the tracker JSON emitted by
`scripts/read_tracker.py`.

Committed training-science references should stay generic: use the
evidence and limitations in this file, then apply them to the
private tracker data at runtime.

## §13 Tracker Blind Spots

Flag every report:
1. No effort column (RIR/RPE) — junk volume vs effective volume indistinguishable
2. No rest period tracking — session density invisible
3. Weight trends need multiple comparable observations over time. See the weekly phase review.
4. No protein intake — most important nutritional variable unmeasured

## §14 Split Selection

The split must match the user's available sessions per week. The choice of split type matters less than most people think.

**Key evidence:** When weekly volume is equated, split type (full-body vs. split routine) does not significantly affect strength or hypertrophy (Ramos-Campo et al. 2024, meta-analysis). Frequency per muscle group also has negligible independent effect on hypertrophy when volume is equated (Pelland et al. 2025, 67 studies, 2058 subjects). Schoenfeld et al. (2016) found 2x/week superior to 1x/week, but no clear advantage for 3x over 2x.

Choose the split to distribute training around the person's schedule, preferences and recovery. Two full-body days, upper/lower, or other splits can all work; no per-session ceiling or specific weekly frequency is mandatory. A muscle trained once per week is not automatically a problem if the overall plan fits the person.

## §15 Mesocycle Structure

Blocks can organize training and create opportunities to review progress, but neither a fixed 4–6-week duration nor a mandatory deload is established. Maintain productive, tolerable exercises and adjust dose, exercise or scheduling for a reason. Compare like-for-like setups and consider technique, effort, interruptions, adherence and the person's report before treating repeated unchanged results as a stall.

Double progression is one practical option: work within a chosen rep range, then increase load when the prescribed work is repeatable with suitable technique and effort. Select increments supported by the equipment and individual; the tracker's `next_dose` is a reference to review in context, not a command to override equipment differences. For unfamiliar exercises use a conservative effort-based starting dose.

## §16 Set Structure and Exercise Order

Use the person's stated preference for straight sets or pairings. Pairing compatible exercises can save time, but allow enough recovery for the intended performance and honor equipment and safety constraints.

Place the highest-priority or technically demanding work early when feasible, particularly the lift for which strength is the goal. The 2026 ACSM overview found exercise order affects strength outcomes, while the evidence did not show a clear hypertrophy advantage for a universal compound-first order ([position stand](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/)). An isolation or core exercise can come early when it is a priority or completion is a concern. Consider fatigue, warm-ups, equipment availability, and preferences rather than mechanically sorting exercises.

## §17 Exercise Variation

Exercise selection should balance tolerable continuity with useful variation. A roughly six-week review can support the person's preference for variety and keep the coach from overlooking alternatives. It is a scheduling choice, not proof that an exercise has become ineffective or a physiologically required swap. At that review, consider one or two suitable accessory replacements when they serve the person's goals and constraints; keeping the exercises can also be the right decision. Evidence on exercise variation is limited and does not establish a universal cadence ([Kassiano et al. 2022](https://pubmed.ncbi.nlm.nih.gov/35438660/); [ACSM 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/)).

Motivation can itself justify a change: a small eight-week trial of trained men found greater intrinsic motivation with randomly varied selection alongside broadly similar adaptations, but did not test a six-week swap ([Baz-Valle et al. 2019](https://pubmed.ncbi.nlm.nih.gov/31881066/)). Do not infer a hypertrophy plateau from unchanged loads alone: a trial of untrained young women found muscle growth with both fixed and progressively increased loads, although growth was greater with progression ([progressive overload trial](https://pubmed.ncbi.nlm.nih.gov/41718594/)). Compare like-for-like setups and account for effort, technique, time away and missing data before treating performance trends as meaningful.

Different movements can provide useful complementary coverage, but no particular pair of angles, grips or exercises is mandatory for everyone. For example, a small 2026 trial found different regional quadriceps responses to leg press and knee extension, without a clear whole-quadriceps advantage ([trial](https://pubmed.ncbi.nlm.nih.gov/41630124/)). Match selection to the person's goal, time, known equipment, tolerance and priorities; avoid inferring long-term hypertrophy from activation studies alone.

For a new exercise or an uncertain equipment setup, use a conservative effort-based starting dose. A percentage derived from a different exercise does not reliably establish effort or a safe starting ceiling. When returning to an exercise, consider a prior load only if the exercise, setup and load convention are genuinely comparable. Maintain enough continuity to interpret progress. Compare the latest available prescription with actual logs: a previously planned exercise is not proof it was performed.

## §18 Recovery Signals

Wearable-derived sleep and heart-rate trends can provide context, but their measurement limits and the person's report matter. The tracker's `recovery` score aggregates available signals; it is not a diagnosis or an independent prescription. Missing observations or imports do not mean a person is recovered, and a single score or night is not enough to mandate a structural training change. Interpret persistent changes alongside reported symptoms, training history, performance and life circumstances.

## §19 Per-Session HR

Average heart rate during strength training is affected by exercise choice, rest, fitness, conditions and other factors. It cannot establish lifting effort, muscle stimulus, fatigue or recovery, and a change in a per-muscle HR trend is not a validated deload trigger. Use it as descriptive context only; compare like activities and avoid fixed HR bands for lifting decisions.

## §20 Daily Activity

Activity outside formal workouts can contribute to aerobic activity and energy expenditure. The tracker's exercise and walking minutes are imperfect indicators: `exercise_min` is not a direct measure of all non-exercise activity, and neither duration nor a single threshold establishes energy balance, conditioning or recovery. Consider habitual movement with the person's reported activity, goals and total workload; do not infer underfeeding or automatically add or remove training from a wearable category.

## §21 Sleep Depth & Consistency

Sleep duration, timing, perceived sleep quality and daytime function are useful context. Consumer wearables estimate sleep stages imperfectly; their deep and REM percentages do not diagnose an individual deficit or prescribe a deload. Missing stage data is not evidence of poor sleep. Consider persistent sleep concerns and the person's report together instead of treating fixed sleep-stage or consistency thresholds as clinical rules.

## §22 Cold Exposure & Hypertrophy

Regular cold-water immersion immediately after resistance training may blunt some strength and hypertrophy adaptations. The [Roberts et al. 2015 trial](https://pmc.ncbi.nlm.nih.gov/articles/PMC4594298/) studied immersion shortly after exercise; it does not establish a safe 4–6-hour separation or generalize automatically to other cold modalities. If muscle growth is a priority, discuss the trade-off and avoid presenting a specific delay as proven. Recovery preferences and the intended training goal matter.

## §23 Vegan Protein & Leucine

Adequate total protein can support resistance training on either a plant-based or mixed diet; individual requirements depend on context and the evidence does not establish a universal 2.0–2.2 g/kg requirement.

Primary evidence:
- [Hevia-Larraín et al. 2021](https://pubmed.ncbi.nlm.nih.gov/33599941/) (Sports Med, N=38 untrained young men, 12 weeks, 1.6 g/kg matched): leg lean mass gain vegan +1.2 ± 1.0 kg vs omnivore +1.2 ± 0.8 kg; vastus lateralis CSA +2.2 ± 1.1 cm² vs +2.8 ± 1.0 cm², p > 0.05 across all between-group comparisons.
- Monteyne et al. 2023 (J Nutr): equivalent daily myofibrillar protein synthesis and leg lean mass in vegans vs omnivores at high protein intake.
- Pinckaers et al. 2021 (Br J Nutr): wheat protein, milk protein, and wheat-milk blend produce equivalent acute MPS in healthy young males. Casein-style "slow protein" advantage disappears when leucine threshold is met.

Per-meal leucine threshold: ~2.5-3.0 g of leucine to saturate mTORC1. Plant proteins are lower in leucine by mass (wheat ~7%, soy ~8%, whey ~11%), so vegans need a larger absolute protein dose per meal to clear the threshold. Practical rule: 30-40 g plant protein per meal, distributed across 3-5 meals to repeatedly trigger MPS.

Pre-sleep protein: there is no casein analogue in plants, but a pea + wheat blend (or a vital wheat gluten + pea protein shake) approximates slow release and balances limiting amino acids (wheat is low in lysine; pea is low in methionine). Acute MPS rates are equivalent (Pinckaers 2021).

Supplemental free leucine, BCAAs, EAAs, and HMB add no measurable hypertrophy benefit above a well-distributed 2.0-2.2 g/kg vegan diet. Don't recommend them for hypertrophy. (The "acute MPS amplitude" advantage shown in 3-hour isotope-tracer studies normalizes over 24-hour integration when total daily protein exceeds 1.6 g/kg.)

Creatine and vegans: 5 g/day monohydrate amplifies strength and lean-mass gains slightly more in vegans than omnivores due to lower baseline intramuscular phosphocreatine (Solis 2020, Burke 2003). Once intramuscular saturation is reached, the relevant marker is maintenance, not further dose escalation. The high creatinine artifact on standard eGFR is real and is addressed in `longevity-optimizer/references/biomarkers.md` Interpretation Notes.

## §24 Core Training

Choose direct abdominal and other trunk work according to the person's goals, tolerance and time. [Core evidence](core-evidence.md) discusses the limited evidence and exercise options. The legacy `core_week_spec` is a heuristic, not a mandatory weekly prescription or an established abdominal dose-response.

Place core or direct arms earlier when they are a priority or are repeatedly missed, while considering fatigue before later lifts. Neither must occupy or avoid a particular position. Loaded exercises, bodyweight movements and holds can all be useful; use a suitable progression and acknowledge what the tracker cannot measure. Adapt flexion and other movements to symptoms and individual constraints. Do not promise that core work selectively removes abdominal fat or necessarily improves squat or deadlift performance.
