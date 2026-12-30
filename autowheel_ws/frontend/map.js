// Map geometry uses the same metre frame as Webots. Keep text upright when north points right.
const S=20, point=([x,y])=>[y*S,x*S];
const rect=([x,x2,y,y2],fill,style='',radius=0)=>'<rect x="'+y*S+'" y="'+x*S+'" width="'+(y2-y)*S+'" height="'+(x2-x)*S+'" rx="'+radius+'" fill="'+fill+'" '+style+'/>';
const translate=([x,y])=>'translate('+x+','+y+')';
const group=(p,html,attrs='')=>'<g transform="'+translate(point(p))+'" '+attrs+'>'+html+'</g>';
const rooms = {
 room1001:[-14.2,-7,-16.6,-6.1],room1004:[-14.2,-7,9,15.2],
 room1002:[7,11.25,-16.6,-4.8],room1003:[7,11.25,-4.8,6.55],
 consult:[-.62,3.48,9,15.2],counselling:[3.48,7,9,15.2],
 lift:[-14.2,-7,-6,-3.4]
};
const anchor={room1001:[-10.7,-11.35],room1002:[9.15,-10.7],room1003:[9.15,.85],
 room1004:[-10.7,12.1],consult:[1.4,12.1],counselling:[5.28,12.1],
 lift:[-10.65,2.35],nw_garden:[-8.64,17.16],se_garden:[7.85,-19.18],sw_garden:[-6.32,-20.43]};
let zoom=1, pan=[0,0], panStart, portrait=false, vb, mapKey='',lastChoice,dragged=false;
function arbre(x,y,r) {
  return group([x,y],'<ellipse rx="'+(r+1)+'" ry="'+r+'" cy="3" fill="#449575" opacity=".16"/><circle r="'+r+'" fill="#91d3aa" stroke="#79bb95" stroke-width="1.4"/><circle r="'+(r*.72)+'" cx="-2" cy="-2" fill="#b3e5bc"/><path d="M0 7V-7M0 0l5-4M0 3l-5-4" fill="none" stroke="#69af8a" stroke-width="1.6" stroke-linecap="round"/>');
}
function placeLabel(k){
  const [no,name,glyph]=places[k], garden=k.endsWith('garden');
  const horizontal=!!no && (!portrait || k==='room1001');
  let html='';
  if($('map').getBoundingClientRect().width*zoom<620){
    const titles={consult:'諮詢',counselling:'輔導',lift:'升降機',nw_garden:'西北',se_garden:'東南',sw_garden:'西南'};
    html='<text y="8" class="short">'+(no||titles[k])+'</text>';
  }else if(no) {
    if(horizontal && k!=='room1004') html='<g transform="translate(-36 -21)">'+icon(glyph,20)+'</g><text x="12" y="-4" class="number">'+no+'</text><text y="19">'+name+'</text>';
    else html='<text y="-1" class="number">'+no+'</text><text y="19" font-size="'+(portrait?12:14)+'">'+name+'</text>';
  }else if(garden){
    html='<text y="6">'+name+'</text>';
  }else{
    html='<g transform="translate(-12 -23)">'+icon(glyph,24)+'</g><text y="21">'+(portrait&&k==='counselling'?'輔導室':name)+'</text>';
  }
  return group(anchor[k],'<g transform="rotate('+(portrait?90:0)+')">'+html+'</g>',
    'class="place '+(garden?'garden':'')+'" data-place="'+k+'"');
}
function drawBase(){
  const line='stroke="#b9c8dc" stroke-width="2.6"';
  const outline='stroke="#c2cfe0" stroke-width="2"';
  const areas=Object.entries(campus.zones);
  let paper='',floor='',detail='';
  const shape=[[-14.25,-7,-16.6,15.2],[7,11.25,-16.6,6.6],[-4.6,7,9,15.2],
   [-4.7,4.7,-6.7,6.7],[4.7,7.2,-16.6,-11.4],[-.84,.96,-12.98,-9.2],
    ...areas.map(a=>a[1])];
  for (const b of shape) paper+=rect(b,'#fff','stroke="#b4c4db" stroke-width="7" stroke-linejoin="round"',2);
  for (const b of shape) floor+=rect(b,'#fff','stroke="#fff" stroke-width="1"');
  for (const [k,b] of areas) if(k.includes('garden')){
    const id=k.slice(0,2)+'_garden';
    floor+=rect(b,'#daf2e4','class="zone garden" data-place="'+id+'" '+outline,3);
  }
  // Quiet contextual blocks outside the walkable polygons are illustrative, not goals.
  floor+=rect([-14.2,-7,-3.4,9],'#e7edf5',outline);
  floor+=rect([-4.6,-.62,9,15.2],'#e7edf5',outline);
  floor+=rect([4.7,7,-16.6,-11.4],'#e4ebf4',outline);
  for(const [k,b] of Object.entries(rooms)) {
    floor+=rect(b,k==='lift'?'#f9fbff':'#dfe9fa','class="zone" data-place="'+k+'" '+outline,2);
  }
  for(const x of [-13,-10.8,-8.6]){
    floor+=rect([x-1,x+1,-3.4,-1.4],x===-10.8?'#fff':'#f6f9fd',outline,1);
    detail+=rect([x-.63,x+.63,-3.5,-3.31],'#9bafcd');
    detail+=rect([x-.9,x+.9,-1.75,-1.55],'#dae2ef');
  }
  floor+=rect([-4.63,4.63,-6.64,6.64],'url(#hatch)',line,4);
  for(let i=0;i<2;i++){
    const x=-4.16+i*.93;
    floor+=rect([x,x+.85,-3.2,3.2],'#e2eaf5',outline,5);
    for(let j=-7;j<8;j++)detail+=rect([x+.12,x+.73,j*.34,j*.34+.07],'#becce0');
  }
  floor+=rect([-.83,.95,-12.98,-9.2],'#fdf1df','stroke="#dfbc86" stroke-width="2"');
  for(let j=0;j<8;j++)detail+=rect([-.83,.95,-12.95+.465*j,-12.9+.465*j],'#d7aa6d');
  for(const [name,b] of Object.entries(campus.walls)){
    if(name.endsWith('planter')) detail+=rect(b,'#b4dbbe','stroke="#9ac5a7" stroke-width="1.5"',5);
    else if(name.startsWith('prop_')||name.includes('armchair')) detail+=rect(b,'#b5c5da','',3);
    else if(!name.includes('utility_core')) detail+=rect(b,name.includes('pillar')?'#8fa5c2':'#a6b8d0','',.6);
  }
  // Short markings face the actual approach coordinate for each room.
  for(const [k,[x,y]] of Object.entries(campus.stations)){
    if(k.startsWith('room')) detail+=rect([Math.sign(x)*7.12-.19,Math.sign(x)*7.12+.19,y-.78,y+.78],'#fff');
    if(['consult','counselling'].includes(k)) detail+=rect([x-.8,x+.8,8.94,9.24],'#fff');
  }
  for(const a of [[-9.65,-20.5,14],[-8.65,-19.65,12],[-9.7,-19.4,9],[-4.05,-18,11],[-5,-17.95,8],
    [10.24,-21.25,11],[9.34,-21.25,9],[4.2,-20.75,14],[5.08,-21.4,8],[9.86,-17.75,10],
    [-9.7,19.65,12],[-8.75,20.12,10],[-4.95,19.92,13],[-5.78,20.65,8],[-10.23,16.6,9]])detail+=arbre(...a);
  $('base').innerHTML='<g class="paper">'+paper+'</g>'+floor+detail;
  const note=(p,txt,style='')=>group(p,'<text transform="rotate('+(portrait?90:0)+')" class="mapNote '+style+'" y="4">'+txt+'</text>');
  $('labels').innerHTML=Object.keys(anchor).map(placeLabel).join('')+
    note([.57,0],'中 庭','atrium')+note([-10.7,7.05],'洗手間','minor')+note([-2.6,12.1],'設備間','minor')+
    note([.05,-14.6],'樓梯','stairs');
  lastChoice=null;
}
function setView(){
  const {width,height}=$('map').getBoundingClientRect();
  portrait=height>width*1.12;
  vb=portrait?[-312,-465,564,940]:[-472,-314,927,577];
  $('map').setAttribute('viewBox',vb.join(' '));
  document.querySelector('.north').classList.toggle('up',portrait);
  drawBase();
  viewTransform();
  updateMap();
}
function viewTransform(){
  const {width,height}=$('map').getBoundingClientRect();
  const ratio=Math.min(width/vb[2],height/vb[3]);
  pan=pan.map((v,i)=>Math.min(1,Math.max(-1,v/((zoom-1)*vb[2+i]*.50||1)))*(zoom-1)*vb[2+i]*.50);
  $('view').setAttribute('transform',translate(pan)+' scale('+zoom+') rotate('+(portrait?-90:0)+')');
  $('minus').disabled=zoom<=1;$('plus').disabled=zoom>=3.99;
  const unit=ratio*zoom*5*S>128?2:5;
  $('scale').style.width=(ratio*zoom*unit*S)+'px';
  put('scale',unit+' m');
}
const zoomBy=amt=>{
  const width=$('map').getBoundingClientRect().width,small=width*zoom<620;
  zoom=Math.max(1,Math.min(4,zoom*amt));
  if(small!==(width*zoom<620)){drawBase();updateMap()}
  viewTransform();
};
$('plus').onclick=()=>zoomBy(1.3);
$('minus').onclick=()=>zoomBy(1/1.3);
$('fit').onclick=()=>zoomBy(0);
$('map').onwheel=e=>{e.preventDefault();zoomBy(e.deltaY<0?1.13:1/1.13)};
$('map').onpointerdown=e=>{
  if(!e.isPrimary)return;
  dragged=false;
  panStart=[e.clientX,e.clientY,...pan,e.target.closest('[data-place]')?.dataset.place];
  $('map').setPointerCapture(e.pointerId);
};
$('map').onpointermove=e=>{
  if(!panStart||!e.isPrimary)return;
  const dx=e.clientX-panStart[0],dy=e.clientY-panStart[1];
  if(Math.abs(dx)+Math.abs(dy)>6)dragged=true;
  if(!dragged||zoom===1)return;
  const ratio=$('map').getScreenCTM().a;
  pan=[panStart[2]+dx/ratio,panStart[3]+dy/ratio];viewTransform();
};
$('map').onpointerup=e=>{
  if(!e.isPrimary)return;
  const id=panStart?.[4];
  panStart=null;
  if(!dragged&&id)selectPlace(id,true);
};
$('map').onpointercancel=$('map').onlostpointercapture=()=>{panStart=null;};
function updateMap(){
  const r=state.route||{}, stations=r.stations||{}, pos=r.localized&&r.pose;
  const isCampus=r.map_id==='hkuspace_10f';
  const visible=isCampus || !linked || state.profile==='preview';
  $('view').setAttribute('visibility',visible?'visible':'hidden');
  show('blank',!visible);
  for(const cls of ['.zoom','.legend','.maptools','#scale'])document.querySelector(cls).hidden=!visible;
  put('floorNo',visible?'10F':'—');
  put('building',visible?'HKU SPACE':'AutoWheel');
  put('floorName',visible?'校園平面圖':r.map_id==='custom'?'自訂地圖':'感測器監測');
  if(!visible){
    put('blank',r.map_id==='custom'?(pos?'定位座標  '+pos.slice(0,2).map(n=>n.toFixed(2)).join(', ')+' m':'自訂地圖 · 等待定位'):'此模式不顯示導航地圖');
    return;
  }
  const choice=r.target||(manual?'':selected);
  const path=r.target?r.path:r.previews?.[choice];
  const fixed=JSON.stringify([choice,stations,manual]);
  if(lastChoice!==fixed){
    lastChoice=fixed;
    $('view').querySelectorAll('.zone,.place').forEach(el=>el.classList.toggle('chosen',el.dataset.place===choice));
    let pins='';
    for(const [key,p] of Object.entries(stations)){
      if(!places[key])continue;
      const active=key===choice;
      pins+=group(p,active?
        '<circle r="15" fill="#2b58f4" opacity=".16"/><circle r="10" fill="#2455ee" stroke="white" stroke-width="3"/><circle r="3.5" fill="white"/>':
        '<circle r="5.8" stroke="#829abf" stroke-width="2.6" fill="white"/>',
        'data-place="'+key+'" class="station"');
    }
    $('pins').innerHTML=pins;
  }
  const points=$('showRoute').checked&&path?.length>1&&pos?'M'+path.map(point).join(' L'):'';
  if(points!==mapKey){
    mapKey=points;
    for(const k of ['route','routeBase'])$(k).setAttribute('d',points);
  }
  $('route').setAttribute('stroke-dasharray',r.target?'none':'9 9');
  $('routeKey').classList.toggle('solid',!!r.target);
  put('routeKey',r.target?'導航路線':'預覽路線');
  $('routeKey').hidden=!points;
  $('labels').setAttribute('visibility',$('showLabels').checked&&visible?'visible':'hidden');
  $('car').setAttribute('visibility',pos?'visible':'hidden');
  if(pos)$('car').setAttribute('transform',translate(point(pos))+' rotate('+(90-pos[2]*180/Math.PI)+')');
  $('cloud').setAttribute('d',$('showLaser').checked&&state.scan_pts?.length?state.scan_pts.map(p=>'M'+point(p)+'h.1').join(''):'');
}
