"""DGT single-board input. No reset, erase, clock control or boot commands."""
import sys, datetime as dt, re, io, json, logging
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'vendor'))
import chess, chess.pgn
import serial
from functools import lru_cache
PIECES='.PRNBKQprnbkq=+-'
def stamp():return dt.datetime.now().astimezone().isoformat(timespec='milliseconds')
def unpack(fen):return re.sub('[1-8]',lambda m:'.'*int(m[0]),fen.split()[0].replace('/',''))
def fen(s):return '/'.join(re.sub(r'\.+',lambda m:str(len(m[0])),s[i:i+8]) for i in range(0,64,8))
START=unpack(chess.STARTING_FEN)
def frames(buf):
    while len(buf)>=3:
        if buf[0]<128 or max(buf[1:3])>=128:
            del buf[:1];continue
        n=128*buf[1]+buf[2]
        if n<3 or any(b>=128 for b in buf[3:n]):
            del buf[:1];continue
        if len(buf)<n:return
        msg=bytes(buf[:n]);del buf[:n];yield msg
def decodeclock(raw):
    if len(raw)!=7 or raw[6]&32 or raw[0]&15>9 or raw[3]&15>9 or not any(raw):return None
    def side(j):
        b=lambda x:(x>>4)*10+(x&15)
        return (raw[j]&15)*3600+b(raw[j+1])*60+b(raw[j+2])
    return [side(3),side(0)]
def bridge(b,s):
    """Find exactly one two-ply line matching a complete observed position."""
    old=position(b)
    if not (s.count('k')==s.count('K')==1 and old.count('.')<=s.count('.')<=old.count('.')+2):return None
    diff={i for i in range(64) if s[i]!=old[i]}
    if not 3<=len(diff)<=8:return None
    found=None
    for mv in list(b.legal_moves):
        if mv.from_square^56 not in diff and not b.is_castling(mv):continue
        b.push(mv)
        try:
            for m in list(b.legal_moves):
                if m.from_square^56 not in diff and not b.is_castling(m):continue
                b.push(m);match=position(b)==s;b.pop()
                if match:
                    if found:return None
                    found=(mv,m)
        finally:b.pop()
    return found
def kingresult(s):
    if s.count('K')!=1 or s.count('k')!=1:return None
    a,b=s.index('K'),s.index('k')
    if {a,b}.issubset({27,28,35,36}):
        return {(27,36):'1-0',(28,35):'0-1'}.get(tuple(sorted([a,b])),'1/2-1/2')
def position(board):return unpack(board.board_fen())
@lru_cache(maxsize=2500)
def options(fen0,variant):
    board=chess.Board(fen0,chess960=variant);d={}
    for mv in list(board.legal_moves):
        board.push(mv);d[position(board)]=mv;board.pop()
    return d
def result_of(b):
    out=b.outcome()
    return out.result() if out else '*'
def makegame(b,headers,times=()):
    game=chess.pgn.Game.from_board(b);game.headers.update(headers)
    game.headers['PlyCount']=str(len(b.move_stack))
    if result_of(b)!='*':game.headers['Result']=result_of(b)
    for node,tm in zip(game.mainline(),times):
        if tm is not None:node.set_clock(tm)
    return game
def pgn_date(value):
    """Normalize ISO calendar dates, including partially known PGN components."""
    if re.fullmatch(r'[\d?]{4}-[\d?]{2}-[\d?]{2}',value):
        return value.replace('-','.')
    return value

def export_dates(body):
    # Older library entries may have an ISO Date. Leave movetext and originals untouched.
    headers,sep,moves=body.partition('\n\n')
    headers=re.sub(r'(?m)^\[Date "([\d?]{4}-[\d?]{2}-[\d?]{2})"\]$',
                   lambda m:'[Date "'+pgn_date(m[1])+'"]',headers)
    return headers+sep+moves

def readpgn(src):
    st=io.StringIO(src.lstrip('\ufeff').replace('\r\n','\n'))
    while True:
        g=chess.pgn.read_game(st)
        if g is None:break
        if g.errors:raise ValueError('Invalid PGN near game '+str(g.headers.get('Round','?'))+' · '+str(g.errors[0]))
        if not g.board().is_valid():raise ValueError('Invalid starting position')
        g.headers["Date"]=pgn_date(g.headers["Date"])
        yield g
def fingerprint(g):
    return (g.board().fen(),tuple(m.uci() for m in g.mainline_moves()))
def arrangement960(s):
    if len(s)!=64 or s[8:56]!=START[8:56] or s[:8].upper()!=s[56:]:return
    try:return chess.Board(fen(s)+' w - - 0 1',chess960=True).chess960_pos(ignore_castling=True)
    except ValueError:return
class Follower:
    def __init__(self,labels=None):
        self.labels=labels or {};self.gid=None;self.board=None;self.flip=False;self.count=0
        self.result='*';self.pending=False;self.notice='Set up the starting position.';self.times=[];self.source=None
    def begin(self,idx,rev,at,custom=None):
        self.board=custom or (chess.Board() if idx==518 else chess.Board.from_chess960_pos(idx))
        self.flip=rev;self.times=[];self.gid=None;self.result='*';self.pending=False;self.notice='Ready for the first move'
        self.move_dates=[None]*len(self.board.move_stack);self.inferred=False
        self.terminal=False;self.start=at;self.source=None;self.bridged=[];self.lastok=at;self.gap=False
    def game(self):
        h={'Event':'DGT memory' if not self.start else 'DGT recording','Round':str(self.count+1),'Result':self.result}
        if self.start:h.update(Date=self.start[:10].replace('-','.'),Time=self.start[11:19])
        if self.move_dates and self.move_dates[0]:h['FirstMoveAt']=self.move_dates[0]
        if self.move_dates and self.move_dates[-1]:h['LastMoveAt']=self.move_dates[-1]
        h.update({k:v for k,v in self.labels.items() if v and k in ('White','Black','Site','Event')})
        g=makegame(self.board,h,self.times)
        for k,node in enumerate(g.mainline(),1):
            if self.inferred and k==1:node.comment=(node.comment+' [Review] New game inferred from consecutive opening positions.').strip()
            if k in self.bridged:node.comment=(node.comment+' [Review] Reconstructed from the next complete position.').strip()
        if self.gap or (self.pending and not self.terminal):
            g.end().comment=(g.end().comment+' [Review] Unmatched board changes after the last verified position.').strip()
        return g
    def ingest(self,s,at=None,clock=None,begin=None):
        """Yield only verified states. A new setup closes the previous game."""
        if len(s)!=64:raise ValueError('Expected a 64-square placement')
        rev=s==START[::-1];idx=518 if s==START or rev or begin is not None else None
        if begin is not None:rev=begin
        if idx is None and s.count('.')==32:
            idx=arrangement960(s)
            if idx is None:
                idx=arrangement960(s[::-1]);rev=idx is not None
        b=self.board
        if idx is not None:
            if b is not None and not b.move_stack and rev==self.flip and position(b)==(s[::-1] if rev else s):
                self.pending=False;return
            if b and b.move_stack:
                yield self.game(),'close'; self.count+=1
            self.begin(idx,rev,at)
            return
        if b is None:return
        if self.flip:s=s[::-1]
        if self.terminal:return
        if s==position(b):
            self.pending=False; self.notice='Position matched';return
        k=kingresult(s)
        if k and b.move_stack:
            prev=position(b)
            self.gap=any(a!=p and p not in 'Kk' and a not in 'Kk' for a,p in zip(s,prev))
            if at and self.lastok and (dt.datetime.fromisoformat(at)-dt.datetime.fromisoformat(self.lastok)).total_seconds()>90:self.gap=True
            self.result=k;self.terminal=True;self.notice='Result recorded from kings'
            yield self.game(),'finish';return
        def push(mv,when=at):
            self.move_dates.append(when)
            self.times.append(clock[int((not b.turn)^self.flip)] if clock else None)
            b.push(mv)
        move=options(b.fen(),b.chess960).get(s)
        msg='Move verified'
        if move:push(move)
        elif b.move_stack:
            prev=b.copy(stack=1);prev.pop()
            alt=options(prev.fen(),prev.chess960).get(s)
            if s==position(prev) or alt:
                b.pop();self.times.pop();self.move_dates.pop()
                self.bridged=[k for k in self.bridged if k<=len(b.move_stack)]
                if alt:push(alt);msg='Revised move'
                else:msg='Takeback'
            else:
                pair=bridge(b,s)
                if not pair:
                    self.pending=True;self.notice='Waiting for a legal position';return
                push(pair[0],None);self.bridged.append(len(b.move_stack));push(pair[1]);msg='Two moves reconstructed · review'
        else:
            self.pending=True;self.notice='Waiting for a legal position';return
        self.pending=False;self.lastok=at;self.result=result_of(b)
        if b.is_repetition(3):msg='Threefold repetition'
        if b.is_check():msg='Check'
        if self.result!='*':
            self.terminal=True;msg=b.outcome().termination.name.replace('_',' ').capitalize()
        self.notice=msg
        yield self.game(),'finish' if self.terminal else 'move'
def history(payload):
    if payload[:1]==b'\x8f' and len(payload)>=3 and payload[1]*128+payload[2]==len(payload):payload=payload[3:]
    if not payload or payload[-1]!=107:raise ValueError('Incomplete DGT memory reply. Original retained. Retry download.')
    grid=list('.'*64);clock=[None,None];i=0
    while i<len(payload):
        x=payload[i];i+=1
        if x in (111,122):
            grid=list(START if x==111 else START[::-1]);clock=[None,None]
            yield ''.join(grid),None,clock,x==122
        elif x in (109,106,124):
            grid=list('.'*64);clock=[None,None]
        elif 64<=x<96 and i<len(payload):
            field=payload[i];i+=1
            if field<64:
                grid[field]=PIECES[x&15]
                yield ''.join(grid),None,clock,None
        elif (96<=x<=105 or 112<=x<=121) and i+1<len(payload):
            clock[0 if x&16 else 1]=(x&15)*3600+payload[i]*60+payload[i+1];i+=2
def events(src):
    clock=None
    for line in src.splitlines():
        if not line.strip():continue
        row=json.loads(line)
        if row.get('kind')=='resume':yield row
        if row.get('kind')=='clock':clock=row.get('seconds')
        if row.get('kind')=='position':yield unpack(row['placement']),row.get('time'),clock,None
@lru_cache(maxsize=1)
def opening_positions():
    # Only unambiguous one- and two-ply starts, never an arbitrary midgame.
    starts={}
    for pos,first in options(chess.STARTING_FEN,False).items():
        starts[pos]=(first,)
        board=chess.Board()
        board.push(first)
        for reply,second in options(board.fen(),False).items():
            starts[reply]=(first,second)
    return starts

def recover(seq, keep_short=False):
    """Export just the scores. Recording review also uses their frame ranges."""
    for game, _, _, _, _ in recorded_games(seq, keep_short):
        yield game


def recorded_games(seq, keep_short=True, estimate_opening=False):
    """Yield each score with inclusive setup and last matched frame, rotation and inferred start."""
    f=Follower()
    candidate=None
    first=last=0
    for frame,args in enumerate(seq):
        if isinstance(args,dict):
            first=last=frame
            prior=next(readpgn(args['pgn']))
            f.begin(518,args['flip'],args['time'],prior.end().board())
            f.times=[n.clock() for n in prior.mainline()]
            candidate=None
            continue
        s,at,clock,begin=args
        prior_board, rotated = f.board, f.flip
        inferred = getattr(f,'inferred',False)
        changes=list(f.ingest(*args))
        for g,why in changes:
            if why=='close':
                if keep_short or g.end().ply()-g.board().ply()>=2:
                    yield g,first,last,rotated,inferred
            else:
                last=frame
        b=f.board
        if b is not prior_board:
            first=last=frame
            candidate=None
            continue
        # Only the inspector may infer an opening before the first observed setup.
        if b is None:
            if not estimate_opening:continue
        else:
            if (changes or b.chess960 or not b.move_stack or
                    not (f.pending or f.terminal) or s in (position(b),position(b)[::-1])):
                candidate=None
                continue
            if not f.terminal and len(b.move_stack)<6:continue
        if candidate:
            oriented=s[::-1] if candidate.flip else s
            if oriented in options(candidate.board.fen(),False):
                if b is not None:
                    yield f.game(),first,last,f.flip,f.inferred
                first,last=candidate_frame,frame
                f=candidate
                candidate=None
                list(f.ingest(*args))
                continue
            # Allow a piece in hand, but not an unrelated settled position.
            if s.count('.')>32:continue
            candidate=None
        if s.count('.')!=32:continue
        for flip in (False,True):
            moves=opening_positions().get(s[::-1] if flip else s)
            if not moves:continue
            candidate=Follower()
            candidate_frame=frame
            candidate.count=f.count+int(b is not None)
            candidate.begin(518,flip,at)
            candidate.inferred=True
            for j,move in enumerate(moves):
                candidate.board.push(move)
                candidate.times.append(None)
                candidate.move_dates.append(at if j==len(moves)-1 else None)
            break
    if f.board and f.board.move_stack:yield f.game(),first,last,f.flip,f.inferred

def legacy(src):
    data=json.loads(src)
    for row in data:
        for key,v in row.items():
            if not key.endswith('@recorded-game'):continue
            idx=v.get('chess960',518)
            b=chess.Board() if idx==518 else chess.Board.from_chess960_pos(idx)
            failed=False
            for token in v.get('moves',[]):
                if b.is_game_over():break
                try:b.push_san(token)
                except ValueError:failed=True;break
            g=makegame(b,{'Event':'LiveChess import','Result':{'WHITEWIN':'1-0','BLACKWIN':'0-1','DRAW':'1/2-1/2'}.get(v.get('result'),'*')})
            if failed:g.end().comment='[Review] Unmatched changes in LiveChess record.'
            yield g
