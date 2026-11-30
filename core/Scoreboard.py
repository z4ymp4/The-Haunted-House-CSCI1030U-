"""High scores (Member 5).
Data structure: a BST (with subtree sizes) keyed by score.
Algorithm: MERGE SORT (divide and conquer) orders the fastest escapes.
Concurrency: every read/write of the board happens under a lock."""
import json
import os
import threading
from typing import Optional


class _Node:
    def __init__(self, entry):
        self.entry = entry
        self.left: Optional["_Node"] = None
        self.right: Optional["_Node"] = None
        self.size = 1  # nodes in this subtree


class ScoreBST:
    def __init__(self):
        self.root = None

    def insert(self, entry):
        """Iterative insert; equal scores go right. O(h)."""
        new = _Node(entry)
        if self.root is None:
            self.root = new
            return
        node = self.root
        while True:
            node.size += 1
            if entry["score"] < node.entry["score"]:
                if node.left is None:
                    node.left = new
                    return
                node = node.left
            else:
                if node.right is None:
                    node.right = new
                    return
                node = node.right

    def in_order_desc(self):
        """Reverse in-order walk with an explicit stack: highest score first."""
        out, stack, node = [], [], self.root
        while stack or node:
            while node:
                stack.append(node)
                node = node.right
            node = stack.pop()
            out.append(node.entry)
            node = node.left
        return out

    def search(self, score):
        """BST search: every entry with exactly this score. O(h + k) for k matches.
        Equal scores are always inserted to the right, so they form a chain."""
        found, node = [], self.root
        while node:
            s = node.entry["score"]
            if score < s:
                node = node.left
            elif score > s:
                node = node.right
            else:
                found.append(node.entry)
                node = node.right
        return found

    def count_greater(self, score):
        """How many stored scores are strictly greater? O(h) using subtree sizes."""
        count, node = 0, self.root
        while node:
            if node.entry["score"] > score:
                count += 1 + (node.right.size if node.right else 0)
                node = node.left
            else:
                node = node.right
        return count


def merge_sort(items, key):
    """Divide and conquer: split, sort each half, merge. O(n log n)."""
    if len(items) <= 1:
        return list(items)
    mid = len(items) // 2
    left, right = merge_sort(items[:mid], key), merge_sort(items[mid:], key)
    merged, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    return merged + left[i:] + right[j:]


class ScoreBoard:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.tree = ScoreBST()
        self.entries = []
        self.load()

    def load(self):
        try:
            with open(self.path) as f:
                data = json.load(f)
            entries = [e for e in data if isinstance(e, dict) and "score" in e] \
                if isinstance(data, list) else []
        except (OSError, ValueError):
            entries = []
        with self.lock:
            self.tree, self.entries = ScoreBST(), []
            for e in entries:
                self.tree.insert(e)
                self.entries.append(e)

    def _save(self):
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(self.path, "w") as f:
            json.dump(self.entries, f, indent=2)

    def add(self, name, score, difficulty, seconds=0.0):
        """Record a score. Returns the player's rank by score (1 = best)."""
        entry = {"name": name, "score": score, "difficulty": difficulty,
                 "seconds": seconds}
        with self.lock:
            self.tree.insert(entry)
            self.entries.append(entry)
            self._save()
            return self.tree.count_greater(score) + 1

    def search_by_score(self, score):
        with self.lock:
            return self.tree.search(score)

    def top(self, n=5):
        with self.lock:
            return self.tree.in_order_desc()[:n]

    def fastest(self, n=3):
        with self.lock:
            timed = [e for e in self.entries if e.get("seconds", 0) > 0]
        return merge_sort(timed, key=lambda e: e["seconds"])[:n]

    def text(self):
        lines = ["=== HIGH SCORES ==="]
        top = self.top()
        if not top:
            lines.append("No scores yet - escape the house to set one!")
        for i, e in enumerate(top, 1):
            lines.append(f"{i}. {e['name']:<12} {e['score']:>4}  ({e['difficulty']})")
        fast = self.fastest()
        if fast:
            lines.append("=== FASTEST ESCAPES ===")
            for i, e in enumerate(fast, 1):
                lines.append(f"{i}. {e['name']:<12} {e['seconds']:>6.1f}s")
        return "\n".join(lines)

    def display(self):
        print("\n" + self.text())

    @staticmethod
    def tally(rooms, points=10):
        """Recursively add `points` for every completed room."""
        if not rooms:
            return 0
        return points + ScoreBoard.tally(rooms[1:], points)