'use strict';
(() => {
  const list = Array.from(document.querySelectorAll('#list article'));
  const buttons = Array.from(document.querySelectorAll('[data-filter]'));
  const year = document.getElementById('year'), query = document.getElementById('query');
  let filter = 'all';
  function update(){
    const terms = query.value.trim().toLowerCase().split(/\s+/);
    let n = 0;
    for(const paper of list){
      const text = ['h3','.authors','.venue','.description'].map(s=>paper.querySelector(s).textContent).join(' ').toLowerCase();
      paper.hidden = (filter!=='all' && paper.dataset[filter]!=='1') ||
        (year.value && year.value!==paper.dataset.year) || !terms.every(t=>text.includes(t));
      if(!paper.hidden)n++;
    }
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(filter===b.dataset.filter)));
    document.getElementById('count').textContent = n ? n+' of '+list.length+' works' : 'No matches. Try another term or year.';
  }
  function reset(mode){
    filter=mode; year.value=''; query.value=''; update();
  }
  buttons.forEach(b=>b.onclick=()=>reset(b.dataset.filter));
  document.getElementById('reset').onclick=()=>reset('all');
  year.onchange=query.oninput=update;
  function reveal(){
    const target = document.getElementById(location.hash.slice(1));
    if (!list.includes(target))return;
    if(target.hidden)reset('all');
    target.scrollIntoView({block:'start'});
  }
  window.addEventListener('hashchange',reveal);
  document.querySelectorAll('a[href^="#p-"]').forEach(a=>a.onclick=()=>{
    if(a.hash===location.hash)reveal();
  });
  for(const button of document.querySelectorAll('.refs button')){
    const panel=document.getElementById(button.getAttribute('aria-controls'));
    button.onclick=()=>{
      panel.hidden=!panel.hidden;
      button.setAttribute('aria-expanded',String(!panel.hidden));
    };
    const copy=panel.querySelector('button'),pre=panel.querySelector('pre');
    copy.onclick=async()=>{
      try{
        await navigator.clipboard.writeText(pre.textContent);
        copy.textContent='Copied';
      }catch{
        const range = document.createRange();
        range.selectNodeContents(pre);
        getSelection().removeAllRanges();
        getSelection().addRange(range);
        copy.textContent='Press Ctrl/Cmd+C';
      }
      setTimeout(()=>copy.textContent='Copy',2400);
    };
  }
  if((location.protocol==='file:' || ['localhost','127.0.0.1'].includes(location.hostname)) && location.pathname.endsWith('/research/index.html')){
    document.querySelectorAll('.blog').forEach(a=>a.href='../index.html');
  }
  const dialog=document.querySelector('dialog');
  if(dialog && dialog.showModal){
    for(const thumb of document.querySelectorAll('.thumb')){
      thumb.onclick=e=>{
        if(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey)return;
        e.preventDefault();
        const img=dialog.querySelector('img');
        img.src=thumb.href;
        img.alt=thumb.querySelector('img').alt;
        document.getElementById('caption').textContent=img.alt;
        dialog.querySelector('a').href=thumb.dataset.source;
        dialog.showModal();
      };
    }
    dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
  }
  update();reveal();
})();
