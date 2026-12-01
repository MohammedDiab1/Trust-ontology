"""Rules written for this example.  THEY ARE NOT PART OF THE TRUST ONTOLOGY.

The OWL files in ../owl define the vocabulary (classes, properties and a few
individuals) but contain no rule that turns an observed execution into a
RiskySituation, a TrustAct or a disTrustAct.  The five SPARQL updates below
supply that step for the MuJoCo example.  Every class and property they write
is taken from the OWL files; only the *conditions* are new.  The individuals
they create live in the example namespace ``ex:``.

Where a rule follows a comment or restriction in the ontology, that is noted.
"""

PREFIXES = """
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX dul: <http://www.ontologydesignpatterns.org/ont/dul/DUL.owl#>
PREFIX ta:  <https://juicer.ee.imperial.ac.uk:8443/ont/trust_architecture.owl#>
PREFIX ot:  <http://www.ease-crc.org/ont/organizing_table.owl#>
PREFIX ex:  <http://example.org/trust-ontology/mujoco_example#>
"""

# Only situations asserted by the example are touched, never the repo's own
# individuals (ot:risky-situation, ot:low-risk-situation).
_OWN = 'FILTER(STRSTARTS(STR(?s), STR(ex:)))'

RULES = [
    # Follows the rdfs:comment of ta:RiskySituation: "a situation that can
    # potentially lead to loss, damage and harm as a result of Threat event
    # exploiting Vulnerability".
    ("risky_situation", """
        INSERT { ?s rdf:type ta:RiskySituation ; ot:hasVulnerability ?v }
        WHERE {
            ?s rdf:type dul:Situation ; dul:hasConstituent ?threat ; dul:includesAction ?a .
            ?threat rdf:type ta:ThreatEvent .
            ?v dul:isIntroducedBy ?threat .
            ?robot ta:performs ?a ; ot:hasVulnerability ?v .
            %(own)s
        }"""),
    # Same pattern as the repo's individual ot:risky-situation, which is
    # related to itself by ot:isHarmful.  Condition (an Error occurred) is new.
    ("harmful", """
        INSERT { ?s ot:isHarmful ?s }
        WHERE {
            ?s rdf:type ta:RiskySituation ; dul:includesAction ?a .
            ?a ta:isResultedIn ?e . ?e rdf:type ta:Error .
            %(own)s
        }"""),
    # Same pattern as ot:low-risk-situation (ot:isSlightlyHarmful).
    ("slightly_harmful", """
        INSERT { ?s ot:isSlightlyHarmful ?s }
        WHERE {
            ?s rdf:type ta:RiskySituation ; dul:includesAction ?a .
            FILTER NOT EXISTS { ?a ta:isResultedIn ?e . ?e rdf:type ta:Error }
            %(own)s
        }"""),
    # Goal reached without an Error: the human keeps delegating and does not
    # intervene.  ta:Performance-basedTrust is declared in the ontology with
    # "hasFactor some Delegation" and "hasConstituent some (Task or SubTask)".
    ("trust_act", """
        INSERT {
            ?act rdf:type ta:Delegation ; ta:dependsOn ?s .
            ?human ta:delegates ?task ; ta:nullIntervention ?robot .
            ?trust rdf:type ta:Performance-basedTrust ; ta:hasFactor ?act ;
                   dul:hasConstituent ?task ; ta:dependsOn ?s .
        }
        WHERE {
            ?s rdf:type dul:Situation ; dul:satisfies ?goal ; dul:includesAction ?a ;
               dul:includesAgent ?human ; dul:hasConstituent ?task .
            ?goal rdf:type dul:Goal .
            ?human rdf:type ta:Human ; ot:hasSubTask ?task .
            ?robot ta:performs ?a .
            FILTER NOT EXISTS { ?a ta:isResultedIn ?e . ?e rdf:type ta:Error }
            %(own)s
            BIND(IRI(CONCAT(STR(?s), "_delegation")) AS ?act)
            BIND(IRI(CONCAT(STR(?s), "_trust")) AS ?trust)
        }"""),
    # An Error in a harmful situation: the human intervenes (a disTrustAct) and
    # the robot is asked to change behaviour.  The recommendation used is the
    # ontology's individual ta:robot-slow-down-speed; ta:Recommendation is
    # declared with "isRecoveredFrom some Action".
    ("distrust_act", """
        INSERT {
            ?act rdf:type ta:Intervention ; ta:dependsOn ?s ; ta:isTriggeredBy ?e .
            ?human ta:intervenes ?robot .
            ?change rdf:type ta:ChangeBehaviour ; ta:dependsOn ?s .
            ta:robot-slow-down-speed ta:isRecoveredFrom ?a .
        }
        WHERE {
            ?s ot:isHarmful ?s ; dul:includesAction ?a ; dul:includesAgent ?human .
            ?human rdf:type ta:Human .
            ?robot ta:performs ?a .
            ?a ta:isResultedIn ?e . ?e rdf:type ta:Error .
            %(own)s
            BIND(IRI(CONCAT(STR(?s), "_intervention")) AS ?act)
            BIND(IRI(CONCAT(STR(?s), "_change_behaviour")) AS ?change)
        }"""),
]

# How a recommendation individual changes the controller.  The ontology only
# names the recommendation; the number is a choice made for this example.
RECOMMENDATION_TO_SPEED_SCALE = {
    "robot-slow-down-speed": 0.4,
}


def apply_rules(graph):
    """Run every rule once, in order, on an rdflib graph."""
    for _name, body in RULES:
        graph.update(PREFIXES + body % {"own": _OWN})
