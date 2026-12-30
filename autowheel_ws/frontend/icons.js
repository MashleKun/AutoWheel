const $ = id => document.getElementById(id);
const show = (id,on) => { $(id).hidden = !on; };
const put = (id,value) => { if ($(id).textContent !== value) $(id).textContent = value; };
const glyphs = {
  adjust:'M4 6h8m4 0h4M4 12h3m4 0h9M4 18h9m4 0h3 M16 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  stop:'M8 2h8l6 6v8l-6 6H8l-6-6V8Z M9 9h6v6H9Z',
  route:'M6 15a3 3 0 1 1 0 6 3 3 0 1 1 0-6 M18 3a3 3 0 1 1 0 6 3 3 0 1 1 0-6 M9 18h9a3 3 0 1 0 0-6H6a3 3 0 1 1 0-6h9',
  stick:'M7 6h10c2 0 3 2 3.5 4l1.4 7a2.4 2.4 0 0 1-4 2l-3-3h-6l-3 3A2.4 2.4 0 0 1 2 17l1.5-7Q4 6 7 6Z M6 11h4M8 9v4m7-1h.1M17 10h.1',
  layers:'M2 8l10-5 10 5-10 5Z M2 12l10 5 10-5 M2 16l10 5 10-5',
  plus:'M5 12h14M12 5v14',minus:'M5 12h14',
  fit:'M4 9V5a1 1 0 0 1 1-1h4M15 4h4q1 0 1 1v4M20 15v4q0 1-1 1h-4M9 20H5q-1 0-1-1v-4 M9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
  shield:'M12 2 3.5 5.5v5c0 6 4 9.5 8.5 11.5 4.5-2 8.5-5.5 8.5-11.5v-5Z M8.5 11.5l2.5 2.5L16 9',
  warn:'M12 3a2 2 0 0 1 1.8 1l8 14c.8 1.4 0 3-1.8 3H4c-1.8 0-2.6-1.6-1.8-3l8-14A2 2 0 0 1 12 3ZM12 9v4m0 4h.05',
  pulse:'M2 12h5l3-9 4 18 3-9h5',search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0 M16 16l5 5',
  go:'M21 3 13 21l-2-8-8-2Z',cancel:'M6 6l12 12M18 6 6 18',check:'m5 12 5 5 9-10',
  move:'M12 2v20M2 12h20M9 5l3-3 3 3M9 19l3 3 3-3M5 9l-3 3 3 3M19 9l3 3-3 3',
  music:'M9 17V5l11-2v12M9 9l11-2M9 17c0-3-6-2-6 1s6 3 6-1ZM20 15c0-3-6-2-6 1s6 3 6-1Z',
  grid:'M3 3h7v7H3ZM14 3h7v7h-7ZM3 14h7v7H3ZM14 14h7v7h-7Z',
  med:'M8 7V5q0-2 2-2h4q2 0 2 2v2M5 7h14q2 0 2 2v9q0 2-2 2H5q-2 0-2-2V9q0-2 2-2ZM9 13.5h6m-3-3v6',
  cup:'M4 8h13v5a7 6 0 0 1-7 6q-6 0-6-6ZM17 9h1a3 3 0 0 1 0 6h-1M3 21h16M7 3v2m4-2v2m4-2v2',
  talk:'M4 17a9 8 0 1 1 4 2L3 21ZM8 11h.1m3.9 0h.1m3.9 0h.1',
  people:'M15 20v-1a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v1M12 7a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0M16 4a3.5 3.5 0 0 1 0 7m1 3q5 0 5 6',
  lift:'M3 4h18v16H3ZM12 4v16M5 11l2.5-3 2.5 3m-2.5-3v8M14 13l2.5 3 2.5-3m-2.5 3V8',
  leaf:'M5 17C1 5 11 7 20 3c0 10-1 20-13 16M3 21l11-11',
  pin:'M12 22S4 14 4 9a8 8 0 0 1 16 0c0 5-8 13-8 13ZM9 9a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
  stairs:'M2 20h6v-6h6V8h6V3',arrow:'M4 12h16m-6-6 6 6-6 6'
};
function icon(name,size=20) {
  return '<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="'+glyphs[name]+'"/></svg>';
}
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
const places = {
  room1001:['1001','表演藝術室','music','room_1001'],
  room1002:['1002','多用途室','grid','room_1002'],
  room1003:['1003','臨床技能實驗室','med','room_1003'],
  room1004:['1004','學生休息室','cup','room_1004'],
  consult:['','諮詢室','talk','consultation_room'],
  counselling:['','學生輔導室','people','counselling_room'],
  lift:['','升降機大堂','lift','lift_lobby'],
  nw_garden:['','西北花園','leaf','nw_garden'],
  sw_garden:['','西南花園','leaf','sw_garden'],
  se_garden:['','東南花園','leaf','se_garden']
};
const label = id => places[id] ? (places[id][0]+' '+places[id][1]).trim() : id;
