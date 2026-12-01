"""Loads the repo's OWL files, asserts what was observed in simulation and
answers the same questions as the Prolog predicates in ../prolog/orgTab.pl.

SWI-Prolog is not needed: the predicates are re-expressed with rdflib.  Like
SWI-Prolog's ``rdf_has/3``, ``rdf_has`` below also matches sub-properties, and
``find_subclass`` follows rdfs:subClassOf transitively like ``rdfs_subclass_of``.
"""
from __future__ import annotations

from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, RDFS, URIRef

OWL_DIR = Path(__file__).resolve().parent.parent / "owl"

DUL = Namespace("http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#")
TA = Namespace("https://juicer.ee.imperial.ac.uk:8443/ont/trust_architecture.owl#")
OT = Namespace("http://www.ease-crc.org/ont/organizing_table.owl#")   # prl_tak in orgTab.pl
EX = Namespace("http://example.org/trust-ontology/mujoco_example#")   # individuals of this example

# Individuals that already exist in the OWL files and are reused here.
ROBOT = TA["Kinova"]                    # the trustee; simulated as a Kinova Gen3
HUMAN = OT["Mohammed"]                  # the trustor
TASK = OT["handOver_wineGlass"]
PLAN = OT["transit-pickUp-move-release"]
GOAL = OT["handOverWineglassToHuman"]
GLASS = OT["wineGlass"]
THREAT = OT["threatEvent"]              # ot:threat "The environment is cluttered"


def local(term) -> str:
    """Part after '#', as tests/test_query.py does with split('#')."""
    return str(term).split("#")[-1]


def load_ontology() -> Graph:
    g = Graph()
    # trust.owl is the repo's copy of DUL, imported by trust_architecture.owl,
    # which in turn is imported by organizing_table.owl.
    for name in ("trust.owl", "trust_architecture.owl", "organizing_table.owl"):
        g.parse(OWL_DIR / name, format="xml")
    return g


def check_vocabulary(g: Graph):
    """Fail early if a name used by the example is not in the OWL files."""
    used = [ROBOT, HUMAN, TASK, PLAN, GOAL, GLASS, THREAT,
            TA["RiskySituation"], TA["ThreatEvent"], TA["Vulnerability"], TA["Transfer"],
            TA["Error"], TA["TrustAct"], TA["disTrustAct"], TA["Delegation"],
            TA["Intervention"], TA["ChangeBehaviour"], TA["Performance-basedTrust"],
            TA["Recommendation"], TA["robot-slow-down-speed"], TA["Human"], TA["Trust"],
            TA["performs"], TA["isResultedIn"], TA["delegates"], TA["intervenes"],
            TA["nullIntervention"], TA["dependsOn"], TA["hasFactor"], TA["isTriggeredBy"],
            TA["isRecoveredFrom"],
            OT["hasVulnerability"], OT["isHarmful"], OT["isSlightlyHarmful"], OT["hasSubTask"],
            OT["hasPlan"], OT["threat"], OT["goal"], OT["capability"], OT["hasCapability"],
            OT["vulnerability"],
            DUL["Situation"], DUL["Goal"], DUL["hasConstituent"], DUL["includesAction"],
            DUL["includesAgent"], DUL["executesTask"], DUL["satisfies"], DUL["isIntroducedBy"]]
    missing = [str(t) for t in used if (t, None, None) not in g]
    if missing:
        raise RuntimeError("names not found in the OWL files: %s" % missing)


# ----------------------------------------------------------- asserting facts
def assert_run(g: Graph, run_id: str, obs) -> URIRef:
    """Assert one simulated run as individuals, using the ontology's terms.

    The situation is built the way ot:risky-situation is built in
    organizing_table.owl (dul:hasConstituent task / glass / threat event).
    """
    sit = EX["situation_" + run_id]
    act = EX["transfer_" + run_id]
    g.add((sit, RDF.type, DUL["Situation"]))
    g.add((sit, DUL["hasConstituent"], TASK))
    g.add((sit, DUL["hasConstituent"], GLASS))
    g.add((sit, DUL["includesAgent"], ROBOT))
    g.add((sit, DUL["includesAgent"], HUMAN))
    g.add((sit, DUL["includesAction"], act))
    g.add((act, RDF.type, TA["Transfer"]))          # commented "Pick-hold-move-release" in the OWL
    g.add((act, DUL["executesTask"], TASK))
    g.add((ROBOT, TA["performs"], act))
    if obs.clutter_objects_on_table > 0:            # the scene matches the ontology's threat event
        g.add((sit, DUL["hasConstituent"], THREAT))
    if obs.glass_on_palm:                           # the goal of the handover is reached
        g.add((sit, DUL["satisfies"], GOAL))
    else:                                           # the glass did not reach the human
        err = EX["error_" + run_id]
        g.add((err, RDF.type, TA["Error"]))
        g.add((act, TA["isResultedIn"], err))
    return sit


# ------------------------------------------------ Prolog predicates, mirrored
def rdf_has(g: Graph, s, p, o):
    """rdf_has/3: triples (s, p', o) where p' is p or a sub-property of p."""
    for sub in g.transitive_subjects(RDFS.subPropertyOf, p):
        for s_, _, o_ in g.triples((s, sub, o)):
            yield s_, o_


def _value(o):
    """literal_type_conv/2: literals are returned as plain values."""
    return str(o).strip('"') if isinstance(o, Literal) else o


def find_subclass(g, cls):
    """find_subclass(Class, SubClass)."""
    return sorted(c for c in g.transitive_subjects(RDFS.subClassOf, cls) if c != cls)


def find_goal(g, robot=None):
    """find_goal(Robot, Goal)."""
    return [(s, _value(o)) for s, o in rdf_has(g, robot, OT["goal"], None)]


def find_robot_capability(g, robot=None):
    """find_robot_capability(Robot, Capability)."""
    return sorted((s, _value(o)) for s, o in rdf_has(g, robot, OT["capability"], None))


def which_robot_has_capability(g, robot=None):
    """which_robot_has_capability(Robot, CapabilityOf).

    As in Prolog, this also returns ot:hasNoCapability values, because
    hasNoCapability is declared a sub-property of hasCapability in the OWL.
    """
    return [(s, o) for s, o in rdf_has(g, robot, OT["hasCapability"], None)]


def find_task_with_human(g, human=None):
    """find_task_with_human(Task, Human)."""
    return [(o, s) for s, o in rdf_has(g, human, OT["hasSubTask"], None)]


def find_threat(g, event=None):
    """find_threat(Event, Threat)."""
    return [(s, _value(o)) for s, o in rdf_has(g, event, OT["threat"], None)]


def find_vulnerability(g, agent):
    """find_vulnerability(Vulnerability, Agent, Threat, Type) for a given agent:
    the agent's ot:vulnerability text and the threat events that introduce a
    vulnerability the agent has."""
    texts = [_value(o) for _, o in rdf_has(g, agent, OT["vulnerability"], None)]
    threats = [t for _, v in rdf_has(g, agent, OT["hasVulnerability"], None)
               for _, t in rdf_has(g, v, DUL["isIntroducedBy"], None)]
    return texts, threats


def find_sit_low_risk(g, situation=None):
    """find_sit_low_risk(LowRisk, Situation)."""
    return [(s, o) for s, o in rdf_has(g, situation, OT["isSlightlyHarmful"], None)]


def find_risky_sit(g, situation):
    """find_risky_sit(Risk, Situation, Type) for one situation.

    Returns (harm, types): harm is 'isHarmful', 'isSlightlyHarmful' or None.
    """
    harm = None
    if list(rdf_has(g, situation, OT["isHarmful"], None)):
        harm = "isHarmful"
    elif find_sit_low_risk(g, situation):
        harm = "isSlightlyHarmful"
    types = sorted(o for _, o in rdf_has(g, situation, RDF.type, None))
    return harm, types


# --------------------------------------------------- questions of the example
def instances_depending_on(g, cls, situation):
    """Individuals of cls or one of its sub-classes (find_subclass) that are
    linked to the situation by ta:dependsOn.  Returns (individual, type)."""
    classes = [cls] + find_subclass(g, cls)
    out = []
    for c in classes:
        for ind in g.subjects(RDF.type, c):
            if (ind, TA["dependsOn"], situation) in g:
                out.append((ind, c))
    return sorted(out)


def recommendations_for(g, situation):
    """ta:Recommendation individuals that are ta:isRecoveredFrom an action of
    the situation."""
    out = []
    for act in g.objects(situation, DUL["includesAction"]):
        for rec, _ in rdf_has(g, None, TA["isRecoveredFrom"], act):
            if (rec, RDF.type, TA["Recommendation"]) in g:
                out.append(rec)
    return sorted(out)


def interpret(g, situation) -> dict:
    """Trust-related reading of one asserted run, by query only."""
    harm, types = find_risky_sit(g, situation)
    return {
        "risky_situation": TA["RiskySituation"] in types,
        "harm": harm,
        "threats": [t for _, t in rdf_has(g, situation, DUL["hasConstituent"], None)
                    if (t, RDF.type, TA["ThreatEvent"]) in g],
        "trust_acts": instances_depending_on(g, TA["TrustAct"], situation),
        "distrust_acts": instances_depending_on(g, TA["disTrustAct"], situation),
        "trust": instances_depending_on(g, TA["Trust"], situation),
        "recommendations": recommendations_for(g, situation),
    }
