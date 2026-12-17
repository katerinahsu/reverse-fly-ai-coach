// Deterministic clock, simulated tracks and fetch. Load the real three scripts.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const name = process.argv[2];
let now = 0, seq = 0, uuid = 0, frames = 0, overlap = 0, peak = 0;
const tasks = new Map(), nodes = new Map(), tracks = [], calls = [], poses = [], redirects = [];
const schedule = (fn, ms, repeat = false) => {
    tasks.set(++seq, {fn, time: now + ms, repeat, ms});
    return seq;
};
const flush = () => new Promise(resolve => setImmediate(resolve));
async function advance(ms) {
    await flush();
    const until = now + ms;
    while (true) {
        const [key, job] = [...tasks].sort((a,b) => a[1].time-b[1].time)[0] ?? [];
        if (!job || job.time > until) break;
        now = job.time;
        if (job.repeat) job.time += job.ms; else tasks.delete(key);
        job.fn();
        await flush();
    }
    now = until;
}
class Element extends EventTarget {
    style = {};
    classList = {remove(){}, add(){}};
    videoWidth = 640;
    videoHeight = 360;
    click() { if (!this.disabled) this.dispatchEvent(new Event('click')); }
    play() { return Promise.resolve(); }
    removeAttribute(key) { delete this[key]; }
    getContext() { return {drawImage(){}}; }
    toBlob(cb) { cb({}); }
}
function $(id) {
    if (!nodes.has(id)) nodes.set(id, new Element());
    return nodes.get(id);
}
const start = () => $('start-training').click();
const end = () => $('end-training').click();
const count = suffix => calls.filter(c => c.url.endsWith(suffix)).length;
const response = (status, data={success:true}) => ({ok:status===200,status,json:async()=>data});
const ready = {success:true,usable:true,training_ready:true,detected:true,arm_angle:5,
    calibration:{status:'PASSED',baseline_angle:5,peak_angle:75},calibration_set:1,torso_ready:true};
let frame = () => response(200,ready), finish = () => response(200,{session_id:17});
let begin = () => response(200,{success:true,session_id:'s'+tracks.length});
let getMedia = async options => {
    assert.deepEqual(JSON.parse(JSON.stringify(options)),{audio:false,video:{
        width:{ideal:640},height:{ideal:360},frameRate:{ideal:15},facingMode:{ideal:'user'}}});
    const track = new EventTarget();
    track.stops = 0;
    track.getSettings = () => ({width:800,height:600,frameRate:24});
    track.stop = () => track.stops++;
    tracks.push(track);
    return {getTracks:()=>[track],getVideoTracks:()=>[track]};
};
const hanging = signal => new Promise((resolve,reject) =>
    signal.addEventListener('abort',()=>reject(signal.reason),{once:true}));
async function fetch(url, opts) {
    calls.push({url, ...opts, at:now});
    if(url.endsWith('/stop') && name==='stop_timeout') return hanging(opts.signal);
    if(url.endsWith('/start')) return begin(opts);
    if(url.endsWith('/finish')) return finish(opts);
    if(url.endsWith('/calibrate') && name==='calibration') return hanging(opts.signal);
    if(url.endsWith('/analyze')) {
        frames++;
        peak=Math.max(peak,++overlap);
        try { return await frame(opts); } finally { overlap--; }
    }
    return response(200);
}
const location = {hostname:'localhost',pathname:'/training',
    search:'?target_sets=2&target_reps=2&rest_seconds=10',assign:url=>redirects.push(url)};
const window = new EventTarget();
window.location=location;
window.addEventListener('pose-update',e=>poses.push(e.detail));
const context = vm.createContext({window,location,URLSearchParams,TypeError,Event,AbortController,DOMException,
    CustomEvent:class extends Event { constructor(key,opts){super(key);this.detail=opts.detail;} },
    document:{getElementById:$,createElement:()=>new Element(),querySelector:()=>null,querySelectorAll:()=>[]},
    console:{info(){},log(){},warn(){},error:console.error},performance:{now:()=>now},
    navigator:{mediaDevices:{getUserMedia:o=>getMedia(o)}},crypto:{randomUUID:()=>String(++uuid)},
    fetch, setTimeout:schedule,clearTimeout:key=>tasks.delete(key),
    setInterval:(fn,ms)=>schedule(fn,ms,true),clearInterval:key=>tasks.delete(key)});
for (const file of ['api','camera','training']) {
    vm.runInContext(fs.readFileSync(path.join(__dirname,'../frontend/static/js',file+'.js'),'utf8'),
        context,{filename:file+'.js'});
}
async function test() {
    if (name==='permission') {
        const original=getMedia;
        let release;
        getMedia=o=>new Promise(resolve=>{release=()=>resolve(original(o));});
        start(); end(); release(); await advance(500);
        assert.equal(count('/start'),0);
    } else if(name==='late_start') {
        let release;
        begin=()=>new Promise(resolve=>{release=()=>resolve(response(200,{success:true,session_id:'old'}));});
        start(); await flush(); end();
        begin=()=>response(200,{success:true,session_id:'new'});
        start(); await flush(); release(); await advance(300);
        assert.equal(calls.find(c=>c.url.endsWith('/stop')).headers['X-Session-ID'],'old');
        assert.equal(calls.at(-1).headers['X-Session-ID'],'new');
        end();
    } else if(name==='start_timeout') {
        begin=opts=>hanging(opts.signal);
        start(); await advance(20500);
        assert.equal(frames,0); assert.equal(count('/start'),1);
        assert.ok($('feedback').textContent.includes('逾時'));
        assert.ok(!$('start-training').disabled);
    } else if(name==='calibration') {
        frame=()=>response(200,{success:true,usable:true,calibration:{status:'WAIT_USER'}});
        start(); await advance(8200);
        assert.equal(count('/calibrate'),1); end(); await flush();
        assert.ok(calls.find(c=>c.url.endsWith('/calibrate')).signal.aborted);
        assert.equal(calls.find(c=>c.url.endsWith('/stop')).headers['X-Workout'],'1');
        assert.equal(count('/finish'),0);
    } else if(name==='stop_timeout') {
        start(); await advance(400); end(); await advance(3100);
        assert.equal(count('/stop'),1);
        assert.equal(count('/finish'),0);
        assert.ok(!$('start-training').disabled);
    } else if(name==='restart') {
        start(); start(); await advance(400); end(); end(); await flush();
        assert.equal(count('/finish'),0);
        start(); await advance(400); tracks[1].dispatchEvent(new Event('ended')); await flush();
        assert.equal(count('/start'),2); assert.equal(count('/stop'),2); assert.equal(uuid,2);
    } else if (name==='late_frame') {
        let release;
        frame=()=>new Promise(resolve=>{release=()=>resolve(response(200,ready));});
        start(); await advance(2000); assert.equal(frames,1); end();
        assert.equal(tracks[0].stops,1);
        frame=()=>response(200,{success:true});
        start(); await flush(); release(); await advance(300);
        assert.ok(poses.length && poses.every(p=>!p.training_ready)); end();
    } else if (['401','409','500','timeout','body_timeout','offline'].includes(name)) {
        frame=opts=>{
            if(name==='body_timeout') return {ok:true,json:()=>hanging(opts.signal)};
            if(name==='timeout') return hanging(opts.signal);
            if(name==='offline') throw new TypeError('offline');
            return response(Number(name));
        };
        start(); await advance(21000);
        assert.equal(frames,name.startsWith('4')?1:3);
        assert.equal(poses.length,0);
        assert.equal(count('/finish'),0);
        assert.ok(!$('start-training').disabled);
        const hints={'401':'登入','409':'失效','500':'服務異常',timeout:'逾時',body_timeout:'逾時',offline:'中斷'};
        assert.ok($('feedback').textContent.includes(hints[name]),$('feedback').textContent);
        if(name==='500')assert.deepEqual(calls.filter(c=>c.url.endsWith('/analyze')).map(c=>c.at),[0,500,2000]);
    } else if(name==='recover') {
        frame=()=>frames===3?response(200,ready):response(503);
        start(); await advance(4500); assert.equal(frames,6); assert.equal(poses.length,1);
    } else {
        start(); await advance(5300);
        assert.equal($('training-status').textContent,'訓練進行中');
        if(name==='late_finish') {
            let release;
            frame=()=>new Promise(resolve=>{release=()=>resolve(response(200,ready));});
            await advance(200); end(); end(); await flush();
            assert.equal(tracks[0].stops,1); assert.equal(count('/finish'),0);
            release(); await flush();
        } else if(name==='pagehide') {
            window.dispatchEvent(new Event('pagehide')); await flush();
            assert.ok(calls.find(c=>c.url.endsWith('/finish')).keepalive);
            assert.equal(redirects.length,0);
        } else if(name==='rest') {
            frame=()=>response(200,{...ready,reps:[1,2].map(rep=>({rep,set_number:1,status:'correct',errors:[]}))});
            await advance(200); assert.equal($('training-status').textContent,'組間休息中'); end();
        } else if(name==='save_401'||name==='save_500') {
            finish=()=>response(Number(name.slice(5)),{detail:'failed'});
            end(); await advance(1000);
            assert.ok($('training-status').textContent.includes(name==='save_401'?'登入':'後端'));
            assert.equal(redirects.length,0);
        } else if(name==='save_retry'||name==='active_offline') {
            finish=opts=>hanging(opts.signal);
            if(name==='active_offline') {frame=()=>response(500);await advance(2200);} else end();
            await advance(10500);
            assert.equal(tracks[0].stops,1);
            assert.ok($('start-training').disabled);
            assert.equal($('end-training').textContent,'重試儲存');
            finish=()=>response(200,{session_id:17}); end(); end(); await flush();
            const saves=calls.filter(c=>c.url.endsWith('/finish'));
            assert.equal(saves.length,2); assert.equal(saves[0].url,saves[1].url);
            assert.equal(saves[0].body,saves[1].body);
        } else if(['no_completed_reps','incomplete_motion','no_valid_pose','no_frames'].includes(name)) {
            finish=()=>response(409,{code:name,detail:'未完成'});
            end(); await advance(500);
            assert.equal($('training-status').textContent,'未完成');
            assert.ok(!$('start-training').disabled); assert.equal(redirects.length,0);
        } else throw Error(name);
        await flush();
        assert.equal(count('/finish'),['save_retry','active_offline'].includes(name)?2:1);
        if(['rest','save_retry','active_offline','late_finish'].includes(name))
            assert.deepEqual(redirects,['/summary?id=17']);
    }
    await flush();
    const sent=frames;
    await advance(30000);
    assert.equal(sent,frames); assert.ok(peak<=1);
    assert.ok(tracks.length && tracks.every(t=>t.stops===1));
    assert.equal($('camera').srcObject,null);
    assert.equal(tasks.size,0);
}
test().catch(err=>{console.error(err);process.exitCode=1;});
