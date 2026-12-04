from collections import Counter
from commandcenter import UnitType, TechTree, UNIT_TYPEID, PLAYER_SELF

class constants:
    MINERAL_INCOME_PER_WORKER = 0.05 #Per game frame
    GAS_INCOME_PER_WORKER = 0.05


class States:
    def __init__(self, agent, time, minerals, gas, worker_ids, current_units: frozenset):
        self.agent = agent
        self.time = time
        self.minerals = minerals
        self.gas = gas

        #current_units: MUST be a list/iterable of UnitType objects here
        if isinstance(current_units, frozenset):
             #If it's already in the final form (from do_action), use it
             self.current_units = current_units
        else:
             #Convert list of UnitType objects to a hashable multiset: frozenset of (UnitType, count) pairs
             self.current_units = frozenset(Counter(current_units).items())

        #Workers: no multiplicity per ID, frozenset is fine
        self.worker_ids = frozenset(worker_ids)

        # Handle the mix of Objects and IDs in current_units
        if isinstance(current_units, frozenset):
            self.current_units = current_units
        else:
            clean_ids = []
            for item in current_units:
                if hasattr(item, 'unit_typeid'):
                    clean_ids.append(item.unit_typeid) #Extract ID from Object
                else:
                    clean_ids.append(item) #Already an ID
            self.current_units = frozenset(Counter(clean_ids).items())

        self.worker_ids = frozenset(worker_ids)

        #Income calculations 
        unit_counts = dict(self.current_units)
        num_refineries = unit_counts.get(UNIT_TYPEID.TERRAN_REFINERY, 0)
        num_workers = len(self.worker_ids)
        
        #We can only mine gas if we have Refineries
        max_gas_workers = num_refineries * 3
        
        if num_refineries > 0:
            gas_workers = min(max(0, num_workers - 16), max_gas_workers) #We assume workers only on minerals after 16
            mineral_workers = num_workers - gas_workers #Rest of workers are on minerals
        else:
            gas_workers = 0 #No refineries, no gas mining
            mineral_workers = num_workers

        self.income = (
            mineral_workers * constants.MINERAL_INCOME_PER_WORKER,
            gas_workers * constants.GAS_INCOME_PER_WORKER
        )

    def do_action(self, action_to_do: UnitType):
        """Return a NEW State with unit multiplicity preserved."""

        new_time = self.time + action_to_do.build_time
        #Accumulate resources over the build_time of the action
        earned_minerals = self.income[0] * action_to_do.build_time
        earned_gas = self.income[1] * action_to_do.build_time

        #Subtract cost, add income
        new_minerals = self.minerals - action_to_do.mineral_price + earned_minerals
        new_gas = self.gas - action_to_do.gas_price + earned_gas

        #Convert frozenset of (UnitType, count) back to a mutable dict
        unit_counts = dict(self.current_units)
        
        #Increment the count for the built unit
        u_id = action_to_do.unit_typeid
        unit_counts[u_id] = unit_counts.get(u_id, 0) + 1

        #Convert back to the hashable multiset form
        new_units_frozenset = frozenset(unit_counts.items())

        #Workers are assumed unchanged
        new_worker_ids = self.worker_ids

        return States(
            self.agent,
            new_time,
            new_minerals,
            new_gas,
            new_worker_ids,
            new_units_frozenset #We pass the hashable multiset
        )

    def __hash__(self):
        return hash((
            int(self.time), 
            int(self.minerals),
            int(self.gas), 
            self.current_units, 
            self.worker_ids
        ))

    def __eq__(self, other):
        #Comparison to check if the number of each unit type is the same.
        return (
            isinstance(other, States)
            and int(self.time) == int(other.time)
            and int(self.minerals) == int(other.minerals)
            and int(self.gas) == int(other.gas)
            and self.current_units == other.current_units
            and self.worker_ids == other.worker_ids
        )