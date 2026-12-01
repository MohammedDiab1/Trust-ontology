# TrustOntology

Copyright © 2021 by Imperial College London (ICL), Personal Robotics Lab (PRL). The ontology model represents ontological knowledge for Trust in order to provide better assessment/evaluation for domains that include humans and robots interacting with each other.

This repository contains the ontology as OWL files, SWI-Prolog predicates to query it, a Python (PySWIP) query script, and a MuJoCo example. It is intended for researchers working on trust in human-robot interaction who need a formal vocabulary for trust, risk, interaction and situation, and a way to query it from a robot program.

## Quick start

The MuJoCo example runs without SWI-Prolog. A Kinova Gen3 arm with a Robotiq 2F-85 gripper hands a wineglass to a human under three conditions (clear table, cluttered table, cluttered table at reduced speed). After each run the observed facts are asserted with the ontology's classes and properties and queried with Python versions of the predicates in `prolog/orgTab.pl`.

From a fresh clone:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r mujoco_example/requirements.txt
    python mujoco_example/run.py

The script prints, for each run, what was observed in simulation, the query results (risky situation, harm level, trust act or distrust act, recommendation) and the behaviour chosen for the next run. It ends with `RESULT: PASS` or `RESULT: FAIL` and exits with status 0 or 1. It runs headless in about one second; the first run downloads the robot models through `robot_descriptions`.

- Recording of the three runs: [mujoco_example/demo.mp4](mujoco_example/demo.mp4)
- Details, options (`--view`, `--record`) and limits: [mujoco_example/README.md](mujoco_example/README.md)

The rules that turn an observed run into a trust or distrust interpretation are not part of the ontology. They were written for the example and are kept separately in `mujoco_example/example_rules.py`.

## Overview

### Ontology description

The knowledge structure contains three ontology levels:

1. Trust meta-level ontology: an upper-level ontology with common and general concepts to be used.
2. Domain-level ontology: an ontology that describes a specific domain, such as an object-handover domain.
3. Instantiation-level ontology: an ontology for individuals, or instantiation knowledge.

![t](https://user-images.githubusercontent.com/36643532/144047810-2ae70909-9e4b-4c84-b4f8-212b7ad3d807.png)

The meta-ontology level for Trust, concepts and relations: the meta-ontology level is used to represent fundamental information such as the concept of Trust. The meta-ontology layer provides a template for any potential working domain. It covers six aspects of knowledge required for trust: Trust, Risk, Interaction, Personalisation, Situation and Environmental description. The yellow highlighting represents the concepts used in the DOLCE+DnS Ultralite (DUL) upper-level ontology.

![Screenshot from 2021-11-30 13-32-01](https://user-images.githubusercontent.com/36643532/144056537-8c323933-9f7b-416b-aabf-6e0f564480cc.png)

### Main components

- `owl/trust_architecture.owl` holds the meta-level structure of Trust. Among its classes are `Trust` and its sub-classes (for example `Performance-basedTrust`, `Relational-basedTrust`), `TrustAct` (`Delegation`, `FollowingAdvice`), `disTrustAct` (`Intervention`, `ChangeBehaviour`), `Risk` (`SlightlyHarmful`, `Harmful`, `ExtremelyHarmful`), `RiskySituation`, `ThreatEvent`, `Vulnerability`, `Trustor`, `Trustee`, `Human` and `Robot`.
- `owl/organizing_table.owl` holds the case study; the domain level and the individuals level are integrated in this file. It describes a robot (`Kinova`) handing a wineglass to a human (`Mohammed`): the task `handOver_wineGlass` with the plan `transit-pickUp-move-release`, a threat event ("The environment is cluttered"), a vulnerability of the robot, and two situations (`risky-situation`, `low-risk-situation`).
- `prolog/` holds SWI-Prolog files that load an OWL file with the `semweb` libraries and define query predicates over it.
- `tests/test_query.py` is a Python script that calls Prolog through PySWIP.
- `mujoco_example/` is the simulation described under Quick start.

## Repository layout

| Path | Content |
|---|---|
| `owl/trust_architecture.owl` | Meta-level trust ontology (imports DUL) |
| `owl/trust.owl` | DOLCE+DnS Ultralite (its ontology IRI is `http://www.ontologydesignpatterns.org/ont/dul/DUL.owl`) |
| `owl/organizing_table.owl` | Case study: domain level and individuals (imports `trust_architecture.owl`) |
| `owl/organizing_table_modified.owl` | Smaller variant of the case-study file |
| `owl/Stt.csv` | One-line CSV file (`Kinova, Muhammed`) |
| `owl/README.md` | Short note on the OWL files |
| `prolog/trust.pl` | Loads `trust_architecture.owl`; defines `find_subclass/2` |
| `prolog/orgTab.pl` | Loads `organizing_table.owl`; defines the query predicates listed below |
| `prolog/orgTab_modified.pl` | Loads `organizing_table.owl`; defines `find_subclass/2` and `find_human_intention/2` |
| `tests/test_query.py` | PySWIP script that consults `prolog/trust.pl` and runs queries |
| `figures/` | PNG figures of parts of the ontology (trust, distrust, trust and distrust acts, trustor and trustee, social attributes) |
| `mujoco_example/` | MuJoCo example: `run.py`, `handover_sim.py`, `trust_kb.py`, `example_rules.py`, `requirements.txt`, `README.md`, `demo.mp4` |

## Original system

The original way to use the ontology is to query it from SWI-Prolog, either interactively or from Python through PySWIP. The repository contains no ROS package, build files or launch files.

### Requirements

- SWI-Prolog with the `semweb` libraries (`rdf_db`, `rdfs`), which the `.pl` files load.
- Python 3 and PySWIP, for `tests/test_query.py`.

### Installation

1. Create a virtual environment (this will create `pyswip_env/` in the current directory):
   `python3 -m venv pyswip_env`
2. Activate the virtual environment (activation is necessary for every new terminal):
   `source pyswip_env/bin/activate`
3. Install SWI-Prolog:
   `sudo apt install swi-prolog`
4. After installation, clone this repository into the same directory where `pyswip_env/` is placed:
   `git clone git@github.com:MohammedDiab1/Trust-ontology.git`
5. Go inside `Trust-ontology/` and install PySWIP:
   `pip install pyswip`

### Parsing the ontology

Each Prolog file loads an OWL file from an absolute path and registers the prefix `prl_tak` for its namespace. You need to adapt the location of the OWL file in the Prolog file to your machine. For instance, to use `trust_architecture.owl` from `trust.pl`, set the OWL link or the local package directory as shown in the following figure.

![prl_tak](https://user-images.githubusercontent.com/36643532/144042836-c6b52aa1-e360-427f-b442-93bd8d738d95.png)

Then, in the Python wrapper, set the directory of the OWL file:

![python_wrapper](https://user-images.githubusercontent.com/36643532/144042993-4d72914a-31c1-45d4-b353-7cb71013567b.png)

The paths and namespaces currently in the files are:

| Prolog file | `rdf_load` path in the file | `prl_tak` namespace in the file | Namespace used by the OWL file it loads |
|---|---|---|---|
| `prolog/trust.pl` | `/home/kinova/trust_ws/src/Trust-ontology/owl/trust_architecture.owl` | `https://juicer.ee.imperial.ac.uk:8443/trust_architecture.owl#` | `https://juicer.ee.imperial.ac.uk:8443/ont/trust_architecture.owl#` |
| `prolog/orgTab.pl` | `/home/kinova/trust_ws/src/Trust-ontology/owl/organizing_table.owl` | `http://www.ease-crc.org/ont/organizing_table.owl#` | `http://www.ease-crc.org/ont/organizing_table.owl#` |
| `prolog/orgTab_modified.pl` | `/home/kinova/trust_ws/src/Trust-ontology/owl/organizing_table.owl` | `https://juicer.ee.imperial.ac.uk:8443/organizing_table.owl#` | `http://www.ease-crc.org/ont/organizing_table.owl#` |

To run the queries, change each `rdf_load` path to the location of your clone. Where the `prl_tak` namespace differs from the namespace of the loaded OWL file (`trust.pl`, `orgTab_modified.pl`), change it to the OWL file's namespace, otherwise `prl_tak:` names do not match the loaded terms.

### Trust ontology registration

In order to have a registered name to query over the trust ontology, the registration name `prl_tak` is established, for example in `trust.pl`:

`:- rdf_db:rdf_register_ns(prl_tak, 'https://juicer.ee.imperial.ac.uk:8443/trust_architecture.owl#', [keep(true)]).`

`prl` stands for Personal Robotics Lab, and `tak` stands for Trust Architecture Knowledge.

### How to use the trust predicates

1. Go to the `prolog/` directory.
2. Start SWI-Prolog: `swipl`
3. Load the file that contains the predicates, for example `[trust].` or `[orgTab].`

### How to retrieve and reason over the trust ontology

Use the predicates implemented in the Prolog files to retrieve information about the robot and its capability, the task, threats, vulnerabilities and risky situations. For instance, with `orgTab.pl` loaded, to ask for the goal of a robot, type this query in the terminal:

`find_goal(Robot, Goal).`

Predicates defined in `prolog/orgTab.pl`:

| Predicate | Property it reads | Returns |
|---|---|---|
| `find_subclass(Class, SubClass)` | `rdfs:subClassOf` | Sub-classes of a class |
| `who_has_belief(Human, Belief)` | `hasBelief` | Subjects that have a belief |
| `find_task_with_human(Task, Human)` | `hasSubTask` | Sub-task of a human |
| `find_human_belief(Human, Belief)` | `belief` | Belief value of a human |
| `find_goal(Robot, Goal)` | `goal` | Goal value of a robot |
| `find_intention(Intention, BeliefOf, Belief, Goal, Type)` | `isIntentionOf`, `hasBelief`, `hasConGoal`, `rdf:type` | An intention with its owner, belief, goal and type |
| `which_robot_has_capability(Robot, CapabilityOf)` | `hasCapability` | Capability individuals of a robot |
| `find_robot_capability(Robot, Capability)` | `capability` | Capability values of a robot |
| `find_threat(Event, Threat)` | `threat` | Threat description of an event |
| `find_vul_from_threat(Event, Threat, Agent, Type)` | `threat`, `hasNoCapability`, `rdf:type` | Whether a threat leads to a vulnerability |
| `find_vulnerability(Vulnerability, Agent, Threat, Type)` | `isIntroducedBy`, `vulnerability`, `rdf:type` | Vulnerability of an agent and the threat that introduces it |
| `find_sit_low_risk(LowRisk, Situation)` | `isSlightlyHarmful` | Low-risk situations |
| `find_risky_sit(Risk, Situation, Type)` | `isHarmful`, `isSlightlyHarmful`, `rdf:type` | Risky situations and their type |

`prolog/trust.pl` defines `find_subclass/2` only. `prolog/orgTab_modified.pl` defines `find_subclass/2` and `find_human_intention(Belief, Human)`.

### Python query script

`tests/test_query.py` creates a PySWIP `Prolog` instance, consults `prolog/trust.pl` and prints the answers to several queries. It locates the `prolog/` directory relative to the current working directory, so it has to be started from inside `tests/`:

    cd tests
    python test_query.py

Before it can run, the following has to be adapted:

- It reads a CSV file from the fixed path `/home/diab/trust_ws/perception.csv` and uses the second field of its header as a query argument. That file is not in the repository; change the path to your own file.
- It calls `find_robot/2`, `find_robot_cap/2`, `find_user_robot_experience/2` and `risky_situation/2`. The Prolog files in this repository do not define these predicates, so they have to be added to `trust.pl` (or the script pointed to predicates that exist, such as those of `orgTab.pl`).
- It uses the namespace `https://juicer.ee.imperial.ac.uk:8443/trust.owl#` and the individuals `Room_B`, `icub` and `mohammed`, which are not in the OWL files of this repository; replace them with the namespace and individuals of the OWL file you load.

### Links of the dependencies

Installation steps for PySWIP: https://github.com/yuce/pyswip/blob/master/INSTALL.md

GitHub repository of the PySWIP package: https://github.com/yuce/pyswip (this link provides more example Python code and `.pl` files)

## Status and limitations

- The MuJoCo example was verified on 1 December 2026 from a fresh clone in a clean virtual environment (macOS arm64, Python 3.11, mujoco 4.1.0, installed from `mujoco_example/requirements.txt`): the headless run and the `--record` run both pass. With the viewer (`mjpython mujoco_example/run.py --view`) it was run once and passed.
- This is research code. The OWL files and Prolog predicates are the main content; there is no installable package.
- The MuJoCo example was run with Python 3.11, MuJoCo 4.0.1 and rdflib 7.6.0 on macOS (arm64), headless and with video recording. Its limits are listed in [mujoco_example/README.md](mujoco_example/README.md).
- The Prolog files and `tests/test_query.py` were not run in that environment, because SWI-Prolog and PySWIP were not installed there. The notes above on paths, namespaces and predicates come from reading the files.
- The ontology names the robot `Kinova` without a model. The MuJoCo example uses a Kinova Gen3 with a Robotiq 2F-85 gripper, which is a choice made for the example.
- The OWL files import each other by IRI (`organizing_table.owl` imports `trust_architecture.owl`, which imports DUL). When working offline, load the local files explicitly, as `mujoco_example/trust_kb.py` does.
- The files in `figures/` are not referenced from this README.

## License

No license is specified in this repository. The copyright statement at the top of this README and in the OWL and Prolog files applies.

## Author

[Mohammed Diab](https://github.com/MohammedDiab1)
