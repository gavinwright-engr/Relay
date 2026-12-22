"""Non-destructive session editing. Each section has its own legal chess position."""
import json
import re

from reader import (START, Follower, arrangement960, chess, events, fingerprint,
                    history, position, readpgn, recorded_games, recover, result_of)


def section(game, source=None, rev=None):
    b = game.board()
    return dict(source=source, rev=rev, fen=b.fen(), variant=b.chess960,
                moves=[m.uci() for m in game.mainline_moves()],
                raw=str(game) if source is None else None)


def state(b):
    return dict(board=position(b), fen=b.fen(), turn='w' if b.turn else 'b',
                check=chess.square_name(b.king(b.turn)) if b.is_check() else '',
                legal=[] if b.is_game_over() else [m.uci() for m in b.legal_moves])


def replay(part, original=None):
    """Keep every later move, even across an illegal edit. Never export a prefix silently."""
    b = chess.Board(part['fen'], chess960=bool(part.get('variant')))
    if not b.is_valid():
        raise ValueError('Choose a legal starting position.')
    line = [state(b)]
    game = chess.pgn.Game()
    game.setup(b)
    node = game
    nodes = list(original.mainline()) if original else []
    same = bool(original and original.board().fen() == b.fen()
                and original.board().chess960 == b.chess960)
    problem = None
    for i, token in enumerate(part['moves']):
        if token not in line[-1]['legal']:
            problem = i + 1
            break
        move = chess.Move.from_uci(token)
        label = str(b.fullmove_number) + ('. ' if b.turn else '… ')
        san = b.san(move)
        b.push(move)
        node = node.add_variation(move)
        same = same and i < len(nodes) and nodes[i].move == move
        if same:
            node.comment = nodes[i].comment
            node.nags.update(nodes[i].nags)
        line.append(dict(state(b), uci=token, san=san, label=label+san,
                         review='[Review]' in node.comment))
    unchanged = same and problem is None and len(nodes) == len(part['moves'])
    if unchanged:
        game = original
    else:
        if original:
            for key in ('Event','Site','Date','White','Black','Round','WhiteElo','BlackElo'):
                if key in original.headers:
                    game.headers[key] = original.headers[key]
            if nodes and game.variations and nodes[0].move == game.variation(0).move and original.board().fen()==game.board().fen():
                for key in ('Time','FirstMoveAt'):
                    if key in original.headers:
                        game.headers[key] = original.headers[key]
        game.headers['Result'] = result_of(b)
        game.headers['PlyCount'] = str(len(b.move_stack))
    return game, dict(line=line, problem=problem, unchanged=unchanged,
                      result=game.headers['Result'] if not problem else '*')


def build(parts, get):
    if not parts or len(parts)>1000 or sum(len(p['moves']) for p in parts)>50000:
        raise ValueError('Choose between 1 and 1,000 games, up to 50,000 half-moves.')
    games, views = [], []
    for part in parts:
        original = None
        if part.get('source') is not None:
            row = get(part['source'])
            if row['trash'] or row['rev'] != part['rev']:
                raise ValueError('A source game changed. Reopen the session before saving.')
            original = next(readpgn(row['pgn']))
        elif part.get('raw'):
            original = next(readpgn(part['raw']))
        game, view = replay(part, original)
        games.append(game)
        views.append(view)
    return games, views


def store(parts, get, db, pgn, short, digest, stamp):
    games, views = build(parts, get)
    for i, view in enumerate(views, 1):
        if view['problem'] or not games[i-1].variations:
            raise ValueError(f'Fix or remove game {i} before saving.')
    used = set()
    ids = []
    with db:
        for part, game, view in zip(parts, games, views):
            source = part.get('source')
            if view['unchanged'] and source is not None and source not in used:
                target = source
            else:
                body = pgn(game)
                key = digest(game)
                if fingerprint(next(readpgn(body))) != fingerprint(game):
                    raise ValueError('Could not verify the edited score.')
                # Reuse an identical output on a repeated save. Distinct repeated
                # games within a single session still get distinct records.
                candidates = db.execute('select id from games where fingerprint=? and pgn=? and trash=0 order by id',
                                        (key, body))
                target = next((row[0] for row in candidates if row[0] not in used), None)
                if target is None:
                    view = json.dumps(short(game, 'Session editor'))
                    target = db.execute('insert into games(pgn,original,summary,fingerprint,stamp,collection) values(?,?,?,?,?,?)',
                                        (body, body, view, key, stamp(), 'Session edits')).lastrowid
            ids.append(target)
            used.add(target)
        db.execute("insert or replace into config values('lastSession',?)", (json.dumps(ids),))
    return ids


def recordings(root):
    result = []
    for path in sorted(root.iterdir(), reverse=True):
        if (not path.is_symlink() and path.is_file() and path.suffix in ('.jsonl','.bin')
                and path.stat().st_size):
            result.append(dict(name=path.name, size=path.stat().st_size))
    return result


def samples(root, name):
    if name not in {row['name'] for row in recordings(root)}:
        raise ValueError('Recording unavailable.')
    path = root/name
    if path.stat().st_size > 32000000:
        raise ValueError('Recording exceeds 32 MB.')
    seq = history(path.read_bytes()) if path.suffix=='.bin' else events(path.read_text(encoding='utf-8-sig'))
    rows = []
    for entry in seq:
        if isinstance(entry,dict):
            continue
        board, time, clock, begin = entry
        if len(board)!=64 or not re.fullmatch('[.PRNBKQprnbkq=+?-]+',board):
            continue
        rows.append((board,time,list(clock) if clock else None,begin))
    if not rows:
        raise ValueError('No board positions here. Try a different recording.')
    return rows


def setup(s):
    return s in (START,START[::-1]) or arrangement960(s) is not None or arrangement960(s[::-1]) is not None


def estimates(rows):
    """Index game-sized runs, leaving setup noise and unmatched tails unassigned."""
    ranges=[]
    for game, first, last, flip, inferred in recorded_games(rows, estimate_opening=True):
        plies=sum(1 for _ in game.mainline_moves())
        issues=[]
        if inferred:
            issues.append('Estimated start')
        if any('[Review]' in node.comment for node in game.mainline()):
            if any('Reconstructed' in node.comment for node in game.mainline()):
                issues.append('Reconstructed move')
            if 'Unmatched' in game.end().comment:
                issues.append('Check ending')
        if plies<4 and game.headers['Result']=='*':
            issues.append('Short fragment')
        ranges.append(dict(first=first, last=last, flip=flip, inferred=inferred,
                           plies=plies, issues=issues, result=game.headers['Result']))
    return ranges


def clip(rows, first, last, start=None, flip=False, estimated=False, inferred=False):
    """Use an inclusive range. Optional FEN gives a mid-game clip its turn and rights."""
    if not 0 <= first < last < len(rows):
        raise ValueError('Select a starting position and at least one later position.')
    seq = rows[first:last+1]
    if estimated:
        # Reuse the original replay context, including warnings about unmatched
        # changes after the selected end and opening moves inferred before it.
        matches=[(game,a,b) for game, a, b, _, _ in recorded_games(rows,estimate_opening=True)
                 if a>=first and b<=last]
        if not matches or matches[0][1]!=first or matches[-1][2]!=last:
            raise ValueError('The estimated ranges changed. Inspect this recording again.')
        games=[item[0] for item in matches]
    elif start:
        b = chess.Board(start)
        if not b.is_valid() or position(b) != (seq[0][0][::-1] if flip else seq[0][0]):
            raise ValueError('The starting FEN must match the selected board and have a valid turn.')
        f = Follower()
        f.begin(518, flip, seq[0][1], b)
        games = []
        for entry in seq[1:]:
            for game, why in f.ingest(*entry):
                if why=='close':
                    games.append(game)
        if f.board and f.board.move_stack:
            games.append(f.game())
    else:
        if setup(seq[0][0]):
            games = list(recover(seq,keep_short=True))
        elif inferred:
            # A manual end adjustment can keep an inferred start. Require the
            # same evidence as detection, with no silent skip to a later setup.
            found=list(recorded_games(seq,estimate_opening=True))
            if not found or found[0][1]!=0:
                raise ValueError('Select a starting setup or specify whose turn it is.')
            games=[item[0] for item in found]
        else:
            raise ValueError('Select a starting setup or specify whose turn it is.')
    if not games:
        raise ValueError('No legal moves found in this range. Adjust the endpoints or starting turn.')
    return [section(game) for game in games]
