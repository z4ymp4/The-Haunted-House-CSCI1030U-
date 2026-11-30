"""Shared server state (Member 6). All mutable shared data is behind a lock."""
import queue
import threading

from network.protocol import ConnectionClosed
from rooms.bedroom import GhostTicker


def rank_by_time(sorted_times, seconds):
    """Binary search (divide and conquer): 1-based rank of `seconds` among
    an ascending list of earlier escape times."""
    lo, hi = 0, len(sorted_times)
    while lo < hi:
        mid = (lo + hi) // 2
        if sorted_times[mid] < seconds:
            lo = mid + 1
        else:
            hi = mid
    return lo + 1


class Hub:
    def __init__(self, scoreboard, coin_supply=3, ghost_interval=8.0):
        self.scoreboard = scoreboard
        self.lock = threading.Lock()
        self.clients = {}         # name -> SocketIO
        self.locations = {}       # name -> room title
        self.bedroom = {}         # name -> Player currently in the ghost room
        self.coins = coin_supply  # house-wide supply of coins
        self.first_solvers = {}   # riddle question -> name
        self.outbox = queue.Queue()   # broadcasts waiting to be sent
        self.ghost = GhostTicker(self, ghost_interval)
        self._halt = threading.Event()
        self._sender = threading.Thread(target=self._send_loop, daemon=True)

    # --- lifecycle -------------------------------------------------------
    def start(self):
        self._sender.start()
        self.ghost.start()

    def stop(self):
        self._halt.set()
        self.ghost.stop()

    # --- clients ---------------------------------------------------------
    def register(self, name, io):
        """Add a client; make the name unique. Returns the final name."""
        with self.lock:
            base, n = name, 2
            while name in self.clients:
                name = f"{base}{n}"
                n += 1
            self.clients[name] = io
            return name

    def unregister(self, name):
        with self.lock:
            self.clients.pop(name, None)
            self.locations.pop(name, None)
            self.bedroom.pop(name, None)

    def broadcast(self, kind, text, exclude=None):
        self.outbox.put((kind, text, exclude))

    def _send_loop(self):
        """Background thread: drains the outbox queue to every client."""
        while not self._halt.is_set():
            try:
                kind, text, exclude = self.outbox.get(timeout=0.2)
            except queue.Empty:
                continue
            with self.lock:
                targets = [io for n, io in self.clients.items() if n != exclude]
            for io in targets:
                try:
                    io.send({"type": "event", "kind": kind, "text": text})
                except ConnectionClosed:
                    pass

    # --- shared world ----------------------------------------------------
    def set_location(self, name, room):
        with self.lock:
            if room is None:
                self.locations.pop(name, None)
            else:
                self.locations[name] = room

    def others_in(self, room, me):
        with self.lock:
            return [n for n, r in self.locations.items() if r == room and n != me]

    def who_text(self):
        with self.lock:
            if not self.clients and not self.locations:
                return "Nobody else is here."
            lines = [f"  {n}: {self.locations.get(n, 'lobby')}" for n in self.clients]
        return "Players online:\n" + "\n".join(lines)

    def take_coin(self):
        """Atomically take one coin from the shared supply."""
        with self.lock:
            if self.coins > 0:
                self.coins -= 1
                return True
            return False

    def claim_first(self, question, name):
        """True only for the first player to solve this riddle."""
        with self.lock:
            if question in self.first_solvers:
                return False
            self.first_solvers[question] = name
            return True

    def enter_bedroom(self, name, player):
        with self.lock:
            self.bedroom[name] = player

    def leave_bedroom(self, name):
        with self.lock:
            self.bedroom.pop(name, None)