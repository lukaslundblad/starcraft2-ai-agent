# ----------------------------
# Lisa scout metrics
class ScoutMetrics:
    """ Measure scouting efficiency and coverage metrics. """
    def __init__(self):
        self.scouted_bases = set() # list of unique scouted bases
        self.first_enemy_seen_time = None # time when the first ememy was seen
        self.scouted_enemy_units = set() # list of enemy units scouted, use set to avoid duplicates
        self.scout_lifetimes = [] # list of scout lifetimes
        self.amount_of_visit = {} # dictionary to track scouting times for each base

    def log_scout_bases(self, base_pos):
        """ Log the base position when scouted. """
        self.scouted_bases.add(base_pos)

        if base_pos in self.amount_of_visit:
            self.amount_of_visit[base_pos] += 1
        else:
            self.amount_of_visit[base_pos] = 1

    def log_enemy_seen(self, enemy_unit, current_frame):
        """ Log the first time an enemy unit is seen and add to scouted enemy units. """
        if enemy_unit is None: 
            return
        if self.first_enemy_seen_time is None:
            self.first_enemy_seen_time = current_frame # store the time a first enemy is seen
        self.scouted_enemy_units.add(enemy_unit.unit_type.unit_typeid) # Use unit_id to avoid duplicates 

   

    def summary(self):
        """Returns the different measure factors """
        # Average visits per base
        if len(self.amount_of_visit) > 0:
            avg_visits_per_base = sum(self.amount_of_visit.values()) / len(self.amount_of_visit)
        else:
            avg_visits_per_base = 0

        return {
            "bases_scouted": len(self.scouted_bases),
            "enemy_units_discovered": len(self.scouted_enemy_units),
            "first_enemy_seen_time": self.first_enemy_seen_time,
            "avg_visits_per_base": avg_visits_per_base
            }
    
# ----------------------------