"""One-time local recovery and update. Run only after finishing play."""
import fcntl
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing

sys.path.insert(0, str(Path(__file__).resolve().parent))
import install

# Request the normal app quit sequence so the recorder flushes its pending work.
# Match both the application identifier and the validated installation path.
QUIT = '''use framework "AppKit"
use scripting additions
on run argv
    set apps to current application's NSRunningApplication's runningApplicationsWithBundleIdentifier:(item 1 of argv)
    repeat with appRef in apps
        set theApp to contents of appRef
        if (theApp's bundleURL()'s |path|() as text) is (item 2 of argv) then
            activate
            display dialog "Finished playing? Relay will stop any recording, save the game, and quit before reading the board." buttons {"Cancel", "Stop, save & update"} default button "Stop, save & update" cancel button "Cancel" with title "Update Relay"
            if not (theApp's terminate() as boolean) then error "Quit Relay and try again."
        end if
    end repeat
end run'''


def choose_port(ports, remembered):
    known = [p for p in ports if p.get('dgt') or p == remembered]
    if len(known) == 1 and (len(ports) == 1 or known[0].get('dgt') and
                            'usb' in known[0]['path'].lower()):
        return known[0]['path']
    if not ports:
        return None
    labels = [p['path'] + ' — ' + p['label'] for p in ports]
    choice = subprocess.run(['/usr/bin/osascript', '-e', '''on run argv
        activate
        set picked to choose from list argv with title "Relay" with prompt "Select your DGT board only. Skip if you are unsure." OK button name "Read games" cancel button name "Skip"
        if picked is false then return ""
        return item 1 of picked
    end run''', *labels], capture_output=True, check=True, text=True).stdout.strip()
    return ports[labels.index(choice)]['path'] if choice in labels else None


def backup(home):
    database = home / 'library.sqlite3'
    directory = Path(tempfile.mkdtemp(prefix=time.strftime('Recovery %Y-%m-%d %H%M%S '), dir=home))
    if database.exists():
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as source, \
                closing(sqlite3.connect(directory/'Before update.sqlite3')) as dest:
            source.backup(dest)
            if dest.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                raise RuntimeError('Backup verification failed. The app was left in place.')
    return directory


def recover(relay, port, directory):
    print('Reading DGT memory. Leave the pieces in place…', flush=True)
    relay.capture.start(dict(port=port, memoryOnly=True))
    worker = relay.capture.worker
    worker.join(40)
    if worker.is_alive():
        relay.capture.stop.set()
        worker.join(5)
        if worker.is_alive():
            raise RuntimeError('Board is still busy. Update stopped. Keep the board powered.')
    state = relay.capture.state
    if state.get('error') or 'imported' not in state:
        raise ValueError(state.get('error') or state.get('memory') or 'No complete board reply.')
    added, existing = state['imported'], state['previous']
    ids = sorted(set(added + existing))
    if not ids:
        return 'No playable scores recovered. Check Recordings for your live game.'
    # Reopen the committed database independently and compare the exported moves.
    database = (directory.parent / 'library.sqlite3').as_uri()+'?mode=ro'
    with closing(sqlite3.connect(database, uri=True)) as db:
        rows = [db.execute('SELECT pgn, fingerprint FROM games WHERE id=? AND trash=0',
                           (i,)).fetchone() for i in ids]
    if not all(rows):
        raise ValueError('Could not verify every saved score.')
    export = directory / 'Board games.pgn'
    with export.open('x', encoding='utf8') as file:
        file.write('\n\n'.join(row[0] for row in rows)+'\n')
        file.flush()
        os.fsync(file.fileno())
    scores = list(relay.readpgn(export.read_text(encoding='utf8')))
    if [relay.digest(g) for g in scores] != [row[1] for row in rows]:
        raise ValueError('PGN verification failed. Check the library before powering off.')
    return (f'Board memory • {len(added)} new, {len(existing)} already saved. '
            f'{len(scores)} scores verified in Board games.pgn. Check the final move in Recordings.')


def main():
    if sys.platform != 'darwin':
        raise RuntimeError('Run on the Mac connected to your DGT.')
    import argparse
    import datetime
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--app-only',action='store_true',help='Install without reading the board or opening analysis tabs.')
    group.add_argument('--analysis-date',type=datetime.date.fromisoformat)
    args=parser.parse_args()
    bundle=None
    home = install.SUPPORT
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    choices = (Path('/Applications'), Path.home() / 'Applications')
    installed = [d for d in choices if install.is_relay(d/install.APP)]
    if len(installed) > 1:
        raise RuntimeError('Two copies of Relay are installed. Choose a destination with Install Relay.command.')
    folder = installed[0] if installed else (choices[0] if os.access(choices[0], os.W_OK) else choices[1])
    if installed:
        subprocess.run(['/usr/bin/osascript', '-e', QUIT, install.ID, str(folder/install.APP)], check=True)
    install.stop_old_session()
    with (home/'desktop.lock').open('a') as lock:
        for _ in range(100):
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(.15)
        else:
            raise RuntimeError('Relay is still running. Finish saving and quit it first.')
        directory = backup(home)
        print('Local recovery folder', directory, flush=True)
        os.environ['RELAY_HOME'] = str(home)
        sys.path.insert(0, str(install.ROOT))
        import relay
        try:
            ports = [] if args.analysis_date or args.app_only else relay.ports()
            port = choose_port(ports, relay.watch.device)
            if port:
                try:
                    report = recover(relay, port, directory)
                except (OSError, ValueError, sqlite3.Error) as exc:
                    report = 'Board recovery incomplete. '+str(exc)+' Use Read memory to retry.'
            elif args.app_only:
                report='Your games and board memory are unchanged.'
            elif args.analysis_date:
                ids=relay.replay_day(args.analysis_date.isoformat())
                bundle=relay.finish_session(ids,directory)
                report=f'{len(ids)} dated live games on {args.analysis_date}. Board memory untouched.'
                if bundle:
                    rows=relay.session_rows(ids)
                    for row in rows:
                        print('Game',row['id'],row['pgn'],sep='\n')
                    try:
                        browser=relay.sessions.open_tabs(rows)
                        report+=f' Sent {len(rows)} games to {browser}, one tab each.'
                    except (ValueError,OSError) as exc:
                        report+=' '+str(exc)
            else:
                report = 'Board not read. Connect the DGT and choose Read memory in Relay.'
        finally:
            if not relay.capture.active:
                relay.db.close()
    print(report, flush=True)
    if (directory/'Board games.pgn').is_file() or 'incomplete' in report:
        subprocess.run(['/usr/bin/open', str(directory)])
    result = install.install(folder)
    if bundle:subprocess.run(['/usr/bin/open','-R',str(bundle)])
    install.dialog('\n\n'.join([result[0], report, 'Local recovery folder\n'+str(directory)]))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        install.dialog('Update stopped. '+str(exc))
        sys.exit(1)
