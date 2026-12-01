# MuJoCo example: wineglass handover

A Kinova Gen3 (7 DoF) with a Robotiq 2F-85 gripper hands a wineglass to a human
in MuJoCo. The ontology's robot individual is called `Kinova`; the OWL files,
the Prolog files and the top-level README do not say which Kinova model was used
in the original work, so the Gen3 is a choice made for this example (it is the
Kinova arm available in MuJoCo Menagerie). This is the case study
modelled in `owl/organizing_table.owl` (task `handOver_wineGlass`, plan
`transit-pickUp-move-release`, goal `handOverWineglassToHuman`, threat event
"The environment is cluttered"). After each simulated run the script

1. asserts what was observed as individuals and property values, using classes
   and properties from the OWL files,
2. queries the knowledge base with Python versions of the predicates in
   `prolog/orgTab.pl`,
3. prints the trust-related interpretation and uses it to choose the robot's
   behaviour in the next run,
4. checks the interpretation against the expected one and prints `PASS` or `FAIL`.

A recording of the three runs is in [demo.mp4](demo.mp4).

## The three runs

| Run | Scene | Speed | What happens in simulation | Interpretation |
|---|---|---|---|---|
| 1 `clear_table` | glass alone on the table | nominal | glass is placed on the human's palm | not a `RiskySituation`; `Delegation` (a `TrustAct`); `Performance-basedTrust` |
| 2 `cluttered_table` | five extra objects, one tall carton next to the glass | nominal | the glass hits the carton and is knocked out of the gripper | `RiskySituation`, `isHarmful`; `Intervention` and `ChangeBehaviour` (both `disTrustAct`); recommendation `robot-slow-down-speed` |
| 3 `cluttered_table_after_recommendation` | same as run 2 | 0.4 x nominal, because run 2 returned `robot-slow-down-speed` | glass is placed on the human's palm | `RiskySituation`, `isSlightlyHarmful`; `Delegation`; `Performance-basedTrust` |

The speed of run 3 is not hard-coded: it is read from the recommendation that
the query returns after run 2.

## How to run

From the repository root, with the packages in `requirements.txt` installed:

    python mujoco_example/run.py                    # headless, about 1 s
    python mujoco_example/run.py --record out.mp4   # also writes a video
    mjpython mujoco_example/run.py --view           # interactive viewer

On macOS the viewer needs `mjpython` (installed with the `mujoco` package); on
Linux and Windows use `python`. The script exits with status 0 on `PASS` and 1
on `FAIL`. SWI-Prolog, PySWIP and Java are not needed. The Gen3 and 2F-85
models come from MuJoCo Menagerie and are downloaded once by
`robot_descriptions`.

## Expected output (shortened)

    Loaded 2762 triples from .../owl
    Trustor: Mohammed   Trustee: Kinova (simulated as a Kinova Gen3 with a Robotiq 2F-85 gripper)
    ...
    === Run 1: clear_table (cluttered=False, speed scale=1.00) ===
        glass on the human's palm: True ...
        find_risky_sit            : RiskySituation=False, harm=None
        TrustAct                  : Delegation (situation_clear_table_delegation)
        disTrustAct               : none
        Trust                     : Performance-basedTrust (situation_clear_table_trust)
      check: ok
    === Run 2: cluttered_table (cluttered=True, speed scale=1.00) ===
        glass/robot hit clutter  : True
        glass on the human's palm: False ...
        threat events in situation: threatEvent: The environment is cluttered
        find_risky_sit            : RiskySituation=True, harm=isHarmful
        disTrustAct               : ChangeBehaviour (...), Intervention (...)
        Recommendation            : robot-slow-down-speed
      next behaviour: apply robot-slow-down-speed -> speed scale 0.40 for the next run
      check: ok
    === Run 3: cluttered_table_after_recommendation (cluttered=True, speed scale=0.40) ===
        glass on the human's palm: True ...
        find_risky_sit            : RiskySituation=True, harm=isSlightlyHarmful
        TrustAct                  : Delegation (...)
      check: ok
    Summary: clear_table=ok, cluttered_table=ok, cluttered_table_after_recommendation=ok
    RESULT: PASS

## Files

| File | Content |
|---|---|
| `run.py` | runs the three conditions, prints and checks the interpretation |
| `handover_sim.py` | Gen3 + 2F-85 model, MuJoCo scene and scripted controller; knows nothing about the ontology |
| `trust_kb.py` | loads the OWL files with rdflib, asserts the observed facts, Python versions of the Prolog predicates |
| `example_rules.py` | the rules that are **not** in the ontology (see below) |
| `demo.mp4` | recording of the three runs made with `--record` |

## What comes from the ontology

All three OWL files are loaded locally: `trust.owl` (the repository's copy of
DUL), `trust_architecture.owl` and `organizing_table.owl`. The script stops if
one of the names below is missing from them.

Existing individuals that are reused: `Kinova` (the robot), `Mohammed`, `handOver_wineGlass`, `transit-pickUp-move-release`,
`handOverWineglassToHuman`, `wineGlass`, `threatEvent`, `vulnerability`,
`robot-slow-down-speed`.

Classes: `dul:Situation`, `dul:Goal`, `RiskySituation`, `ThreatEvent`,
`Transfer`, `Error`, `TrustAct`, `Delegation`, `disTrustAct`, `Intervention`,
`ChangeBehaviour`, `Trust`, `Performance-basedTrust`, `Recommendation`, `Human`.

Properties: `dul:hasConstituent`, `dul:includesAction`, `dul:includesAgent`,
`dul:executesTask`, `dul:satisfies`, `dul:isIntroducedBy`, `performs`,
`isResultedIn`, `delegates`, `intervenes` / `nullIntervention`, `dependsOn`,
`hasFactor`, `isTriggeredBy`, `isRecoveredFrom`, `hasVulnerability`,
`isHarmful`, `isSlightlyHarmful`, `hasSubTask`, `hasPlan`, `hasCapability` /
`hasNoCapability`, and the data properties `goal`, `capability`, `threat`,
`vulnerability`.

Facts asserted for a run (new individuals are in the namespace
`http://example.org/trust-ontology/mujoco_example#`):

- `situation_<run>` is a `dul:Situation` with the task and the glass as
  constituents, as in the repository's `risky-situation` individual; it includes
  the agents `Kinova` and `Mohammed` and the action `transfer_<run>` (a `Transfer`
  performed by `Kinova`).
- If clutter objects are on the table, `threatEvent` is added as a constituent.
- If the glass ends upright on the palm, the situation `dul:satisfies`
  `handOverWineglassToHuman`; otherwise the action `isResultedIn` an `Error`.

## Queries and the Prolog predicates they mirror

| Python (`trust_kb.py`) | Prolog (`prolog/orgTab.pl`) |
|---|---|
| `rdf_has` (also matches sub-properties) | `rdf_has/3` |
| `find_subclass` | `find_subclass(Class, SubClass)` |
| `find_goal` | `find_goal(Robot, Goal)` |
| `find_robot_capability` | `find_robot_capability(Robot, Capability)` |
| `which_robot_has_capability` | `which_robot_has_capability(Robot, CapabilityOf)` |
| `find_task_with_human` | `find_task_with_human(Task, Human)` |
| `find_threat` | `find_threat(Event, Threat)` |
| `find_vulnerability` | `find_vulnerability(Vulnerability, Agent, Threat, Type)` |
| `find_sit_low_risk` | `find_sit_low_risk(LowRisk, Situation)` |
| `find_risky_sit` | `find_risky_sit(Risk, Situation, Type)` |

`instances_depending_on` and `recommendations_for` have no Prolog counterpart;
they combine `find_subclass` and `rdf_has` to list the `TrustAct`, `disTrustAct`,
`Trust` and `Recommendation` individuals attached to a situation.

## What is not from the ontology

The OWL files define vocabulary and a few individuals. They contain no rule that
classifies an observed execution. That step is written for this example and kept
in `example_rules.py` as five SPARQL updates:

1. a situation with a `ThreatEvent` that introduces a vulnerability of the acting
   robot is a `RiskySituation` (follows the comment on `RiskySituation`);
2. a `RiskySituation` whose action resulted in an `Error` `isHarmful`;
3. a `RiskySituation` without an `Error` `isSlightlyHarmful`;
4. goal satisfied and no `Error`: `Delegation`, `nullIntervention`,
   `Performance-basedTrust`;
5. `Error` in a harmful situation: `Intervention`, `ChangeBehaviour`, and the
   recommendation `robot-slow-down-speed`.

The mapping of `robot-slow-down-speed` to the speed factor 0.4 is also in that
file. These rules are one possible reading, not a result of the ontology, and no
OWL reasoner is run.

## Limits

- The task is scripted. The failure in run 2 follows from the controller design:
  way-points are time based and the commanded target is low-pass filtered, so at
  nominal speed the path cuts the corner between lifting and moving sideways and
  the glass hits the carton; at 0.4 x speed it clears the carton by about 1.5 cm.
  The contact, the loss of the glass and the placement are simulated, not
  scripted.
- The human is a fixed palm and forearm. Trust is not measured from a person;
  the trust and distrust acts are produced by the example rules.
- The glass is three cylinders with no liquid. The vulnerability text in the
  ontology ("the robot can drop the liquid inside the cup ...") is only printed.
- The ontology names the robot `Kinova` without a model. The simulated arm is a
  Gen3 with a Robotiq 2F-85; it may not be the arm and gripper of the original
  study.
- Changes to the Menagerie models, all in `build_robot()` in `handover_sim.py`:
  the 2F-85 `base` body is attached to the Gen3 bracelet link at the pose given
  in the Menagerie Gen3 README; the contact pair base link / first link is
  excluded because their collision meshes overlap and block joint 1; gravity
  compensation is enabled for the robot bodies, because the model only has
  position actuators. The table is low (10 cm) so that the top-down carry stays
  inside the arm's workspace.
- The ontology states that `risky-situation` `prevents` `topGrasp`. The example
  always uses a top grasp and does not use `prevents`.
- `organizing_table_modified.owl`, `orgTab_modified.pl` and `trust.pl` are not
  used.
- Only sub-property and sub-class closure are computed. Restrictions,
  equivalences and disjointness in the OWL files are not reasoned over.
- Tested with MuJoCo 4.0.1, rdflib 7.6.0, Python 3.11 on macOS (arm64). The
  outcome of runs 1, 2 and 3 was the same for nine glass start positions (the
  nominal one, 6 mm shifts along x and y, 4 mm diagonal shifts); other platforms
  were not tested.
