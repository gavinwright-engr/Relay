"""Private local score packages and a separate, explicit Chess.com action."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import zipfile
from urllib.parse import quote, unquote
from reader import chess, readpgn, fingerprint, export_dates

ANALYSIS = 'https://www.chess.com/analysis?pgn='


def analysis_links(rows):
    """One complete line per tab. Exclude names, clocks, comments and local metadata."""
    links = []
    for row in rows:
        source = next(readpgn(row['pgn']))
        if not source.variations or row['trash']:
            raise ValueError('Choose saved games with moves.')
        clean = chess.pgn.Game.from_board(source.end().board())
        clean.headers.update(White='White', Black='Black', Round=str(len(links)+1),
                             Result=source.headers['Result'])
        body = clean.accept(chess.pgn.StringExporter(columns=None, comments=False, variations=False))
        link = ANALYSIS + quote(body, safe='')
        if len(link) > 7500:
            raise ValueError(f"Game {row['id']} is too long for a link. No tabs opened. Use its PGN.")
        if fingerprint(next(readpgn(unquote(link[len(ANALYSIS):])))) != fingerprint(source):
            raise ValueError('The analysis link did not preserve the moves. No tabs opened.')
        links.append(link)
    if not links:
        raise ValueError('Choose at least one game.')
    return links


def open_tabs(rows):
    links = analysis_links(rows)
    if sys.platform != 'darwin':
        raise ValueError('Open the Mac app to launch analysis tabs.')
    if sum(map(len, links)) > 170000:
        raise ValueError('Select fewer games for this window.')
    # A single browser invocation avoids pop-up limits and clipboard races.
    chrome = Path('Google Chrome.app/Contents/MacOS/Google Chrome')
    for root in (Path('/Applications'), Path.home()/'Applications'):
        if (root/chrome).is_file():
            subprocess.Popen([str(root/chrome), '--new-window', *links],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            return 'Chrome'
    # Use Safari's tab objects, independent of the user's window preference.
    # URLs are argv data, never script source. No page scripting permission.
    script = """on run links
        tell application "Safari"
            activate
            make new document with properties {URL:item 1 of links}
            set w to front window
            repeat with idx from 2 to count of links
                tell w to make new tab at end of tabs with properties {URL:item idx of links}
            end repeat
            set current tab of w to tab 1 of w
        end tell
    end run"""
    result = subprocess.run(['/usr/bin/osascript', '-e', script, *links], capture_output=True)
    if result.returncode:
        raise ValueError('Safari could not open every tab. Check Safari and Relay’s Automation permission.')
    return 'Safari'


def package(directory, rows):
    """Save separate PGNs and verify the finished ZIP before publishing it locally."""
    if not rows:
        return None
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    root = Path(tempfile.mkdtemp(prefix='Session ', dir=directory))
    output = root/'Relay-games.zip'
    staging = root/'.in-progress'
    with zipfile.ZipFile(staging, 'x', zipfile.ZIP_DEFLATED) as archive:
        for row in rows:
            name = 'Game-%04d.pgn' % row['id']
            body = export_dates(row['pgn']).rstrip()+'\n'
            if 'summary' in row.keys():
                # Include verified timestamps recovered from pre-upgrade sensor logs.
                headers = json.loads(row['summary'])['h']
                for tag in ('FirstMoveAt','LastMoveAt'):
                    if headers.get(tag) and '['+tag+' ' not in body:
                        body = '['+tag+' "'+headers[tag]+'"]\n'+body
            (root/name).write_text(body, encoding='utf8')
            archive.writestr(name, body)
    with zipfile.ZipFile(staging) as archive:
        if len(archive.namelist()) != len(rows) or archive.testzip():
            raise ValueError('Could not verify the saved ZIP.')
        for name,row in zip(archive.namelist(), rows):
            body = archive.read(name).decode('utf8')
            games = list(readpgn(body))
            if len(games)!=1 or not body.strip().endswith(export_dates(row['pgn']).strip()) or fingerprint(games[0])!=fingerprint(next(readpgn(row['pgn']))):
                raise ValueError('Could not verify '+name)
    staging.replace(output)
    return output
