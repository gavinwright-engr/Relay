import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'mac'))
import live


class LiveTests(unittest.TestCase):
    def test_export_separates_and_preserves_games(self):
        with tempfile.TemporaryDirectory() as root:
            home = Path(root).resolve()
            db = sqlite3.connect(home/'library.sqlite3')
            db.execute('CREATE TABLE games(id INTEGER, pgn TEXT, summary TEXT, trash INTEGER)')
            scores = ['1. c4 e5 *','1. d4 d5 *','1. e4 *','*']
            for n, score in enumerate(scores):
                db.execute('INSERT INTO games VALUES (?,?,?,?)',
                           (n+1,score,json.dumps(dict(count=0 if n==3 else 2)),int(n==2)))
            db.commit()
            db.close()
            path, count = live.export_games(home)
            self.assertEqual(count,2)
            self.assertEqual([p.read_text().strip() for p in sorted(path.glob('*.pgn'))],scores[:2])
            second, _ = live.export_games(home)
            self.assertNotEqual(second,path)

    def test_live_reuses_active_recorder(self):
        def api(route):
            self.assertEqual(route,'status')
            return dict(active=True,board='.'*64,total=8,status='Recording')
        self.assertEqual(live.start_live(api)['total'],8)

    def test_does_not_interrupt_memory(self):
        with self.assertRaisesRegex(RuntimeError,'memory read'):
            live.start_live(lambda route: dict(active=True, memoryOnly=True))

    def test_start_selected_board_and_wait_for_reply(self):
        calls=[]
        def api(route, data=None):
            calls.append((route,data))
            if route=='ports':
                return [dict(path='/dev/cu.usbserial-test',dgt=True)]
            if route=='status':
                return dict(active=any(k=='record' for k,d in calls),board='.'*64,status='Recording')
            return {}
        self.assertTrue(live.start_live(api)['active'])
        self.assertEqual([d for k,d in calls if k=='record'],[
            dict(port='/dev/cu.usbserial-test',memoryOnly=False,labels={},remember=True)])
