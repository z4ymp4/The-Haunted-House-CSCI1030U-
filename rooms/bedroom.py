
"""Room 4: The Ghost Bedroom (Kapishnan).
Data structure: a QUEUE of pending ghost attacks.
Algorithm: GREEDY - the ghost always picks the weakest player.
Concurrency: an ASYNC attack loop (asyncio task) keeps haunting while players think."""
import asyncio
import threading
from collections import deque

from rooms.base import Room


class Ghost:
    def __init__(self):
        self.stance = "watching"
        self.health = 3
        self.attacks = ["Chill Touch", "Shadow Swipe", "Poltergeist Slam"]

    def next_attack(self):
        """Rotate through the attack names."""
        attack = self.attacks.pop(0)
        self.attacks.append(attack)
        return attack

    def pick_weakest_player(self, players):
        """Greedy choice: one scan for the lowest health. O(p). None if nobody is here."""
        if not players:
            return None
        weakest = players[0]
        for player in players:
            if player.health < weakest.health:
                weakest = player
        return weakest

    def to_dict(self):
        return {"stance": self.stance, "health": self.health, "attacks": self.attacks}

    def from_dict(self, data):
        self.stance = data.get("stance", self.stance)
        self.health = data.get("health", self.health)
        self.attacks = data.get("attacks", self.attacks)


class GhostTicker(threading.Thread):
    """Owned by the Hub. Runs an async loop in its own thread that queues attacks.
    Players apply their own queued attack on their own thread (no cross-thread damage)."""

    def __init__(self, hub, interval=8.0):
        super().__init__(daemon=True)
        self.hub = hub
        self.interval = interval
        self.ghost = Ghost()          # supplies attack names and the greedy pick
        self.attacks = deque()        # queue of (player name, attack name)
        self.lock = threading.Lock()
        self._halt = threading.Event()

    def run(self):
        asyncio.run(self.attack_loop())

    async def attack_loop(self):
        while not self._halt.is_set():
            await asyncio.sleep(self.interval)
            self.tick()

    def stop(self):
        self._halt.set()

    def tick(self):
        with self.hub.lock:
            players = list(self.hub.bedroom.values())
        target = self.ghost.pick_weakest_player(players)
        if target is None:
            return
        with self.lock:
            if any(name == target.name for name, _ in self.attacks):
                return                                    # one pending attack each
            self.attacks.append((target.name, self.ghost.next_attack()))  # enqueue
        self.hub.broadcast("ghost", f"The ghost is hunting {target.name}!")

    def take_attack(self, name):
        """Dequeue the pending attack on `name`. Returns the attack name or None."""
        with self.lock:
            mine = [attack for who, attack in self.attacks if who == name]
            if not mine:
                return None
            self.attacks = deque((who, a) for who, a in self.attacks if who != name)
            return mine[0]


class BedroomRoom(Room):
    room_id = "bedroom"
    title = "The Ghost Bedroom"
    reward_keys = ["bedroom_key"]

    def __init__(self, settings):
        super().__init__(settings)
        self.ghost = Ghost()
        self.has_mirror = False
        self.found_key = False
        self.hiding_spots = {
            "wardrobe": {"winter_coat": {"inner_pocket": "mirror"}},
            "desk": {"top_drawer": {"false_bottom": "bedroom_key"}},
        }

    def search_spot(self, spot, target):
        """Recursively look through nested hiding spots for `target`."""
        if isinstance(spot, str):
            return spot == target
        for item in spot.values():
            if self.search_spot(item, target):
                return True
        return False

    def apply_attack(self, ctx, player):
        """Take any attack the ghost queued for this player while they were thinking."""
        attack = ctx.hub.ghost.take_attack(ctx.name)
        if attack:
            player.take_damage(self.settings["ghost_damage"])
            ctx.say(f"[GHOST] {attack} hits you! HP left: {player.health}")
            ctx.event("ghost", f"{attack} hit {ctx.name} (weakest player)!")

    def play(self, ctx, player):
        ctx.say(f"\n--- Ghost Bedroom (Difficulty: {self.settings['difficulty']}) ---")
        ctx.say("A cold mist fills the air, and a glowing specter blocks the exit!")
        ctx.hub.enter_bedroom(ctx.name, player)
        try:
            while (self.ghost.health > 0 or not self.found_key) and player.is_alive():
                self.apply_attack(ctx, player)
                if not player.is_alive():
                    break
                ctx.say(f"\nYour HP: {player.health} | Ghost HP: {self.ghost.health}")
                ctx.say("[1] Search wardrobe  [2] Search desk  [3] Attack ghost with mirror\n"
                        "[4] Shine flashlight  [5] Throw a coin")
                choice = ctx.ask("Choose 1-5: ").strip()
                if choice == "1":
                    if self.has_mirror:
                        ctx.say("You already have the Silver Mirror.")
                    elif self.search_spot(self.hiding_spots["wardrobe"], "mirror"):
                        self.has_mirror = True
                        ctx.say("You found a Silver Mirror deep inside the wardrobe!")
                elif choice == "2":
                    if not self.found_key and self.search_spot(self.hiding_spots["desk"], "bedroom_key"):
                        self.found_key = True
                        player.add_key("bedroom_key")
                        ctx.say("You found the bedroom_key inside the desk!")
                    else:
                        ctx.say("The desk is empty.")
                elif choice == "3":
                    if self.ghost.health <= 0:
                        ctx.say("The ghost is already gone.")
                    elif self.has_mirror:
                        self.ghost.health -= 2
                        ctx.say("You shine the Silver Mirror! Ghost loses 2 HP!")
                    else:
                        ctx.say("You have no mirror! The ghost hits you!")
                        player.take_damage(self.settings["ghost_damage"])
                elif choice == "4":
                    if player.has_item("flashlight") and self.ghost.health > 0:
                        self.ghost.health -= 1
                        ctx.say("FLASH! The ghost recoils. Ghost loses 1 HP!")
                    else:
                        ctx.say("Nothing happens.")
                elif choice == "5":
                    if player.has_item("coin"):
                        player.remove_item("coin")
                        ctx.hub.ghost.take_attack(ctx.name)   # distraction cancels a pending attack
                        ctx.say("CLINK! The ghost chases the coin. Its next attack on you is lost.")
                    else:
                        ctx.say("You have no coin.")
                else:
                    ctx.say("Invalid choice. Enter 1 to 5.")
        finally:
            ctx.hub.leave_bedroom(ctx.name)
        if not player.is_alive():
            ctx.say("You ran out of health!")
            return False
        ctx.say("The ghost fades away. You grab the bedroom key and escape!")
        ctx.event("ghost", f"{ctx.name} defeated the ghost!")
        return self.finish(player)

    def to_dict(self):
        return {"has_mirror": self.has_mirror, "found_key": self.found_key,
                "ghost": self.ghost.to_dict()}

    def from_dict(self, data):
        self.has_mirror = data.get("has_mirror", False)
        self.found_key = data.get("found_key", False)
        self.ghost.from_dict(data.get("ghost", {}))