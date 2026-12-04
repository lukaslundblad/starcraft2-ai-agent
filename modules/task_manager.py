from __future__ import annotations
from typing import TYPE_CHECKING, Any, Type, Union, Optional

if TYPE_CHECKING:
    from tasks.task import Task
    from modules.py_unit import PyUnit
    from agents.basic_agent import BasicAgent

from tasks.task import Status, Idle
from tasks.train import Train, BuildAddon, Morph, Research
from tasks.gather_minerals import GatherMinerals
from tasks.gather_gas import GatherGas
from tasks.build import Build
from tasks.scout import Scout
from tasks.attack import Attack
from commandcenter import PLAYER_SELF, PLAYER_ENEMY, UNIT_TYPEID, UnitType, UPGRADE_ID
from modules.extra import exists_producer_for, get_worker_type, has_prerequisites
from queue import SimpleQueue
from config import DEBUG_CONSOLE, LUKAS_FLAG, LUKAS_PRINT_FLAG, DANIEL_FLAG, DANIEL_PRINT
#import Lukas stuff
from builds.lukas_build_generator import STRATEGY
from builds.lukas_build_generator import LukasBuild

# Daniel's module strategy
from modules.strategy import BayNetwork

#Lisas code
from config import LISA_FLAG


RESOURCE_PRIO = 10
WORKER_PRIO = 6
UNIT_PRIO = 5
ADDON_PRIO = 4
UPGRADE_PRIO = 4
BUILDING_PRIO = 3
SCOUT_PRIO = 2
ATTACK_PRIO = 2


class TaskCollection:
    """A class that represents a collection of tasks."""

    def __init__(self):
        self.tasks: set[Task] = set()

    def __str__(self):
        return self.tasks.__str__()

    def __iter__(self):
        return self.tasks.__iter__()

    def get_tasks(self, task_type: Type[Task], target: Any, *unit_types: UnitType) -> set[Task]:
        """
        Gets all tasks matching conditions.
        :param task_type: The type of tasks to retrieve.
        :param target: The target the task should have.
        :param unit_types: The unit_types the task should have as candidates.
        :return: A set of tasks that matches the task_type, target, and unit_types.
        """
        return_set = self.tasks.intersection(
            {task for task in self.tasks if isinstance(task, task_type)}).intersection(
            {task for task in self.tasks if type(task.target) == type(target) and task.target == target})

        for unit_type in unit_types:
            return_set = return_set.intersection({task for task in self.tasks if unit_type in task.candidates})

        return return_set

    def add(self, task: Task) -> None:
        """Add a task to the collection."""
        self.tasks.add(task)

    def remove(self, task: Task) -> None:
        """Removes the task form the collection."""
        if task in self.tasks:
            self.tasks.remove(task)

    def is_empty(self) -> bool:
        """Returns whether the task collection is empty."""
        return len(self.tasks) == 0


class TaskManager:
    """A class that manages the tasks."""

    def __init__(self, agent: BasicAgent):
        self.current_tasks = TaskCollection()
        self.agent = agent
        self.task_queue = TaskCollection()
        self.have_attacked = 0

        #Track the specific target we are currently optimizing for
        self.current_build_target = None
        #Throttle variables - For lukas build not running every frame
        self._lukas_last_frame = -1
        self._lukas_handled_empty = False
        # Daniel's Strategy Bayesian Network
        if DANIEL_FLAG:
            self.strategy_ai = BayNetwork(agent)
        if LUKAS_FLAG and not DANIEL_FLAG: #Only Lukas build active
            self.strategy = STRATEGY.EXPANSIVE #Default strategy, changes once the build order is empty to aggressive


    def on_step(self, new_units: list[PyUnit]) -> None:
        """
        Handles all tasks for current step.

        New units are given idle tasks,
        current tasks are performed,
        new tasks are generated and queued, and
        queued tasks are distributed.
        """
        for py_unit in new_units:
            idle_task = Idle()
            py_unit.give_task(idle_task)
            self.current_tasks.add(idle_task)
        self.perform_tasks()
        self.generate_tasks()
        self.distribute_tasks()

        #Daniel's Print(Debug)
        if DANIEL_FLAG:
            if (self.agent.current_frame - 1) % 50 == 0:
                beliefs = self.strategy_ai.get_beliefs()

                state = beliefs["state"]
                weights = beliefs["strategy"]

                chosen = self.strategy_ai.get_strategy()
                if DANIEL_PRINT:
                    print(
                        f"Eco={state['EconomyState']} | "
                        f"Ready={state['OurReadiness']} | "
                        f"Enemy={state['ObservedEnemy']} | "
                        f"Chosen={chosen} | "
                        f"Weights={weights}"
                    )


    def generate_tasks(self) -> None:
        """Generates all tasks that need to be preformed by the bot."""
        self.gather()
        self.build()
        self.attack()
        if self.agent.current_frame == 1:
            self.scout()

    def gather(self) -> None:
        """
        All tasks for gathering minerals from mineral fields and gas from refineries are created here.
        The number of tasks created is equal to the number of missing workers to maximise output.
        """
        worker_types = self.agent.WORKER_TYPES
        for base in self.agent.base_location_manager.get_occupied_base_locations(PLAYER_SELF):
            townhalls = self.agent.unit_collection.get_group(
                lambda u: u.tile_position == base.depot_position and u.unit_type.is_resource_depot)
            if not townhalls or not townhalls.pop().is_completed:
                # This base is occupied by an indicator or an incomplete townhall
                break

            minerals = [mineral for mineral in base.minerals if mineral.minerals_left_in_mineralfield > 0]
            diff = len(minerals) * 2 - len(self.agent.unit_collection.get_group(base, *worker_types)) - len(
                self.task_queue.get_tasks(GatherMinerals, base, *worker_types))
            if diff > 0:
                for i in range(0, diff):
                    self.task_queue.add(GatherMinerals(base, RESOURCE_PRIO, self.agent))
            elif diff < 0:
                # TODO: Remove gather task from excessive workers
                pass
            refineries = self.agent.unit_collection.get_group(base, PLAYER_SELF, lambda
                u: u.unit_type.is_refinery and u.is_completed and u.gas_left_in_refinery > 0)
            for refinery in refineries:
                workers_in_refinery = self.agent.unit_collection.get_group(refinery)
                diff = 3 - len(workers_in_refinery) - len(
                    self.task_queue.get_tasks(GatherGas, refinery, *worker_types))
                if diff > 0:
                    for i in range(0, diff):
                        self.task_queue.add(GatherGas(refinery, RESOURCE_PRIO + 1 - i, self.agent))
                elif diff < 0:
                    # TODO: Remove gather task from excessive workers
                    pass

    def build(self) -> None:
        """
        All tasks for building, upgrading, and researching upgrade units and building are created here.
        If the top item on the build order can be built, a task corresponding to the action needed is created.
        Otherwise an action for training a worker is created.
        """
        to_build = self.agent.build_order.peek()
        #Here i can replace the to_build with Lukas build order maybe?
        if LUKAS_FLAG:
            # --- Throttling & Logic Checks ---
            should_run_lukas = False
            #Trigger A: Target changed (We finished the last item, time for a new plan)
            if to_build != self.current_build_target:
                should_run_lukas = True
            #Trigger B: Queue is empty (Run strategy generator once)
            elif self.agent.build_order.is_empty() and not self._lukas_handled_empty:
                should_run_lukas = True

            #Safety: Don't run twice in the same frame (prevents lag and multiple of same item being added)
            if should_run_lukas and self.agent.current_frame - self._lukas_last_frame < 22:
                should_run_lukas = False
            if should_run_lukas:
                #====================================================================
                #----- HANDLING OF PENDING TASKS - WE COUNT THEM AS BUILT UNITS -----
                #====================================================================
                #Check what units are pending in the task list
                pending_ids = []

                # Define the helper function
                def extract_target_id(task):
                    """Extracts the unit ID from a task."""
                    # CASE 1: Construction (Supply Depots, Barracks, etc.)
                    # The 'Build' class uses 'building_type'
                    if hasattr(task, 'building_type') and task.building_type:
                        val = task.building_type
                        if hasattr(val, 'unit_typeid'): return val.unit_typeid
                        return val

                    # CASE 2: Training (Marines, SCVs) & Morphing
                    # 'Train', 'Morph', 'BuildAddon' use 'unit_type'
                    if hasattr(task, 'unit_type') and task.unit_type:
                        val = task.unit_type
                        if hasattr(val, 'unit_typeid'): return val.unit_typeid
                        return val 
                    
                    # CASE 3: Research (Stimpack, Weapons, etc.)
                    # 'Research' uses 'upgrade_type'
                    if hasattr(task, 'upgrade_type') and task.upgrade_type:
                        val = task.upgrade_type
                        if hasattr(val, 'upgrade_id'): return val.upgrade_id
                        return val
                    
                    return None

                #Check Task Queue (The ones who are waiting)
                for task in self.task_queue:
                    uid = extract_target_id(task)
                    if uid is not None:
                        pending_ids.append(uid)
                
                #Check Active Tasks (The ones in Progress)
                for task in self.current_tasks:
                    uid = extract_target_id(task)
                    if uid is not None:
                        pending_ids.append(uid)

                # print("-----------------------------------------------------------------")
                # print("Pending units counted as built: ", pending_ids, "and current already built units: ", self.agent.get_my_units())
                # print("-----------------------------------------------------------------")
                # #====================================================================
                #-----              END OF HANDLING OF PENDING TASKS            -----
                #====================================================================

                old_build = to_build #Just for printing
                
                #Initialize Lukas build
                lukas_build = LukasBuild(self.agent)
                if self.agent.build_order.is_empty(): #We get a new build order accourding to strategy
                    self._lukas_last_frame = self.agent.current_frame + 720 #Add significant delay, as to not run to often!
                    if LUKAS_PRINT_FLAG:
                        print("Lukas flag is active, build order empty, finding new things!")
                        print("-----------------------------------------------------------------------------")
                    if DANIEL_FLAG:
                        if DANIEL_PRINT or LUKAS_PRINT_FLAG:
                            print("Daniel's Strategy Bayesian Network is active! Strategy chosen: ", self.strategy_ai.get_strategy())
                        daniels_strategy = self.strategy_ai.get_strategy()
                        print(f"we are choosing something with daniels flag {daniels_strategy}")
                        if daniels_strategy == "Defensive":
                            strategy_choosen = STRATEGY.DEFENSIVE
                        elif daniels_strategy == "Expand":
                            strategy_choosen = STRATEGY.EXPANSIVE
                        else:
                            strategy_choosen = STRATEGY.AGGRESSIVE
                        path_to_build = lukas_build.plan_build_order(strategy_choosen, pending_units=pending_ids)
                    else: #Assume strategy aggressive if no Daniel strategy
                        path_to_build = lukas_build.plan_build_order(STRATEGY.AGGRESSIVE, pending_units=pending_ids)
                        if LUKAS_PRINT_FLAG:
                            print("STRATEGY AGGRESSIVE SELECTED! Daniels flag is not active.")
                        self.strategy = STRATEGY.AGGRESSIVE #Update our current strategy, because daniel strategy not active
                    if LUKAS_PRINT_FLAG: #for print output only!
                        if DANIEL_FLAG:
                            old_build = daniels_strategy
                        else:
                            old__build = "Something from lukas generator"
                        count_to_build = 0
                    print("-----------------------------------------------------------------------------")


                    self._lukas_handled_empty = True #Mark that we handled the empty building queue
                # print("=================================================================================")
                else: #If we have a current build order, optimize it!
                    self._lukas_last_frame = self.agent.current_frame #Update last frame we ran this
                    to_build_unit_type = UnitType(to_build, self.agent)

                    # --- Count how many we need ---
                    # We must pop items to count them, but store them to put back later
                    popped_items = []
                    count_to_build = 0
                    
                    while not self.agent.build_order.is_empty():
                        next_item = self.agent.build_order.peek()
                        if next_item == to_build:
                            count_to_build += 1
                            popped_items.append(self.agent.build_order.pop())
                        else:
                            break
                    # print("BEFORE: What we want to build: ", to_build_unit_type, " Count: ", count_to_build)
                    
                    #Calculate the new path
                    to_build_dict = {to_build_unit_type: count_to_build}
                    path_to_build = lukas_build.find_best_path_to_unit(to_build_dict, pending_units=pending_ids)

                #Safety check for None result
                if path_to_build is None or len(path_to_build) == 0:
                    if LUKAS_PRINT_FLAG:
                        print(f"LukasBuild failed to find path")
                    #Put the popped item back so we don't lose it
                    if to_build:
                        #Empty the queue into a temporary list
                        temp_queue = []
                        while not self.agent.build_order.is_empty():
                            item = self.agent.build_order.peek()
                            self.agent.build_order.pop()
                            temp_queue.append(item)
                        #Put the old item back first into the build order
                        self.agent.build_order.add(to_build) 

                        #Put the rest of the old items back into the build order
                        for old_item in temp_queue:
                            self.agent.build_order.add(old_item)                
                
                else: #We got a new build order
                    # --- Build order Queue-handling ---
                    #2. Empty the queue into a temporary list
                    temp_queue = []
                    while not self.agent.build_order.is_empty():
                        item = self.agent.build_order.peek()
                        self.agent.build_order.pop()
                        temp_queue.append(item)

                if LUKAS_PRINT_FLAG:
                    print("=============================================================================")
                    print("From old target: ", old_build, "x", count_to_build)
                    print("We found replacements for build order: ", path_to_build)
                    print("=============================================================================")

                #------------------------------------------------------------------
                #-------------SUPPLY CHECK-----------------------------------------
                #------------------------------------------------------------------
                #2.5 Check for if more supply is needed (or close to being needed)
                def check_if_supply_is_needed(path):
                    """Little helper function for checking if we are in need of new supply"""
                    if self.agent.max_supply >= 200: #We are currently maxed out
                        return False
                    #Add upp the supply needed for the path
                    supply_needed = self.agent.current_supply
                    for unit in path:
                        supply_needed += unit.supply_required
                    if supply_needed >= self.agent.max_supply: #If supply will be exceeded
                        return True
                    #If we are at very low supply (might be beginning of the game)
                    elif self.agent.current_supply < 16:
                        if self.agent.current_supply >= self.agent.max_supply -2:
                            return True
                        else:
                            return False
                    #If we are close to supply block
                    elif self.agent.current_supply >= self.agent.max_supply - 4:
                        return True
                    else:
                        return False


                supply_depot = UnitType(UNIT_TYPEID.TERRAN_SUPPLYDEPOT, self.agent)
                #Check if supply depot is not the next queued item
                if (to_build != supply_depot.unit_typeid and path_to_build[0].unit_typeid != supply_depot.unit_typeid and self.current_build_target != supply_depot.unit_typeid): #Check if we aren't already creating a supply depot
                    if check_if_supply_is_needed(path_to_build): #Check if we are in need of supply
                        self.agent.build_order.add(supply_depot.unit_typeid) #Added a supply depot
                        if LUKAS_PRINT_FLAG:
                            print("Added a supply depot first in the build order!")
                #------------------------------------------------------------------
                #------------------- END SUPPLY CHECK -----------------------------
                #------------------------------------------------------------------
                    
                #3 Put the new path into the build order
                for production in path_to_build:
                    self.agent.build_order.add(production.unit_typeid)
                
                #4. Put the rest of the old items back into the build order
                for old_item in temp_queue:
                    self.agent.build_order.add(old_item)
                # print("Is my item first? ", self.agent.build_order.peek() == path_to_build[0])

                #5. Re-select the new top item to build
                to_build = self.agent.build_order.peek() #Select the new top item to build
                
                # print("current build target: ", self.current_build_target, ". Is of type: ", type(self.current_build_target))


                self.current_build_target = to_build #Repoint to the new target

                # print("New top in build order after Lukas processing: ", self.agent.build_order)
                # print("New build order after Lukas processing: ", self.agent.build_order)

                # print("New top in build order after Lukas processing: ", self.agent.build_order)
                # print("New build order after Lukas processing: ", self.agent.build_order)
                # print("All tasks in the task queue: ", self.task_queue)
                # print("=============================================================================")

            
        if to_build is not None:
            type_to_build = UnitType(to_build, self.agent) if isinstance(to_build, UNIT_TYPEID) else to_build
            

            if self.can_produce(type_to_build):
                # We can build this now!

                #------------------------------------
                #MAYBE place my code here instead?
                #------------------------------------


                production_task = self.get_production_task(type_to_build)
                if production_task:
                    
                    self.task_queue.add(production_task)
                    self.agent.build_order.pop()
                    return
        # Build order empty, or we can't produce next building,
        # let's build workers for now instead.
        type_to_build = get_worker_type(self.agent)
        workers_needed = len([t for t in self.task_queue if type_to_build.unit_typeid in t.candidates])
        if workers_needed:
            # Only build workers if we need them for tasks
            producer_types = self.agent.tech_tree.get_data(type_to_build).what_builds
            producer_type_ids = {prod.unit_typeid for prod in producer_types}
            producers = self.agent.unit_collection.get_group(PLAYER_SELF, lambda
                u: u.unit_type.unit_typeid in producer_type_ids and isinstance(u.task, Idle))
            queued = self.task_queue.get_tasks(Train, type_to_build)
            for _ in range(len(producers) - len(queued)):
                self.task_queue.add(Train(type_to_build, WORKER_PRIO, self.agent))

    def can_produce(self, type_to_build: Union[UnitType, UPGRADE_ID]) -> bool:
        """Returns whether we have the required units/upgrades to produce a type."""
        return exists_producer_for(self.agent, type_to_build) and has_prerequisites(self.agent, type_to_build)

    def get_production_task(self, type_to_build: Union[UnitType, UPGRADE_ID]) -> Optional[Task]:
        """Returns a task that can create/upgrade the unit/upgrade type."""
        if isinstance(type_to_build, UPGRADE_ID):
            return Research(type_to_build, UPGRADE_PRIO, self.agent)

        if not type_to_build.is_building:
            return Train(type_to_build, UNIT_PRIO, self.agent)

        if type_to_build.is_addon:
            return BuildAddon(type_to_build, ADDON_PRIO, self.agent)

        if type_to_build.get_equivalent_units:
            return Morph(type_to_build, UPGRADE_PRIO, self.agent)

        pos = self.agent.py_building_placer.find_position(type_to_build)
        if pos:
            return Build(type_to_build, pos, BUILDING_PRIO, self.agent)

        return None

    def attack(self) -> None:
        """Generates attack tasks targeting the enemy starting base for every combat unit."""
        pos = self.agent.base_location_manager.get_player_starting_base_location(PLAYER_ENEMY).position

        if self.task_queue.is_empty() and self.agent.build_order.is_empty() and\
                self.agent.current_frame > 10 and self.agent.current_frame - self.have_attacked > 1000 :
            self.have_attacked = self.agent.current_frame
            py_units = self.agent.unit_collection.get_group(PLAYER_SELF, lambda u: u.unit_type.is_combat_unit, Idle)
            for i in range(0, len(py_units)):
                self.task_queue.add(Attack(pos, ATTACK_PRIO, self.agent))
        elif LUKAS_FLAG and DANIEL_FLAG: #We are all the time adding units to the build order, so we need to attack more often
            if self.strategy_ai.get_strategy() == "Offensive": #Check if we have strategy Offensive
                self.have_attacked = self.agent.current_frame
                py_units = self.agent.unit_collection.get_group(PLAYER_SELF, lambda u: u.unit_type.is_combat_unit, Idle)
                for i in range(0, len(py_units)):
                    self.task_queue.add(Attack(pos, ATTACK_PRIO, self.agent))
        elif LUKAS_FLAG and not DANIEL_FLAG: #Lukas build only
            if self.strategy == STRATEGY.AGGRESSIVE: #Check if we have strategy Aggressive
                self.have_attacked = self.agent.current_frame
                py_units = self.agent.unit_collection.get_group(PLAYER_SELF, lambda u: u.unit_type.is_combat_unit, Idle)
                for i in range(0, len(py_units)):
                    self.task_queue.add(Attack(pos, ATTACK_PRIO, self.agent))


    def scout(self) -> None:
        """
        Finds the two closest bases to the enemy's starting location and creates a task to scout these bases and the
        staring base of the opponent.
        """
        # Scout, compiles a list over bases to scout
        enemy_base_pos = self.agent.base_location_manager.get_player_starting_base_location(PLAYER_ENEMY).position
        # Getting a complete list of all base positions, but removing PLAYER_SELF and PLAYER_ENEMY starting bases.
        bases_pos = [base.position for base in self.agent.base_location_manager.base_locations if
                     not (base.is_player_start_location(PLAYER_SELF) or base.is_player_start_location(PLAYER_ENEMY))]
        
        # ---------------------------------
        # lisa - kod för q learning
        if LISA_FLAG:
            # Add enemy start base position to bases_pos
            enemy_start = self.agent.base_location_manager.get_player_starting_base_location(PLAYER_ENEMY).position
            bases_pos.append(enemy_start)
            
            chosen_base = self.agent.q_scout.choose_next_base(
            bases_pos, # all possible bases to scout
            scout_pos=self.agent.main_scout_position, # scout position right now for distance calculation
            enemy_units=self.agent.unit_collection.get_group(PLAYER_ENEMY), # list of enemy and their positions
            last_visit_times=self.agent.last_scout_times # dictionary of last visit times for bases
            )
            # ---------------------------------
            # Calculating distance from PLAYER_ENEMY starting base location to all other potential bases.
            
        # ---------------------------------
        # Lisa tog bort:
        if not LISA_FLAG:
            bases_pos.sort(key=lambda p: int(self.agent.map_tools.get_ground_distance(enemy_base_pos, p)))
        # ---------------------------------

        scout_bases = SimpleQueue()

        # ---------------------------------
        # lisa - kod för q learning:
        if LISA_FLAG:
            scout_bases.put(chosen_base)
        # ---------------------------------


        # ---------------------------------
        # Lisa tog bort:
        if not LISA_FLAG:
            # Add the two bases closest to the enemy base, with the furthest added first
            for i in range(min(2, len(bases_pos)))[::-1]:
                scout_bases.put(bases_pos[i])
            # Add enemy base - the final base location to visit before finished.
            scout_bases.put(enemy_base_pos)
         # ---------------------------------


        # Creates a new task and provides a queue of coordinates to visit
        new_task = Scout(scout_bases, SCOUT_PRIO, self.agent)
        self.task_queue.add(new_task)

    def perform_tasks(self) -> None:
        """Calls every unit's on_step and handles if the task of the unit is done, not done, or failed."""
        for py_unit in self.agent.unit_collection.get_group(PLAYER_SELF):
            status: Status = py_unit.on_step()
            if status == Status.DONE:
                #Maybe add something here about adding more to the build order?

                
                
                
                #Absolutely maybe
                self.current_tasks.remove(py_unit.task)
                idle_task = Idle()
                py_unit.give_task(idle_task)
                self.current_tasks.add(idle_task)
            elif status == Status.NOT_DONE:
                pass
            elif status.is_fail():
                self.current_tasks.remove(py_unit.task)
                if py_unit.task.restart_on_fail:
                    self.task_queue.add(py_unit.task)
                if py_unit.is_alive:
                    idle_task = Idle()
                    py_unit.give_task(idle_task)
                    self.current_tasks.add(idle_task)

    def distribute_tasks(self) -> None:
        """
        Distributes the tasks in the task queue to the units. If a task can't be given to a unit it remains in the task
        queue to be distributed in the future.
        """
        tasks_to_remove = []
        checked_tasks: set[str] = set()

        for task in sorted(self.task_queue, key=lambda t: t.prio):
            if (str(task)) in checked_tasks:
                continue

            py_units = self.agent.unit_collection.get_group(PLAYER_SELF, lambda
                u: u.is_completed and u.task.prio > task.prio and u.is_alive and u.unit_type.unit_typeid in task.candidates)
            py_units = sorted(py_units, key=lambda u: (
                -u.task.prio, u.position.square_distance(u.task.target_position) if u.task.target_position else 0))

            task_started = False
            for py_unit in py_units:
                old_task = py_unit.task
                status = py_unit.give_task(task)
                if not status.is_fail():
                    if old_task.restart_on_fail:
                        # Old task overridden, re-add it to task queue
                        self.task_queue.add(old_task)
                    self.current_tasks.remove(old_task)
                    self.current_tasks.add(task)
                    tasks_to_remove.append(task)
                    if task.target:
                        self.agent.unit_collection.add_to_group(task.target, py_unit)
                    if old_task.target:
                        self.agent.unit_collection.remove_from_group(old_task.target, py_unit)
                    task_started = True
                    break
                else:
                    if DEBUG_CONSOLE:
                        print(f"Failed to start task {task} with unit {py_unit}: {status}")
                    if status == Status.FAIL_CANT_AFFORD:
                        break

            if not task_started:
                # No unit can perform ths task this tick
                checked_tasks.add(str(task))

        for task in tasks_to_remove:
            self.task_queue.remove(task)
