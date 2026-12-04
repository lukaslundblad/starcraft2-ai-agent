import json
import random
import math
from commandcenter import Point2D, PLAYER_ENEMY
import commandcenter as pycc
from modules.py_unit import PyUnit


class MicroQLearning:
    def __init__(self, agent, config=None):
        self.agent = agent
        self.q_table = {} 
        if config:
            self.epsilon = config.get("epsilon_start", 1.0)
            self.alpha = config.get("learning_rate", 0.1)
            self.gamma = config.get("discount_factor", 0.9)
        else:
            self.epsilon = 0.2
            self.alpha = 0.1
            self.gamma = 0.9
        self.actions = ["attack", "retreat", "chase"]
        self.history = {}

    def _get_state(self, unit: PyUnit):
        """ Returns the current state of the unit as a tuple. """
        all_enemies = self.agent.unit_collection.get_group(PLAYER_ENEMY)
        if not all_enemies:
            return "no_enemy"
        closest_enemy = min(all_enemies, key=lambda e: self.agent.map_tools.get_ground_distance(unit.unit.position, e.unit.position))
        dist = self.agent.map_tools.get_ground_distance(unit.unit.position, closest_enemy.position)
        COMBAT_RADIUS = 15 
        if dist > COMBAT_RADIUS:
            return "no_enemy"
        if unit.weapon_cooldown == 0:
            can_shoot = 1
        else:
            can_shoot = 0
        attack_range = getattr(unit.unit_type, "attack_range", 5)
        
        if dist > attack_range:
            dist_state = 2 # out of range
        elif dist < attack_range - 1.5:
            dist_state = 0 # too close
        else:
            dist_state = 1 # optimal

        my_hp_ratio = int((unit.unit.hit_points / unit.unit.max_hit_points) * 3)

        if closest_enemy.unit.max_hit_points > 0: 
            enemy_hp_ratio = int((closest_enemy.unit.hit_points / closest_enemy.unit.max_hit_points) * 3)
        else:
            enemy_hp_ratio = 0
               

        return (can_shoot, dist_state, my_hp_ratio, enemy_hp_ratio)


    def choose_action(self, state):
        """ Returns an action based on epsilon-greedy policy. """
        if random.random() < self.epsilon:
            return random.choice(self.actions)
        if state not in self.q_table:
            return random.choice(self.actions)
        return max(self.q_table[state], key=self.q_table[state].get)


    def update(self, state, action, reward, next_state):
        """ Refreshes Q-table based on action taken and reward received. """
        if state not in self.q_table:
            self.q_table[state] = {a: 0 for a in self.actions}
        if next_state not in self.q_table:
            self.q_table[next_state] = {a: 0 for a in self.actions}
        old_value = self.q_table[state][action]
        future_max = max(self.q_table[next_state].values())
        new_value = old_value + self.alpha * (reward + self.gamma * future_max - old_value)
        self.q_table[state][action] = new_value

    def get_reward(self, prev_hp, current_hp, action, state):
        """ Returns a reward based on the action taken and the resulting state. """
        reward = 0
        hp_loss = prev_hp - current_hp
        if hp_loss > 0:
            reward -= 5 # damage taken, bad
        can_shoot, dist_state, my_hp_ratio, enemy_hp_ratio = state
        if action == "attack":
            if can_shoot == 1 and dist_state <= 1: 
                reward += 5 # good, can shoot and in range
            elif can_shoot == 0:
                reward -= 2 # bad, can't shoot
        if action == "retreat":
            if can_shoot == 0: 
                reward += 2 # good, can't shoot so retreating
            elif dist_state == 2:
                reward -= 2 # bad, retreating while in range
        return reward


    def handle_unit(self, unit):
        """ Runs Q-learning micromanagement for a single unit. """
        self.epsilon_min = 0.05
        self.epsilon_decay_rate = 0.999995
        current_state = self._get_state(unit)
        
        if current_state == "no_enemy":
            return "no_enemy"
        if unit.id in self.history:
            prev_state, prev_action, prev_hp = self.history[unit.id]
            reward = self.get_reward(prev_hp, unit.unit.hit_points, prev_action, prev_state)
            if not unit.is_alive:
                final_reward = -100
                self.update(prev_state, prev_action, final_reward, current_state)
                del self.history[unit.id]
                return
            self.update(prev_state, prev_action, reward, current_state)
        
        action = self.choose_action(current_state)
        self.history[unit.id] = (current_state, action, unit.unit.hit_points)
        enemy_units = self.agent.unit_collection.get_group(PLAYER_ENEMY)
        closest_enemy = min(enemy_units, key=lambda e: self.agent.map_tools.get_ground_distance(unit.unit.position, e.unit.position))

        if self.epsilon > self.epsilon_min:
            self.epsilon *= self.epsilon_decay_rate
        if not closest_enemy: 
            return
        if action == "attack":
            unit.attack_unit(closest_enemy.unit) 
        elif action == "chase":
            unit.move(closest_enemy.position)
        elif action == "retreat":
            # calculate direction away from enemy
            dx = unit.position.x - closest_enemy.position.x
            dy = unit.position.y - closest_enemy.position.y
            length = math.sqrt(dx**2 + dy**2)
            if length > 0:
                dx /= length
                dy /= length
            
            # move 3 steps away from enemy to be safe
            retreat_dist = 3
            new_x = unit.position.x + dx * retreat_dist
            new_y = unit.position.y + dy * retreat_dist
            
            unit.move(Point2D(new_x, new_y))

        return current_state
    
    def save_json(self, filename="q_table.json"):
        """Save Q-table as JSON file"""
        json_ready_table = {str(k): v for k, v in self.q_table.items()}
        with open(filename, "w") as f:
            json.dump(json_ready_table, f, indent=4)

    def load_json(self, filename="q_table.json"):
        """Load Q-table from JSON file"""
        try:
            with open(filename, "r") as f:
                raw_data = json.load(f)
                self.q_table = {}
                for i, j in raw_data.items():
                    if i == "no_enemy":
                        self.q_table[i] = j
                    else:
                        tuple_key = tuple(map(int, i.replace("(", "").replace(")", "").split(',')))
                        self.q_table[tuple_key] = j
        except FileNotFoundError:
            print("Ingen JSON-fil hittades, startar med tom tabell.")