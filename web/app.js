const $=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)]
const audio=$('#audio'), input=$('#text'), modal=$('#modal')
const node=(tag,text)=>{const el=document.createElement(tag);el.textContent=text;return el}
const icon=id=>'<svg><use href="#'+id+'"/></svg>'
let mode='topic',tracks=[],track,index=0,url,peaks=[],seq=0,statusKey='',retryTag='',busy=false
let drafts={topic:'',manual:'',auto:''}
const names={rock:'얼터너티브 록',garage:'UK 개러지 팝',dream:'드림 팝',auto:'AI 자동 선택'}
const modes={topic:'반자동',auto:'완전자동',manual:'수동'}
const info={topic:'주제를 적으면 AI가 가사와 편곡을 만들어요.',auto:'AI가 화자의 시점에서 주제와 가사, 편곡을 정해요.',manual:'쓴 가사를 그대로 사용하고 분위기와 코드를 맞춰요.'}
const detail={vocal:'보컬을 앞세운 5Hz 모델 편곡',text2music:'가사와 스타일로 만든 자유 편곡',cover:'반주를 참고해 만든 편곡',guide:'코드와 리듬 확인용 반주'}
function settings(){return {mode,text:input.value,voice:$('#voice').value,style:$('#style').value,render:$('#render').value}}
function selectMode(m){
 drafts[mode]=input.value;mode=m;input.value=drafts[m]
 all('#modes button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode==mode))
 $('#explain').textContent=info[m];$('#input').hidden=m=='auto'
 $('#inputLabel').textContent=m=='manual'?'직접 쓴 가사':'곡 주제'
 input.placeholder=m=='manual'?'가사를 붙여 넣으세요. 빈 줄로 구간을 나누거나 [Verse], [Chorus]를 넣을 수 있어요. 최대 64줄.':'예) 특이점이 오고 있는 지금, 네가 느끼는 감정이나 생각을 노래해 줘.'
 input.rows=m=='manual'?8:4;input.required=m!='auto'
 $('#flow span:nth-of-type(2)').textContent=m=='manual'?'가사·편곡':'작사·편곡'
 input.oninput()
}
input.oninput=()=>$('#count').textContent=input.value.length+' / 2400'
all('#modes button').forEach(b=>b.onclick=()=>selectMode(b.dataset.mode))
function load(data){selectMode(data.mode);input.value=data.text;input.oninput();$('#style').value=data.style;$('#render').value=data.render;$('#voice').value=data.agent_song?.voice||data.voice||'original';modal.close();$('#create').scrollIntoView({block:'nearest'})}
selectMode(mode)
const clock=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
function art(tag){
 const c=$('#art').getContext('2d',{willReadFrequently:true}),seed=parseInt(tag.slice(-5),16)
 const g=c.createLinearGradient(0,0,230,600)
 ;['#252047','#80548e','#f87b6a','#ffb367','#341833'].forEach((v,i)=>g.addColorStop([0,.33,.57,.74,1][i],v))
 c.fillStyle=g;c.fillRect(0,0,600,600)
 let r=seed;const rand=()=>((r=Math.imul(r,1664525)+1013904223>>>0)/4294967296)
 for(let i=0;i<240;i++){c.fillStyle='rgba(255,239,220,'+rand()+')';c.fillRect(rand()*600,rand()*260,2,2)}
 c.save();c.translate(310,276);c.rotate(-.36)
 const glow=c.createRadialGradient(0,0,100,0,0,290)
 glow.addColorStop(0,'#ffe6a6');glow.addColorStop(.5,'#ff713444');glow.addColorStop(1,'#ffc45200')
 c.fillStyle=glow;c.fillRect(-300,-300,600,600)
 for(let i=0;i<46;i++){
 c.strokeStyle=i%7===0?'#fff8cf':'rgba(255,218,150,'+(1-i/48)+')';c.lineWidth=rand()*3
 c.beginPath();c.ellipse(0,0,130+i*6,19+i*.58,0,0,7);c.stroke()
 }
 c.fillStyle='#18122e';c.beginPath();c.arc(0,0,115,0,7);c.fill();c.lineWidth=5;c.strokeStyle='#ffe9bc';c.stroke()
 for(let i=0;i<35;i++){c.beginPath();c.strokeStyle='rgba(255,197,113,'+(1-i/35)+')';c.lineWidth=rand()*4;c.ellipse(0,-2,165+i*6,12+i*.85,0,0,Math.PI);c.stroke()}
 c.restore()
 for(let y=375;y<680;y+=6){
 c.beginPath();for(let x=0;x<=600;x+=2){const z=y+25*Math.sin(x/77+y/74+seed)+12*Math.sin(x/36-y/35)+4*Math.sin(x/13+y/29)-.00052*(x-300)**2;c.lineTo(x,z)}
 c.lineTo(600,700);c.lineTo(0,700);c.fillStyle='#151428';c.fill();c.strokeStyle='rgba(255,134,113,'+Math.max(.13,(650-y)/320)+')';c.lineWidth=1.5;c.stroke()
 }
 const px=c.getImageData(0,0,600,600);for(let i=0;i<px.data.length;i+=4){const n=(rand()-.5)*30;for(let j=0;j<3;j++)px.data[i+j]+=n}c.putImageData(px,0,0)
}
function paint(){
 if(!track)return
 const c=$('#peaks'),w=c.width=c.clientWidth*2,h=c.height=c.clientHeight*2,ctx=c.getContext('2d')
 const duration=track.versions[index].seconds,t=audio.currentTime||0
 $('#elapsed').textContent=clock(t)+' / '+clock(duration)
 $('#progress').value=t/duration*1000
 for(let i=0;i<w;i+=7){
 const v=(peaks[Math.floor(i/w*peaks.length)]||0)*h
 ctx.fillStyle=i<=w*t/duration?'#ff986e':'#bea9f3'
 ctx.fillRect(i,(h-v)/2,4,Math.max(3,v))
 }
}
function updatePlay(){
 const playing=!audio.paused
 $('#toggle').innerHTML=icon(playing?'pause':'play')
 $('#toggle').setAttribute('aria-label',playing?'일시정지':'재생')
 all('.track').forEach((b,i)=>b.querySelector('use').setAttribute('href','#'+(i==index&&playing?'pause':'play')))
}
function toggle(){if(audio.paused)audio.play().catch(()=>$('#status').textContent='재생을 시작하지 못했어요. 다시 눌러 주세요.');else audio.pause()}
async function listen(i,start){
 const id=++seq
 audio.pause();audio.removeAttribute('src');audio.load();if(url)URL.revokeObjectURL(url)
 index=(i+track.versions.length)%track.versions.length
 const v=track.versions[index]
 $('#version').textContent=v.label+(singer(track)&&v.mode!=='guide'?' · '+singer(track):'');updatePlay()
 $('#download').href='/audio/'+v.key;$('#download').download=named(track)+' - '+v.label+'.wav'
 all('#versions>div').forEach((row,j)=>row.classList.toggle('chosen',j==index))
 peaks=[];paint();$('#toggle').disabled=true
 try{
 const res=await fetch('/audio/'+v.key);if(!res.ok)throw Error()
 const blob=await res.blob(),buffer=await blob.arrayBuffer()
 if(id!=seq)return
 audio.src=url=URL.createObjectURL(blob);$('#toggle').disabled=false
 if(start)toggle()
 const decoded=await new OfflineAudioContext(1,1,24000).decodeAudioData(buffer)
 if(id!=seq)return
 const x=decoded.getChannelData(0),n=Math.ceil(x.length/480)
 for(let j=0;j<x.length;j+=n){let total=0;for(let k=j;k<Math.min(j+n,x.length);k++)total+=x[k]*x[k];peaks.push(Math.sqrt(total/n))}
 const max=Math.max(.001,...peaks);peaks=peaks.map(v=>Math.pow(v/max,.7)*.95);paint()
 }catch{if(id==seq)$('#status').textContent='음원을 불러올 수 없어요. 로컬 파일을 확인해 주세요.'}
}
function singer(t){
 const req=t?.request
 return req?.agent_song?.voice_name||({gpchan:'지피쨩',gemchan:'젬쨩',claudechan:'클로드쨩'})[req?.voice]||''
}
function named(t){return t.title+(singer(t)?' · '+singer(t):'')}
function choose(t){
 track=t;$('#song').value=t.tag;$('#title').textContent=t.title
 $('#meta').textContent=names[t.style]+'  ·  '+t.bpm+' BPM  ·  '+(t.key||'A major')
 art(t.tag);$('#lyrics').textContent=t.lyrics;$('#brief pre').textContent=(t.request?.agent_song?'에이전트 작사 · ':t.request?modes[t.request.mode]+' · ':'')+t.brief+'\n'+t.tag
 $('#versions').replaceChildren()
 t.versions.forEach((v,i)=>{
 const row=node('div',''),b=node('button',''),link=node('a',''),txt=node('span',v.label)
 b.className='track';b.innerHTML=icon('play');txt.append(node('small',detail[v.mode]));b.append(txt)
 b.onclick=()=>i===index&&!$('#toggle').disabled?toggle():listen(i,true)
 link.innerHTML=icon('down');link.href='/audio/'+v.key;link.download=named(t)+' - '+v.label+'.wav';link.title=v.label+' 다운로드';link.setAttribute('aria-label',link.title)
 row.append(b,node('time',clock(v.seconds)),link);$('#versions').append(row)
 })
 const dest=$('#chords');dest.replaceChildren(node('small','가이드 반주 기준 · 한 칸에 한 마디'))
 let part,group;t.bars.forEach(b=>{if(part!==b.part){part=b.part;group=node('div','');dest.append(node('strong',part),group)}group.append(node('span',b.chord))})
 listen(0,false)
}
async function refresh(tag){
 const res=await fetch('/library');tracks=await res.json()
 $('#empty').hidden=!!tracks.length;$('#take').hidden=$('#song').hidden=!tracks.length
 $('#song').replaceChildren(...tracks.map(t=>new Option(named(t)+' · '+t.tag.slice(8,10)+'.'+t.tag.slice(10,12)+' '+t.tag.slice(13,15)+':'+t.tag.slice(15,17),t.tag)))
 if(tracks.length)choose(tracks.find(t=>t.tag==tag)||tracks[0])
}
$('#song').onchange=e=>choose(tracks.find(t=>t.tag==e.target.value))
$('#toggle').onclick=toggle;$('#prev').onclick=()=>listen(index-1,true);$('#next').onclick=()=>listen(index+1,true)
audio.onplay=audio.onpause=updatePlay;audio.ontimeupdate=paint;window.onresize=paint
$('#progress').oninput=e=>{if(audio.duration)audio.currentTime=e.target.value/1000*audio.duration}
all('#tabs button').forEach(b=>b.onclick=()=>all('#tabs button').forEach(t=>{t.classList.toggle('on',t===b);$('#'+t.dataset.tab).hidden=t!==b}))
$('#reuse').onclick=()=>load(track.request||{mode:'topic',text:track.brief,style:track.style,render:'all'})
$('#close').onclick=()=>modal.close();$('#studio').onclick=()=>window.scrollTo(0,0)
function list(saved){
 $('#dialogTitle').textContent=saved?'프리셋':'곡 보관함'
 const box=$('#items');box.replaceChildren();$('#store').hidden=!saved
 const items=saved?JSON.parse(localStorage.getItem('presets')||'[]'):tracks
 if(!items.length)box.textContent=saved?'저장한 프리셋이 없어요.':'저장한 곡이 없어요.'
 items.forEach((item,i)=>{
 const row=node('div',''),b=node('button',saved?item.name:named(item)+' · '+item.versions.length+'개 버전')
 b.onclick=()=>{if(saved)load(item);else{choose(item);modal.close();$('#desk').scrollIntoView({block:'nearest'})}};row.append(b)
 if(saved){const del=node('button','삭제');del.onclick=()=>{items.splice(i,1);localStorage.setItem('presets',JSON.stringify(items));list(true)};row.append(del)}
 else row.append(node('small',item.tag.slice(4,12)))
 box.append(row)
 })
 if(!modal.open)modal.showModal()
}
$('#presets').onclick=()=>list(true);$('#history').onclick=()=>list(false)
$('#store').onclick=()=>{const name=prompt('프리셋 이름',modes[mode]+' · '+names[$('#style').value]);if(name?.trim()){const a=JSON.parse(localStorage.getItem('presets')||'[]');a.unshift({...settings(),name});localStorage.setItem('presets',JSON.stringify(a));list(true)}}
async function poll(){
 try{
 const res=await fetch('/status'),s=await res.json()
 const key=JSON.stringify(s);if(key===statusKey)return;const wasBusy=busy;statusKey=key;busy=s.busy
 $('#check span').textContent=s.gpu||'GPU 연결 확인';$('#check').classList.toggle('ready',!!s.gpu)
 $('#generate').disabled=$('#check').disabled=busy;$('#check span').textContent=busy&&s.action==='check'?'연결 중…':s.gpu||'GPU 연결 확인'
 $('#voiceField').hidden=!s.voices;const phases={connect:0,setup:0,lyrics:1,vocal:2,text2music:2,cover:2,save:3,done:4}
 const titles={connect:'GPU 연결 중',setup:'실행 환경 준비 중',lyrics:'작사·편곡 중',vocal:'보컬 강조 버전 생성 중',text2music:'텍스트 기반 생성 중',cover:'코드 가이드 적용 중',save:'로컬 저장 중'}
 all('#flow span').forEach((el,i)=>el.className=s.action==='check'?'':i===phases[s.stage]?'active':i<phases[s.stage]?'done':'')
 $('#generate span').textContent=busy?titles[s.stage]||'진행 중':'노래 생성'
 $('#status').textContent=busy&&s.action!=='check'?'창을 닫아도 로컬 서버가 켜져 있으면 계속 진행해요.':s.message
 retryTag=s.tag;$('#retry').hidden=!(s.stage==='error'&&s.tag)
 if(!busy&&s.tag&&wasBusy)await refresh(s.tag)
 }catch{$('#status').textContent='로컬 서버 연결이 끊겼어요. Studio.cmd를 실행해 주세요.';statusKey=''}
}
async function post(action,payload){
 if(busy)return
 try{const r=await fetch('/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
 if(!r.ok){$('#status').textContent=(await r.json()).message;return}
 await poll()}catch{$('#status').textContent='로컬 서버 연결을 확인해 주세요.'}
}
$('#create').onsubmit=e=>{e.preventDefault();post('generate',settings())}
$('#check').onclick=()=>post('check',{});$('#retry').onclick=()=>post('resume',{tag:retryTag})
refresh();poll();setInterval(poll,1800)
