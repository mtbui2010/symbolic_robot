---
sources:
  - README.md
  - CLAUDE.md
  - symbolic_robot/server.py
  - symbolic_robot/cli.py
  - symbolic_robot/rng.py
  - symbolic_robot/profile.py
  - bench/runner.py
  - tests/test_layering.py
verified_at: 2e3651e
---

# Where symbolic_robot fits

!!! warning "A benchmark backend, not a live demo"
    This repository runs benchmarks. Its server is the benchmark's backend; it has no map picture, no voice dialogue and no display pacing. Do not use it as a live demo (`README.md:3-5`, `CLAUDE.md:4`). Live demos live in other repositories.

!!! abstract "In this page"
    - Which of the four blocks of the framework this repo belongs to, and what it does and does not do.
    - A small diagram of its inside, and who calls it.
    - Five design choices, each with the file and line.
    - The order in which to read this site.

## The block

The framework has four blocks: **people** (the apps for users and fleets), **core** (the planning engine), **robots**, and **AI servers**. This repo is in the **robots** block. The common map is at [robot_agent: the map](https://mtbui2010.github.io/robot_agent/start/map/).

**What it does.** It is a simulated robot. A skill call does not move anything: it checks the world, draws an outcome from declared failure rates, and returns a result with a hidden `truth` record. A separate package, `bench/`, plays planners on it and judges them from the truth.

**What it does not do.** It has no physics, no ROS, no sensors and no real robot (`symbolic_robot/server.py:4`). It does not plan: the planner is another repo, `robot_agent`, or your own code. It does not serve live demos.

## Inside the repo

```mermaid
flowchart TB
  BENCH["bench/: runs and judges"]
  SRV["server.py: server glue"]
  RA["robot_agent: the hub, another repo"]
  PACK["domain pack: skill functions"]
  LIVE["LiveBackend and SimCommands"]
  DOM["domain: world, skills, outcomes"]
  PROF["profile YAML: rates with a source"]
  BENCH -- "HTTP and WebSocket, port 8091" --> SRV
  BENCH -- "in process, household only" --> DOM
  SRV -- "create_app" --> RA
  RA -- "skill call f(node=None, **params)" --> PACK
  PACK --> LIVE
  LIVE --> DOM
  DOM -- "reads" --> PROF
```

The arrows come from these lines. `bench/runner.py:14` and `:25` open the HTTP calls and the `/ws/agent` socket. `symbolic_robot/cli.py:76` sets the default port 8091. `symbolic_robot/server.py:144-146` imports and calls `create_app`. `server.py:137` installs the domain pack. The household benchmark builds its episode in process at `bench/suites/home/env.py:212`. `symbolic_robot/profile.py:102-103` refuses a parameter that has no value and no `source`.

**Who calls it, whom it calls.** It is called by the benchmark runner (`bench/runner.py:14`, `:25`) and by robot_agent, which calls the pack's skill functions (`symbolic_robot/server_skills.py:1`). It calls robot_agent only to build the app (`server.py:144-146`), and only inside functions.

## What is special about the design

1. **Failures are data with a source.** Each rate is written in a YAML profile and needs a value and a `source` label, or loading fails (`symbolic_robot/profile.py:102-103`). No fact about a robot, domain or language is in the core (`CLAUDE.md:10`).
2. **The same seed gives the same luck.** A draw is SHA-256 of seed, key and the n-th use (`symbolic_robot/rng.py:23`); there is no wall clock and no `hash()` (`CLAUDE.md:15`, `rng.py:1`). Two planners that make the same call get the same draw, so they are compared on the same luck ([Determinism by seed](../learn/determinism.md)).
3. **The judge is out of reach of the planner.** Scoring code lives only in `bench/`, and the evaluated system never imports it (`CLAUDE.md:16`). A test checks that the core and the domains never import `bench` (`tests/test_layering.py:39`).
4. **robot_agent is imported in three places only.** They are `server.py`, `server_skills.py` and a domain's own pack, always inside functions (`CLAUDE.md:12`, `tests/test_layering.py:49`). The engine and the reference planners run without the hub.
5. **A frozen part stays frozen.** The household simulator is frozen since tag `home-sim-freeze-r19`; a change needs a new tag and a CHANGELOG line (`CLAUDE.md:13`). Size limits (80 lines a function, 600 a file) may not grow (`CLAUDE.md:11`, `tests/test_layering.py:100`).

## What was run for this page

On 2026-12-02, from the root of the checkout, a read-only command:

```text
$ python3 -m symbolic_robot list
domains:
  factory    simulated factory floor: zones, benches, bins, a lockable cabinet, a forklift lane; floors/*.yaml
             floors: assembly_hall, small_workshop   (default assembly_hall)
             profiles: ideal, real, stress
  home       simulated household (the frozen household simulator): houses, rooms, furniture, a person; profiles ideal | real | stress
             houses: care_home_suite, couple_flat, family_house, korean_apt_59, korean_apt_84, senior_flat, shared_flat, studio_flat   (default senior_flat)
             profiles: ideal, real, stress
```

Not run for this page: the server, any campaign, any planner that needs a language model.

## Read in this order

1. [Get started](getting-started.md): a clean copy and a first run in about a second.
2. [How it works](../how-it-works/index.md): the layers and one episode end to end.
3. [Key ideas](../how-it-works/key-ideas.md): the eight ideas behind the engine.
4. [Symbolic worlds and the truth](../learn/symbolic-worlds.md): what a world and its hidden `truth` are.
5. [The benchmark protocol](../learn/benchmark-protocol.md): how a planner is judged.
6. [Server and CLI](../modules/server-and-cli.md): how a domain is served to robot_agent.

Back to the common map: [robot_agent: the map](https://mtbui2010.github.io/robot_agent/start/map/).
