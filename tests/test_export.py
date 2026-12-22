"""Study API responses are fixtures. No network requests or account required."""
import tempfile
from pathlib import Path
import os
import sys
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
temp = tempfile.TemporaryDirectory()
os.environ['RELAY_HOME'] = temp.name
import relay as r
from online import Studies


class ExportTests(unittest.TestCase):
    def setUp(self):
        g = next(r.readpgn('[White "Test White"]\n[Black "Test Black"]\n[Site "Home"]\n[Event "Evening"]\n'
                           '[Annotator "Private"]\n[Date "2024.06.01"]\n[Result "1-0"]\n\n'
                           '1. d4 {Secret} d5 (1... c5) 2. c4 1-0'))
        self.i = r.save(g, 'Test')
        self.data = dict(id=self.i, rev=0)
        self.scores = r.api('share', self.data)
        self.api = Studies()
        with patch.object(r, 'studies', self.api):
            self.assertFalse(r.api('li-status', {})['user'])

    def test_calendar_dates(self):
        def change(value):
            return r.api('edit',dict(id=self.i,rev=r.get(self.i)['rev'],op='headers',headers={'Date':value}))
        self.assertIn('[Date "2024.02.29"]',change('2024-02-29')['pgn'])
        with self.assertRaisesRegex(ValueError,'YYYY-MM-DD'):
            change('2025-02-29')
        self.assertIn('[Date "2024.03.01"]',change('2024.03.01')['pgn'])
        self.assertIn('[Date "????.??.??"]',change('')['pgn'])
        self.assertIn('[Date "2024.??.??"]',change('2024-??-??')['pgn'])

    def test_old_dates_export_without_rewriting_original(self):
        row=r.get(self.i)
        body=row['pgn'].replace('2024.06.01','2024-06-01').replace('Secret','2024-06-01')
        with r.db:
            r.db.execute('update games set pgn=?,original=? where id=?',(body,body,self.i))
        game=r.details(self.i)
        self.assertEqual(game['original'],body)
        self.assertEqual(game['pgn'],r.api('export',{'ids':[self.i]}).rstrip())
        self.assertEqual(game['pgn'],body.replace('2024-06-01','2024.06.01',1))
        self.assertEqual(next(r.readpgn(body)).headers['Date'],'2024.06.01')
        self.assertEqual(r.get(self.i)['pgn'],body)

    def test_export_allowlist(self):
        for text in self.scores.values():
            for private in ('Secret', 'Home', 'Evening', '2024', 'Private', 'c5'):
                self.assertNotIn(private, text)
            self.assertIn('1. d4 d5 2. c4 1-0', text)
        self.assertNotIn('Test White', self.scores['anonymous'])
        self.assertIn('Test White', self.scores['named'])
        self.assertIn('Secret', r.get(self.i)['pgn'])

    def test_reject_stale_or_active(self):
        with patch.object(r.capture, 'active', True), patch.object(r.capture, 'gid', self.i):
            with self.assertRaises(ValueError):
                r.api('share', self.data)
        with self.assertRaises(ValueError):
            r.api('share', dict(id=self.i, rev=100))

    def test_approval_and_private_study(self):
        url = self.api.start('127.0.0.1:7272')
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query['scope'], ['study:read study:write'])
        self.assertEqual(query['redirect_uri'], ['http://127.0.0.1:7272/lichess/callback'])
        with patch.object(self.api, 'request') as call:
            with self.assertRaises(ValueError):
                self.api.finish('state=wrong&code=example')
            call.assert_not_called()
            call.side_effect = [{'access_token':'temporary'}, {'username':'tester'}, [], {'id':'NewStudy'}]
            self.api.finish('state='+query['state'][0]+'&code=example')
            self.assertEqual(self.api.create('Local games'), 'NewStudy')
            self.assertEqual(call.call_args.args[1]['visibility'], 'private')
            self.assertNotIn('temporary', repr(self.api.status()))
            with self.assertRaises(ValueError):
                self.api.finish('state='+query['state'][0]+'&code=example')
        self.api.disconnect()
        self.assertIsNone(self.api.token)

    def test_once_per_study_and_verified_reply(self):
        self.api.username='tester'
        self.api.studies={'1234abcd':'Test'}
        data=dict(self.data, user='tester', study='1234abcd', names=False, preview=self.scores['anonymous'])
        with patch.object(r, 'studies', self.api), patch.object(self.api,'request') as call:
            call.side_effect=[{'chapters':[]},{'chapters':[{'id':'ABCDEFGH'}]}]
            with self.assertRaises(ValueError):
                r.api('li-upload', dict(data, names=True))
            with self.assertRaises(ValueError):
                r.api('li-upload', data)
            sent=r.api('li-upload',data)
            self.assertFalse(sent['existing'])
            self.assertEqual(sent['url'], 'https://lichess.org/study/1234abcd/ABCDEFGH')
            self.assertTrue(r.api('li-upload',data)['existing'])
            self.assertEqual(call.call_count,2)
            self.assertEqual(call.call_args.args[1]['pgn'], self.scores['anonymous'])

    def test_watch_ignores_other_ports_and_waits_for_reattach(self):
        watch = r.AutoRecord()
        device = dict(path='/dev/example', hardware='board', label='Example')
        watch.device=device
        watch.blocked=True
        with patch.object(r,'ports',side_effect=[[device],[],[dict(device,hardware='other')],[device]]),patch.object(r.capture,'start') as start:
            watch.tick()
            watch.tick()
            watch.tick()
            start.assert_not_called()
            watch.tick()
            start.assert_called_once_with(dict(port=device['path'], automatic=True, labels={}))
