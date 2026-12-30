let state={},linked=false,socket,lastFrame=0,held=null,velocity={v:0,w:0};
let selected='',manual=false,backend='',listKey='',sceneKey='',inFlight=0,journeyLength=0;
const webotsIds=Object.fromEntries(Object.entries(places).map(([k,v])=>[v[3],k]));
const num=(n,d=2)=>Number.isFinite(n)?n.toFixed(d):'—';
const reasonText={drop_left:'左方落差',drop_right:'右方落差',tof_left_lost:'左 ToF 斷線',
  tof_right_lost:'右 ToF 斷線',soft_stop:'已按下軟急停',vision_stop:'視覺偵測到風險',
  vision_lost:'等待相機',scan_lost:'等待雷達',link_lost:'心跳中斷',command_lost:'指令逾時',
  lidar_stop:'前方有障礙物',cliff:'地面落差',waiting:'等待安全資料'};
const phaseText={pending:'等待仲裁',running:'導航中',arrived:'已到達',cancelled:'已取消導航',
  unlocalized:'尚未定位',localizing:'定位中',server_offline:'導航服務離線',blocked:'前方沒有可用路線',rejected:'目標被拒絕'};
function normalizeWebots(d){
  const s=d.safety||{}, live=d.safety_live!==false, valid=d.pose_live!==false;
  const target=webotsIds[d.active_destination]||d.active_destination;
  const reason=!live?'waiting':s.soft_estop?'soft_stop':s.tof_cliff_estop?'cliff':s.stair_estop?'vision_stop':
    s.proximity_estop?'lidar_stop':s.speed_scale===0?'vision_stop':'';
  return {...d,profile:'webots',status:{state:reason?'stop':s.speed_scale<1?'slow':(s.cmd_v||s.cmd_w)?'cruise':'ready',
    reason,latched:!!s.soft_estop,can_reset:live&&!s.tof_cliff_estop&&!s.stair_estop&&!s.proximity_estop,
    mode:target?'nav':held!==null?'web':'idle',scale:live?s.speed_scale:null},
    safety:live?s:{},
    wheels:live?{v:s.cmd_v,w:s.cmd_w}:null,ground:live?{left:s.tof_left_m,right:s.tof_right_m}:{},
    lights:{colors:live?[s.led_hex]:[]},route:{map_id:'hkuspace_10f',stations:campus.stations,
      pose:valid?d.robot_pose:null,localized:valid,target,phase:target?'running':'idle',
      path:target&&d.plan_live!==false?d.plan_pts:[]}};
}
function send(op,data={}){
  if(!socket||socket.readyState!==1||(!linked&&op!=='login'))return;
  let m={op,...data};
  if(backend==='webots'){
    m=({station:{action:'dispatch',destination:places[data.name]?.[3]},
      scene:{action:'demo_scenario',scenario:data.name},drive:{action:'teleop',v:data.v*.4,w:data.w*.8},
      stop:{action:'estop',active:true},reset:{action:'estop',active:false},cancel:{action:'cancel'},
      door:{action:'lift_door',cmd:data.cmd}})[op];
    if(!m)return;
  }
  socket.send(JSON.stringify(m));
}
function ready(){
  const s=state.status;
  return linked && s && !s.reason && !s.latched && s.state!=='stop' && state.wheels && !state.wheels.watchdog;
}
function selectPlace(id,scroll){
  if(!id||state.route?.target||held!==null||!Object.hasOwn(state.route?.stations||{},id))return;
  selected=id;manual=false;$('search').value='';
  render(state);
  if(scroll) $('destinations').querySelector('[aria-pressed=true]')?.scrollIntoView({block:'nearest'});
}
function buildList(stations){
  const q=$('search').value.trim().toLowerCase(),keys=Object.keys(stations);
  const key=JSON.stringify([keys,q]);
  if(key!==listKey){
    listKey=key;
    const box=$('destinations');box.replaceChildren();
    let lastGroup;
    for(const id of keys){
      if(q&&!(label(id)+' '+id).toLowerCase().includes(q))continue;
      const [no,name,iconId]=places[id]||['',id,'pin'];
      const type=no?'room':iconId==='leaf'?'garden':'service';
      if(lastGroup&&type!==lastGroup){
        const rule=document.createElement('div');rule.className='divider';box.append(rule);
      }
      lastGroup=type;
      const el=document.createElement('button');
      el.className='dest '+type;el.dataset.id=id;
      if(no)el.dataset.room='';
      el.innerHTML='<span class="badge">'+icon(iconId)+'</span><span class="caption">'+(no?'<b>'+no+'</b>':'')+'<span></span></span><span class="radio">'+icon('check',14)+'</span>';
      el.querySelector('.caption span').textContent=name;
      el.onclick=()=>selectPlace(id,!!q);
      box.append(el);
    }
    if(!box.children.length)box.textContent=q?'找不到符合的站點':linked?'等待站點資料':'尚未連線';
  }
  for(const el of $('destinations').querySelectorAll('button')){
    el.setAttribute('aria-pressed',String(el.dataset.id===selected));
  }
}
function metres(path){
  if(!path||path.length<1)return '';
  const d=path.slice(1).reduce((sum,p,i)=>sum+Math.hypot(p[0]-path[i][0],p[1]-path[i][1]),0);
  return num(d,1)+' m';
}
function navigation(){
  const r=state.route||{},stations=r.stations||{},active=!!r.target;
  if(!Object.hasOwn(stations,selected))selected=stations.room1003?'room1003':Object.keys(stations)[0]||'';
  if(active){manual=false;selected=r.target;inFlight=0;}
  $('manual').disabled=active||Date.now()<inFlight;
  $('auto').setAttribute('aria-pressed',String(!manual));
  $('manual').setAttribute('aria-pressed',String(manual));
  show('dispatch',!active&&!manual);show('journey',active);show('joystick',manual);
  buildList(stations);
  const ok=ready(),s=state.status;
  const preview=r.previews?.[selected],distance=metres(preview);
  put('tripName',label(selected)||'未選擇站點');
  put('distance',distance||(state.profile==='demo'&&selected?'暫無路線':''));
  $('start').disabled=!(ok&&s.mode==='idle'&&selected&&r.localized&&stations[selected]&&
      (state.profile!=='demo'||preview)&&Date.now()>=inFlight&&held===null);
  show('relocalize',state.profile==='navigation'&&!r.localized);
  $('relocalize').disabled=!linked||s?.mode!=='idle';
  put('goal',label(r.target)||'');
  put('phase',s?.state==='stop'?'已停止':phaseText[r.phase]||'導航中');
  const remain=metres(r.path);
  if(!active)journeyLength=0;
  if(active&&remain&&!journeyLength)journeyLength=parseFloat(remain);
  show('progress',active&&journeyLength&&remain&&state.profile==='demo');
  if(remain&&journeyLength)$('progress').value=1-parseFloat(remain)/journeyLength;
  put('remaining',remain?'剩餘路線 '+remain:state.mission_status||'等待路線');
  $('stick').setAttribute('aria-disabled',String(!ok));
  put('manualHint',!ok?'暫停控制':held!==null?'手動控制中':'最高速度 0.40 m/s');
  updateMap();
}
function telemetry(){
  if($('telemetry').hidden)return;
  const {wheels:w={},ground:g={},lights:l={},status:s={}}=state;
  let fields={'線速度':num(w?.v)+' m/s','角速度':num(w?.w)+' rad/s','左 / 右 ToF':num(g.left)+' / '+num(g.right)+' m',
    '速度比例':Number.isFinite(s.scale)?Math.round(s.scale*100)+'%':'—'};
  if(backend==='webots'){
    Object.assign(fields,{'DAC 電壓':num(state.safety?.live_dac_voltage_v)+' V','升降機門':state.lift_door_state,'任務':state.mission_status});
  }else fields['左 / 右輪速']=num(w?.left)+' / '+num(w?.right)+' m/s';
  const dl=$('telemetry').querySelector('dl');
  dl.replaceChildren();
  for(const [k,v] of Object.entries(fields)){
    const dt=document.createElement('dt'),dd=document.createElement('dd');
    dt.textContent=k;dd.textContent=v;dl.append(dt,dd);
  }
  $('led').replaceChildren(...(l.colors||[]).map(c=>{const el=document.createElement('i');el.style.backgroundColor=c;return el}));
}
function scenes(){
  const sim=state.profile==='webots';
  show('scenario',linked&&(state.profile==='demo'||sim));show('advanced',sim);show('laserLayer',sim);
  if(sceneKey===state.profile)return;
  sceneKey=state.profile;
  const names=sim?{normal:'正常通行',crowd_yield:'人群讓路',no_yield:'行人停留',cargo_block:'貨物阻路',pop_out:'行人突然出現'}:
    {clear:'正常通行',person:'行人減速',obstacle:'前方障礙',stairs:'樓梯風險',drop:'左側落差',lost:'右 ToF 斷線'};
  const box=$('scenes').querySelector('div');box.replaceChildren();
  for(const [key,label] of Object.entries(names)){
    const button=document.createElement('button');button.dataset.scene=key;button.textContent=label;
    button.onclick=()=>{release();send('scene',{name:key});closeMenus()};
    box.append(button);
  }
}
function render(d){
  state=d;
  const s=d.status||{},w=d.wheels||{},r=d.route||{},fault=d.ground?.fault||s.reason;
  const mode=!linked||!d.status?'offline':!d.wheels||w.watchdog?'stop':s.state;
  document.body.dataset.state=mode;
  put('profile',({demo:'校園模擬',webots:'Webots 模擬',bench:'感測台架',mapping:'手推建圖',navigation:'定位導航',preview:'離線預覽'})[d.profile]||'導航控制台');
  put('status',!linked?'未連線':!d.status||d.safety_live===false?'等待安全資料':!d.wheels||w.watchdog?'底盤資料逾時':
    ({stop:'已停止',slow:'行人減速',cruise:'行駛中',ready:'準備就緒'})[s.state]||'等待資料');
  const text=reasonText[fault]||fault||(r.boundary?'已到模擬邊界':s.mode==='web'?'手動控制':
    s.state==='slow'?'速度限制 '+Math.round(s.scale*100)+'%':phaseText[r.phase]||(!r.localized&&r.stations?'等待定位':'等待操作'));
  put('reason',!linked?'重新整理頁面以連線':text+(s.latched?' · 已鎖定':''));
  if($('signal').dataset.mode!==mode){
    $('signal').dataset.mode=mode;
    $('signal').innerHTML=icon(['stop','slow','offline'].includes(mode)?'warn':'shield');
  }
  show('reset',s.latched);$('reset').disabled=!(linked&&s.latched&&s.can_reset);
  $('stop').disabled=!linked;
  if(!ready()||r.target||r.boundary&&s.mode==='idle'&&held!==null&&Date.now()-heldSince>250)release();
  put('speed',num(w.v));
  const isSim=d.profile==='webots';
  put('metricLabel',isSim?'即時 DAC':'左 / 右 ToF');
  put('metric',isSim?num(d.safety?.live_dac_voltage_v):num(d.ground?.left)+' / '+num(d.ground?.right));
  put('unit',isSim?'V':'m');
  scenes();navigation();telemetry();
}
const menus={details:'telemetry',layers:'mapMenu',scenario:'scenes'};
function closeMenus(){
  for(const [btn,id] of Object.entries(menus)){show(id,false);$(btn).setAttribute('aria-expanded','false')}
}
for(const [btn,id] of Object.entries(menus)){
  $(btn).onclick=()=>{
    const open=$(id).hidden;closeMenus();
    if(open){show(id,true);$(btn).setAttribute('aria-expanded','true');telemetry()}
  };
}
document.addEventListener('pointerdown',e=>{if(!e.target.closest('.pop,[aria-expanded]'))closeMenus()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeMenus();release()}});
$('mapMenu').onchange=updateMap;
$('scenario').setAttribute('aria-label','模擬情境');
$('search').oninput=navigation;
$('find').onclick=()=>{const open=$('search').hidden;show('search',open);$('search').value='';navigation();if(open)$('search').focus()};
$('start').onclick=()=>{
  if($('start').disabled||!ready())return;
  inFlight=Date.now()+1500;send('station',{name:selected});navigation();
};
$('openDoor').onclick=()=>send('door',{cmd:'open'});
$('closeDoor').onclick=()=>send('door',{cmd:'close'});
$('cancel').onclick=()=>{release();send('cancel')};
$('reset').onclick=()=>{release();send('reset')};
$('stop').onclick=()=>{send('stop');release();closeMenus()};
$('relocalize').onclick=()=>send('station',{name:'relocalize'});
$('auto').onclick=()=>{release();manual=false;navigation()};
$('manual').onclick=()=>{if(!state.route?.target){manual=true;navigation()}};
let heldSince=0;
function release(){
  if(held!==null){
    send('drive',{v:0,w:0});
    if(backend!=='webots')send('cancel');
  }
  held=null;velocity={v:0,w:0};$('knob').style.transform='';
}
function move(e){
  if(held!==e.pointerId)return;
  const r=$('stick').getBoundingClientRect(),x=e.clientX-r.left-r.width/2,y=e.clientY-r.top-r.height/2;
  const radius=r.width*.31,L=Math.max(radius,Math.hypot(x,y));
  velocity={v:-y/L,w:-x/L};
  $('knob').style.transform='translate('+x*radius/L+'px,'+y*radius/L+'px)';
}
$('stick').onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0||held!==null||!manual||!ready()||state.status.mode!=='idle')return;
  held=e.pointerId;heldSince=Date.now();e.currentTarget.setPointerCapture(held);send('web');move(e);
};
$('stick').onpointermove=move;
for(const ev of ['pointerup','pointercancel','lostpointercapture'])$('stick').addEventListener(ev,e=>{if(held===e.pointerId)release()});
window.addEventListener('blur',release);
document.addEventListener('visibilitychange',()=>{if(document.hidden)release()});
window.addEventListener('pagehide',()=>{release();socket?.close()});
function login(key){send('login',{key});$('login').close();$('login').querySelector('input').value=''}
$('login').querySelector('form').onsubmit=e=>{e.preventDefault();login($('login').querySelector('input').value)};
function connect(){
  socket=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws');
  socket.onmessage=e=>{
    const d=JSON.parse(e.data);
    if('auth' in d){
      backend='pi';if(d.auth)$('login').showModal();else login('');return;
    }
    if('robot_pose' in d)backend='webots';
    lastFrame=Date.now();linked=true;
    put('link','已連線');$('link').className='ok';
    render(backend==='webots'?normalizeWebots(d):d);
  };
  socket.onclose=e=>{
    linked=false;release();closeMenus();$('login').close();render({});
    put('link','已斷線');$('link').className='';
    if(e.code===4002)put('reason','已有另一個面板在線');
    if(e.code===4001)put('reason','密鑰不符，請重新整理');
  };
  setInterval(()=>{
    if(!linked)return;
    if(Date.now()-lastFrame>750){release();linked=false;socket.close();render({});return}
    if(backend==='pi')send('pulse');
    if(held!==null&&ready())send('drive',velocity);
  },85);
}
setView();new ResizeObserver(setView).observe($('canvas'));
if(location.protocol==='file:'){
  render({profile:'preview',route:{map_id:'hkuspace_10f',stations:campus.stations}});
  put('link','離線');put('reason','靜態地圖 · 未連接控制台');
}else connect();
