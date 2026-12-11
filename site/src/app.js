import { json2satrec } from '../node_modules/satellite.js/dist/io.js';
import { propagate } from '../node_modules/satellite.js/dist/propagation.js';
const satellite = { json2satrec, propagate };
import { earthGL } from './earthgl.js';
{
const $=s=>document.querySelector(s);
const RM=matchMedia('(prefers-reduced-motion: reduce)').matches;
const LOOKB=/look=b/.test(location.search);
const GC=['#f2f5ff','#7fe3ff','#ffb020','#3ed6a8','#ff5a8a','#b79bff','#ff6f59','#ffd84d'];
const GROUPC={'SpaceX':'#f2f5ff','Other US':'#5aa9ff','USSR / Russia':'#ff5a4e','China':'#ffb020','Europe':'#9d8bff','Japan':'#ff8fc8','India':'#3ed6a8','Rocket Lab':'#9aa6bb','Others':'#55607a'};
const fmt=n=>n.toLocaleString('en-US');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let EARTH,LAUNCH,SATS,LAST=2026,LY=2025,ACTIVE=0,UP=null,arcs=[];

/* ---------- orbit model: Kepler + J2 secular drift ---------- */
const MU=398600.4418,RE=6378.137,J2=1.08262668e-3,D2R=Math.PI/180;
function prep(s){const [name,id,ep,mm,e,i,raan,argp,ma,,,,kind,yr]=s;const n=mm*2*Math.PI/86400,a=Math.cbrt(MU/(n*n)),p=a*(1-e*e),f=1.5*J2*(RE/p)**2*n,ci=Math.cos(i*D2R);
 return {name,id,rec:s,yr:yr||0,kind,t0:Date.parse(ep.endsWith('Z')?ep:ep+'Z'),n,a,e,i:i*D2R,O0:raan*D2R,w0:argp*D2R,M0:ma*D2R,Od:-f*ci,wd:f*(2-2.5*(1-ci*ci)),x:0,y:0,z:0}}
function gmst(t){const jd=t/86400000+2440587.5;return ((280.46061837+360.98564736629*(jd-2451545))%360)*D2R}
function prop(s,t,g){const dt=(t-s.t0)/1000;let M=(s.M0+s.n*dt)%(2*Math.PI),E=M;for(let k=0;k<6;k++)E=E-(E-s.e*Math.sin(E)-M)/(1-s.e*Math.cos(E));
 const nu=2*Math.atan2(Math.sqrt(1+s.e)*Math.sin(E/2),Math.sqrt(1-s.e)*Math.cos(E/2)),r=s.a*(1-s.e*Math.cos(E)),O=s.O0+s.Od*dt-g,u=s.w0+s.wd*dt+nu,cu=Math.cos(u),su=Math.sin(u),cO=Math.cos(O),sO=Math.sin(O),ci=Math.cos(s.i);
 s.x=r*(cO*cu-sO*su*ci);s.y=r*(sO*cu+cO*su*ci);s.z=r*su*Math.sin(s.i);return s}
function sunVec(t){const d=t/86400000+2440587.5-2451545,L=(280.46+0.9856474*d)*D2R,g=(357.528+0.9856003*d)*D2R,l=L+(1.915*Math.sin(g)+0.02*Math.sin(2*g))*D2R,ep=23.439*D2R,gm=gmst(t);
 const x=Math.cos(l),y=Math.cos(ep)*Math.sin(l),z=Math.sin(ep)*Math.sin(l);return [x*Math.cos(-gm)-y*Math.sin(-gm),x*Math.sin(-gm)+y*Math.cos(-gm),z]}

/* ---------- globe ---------- */
const cv=$('#globe'),cx=cv.getContext('2d');let W=0,H=0,DPR=1;
let EGL=null;try{EGL=earthGL($('#earthGL'),innerWidth>900);if(EGL)EGL.loaded.catch(()=>{EGL=null})}catch(e){EGL=null}
let GX=0,GY=0,lon0=-40,lat0=25,zoom='leo',speed=1,simT=Date.now(),lastReal=performance.now(),drag=null,city=null,revealN=Infinity,stars=[],uz=1,only=-1,FR=0,SEL=null,down=null;
function size(){DPR=Math.min(2,devicePixelRatio||1);W=cv.clientWidth;H=cv.clientHeight;cv.width=W*DPR;cv.height=H*DPR;cx.setTransform(DPR,0,0,DPR,0,0);
 stars=Array.from({length:220},()=>[Math.random()*W,Math.random()*H,Math.random()])}
new ResizeObserver(size).observe(cv);
function proj(lat,lon,r,R,c){const p=lat*D2R,l=(lon-lon0)*D2R,p0=lat0*D2R,cp=Math.cos(p);
 const x=r*cp*Math.sin(l),y=r*(Math.cos(p0)*Math.sin(p)-Math.sin(p0)*cp*Math.cos(l)),z=r*(Math.sin(p0)*Math.sin(p)+Math.cos(p0)*cp*Math.cos(l));
 c[0]=GX+x*R;c[1]=GY-y*R;c[2]=z;c[3]=(z>0)||(x*x+y*y>1);return c}
const C=[0,0,0,0];
function drawGlobe(){
 const wide=W>900,base=wide?Math.min(W*0.56,innerHeight*0.86):Math.min(W,H);GX=wide?W*0.72:W/2;GY=wide?Math.min(H,innerHeight)*0.52+10:H/2;
 const R=base*(zoom==='leo'?0.36:0.072)*uz,g=gmst(simT);
 cx.clearRect(0,0,W,H);
 const sv=sunVec(simT),sl=Math.atan2(sv[2],Math.hypot(sv[0],sv[1]))/D2R,so=Math.atan2(sv[1],sv[0])/D2R,GLON=EGL&&EGL.ready;
 if(EGL)EGL.draw(W,H,DPR,GX,GY,R,lon0*D2R,lat0*D2R,sl*D2R,so*D2R);
 for(const s of stars){if(GLON&&(s[0]-GX)**2+(s[1]-GY)**2<R*R)continue;cx.fillStyle=`rgba(200,215,255,${0.15+s[2]*0.5})`;cx.fillRect(s[0],s[1],s[2]>0.9?1.6:1,s[2]>0.9?1.6:1)}
 const gr=cx.createRadialGradient(GX,GY,R*0.9,GX,GY,R*1.25);gr.addColorStop(0,'rgba(80,160,255,0.28)');gr.addColorStop(1,'rgba(80,160,255,0)');cx.fillStyle=gr;cx.beginPath();cx.arc(GX,GY,R*1.25,0,7);cx.fill();
if(!GLON){ const g2=cx.createRadialGradient(GX-R*.35,GY-R*.35,R*.1,GX,GY,R);g2.addColorStop(0,'#14264a');g2.addColorStop(1,'#060b18');cx.fillStyle=g2;cx.beginPath();cx.arc(GX,GY,R,0,7);cx.fill();
 const ds=R>60?Math.min(2.6,Math.max(1.4,R/150)):0.9;
 for(const d of EARTH.dots){proj(d[1],d[0],1,R,C);if(C[2]<=0)continue;
  const day=Math.sin(d[1]*D2R)*Math.sin(sl*D2R)+Math.cos(d[1]*D2R)*Math.cos(sl*D2R)*Math.cos((d[0]-so)*D2R);
  cx.fillStyle=day>0?`rgba(150,195,255,${0.5+0.5*C[2]})`:`rgba(90,120,190,${0.35+0.4*C[2]})`;cx.fillRect(C[0]-ds/2,C[1]-ds/2,ds,ds)}}
 if(city){proj(city.lat,city.lon,1,R,C);if(C[2]>0){cx.strokeStyle='#ff7a2f';cx.lineWidth=2;cx.beginPath();cx.arc(C[0],C[1],6+3*Math.sin(performance.now()/300),0,7);cx.stroke();cx.fillStyle='#ff7a2f';cx.beginPath();cx.arc(C[0],C[1],3,0,7);cx.fill()}}
 drawLaunches(R);
 // satellites
 const n=Math.min(SATS.length,revealN);
 for(let k=0;k<n;k++){const s=SATS[k];prop(s,simT,g);const r=Math.hypot(s.x,s.y,s.z);const lat=Math.asin(s.z/r)/D2R,lon=Math.atan2(s.y,s.x)/D2R;proj(lat,lon,r/RE,R,C);
  if(!C[3])continue;if(C[0]<-5||C[0]>W+5||C[1]<-5||C[1]>H+5)continue;
  if(only>=0&&s.kind!==only)continue;const sl=s.kind===0&&only<0,front=GLON&&C[2]>0;const sz=(sl?(front?1.6:1.5):(front?2.1:2))*Math.min(1.8,Math.sqrt(uz));
  if(front&&!LOOKB){cx.globalAlpha=0.7;cx.fillStyle='#02040a';cx.fillRect(C[0]-sz/2-0.9,C[1]-sz/2-0.9,sz+1.8,sz+1.8)}
  if(front&&LOOKB){cx.fillStyle=GC[s.kind];cx.globalAlpha=sl?0.16:0.24;cx.fillRect(C[0]-sz/2-1.6,C[1]-sz/2-1.6,sz+3.2,sz+3.2)}
  cx.fillStyle=GC[s.kind];cx.globalAlpha=(C[2]>0?1:0.5)*(sl?(front?0.8:0.85):1);cx.fillRect(C[0]-sz/2,C[1]-sz/2,sz,sz);s.px=C[0];s.py=C[1];s.fr=FR;s.alt=r-RE}
 cx.globalAlpha=1;FR++;
 if(SEL&&SEL.fr===FR-1){cx.strokeStyle='#fff';cx.lineWidth=1.5;cx.beginPath();cx.arc(SEL.px,SEL.py,7,0,7);cx.stroke();placeTip()}else if(SEL)$('#satTip').hidden=true;
 cx.globalAlpha=1;
 if(zoom==='all'){cx.fillStyle='#93a0b8';cx.font='12px Inter,sans-serif';cx.textAlign='center';cx.fillText('Geostationary ring, 35,786 km up',GX,GY-R*6.75-8);cx.textAlign='start'}
}
function tick(now){const dt=now-lastReal;lastReal=now;simT+=dt*speed;
 if(drag===null&&!city&&!RM)lon0+=dt*0.004/uz;
 if(cityAnim){const k=Math.min(1,(now-cityAnim.t)/(cityAnim.d||1400)),e=k<.5?2*k*k:1-(-2*k+2)**2/2;lon0=cityAnim.l0+(cityAnim.l1-cityAnim.l0)*e;lat0=cityAnim.p0+(cityAnim.p1-cityAnim.p0)*e;if(k>=1)cityAnim=null}
 drawGlobe();requestAnimationFrame(tick)}
let cityAnim=null;
// zoom: +/- buttons, pinch on touch, trackpad pinch or ctrl+wheel (plain wheel still scrolls the page), double-click resets
const ptrs=new Map();let pinch=null;
function setZoom(z){uz=Math.max(1,Math.min(8,z));$('#zreset').hidden=uz<1.05;$('#zin').disabled=uz>=8;$('#zout').disabled=uz<=1}
cv.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY];ptrs.set(e.pointerId,[e.clientX,e.clientY]);cv.setPointerCapture(e.pointerId);
 if(ptrs.size===2){const [a,b]=[...ptrs.values()];pinch=[Math.hypot(a[0]-b[0],a[1]-b[1]),uz];drag=null;return}
 drag=[e.clientX,e.clientY,lon0,lat0];cv.style.cursor='grabbing'});
cv.addEventListener('pointermove',e=>{if(ptrs.has(e.pointerId))ptrs.set(e.pointerId,[e.clientX,e.clientY]);
 if(pinch&&ptrs.size===2){const [a,b]=[...ptrs.values()];setZoom(pinch[1]*Math.hypot(a[0]-b[0],a[1]-b[1])/Math.max(1,pinch[0]));return}
 if(!drag)return;lon0=drag[2]-(e.clientX-drag[0])*0.3/uz;lat0=Math.max(-80,Math.min(80,drag[3]+(e.clientY-drag[1])*0.3/uz))});
cv.addEventListener('wheel',e=>{if(!e.ctrlKey)return;e.preventDefault();setZoom(uz*Math.exp(-e.deltaY*0.01))},{passive:false});
cv.addEventListener('dblclick',()=>setZoom(1));
$('#zin').onclick=()=>setZoom(uz*1.6);$('#zout').onclick=()=>setZoom(uz/1.6);$('#zreset').onclick=()=>setZoom(1);
const up=e=>{if(down&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<6&&ptrs.size===1)pick(e,14);down=null;ptrs.delete(e.pointerId);if(ptrs.size<2)pinch=null;drag=null;cv.style.cursor='grab'};cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
for(const b of document.querySelectorAll('#speed button'))b.onclick=()=>{speed=+b.dataset.s;if(speed===1)simT=Date.now();document.querySelectorAll('#speed button').forEach(x=>x.setAttribute('aria-pressed',x===b))};
for(const b of document.querySelectorAll('#zoom button'))b.onclick=()=>{zoom=b.dataset.z;document.querySelectorAll('#zoom button').forEach(x=>x.setAttribute('aria-pressed',x===b))};

/* ---------- what's over me ---------- */
const CITIES=[['New York',40.71,-74.01,'America/New_York'],['Seattle',47.61,-122.33,'America/Los_Angeles'],['San Francisco',37.77,-122.42,'America/Los_Angeles'],['Los Angeles',34.05,-118.24,'America/Los_Angeles'],['Chicago',41.88,-87.63,'America/Chicago'],['Houston',29.76,-95.37,'America/Chicago'],['Miami',25.76,-80.19,'America/New_York'],['Denver',39.74,-104.99,'America/Denver'],['Toronto',43.65,-79.38,'America/Toronto'],['Mexico City',19.43,-99.13,'America/Mexico_City'],['London',51.51,-0.13,'Europe/London'],['Paris',48.86,2.35,'Europe/Paris'],['Berlin',52.52,13.4,'Europe/Berlin'],['Madrid',40.42,-3.7,'Europe/Madrid'],['Lagos',6.52,3.38,'Africa/Lagos'],['Nairobi',-1.29,36.82,'Africa/Nairobi'],['Cairo',30.04,31.24,'Africa/Cairo'],['Dubai',25.2,55.27,'Asia/Dubai'],['Mumbai',19.08,72.88,'Asia/Kolkata'],['Bengaluru',12.97,77.59,'Asia/Kolkata'],['Singapore',1.35,103.82,'Asia/Singapore'],['Beijing',39.9,116.4,'Asia/Shanghai'],['Shanghai',31.23,121.47,'Asia/Shanghai'],['Seoul',37.57,126.98,'Asia/Seoul'],['Tokyo',35.68,139.65,'Asia/Tokyo'],['Sydney',-33.87,151.21,'Australia/Sydney'],['Auckland',-36.85,174.76,'Pacific/Auckland'],['São Paulo',-23.55,-46.63,'America/Sao_Paulo'],['Buenos Aires',-34.6,-58.38,'America/Argentina/Buenos_Aires'],['Cape Canaveral',28.39,-80.6,'America/New_York']];
$('#city').innerHTML='<option value="" disabled selected>Pick a city</option>'+CITIES.map((c,i)=>`<option value="${i}">${esc(c[0])}</option>`).join('');
function elev(s,ox,oy,oz){const dx=s.x-ox,dy=s.y-oy,dz=s.z-oz,d=Math.hypot(dx,dy,dz);return Math.asin((dx*ox+dy*oy+dz*oz)/(d*RE))/D2R}
function ecef(s,g){const c=Math.cos(-g),sn=Math.sin(-g),x=s.x*c-s.y*sn,y=s.x*sn+s.y*c;s.x=x;s.y=y;return s}
function obsVec(lat,lon){return [RE*Math.cos(lat*D2R)*Math.cos(lon*D2R),RE*Math.cos(lat*D2R)*Math.sin(lon*D2R),RE*Math.sin(lat*D2R)]}
function sunlit(s,sv){const dot=s.x*sv[0]+s.y*sv[1]+s.z*sv[2];if(dot>0)return true;const px=s.x-dot*sv[0],py=s.y-dot*sv[1],pz=s.z-dot*sv[2];return Math.hypot(px,py,pz)>RE}
function sgpRec(s){const r=s.rec;return satellite.json2satrec({OBJECT_NAME:r[0],OBJECT_ID:'',EPOCH:r[2],MEAN_MOTION:r[3],ECCENTRICITY:r[4],INCLINATION:r[5],RA_OF_ASC_NODE:r[6],ARG_OF_PERICENTER:r[7],MEAN_ANOMALY:r[8],EPHEMERIS_TYPE:0,CLASSIFICATION_TYPE:'U',NORAD_CAT_ID:r[1],ELEMENT_SET_NO:999,REV_AT_EPOCH:0,BSTAR:r[9],MEAN_MOTION_DOT:r[10],MEAN_MOTION_DDOT:r[11]})}
function sgpAt(rec,t,o){const p=satellite.propagate(rec,new Date(t));const e=p&&p.position;if(!e)return null;const g=gmst(t),c=Math.cos(-g),sn=Math.sin(-g);o.x=e.x*c-e.y*sn;o.y=e.x*sn+e.y*c;o.z=e.z;return o}
function passes(s,lat,lon,t0){const [ox,oy,oz]=obsVec(lat,lon),out=[],rec=sgpRec(s),q={x:0,y:0,z:0};let inP=null;
 for(let t=t0;t<t0+86400000;t+=20000){if(!sgpAt(rec,t,q))break;const el=elev(q,ox,oy,oz);
  if(el>10){const sv=sunVec(t),sunEl=Math.asin((sv[0]*ox+sv[1]*oy+sv[2]*oz)/RE)/D2R,vis=sunlit(q,sv)&&sunEl<-6;
   if(!inP)inP={t,max:el,vis:false};if(el>inP.max)inP.max=el;inP.vis=inP.vis||vis}
  else if(inP){out.push(inP);inP=null}}
 return out}
function overNow(lat,lon){const [ox,oy,oz]=obsVec(lat,lon),t=Date.now(),g=gmst(t);let sl=0,other=0;
 for(const s of SATS){prop(s,t,g);ecef(s,0);if(elev(s,ox,oy,oz)>10){s.kind===0?sl++:other++}}return {sl,other}}

function showCity(){const c=CITIES[+$('#city').value];city={lat:c[1],lon:c[2]};cityAnim={t:performance.now(),l0:lon0,l1:lon0+near(lon0,c[2]),p0:lat0,p1:Math.max(-60,Math.min(60,c[1]))};
 zoom='leo';document.querySelectorAll('#zoom button').forEach(x=>x.setAttribute('aria-pressed',x.dataset.z==='leo'));
 const o=overNow(c[1],c[2]);const named=[25544,48274,20580],nice={25544:'Space Station (ISS)',48274:'China\'s Tiangong station',20580:'Hubble telescope'};
 const tf=new Intl.DateTimeFormat('en-US',{weekday:'short',hour:'numeric',minute:'2-digit',timeZone:c[3]});
 let rows='';for(const nm of named){const s=SATS.find(x=>x.id===nm);if(!s)continue;const p=passes(s,c[1],c[2],Date.now());
  if(!p.length){rows+=`<div class="row"><b>${esc(nice[nm])}</b><span class="dim">No pass in the next 24 hours</span></div>`;continue}
  const v=p.find(x=>x.vis)||p[0];rows+=`<div class="row"><b>${esc(nice[nm])}</b><span>${esc(tf.format(new Date(v.t)))} &middot; ${Math.round(v.max)}&deg; high <span class="tag ${v.vis?'vis':''}">${v.vis?'Visible to the eye':'Not visible (daylight or shadow)'}</span></span></div>`}
 $('#over').innerHTML=`<div class="sm dim">Above ${esc(c[0])} right now (higher than 10&deg; over the horizon)</div><div style="display:flex;gap:28px;margin:6px 0 10px"><div><div class="num" style="font-size:34px;color:#f2f5ff">${fmt(o.sl)}</div><div class="sm dim">Starlink</div></div><div><div class="num" style="font-size:34px;color:var(--cyan)">${fmt(o.other)}</div><div class="sm dim">everything else</div></div></div><div class="sm dim" style="margin-bottom:4px">Next passes, ${esc(c[0])} time</div>${rows}`}
$('#city').addEventListener('change',showCity);

/* ---------- intro ---------- */
function intro(done){if(RM){done();return}const el=$('#intro'),iy=$('#iy'),ic=$('#ic');let stop=false;
 const fin=()=>{if(stop)return;stop=true;revealN=Infinity;$('#activeN').textContent=fmt(ACTIVE);el.classList.add('gone');done()};$('#skip').onclick=fin;
 let t0=null;const D=5500,caps=[[1957,'One satellite.'],[1969,'People walk on the Moon.'],[1991,'The Soviet Union ends.'],[2004,'Launches sink to a 40-year low.'],[2019,'Starlink begins.'],[LAST,'']];
 (function f(now){if(stop)return;if(t0===null)t0=now;const k=Math.min(1,(now-t0)/D),e=k*k,y=Math.round(1957+e*(LAST-1957));iy.textContent=y;const cap=caps.filter(c=>c[0]<=y).pop();ic.textContent=cap?cap[1]:'';
  revealN=SATS.findIndex(s=>s.yr>y);if(revealN<0)revealN=SATS.length;const cn=Math.round(ACTIVE*revealN/SATS.length);$('#activeN').textContent=fmt(cn);$('#icount').textContent=fmt(revealN)+' launched by then still work today';if(k>0.82)el.style.opacity=String(1-(k-0.82)/0.18);if(k<1)requestAnimationFrame(f);else fin()})(performance.now())}

/* ---------- launch race ---------- */
const ERAS=[[1957,1969,'Space race','The Soviet Union and the US race to orbit, then to the Moon.','Space race'],[1970,1991,'Soviet workhorse years','The USSR flies about three of every four launches on Earth, many of them short-lived spy satellites.','Soviet years'],[1992,2015,'The long lull','After the Soviet collapse, launches drop by about a third from the Cold War pace and stay there for more than 20 years.','Long lull'],[2016,2019,'Reused rockets arrive','SpaceX lands its first booster in late 2015 and reflies its first used booster in 2017. Cheaper flights change the math.','Reuse'],[2020,9999,'The constellation boom','Starlink, OneWeb and China\'s new networks need thousands of satellites. Launches triple. China flies the second most.','Boom']];
let yr=1957,playing=false,ptimer=null;
const sc=$('#streaks'),sx=sc.getContext('2d');let SW=0,SH=0,shots=[];
function ssize(){const d=Math.min(2,devicePixelRatio||1);SW=sc.clientWidth;SH=sc.clientHeight;sc.width=SW*d;sc.height=SH*d;sx.setTransform(d,0,0,d,0,0)}
new ResizeObserver(ssize).observe(sc);
function drawMap(){const s=LAUNCH.sites[yr]||[];const maxn=Math.max(1,...s.map(x=>x[2]));
 $('#map').innerHTML=`<path d="${EARTH.path}" fill="#16213a" stroke="#22304f" stroke-width=".3"/>`+s.map(x=>`<circle cx="${x[0]+180}" cy="${90-x[1]}" r="${(1+3*Math.sqrt(x[2]/maxn)).toFixed(2)}" fill="#ff7a2f" fill-opacity=".35"/>`).join('')}
function fire(){const s=LAUNCH.sites[yr]||[];for(const x of s){const k=x[2];for(let j=0;j<k;j++)shots.push({x:(x[0]+180)/360,y:(90-x[1])/180,t:performance.now()+Math.random()*650,h:0.25+Math.random()*0.25,dx:(Math.random()-.5)*0.04})}}
function streakLoop(now){sx.clearRect(0,0,SW,SH);shots=shots.filter(s=>now-s.t<900);
 for(const s of shots){const k=(now-s.t)/900;if(k<0)continue;const x0=s.x*SW,y0=s.y*SH,x1=x0+s.dx*SW*k,y1=y0-s.h*SH*k;
  const g=sx.createLinearGradient(x0,y0,x1,y1);g.addColorStop(0,'rgba(255,122,47,0)');g.addColorStop(1,`rgba(255,200,150,${1-k})`);sx.strokeStyle=g;sx.lineWidth=1.6;sx.beginPath();sx.moveTo(x0,y0);sx.lineTo(x1,y1);sx.stroke();
  sx.fillStyle=`rgba(255,240,220,${1-k})`;sx.fillRect(x1-1,y1-1,2.4,2.4)}
 requestAnimationFrame(streakLoop)}
function setYear(y,anim){yr=y;const i=y-1957,tot=LAUNCH.groups.reduce((a,g)=>a+LAUNCH.series[g][i],0),f=LAUNCH.fails[i];
 $('#ybig').textContent=y;$('#scrub').value=y;
 $('#ysub').innerHTML=`<b>${fmt(tot)}</b> orbital launch attempts${f?` &middot; ${f} failed`:''}${y===LAST?' &middot; so far':''}`;
 const e=ERAS.find(e=>y>=e[0]&&y<=e[1]);$('#era').innerHTML=`<div class="k">${e[0]} to ${e[1]>=LAST?'now':e[1]}</div><div class="t">${esc(e[2])}</div><div class="dim sm">${esc(e[3])}</div>`;
 const top=LAUNCH.top[y]||[],mx=Math.max(1,...top.map(t=>t[1]));
 $('#bars').innerHTML=top.map(t=>`<div class="bar"><span class="n">${esc(t[0])}</span><span class="tr"><span class="fill" style="display:block;width:${(100*t[1]/mx).toFixed(1)}%;background:${t[0]==='SpaceX'?'#f2f5ff':'#ff7a2f'}"></span></span><span class="v">${t[1]}</span></div>`).join('');
 drawMap();if(anim)fire();drawArea()}
function play(){if(playing){playing=false;clearTimeout(ptimer);$('#play').innerHTML='&#9654; Play';return}
 playing=true;$('#play').innerHTML='&#10074;&#10074; Pause';if(yr>=LAST)setYear(1957,true);
 (function step(){if(!playing)return;if(yr>=LAST){playing=false;$('#play').innerHTML='&#8635; Replay';return}setYear(yr+1,true);ptimer=setTimeout(step,yr<1992?380:yr<2016?240:700)})()}
$('#play').onclick=play;$('#scrub').oninput=e=>{playing=false;$('#play').innerHTML='&#9654; Play';setYear(+e.target.value,true)};
function drawArea(){if(!LAUNCH)return;const s=$("#area"),Wd=s.clientWidth,Hd=s.clientHeight;if(!Wd)return;const narrow=Wd<520,m={l:narrow?30:44,r:narrow?8:120,t:12,b:26},iw=Wd-m.l-m.r,ih=Hd-m.t-m.b;
 const Y=LAUNCH.years,G=LAUNCH.groups,tot=Y.map((_,i)=>G.reduce((a,g)=>a+LAUNCH.series[g][i],0)),mx=Math.ceil(Math.max(...tot)/100)*100;
 const X=y=>m.l+(y-1957)/(LAST-1957)*iw,Yv=v=>m.t+ih-v/mx*ih;
 let h='';for(const e of ERAS){h+=`<rect x="${X(e[0]-.5)}" y="${m.t}" width="${X(Math.min(e[1],LAST)+.5)-X(e[0]-.5)}" height="${ih}" fill="${ERAS.indexOf(e)%2?'#0c1426':'#08101f'}"/>`;if(!narrow||e[1]-e[0]>10)h+=`<text x="${X(e[0]-.5)+4}" y="${m.t+13}" font-size="11" fill="#93a0b8">${esc(e[4])}</text>`}
 for(let v=0;v<=mx;v+=narrow?200:100){h+=`<line x1="${m.l}" x2="${m.l+iw}" y1="${Yv(v)}" y2="${Yv(v)}" stroke="#1a2338"/><text x="${m.l-6}" y="${Yv(v)+4}" font-size="11" fill="#93a0b8" text-anchor="end">${v}</text>`}
 let base=Y.map(()=>0);const lab=[];
 for(const g of G){const top=Y.map((_,i)=>base[i]+LAUNCH.series[g][i]);
  const d='M'+Y.map((y,i)=>`${X(y).toFixed(1)},${Yv(top[i]).toFixed(1)}`).join('L')+'L'+Y.map((y,i)=>`${X(y).toFixed(1)},${Yv(base[i]).toFixed(1)}`).reverse().join('L')+'Z';
  h+=`<path d="${d}" fill="${GROUPC[g]}" fill-opacity=".85"/>`;const i=Y.length-2;if(LAUNCH.series[g][i]>=12)lab.push([g,(Yv(top[i])+Yv(base[i]))/2]);base=top}
 if(!narrow){let last=-99;for(const l of lab.sort((a,b)=>a[1]-b[1])){const y=Math.max(l[1],last+13);last=y;h+=`<text x="${m.l+iw+6}" y="${y+4}" font-size="12" fill="${GROUPC[l[0]]}">${esc(l[0])}</text>`}}
 for(const y of (narrow?[1960,1990,LAST]:[1960,1970,1980,1990,2000,2010,2020]))h+=`<text x="${X(y)}" y="${Hd-6}" font-size="11" fill="#93a0b8" text-anchor="middle">${y}</text>`;
 h+=`<line x1="${X(yr)}" x2="${X(yr)}" y1="${m.t}" y2="${m.t+ih}" stroke="#ff7a2f" stroke-width="2"/><circle cx="${X(yr)}" cy="${Yv(tot[yr-1957])}" r="4" fill="#ff7a2f"/>`;
 h+=`<text x="${m.l+4}" y="${m.t+ih-6}" font-size="11" fill="#93a0b8">Launches per year</text>`;
 s.innerHTML=h;s.onclick=ev=>{const r=s.getBoundingClientRect(),y=Math.round(1957+(ev.clientX-r.left-m.l)/iw*(LAST-1957));if(y>=1957&&y<=LAST){playing=false;$('#play').innerHTML='&#9654; Play';setYear(y,true)}}}
new ResizeObserver(drawArea).observe($('#areaBox'));

/* ---------- plates ---------- */
function plates(){
 const R=LAUNCH.reuse;$('#waf').innerHTML=[LY-8,LY-6,LY-4,LY-2,LY].map(y=>{const {flights:n,reflown:r}=R[y]||{flights:0,reflown:0};return `<div class="wrow"><b>${y}</b><div class="cells">${Array.from({length:n},(_,i)=>`<i class="${i<r?'r':''}"></i>`).join('')}</div><span class="lab dim">${r} of ${n} reflown</span></div>`}).join('');
 const drawPay=()=>{const s=$('#pay'),Wd=s.clientWidth,Hd=s.clientHeight;if(!Wd)return;const m={l:44,r:10,t:16,b:24},iw=Wd-m.l-m.r,ih=Hd-m.t-m.b,y0=2000,ys=LAUNCH.years.filter(y=>y>=y0),mx=Math.ceil(Math.max(...LAUNCH.payloads)/2500)*2500,bw=iw/ys.length;
  let h='';for(const v of [0,mx/2,mx])h+=`<line x1="${m.l}" x2="${m.l+iw}" y1="${m.t+ih-v/mx*ih}" y2="${m.t+ih-v/mx*ih}" stroke="#1a2338"/><text x="${m.l-6}" y="${m.t+ih-v/mx*ih+4}" font-size="11" fill="#93a0b8" text-anchor="end">${fmt(v)}</text>`;
  ys.forEach((y,k)=>{const i=y-1957,p=LAUNCH.payloads[i],sl=LAUNCH.starlink[i],x=m.l+k*bw+1,w=Math.max(1,bw-2);h+=`<rect x="${x}" y="${m.t+ih-(p-sl)/mx*ih}" width="${w}" height="${(p-sl)/mx*ih}" fill="#5aa9ff"/><rect x="${x}" y="${m.t+ih-p/mx*ih}" width="${w}" height="${sl/mx*ih}" fill="#f2f5ff"/>`;
   if(y===2019||y===LY)h+=`<text x="${x+w/2}" y="${m.t+ih-p/mx*ih-5}" font-size="12" fill="#e9eef8" text-anchor="middle">${fmt(p)}</text>`;if(y%5===0)h+=`<text x="${x+w/2}" y="${Hd-6}" font-size="11" fill="#93a0b8" text-anchor="middle">${y}</text>`});
  s.innerHTML=h};new ResizeObserver(drawPay).observe($('#payBox'));
 const drawIO=()=>{const s=$('#io'),Wd=s.clientWidth,Hd=s.clientHeight;if(!Wd||!LAUNCH.in_orbit)return;const O=LAUNCH.in_orbit,ys=O.years,v=O.payloads_in_orbit,narrow=Wd<520,m={l:narrow?36:50,r:narrow?10:70,t:22,b:24},iw=Wd-m.l-m.r,ih=Hd-m.t-m.b,mx=Math.ceil(Math.max(...v)/5000)*5000;
  const X=y=>m.l+(y-1957)/(LAST-1957)*iw,Y=n=>m.t+ih-n/mx*ih;let h='';
  for(const e of ERAS)h+=`<rect x="${X(e[0]-.5)}" y="${m.t}" width="${X(Math.min(e[1],LAST)+.5)-X(e[0]-.5)}" height="${ih}" fill="${ERAS.indexOf(e)%2?'#0c1426':'#08101f'}"/>`;
  for(let n=0;n<=mx;n+=mx/(narrow?2:4))h+=`<line x1="${m.l}" x2="${m.l+iw}" y1="${Y(n)}" y2="${Y(n)}" stroke="#1a2338"/><text x="${m.l-6}" y="${Y(n)+4}" font-size="11" fill="#93a0b8" text-anchor="end">${fmt(n)}</text>`;
  const pts=ys.map((y,i)=>`${X(y).toFixed(1)},${Y(v[i]).toFixed(1)}`);
  h+=`<path d="M${X(ys[0])},${Y(0)}L${pts.join('L')}L${X(ys.at(-1))},${Y(0)}Z" fill="#7fe3ff" fill-opacity=".18"/><path d="M${pts.join('L')}" fill="none" stroke="#7fe3ff" stroke-width="2.5"/>`;
  const i19=ys.indexOf(2019);for(const [i,lab] of [[i19,'2019'],[ys.length-1,'Now']]){h+=`<circle cx="${X(ys[i])}" cy="${Y(v[i])}" r="4.5" fill="#ff7a2f"/><text x="${X(ys[i])-8}" y="${Y(v[i])-10}" font-size="12" fill="#e9eef8" text-anchor="end">${lab}: ${fmt(v[i])}</text>`}
  for(const y of (narrow?[1960,1990,LAST]:[1960,1970,1980,1990,2000,2010,2020]))h+=`<text x="${X(y)}" y="${Hd-6}" font-size="11" fill="#93a0b8" text-anchor="middle">${y}</text>`;
  s.innerHTML=h};new ResizeObserver(drawIO).observe($('#ioBox'));
 const fl=LAUNCH.first.map(f=>[f.code,f.date,f.country]);
 const drawClub=()=>{const s=$('#clubSvg'),Wd=s.clientWidth;if(!Wd)return;
  if(Wd<620){const rowH=26,H2=fl.length*rowH+12;s.parentElement.style.height=H2+'px';let h=`<line x1="16" x2="16" y1="10" y2="${H2-10}" stroke="#2a3550" stroke-width="2"/>`;
   fl.forEach((f,k)=>{const y=12+k*rowH+8;h+=`<circle cx="16" cy="${y}" r="5" fill="#ff7a2f"/><text x="34" y="${y+4}" font-size="13" fill="#e9eef8"><tspan fill="#93a0b8">${f[1].slice(0,4)}</tspan>  ${esc(f[2])}</text>`});s.innerHTML=h;return}
  s.parentElement.style.height='';const Hd=s.clientHeight;const m={l:10,r:10},X=y=>m.l+(y-1957)/(LAST-1957)*(Wd-m.l-m.r),mid=Hd/2;
  let h=`<line x1="${m.l}" x2="${Wd-m.r}" y1="${mid}" y2="${mid}" stroke="#2a3550" stroke-width="2"/>`;
  fl.forEach((f,k)=>{const y=+f[1].slice(0,4)+(+f[1].slice(5,7)-1)/12,x=X(y),up=k%2===0,lvl=Math.floor(k/2)%3,ly=up?mid-30-lvl*34:mid+38+lvl*34;
   h+=`<line x1="${x}" x2="${x}" y1="${mid}" y2="${ly+(up?6:-14)}" stroke="#2a3550"/><circle cx="${x}" cy="${mid}" r="5" fill="#ff7a2f"/><text x="${x}" y="${ly}" font-size="12" fill="#e9eef8" text-anchor="${x>Wd*0.8?'end':x<Wd*0.15?'start':'middle'}">${esc(f[2])} <tspan fill="#93a0b8">${f[1].slice(0,4)}</tspan></text>`});
  s.innerHTML=h};new ResizeObserver(drawClub).observe($('#clubBox'));
}

/* ---------- reveal on scroll ---------- */
const io=new IntersectionObserver(es=>{for(const e of es)if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target)}},{threshold:.15});
document.querySelectorAll('.reveal').forEach(el=>io.observe(el));
let autoPlayed=false;const io2=new IntersectionObserver(es=>{if(es[0].isIntersecting&&!autoPlayed&&!RM){autoPlayed=true;play()}},{threshold:.45});

/* ---------- launches on the globe ---------- */
const MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const dlabel=d=>`${MON[+d.slice(5,7)-1]} ${+d.slice(8,10)}`;
const near=(a,b)=>((b-a)%360+540)%360-180;
function drawLaunches(R){const now=performance.now();
 if(UP){proj(UP.lat,UP.lon,1,R,C);if(C[2]>0){const p=(now/900)%1;cx.strokeStyle=`rgba(127,227,255,${1-p})`;cx.lineWidth=1.5;cx.beginPath();cx.arc(C[0],C[1],4+14*p,0,7);cx.stroke();cx.fillStyle='#7fe3ff';cx.beginPath();cx.arc(C[0],C[1],3,0,7);cx.fill()}}
 arcs=arcs.filter(a=>now-a.t<2600);
 for(const a of arcs){const k=(now-a.t)/1600;if(k<0)continue;const head=Math.min(1,k),tail=Math.max(0,Math.min(1,k-0.45)),fade=k>1?Math.max(0,1-(k-1)/0.6):1;
  let prev=null;for(let j=0;j<=14;j++){const u=tail+(head-tail)*j/14,r=1+0.3*Math.sin(u*Math.PI/2),lo=a.lon+30*u*u,la=a.lat+(a.lat>0?-5:5)*u*u;proj(la,lo,r,R,C);
   if(!C[3]){prev=null;continue}if(prev){cx.strokeStyle=`rgba(255,${150+80*j/14},${80+100*j/14},${fade*j/14})`;cx.lineWidth=1.5+3*j/14;cx.shadowColor='rgba(255,140,60,.9)';cx.shadowBlur=10;cx.beginPath();cx.moveTo(prev[0],prev[1]);cx.lineTo(C[0],C[1]);cx.stroke()}prev=[C[0],C[1]]}
  cx.shadowBlur=0;if(prev&&k<1.2){cx.fillStyle=`rgba(255,240,220,${fade})`;cx.beginPath();cx.arc(prev[0],prev[1],4,0,7);cx.fill()}
  if(k<0.15){proj(a.lat,a.lon,1,R,C);if(C[2]>0){cx.fillStyle=`rgba(255,122,47,${1-k/0.15})`;cx.beginPath();cx.arc(C[0],C[1],10*k/0.15+3,0,7);cx.fill()}}}}
function replay(){const rec=LAUNCH.recent||[];if(!rec.length)return;let i=0;const cap=$('#launchCap');cap.hidden=false;
 (function next(){if(i>=rec.length){cap.innerHTML=`<b>${rec.length}</b> orbital launches in the 30 days to ${dlabel(LAUNCH.through)} <button class="linkbtn" id="again">Replay</button>`;$('#again').onclick=()=>{replay()};return}
  const a=rec[i++],fly=RM?0:i<4?1100:550,n=i;
  if(!city&&!drag&&fly){cityAnim={t:performance.now(),d:fly,l0:lon0,l1:lon0+near(lon0,a.lon+12),p0:lat0,p1:Math.max(-45,Math.min(45,a.lat))}}
  setTimeout(()=>{arcs.push({lat:a.lat,lon:a.lon,t:performance.now()});
  cap.innerHTML=`<span class="dim">Last 30 days, launch ${i} of ${rec.length}</span><br><b>${esc(dlabel(a.date))}</b> &middot; ${esc(a.rocket)} &middot; ${esc(a.provider)}${a.ok?'':' &middot; <span style="color:#ff5a4e">failed</span>'}`.replace('launch '+i+' of','launch '+n+' of');
  setTimeout(next,RM?60:i<4?1300:700)},fly)})()}
function nextLaunch(up){const list=(up||[]).filter(x=>Date.now()-Date.parse(x.fetched_at)<=12*3600000);
 // only launches still in the future: a passed time may have flown or scrubbed, and we can't tell which from here
 const pick=()=>list.find(x=>Date.parse(x.net)>Date.now());let u=pick();if(!u)return null;
 const card=$('#nextL');card.hidden=false;
 const tick=()=>{if(Date.parse(u.net)<=Date.now()){u=pick();UP=u||null;if(!u){card.hidden=true;return}}
  const d=Date.parse(u.net)-Date.now(),hh=Math.floor(d/3600000),mm=Math.floor(d%3600000/60000),ss=Math.floor(d%60000/1000),p=n=>String(n).padStart(2,'0');
  card.innerHTML=`<div class="sm dim">Next launch${u.status&&u.status!=='Go'?` (${esc(u.status)})`:''}</div><div class="num cd">T&minus;${hh>=48?Math.floor(hh/24)+'d '+p(hh%24):p(hh)}:${p(mm)}:${p(ss)}</div><div class="sm">${esc(u.rocket)} &middot; ${esc(u.provider)}</div><div class="sm dim">${esc(u.location)}</div>`};
 tick();setInterval(tick,1000);return u}

/* ---------- freshness ---------- */
function freshness(meta){const age=(Date.now()-Date.parse(meta.built_at))/3600000,el=$('#fresh');
 const ago=age<1.5?'within the last hour':age<36?`${Math.round(age)} hours ago`:`${Math.round(age/24)} days ago`;
 if(age>24*7){el.innerHTML=`<span class="tag vis">Data delayed</span> Orbits last updated ${ago}, so positions on the globe are approximate.`;document.querySelector('#hero h1').firstChild.textContent='working satellites were circling Earth at the last update. '}
 else if(age>24){el.innerHTML=`<span class="tag vis">Data delayed</span> Orbits updated ${ago}. Positions calculated live in your browser.`}
 else el.textContent=`Orbits updated ${ago}. Positions calculated live in your browser.`}

/* ---------- load ---------- */
Promise.all(['earth.json','launches.json','elements.json','meta.json','upcoming.json'].map(f=>fetch('data/'+f).then(r=>{if(!r.ok)throw new Error(f+' '+r.status);return r.json()}))).then(([e,l,s,meta,up])=>{
 EARTH=e;LAUNCH=l;ACTIVE=+$('#activeN').textContent.replace(/,/g,'');UP=nextLaunch(up);LAST=l.years[l.years.length-1];LY=l.through.slice(5)==='12-31'?LAST:LAST-1;SATS=s.map(prep).sort((a,b)=>a.yr-b.yr);drawMix();freshness(meta);
 $('#scrub').max=LAST;
 size();ssize();revealN=0;requestAnimationFrame(t=>{lastReal=t;tick(t)});requestAnimationFrame(streakLoop);
 setYear(1957,false);plates();io2.observe($('.mapBox'));
 intro(()=>{setTimeout(replay,500)});if(RM)replay();
}).catch(err=>{document.querySelector('#over').textContent='Data failed to load: '+err.message});


// "What's up there": every dot on the globe by type; tap a row to show only that type
const MIXD=['SpaceX\'s internet-from-space network. Most fly about 340 to 480 km up, low enough that old ones are steadily replaced.',
 'Eutelsat OneWeb, an internet network run by Europe\'s Eutelsat. It flies higher than Starlink, about 1,200 km up, mostly serving businesses, ships and planes.',
 'Everything else close to Earth: Earth-imaging and weather satellites, science missions, the space stations, military satellites, and smaller fleets such as Planet\'s imaging satellites, Spire, Iridium and Globalstar.',
 'Navigation satellites (America\'s GPS, Europe\'s Galileo, Russia\'s GLONASS, China\'s BeiDou) about 20,000 km up, plus internet satellites such as SES\'s O3b about 8,000 km up.',
 'About 35,786 km up, where a satellite circles once a day and seems to hang still over one spot: TV, weather and communications. Includes a few in long, looping orbits.',
 'Amazon\'s internet network, called Project Kuiper until Amazon renamed it in November 2025. It is planned to fly about 590 to 630 km up and is still early in its build-out.',
 'Qianfan ("Thousand Sails"), a Chinese internet network run by Shanghai\'s Spacesail Technologies.',
 'Guowang ("national network"), China\'s state-run internet network, operated by China SatNet.'];
const MIXL=['Starlink','OneWeb','Other low orbit','GPS and mid orbits','Geostationary and high','Amazon Leo (Kuiper)','Qianfan (China)','Guowang (China)'];
function drawMix(){const n=[0,0,0,0,0,0,0,0];for(const s of SATS)n[s.kind]++;const mx=Math.max(...n);
 let h=`<div class="mh"><span>What's up there</span><span><b class="num" style="color:var(--ink)">${fmt(SATS.length)}</b> on the globe</span></div>`;
 for(const k of [0,1,2,3,4,5,6,7].filter(k=>n[k]>0).sort((a,b)=>n[b]-n[a]))h+=`<button data-k="${k}" aria-pressed="${only===k}" class="${only>=0&&only!==k?'off':''}"><i style="background:${GC[k]}"></i><span>${MIXL[k]}</span><span class="tr"><span style="width:${(100*n[k]/mx).toFixed(1)}%;background:${GC[k]}"></span></span><span class="n">${fmt(n[k])}</span></button>`;
 h+=only>=0?`<div class="what">${MIXD[only]}</div><div class="tip">Showing only ${MIXL[only]}. Tap it again to show all.</div>`:`<div class="tip">Tap a type to show only it and see what it does. The globe draws the ${fmt(SATS.length)} working satellites in CelesTrak\'s active-orbits list.</div>`;
 const el=$('#mix');el.innerHTML=h;el.querySelectorAll('button').forEach(b=>b.onclick=()=>{const k=+b.dataset.k;only=only===k?-1:k;drawMix()})}

// name a dot: hover with a mouse, tap on touch
const KIND=['Starlink','OneWeb','Other low orbit','Mid orbit (GPS and similar)','Geostationary or high orbit','Amazon Leo (Kuiper)','Qianfan (China)','Guowang (China)'];
function pick(e,rad){const b=cv.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top;let best=null,bd=rad*rad;
 for(const s of SATS){if(s.fr!==FR-1||(only>=0&&s.kind!==only))continue;const d=(s.px-x)**2+(s.py-y)**2;if(d<bd){bd=d;best=s}}
 SEL=best;if(!best)$('#satTip').hidden=true;else{const t=$('#satTip');t.hidden=false;
  t.innerHTML=`<b>${esc(best.name)}</b><div class="dim">${KIND[best.kind]} &middot; launched ${best.yr||'?'}</div><div class="dim">${fmt(Math.round(best.alt))} km up &middot; catalog #${best.id}</div>`;placeTip()}}
function placeTip(){const t=$('#satTip');if(!SEL||t.hidden)return;const w=t.offsetWidth,h=t.offsetHeight;
 t.style.left=Math.max(6,Math.min(W-w-6,SEL.px+12))+'px';t.style.top=Math.max(6,Math.min(H-h-6,SEL.py-h-10))+'px'}
cv.addEventListener('pointermove',e=>{if(e.pointerType==='mouse'&&!drag&&!e.buttons)pick(e,9)});
cv.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse'){SEL=null;$('#satTip').hidden=true}});
}
