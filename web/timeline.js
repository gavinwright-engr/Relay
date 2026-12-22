'use strict'
// Draft edits live in this view. Only Save commits scores to the library.
const Timeline=(()=>{
 const start='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
 let parts=[],views=[],points=[],pos=0,undo=[],redo=[],flip=false,mode='',pick='',busy=false,dirty=false,raw=null
 const cmd=(action,label,icon='',css='slim',disabled=false)=>button('tl-'+action,label,icon,css,disabled?'disabled':'')
 const icon=(a,k,label,disabled=false)=>ib('tl-'+a,k,label,'',disabled?'disabled':'')
 const copy=x=>JSON.parse(JSON.stringify(x))
 const here=()=>points[pos]
 const slot=(i,n)=>points.findIndex(p=>p.i===i&&p.n===n)
 function jump(p){
  pos=Math.max(0,Math.min(points.length-1,p))
  mode=pick=''
  paintEditor()
 }
 function gameName(i){
  const r=list.find(x=>x.id===parts[i].source)
  return r?recordingTitle(r):(parts[i].raw?'Clip ':'New section ')+(i+1)
 }
 async function load(ids){
  if(active)throw Error('Finish recording before editing.')
  if(!ids.length)throw Error('Choose a game or a board recording.')
  const source=await api('timeline-load',{ids})
  return open(source)
 }
 async function open(source){
  const checked=await api('timeline-preview',{parts:source})
  close();stopEngine();go('timeline')
  parts=source;views=checked;undo=[];redo=[];flip=dirty=false;raw=null
  html('view','<div class="cutdesk"><section class="cutleft"><div class="spread" id="cuttitle"></div><div class="board" id="cutboard"></div><div id="cutnav"></div></section><section class="panel cutright"><div class="spread cutbar"><b>Session moves</b><div class="row">'+cmd('add','Add games','plus')+icon('raw','activity','Inspect board recording')+'</div></div><div id="cutlist"></div><div id="cuttools"></div></section></div>')
  rebuild(0,0)
 }
 // Each segment spans its inclusive frame or move range, including the setup.
 const tint=i=>'tone'+i%5
 function track(id,count,ranges){
  const isRaw=id==='raw'
  const bars=ranges.map((r,i)=>{
   const width=(r.last-r.first+1)*100/count
   const name=isRaw?'Game '+(i+1):gameName(i)
   const moves=Math.ceil(r.plies/2)+' move'+(r.plies<=2?'':'s')
   const hint=[name,moves,isRaw?'Frames '+(r.first+1)+'–'+(r.last+1):'',...r.issues].filter(Boolean).join(' · ')
   const title=isRaw?'Game '+(i+1):r.number?'Game '+r.number:'Part '+(i+1)
   return '<button data-act="tl-'+(isRaw?'estimate':'seek')+'" data-value="'+(isRaw?i:r.first)+'" data-band="'+i+'" class="gameband '+tint(i)+(r.issues.length?' uncertain':'')+'" style="left:'+100*r.first/count+'%;width:'+width+'%" aria-label="'+esc(hint)+'" title="'+esc(hint)+'">'+
    '<span class="bandindex">'+(isRaw?i+1:r.number||i+1)+'</span><span class="bandname">'+title+'</span><span class="bandmoves">'+moves+'</span></button>'
  }).join('')
  return '<div class="gametrack" id="'+id+'track"><div class="bandrail">'+bars+'<div class="bandhead"></div></div>'+
   '<div class="bandselection"></div><input id="'+id+'range" aria-label="'+(isRaw?'Recorded frame':'Session position')+'" type="range" min="0" max="'+(count-1)+'"></div>'
 }
 function cursor(id,p,index,first,last){
  const rail=$(id+'track'),range=$(id+'range'),count=Number(range.max)+1
  range.value=p
  rail.style.setProperty('--cursor',100*(p+.5)/count+'%')
  rail.querySelector('.playing')?.classList.remove('playing')
  rail.querySelector('[data-band="'+index+'"]')?.classList.add('playing')
  if(first!=null){
   const bar=rail.querySelector('.bandselection')
   bar.style.left=(100*first/count)+'%'
   bar.style.width=(100*Math.max(0,last-first+1)/count)+'%'
   rail.querySelector('.picked')?.classList.remove('picked')
   if(raw.estimated&&raw.chosen>=0)rail.querySelector('[data-band="'+raw.chosen+'"]')?.classList.add('picked')
  }
 }
 function rebuild(index,n){
  points=[]
  const ranges=[]
  const htmls=parts.map((part,i)=>{
   const v=views[i],begin=points.length
   const h=list.find(x=>x.id===part.source)?.h
   const time=h?.FirstMoveAt?.slice(11,19)||h?.Time||''
   points.push({i,n:0})
   let moves=part.moves.map((move,j)=>{
    const p=points.length,st=v.line[j+1]
    points.push({i,n:j+1})
    const label=st?st.label:move.slice(0,2)+'→'+move.slice(2)
    return '<button class="cutmove '+(!st?'blocked':st.review?'flagged':'')+'" data-act="tl-seek" data-value="'+p+'" title="'+esc(st?.review?'Check recorded move':move)+'">'+esc(label)+'</button>'
   }).join('')
   const issues=v.problem?['Repair move']:v.line.some(st=>st.review)?['Check score']:[]
   ranges.push({first:begin,last:points.length-1,plies:part.moves.length,number:part.source,issues})
   return '<div class="cutsection '+tint(i)+'" data-section="'+i+'"><button data-act="tl-seek" data-value="'+begin+'" class="cutstart spread"><span class="clip"><i class="trackkey"></i>'+esc(gameName(i)+(time?' · '+time:''))+'</span><small>'+esc(v.problem?'Repair move':result(v.result))+'</small></button><div class="cutmoves">'+(moves||'<small>Add a move or remove this game.</small>')+'</div></div>'
  })
  html('cutlist',htmls.join(''))
  const blocked=views.some(v=>v.problem||v.line.length===1)
  html('top','<div class="row">'+icon('exit','arrow-left','Back to recordings')+'<div><h1>Session editor</h1><div class="subtitle">'+parts.length+' game'+(parts.length===1?'':'s')+' · Originals kept</div></div></div><div class="row">'+icon('undo','undo-2','Undo',!undo.length)+icon('redo','rotate-cw','Redo',!redo.length)+cmd('save','Save session','check','primary',blocked)+'</div>')
  html('cutnav',track('cut',points.length,ranges)+'<div class="spread cutstep">'+icon('flip','repeat-2','Flip board')+'<div class="row">'+icon('prevgame','chevrons-left','Previous game')+icon('prev','chevron-left','Previous position')+'<small id="cutcount"></small>'+icon('next','chevron-right','Next position')+icon('nextgame','chevrons-right','Next game')+'</div>'+icon('end','arrow-right','Go to last position')+'</div>')
  $('cutrange').oninput=e=>jump(+e.target.value)
  jump(slot(index,Math.min(n,parts[index].moves.length)))
 }
 function shown(){
  const {i,n}=here(),v=views[i]
  return v.line[Math.min(v.line.length-1,n-(mode==='replace'?1:0))]
 }
 function paintEditor(){
  const {i,n}=here(),v=views[i],st=shown(),invalid=!v.line[n],problem=v.problem
  const label=invalid?'Move needs repair':n?v.line[n].label:'Start'
  const title=mode?(mode==='replace'?'Replace '+(v.line[n]?.san||parts[i].moves[n-1]):'Insert a move')+' · '+(st.turn==='w'?'White':'Black')+' to move':label
  html('cuttitle','<strong class="clip">'+esc(gameName(i))+'</strong><span>'+esc(title)+'</span>')
  html('cutboard',board(st,flip,pick,!!mode))
  cursor('cut',pos,i)
  $('cutlist').querySelector('.playing')?.classList.remove('playing')
  $('cutlist').querySelector('[data-section="'+i+'"]').classList.add('playing')
  $('cutcount').textContent=(pos+1)+' / '+points.length
  const box=$('cutlist')
  box.querySelector('.current')?.classList.remove('current')
  const now=box.querySelector('[data-value="'+pos+'"]')
  now.classList.add('current')
  const r=now.getBoundingClientRect(),b=box.getBoundingClientRect()
  if(r.top<b.top||r.bottom>b.bottom)box.scrollTop+=r.top-b.top-b.height/2
  const warn=problem?'<button class="cutwarn" data-act="tl-seek" data-value="'+slot(i,problem)+'">Illegal move '+esc(parts[i].moves[problem-1])+'. Jump to repair →</button>':
   v.line[n]?.review?'<small class="cutwarn">Check this move against the recording.</small>':''
  const valid=n<v.line.length
  const tools=mode?'<div class="spread"><small>Select a piece, then its destination.</small>'+cmd('cancel','Cancel')+'</div>':
   '<div class="row wrap">'+cmd('replace','Change move','pencil-line','slim',!n||n>v.line.length||!v.line[n-1]?.legal.length)+cmd('insert','Insert','plus','slim',!valid||!st.legal.length)+cmd('delete','Delete','circle-minus','slim',!n)+icon('trim','list-restart','Trim after this move',!valid||!n||n===parts[i].moves.length)+'</div>'+
   '<div class="row wrap">'+cmd('split','Split here','layers','slim',!n||!valid)+cmd('join','Join previous','','slim',!i)+cmd('remove','Exclude game','','slim',parts.length===1)+'</div>'
  html('cuttools',warn+tools)
 }
 async function change(next,i,n,history='edit'){
  const checked=await api('timeline-preview',{parts:next})
  const prev={parts,pos}
  if(history==='undo'){redo.push(prev);undo.pop()}
  else if(history==='redo'){undo.push(prev);redo.pop()}
  else {undo.push(prev);if(undo.length>60)undo.shift();redo=[]}
  close();parts=next;views=checked;dirty=true
  rebuild(i,n)
 }
 async function square(c){
  if(!mode||busy)return
  const legal=shown().legal,choices=legal.filter(m=>m.slice(0,4)===pick+c)
  if(!choices.length){pick=pick!==c&&legal.some(m=>m.startsWith(c))?c:'';paintEditor();return}
  if(choices.length>1)return modal('Promote pawn',choices.map(m=>button('tl-promote',({q:'Queen',r:'Rook',b:'Bishop',n:'Knight'})[m[4]],'','','data-value="'+m+'"')).join(' '))
  await action('promote',choices[0])
 }
 function picker(append){
  const rows=list.filter(r=>!r.trash&&r.count).sort((a,b)=>a.id-b.id)
  if(!rows.length)return filesDialog()
  const opts=rows.map(r=>[r.id,(recordingTitle(r)==='Game '+r.id?'':'#'+r.id+' · ')+recordingTitle(r)+' · '+day(r.h.Date)+' · '+Math.ceil(r.count/2)+' moves'])
  modal(append?'Add games':'Edit a session','<div class="stack"><small>Include every saved score in this range, even undated board games. Order follows library numbers.</small>'+drop('cutfrom','First game',opts,rows[Math.max(0,rows.length-7)].id)+drop('cutto','Last game',opts,rows.at(-1).id)+'</div>',
   cmd('raw','Board recording','activity')+cmd(append?'append':'range',append?'Add games':'Open timeline','arrow-right','primary'))
 }
 async function filesDialog(){
  const choices=await api('timeline-recordings')
  if(!choices.length)throw Error('No raw board recordings on this Mac.')
  const opts=choices.map(r=>[r.name,(r.name.endsWith('.bin')?'Memory · ':'Live · ')+r.name.replace(/^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d).*/,'$1-$2-$3 · $4:$5:$6')+' · '+Math.ceil(r.size/1024)+' KB'])
  modal('Board recording','<div class="stack">'+drop('cutfile','Saved on this Mac',opts,opts[0][0])+'<small>Step through individual sensor changes, including lifted pieces. File times indicate when Relay captured or downloaded the data.</small></div>',cmd('frames','Inspect recording','arrow-right','primary'))
 }
 function selectEstimate(i){
  const r=raw.ranges[i]
  raw.chosen=i
  raw.estimated=!!raw.ranges.length
  raw.inferredStart=!!(r||raw.ranges[0])?.inferred
  raw.first=r?.first??raw.ranges[0]?.first??Math.max(0,raw.frames.findIndex(f=>f.setup))
  raw.last=r?.last??raw.ranges.at(-1)?.last??raw.frames.length-1
  raw.p=raw.first
  raw.flip=r?.flip??raw.ranges[0]?.flip??false
  rawPaint()
 }
 function rawPaint(){
  const {frames,first,last,p,flip,ranges,estimated,chosen}=raw,s=frames[p]
  const i=ranges.findIndex(r=>r.first<=p&&p<=r.last),current=ranges[i]
  html('rawboard',board(s,flip,'',false))
  cursor('raw',p,i,first,last)
  html('rawlabel','<b>Frame '+(p+1)+' of '+frames.length+'</b><small>'+esc([s.time?.slice(11,19),s.setup?'Setup':''].filter(Boolean).join(' · '))+'</small>')
  $('rawspan').textContent=(estimated?(chosen<0?'All games':'Game '+(chosen+1)):'Manual range')+' · '+(first<=last?'Frames '+(first+1)+'–'+(last+1):'End precedes start')
  $('rawturn').parentElement.hidden=estimated||raw.inferredStart||frames[first].setup
  $('rawclip').disabled=first>=last
  $('rawselect').value=estimated?String(chosen):'manual'
  const note=current?.issues.join(' · ')
  html('rawstatus',current?'<span class="trackkey '+tint(i)+'"></span>Game '+(i+1)+' · '+Math.ceil(current.plies/2)+(current.plies<=2?' move':' moves')+(note?' · <strong>'+esc(note)+'</strong>':''):'Outside estimated games')
 }
 async function frames(){
  const name=val('cutfile')
  const {frames:seq,ranges}=await api('timeline-frames',{name})
  raw={name,frames:seq,ranges}
  const choices=[[-1,'All estimated games'],...ranges.map((r,i)=>[i,'Game '+(i+1)+' · '+Math.ceil(r.plies/2)+(r.plies<=2?' move':' moves')+(r.issues.length?' · Check':'')])]
  const selector='<select id="rawselect" aria-label="Choose estimated game" '+(!ranges.length?'disabled':'')+'>'+opts(choices,-1)+'<option value="manual" disabled>Manual range</option></select>'
  modal('Board recording','<div class="rawgrid"><div id="rawboard" class="board"></div><div class="stack"><div class="spread" id="rawlabel"></div><div class="row">'+icon('frameprev','chevron-left','Previous frame')+icon('framenext','chevron-right','Next frame')+cmd('setup','Next setup')+icon('rotate','repeat-2','Rotate raw board')+'</div>'+selector+'<div class="row">'+cmd('first','Mark start')+cmd('last','Mark end')+'</div><b id="rawspan"></b>'+drop('rawturn','Turn at start',[['w','White'],['b','Black']],'w')+'<small>For a midgame start, orient White at the bottom. Castling and en passant rights are unknown and omitted.</small></div></div>'+
   '<div class="spread bandlabel"><b>'+ranges.length+' estimated game'+(ranges.length===1?'':'s')+'</b><span id="rawstatus"></span></div>'+track('raw',seq.length,ranges)+
   '<small class="bandhelp">'+(ranges.length?'Select a colored section to edit one game. Gray gaps are unassigned. Amber stripes mark scores to check.':'No clear game boundaries. Mark a start and end manually.')+'</small>',
   cmd('raw','Other file')+button('tl-clip',page==='timeline'?'Append range':'Edit range','arrow-right','primary','id="rawclip"'),true)
  $('rawrange').oninput=e=>{raw.p=+e.target.value;rawPaint()}
  $('rawselect').onchange=e=>selectEstimate(+e.target.value)
  selectEstimate(-1)
 }
 function customFen(){
  const fr=raw.frames[raw.first]
  if(fr.setup)return ''
  const s=raw.flip?Array.from(fr.board).reverse().join(''):fr.board
  return s.match(/.{8}/g).map(rank=>rank.replace(/\.+/g,x=>x.length)).join('/')+' '+val('rawturn')+' - - 0 1'
 }
 async function action(a,v){
  if(busy)return
  busy=true
  try{
   if(a==='choose')return await picker(false)
   if(a==='add')return await picker(true)
   if(a==='session')return await load(cleanBatch(prefs.lastSession||[]))
   if(a==='one')return await load([game.id])
   if(a==='selected')return await load([...selected].sort((x,y)=>x-y))
   if(a==='raw')return await filesDialog()
   if(a==='frames')return await frames()
   if(a==='estimate')return selectEstimate(+v)
   if(['first','last','frameprev','framenext','setup','rotate'].includes(a)){
    if(a==='first'||a==='last'){raw[a]=raw.p;raw.estimated=false;if(a==='first')raw.inferredStart=false}
    if(a==='frameprev')raw.p=Math.max(0,raw.p-1)
    if(a==='framenext')raw.p=Math.min(raw.frames.length-1,raw.p+1)
    if(a==='rotate')raw.flip=!raw.flip
    if(a==='setup'){
     let target=raw.frames.findIndex((f,k)=>f.setup&&k>raw.p)
     if(target<0)target=raw.frames.findIndex(f=>f.setup)
     if(target>=0)raw.p=target
    }
    return rawPaint()
   }
   if(['range','append','clip'].includes(a)){
    let extra
    if(a==='clip'){
     const {name,first,last,flip,estimated}=raw
     extra=await api('timeline-clip',{name,first,last,flip,estimated,inferred:raw.inferredStart,fen:estimated||raw.inferredStart?'':customFen()})
    }else{
     const ids=list.filter(r=>!r.trash&&r.count&&r.id>=+val('cutfrom')&&r.id<=+val('cutto')).map(r=>r.id).reverse()
     if(!ids.length)throw Error('Choose the earlier game first.')
     if(a==='range')return await load(ids)
     extra=await api('timeline-load',{ids:ids.filter(id=>!parts.some(p=>p.source===id))})
     if(!extra.length)throw Error('These games are already in this session.')
    }
    if(page!=='timeline')return await open(extra)
    return await change(parts.concat(extra),parts.length,0)
   }
   const {i,n}=here()
   if(a==='exit'&&dirty)return modal('Leave the session?','<p>Your edits have not been saved. The original recordings are safe.</p>',cmd('discard','Discard edits')+cmd('keep','Keep editing','','primary'))
   if(a==='exit'||a==='discard'){close();raw=null;parts=views=points=undo=redo=[];return home()}
   if(a==='keep')return close()
   if(a==='save'){
    const saved=await api('timeline-save',{parts})
    prefs=await api('settings');await refresh();dirty=false;raw=null;parts=views=points=undo=redo=[];home()
    return toast(saved.warning||'Session ready · '+saved.ids.length+' saved')
   }
   if(a==='flip'){flip=!flip;return paintEditor()}
   if(a==='prevgame'||a==='nextgame')return jump(slot(Math.min(parts.length-1,Math.max(0,i+(a==='nextgame'?1:-1))),0))
   if(a==='seek'||a==='prev'||a==='next'||a==='end')return jump(a==='seek'?+v:a==='prev'?pos-1:a==='next'?pos+1:points.length-1)
   if(a==='insert'||a==='replace'||a==='cancel'){mode=a==='cancel'?'':a;pick='';return paintEditor()}
   if(a==='undo'||a==='redo'){
    const item=(a==='undo'?undo:redo).at(-1)
    if(!item)return
    let k=0,at=item.pos
    while(at>item.parts[k].moves.length)at-=item.parts[k++].moves.length+1
    return await change(item.parts,k,at,a)
   }
   if(a==='trim')return modal('Trim the rest of this game?',
    '<p>Remove '+(parts[i].moves.length-n)+' later half-moves from this section. Other games stay in place.</p>',
    cmd('keep','Cancel')+cmd('trimmed','Trim here','','primary'))
   if(a==='split')return modal('Start a game after '+views[i].line[n].label+'?',
    '<p>Choose the starting board for the moves that follow. Both sections stay editable.</p>',
    cmd('reset','Starting setup','chess-rook')+cmd('continue','Current position','layers','primary'))
   const next=copy(parts),p=next[i]
   if(a==='promote'){
    p.moves.splice(mode==='replace'?n-1:n,mode==='replace'?1:0,v)
    return await change(next,i,mode==='replace'?n:n+1)
   }
   if(a==='trimmed'){p.moves.length=n;return await change(next,i,n)}
   if(a==='delete'){p.moves.splice(n-1,1);return await change(next,i,n-1)}
   if(a==='reset'||a==='continue'){
    const right={fen:a==='reset'?start:views[i].line[n].fen,variant:a==='continue'&&p.variant,moves:p.moves.splice(n)}
    next.splice(i+1,0,right)
    return await change(next,i+1,0)
   }
   if(a==='join'){
    const before=next[i-1].moves.length
    next[i-1].moves.push(...p.moves);next.splice(i,1)
    return await change(next,i-1,before)
   }
   if(a==='remove'){next.splice(i,1);return await change(next,Math.min(i,next.length-1),0)}
  }finally{busy=false}
 }
 document.addEventListener('keydown',e=>{
  if(busy||/TEXTAREA|SELECT/.test(e.target.tagName))return
  if($('modal').open&&$('rawrange')&&['ArrowLeft','ArrowRight'].includes(e.key)){
   e.preventDefault();action(e.key==='ArrowLeft'?'frameprev':'framenext').catch(fail);return
  }
  if(page!=='timeline'||$('modal').open)return
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z'){e.preventDefault();action(e.shiftKey?'redo':'undo').catch(fail);return}
  if(e.key==='Escape'){action('cancel').catch(fail);return}
  if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){
   e.preventDefault();jump(e.key==='Home'?0:e.key==='End'?points.length-1:pos+(e.key==='ArrowLeft'?-1:1))
  }
 })
 return {action,square}
})()
