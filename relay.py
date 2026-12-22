"""Relay · personal DGT board studio. Local desktop service, Python 3.9+."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reader import *
from online import Studies
import sessions
import timeline
import mimetypes, secrets, shutil, sqlite3, os, time, threading, subprocess, base64, zipfile, hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
from contextlib import closing
ROOT=Path(__file__).resolve().parent
HOME=Path(os.getenv('RELAY_HOME') or (Path.home() / ('Library/Application Support/Wrightec Relay' if sys.platform=='darwin' else '.wrightec-relay')))
HOME.mkdir(parents=True,exist_ok=True)
SCORES=HOME/'Recorded games';SCORES.mkdir(exist_ok=True)
RAW=HOME/'captures';RAW.mkdir(exist_ok=True)
lock=threading.RLock()
db=sqlite3.connect(str(HOME/'library.sqlite3'),check_same_thread=False)
db.row_factory=sqlite3.Row
db.executescript('''
CREATE TABLE IF NOT EXISTS chapters(game INTEGER, account TEXT, study TEXT, body TEXT, url TEXT, PRIMARY KEY(game,account,study,body));
CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY, pgn TEXT, original TEXT, summary TEXT, fingerprint TEXT, star INTEGER DEFAULT 0, collection TEXT DEFAULT '', trash INTEGER DEFAULT 0, stamp TEXT, rev INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS edits(id INTEGER,rev INTEGER,pgn TEXT,stamp TEXT);
CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY,v TEXT);
CREATE TABLE IF NOT EXISTS analysis(id INTEGER,fen TEXT,score TEXT,PRIMARY KEY(id,fen));
''')
def get(i):
    row=db.execute('select * from games where id=?',(i,)).fetchone()
    if row is None:raise ValueError('Game not found')
    return row
def pgn(g):return g.accept(chess.pgn.StringExporter(headers=True,variations=True,comments=True,columns=80))
def digest(g):
    return hashlib.sha256(repr(fingerprint(g)).encode()).hexdigest()
def short(g,source):
    b=g.board(); line=[];review=False
    for n in g.mainline():
        label=str(b.fullmove_number)+('. ' if b.turn else '… ')+b.san(n.move)
        line.append(b.san(n.move));b.push(n.move)
        if re.search(r'\[Review\]|stops at|cannot be played|opening move order|stops before',n.comment,re.I):review=True
    h=g.headers;end=b.outcome()
    return dict(h=dict(h),board=position(b),uci=b.peek().uci() if line else '',
                label=label if line else '',count=len(line),first=' '.join(line[:6]),last=line[-1] if line else '',source=source,
                condition=end.termination.name.replace('_',' ').capitalize() if end else '',review=review)
def save(g,source,i=None,collection='',manual=False):
    digest0=digest(g);body=pgn(g);summary=json.dumps(short(g,source))
    with lock,db:
        if i is None:
            return db.execute('insert into games(pgn,original,summary,fingerprint,stamp,collection) values(?,?,?,?,?,?)',
                (body,body,summary,digest0,stamp(),collection)).lastrowid
        if manual:
            db.execute('insert into edits select id,rev,pgn,stamp from games where id=?',(i,))
        else:db.execute('update games set original=? where id=?',(body,i))
        db.execute('update games set pgn=?,summary=?,fingerprint=?,stamp=?,rev=rev+1 where id=?',(body,summary,digest0,stamp(),i))
        return i
def ingest(games,source):
    added=[];duplicates=0;existing=[];seen={}
    with lock,db:
        for g in games:
            key=digest(g)
            seen[key]=seen.get(key,0)+1
            rows=db.execute('select id,pgn,summary from games where fingerprint=? and trash=0 order by id',(key,)).fetchall()
            def match(r):
                if source in ('Board memory','LiveChess','Capture log'):return True
                h=json.loads(r['summary'])['h']
                h['Date']=pgn_date(h.get('Date',''))
                return all(g.headers.get(k,'?') in ('?','????.??.??','') or h.get(k)==g.headers.get(k) for k in ['White','Black','Date','Round','Event','Time'])
            found=[r for r in rows if match(r)]
            if len(found)>=seen[key]:
                duplicates+=1;existing.append(found[seen[key]-1]['id']);continue
            added.append(save(g,source))
    return dict(added=added,duplicates=duplicates,existing=existing)
def listing():
    # Lazily upgrade scores from previous versions, without changing any PGN.
    with lock,db:
        for row in db.execute("select id,pgn,summary from games where summary not like ?", ('%"board":%',)).fetchall():
            old=json.loads(row['summary'])
            view=short(next(readpgn(row['pgn'])),old['source'])
            db.execute("update games set summary=? where id=?",(json.dumps(view),row['id']))
    return [dict(json.loads(r['summary']),**{k:r[k] for k in ('id','star','trash','collection','stamp','rev')}) for r in db.execute('select id,star,trash,collection,stamp,summary,rev from games order by id desc')]
def nodeat(g,idx):
    nd=g
    for k in range(idx):nd=nd.variation(0)
    return nd
def boarddata(b):
    return dict(fen=b.fen(),board=position(b),turn='w' if b.turn else 'b',number=b.fullmove_number,check=chess.square_name(b.king(b.turn)) if b.is_check() else '',legal=[m.uci() for m in b.legal_moves])
def details(i):
    r=get(i);game=next(readpgn(r['pgn']));b=game.board();line=[dict(boarddata(b),comment=game.comment,san='',uci='')]
    values={a[0]:json.loads(a[1]) for a in db.execute('select fen,score from analysis where id=?',(i,))}
    for node in game.mainline():
        uci=node.move.uci();san=b.san(node.move)
        alternatives=[b.san(v.move) for v in node.parent.variations[1:]]
        b.push(node.move)
        line.append(dict(boarddata(b),uci=uci,san=san,comment=node.comment,clock=node.clock(),nags=sorted(node.nags),alternatives=alternatives))
    for item in line:item['eval']=values.get(item['fen'])
    return dict(id=i,states=line,pgn=export_dates(r['pgn']),original=r['original'],rev=r['rev'],edits=db.execute('select count(*) from edits where id=?',(i,)).fetchone()[0],variant=b.chess960)
def edit(d):
    i=d['id'];r=get(i)
    if capture.active and capture.gid==i:raise ValueError('Stop recording before changing this score.')
    if r['rev']!=d.get('rev'):raise ValueError('The game changed. Reopen it before editing.')
    g=next(readpgn(r['pgn']));op=d['op'];idx=int(d.get('at',0))
    if op=='restore':g=next(readpgn(r['original']))
    elif op=='undo':
        old=db.execute('select rowid,pgn from edits where id=? order by rowid desc limit 1',(i,)).fetchone()
        if not old:raise ValueError('No edits to undo')
        g=next(readpgn(old['pgn']))
        with db:db.execute('delete from edits where rowid=?',(old['rowid'],))
    elif op=='headers':
        for k,v in d['headers'].items():
            if k in ['White','Black','Date','Round','Event','Site','WhiteElo','BlackElo','Result','TimeControl','Termination']:
                if k=='Date':
                    v=pgn_date(v.strip())
                    previous=g.headers.get('Date','')
                    if not v or v=='?':v='????.??.??'
                    if v!=previous:
                        try:
                            if not re.fullmatch(r'[\d?]{4}\.[\d?]{2}\.[\d?]{2}',v):raise ValueError
                            if '?' not in v:dt.date.fromisoformat(v.replace('.','-'))
                        except ValueError:
                            raise ValueError('Enter a valid date as YYYY-MM-DD or leave it blank.') from None
                if k=='Result' and v not in ('*','1-0','0-1','1/2-1/2'):raise ValueError('Invalid result')
                g.headers[k]=re.sub(r'[\r\n"\\]','',v.strip())[:160] or ('????.??.??' if k=='Date' else '?')
        with db:db.execute('update games set collection=? where id=?',(d.get('folder','').strip()[:80],i))
    elif op=='pgn':
        lines=list(readpgn(d['pgn']))
        if len(lines)!=1:raise ValueError('Enter one PGN')
        g=lines[0]
    elif op=='note':
        n=nodeat(g,idx);n.comment=d['text'].replace('}','').strip()[:5000]
        if idx:n.nags=set([int(d['nag'])]) if d.get('nag') else set()
    elif op in ('play','trim','branch','study'):
        n=nodeat(g,idx);b=n.board()
        if op=='trim':n.variations=[]
        else:
            for token in d['moves']:
                mv=b.parse_san(token)
                if op in ('play','study'):n=n.add_main_variation(mv) if not n.has_variation(mv) else n.variation(mv);n.parent.promote_to_main(n)
                else:n=n.variation(mv) if n.has_variation(mv) else n.add_variation(mv)
                b.push(mv)
        if op=='study':
            n.variations=[]
            g.headers['Event']='Study · '+g.headers.get('Event','?')
            g.headers['Result']=result_of(n.board())
            g.headers['PlyCount']=str(len(list(g.mainline_moves())))
            return save(g,'Study',collection='Studies')
        if op!='branch':g.headers['Result']=result_of(g.end().board())
    else:raise ValueError('Unrecognized change')
    g.headers['PlyCount']=str(len(list(g.mainline_moves())))
    if result_of(g.end().board())!='*':g.headers['Result']=result_of(g.end().board())
    if op=='undo':
        with db:
            db.execute('update games set pgn=?,summary=?,fingerprint=?,rev=rev+1 where id=?',(pgn(g),json.dumps(short(g,json.loads(r['summary'])['source'])),digest(g),i))
    else:save(g,json.loads(r['summary'])['source'],i,manual=True)
    return details(i)
def ports():
    out=[]
    try:
        from serial.tools import list_ports
        available=list_ports.comports()
    except Exception:
        if sys.platform!='darwin':raise
        available=[]
    for p in available:
        if 'incoming-port' in p.device.lower() or 'debug-console' in p.device.lower():continue
        out.append(dict(path=p.device,label=str(p.description or p.device),hardware=str(p.hwid or ''),dgt='dgt' in (p.device+str(p.description)+str(p.manufacturer)).lower()))
    if sys.platform=='darwin':
        for p in Path('/dev').glob('cu.*'):
            if re.search(r'usb(modem|serial)|dgt',p.name,re.I) and not any(a['path']==str(p) for a in out):out.append(dict(path=str(p),label=p.name,dgt='dgt' in p.name.lower()))
    return sorted(out,key=lambda p:not p['dgt'])
def rawfile(ext):
    return RAW/(dt.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)+ext)
def session_rows(ids):
    with lock:
        rows=[get(i) for i in dict.fromkeys(ids)]
        if any(row['trash'] or (capture.active and capture.gid==row['id']) for row in rows):
            raise ValueError('Choose finished games outside Trash.')
        return rows

def replay_session(path,ids):
    """Associate only this recording's PGNs. Never overwrite or restore edited games."""
    if not ids or not path.is_file() or path.is_symlink():return ids
    raw=path.read_text(encoding='utf8')
    records=list(events(raw))
    if any(isinstance(item,dict) for item in records):return ids  # resumed game
    with lock:
        rows=[get(i) for i in ids]
        remaining=[(r,digest(next(readpgn(r['original'])))) for r in rows]
        ordered=[]
        for g in recover(records,keep_short=True):
            key=digest(g)
            match=next((pair for pair in remaining if pair[1]==key),None)
            if match:
                remaining.remove(match)
                r=match[0]
                if r['trash']:continue
                ordered.append(r['id'])
                if r['pgn']==r['original'] and 'FirstMoveAt' not in r['pgn']:
                    # Backfill sensor times in the display only. Preserve the original PGN.
                    view=short(next(readpgn(r['pgn'])),json.loads(r['summary'])['source'])
                    for tag in ('FirstMoveAt','LastMoveAt'):
                        if tag in g.headers:view['h'][tag]=g.headers[tag]
                    with db:db.execute('update games set summary=? where id=?',(json.dumps(view),r['id']))
            elif 'New game inferred' in g.variation(0).comment:
                i=save(g,'Capture log')
                (SCORES/(path.stem+'-'+str(i)+'.pgn')).write_text(pgn(g)+'\n',encoding='utf8')
                ordered.append(i)
        return ordered+[r['id'] for r,key in remaining if not r['trash']]

def finish_session(ids, directory=None):
    ids=list(dict.fromkeys(ids))
    with lock:
        rows=[get(i) for i in ids]
        rows=[r for r in rows if not r['trash'] and json.loads(r['summary'])['count']]
        if not rows:return None
    bundle=sessions.package(directory or HOME/'Sessions'/stamp()[:10],rows)
    with lock,db:
        db.execute('insert or replace into config values(?,?)',('lastSession',json.dumps([r['id'] for r in rows])))
    return bundle

def replay_day(date):
    """Upgrade only local live captures for the requested date, never undated memory."""
    day=dt.date.fromisoformat(date)
    ids=[]
    for path in sorted(RAW.glob(day.strftime('%Y%m%d')+'-*.jsonl')):
        known=sorted(int(file.stem.split('-')[-1]) for file in SCORES.glob(path.stem+'-*.pgn')
                     if file.stem.split('-')[-1].isdigit())
        if known:
            try:ids.extend(replay_session(path,known))
            except (ValueError, OSError, StopIteration) as ex:
                print('Kept saved games. Could not replay',path.name,str(ex))
    for item in reversed(listing()):
        if (not item['trash'] and item['count'] and item['source']=='Live USB / BT'
            and pgn_date(item['h'].get('Date',''))==day.strftime('%Y.%m.%d')):ids.append(item['id'])
    return list(dict.fromkeys(ids))

class Capture:
    def __init__(self):
        self.active=False;self.gid=None;self.state={'status':'Disconnected','total':0,'board':None,'games':[]}
        self.stop=threading.Event();self.mem=threading.Event();self.worker=None
    def start(self,d):
        with lock:
            self._start(d)
    def _start(self,d):
        if self.active:raise ValueError('Already recording')
        name=d['port']
        device=next((item for item in ports() if item['path']==name),None)
        if not device:raise ValueError('Refresh ports and select the DGT board.')
        if d.get('automatic') and (device!=watch.device or watch.blocked):raise ValueError('Board changed')
        d['device']=device
        if watch.device==device:watch.blocked=True
        if d.get('resume'):
            r=d['resume']
            with lock:
                row=get(r['id'])
                if row['rev']!=r['rev']:raise ValueError('Reopen the game before continuing.')
                g=next(readpgn(row['pgn']))
            node=nodeat(g,r['at'])
            node.variations=[]
            if node.board().is_game_over():raise ValueError('Select a position before the game ended.')
            d['resume']=g
        self.stop.clear();self.mem.clear();self.gid=None
        self.state=dict(automatic=bool(d.get('automatic')),memoryOnly=bool(d.get('memoryOnly')),status='Opening board…',port=name,total=0,games=[],log=[],memory='',board=None,clock=None,raw=None,notice='',battery=None)
        self.labels=d.setdefault('labels',{});self.nextlabels=None;self.state['labels']=self.labels;self.active=True
        self.worker=threading.Thread(target=self.run,args=(d,),daemon=True);self.worker.start()
    def run(self,d):
        f=Follower(d.get('labels'));st=self.state;data=bytearray();fp=rawfile('.jsonl');st['raw']=fp.name;awake=None
        resume=d.get('resume')
        def msg(txt):
            st['log']=[stamp()[11:19]+'   '+txt]+st['log'][:59]
        def update(game):
            if not game.variations and self.gid is None:return
            self.gid=save(game,'Live USB / BT',self.gid)
            score=SCORES/(fp.stem+'-'+str(self.gid)+'.pgn')
            try:
                pending=score.with_suffix('.tmp')
                pending.write_text(pgn(game)+'\n',encoding='utf8')
                pending.replace(score)
            except OSError as ex:msg('Library saved. Extra PGN copy failed. '+str(ex))
            if self.gid not in st['games']:st['games']=st['games']+[self.gid]
            st['uci']=game.end().move.uci() if game.variations else '';st['total']=len(list(game.mainline_moves()));st['gid']=self.gid;st['lastMove']=game.end().san() if game.variations else ''
        try:
            if sys.platform=='darwin':
                try:awake=subprocess.Popen(['/usr/bin/caffeinate','-i','-w',str(os.getpid())])
                except OSError:msg('Keep the Mac awake during recording.')
            with serial.Serial(d['port'],9600,timeout=.035,write_timeout=1,**({} if os.name=='nt' else {'exclusive':True})) as port,fp.open('x',encoding='utf8',buffering=1) as file:
                def log(kind,**kv):file.write(json.dumps(dict(time=stamp(),kind=kind,**kv))+'\n')
                begin=time.monotonic();last=begin;poll=0;timer=0;pending=0;prev=None;verified=False;grid=None;gap=0
                st['status']='Checking board…'
                if d.get('memory') or st['memoryOnly']:self.mem.set()
                while not self.stop.is_set():
                    now=time.monotonic()
                    if pending and now-pending>22:
                        pending=0;data.clear();st['memory']='Incomplete reply. Try again.';msg(st['memory'])
                        if st['memoryOnly']:raise IOError(st['memory'])
                    if not pending and now-last>9:raise IOError('No board response. Check the connection and close other DGT software.')
                    if verified and self.mem.is_set() and not pending:
                        self.mem.clear();port.write(b'\x49');pending=now;st['memory']='Reading board memory…'
                    if not pending and now>=poll:
                        port.write(b'\x42');poll=now+(.17 if verified else .75)
                        if verified and now>=timer:
                            port.write(b'\x41');timer=now+1
                    data.extend(port.read(min(16384,max(1,port.in_waiting))))
                    for packet in frames(data):
                        tag,body=packet[0],packet[3:]
                        if tag==0x8f:
                            pending=0;last=time.monotonic();rawfile('.bin').write_bytes(body)
                            log('history',bytes=len(body))
                            try:
                                report=ingest(list(recover(history(body))),'Board memory')
                                st['memory']=str(len(report['added']))+' added · '+str(report['duplicates'])+' already saved';msg(st['memory'])
                                st['imported']=report['added']
                                st['previous']=report['existing']
                            except Exception as ex:st['memory']=str(ex);msg(str(ex))
                            if st['memoryOnly']:self.stop.set()
                            continue
                        if tag==0x8d:
                            clock=decodeclock(body)
                            if clock and clock!=st['clock']:st['clock']=clock;log('clock',seconds=clock)
                            continue
                        if tag==0xa0 and body:st['battery']=body[0] if body[0]<=100 else None
                        if tag==0x86 and len(body)==64:
                            grid=bytearray(body);last=time.monotonic()
                            if not verified:
                                verified=True;msg('Board recognized');port.write(bytes([0x4d,0x45,0x4c]))
                                if d.get('remember') and not st['memoryOnly']:
                                    watch.save(d['device'])
                                st['status']='Reading memory' if st['memoryOnly'] else 'Recording'
                        elif tag==0x8e and len(body)==2 and grid is not None and body[0]<64:
                            grid[body[0]]=body[1]
                        else:
                            if tag==0x91:st['serial']=body.decode('ascii','replace').strip('\x00')
                            if tag==0x93 and len(body)==2:st['version']='.'.join(map(str,body))
                            log('packet',hex=packet.hex());continue
                        current=''.join(PIECES[v] if v<len(PIECES) else '?' for v in grid)
                        if current!=prev:
                            prev=current;at=stamp();log('position',placement=fen(current));st['board']=current
                            if st['memoryOnly']:continue
                            if resume is not None:
                                board=resume.end().board()
                                target=position(board)
                                if current not in (target,target[::-1]):
                                    st['notice']='Set the pieces to the selected position before playing. Waiting for '+fen(target)
                                    continue
                                f.begin(518,current!=target,at,board)
                                f.times=[n.clock() for n in resume.mainline()]
                                log('resume',pgn=pgn(resume),flip=f.flip)
                                f.notice='Position matched. Continue playing.'
                                msg(f.notice)
                                st['notice']=f.notice;st['flip']=f.flip;st['total']=len(f.times)
                                resume=None
                                continue
                            for game,why in f.ingest(current,at,st.get('clock')):
                                if why=='close':
                                    update(game);self.gid=None;st['gid']=None;st['total']=0;st['lastMove']='';st['uci']='';msg('New setup')
                                    if self.nextlabels is not None:f.labels=self.nextlabels;self.labels=f.labels;self.nextlabels=None;st['labels']=self.labels
                                else:
                                    update(game)
                                    msg(str(st['total'])+' · '+(game.end().san() if game.end()!=game else 'Start')+' · '+f.notice)
                            st['notice']=f.notice;st['flip']=f.flip
                            st['repeated']=bool(f.board and f.board.is_repetition(3))
                            st['mismatch']=False;gap=time.monotonic() if f.pending else 0
                        elif gap and time.monotonic()-gap>2.5 and not st['mismatch']:
                            st['mismatch']=True;msg('Unmatched placement · check the pieces')
                log('end');st['status']=('Memory read' if st['memoryOnly'] and 'imported' in st else 'Stopped' if st['memoryOnly'] else 'Saved' if verified else 'Stopped')
        except Exception as ex:st['status']='Disconnected';st['error']=str(ex);msg(str(ex))
        finally:
            try:
                if f.board and f.board.move_stack and self.gid:update(f.game())
                if st['games']:
                    st['games']=replay_session(fp,st['games'])
                ids=st['games'] or st.get('imported',[])
                if ids:
                    bundle=finish_session(ids)
                    if bundle:st['bundle']=str(bundle)
            except Exception as ex:
                st['error']='Check the saved scores. '+str(ex)
                st['status']='Review needed'
                msg(st['error'])
            finally:
                self.active=False
                if awake and awake.poll() is None:awake.terminate()
capture=Capture()

class AutoRecord:
    """Only reopen an explicitly selected and verified device, once per attachment."""
    def __init__(self):
        row=db.execute("SELECT v FROM config WHERE k='autoDevice'").fetchone()
        self.device=json.loads(row[0]) if row else None
        self.blocked=False
        self.exit=threading.Event()

    def save(self,device):
        with lock,db:
            self.device=device
            self.blocked=bool(device)
            db.execute("INSERT OR REPLACE INTO config VALUES ('autoDevice',?)",(json.dumps(device),))

    def tick(self):
        device=self.device
        if not device or capture.active:return
        if device not in ports():
            self.blocked=False
        elif not self.blocked:
            capture.start(dict(port=device['path'],automatic=True,labels={}))

    def run(self):
        while not self.exit.is_set():
            try:self.tick()
            except Exception:pass
            self.exit.wait(1.5)

watch=AutoRecord()

def importing(name,blob):
    ext=Path(name).suffix.lower()
    if ext not in ('.jsonl','.bin','.json','.pgn','.txt','.epgn','.zip'):raise ValueError('Choose a PGN, memory dump, recording log or LiveChess JSON.')
    rawfile(ext).write_bytes(blob)
    if ext=='.zip':
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            items=[n for n in z.namelist() if n.lower().endswith('.pgn') and 'originals/' not in n.lower() and not n.startswith('__MACOSX')]
            if not items:items=[n for n in z.namelist() if n.endswith('-pcr.json')]
            if not items:raise ValueError('Archive has no PGN or LiveChess game records.')
            if len(items)>1500 or sum(z.getinfo(n).file_size for n in items)>24000000:raise ValueError('Archive is too large')
            games=[]
            for n in items:
                text=z.read(n).decode('utf-8-sig')
                games.extend(legacy(text) if n.endswith('.json') else readpgn(text))
            src='LiveChess' if items[0].endswith('.json') else 'PGN archive'
    elif ext=='.bin':games=list(recover(history(blob)));src='Board memory'
    elif ext=='.jsonl':games=list(recover(events(blob.decode('utf-8-sig'))));src='Capture log'
    elif ext=='.json':games=list(legacy(blob.decode('utf-8-sig')));src='LiveChess'
    else:games=list(readpgn(blob.decode('utf-8-sig')));src='PGN'
    if not games or not any(g.variations or 'FEN' in g.headers for g in games):raise ValueError('No playable games found. Original retained in captures.')
    return ingest(games,src)
def exportzip():
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w',zipfile.ZIP_DEFLATED) as z:
        with lock:
            z.writestr('Games.pgn','\n\n'.join(r[0] for r in db.execute('select pgn from games where trash=0')))
            z.writestr('Originals/Scores.pgn','\n\n'.join(r[0] for r in db.execute('select original from games')))
            z.writestr('Index.json',json.dumps(listing(),indent=2))
            z.writestr('Library.sql','\n'.join(db.iterdump()))
        for score in SCORES.glob('*.pgn'):
            if not score.is_symlink():z.write(score,'Originals/Recorded games/'+score.name)
        for path in RAW.iterdir():
            if path.is_file() and not path.is_symlink() and path.suffix!='.zip':z.write(path,'Originals/'+path.name)
    return data.getvalue()
studies = Studies()

def shared_score(row, names):
    """Rebuild only the played line. Preserve the starting position and rules."""
    source = next(readpgn(row['pgn']))
    if not source.variations:
        raise ValueError('Record at least one move before exporting.')
    safe = chess.pgn.Game.from_board(source.end().board())
    h = safe.headers
    h['Result'] = source.headers['Result']
    h['Event'] = 'Over the board'
    for side in ('White', 'Black'):
        value = source.headers.get(side, '?') if names else '?'
        h[side] = re.sub(r'["\\\x00-\x1f]', '', value).strip()[:100] if value != '?' else side
    return pgn(safe)

def review_api(k, d):
    if k == 'li-start':
        return dict(url=studies.start(httpd.address))
    if k == 'li-status':
        return studies.status()
    if k == 'li-disconnect':
        studies.disconnect()
        return studies.status()
    if k == 'li-refresh':
        return studies.refresh()
    if k == 'li-create':
        with studies.guard:
            if not studies.username or studies.username != d.get('user'):
                raise ValueError('Check the connected account.')
            sid = studies.create(d['name'])
            return dict(studies.status(), created=sid)
    with lock:
        row = get(d['id'])
        if row['trash'] or row['rev'] != d['rev']:
            raise ValueError('Reopen this game to use the latest score.')
        if capture.active and capture.gid == row['id']:
            raise ValueError('Stop recording this game first.')
        if k == 'share':
            return dict(anonymous=shared_score(row,False), named=shared_score(row,True))
    if k != 'li-upload':
        raise ValueError('Unknown operation')
    text = shared_score(row, d.get('names') is True)
    if text != d.get('preview'):
        raise ValueError('Preview changed. Reopen the game before sending.')
    with studies.guard:
        sid = d['study']
        if not studies.username or d.get('user') != studies.username or sid not in studies.studies:
            raise ValueError('Check your account and choose a study.')
        bodyhash = hashlib.sha256(text.encode()).hexdigest()
        key = (row['id'], studies.username, sid, bodyhash)
        with lock:
            previous = db.execute('SELECT url FROM chapters WHERE game=? AND account=? AND study=? AND body=?', key).fetchone()
            if previous:
                return dict(url=previous[0], existing=True)
        board = next(readpgn(text))
        label = board.headers['White'] + ' vs ' + board.headers['Black'] + ' · ' + board.headers['Result']
        link = studies.upload(sid, text, label, board.board().chess960)
        with lock,db:
            db.execute('INSERT INTO chapters VALUES (?,?,?,?,?)', (*key,link))
        return dict(url=link, existing=False)

def timeline_api(k,d):
    if k=='timeline-recordings':
        return timeline.recordings(RAW)
    if k in ('timeline-frames','timeline-clip'):
        rows=timeline.samples(RAW,d['name'])
        if k=='timeline-frames':
            return dict(frames=[dict(board=s,time=t,setup=timeline.setup(s)) for s,t,_,_ in rows],
                        ranges=timeline.estimates(rows))
        return timeline.clip(rows,d['first'],d['last'],d.get('fen'),d.get('flip',False),d.get('estimated',False),d.get('inferred',False))
    with lock:
        if k=='timeline-load':
            rows=session_rows(d['ids'])
            return [timeline.section(next(readpgn(r['pgn'])),r['id'],r['rev']) for r in rows]
        if k=='timeline-preview':
            return timeline.build(d['parts'],get)[1]
        if k!='timeline-save':
            raise ValueError('Unknown timeline action.')
        if capture.active:
            raise ValueError('Finish recording before saving edits.')
        ids=timeline.store(d['parts'],get,db,pgn,short,digest,stamp)
        rows=[get(i) for i in ids]
    try:
        sessions.package(HOME/'Sessions'/stamp()[:10],rows)
        return dict(ids=ids)
    except (ValueError,OSError) as ex:
        return dict(ids=ids,warning='Games saved. ZIP export failed. '+str(ex))

def api(k,d):
    if k.startswith('timeline-'):return timeline_api(k,d)
    if k=='share' or k.startswith('li-'):return review_api(k,d)
    if k=='tabs':
        rows=session_rows(d['ids'])
        return dict(browser=sessions.open_tabs(rows),count=len(rows))
    if k=='packet':
        rows=session_rows(d['ids'])
        bundle=sessions.package(HOME/'Sessions'/stamp()[:10],rows)
        if not bundle:raise ValueError('No games selected.')
        if sys.platform=='darwin':subprocess.Popen(['/usr/bin/open','-R',str(bundle)])
        return dict(path=str(bundle))
    if k=='swaplive':
        if not capture.active:raise ValueError('Connect a board first')
        r=dict(capture.nextlabels or capture.labels)
        r['White'],r['Black']=r.get('Black',''),r.get('White','')
        capture.nextlabels=r;return {}
    if k=='forget':
        watch.save(None)
        return {}
    if k=='ports':return ports()
    if k=='record':capture.start(d);return {'ok':True}
    if k=='status':return dict(capture.state,active=capture.active)
    if k=='stop':
        capture.stop.set()
        if capture.worker:capture.worker.join(timeout=4)
        return dict(capture.state,active=capture.active)
    if k=='memory':
        if not capture.active:raise ValueError('Connect a board first.')
        capture.mem.set();return {}
    if k=='import':return importing(d['name'],base64.b64decode(d['data']) if 'data' in d else d['text'].encode())
    if k=='line':
        b=chess.Board(d['fen'],chess960=d.get('variant',False));sans=[]
        for token in d['moves']:
            mv=b.parse_san(token);sans.append(b.san(mv));b.push(mv)
        return dict(boarddata(b),sans=sans)
    with lock:
        if k=='library':return listing()
        if k=='settings':
            with db:
                for key in ('speed','depth','colors','last','players','target','bookmarks','study'):
                    if key in d:db.execute('insert or replace into config values(?,?)',(key,json.dumps(d[key])))
            return {k:json.loads(v) for k,v in db.execute("select k,v from config where k!='firstRun'")}
        if k=='files':
            if sys.platform=='darwin':subprocess.Popen(['/usr/bin/open',str(HOME)])
            else:return {'path':str(HOME)}
            return {}
        if k=='new':
            if 'index' in d and d['index']!=None:b=chess.Board.from_chess960_pos(int(d['index']))
            else:b=chess.Board(d.get('fen') or chess.STARTING_FEN)
            if not b.is_valid():raise ValueError('That position is not valid.')
            return save(makegame(b,dict(Event='Analysis',Date=stamp()[:10].replace('-','.'),Result='*')),'Manual')
        i=d.get('id')
        if k=='game':return details(i)
        if k=='edit':return edit(d)
        if k=='export':return '\n\n'.join(export_dates(get(n)['pgn']) for n in d['ids'])+'\n'
        if k=='score':
            with db:db.execute('insert or replace into analysis values(?,?,?)',(i,d['fen'],json.dumps(d['score'])))
            return {}
        if k in ('star','trash','collection'):
            if k=='trash' and capture.active and capture.gid in d['ids']:raise ValueError('Stop recording first.')
            with db:db.executemany('update games set '+k+'=? where id=?',[(d['value'],x) for x in d['ids']])
            return {}
        if k=='quit':
            if capture.active:raise ValueError('Stop recording first.')
            threading.Thread(target=httpd.shutdown,daemon=True).start();return {}
    raise ValueError('Unknown request')
TOKEN=secrets.token_hex(20)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def sendbody(self,content,kind='application/json',status=200):
        if kind=='application/json':content=json.dumps(content).encode()
        self.send_response(status);self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(len(content)));self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; worker-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(content)
    def valid(self):return self.headers.get('Host')==self.server.address
    def do_GET(self):
        if not self.valid():return self.send_error(403)
        path=urlsplit(self.path).path[1:] or 'index.html'
        if path=='lichess/callback':
            try:
                studies.finish(urlsplit(self.path).query)
                message='Connected to Lichess. Return to Relay to choose a study. No game has been sent.'
            except ValueError as ex:
                message=str(ex)
            import html
            page='<!doctype html><meta charset="utf-8"><title>Relay</title><body style="margin:12%;font:18px/1.6 system-ui;background:#f7f7f3;color:#16392f"><h1>Relay</h1><p>'+html.escape(message)+'</p><p>You can close this tab.</p></body>'
            return self.sendbody(page.encode(),'text/html; charset=utf-8')
        if '/' in path or '\\' in path or path.startswith('.') or not (ROOT/'web'/path).is_file():return self.send_error(404)
        raw=(ROOT/'web'/path).read_bytes()
        if path=='index.html':raw=raw.replace(b'PLACEHOLDER_TOKEN',TOKEN.encode())
        self.sendbody(raw,{'.js':'text/javascript','.wasm':'application/wasm','.woff2':'font/woff2','.svg':'image/svg+xml','.html':'text/html; charset=utf-8','.css':'text/css'}.get(Path(path).suffix,'application/octet-stream'))
    def do_POST(self):
        if not self.valid() or self.headers.get('X-Relay')!=TOKEN or self.headers.get('Origin','http://'+self.server.address)!='http://'+self.server.address:return self.send_error(403)
        try:
            ln=int(self.headers.get('Content-Length',0))
            if not 0<ln<35000000:raise ValueError('Please import less than 24 MB at a time')
            d=json.loads(self.rfile.read(ln))
            if self.path=='/backup':return self.sendbody(exportzip(),'application/zip')
            self.sendbody(api(self.path[1:],d))
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as e:self.sendbody(dict(error=str(e) or type(e).__name__),'application/json',400)
def serve():
    global httpd
    httpd=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    httpd.address='127.0.0.1:'+str(httpd.server_port)
    url='http://'+httpd.address
    if '--desktop' in sys.argv:
        import fcntl
        instance=(HOME/'desktop.lock').open('a')
        fcntl.flock(instance,fcntl.LOCK_EX|fcntl.LOCK_NB)
        def lifecycle():
            # Wait for the window to load before connecting to a board.
            try:
                if os.read(0,1)==b'R':
                    threading.Thread(target=watch.run,daemon=True).start()
                    os.read(0,1)
            finally:
                httpd.shutdown()
        threading.Thread(target=lifecycle,daemon=True).start()
        print(url,flush=True)
    else:
        print('Relay is running at '+url+'\nPress Control-C to quit.',flush=True)
        threading.Thread(target=watch.run,daemon=True).start()
    try:httpd.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        watch.exit.set()
        capture.stop.set()
        if capture.worker:capture.worker.join(5)
        httpd.server_close()
if __name__=='__main__':serve()
