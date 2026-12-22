"""Synthetic positions only. Do not touch a user's app library."""
from pathlib import Path
import sys
import unittest
import tempfile
import zipfile
from urllib.parse import unquote
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import sessions
import reader as r

def play(line):
    b=r.chess.Board()
    for n,san in enumerate(line.split()):
        b.push_san(san)
        yield r.position(b),f'2025-01-01T15:30:{n+10:02d}-08:00',None,None

def row(i,score):
    return dict(id=i,trash=0,pgn='[White "Private"]\n[Black "Private"]\n\n'+score)


class SessionTests(unittest.TestCase):
    def test_require_two_legal_opening_positions(self):
        before=[(r.START,None,None,None),*play('e4 e5 Nf3 Nc6 Bc4 Bc5 d3 d6')]
        after=list(play('d4 Nf6 c4 g6'))
        self.assertEqual(len(list(r.recover(before+after[:1]))),1)
        for start in (0,1):
            a,b=list(r.recover(before+after[start:]))
            self.assertEqual(a.end().san(),'d6')
            self.assertEqual(b.end().san(),'g6')
            self.assertIn('[Review]',b.variation(0).comment)
            self.assertEqual(b.headers['LastMoveAt'],after[-1][1])
            self.assertEqual('FirstMoveAt' in b.headers,not start)

    def test_normal_takeback_and_reversed_reset(self):
        pos=list(play('e4 e5 Nf3 Nc6 Bc4 Bc5 d3 d6'))
        data=[(r.START,None,None,None),*pos,pos[-2],pos[-1]]
        for s,t,c,k in play('f3 e5 g4 Qh4#'):
            data.append((s[::-1],t,c,k))
        games=list(r.recover(data))
        self.assertEqual([g.end().san() for g in games],['d6','Qh4#'])
        self.assertEqual(games[0].headers['LastMoveAt'],pos[-1][1])

    def test_anon_links_private_package(self):
        rows=[row(1,'1. f3 {secret} e5 2. g4 Qh4# 0-1'),row(2,'1. d4 Nf6 *')]
        links=sessions.analysis_links(rows)
        self.assertEqual(len(set(links)),2)
        self.assertIn('Qh4%23',links[0])
        for item,link in zip(rows,links):
            self.assertNotIn('Private',link)
            self.assertNotIn('secret',link)
            g=next(r.readpgn(unquote(link.split('?pgn=')[1])))
            self.assertEqual(r.fingerprint(g),r.fingerprint(next(r.readpgn(item['pgn']))))
        with tempfile.TemporaryDirectory() as temp:
            bundle=sessions.package(Path(temp),rows)
            with zipfile.ZipFile(bundle) as z:
                self.assertEqual(len(z.namelist()),2)
                self.assertIn(b'Private',z.read('Game-0001.pgn'))
        with patch.object(sys,'platform','darwin'),patch.object(Path,'is_file',return_value=True),patch('subprocess.Popen') as launch:
            sessions.open_tabs(rows)
            self.assertEqual(launch.call_args.args[0][1:],['--new-window',*links])
        self.assertEqual(len(set(sessions.analysis_links([rows[0],rows[0]]))),2)
