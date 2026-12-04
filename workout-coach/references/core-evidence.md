# Core training: evidence and detailed selection

Load when core selection changes, adherence is poor, a core claim is questioned, or the short operational rules need explanation. Operational rules remain in [training-science.md](training-science.md#24-core-training).

## §24 Core Training

The abdominal wall can be a hypertrophy target. Choose appropriate exercises, progression and placement according to the person’s goals and what they can perform consistently.

**Scope of the word "core" in this system.** `core` means the **abdominal wall** — rectus
abdominis and the obliques. The spinal erectors are tracked separately as `erectors`. This is a logging convention, not a complete anatomical definition of the core (see §24.5 below).

### §24.1 Dose

Abdominal set targets are planning heuristics, not established individual minimum, maintenance, or maximum doses. Bed-rest and observational studies do not establish that zero direct sets maintain abdominal muscle in lifters. The current weekly prescription does not enforce a fixed core dose or frequency. `core_week_spec` and `muscle_volume_targets["core"]` are historical planning aids; choose direct core work when it serves the person's goals and fits their time and preferences.

A [randomized trial in postpartum women](https://pubmed.ncbi.nlm.nih.gov/37286390/) found an increase in rectus abdominis thickness after a 12-week curl-up program versus no intervention. It supports the possibility of a response to direct work, but does not establish an optimal weekly set count or directly generalize to all trainees.

**Do not justify ab volume by fibre type.** Rectus abdominis is ~55% type I (Häggmark &
Thorstensson 1979, Acta Physiol Scand 107(4):319-25) — ordinary, near vastus lateralis
(~32%) and nowhere near soleus (~70%). The same paper reports "large inter-individual
variations, whereas the differences between the different muscles were minor or
non-existent". No meta-analysis stratifies the volume dose-response by fibre type, and
fatigue-resistance is not the same as a higher hypertrophic dose requirement. Evidence
tier: **Thin** — this inference has no outcome data behind it, for any muscle.

### §24.2 Timing — when in the session

Place core work according to the person's priorities, expected fatigue, session flow and completion history. When strength in a particular lift is a priority, placing that lift earlier is often useful. A priority core movement can also come early, while fatigue before demanding lifts should be considered individually. A repeatedly skipped final exercise is a reason to consider earlier placement, a different exercise or a shorter plan; the last slot is not inherently forbidden. The weekly publisher does not enforce core or arm placement. See the [2026 ACSM overview](https://pmc.ncbi.nlm.nih.gov/articles/PMC12965823/) for the evidence on exercise order.

### §24.3 Selection

Loaded exercises can be convenient to track, while bodyweight movements and holds can progress through leverage, range, control or duration. Tracker limitations do not make a suitable unweighted movement ineffective. Choose the option the person can perform and tolerate.

**Options include loaded flexion and other movement categories.** These are examples, not mandatory slots or a rotation schedule.

**Flexion examples.** Choose an appropriate movement and progression for the person:

Examples include machines (Ab Crunch Machine, Stomach Press Machine), cables (Kneeling Cable Crunch, Standing Cable Crunch, Cable Reverse Crunch), hanging movements (Hanging Knee Raise, Hanging Leg Raise), and floor movements (Crunch, Reverse Crunch). These are options, not a universal progression ladder; difficulty and fit depend on setup and the individual.

**Other movement categories:**

| Category | Examples; difficulty depends on the person and setup |
|---|---|
| Anti-extension | Dead Bug, Plank, Hollow Body Hold, Ab Wheel Rollout, L-Sit |
| Anti-rotation | Bird Dog, Cable Pallof Press, Plate Around the World |
| Anti-lateral-flexion | Side Plank, Suitcase Carry |
| Rotation | Cable Woodchop (both directions), Cable Russian Twist, Landmine Rotation, Rotary Torso Machine, Russian Twist, Roman Chair Side Bend |
| Bilateral carry | Dumbbell Farmer Walk |

Anti-extension movements can be progressed through duration, leverage, range or external load where appropriate. The anti-rotation classification of Plate Around the World is a mechanical analogy, not a measured training outcome.

The historical `core_week_spec` checks belong to the legacy plan checker, not the current weekly publisher. Treat category and exercise counts as optional prompts, not universal targets.

**Consider fit and completion.** A prescribed exercise can help only if performed. Compare available logs and the person’s report before inferring that an unmatched exercise was skipped; incomplete logs do not establish non-completion. If a person reports regularly running out of time, discuss moving the exercise earlier, choosing a better-fitting option, or shortening the plan.

**Spinal flexion.** The claim that everyone must avoid spinal flexion is not established by animal-tissue experiments alone. Individual symptoms, tolerance and context matter; a diagnosis alone does not establish a universal exercise prohibition. Use a comfortable, appropriately progressed movement, and seek individualized clinical input when symptoms or restrictions warrant it.

**Pattern coverage.** Loaded flexion can be one useful choice for abdominal hypertrophy. Other core movements may fit a person's goals and constraints, and no externally loaded flexion movement is mandatory every week.

**Lengthened position.** Evidence for long-muscle-length training cannot be generalized to every abdominal movement. Holds and bodyweight movements can be progressed through duration, leverage, range, control or external load where appropriate.

**Regional coverage.** The rectus abdominis has regions, but the available evidence does not justify a universal upper- and lower-ab exercise pair. A [small MRI comparison](https://pubmed.ncbi.nlm.nih.gov/21209832/) observed regional and side-to-side differences between professional tennis players and controls; its cross-sectional design cannot establish which individual exercise produced those differences. Select crunches, leg raises or other suitable movements according to goals, tolerance and time. Acute activation differences should not be equated with long-term regional hypertrophy.

**Obliques.** A [cross-sectional MRI study](https://pubmed.ncbi.nlm.nih.gov/23724609/) found differences in lateral abdominal muscle volume in athletes. It cannot establish how a specific strength exercise affects waist circumference or justify a mandatory rotational dose. Choose rotation and anti-rotation work based on the person's goals, preferences and tolerance.

The tracker's `core` volume category is a simplified representation, not a complete anatomical or functional assessment of the trunk.

### §24.4 Progression

For loaded core exercises, double progression is one option: improve reps at an appropriate load, then increase load when the prescribed work is repeatable. Holds and bodyweight movements can progress via duration, leverage, range or control. Some of these changes are not represented in `estimated_1rm` or `progression_summary`; record or discuss them without assuming an exercise is ineffective merely because those summaries cannot show progress.

### §24.5 Compounds and direct core work

Squats, deadlifts and other compound movements engage trunk musculature; their contribution to abdominal hypertrophy is not established by the tracker’s counting convention. For example, an [acute EMG study](https://pubmed.ncbi.nlm.nih.gov/18296961/) compared muscle activity during free-weight and stability-ball exercises. Similar or non-significantly different EMG between exercises does not mean abdominal activation was absent, and the study did not measure long-term hypertrophy.

Direct abdominal work is a reasonable option for an abdominal hypertrophy goal, but its additional benefit over a person's existing training depends on the program and is not established by EMG alone. The tracker credits hinges and back extensions to `erectors` and does not assign squat or deadlift sets to `core`; these are accounting conventions, not evidence that abdominal muscles receive no stimulus. Avoid inventing an exact fractional-set value for a stabilizer.

### §24.6 Visibility

**Abdominal visibility depends on both body fat and muscle.** Several studies have not found a localized fat-loss advantage from exercise of a specific region:

- **[Vispute et al. 2011](https://pubmed.ncbi.nlm.nih.gov/21804427/)** (JSCR 25(9):2559-2564): N=24, 7 ab exercises, 5 d/wk for 6 weeks,
  isocaloric diet. **No significant effect on body weight, body fat %, android fat,
  abdominal circumference, or skinfolds.** The training worked — curl-up endurance rose from
  32 ± 9 to 47 ± 13 reps. The fat did not move.
- **[Katch et al. 1984](https://doi.org/10.1080/02701367.1984.10609359)** (Res Q Exerc Sport 55(3):242-247): 27 days, **5,004 sit-ups**, fat
  biopsies at abdominal, subscapular and gluteal sites. Cell diameter fell at **all three**
  with **no significant difference in rate between sites** — the trained site was not
  privileged.
- **[Ramírez-Campillo et al. 2013](https://pubmed.ncbi.nlm.nih.gov/23222084/)** (JSCR): 12 weeks of **single-leg** press, 960-1200
  reps/session. Fat loss was **significantly greater in the upper body and trunk than in the
  trained leg** (p<0.05).

A small [randomized trial](https://pubmed.ncbi.nlm.nih.gov/38010201/) reported localized differences after a specialized high-volume abdominal endurance program. Taken together, these findings do not establish reliable local fat loss from typical abdominal strength training.

**Do not overclaim visibility.** Visibility varies with muscle development, body-fat distribution, individual anatomy and other factors. No fixed body-fat percentage reliably predicts visible abs for everyone. Avoid promising that direct abdominal work will selectively remove fat or guarantee a particular appearance.

### §24.7 Core work and performance

Core work can be selected for abdominal hypertrophy, task-specific strength, capacity or preference. Do not promise that adding an abdominal exercise will automatically improve squat or deadlift strength. A [systematic review](https://pubmed.ncbi.nlm.nih.gov/22784233/) found limited evidence for a substantial transfer to athletic performance, with heterogeneous programs and outcomes; this does not prove that core work cannot benefit a specific task or person.

### §24.8 Practical guardrails

- Place core or arms where they fit the person's priorities and session flow; neither a first nor a last position is universally required.
- Treat the tracker's muscle credits as estimates. An exercise's absence from `core` counting does not prove the trunk is inactive.
- Use loading, duration, leverage, range or control to progress a suitable exercise; bodyweight holds are not inherently unprogressable.
- Do not infer completion, avoidance or discomfort from missing logs alone.
- Do not promise regional fat loss, guaranteed lift transfer or a body-fat percentage for visible abs.
- Do not present generic abdominal volume landmarks as established individual requirements.
