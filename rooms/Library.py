"""Room 2: The Riddle Library (Member 2).
Data structure: a QUEUE (deque) of shuffled riddles.
Algorithm: DYNAMIC PROGRAMMING (edit distance) accepts near-miss answers."""
import json
import random
from collections import deque

from rooms.base import Room

DEFAULT_RIDDLES = [
    {"question": "I speak without a mouth and hear without ears. What am I?",
     "answer": "echo",
     "hints": ["You may hear me in caves.", "I repeat what you say.", "Starts with E."]},
]


def edit_distance(a, b):
    """Levenshtein distance by DP with two rolling rows. O(m*n) time, O(n) space."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


class Riddle:
    def __init__(self, question, answer, hints):
        self.question = question
        self.answer = answer.lower().strip()
        self.hints = hints

    def match(self, guess):
        """Returns 'exact', 'close' (one typo on a 4+ letter answer) or None."""
        guess = guess.lower().strip()
        if guess == self.answer:
            return "exact"
        if len(self.answer) >= 4 and edit_distance(guess, self.answer) <= 1:
            return "close"
        return None


def load_riddles(path):
    """Read riddles from a JSON file; fall back to a built-in riddle."""
    try:
        with open(path) as f:
            data = json.load(f)
        riddles = [Riddle(r["question"], r["answer"], r.get("hints", [])) for r in data]
        if riddles:
            return riddles
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return [Riddle(**r) for r in DEFAULT_RIDDLES]


def ask_riddle(ctx, riddle, attempts, level=0):
    """Recursive hint chain: each wrong answer reveals the next hint."""
    if attempts == 0:
        return False
    guess = ctx.ask(f"Your answer ({attempts} attempt(s) left): ")
    result = riddle.match(guess)
    if result == "close":
        ctx.say("(Close enough - the book accepts it!)")
    if result:
        return True
    ctx.say("Wrong!")
    if level < len(riddle.hints):
        ctx.say(f"Hint {level + 1}: {riddle.hints[level]}")
    return ask_riddle(ctx, riddle, attempts - 1, level + 1)


class LibraryRoom(Room):
    room_id = "library"
    title = "The Riddle Library"
    reward_keys = ["library_key"]

    def __init__(self, settings):
        super().__init__(settings)
        self.riddles_solved = 0

    def play(self, ctx, player):
        riddles = load_riddles(self.settings["riddles_file"])
        line_up = deque(random.sample(riddles, len(riddles)))  # queue of riddles
        needed = min(self.settings.get("riddles_needed", 2), len(line_up))
        ctx.say(f"Dusty shelves loom. Solve {needed} riddle(s) to earn the key.")
        while self.riddles_solved < needed:
            riddle = line_up.popleft()
            ctx.say(f'\nThe book whispers: "{riddle.question}"')
            if not ask_riddle(ctx, riddle, self.settings["attempts"]):
                ctx.say(f"The answer was '{riddle.answer}'. The shelves close in...")
                return False
            self.riddles_solved += 1
            if ctx.hub.claim_first(riddle.question, ctx.name):
                player.bonus += 5
                ctx.say("You solved it first! (+5 bonus points)")
                ctx.event("riddle", f"{ctx.name} was first to solve a library riddle!")
        ctx.say("The book snaps shut and a key drops out!")
        player.add_key("library_key")
        return self.finish(player)

    def to_dict(self):
        return {"riddles_solved": self.riddles_solved}

    def from_dict(self, data):
        self.riddles_solved = data.get("riddles_solved", 0)