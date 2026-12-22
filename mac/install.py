"""Build a local Cocoa app and verify its first window before retiring the old launcher."""
import http.client
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

MAC = Path(__file__).resolve().parent
ROOT = MAC.parent
SUPPORT = Path.home() / 'Library/Application Support/Wrightec Relay'
ID = 'com.wrightec.relay'
APP = 'Relay.app'


def dialog(message):
    print(message, flush=True)
    subprocess.run(['/usr/bin/osascript', '-e', '''on run argv
    activate
    display dialog (item 1 of argv) with title "Relay" buttons {"OK"} default button "OK"
end run''', str(message)])


def build(app):
    contents = app / 'Contents'
    runtime = contents / 'Resources/runtime'
    executable = contents / 'MacOS/Relay'
    runtime.mkdir(parents=True)
    executable.parent.mkdir()
    for name in ('relay.py', 'reader.py', 'online.py', 'sessions.py', 'timeline.py', 'COPYING.txt', 'Credits.txt'):
        shutil.copyfile(ROOT / name, runtime / name)
    for name in ('web', 'vendor', 'licenses'):
        shutil.copytree(ROOT / name, runtime / name,
                        ignore=shutil.ignore_patterns('*.pyc', '__pycache__', '.DS_Store', '._*'))
    shutil.copyfile(MAC / 'Relay.icns', runtime.parent / 'Relay.icns')
    info = dict(CFBundleName='Relay', CFBundleDisplayName='Relay', CFBundleIdentifier=ID,
                CFBundleVersion='8', CFBundleShortVersionString='0.6.1', CFBundlePackageType='APPL',
                CFBundleExecutable='Relay', CFBundleIconFile='Relay.icns', RelayPython=sys.executable,
                LSMinimumSystemVersion='13.0', NSPrincipalClass='NSApplication',
                NSHighResolutionCapable=True, NSAppTransportSecurity=dict(NSAllowsLocalNetworking=True),
                NSAppleEventsUsageDescription='Open each selected game in a separate Safari analysis tab.',
                NSBluetoothAlwaysUsageDescription='Read moves from a paired DGT board.')
    (contents / 'Info.plist').write_bytes(plistlib.dumps(info))
    subprocess.run(['/usr/bin/xcrun', '--sdk', 'macosx', 'clang', '-fobjc-arc', '-fblocks',
                    '-mmacosx-version-min=13.0', '-framework', 'Cocoa', '-framework', 'WebKit',
                    str(MAC / 'Relay.m'), '-o', str(executable)], check=True)
    subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', '--timestamp=none', str(app)], check=True)
    subprocess.run(['/usr/bin/codesign', '--verify', '--strict', str(app)], check=True)


def stop_old_session():
    state = SUPPORT / 'desktop-session.json'
    if not state.is_file():
        return
    details = json.loads(state.read_text())
    pid = int(details['pid'])
    if pid <= 1:
        return
    command = subprocess.run(['/bin/ps', '-ww', '-p', str(pid), '-o', 'command='],
                             capture_output=True, text=True).stdout.strip()
    if not command.endswith(str(SUPPORT / 'Desktop-0.2/launch.py') + ' serve'):
        return
    conn = http.client.HTTPConnection('127.0.0.1', int(details['port']), timeout=4)
    try:
        conn.request('GET', '/')
        page = conn.getresponse().read().decode()
        token = re.search(r'name="relay" content="([0-9a-f]{40})"', page)
        if not token or '<title>Relay · Wrightec</title>' not in page:
            raise RuntimeError('Quit the previous copy of Relay and try again.')
        for route in ('/status', '/quit'):
            conn.request('POST', route, body='{}', headers={'X-Relay':token[1]})
            response = conn.getresponse()
            if response.status != 200 or json.loads(response.read()).get('active'):
                raise RuntimeError('Stop and save the recording in the previous Relay window first.')
    finally:
        conn.close()
    for _ in range(60):
        if not state.exists():
            return
        time.sleep(.1)
    raise RuntimeError('The previous Relay session is still closing. Try again in a moment.')


def trash(path):
    script = """use framework "Foundation"
on run argv
    set fileURL to current application's NSURL's fileURLWithPath:(item 1 of argv)
    set fm to current application's NSFileManager's defaultManager()
    set ok to fm's trashItemAtURL:fileURL resultingItemURL:(missing value) |error|:(missing value)
    if not (ok as boolean) then error "Could not move item to Trash"
end run"""
    subprocess.run(['/usr/bin/osascript', '-e', script, str(path)], check=True)
    if path.exists():
        raise RuntimeError('Could not move ' + str(path) + ' to Trash.')


def is_relay(path):
    if path.is_symlink() or not path.is_dir():
        return False
    try:
        info = plistlib.loads((path / 'Contents/Info.plist').read_bytes())
        return (info.get('CFBundleIdentifier') == ID and info.get('CFBundleExecutable') == 'Relay'
                and (path / 'Contents/Resources/runtime/relay.py').is_file())
    except (OSError, ValueError, plistlib.InvalidFileException):
        return False


def launch(app):
    flag = SUPPORT / 'desktop-ready'
    flag.unlink(missing_ok=True)
    subprocess.run(['/usr/bin/open', str(app)], check=True)
    for _ in range(160):
        if flag.is_file() and Path(flag.read_text()).resolve() == app.resolve():
            return
        time.sleep(.2)
    raise RuntimeError('Relay did not confirm that your library opened. Check ' + str(SUPPORT / 'desktop.log'))


def install(folder, personal=None):
    app = folder / APP
    if app.is_symlink() or (app.exists() and not is_relay(app)):
        raise RuntimeError('An unrelated app already uses ' + str(app) + '. Choose the other destination.')
    running = subprocess.check_output(['/bin/ps', '-axww', '-o', 'command='], text=True, errors='replace')
    if re.search(r'(/Relay\.app/Contents/MacOS/Relay|(?:^|[/ ])relay\.py(?:$|\s))', running, re.M):
        raise RuntimeError('Stop and save any recording and quit your running copy of Relay first.')
    folder.mkdir(exist_ok=True)
    SUPPORT.mkdir(parents=True, exist_ok=True, mode=0o700)
    previous = folder / ('Relay previous ' + uuid.uuid4().hex + '.app')
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        stage = Path(temp) / APP
        build(stage)
        stop_old_session()
        if personal:
            personal.prepare()
        if app.exists():
            app.rename(previous)
        try:
            stage.rename(app)
            launch(app)
        except Exception:
            if is_relay(app):
                app.rename(stage)
            if previous.exists() and not app.exists():
                previous.rename(app)
            raise

    results = ['Relay is installed in ' + str(folder) + '.']
    marker = SUPPORT / 'desktop-0.2.installed'
    old = Path.home() / 'Applications/Wrightec Relay.app'
    retire = [previous] if previous.exists() else []
    if (old.is_dir() and not old.is_symlink() and marker.is_file() and marker.read_text() == str(old)
            and (old / 'Contents/Resources/Scripts/main.scpt').is_file()):
        retire.append(old)
    for path in retire:
        try:
            trash(path)
            results.append('Moved ' + path.name + ' to Trash.')
        except Exception:
            results.append('Could not retire ' + str(path))
    if personal:
        results.extend(personal.cleanup())
    subprocess.run(['/usr/bin/open', '-R', str(app)])
    return results


if __name__ == '__main__':
    if sys.platform != 'darwin':
        sys.exit('Relay requires macOS.')
    try:
        folder = Path(sys.argv[1])
        if folder not in (Path('/Applications'), Path.home() / 'Applications'):
            raise ValueError('Choose an Applications folder.')
        personal = None
        if (MAC / 'personal.py').is_file():
            sys.path.insert(0, str(MAC))
            import personal
        dialog('\n'.join(install(folder, personal)))
    except Exception as error:
        dialog('Installation stopped. ' + str(error))
        sys.exit(1)
