/* Profile settings v2 */
(() => {
    'use strict';
    const $ = id => document.getElementById(id);
    const trigger=$('home-profile-trigger'), dialog=$('home-profile-dialog'), api=window.ReverseFlyAPI;
    const nameForm=$('profile-name-form'), passwordForm=$('profile-password-form');
    const username=$('profile-username'), name=$('profile-name'), identityPassword=$('profile-identity-password');
    const current=$('profile-current-password'), next=$('profile-new-password'), confirm=$('profile-confirm-password');
    const language=$('profile-language');
    let sequence=0,busy=false,loaded=false,originalUsername='';
    const all=[username,name,identityPassword,current,next,confirm];
    const len=s=>Array.from(s).length;
    function mark(el, invalid) { el.setAttribute('aria-invalid',String(invalid)); return !invalid; }
    function resetMarks() { all.forEach(el=>el.removeAttribute('aria-invalid')); $('profile-password-rule').classList.remove('invalid'); $('profile-confirm-rule').classList.remove('invalid'); }
    function note(message='',error=false) { const el=$('home-profile-note'); el.textContent=message; el.dataset.error=String(error); el.hidden=!message; }
    function controls() { $('profile-name-fields').disabled=!loaded||busy; $('profile-password-fields').disabled=!loaded||busy; $('home-profile-close').disabled=busy; language.disabled=busy; }
    async function request(path,method,data) {
        const response=await fetch(path,{method,credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json','Content-Type':'application/json','X-Profile-Request':'1'},...(data?{body:JSON.stringify(data)}:{})});
        let result; try { result=await response.json(); } catch { throw new Error('後端尚未提供有效回應'); }
        if(!response.ok){const e=new Error(typeof result.detail==='string'?result.detail:'操作失敗，請稍後再試');e.status=response.status;throw e;} return result;
    }
    function showName(profile,edited=false) {
        if(!profile||typeof profile.username!=='string'||typeof profile.display_name!=='string')throw new Error('無法取得帳號資料');
        username.value=originalUsername=profile.username;name.value=profile.display_name;
        if(edited){$('username').dataset.profileEdited='true';$('username').textContent=profile.display_name;$('header-username').textContent=profile.display_name;sessionStorage.setItem('rf_username',profile.username);}
    }
    function failure(error) { if(error.status===401)loaded=false; note(error.message||'操作失敗，請稍後再試',true); }
    function validateIdentity(force=false) {
        const u=mark(username,!/^[a-z0-9_]{4,30}$/.test(username.value));
        const n=mark(name,!name.value.trim()||len(name.value.trim())>40);
        const needed=username.value!==originalUsername;identityPassword.required=needed;
        const p=force||identityPassword.value?mark(identityPassword,needed&&(!identityPassword.value||len(identityPassword.value)>1024)):!needed;
        return u&&n&&p;
    }
    function validatePassword(force=false) {
        const a=force||current.value||current.hasAttribute('aria-invalid')?mark(current,!current.value||len(current.value)>1024):false;
        const bad=len(next.value)<12||len(next.value)>1024||next.value===current.value;
        const b=force||next.value||next.hasAttribute('aria-invalid')?mark(next,bad):false;
        const mismatch=!confirm.value||confirm.value!==next.value||bad;
        const c=force||confirm.value||confirm.hasAttribute('aria-invalid')?mark(confirm,mismatch):false;
        $('profile-password-rule').classList.toggle('invalid',next.getAttribute('aria-invalid')==='true');
        $('profile-confirm-rule').classList.toggle('invalid',confirm.getAttribute('aria-invalid')==='true');
        return a&&b&&c;
    }
    [username,name,identityPassword].forEach(el=>{el.addEventListener('input',()=>validateIdentity());el.addEventListener('blur',()=>validateIdentity());});
    [current,next,confirm].forEach(el=>{el.addEventListener('input',()=>validatePassword());el.addEventListener('blur',()=>{el.setAttribute('aria-invalid','false');validatePassword();});});
    function relogin() {loaded=false;nameForm.reset();passwordForm.reset();sessionStorage.removeItem('rf_username');window.location.replace(api.pageURL('login'));}
    trigger.addEventListener('click',async()=>{
        const token=++sequence;loaded=false;controls();nameForm.reset();passwordForm.reset();resetMarks();note('正在載入個人資料。');
        language.value=window.RFLanguage?.get()||'zh-Hant';if(!dialog.open)dialog.showModal();
        if(api.DEMO_MODE){note('展示模式不會修改真實帳號資料。');return;}
        try{const result=await request('/my/profile','GET');if(token!==sequence||!dialog.open)return;showName(result);loaded=true;note();}
        catch(error){if(token===sequence&&dialog.open)failure(error);}finally{if(token===sequence)controls();}
    });
    nameForm.addEventListener('submit',async event=>{
        event.preventDefault();if(!loaded||busy)return;
        if(!validateIdentity(true)){note('請確認紅色欄位的輸入內容。',true);return;}
        busy=true;controls();note();
        try{const result=await request('/my/profile/identity','PATCH',{username:username.value,display_name:name.value.trim(),current_password:identityPassword.value});if(result.relogin_required){relogin();return;}showName(result,true);note('帳號與名字已儲存！');}
        catch(error){if(error.status===409)mark(username,true);if(error.message==='目前密碼不正確')mark(identityPassword,true);failure(error);}
        finally{identityPassword.value='';busy=false;controls();}
    });
    passwordForm.addEventListener('submit',async event=>{
        event.preventDefault();if(!loaded||busy)return;
        if(!validatePassword(true)){note('請確認紅色欄位的輸入內容。',true);return;}
        busy=true;controls();note();
        try{await request('/my/profile/password','POST',{current_password:current.value,new_password:next.value});relogin();}
        catch(error){if(error.message==='目前密碼不正確')mark(current,true);if(error.message.includes('新密碼'))mark(next,true);failure(error);}
        finally{passwordForm.reset();busy=false;controls();}
    });
    language.addEventListener('change',()=>{if(window.RFLanguage)window.RFLanguage.set(language.value);});
    $('home-profile-close').addEventListener('click',()=>{if(!busy)dialog.close();});
    dialog.addEventListener('cancel',event=>{if(busy)event.preventDefault();});
    dialog.addEventListener('close',()=>{++sequence;loaded=false;nameForm.reset();passwordForm.reset();resetMarks();note();controls();trigger.focus();});
})();
