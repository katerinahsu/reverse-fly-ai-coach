// No camera or network needed. Run with node.
import assert from 'node:assert/strict';
import fs from 'node:fs';
const {PoseBatch}=await import('data:text/javascript;base64,'+
    fs.readFileSync(new URL('../shared/frontend/static/js/pose_batch.js',import.meta.url)).toString('base64'));
let release;
const sent=[], responses=[], errors=[];
const batch=new PoseBatch(async (frames,headers)=>{
    sent.push([frames,headers]);
    if(sent.length===1) await new Promise(r=>release=r);
    return frames.length;
},(result,headers)=>responses.push([result,headers]),e=>errors.push(e),{auto:false,batchSize:3});
const prep={"X-Set":"1","X-Calibration":"1"}, active={"X-Set":"1","X-Calibration":"0"};
batch.enqueue(1,prep);batch.flush();await Promise.resolve();
batch.enqueue(2,prep);batch.enqueue(3,active);batch.enqueue(4,active);batch.enqueue(5,active);batch.enqueue(6,active);
batch.flush();
assert.equal(sent.length,1);
const drained=batch.finish();release();await drained;
assert.deepEqual(sent,[[[1],prep],[[2],prep],[[3,4,5],active],[[6],active]]);
assert.equal(responses.length,4);assert.equal(errors.length,0);
const overflow=new PoseBatch(()=>{},()=>{},e=>errors.push(e),{capacity:1,auto:false});
overflow.enqueue(1,prep);overflow.enqueue(2,prep);
await assert.rejects(overflow.finish(),/積壓/);
let attempts=0;
const failure=new PoseBatch(()=>{attempts++;throw Error('lost')},()=>{},()=>{}, {auto:false});
failure.enqueue(1,prep);failure.enqueue(2,active);
await assert.rejects(failure.finish(),/lost/);
assert.equal(attempts,1);
console.log('PASS: ordered batches, state boundaries, drain, overflow, no replay');
