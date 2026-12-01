"""Wineglass handover in MuJoCo, interpreted with the trust ontology.

A Kinova Gen3 with a Robotiq 2F-85 gripper hands a wineglass to a human under
three conditions.  After
each run the observed facts are asserted with the ontology's classes and
properties, the knowledge base is queried the way prolog/orgTab.pl does, and
the trust-related interpretation is printed and checked.

    python mujoco_example/run.py                    # headless, prints PASS/FAIL
    python mujoco_example/run.py --record out.mp4   # also writes a video
    mjpython mujoco_example/run.py --view           # interactive viewer (macOS: mjpython)
"""
from __future__ import annotations

import argparse
import sys
import time

import example_rules
import trust_kb as kb
from handover_sim import HandoverSim

NOMINAL_SPEED = 1.0
CAMERA_LOOKAT = [0.40, 0.03, 0.31]
CAMERA_DISTANCE, CAMERA_AZIMUTH, CAMERA_ELEVATION = 1.3, 205.0, -20.0

# id, cluttered scene?, expected interpretation.  The speed of a run is not
# listed here: it is 1.0 unless the previous run produced a recommendation.
CONDITIONS = [
    ("clear_table", False,
     dict(risky_situation=False, harm=None, trust_acts=["Delegation"], distrust_acts=[],
          trust=["Performance-basedTrust"], recommendations=[])),
    ("cluttered_table", True,
     dict(risky_situation=True, harm="isHarmful", trust_acts=[],
          distrust_acts=["ChangeBehaviour", "Intervention"], trust=[],
          recommendations=["robot-slow-down-speed"])),
    ("cluttered_table_after_recommendation", True,
     dict(risky_situation=True, harm="isSlightlyHarmful", trust_acts=["Delegation"],
          distrust_acts=[], trust=["Performance-basedTrust"], recommendations=[])),
]


def summarise(interp: dict) -> dict:
    """Interpretation reduced to local names, comparable with CONDITIONS."""
    return dict(
        risky_situation=interp["risky_situation"],
        harm=interp["harm"],
        trust_acts=sorted(kb.local(c) for _, c in interp["trust_acts"]),
        distrust_acts=sorted(kb.local(c) for _, c in interp["distrust_acts"]),
        trust=sorted(kb.local(c) for _, c in interp["trust"]),
        recommendations=sorted(kb.local(r) for r in interp["recommendations"]),
    )


def print_static_knowledge(g):
    print("Knowledge read from the OWL files (predicates of prolog/orgTab.pl):")
    for task, human in kb.find_task_with_human(g, kb.HUMAN):
        print("  find_task_with_human : %s has sub-task %s" % (kb.local(human), kb.local(task)))
    for _, plan in kb.rdf_has(g, kb.TASK, kb.OT["hasPlan"], None):
        print("  (ot:hasPlan)         : %s has plan %s" % (kb.local(kb.TASK), kb.local(plan)))
    for robot, goal in kb.find_goal(g, kb.ROBOT):
        print("  find_goal            : %s -> %s" % (kb.local(robot), goal))
    for robot, cap in kb.find_robot_capability(g, kb.ROBOT):
        print("  find_robot_capability: %s -> %s" % (kb.local(robot), cap))
    for robot, cap in kb.which_robot_has_capability(g, kb.ROBOT):
        note = " (asserted with ot:hasNoCapability)" if (robot, kb.OT["hasNoCapability"], cap) in g else ""
        print("  which_robot_has_capability: %s -> %s%s" % (kb.local(robot), kb.local(cap), note))
    for event, threat in kb.find_threat(g):
        print("  find_threat          : %s -> %s" % (kb.local(event), threat))
    texts, threats = kb.find_vulnerability(g, kb.ROBOT)
    for text in texts:
        print("  find_vulnerability   : %s -> %s (introduced by %s)"
              % (kb.local(kb.ROBOT), text, ", ".join(kb.local(t) for t in threats)))
    for cls in ("TrustAct", "disTrustAct"):
        subs = ", ".join(kb.local(c) for c in kb.find_subclass(g, kb.TA[cls]))
        print("  find_subclass        : %s -> %s" % (cls, subs))
    print()


class Recorder:
    """Offscreen renderer that appends frames of every run to one video."""

    def __init__(self, path, fps=30, width=640, height=480):
        import imageio
        self.writer = imageio.get_writer(path, fps=fps, codec="libx264", quality=None,
                                         macro_block_size=None,
                                         output_params=["-crf", "30", "-preset", "slow"])
        self.fps, self.width, self.height = fps, width, height
        self.renderer = None
        self.label = ""
        self.frame = None

    def start(self, sim, label):
        import mujoco
        self.renderer = mujoco.Renderer(sim.model, self.height, self.width)
        self.camera = make_camera()
        self.label = label
        self.next_time = 0.0

    def __call__(self, sim):
        if sim.data.time + 1e-9 < self.next_time:
            return
        self.next_time += 1.0 / self.fps
        self.renderer.update_scene(sim.data, self.camera)
        self.frame = self.renderer.render().copy()
        self._write(self.label)

    def _write(self, text, repeat=1):
        import cv2
        frame = self.frame.copy()
        for i, line in enumerate(text.split("\n")):
            cv2.putText(frame, line, (10, 24 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        (255, 255, 255), 1, cv2.LINE_AA)
        for _ in range(repeat):
            self.writer.append_data(frame)

    def finish_run(self, text):
        self._write(self.label + "\n" + text, repeat=int(2.0 * self.fps))   # hold the result 2 s
        self.renderer.close()

    def close(self):
        self.writer.close()


def make_camera():
    import mujoco
    cam = mujoco.MjvCamera()
    cam.lookat[:] = CAMERA_LOOKAT
    cam.distance, cam.azimuth, cam.elevation = CAMERA_DISTANCE, CAMERA_AZIMUTH, CAMERA_ELEVATION
    return cam


def run_condition(sim, view, recorder, label):
    if view:
        import mujoco.viewer
        with mujoco.viewer.launch_passive(sim.model, sim.data) as viewer:
            viewer.cam.lookat[:] = CAMERA_LOOKAT
            viewer.cam.distance, viewer.cam.azimuth = CAMERA_DISTANCE, CAMERA_AZIMUTH
            viewer.cam.elevation = CAMERA_ELEVATION
            wall0, sim0 = time.time(), sim.data.time

            def on_step(s):
                if int(round(s.data.time / s.model.opt.timestep)) % 8 == 0:
                    viewer.sync()
                    delay = (s.data.time - sim0) - (time.time() - wall0)
                    if delay > 0:
                        time.sleep(delay)
            obs = sim.run(on_step)
            time.sleep(1.0)
        return obs
    if recorder is not None:
        recorder.start(sim, label)
        return sim.run(recorder)
    return sim.run()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--view", action="store_true",
                        help="show each run in the MuJoCo viewer (on macOS start with mjpython)")
    parser.add_argument("--record", metavar="OUT.mp4", help="write a video of all runs")
    args = parser.parse_args(argv)

    t_start = time.time()
    g = kb.load_ontology()
    kb.check_vocabulary(g)
    print("Loaded %d triples from %s" % (len(g), kb.OWL_DIR))
    print("Trustor: %s   Trustee: %s (simulated as a Kinova Gen3 with a Robotiq 2F-85 gripper)\n"
          % (kb.local(kb.HUMAN), kb.local(kb.ROBOT)))
    print_static_knowledge(g)

    recorder = Recorder(args.record) if args.record else None
    speed = NOMINAL_SPEED
    results = []
    for number, (run_id, cluttered, expected) in enumerate(CONDITIONS, 1):
        print("=== Run %d: %s (cluttered=%s, speed scale=%.2f) ===" % (number, run_id, cluttered, speed))
        sim = HandoverSim(cluttered=cluttered, speed_scale=speed)
        label = "Run %d: %s, speed x%.1f" % (number, run_id.replace("_", " "), speed)
        obs = run_condition(sim, args.view, recorder, label)
        print("  observed in simulation:")
        print("    clutter objects on table : %d" % obs.clutter_objects_on_table)
        print("    peak carry speed         : %.2f m/s" % obs.peak_carry_speed)
        print("    glass/robot hit clutter  : %s" % obs.hit_clutter)
        print("    glass on the human's palm: %s (final position %s, tilt %.0f deg)"
              % (obs.glass_on_palm, obs.glass_final_pos, obs.glass_final_tilt_deg))

        n_before = len(g)
        situation = kb.assert_run(g, run_id, obs)
        n_facts = len(g) - n_before
        example_rules.apply_rules(g)
        print("  asserted %d observed triples, example rules added %d"
              % (n_facts, len(g) - n_before - n_facts))

        interp = kb.interpret(g, situation)
        got = summarise(interp)
        names = lambda pairs: ", ".join("%s (%s)" % (kb.local(c), kb.local(i)) for i, c in pairs) or "none"
        print("  interpretation (queried from the knowledge base):")
        print("    threat events in situation: %s"
              % (", ".join("%s: %s" % (kb.local(t), kb.find_threat(g, t)[0][1]) for t in interp["threats"]) or "none"))
        print("    find_risky_sit            : RiskySituation=%s, harm=%s" % (got["risky_situation"], got["harm"]))
        print("    TrustAct                  : %s" % names(interp["trust_acts"]))
        print("    disTrustAct               : %s" % names(interp["distrust_acts"]))
        print("    Trust                     : %s" % names(interp["trust"]))
        print("    Recommendation            : %s" % (", ".join(got["recommendations"]) or "none"))

        # Next behaviour: a recommendation returned by the query changes the speed.
        next_speed = NOMINAL_SPEED
        for rec in got["recommendations"]:
            next_speed = example_rules.RECOMMENDATION_TO_SPEED_SCALE.get(rec, next_speed)
        if got["recommendations"]:
            print("  next behaviour: apply %s -> speed scale %.2f for the next run"
                  % (", ".join(got["recommendations"]), next_speed))
        else:
            print("  next behaviour: no recommendation -> nominal speed scale %.2f" % next_speed)

        ok = got == expected
        if not ok:
            for key in expected:
                if got[key] != expected[key]:
                    print("    mismatch in %s: expected %r, got %r" % (key, expected[key], got[key]))
        print("  check: %s\n" % ("ok" if ok else "FAILED"))
        results.append((run_id, ok))
        if recorder is not None:
            verdict = ("disTrustAct: " + ", ".join(got["distrust_acts"]) if got["distrust_acts"]
                       else "TrustAct: " + ", ".join(got["trust_acts"]))
            recorder.finish_run("glass delivered: %s | harm: %s\n%s"
                                % (obs.glass_on_palm, got["harm"], verdict))
        speed = next_speed

    if recorder is not None:
        recorder.close()
        print("video written to %s" % args.record)
    passed = all(ok for _, ok in results)
    print("Summary: " + ", ".join("%s=%s" % (r, "ok" if ok else "FAILED") for r, ok in results))
    print("Elapsed: %.1f s" % (time.time() - t_start))
    print("RESULT: %s" % ("PASS" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
