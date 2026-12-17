// Server-rendered forms remain usable without JavaScript.
const welcome = document.querySelector('.welcome-note');
if (welcome) {
  welcome.querySelector('button').addEventListener('click', () => welcome.remove());
  window.addEventListener('pageshow', event => { if (event.persisted) welcome.remove(); });
}
const toast = document.querySelector('#feedback');
let toastTimer;
function announce(message, compare=false) {
  toast.textContent = message;
  if (compare) {
    const link = document.createElement('a');
    link.href = '/compare';
    link.textContent = 'View comparison';
    toast.append(' ',link);
  }
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(()=>toast.hidden=true,4500);
}
function drawCompare(ids) {
  document.querySelectorAll('[data-count]').forEach(n=>n.textContent=ids.length?' ('+ids.length+')':'');
  document.querySelectorAll('[data-action="compare"]').forEach(f=>{
    const selected = ids.includes(Number(f.dataset.id));
    f.elements.namedItem('action').value=selected?'remove':'add';
    f.querySelector('button').setAttribute('aria-pressed',selected);
    f.querySelector('button span').textContent=selected?'Remove':'Compare';
  });
}
function drawSave(id,saved) {
  document.querySelectorAll('[data-action="save"]').forEach(f=>{
    if (f.dataset.id!==id) return;
    f.elements.namedItem('remove').value=saved?'1':'';
    const btn=f.querySelector('button');
    btn.title=saved?'Remove saved home':'Save home';
    btn.setAttribute('aria-label',btn.title);
    btn.setAttribute('aria-pressed',saved);
    if (btn.querySelector('span')) btn.querySelector('span').textContent=btn.title;
    const grid=document.querySelector('#saved + .grid');
    const source=f.closest('.pgcard');
    if (saved && grid && source && !grid.querySelector('[data-home-id="'+id+'"]')) {
      if (!grid.querySelector('.pgcard')) grid.replaceChildren();
      const card=source.cloneNode(true);
      // A save action is still busy on the source card until this render completes.
      card.querySelectorAll('form[aria-busy]').forEach(form=>{
        form.removeAttribute('aria-busy');
        form.querySelector('button').disabled=false;
      });
      grid.append(card);
    }
    if (!saved && f.closest('[data-saved]')) {
      const section=f.closest('[data-saved]');
      source.remove();
      if (!section.querySelector('.pgcard')) section.remove();
    }
    if (!saved && f.closest('#saved + .grid')) {
      f.closest('article').remove();
      if (!grid.children.length) grid.textContent='Save a home from Explore to keep it here.';
    }
  });
  const count=document.querySelector('.task-links a[href="#saved"] b');
  if(count)count.textContent=document.querySelectorAll('#saved + .grid .pgcard').length;
}
let queue=Promise.resolve();
let selectionRevision=0;
document.addEventListener('submit',event=>{
  const form=event.target;
  const action=form.dataset.action;
  if (!action) return;
  event.preventDefault();
  const button=form.querySelector('button');
  if (button.disabled) return;
  selectionRevision++;
  button.disabled=true;
  form.setAttribute('aria-busy','true');
  queue=queue.then(async()=>{
    const response=await fetch(form.getAttribute('action'),{method:'POST',headers:{'X-Nestly-Action':action},body:new FormData(form)});
    if(response.redirected){location.href=response.url;return;}
    if (!response.ok && !response.headers.get('Content-Type')?.includes('application/json')){
      announce(response.status===409?'This offer changed. Reopen the listing to review availability.':'Could not update this selection. Refresh and try again.');
      return;
    }
    const result=await response.json();
    if(!response.ok){announce(result.error || 'Unable to update this selection.',action==='compare');return;}
    if(action==='compare'){
      drawCompare(result.ids);
      announce(result.ids.includes(+form.dataset.id)?'Added to comparison.':'Removed from comparison.',true);
    } else {
      drawSave(form.dataset.id,result.saved);
      announce(result.saved?'Saved to your PGs.':'Removed from saved homes.');
    }
  }).catch(()=>announce('Could not save your changes. Check your connection and try again.'))
    .finally(()=>{button.disabled=false;form.removeAttribute('aria-busy');});
});
window.addEventListener('pageshow',async event=>{
  if(!event.persisted || !document.querySelector('[data-action]')) return;
  const revision=selectionRevision;
  try {
    const r=await fetch('/selections',{cache:'no-store'});
    if(!r.ok) return;
    const state=await r.json();
    if(state.user!==document.body.dataset.user){location.reload();return;}
    if(revision!==selectionRevision)return;
    drawCompare(state.compare);
    document.querySelectorAll('[data-action="save"]').forEach(f=>drawSave(f.dataset.id,state.saved.includes(+f.dataset.id)));
  } catch {announce('Reconnect to update your saved homes.');}
});
const viewer=document.querySelector('#viewer');
const photos=Array.from(new Set([...document.querySelectorAll('[data-photo]')].map(n=>n.dataset.photo)));
let current=0;
function showPhoto(n){
  current=(n+photos.length)%photos.length;
  const image=new Image();
  viewer.querySelector('.viewer-content').replaceChildren(image);
  image.src=photos[current];
  image.alt=document.querySelector('h1').textContent.trim()+' · Photo '+(current+1);
  viewer.querySelector('span').textContent=(current+1)+' of '+photos.length;
  viewer.querySelectorAll('[data-step]').forEach(b=>b.disabled=photos.length<2);
  if(!viewer.open) viewer.showModal();
}
document.addEventListener('click',e=>{
  const trigger=e.target.closest('[data-photo]');
  if(trigger)showPhoto(photos.indexOf(trigger.dataset.photo));
  if(e.target.closest('.close-photo')||e.target===viewer)viewer.close();
  if(e.target.dataset.step)showPhoto(current+Number(e.target.dataset.step));
  const intent=e.target.closest('[data-intent]')?.dataset.intent;
  if(intent){
    const date=document.querySelector('#enquiry [name="visit"]');
    if(date){
      date.required=intent==='visit';
      const slot=date.form.elements.slot;
      if(slot){
        slot.required=date.required;
        date.form.elements.question.required=!date.required;
        if(!date.required)slot.value='';
      }
      document.getElementById('visit-title').textContent=date.required?'Request a visit on':'Request a visit on (optional)';
      if(date.required)date.focus(); else date.value='';
    }
  }
});
viewer.addEventListener('keydown',e=>{
  if(e.key==='ArrowLeft')showPhoto(current-1);
  if(e.key==='ArrowRight')showPhoto(current+1);
});
document.querySelectorAll('.choose-bed').forEach(f=>{
  function selectBed(){
    const bed=f.querySelector('input[type=radio]:checked');
    if(!bed)return;
    const date=f.elements.move_in;
    date.min=bed.dataset.start;
    if(!date.value || date.value<date.min) date.value=date.min;
  }
  if (document.body.hasAttribute('data-catalogue')) {
    function syncRoom(){
      const room=f.elements.room.value;
      const prompt=document.querySelector('#enquiry select[name=unit]');
      if(prompt) prompt.value=room;
      for(const link of document.querySelectorAll('.account a[href*="resume=rooms"],.back[href*="/pg/"]')){
        const url=new URL(link.href);
        url.searchParams.set('unit',room);
        url.searchParams.set('move_in',f.elements.move_in.value);
        link.href=url;
      }
    }
    f.addEventListener('change',()=>{selectBed();syncRoom();});
  } else f.addEventListener('change',selectBed);
  selectBed();
});
const reviews=document.querySelector('#review-list');
if(reviews){
  const originals=[...reviews.children];
  const order=document.querySelector('#review-order'), stars=document.querySelector('#review-filter');
  const toggle=document.querySelector('#all-reviews');
  let expanded=false;
  function render(){
    const rows=originals.filter(r=>!stars.value || (stars.value==='deposit'?r.dataset.dispute==='1':r.dataset.stars===stars.value));
    if(order.value!=='recent')rows.sort((a,b)=>(a.dataset.stars-b.dataset.stars)*(order.value==='low'?1:-1));
    const shown=expanded ? rows.length : Math.min(3, rows.length);
    rows.forEach((r,i)=>{ r.hidden=i>=shown; });
    reviews.replaceChildren(...rows);
    toggle.hidden=rows.length<=3;
    toggle.textContent=expanded?'Show fewer reviews':'See all '+rows.length+' reviews';
    toggle.setAttribute('aria-expanded',String(expanded));
    document.querySelector('#review-result').textContent=rows.length?'Showing '+shown+' of '+rows.length:'No matching reviews. Try all ratings.';
  }
  toggle.addEventListener('click',()=>{
    expanded=!expanded;
    render();
    if (!expanded) reviews.scrollIntoView({block:'start'});
    const target=reviews.children[expanded?3:0];
    target.tabIndex=-1;
    target.focus({preventScroll:true});
  });
  for(const field of [order,stars]) field.addEventListener('change',()=>{expanded=false; render();});
  render();
}
document.querySelectorAll('.star-picker').forEach(picker=>{
  function paint(){
    const value=Number(picker.querySelector(':checked')?.value||0);
    picker.querySelectorAll('label').forEach((label,i)=>label.classList.toggle('lit',i<value));
  }
  paint();picker.addEventListener('change',paint);
});
document.querySelectorAll('.filterstrip input[name=bookable],.filterstrip input[name=available]').forEach(input=>{
  input.addEventListener('change',()=>input.form.requestSubmit());
});
document.querySelectorAll('.mod button').forEach(button=>{
  button.addEventListener('click',e=>{
    if(['inactive','rejected','hide photo','deactivate listing'].includes(button.value)||button.textContent.includes('Deactivate account')){
      if(!confirm(button.textContent.trim()+'? This changes access or visibility.'))e.preventDefault();
    }
  });
});
document.querySelectorAll('[data-open]').forEach(link=>link.addEventListener('click',()=>{
  const target=document.getElementById(link.dataset.open);
  if(target)target.open=true;
}));
const visitForm=document.querySelector('#enquiry form');
if(visitForm?.elements.slot){
  const {visit,slot,question}=visitForm.elements;
  visit.addEventListener('change',()=>{
    slot.required=!!visit.value;
    question.required=!visit.value;
    if(!visit.value)slot.value='';
  });
  slot.addEventListener('change',()=>{if(slot.value)visit.required=true;});
}
if(document.querySelector('.explore')){
  try {sessionStorage.setItem('nestly-results',location.href);}catch{}
}
const back=document.querySelector('[data-back]');
if(back && document.referrer && new URL(document.referrer).origin===location.origin && new URL(document.referrer).pathname==='/explore'){
  back.href=document.referrer;
  back.addEventListener('click',event=>{
    let results;
    try {results=sessionStorage.getItem('nestly-results');}catch{return;}
    if(!event.ctrlKey && !event.metaKey && !event.shiftKey && history.length>1 && results===document.referrer){
      event.preventDefault();
      history.back();
    }
  });
}
document.querySelectorAll('.anchors a').forEach(a=>a.addEventListener('click',()=>{
  document.querySelectorAll('.anchors a').forEach(other=>other.toggleAttribute('data-active',other===a));
}));

const moveDate = document.querySelector('#panel-date');
if (moveDate) {
  const links = document.querySelectorAll('.price-panel a[href*="/rooms"], .phone-book a.button, .room-teaser a, .account a[href*="resume=rooms"]');
  function syncDate() {
    document.querySelectorAll('.listing input[type=hidden][name=move_in]').forEach(input=>input.value=moveDate.value);
    for (const link of links) {
      const url = new URL(link.href);
      if (moveDate.value) url.searchParams.set('move_in', moveDate.value);
      else url.searchParams.delete('move_in');
      link.href = url;
    }
  }
  moveDate.addEventListener('input', syncDate);
  for (const link of links) link.addEventListener('click', event => {
    if (!moveDate.reportValidity()) event.preventDefault();
  });
  syncDate();
}
const stayStatus = document.querySelector('#write [name=residency_status]');
if (stayStatus) {
  const refund = document.querySelector('#write [name=refund]');
  const updateRefund = () => {
    const current = stayStatus.value === 'currently';
    for (const option of refund.options) option.disabled = current !== (option.value === 'Still resident');
    if (current) refund.value = 'Still resident';
    else if (refund.value === 'Still resident') refund.value = '';
    refund.required = true;
  };
  const linkedStay = document.querySelector('#write [name=stay]');
  if (linkedStay) {
    const syncStatus = () => {
      stayStatus.value = linkedStay.selectedOptions[0].dataset.stay;
      for (const option of stayStatus.options) option.disabled = !option.selected;
      updateRefund();
    };
    linkedStay.addEventListener('change', syncStatus);
    syncStatus();
  }
  stayStatus.addEventListener('change', updateRefund);
  updateRefund();
}
document.addEventListener('click', event => {
  const toggle = event.target.closest('.read-rest');
  if (!toggle) return;
  const rest = toggle.previousElementSibling;
  rest.hidden = !rest.hidden;
  rest.previousElementSibling.hidden = !rest.hidden;
  toggle.setAttribute('aria-expanded', String(!rest.hidden));
  toggle.textContent = rest.hidden ? 'Read more' : 'Show less';
});
