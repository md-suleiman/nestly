// The header keeps its space in the document. Ignore small reversals and
// rubber-band scrolling at either edge of the mobile viewport.
const masthead = document.querySelector('body > header');
if (masthead) {
  const position = () => Math.max(0, Math.min(scrollY, document.documentElement.scrollHeight - innerHeight));
  let anchor = position();
  const reveal = () => {
    anchor = position();
    masthead.classList.remove('is-away');
  };
  function updateHeader() {
    const y = position();
    masthead.classList.toggle('is-scrolled', y > 1);
    if (y <= masthead.offsetHeight || masthead.querySelector(':focus-visible') ||
        masthead.querySelector('details[open]')) {
      reveal();
      return;
    }
    if (document.querySelector('.filter-panel[open]')) {
      anchor = y;
      return;
    }
    const delta = y - anchor;
    if (delta > 14 || delta < -6) {
      masthead.classList.toggle('is-away', delta > 0);
      anchor = y;
    }
  }
  masthead.addEventListener('focusin', reveal);
  window.addEventListener('pageshow', reveal);
  window.addEventListener('scroll', updateHeader, {passive:true});
}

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
function showActivity(visible) {
  const link=document.querySelector('.activity-link');
  if(link) link.hidden=!visible;
}
function drawCompare(ids) {
  document.querySelectorAll('[data-count]').forEach(n=>n.textContent=ids.length||'');
  document.querySelectorAll('[data-action="compare"]').forEach(f=>{
    const selected = ids.includes(Number(f.dataset.id));
    f.elements.namedItem('action').value=selected?'remove':'add';
    f.querySelector('button').setAttribute('aria-pressed',selected);
    f.querySelector('button span').textContent=selected?'Compared':'Compare';
    f.querySelector('button').title=selected?'Remove from comparison':'Add to comparison';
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
      if (!grid.children.length) grid.textContent='Tap the heart on a listing to keep it here.';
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
      showActivity(result.activity);
      drawSave(form.dataset.id,result.saved);
      announce(result.saved?'Saved to your PGs.':'Removed from saved homes.');
    }
  }).catch(()=>announce('Could not save your changes. Check your connection and try again.'))
    .finally(()=>{button.disabled=false;form.removeAttribute('aria-busy');});
});
window.addEventListener('pageshow',async event=>{
  if(!event.persisted) return;
  document.querySelector('.account-menu')?.removeAttribute('open');
  const revision=selectionRevision;
  try {
    const r=await fetch('/selections',{cache:'no-store'});
    if(!r.ok) return;
    const state=await r.json();
    if(state.user!==document.body.dataset.user){location.reload();return;}
    if(revision!==selectionRevision)return;
    showActivity(state.activity);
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
const filters=document.querySelector('.filter-panel');
if(filters){
  const form=filters.closest('form');
  const trigger=filters.querySelector('summary');
  const sheet=filters.querySelector('.filter-body');
  const count=trigger.querySelector('[data-filter-count]');
  const fields=[...sheet.querySelectorAll('select,input')];
  function updateCount(){
    const total=fields.filter(el=>el.value && el.name!=='lon' &&
      (!el.matches('[type=checkbox],[type=radio]') || el.checked)).length;
    count.textContent=total || '';
    count.hidden=!total;
  }
  function fitPanel(){
    if(!filters.open || !form.classList.contains('home-search'))return;
    const gap=innerHeight-form.getBoundingClientRect().bottom-24;
    sheet.style.setProperty('--filter-height', Math.max(275,gap)+'px');
  }
  sheet.addEventListener('input',updateCount);
  sheet.addEventListener('change',updateCount);
  window.addEventListener('resize',fitPanel);
  updateCount();
  filters.querySelector('[data-reset-filters]').addEventListener('click',()=>{
    for(const control of fields){
      if(control.matches('[type=checkbox],[type=radio]'))control.checked=control.value==='';
      else control.value='';
    }
    if(form.elements.sort.value==='distance')form.elements.sort.value='';
    document.querySelector('#geostatus').textContent='';
    updateCount();
    sheet.scrollTop=0;
    sheet.querySelector('[name=rent]').focus({preventScroll:true});
  });
  const close=()=>{
    filters.open=false;
    trigger.focus({preventScroll:true});
    // Keep optional choices on Home until search. Explore reflects applied results.
    if(!form.classList.contains('home-search')){
      const q=form.elements.q.value;
      form.reset();
      form.elements.q.value=q;
    }
    document.querySelector('#geostatus').textContent='';
    updateCount();
  };
  filters.querySelector('[data-close-filters]').addEventListener('click',close);
  filters.addEventListener('toggle',()=>{
    if(!filters.open)return;
    fitPanel();
    sheet.querySelector('[data-close-filters]').focus({preventScroll:true});
  });
  form.addEventListener('invalid',()=>filters.open=true,true);
  document.addEventListener('click',e=>{
    if(filters.open && (e.target===filters || !form.contains(e.target))) close();
    if(filters.open && e.target.closest('.place-field'))filters.open=false;
  });
  document.addEventListener('keydown',e=>{
    if(!filters.open)return;
    if(e.key==='Escape'){ e.preventDefault();close(); }
    if(e.key!=='Tab')return;
    const controls=[...sheet.querySelectorAll('input:not([type=hidden]),select,button,a')].filter(el=>el.getClientRects().length);
    const edge=e.shiftKey?controls[0]:controls.at(-1);
    if(document.activeElement===edge){
      e.preventDefault();
      (e.shiftKey?controls.at(-1):controls[0]).focus();
    }
  });
  trigger.addEventListener('click',e=>{
    if(filters.open){ e.preventDefault();close(); }
  });
  form.addEventListener('submit',()=>{
    for(const control of form.elements){
      if(control.name && control.value==='' && control.name!=='sort')control.disabled=true;
    }
  });
  window.addEventListener('pageshow',event=>{
    updateCount();
    if(!event.persisted)return;
    filters.open=false;
    for(const control of form.elements)control.disabled=false;
  });
}

// Native overflow and links work without scripts. Buttons move only their own row.
document.querySelectorAll('.collection').forEach(section=>{
  const row=section.querySelector('.home-row');
  const controls=section.querySelector('.row-arrows');
  const [prev,next]=controls.querySelectorAll('button');
  function update(){
    const end=row.scrollWidth-row.clientWidth;
    controls.hidden=end<2;
    prev.setAttribute('aria-disabled',row.scrollLeft<2);
    next.setAttribute('aria-disabled',row.scrollLeft>=end-2);
  }
  controls.addEventListener('click',event=>{
    const btn=event.target.closest('[data-slide]');
    if(!btn || btn.getAttribute('aria-disabled')==='true')return;
    const step=row.children[1].offsetLeft-row.children[0].offsetLeft;
    row.scrollBy({left:Number(btn.dataset.slide)*step,behavior:'instant'});
    update();
  });
  row.addEventListener('scroll',update,{passive:true});
  new ResizeObserver(update).observe(row);
  update();
});

// Keep the server-rendered, same-origin return URL. Remember position, never a redirect.
if(document.querySelector('.explore,.discover')){
  const source=location.pathname+location.search;
  // History restoration can replay an unsubmitted form over different results.
  window.addEventListener('pageshow', event=>{
    if(event.persisted){
      const form=document.querySelector('.filters');
      form?.reset();
      form?.querySelector('.filter-body').dispatchEvent(new Event('change'));
    }
  });
  document.addEventListener('click',event=>{
    const card=event.target.closest('[data-home-id][id]');
    if(!card || !event.target.closest('a[href*="/pg/"]'))return;
    const row=card.closest('.home-row');
    const pos={source,id:card.id,y:card.getBoundingClientRect().top,left:row?.scrollLeft};
    try {sessionStorage.setItem('nestly-position',JSON.stringify(pos));}catch{}
  });
  window.addEventListener('pageshow',()=>{
    let pos;
    try {pos=JSON.parse(sessionStorage.getItem('nestly-position'));}catch{return;}
    if(!pos || pos.source!==source || location.hash!=='#'+pos.id)return;
    const card=document.getElementById(pos.id);
    if(!card)return;
    const row=card.closest('.home-row');
    if(row){
      row.scrollLeft=pos.left||0;
      // A new visit can move this home to the front of Recently viewed.
      const r=card.getBoundingClientRect(), track=row.getBoundingClientRect();
      if(r.right<=track.left || r.left>=track.right) row.scrollLeft+=r.left-track.left;
    }
    window.scrollBy({top:card.getBoundingClientRect().top-pos.y,behavior:'instant'});
  });
}
document.querySelectorAll('.listing .anchors a,.listing-meta a[href^="#"]').forEach(a=>a.addEventListener('click',event=>{
  const section=document.getElementById(a.hash.slice(1));
  if(!section || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)return;
  event.preventDefault();
  history.replaceState(history.state,'',a.hash);
  section.tabIndex=-1;
  section.focus({preventScroll:true});
  section.scrollIntoView();
  document.querySelectorAll('.anchors a').forEach(other=>other.toggleAttribute('data-active',other.hash===a.hash));
}));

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
// Enhance the native list only after the keyboard and pointer controls are ready.
const placeInput=document.querySelector('.place-field input[list]');
if(placeInput){
  const places=[...placeInput.list.options].map(option=>option.value);
  const results=document.querySelector('#suggestions');
  const fold=s=>s.trim().toLowerCase().replace(/bangalore/g,'bengaluru');
  let selected=-1;
  function dismiss(){
    results.hidden=true;
    selected=-1;
    placeInput.removeAttribute('aria-activedescendant');
    placeInput.setAttribute('aria-expanded','false');
  }
  function suggest(){
    dismiss();
    const term=fold(placeInput.value);
    if(!term)return;
    const options=places.filter(p=>fold(p).includes(term) && fold(p)!==term && p.toLowerCase()!=='bangalore')
      .sort((a,b)=>fold(a).indexOf(term)-fold(b).indexOf(term)).slice(0,6);
    results.replaceChildren();
    for(const text of options){
      const li=document.createElement('li');
      li.textContent=text;
      li.id='place-'+results.children.length;
      li.setAttribute('role','option');
      results.append(li);
    }
    results.hidden=!options.length;
    placeInput.setAttribute('aria-expanded',String(!results.hidden));
  }
  function choose(li){
    placeInput.value=li.textContent;
    dismiss();
    placeInput.focus();
  }
  placeInput.addEventListener('input',suggest);
  placeInput.addEventListener('click',suggest);
  placeInput.addEventListener('keydown',e=>{
    if(results.hidden)return;
    if(e.key==='Escape'){e.preventDefault();dismiss();return;}
    if(e.key==='Enter' && selected>=0)choose(results.children[selected]);
    if(!['ArrowDown','ArrowUp'].includes(e.key))return;
    e.preventDefault();
    const count=results.children.length;
    selected=e.key==='ArrowDown'?(selected+1)%count:(selected<=0?count-1:selected-1);
    [...results.children].forEach((li,i)=>li.setAttribute('aria-selected',String(i===selected)));
    placeInput.setAttribute('aria-activedescendant',results.children[selected].id);
    results.children[selected].scrollIntoView({block:'nearest'});
  });
  results.addEventListener('pointerdown',e=>{if(e.target.matches('li'))e.preventDefault();});
  results.addEventListener('mousedown',e=>e.preventDefault());
  results.addEventListener('click',e=>{if(e.target.matches('li'))choose(e.target);});
  placeInput.addEventListener('blur',dismiss);
  placeInput.form.addEventListener('submit',dismiss);
  window.addEventListener('pageshow',dismiss);
  placeInput.removeAttribute('list');
  placeInput.setAttribute('role','combobox');
  placeInput.setAttribute('aria-autocomplete','list');
  placeInput.setAttribute('aria-controls',results.id);
  dismiss();
}
