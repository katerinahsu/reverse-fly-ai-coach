// One request in flight. Keep ordered samples while the server is busy.
// Group samples by the training state at capture time, not upload time.
export class PoseBatch {
    constructor(send,onResult,onError,{interval=300,capacity=120,batchSize=32,auto=true}={}){
        this.send=send;this.onResult=onResult;this.onError=onError;
        this.queue=[];this.pending=null;this.failure=null;this.accepting=true;
        this.capacity=capacity;this.batchSize=batchSize;
        this.timer=auto?setInterval(()=>this.flush(),interval):null;
    }
    enqueue(frame,headers){
        if(!this.accepting||this.failure)return;
        if(this.queue.length>=this.capacity){
            this.fail(new Error("分析資料積壓過多，請稍後重試"));return;
        }
        // Stable keys from the existing frameHeaders() function.
        this.queue.push({frame,headers:{...headers},key:JSON.stringify(headers)});
    }
    fail(error){
        if(this.failure)return;
        this.failure=error;this.accepting=false;clearInterval(this.timer);
        this.onError(error);
    }
    flush(){
        if(this.pending||this.failure||!this.queue.length)return this.pending;
        const first=this.queue[0],frames=[];
        while(frames.length<this.batchSize&&this.queue[0]?.key===first.key){
            frames.push(this.queue.shift().frame);
        }
        this.pending=Promise.resolve().then(()=>this.send(frames,first.headers))
            .then(result=>this.onResult(result,first.headers))
            .catch(error=>this.fail(error))
            .finally(()=>{this.pending=null;});
        return this.pending;
    }
    async finish({discard=false}={}){
        this.accepting=false;clearInterval(this.timer);
        if(discard)this.queue.length=0;
        while(!this.failure&&(this.pending||this.queue.length)){
            await (this.pending||this.flush());
        }
        // On a failure, no automatic replay of potentially committed data.
        if(this.pending)await this.pending;
        if(this.failure)throw this.failure;
    }
}
