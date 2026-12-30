import * as T from './three.module.min.js';
const $=id=>document.getElementById(id);
const embedded = window.parent !== window && new URLSearchParams(location.search).get('embed') === 'video';
const replaySource = embedded ? window.parent : window.opener;
if (embedded) {
  document.documentElement.classList.add('motion-embedded');
  const main = document.querySelector('.motion-container');
  new ResizeObserver(() => {
    replaySource.postMessage({
      type: 'video-replay-height',
      height: Math.ceil(main.getBoundingClientRect().height)
    }, location.origin);
  }).observe(main);
}
const V=(...x)=>new T.Vector3(...x);
const Y=V(0,1,0), X=V(1,0,0), mid=(a,b)=>a.clone().lerp(b,.5);
const shift=(a,b,d)=>a.clone().addScaledVector(b,d);
const dir=(a,b)=>b.clone().sub(a).normalize();
const blue=0x459fff, mint=0x46e6b6, red=0xff544b, amber=0xffb74b;
const scoreText=v=>Number.isFinite(v)?v.toFixed(2):'—';
const verdict=c=>c.grade||({correct:'合格',incorrect:'不合格'}[c.status]||'未知');
const gradeColor=g=>g==='不合格'?red:g==='有疑慮'?amber:blue;
const gradeClass=g=>({'理想':'ref','可以':'me','不合格':'bad','有疑慮':'warn'}[g]||'sub');
const sphere=new T.SphereGeometry(1,24,18);
const taper=new T.CylinderGeometry(.78,1,1,24);
const drum=new T.CylinderGeometry(1,1,1,24);
// Compare in each skeleton's own transverse plane, independent of camera yaw.
// These are display measurements of the rendered joints, never grading inputs.
function poseAngles(j){
  const up=dir(mid(j[6],j[7]),mid(j[0],j[1]));
  const front=dir(j[1],j[0]).cross(up).normalize();
  const lateral=up.clone().cross(front);
  const angles=[];
  for(const k of [0,1]){
    const arm=dir(j[k],j[k+2]),fore=dir(j[k+2],j[k+4]);
    const x=(k?-1:1)*arm.dot(lateral),y=arm.dot(front);
    angles.push(Math.hypot(x,y)>=.25&&x>=0?T.MathUtils.radToDeg(Math.atan2(x,y)):null);
    angles.push(arm.lengthSq()&&fore.lengthSq()?T.MathUtils.radToDeg(arm.negate().angleTo(fore)):null);
  }
  return {up,angles};
}
function compareJoints(actual,guide){
  const a=poseAngles(actual),g=poseAngles(guide);
  const deg=v=>Number.isFinite(v)?v.toFixed(1)+'°':'—';
  $('tilt-now').textContent='本幀軀幹偏移 '+deg(T.MathUtils.radToDeg(a.up.angleTo(g.up)));
  const ctx=$('joint-angles').getContext('2d');
  ctx.setTransform(2,0,0,2,0,0);
  ctx.clearRect(0,0,600,90);
  ctx.textAlign='center';
  ctx.font='14px sans-serif';
  for(const [i,label] of ['左水平外展','左肘內角','右水平外展','右肘內角'].entries()){
    const x=75+150*i,y=52;
    ctx.fillStyle='#24384a';ctx.fillText(label,x,14);
    function ray(angle,radius,color,width){
      if(!Number.isFinite(angle))return;
      const rad=angle*Math.PI/180;
      ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+radius*Math.cos(rad),y-radius*Math.sin(rad));
      ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();
    }
    ray(0,34,'#91a6b8',1);
    ray(g.angles[i],32,'#08765e',5);
    ray(a.angles[i],27,'#265e95',2.5);
    ctx.fillStyle='#265e95';ctx.fillText(deg(a.angles[i]),x-31,76);
    ctx.fillStyle='#08765e';ctx.fillText(deg(g.angles[i]),x+31,76);
  }
}
function actor(scene,guide){
  const group=new T.Group();scene.add(group);
  const meshes=[];
  let idx=0;
  function piece(geo,p,scale,color,orientation){
    let m=meshes[idx++];
    if(!m){
      m=new T.Mesh(geo,new T.MeshStandardMaterial({roughness:.47,metalness:.19}));
      group.add(m);meshes.push(m);
    }
    m.visible=true;m.geometry=geo;m.position.copy(p);m.scale.copy(scale);
    m.quaternion.copy(orientation||new T.Quaternion());
    m.userData.alert=!guide&&(color===red||color===amber);
    m.material.color.setHex(color);
    m.material.emissive.setHex(color).multiplyScalar(.16);
  }
  function ball(p,r,c){piece(sphere,p,V(r,r,r),c)}
  function bone(a,b,r,c,geo=taper){
    piece(geo,mid(a,b),V(r,a.distanceTo(b),r),c,new T.Quaternion().setFromUnitVectors(Y,dir(a,b)));
  }
  function oval(a,b,r,c){
    piece(sphere,mid(a,b),V(r,.56*a.distanceTo(b),r),c,new T.Quaternion().setFromUnitVectors(Y,dir(a,b)));
  }
  return {group,opacity(alpha){
    for(const m of meshes){
      if(m.material.transparent!==(alpha<1)){
        m.material.transparent=alpha<1;
        m.material.needsUpdate=true;
      }
      m.material.opacity=alpha;
      m.material.depthWrite=true;
      m.material.depthTest=true;
      m.renderOrder=alpha<1?2:0;
    }
  },draw(j,r,upperOnly=false){
    idx=0;
    const base=guide?mint:blue, joint=guide?0x175950:0x203b5d;
    const accent=guide?0xa6ffe6:0xacdeff, dark=0x172b41;
    const hips=mid(j[6],j[7]), sh=mid(j[0],j[1]);
    const axis=dir(hips,sh), width=dir(j[1],j[0]);
    const face=width.clone().cross(axis).normalize();
    const basis=new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(axis.clone().cross(face).normalize(),axis,face));
    const trunk=guide?base:gradeColor(r.torsoGrade);
    const torsoAlert=trunk===red||trunk===amber;
    const body=(p,w,h,d,c)=>piece(sphere,p,V(w,h,d),c,basis);
    const point=k=>hips.clone().lerp(sh,k);
    body(point(.09),.149,.115,.11,joint);
    body(point(.38),.119,.165,.088,trunk);
    body(point(.75),.177,.175,.108,torsoAlert?trunk:base);
    body(point(.57),.143,.045,.104,joint);
    body(point(.62),.151,.022,.105,trunk);
    // Vertebral stripe and lateral rails highlight the torso in oblique views.
    for(const sign of [-1,1]){
      const rail=[.16,.41,.59,.80,.96].map((k,i)=>shift(point(k),width,sign*[.104,.11,.137,.162,.17][i]));
      for(let i=1;i<rail.length;i++)bone(rail[i-1],rail[i],.014,trunk,drum);
    }
    bone(shift(point(.26),face,-.084),shift(point(.9),face,-.103),.019,trunk,drum);
    const neck=shift(sh,axis,.094);
    bone(sh,neck,.053,joint);
    const head=shift(neck,axis,.068);
    body(head,.09,.112,.092,accent);
    body(shift(head,face,.048),.088,.052,.065,dark);
    body(shift(head,face,.106),.049,.007,.011,base);
    for(let k=0;k<2;k++){
      const sign=k?-1:1, side=k?r.right:r.left;
      const s=j[k],e=j[k+2],w=j[k+4];
      const shoulder=guide?base:gradeColor(side.lift_grade);
      const elbow=guide?base:gradeColor(side.grade);
      bone(point(.93),s,.065,base);
      ball(s,.079,shoulder);
      oval(shift(s,dir(s,e),.018),e,.059,shoulder);
      bone(s,e,.044,shoulder);
      // A small marker behind the elbow disappeared from the front.
      // The wrist has no independent grade; keep the forearm and hand neutral.
      ball(e,.058,elbow===red||elbow===amber?elbow:joint);
      bone(shift(e,dir(e,w),.025),w,.041,accent);
      oval(e,mid(e,w),.044,base);
      bone(w,shift(w,dir(w,e),.038),.04,joint,drum);
      const hand=shift(w,dir(e,w),.045);
      ball(hand,.046,base);
      // A horizontal grip perpendicular to the swing plane.
      const grip=dir(s,e).cross(dir(e,w));
      if(grip.lengthSq()<1e-8)grip.copy(axis);
      else grip.normalize();
      bone(shift(hand,grip,-.09),shift(hand,grip,.09),.016,accent,drum);
      for(const q of [-1,1]){
        bone(shift(hand,grip,q*.053),shift(hand,grip,q*.099),.065,dark,drum);
        bone(shift(hand,grip,q*.086),shift(hand,grip,q*.094),.066,base,drum);
        bone(shift(hand,grip,q*.099),shift(hand,grip,q*.102),.026,accent,drum);
      }
      if(upperOnly)continue;
      const hip=j[k+6],knee=V(sign*.15,-.34,.15), ankle=V(sign*.168,-.725,.025);
      ball(hip,.083,joint);bone(hip,knee,.088,joint);
      oval(hip,knee,.082,base);ball(knee,.064,joint);
      bone(knee,ankle,.056,base);oval(knee,mid(knee,ankle),.058,base);
      bone(ankle,shift(ankle,Y,.093),.049,joint,drum);
      piece(sphere,shift(ankle,V(0,-.031,.059),1),V(.064,.052,.13),accent);
      piece(sphere,shift(ankle,V(0,-.061,.061),1),V(.068,.025,.136),joint);
    }
    for(let i=idx;i<meshes.length;i++)meshes[i].visible=false;
  }};
}
// Only accept the file and motion from the same-origin page that ran the analysis.
function receivePreview(){
  return new Promise((resolve,reject)=>{
    const expired=()=>reject(Error('預覽已結束，請回到影片分析頁重新開啟。'));
    if(!replaySource)return expired();
    const timer=setTimeout(()=>{window.removeEventListener('message',receive);expired()},10000);
    function receive(e){
      if(e.source!==replaySource || e.origin!==location.origin ||
         !(e.data?.file instanceof File) || !e.data?.motion?.clips?.length)return;
      clearTimeout(timer);
      window.removeEventListener('message',receive);
      resolve(e.data);
    }
    window.addEventListener('message',receive);
    replaySource.postMessage('source-preview',location.origin);
  });
}
async function start(){
  const sid=new URLSearchParams(location.search).get('id');
  const demo=location.pathname==='/compare'?await fetch('/example.json').then(r=>r.json()):null;
  const preview=!demo && sid==='preview' ? await receivePreview() : null;
  if(!demo && !preview && !/^\d+$/.test(sid||''))throw Error('請從訓練成果開啟回放。');
  if(!demo && !preview){ $('back').href='/summary?id='+sid;$('back').hidden=false; }
  let data=preview?.motion||demo?.wrong||await fetch('/api/history/'+sid+'/motion').then(r=>{
    if(!r.ok)throw Error('請重新登入並從自己的訓練紀錄開啟。');return r.json();
  });
  if(!data.clips.length)throw Error('這筆紀錄沒有可用的連續骨架。請使用新版重新分析並保持肩、髖、雙腕入鏡。');
  $('source').textContent=demo?'健人訓練　/　原片同步回放':preview?'本次預覽 · 未儲存':'個人訓練紀錄';
  $('count').textContent='可回放 '+data.clips.length+' / '+data.total+' 下';
  const canvas=$('view'),stage=$('stage');
  const gl=new T.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:true});
  gl.setPixelRatio(Math.min(devicePixelRatio,2));gl.autoClear=false;
  const scene=new T.Scene(),cam=new T.OrthographicCamera(-1,1,1,-1,.01,15);
  const depth=new T.MeshBasicMaterial({colorWrite:false});
  const a=actor(scene,false),b=actor(scene,true);
  scene.add(new T.HemisphereLight(0xeaf5ff,0x7e9acc,1.65));
  for(const [x,y,z,c,power] of [[2,4,2,0xfffaff,2],[-2,1,-2,0x99dfff,2.8]]){
    const l=new T.DirectionalLight(c,power);l.position.set(x,y,z);scene.add(l);
  }
  const grid=new T.GridHelper(4,32,0x9eb6c6,0xc0d3df);
  grid.position.y=-.812;grid.material.transparent=true;grid.material.opacity=.34;scene.add(grid);
  for(const rad of [.44,.46]){
    const ring=new T.Mesh(new T.RingGeometry(rad,rad+.004,96),new T.MeshBasicMaterial({color:0x8ca9bd,transparent:true,opacity:.5,side:T.DoubleSide}));
    ring.rotation.x=-Math.PI/2;ring.position.y=-.81;scene.add(ring);
  }
  const shadow=new T.Mesh(new T.CircleGeometry(.39,64),new T.MeshBasicMaterial({color:0x304f6d,transparent:true,opacity:.14}));
  shadow.rotation.x=-Math.PI/2;shadow.position.y=-.809;scene.add(shadow);
  let overlay=false,r,pos=0,playing=false,yaw=.35,pitch=.54,zoom=1,drag=null,last=0;
  const film=$('film');
  let linked=false,localURL=null,which='wrong',loaded=false;
  const end=()=>r.frames.at(-1)[0];
  const clock=t=>Math.floor(t/60)+':'+(t%60).toFixed(2).padStart(5,'0');
  function message(text){$('message').hidden=!text;$('message').textContent=text}
  function syncFrame(){
    // Rounded millisecond timestamps can otherwise land on the preceding frame.
    if(linked && loaded && r && !playing)film.currentTime=r.origin+pos+.002;
  }
  function showMovie(on){
    linked=on;$('movie').hidden=!on;$('pair').classList.toggle('linked',on);
    $('sync').classList.toggle('active',on);$('split').classList.toggle('active',!on&&!overlay);
    if(on){yaw=0;pitch=.27;zoom=1}
    syncFrame();resize();
  }
  // Weak-perspective fit per repetition. Do not snap the guide to actual elbows.
  const markers=Array.from({length:4},()=>{
    const m=new T.Mesh(sphere,new T.MeshBasicMaterial({color:0x38b5ff,depthTest:false}));
    m.renderOrder=10;scene.add(m);m.visible=false;return m;
  });
  const median=values=>values.sort((a,b)=>a-b)[Math.floor(values.length/2)];
  let fit,ghost=false;
  const anchored=()=>r.frames.every(f=>f[3]?.length===8);
  function calibrate(){
    const ratio=film.videoWidth/film.videoHeight;
    const samples=r.frames.map(([,p,,uv])=>{
      const dx=i=>(uv[i][0]-uv[i+1][0])*ratio,dy=i=>uv[i+1][1]-uv[i][1];
      const length=i=>Math.hypot(p[i][0]-p[i+1][0],p[i][1]-p[i+1][1]);
      const i=length(4)>.55?4:0;
      return [Math.hypot(dx(i),dy(i))/Math.max(.05,length(i)),
        ratio*(uv[0][0]+uv[1][0]-uv[6][0]-uv[7][0])/2,
        (uv[6][1]+uv[7][1]-uv[0][1]-uv[1][1])/2,
        (p[0][0]+p[1][0])/2,(p[0][1]+p[1][1])/2];
    });
    const scale=median(samples.map(v=>v[0]));
    return {ratio,scale,x:median(samples.map(v=>v[1]-scale*v[3])),y:median(samples.map(v=>v[2]-scale*v[4]))};
  }
  function background(on){
    grid.visible=shadow.visible=on;
    for(const m of scene.children)if(m.geometry?.type==='RingGeometry')m.visible=on;
    for(const m of markers)m.visible=!on;
  }
  function project(W,H,j,uv){
    if(!fit)fit=calibrate();
    const {ratio,scale,x,y}=fit;
    const h=Math.min(H,W/ratio),w=h*ratio;
    const hip=mid(uv[6],uv[7]);
    const cx=(.5-hip.x)*ratio/scale,cy=(hip.y-.5)/scale;
    // Compensate for perspective bias at shoulder depth across the whole clip.
    for(let i=0;i<6;i++){j[i].x+=x/scale;j[i].y+=y/scale}
    b.draw(j,r,true);b.opacity(1);a.group.visible=false;b.group.visible=true;
    background(false);
    markers.forEach((m,i)=>{
      const p=uv[i+2];
      m.position.set((p.x-hip.x)*ratio/scale,(hip.y-p.y)/scale,1);
      m.scale.setScalar(Math.max(3,h*.009)/(h*scale));
    });
    cam.left=-W/(2*h*scale);cam.right=-cam.left;cam.top=H/(2*h*scale);cam.bottom=-cam.top;
    cam.position.set(cx,cy,4);cam.lookAt(cx,cy,0);cam.updateProjectionMatrix();
    gl.setScissorTest(false);gl.setViewport(0,0,W,H);gl.clear();
    gl.setScissor((W-w)/2,(H-h)/2,w,h);gl.setScissorTest(true);
    gl.render(scene,cam);
  }
  function setGhost(on){
    ghost=on;fit=null;
    $('pair').classList.toggle('ghost',on);
    $('ghost').classList.toggle('active',on);
    $('angles').hidden=on;
    $('fade').hidden=on?false:!overlay;
    $('stance').hidden=on;
    $('badge').textContent=on?'綠色人偶 · 理想動作　藍點 · 實測肘腕':'原始影片';
    background(!on);
  }
  // Fit both poses over the whole repetition to avoid zoom changes during playback.
  // A single rigid rotation preserves distances and relative torso tilt.
  // Native video registration always uses the original camera coordinates.
  let framing,displayRotation;
  function displayPose(points){
    return points.map(v=>V(...v).applyMatrix3(displayRotation));
  }
  function frameClip(){
    if(framing?.clip===r && framing.yaw===yaw && framing.pitch===pitch)return framing;
    const right=V(Math.cos(yaw),0,-Math.sin(yaw));
    const up=V(-Math.sin(yaw)*Math.sin(pitch),Math.cos(pitch),-Math.cos(yaw)*Math.sin(pitch));
    let low=Infinity,high=-Infinity,halfWidth=0;
    function include(point,radius){
      const y=point.dot(up);
      low=Math.min(low,y-radius); high=Math.max(high,y+radius);
      halfWidth=Math.max(halfWidth,Math.abs(point.dot(right))+radius);
    }
    for(const sign of [-1,1]){
      include(V(sign*.168,-.76,.08),.14);
      include(V(sign*.15,-.34,.15),.10);
    }
    for(const frame of r.frames)for(const pose of [frame[1],frame[2]]){
      const j=displayPose(pose);
      j.forEach((point,i)=>include(point,(i===4 || i===5) ? .19 : .10));
      const shoulders=mid(j[0],j[1]);
      include(shift(shoulders,dir(mid(j[6],j[7]),shoulders),.162),.14);
    }
    const center=up.multiplyScalar((high+low)/2+.025);
    framing={clip:r,yaw,pitch,center,height:high-low,width:2*halfWidth};
    return framing;
  }
  function render(){
    const W=stage.clientWidth,H=stage.clientHeight;
    if(!r||!W||!H)return;
    const frames=r.frames;
    let hi=frames.findIndex(f=>f[0]>=pos);
    if(hi<0)hi=frames.length-1;
    const f=frames[Math.max(0,hi-1)],g=frames[hi],mix=(pos-f[0])/(g[0]-f[0]||1);
    const joints=n=>f[n].map((v,i)=>V(...v).lerp(V(...g[n][i]),mix));
    canvas.style.opacity=ghost?1-$('opacity').value/100:1;
    const actual=joints(1),guide=joints(2);
    if(r.horizontal)compareJoints(actual,guide);
    if(ghost){
      project(W,H,guide,joints(3));
    }else{
    for(const pose of [actual,guide])for(const point of pose)point.applyMatrix3(displayRotation);
    a.draw(actual,r);b.draw(guide,r);
    b.opacity(overlay?1-$('opacity').value/100:1);
    const w=overlay||linked?W:Math.floor(W/2);
    const bounds=frameClip();
    const height=Math.max(bounds.height/.80,bounds.width*H/(w*.94))/zoom;
    cam.top=height/2;cam.bottom=-cam.top;cam.right=height*w/H/2;cam.left=-cam.right;
    const center=bounds.center;
    cam.position.copy(center).add(V(Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch)).multiplyScalar(4));
    cam.lookAt(center);cam.updateProjectionMatrix();
    gl.setScissorTest(false);gl.clear();gl.setScissorTest(true);
    for(let i=0;i<(overlay||linked?1:2);i++){
      a.group.visible=i===0;b.group.visible=i===1;
      gl.setViewport(i*w,0,w,H);gl.setScissor(i*w,0,w,H);gl.render(scene,cam);
      if(overlay){
        // First write the nearest reference surface so that overlapping parts
        // do not stack their opacity and obscure the measured posture.
        a.group.visible=false;b.group.visible=true;
        grid.visible=shadow.visible=false;
        scene.children.filter(x=>x.geometry?.type==='RingGeometry').forEach(x=>x.visible=false);
        gl.clearDepth();scene.overrideMaterial=depth;gl.render(scene,cam);
        scene.overrideMaterial=null;gl.render(scene,cam);
        // Keep graded surfaces legible through the translucent guide.
        // Depth-test against the measured body so hidden joints stay hidden.
        const alerts=a.group.children.filter(m=>m.visible&&m.userData.alert);
        if(alerts.length){
          b.group.visible=false;a.group.visible=true;
          gl.clearDepth();scene.overrideMaterial=depth;gl.render(scene,cam);
          scene.overrideMaterial=null;
          const other=a.group.children.filter(m=>m.visible&&!m.userData.alert);
          for(const m of other)m.visible=false;
          gl.render(scene,cam);
          for(const m of other)m.visible=true;
        }
        grid.visible=shadow.visible=true;
        scene.children.filter(x=>x.geometry?.type==='RingGeometry').forEach(x=>x.visible=true);
      }
    }
    }
    $('stamp').textContent=clock(r.origin+pos);
    $('phase').textContent=Math.abs(pos-r.peak)<.045?'手臂頂點':pos<r.peak?'抬升':'下放';
    $('now').textContent=pos.toFixed(2)+' s';$('seek').value=pos;
  }
  function resize(){gl.setSize(stage.clientWidth,stage.clientHeight,false);render()}
  let raf;
  function pause(){film.pause();cancelAnimationFrame(raf);playing=false;$('play').textContent='▶ 播放'}
  function tick(t){
    if(!playing)return;
    if(linked){
      pos=Math.max(0,film.currentTime-r.origin);
      if(pos>=end()||film.ended){pos=0;film.currentTime=r.origin;if(film.paused)film.play().catch(stopFilm)}
    }else pos=(pos+Math.min(.15,(t-last)/1000)*Number($('rate').value))%Number($('seek').max);
    last=t;render();raf=requestAnimationFrame(tick);
  }
  function select(i){
    pause();r=data.clips[i];pos=r.peak;fit=null;
    displayRotation=new T.Matrix3();
    if(r.displayBasis)displayRotation.set(...r.displayBasis.flat());
    $('stance').textContent=r.normalized?'共同俯身示意視角':'3D 回放';
    $('ghost').hidden=!anchored()||(!demo&&!data.file_hash);
    if(ghost&&!anchored()){setGhost(false);showMovie(true)}
    syncFrame();
    $('duration').textContent=Number($('seek').max=r.frames.at(-1)[0]).toFixed(2)+' s';
    $('sway').disabled=r.torso==null;
    $('number').textContent='第 '+r.n+' 下';
    $('verdict').textContent=verdict(r);$('verdict').className=gradeClass(r.grade);
    $('score').textContent=scoreText(r.score);
    $('levels').textContent='左／右肘　'+(r.left.grade||'—')+'／'+(r.right.grade||'—');
    $('lifts').textContent='左／右上臂　'+(r.left.lift_grade||'—')+'／'+(r.right.lift_grade||'—');
    $('torso').textContent=r.torso==null?'—':r.torso+'°';$('torso').className=gradeClass(r.torsoGrade);
    const rule=data.rules.torso;
    $('limit').textContent='連續超過 '+(rule.max+rule.review_margin)+'°';
    $('hold').textContent=r.hold==null?'—':r.hold.toFixed(3)+' 秒';
    for(const [id,key] of [['arms','lift'],['elbows','elbow']]){
      $(id).textContent=[r.left,r.right].map(s=>Number.isFinite(s[key])?s[key].toFixed(1)+'°':'—').join(' / ');
    }
    $('plane').hidden=!r.horizontal;
    $('arm-label').textContent=r.horizontal?'頂點水平外展':'左／右上臂（舊紀錄）';
    $('guide-target').textContent=Number.isFinite(r.targetArm)
      ? '綠色頂點參考　水平外展 '+r.targetArm+'°、肘內角 '+r.targetElbow+'°' : '';
    if(r.horizontal){
      const {upper_arm:arm,elbow}=data.rules;
      $('guide-target').textContent='頂點門檻（左右）　水平外展 '+arm.min+'–'+arm.max+'°，肘內角 '+elbow.min+'–'+elbow.max+'°。綠色參考分別為 '+r.targetArm+'°、'+r.targetElbow+'°。';
    }
    const sway=r.torsoGrade==='不合格';
    $('reason').className=gradeClass(r.grade);
    $('reason').textContent=sway?'疑似軀幹代償':r.grade==='理想'?'整下評級為理想':'動作提示';
    $('advice').textContent=sway?'手臂得分保留，但軀幹偏移持續超過門檻，整下判為不合格。按「看偏移」查看偏移時刻，切到 3D 重疊可從側面比較。':r.notes.filter(n=>!n.startsWith('軀幹 P95')).join('。')||'留意動作過程的穩定性。';
    $('mode').textContent=(r.mode||'校正資訊未知')+'　·　'+(r.mode==='短校正'?'校正不足 2 秒，結果僅供參考':'依本次紀錄計算');
    [...$('reps').children].forEach((btn,j)=>btn.setAttribute('aria-pressed',i===j));render();
  }
  function fill(){
  $('reps').replaceChildren();
  $('count').textContent='可回放 '+data.clips.length+' / '+data.total+' 下';
  data.clips.forEach((c,i)=>{
    const btn=document.createElement('button');
    btn.innerHTML='<div class="spread"><span>第 '+Number(c.n)+' 下</span><span class="'+gradeClass(c.grade)+'"></span></div><div class="spread"><b>手臂 '+scoreText(c.score)+'</b><small>軀幹 '+(c.torso==null?'—':c.torso+'°')+'</small></div>';
    btn.querySelector('span:last-child').textContent=verdict(c);btn.onclick=()=>select(i);$('reps').append(btn);
  });
  }
  function changeMode(on){
    pause();
    overlay=on;setGhost(false);stage.classList.toggle('overlay',on);$('fade').hidden=!on;
    $('split').classList.toggle('active',!on);$('overlay').classList.toggle('active',on);showMovie(false);
  }
  $('overlay').onclick=()=>changeMode(true);$('split').onclick=()=>changeMode(false);
  $('opacity').oninput=render;
  function stopFilm(){pause();message('無法播放這個檔案，請確認瀏覽器支援影片編碼。')}
  $('rate').onchange=()=>film.playbackRate=Number($('rate').value);
  $('sync').onclick=()=>{if(!loaded){$('file').click();return}changeMode(false);showMovie(true)};
  function showGuide(){
    if(!loaded){$('file').click();return}
    changeMode(false);showMovie(true);
    if(anchored()){setGhost(true);$('sync').classList.remove('active');resize()}
  }
  $('ghost').onclick=showGuide;
  function openFilm(url){
    pause();loaded=false;film.onloadedmetadata=()=>{
      loaded=true;message('');
      if(!demo){
        $('picker').hidden=true;
        $('totals').textContent='已核對原片 · 影片與 3D 動作同步播放';
      }
      $('pair').style.setProperty('--ratio',film.videoWidth+'/'+film.videoHeight);
      showGuide();
    };
    film.onerror=()=>{stopFilm();loaded=false;changeMode(false);$('picker').hidden=false};
    film.src=url;
  }
  async function attach(file){
    if(!file)return;
    $('file').value='';
    if(file.size>105000000)return message('請選取原先分析的影片。');
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await file.arrayBuffer())),n=>n.toString(16).padStart(2,'0')).join('');
    if(hash!==data.file_hash)return message('影片與這筆紀錄不符，請重新選取原檔。');
    if(localURL)URL.revokeObjectURL(localURL);
    localURL=URL.createObjectURL(file);openFilm(localURL);
  }
  $('file').onchange=e=>attach(e.target.files[0]);
  for(const [id,d] of [['prev',-1],['next',1]])$(id).onclick=()=>{
    pause();const frames=r.frames;
    const f=d===1?frames.find(f=>f[0]>pos+.0005):[...frames].reverse().find(f=>f[0]<pos-.0005);
    pos=f?f[0]:d===1?end():0;syncFrame();render()
  };
  $('play').onclick=()=>{
    if(playing)return pause();
    if(linked){
      if(pos>=end()-.001)pos=0;
      film.currentTime=r.origin+pos;film.playbackRate=Number($('rate').value);film.play().catch(stopFilm);
    }
    playing=true;last=performance.now();$('play').textContent='Ⅱ 暫停';raf=requestAnimationFrame(tick);
  };
  $('seek').oninput=()=>{pause();pos=Number($('seek').value);syncFrame();render()};
  $('sway').onclick=()=>{
    pause();pos=r.sway;if(!linked)changeMode(true);syncFrame();yaw=Math.PI/2;pitch=.16;zoom=1;render();
  };
  $('peak').onclick=()=>{pause();pos=r.peak;syncFrame();render()};
  for(const [id,y,p] of [['front',0,.28],['side',Math.PI/2,.17],['rear',Math.PI,.45],['reset',.35,.54]]){
    $(id).onclick=()=>{yaw=y;pitch=p;zoom=1;render()};
  }
  const clamp=(x,l,h)=>Math.max(l,Math.min(h,x));
  canvas.onpointerdown=e=>{drag=[e.clientX,e.clientY,yaw,pitch];canvas.setPointerCapture(e.pointerId)};
  canvas.onpointermove=e=>{if(drag){yaw=drag[2]-(e.clientX-drag[0])*.01;pitch=clamp(drag[3]+(e.clientY-drag[1])*.01,-.12,1.49);render()}};
  canvas.onlostpointercapture=()=>drag=null;
  canvas.onwheel=e=>{e.preventDefault();zoom=clamp(zoom*Math.exp(-e.deltaY*.001),.65,2.4);render()};
  $('error').hidden=true;$('workspace').hidden=false;
  new ResizeObserver(resize).observe(stage);
  if(demo){
    $('swap').hidden=false;
    function swap(key){
      const i=r?r.n-1:2;
      which=key;data=demo[key];fill();
      for(const id of ['right','wrong'])$(id).classList.toggle('active',id===which);
      $('totals').textContent=which==='right'?'02:29.7 – 02:47.6　合格 100%　理想 50%':'02:48 – 03:01.5　合格 0%　理想 0%';
      select(Math.min(i,data.clips.length-1));
    }
    $('right').onclick=()=>swap('right');$('wrong').onclick=()=>swap('wrong');
    swap('wrong');openFilm('/example.mp4');
  }else{
    fill();select(0);
    if(preview){
      await attach(preview.file);
    }else if(data.file_hash){
      $('picker').hidden=false;$('totals').textContent='正在回放已儲存的 3D 動作。重選同一支影片即可疊圖，原片只在瀏覽器開啟。';
      if(replaySource){
        window.addEventListener('message',e=>{if(e.origin===location.origin&&e.source===replaySource&&e.data?.file instanceof File)attach(e.data.file)});
        replaySource.postMessage('source-'+sid,location.origin);
      }
    }else $('sync').hidden=true;
  }
  resize();
}
start().catch(e=>{$('error').hidden=false;$('error').textContent=e.message.includes('WebGL')?'請在支援 WebGL 2 的瀏覽器啟用硬體加速後重新開啟。':e.message});
