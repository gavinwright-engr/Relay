"""Exercise recovery in an isolated library with a simulated serial board."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'mac'))
import update


class UpdateTests(unittest.TestCase):
    def test_port_selection(self):
        known = dict(path='/dev/cu.usbserial-123', dgt=True, label='DGT')
        other = dict(path='/dev/cu.usbmodem-456', dgt=False, label='Other')
        with patch.object(subprocess, 'run') as command:
            command.return_value.stdout = ''
            self.assertIsNone(update.choose_port([], None))
            self.assertEqual(update.choose_port([known],None), known['path'])
            command.assert_not_called()
            self.assertIsNone(update.choose_port([other],None))
            command.assert_called_once()

    @unittest.skipUnless(sys.platform == 'darwin', 'Requires AppleScript')
    def test_mac_quit_script_with_no_matching_app(self):
        subprocess.run(['/usr/bin/osascript', '-e', update.QUIT, 'invalid.test.relay.empty',
                        '/nonexistent/Relay.app'], check=True, timeout=20)

    def test_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run([sys.executable, '-I', '-B', __file__, '--fixture'],
                           env=dict(os.environ, RELAY_HOME=temp), check=True, timeout=25)


def fixture():
    import pty
    import tty
    import threading
    sys.path.insert(0, str(ROOT))
    import relay
    home = relay.HOME.resolve()
    assert home == Path(os.environ['RELAY_HOME']).resolve()
    master, slave = pty.openpty()
    tty.setraw(slave)
    port = os.ttyname(slave)
    relay.ports = lambda: [dict(path=port, dgt=True, label='DGT test')]
    history = [111,64,52,65,36,64,12,71,28,107]
    requests = []

    def board():
        while True:
            for command in os.read(master, 64):
                requests.append(command)
                if command == 0x42:
                    os.write(master, bytes([0x86,0,67]+[relay.PIECES.index(p) for p in relay.START]))
                if command == 0x49:
                    os.write(master, bytes([0x8f,0,len(history)+3]+history))

    threading.Thread(target=board, daemon=True).start()
    relay.save(next(relay.readpgn('1. c4 e5 *')), 'Test')
    for added in [1,0]:
        directory = update.backup(home)
        with closing(sqlite3.connect(directory/'Before update.sqlite3')) as db:
            assert db.execute('SELECT count(*) FROM games').fetchone()[0] == 2-added
        report = update.recover(relay, port, directory)
        assert f'{added} new, {1-added} already saved' in report, report
        assert '1. e4 e5' in (directory/'Board games.pgn').read_text()
        assert len(relay.listing()) == 2
    history.pop()
    directory = update.backup(home)
    try:
        update.recover(relay, port, directory)
    except ValueError as error:
        assert 'Incomplete' in str(error)
    else:
        raise AssertionError('Accepted an incomplete board reply')
    assert not (directory/'Board games.pgn').exists()
    assert set(requests) <= {0x41,0x42,0x45,0x49,0x4c,0x4d}
    assert len(relay.listing()) == 2


if __name__ == '__main__':
    if sys.argv[1:] == ['--fixture']:
        fixture()
    else:
        unittest.main()
