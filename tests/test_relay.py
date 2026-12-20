"""Offline tests. Never open the player's real library or serial port."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
home = tempfile.TemporaryDirectory()
os.environ['RELAY_HOME'] = home.name
import relay as r


class RelayTests(unittest.TestCase):
    def test_split_frame(self):
        buf = bytearray([0, 0x86, 0, 67, 0])
        self.assertEqual(list(r.frames(buf)), [])
        buf.extend(bytes(63))
        self.assertEqual(len(next(r.frames(buf))), 67)
        self.assertFalse(buf)

    def test_memory_import_twice(self):
        dump = bytes([111, 64, 52, 65, 36, 64, 12, 71, 28, 107])
        report = r.importing("history.bin", dump)
        game = r.details(report["added"][0])
        self.assertEqual([s["san"] for s in game["states"]], ["", "e4", "e5"])
        self.assertEqual(r.importing("again.bin", dump)["duplicates"], 1)
        with self.assertRaises(ValueError):
            r.importing("truncated.bin", dump[:-1])

    def test_reversed_board_takeback_mate_reset(self):
        f = r.Follower()
        b = r.chess.Board()
        def send():
            return list(f.ingest(r.position(b)[::-1]))
        send()
        for san in ["f3", "e5", "g3"]:
            b.push_san(san)
            send()
        b.pop()
        send()
        self.assertEqual(f.notice, "Takeback")
        for san in ["g4", "Qh4#"]:
            b.push_san(san)
            send()
        self.assertEqual(f.game().headers["Result"], "0-1")
        b.reset()
        self.assertEqual(send()[0][1], "close")
        self.assertFalse(f.board.move_stack)

    def test_study_undo_and_original(self):
        i = r.api("new", {})
        def change(op, **params):
            return r.api("edit", dict(id=i, rev=r.get(i)["rev"], op=op, **params))
        original = r.get(i)["pgn"]
        change("play", moves=["d4", "d5"])
        study = change("study", at=1, moves=["Nf6"])
        self.assertEqual(r.details(study)["states"][-1]["san"], "Nf6")
        self.assertEqual(r.details(i)["states"][-1]["san"], "d5")
        change("undo")
        self.assertEqual(r.get(i)["pgn"], original)

    def test_gap_is_marked(self):
        b = r.chess.Board()
        f = r.Follower()
        list(f.ingest(r.position(b)))
        b.push_san("e4")
        list(f.ingest(r.position(b)))
        b.push_san("c5")
        b.push_san("Nf3")
        list(f.ingest(r.position(b)))
        self.assertTrue(r.short(f.game(), "Test")["review"])
        self.assertEqual(f.board, b)

    def test_chess960(self):
        b = r.chess.Board.from_chess960_pos(77)
        f = r.Follower()
        list(f.ingest(r.position(b)))
        self.assertEqual(f.board.chess960_pos(), 77)


def tearDownModule():
    r.db.close()
    home.cleanup()
