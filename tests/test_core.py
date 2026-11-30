import threading
import unittest

from network.hub import Hub, rank_by_time
from core.Player import Player
from rooms.bedroom import BedroomRoom, Ghost, GhostTicker
from rooms.DarkHallway import MAZE, count_reachable, find_path, HOUSE_MAP
from rooms.kitchen import KitchenRoom
from rooms.Library import Riddle, edit_distance
from rooms.exit_door import ExitRoom
from core.Scoreboard import ScoreBST, ScoreBoard, merge_sort


class TestAlgorithms(unittest.TestCase):
    def test_edit_distance(self):
        self.assertEqual(edit_distance("echo", "echo"), 0)
        self.assertEqual(edit_distance("ecko", "echo"), 1)
        self.assertEqual(edit_distance("kitten", "sitting"), 3)
        self.assertEqual(edit_distance("", "abc"), 3)

    def test_riddle_match(self):
        r = Riddle("q", "echo", [])
        self.assertEqual(r.match("ECHO "), "exact")
        self.assertEqual(r.match("ecko"), "close")
        self.assertIsNone(r.match("clock"))
        self.assertIsNone(Riddle("q", "ox", []).match("oz"))  # too short to forgive

    def test_find_path_reaches_goal(self):
        node = "entrance"
        path = find_path(MAZE, node)
        assert path is not None
        for direction in path:
            node = MAZE[node]["exits"][direction]
        self.assertIn("finds", MAZE[node])
        self.assertEqual(find_path(MAZE, "corridor"), ["forward"])
        self.assertIsNone(find_path(MAZE, "cobwebs"))

    def test_count_reachable(self):
        self.assertEqual(count_reachable(HOUSE_MAP, "dark_hallway"), 5)
        self.assertEqual(count_reachable(HOUSE_MAP, "exit_door"), 1)

    def test_knapsack(self):
        pick = KitchenRoom.choose_inventory_items
        self.assertEqual(pick(["flashlight", "coin", "silver_spoons"], 3), ["flashlight", "coin"])
        self.assertEqual(sorted(pick(["flashlight", "coin", "silver_spoons"], 5)),
                         ["coin", "flashlight", "silver_spoons"])
        self.assertEqual(pick(["flashlight"], 1), [])
        self.assertEqual(pick([], 4), [])

    def test_greedy_weakest(self):
        players = [Player("a", 3), Player("b", 1), Player("c", 2)]
        weakest = Ghost().pick_weakest_player(players)
        assert weakest is not None
        self.assertEqual(weakest.name, "b")
        self.assertIsNone(Ghost().pick_weakest_player([]))

    def test_merge_sort_and_binary_search(self):
        data = [{"s": x} for x in [5, 2, 9, 1, 5, 7]]
        self.assertEqual([d["s"] for d in merge_sort(data, lambda d: d["s"])],
                         [1, 2, 5, 5, 7, 9])
        self.assertEqual(rank_by_time([10, 20, 30], 5), 1)
        self.assertEqual(rank_by_time([10, 20, 30], 25), 3)
        self.assertEqual(rank_by_time([], 5), 1)


class TestDataStructures(unittest.TestCase):
    def test_bst_order_and_rank(self):
        tree = ScoreBST()
        for s in [50, 30, 70, 30, 90]:
            tree.insert({"score": s})
        self.assertEqual([e["score"] for e in tree.in_order_desc()], [90, 70, 50, 30, 30])
        self.assertEqual(tree.count_greater(50), 2)
        self.assertEqual(tree.count_greater(100), 0)
        self.assertEqual(tree.count_greater(0), 5)

    def test_scoreboard_roundtrip(self):
        import os, tempfile
        path = os.path.join(tempfile.mkdtemp(), "s.json")
        board = ScoreBoard(path)
        self.assertEqual(board.add("A", 40, "easy", 30.0), 1)
        self.assertEqual(board.add("B", 60, "easy", 20.0), 1)
        self.assertEqual(board.add("C", 50, "easy", 25.0), 2)
        again = ScoreBoard(path)  # reloads from disk
        self.assertEqual([e["name"] for e in again.top()], ["B", "C", "A"])
        self.assertEqual([e["name"] for e in again.fastest()], ["B", "C", "A"])


class TestExitRoom(unittest.TestCase):
    def test_bst_search_by_score(self):
        tree = ScoreBST()
        for n, s in [("a", 50), ("b", 30), ("c", 50), ("d", 70)]:
            tree.insert({"name": n, "score": s})
        self.assertEqual(sorted(e["name"] for e in tree.search(50)), ["a", "c"])
        self.assertEqual(tree.search(99), [])

    def test_escape_records_score(self):
        import os, tempfile
        board = ScoreBoard(os.path.join(tempfile.mkdtemp(), "s.json"))
        hub = Hub(board)

        class Ctx:
            name = "Zed"
            def __init__(self): self.hub, self.said, self.answers = hub, [], ["2"]
            def say(self, t): self.said.append(t)
            def ask(self, p): return self.answers.pop(0)
            def event(self, k, t): pass

        player = Player("Zed", 4, keys=["hallway_key", "library_key", "kitchen_key", "bedroom_key"])
        room = ExitRoom({"required_keys": 3, "attempts": 3, "difficulty": "normal"})
        self.assertTrue(room.play(Ctx(), player))
        result = room.result
        assert result is not None
        self.assertEqual(result["score"], 4 * 100 + 3 * 50 + 4)
        self.assertEqual(len(board.search_by_score(554)), 1)


class FakeCtx:
    def __init__(self, hub, name, answers):
        self.hub, self.name, self.answers, self.said = hub, name, list(answers), []
    def say(self, text): self.said.append(text)
    def ask(self, prompt): return self.answers.pop(0)
    def event(self, kind, text): pass


class TestBedroom(unittest.TestCase):
    SETTINGS = {"difficulty": "normal", "ghost_damage": 1}

    def test_win_with_mirror_and_key(self):
        hub = Hub(ScoreBoard("/tmp/_unused_scores.json"))
        player = Player("Zed", 4)
        room = BedroomRoom(self.SETTINGS)
        self.assertTrue(room.play(FakeCtx(hub, "Zed", ["1", "2", "3", "3"]), player))
        self.assertIn("bedroom_key", player.keys)
        self.assertEqual(player.health, 4)
        self.assertEqual(hub.bedroom, {})   # left the room

    def test_queued_attack_hits_the_player(self):
        hub = Hub(ScoreBoard("/tmp/_unused_scores.json"))
        hub.ghost.attacks.append(("Zed", "Chill Touch"))
        player = Player("Zed", 4)
        room = BedroomRoom(self.SETTINGS)
        self.assertTrue(room.play(FakeCtx(hub, "Zed", ["1", "2", "3", "3"]), player))
        self.assertEqual(player.health, 3)

    def test_dies_without_mirror(self):
        hub = Hub(ScoreBoard("/tmp/_unused_scores.json"))
        player = Player("Zed", 2)
        room = BedroomRoom(self.SETTINGS)
        self.assertFalse(room.play(FakeCtx(hub, "Zed", ["3", "3"]), player))

    def test_recursive_search(self):
        room = BedroomRoom(self.SETTINGS)
        self.assertTrue(room.search_spot(room.hiding_spots["wardrobe"], "mirror"))
        self.assertFalse(room.search_spot(room.hiding_spots["desk"], "mirror"))


class TestConcurrency(unittest.TestCase):
    def test_coin_lock_never_oversells(self):
        hub = Hub(ScoreBoard("/tmp/_unused_scores.json"), coin_supply=10)
        wins = []

        def grab():
            for _ in range(50):
                if hub.take_coin():
                    wins.append(1)

        threads = [threading.Thread(target=grab) for _ in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(len(wins), 10)
        self.assertEqual(hub.coins, 0)

    def test_first_solver_unique(self):
        hub = Hub(ScoreBoard("/tmp/_unused_scores.json"))
        results = []
        threads = [threading.Thread(target=lambda n=n: results.append(hub.claim_first("q", n)))
                   for n in "abcdef"]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count(True), 1)

    def test_ghost_queue(self):
        hub = Hub(ScoreBoard("/tmp/_unused_scores.json"))
        hub.enter_bedroom("sam", Player("sam", 4))
        hub.enter_bedroom("kim", Player("kim", 2))
        ghost = GhostTicker(hub)
        ghost.tick()
        self.assertIsNotNone(ghost.take_attack("kim"))   # weakest is targeted
        self.assertIsNone(ghost.take_attack("kim"))      # queue entry was consumed
        self.assertIsNone(ghost.take_attack("sam"))

    def test_attack_names_rotate(self):
        g = Ghost()
        first = [g.next_attack() for _ in range(3)]
        self.assertEqual(len(set(first)), 3)
        self.assertEqual(g.next_attack(), first[0])

    def test_unique_names(self):
        hub = Hub(ScoreBoard("/tmp/_unused_scores.json"))
        self.assertEqual(hub.register("Alex", object()), "Alex")
        self.assertEqual(hub.register("Alex", object()), "Alex2")


if __name__ == "__main__":
    unittest.main()