"""The desktop recorder must follow its app's lifetime without launching a browser."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


class DesktopTests(unittest.TestCase):
    def test_close_and_relaunch(self):
        with tempfile.TemporaryDirectory() as home:
            for ready in (False, True):
                proc = subprocess.Popen([sys.executable, '-I', '-B', str(ROOT/'relay.py'), '--desktop'],
                                        env=dict(os.environ, RELAY_HOME=home),
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                try:
                    url = proc.stdout.readline().decode().strip()
                    self.assertRegex(url, r'^http://127\.0\.0\.1:\d+$')
                    with urllib.request.urlopen(url, timeout=5) as response:
                        self.assertIn(b'name="relay"', response.read())
                    if ready:
                        proc.stdin.write(b'R')
                        proc.stdin.flush()
                    proc.stdin.close()
                    self.assertEqual(proc.wait(timeout=8), 0)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait()
                    proc.stdout.close()
                    proc.stdin.close()
            self.assertTrue((Path(home) / 'library.sqlite3').is_file())
