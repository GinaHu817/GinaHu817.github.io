(function(){
'use strict';
const byId=id=>document.getElementById(id);
const original='<!doctype html>\n'+document.documentElement.outerHTML;
const startEl=byId('startdata'), data=JSON.parse(startEl.textContent);
// Track list comes from scripts/build_checklist.py. Nothing below assumes a fixed set of tabs.
const tracks=JSON.parse(byId('tracks').textContent);
const names=tracks.map(t=>t.id), books={}, positions={};
const info=Object.fromEntries(tracks.map(t=>[t.id,t]));
names.forEach(k=>{positions[k]=0;});
const listNames=labels=>labels.length>2?labels.join('、'):labels.join(' 和 ');
// Keep this storage prefix: existing notes and progress live under it.
const key='agent-llm-checklist-v1:'+data.id;
const notice=byId('message'),head=byId('switch-head');
const headH=()=>Math.ceil(head.getBoundingClientRect().height);
let active='',timer=0,initial=data.active;
try{
 const saved=localStorage.getItem(key+':tab');
 if(names.includes(saved))initial=saved;
}catch(err){}
const anchor=location.hash.match(/^#([a-z0-9]+)-s(\d\d)$/);
if(anchor&&names.includes(anchor[1]))initial=anchor[1];
function toast(text){
 clearTimeout(timer);notice.textContent=text;notice.hidden=false;
 timer=setTimeout(()=>{notice.hidden=true;},4600);
}
function renderTab(next){
 names.forEach(k=>{
   const show=k===next, tab=byId('tab-'+k);
   tab.setAttribute('aria-selected',String(show));
   tab.tabIndex=show?0:-1;
   byId('pane-'+k).hidden=!show;
   byId('theme-'+k).media=show?'all':'not all';
 });
 byId('skip-link').setAttribute('href','#'+next+'-questions');
 byId('theme-color').setAttribute('content',info[next].meta);
}
function switchTo(next){
 if(next===active || !names.includes(next))return;
 if(active){
   positions[active]=window.scrollY;
   books[active].flushNotes();
 }
 active=next;
 renderTab(next);
 books[next].resize();
 window.scrollTo(0,positions[next]);
 books[next].marker();
 try{localStorage.setItem(key+':tab',next);}catch(err){}
}
function build(kind){
 const root=byId('pane-'+kind);
 const find=s=>root.querySelector(s.startsWith('#')?'#'+kind+'-'+s.slice(1):s);
 const list=s=>Array.from(root.querySelectorAll(s));
 // A copy saved before this track existed has no seed for it.
 const seed=data[kind]||{id:data.id,done:[],star:[],mode:'core'}, storageKey=key+':'+kind;
 const priorKey=kind+'-checklist-v1:main';
 let ok=true,state=seed,firstVisit=false;
 try {
  const raw=localStorage.getItem(storageKey);
  firstVisit=data.id==='main' && raw===null;
  const cached=JSON.parse(raw||(firstVisit&&localStorage.getItem(priorKey))||'null');
  if(cached && Array.isArray(cached.done) && Array.isArray(cached.star))state=cached;
  localStorage.setItem(storageKey,JSON.stringify({id:data.id,done:state.done,star:state.star,mode:state.mode}));
 }catch(err){ok=false;}
 const validModes=list('[data-mode]').map(m=>m.dataset.mode);
 const initialMode=validModes.includes(state.mode)?state.mode:'core';
let mode=initialMode,previousMode=mode,wasSearching=false;
const done=new Set(state.done),star=new Set(state.star);
const groups=list('.topic'),links=list('.jump'),modes=list('[data-mode]');
const search=find('#search'),hide=find('#hide'),bar=find('.bar'),jump=find('#jumpmenus');
const expand=find('#expand'),empty=find('#empty');
const normalize=s=>s.toLowerCase().normalize('NFKC').replace(/[\u2010-\u2015_·-]/g,' ').replace(/\s+/g,' ').trim();
const items=list('.question').map(el=>{
  const id=el.dataset.key, details=el.querySelector('details');
  const title=el.querySelector('.qt').textContent;
  const h=el.closest('.topic').querySelector('h2');
  const text=normalize([title, el.querySelector('.terms').textContent,el.querySelector('.ans').textContent,h.textContent].join(' '));
  return {id,el,details,math:!!el.querySelector('.mathprompt'),box:el.querySelector('.done'),fav:el.querySelector('.star'),core:el.dataset.core==='1',title,text};
});
const pack=id=>({id,done:items.filter(t=>done.has(t.id)).map(t=>t.id),star:items.filter(t=>star.has(t.id)).map(t=>t.id),mode:wasSearching?previousMode:mode});
const notePrefix=storageKey+':note:';
const unsavedNotes=new Set();
function storageMessage(){
 const status=find('#savenote'), ready=ok&&!unsavedNotes.size;
 status.classList.toggle('warn',!ready);
 status.querySelector('span').textContent=ready?'笔记与进度自动存于本机':'本机保存受限，请备份笔记和进度';
}
function fitNote(q){
 if(root.hidden||q.el.hidden)return;
 const field=q.memo;
 field.style.height='auto';
 if(field.scrollHeight)field.style.height=field.scrollHeight+'px';
}
function fitVisibleNotes(){
 items.forEach(q=>{if(!q.el.hidden && q.memo.value)fitNote(q);});
}
function displayNote(q,message,failed=false){
 const value=q.memo.value;
 q.noteText=normalize(value);
 q.el.classList.toggle('has-note',value.length>0);
 q.el.classList.toggle('note-warning',failed);
 if(q.printText.textContent!==value)q.printText.textContent=value;
 if(q.noteLabel.textContent!==message)q.noteLabel.textContent=message;
}
function writeNote(q){
 const value=q.memo.value;
 if(q.recorded===value&&!unsavedNotes.has(q.id))return;
 try{
   // An explicit empty value also clears an inherited note in a saved copy.
   localStorage.setItem(notePrefix+q.id,value);
   q.recorded=value;
   unsavedNotes.delete(q.id);
   displayNote(q,value?'已保存':'已清空');
 }catch(err){
   unsavedNotes.add(q.id);
   displayNote(q,'未保存，请备份',true);
 }
 fitNote(q);
 storageMessage();
}
function setupNote(q){
 q.memo=q.el.querySelector('.memo');
 q.noteLabel=q.el.querySelector('.memo-flag');
 q.printText=q.el.querySelector('.print-text');
 const embedded=seed.notes&&typeof seed.notes[q.id]==='string'?seed.notes[q.id]:'';
 let current=null;
 try{
   current=localStorage.getItem(notePrefix+q.id);
   if(firstVisit&&current===null){
     const prior=localStorage.getItem(priorKey+':note:'+q.id);
     if(prior!==null){
       current=prior;
       try{localStorage.setItem(notePrefix+q.id,prior);}catch(err){unsavedNotes.add(q.id);ok=false;}
     }
   }
 }catch(err){ok=false;}
 q.memo.value=typeof current==='string'?current:embedded;
 q.recorded=q.memo.value;
 q.memo.readOnly=false;
 if(unsavedNotes.has(q.id))displayNote(q,'未保存，请备份',true);
 else displayNote(q,q.memo.value?(typeof current==='string'?'已保存':'来自副本'):'');
 q.memo.addEventListener('input',()=>writeNote(q));
 q.memo.addEventListener('change',()=>writeNote(q));
 q.memo.addEventListener('compositionend',()=>writeNote(q));
 q.memo.addEventListener('focus',()=>{
    if(!q.memo.value && !unsavedNotes.has(q.id))q.noteLabel.textContent=ok?'自动保存':'请备份';
    fitNote(q);
 });
 q.memo.addEventListener('blur',()=>{
    writeNote(q);
    if(!q.memo.value && !unsavedNotes.has(q.id))q.noteLabel.textContent='';
    fitNote(q);
 });
}
function flushNotes(){
 items.forEach(q=>{if(unsavedNotes.has(q.id)||q.memo.value!==q.recorded)writeNote(q);});
}
window.addEventListener('pagehide',flushNotes);
window.addEventListener('storage',ev=>{
 if(!ev.key||!ev.key.startsWith(notePrefix)||ev.newValue===null)return;
 const q=items.find(item=>notePrefix+item.id===ev.key);
 if(!q||!q.memo||unsavedNotes.has(q.id)||document.activeElement===q.memo)return;
 q.recorded=q.memo.value=ev.newValue;
 displayNote(q,ev.newValue?'已同步':'');
 fitNote(q);
});
function save(){
 try{ localStorage.setItem(storageKey,JSON.stringify(pack(seed.id)));ok=true; }catch(err){ok=false;}
 storageMessage();
}
function drawItem(q){
 const known=done.has(q.id),marked=star.has(q.id);
 q.box.checked=known;
 q.box.parentElement.title=known?'取消掌握':'标为已掌握';
 q.el.classList.toggle('known',known);
 q.fav.setAttribute('aria-pressed',String(marked));
 q.fav.title=marked?'移出待复习':'加入待复习';
 q.fav.setAttribute('aria-label',q.fav.title+' · '+q.title);
}
function progress(){
 const count=items.filter(q=>done.has(q.id)).length;
 const core=items.filter(q=>q.core && done.has(q.id)).length;
 find('#corestat').textContent='核心 '+core+' / '+items.filter(q=>q.core).length;
 find('#ndone').textContent=count;
 byId('count-'+kind).textContent=count+' / '+items.length;
 byId('tab-'+kind).setAttribute('aria-label',info[kind].label+'，已掌握 '+count+' 题，共 '+items.length+' 题');
 find('#nstar').textContent=items.filter(q=>star.has(q.id)).length;
 const pct=Math.round(100*count/items.length)+'%';
 find('#percent').textContent=pct;
 find('.track span').style.width=pct;
 find('.track').setAttribute('aria-valuenow',count);
 groups.forEach((g,i)=>{
   const n=g.querySelectorAll('.known').length, total=g.querySelectorAll('.question').length;
   links[i].querySelector('.chcount').textContent=n+'/'+total;
   links[i].classList.toggle('solved',n===total);
 });
}
function visibles(){return items.filter(q=>!q.el.hidden);}
function expander(){
 const shown=visibles(), all=shown.length>0 && shown.every(q=>q.details.open);
 expand.disabled=!shown.length;
 expand.style.opacity=shown.length?'1':'.45';
 expand.querySelector('use').setAttribute('href',all?'#i-collapse':'#i-expand');
 expand.querySelector('span').textContent=all?'收起全部':'展开全部';
 expand.setAttribute('aria-label',all?'收起当前全部答案':'展开当前全部答案');
}
function offset(){
 return headH()+(getComputedStyle(bar).position==='sticky'?Math.ceil(bar.getBoundingClientRect().height)+12:9);
}
let previousActive=-2;
function marker(){
 if(root.hidden)return;
 const pos=bar.getBoundingClientRect();
 const pinned=pos.top<=headH()+1 && getComputedStyle(bar).position==='sticky';
 bar.classList.toggle('stuck',pinned);
 const edge=offset()+32;
 let chosen=-1;
 groups.forEach((g,i)=>{
   if(!g.hidden && (g.getBoundingClientRect().top<=edge||chosen===-1))chosen=i;
 });
 if(window.scrollY>40 && Math.ceil(window.scrollY+window.innerHeight)>=document.documentElement.scrollHeight-3){
   chosen=groups.reduce((idx,g,i)=>g.hidden?idx:i,-1);
 }
 if(previousActive!==chosen){
   previousActive=chosen;
   links.forEach((el,i)=>{if(i===chosen)el.setAttribute('aria-current','location');else el.removeAttribute('aria-current')});
 }
}
function resize(){
 if(root.hidden)return;
 fitVisibleNotes();
 document.documentElement.style.setProperty('--offset',offset()+'px');
 marker();
}
function refresh(){
 const term=normalize(search.value);
 const parts=term?term.split(' '):[];
 if(root.dataset.mode!==mode){
   if(mode==='math')items.filter(q=>q.math).forEach(q=>{q.normalOpen=q.details.open;q.details.open=false;});
   else if(root.dataset.mode==='math')items.filter(q=>q.math).forEach(q=>{q.details.open=!!q.normalOpen;});
 }
 root.dataset.mode=mode;
 modes.forEach(m=>m.setAttribute('aria-pressed',String(m.dataset.mode===mode)));
 find('#clear').hidden=!search.value;
 items.forEach(q=>{
  const base=mode==='all'||(mode==='core'?q.core:mode==='math'?q.math:star.has(q.id));
  const fulltext=parts.length?q.text+' '+q.noteText:'';
  const match=parts.every(p=>fulltext.includes(p)||fulltext.replace(/ /g,'').includes(p));
  q.el.hidden=!base||!match||(hide.checked&&done.has(q.id));
 });
 groups.forEach((g,i)=>{
   g.hidden=!g.querySelector('.question:not([hidden])');
   links[i].classList.toggle('inactive',g.hidden);
   links[i].title=g.hidden?'此主题当前没有匹配项，点击查看该主题全部题目':'跳转到该主题';
 });
 const n=visibles().length;
 find('#result').textContent=(term?'匹配 ':'显示 ')+n+' 题';
 empty.hidden=n>0;
 const mathnote=find('.mathnote');
 if(mathnote)mathnote.hidden=mode!=='math'||!n;
 if(!n){
  const noStars=mode==='star'&&!star.size;
  const finished=hide.checked&&!term&&!noStars;
  empty.querySelector('h2').textContent=noStars?'还没有标星的题目':finished?'这一组已全部勾选':'没有找到匹配的题目';
  empty.querySelector('p').textContent=noStars?'点击题目右边的星标，就能把它放到这里。':finished?'可以取消“隐藏已掌握”再自测一次，或继续查看全部题目。':'可以换一个关键词，或清除筛选后再试。';
 }
 expander();resize();
}
function resetTop(){
 const y=find('.workspace').getBoundingClientRect().top+window.scrollY;
 if(window.scrollY>y-headH()-8)window.scrollTo(0,Math.max(0,y-headH()-8));
}
function showMode(next,resetHide=false){
 resetTop();
 mode=next;previousMode=mode;search.value='';wasSearching=false;
 if(resetHide)hide.checked=false;
 refresh(); save();
}
function runSearch(){
 resetTop();
 const filled=search.value.trim().length>0;
 if(filled&&!wasSearching){previousMode=mode;mode='all';}
 if(!filled&&wasSearching)mode=previousMode;
 wasSearching=filled;
 refresh();
}
function toGroup(i){
 if(i<0 || i>=groups.length)return;
 const target=groups[i];
 if(target.hidden){showMode('all',true);toast('已切换到全部题目，显示该主题的完整内容。');}
 resize();
 const y=target.getBoundingClientRect().top+window.scrollY-offset();
 window.scrollTo(0,Math.max(0,y));
}
items.forEach(q=>{
 setupNote(q);
 drawItem(q);
 q.box.addEventListener('change',()=>{
   if(q.box.checked)done.add(q.id);else done.delete(q.id);
   drawItem(q);progress();save();
   if(hide.checked)refresh();
 });
 q.fav.addEventListener('click',()=>{
   if(star.has(q.id))star.delete(q.id);else star.add(q.id);
   drawItem(q);progress();save();
   if(mode==='star')refresh();
 });
 if(q.math){
   const verify=q.el.querySelector('.verify');
   verify.addEventListener('click',()=>{
     const opened=verify.getAttribute('aria-expanded')==='true';
     verify.setAttribute('aria-expanded',String(!opened));
     verify.textContent=opened?'核对步骤':'收起步骤';
   });
 }
 q.details.addEventListener('toggle',expander);
});
modes.forEach(m=>m.addEventListener('click',()=>showMode(m.dataset.mode)));
hide.addEventListener('change',()=>{resetTop();refresh();});
search.addEventListener('input',runSearch);
search.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();search.value='';runSearch();}});
find('#clear').addEventListener('click',()=>{search.value='';runSearch();search.focus();});
expand.addEventListener('click',()=>{
 const shown=visibles(),open=shown.some(q=>!q.details.open);
 const anchor=shown.find(q=>q.el.getBoundingClientRect().bottom>offset());
 const y=anchor?anchor.el.getBoundingClientRect().top:0;
 shown.forEach(q=>{q.details.open=open});
 expander();
 if(anchor && bar.getBoundingClientRect().top<=headH()+1){
   const diff=anchor.el.getBoundingClientRect().top-Math.max(y,offset());
   window.scrollBy(0,diff);
 }
});
links.forEach((link,i)=>link.addEventListener('click',ev=>{ev.preventDefault();toGroup(i);}));
jump.addEventListener('change',()=>{toGroup(jump.selectedIndex-1);jump.selectedIndex=0;});
find('#back').addEventListener('click',()=>showMode('all',true));

list('.print').forEach(b=>b.addEventListener('click',()=>{if(visibles().length)window.print();else toast('当前没有可打印的题目。');}));
let printState=null;
window.addEventListener('beforeprint',()=>{if(root.hidden||printState)return;printState=visibles().filter(q=>!q.details.open);printState.forEach(q=>{q.details.open=true;});});
window.addEventListener('afterprint',()=>{if(!printState)return;printState.forEach(q=>{q.details.open=false;});printState=null;expander();});
window.addEventListener('resize',resize);
let waiting=false;
window.addEventListener('scroll',()=>{if(!root.hidden&&!waiting){waiting=true;requestAnimationFrame(()=>{waiting=false;marker();})}},{passive:true});
search.value='';hide.checked=false;

progress();storageMessage();refresh();
function snapshot(id){
 flushNotes();
 const out=pack(id);
 out.notes={};
 for(const q of items)if(q.memo.value)out.notes[q.id]=q.memo.value;
 return out;
}
function merge(record){
 flushNotes();
 let changes=0;
 for(const q of items){
   if(record.done.includes(q.id)&&!done.has(q.id)){done.add(q.id);changes++;}
   if(record.star.includes(q.id)&&!star.has(q.id)){star.add(q.id);changes++;}
   const text=record.notes && record.notes[q.id];
   if(typeof text==='string'&&text){
     const incoming=text.replace(/\r\n?/g,'\n'),v=q.memo.value;
     const separator='\n\n〔导入的笔记〕\n';
     if(v!==incoming&&!v.split(separator).includes(incoming)&&!v.endsWith(separator+incoming)){
       q.memo.value=v?v+separator+incoming:incoming;
       writeNote(q);
       changes++;
     }
   }
   drawItem(q);
 }
 save();progress();refresh();
 return changes;
}
return {flushNotes,resize,marker,merge,snapshot,toGroup,stored:()=>ok&&!unsavedNotes.size};
}
function backup(){
 try {
   const id=Date.now().toString(36)+'-'+Math.random().toString(36).slice(2,8);
   const portable={format:data.format,id,active};
   let notes=0,count=0,total=0;
   for(const kind of names){
     const book=portable[kind]=books[kind].snapshot(id);
     notes+=Object.keys(book.notes).length;
     count+=book.done.length;
     total+=info[kind].size;
   }
   // Store only JSON in the portable copy. Keep note text out of HTML and script syntax.
   const encoded=JSON.stringify(portable).replace(/[<>&\u2028\u2029]/g,ch=>'\\u'+ch.charCodeAt(0).toString(16).padStart(4,'0'));
   const seedScript=startEl.outerHTML.replace(startEl.textContent,()=>encoded);
   const src=original.replace(startEl.outerHTML,()=>seedScript);
   if(src===original)throw new Error('snapshot');
   const url=URL.createObjectURL(new Blob([src],{type:'text/html;charset=utf-8'}));
   const a=document.createElement('a');
   const fileLabel=tracks.map(t=>t.label.replace(/[^\w-]+/g,'')||t.id).join('_');
   a.href=url;a.download=fileLabel+'_Checklist_'+count+'of'+total+'.html';
   document.body.appendChild(a);a.click();a.remove();
   setTimeout(()=>URL.revokeObjectURL(url),30000);
   const amount=names.length===2?'两':String(names.length);
   toast('备份包含'+amount+'份清单、'+notes+' 条笔记和全部学习进度。');
 } catch(err){toast('当前预览无法下载。请先复制重要笔记，再用浏览器打开 HTML 文件。');}
}
function readBackup(source){
 // Read the embedded JSON only. No markup from an imported file is inserted into this page.
 const match=source.match(/\x3cscript\b[^>]*\bid=["']startdata["'][^>]*>([\s\S]*?)\x3c\/script\s*>/i);
 if(!match)throw new Error('format');
 const src=JSON.parse(match[1]);
 let parts=[];
 if(src.format===data.format){
   // Older backups lack tracks added later, and newer ones may carry tracks removed since.
   parts=names.filter(name=>src[name]!=null).map(name=>[name,src[name]]);
   if(!parts.length)throw new Error('data');
 }else{
   // Single-track backups from before the tabs existed, named in their <title>.
   const title=source.match(/\x3ctitle>\s*(\S+)\s*八股清单/i);
   const kind=title&&names.find(k=>info[k].label.toLowerCase()===title[1].toLowerCase());
   if(!kind)throw new Error('name');
   parts=[[kind,src]];
 }
 const valid=id=>typeof id==='string' && /^[A-Za-z0-9_-]{1,40}$/.test(id);
 for(const [,r] of parts){
   if(!r||!Array.isArray(r.done)||!r.done.every(valid)||!Array.isArray(r.star)||!r.star.every(valid))throw new Error('data');
   if(r.notes!=null && (typeof r.notes!=='object'||Array.isArray(r.notes)||!Object.entries(r.notes).every(([i,n])=>valid(i)&&typeof n==='string')))throw new Error('notes');
 }
 return parts;
}
const picker=byId('imports');
async function importBackups(){
 const files=Array.from(picker.files||[]);
 picker.value='';
 if(!files.length)return;
 let errors=0,changes=0,hasData=false;
 const imported=new Set();
 for(const file of files){
   try{
     const records=readBackup(await file.text());
     for(const [kind,record] of records){
       imported.add(info[kind].label);
       if(record.done.length||record.star.length||Object.values(record.notes||{}).some(Boolean))hasData=true;
       changes+=books[kind].merge(record);
     }
   }catch(err){errors++;}
 }
 let text=changes?'已合并 '+listNames([...imported])+' 的记录，保留了已有内容。':
    hasData?'这些记录已经在清单里了。':'未找到学习记录，请选择原清单通过“备份笔记和进度”导出的 HTML 文件。';
 if(errors)text=(errors===files.length?'':text)+'有 '+errors+' 个文件无法识别，请选择清单导出的 HTML 备份。';
 if(changes&&names.some(k=>!books[k].stored()))text+='本机保存受限，请点“备份全部”。';
 toast(text);
}
if(!names.includes(initial))initial=names[0];
renderTab(initial);
for(const kind of names){
 books[kind]=build(kind);
 const tab=byId('tab-'+kind);
 tab.addEventListener('click',()=>switchTo(kind));
 tab.addEventListener('keydown',ev=>{
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(ev.key))return;
   ev.preventDefault();
   const i=names.indexOf(kind),n=names.length;
   const target=names[ev.key==='Home'?0:ev.key==='End'?n-1:ev.key==='ArrowLeft'?(i+n-1)%n:(i+1)%n];
   switchTo(target);
   byId('tab-'+target).focus({preventScroll:true});
 });
}
byId('backup-button').addEventListener('click',backup);
byId('import-button').addEventListener('click',()=>picker.click());
picker.addEventListener('change',importBackups);
document.documentElement.classList.add('live');
active=initial;
books[active].resize();
if(anchor)books[active].toGroup(Number(anchor[2])-1);
})();
