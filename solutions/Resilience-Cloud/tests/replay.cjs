// Offline smoke tests for the actual scripts in both published HTML documents.
// The small fixture checks state changes and file references without a browser.
const fs = require('node:fs'), path = require('node:path');
const assert = require('node:assert/strict'), vm = require('node:vm');
const root = path.resolve(__dirname, '..');
function load(folder, hash='') {
  const html = fs.readFileSync(path.join(root,folder,'index.html'),'utf8');
  const nodes = {}, timers = new Map();
  let next = 0;
  function el() {
    return {children:[], dataset:{}, style:{}, attributes:{}, classList:{
      add(){}, remove(){}, toggle(){return true}
    }, append(b){this.children.push(b)}, replaceChildren(){this.children=[]},
    setAttribute(k,v){this.attributes[k]=String(v)},
    getBoundingClientRect(){return {top:100}},
    querySelectorAll(q){return this.children},
    querySelector(q){return q==='video'?{play:async()=>{}}:null},
    showModal(){this.open=true}, close(){this.open=false;this.onclose()},
    get innerHTML(){return this.markup||''},
    set innerHTML(value){
      this.markup=value;
      this.children=[...value.matchAll(/<button [^>]*>|data-id="([^"]+)"/g)].map(m=>{
        const child=el();child.dataset.id=m[1];child.disabled=m[0].includes('disabled');return child;
      })
    }};
  }
  for(const m of html.matchAll(/ id="([a-zA-Z0-9-]+)"/g))nodes[m[1]]=el();
  const document={getElementById:id=>nodes[id],documentElement:el(),createElement:el,addEventListener(){}};
  const context={document,window:{addEventListener(){}},location:{hash},innerHeight:850,
    setTimeout(fn){timers.set(++next,fn);return next},clearTimeout(id){timers.delete(id)}};
  vm.runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1],context);
  nodes.theme.onclick();assert.equal(document.documentElement.dataset.theme,'light');
  nodes.theme.onclick();assert.equal(document.documentElement.dataset.theme,'dark');
  return {n:nodes,run(){
    let count = 0;
    while(timers.size){
      const [id,fn]=timers.entries().next().value;
      timers.delete(id);fn();assert.ok(++count<10)
    }
    return count;
  }};
}
let refs=0;
function evidence(n){
  for (const b of n.proofs.children) {
    b.onclick();assert.ok(n.modal.open);
    const src=n.media.innerHTML.match(/src="([^"]+)"/)[1];
    assert.ok(fs.existsSync(path.resolve(root,'replay',src)),src);refs++;n.close.onclick();
  }
}
for(const doc of [false,true]){
  const {n,run}=load('replay',doc?'#document':'');
  assert.equal(n.rail.children.length,7);
  assert.ok(n.prev.disabled);assert.ok(n.rail.children[4].disabled);
  n.play.onclick();assert.equal(run(),3);assert.equal(n.state.textContent,'Awaiting approval');
  assert.equal(n.next.textContent,'Approve recovery →');
  n.rail.children[6].onclick();assert.equal(n.state.textContent,'Awaiting approval');
  n.next.onclick();assert.match(n.visual.innerHTML,doc?/AccessDenied/:/1 healthy target/);
  assert.equal(run(),2);assert.match(n.stats.innerHTML,doc?/2.23 s/:/97 s/);
  n.reset.onclick();
  for(let k=0;k<7;k++){
    assert.match(n.step.textContent,new RegExp('^0'+(k+1)));
    evidence(n);if(k<6)n.next.onclick();
  }
  n.more.onclick();assert.match(n.media.innerHTML,doc?/byte comparison/:/validation.mp4/);
  n.close.onclick();n.prev.onclick();n.reset.onclick();
  n.play.onclick();n.play.onclick();assert.equal(run(),0);
  n.rail.children[3].onclick();n.next.onclick();
  (doc?n.server:n.pdf).onclick();assert.equal(run(),0);assert.ok(n.prev.disabled);
  assert.equal(n.pdf.attributes['aria-pressed'],String(!doc));
}
assert.match(load('replay','#video').n.media.innerHTML,/validation.mp4/);
const {n}=load('architecture');
assert.equal(n.tabs.children.length,6);
let nodes=0;
for(const tab of n.tabs.children){
  tab.onclick();assert.equal(tab.attributes['aria-current'],'page');
  assert.ok(n.diagram.children.length>3);
  for(const node of n.diagram.children){
    node.onclick();assert.ok(n.name.textContent&&n.desc.textContent);nodes++;
  }
}
n.plus.onclick();assert.equal(n.diagram.style.width,'125%');
n.fit.onclick();assert.equal(n.diagram.style.width,'100%');
console.log('Passed both incident replays, '+refs+' evidence links and '+nodes+' architecture components.');
