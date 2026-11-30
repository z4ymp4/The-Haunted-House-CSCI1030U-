"""Room 5: The Exit Door (Member 5 / Zayan).
Data structure: the shared BST leaderboard (core/Scoreboard.py) - insert on escape, search by score.
Algorithm: merge sort ranks the fastest escapes (shown by the Hall of Survivors).
Concurrency: the leaderboard lives on the Hub and is updated under its lock."""
import time

from network.hub import rank_by_time
from rooms.base import Room

ALL_KEYS = ["hallway_key", "library_key", "kitchen_key", "bedroom_key"]


class ExitRoom(Room):
    room_id = "exit_door"
    title = "The Exit Room"

    def __init__(self, settings):
        super().__init__(settings)
        self.required_keys = settings["required_keys"]
        self.attempts_left = settings["attempts"]
        self.result = None  # filled in when the player escapes

    def calculate_score(self, player) -> int:
        """Final score from keys held, attempts left, health and any bonus points."""
        keys_found = len(set(player.keys))
        return (keys_found * 100) + (self.attempts_left * 50) \
            + max(0, player.health) + player.bonus

    def escape(self, ctx, player, start_time):
        """Record the escape on the shared leaderboard and tell everyone."""
        board = ctx.hub.scoreboard
        seconds = round(time.time() - start_time, 2)
        score = self.calculate_score(player)
        earlier = [e["seconds"] for e in board.fastest(10 ** 6)]  # sorted by merge sort
        speed_rank = rank_by_time(earlier, seconds)
        rank = board.add(player.name, score, self.settings["difficulty"], seconds)
        self.result = {"score": score, "seconds": seconds, "rank": rank}
        ctx.say(f"Click! The door swings open! You escaped, {player.name}!")
        ctx.say(f"Final Score: {score} pts | Escape Time: {seconds}s")
        ctx.say(f"Score rank: #{rank} | Speed rank: #{speed_rank}\n")
        ctx.say(board.text())
        ctx.event("score", f"{ctx.name} ESCAPED with {score} points (rank #{rank})!")

    def play(self, ctx, player):
        start_time = player.start_time or time.time()
        board = ctx.hub.scoreboard
        ctx.say("You reach the heavy iron front door of the haunted house.")
        while self.attempts_left > 0:
            ctx.say(
                "\n1. Inspect the door\n"
                "2. Try the door\n"
                "3. Look around for clues\n"
                "4. Check Hall of Survivors (Leaderboard & Score Search)"
            )
            choice = ctx.ask("Enter option (1-4): ").strip()
            if choice == "1":
                ctx.say(f"The door has {self.required_keys} heavy keyholes. It looks solid.")
            elif choice == "2":
                have = len(set(player.keys))
                ctx.say(f"You have {have} of {self.required_keys} keys needed.")
                if have >= self.required_keys:
                    self.escape(ctx, player, start_time)
                    return self.finish(player)
                self.attempts_left -= 1
                ctx.say(f"The lock won't budge! Attempts left: {self.attempts_left}")
            elif choice == "3":
                missing = [k for k in ALL_KEYS if k not in player.keys]
                if missing:
                    ctx.say("Faint engravings suggest keys you lack: " + ", ".join(missing))
                else:
                    ctx.say("You have every key. Try the door!")
            elif choice == "4":
                ctx.say("\n" + board.text())
                query = ctx.ask("Enter a score to search the BST (or press Enter to skip): ").strip()
                if query.isdigit():
                    matches = board.search_by_score(int(query))   # BST search, O(h)
                    if matches:
                        names = ", ".join(f"{m['name']} ({m['seconds']}s)" for m in matches)
                        ctx.say(f"Survivors with {query} pts: {names}")
                    else:
                        ctx.say(f"No survivors recorded with exactly {query} pts.")
            else:
                ctx.say("Invalid option. Please enter 1, 2, 3, or 4.")
        ctx.say("\nA dark shadow envelops you before you can work out the lock...")
        return False

    def to_dict(self):
        return {"attempts_left": self.attempts_left}

    def from_dict(self, data):
        self.attempts_left = data.get("attempts_left", self.attempts_left)