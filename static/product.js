// Server-rendered forms remain usable without JavaScript.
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
    const result=await response.json();
    if(!response.ok){announce(result.error || 'Unable to update this selection.',action==='compare');return;}
    if(action==='compare'){
      drawCompare(result.ids);
      announce(result.ids.includes(+form.dataset.id)?'Added to comparison.':'Removed from comparison.',true);
    } else {
      drawSave(form.dataset.id,result.saved);
      announce(result.saved?'Saved to your dashboard.':'Removed from saved homes.');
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
  if(e.target.dataset.intent){
    const date=document.querySelector('#enquiry [name="visit"]');
    if(date){
      date.required=e.target.dataset.intent==='visit';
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
  f.addEventListener('change',selectBed);
  selectBed();
});
const reviews=document.querySelector('#review-list');
if(reviews){
  const originals=[...reviews.children];
  const order=document.querySelector('#review-order'), stars=document.querySelector('#review-filter');
  function render(){
    const rows=originals.filter(r=>!stars.value || (stars.value==='deposit'?r.dataset.dispute==='1':r.dataset.stars===stars.value));
    if(order.value!=='recent')rows.sort((a,b)=>(a.dataset.stars-b.dataset.stars)*(order.value==='low'?1:-1));
    reviews.replaceChildren(...rows);
    document.querySelector('#review-result').textContent=rows.length?'Showing '+rows.length+' of '+originals.length:'No matching feedback. Choose all ratings to reset.';
  }
  order.addEventListener('change',render);stars.addEventListener('change',render);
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
const back=document.querySelector('[data-back]');
if(back && document.referrer && new URL(document.referrer).origin===location.origin && new URL(document.referrer).pathname==='/explore'){
  back.href=document.referrer;
}
document.querySelectorAll('.anchors a').forEach(a=>a.addEventListener('click',()=>{
  document.querySelectorAll('.anchors a').forEach(other=>other.toggleAttribute('data-active',other===a));
}));

const moveDate = document.querySelector('#panel-date');
if (moveDate) {
  const links = document.querySelectorAll('.price-panel a.button, .phone-book a.button');
  function syncDate() {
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
