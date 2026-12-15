/* W8 presentation adapter. The authenticated history endpoint owns the rep CSV. */
(() => {
    'use strict';
    const $ = id => document.getElementById(id);
    const NS = 'http://www.w3.org/2000/svg';
    const fields = [
        ['mean_angle_deg','mean','°'], ['std_angle_deg','std','°'],
        ['min_angle_deg','min','°'], ['max_angle_deg','max','°'],
        ['rom_deg','rom','°'], ['angle_cv_pct','cv','%']
    ];
    const jointNames = {
        left_elbow:'左手肘', right_elbow:'右手肘', left_upper_arm_unknown:'左上臂（公式未知）', left_arm_raise:'左上臂',
        right_upper_arm_unknown:'右上臂（公式未知）', right_arm_raise:'右上臂', left_lift:'左肩軸外展 lift', right_lift:'右肩軸外展 lift', torso:'軀幹'
    };
    const finite = Number.isFinite;
    const validAngle = v => finite(v) && v >= 0 && v <= 180;
    const validSegment = v => Number.isSafeInteger(v) && v >= 0;
    const ordered = a => Array.isArray(a) && a.length > 0 && a.every((v,i) => finite(v) && (i === 0 || v > a[i-1]));
    const validTime = v => finite(v) && v >= 0;
    const fmt = v => Math.abs(v) >= 10000 || (v !== 0 && Math.abs(v) < .01) ? v.toExponential(2) : String(Math.round(v*100)/100);
    let series = [];
    function validateWavelet(w) {
        if (!w || !ordered(w.time_s) || !ordered(w.frequency_hz) || w.time_s[0] < 0 || w.frequency_hz[0] <= 0 ||
            w.time_s.length > 2000 || w.frequency_hz.length > 256 ||
            !Array.isArray(w.power) || w.power.length !== w.frequency_hz.length ||
            !w.power.every(row => Array.isArray(row) && row.length === w.time_s.length && row.every(v => v === null || (finite(v) && v >= 0)))) return null;
        return w.power.some(row => row.some(finite)) ? w : null;
    }
    function normalize(payload) {
        if (!payload || payload.schema_version !== 1 || !Array.isArray(payload.series) || payload.series.length > 12) return [];
        const result = [], seen = new Set();
        for (const s of payload.series) {
            if (!s || !Object.hasOwn(jointNames,s.joint) || !['2d','3d','unknown'].includes(s.coordinate_system)) continue;
            const key = s.joint + ':' + s.coordinate_system;
            if (seen.has(key)) continue;
            if (!Array.isArray(s.samples) || s.samples.length > 100000 || !s.samples.every((p,i) => p && validTime(p.time_s) && validSegment(p.segment_id) && (i === 0 || p.time_s > s.samples[i-1].time_s))) continue;
            const samples = s.samples.map(p => ({time_s:p.time_s, segment_id:p.segment_id,
                angle_deg:validAngle(p.angle_deg) ? p.angle_deg : null,
                velocity_deg_s:validAngle(p.angle_deg) && finite(p.velocity_deg_s) ? p.velocity_deg_s : null}));
            // The first sample of each segment (and after missing angles) cannot have a cross-gap velocity.
            samples.forEach((p,i) => { if (i === 0 || samples[i-1].segment_id !== p.segment_id || samples[i-1].angle_deg === null) p.velocity_deg_s = null; });
            const stats = {...s.statistics};
            for (const [k] of fields) {
                const v = s.statistics?.[k];
                stats[k] = (k === 'angle_cv_pct' ? finite(v) && v >= 0 : validAngle(v)) ? v : null;
            }
            if (!samples.some(p => p.angle_deg !== null)) continue;
            seen.add(key);
            const lift = s.angle_definition === 'shoulder_axis_outward_projection_asin'
                && ['left_lift','right_lift'].includes(s.source_key);
            const joint = lift ? s.source_key : s.joint.replace('_arm_raise', '_upper_arm_unknown');
            result.push({joint, angle_definition:s.angle_definition ?? 'unknown', coordinate_system:s.coordinate_system, samples, statistics:stats, wavelet:validateWavelet(s.wavelet)});
        }
        return result;
    }
    function cell(value) {
        if (value == null || (typeof value === 'number' && !finite(value))) return '';
        let text = String(value);
        // Prevent spreadsheet formulas in free-text fields.
        if (typeof value === 'string' && /^\s*[=+@-]/.test(text)) text = "'" + text;
        return /[",\r\n]/.test(text) ? '"' + text.replaceAll('"','""') + '"' : text;
    }

    function csv(headers, rows) {
        const lines = [headers.join(',')];
        for (const row of rows) lines.push(row.map(cell).join(','));
        return lines.length > 1 ? '\uFEFF' + lines.join('\r\n') + '\r\n' : null;
    }

    function summaryCSV(report) {
        const keys = ['session_id','training_date','source','target_sets','completed_sets',
            'target_reps','rest_seconds','training_seconds','total_reps','dumbbell_weight_kg',
            'training_volume_kg','correct_reps','incorrect_reps','unreadable_reps'];
        return csv([...keys,'accuracy_pct','analysis_version','coordinate_system'],
            [[...keys.map(k => report[k]), report.accuracy, report.analysis_version ?? 'unknown',
                report.analysis?.coordinate_system ?? 'unknown']]);
    }

    function* angles(series) {
        for (const s of series) for (const p of s.samples) {
            yield [s.joint,s.coordinate_system,p.segment_id,p.time_s,p.angle_deg,p.velocity_deg_s,
                ...fields.map(([k]) => s.statistics[k]),s.statistics.mean_abs_angular_velocity_deg_s,
                s.statistics.max_abs_angular_velocity_deg_s,s.angle_definition];
        }
    }

    function* powers(series) {
        for (const s of series) {
            const w = s.wavelet;
            if (!w) continue;
            for (const [i,hz] of w.frequency_hz.entries()) {
                for (const [j,time] of w.time_s.entries()) {
                    yield [s.joint,s.angle_definition,s.coordinate_system,time,hz,w.power[i][j]];
                }
            }
        }
    }

    function anglesCSV(series) {
        return csv(['joint','coordinate_system','segment_id','time_s','angle_deg','velocity_deg_s',
            ...fields.map(([k]) => k),'mean_abs_angular_velocity_deg_s','max_abs_angular_velocity_deg_s','angle_definition'],
            angles(series));
    }

    function waveletCSV(series) {
        return csv(['joint','angle_definition','coordinate_system','time_s','frequency_hz','power'],
            powers(series));
    }

    if (typeof document === 'undefined') {
        module.exports = {normalize,summaryCSV,anglesCSV,waveletCSV};
        return;
    }
    if (!$('w8-analysis')) return;
    function svgEl(tag,attrs={},text=null) {
        const e = document.createElementNS(NS,tag);
        for (const [k,v] of Object.entries(attrs)) e.setAttribute(k,String(v));
        if (text !== null) e.textContent=text;
        return e;
    }
    function lineChart(id,samples,key,unit,empty) {
        const box=typeof id === 'string' ? $(id) : id; box.replaceChildren();
        const valid=samples.filter(p=>finite(p[key]));
        if (!valid.length) { box.textContent=empty; return; }
        const w=680,h=260,l=90,r=18,t=16,b=48;
        let x0=samples[0].time_s,x1=samples.at(-1).time_s;
        if (x0===x1) x1=x0+1;
        let y0=key==='angle_deg'?0:0,y1=key==='angle_deg'?180:0;
        for (const p of valid) {y0=Math.min(y0,p[key]); y1=Math.max(y1,p[key]);}
        if(y0===y1){y0-=1;y1+=1;}
        const x=v=>l+(v-x0)/(x1-x0)*(w-l-r), y=v=>t+(y1-v)/(y1-y0)*(h-t-b);
        const svg=svgEl('svg',{viewBox:`0 0 ${w} ${h}`,role:'img','aria-label':key==='angle_deg'?'關節角度時間序列':'角速度時間序列'});
        for(let i=0;i<=4;i++){
            const v=y0+(y1-y0)*i/4, yy=y(v), xx=x(x0+(x1-x0)*i/4);
            svg.append(svgEl('line',{x1:l,x2:w-r,y1:yy,y2:yy,stroke:'#CBD8DF'}),svgEl('text',{x:l-7,y:yy+4,'text-anchor':'end',fill:'#53636F','font-size':12},fmt(Math.abs(v) < 1e-9 ? 0 : v)),svgEl('text',{x:xx,y:h-b+18,'text-anchor':'middle',fill:'#53636F','font-size':12},fmt(x0+(x1-x0)*i/4)));
        }
        svg.append(svgEl('text',{x:w/2,y:h-7,'text-anchor':'middle',fill:'#53636F','font-size':13},'時間（秒）'),svgEl('text',{transform:`translate(13 ${h/2}) rotate(-90)`,'text-anchor':'middle',fill:'#53636F','font-size':12},unit));
        let prev=null,path='';
        for (const p of samples) {
            if(!finite(p[key])){prev=null;continue;}
            const connect=prev && p.segment_id===prev.segment_id;
            const xx=x(p.time_s).toFixed(2), yy=y(p[key]).toFixed(2);
            path+=`${connect?'L':'M'}${xx},${yy}`;
            if (!connect) path+=`l0.01,0`;
            prev=p;
        }
        svg.append(svgEl('path',{d:path,stroke:'#304F6D','stroke-width':2,fill:'none','stroke-linecap':'round','stroke-linejoin':'round'}));
        box.append(svg);
    }
    function waveletChart(w, box=$('w8-wavelet')) {
        box.replaceChildren();
        if(!w){box.textContent='尚無小波時頻資料';return;}
        const canvas=document.createElement('canvas'); canvas.width=760;canvas.height=320;
        canvas.setAttribute('role','img');canvas.setAttribute('aria-label','小波功率時頻熱力圖，橫軸秒，縱軸 Hz，顏色為功率');
        const ctx=canvas.getContext('2d'); if(!ctx){box.textContent='此瀏覽器無法繪製小波圖';return;}
        const ts=w.time_s,fs=w.frequency_hz, l=74,r=16,t=16,b=65,W=canvas.width-l-r,H=canvas.height-t-b;
        // Bin edges use actual coordinate spacing; one-bin axes use a display-only extent.
        const edges=(a,floor)=>a.length===1?[Math.max(floor,a[0]-.5),a[0]+.5]:[Math.max(floor,a[0]-(a[1]-a[0])/2),...a.slice(1).map((v,i)=>(v+a[i])/2),a.at(-1)+(a.at(-1)-a.at(-2))/2];
        const xe=edges(ts,0),ye=edges(fs,0);
        const x=v=>l+(v-xe[0])/(xe.at(-1)-xe[0])*W, y=v=>t+H-(v-ye[0])/(ye.at(-1)-ye[0])*H;
        let hi=0; for(const row of w.power) for(const v of row) if(finite(v)) hi=Math.max(hi,v);
        const palette=['#243E56','#304F6D','#899481','#C3BA83','#E07D54','#FFE1A0'];
        const color=v=>v===null?'#E6E1DD':palette[Math.min(palette.length-1,Math.floor((hi?v/hi:0)*palette.length))];
        ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);
        for(let i=0;i<fs.length;i++)for(let j=0;j<ts.length;j++){
            ctx.fillStyle=color(w.power[i][j]);ctx.fillRect(x(xe[j]),y(ye[i+1]),x(xe[j+1])-x(xe[j])+.3,y(ye[i])-y(ye[i+1])+.3);
        }
        ctx.font='13px sans-serif';ctx.fillStyle='#53636F';ctx.textAlign='center';
        for(let i=0;i<=4;i++){const v=xe[0]+(xe.at(-1)-xe[0])*i/4;ctx.fillText(fmt(v),x(v),t+H+18);}
        ctx.textAlign='right';for(let i=0;i<=4;i++){const v=ye[0]+(ye.at(-1)-ye[0])*i/4;ctx.fillText(fmt(v),l-7,y(v)+4);}
        ctx.textAlign='center';ctx.fillText((window.RFLanguage?.t('時間（秒）') ?? '時間（秒）'),l+W/2,t+H+36);ctx.save();ctx.translate(13,t+H/2);ctx.rotate(-Math.PI/2);ctx.fillText((window.RFLanguage?.t('頻率（Hz）') ?? '頻率（Hz）'),0,0);ctx.restore();
        palette.forEach((c,i)=>{ctx.fillStyle=c;ctx.fillRect(l+i*26,canvas.height-16,26,10);});
        ctx.fillStyle='#53636F';ctx.textAlign='left';ctx.fillText((window.RFLanguage?.t(`功率 0 – ${fmt(hi)}；灰色＝缺失`) ?? `功率 0 – ${fmt(hi)}；灰色＝缺失`),l+165,canvas.height-7);
        box.append(canvas);
    }
    function displaySelected() {
        const s=series[Number($('w8-joint').value)];
        for(const [key,id,unit] of fields){const v=s?.statistics[key];$('w8-'+id).textContent=finite(v)?fmt(v)+unit:'--';}
        lineChart('w8-angle',s?.samples??[],'angle_deg','角度（°）','尚無關節角度資料');
        lineChart('w8-velocity',s?.samples??[],'velocity_deg_s','角速度（°/s）','尚無角速度資料');
        waveletChart(s?.wavelet??null);
        $('angle-definition').textContent = s ? '角度定義 ' + s.angle_definition : '無角度序列或小波資料';
        const st = s?.statistics;
        const speed = x => finite(x) ? fmt(x)+'°/s' : '—';
        $('speed-info').textContent = st ? '平均絕對角速度 '+speed(st.mean_abs_angular_velocity_deg_s)+
            ' · 最大絕對角速度 '+speed(st.max_abs_angular_velocity_deg_s)+' · 有效配對 '+(st.n_valid_velocities ?? '—') : '';
        if (st && !s.wavelet) $('w8-wavelet').textContent = '連續有效資料不足，無法估計此頻帶的小波功率。';
    }
    function render(payload) {
        series=normalize(payload);const select=$('w8-joint');select.replaceChildren();
        if(!series.length){const o=document.createElement('option');o.textContent='尚無資料';select.append(o);select.disabled=true;$('w8-status').textContent='這筆紀錄沒有可用的角度資料。';}
        else{series.forEach((s,i)=>{const o=document.createElement('option');o.value=String(i);o.textContent=`${jointNames[s.joint]}（${s.coordinate_system.toUpperCase()}）`;select.append(o);});select.disabled=false;select.value='0';$('w8-status').textContent='左右手肘與上臂分開計算。休息、暫停或缺失的影格不跨段計算角速度。';}
        $('w8-csv').disabled=!series.length;$('w8-pdf').disabled=!series.length;displaySelected();return series.length;
    }
    let report = null;
    function renderReport(data) {
        report = data;
        render(data.analysis);
        $('report-version').textContent = '分析版本 ' + (data.analysis_version ?? 'unknown') +
            ' · 評分版本 ' + (data.scoring_version ?? 'unknown') +
            ' · 座標 ' + (data.analysis?.coordinate_system ?? 'unknown') +
            ' · 目標 ' + (data.target_sets ?? '—') + ' 組 × ' + (data.target_reps ?? '—') +
            ' 下 · 休息 ' + (data.rest_seconds ?? '—') + ' 秒';
        $('summary-csv').disabled = false;
        $('reps-csv').disabled = !data.reps?.length;
        $('wavelet-csv').disabled = !series.some(s => s.wavelet);
        $('wavelet-csv').textContent = $('wavelet-csv').disabled ? '小波 CSV（無資料）' : '下載小波 CSV';
        $('w8-pdf').disabled = false;
    }

    function download(id, name, build) {
        $(id).addEventListener('click', () => {
            if (!report || $(id).disabled) return;
            const text = build();
            if (!text) return;
            saveFile(name, new Blob([text], {type:'text/csv;charset=utf-8'}));
        });
    }

    function saveFile(name, blob) {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'reverse-fly-' + name + '.csv';
        document.body.append(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    function preparePrint() {
        const box = $('print-joints');
        box.replaceChildren();
        if (!report) return;
        if (!series.length) box.textContent = '本筆紀錄無角度、角速度或小波資料。';
        for (const s of series) {
            const page = document.createElement('section');
            function item(tag, text) {
                const el = document.createElement(tag);
                el.textContent = text;
                page.append(el);
                return el;
            }
            item('h2', jointNames[s.joint] + ' · ' + s.coordinate_system);
            item('p', '分析版本 ' + (report.analysis_version ?? 'unknown') + ' · ' + s.angle_definition);
            item('p', fields.map(([key,label,unit]) => label.toUpperCase() + ' ' +
                (finite(s.statistics[key]) ? fmt(s.statistics[key])+unit : '—')).join(' ｜ '));
            item('h3','關節角度');
            lineChart(item('div',''),s.samples,'angle_deg','角度（°）','無角度資料');
            item('h3','角速度');
            lineChart(item('div',''),s.samples,'velocity_deg_s','角速度（°/s）','無角速度資料');
            item('h3','小波功率');
            waveletChart(s.wavelet,item('div',''));
            box.append(page);
        }
    }

    $('w8-joint').addEventListener('change',displaySelected);
    download('summary-csv','summary',() => summaryCSV(report));
    $('reps-csv').addEventListener('click', async () => {
        const button = $('reps-csv');
        if (button.disabled || !report?.session_id) return;
        button.disabled = true;
        try {
            const response = await fetch('/api/history/' + report.session_id + '/reps.csv', {cache:'no-store'});
            if (!response.ok || !response.headers.get('content-type')?.startsWith('text/csv'))
                throw new Error('下載失敗');
            saveFile('reps', await response.blob());
        } catch {
            $('w8-status').textContent = '無法下載逐次明細，請確認登入狀態後再試。';
        } finally {
            button.disabled = false;
        }
    });
    download('wavelet-csv','wavelet',() => waveletCSV(series));
    download('w8-csv','w8-angles',() => anglesCSV(series));
    window.addEventListener('beforeprint',preparePrint);
    window.addEventListener('afterprint',() => $('print-joints').replaceChildren());
    $('w8-pdf').addEventListener('click',() => { if (report) window.print(); });
    window.ReverseFlyW8 = Object.freeze({renderReport});
    render(null);
})();
