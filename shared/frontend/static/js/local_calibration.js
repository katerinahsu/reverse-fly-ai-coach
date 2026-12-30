// Browser port of shared/frontend/vision/{pose_quality,calibration}.py.
// Capture timestamps are seconds; no network arrival time is used here.
export const MAX_TRACKING_GAP = 0.5;
const REQUIRED = {left:[11,13,15,23],right:[12,14,16,24]};
function visible(p) {
    return !!p && [p.x,p.y,p.visibility].every(Number.isFinite) &&
        p.visibility >= .7 && p.x >= 0 && p.x <= 1 && p.y >= 0 && p.y <= 1;
}
function xyz(p) {
    return p && [p.x,p.y,p.z].every(Number.isFinite) ? [p.x,p.y,p.z] : null;
}
function sub(a,b) { return a.map((v,i)=>v-b[i]); }
function angle(a,b) {
    const na=Math.hypot(...a), nb=Math.hypot(...b);
    if (na<1e-8 || nb<1e-8) return null;
    const c=a.reduce((s,v,i)=>s+v*b[i],0)/(na*nb);
    return Math.acos(Math.max(-1,Math.min(1,c)))*180/Math.PI;
}

export class PoseQuality {
    constructor(){this.reset();}
    reset(){this.locked=null;this.candidate=null;this.since=null;this.last=null;}
    update(frame,t,reselect){
        const scores={};
        for (const [side,ids] of Object.entries(REQUIRED)){
            if(ids.every(i=>visible(frame.landmarks[i])))
                scores[side]=ids.reduce((sum,i)=>sum+frame.landmarks[i].visibility,0)/ids.length;
        }
        const sides=Object.keys(scores);
        const best=sides.reduce((old,s)=>old===null||scores[s]>scores[old]?s:old,null);
        const gap=this.last!==null && t-this.last>MAX_TRACKING_GAP;
        this.last=t;
        if(reselect && this.locked!==null &&
            (gap || !(this.locked in scores) || (best!==this.locked && scores[best]-scores[this.locked]>=.10))){
            this.locked=this.candidate=this.since=null;
        }
        if(this.locked===null){
            if(best===null){
                this.candidate=this.since=null;
                return {usable:false,status:frame.landmarks.length?"LOW_QUALITY":"NO_PERSON",locked_side:null,valid_sides:sides};
            }
            if(gap||!(this.candidate in scores)||(best!==this.candidate&&scores[best]-scores[this.candidate]>=.10)){
                this.candidate=best;this.since=t;
            }
            if(t-this.since>=1)this.locked=this.candidate;
            else return {usable:false,status:"CALIBRATING",locked_side:null,valid_sides:sides};
        }
        const usable=this.locked in scores;
        return {usable,status:!frame.landmarks.length?"NO_PERSON":usable?"READY":"LOW_QUALITY",
            locked_side:this.locked,valid_sides:sides};
    }
}

export function motionAngles(frame,q){
    if(!q.usable||!q.locked_side)return [null,null,null];
    const ids=q.locked_side==="left"?[11,13,23]:[12,14,24];
    const [s,e,h]=ids.map(i=>xyz(frame.world_landmarks[i]));
    if(!s||!e||!h)return [null,null,null];
    const arm=sub(e,s), torso=sub(h,s), down=[0,1,0];
    return [angle(torso,arm),angle(torso,down),angle(arm,down)];
}

export class MotionCalibration{
    constructor(){this.reset();}
    reset(){
        this.status="WAIT_START";this.baseline=[];this.start=null;this.base=null;this.side=null;
        this.trialStart=null;this.peak=null;this.total=0;this.valid=0;this.lastValid=null;
        this.last=null;this.failure=null;this.failedAt=null;this.raisedSince=null;
        this.raised=false;this.returnSince=null;this.message="Sit and lean forward, arms down";
    }
    retryDue(t){return this.status==="FAILED"&&t-this.failedAt>=3;}
    fail(reason,t){this.status="FAILED";this.failure=reason;this.failedAt=t;this.message=reason;}
    clearBaseline(){this.baseline=[];this.start=null;this.side=null;}
    update(frame,q,t){
        const side=q.locked_side,[arm,torso,down]=motionAngles(frame,q);
        const valid=[arm,torso,down].every(Number.isFinite);
        const gap=this.last!==null&&t-this.last>MAX_TRACKING_GAP;
        this.last=t;
        if(this.status==="FAILED"){
            this.message="Retry in "+Math.ceil(Math.max(0,3-(t-this.failedAt)))+"s - arms down";
        }else if(this.status==="WAIT_START"){
            if(!valid){
                this.clearBaseline();this.message="Adjust camera - tracking unavailable";
            }else if(torso<0){
                this.clearBaseline();this.message="Lean forward - torso "+torso.toFixed(1)+" deg";
            }else if(down>180){
                this.clearBaseline();this.message="Lower upper arm - starting position";
            }else{
                if(gap||side!==this.side||!this.baseline.length){
                    this.baseline=[arm];this.start=t;this.side=side;
                }else this.baseline.push(arm);
                if(Math.max(...this.baseline)-Math.min(...this.baseline)>12){
                    this.baseline=[arm];this.start=t;
                }
                this.message="Hold starting position - arms down";
                if(t-this.start>=1){
                    this.base=this.baseline.reduce((a,b)=>a+b,0)/this.baseline.length;
                    this.peak=this.base;this.trialStart=this.lastValid=t;
                    this.status="TRIAL";this.message="Raise and lower once (12s)";
                }
            }
        }else if(this.status==="TRIAL"){
            if(side!==this.side)this.fail("Tracking side changed",t);
            else if(gap||t-this.lastValid>MAX_TRACKING_GAP)this.fail("Tracking lost for too long",t);
            else{
                this.total++;
                if(valid){
                    this.valid++;this.lastValid=t;this.peak=Math.max(this.peak,arm);
                    if(arm-this.base>=30){
                        if(this.raisedSince===null)this.raisedSince=t;
                        if(t-this.raisedSince>=.2)this.raised=true;
                    }else this.raisedSince=null;
                    if(this.raised&&Math.abs(arm-this.base)<=15){
                        if(this.returnSince===null)this.returnSince=t;
                    }else this.returnSince=null;
                }else this.raisedSince=this.returnSince=null;
                const ratio=this.valid/this.total;
                const returned=valid&&this.returnSince!==null&&t-this.returnSince>=.35;
                const remaining=Math.max(0,12-(t-this.trialStart));
                this.message=(this.raised?"Lower and hold":"Raise arms")+" ("+Math.ceil(remaining)+"s)";
                if(this.raised&&returned&&ratio>=.8){
                    this.status="PASSED";this.message="Trial passed - ready for training";
                }else if(remaining<=0){
                    const reasons=[];
                    if(ratio<.8)reasons.push("Valid ratio too low: "+(ratio*100).toFixed(1)+"%");
                    if(!this.raised){
                        const change=this.peak-this.base;
                        reasons.push(change<30?"Raise change too small: "+change.toFixed(1)+" deg":"Raise not sustained");
                    }
                    if(!returned)reasons.push("Did not confirm return to starting position");
                    this.fail(reasons.join(" | "),t);
                }
            }
        }
        return {status:this.status,passed:this.status==="PASSED",message:this.message,
            arm_raise_angle:arm,torso_angle:torso,arm_down_angle:down,
            raise_range:this.peak===null?null:this.peak-this.base,
            baseline_angle:this.base,peak_angle:this.peak,valid_ratio:this.total?this.valid/this.total:null,
            failure_reason:this.failure};
    }
}

export class LocalCalibration{
    constructor(){this.tracker=new PoseQuality();this.cal=null;this.last=null;}
    start(){this.tracker.reset();this.cal=new MotionCalibration();}
    update(frame){
        const t=frame.timestamp_ms/1000;
        const gap=this.last!==null&&t-this.last>MAX_TRACKING_GAP;
        this.last=t;
        if(this.cal?.retryDue(t)){this.tracker.reset();this.cal.reset();}
        const q=this.tracker.update(frame,t,!this.cal||this.cal.status==="WAIT_START");
        const [arm,torso]=motionAngles(frame,q);
        const cal=this.cal?this.cal.update(frame,q,t):{status:"WAIT_USER",passed:false,
            message:"Waiting for calibration",arm_raise_angle:arm,torso_angle:torso,
            raise_range:null,baseline_angle:null,peak_angle:null,valid_ratio:null,failure_reason:null};
        return {success:true,frame_id:frame.frame_id,timestamp:t,detected:frame.landmarks.length===33,
            quality_status:q.status,usable:q.usable,selected_side:q.locked_side,valid_sides:q.valid_sides,
            arm_angle:cal.arm_raise_angle,torso_angle:cal.torso_angle,calibration:cal,
            training_ready:q.usable&&cal.passed&&cal.arm_raise_angle!==null,gap};
    }
}
