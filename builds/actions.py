from commandcenter import UnitType, TechTree, UNIT_TYPEID, TypeData
from builds.tech_tree_data import TechTreeData

class Actions:
    def __init__(self, agent):
        self.agent = agent #Find the built in tech_tree through agent.tech_tree
        self.techtree = TechTreeData() #Create and initialize my techtree data

        #Add all the Terran units to this list
        self.all_units = [
            #All terran buildings
            UnitType(UNIT_TYPEID.TERRAN_COMMANDCENTER, agent),
            UnitType(UNIT_TYPEID.TERRAN_REFINERY, agent),
            UnitType(UNIT_TYPEID.TERRAN_SUPPLYDEPOT, agent),
            #UnitType(UNIT_TYPEID.TERRAN_SUPPLYDEPOTLOWERED, agent),
            UnitType(UNIT_TYPEID.TERRAN_BARRACKS, agent),
            UnitType(UNIT_TYPEID.TERRAN_BUNKER, agent),
            UnitType(UNIT_TYPEID.TERRAN_ORBITALCOMMAND, agent),
            UnitType(UNIT_TYPEID.TERRAN_FACTORY, agent),
            UnitType(UNIT_TYPEID.TERRAN_GHOSTACADEMY, agent),
            UnitType(UNIT_TYPEID.TERRAN_STARPORT, agent),
            UnitType(UNIT_TYPEID.TERRAN_ARMORY, agent),
            UnitType(UNIT_TYPEID.TERRAN_FUSIONCORE, agent),
            UnitType(UNIT_TYPEID.TERRAN_ENGINEERINGBAY, agent),
            UnitType(UNIT_TYPEID.TERRAN_MISSILETURRET, agent),
            UnitType(UNIT_TYPEID.TERRAN_SENSORTOWER, agent),
            UnitType(UNIT_TYPEID.TERRAN_PLANETARYFORTRESS, agent),
            #All Terran addons
            UnitType(UNIT_TYPEID.TERRAN_BARRACKSTECHLAB, agent),
            UnitType(UNIT_TYPEID.TERRAN_FACTORYTECHLAB, agent),
            UnitType(UNIT_TYPEID.TERRAN_STARPORTTECHLAB, agent),
            #UnitType(UNIT_TYPEID.TERRAN_TECHLAB) ???
            #All Terran units
            UnitType(UNIT_TYPEID.TERRAN_SCV, agent),
            UnitType(UNIT_TYPEID.TERRAN_MARINE, agent),
            UnitType(UNIT_TYPEID.TERRAN_REAPER, agent),
            UnitType(UNIT_TYPEID.TERRAN_MARAUDER, agent),
            UnitType(UNIT_TYPEID.TERRAN_HELLION, agent),
            UnitType(UNIT_TYPEID.TERRAN_SIEGETANK, agent),
            UnitType(UNIT_TYPEID.TERRAN_GHOST, agent),
            UnitType(UNIT_TYPEID.TERRAN_VIKINGFIGHTER, agent),
            UnitType(UNIT_TYPEID.TERRAN_MEDIVAC, agent),
            UnitType(UNIT_TYPEID.TERRAN_RAVEN, agent),
            UnitType(UNIT_TYPEID.TERRAN_BANSHEE, agent),
            UnitType(UNIT_TYPEID.TERRAN_THOR, agent),
            UnitType(UNIT_TYPEID.TERRAN_BATTLECRUISER, agent)
        ]

    def get_all_actions(self)->list[UnitType]:
        """Returns all the actions (units) in the game (for the Terran race)"""
        return self.all_units

    def requirement_satisfiability(self, building_req, unit_req, addon_req, upgrade_req, current_units):
        """Returns whether we satisfy the requirements for a unit"""
        if building_req & current_units or not building_req: #Owning one of these is enough
            if unit_req & current_units or not unit_req: #Owning one of these is enough
                if addon_req & current_units or not addon_req: #Owning one of these next to the producer is required
                    if upgrade_req.issubset(current_units): #Owning all of these are required
                        return True
        return False

    def get_possible_actions(self, current_units) -> list[UnitType]:
        """Find all possible actions of a given state"""
        possible_actions = []

        # --- FIX 1: Normalize Current Units to RAW INTEGERS ---
        current_unit_ids = set()

        def to_unit_type(item):
            # If it's a UnitType object, get ID
            if hasattr(item, 'unit_type'):
                return item.unit_type
            # If it's an Enum or int, ensure it's an int
            return UnitType(item, self.agent)

        if isinstance(current_units, frozenset):
             # From States.py: frozenset({(ID, count), ...})
             for id, count in current_units:
                 current_unit_ids.add(to_unit_type(id))
        else:
             # From A* reconstruction: list of Objects
             for id in current_units:
                 current_unit_ids.add(to_unit_type(id))

        # --- FIX 2: Normalize Requirements to RAW INTEGERS ---
        for unit_type in self.all_units:
            # Tech tree returns Objects (UnitType)
            tech_up = self.agent.tech_tree.get_data(unit_type)
            
            # Convert to Integers so they match current_unit_ids
            required_buildings = {unit_type for unit_type in tech_up.required_units}
            required_producers = {unit_type for unit_type in tech_up.what_builds}
            required_addons    = {unit_type for unit_type in tech_up.required_addons}
            required_upgrades  = {unit_type for unit_type in tech_up.required_upgrades}
            sat = self.requirement_satisfiability(required_buildings, required_producers, required_addons, required_upgrades, current_unit_ids)
            if sat:
                # if unit_type == UnitType(UNIT_TYPEID.TERRAN_MARAUDER, self.agent):
                #     print(f"We found marauder as a possibility for current units: {current_units}")
                possible_actions.append(unit_type)
        # print("Possible actions: ", [u for u in possible_actions]) #All the actions we got
        return possible_actions