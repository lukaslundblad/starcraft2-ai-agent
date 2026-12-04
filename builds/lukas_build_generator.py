from commandcenter import UnitType, TechTree, UNIT_TYPEID, UPGRADE_ID
from builds.actions import * 
from enum import Enum
from builds.states import *
from queue import PriorityQueue
from collections import deque
from config import LUKAS_PRINT_FLAG

#May use later??
        # from commandcenter import Point2DI, Unit, PLAYER_SELF
        # from tasks.task import Task, Status
class STRATEGY(Enum):
    AGGRESSIVE = 1
    EXPANSIVE = 2
    DEFENSIVE = 3

#My build order finding class
class LukasBuild:
    def __init__(self, agent):
        self.agent = agent
        self.actions = Actions(agent) #Initialize actions
        self.current_supply = agent.current_supply #Current supply used
        self.max_supply = agent.max_supply #Current max supply used
        self.minerals = agent.minerals
        self.gas = agent.gas
        self.current_units = agent.get_my_units() #Get all my current units
        # print("My units are: ", self.current_units)

        self.morph_units = [
            #Supply depot lowered is morphed of supply depot
            UnitType(UNIT_TYPEID.TERRAN_SUPPLYDEPOTLOWERED, agent),
            #Then we have all the flying units of another unit
            UnitType(UNIT_TYPEID.TERRAN_BARRACKSFLYING, agent),
            UnitType(UNIT_TYPEID.TERRAN_FACTORYFLYING, agent),
            UnitType(UNIT_TYPEID.TERRAN_STARPORTFLYING, agent),
            UnitType(UNIT_TYPEID.TERRAN_ORBITALCOMMANDFLYING, agent),
            UnitType(UNIT_TYPEID.TERRAN_COMMANDCENTERFLYING, agent)
        ]
        #Priority queue counter as to tiebreak
        self.pq_counter = 0
        #Heuristic scaling factor
        self.HEURISTIC_SCALE = 1200

        #Temporary Goals
        self.goal_1 = {UnitType(UNIT_TYPEID.TERRAN_MARINE, agent): 5} #Build 5 Marines
        self.goal_1_alternative = {UnitType(UNIT_TYPEID.TERRAN_CYCLONE, agent): 2} #Build 2 cyclones
        # self.goal_1_alternative = {UnitType(UNIT_TYPEID.TERRAN_LIBERATOR, agent): 2} #Build 2 widowmines
        self.goal_2 = {UnitType(UNIT_TYPEID.TERRAN_BUNKER, agent): 1} #Build 1 Bunker
        self.goal_2_alternative = {UnitType(UNIT_TYPEID.TERRAN_MISSILETURRET, agent): 1} #1 Missile turret
        self.goal_3 = {UnitType(UNIT_TYPEID.TERRAN_COMMANDCENTER, agent): 1} #Build 1 new commandcenter
        self.goal_3_alternative = {UnitType(UNIT_TYPEID.TERRAN_REFINERY, agent): 2} #Build 2 refinerys
        #Also if expansive we could do a weapons upgrade
        self.upgrade_list = [
            {UPGRADE_ID.TERRANINFANTRYWEAPONSLEVEL1: 1},
            {UPGRADE_ID.TERRANINFANTRYARMORSLEVEL1: 1},
            {UPGRADE_ID.TERRANINFANTRYWEAPONSLEVEL2: 1},
            {UPGRADE_ID.TERRANINFANTRYARMORSLEVEL2: 1},
            {UPGRADE_ID.TERRANINFANTRYWEAPONSLEVEL3: 1},
            {UPGRADE_ID.TERRANINFANTRYARMORSLEVEL3: 1}
        ]

    def plan_build_order(self, our_strategy, pending_units=None)->list[UnitType]:
        """A function that will take in to acount the oponents strategy and the my current situation
        And find a good build order with Q-learning.

        - Calls find_best_unit() to find the optimal thing to build
        - Calls find_best_path_to_unit() to find the best build order to that unit
        """
        #Find optimal unit to build, based of oponents strategy
        units_to_build = self.find_best_unit(our_strategy)
        #Find best build order to the dessired units 
        best_path = self.find_best_path_to_unit(units_to_build, pending_units=pending_units)
        return best_path

    def find_best_unit(self, our_strategy)->UnitType:
        """Q-learning algorithm to find the best unit takes place here!"""
        if our_strategy == STRATEGY.AGGRESSIVE:
            # FIX: Get the UnitType out of the dictionary goal_1_alternative
            unit = list(self.goal_1_alternative.keys())[0]
            # Add only the typeid (the Enum) to the build order
            self.agent.build_order.add(unit.unit_typeid) #Add to build order, make 2 liberators
            return self.goal_1 #Build 5 marines
        elif our_strategy == STRATEGY.DEFENSIVE:
            unit = list(self.goal_2_alternative.keys())[0]
            self.agent.build_order.add(unit.unit_typeid) #Add to build order, make 1 missile turret
            return self.goal_2 #Build one bunker
        else: 
            # upgrade = self.upgrade_list.pop(0) #Pop first upgrade from the list and add it!
            # self.agent.build_order.add(upgrade) #Add to build order, do 1 upgrade
            unit = list(self.goal_2_alternative.keys())[0] #Build 2 refinerys
            amount = list(self.goal_2_alternative.values())[0]
            for _ in range(amount):
                self.agent.build_order.add(unit.unit_typeid)
            return self.goal_3 #Build another commandcenter

    def find_best_path_to_unit(self, goal_units: dict[UnitType: int], pending_units: list = None)->list[UnitType]:
        """Some type of Djinkstras search algorithm through the tech tree to find the best path accourding to costs
        and time to a unit"""
        #Action representation - a = (δ = duration (frames), 
        # r = required resources/prerequisites, 
        # b = borrowed resources (used during action, returned after), 
        # c = consumed resources (used immediately),
        # p = produced resources (units, buildings))
        # Handle default None
        if pending_units is None:
            pending_units = []

        build_order = []
        #So we have - Possible Actions, their corresponding costs in minerals, gas and time (also possibly supply)
        
        # Convert agent's current unit objects into a set of unit types
        my_units = self.current_units
        # current_unit_types = {u.unit_type for u in self.current_units}
        workers = self.agent.WORKER_TYPES #We compute income by workers

        current_time = self.agent.current_frame
        #We have not spent anything yet at this stage
        minerals_cost = 0 
        gas_cost = 0

        #Goal unit type - goal_units = {Unit object : number of these to build}
        goal_unit_type = list(goal_units.keys())[0]
        goal_amount = list(goal_units.values())[0] #How many new units we want to add

        #Step 1 - Identify all Landmarks
        all_landmarks = self.get_landmarks(goal_unit_type)


        # print("=== Landmarks ===")
        # print("For unit: ", goal_unit_type, "Landmarks: ", all_landmarks)
        # print("=================")

        # If no landmarks: no prereqs — just build the goal(s)
        if not all_landmarks:
            if LUKAS_PRINT_FLAG:
                print("We can already build this, no search neeeded!")
            return [goal_unit_type] * goal_amount

        #Step 2 - Define and Initialize states
        current_units_types = [u.unit_type for u in my_units] #So we fix the current units (my units here)
        #ADD the pending units to this list - This makes the A* start from a state where these units "exist"
        # Convert pending IDs to UnitType objects and add them
        for unit_typeid in pending_units:
            #Reconstruct the object as a UnitType so states can use it
            current_units_types.append(UnitType(unit_typeid, self.agent))

        #Define the initial state
        initial_state = States(self.agent, current_time, minerals_cost, gas_cost, workers, current_units_types)
        
        
        missing_count = self.heuristic(initial_state, all_landmarks)
        #If we also have already satisfied all previous landmarks - then do not search, just build the unit
        if missing_count == 0:
            if LUKAS_PRINT_FLAG:
                print("We satisfied all landmarks from start - no search neeeded!")
            return [goal_unit_type] * goal_amount

        # print("--- DEBUG: INITIAL STATE UNITS ---")
        # Convert the frozenset of (ID, count) back to a readable list
        # print([f"{u_id}: {count}" for u_id, count in initial_state.current_units])

        # print(f"Heuristic says {missing_count} landmarks are still missing.")
        # print("----------------------------------\n")

        #Get initial goal count
        initial_count = 0
        for u_type, count in initial_state.current_units:
            if u_type == goal_unit_type.unit_typeid:
                initial_count = count
                break
        
        # print("Initial state units: ", initial_state.current_units)
        #3. Run A*
        build_order = self.a_star(
            landmarks = all_landmarks,
            initial_state = initial_state,
            goal_unit_type = goal_unit_type,
            goal_amount    = goal_amount,
            initial_count = initial_count
        )
        # print("=== NEW Build Order ===")
        # print("Build order will be: ", build_order)
        return build_order

    def a_star(self, landmarks: list, initial_state: States, goal_unit_type: UnitType, goal_amount: int, initial_count = 0) -> list[UNIT_TYPEID]:
        """
        We use the:
        - Open set: Nodes to be evaluated (priority queue - )
        - Closed set: Nodes already evaluated
        - g score: Cost to get to that node
        - h score: Heuristic value to get to the goal from that node
        - f score: Total estimated cost

        - came_from: For path reconstruction
        - action_from: Which action did we use
        - 

        """ 
        #Initialize
        action_state = Actions(self.agent)

        open_set = PriorityQueue() #Nodes to be evaluated
        open_set.put((0, self.pq_counter, initial_state)) #Cost to get to start is 0

        #For reconstruction
        came_from = {}          # child_state → parent_state
        action_from = {}        # child_state → action used

        g_score = {initial_state: 0} #Cost we have used to get to this node

        closed_set = set() #Nodes already evaluated

        iteration = 0
        MAX_ITER = 10000 #Max iterations as to not run forever

        while not open_set.empty():
            iteration += 1
            if iteration > MAX_ITER: #As to not count to infinity, my little fallback option is to build 1 scv
                f, _, current_state = open_set.get() #Best option right now was:
                if LUKAS_PRINT_FLAG:
                    print("A* aborted: too many iterations")
                    print("Current f at abort: ", f)
                    print("Current state at abort: ", current_state.current_units) 
                if landmarks: #Fallback logic
                    #Return the first thing we actually need to progress
                    first_landmark_set = landmarks[0][1]

                    return [UnitType(list(first_landmark_set)[0], self.agent)]
                return [UnitType(UNIT_TYPEID.TERRAN_SCV, self.agent)]
            
            #1. Pick the best (first node in the PQ), the one with lowest f = g + h
            f, _, current_state = open_set.get() #Take the lowest f value node (f, tiebreak, current_node)
            # print("In iteration ", iteration, " Best choice is: ", current_state.current_units, " with f: ", f)

            # ----- GOAL TEST -----
            #2. Goal test - check if we are at the goal state, and if so return the path that got us here!
            if self.goal_satisfied(current_state, goal_unit_type, goal_amount, initial_count):
                if LUKAS_PRINT_FLAG:
                    print(f"At exit we were at: {iteration} iterations. We had landmarks as: {landmarks}. And also cost of the path as: {f}")
                # print("Goal found! With this state: ", current_state.current_units, "and goal is: ", goal_unit_type, " amount: ", goal_amount)
                return self.reconstruct_path(came_from, action_from, current_state)

            #If we have already expanded on the current node we just skip it
            # ----------- or self.is_state_equivalent(current, closed_set): #----- ADD CHECK FOR ALSO EQUIVALENT STATES!
            if current_state in closed_set:
                # print("Skipping already explored state: ", current_state)
                continue
            closed_set.add(current_state)

            # ----- EXPAND -----
            #3. For all possible actions from the picked state in PQ
            # print("Current units from state: ", current_state.current_units)
            # print("Current units from agent: ", self.current_units)
            # print("Are they the same? ", current_state.current_units == self.current_units)
            possible_actions = action_state.get_possible_actions(current_state.current_units)
            if not possible_actions:
                # print("No possible actions from current state: ", current_state)
                continue
            # print("Possible actions from current state at time ", current_state.time, " are: ", possible_actions)
            for action in possible_actions:
                #3a. Create a new state, with that action -OBS! Check if we've explored a equivalent state, then pass
                next_state = current_state.do_action(action)

                # Compute costs
                #3b. Compute the new g (that is the cost that it took to get us here, time + resourses)
                
                # print("----------------------------")
                # print("G old for current state: ", g_score[current_state], " Action", action.unit_typeid)
                
                #We calculated the new values in do_action - with higher gas valuation and lower time
                g_new = g_score[current_state] + next_state.time
                #The new G score - time (is bad), minerals price 
                # g_new = g_score[current_state] + action.build_time * 0.05 + action.mineral_price + action.gas_price * 2.5 # or minerals/gas cost
                # print("G new for next state: ", g_new)
                
                #3c. Compute the new h(this next state) value (the heuristic value)
                h_new = self.heuristic(next_state, landmarks)
                
                # print("Heuristic h_new for action ", action.unit_typeid, " is: ", h_new)
                # print("----------------------------")
                # print("Heuristic h_new for action ", action.unit_typeid, " is: ", h_new)
                # print("And g_new is: ", g_new)
                
                #3d. Compute new f = g_new + h_new
                f_new = g_new + h_new

                #WHAT IS THIS STEP??!
                # If we have seen next_state with better g, skip it
                # if next_state in g_score and g_new >= g_score[next_state]:
                    # continue

                #4. Update open_list - the list that tells us where we came from
                came_from[next_state] = current_state
                action_from[next_state] = action
                g_score[next_state] = g_new

                self.pq_counter += 1 #Increment counter for tiebreaking
                open_set.put((f_new, self.pq_counter, next_state))

            #5. Move the currently picked state to the closed list - Don't expand this state again!
            
            # print("After 1st iteration, open set is: ")
            # for f_val, _, state in open_set.queue:
            #     print("State in open set: ", state.current_units)
            
            closed_set.add(current_state)

            #6. Repeat Steps 1-5 until the goal is reached
            
            # print("End of while loop iteration.", current_state.current_units)
            
            #Finally append the actual goal unit(s)
        print("A* failed to find a path to the goal through no iterations.")
        return None  #Failed

    # # ---------------------------------------------------------
    # #  LANDMARK AND HEURISTIC FOR A*
    # # ---------------------------------------------------------

    def is_state_equivalent(self, current_state, explored_states)->bool:
        """Function to check if we already have explored an equivalent state
        - current_state: The state that we are considering if we should explore
        - explored_states: The states that has already been explored
        A state is equivalent if:
        - Owned units are the same
        - Costs are the same (minerals and gas)
        - Times are the same
        """
        for exp_state in explored_states: #Iterate through every explored state
            if current_state == exp_state:
                print("States were equvalent!! ---------------------- :)")
                return True
        return False

    def is_morph_state(self, unit_type):
        """Flying structure achieves the same as a non flying unit. Also supply_depot_lowered should be 
        the same as non lowered in the tech tree.
        """
        if unit_type in self.morph_units: #If unit is a morphed variation
            return True
        return False

    def get_landmarks(self, goal_unit_type: UnitType) -> list[tuple[str, set[UnitType]]]:
        tech_tree = self.agent.tech_tree
        visited = set()
        layers = [] #We store AND & OR (disjunctive) groups here for landmarks 
        queue = deque([goal_unit_type])
        
        ignored_types = {UNIT_TYPEID.TERRAN_SCV, UNIT_TYPEID.TERRAN_COMMANDCENTER, 
                         UNIT_TYPEID.TERRAN_ORBITALCOMMAND, UNIT_TYPEID.TERRAN_PLANETARYFORTRESS}

        while queue:
            unit = queue.popleft()
            if unit in visited:
                continue
            visited.add(unit)

            tech = tech_tree.get_data(unit)
            
            #1. Builders (OR Group)
            #We only need ONE of the possible producers (e.g., Barracks OR Flying Barracks)
            or_group = set()
            for b in tech.what_builds:
                if not self.is_morph_state(b):
                    if b in visited:
                        continue
                    if b.unit_typeid not in ignored_types:
                        queue.append(b)
                        or_group.add(b.unit_typeid)
            
            if or_group:
                landmark = ("OR", frozenset(or_group))
                if landmark not in layers:
                    layers.append(landmark)

            #2. Required Units (AND Group)
            #We need ALL of these. We add them as separate AND landmarks.
            for req in tech.required_units:
                if not self.is_morph_state(req):
                    if req in visited:
                        continue
                    if req.unit_typeid not in ignored_types:
                        queue.append(req)
                        landmark = ("AND", frozenset({req.unit_typeid}))
                        if landmark not in layers:
                            layers.append(landmark)

            #3. Addons/Upgrades (AND Group)
            for addon in tech.required_addons:
                if addon in visited:
                    continue
                landmark = ("AND", frozenset({addon.unit_typeid}))
                if landmark not in layers:
                    layers.append(landmark)
                    queue.append(addon)
            
            for upgrade in tech.required_upgrades:
                if upgrade in visited:
                    continue
                landmark = ("AND", frozenset({upgrade.unit_typeid}))
                if landmark not in layers:
                    layers.append(landmark)

        return layers
    
    def is_landmark_group_satisfied(self, group_type, req_set, current_units):
        """
        Returns True/False depending on whether current_units satisfies the group.
        - OR means at least one requirement must be present
        - AND means all must be present
        """
        if group_type == "OR": #Do we at least meet one requirement?
            # if len(req_set.intersection(current_units)) > 0:
            #     print(f"1 - intersection: {len(req_set.intersection(current_units))}, should be > 0")
            return len(req_set.intersection(current_units)) > 0

        if group_type == "AND": #Are all requirements met?
            # if req_set.issubset(current_units):
            #     print(f"2 - subset: {req_set.issubset(current_units)}")
            return req_set.issubset(current_units)

        raise ValueError("Invalid landmark group type")
    
    def heuristic(self, state, all_landmarks):
        current_unit_types = {unit_type for unit_type, count in state.current_units}
        total_min_time = 0
        
        #List of missing landmarks
        missing_landmarks = []
        for group_type, req_set in all_landmarks:
            if not self.is_landmark_group_satisfied(group_type, req_set, current_unit_types):
                #Find the quickest unit to build if it's an OR group, (as to make it admissible)
                min_build_time = min([UnitType(uid, self.agent).build_time for uid in req_set])
                total_min_time += min_build_time
                
        return total_min_time

    # # ---------------------------------------------------------
    # #  GOAL AND PATH RECONSTRUCTION FOR A*
    # # ---------------------------------------------------------

    def goal_satisfied(self, current_state, goal_unit_type, goal_added_amount, initial_count = 0):
        """Check if a goal is satisfied - we check this by calculating if we have increased 
        the unit that we wanted to build by goal_amount. Uses the hashable multiset state.
        """
        
        #current_units is a frozenset of (UnitType, count) tuples.
        
        #1. Convert the frozenset of items back to a dict/Counter for easy lookup
        unit_counts = dict(current_state.current_units)
        # print("Current unit counts in state: ", unit_counts)
        
        #2. Get the count of the specific goal unit type
        #If the goal_unit_type isn't in the state, the count is 0 (default value).
        current_count = unit_counts.get(goal_unit_type.unit_typeid, 0)
        # print("Current count of goal unit type ", goal_unit_type, " is: ", count, "And the units we have are: ", unit_counts)

        #3. Check if the required amount is met
        goal_amount = goal_added_amount + initial_count
        # print("Current count of goal unit type ", goal_unit_type, " is: ", count, " and goal amount is: ", goal_amount)
        return current_count >= goal_amount
    
    def reconstruct_path(self, came_from, action_from, current_state)->[UNIT_TYPEID]:
        """
        Backtracks from the goal state to the start state to reconstruct the sequence of actions (units).
        """
        path = []
        
        # We start at the goal state and backtrack until we reach a state with no parent (the start state).
        while current_state in came_from:
            action = action_from[current_state]
            path.append(action)
            current_state = came_from[current_state]

        # The actions are now in reverse order (from goal to start), so we reverse the list.
        path.reverse()
        
        # Note: The actual goal unit(s) are appended in find_best_path_to_unit
        
        return path