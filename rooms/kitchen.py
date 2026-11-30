
"""Room 3: The Locked Kitchen. Jivaan
Data structure: an explicit STACK walks down the nested containers.
Algorithm: DYNAMIC PROGRAMMING (0/1 knapsack) chooses what fits in the pack.
Concurrency: the coin supply is shared by all players and taken under the Hub's lock."""
from rooms.base import Room
 
LOCATIONS = ["table", "fridge", "closet", "drawer"]
 
# item -> (weight, value). Pack capacity is --inventory-size (weight units).
ITEM_STATS = {"flashlight": (2, 6), "coin": (1, 5), "silver_spoons": (1, 3)}
 
 
class Item:
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
 
    def to_dict(self) -> dict:
        return {"name": self.name, "description": self.description}
 
    @classmethod
    def from_dict(cls, data: dict):
        return cls(data.get("name", "kitchen_key"),
                   data.get("description", "A small brass key."))
 
 
class KitchenRoom(Room):
    room_id = "kitchen"
    title = "The Locked Kitchen"
    reward_keys = ["kitchen_key"]
    reward_items = ["coin"]
 
    def __init__(self, settings):
        super().__init__(settings)
        self.found_key = False
        self.found_spoons = False
        self.key_item = Item("kitchen_key", "A small brass key.")
        self.searched_locations = []   # for save/load
        self.discovered = []           # containers the player has revealed
        # 3 levels deep: table -> wooden_box -> velvet_pouch -> key
        self.nested_box = {
            "name": "wooden_box", "searched": False,
            "contents": {"name": "velvet_pouch", "searched": False, "has_key": True},
        }
 
    @staticmethod
    def choose_inventory_items(items: list, capacity: int) -> list:
        """0/1 knapsack DP: the most valuable items that fit. O(n*W) time and space."""
        capacity = max(0, capacity)
        stats = [ITEM_STATS.get(item, (1, 1)) for item in items]
        n = len(items)
        best = [[0] * (capacity + 1) for _ in range(n + 1)]
        keep = [[False] * (capacity + 1) for _ in range(n + 1)]
        for i in range(1, n + 1):
            weight, value = stats[i - 1]
            for avail in range(capacity + 1):
                best[i][avail] = best[i - 1][avail]
                if weight <= avail:
                    candidate = best[i - 1][avail - weight] + value
                    if candidate > best[i][avail]:
                        best[i][avail] = candidate
                        keep[i][avail] = True
        selected, avail = [], capacity
        for i in range(n, 0, -1):
            if keep[i][avail]:
                selected.append(items[i - 1])
                avail -= stats[i - 1][0]
        selected.reverse()
        return selected
 
    def search_nested_container(self, ctx, container: dict, target_name: str,
                                depth: int = 0) -> bool:
        """STACK-based search down the nested containers until target_name is opened."""
        stack = [(container, depth)]
        while stack:
            current, current_depth = stack.pop()
            if current["name"] == target_name:
                current["searched"] = True
                indent = "  " * current_depth
                ctx.say(f"{indent}--> You opened the {current['name']}!")
                if current.get("has_key"):
                    ctx.say(f"{indent}>> Found the Kitchen Key!")
                    self.found_key = True
                    return True
                if "contents" in current:
                    nested = current["contents"]
                    ctx.say(f"{indent}Inside the {current['name']}, you spot a {nested['name']}.")
                    if nested["name"] not in self.discovered:
                        self.discovered.append(nested["name"])
                return True
            nested = current.get("contents")
            if nested is not None and not nested.get("searched", False):
                stack.append((nested, current_depth + 1))
        return False
 
    def add_to_pack(self, ctx, player, item):
        """Knapsack decides what stays in the pack when a new item is picked up."""
        pool = list(dict.fromkeys(player.items))
        if item not in pool:
            pool.append(item)
        keep = self.choose_inventory_items(pool, self.settings["inventory_size"])
        dropped = [i for i in pool if i not in keep]
        player.items[:] = keep
        if item in keep:
            ctx.say(f"You pack the {item} using the best inventory fit.")
        else:
            ctx.say(f"The {item} does not fit in your pack.")
        if dropped and dropped != [item]:
            ctx.say("You leave behind: " + ", ".join(dropped) + ".")
 
    def play(self, ctx, player) -> bool:
        ctx.say("You enter the kitchen. Find the key to unlock the exit door.")
        while player.is_alive():
            options = [loc for loc in LOCATIONS + self.discovered
                       if loc not in self.searched_locations]
            if self.found_key:
                if not options:
                    break
                if ctx.ask("Leave the kitchen now? (y/n) ").lower().strip().startswith("y"):
                    break
            ctx.say(f"\nHealth: {player.health} | Keys: {player.keys} | Items: {player.items}")
            ctx.say(f"Please select location: {options}")
            choice = ctx.ask("Where would you like to search? ").strip().lower()
            if choice not in LOCATIONS + self.discovered:
                ctx.say("Choose from the options.")
                continue
            if choice in self.searched_locations:
                ctx.say("You have been there, time is running!")
                continue
            self.searched_locations.append(choice)
 
            if choice == "table":
                if "silver_spoons" in player.items:
                    player.items.remove("silver_spoons")
                    ctx.say("You distract the rat with the silver spoons and avoid a bite.")
                else:
                    ctx.say("A rat bit you! (-1 Health)")
                    player.take_damage(1)
                ctx.say("Under the table, you spot a hidden 'wooden_box'!")
                if "wooden_box" not in self.discovered:
                    self.discovered.append("wooden_box")
            elif choice == "fridge":
                ctx.say("Found fresh water! (+1 Health)")
                player.heal(1)
            elif choice == "closet":
                ctx.say("Spiders live in the webs...")
                if ctx.hub.take_coin():          # shared supply, taken under the hub lock
                    ctx.say("...and a shiny coin lies in the dust.")
                    self.add_to_pack(ctx, player, "coin")
                    ctx.event("item", f"{ctx.name} grabbed a coin ({ctx.hub.coins} left in the house)")
                else:
                    ctx.say("There was a coin here, but another player already took it.")
            elif choice == "drawer":
                ctx.say("Just empty silver spoons.")
                ctx.say("You can use the silver spoons to distract the rat at the table.")
                if not self.found_spoons:
                    self.found_spoons = True
                    self.add_to_pack(ctx, player, "silver_spoons")
            elif choice in ("wooden_box", "velvet_pouch"):
                self.search_nested_container(ctx, self.nested_box, choice)
 
            if self.found_key and "kitchen_key" not in player.keys:
                player.add_key(self.key_item.name)
                ctx.event("item", f"{ctx.name} found the kitchen key!")
 
        if not player.is_alive():
            ctx.say("\nYou lost in the kitchen.")
            return False
        return self.finish(player)
 
    def to_dict(self) -> dict:
        return {"found_key": self.found_key, "found_spoons": self.found_spoons,
                "key_item": self.key_item.to_dict(),
                "searched_locations": self.searched_locations,
                "discovered": self.discovered, "nested_box": self.nested_box}
 
    def from_dict(self, data: dict) -> None:
        self.found_key = data.get("found_key", False)
        self.found_spoons = data.get("found_spoons", False)
        if isinstance(data.get("key_item"), dict):
            self.key_item = Item.from_dict(data["key_item"])
        self.searched_locations = data.get("searched_locations", [])
        self.discovered = data.get("discovered", [])
        if "nested_box" in data:
            self.nested_box = data["nested_box"]