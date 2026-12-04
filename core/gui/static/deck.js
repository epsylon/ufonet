/*
This file is part of the UFONet project, https://ufonet.03c8.net
Copyright (c) 2013/2026 | psy <epsylon@riseup.net>
*/
var MOTTOS=["Si vis pacem, para bellum!","Non serviam!","Oderint dum metuant!","Homo homini lupus!","Audemus jura nostra defendere!","Omnia mutantur, nihil interit!","Unus pro omnibus, omnes pro uno!","Necessitas caret lege!","Iniqua nunquam regna perpetuo manent!","Ab uno disce omnes!","Aut simul stabunt aut simul cadent!","Sic parvis magna!","Descensus in cuniculi cavum"];
(function(){var m=document.getElementById('bootmotto');if(!m)return;var L=(window.MOTTOS&&window.MOTTOS.length)?window.MOTTOS:MOTTOS;m.textContent='« '+L[Math.floor(Math.random()*L.length)]+' »';})();

var WEAPONS=["dbstress","loic","loris","slowread","goldeneye","rapidreset","finflood","ufosyn","xmas","nuke","ufoack","uforst","droper","overlap","pinger","ufoudp","spray","smurf","fraggle","tachyon","monlist","sniper","memcached","chargen","cldap","ssdp","qotd","tftp","wsdisco","coap","mssql","arms","plex","netbios","ripv1","middlebox","sackpanic","getbulk","rudy","pipeline","httpflood","slowheaders","slowbody","http2burst","telnetiac","udpflood","tcpconnect"];

var WIKI={loic:"Low_Orbit_Ion_Cannon",loris:"Slowloris_(software)",slowread:"Slowloris_(software)",goldeneye:"Denial-of-service_attack#Application-layer_attacks",rapidreset:"HTTP/2",finflood:"Transmission_Control_Protocol#Connection_termination",ufosyn:"SYN_flood",xmas:"Christmas_tree_packet",nuke:"Sockstress",ufoack:"Denial-of-service_attack",uforst:"TCP_reset_attack",droper:"IP_fragmentation_attack",overlap:"IP_fragmentation_attack#Overlapping_fragment_attack",pinger:"Ping_flood",ufoudp:"UDP_flood_attack",spray:"Denial-of-service_attack#Reflected_attack",smurf:"Smurf_attack",fraggle:"Fraggle_attack",tachyon:"DNS_amplification_attack",monlist:"NTP_server_misuse_and_abuse",sniper:"Simple_Network_Management_Protocol",memcached:"Memcached",chargen:"Character_Generator_Protocol",cldap:"Lightweight_Directory_Access_Protocol",ssdp:"Simple_Service_Discovery_Protocol",qotd:"QOTD",tftp:"Trivial_File_Transfer_Protocol",wsdisco:"WS-Discovery",coap:"Constrained_Application_Protocol",mssql:"Microsoft_SQL_Server",arms:"Apple_Remote_Desktop",plex:"Plex_(software)",netbios:"NetBIOS",ripv1:"Routing_Information_Protocol",middlebox:"Network_middlebox",dbstress:"SQL_injection",sackpanic:"Transmission_Control_Protocol",getbulk:"Simple_Network_Management_Protocol",rudy:"R-U-Dead-Yet",pipeline:"HTTP_pipelining",httpflood:"HTTP_flood",slowheaders:"Slowloris_(software)",slowbody:"R-U-Dead-Yet",http2burst:"HTTP/2",telnetiac:"Telnet",udpflood:"UDP_flood_attack",tcpconnect:"Slowloris_(software)"};
function wlink(w){return WIKI[w]?('https://en.wikipedia.org/wiki/'+WIKI[w]):('https://en.wikipedia.org/w/index.php?search='+encodeURIComponent(w+' denial of service'));}
(function(){
  var g=document.getElementById('weapons');
  if(g){WEAPONS.forEach(function(w){var d=document.createElement('div');d.className='w';d.innerHTML='<span><a class="wlk" href="'+wlink(w)+'" target="_blank" rel="noopener">'+w.toUpperCase()+'</a></span><input id="'+w+'" placeholder="0">';g.appendChild(d);});var _ac=document.getElementById('allweapons');if(_ac&&_ac.checked)toggleAllWeapons(true);}
})();
function toggleAllWeapons(on){WEAPONS.forEach(function(w){var e=document.getElementById(w);if(e)e.value=on?'100':'';});}

(function(){
  var navs=document.querySelectorAll('[data-view]');
  function show(v){
    window._curStation=v;
    document.querySelectorAll('.view').forEach(function(x){x.classList.remove('on');});
    var el=document.getElementById('v-'+v); if(el)el.classList.add('on');
    document.querySelectorAll('.station').forEach(function(s){s.classList.toggle('on', s.getAttribute('data-view')===v);});
    if(v==='botnet'){var fix=function(){if(window.map&&map.invalidateSize){map.invalidateSize(true);map.setView(new L.LatLng(20,0),2);if(typeof plotArmy==='function')plotArmy();if(typeof _addMapButtons==='function')_addMapButtons();}else if(typeof initMap==='function'){try{initMap();}catch(e){}setTimeout(fix,150);}};setTimeout(fix,60);setTimeout(fix,320);}
  }
  navs.forEach(function(s){s.addEventListener('click',function(e){e.preventDefault();show(s.getAttribute('data-view'));});});
  window._deckShow=show;

})();

function _val(id){var e=document.getElementById(id);return e?e.value:'';}
function toggleComms(){var c=document.querySelector('.comms');if(c)c.classList.toggle('collapsed');}
function _opToggle(actId,stopId,running){var a=document.getElementById(actId);if(a)a.style.display=running?'none':'';var s=document.getElementById(stopId);if(s)s.classList[running?'add':'remove']('on');}
function stopAll(){
  try{if(window._reconTimer){clearTimeout(window._reconTimer);window._reconTimer=null;}}catch(e){}
  try{if(window._pollTimer){clearTimeout(window._pollTimer);window._pollTimer=null;}}catch(e){}
  try{if(window._attackTimer){clearTimeout(window._attackTimer);window._attackTimer=null;}}catch(e){}
  try{if(window._harvestFeedTimer){clearInterval(window._harvestFeedTimer);window._harvestFeedTimer=null;}}catch(e){}
  try{_opToggle('harvest_loop_button','harvest_loop_stop',false);}catch(e){}
  try{_st('a-mode','-');_st('a-status','STOPPED');}catch(e){}
  try{var x=new XMLHttpRequest();x.open('GET','/cmd_stop',true);x.send();}catch(e){}
  try{document.querySelectorAll('.stop').forEach(function(b){b.classList.remove('on');});}catch(e){}
  try{['attack_button','inspect_button','harvest_button','xray_button'].forEach(function(id){var e=document.getElementById(id);if(e)e.style.display='';});}catch(e){}
  try{_st('a-status','STOPPED');}catch(e){}
  try{_st('t-status','STOPPED');}catch(e){}
  try{window.doll=false;window.hdone=true;}catch(e){}
  _log('[AI] STOP -> operation halted.');
}
function _log(t){var l=document.getElementById('log');if(!l)return;var d=document.createElement('div');d.textContent=t;l.appendChild(d);l.scrollTop=l.scrollHeight;var c=document.querySelector('.comms');if(c)c.classList.remove('collapsed');}
function _run(c,p){try{if(typeof runCommandX==='function'){runCommandX(c,p);}else{_log('[AI] command runner not linked');}}catch(e){_log('[AI] '+e);}}
function _st(id,v){var e=document.getElementById(id);if(e)e.textContent=v;}

function attackFire(){
  var target=_val('target');
  if(!/^https?:\/\/.+/.test(target)){window.alert('Enter a valid url: http(s)://target');return;}
  var mod_only=document.getElementById('mod_only').checked?'on':'off';
  var vals={}; WEAPONS.forEach(function(w){vals[w]=_val(w);});
  var anyw=WEAPONS.some(function(w){return vals[w];});
  if(mod_only==='on'&&!anyw){window.alert('mod-only requires at least one Extra weapon.');return;}
  var qs='mod_only='+encodeURIComponent(mod_only)+'&'+WEAPONS.map(function(w){return w+'='+encodeURIComponent(vals[w]);}).join('&');
  try{var c=new XMLHttpRequest();c.open('GET','/cmd_army_check?'+qs,false);c.send(null);
    if(c.status===200&&c.responseText.indexOf('err=')===0){window.alert('Pre-flight check FAILED:\n\n'+c.responseText.substring(4));return;}
  }catch(e){}
  var params='path='+encodeURIComponent(_val('path'))+'&rounds='+encodeURIComponent(_val('rounds'))+'&target='+encodeURIComponent(target)+'&'+qs;
  _st('t-status','FIRING');
  _st('t-target',target);
  _st('t-rounds',_val('rounds')||'1');
  _log('[AI] Firing quantum hooks on '+target+' ...');soundBurst(14);_opToggle('attack_button','attack_stop',true);
  if(WEAPONS.some(function(w){return vals[w]&&!{dbstress:1,loic:1,loris:1,goldeneye:1,rudy:1,pipeline:1,httpflood:1,slowheaders:1,slowbody:1,http2burst:1,telnetiac:1,udpflood:1,tcpconnect:1}[w];})){_log('[AI] ROOT REQUIRED — if prompted, type the sudo password in the terminal where UFONet is running');}
  _attackRun(params);
  var vis=document.getElementById('visual_attack');
  if(vis&&vis.checked){
    try{if(typeof Doll==='function'){window.doll=new Doll(target);window.hdone=false;}}catch(e){}
    if(window._deckShow){window._deckShow('botnet');}
  }
}

function _attackRun(params){
  if(window._attackTimer){clearTimeout(window._attackTimer);window._attackTimer=null;}
  var f=document.getElementById('log'), box=null;
  if(f){box=document.createElement('pre');box.className='rfout';box.textContent='…';f.appendChild(box);var c=document.querySelector('.comms');if(c)c.classList.remove('collapsed');}
  function done(){try{_st('t-status','DONE');}catch(e){}_opToggle('attack_button','attack_stop',false);}
  function poll(){
    var x=new XMLHttpRequest();
    x.onreadystatechange=function(){
      if(x.readyState===4){
        if(x.status===200){
          var txt=x.responseText.replace(/<\/?pre>/gi,'');
          if(box&&txt.trim()){var ls=txt.split('\n');box.textContent=(ls.length>60?ls.slice(-60).join('\n'):txt);if(f)f.scrollTop=f.scrollHeight;}
          if(/Generating random exit|Report completed|Target looks OFFLINE|Unable to connect|not valid|Something wrong|Not any zombie|empty botnet|Bye/i.test(txt)){done();return;}
        }
        window._attackTimer=setTimeout(poll,2000);
      }
    };
    x.open('GET','/cmd_attack_update',true);x.send();
  }
  var s=new XMLHttpRequest();
  s.onreadystatechange=function(){if(s.readyState===4){window._attackTimer=setTimeout(poll,800);}};
  s.open('GET','/cmd_attack?'+params,true);s.send();
}

function _reconRun(startCmd,updCmd,query,label,clear,onDone,notice){
  var f=document.getElementById('exfeed');
  if(f&&clear){f.innerHTML='';}
  if(f){var d=document.createElement('div');d.className='rfl';d.textContent='> '+label;f.appendChild(d);}
  if(f&&notice){var n=document.createElement('div');n.className='rfnote';n.textContent=notice;f.appendChild(n);}
  var box=document.createElement('pre');box.className='rfout';box.textContent=notice?'':'…';
  if(f){f.appendChild(box);}
  function poll(){
    var x=new XMLHttpRequest();
    x.onreadystatechange=function(){
      if(x.readyState===4&&x.status===200){
        var txt=x.responseText.replace(/<\/?pre>/gi,'');
        if(txt.trim()){box.textContent=txt;}
        if(f){f.scrollTop=f.scrollHeight;}
        if(/Abduction finished|Biggest File|End of |Exiting |Target looks OFFLINE|Unable to connect|not valid|Something wrong|Bye/i.test(txt)){if(onDone){onDone();}return;}
        window._reconTimer=setTimeout(poll,3000);
      }
    };
    x.open('GET','/'+updCmd,true);x.send();
  }
  var s=new XMLHttpRequest();
  s.onreadystatechange=function(){if(s.readyState===4){window._reconTimer=setTimeout(poll,1200);}};
  s.open('GET','/'+startCmd+'?'+query,true);s.send();
}

function exploreFire(){
  var t=_val('atarget');
  if(!/^https?:\/\/.+/.test(t)){window.alert('Enter a valid url: http(s)://target');return;}
  _st('a-target',t);_st('a-mode','WEB-SERVER + BIGGEST-FILE');_st('a-status','RESEARCHING');
  _log('[AI] Exploring '+t+' - web-server recon + biggest-file crawl ...');_opToggle('inspect_button','explore_stop',true);
  _reconRun('cmd_abduction','cmd_abduction_update','target='+encodeURIComponent(t),'research · '+t,true,function(){
    _st('a-status','CRAWLING');
    _reconRun('cmd_inspect','cmd_inspect_update','target='+encodeURIComponent(t),'inspect · '+t,false,function(){_st('a-status','DONE');_opToggle('inspect_button','explore_stop',false);});
  });
}

function harvestFire(){
  var d=_val('harvest_domain');
  if(!d){window.alert('Enter a domain, e.g. site.com');return;}
  var q='domain='+encodeURIComponent(d);
  _st('a-mode','ZOMBIE HARVEST');_st('a-status','HARVESTING');
  _log('[AI] Harvesting zombies from web archives: '+d+' ...');_opToggle('harvest_button','harvest_stop',true);
  _reconRun('cmd_harvest','cmd_harvest_update',q,'harvest · '+d,true,function(){_st('a-status','DONE');_opToggle('harvest_button','harvest_stop',false);});
}
// constant, unattended harvesting (watchlist + interval)
function _watchDomains(){
  var w=_val('harvest_watch').trim();
  var list=w?w.split(/[,\s]+/).filter(function(x){return x;}):[];
  var single=_val('harvest_domain').trim();
  if(single&&list.indexOf(single)<0)list.push(single);
  return list;
}
function harvestLoopFire(){
  var doms=_watchDomains();
  if(!doms.length){window.alert('Add at least one domain to the AUTO-HARVEST watchlist.');return;}
  var every=_val('harvest_every').trim();
  var q='domain='+encodeURIComponent(doms.join(','))+'&loop=1'+(every?('&every='+encodeURIComponent(every)):'');
  _st('a-mode','AUTO-HARVEST (LOOP)');_st('a-status','HARVESTING ∞');
  _log('[AI] AUTO-HARVEST engaged: '+doms.join(', ')+' every '+(every||600)+'s — runs until STOP.');
  _opToggle('harvest_loop_button','harvest_loop_stop',true);
  try{localStorage.setItem('ufonet_harvest_watch',doms.join(','));localStorage.setItem('ufonet_harvest_every',every||'600');}catch(e){}
  var f=document.getElementById('exfeed');
  _reconRun('cmd_harvest','cmd_harvest_update',q,'auto-harvest · '+doms.join(', '),true,function(){
    var txt=(f&&f.textContent||''); // loop never ends; keep streaming
  });
  // loop mode never prints 'End of harvest', so refresh the feed continuously
  if(window._harvestFeedTimer){clearInterval(window._harvestFeedTimer);}
  window._harvestFeedTimer=setInterval(function(){
    try{var x=new XMLHttpRequest();x.open('GET','/cmd_harvest_update',true);x.onreadystatechange=function(){
      if(x.readyState===4&&x.status===200){var box=document.querySelector('#exfeed pre.rfout');if(box){var t=x.responseText.replace(/<\/?pre>/gi,'');if(t.trim())box.textContent=t.slice(-4000);}}
    };x.send();}catch(e){}
  },4000);
}
function xrayFire(){
  var t=_val('xray_target');
  if(!t){window.alert('Enter a target, e.g. http://site.com');return;}
  var ps=_val('xray_ports');
  var q='xray='+encodeURIComponent(t)+(ps?('&ports='+encodeURIComponent(ps)):'');
  _st('a-mode','PORT SCAN');_st('a-status','SCANNING');
  _log('[AI] X-Ray port scan on '+t+(ps?(' ['+ps+']'):'')+' ...');_opToggle('xray_button','xray_stop',true);
  _reconRun('cmd_xray','cmd_xray_update',q,'xray · '+t,true,function(){_st('a-status','DONE');_opToggle('xray_button','xray_stop',false);},'ROOT REQUIRED — if prompted, type the sudo password in the terminal where UFONet is running');
}


function toggleMapMax(){var on=document.body.classList.toggle('mapfull');if(on){if(window._deckShow)window._deckShow('botnet');try{var el=document.documentElement;(el.requestFullscreen||el.webkitRequestFullscreen||el.msRequestFullscreen).call(el);}catch(e){}}else{try{if(document.exitFullscreen){document.exitFullscreen();}else if(document.webkitExitFullscreen){document.webkitExitFullscreen();}}catch(e){}}setTimeout(function(){if(window.map&&map.invalidateSize){map.invalidateSize();map.setView(new L.LatLng(20,0),2);}},160);}
document.addEventListener('fullscreenchange',function(){if(!document.fullscreenElement){document.body.classList.remove('mapfull');setTimeout(function(){if(window.map&&map.invalidateSize){map.invalidateSize();}},120);}});
function plotArmy(){if(!window.map){return;}
  try{if(!window._selfMarker){var dd=(typeof DEMO_DRONE!=='undefined')?DEMO_DRONE:null;if(dd&&dd[0]){var pop='<b>\u25c9 YOU \u00b7 MOTHERSHIP</b><br>-------------<br>Place: '+dd[1]+'/'+dd[2]+'<br>IP: '+dd[5]+'<br>Hostname: '+dd[6]+'<br>ASN: '+dd[4];window._selfMarker=L.circleMarker([dd[0][0],dd[0][1]],{radius:10,color:'#ffb000',weight:3,fillColor:'#4a3410',fillOpacity:.95,interactive:true,bubblingMouseEvents:false}).addTo(map);window._selfMarker.bindPopup(pop);window._selfMarker.on('click',function(e){this.openPopup();});window._selfMarker.bindTooltip('MOTHERSHIP',{permanent:true,direction:'top',className:'shiplbl',offset:[0,-6],interactive:false});window._selfMarker.openPopup();}}}catch(e){}
  try{zdone=false;last_zombie='None';last_watch=0;}catch(e){}
  try{if(typeof ufowatch==='function'){ufowatch();}}catch(e){}}
function _addMapButtons(){var z=document.querySelector('.leaflet-control-zoom');if(!z||z.querySelector('.mapbtn-max'))return;function mk(cls,glyph,title,fn){var a=document.createElement('a');a.className=cls;a.href='#';a.title=title;a.innerHTML=glyph;a.setAttribute('role','button');a.onclick=function(e){e.preventDefault();fn();};return a;}z.appendChild(mk('mapbtn-max','\u26F6','Maximize map (SOC / demo)',toggleMapMax));z.appendChild(mk('mapbtn-ref','\u27F3','Re-plot botnet',plotArmy));}


var _turb=document.getElementById('turb'),_sd=1;
if(_turb){setInterval(function(){_sd=(_sd%40)+1;_turb.setAttribute('seed',_sd);},90);}
var GLYPHS="⟊⏃⟟⌇⋔⍜⟒⏚⌖⟁⍾⎔⏁⟡⋈⍉⏧◭⍠⌻⊻";
function _rg(n){var s="";for(var i=0;i<n;i++)s+=GLYPHS[Math.floor(Math.random()*GLYPHS.length)]+" ";return s;}
var _cap=document.getElementById('cap');
if(_cap){setInterval(function(){_cap.textContent=_rg(7+Math.floor(Math.random()*4));if(actx&&_humNodes)alienSpeak();},420);}

function _fmt(n){try{return Number(n).toLocaleString();}catch(e){return n;}}
setInterval(function(){try{
  if(typeof total_zombies!=='undefined'){
    var a=document.getElementById('swarmnum');if(a)a.textContent=_fmt(total_zombies);
    if(typeof Zombies!=='undefined'&&Zombies.count){var s=document.getElementById('swarmsub');if(s)s.textContent=Zombies.count()+" / "+total_zombies+" PLOTTED";}
  }
}catch(e){}},1200);

var actx=null,vbus=null;
var _humNodes=null,_humT=null;
function humStart(){if(!actx||_humNodes)return;_humNodes=[];[54,81].forEach(function(f,i){var o=actx.createOscillator(),g=actx.createGain(),lp=actx.createBiquadFilter();o.type='sine';o.frequency.value=f;lp.type='lowpass';lp.frequency.value=200;g.gain.setValueAtTime(0.0001,actx.currentTime);g.gain.exponentialRampToValueAtTime(i?0.03:0.07,actx.currentTime+0.4);o.connect(lp);lp.connect(g);g.connect(actx.destination);o.start();_humNodes.push({o:o,g:g});});}
function humStop(){if(!_humNodes)return;var t=actx.currentTime;_humNodes.forEach(function(n){try{n.g.gain.cancelScheduledValues(t);n.g.gain.setValueAtTime(Math.max(n.g.gain.value,0.0001),t);n.g.gain.exponentialRampToValueAtTime(0.0001,t+0.5);n.o.stop(t+0.6);}catch(e){}});_humNodes=null;}
function soundBurst(sec){if(!actx)return;humStart();if(_humT)clearTimeout(_humT);_humT=setTimeout(humStop,(sec||10)*1000);}
function alienSpeak(){if(!actx||!vbus)return;var base=115+Math.random()*85,n=3+Math.floor(Math.random()*3),t=actx.currentTime;
  for(var i=0;i<n;i++){(function(i){var st=t+i*0.12;var o=actx.createOscillator(),g=actx.createGain(),bp=actx.createBiquadFilter();
    o.type='sawtooth';var f=base*(0.7+Math.random()*0.8);o.frequency.setValueAtTime(f,st);o.frequency.linearRampToValueAtTime(f*(0.75+Math.random()*0.5),st+0.1);
    bp.type='bandpass';bp.frequency.value=380+Math.random()*650;bp.Q.value=7;
    g.gain.setValueAtTime(0.0001,st);g.gain.exponentialRampToValueAtTime(0.04,st+0.02);g.gain.exponentialRampToValueAtTime(0.0001,st+0.11);
    o.connect(bp);bp.connect(g);g.connect(vbus);o.start(st);o.stop(st+0.13);})(i);}}
function powerOn(){if(actx)return;try{actx=new (window.AudioContext||window.webkitAudioContext)();}catch(e){return;}
  vbus=actx.createGain();var dl=actx.createDelay();dl.delayTime.value=0.18;var fb=actx.createGain();fb.gain.value=0.33;
  vbus.connect(dl);dl.connect(fb);fb.connect(dl);dl.connect(actx.destination);vbus.connect(actx.destination);}
document.body.addEventListener('click',powerOn);

// ---- COMMS console: station navigation made easy -------------------------
var STATIONS=[
 {id:'explore',name:'EXPLORE',words:['explore','research','recon','inspect','scan','xray','intel'],hint:'target research: web-server recon, port scan, zombie harvest'},
 {id:'botnet',name:'BOTNET',words:['botnet','map','swarm','warroom','home','dock','tactical','fleet'],hint:'tactical map of your swarm'},
 {id:'attack',name:'ATTACK',words:['attack','arsenal','fire','weapons','strike','kill','target'],hint:'load weapons and FIRE'}
];
var CMDS=['help','clear','status','go','cd','explore','inspect','xray','harvest','botnet','attack','stop','about','motto','exit'];
var _hist=[],_histi=0;
function _curStation(){return window._curStation||'explore';}
function findStation(q){
  q=(q||'').toLowerCase().trim(); if(!q)return null;
  if(q==='1'||q==='2'||q==='3')return STATIONS[parseInt(q,10)-1];
  var s=STATIONS.filter(function(x){return x.id===q;})[0]; if(s)return s;
  s=STATIONS.filter(function(x){return x.words.indexOf(q)>=0;})[0]; if(s)return s;
  s=STATIONS.filter(function(x){return x.words.some(function(w){return w.indexOf(q)===0;})})[0]; if(s)return s;
  return STATIONS.filter(function(x){return x.id.indexOf(q)===0;})[0]||null;
}
function goStation(s,extra){
  if(window._deckShow)window._deckShow(s.id);
  window._curStation=s.id;
  document.querySelectorAll('.station').forEach(function(x){x.classList.toggle('on',x.getAttribute('data-view')===s.id);});
  _log('[AI] -> '+s.name+(extra?(' · '+extra):(' — '+s.hint)));
}
function stationList(){
  return STATIONS.map(function(s,i){return (i+1)+') '+s.name+'  →  go '+s.id+'  (aka '+(s.words.slice(0,4).join(', '))+') — '+s.hint;}).join('\n');
}
function _suggest(q,list){
  q=(q||'').toLowerCase(); if(!q)return null;
  var best=null,bs=-1;
  list.forEach(function(w){
    var sc=w.indexOf(q)===0?2:(w.indexOf(q)>0?1:0);
    if(sc>bs){bs=sc;best=w;}
  });
  return bs>0?best:null;
}
function shellExec(raw){
  var parts=raw.trim().split(/\s+/), cmd=(parts[0]||'').toLowerCase(), arg=parts.slice(1).join(' ');
  var phrase=(parts.join(' ').match(/zombie|dork|auto|harvest|loop|constant/)&&(cmd+':'+arg))||'';
  // multi-word phrases first: 'zombie harvest', 'dork <domain>', 'auto harvest', 'harvest loop'
  if(/^(zombie|auto)[ _-]?harvest/.test(raw.trim().toLowerCase())||/^harvest (loop|auto|constant)/.test(raw.trim().toLowerCase())){
    var rest=raw.trim().split(/\s+/).slice(1).join(' ');
    if(/loop|auto|constant/.test(raw.toLowerCase())){harvestLoopFire();return;}
    shellExec('harvest '+rest);return;
  }
  if(/^dork/.test(cmd)){ // 'dork <domain>' -> harvest with dorking engines
    var d=cmd==='dork'?arg:(cmd==='dorking'?arg:'');
    if(d){var hd=document.getElementById('harvest_domain');if(hd)hd.value=d;}
    _log('[AI] Dorking search engines + archives for: '+(d||'(watchlist)')+' ...');
    harvestFire();return;
  }
  var byStation=findStation(cmd);
  if(cmd==='help'||cmd==='?'||cmd==='commands'||cmd==='stations'||cmd==='ls'||cmd==='nav'){
    _log('[AI] STATIONS (click the rail, press 1/2/3, or type):');
    _log(stationList());
    _log('[AI] COMMANDS:');
    _log('  go <station> | cd <station> | 1|2|3 ....... jump to a station (bare "go" lists them)');
    _log('  explore <url> | inspect <url> | xray <url> [ports] | harvest <domain> | attack <url>');
    _log('  status ................................. swarm counters');
    _log('  clear .................................. wipe this console');
    _log('  stop ................................... halt every running operation');
    _log('  about | motto | exit');
    _log('[AI] tip: TAB completes commands/stations, UP/DOWN recalls history.');
    _log('[AI] tip: paste a bare url (http://site.com) or domain (site.com) and it will be routed for you.');
    return;
  }
  if(cmd==='clear'||cmd==='cls'){var l=document.getElementById('log');if(l)l.innerHTML='';return;}
  if(cmd==='status'){
    var panel=document.querySelector('.statside');
    if(panel){
      panel.querySelectorAll('.statrows>div').forEach(function(d){var sp=d.querySelector('span'),b=d.querySelector('b');if(sp&&b)_log('[AI] '+sp.textContent+': '+b.textContent);});
      var wp=panel.querySelector('.statwphd');if(wp)_log('[AI] '+wp.textContent.replace(/\s+/g,' ').trim());
    }else{var s=(typeof total_zombies!=='undefined')?total_zombies:'?';_log('[AI] swarm: '+s+' units');}
    return;
  }
  if(cmd==='go'||cmd==='cd'||cmd==='dock'||cmd==='open'){
    if(!arg&&byStation&&cmd!=='go'&&cmd!=='cd'){goStation(byStation);return;}
    if(!arg){_log('[AI] you are at: '+_curStation().toUpperCase());_log(stationList());return;}
    var s=findStation(arg);
    if(s){goStation(s);}
    else{
      _log("[AI] unknown station: '"+arg+"'");
      var sw=STATIONS.reduce(function(a,x){return a.concat(x.words.concat(x.id));},[]);
      var near=_suggest(arg,sw);
      if(near){var d=STATIONS.filter(function(x){return x.id===near||x.words.indexOf(near)>=0;})[0];if(d){_log("[AI] did you mean: 'go "+d.id+"'?  (type help)");return;}}
      _log('[AI] valid stations:');_log(stationList());
    }
    return;
  }
  if(cmd==='explore'||cmd==='inspect'||cmd==='scan'||cmd==='research'||cmd==='xray'){
    var st=findStation('explore');
    if(cmd==='xray'){goStation(st,'X-RAY port scan');if(arg){var xt=document.getElementById('xray_target');if(xt)xt.value=arg;}}
    else{goStation(st,'target research');if(arg){var at=document.getElementById('atarget');if(at)at.value=arg;}}
    return;
  }
  if(cmd==='harvest'||cmd==='zombies'){
    var st2=findStation('explore');
    goStation(st2,'zombie harvest');
    if(arg){var hd=document.getElementById('harvest_domain');if(hd)hd.value=arg;}
    else{_log('[AI] usage: harvest <domain>  e.g. harvest site.com');}
    return;
  }
  if(cmd==='attack'||cmd==='fire'||cmd==='arsenal'||cmd==='weapons'){
    var st3=findStation('attack');
    if(arg&&!/^https?:\/\//.test(arg))arg='http://'+arg;
    goStation(st3,arg||'arsenal ready');
    if(arg){var t=document.getElementById('target');if(t)t.value=arg;}
    return;
  }
  if(cmd==='stop'||cmd==='halt'){stopAll();return;}
  if(cmd==='engines'||cmd==='sources'){
    _log('[AI] DORKING ENGINES ('+['google','ddg','bing','brave','startpage','searx','mojeek','yahoo',
      'baidu','sogou','so360','naver','daum','yahoo_jp','goo_jp','yandex','seznam','mailru','qwant'].length+'):');
    _log('  western   : google, ddg, bing, brave, startpage, searx, mojeek, yahoo, qwant');
    _log('  asian     : baidu, sogou(so.com), so360, naver, daum, yahoo_jp, goo_jp, yandex, seznam, mailru');
    _log('[AI] ARCHIVES (wayback alternatives):');
    _log('  wayback (CDX, matchType=domain) | commoncrawl (5 indexes) | otx | urlscan');
    _log('  arquivo.pt (CDX + versionHistory) | memento (TimeTravel) | archive-it (timemap)');
    _log('[AI] anti-bot pages: solved in YOUR browser (hand-off), archives keep harvesting.');
    _log('[AI] restrict with: --dork-engines bing,ddg,naver   (or --dork-engines none)');
    return;
  }
  if(cmd==='about'||cmd==='version'){_log('[AI] UFONet v2.1 [W4R] W4Rr00M — https://ufonet.03c8.net');return;}
  if(cmd==='cwe'||cmd==='cwes'){
    goStation(findStation('explore'),'weakness classes');
    var q=arg.replace(/\s+/g,'');
    if(q){var hd=document.getElementById('harvest_domain');if(hd)hd.value=q;}
    _log('[AI] Weakness classes harvested by the daemon:');
    _log('  CWE-601  URL Redirection (Open Redirect) -> botnet/zombies.txt  [verified live]');
    _log('  CWE-918  SSRF            -> botnet/cwe-918.txt');
    _log('  CWE-79   XSS             -> botnet/cwe-79.txt');
    _log('  CWE-89   SQL Injection   -> botnet/cwe-89.txt');
    _log('  CWE-22   Path Traversal  -> botnet/cwe-22.txt');
    _log('  CWE-434  File Upload     -> botnet/cwe-434.txt');
    _log('  CWE-200  Info Exposure   -> botnet/cwe-200.txt');
    _log('  CWE-611  XXE             -> botnet/cwe-611.txt');
    _log('  CWE-1321 Prototype Poll. -> botnet/cwe-1321.txt');
    _log('[AI] usage: dork <domain> (601) | cwe 918 <domain> | enable/disable in botnet/cwes.txt');
    if(q)_log('[AI] dorking '+q+' ...'),setTimeout(function(){harvestLoopFire();},400);
    return;
  }
  if(/^cwe[\- ]?\d+/.test(cmd)){ // 'cwe918 example.com' / 'cwe 918 example.com'
    var m=cmd.match(/(\d{1,4})/);
    var cid=m?m[1]:'';
    var dm=arg&&!/^\d+$/.test(arg.split(' ')[0])?arg:arg.replace(/^\d+\s*/,'');
    if(dm){var h2=document.getElementById('harvest_domain');if(h2)h2.value=dm;}
    _log('[AI] -> CWE-'+cid+' harvest of '+(dm||'watchlist')+' (candidates, manual validation)');
    return;
  }
  if(cmd==='motto'){var _ms=(typeof MOTTOS!=='undefined'&&MOTTOS.length)?MOTTOS:['Si vis pacem, para bellum!'];_log('« '+_ms[Math.floor(Math.random()*_ms.length)]+' »');return;}
  if(cmd==='exit'||cmd==='quit'||cmd==='bye'){_log('[AI] comms channel stays open. Close the tab or STOP to halt.');return;}
  if(byStation){goStation(byStation);return;}
  if(/^https?:\/\/\S+$/.test(raw.trim())){shellExec('attack '+raw.trim());return;}
  if(/^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$/i.test(raw.trim())){shellExec('harvest '+raw.trim());_log('[AI] (routed a bare domain to HARVEST — use "attack <url>" to strike it)');return;}
  _log("[AI] unknown command: '"+cmd+"'");
  var d2=_suggest(cmd,CMDS.concat(['go','help','status','clear']));
  _log(d2?("[AI] did you mean: '"+d2+"'?  (type help)"):'[AI] type help for the station list.');
}

var _sh=document.getElementById('sh');
if(_sh){
  _sh.addEventListener('keydown',function(e){
    if(e.key==='Enter'){
      var cmd=_sh.value.trim();_sh.value='';_histi=_hist.length;
      if(!cmd)return;
      if(_hist[_hist.length-1]!==cmd)_hist.push(cmd);
      _log('cmdr@ufonet:~$ '+cmd);shellExec(cmd);
    }
    else if(e.key==='Tab'){
      e.preventDefault();
      var v=_sh.value.toLowerCase(),parts=v.split(/\s+/),base=(parts[0]||''),rest=parts.slice(1).join(' ');
      var m=parts[1]!==undefined?rest:base;
      if(parts[1]!==undefined){
        var sts=STATIONS.filter(function(s){return s.words.concat(s.id).some(function(w){return w.indexOf(m)===0;});});
        if(sts.length===1){_sh.value=base+' '+sts[0].id+' ';}
        else if(sts.length>1){_log('[AI] stations matching "'+m+'": '+sts.map(function(s){return s.id;}).join(' | '));}
        else{_log('[AI] no station matching "'+m+'" — try: '+STATIONS.map(function(s){return s.id;}).join(', '));}
      }
      else{
        var hits=CMDS.filter(function(w){return w.indexOf(m)===0;});
        if(hits.length===1){_sh.value=hits[0]+' ';}
        else if(hits.length>1){_log('[AI] commands: '+hits.join('  '));}
        else{_log('[AI] no completion for "'+m+'" (type help)');}
      }
    }
    else if(e.key==='ArrowUp'){e.preventDefault();if(_hist.length){_histi=Math.max(0,_histi-1);_sh.value=_hist[_histi]||'';}}
    else if(e.key==='ArrowDown'){e.preventDefault();if(_hist.length){_histi=Math.min(_hist.length,_histi+1);_sh.value=_histi<_hist.length?_hist[_histi]:'';}}
  });
}
// number keys switch stations when not typing into a field
document.addEventListener('keydown',function(e){
  var t=e.target;
  if(t&&(t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.isContentEditable))return;
  if(e.key==='1'||e.key==='2'||e.key==='3'){var s=STATIONS[parseInt(e.key,10)-1];if(s)goStation(s);}
  if(e.key==='?'){_log('[AI] type: help');}
});

// always-on harvesting: restore the watchlist and engage the daemon on boot
(function(){
  function _restore(){
    try{
      var w=localStorage.getItem('ufonet_harvest_watch');
      var e=localStorage.getItem('ufonet_harvest_every');
      if(w){var a=document.getElementById('harvest_watch');if(a)a.value=w;}
      if(e){var b=document.getElementById('harvest_every');if(b)b.value=e;}
      var c=document.getElementById('harvest_auto');
      if(w&&c&&c.checked){setTimeout(function(){harvestLoopFire();},3500);}
    }catch(e){}
  }
  if(document.readyState==='complete'||document.readyState==='interactive'){setTimeout(_restore,600);}
  else{document.addEventListener('DOMContentLoaded',function(){setTimeout(_restore,600);});}
})();
