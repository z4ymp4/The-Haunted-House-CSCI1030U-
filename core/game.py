"""Game class: runs the rooms, saves and loads (Member 6)."""
import json
import os
import time

from core.Player import Player
from rooms.DarkHallway import DarkHallway, HOUSE_MAP, count_reachable
from rooms.Library import LibraryRoom
from rooms.kitchen import KitchenRoom
from rooms.bedroom import BedroomRoom
from rooms.exit_door import ExitRoom

ROOM_CLASSES = [DarkHallway, LibraryRoom, KitchenRoom, BedroomRoom, ExitRoom]
ROOM_IDS = [cls.room_id for cls in ROOM_CLASSES]

DIFFICULTY = {
    "easy":   {"health": 5, "attempts": 4, "ghost_damage": 1},
    "normal": {"health": 4, "attempts": 3, "ghost_damage": 1},
    "hard":   {"health": 3, "attempts": 2, "ghost_damage": 2},
}

# Expected shape of a save file; used by validate().
SAVE_TEMPLATE = {
    "difficulty": str,
    "current_room": int,
    "player": {"name": str, "health": int, "items": list,
               "keys": list, "rooms_completed": list},
    "rooms": dict,
}


def build_settings(difficulty, riddles_file, inventory_size):
    settings = dict(DIFFICULTY[difficulty])
    settings.update(difficulty=difficulty, riddles_file=riddles_file,
                    inventory_size=inventory_size, required_keys=3,
                    riddles_needed=2)
    return settings


def validate(data, template, where="save"):
    """Recursively check that nested save data matches the template."""
    if isinstance(template, dict):
        if not isinstance(data, dict):
            raise ValueError(f"{where} should be an object")
        for key, sub in template.items():
            if key not in data:
                raise ValueError(f"{where} is missing '{key}'")
            validate(data[key], sub, f"{where}.{key}")
    elif not isinstance(data, template):
        raise ValueError(f"{where} should be {template.__name__}")


class Game:
    def __init__(self, settings, player, scoreboard, save_path):
        self.settings = settings
        self.player = player
        self.scoreboard = scoreboard
        self.save_path = save_path
        self.rooms = [cls(settings) for cls in ROOM_CLASSES]
        self.current = 0

    def skip_to(self, room_id):
        """Practice mode: start at a later room with earlier rewards granted."""
        index = ROOM_IDS.index(room_id)
        for room in self.rooms[:index]:
            room.give_rewards(self.player)
            self.player.rooms_completed.append(room.room_id)
        self.current = index

    def to_dict(self):
        return {
            "difficulty": self.settings["difficulty"],
            "current_room": self.current,
            "player": self.player.to_dict(),
            "rooms": {room.room_id: room.to_dict() for room in self.rooms},
        }

    def save(self):
        folder = os.path.dirname(self.save_path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.save_path, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, save_path, scoreboard, riddles_file, inventory_size):
        with open(save_path) as f:
            data = json.load(f)
        validate(data, SAVE_TEMPLATE)
        if not 0 <= data["current_room"] < len(ROOM_CLASSES):
            raise ValueError("save has an invalid current_room")
        settings = build_settings(data["difficulty"], riddles_file, inventory_size)
        game = cls(settings, Player.from_dict(data["player"]), scoreboard, save_path)
        game.current = data["current_room"]
        for room in game.rooms:
            room.from_dict(data["rooms"].get(room.room_id, {}))
        return game

    def run(self, ctx, allow_save=True):
        """Play from the current room. Returns 'won', 'lost' or 'saved'."""
        started = time.time()
        self.player.start_time = started
        while self.current < len(self.rooms):
            room = self.rooms[self.current]
            ahead = count_reachable(HOUSE_MAP, room.room_id) - 1
            ctx.say(f"\n>>> {room.title}  ({ahead} more room(s) after this one)")
            ctx.say(f"Health: {self.player.health} | Keys: {len(self.player.keys)}"
                    "   (type /scores or /who at any prompt)")
            if allow_save:
                choice = ctx.ask("[Enter] go in, [s] save and quit: ").lower().strip()
                if choice == "s":
                    self.save()
                    ctx.say(f"Game saved to {self.save_path}.")
                    return "saved"
            else:
                ctx.ask("[Enter] go in: ")
            ctx.hub.set_location(ctx.name, room.title)
            ctx.event("room", f"{ctx.name} entered {room.title}")
            if not room.play(ctx, self.player):
                ctx.say("\nGAME OVER!")
                ctx.event("room", f"{ctx.name} did not escape")
                ctx.hub.set_location(ctx.name, None)
                return "lost"
            self.current += 1
        ctx.hub.set_location(ctx.name, None)
        ctx.say(f"\nCONGRATULATIONS {ctx.name}! You escaped the Haunted House!")
        return "won"