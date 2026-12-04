from __future__ import annotations
from threading import Thread
from turtle import distance
from typing import TYPE_CHECKING, List
import math
from collections import deque
if TYPE_CHECKING:
    from agents.basic_agent import BasicAgent
from commandcenter import PLAYER_SELF, PLAYER_NEUTRAL, Point2DI
COMMAND_CENTER_LOCATIONS = []
from pathlib import Path



def calculate_nearest_blocked_tile(heat_map, map_width, map_height, distance_map):

    queue = deque()

    # Initialize blocked tiles
    for y in range(map_height):
        for x in range(map_width):
            if heat_map[y][x] == 0:
                distance_map[y][x] = 0
                queue.append((x, y))

    # right, left, down, up
    directions = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    #BFS to get distance to nearest blocked 
    while queue:
        current_x, current_y = queue.popleft()
        for delta_x, delta_y in directions:
            new_x = current_x + delta_x
            new_y = current_y + delta_y
            current_dist = distance_map[current_y][current_x]
            if 0 <= new_x < map_width and 0 <= new_y < map_height: #Solves issue of indexing out of map/range.
                if distance_map[new_y][new_x] > current_dist + 1: #If  shorter pah to reach this neighbor then update.
                    distance_map[new_y][new_x] = current_dist + 1
                    queue.append((new_x, new_y))
    return distance_map



def get_medial_axis(distance_map, map_width, map_height):
    medial_axis = []
    
    for y in range(1, map_height - 1):
        for x in range(1, map_width - 1):
            val = distance_map[y][x]
            if val <= 1 or val >= 1000000: continue

            if(2 * val > distance_map[y][x-1] + distance_map[y][x+1]) and (2 * val > distance_map[y-1][x] + distance_map[y+1][x]):
                medial_axis.append((x, y))
                
    return medial_axis


def get_chokepoints(medial_axis, distance_map, heat_map):
    chokepoints = []
    axis_set = set(medial_axis)
    THRESHOLD = 10 #Gave the most optimal result from testing, not to narrow not to wide.
    BALANCE = 4 #Larger values gave to many false positives.

    for x, y in medial_axis:
        clearance = distance_map[y][x]
        
        if not (1 <= clearance <= 7): #Only consider tiles with a distance value 7. Larger than 7 is for wider openings not really a chokepoint.
            continue

        neighbors = []
        directions = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]
        #The axis medial graph is quite split up in certain points, 
        #this helper function finds tiles surronding tiles and considers them as well otherwise a lot of points of interest are lost. 
        for dx, dy in directions:
            nx, ny = x + dx, y + dy
            if (nx, ny) in axis_set:
                neighbors.append((nx, ny))

        if len(neighbors) < 2:
            continue
        # print(neighbors)
        #Gets distance from tile in certain direction.
        left = get_dist(x, y, -1, 0, heat_map)
        right = get_dist(x, y, 1, 0, heat_map)
        up = get_dist(x, y, 0, -1, heat_map)
        down = get_dist(x, y, 0, 1, heat_map)

        
        is_h = (1 <= left < THRESHOLD and 1 <= right < THRESHOLD) and (abs(left - right) < BALANCE)
        is_v = (1 <= up < THRESHOLD and 1 <= down < THRESHOLD) and (abs(up - down) < BALANCE)
        #print(x, y, left, right, up, down)

        if (is_h or is_v):
            #print(x, y, left, right, up, down)
            chokepoints.append((x, y, clearance))
    
    return chokepoints

def get_dist(x, y, dir_x, dir_y, heat_map):
    dist = 0
    current_x, current_y = x, y
    while 0 <= current_x < len(heat_map[0]) and 0 <= current_y < len(heat_map):
        if heat_map[current_y][current_x] == 0: return dist
        current_x, current_y, dist = current_x + dir_x, current_y + dir_y, dist + 1
    return 100000000


def get_map_tiles(agent: BasicAgent) -> None:
    INF = 100000000
    map_width = agent.map_tools.width
    map_height = agent.map_tools.height

    heat_map = []
    distance_map = []
    # reversed y because starcraft map starts from top left as (0,0) 
    for y in reversed(range(map_height)):
        row = []
        dist_row = []
        for x in range(map_width):
            #non-walkable
            value = 0  
            if agent.map_tools.is_walkable(x, y):
                value = 1  #Walkable
            dist_row.append(INF)
            row.append(value)
        distance_map.append(dist_row)
        heat_map.append(row)
    
    distance_map = calculate_nearest_blocked_tile(heat_map, map_width, map_height, distance_map)
    medial_axis = get_medial_axis(distance_map, map_width, map_height)
    chokepoints = get_chokepoints(medial_axis, distance_map, heat_map)
    return chokepoints
    
    