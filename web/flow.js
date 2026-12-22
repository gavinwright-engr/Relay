'use strict'
const onlineGuide = 'https://www.chess.com/analysis'
const extLink = (url, label, style='') => '<a class="btn '+style+'" rel="noopener noreferrer" target="_blank" href="'+esc(url)+'">'+esc(label)+ico('arrow-up-right')+'</a>'
const recordingTitle = r => r.h.White==='?' && r.h.Black==='?' ? 'Game '+r.id : title(r.h,'White')+' vs '+title(r.h,'Black')
const nameOrBlank = v => !v||v==='?'?'':v
function topbar(actions){
 html('top','<button class="wordmark row" data-act="home"><img alt="" src="/mark.svg" width="32">Relay</button><div class="row">'+actions+'</div>')
}
function gameCards(rows,selectable=false){
 return '<div class="scoregrid '+(rows.length===2?'pair':'')+'">'+rows.map(r=>{
  const h=r.h,last=r.uci||'',from=last.slice(0,2),to=last.slice(2,4)
  const stamp=[day(h.Date),h.FirstMoveAt?.slice(11,19)||h.Time].filter(Boolean).join(' · ')
  const end=h.LastMoveAt?.slice(11,19)
  const time=stamp+(end?' – '+end:'')
  const text=r.label||'Initial position'
  const controls=selectable?'<input aria-label="Select game '+r.id+'" type="checkbox" data-check="'+r.id+'" '+(selected.has(r.id)?'checked':'')+'>':''
  const flag=r.review?'<span class="verify">Check score</span>':''
  const arrow=last?'<small>'+esc(from+' → '+to)+'</small>':''
  const fav=selectable?ib('star','star','Favorite',r.star?'fav on':'fav'):''
  const action=active&&r.id===live.gid?button('live','Live','radio','slim'):
   r.trash||!r.count?'':button('send','Review','arrow-up-right','slim')
  const tiles=Array.from(r.board,(p,i)=>{
   const name=coord(i),hit=last&&(name===from||name===to)
   const pc=/[prnbqk]/i.test(p)?'<img loading="lazy" alt="" src="/'+(p===p.toUpperCase()?'w':'b')+p.toLowerCase()+'.svg">':''
   return '<span class="tile '+((Math.floor(i/8)+i)%2?'shade ':'')+(hit?'played ':'')+(hit&&name===to?'landed':'')+'">'+pc+'</span>'
  }).join('')
  return '<article class="scorecard" data-id="'+r.id+'"><div class="row">'+controls+'<strong class="clip grow">'+esc(recordingTitle(r))+'</strong><span class="badge">'+result(h.Result)+'</span>'+fav+'</div>'+
   '<small class="stamp">'+esc(time)+'</small><button class="diagram" data-act="open" aria-label="'+esc(recordingTitle(r)+' · '+text+' · '+from+' to '+to)+'">'+tiles+'</button>'+
   '<div class="spread lastrow"><b>'+esc(text)+'</b>'+arrow+'<span class="grow"></span>'+flag+'</div>'+
   '<div class="spread"><small class="clip">'+esc([Math.ceil(r.count/2)+' moves',r.collection].filter(Boolean).join(' · '))+'</small>'+action+'</div></article>'
 }).join('')+'</div>'
}
function sessionBar(ids){
 if(!ids.length)return ''
 return '<section class="sessionbar"><div><strong>Last session · '+ids.length+(ids.length===1?' game':' games')+'</strong><small>One tab per game · Moves may stay in browser history · No names</small></div><div class="row wrap">'+
  button('tl-session','Edit session','layers','slim')+ib('packet','download','Show individual PGNs and ZIP in Finder')+button('tabs','Open in Chess.com','arrow-up-right','primary slim')+'</div></section>'
}
async function launchTabs(ids,el){
 if(el.disabled||!ids.length)return
 el.disabled=true
 try{
  const result=await api('tabs',{ids})
  toast('Sent '+result.count+(result.count===1?' game':' games')+' to '+result.browser)
 }finally{el.disabled=false}
}

function home(){
 go('home')
 html('view','<div class="desk"><section id="dock"></section><div id="lastsession"></div><div class="spread sectionhead"><h2>Recordings</h2><div class="row">'+button('tl-choose','Timeline','layers','slim')+button('lib','All games','chevron-right','slim')+'</div></div><div id="recent"></div></div>')
 drawHome()
}
function drawHome(){
 if(page!=='home')return
 topbar((active?button('live','View live board','radio','primary','aria-label="View live board"'):ib('import','upload','Import games'))+ib('prefs','settings-2','Settings'))
 const ids=active?[]:cleanBatch(prefs.lastSession||[])
 const recent=ids.map(id=>list.find(r=>r.id===id))
 const older=list.filter(r=>!r.trash&&!ids.includes(r.id)).slice(0,Math.max(0,9-ids.length))
 $('dock').classList.toggle('compact',!!ids.length)
 html('lastsession',sessionBar(ids))
 let status=active?(live.memoryOnly?'Reading board memory…':live.status==='Recording'?'Recording in progress':'Connecting to board…'):live.error?'Board disconnected':prefs.autoDevice?'Waiting for your board':'Ready to play'
 let note=active?(live.notice||'Watching for moves.'):live.error|| (prefs.autoDevice?'Plug it in to record automatically, or download games you played earlier.':'Record live over USB or Bluetooth, or download earlier games from the board.')
 html('dock','<div class="dockart" aria-hidden="true"><img src="/wn.svg"></div><div class="docktext"><h1>'+esc(status)+'</h1><p>'+esc(note)+'</p><div class="row wrap">'+(active?button('live','View live board','radio','primary'):button('connect','Record live','radio','primary')+button('read','Read memory','download'))+'</div></div>')
 html('recent',recent.length||older.length?gameCards(recent)+(recent.length&&older.length?'<h3 class="past">Earlier games</h3>':'')+gameCards(older):'<div class="panel zerostate"><strong>Your games will appear here.</strong><small>Already have a game?</small>'+button('import','Import PGN','upload','slim')+'</div>')
}
function livePage(){
 go('live')
 topbar(active?(live.memoryOnly?button('stop','Cancel','x'):button('sync','Read memory','download','','aria-label="Read memory"')+button('stop','Stop & save','circle-stop','danger')):button('connect','Record live','radio','primary'))
 html('view','<div class="stream"><div class="spread" id="monitor"></div><div id="above"></div><div id="chess" class="board"></div><div id="below"></div><div id="feedback"></div><div class="spread livefoot">'+ib('liveflip','repeat-2','Flip board')+'<small id="device"></small>'+ib('activity','ellipsis','Board activity')+'</div></div>')
 liveDraw()
}
function liveDraw(){
 if(page!=='live')return
 let l=live,rev=liveFlip!==!!l.flip,st={uci:l.uci,board:l.board||'rnbqkbnrpppppppp................................PPPPPPPPRNBQKBNR'}
 const isLive=active&&l.status==='Recording'
 html('chess',board(st,rev,'',false))
 html('above',player(liveFlip,st,l.clock?.[rev?0:1],liveLabels))
 html('below',player(!liveFlip,st,l.clock?.[rev?1:0],liveLabels))
 html('monitor','<div class="row"><i class="dot '+(isLive?'live':'')+'"></i><b>'+esc(l.status||'Disconnected')+'</b></div><small>'+(isLive?(l.total?'Saved locally · '+l.total+' half-moves':'Waiting for moves'):l.board?'Board position':'Position preview')+'</small>')
 html('device',esc([l.port,l.battery!=null?l.battery+'%':''].filter(Boolean).join('  ·  ')))
 let message=l.error||(l.mismatch?'Check the pieces. Return to the last legal position.':l.memoryOnly?l.memory||'Reading board…':l.notice)
 if(!active&&!l.error)message=l.memoryOnly?(l.memory||'No games found'):'Recording stopped'
 const ids=memoryIds(l)
 html('feedback','<div class="spread hint '+(l.mismatch||l.error?'warn':'')+'"><span>'+esc(message||'Set up the starting position.')+'</span>'+(l.lastMove&&!l.memoryOnly?'<b>'+esc(l.lastMove)+'</b>':'')+'</div>'+(l.memory&&!l.memoryOnly?'<div class="spread retrieval"><small>'+esc(l.memory)+'</small>'+(ids.length?button('recovered','Review games','arrow-up-right','slim'):'')+'</div>':'')+(!active?button('home','Recordings','arrow-left','slim'):''))
}
const memoryIds = l=>l.imported||[]
function activity(){
 const l=live
 modal('Board activity','<div class="stack"><small>'+esc([l.port,l.serial?'#'+l.serial:'',l.version?'v'+l.version:''].filter(Boolean).join(' · '))+'</small>'+(active&&!l.memoryOnly?button('swaplive','Swap players for next game','arrow-up-down'):'')+'<div class="row wrap">'+(l.games||[]).map((id,j)=>button('session','Game '+(j+1),'chess-knight','slim','data-value="'+id+'"')).join('')+'</div><div class="log">'+esc((l.log||[]).join('\n'))+'</div>'+button('help','Recording guide','circle-question-mark')+'</div>')
}
let memOnly=false
async function boardDialog(read=false,resume=false,refreshing=false){
 if(active)return livePage()
 const was=refreshing?val('port'):''
 if(refreshing&&$('lw'))liveLabels={White:val('lw'),Black:val('lb'),Event:val('event')}
 continuing=resume?{id:game.id,rev:game.rev,at}:null
 if(resume&&!refreshing)liveLabels={White:nameOrBlank(hdr().h.White),Black:nameOrBlank(hdr().h.Black),Event:hdr().h.Event}
 memOnly=read
 ports=await api('ports')
 const chosen=ports.find(o=>o.path===was)||ports.find(o=>o.path===prefs.autoDevice?.path)||ports[0]
 modal(resume?'Continue on board':read?'Read board memory':'Record live','<div class="stack">'+(resume?'<div class="hint">Match '+esc(plyname(at))+' on the board. New moves are saved separately.</div>':'')+
 (ports.length?drop('port','Board',ports.map(o=>[o.path,o.label+' · '+o.path]),chosen.path):'<div class="hint warn">Connect a board over USB or pair Bluetooth Classic, then refresh.</div>')+
 '<small>Close other board software first. Select only your DGT serial port.</small>'+
 (read?'<p>Download games to this Mac and disconnect. Nothing on your board is erased.</p>':'<label class="checkrow"><input id="remember" type="checkbox" checked>Record automatically when this board reconnects</label><details><summary>Players and event</summary><div class="stack inset"><div class="grid2">'+field('lw','White',liveLabels.White)+field('lb','Black',liveLabels.Black)+'</div>'+field('event','Event',liveLabels.Event||'DGT recording')+'</div></details>')+'</div>',
 button('refreshports','Refresh','refresh-cw')+button('record',read?'Download games':'Start recording',read?'download':'radio','primary',ports.length?'':'disabled'))
}
async function startCapture(){
 if(!memOnly)liveLabels={White:val('lw'),Black:val('lb'),Event:val('event')}
 const remember=!!$('remember')?.checked
 await api('record',{resume:continuing,labels:memOnly?{}:liveLabels,port:val('port'),memoryOnly:memOnly,remember})
 if(!memOnly){
  if(!remember&&prefs.autoDevice?.path===val('port'))await api('forget')
  prefs=await api('settings',{players:liveLabels})
 }
 active=true;stopEngine();close();live={active:true,memoryOnly:memOnly,status:'Opening board…'}
 lastHash='';lastState='';livePage();await poll()
}
let closingSession=false,doneSession=''
async function sessionSaved(l){
 if(l.active||!l.raw||doneSession===l.raw)return
 doneSession=l.raw
 await refresh();prefs=await api('settings')
 const ids=l.memoryOnly?memoryIds(l):l.games||[]
 if(!l.error&&l.memoryOnly&&!ids.length&&l.previous?.length){
  home();toast('Already up to date · '+l.previous.length+' previously saved');return
 }
 if(!ids.length||l.error){livePage();return}
 home()
}
let batch=[],index=0,recording,preview,site='chess',li={},lastStudy='',watchLogin,needsNames=false
const cleanBatch=ids=>[...new Set(ids)].filter(i=>list.some(x=>x.id===i&&!x.trash&&x.count))
async function finishGames(ids){
 batch=cleanBatch(ids)
 if(!batch.length){toast('No saved moves to review');return}
 site=prefs.target==='lichess'?'lichess':'chess'
 needsNames=false
 await finishAt(0)
}
async function finishAt(j){
 clearInterval(watchLogin)
 if(index!==j)needsNames=false
 index=j
 recording=list.find(x=>x.id===batch[j])
 preview=await api('share',{id:recording.id,rev:recording.rev})
 drawFinish()
}
function drawFinish(){
 const r=recording,h=r.h
 let n=batch.length
 let flags=r.review?'<div class="hint warn">Some moves need checking. Only the saved line will be exported. '+button('checkscore','Open score','arrow-up-right','slim')+'</div>':''
 modal('Game saved','<div id="sendbox" class="stack"><div class="spread"><div class="clip"><strong>'+esc(recordingTitle(r))+'</strong><small class="clip">'+esc([day(h.Date),Math.ceil(r.count/2)+' moves',result(h.Result),r.collection].filter(Boolean).join(' · '))+'</small></div>'+button('finishEdit','Edit','pencil-line','slim')+'</div>'+flags+
 '<div class="segments">'+['chess','lichess'].map((key,i)=>'<button data-act="site" data-value="'+key+'" aria-pressed="'+(site===key)+'">'+(i?'Lichess':'Chess.com')+'</button>').join('')+'</div><div class="stack" id="destination"></div>'+
 '<div class="shareopts"><label class="checkrow"><input type="checkbox" id="include" '+(needsNames?'checked':'')+'>Include player names</label><details><summary>Preview PGN</summary><textarea readonly id="publicpgn" rows="6"></textarea></details></div><div id="sent" role="status"></div></div>',
 (n>1?'<div class="row batch">'+ib('earlier','chevron-left','Previous game','',jdisabled(index===0))+'<small>'+(index+1)+' of '+n+'</small>'+ib('later','chevron-right','Next game','',jdisabled(index===n-1))+'</div>':'')+
 (r.review?'':button('checkscore','Open score','chess-knight','slim'))+button('close','Done','','slim'))
 $('include').onchange=()=>{needsNames=$('include').checked;$('publicpgn').value=outPGN();html('sent','');if(site==='chess'&&val('chessdest')!=='add')chessGuide()}
 $('publicpgn').value=outPGN()
 destination()
}
function jdisabled(state){return state?'disabled':''}
function outPGN(){return needsNames?preview.named:preview.anonymous}
function finishEdit(){
 const h=recording.h
 modal('Game details','<div class="stack"><div class="grid2">'+field('White','White',nameOrBlank(h.White),'White')+field('Black','Black',nameOrBlank(h.Black),'Black')+'</div><div class="row wrap">'+button('reverse','Swap colors','arrow-up-down','slim')+(index?button('rematch','Reverse previous pair','repeat-2','slim'):'')+'</div>'+
 dateField(h.Date)+drop('Result','Result',results,h.Result)+'<label>Collection on this Mac<input id="localgroup" list="suggestions" maxlength="80" value="'+esc(recording.collection)+'" placeholder="Optional"><datalist id="suggestions">'+folders().map(v=>'<option value="'+esc(v)+'">').join('')+'</datalist></label></div>',button('backfinish','Cancel')+button('updategame','Save details','check','primary'))
}
function chessURL(value){
 try{const u=new URL(value)
 if(u.protocol==='https:'&&['chess.com','www.chess.com'].includes(u.hostname)&&!u.port&&!u.username&&!u.password&&/^\/(analysis\/(collections?|library)|library)(\/[\w-]+)*\/?$/.test(u.pathname))return 'https://www.chess.com'+u.pathname
 }catch{}
 return ''
}
function destination(){
 if(site==='chess'){
  const bookmarks=prefs.bookmarks||[]
  const preferred=bookmarks.find(b=>b.label===recording.collection)
  html('destination',drop('chessdest','Collection shortcut',[[onlineGuide,'Choose a collection when saving'],...bookmarks.map(b=>[b.url,b.label]),['add','+  Remember a collection link…']],preferred?.url||onlineGuide)+'<div id="chessguide"></div>')
  $('chessdest').onchange=chessGuide
  chessGuide()
 }else{
  html('destination','<small>Checking Lichess connection…</small>')
  api('li-status').then(d=>{li=d;studyGuide()}).catch(fail)
 }
}
function chessGuide(){
 const dest=val('chessdest')
 if(dest==='add')return html('chessguide','<div class="stack">'+field('bookmarkname','Collection name',recording.collection)+field('bookmarkurl','Collection URL','','https://www.chess.com/analysis/collections/…')+'<div class="spread">'+extLink(onlineGuide+'/collections','Find collection','slim')+button('addbookmark','Save link','check','primary slim')+'</div></div>')
 const collection=dest!==onlineGuide
 const link=analysisURL(outPGN())
 const guide=link?'The game opens in Analysis. Choose <b>Game Review</b> or <b>Save</b> to add it to a collection.':'This score is too long for a link. Paste the copied PGN into Analysis and click <b>Load</b>.'
 const privacy=link?'<small>The link contains the moves'+(needsNames?' and player names':'')+' and may stay in browser history.</small>':''
 const shortcut=collection?'<div class="spread">'+button('collectionpaste','Copy PGN & open collection','arrow-up-right','slim')+button('forgetlink','Forget shortcut','','slim')+'</div>':''
 html('chessguide','<div class="stack"><div class="hint">'+guide+'</div>'+button('handoff',link?'Open game on Chess.com':'Copy PGN & open Analysis','arrow-up-right','primary')+privacy+shortcut+'</div>')
}
function analysisURL(pgn){
 // Keep the complete preview, including newlines, check (+) and mate (#).
 const url=onlineGuide+'?pgn='+encodeURIComponent(pgn)
 return url.length<=7500?url:null
}
function openChessGame(){
 const url=analysisURL(outPGN())
 if(!url)return copyOpen(onlineGuide)
 const win=reviewWindow()
 if(win){win.opener=null;win.location.replace(url)}
 html('sent','<div class="spread">'+(win?'<small>Board empty?</small>':extLink(url,'Open game','slim'))+button('manualchess','Copy PGN & open blank Analysis','','slim')+'</div>')
}
function reviewWindow(){
 if(!desktop)return window.open('about:blank','_blank')
 return {location:{replace(url){desktop.postMessage({action:'open',url})}},close(){}}
}
async function copyOpen(url){
 const promise=writeClipboard(outPGN())
 if(promise){
  const win=reviewWindow()
  if(win)win.opener=null
  try{
   await promise
   if(win)win.location.replace(url)
   const tip=url===onlineGuide?'Paste into Analysis and click Load.':chessURL(url)?'Select Add Games, then paste and load.':'Finish saving on the site.'
   html('sent','<small>PGN copied. '+tip+'</small>'+(win?'':extLink(url,'Open site','slim')))
   return
  }catch{win?.close()}
 }
 $('publicpgn').parentElement.open=true;$('publicpgn').select()
 html('sent','<small>Copy the selected text, then open the site.</small>'+extLink(url,'Open site','slim'))
}
function studyGuide(){
 if(site!=='lichess'||!$('destination'))return
 if(!li.user){
  html('destination','<div class="hint">Connect to save a game as a study chapter. New studies are private. Relay only keeps access until you disconnect or quit.</div>'+button('login','Connect Lichess','arrow-up-right','primary')+
  '<details><summary>Import without linking an account</summary><div class="stack inset"><small>Lichess imports outside studies are public. For private games, use a study.</small>'+button('publicPaste','Copy PGN & open public import','arrow-up-right')+'</div></details>')
  return
 }
 let studies=Object.entries(li.studies),pref=lastStudy||prefs.study
 html('destination','<div class="spread"><small>Signed in as '+esc(li.user)+'</small><div class="row">'+ib('studies','refresh-cw','Refresh studies')+button('unlink','Disconnect','','slim')+'</div></div>'+
 drop('study','Your Lichess study',[['','Choose a study'],['new','+  New private study'],...studies.map(([i,name])=>[i,name])],studies.length?(li.studies[pref]?pref:''):'new')+'<div id="studyaction"></div>')
 $('study').onchange=studyAction;studyAction()
}
function studyAction(){
 const sid=val('study')
 html('sent','')
 html('studyaction',sid==='new'?'<div class="stack">'+field('studyname','Study name','Over the board')+button('makeStudy','Create private study','plus','primary')+'</div>':sid?'<div class="stack"><small>Members and anyone with access to this study can see the game. Check its visibility before sharing.</small>'+button('sendStudy','Save chapter & open study','arrow-up-right','primary')+'</div>':'')
}
function loginWatch(){
 clearInterval(watchLogin)
 let ticks=0
 watchLogin=setInterval(async()=>{
  if(!$('modal').open||!$('sendbox')||site!=='lichess'||++ticks>500)return clearInterval(watchLogin)
  try{
   li=await api('li-status')
   if(li.user||li.message){clearInterval(watchLogin);html('sent','');html('err',esc(li.message));studyGuide()}
  }catch{clearInterval(watchLogin)}
 },1200)
}
async function sendAction(a,el,i,v){
 switch(a){
 case 'home':close();return home()
 case 'tabs':return launchTabs(cleanBatch(prefs.lastSession||[]),el)
 case 'tabselected':return launchTabs(cleanBatch([...selected]),el)
 case 'packet':return api('packet',{ids:cleanBatch(prefs.lastSession||[])})
 case 'read':return boardDialog(true)
 case 'activity':return activity()
 case 'recovered':return finishGames(memoryIds(live))
 case 'send':return finishGames(i?[i]:[game.id])
 case 'sendselected':return finishGames([...selected])
 case 'checkscore':close();return openGame(recording.id)
 case 'earlier':return finishAt(index-1)
 case 'later':return finishAt(index+1)
 case 'finishEdit':return finishEdit()
 case 'backfinish':return drawFinish()
 case 'reverse':[$('White').value,$('Black').value]=[val('Black'),val('White')];return
 case 'rematch':{
  const prev=list.find(r=>r.id===batch[index-1])
  $('White').value=nameOrBlank(prev.h.Black);$('Black').value=nameOrBlank(prev.h.White);$('localgroup').value=prev.collection;return
 }
 case 'updategame':{
  const r=recording
  await api('edit',{id:r.id,rev:r.rev,op:'headers',headers:{White:val('White'),Black:val('Black'),Date:val('Date'),Result:val('Result')},folder:val('localgroup')})
  await refresh()
  if(page==='review'&&game?.id===r.id)await openGame(r.id,at)
  if(page==='library')drawList()
  drawHome();return finishAt(index)
 }
 case 'site':
  site=v;html('err','');html('sent','')
  document.querySelectorAll('.segments button').forEach(b=>b.setAttribute('aria-pressed',String(b===el)))
  prefs.target=v;api('settings',{target:v}).catch(fail);destination();return
 case 'addbookmark':{
  const url=chessURL(val('bookmarkurl')),label=val('bookmarkname')
  if(!label||!url)throw Error('Enter a name and a Chess.com collection URL.')
  prefs=await api('settings',{bookmarks:[{label,url},...(prefs.bookmarks||[]).filter(b=>b.url!==url&&b.label!==label)]})
  destination();$('chessdest').value=url;chessGuide();html('err','');return
 }
 case 'forgetlink':
  prefs=await api('settings',{bookmarks:prefs.bookmarks.filter(b=>b.url!==val('chessdest'))});return destination()
 case 'handoff':return openChessGame()
 case 'manualchess':return copyOpen(onlineGuide)
 case 'collectionpaste':{
  const url=chessURL(val('chessdest'))
  if(!url)throw Error('Choose a Chess.com destination.')
  return copyOpen(url)
 }
 case 'publicPaste':return copyOpen('https://lichess.org/paste')
 case 'login':{
  let win=reviewWindow();if(win)win.opener=null
  try{
   const {url}=await api('li-start')
   if(win)win.location.replace(url)
   html('sent',win?'<small>Approve access on Lichess, then return here.</small>':extLink(url,'Sign in on Lichess','slim'))
   loginWatch()
  }catch(e){win?.close();throw e}
  return
 }
 case 'unlink':case 'studies':
  li=await api(a==='unlink'?'li-disconnect':'li-refresh');lastStudy='';html('sent','');return studyGuide()
 case 'makeStudy':
  el.disabled=true
  try{li=await api('li-create',{user:li.user,name:val('studyname')});lastStudy=li.created;studyGuide()}finally{el.disabled=false}
  return
 case 'sendStudy':{
  let win=reviewWindow();if(win)win.opener=null
  el.disabled=true
  const sid=val('study'), id=recording.id
  html('sent','<small>Saving a chapter…</small>');html('err','')
  try{
   const r=await api('li-upload',{user:li.user,study:sid,id,rev:recording.rev,names:needsNames,preview:outPGN()})
   if(win)win.location.replace(r.url)
   lastStudy=sid;prefs.study=sid;api('settings',{study:sid}).catch(fail)
   if(recording.id===id&&site==='lichess')html('sent','<div class="spread hint"><b>'+(r.existing?'Already saved':'Chapter saved')+'</b>'+extLink(r.url,'Open study','slim')+'</div>')
  }catch(e){win?.close();html('sent','');throw e}finally{el.disabled=false}
  return
 }
 case 'forget':await api('forget');prefs.autoDevice=null;drawHome();close();toast('Automatic recording is off');return
 }
}
