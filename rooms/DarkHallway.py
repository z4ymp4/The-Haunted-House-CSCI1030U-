from rooms.base import Room

HOUSE_MAP ={
     "dark_hallway": ["library"],
    "library": ["kitchen"],
    "kitchen": ["bedroom"],
    "bedroom": ["exit_door"],
    "exit_door": [],
}

MAZE ={
    
}

def count_reachable(graph,room, seen = None):
    pass

def find_path(maze,node,visited =None):
    pass


class DarkHallway(Room):
    pass