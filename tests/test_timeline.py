"""Exercise editing with synthetic scores in a separate process and temporary home."""
from pathlib import Path
import os
import sys
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import timeline as t
from reader import chess, readpgn, position


def score(pgn):
    return next(readpgn(pgn))


class TimelineTests(unittest.TestCase):
    def test_bad_edit_preserves_tail(self):
        g=score('1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 *')
        part=t.section(g)
        part['moves'][0]='d2d4'
        _,view=t.replay(part,g)
        self.assertEqual(view['problem'],5)
        self.assertEqual(len(part['moves']),6)
        part['moves'][4]='c1f4'
        edited,view=t.replay(part,g)
        self.assertIsNone(view['problem'])
        self.assertEqual(edited.end().san(),'a6')
        self.assertEqual(g.variation(0).san(),'e4')

    def test_middle_split_preserves_turn_and_position(self):
        g=score('1. d4 Nf6 2. c4 g6 *')
        part=t.section(g)
        _,view=t.replay(part,g)
        right=dict(fen=view['line'][1]['fen'],moves=part['moves'][1:])
        game,view=t.replay(right)
        self.assertEqual(view['line'][1]['label'],'1… Nf6')
        self.assertEqual(score(str(game)).end().board().fen(),g.end().board().fen())

    def test_midgame_upgrade_and_checkmate(self):
        g=score('1. f3 e5 2. g4 Qh4# 0-1')
        p=t.section(g)
        self.assertEqual(t.replay(p,g)[1]['line'][-1]['legal'],[])
        p['moves'].pop()
        self.assertEqual(t.replay(p,g)[0].headers['Result'],'*')
        p=dict(fen='8/2P5/8/8/8/8/7K/k7 w - - 0 1',moves=['c7c8n'])
        self.assertEqual(t.replay(p)[0].end().board().piece_at(chess.C8).symbol(),'N')

    def test_frame_range(self):
        a=score('1. d4 d5 2. c4 *')
        b=score('1. e4 e5 *')
        frames=[(position(n.board()),None,None,None) for g in (a,b) for n in [g,*g.mainline()]]
        self.assertEqual(len(t.clip(frames,0,6)),2)
        self.assertEqual(t.clip(frames,4,6)[0]['moves'],['e2e4','e7e5'])
        self.assertRaises(ValueError,t.clip,frames,1,3)
        self.assertRaises(ValueError,t.clip,frames,-1,3)
        middle=t.clip(frames,1,3,a.variation(0).board().fen())
        self.assertEqual(middle[0]['moves'],['d7d5','c2c4'])

    def test_memory_and_safe_file_access(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'board.bin').write_bytes(bytes([111,64,52,65,36,64,12,71,28,107]))
            rows=t.samples(root,'board.bin')
            self.assertEqual(t.clip(rows,0,len(rows)-1)[0]['moves'],['e2e4','e7e5'])
            self.assertRaises(ValueError,t.samples,root,'../board.bin')
            (root/'alias.bin').symlink_to(root/'board.bin')
            self.assertRaises(ValueError,t.samples,root,'alias.bin')

    def test_private_database(self):
        with tempfile.TemporaryDirectory() as home:
            subprocess.run([sys.executable,'-IB',__file__,'fixture'],check=True,
                           env=dict(os.environ,RELAY_HOME=home),timeout=20)


if __name__=='__main__':
    import relay as r
    i=r.save(score('1. e4 e5 2. Nf3 *'),'Test')
    j=r.save(score('1. f3 e5 2. g4 Qh4# 0-1'),'Test')
    before=r.get(i)['pgn']
    draft=r.api('timeline-load',dict(ids=[i,j]))
    draft[0]['moves'][0]='d2d4'
    draft[1]['moves'].append('e2e3')
    try:
        r.api('timeline-save',dict(parts=draft))
        raise AssertionError('illegal continuation saved')
    except ValueError:pass
    assert len(r.listing())==2
    draft[1]['moves'].pop()
    ids=r.api('timeline-save',dict(parts=draft))['ids']
    assert ids[1]==j and ids[0]!=i
    assert r.get(i)['pgn']==before
    assert r.api('timeline-save',dict(parts=draft))['ids']==ids
    assert len(r.listing())==3
    assert len(list(r.HOME.rglob('Relay-games.zip')))==2
    assert r.api('settings',{})['lastSession']==ids
    r.save(score('1. c4 *'),'Test',i,manual=True)
    try:
        r.api('timeline-save',dict(parts=draft))
        raise AssertionError('stale source accepted')
    except ValueError:pass
    r.db.close()
