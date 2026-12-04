import random
from commandcenter import Point2D

# ------------------------------------------------
# Lisa
# skapa en reward lista så att man ser att rewardet blir högre med tiden
class Qscout:
    """Handles Q-learning for the scouting task."""

    def __init__(self, alpha=0.2, gamma=0.0, epsilon=0.3):
        # Parameters for Q-learning
        self.alpha = alpha      # Learning rate
        self.gamma = gamma      # Discount factor
        self.epsilon = epsilon  # Exploration rate

        # Definition of q-table as a dictionary
        self.q_table = {}

        # Updating Q after a scouting decision
        self.last_state = None
        self.last_action = None

    def categorize_time(self, time_since_scouted: int):
        """Convert time since last scouted into discrete states 0/1/2."""
        if time_since_scouted < 1000:
            return 0  # early
        elif time_since_scouted < 2000:
            return 1 # mid
        else:
            return 2 # late
        

    def categorize_distance(self, distance: float):
        """Convert square distance (hypotenusa in square) into discrete states 0/1/2."""
        if distance < 40**2:
            return 2  # close
        elif distance < 80**2:
            return 1 # medium
        else:
            return 0 # far
        

    def categorize_enemy_strength(self, enemies_near_base: int):
        """Convert number of enemy units near base seen into discrete states 0/1/2."""
        if enemies_near_base == 0:
            return 0  # none
        elif enemies_near_base < 5:
            return 1 # few
        else:
            return 2 # many
        

    def create_state(self, base_pos: Point2D, scout_pos: Point2D, enemy_units, last_visit_times):
        """Create the state tuple (time, distance, enemy_strength) for Q-learning."""
        
        distance = scout_pos.square_distance(base_pos) # Between scout and base
        
        close_enemies = [ # Enemies close to the specific base 
            unit for unit in enemy_units if unit.position.square_distance(base_pos) < 20**2
            ]
        enemy_amount = len(close_enemies)

        time_since_last_visit = last_visit_times.get(base_pos, 9999)  # Default to a large number if never visited

        # Create discrete state categories
        time_cat = self.categorize_time(time_since_last_visit)
        distance_cat = self.categorize_distance(distance)
        enemy_strength_cat = self.categorize_enemy_strength(enemy_amount)   

        return (time_cat, distance_cat, enemy_strength_cat)

    
    def choose_next_base(self, bases, scout_pos, enemy_units, last_visit_times):
        """Choose next base to scout ussing epsilon-greedy exploration and Q- values exploitation"""

        if random.random() < self.epsilon:
            # Explore random base
            chosen = random.choice(bases)
            self.last_state = None
            self.last_action = None
            return chosen  
        
        best_q = float("-inf")
        best_base = None
        best_state = None

        for base in bases:
            state = self.create_state(base, scout_pos, enemy_units, last_visit_times)
            q_value = self.q_table.get(state, 0.0)

            if q_value > best_q:
                best_q = q_value
                best_base = base
                best_state = state

        self.last_state = best_state
        self.last_action = 1 # the action is to scout this base

        return best_base
    

    def reward(self, state):
        """Calculate reward after scouting a base."""
        
        time_cat, dist_cat, enemy_cat = state
        reward = 0

        # Time reward
        if time_cat == 2:  # late
            reward += 40
        elif time_cat == 1:  # mid
            reward += -30
        else:  # early
            reward += -50


        # Enemy strength reward
        if enemy_cat == 2:  # many
            reward += 40
        elif enemy_cat == 1:  # few
            reward += 20
        else:  # none
            reward += -30


        # Distance reward
        if dist_cat == 2:  # close
            reward += 5
        elif dist_cat == 1:  # medium               
            reward += 0
        else:  # far
            reward += -5

        return reward



    def q_update(self, reward, new_state):
        """Update Q-table after receiving a reward."""
        previous_key = (self.last_state, self.last_action)
        previous_q = self.q_table.get(previous_key, 0.0) # Use 0.0 if there is no Q-value
        best_possible_q = self.q_table.get((new_state, 1), 0.0) # action = 1, how good is the future?

        # Q-learning formula 
        # alpha - learning capacity
        # gamma - future reward
        updated_q = previous_q + self.alpha * (reward + self.gamma * best_possible_q - previous_q) # move the q-value closer to future desicion

        self.q_table[previous_key] = updated_q # using the new updated q-value


# ------------------------------------------------


       

    

