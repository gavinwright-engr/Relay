"""Export the local library, then start or reuse Relay's native live recorder."""
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install
from update import choose_port


def export_games(home):
    """Snapshot committed, non-trashed scores without changing the live database."""
    source = (home / 'library.sqlite3').as_uri() + '?mode=ro'
    with closing(sqlite3.connect(source, uri=True)) as db:
        rows = db.execute('SELECT id,pgn,summary FROM games WHERE trash=0 ORDER BY id').fetchall()
    games = [(i, body) for i, body, stats in rows if json.loads(stats)['count']]
    if not games:
        return None, 0
    parent = home / 'Individual games'
    parent.mkdir(mode=0o700, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=time.strftime('%Y-%m-%d %H%M%S '), dir=parent))
    for i, body in games:
        path = folder / f'Game-{i:04d}.pgn'
        data = (body.rstrip()+'\n').encode('utf8')
        with path.open('xb') as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        if path.read_bytes() != data:
            raise IOError(f'Failed to verify game {i}. Original is still in Relay.')
    return folder, len(games)


def recorder_port(app):
    # Relay 0.4.x starts one local service on a random port. Only look up the
    # listener of this user's exact installed Relay runtime.
    script = str(app/'Contents/Resources/runtime/relay.py')
    match = subprocess.run(['/usr/bin/pgrep', '-u', str(os.getuid()), '-f',
                            re.escape(script)+' --desktop$'], capture_output=True, text=True)
    pids = match.stdout.split()
    if len(pids) != 1 or not pids[0].isdigit():
        return None
    result = subprocess.run(['/usr/sbin/lsof','-nP','-a','-p',pids[0],'-iTCP',
                             '-sTCP:LISTEN','-Fn'], capture_output=True, text=True)
    ports = re.findall(r'^n127\.0\.0\.1:(\d+)$', result.stdout, re.M)
    if len(ports) == 1:
        return int(ports[0])


def client(port):
    def request(path, data=None, headers=None):
        with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=5)) as conn:
            conn.request('GET' if data is None else 'POST', path, data, headers or {})
            response = conn.getresponse()
            body = response.read().decode()
            if response.status != 200:
                raise RuntimeError('Relay could not complete the request. Check the app.')
            return body
    page = request('/')
    key = re.search(r'name="relay" content="([0-9a-f]{40})"',page)
    if not key or '<title>Relay · Wrightec</title>' not in page:
        raise RuntimeError('Expected the local Relay app.')
    def api(route, data=None):
        return json.loads(request('/'+route, json.dumps(data or {}), {'X-Relay':key[1]}))
    return api


def connect(app):
    for _ in range(70):
        port = recorder_port(app)
        if port:
            return client(port)
        time.sleep(.25)
    raise RuntimeError('Open Relay and select Record live manually.')


def start_live(api):
    state = api('status')
    if state['active'] and state.get('memoryOnly'):
        raise RuntimeError('A memory read is running. Let it finish, then choose Record live.')
    if not state['active']:
        prefs = api('settings')
        device = choose_port(api('ports'), prefs.get('autoDevice'))
        if not device:
            raise RuntimeError('Select your DGT in Relay under Record live to begin.')
        if not api('status')['active']:
            api('record', dict(port=device, memoryOnly=False, labels={}, remember=True))
    for _ in range(65):
        state = api('status')
        if not state['active']:
            raise RuntimeError(state.get('error') or 'Recording stopped. Check Relay.')
        if state.get('memoryOnly'):
            raise RuntimeError('Relay is downloading memory. Live recording has not started.')
        if state.get('board') and state.get('status') == 'Recording':
            return state
        time.sleep(.2)
    raise RuntimeError('No live position confirmed. Check the USB cable and Relay.')


def main():
    if sys.platform != 'darwin':
        raise SystemExit('Run on the Mac connected to your DGT.')
    os.umask(0o077)
    home = install.SUPPORT
    installed = [folder/install.APP for folder in (Path('/Applications'), Path.home()/'Applications')
                 if install.is_relay(folder/install.APP)]
    if len(installed) != 1:
        raise SystemExit('Expected exactly one installed copy of Relay.')
    app = installed[0]
    subprocess.run(['/usr/bin/open',str(app)], check=True)
    try:
        api = connect(app)
        state = start_live(api)
        print('Relay is receiving board positions. Saved half-moves:', state['total'], flush=True)
        if state.get('mismatch') or not state['total']:
            print('Check the starting position and confirm the count advances on your next move.')
    except Exception as exc:
        print('Live view not confirmed.', exc, flush=True)
    folder, count = export_games(home)
    print('Individual PGNs verified:',count,flush=True)
    if folder:
        print(folder)
        subprocess.run(['/usr/bin/open','-g',str(folder)])
    subprocess.run(['/usr/bin/open',str(app)], check=True)


if __name__ == '__main__':
    main()
