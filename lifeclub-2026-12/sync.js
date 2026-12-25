/* Shared plan only. No account data, cookies, or LIFE OS requests. */
(function(){
  const localHost = ['127.0.0.1','localhost'].includes(location.hostname);
  const api = localHost ? 'http://127.0.0.1:18642/api/lifeclub-2026-12' :
    'https://lifeclub.137-22-146-109.sslip.io/api/lifeclub-2026-12';
  const key='lifeclub-shared-sync-v4';
  const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
  const equal=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
  const clone=x=>JSON.parse(JSON.stringify(x));
  const shared=()=>clone({sat:state.sat,sun:state.sun,times:state.times,durations:state.durations||{}});
  const defaults=()=>{const p=initial();return {sat:p.sat,sun:p.sun,times:p.times,durations:p.durations||{}}};
  let cache={};try{cache=JSON.parse(localStorage.getItem(key))||{}}catch{}
  let base=cache.base||null, revision=Number.isInteger(cache.revision)?cache.revision:null;
  let previous=shared(), dirty=!!cache.pending, busy=false, applying=false, conflict=null, localDraft=cache.localDraft||null;
  const legacy=revision===null&&!equal(previous,defaults())?clone(previous):null;
  const status=document.getElementById('sync-status');
  const box=document.getElementById('sync-actions');
  const persist=()=>{try{localStorage.setItem(key,JSON.stringify({base,revision,pending:dirty,conflict,localDraft}));}catch{}};
  function show(text,tone='neutral'){status.textContent=text;status.dataset.tone=tone;document.getElementById('saved').textContent=text}
  function apply(p){
    if(equal(shared(),p)){previous=shared();return;}
    applying=true; state.sat=clone(p.sat);state.sun=clone(p.sun);state.times=clone(p.times);state.durations=clone(p.durations||{});
    previous=shared();render();applying=false;
  }
  function acknowledge(r){base=clone(r.plan);revision=r.revision;persist()}
  function actions(label,items){
    box.replaceChildren();if(!label){box.hidden=true;return}
    const p=document.createElement('p');p.textContent=label;box.append(p);
    for(const [text,fn] of items){const b=document.createElement('button');b.type='button';b.className='btn';b.textContent=text;b.addEventListener('click',fn);box.append(b)}
    box.hidden=false;
  }
  function setConflict(r){
    conflict=r;dirty=true;persist();show('Конфликт изменений · сохранено на устройстве','warn');
    actions('Другой участник изменил те же элементы. Выберите вариант для конфликтующих полей; остальные изменения объединятся.',
      [['Принять общий вариант',()=>resolveConflict(false)],
       ['Сохранить мой вариант',()=>resolveConflict(true)]]);
  }
  function resolveConflict(preferLocal){
    if(!confirm(preferLocal?'Применить ваш вариант только к конфликтующим полям?':'Принять общий вариант только для конфликтующих полей?'))return;
    const remote=conflict, mine=shared();let next;
    try{next=delta(base,mine,remote.plan,preferLocal?'local':'remote')}
    catch{show('Конфликт времени · исправьте время или примите общий план','warn');if(!preferLocal&&confirm('Принять весь общий план?'))next=remote.plan;else return}
    acknowledge(remote);conflict=null;dirty=!equal(next,base);apply(next);persist();actions();tick()
  }
  async function fetchPlan(method='GET',body){
    const c=new AbortController(),timeout=setTimeout(()=>c.abort(),8000);
    try{const res=await fetch(api,{method,signal:c.signal,credentials:'omit',cache:'no-store',...(body?{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});
      if(!res.ok&&res.status!==409)throw new Error('HTTP '+res.status);
      const data=await res.json();if(!Number.isInteger(data.revision)||!data.plan||!Array.isArray(data.plan.sat)||!Array.isArray(data.plan.sun))throw new Error('invalid response');
      data.plan.durations ||= {};
      return {data,status:res.status}
    }finally{clearTimeout(timeout)}
  }
  function isEditing(){return !!document.querySelector('.picker')||!!dragId||!!pointerDrag||!!hold||!!document.querySelector('.duration-dialog[open]')||document.activeElement?.matches('[data-time], [data-duration],#search')}
  function delta(from,to,remote,preference){
    const choose=(b,c,w)=>{if(equal(w,b))return c;if(equal(c,b)||equal(c,w))return w;if(preference==='local')return w;if(preference==='remote')return c;throw new Error('conflict')};
    const next=clone(remote);
    for(const d of ['sat','sun']){
      if(d==='sun'){const group=(p,food)=>p.sun.find(i=>(byId[i.id]?.cat==='Еда')===food);next.sun=[choose(group(from,false),group(remote,false),group(to,false)),choose(group(from,true),group(remote,true),group(to,true))].filter(Boolean);for(const k of ['start','end'])next.times.sun[k]=choose(from.times.sun[k],remote.times.sun[k],to.times.sun[k]);if(next.times.sun.start>=next.times.sun.end)throw Error('conflict');continue}
      const [b,c,w]=[from[d],remote[d],to[d]].map(a=>new Map(a.map(x=>[x.id,x.dur])));
      const merged=new Map();
      for(const id of new Set([...b.keys(),...c.keys(),...w.keys()])){
        const v=choose(b.get(id),c.get(id),w.get(id));if(v!==undefined)merged.set(id,v)
      }
      const common=new Set([...b.keys()].filter(id=>c.has(id)&&w.has(id)&&merged.has(id)));
      const order=(a,ids)=>a.map(x=>x.id).filter(id=>ids.has(id));
      const bo=order(from[d],common),co=order(remote[d],common),wo=order(to[d],common);
      const chosen=choose(bo,co,wo),primary=!equal(chosen,bo)&&equal(chosen,wo)?to[d]:remote[d];
      const secondary=primary===to[d]?remote[d]:to[d],result=order(primary,merged),seq=order(secondary,merged);
      for(const [i,id] of seq.entries())if(!result.includes(id)){
        const prev=seq.slice(0,i).reverse().find(x=>result.includes(x)),after=seq.slice(i+1).find(x=>result.includes(x));
        result.splice(prev?result.indexOf(prev)+1:after?result.indexOf(after):result.length,0,id)
      }
      next[d]=result.map(id=>({id,dur:merged.get(id)}));
      for(const k of ['start','end'])next.times[d][k]=choose(from.times[d][k],remote.times[d][k],to.times[d][k]);
      if(next.times[d].start>=next.times[d].end)throw new Error('conflict')
    }next.durations={};const maps=[from,remote,to].map(p=>p.durations||{});for(const k of new Set(maps.flatMap(m=>Object.keys(m)))){const v=choose(...maps.map(m=>m[k]));if(v!==undefined)next.durations[k]=v}return next
  }
  function offerDraft(){
    if(!localDraft)return;
    actions('Найден ранее сохранённый локальный план.',[
      ['Перенести мой план',()=>{if(!confirm('Перенести локальный план в общий?'))return;const draft=localDraft;localDraft=null;apply(draft);dirty=!equal(draft,base);persist();actions();tick()}],
      ['Оставить общий',()=>{localDraft=null;persist();actions()}]]);
  }
  async function tick(){
    if(busy||conflict)return;
    busy=true;
    try{
      if(revision===null){
        const {data}=await fetchPlan();if(isEditing())return;const mine=shared();acknowledge(data);
        if(legacy||dirty){
          // A v3 local-only draft requires explicit import; don't silently replace shared edits.
          localDraft=clone(mine);dirty=false;persist();apply(data.plan);offerDraft();
        }else apply(data.plan);
      }else if(dirty){
        const sent=shared(), sentRev=revision;
        show('Сохранение общего плана…');
        const {data,status:code}=await fetchPlan('PUT',{revision:sentRev,plan:sent});
        if(code===409){setConflict(data);return}
        const now=shared();let next;
        try{next=equal(sent,now)?data.plan:delta(sent,now,data.plan)}catch{base=clone(sent);revision=data.revision;setConflict(data);return}
        acknowledge(data);dirty=!equal(next,data.plan);apply(next);persist();
      }else if(!isEditing()){
        const {data}=await fetchPlan();
        if(!dirty&&data.revision!==revision&&!isEditing()){acknowledge(data);apply(data.plan)}
      }
      show(dirty?'Ожидает отправки':'Общий план синхронизирован',dirty?'warn':'ok');
    }catch(e){show(dirty?'Нет связи · изменения сохранены локально':'Сервер недоступен · локальный план','warn');}
    finally{busy=false}
  }
  // Existing render() calls save() after every action; distinguish shared data from local filters.
  const originalSave=save;
  save=function(){originalSave();if(applying)return;const now=shared();if(!equal(now,previous)){previous=now;dirty=true;persist();show('Изменения ожидают отправки','warn');if(!busy&&!conflict)tick()}};
  if(cache.conflict&&base&&revision!==null)setConflict(cache.conflict);
  else {offerDraft();show('Подключение к общему плану…');tick()}
  setInterval(tick,2500);window.addEventListener('online',tick);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)tick()});
})();
