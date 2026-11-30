"""Room 1: The Dark Hallway (Member 1).
Data structure: a STACK of visited spots powers the 'back' command.
Algorithm: BACKTRACKING search powers the 'hint' command."""
from rooms.base import Room

# The house as a graph: each room lists the rooms it leads to.
HOUSE_MAP = {
    "dark_hallway": ["library"],
    "library": ["kitchen"],
    "kitchen": ["bedroom"],
    "bedroom": ["exit_door"],
    "exit_door": [],
}

# The hallway itself is a small maze. "finds" = goal, "trap" = hurts you.
MAZE = {
    "entrance": {"text": "You stand at the mouth of the Dark Hallway.",
                 "exits": {"left": "alcove", "right": "pit", "forward": "corridor"}},
    "alcove": {"text": "In a small alcove something glints on the floor...",
               "exits": {}, "finds": "flashlight"},
    "pit": {"text": "The floor gives way under your feet!", "exits": {}, "trap": True},
    "corridor": {"text": "A narrow corridor. Branches lead left and forward.",
                 "exits": {"left": "cobwebs", "forward": "nook"}},
    "cobwebs": {"text": "Thick cobwebs block the way. A dead end.", "exits": {}},
    "nook": {"text": "At the end of the corridor, a key hangs on a hook!",
             "exits": {}, "finds": "key"},
}


def count_reachable(graph, room, seen=None):
    """Recursively count the rooms reachable from `room` (including itself)."""
    if seen is None:
        seen = set()
    if room in seen:
        return 0
    seen.add(room)
    return 1 + sum(count_reachable(graph, nxt, seen) for nxt in graph[room])


def find_path(maze, node, visited=None):
    """Backtracking: try each exit, undo (return None) on dead ends.
    Returns the list of directions to the nearest goal, or None."""
    visited = visited if visited is not None else set()
    visited.add(node)
    spot = maze[node]
    if "finds" in spot:
        return []
    for direction, nxt in spot["exits"].items():
        if nxt in visited or maze[nxt].get("trap"):
            continue
        rest = find_path(maze, nxt, visited)
        if rest is not None:
            return [direction] + rest
    return None


class DarkHallway(Room):
    room_id = "dark_hallway"
    title = "The Dark Hallway"
    reward_keys = ["hallway_key"]
    reward_items = ["flashlight"]

    def __init__(self, settings):
        super().__init__(settings)
        self.path_taken = None

    def play(self, ctx, player):
        others = ctx.hub.others_in(self.title, ctx.name)
        if others:
            ctx.say(f"(Also in the hallway: {', '.join(others)})")
        node = "entrance"
        trail = []  # the stack of spots you came from
        while True:
            spot = MAZE[node]
            ctx.say(spot["text"])
            if spot.get("trap"):
                ctx.say("You have fallen into a trap! (-1 Health)")
                if not player.take_damage(1):
                    ctx.say("You have died in the Dark Hallway.")
                    return False
                ctx.say(f"Health: {player.health}")
                node = trail.pop()  # climb back out
                continue
            if "finds" in spot:
                if spot["finds"] == "flashlight":
                    ctx.say("You have found a flashlight!")
                    player.add_item("flashlight")
                else:
                    ctx.say("You take the key!")
                    player.add_key("hallway_key")
                self.path_taken = spot["finds"]
                ctx.event("move", f"{ctx.name} found the {spot['finds']} in the hallway")
                return self.finish(player)
            options = list(spot["exits"]) + (["back"] if trail else [])
            ctx.say("Options: " + ", ".join(options) + "  (or 'hint')")
            choice = ctx.ask("Which way? ").lower().strip()
            if choice == "back" and trail:
                node = trail.pop()
            elif choice == "hint":
                path = find_path(MAZE, node)
                ctx.say(f"A whisper says: try going {path[0]}." if path
                        else "A whisper says: there is nothing here - go back.")
            elif choice in spot["exits"]:
                trail.append(node)
                node = spot["exits"][choice]
                ctx.event("move", f"{ctx.name} heads {choice} in the hallway")
            else:
                ctx.say("Invalid choice.")

    def to_dict(self):
        return {"path_taken": self.path_taken}

    def from_dict(self, data):
        self.path_taken = data.get("path_taken")