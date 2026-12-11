/*
This file is part of the UFONet project, https://ufonet.03c8.net
Copyright (c) 2013/2026 | psy <epsylon@riseup.net>
*/
var MOTTOS=["Si vis pacem, para bellum!","Non serviam!","Oderint dum metuant!","Homo homini lupus!","Audemus jura nostra defendere!","Omnia mutantur, nihil interit!","Unus pro omnibus, omnes pro uno!","Necessitas caret lege!","Iniqua nunquam regna perpetuo manent!","Ab uno disce omnes!","Aut simul stabunt aut simul cadent!","Sic parvis magna!","Descensus in cuniculi cavum"];
(function(){var m=document.getElementById('bootmotto');if(!m)return;var L=(window.MOTTOS&&window.MOTTOS.length)?window.MOTTOS:MOTTOS;m.textContent='« '+L[Math.floor(Math.random()*L.length)]+' »';})();

var WEAPONS=["dbstress","loic","loris","slowread","goldeneye","rapidreset","finflood","ufosyn","xmas","nuke","ufoack","uforst","droper","overlap","pinger","ufoudp","spray","smurf","fraggle","tachyon","monlist","sniper","memcached","chargen","cldap","ssdp","qotd","tftp","wsdisco","coap","mssql","arms","plex","netbios","ripv1","middlebox","sackpanic","getbulk","rudy","pipeline","telnetiac","ultraudp","dukenuke"];

var WIKI={loic:"Low_Orbit_Ion_Cannon",loris:"Slowloris_(software)",slowread:"Slowloris_(software)",goldeneye:"Denial-of-service_attack#Application-layer_attacks",rapidreset:"HTTP/2",finflood:"Transmission_Control_Protocol#Connection_termination",ufosyn:"SYN_flood",xmas:"Christmas_tree_packet",nuke:"Sockstress",ufoack:"Denial-of-service_attack",uforst:"TCP_reset_attack",droper:"IP_fragmentation_attack",overlap:"IP_fragmentation_attack#Overlapping_fragment_attack",pinger:"Ping_flood",ufoudp:"UDP_flood_attack",spray:"Denial-of-service_attack#Reflected_attack",smurf:"Smurf_attack",fraggle:"Fraggle_attack",tachyon:"DNS_amplification_attack",monlist:"NTP_server_misuse_and_abuse",sniper:"Simple_Network_Management_Protocol",memcached:"Memcached",chargen:"Character_Generator_Protocol",cldap:"Lightweight_Directory_Access_Protocol",ssdp:"Simple_Service_Discovery_Protocol",qotd:"QOTD",tftp:"Trivial_File_Transfer_Protocol",wsdisco:"WS-Discovery",coap:"Constrained_Application_Protocol",mssql:"Microsoft_SQL_Server",arms:"Apple_Remote_Desktop",plex:"Plex_(software)",netbios:"NetBIOS",ripv1:"Routing_Information_Protocol",middlebox:"Network_middlebox",dbstress:"Stress_testing_(software)",sackpanic:"Transmission_Control_Protocol",getbulk:"Simple_Network_Management_Protocol",rudy:"R-U-Dead-Yet",pipeline:"HTTP_pipelining",telnetiac:"Telnet",ultraudp:"UDP_flood_attack",dukenuke:"Sockstress"};
function wlink(w){return WIKI[w]?('https://en.wikipedia.org/wiki/'+WIKI[w]):('https://en.wikipedia.org/w/index.php?search='+encodeURIComponent(w+' denial of service'));}
(function(){
  var g=document.getElementById('weapons');
  if(g){WEAPONS.forEach(function(w){var d=document.createElement('div');var isdb=(w==='dbstress');d.className=isdb?'w dbw':'w';d.innerHTML='<span><a class="wlk" href="'+wlink(w)+'" target="_blank" rel="noopener">'+w.toUpperCase()+'</a></span><input id="'+w+'" placeholder="'+(isdb?'search.php?q=':'0')+'">';g.appendChild(d);});var _ac=document.getElementById('allweapons');if(_ac&&_ac.checked)toggleAllWeapons(true);}
})();
function toggleAllWeapons(on){WEAPONS.forEach(function(w){if(w==='dbstress')return;var e=document.getElementById(w);if(e)e.value=on?'100':'';});}

(function(){
  var navs=document.querySelectorAll('[data-view]');
  function show(v){
    document.querySelectorAll('.view').forEach(function(x){x.classList.remove('on');});
    var el=document.getElementById('v-'+v); if(el)el.classList.add('on');
    var cm=document.querySelector('.comms'); if(cm)cm.style.display=(v==='mothership')?'none':'';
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
  if(WEAPONS.some(function(w){return vals[w]&&!{dbstress:1,loic:1,loris:1,goldeneye:1,rudy:1,pipeline:1}[w];})){_log('[AI] ROOT REQUIRED — if prompted, type the sudo password in the terminal where UFONet is running');}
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

function _reconRun(startCmd,updCmd,query,label,clear,onDone,notice,feedId){
  var f=document.getElementById(feedId||'exfeed');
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
function xrayFire(){
  var t=_val('xray_target');
  if(!t){window.alert('Enter a target, e.g. http://site.com');return;}
  var ps=_val('xray_ports');
  var q='xray='+encodeURIComponent(t)+(ps?('&ports='+encodeURIComponent(ps)):'');
  _st('a-mode','PORT SCAN');_st('a-status','SCANNING');
  _log('[AI] X-Ray port scan on '+t+(ps?(' ['+ps+']'):'')+' ...');_opToggle('xray_button','xray_stop',true);
  _reconRun('cmd_xray','cmd_xray_update',q,'xray · '+t,true,function(){_st('a-status','DONE');_opToggle('xray_button','xray_stop',false);},'ROOT REQUIRED — if prompted, type the sudo password in the terminal where UFONet is running');
}

function swarmSync(){
  var p=_val('community_peers');
  if(!p){window.alert('Enter peer endpoints, e.g. https://node1/community,https://node2/community');return;}
  _log('[AI] Community: signed zombie exchange with peers ...');_opToggle('swarm_button','swarm_stop',true);
  _reconRun('cmd_community','cmd_community_update','peers='+encodeURIComponent(p),'community · sync',true,function(){_opToggle('swarm_button','swarm_stop',false);},null,'swarmfeed');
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

function shellExec(raw){
  var parts=raw.trim().split(/\s+/), cmd=(parts[0]||'').toLowerCase(), arg=parts.slice(1).join(' ');
  var go=window._deckShow||function(){};
  var STATIONS=['explore','botnet','attack'];
  if(cmd==='help'||cmd==='?'){
    _log('commands: help | clear | status | go <station> | explore <url> | attack <url> | botnet');
    _log('stations: '+STATIONS.join(' '));
    return;
  }
  if(cmd==='clear'){var l=document.getElementById('log');if(l)l.innerHTML='';return;}
  if(cmd==='status'){
    var panel=document.querySelector('.statside');
    if(panel){
      panel.querySelectorAll('.statrows>div').forEach(function(d){var sp=d.querySelector('span'),b=d.querySelector('b');if(sp&&b)_log('[AI] '+sp.textContent+': '+b.textContent);});
      var wp=panel.querySelector('.statwphd');if(wp)_log('[AI] '+wp.textContent.replace(/\s+/g,' ').trim());
    }else{var s=(typeof total_zombies!=='undefined')?total_zombies:'?';_log('[AI] swarm: '+s+' units');}
    return;
  }
  if(cmd==='live'||cmd==='golive'||(cmd==='go'&&(arg||'').toLowerCase()==='live')){launchInvaders();_log('[AI] -> LIVE // entering hyperspace');return;}
  if(cmd==='go'){
    var v=(arg||'').toLowerCase();
    if(STATIONS.indexOf(v)>=0){go(v);_log('[AI] -> '+v);}
    else _log("[AI] unknown station: '"+arg+"' (type help)");
    return;
  }
  if(cmd==='explore'||cmd==='inspect'){go('explore');if(arg){var at=document.getElementById('atarget');if(at)at.value=arg;}_log('[AI] -> explore'+(arg?(' · '+arg):''));return;}
  if(cmd==='attack'||cmd==='target'){go('attack');if(arg){var t=document.getElementById('target');if(t)t.value=arg;}_log('[AI] -> attack'+(arg?(' · '+arg):''));return;}
  if(STATIONS.indexOf(cmd)>=0){go(cmd);_log('[AI] -> '+cmd);return;}
  _log("[AI] unknown command: '"+cmd+"' - type help");
}

var _sh=document.getElementById('sh');
if(_sh){_sh.addEventListener('keydown',function(e){if(e.key==='Enter'){var cmd=_sh.value.trim();_sh.value='';if(!cmd)return;_log('cmdr@ufonet:~$ '+cmd);shellExec(cmd);}});}

var MUSEUM_VIDEOS=[
 {t:'v1.7 · /KRÄK!eN/',f:'ufonet-kraken.mp4'},
 {t:'v1.4 · T!M3-WaRS',f:'ufonet-timewars.ogv'},
 {t:'v1.3 · SingularitY!',f:'ufonet-sly.ogv'},
 {t:'v1.2 · Armageddon!',f:'ufonet-armageddon.ogv'},
 {t:'v1.1 · Quantum Hydra!',f:'ufonet-hydra.ogv'},
 {t:'v1.0 · TachYon!',f:'ufonet-tachyon-poc-attack.ogv'},
 {t:'v0.9 · Blazar!',f:'ufonet-v0.9.ogv'},
 {t:'v0.7 · Big Crunch!',f:'UFONet-v0.7.ogv'},
 {t:'v0.6 · Galactic Offensive!',f:'UFONet-v0.6.ogv'}
];
function mothershipPage(which){
  var mc=document.getElementById('movc'), ov=document.getElementById('mov'); if(!mc||!ov)return;
  if(which==='streams'){mc.removeAttribute('data-page');mc.innerHTML='<div id="strgrid" class="strgrid"></div>';loadStreams();}
  else if(which==='museum'){mc.removeAttribute('data-page');var mh='<div class="strgrid">';MUSEUM_VIDEOS.forEach(function(v,i){mh+='<div class="strcard" onclick="playMuseum('+i+')"><video preload="metadata" muted onloadedmetadata="try{this.currentTime=2;}catch(e){}" src="https://ufonet.03c8.net/ufonet/'+v.f+'"></video><div class="st">'+v.t+'</div></div>';});mc.innerHTML=mh+'</div>';}
  else{var src=document.getElementById(which+'_src');mc.innerHTML=src?src.innerHTML:'';mc.setAttribute('data-page','/'+which);}
  ov.style.display='';
}
function closeMov(){var ov=document.getElementById('mov');if(ov)ov.style.display='none';var mc=document.getElementById('movc');if(mc){mc.innerHTML='';mc.removeAttribute('data-page');}}
function playStream(uuid){var c=document.getElementById('vlbc'),v=document.getElementById('vlb');if(!c||!v)return;c.innerHTML='<iframe src="https://video.hardlimit.com/videos/embed/'+uuid+'" allowfullscreen></iframe>';v.style.display='flex';}
function playMuseum(i){var vd=MUSEUM_VIDEOS[i],c=document.getElementById('vlbc'),v=document.getElementById('vlb');if(!vd||!c||!v)return;c.innerHTML='<video src="https://ufonet.03c8.net/ufonet/'+vd.f+'" controls autoplay></video>';v.style.display='flex';}
function closeVlb(){var v=document.getElementById('vlb');if(v)v.style.display='none';var c=document.getElementById('vlbc');if(c)c.innerHTML='';}
function loadStreams(){
  var g=document.getElementById('strgrid'); if(!g)return;
  var base='https://video.hardlimit.com', chan='<div class="dim">could not load streams. <a href="'+base+'/c/thehackerstyle/videos" target="_blank" rel="noopener">open channel</a></div>';
  g.innerHTML='<div class="dim">loading…</div>';
  var all=[];
  function page(start){
    fetch('/streams?start='+start).then(function(r){return r.json();}).then(function(d){
      var vids=(d&&d.data)||[]; all=all.concat(vids);
      var total=(d&&d.total)||all.length;
      if(vids.length>0&&all.length<total){page(start+100);}
      else{renderStreams(g,base,all,chan);}
    }).catch(function(){if(all.length){renderStreams(g,base,all,chan);}else{g.innerHTML=chan;}});
  }
  page(0);
}
function renderStreams(g,base,vids,chan){
  if(!vids.length){g.innerHTML=chan;return;}
  g.innerHTML='';
  vids.forEach(function(v){
    var c=document.createElement('div'); c.className='strcard';
    var th=v.thumbnailPath?base+v.thumbnailPath:'';
    c.innerHTML='<img src="'+th+'" alt="" loading="lazy"><div class="st">'+String(v.name||'').replace(/</g,'&lt;')+'</div>';
    c.addEventListener('click',function(){playStream(v.uuid);});
    g.appendChild(c);
  });
}
function launchInvaders(){
  if(document.getElementById('invaders_ov'))return;
  if(typeof Game==='undefined'){var s=document.createElement('script');s.src='/js/spaceinvaders.js';s.onload=_startInvaders;document.body.appendChild(s);return;}
  _startInvaders();
}
function _startInvaders(){
  var ov=document.createElement('div');ov.id='invaders_ov';
  var cv=document.createElement('canvas');cv.id='invaders_cv';
  var tip=document.createElement('div');tip.id='invaders_tip';tip.textContent='◄ ► move · SPACE fire · ESC exit';
  ov.appendChild(cv);ov.appendChild(tip);document.body.appendChild(ov);
  cv.width=window.innerWidth;cv.height=window.innerHeight;
  window.game=new Game();
  window.game.config.gameWidth=Math.min(cv.width*0.6,900);
  window.game.config.gameHeight=Math.min(cv.height*0.72,640);
  try{window.game.initialise(cv);window.game.start();}catch(e){}
  var kd=function(e){if(e.keyCode===27){closeInvaders();return;}if([37,39,32].indexOf(e.keyCode)>-1)e.preventDefault();try{window.game.keyDown(e.keyCode);}catch(x){}};
  var ku=function(e){try{window.game.keyUp(e.keyCode);}catch(x){}};
  window.addEventListener('keydown',kd);window.addEventListener('keyup',ku);
  window._inv={game:window.game,kd:kd,ku:ku,ov:ov};
}
function closeInvaders(){var s=window._inv;if(!s)return;try{s.game.stop();}catch(e){}window.removeEventListener('keydown',s.kd);window.removeEventListener('keyup',s.ku);if(s.ov&&s.ov.parentNode)s.ov.parentNode.removeChild(s.ov);window._inv=null;}
window.addEventListener('load',function(){var lv=document.querySelector('.livetop');if(lv){lv.addEventListener('click',function(e){e.preventDefault();launchInvaders();});}});

function attackThis(u){u=(u||'').trim();if(!u)return;var t=document.getElementById('target');if(t)t.value=u;var m=document.getElementById('mod_only');if(m)m.checked=false;if(window._deckShow)_deckShow('attack');}
