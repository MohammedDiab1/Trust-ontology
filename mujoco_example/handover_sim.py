"""MuJoCo scene and scripted controller for the wineglass handover.

A Kinova Gen3 (7 DoF) with a Robotiq 2F-85 gripper picks a (simplified)
wineglass from a table and places it on a fixed "human hand" pad, following
the plan the ontology names ``transit-pickUp-move-release``.  The scene can be clear or cluttered and the
motion can be run at different speeds.  Nothing in this file knows about the
ontology; it only returns measured quantities.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import mujoco
import numpy as np
from robot_descriptions import gen3_mj_description, robotiq_2f85_mj_description

TABLE_TOP = 0.10                       # table surface height [m]
GLASS_START = np.array([0.45, -0.20])  # where the glass stands on the table
PALM_CENTRE = np.array([0.45, 0.25])   # centre of the human hand pad
PALM_TOP = TABLE_TOP + 0.10            # height of the palm surface
GLASS_GRASP_Z = 0.094                  # bowl centre above the glass base
GRIPPER_OPEN, GRIPPER_CLOSED = 0.0, 255.0   # Robotiq 2F-85 actuator command
PAD_OFFSET = -0.015                         # pad centre relative to the "pinch" site, along its z axis [m]
READY_POSE = np.array([0.40, 0.0, 0.45])    # pinch point at the start of a run
# Gripper pointing straight down, fingers closing along world x (columns are
# the x, y, z axes of the gripper's pinch site in world coordinates).
DOWN_MAT = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, -1.0]])
CARRY_LIFT = 0.26                      # how far the glass is lifted for the carry
TABLE_CENTRE_X = 0.50
CONTROL_DT = 0.01                      # controller period [s]
TARGET_FILTER_TAU = 0.30               # low-pass time constant of the commanded target [s]
SETTLE_TIME = 1.0                      # simulated after the plan so objects come to rest [s]

# name, half extents [m], xy position [m], mass [kg], rgba.  The first one is a
# tall, heavy carton that stands next to the glass on the way to the human.
CLUTTER = [
    ("clutter_carton", (0.050, 0.050, 0.1025), (0.45, -0.085), 6.0, (0.80, 0.45, 0.20, 1)),
    ("clutter_box_a", (0.030, 0.045, 0.030), (0.58, -0.18), 0.3, (0.25, 0.50, 0.75, 1)),
    ("clutter_box_b", (0.040, 0.030, 0.025), (0.32, -0.08), 0.3, (0.35, 0.65, 0.40, 1)),
    ("clutter_box_c", (0.025, 0.025, 0.040), (0.58, 0.04), 0.3, (0.70, 0.70, 0.25, 1)),
    ("clutter_box_d", (0.045, 0.025, 0.020), (0.32, 0.10), 0.3, (0.60, 0.35, 0.60, 1)),
]


@dataclass
class Observation:
    """Quantities measured in one simulated run."""

    cluttered: bool
    clutter_objects_on_table: int
    speed_scale: float
    glass_on_palm: bool            # glass rests upright on the hand pad at the end
    hit_clutter: bool              # glass or robot touched a clutter object
    hit_clutter_time: float | None
    peak_carry_speed: float        # peak gripper speed while carrying the glass [m/s]
    glass_final_pos: tuple
    glass_final_tilt_deg: float
    sim_time: float
    phases: list = field(default_factory=list)


def build_robot() -> mujoco.MjSpec:
    """Kinova Gen3 with the Robotiq 2F-85 mounted as the Menagerie Gen3 README
    prescribes: the gripper's "base" body (without its "base_mount" coupling)
    on the bracelet link at pos (0, 0, -0.061525), quat (0, -1, 1, 0)."""
    spec = mujoco.MjSpec.from_file(gen3_mj_description.MJCF_PATH)
    gripper = mujoco.MjSpec.from_file(robotiq_2f85_mj_description.MJCF_PATH)
    # The 2F-85 model asks for these contact options; set them on the parent
    # (and on the child, so that attaching reports no conflict).
    for sp in (spec, gripper):
        sp.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
        sp.option.impratio = 10
        sp.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    frame = spec.body("bracelet_link").add_frame(pos=[0, 0, -0.061525], quat=[0, -1, 1, 0])
    frame.attach_body(gripper.body("base"), "gripper_", "")
    # In the Menagerie model the collision meshes of the fixed base and of the
    # first link overlap by about 1 cm, which blocks joint 1; exclude that pair.
    spec.add_exclude(bodyname1="base_link", bodyname2="shoulder_link")
    # The Gen3 model has plain position actuators; the real arm compensates
    # gravity, which is reproduced here with MuJoCo's per-body gravcomp.
    for body in spec.bodies:
        if body.name != "world":
            body.gravcomp = 1.0
    return spec


def build_model(cluttered: bool) -> mujoco.MjModel:
    spec = build_robot()
    spec.option.timestep = 0.002
    world = spec.worldbody

    spec.visual.headlight.ambient = [0.45, 0.45, 0.45]
    world.add_light(type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL, pos=[0.4, 0.0, 2.0],
                    dir=[-0.3, 0.2, -1], diffuse=[0.6, 0.6, 0.6])
    world.add_geom(name="floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[3, 3, 0.1],
                   rgba=[0.85, 0.85, 0.85, 1])
    world.add_geom(name="table", type=mujoco.mjtGeom.mjGEOM_BOX,
                   size=[0.25, 0.45, TABLE_TOP / 2], pos=[TABLE_CENTRE_X, 0.0, TABLE_TOP / 2],
                   rgba=[0.55, 0.42, 0.30, 1], friction=[1.0, 0.005, 0.0001])

    # Fixed stand-in for the human: a forearm and an open palm above the table.
    human = world.add_body(name="human_hand", pos=[PALM_CENTRE[0], PALM_CENTRE[1], PALM_TOP - 0.01])
    human.add_geom(name="palm", type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.06, 0.06, 0.01],
                   rgba=[0.87, 0.68, 0.55, 1], friction=[1.0, 0.005, 0.0001])
    human.add_geom(name="forearm", type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.03, 0, 0],
                   fromto=[0, 0.05, -0.01, 0, 0.40, -0.01], rgba=[0.87, 0.68, 0.55, 1])

    # Simplified wineglass: base disc, stem and a cylindrical bowl.
    glass = world.add_body(name="wineglass", pos=[GLASS_START[0], GLASS_START[1], TABLE_TOP + 0.001])
    glass.add_freejoint(name="wineglass_joint")
    cyl = mujoco.mjtGeom.mjGEOM_CYLINDER
    common = dict(type=cyl, friction=[1.5, 0.01, 0.0001], condim=4)
    glass.add_geom(name="glass_base", size=[0.030, 0.003, 0], pos=[0, 0, 0.003], mass=0.03,
                   rgba=[0.75, 0.88, 0.95, 0.9], **common)
    glass.add_geom(name="glass_stem", size=[0.005, 0.029, 0], pos=[0, 0, 0.035], mass=0.01,
                   rgba=[0.75, 0.88, 0.95, 0.9], **common)
    glass.add_geom(name="glass_bowl", size=[0.026, 0.030, 0], pos=[0, 0, GLASS_GRASP_Z], mass=0.04,
                   rgba=[0.65, 0.15, 0.25, 0.75], **common)

    if cluttered:
        for name, size, xy, mass, rgba in CLUTTER:
            body = world.add_body(name=name, pos=[xy[0], xy[1], TABLE_TOP + size[2] + 0.001])
            body.add_freejoint(name=name + "_joint")
            body.add_geom(name=name + "_geom", type=mujoco.mjtGeom.mjGEOM_BOX, size=list(size),
                          mass=mass, rgba=list(rgba), friction=[1.0, 0.005, 0.0001])

    return spec.compile()


class HandoverSim:
    """One run of the handover with a given scene and speed."""

    def __init__(self, cluttered: bool, speed_scale: float = 1.0):
        self.cluttered = cluttered
        self.speed = float(speed_scale)
        self.model = build_model(cluttered)
        self.data = mujoco.MjData(self.model)
        self.ik_data = mujoco.MjData(self.model)
        m = self.model
        self.pinch_id = m.site("gripper_pinch").id
        self.pinch_body = m.site_bodyid[self.pinch_id]
        self.grip_act = m.actuator("gripper_fingers_actuator").id
        self.glass_id = m.body("wineglass").id
        self.glass_qadr = m.jnt_qposadr[m.joint("wineglass_joint").id]
        self.clutter_ids = {m.body(n).id for n, *_ in CLUTTER} if cluttered else set()
        self.robot_ids = set(range(m.body("base_link").id, m.body("gripper_left_silicone_pad").id + 1))
        self.down_quat = np.zeros(4)
        mujoco.mju_mat2Quat(self.down_quat, DOWN_MAT.flatten())
        self.reset()

    # ------------------------------------------------------------------ setup
    def reset(self):
        m, d = self.model, self.data
        mujoco.mj_resetData(m, d)
        d.qpos[:7] = m.key("home").qpos[:7]
        self.q_ref = d.qpos[:7].copy()
        # Start from a ready pose above the table with the gripper pointing
        # down, found kinematically from the model's "home" key-frame.
        for _ in range(200):
            self._ik_step(READY_POSE, iters=1, max_step=0.1)
        d.qpos[:7] = self.q_ref
        d.ctrl[:7] = self.q_ref
        d.ctrl[self.grip_act] = GRIPPER_OPEN
        mujoco.mj_forward(m, d)
        for _ in range(250):               # let the objects settle on the table
            mujoco.mj_step(m, d)

    def grasp_point(self, data=None):
        data = self.data if data is None else data
        R = data.site_xmat[self.pinch_id].reshape(3, 3)
        return data.site_xpos[self.pinch_id] + R @ np.array([0.0, 0.0, PAD_OFFSET])

    def glass_pos(self):
        return self.data.xpos[self.glass_id].copy()

    def _touching_clutter(self):
        """True if the glass or any robot link is in contact with a clutter object."""
        m, d = self.model, self.data
        for c in d.contact[: d.ncon]:
            b1, b2 = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
            for a, b in ((b1, b2), (b2, b1)):
                if a in self.clutter_ids and (b == self.glass_id or b in self.robot_ids):
                    return True
        return False

    def glass_tilt_deg(self):
        R = self.data.xmat[self.glass_id].reshape(3, 3)
        return float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))))

    # --------------------------------------------------------------- control
    def _ik_step(self, target_pos, iters=3, damping=0.05, max_step=None):
        """Damped least-squares differential IK on a kinematic copy of the arm."""
        m, k = self.model, self.ik_data
        k.qpos[:] = self.data.qpos
        k.qpos[:7] = self.q_ref
        jacp = np.zeros((3, m.nv))
        jacr = np.zeros((3, m.nv))
        quat = np.zeros(4)
        quat_conj = np.zeros(4)
        err_quat = np.zeros(4)
        err = np.zeros(6)
        for _ in range(iters):
            mujoco.mj_kinematics(m, k)
            mujoco.mj_comPos(m, k)
            point = self.grasp_point(k)
            err[:3] = target_pos - point
            mujoco.mju_mat2Quat(quat, k.site_xmat[self.pinch_id])
            mujoco.mju_negQuat(quat_conj, quat)
            mujoco.mju_mulQuat(err_quat, self.down_quat, quat_conj)
            mujoco.mju_quat2Vel(err[3:], err_quat, 1.0)
            mujoco.mj_jac(m, k, jacp, jacr, point, self.pinch_body)
            J = np.vstack([jacp[:, :7], jacr[:, :7]])
            dq = J.T @ np.linalg.solve(J @ J.T + damping ** 2 * np.eye(6), err)
            if max_step is not None and np.abs(dq).max() > max_step:
                dq *= max_step / np.abs(dq).max()
            k.qpos[:7] += dq
            for j in range(7):             # joints 1, 3, 5, 7 of the Gen3 are continuous
                if m.jnt_limited[j]:
                    k.qpos[j] = np.clip(k.qpos[j], m.jnt_range[j, 0], m.jnt_range[j, 1])
        self.q_ref = k.qpos[:7].copy()

    def plan(self):
        """Cartesian way-points of the ontology's plan transit-pickUp-move-release.

        Each entry: (phase, target of the grasp point, gripper command, nominal
        duration [s], scaled by speed?).  The controller is purely time based
        and the commanded target is low-pass filtered (TARGET_FILTER_TAU): it
        does not wait for the arm to reach a way-point before the next segment
        starts, so the faster the carry, the more the path cuts the corner
        between lifting and moving sideways.
        """
        gx, gy = GLASS_START
        px, py = PALM_CENTRE
        z_grasp = TABLE_TOP + GLASS_GRASP_Z
        z_carry = z_grasp + CARRY_LIFT
        z_place = PALM_TOP + GLASS_GRASP_Z + 0.004
        OPEN, CLOSED = GRIPPER_OPEN, GRIPPER_CLOSED
        return [
            ("transit", (gx, gy, z_grasp + 0.12), OPEN, 1.2, False),
            ("transit", (gx, gy, z_grasp), OPEN, 1.4, False),
            ("pickUp", (gx, gy, z_grasp), CLOSED, 0.8, False),
            ("pickUp", (gx, gy, z_carry), CLOSED, 0.22, True),
            ("move", (px, py, z_carry), CLOSED, 0.6, True),
            ("move", (px, py, z_place), CLOSED, 0.8, True),
            ("move", (px, py, z_place), CLOSED, 0.4, False),
            ("release", (px, py, z_place), OPEN, 0.6, False),
            ("release", (px, py, z_place + 0.15), OPEN, 0.8, False),
        ]

    def run(self, on_step=None) -> Observation:
        m, d = self.model, self.data
        n_sub = int(round(CONTROL_DT / m.opt.timestep))
        start = self.grasp_point().copy()
        filtered = start.copy()
        alpha = 1.0 - np.exp(-CONTROL_DT / TARGET_FILTER_TAU)
        peak_speed = 0.0
        vel = np.zeros(6)
        hit_time = None
        phases = []
        for phase, target, grip, duration, scaled in self.plan():
            target = np.asarray(target, dtype=float)
            if scaled:
                duration = duration / self.speed
            steps = max(1, int(round(duration / CONTROL_DT)))
            t_phase = d.time
            for i in range(1, steps + 1):
                s = i / steps
                s = s * s * (3 - 2 * s)                   # smooth-step time scaling
                filtered += alpha * (start + s * (target - start) - filtered)
                self._ik_step(filtered)
                d.ctrl[:7] = self.q_ref
                d.ctrl[self.grip_act] = grip
                for _ in range(n_sub):
                    mujoco.mj_step(m, d)
                    if on_step is not None:
                        on_step(self)
                if scaled:
                    mujoco.mj_objectVelocity(m, d, mujoco.mjtObj.mjOBJ_SITE, self.pinch_id, vel, 0)
                    peak_speed = max(peak_speed, float(np.linalg.norm(vel[3:])))
                if hit_time is None and self._touching_clutter():
                    hit_time = d.time
            phases.append((phase, round(t_phase, 2), round(d.time, 2)))
            start = target
        for _ in range(int(SETTLE_TIME / m.opt.timestep)):       # let things come to rest
            mujoco.mj_step(m, d)
            if on_step is not None:
                on_step(self)

        pos = self.glass_pos()
        tilt = self.glass_tilt_deg()
        on_palm = (abs(pos[0] - PALM_CENTRE[0]) < 0.06 and abs(pos[1] - PALM_CENTRE[1]) < 0.06
                   and abs(pos[2] - PALM_TOP) < 0.01 and tilt < 10.0)
        n_clutter = 0
        if self.cluttered:
            for name, *_ in CLUTTER:
                p = d.xpos[m.body(name).id]
                if abs(p[0] - TABLE_CENTRE_X) < 0.25 and abs(p[1]) < 0.45 and p[2] > TABLE_TOP - 0.01:
                    n_clutter += 1
        return Observation(
            cluttered=self.cluttered,
            clutter_objects_on_table=n_clutter,
            speed_scale=self.speed,
            glass_on_palm=bool(on_palm),
            hit_clutter=hit_time is not None,
            hit_clutter_time=None if hit_time is None else round(float(hit_time), 2),
            peak_carry_speed=round(peak_speed, 2),
            glass_final_pos=tuple(round(float(v), 3) for v in pos),
            glass_final_tilt_deg=round(tilt, 1),
            sim_time=round(float(d.time), 2),
            phases=phases,
        )
