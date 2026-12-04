from __future__ import annotations
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from modules.py_unit import PyUnit
    from agents.basic_agent import BasicAgent

from commandcenter import UnitType, Point2D
from tasks.task import Task, Status
from queue import SimpleQueue
#-----------------------
# Lisa
from commandcenter import PLAYER_SELF, PLAYER_ENEMY, PLAYER_NEUTRAL, UNIT_TYPEID, Unit
from config import LISA_FLAG
#-----------------------

class Scout(Task):
    """Task for scouting a list of bases."""

    def __init__(self, scout_bases: SimpleQueue[Point2D], prio: int, agent: BasicAgent):
        super().__init__(prio=prio, candidates=agent.WORKER_TYPES)
        self.agent: BasicAgent = agent
        self.unit_type: Optional[UnitType] = None
        self.scout_bases: SimpleQueue[Point2D] = scout_bases
        self.scout_target: Optional[Point2D] = None
        self.fails: int = 0
        self.previous_pos: Optional[Point2D] = None
        # "Thus, what is of supreme importance in war is to attack the enemy's strategy", Sun Tzu, The Art of War.


    def on_start(self, py_unit: PyUnit) -> Status:
        """
        Start or restart the task.

        :return: Status.DONE if there is a list of targets and the task has been given to at suitable unit.
        Status.FAIL if unit not suitable.
        """
        if LISA_FLAG:
            # -----------------------
            # Lisa scouting
            py_unit.spawn_frame = self.agent.current_frame
            # -----------------------

        # Preparing for different strategies depending on UNIT_TYPEID that's scouting.
        self.unit_type = py_unit.unit_type.unit_typeid

        #  If it has a target the task is restarted
        if self.target:
            py_unit.move(self.target)
            return Status.DONE

        # Sets first target, then removes it from list
        self.target = self.scout_bases.get()

        # From start only support for worker scouting.
        if self.unit_type in self.candidates:
            py_unit.move(self.target)
        # Features for other units could be added.
        else:
            return Status.FAIL
        return Status.DONE

    def on_step(self, py_unit: PyUnit) -> Status:
        """
        Checks if the task is continuing.

        :return: Status.DONE if unit is finished scouting. Status.NOT_DONE if it keeps scouting.
        Status.FAIL if unit is idle.
        """
        if not self.target:
            return Status.DONE

        if py_unit.is_idle:
            return Status.FAIL

        if not py_unit.is_alive:
            # If a scout dies and we return FAIL yet another one is automatically sent to (probably) the same destiny.
            # So even if the scouting fails, we claim DONE. Another scouting mission has to be ordered.
            return Status.DONE 

        # Are we near the coordinate yet? Just close enough. < distance 5 arbitrarily chosen.
        if py_unit.position.square_distance(self.target) < 5 ** 2:
            return self.switch_target(py_unit)

        # Are we stuck?
        if py_unit.position == self.previous_pos:
            self.fails += 1
            if self.fails == 5:
                # Scout is really stuck. Trying to switch focus to next point of interest to scout.
                return self.switch_target(py_unit)
            return Status.NOT_DONE

        # We're still on the move.
        self.fails = 0
        self.previous_pos = py_unit.position
        return Status.NOT_DONE

    


    def switch_target(self, py_unit: PyUnit) -> Status:
        if LISA_FLAG:
            #Switch the task target to the next base in the queue

            #--------------------
            # Lisa scouting

            # Logging scout metrics when a base is reached
            if self.target is not None:
                self.agent.scout_metrics.log_scout_bases(self.target)
                # Add last visited time for Q-learning
                self.agent.last_scout_times[self.target] = self.agent.current_frame

            enemy_units = self.agent.unit_collection.get_group(PLAYER_ENEMY)
            #  metrics 
            for enemy in enemy_units:
                self.agent.scout_metrics.log_enemy_seen(
                    enemy_unit=enemy,
                    current_frame=self.agent.current_frame
                )
            # Create new state for Q-learning   
            scout_pos = py_unit.position
            last_visit = self.agent.last_scout_times

            new_state = self.agent.q_scout.create_state(
                base_pos=self.target,
                scout_pos=scout_pos,
                enemy_units=enemy_units,
                last_visit_times=last_visit
            )

            reward = self.agent.q_scout.reward(new_state)

            # Q-update using last_state and last_action
            self.agent.q_scout.q_update(
                reward=reward,
                new_state=new_state
            )

            if self.scout_bases.empty():
                #return Status.DONE
                pass

            bases_pos = [base.position for base in self.agent.base_location_manager.base_locations if
                            not (base.is_player_start_location(PLAYER_SELF) or base.is_player_start_location(PLAYER_ENEMY))]

            # Add enemy start base position to bases_pos
            enemy_start = self.agent.base_location_manager.get_player_starting_base_location(PLAYER_ENEMY).position
            bases_pos.append(enemy_start)
            
            chosen_base = self.agent.q_scout.choose_next_base(
                bases=bases_pos,
                scout_pos=py_unit.position, # Använd scoutens nuvarande position
                enemy_units=self.agent.unit_collection.get_group(PLAYER_ENEMY),
                last_visit_times=self.agent.last_scout_times
            )

            if chosen_base:
                self.target = chosen_base
                self.agent.main_scout_position = py_unit.position
                py_unit.move(self.target)
                return Status.NOT_DONE 
            
            else:
                # Om Q-learning inte hittade någon bas (listan bases_pos var tom)
                print("Scout: Q-Learning kunde inte välja nästa bas. Återgår till Idle.")
                return Status.DONE
            
            #-----------------------
        if not LISA_FLAG:
            if self.scout_bases.empty():
                # No more coordinates in list to scout.
                return Status.DONE
            else:
                # Switching target to next coordinates in list to scout.
                self.target = self.scout_bases.get()
                py_unit.move(self.target)
                return Status.NOT_DONE


            #-----------------------
            # lisa tog bort kod
            #if self.scout_bases.empty():
            #    # No more coordinates in list to scout.
            #    return Status.DONE
            #else:
                #--------------------
            #    py_unit.move(self.target)
            #    return Status.NOT_DONE
        
        #-----------------------
            


