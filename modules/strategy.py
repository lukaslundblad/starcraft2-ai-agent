from pgmpy.models import DiscreteBayesianNetwork
from pgmpy.factors.discrete import TabularCPD
from pgmpy.inference import VariableElimination
from commandcenter import PLAYER_SELF, PLAYER_ENEMY

import numpy as np

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    #from tasks.task import Task
    #from modules.py_unit import PyUnit
    from agents.basic_agent import BasicAgent

class BayNetwork:

    STRATEGIES = ["Defensive", "Offensive", "Expand"]
    ENEMY_STATES = ["Low", "Medium", "High", "Unknown"]
    READINESS_STATES = ["Low", "Medium", "High"]
    ECONOMY_STATES = ["Low", "Medium", "High"]

    VALUE_WORKER = 50
    VALUE_GAS = 1.0
    VALUE_MINERAL = 1.0


    def __init__(self, agent: "BasicAgent"):
        self.agent = agent
        self.model = None
        self.last_seen_enemy_frame = None
        self.last_seen_enemy_strength = None  # "Low" | "Medium" | "High"

        self.current_strategy = None

        self.build_network()
    

    
    def get_strategy(self, temperature: float = 0.6, switch_threshold: float = 0.1):
        """
            temperature -> how much we trust the probabilities (>= 1.0 -> highly, < 1.0 less )
            threshold -> how much better the new strategy must be inorder to switch to it (0.05 - 0.25)
        """
        belief = self.get_beliefs()["strategy"]

       
        if self.current_strategy is None:
            self.current_strategy = self.sample_from_belief(belief, temperature)
            return self.current_strategy

        current_weight = belief[self.current_strategy]
        best_strategy = max(belief, key=belief.get)
        best_weight = belief[best_strategy]

        
        if best_strategy != self.current_strategy:
            if best_weight - current_weight > switch_threshold:
                self.current_strategy = best_strategy

        return self.current_strategy

    def get_strategy_weights(self):

        beliefs = self.get_beliefs()
        return beliefs["strategy"]
    
    def sample_from_belief(self, belief, temperature):
        strategies = list(belief.keys())
        weights = np.array(list(belief.values()), dtype=float)

        if temperature != 1.0:
            weights = weights ** (1.0 / temperature)

        weights /= weights.sum()

        return np.random.choice(strategies, p=weights)
    

    def get_beliefs(self):
        economy = self.economy_to_state()
        readiness = self.readiness_to_state()
        enemy = self.observed_enemy_to_state()

        evidence = {
            "EconomyState": economy,
            "OurReadiness": readiness,
            "ObservedEnemy": enemy,
        }

        query = self.infer.query(
            variables=["Strategy"],
            evidence=evidence,
            show_progress=False
        )

        strategy_belief = dict(
            zip(query.state_names["Strategy"], query.values)
        )

        return {
            "state": {
                "EconomyState": economy,
                "OurReadiness": readiness,
                "ObservedEnemy": enemy,
            },
            "strategy": strategy_belief,
        }

    def economy_to_state(self):
        """TODO: Make it more advanced, include gamephase and perhaps overall value of base and current troops deployed"""
        workers = self.agent.unit_collection.get_group(
            PLAYER_SELF,
            lambda unit: unit.unit_type.is_worker
        )

        economy_score = (
            (len(workers) * self.VALUE_WORKER) + (self.agent.minerals * self.VALUE_MINERAL) + (self.agent.gas * self.VALUE_GAS)
        )

        if economy_score < 1600:
            return "Low"
        elif economy_score < 3200:
            return "Medium"
        else:
            return "High"


    def readiness_to_state(self):
        """TODO: Make it more advanced, include types of units and maybe add gamephase (early, mid, late game etc)"""
        army = self.agent.unit_collection.get_group(PLAYER_SELF, lambda u: u.unit_type.is_combat_unit)

        size = len(army)

        if size < 10:
            return "Low"
        elif size < 20:
            return "Medium"
        else:
            return "High"
        
    def observed_enemy_to_state(self):
        enemy_units = self.agent.unit_collection.get_group(PLAYER_ENEMY)
        current_frame = self.agent.current_frame

        visible_combat = [
            u for u in enemy_units
            if u.unit_type.is_combat_unit
        ]

        if not visible_combat:
            return self.decay_enemy_memory(current_frame)

        n = len(visible_combat)

        if self.last_seen_enemy_strength == "Low":
            if n >= 15:
                strength = "Medium"
            else:
                strength = "Low"

        elif self.last_seen_enemy_strength == "Medium":
            if n >= 35:
                strength = "High"
            elif n <= 7:
                strength = "Low"
            else:
                strength = "Medium"

        elif self.last_seen_enemy_strength == "High":
            if n <= 20:
                strength = "Medium"
            else:
                strength = "High"

        else:
            strength = "Low" if n < 10 else "Medium"

        self.last_seen_enemy_strength = strength
        self.last_seen_enemy_frame = current_frame
        return strength

    
    def build_network(self):
        model = DiscreteBayesianNetwork([
            ("ObservedEnemy", "Strategy"),
            ("OurReadiness", "Strategy"),
            ("EconomyState", "Strategy")
        ])


        observed_enemy_cpd = TabularCPD(
            variable="ObservedEnemy",
            variable_card=4,
            values=[[0.25], [0.25], [0.25], [0.25]],
            state_names={"ObservedEnemy": self.ENEMY_STATES}
        )

        readiness_cpd = TabularCPD(
            variable="OurReadiness",
            variable_card=3,
            values=[[0.3], [0.4], [0.3]],
            state_names={"OurReadiness": self.READINESS_STATES}
        )

        economy_cpd = TabularCPD(
            variable="EconomyState",
            variable_card=3,
            values=[[0.3], [0.4], [0.3]],
            state_names={"EconomyState": self.ECONOMY_STATES}
        )

        strategy_table = self.build_strategy_cpd()
        strategy_values = self.flatten_strategy_cpd(strategy_table)

        strategy_cpd = TabularCPD(
        variable="Strategy",
        variable_card=3,
        evidence=["EconomyState", "OurReadiness", "ObservedEnemy"],
        evidence_card=[3, 3, 4],
        values= strategy_values,
        state_names={
            "Strategy": self.STRATEGIES,
            "ObservedEnemy": self.ENEMY_STATES,
            "OurReadiness": self.READINESS_STATES,
            "EconomyState": self.ECONOMY_STATES,
        })


        model.add_cpds(
            observed_enemy_cpd,
            readiness_cpd,
            economy_cpd,
            strategy_cpd
        )

        
        assert model.check_model()

        self.model = model
        self.infer = VariableElimination(model)

    def decay_enemy_memory(self, current_frame):
        
        if self.last_seen_enemy_strength is None:
            return "Unknown"

        frames_since_seen = current_frame - self.last_seen_enemy_frame

        if frames_since_seen < 300:
            return self.last_seen_enemy_strength
        
        if frames_since_seen < 600:
            return "Unknown"

        return "Unknown"


    def build_strategy_cpd(self):
        """
            P(Strategy | Economy, Readiness, Enemy)
            Makes the cpd more readable and editable
            returns { ("Econ", "Ready"): {Enemy : [Def, Off, Exp]} }
        """

        return {
            ("Low", "Low"): {
                "Low":     {"Defensive": 0.4, "Offensive": 0.1, "Expand": 0.5},
                "Medium":  {"Defensive": 0.5, "Offensive": 0.2, "Expand": 0.3},
                "High":    {"Defensive": 0.8, "Offensive": 0.1, "Expand": 0.1},
                "Unknown": {"Defensive": 0.3, "Offensive": 0.1, "Expand": 0.6},
            },
            ("Low", "Medium"): {
                "Low":     {"Defensive": 0.5, "Offensive": 0.3, "Expand": 0.2},
                "Medium":  {"Defensive": 0.4, "Offensive": 0.4, "Expand": 0.2},
                "High":    {"Defensive": 0.7, "Offensive": 0.2, "Expand": 0.1},
                "Unknown": {"Defensive": 0.6, "Offensive": 0.3, "Expand": 0.1},
            },
            ("Low", "High"): {
                "Low":     {"Defensive": 0.4, "Offensive": 0.4, "Expand": 0.2},
                "Medium":  {"Defensive": 0.3, "Offensive": 0.5, "Expand": 0.2},
                "High":    {"Defensive": 0.6, "Offensive": 0.3, "Expand": 0.1},
                "Unknown": {"Defensive": 0.5, "Offensive": 0.4, "Expand": 0.1},
            },
            ("Medium", "Low"): {
                "Low":     {"Defensive": 0.5, "Offensive": 0.3, "Expand": 0.2},
                "Medium":  {"Defensive": 0.4, "Offensive": 0.4, "Expand": 0.2},
                "High":    {"Defensive": 0.7, "Offensive": 0.2, "Expand": 0.1},
                "Unknown": {"Defensive": 0.6, "Offensive": 0.3, "Expand": 0.1},
            },
            ("Medium", "Medium"): {
                "Low":     {"Defensive": 0.4, "Offensive": 0.4, "Expand": 0.2},
                "Medium":  {"Defensive": 0.3, "Offensive": 0.5, "Expand": 0.2},
                "High":    {"Defensive": 0.6, "Offensive": 0.3, "Expand": 0.1},
                "Unknown": {"Defensive": 0.5, "Offensive": 0.4, "Expand": 0.1},
            },
            ("Medium", "High"): {
                "Low":     {"Defensive": 0.3, "Offensive": 0.5, "Expand": 0.2},
                "Medium":  {"Defensive": 0.2, "Offensive": 0.6, "Expand": 0.2},
                "High":    {"Defensive": 0.5, "Offensive": 0.4, "Expand": 0.1},
                "Unknown": {"Defensive": 0.4, "Offensive": 0.5, "Expand": 0.1},
            },
            ("High", "Low"): {
                "Low":     {"Defensive": 0.4, "Offensive": 0.4, "Expand": 0.2},
                "Medium":  {"Defensive": 0.3, "Offensive": 0.5, "Expand": 0.2},
                "High":    {"Defensive": 0.6, "Offensive": 0.3, "Expand": 0.1},
                "Unknown": {"Defensive": 0.5, "Offensive": 0.4, "Expand": 0.1},
            },
            ("High", "Medium"): {
                "Low":     {"Defensive": 0.3, "Offensive": 0.5, "Expand": 0.2},
                "Medium":  {"Defensive": 0.2, "Offensive": 0.6, "Expand": 0.2},
                "High":    {"Defensive": 0.5, "Offensive": 0.4, "Expand": 0.1},
                "Unknown": {"Defensive": 0.4, "Offensive": 0.5, "Expand": 0.1},
            },
            ("High", "High"): {
                "Low":     {"Defensive": 0.2, "Offensive": 0.6, "Expand": 0.2},
                "Medium":  {"Defensive": 0.1, "Offensive": 0.7, "Expand": 0.2},
                "High":    {"Defensive": 0.4, "Offensive": 0.5, "Expand": 0.1},
                "Unknown": {"Defensive": 0.3, "Offensive": 0.6, "Expand": 0.1},
            },
        }


    def flatten_strategy_cpd(self, cpd):
        """
            Creates the build_strategy_cpd to the correct table format (used by the pgmpy lib)
        """
        defensive = []
        offensive = []
        expand = []

        for economy in self.ECONOMY_STATES:
            for readiness in self.READINESS_STATES:
                state_block = cpd[(economy, readiness)]

                for enemy in self.ENEMY_STATES:
                    probs = state_block[enemy]

                    defensive.append(probs["Defensive"])
                    offensive.append(probs["Offensive"])
                    expand.append(probs["Expand"])

        return [defensive, offensive, expand]


# Old get_strategy (trusts the probabilities blindly and chooses the one with highest everytime)
"""
    def get_strategy(self):
        evidence = {
            "EconomyState": self.economy_to_state(),
            "OurReadiness": self.readiness_to_state(),
            "ObservedEnemy": self.observed_enemy_to_state()
        }

        query = self.infer.query(
            variables=["Strategy"],
            evidence=evidence,
            show_progress=False
        )

        strategy_probs = query.values
        labels = query.state_names["Strategy"]

        return labels[strategy_probs.argmax()]
"""