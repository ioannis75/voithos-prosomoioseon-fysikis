/* Το κανόνι του Νεύτωνα. Μοντέλο: σημειακό βλήμα, σφαιρική Γη, χωρίς αέρα και περιστροφή.
   Ολοκλήρωση velocity Verlet, βήμα 2 s. Το ίδιο μοντέλο χρησιμοποιούν η εικόνα και ο έλεγχος. */
(function(root){
const GM=3.986e14,R=6.371e6,H=5e5,R0=R+H,DT=2;
const vCirc=()=>Math.sqrt(GM/R0),vEsc=()=>Math.sqrt(2*GM/R0),vMin=()=>Math.sqrt(2*GM*R/(R0*(R0+R)));
function acc(x,y){const r3=Math.pow(x*x+y*y,1.5);return[-GM*x/r3,-GM*y/r3]}
function start(v){const s={x:0,y:R0,vx:v,vy:0,t:0};[s.ax,s.ay]=acc(s.x,s.y);return s}
function step(s,dt=DT){s.x+=s.vx*dt+.5*s.ax*dt*dt;s.y+=s.vy*dt+.5*s.ay*dt*dt;const[a,b]=acc(s.x,s.y);s.vx+=.5*(s.ax+a)*dt;s.vy+=.5*(s.ay+b)*dt;s.ax=a;s.ay=b;s.t+=dt;return s}
const energy=s=>.5*(s.vx**2+s.vy**2)-GM/Math.hypot(s.x,s.y);
function outcome(v){return v<vMin()?'fall':v<vEsc()?'orbit':'escape'}
const MODEL={GM,R,H,R0,start,step,energy,outcome,vCirc,vEsc,vMin};
if(typeof module!=='undefined'){module.exports=MODEL;return}
const LABEL={fall:'πέφτει στη Γη',orbit:'μπαίνει σε τροχιά',escape:'φεύγει για πάντα'};
function mount(box){
 box.innerHTML='<canvas role="img" aria-label="Η Γη με ένα κανόνι σε πολύ ψηλό βουνό. Κάθε βολή αφήνει την τροχιά της."></canvas><div class="kc"><div class="kv"><label>Ταχύτητα βολής <output></output></label><input type="range" min="1" max="12" step="0.1" value="5"></div><div class="kp" role="group" aria-label="Η πρόβλεψή σας"></div><button type="button" class="btn">Ρίξε</button><p class="kr" aria-live="polite">Διαλέξτε ταχύτητα, προβλέψτε τι θα γίνει και ρίξτε.</p></div>';
 const cv=box.querySelector('canvas'),c=cv.getContext('2d'),inp=box.querySelector('input'),out=box.querySelector('output'),kr=box.querySelector('.kr'),kp=box.querySelector('.kp'),go=box.querySelector('.btn');
 const id='kv'+Math.random().toString(36).slice(2,7);inp.id=id;box.querySelector('label').htmlFor=id;
 let first=true,guess=null,shots=[],cur=null,view=1.6*R,mx=0,my=0,W=0,Hh=0,raf=0;
 kp.innerHTML=Object.entries(LABEL).map(([k,l])=>`<button type="button" data-k="${k}" aria-pressed="false">Θα ${({fall:'πέσει',orbit:'μπει σε τροχιά',escape:'φύγει'})[k]}</button>`).join('');
 kp.onclick=e=>{const b=e.target.closest('button');if(!b)return;guess=b.dataset.k;kp.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed',x===b))};
 const fmt=x=>x.toFixed(1).replace('.',',');
 const show=()=>out.textContent=fmt(+inp.value)+' km/s';inp.oninput=show;show();
 function fire(v){cur={v,s:start(v),pts:[[0,R0]],kind:outcome(v),turn:0,la:Math.PI/2,done:false};shots.push(cur);if(shots.length>5)shots.shift();if(!raf)raf=requestAnimationFrame(loop)}
 go.onclick=()=>{const v=+inp.value*1e3;kr.textContent='…';fire(v)};
 function end(o){o.done=true;const ok=guess?(guess===o.kind?' Το προβλέψατε.':' Είχατε προβλέψει κάτι άλλο: γιατί;'):'';kr.textContent=`Με ${fmt(o.v/1e3)} km/s το βλήμα ${LABEL[o.kind]}.${ok}`;guess=null;kp.querySelectorAll('button').forEach(x=>x.setAttribute('aria-pressed','false'))}
 function adv(o,n){for(let i=0;i<n&&!o.done;i++){step(o.s);const r=Math.hypot(o.s.x,o.s.y);if(i%6===0)o.pts.push([o.s.x,o.s.y]);const a=Math.atan2(o.s.y,o.s.x);let d=a-o.la;if(d>Math.PI)d-=2*Math.PI;if(d<-Math.PI)d+=2*Math.PI;o.turn+=d;o.la=a;
  if(r<=R){o.pts.push([o.s.x,o.s.y]);o.hit=true;end(o)}else if(Math.abs(o.turn)>=2*Math.PI){o.pts.push([0,R0]);end(o)}else if(r>7*R){o.pts.push([o.s.x,o.s.y]);end(o)}}}
 function draw(){
  const k=Math.min(W,Hh)/2/view,cx=W/2-mx*Math.min(W,Hh)/2/view,cy=Hh/2+my*Math.min(W,Hh)/2/view,X=x=>cx+x*k,Y=y=>cy-y*k;c.clearRect(0,0,W,Hh);
  const g=c.createRadialGradient(X(-.35*R),Y(.4*R),R*k*.1,X(0),Y(0),R*k);g.addColorStop(0,'#5b86d6');g.addColorStop(1,'#1a3c80');
  c.fillStyle='rgba(36,80,166,.13)';c.beginPath();c.arc(X(0),Y(0),R*k*1.035,0,7);c.fill();
  c.fillStyle='#8a97a8';c.beginPath();c.moveTo(X(-.11*R),Y(.99*R));c.lineTo(X(-.02*R),Y(R0));c.lineTo(X(.02*R),Y(R0));c.lineTo(X(.11*R),Y(.99*R));c.fill();
  c.fillStyle=g;c.beginPath();c.arc(X(0),Y(0),R*k,0,7);c.fill();
  c.save();c.translate(X(0),Y(R0));c.fillStyle='#1b2a41';const q=Math.max(5,R*k*.05);c.fillRect(-q*.6,-q*.75,q*2.3,q*.75);c.beginPath();c.arc(-q*.1,0,q*.5,0,7);c.fill();c.restore();
  shots.forEach((o,i)=>{const last=o===cur;c.strokeStyle=last?'#c62839':'rgba(198,40,57,.38)';c.lineWidth=last?3:2;c.lineJoin='round';c.beginPath();o.pts.forEach((p,j)=>j?c.lineTo(X(p[0]),Y(p[1])):c.moveTo(X(p[0]),Y(p[1])));c.stroke();if(!o.done||last){const p=o.pts[o.pts.length-1];c.fillStyle='#c62839';c.beginPath();c.arc(X(p[0]),Y(p[1]),o.hit?5:6,0,7);c.fill()}});
 }
 function loop(){raf=0;if(cur&&!cur.done){const r=Math.hypot(cur.s.x,cur.s.y);adv(cur,Math.max(8,Math.round(14*r/R)))}
  let x0=-R0,x1=R0,y0=-R0,y1=R0;shots.forEach(o=>o.pts.forEach(p=>{x0=Math.max(-5*R,Math.min(x0,p[0]));x1=Math.min(5*R,Math.max(x1,p[0]));y0=Math.max(-5*R,Math.min(y0,p[1]));y1=Math.min(5*R,Math.max(y1,p[1]))}));const q=Math.min(W,Hh)||1,goal=1.09*Math.max((x1-x0)/2*q/(W||1),(y1-y0)/2*q/(Hh||1)),d=goal-view,e=first?1:.08;view+=d*e;mx+=((x0+x1)/2-mx)*e;my+=((y0+y1)/2-my)*e;first=false;draw();if((cur&&!cur.done)||Math.abs(d)>.004*R)raf=requestAnimationFrame(loop)}
 function size(){const r=cv.getBoundingClientRect(),d=Math.min(devicePixelRatio||1,2);if(!r.width)return;W=r.width;Hh=r.height;cv.width=W*d;cv.height=Hh*d;c.setTransform(d,0,0,d,0,0);draw()}
 new ResizeObserver(size).observe(cv);
 // Τρεις βολές έτοιμες στην αρχή, για να φαίνεται αμέσως το φαινόμενο.
 [4500,6600,7617,8900].forEach(v=>{fire(v);cur.quiet=true;const k=kr.textContent;while(!cur.done)adv(cur,500);kr.textContent=k});
 size();if(!raf)raf=requestAnimationFrame(loop);
}
root.Kanoni={mount,MODEL};
})(typeof window!=='undefined'?window:globalThis);
