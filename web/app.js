'use strict';
const $=id=>document.getElementById(id),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),html=(id,s)=>{if($(id))$(id).innerHTML=s},val=id=>$(id)?.value?.trim()||'',ico=k=>'<svg aria-hidden="true" class="ico" viewBox="0 0 24 24">'+(icons[k]||icons.circle)+'</svg>';
const button=(a,l,k='',c='',p='')=>'<button class="btn '+c+'" data-act="'+a+'" '+p+'>'+(k?ico(k):'')+'<span>'+esc(l)+'</span></button>',ib=(a,k,l,c='',p='')=>'<button class="icon '+c+'" data-act="'+a+'" title="'+esc(l)+'" aria-label="'+esc(l)+'" '+p+'>'+ico(k)+'</button>';
const field=(id,l,v='',p='')=>'<label>'+l+'<input id="'+id+'" value="'+esc(v)+'" placeholder="'+esc(p)+'"></label>';
const opts=(arr,v)=>arr.map(([id,t])=>'<option value="'+esc(id)+'" '+(v==id?'selected':'')+'>'+esc(t)+'</option>').join('');
const drop=(id,l,arr,v)=>'<label>'+l+'<select id="'+id+'">'+opts(arr,v)+'</select></label>';
const hdr=()=>list.find(x=>x.id==game?.id),title=(h,c)=>h[c]&&h[c]!='?'?h[c]:c,day=d=>/^\d{4}\.\?\?\.\?\?$/.test(d)?d.slice(0,4):!d||d.includes('?')?'Undated':new Date(d.replaceAll('.','-')+'T12:00').toLocaleDateString('en-US',{year:'numeric',month:'short',day:'numeric'}),result=r=>({'1-0':'1–0','0-1':'0–1','1/2-1/2':'½–½'}[r]||'Open');
const nag=['','!','?','!!','??','!?','?!'],results=[['*','Unfinished'],['1-0','White wins'],['0-1','Black wins'],['1/2-1/2','Draw']];
const token=document.querySelector('meta[name=relay]').content;
let prefs={},recentTimer
function remember(){
 if(!game)return
 clearTimeout(recentTimer)
 const last={id:game.id,at,flipped}
 recentTimer=setTimeout(()=>api('settings',{last}).catch(()=>{}),250)
}
let list=[],game,at=0,sel='',flipped=false,timer,tab='Moves',page='review',filter='all',folder='',active=false,live={},lastLive='',selected=new Set(),search='',filterResult='',worker,job,mode='neutral',pendingPV=null,closed=false,sort='default',boardSize,engineOn=true;
async function api(k,data={}){
 let r=await fetch('/'+k,{method:'POST',headers:{'Content-Type':'application/json','X-Relay':token},body:JSON.stringify(data)});
 if(!r.ok){const er=await r.text();let msg;try{msg=JSON.parse(er).error}catch{}throw Error(msg||'Request failed. Reopen Relay.')}
 return k==='backup'?r.blob():r.json()
}
let toastid;function toast(t){clearTimeout(toastid);$('toast').textContent=t;$('toast').style.display='block';toastid=setTimeout(()=>$('toast').style.display='none',4200)}
function fail(e){console.error(e);let s=e.message||String(e);if($('modal').open&&$('err'))$('err').textContent=s;else toast(s)}
window.addEventListener('unhandledrejection',e=>fail(e.reason));
function close(){if($('modal').open)$('modal').close()}
function modal(t,s,footer='',wide=false){pause();let d=$('modal');d.className=wide?'wide':'';d.innerHTML='<div class="spread dialoghead"><h2>'+esc(t)+'</h2>'+ib('close','x','Close')+'</div>'+s+'<div id="err" class="err" role="alert"></div>'+(footer?'<div class="foot">'+footer+'</div>':'');if(!d.open)d.showModal()}
function download(name,body){let a=document.createElement('a');a.href=URL.createObjectURL(body instanceof Blob?body:new Blob([body],{type:'text/plain;charset=utf-8'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000)}
async function copy(t){try{await navigator.clipboard.writeText(t);toast('Copied to clipboard')}catch{modal('Copy text','<textarea readonly rows="12">'+esc(t)+'</textarea>')}}
function nav(a,k,title,n,yes){return '<button class="nav '+(yes?'active':'')+'" data-act="'+a+'">'+ico(k)+'<span class="clip">'+esc(title)+'</span>'+(n!=null?'<small>'+n+'</small>':'')+'</button>'}
function folders(){return [...new Set(list.filter(r=>!r.trash).map(r=>r.collection).filter(Boolean))]}
function sidebar(){
 const items=list.filter(r=>!r.trash),n=key=>items.filter(r=>r[key]).length
 html('side','<div class="brand"><img src="/mark.svg" alt=""><div><b>Relay</b><span>WRIGHTEC</span></div></div>'+nav('connect','plus',active?'View recording':'New recording',null,false).replace('class="nav ','class="nav new ')+
 nav('review','chess-knight','Game review',null,page==='review')+nav('lib','library','All games',items.length,page==='library'&&filter==='all')+nav('live','radio','Live board',active?'<i class="dot live"></i>':null,page==='live')+
 '<div class="sbreak"></div><div class="tag">Library</div>'+nav('favorites','star','Favorites',n('star'),page==='library'&&filter==='favorites')+nav('attention','flag','Needs review',n('review'),page==='library'&&filter==='attention')+nav('trash','trash','Trash',list.filter(r=>r.trash).length,page==='library'&&filter==='trash')+
 '<div class="tag">Collections</div>'+folders().map((f,i)=>nav('folder-'+i,'folder-open',f,items.filter(x=>x.collection===f).length,page==='library'&&filter==='folder'&&folder===f)).join('')+
 '<div class="spacer"></div><button class="nav device" data-act="connect">'+ico('cable')+'<span><strong>'+(active?'DGT board':'Connect board')+'</strong><small>'+esc(active?live.status||'Connecting…':'USB or Bluetooth')+'</small></span>'+(active?'<i class="dot live"></i>':ico('chevron-right'))+'</button>'+nav('prefs','settings-2','Settings',null,false))
}
function header(t,sub,tools){
 html('top','<div class="row">'+ib('menu','menu','Menu','mobile')+'<div><h1>'+esc(t)+'</h1><div class="subtitle">'+esc(sub)+'</div></div></div><div class="row">'+tools+'</div>')
}
function go(p){pause();document.body.classList.remove('menu','focus');page=p;sel='';sidebar();window.scrollTo(0,0)}
async function refresh(){list=await api('library');sidebar()}
const files='abcdefgh',coord=i=>files[i%8]+(8-Math.floor(i/8));
function board(s,flip,pick='',interactive=true){
 let h='',mv=s.uci||'',legal=s.legal||[]
 for(let j=0;j<64;j++){
  let i=flip?63-j:j,c=coord(i),p=s.board[i],dark=(Math.floor(i/8)+i%8)%2,ok=pick&&legal.some(m=>m.slice(0,4)===pick+c)
  h+='<button class="sq '+(dark?'dark ':'')+([mv.slice(0,2),mv.slice(2,4)].includes(c)?'last ':'')+(pick===c?'sel ':'')+(ok?(p==='.'?'legal ':'legal cap '):'')+(s.check===c?'check ':'')+'" tabindex="-1" aria-label="'+c+' '+esc(p)+'" '+(interactive?'data-square="'+c+'"':'disabled')+'>'
  if(j%8===0)h+='<b>'+c[1]+'</b>'
  if(j>=56)h+='<b class="file">'+c[0]+'</b>'
  if(/[prnbqk]/i.test(p))h+='<img draggable="false" src="/'+(p===p.toUpperCase()?'w':'b')+p.toLowerCase()+'.svg" alt="">'
  h+='</button>'
 }
 return h
}
function duration(v){if(v==null)return '';v=Math.round(v);return (v>=3600?Math.floor(v/3600)+':':'')+String(Math.floor(v/60)%60).padStart(2,'0')+':'+String(v%60).padStart(2,'0')}
function player(white,s,clock=null,meta=hdr()?.h||{}){
 let side=white?'White':'Black',name=title(meta,side),initials=name.split(/\s+/).map(v=>v[0]).slice(0,2).join('').toUpperCase(),score=meta.Result==='1/2-1/2'?'½':meta.Result?.includes('-')?meta.Result[white?0:2]:''
 return '<div class="player"><span class="avatar '+(white?'white':'')+'">'+esc(initials)+'</span><strong class="clip">'+esc(name)+'</strong><small>'+esc(meta[side+'Elo']||'')+'</small>'+(s.turn===(white?'w':'b')&&s.legal?.length?'<i class="turn"></i>':'')+'<span class="grow"></span>'+(clock!=null?'<span class="clock '+(white?'':'dark')+'">'+duration(clock)+'</span>':'')+'<div class="score">'+esc(score)+'</div></div>'
}
function state(){return game.states[at]}
function paint(){
 if(page!='review'||!game)return
 let s=state(),clock={};for(let v of game.states.slice(0,at+1))if(v.clock!=null)clock[v.turn==='w'?'b':'w']=v.clock
 html('above',player(flipped,s,clock[flipped?'w':'b']));html('below',player(!flipped,s,clock[flipped?'b':'w']))
 html('chess',board(s,flipped,sel))
 html('controls',ib('flip','repeat-2','Flip board (F)')+'<div class="row">'+ib('first','chevrons-left','Starting position (Home)')+ib('prev','chevron-left','Previous move (←)')+ib('play',timer?'pause':'play',timer?'Pause':'Replay (Space)','play')+ib('next','chevron-right','Next move (→)')+ib('end','chevrons-right','Last move (End)')+'</div>'+ib('focus',document.body.classList.contains('focus')?'minimize-2':'maximize-2','Focus mode (Esc to exit)'))
}
function showTab(){
 let o=hdr(),h=o.h,s=state()
 html('panelhead','<div class="spread"><div class="tag clip">'+esc(h.Event)+' &nbsp; · &nbsp; '+esc(h.Round==='?'?'Game '+o.id:'Round '+h.Round)+'</div><div class="row">'+ib('starone','star','Favorite',o.star?'fav on':'fav')+ib('headers','pencil-line','Edit players and result')+ib('more','ellipsis','Game tools')+'</div></div><div class="spread"><h3>'+esc(o.condition||(o.review?'Partial recording':o.count?'Score sheet':'Starting position'))+'</h3><span class="badge '+(o.review?'warm':'green')+'">'+result(h.Result)+'</span></div>')
 html('tabs',['Moves','Notes','Game info'].map(t=>'<button class="'+(t===tab?'active':'')+'" data-act="tab" data-value="'+t+'">'+t+'</button>').join(''))
 let body=''
 if(tab==='Moves'){
  let r=-1,entries=[]
  for(let k=1;k<game.states.length;k++){
   const st=game.states[k],before=game.states[k-1]
   if(before.number!==r){r=before.number;entries.push([r,'<div></div>','<div></div>'])}
   let badge=st.comment.replace(/\[%clk [^\]]+\]/g,'').trim()?' •':''
   entries.at(-1)[before.turn==='w'?1:2]='<button id="p'+k+'" class="move '+(k===at?'current':'')+'" data-ply="'+k+'">'+esc(st.san+(nag[st.nags[0]]||'')+badge)+'<small>'+duration(st.clock)+'</small></button>'
  }
  if(o.review)body+='<button class="hint warn" data-act="lastnote">Review flagged changes &nbsp; →</button>'
  body+=entries.map(([i,w,b])=>'<div class="mv"><span>'+i+'.</span>'+w+b+'</div>').join('')||'<div class="empty">Move a piece on the board to start.</div>'
 }else if(tab==='Notes'){
   body='<div class="stack"><div class="spread"><b>'+esc(plyname(at))+'</b>'+button('note','Edit note','pencil-line','slim')+'</div>'+(s.comment?'<p class="note">'+esc(s.comment)+'</p>':'<small>No note at this position.</small>')+'<div class="tag">Game annotations</div>'
   body+=game.states.map((v,i)=>v.comment||v.nags?.length?'<button class="hint" style="text-align:left" data-ply="'+i+'">'+esc(plyname(i)+' '+(nag[v.nags?.[0]]||'')+' '+v.comment)+'</button>':'').join('')+'</div>'
 }else{
   body='<div class="stack">'+Object.entries(h).map(([k,v])=>'<div class="spread" style="word-break:break-word"><small>'+esc(k)+'</small><span>'+esc(v)+'</span></div>').join('')+button('headers','Edit game','pencil-line')+button('editpgn','Edit PGN','file-text')+button('copyfen','Copy current FEN','copy')+'</div>'
 }
 html('notation',body);scrollPly();enginePanel()
}
function scrollPly(){let e=$('p'+at),z=$('notation');if(e&&z){let h=e.getBoundingClientRect().top-z.getBoundingClientRect().top;if(h<8||h>z.clientHeight-40)z.scrollTop+=h-z.clientHeight*.42}else if(!at&&tab=='Moves'&&z)z.scrollTop=0}
function plyname(i){let b=game.states[i-1];return i?b.number+(b.turn==='w'?'. ':'... ')+game.states[i].san:'Starting position'}
function jump(i,auto=false){
 if(!auto)pause();sel='';let old=at;at=Math.min(game.states.length-1,Math.max(0,i));paint();remember()
 if(tab==='Moves'){$('p'+old)?.classList.remove('current');$('p'+at)?.classList.add('current');scrollPly();enginePanel()}else showTab()
}
function pause(){if(timer){clearInterval(timer);timer=null;paint()}}
function play(){if(timer)return pause();if(at===game.states.length-1)jump(0);timer=setInterval(()=>{if(at===game.states.length-1)pause();else jump(at+1,true)},Number(prefs.speed||900));paint()}
function layout(){let el=$('stage');if(el&&$('review'))$('review').style.setProperty('--review-h',Math.max(465,el.offsetHeight-8)+'px')}
window.addEventListener('resize',layout)
async function openGame(id,where,keep=false){
 if(!id)return library()
 if(game?.id!==id){stopEngine();flipped=false}
 let g=await api('game',{id});game=g
 at=Math.max(0,Math.min(g.states.length-1,where??g.states.length-1))
 if(!keep)tab='Moves'
 go('review');let o=hdr();if(!o)return library()
 header('Game review',day(o.h.Date)+'   ·   '+o.count+(o.count===1?' half-move':' half-moves'),button('import','Import','upload')+button('export','Export PGN','download','primary'))
 html('view','<div class="workspace"><div class="stage" id="stage"><div id="above"></div><div class="board" id="chess"></div><div id="below"></div><div id="controls" class="controls"></div></div><div class="panel review" id="review"><div class="panelhead" id="panelhead"></div><div class="tabs" id="tabs"></div><div id="notation"></div><div id="engine"></div></div></div>')
 remember();paint();layout();showTab();requestAnimationFrame(()=>{layout();scrollPly()})
}
async function modify(d,newat=at){
 let i=game.id;pause();stopEngine()
 let done=await api('edit',{id:i,rev:game.rev,at,...d});close();await refresh();await openGame(i,newat,true);toast('Game saved')
}
let moveTry
function chooseSquare(c){
 if(page!=='review')return
 pause();let s=state(),ms=s.legal.filter(m=>m.slice(0,4)==sel+c)
 if(!sel||!ms.length){sel=sel!==c&&s.legal.some(m=>m.startsWith(c))?c:'';paint();return}
 if(ms.length>1){modal('Promote pawn','<div class="stack">'+ms.map(m=>button('promo',({q:'Queen',r:'Rook',b:'Bishop',n:'Knight'})[m[4]],'','', 'data-value="'+m+'"')).join('')+'</div>');return}
 tryMove(ms[0])
}
async function tryMove(m){
 if(m===game.states[at+1]?.uci){close();jump(at+1);return}
 moveTry=m;let data=await api('line',{variant:game.variant,fen:state().fen,moves:[m]})
 modal('Play '+data.sans[0]+'?', '<p>'+(at<game.states.length-1?'This makes a new main line. The previous continuation is kept as a PGN variation.':'Append this legal move to the score. Set a resignation or agreed result in Edit game afterward.')+'</p>',button('close','Cancel')+button('explore','Try a line','layers')+button('addmove','Save move','check','primary'))
}
let trial=[],trialSel='',trialState,trialSeq=0
async function explore(moves){
 let tick=++trialSeq
 const next=await api('line',{variant:game.variant,fen:state().fen,moves})
 if(tick!==trialSeq)return
 trial=moves;trialSel='';trialState={...next,uci:trial.at(-1)||state().uci}
 const b=state(),start=b.number*2+(b.turn==='b'?1:0)
 const line=next.sans.map((m,j)=>((j+start)%2?(j===0?b.number+'... ':''):Math.floor((j+start)/2)+'. ')+m).join(' ')
 modal('Try a line','<div class="stack"><div class="board" id="trialboard"></div><div class="spread"><b>'+esc(line||'Select a piece to try a move')+'</b>'+ib('trialundo','undo-2','Take back a move','',''+(trial.length?'':'disabled'))+'</div><div class="row" id="trialpromote"></div><small>Save a study to analyze a separate copy. Updating the score changes the main line and recalculates the result.</small></div>',button('close','Discard')+button('trialsave','Update score','', '',trial.length?'':'disabled')+button('study','Save study','layers','primary',trial.length?'':'disabled'))
 html('trialboard',board(trialState,flipped))
}
function trialClick(c){
 let options=trialState.legal.filter(m=>m.slice(0,4)===trialSel+c)
 html('trialpromote','')
 if(options.length===1)return explore([...trial,options[0]])
 if(options.length>1){html('trialpromote',options.map(m=>button('trialpromo',({q:'Queen',r:'Rook',b:'Bishop',n:'Knight'})[m[4]],'','slim','data-value="'+m+'"')).join(''));return}
 trialSel=trialSel!==c&&trialState.legal.some(m=>m.startsWith(c))?c:''
 html('trialboard',board(trialState,flipped,trialSel))
}
function labelScore(score){
 if(!score)return '—'
 if(score.kind==='mate')return (score.value<0?'−':'')+'M'+Math.abs(score.value)
 return (score.value>0?'+':'')+(score.value/100).toFixed(2)
}
function plot(){
 let rows=game.states,n=Math.max(1,rows.length-1),xs=i=>i/n*400,ys=sc=>sc.kind==='mate'?(sc.value>0?3:77):40-Math.tanh(sc.value/440)*37,fill='',line='',start=null,last
 for(let i=0;i<=rows.length;i++){
  let ev=rows[i]?.eval
  if(!ev){
   if(start!==null){fill+=line+' L'+last+' 80 L'+start+' 80 Z ';line='';start=null}
   continue
  }
  if(start===null){start=xs(i);line+=' M'}else line+=' L'
  line+=xs(i)+' '+ys(ev);last=xs(i)
 }
 let dots=state().eval?'<circle cx="'+xs(at)+'" cy="'+ys(state().eval)+'" r="3.8" fill="#b5711e" stroke="white" stroke-width="1.4"/>':''
 return '<svg class="chart" id="chart" viewBox="0 0 400 80" preserveAspectRatio="none" aria-label="Evaluation from White’s perspective"><rect width="400" height="80" fill="#365b50"/><path fill="#e0e9d8" d="'+fill+'"/><path d="M0 40H400" stroke="#91a69b" stroke-dasharray="3 4"/><path d="M'+xs(at)+' 0V80" stroke="#d19443" stroke-width="2"/>'+dots+'</svg>'
}
function analysisScore(i){
 let s=game.states[i]
 if(!s.legal.length)return {kind:s.check?'mate':'cp',value:s.check?(s.turn==='w'?-1:1):0,depth:0,pv:[]}
}
async function enginePanel(){
 if(page!=='review'||!$('engine'))return
 let s=state(),score=s.eval||analysisScore(at),partial=game.states.some(x=>x.eval),running=!!job
 if(active||live.active){html('engine','<small>Analysis is paused during board recording.</small>');return}
 let desc=score?(score.depth?'Depth '+score.depth+'   /   White’s perspective':s.check?'Checkmate':'Game over'):'Run a local analysis to evaluate this position.'
 html('engine','<div class="spread"><div class="row"><strong class="evalnum">'+(score?.depth===0&&s.check?'#':labelScore(score))+'</strong><small>Stockfish 17.1</small></div>'+button(running?'stopengine':'analyze',running?'Stop '+Math.round(job.done/job.total*100)+'%':partial?'Analyze again':'Analyze game',running?'circle-stop':'chart-spline','slim')+'</div>'+(partial?plot():'<div style="height:12px"></div>')+'<div class="pv" id="pv">'+esc(desc)+'</div>')
 if($('chart'))$('chart').onclick=e=>{let b=e.currentTarget.getBoundingClientRect();jump(Math.round((e.clientX-b.left)/b.width*(game.states.length-1)))}
 if(score?.pv?.length){
   const d=await api('line',{variant:game.variant,fen:s.fen,moves:score.pv.slice(0,5)})
   if(state()===s)html('pv','<b>Best line</b> &nbsp; '+esc(d.sans.join('  '))+' &nbsp; · &nbsp; d'+score.depth)
 }
}
function stopEngine(){if(worker)worker.terminate();worker=null;job=null}
function analyze(){
 if(active||!game)return
 stopEngine()
 const work=game.states.map((x,i)=>i).filter(i=>game.states[i].legal.length).sort((a,b)=>Math.abs(a-at)-Math.abs(b-at))
 if(!work.length)return
 const unit=job={done:0,total:work.length},id=game.id
 let engine=worker=new Worker('/stockfish-17.1-lite-single-03e3232.js'),current,value
 const cmd=t=>engine.postMessage(t)
 function step(){
  if(job!==unit)return
  enginePanel()
  if(!work.length){stopEngine();enginePanel();toast('Analysis saved on this computer');return}
  current=game.states[work.shift()];value=null;cmd('position fen '+current.fen);cmd('go depth '+Number(prefs.depth||14))
 }
 engine.onmessage=async({data})=>{
  if(unit!==job)return
  if(data==='uciok'){cmd('setoption name UCI_Chess960 value '+game.variant);cmd('isready')}
  if(data==='readyok')step()
  let m=data.match(/depth (\d+) .*?score (cp|mate) (-?\d+).*? pv (.+)/)
  if(m&&current)value={kind:m[2],value:Number(m[3])*(current.turn==='w'?1:-1),depth:+m[1],pv:m[4].trim().split(' ').slice(0,9)}
  if(data.startsWith('bestmove')){
   if(value){current.eval=value;await api('score',{id,fen:current.fen,score:value})}
   unit.done++;step()
  }
 }
 engine.onerror=()=>{stopEngine();enginePanel();toast('Could not start the local engine. Check WebAssembly support.')}
 cmd('uci');enginePanel()
}
let visible=[]
function library(which='all',f=''){
 go('library');filter=which;folder=f;selected.clear();search='';filterResult='';sidebar()
 header(({all:'All games',favorites:'Favorites',attention:'Needs review',trash:'Trash',folder:f})[which],'On this computer',button('manual','New game','plus')+button('import','Import','upload','primary'))
 html('view','<div class="library"><div class="tools"><div class="search">'+ico('search')+'<input type="search" id="search" placeholder="Search player, event, date or opening moves"></div><select id="outcome">'+opts([['','All results'],...results],'')+'</select><select id="sort">'+opts([['default','Library order'],['date','Newest played'],['length','Longest first']],sort)+'</select></div><div id="selectbar"></div><div class="panel" id="entries"></div></div>')
 $('search').oninput=()=>{search=val('search').toLowerCase();drawList()}
 $('outcome').onchange=()=>{filterResult=val('outcome');drawList()}
 $('sort').onchange=()=>{sort=val('sort');drawList()};drawList()
}
function drawList(){
 visible=list.filter(o=>(filter==='trash'?o.trash:!o.trash)&&({all:1,trash:1,favorites:o.star,attention:o.review,folder:o.collection===folder})[filter]&&(!filterResult||o.h.Result==filterResult)&&[...Object.values(o.h),o.first,o.source,o.collection].join(' ').toLowerCase().includes(search))
 if(sort==='length')visible.sort((a,b)=>b.count-a.count)
 if(sort==='date')visible.sort((a,b)=>((b.h.Date||'')+(b.h.Time||'')).replaceAll('?','0').localeCompare(((a.h.Date||'')+(a.h.Time||'')).replaceAll('?','0')))
 const visibleIds=new Set(visible.map(v=>v.id));selected=new Set([...selected].filter(v=>visibleIds.has(v)))
 html('selectbar','<div class="spread selectbar"><small>'+(selected.size?selected.size+' selected':visible.length+(visible.length===1?' game':' games'))+'</small><div class="row wrap">'+(selected.size?(filter==='trash'?button('recover','Restore','archive','slim'):button('organize','Collect','folder-plus','slim')+button('remove','Trash','trash','slim')):'')+button('bulkexport',selected.size?'Export':'Export all','download','slim',visible.length?'':'disabled')+'</div></div>')
 html('entries',visible.length?'<div class="entry head"><input type="checkbox" aria-label="Select all" id="selectall" '+(selected.size===visible.length?'checked':'')+'><span>Players</span><span class="meta">Event</span><span class="cnt">Moves</span><span>Result</span><span></span><span></span></div>'+visible.map(o=>{
   let h=o.h
   return '<div class="entry" data-id="'+o.id+'"><input aria-label="Select game '+o.id+'" type="checkbox" data-check="'+o.id+'" '+(selected.has(o.id)?'checked':'')+'><div class="clip"><button data-act="open" class="clip" style="max-width:100%;display:block;text-align:left"><strong class="clip">'+esc(title(h,'White')+'  ·  '+title(h,'Black'))+'</strong><small>'+esc(day(h.Date)+'  ·  '+(h.Time||'Game '+o.id))+'</small></button></div><div class="meta clip">'+esc(h.Event)+'<br><small>'+esc(h.Round==='?'?o.source:'Round '+h.Round)+'</small></div><span class="cnt">'+Math.ceil(o.count/2)+'</span><span class="badge">'+result(h.Result)+'</span><span class="warning" title="'+(o.review?'Incomplete score or inferred move':'')+'">'+(o.review?ico('flag'):'')+'</span>'+ib('star','star','Favorite',o.star?'fav on':'fav')+'</div>'
 }).join(''):'<div class="empty">'+ico('library')+'<p>No games match this view.</p>'+button('import','Import games','upload')+'</div>')
 if($('selectall'))$('selectall').onchange=e=>{selected=new Set(e.target.checked?visible.map(x=>x.id):[]);drawList()}
}
function headerForm(){
 let o=hdr(),h=o.h
 modal('Edit game','<div class="grid2">'+['White','Black','WhiteElo','BlackElo','Event','Site','Date','Round','TimeControl','Termination'].map(k=>field(k,k==='Date'?'Date (YYYY.MM.DD)':k.replace('Elo',' rating').replace('Control',' control'),h[k]==='?'?'':h[k])).join('')+drop('Result','Result',results,h.Result)+field('collection','Collection',o.collection)+'</div>',button('swap','Swap players','arrow-up-down')+button('saveheaders','Save game','check','primary'))
}
function gameMenu(){
 let items=[['trial','Try a line','layers'],['resume','Continue on board','radio'],['note','Annotate this move','notebook-pen'],['trim','End the score here','flag'],['editpgn','Edit PGN and variations','file-text'],['copyfen','Copy position as FEN','copy'],['copypgn','Copy PGN','copy'],['original','Export original PGN','download'],['organize','Move to collection','folder-plus'],['undo','Undo last score edit','undo-2'],['restore','Restore original score','rotate-ccw'],[hdr().trash?'recover':'remove',hdr().trash?'Restore from trash':'Move to trash','trash']]
 modal('Game tools','<div class="toolmenu">'+items.map(([id,t,k])=>button(id,t,k,'',id==='undo'&&!game.edits?'disabled':'')).join('')+'</div>')
}
function edits(){
 modal('Edit PGN','<div class="stack"><p class="mut">Change the score or add variations. Relay checks the moves before saving. You can restore the original from Game tools.</p><textarea rows="16" id="rawpgn" spellcheck="false" class="log" style="max-height:48vh">'+esc(game.pgn)+'</textarea></div>',button('close','Cancel')+button('savepgn','Validate & save','check','primary'),true)
}
async function importGames(inputs){
 let ids=[],skip=0,old=[],fails=[]
 for(let d of inputs)try{
   let r=await api('import',d);ids.push(...r.added);skip+=r.duplicates;old.push(...r.existing)
 }catch(e){fails.push(d.name+' · '+e.message)}
 await refresh()
 if(page==='library')drawList()
 if(ids.length)await openGame(ids[0])
 if(fails.length)modal('Import report','<p>'+ids.length+' added · '+skip+' duplicates</p><p class="err">'+esc(fails.join(' / '))+'</p>')
 else{close();toast(ids.length+' added · '+skip+' already in library')}
}
async function importFiles(files){
 if(!files.length)return
 let arr=[]
 for(let f of files){
   if(f.size>24000000)throw Error('Please import files under 24 MB.')
   const url=await new Promise((resolve,reject)=>{let r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(f)})
   arr.push({name:f.name,data:url.split(',')[1]})
 }
 await importGames(arr)
}
$('files').onchange=e=>{let f=[...e.target.files];e.target.value='';importFiles(f).catch(fail)}
window.ondragover=e=>e.preventDefault();window.ondrop=e=>{e.preventDefault();importFiles([...e.dataTransfer.files]).catch(fail)}
function importBox(){
 modal('Import games','<div class="stack">'+button('browse','Choose files','upload','primary')+'<small>Drop PGNs, DGT history.bin, events.jsonl, LiveChess game JSON or a ZIP of games here. Originals are retained locally.</small><label>Or paste PGN<textarea rows="7" id="paste" placeholder="[Event &quot;Club night&quot;]"></textarea></label></div>',button('pastegame','Import text','file-text'))
}
function manual(){
 modal('New game','<div class="stack">'+drop('variant','Starting position',[['normal','Standard'],['fen','Custom FEN'],['960','Chess960']],'normal')+field('start','FEN or Chess960 index','','Leave blank for a standard game')+'</div>',button('create','Open board','plus','primary'))
}
function settings(){
 modal('Settings','<div class="stack">'+drop('speed','Replay interval',[[500,'0.5 seconds'],[900,'0.9 seconds'],[1500,'1.5 seconds'],[2500,'2.5 seconds']],prefs.speed||900)+drop('depth','Stockfish depth',[[9,'9 · Fast'],[12,'12 · Standard'],[14,'14 · Detailed'],[17,'17 · Deep']],prefs.depth||14)+drop('colors','Board palette',[['sage','Sage'],['wood','Walnut'],['blue','Slate']],prefs.colors||'sage')+'<div class="hint">Your library and board captures stay on this computer. Back up your games before moving machines.</div>'+button('files','Open recordings folder','folder-open')+button('backup','Download library backup','archive')+button('help','Recording guide & keyboard shortcuts','circle-question-mark')+button('quit','Quit Relay','log-out')+'</div>',button('apply','Apply settings','check','primary'))
}
function palette(){let p=({wood:['#f1dcb4','#ad825f'],blue:['#e6eced','#7995ac'],sage:['#e6e3d2','#779b88']})[prefs.colors||'sage'];for(let i=0;i<2;i++)document.documentElement.style.setProperty('--sq'+(i+1),p[i])}
let ports=[],liveLabels={},polling=false,lastState='',lastHash='',liveFlip=false
let continuing=null
async function connect(mem=false,resume=false){
 if(active)return livePage()
 if($('modal').open&&$('lw'))liveLabels={White:val('lw'),Black:val('lb'),Event:val('event')}
 continuing=resume?{id:game.id,rev:game.rev,at}:null
 if(resume&&!$('lw'))liveLabels={White:title(hdr().h,'White'),Black:title(hdr().h,'Black'),Event:hdr().h.Event}
 ports=await api('ports')
 modal(resume?'Continue on board':mem?'Read board memory':'New recording','<div class="stack">'+(resume?'<div class="hint">Set the board to '+esc(plyname(at))+'. Relay waits for an exact match and saves the continued moves as a new recording. The original stays intact.</div>':'')+(ports.length?drop('port','DGT serial port',ports.map(o=>[o.path,o.label+' · '+o.path]),ports[0].path):'<div class="hint warn">No serial ports found. Connect the board by USB or pair it in Bluetooth settings, then refresh.</div>')+
 '<small>Close LiveChess and other recorders first. Choose only your board’s serial port. USB is recommended.</small><div class="grid2">'+field('lw','White',liveLabels.White,'Player name')+field('lb','Black',liveLabels.Black,'Player name')+'</div>'+field('event','Event',liveLabels.Event||'DGT recording')+
 '<label class="row"><input id="sync" style="width:16px;min-height:16px" type="checkbox" '+(mem?'checked':'')+'>Read stored games before live capture</label><small>Wait for memory retrieval to finish before playing. Raw data is saved first. The app never sends an erase command.</small></div>',
 button('refreshports','Refresh','refresh-cw')+button('record',mem?'Read & monitor':'Start recording','radio','primary',ports.length?'':'disabled'))
}
async function record(){
 liveLabels={White:val('lw'),Black:val('lb'),Event:val('event')}
 await api('record',{resume:continuing,labels:liveLabels,port:val('port'),memory:$('sync').checked})
 api('settings',{players:liveLabels}).catch(()=>{});active=true;stopEngine();close();live={active:true,status:'Opening board…'};lastHash='';lastState='';livePage();await poll()
}
function livePage(){
 go('live')
 header('Live board',active?'Local capture in progress':'DGT USB and Bluetooth',active?button('sync','Read memory','memory-stick')+button('stop','Stop & save','circle-stop','danger'):button('sync','Read memory','memory-stick')+button('connect','Connect board','cable','primary'))
 html('view','<div class="workspace"><div class="stage"><div id="above"></div><div id="chess" class="board"></div><div id="below"></div><div class="spread">'+ib('liveflip','repeat-2','Flip board')+'<small id="boardlabel"></small></div></div><div class="panel pad sidecard stack" style="margin-top:15px" id="livepanel"></div></div>');liveDraw()
}
function liveDraw(){
 if(page!=='live')return
 let l=live,rev=liveFlip!==!!l.flip,st={board:l.board||'rnbqkbnrpppppppp................................PPPPPPPPRNBQKBNR'}
 html('chess',board(st,rev,'',false));html('above',player(liveFlip,st,l.clock?.[rev?0:1],liveLabels));html('below',player(!liveFlip,st,l.clock?.[rev?1:0],liveLabels))
 html('boardlabel',l.board?(active?'Physical position':'Last observed position'):'Starting position · preview')
 let games=l.games||[]
 html('livepanel','<div class="spread"><h2>Board monitor</h2><span class="badge"><i class="dot '+(active?'live':'')+'"></i>'+esc(l.status||'Disconnected')+'</span></div>'+
 (l.error?'<p class="hint warn">'+esc(l.error)+'</p>':'')+
 (l.port?'<small style="overflow-wrap:anywhere">'+esc(l.port)+(l.serial?' · #'+esc(l.serial):'')+(l.version?' · v'+esc(l.version):'')+(l.battery!=null?' · '+l.battery+'%':'')+'</small>':'')+
 (active?'<div class="hint '+(l.mismatch?'warn':'')+'">'+esc(l.notice||'Set all pieces in the starting position.')+(l.mismatch?'<br>Restore the last valid position or finish the move. Raw changes are still being recorded.':'')+'</div><div class="spread"><b>'+Number(l.total||0)+(l.total===1?' half-move':' half-moves')+'</b><small>'+games.length+(games.length===1?' game':' games')+' this session</small></div>'+button('swaplive','Swap players for next game','arrow-up-down','slim'):'<p>Connect the board, then set up all 32 pieces. Each new starting position begins a separate game. Return a piece to its previous square to take back a move.</p>')+
 (l.memory?'<div class="hint">Memory · '+esc(l.memory)+'</div>':'')+
 (games.length?'<div class="tag">Session games</div><div class="row wrap">'+games.map((n,j)=>button('session','Game '+(j+1),'chess-knight','slim','data-value="'+n+'"')).join('')+'</div>':'')+
 (l.log?.length?'<div class="tag">Activity</div><div class="log">'+esc(l.log.join('\n'))+'</div>':'')+
 '<small>Place both kings in the center to record the result. Two light squares indicate White, two dark squares indicate Black, and mixed colors indicate a draw.</small>'+button('help','Recording guide','circle-question-mark','slim'))
}
async function poll(){
 if(polling||closed)return
 polling=true
 try{
  let res=await api('status'),changed=active!==!!res.active
  live=res;if(res.active&&worker)stopEngine();if(live.labels)liveLabels=live.labels;active=!!res.active
  let id=[active,res.status,res.total,res.gid,res.memory,res.games?.length].join('/')
  if(lastState!==id){lastState=id;await refresh();if(page==='library')drawList();if(page==='review'&&game){enginePanel();if(res.gid===game.id&&!$('modal').open)await openGame(game.id,undefined,true)}}
  let hash=JSON.stringify(live)
  if(changed&&page==='live')livePage()
  else if(hash!==lastHash)liveDraw()
  lastHash=hash
 }catch(e){if(!closed)toast('Connection to Relay lost. Check the recording window.')}
 finally{polling=false}
}
async function scope(op,value,ids){
 await api(op,{value,ids});close();await refresh()
 if(page==='review'){
  if(op==='trash')library(value?'all':'trash')
  else showTab()
 }else if(page==='library'){if(op!=='star')selected.clear();drawList()}
}
const targets=()=>page==='review'?[game.id]:[...selected]
function help(){
 modal('Recording guide','<div class="stack"><p><b>1. Connect.</b> Quit other DGT tools. Plug in the board or pair Bluetooth Classic and choose its serial port. Use Read memory before playing to retrieve earlier games.</p><p><b>2. Play.</b> Start in the normal position or a legal Chess960 array. Move pieces cleanly and castle king first. Keep the launcher running. Every changed position is logged even when a move is ambiguous.</p><p><b>3. Finish.</b> Use the center kings or edit the result later. Reset the board for the next game. Stop & save ends the recording session.</p><p><b>4. Review.</b> Click a move to jump, then click a piece and a destination to correct the line. Use the pencil to set players and result. Open Game tools (•••) to try a line, save a separate study or resume from this position on your board.</p><p><b>Keys</b> &nbsp; ← → step &nbsp; · &nbsp; Space replay &nbsp; · &nbsp; F flip &nbsp; · &nbsp; Home / End &nbsp; · &nbsp; Esc leave focus.</p><small>Relay is an independent personal utility. Its local analysis uses Stockfish.js 17.1 Lite. Scores are approximate and shown for White. See the bundled licenses for credits.</small></div>')
}
async function act(a,el){
 let i=Number(el?.closest('[data-id]')?.dataset.id),v=el?.dataset.value
 if(a.startsWith('folder-'))return library('folder',folders()[+a.slice(7)])
 switch(a){
 case 'menu':document.body.classList.toggle('menu');break
 case 'close':close();break
 case 'review':return hdr()&&!hdr().trash?openGame(game.id,at):openGame(list.find(x=>!x.trash)?.id)
 case 'open':return openGame(i)
 case 'lib':return library()
 case 'favorites':case 'attention':case 'trash':return library(a)
 case 'manual':manual();break
 case 'create':{
 let mode=val('variant'),str=val('start')
 if(mode==='960'&&(!/^\d+$/.test(str)||+str>959))throw Error('Choose an index between 0 and 959.')
 if(mode==='fen'&&!str)throw Error('Enter a FEN.')
 let id=await api('new',mode==='960'?{index:+str}:{fen:mode==='fen'?str:''});close();await refresh();return openGame(id)}
 case 'starone':return scope('star',1-hdr().star,[game.id])
 case 'star':return scope('star',1-list.find(x=>x.id===i).star,[i])
 case 'remove':return scope('trash',1,targets())
 case 'recover':return scope('trash',0,targets())
 case 'organize':modal('Collection',field('colname','Collection name',page==='review'?hdr().collection:'','Blank removes from collection')+'<div class="foottools">'+folders().map((f,i)=>button('usefolder',f,'folder-open','slim','data-value="'+i+'"')).join('')+'</div>',button('collect','Save','check','primary'));break
 case 'usefolder':$('colname').value=folders()[v];break
 case 'collect':return scope('collection',val('colname').slice(0,80),targets())
 case 'tab':tab=v;showTab();break
 case 'lastnote':tab='Notes';jump(game.states.findIndex(s=>/\[review\]|stops at|cannot be played|opening move order|stops before/i.test(s.comment)));break
 case 'note':modal('Note · '+plyname(at),'<div class="stack"><label>Comment<textarea rows="6" id="comment">'+esc(state().comment)+'</textarea></label>'+(at?drop('nag','Annotation',nag.map((v,i)=>[i,v||'None']),state().nags?.[0]||0):'')+'</div>',button('savenote','Save note','check','primary'));break
 case 'savenote':tab='Notes';return modify({op:'note',text:val('comment'),nag:+val('nag')})
 case 'promo':return tryMove(v)
 case 'trial':return explore([])
 case 'explore':return explore([moveTry])
 case 'trialundo':return explore(trial.slice(0,-1))
 case 'trialpromo':return explore([...trial,v])
 case 'trialsave':return modify({op:'play',moves:trial},at+trial.length)
 case 'study':{
   let id=await api('edit',{id:game.id,rev:game.rev,at,op:'study',moves:trial})
   close();await refresh();return openGame(id)
 }
 case 'resume':if(active)throw Error('Stop your current recording first.');return connect(false,true)
 case 'addmove':return modify({op:'play',moves:[moveTry]},at+1)
 case 'editpgn':return edits()
 case 'savepgn':return modify({op:'pgn',pgn:val('rawpgn')},Infinity)
 case 'more':return gameMenu()
 case 'headers':return headerForm()
 case 'saveheaders':return modify({op:'headers',headers:Object.fromEntries(['White','Black','Date','Round','TimeControl','Termination','Event','Result','Site','WhiteElo','BlackElo'].map(k=>[k,val(k)])),folder:val('collection')})
 case 'swap':for(let suff of ['','Elo']){let w=$('White'+suff),b=$('Black'+suff);[w.value,b.value]=[b.value,w.value]}break
 case 'undo':return modify({op:'undo'})
 case 'trim':case 'restore':modal(a==='trim'?'End at '+plyname(at)+'?':'Restore original score?', '<p>This replaces the current score. You can undo this change from Game tools.</p>',button('close','Cancel')+button('confirmchange','Continue','check','primary','data-value="'+a+'"'));break
 case 'confirmchange':return modify({op:v},v==='restore'?Infinity:at)
 case 'copyfen':close();return copy(state().fen)
 case 'copypgn':close();return copy(game.pgn)
 case 'export':case 'original':close();download('Relay-'+game.id+(a==='original'?'-original':'')+'.pgn',a==='original'?game.original:game.pgn);break
 case 'bulkexport':download('Relay-games.pgn',await api('export',{ids:selected.size?[...selected]:visible.map(v=>v.id)}));break
 case 'import':return importBox()
 case 'pastegame':return importGames([{name:'Pasted.pgn',text:val('paste')}])
 case 'browse':$('files').click();break
 case 'play':play();break
 case 'prev':jump(at-1);break
 case 'next':jump(at+1);break
 case 'first':jump(0);break
 case 'end':jump(game.states.length-1);break
 case 'flip':flipped=!flipped;paint();remember();break
 case 'focus':document.body.classList.toggle('focus');paint();layout();break
 case 'analyze':analyze();break
 case 'stopengine':stopEngine();enginePanel();break
 case 'prefs':settings();break
 case 'help':help();break
 case 'apply':prefs=await api('settings',{speed:val('speed'),depth:val('depth'),colors:val('colors')});palette();close();break
 case 'files':{let r=await api('files');if(r.path)modal('Library folder','<p>'+esc(r.path)+'</p>');break}
 case 'backup':download('Relay-archive.zip',await api('backup'));close();break
 case 'quit':await api('quit');closed=true;stopEngine();close();document.body.innerHTML='<main class="empty"><h2>Relay closed</h2><p>Your library is saved. You can close this tab.</p></main>';break
 case 'live':livePage();break
 case 'connect':return connect()
 case 'sync':if(!active)return connect(true);await api('memory');toast('Requesting board memory…');break
 case 'refreshports':return connect($('sync').checked,!!continuing)
 case 'record':return record()
 case 'session':await refresh();return openGame(+v)
 case 'liveflip':liveFlip=!liveFlip;liveDraw();break
 case 'swaplive':await api('swaplive');toast('Player colors swapped for the next starting position');break
 case 'stop':live=await api('stop');active=live.active;await refresh();livePage();if(live.gid&&!active)return openGame(live.gid);break
 }
}
document.addEventListener('click',e=>{
 let b=e.target.closest('[data-act]'),s=e.target.closest('[data-square]'),p=e.target.closest('[data-ply]'),id=e.target.closest('[data-id]')
 if(b)act(b.dataset.act,b).catch(fail)
 else if(s&&s.closest('#trialboard'))trialClick(s.dataset.square)
 else if(s)chooseSquare(s.dataset.square)
 else if(p)jump(+p.dataset.ply)
 else if(e.target.dataset.check){let k=+e.target.dataset.check;selected.has(k)?selected.delete(k):selected.add(k);drawList()}
 else if(id)openGame(+id.dataset.id)
})
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){document.body.classList.remove('focus','menu');layout()}
 if(page!=='review'||$('modal').open||e.ctrlKey||e.metaKey||e.altKey||/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))return
 let k={ArrowLeft:'prev',ArrowRight:'next',Home:'first',End:'end',' ':'play',f:'flip',F:'flip'}[e.key]
 if(k){e.preventDefault();act(k).catch(fail)}
})
async function init(){
 prefs=await api('settings');liveLabels=prefs.players||{};palette();await refresh();await poll()
 if(active)livePage()
 else if(list.some(g=>!g.trash&&g.id===prefs.last?.id)){await openGame(prefs.last.id,prefs.last.at);flipped=!!prefs.last.flipped;paint();remember()}
 else if(list.some(g=>!g.trash)){let g=list.find(g=>!g.trash);await openGame(g.id)}
 else library()
 setInterval(()=>{if(!closed)poll()},550)
}
init()
