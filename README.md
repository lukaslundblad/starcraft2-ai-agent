# StarCraft II AI Agent

A Terran bot for StarCraft II, written in Python. It was built by a team of six students in the course
**TDDD92 – AI Project** at Linköping University (3rd year, autumn 2025).

The agent is built on the course's task-based base agent and adds several AI techniques on top of it:

| Component | Technique | Author |
|---|---|---|
| **Build-order planner** | A* search over the tech tree with a landmark-based admissible heuristic | **Lukas Lundblad** (me) |
| Strategy selection | Bayesian network (pgmpy) choosing aggressive / defensive / expansive play | Daniel |
| Scouting | Tabular Q-learning for scout movement, with metrics logging | Lisa |
| Unit micro | Q-learning for attack / retreat / wait decisions in combat | Victoria |
| Map analysis | Medial-axis chokepoint detection for building placement | Arthur |
| Economy | Gas-gathering and worker-to-refinery improvements | Cora |

---

## My contribution: the build-order planner

**Files:** [`builds/lukas_build_generator.py`](builds/lukas_build_generator.py),
[`builds/states.py`](builds/states.py), [`builds/actions.py`](builds/actions.py),
[`builds/new_build_order`](builds/new_build_order), and the `build()` logic in
[`modules/task_manager.py`](modules/task_manager.py).

The planner answers this question: *given the units and buildings I have now, what is the fastest sequence of
things to build to reach a goal, e.g. 2 Cyclones or a new Command Center?*

📄 **Full report (Swedish):** [`docs/report-build-order-planning-sv.pdf`](docs/report-build-order-planning-sv.pdf):
problem definition, theory, modelling and evaluation.

**1. State model (`states.py`)**
Each search state holds the game time, minerals, gas, workers and a hashable multiset of owned unit types.
`do_action()` simulates building a unit and returns a new state with the updated time, resources and units.
States are hashable, so already-explored states can be skipped. The search minimises build time, measured in
game frames. Supply is checked after planning, and supply depots are added to the front of the plan if needed.

**2. Action generation (`actions.py`)**
For any state, the planner works out which Terran units, buildings and add-ons can be built next by checking
the requirements in the tech tree: a producer building, required structures, add-ons and upgrades.

**3. Landmarks and heuristic (`lukas_build_generator.py`)**
Before searching, the planner walks the tech tree backwards from the goal unit and collects *landmarks*,
the things that must exist before the goal can be built. They are stored as AND groups (all required) and
OR groups (any one producer is enough). The heuristic adds up the **shortest** build time of each landmark
that is still missing. Since every missing landmark has to be built at least once, this never overestimates
the remaining time, so the heuristic is **admissible**.

**4. A\* search**
A priority queue ordered by `f = g + h` expands states until the goal count is reached, and the path is then
rebuilt from parent pointers. Units already in production are included in the start state, so the planner
doesn't build them twice. An iteration cap and a fallback (build the first missing landmark) stop the planner
from slowing down the game.

**5. Integration with the rest of the agent**
When the agent's build queue runs empty, the task manager asks Daniel's Bayesian network for the current
strategy. It maps that strategy to a goal (e.g. aggressive → Marines/Cyclones, defensive → Bunker/Missile Turret,
expansive → a new Command Center) and lets the planner fill the queue. The planner is throttled so it
doesn't run every frame, and supply depots are added automatically when supply runs low.

I also set up the **feature-flag system** in `config.py`, which let all six team members' modules be developed
and switched on independently while sharing one code base. I handled much of the merging and integration
work as well.

### Results

Measured from the game's starting state (1 Command Center, 12 workers), with the search running live in the game:

| Goal | Landmarks | Search time |
|---|---|---|
| 1 Marine | 2 | < 1 s |
| 1 Bunker | 2 | < 1 s |
| 1 Marauder | 3 | ~1 s |
| 1 Ghost | 4 | ~10 s |
| 1 Siege Tank | 4 | ~15 s |
| 1 Battlecruiser | 6 | ~6 min |
| 8 Marines | 2 | > 8 min |

- **Effect on play:** before the planner, the agent followed a fixed build order. If an early attack destroyed a key
  building, it couldn't recover. With the planner, it rebuilds lost tech and keeps reaching advanced units. In
  tests against the built-in StarCraft AI, it went from consistently losing to consistently winning.
- **Limitations:** short goals with 1–4 landmarks are fast enough to run during a game. Deep tech chains and
  large unit counts are not, because the state space grows exponentially once the goal itself isn't a landmark
  and the heuristic has nothing left to guide it. The model also treats production as sequential (no parallel
  production from several buildings). Next steps would be better pruning of the search space, e.g.
  branch-and-bound or search ordering (Churchill & Buro, 2011; Stanley, 2024).

---

## Project structure

```
agents/          Main agent loop (basic_agent.py)
builds/          Build orders and the A* build-order planner
modules/         Task manager, strategy (Bayesian network), Q-learning modules, building placement, map analysis
tasks/           Unit tasks: build, train, gather, scout, attack, move
visualdebugger/  Pygame-based debugging views (heatmaps, paths, flow)
docs/            Documentation of the original course base agent
config.py        SC2 path, feature flags and debug options
techtree.json    Terran tech-tree data used by the planner
q_table.json     Trained Q-table for unit micro
```

## Running it

The bot uses the course's [PyCommandCenter](https://gitlab.liu.se/starcraft-ai-course/pycommandcenter) library,
a Python binding for the StarCraft II API.

1. Install StarCraft II (the free Starter Edition is enough) and build or download PyCommandCenter.
   Place the `commandcenter` module in the project root.
2. Put the map `InterloperTest.SC2Map` in [`maps/`](maps/). It's one of Blizzard's ladder maps and isn't
   included in this repo.
3. `pip install -r requirements.txt`
4. Set `SC2_PATH` in `config.py` to your StarCraft II executable.
5. Turn on the modules you want in `config.py`: `LUKAS_FLAG` (build-order planner), `DANIEL_FLAG` (strategy),
   `LISA_FLAG` (scouting), `VICTORIA` (micro) and `ARTHUR_FLAG` (chokepoints).
6. `python main.py`

## Credits

- **Team:** Lukas Lundblad, Daniel, Lisa, Victoria, Arthur and Cora. Each module above was written by
  the person listed.
- **Base agent:** the task-based agent skeleton (`agents/`, `tasks/`, most of `modules/`, `visualdebugger/`)
  was provided by the TDDD92 course staff at Linköping University. See [`docs/BASE_AGENT.md`](docs/BASE_AGENT.md).
- StarCraft II is a trademark of Blizzard Entertainment.
