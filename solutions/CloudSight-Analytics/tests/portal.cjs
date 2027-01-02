// Exercise the published scripts in an offline DOM fixture. Run with Node 18+.
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname,'..');
function load(folder, hash='') {
  const page = fs.readFileSync(path.join(root,folder,'index.html'),'utf8');
  const handlers={}, nodes={};
  function element(){
    return {dataset:{},classList:{toggle(){return true}},style:{setProperty(k,v){this[k]=v}},
      innerHTML:'',focus(){},scrollIntoView(){},setAttribute(){},addEventListener(){},
      querySelector(q){return q==='video'?{play:async()=>{}}:null},
      replaceChildren(){this.innerHTML=''},showModal(){this.open=true},close(){this.open=false;this.onclose?.()}};
  }
  for(const m of page.matchAll(/ id="([a-zA-Z0-9-]+)"/g))nodes[m[1]]=element();
  const document={documentElement:element(),body:element(),getElementById:id=>nodes[id],
    addEventListener(k,f){handlers[k]=f},querySelector(){return null},querySelectorAll(){return []}};
  const context=vm.createContext({document,window:{addEventListener(){},scrollTo(){}},location:{hash},history:{replaceState(){}}});
  const run=s=>vm.runInContext(s,context);
  run(page.match(/<script>([\s\S]+?)<\/script>/)[1]);
  function click(arg){
    const target={dataset:typeof arg==='string'?{act:arg}:arg,closest(){return this},focus(){},textContent:'Proof'};
    handlers.click({target});
  }
  nodes.theme.onclick();
  if(folder!=='architecture'){
    assert.equal(document.documentElement.dataset.theme,'light');
    nodes.theme.onclick();assert.equal(document.documentElement.dataset.theme,'dark');
    for(const f of Object.values(run('pics')))assert.ok(fs.existsSync(path.resolve(root,folder,f)),f);
    for(const r of run('revisions'))assert.equal(r.open_count+r.in_progress_count+r.resolved_count,r.ticket_total);
    click('film');assert.match(nodes.media.innerHTML,/ticket-validation.mp4/);nodes.close.onclick();
  }
  return {nodes,click,run};
}
const a=load('architecture');
assert.equal(a.run('cards.flat().length'),40);
for(let i=0;i<5;i++){
  a.click({view:i});
  assert.equal(a.nodes['map'+i].hidden,false);
  for(let j=0;j<a.run('cards[active].length');j++){
    a.click({node:j});assert.ok(a.nodes.component.open);assert.ok(a.nodes.title.textContent);
    a.click({close:'component'});
  }
}
for(let i=0;i<3;i++){a.click({rev:i});assert.match(a.nodes.revTitle.textContent,i===2?/6 tickets/:/5 tickets/)}
a.nodes.plus.onclick();assert.equal(a.run('zoom'),1.25);a.nodes.fit.onclick();assert.equal(a.run('zoom'),1);
const d=load('dashboard');
assert.equal(d.run('scan'),76120);assert.equal(d.run('total'),40);
assert.equal(d.run('done'),11);assert.equal(d.run('blocked'),2);assert.equal(d.run('invalid'),2);
for(const section of d.run('sections')){
  d.click('go-'+section);assert.equal(d.run('current'),section);
  assert.doesNotMatch(d.nodes.content.innerHTML,/undefined|NaN|\[object Object\]/);
  for(const [,id] of d.nodes.content.innerHTML.matchAll(/data-act="(e\d+)"/g)){
    d.click(id);assert.match(d.nodes.media.innerHTML,/evidence\//);d.nodes.close.onclick();
  }
}
for(let i=0;i<5;i++){
  d.click('sel-'+i);d.click('run');
  assert.match(d.nodes.content.innerHTML,/result groups · Matched/);
  assert.equal(d.run('res[keys[selected]].length'),d.run('report.statistics[keys[selected]].result_groups'));
}
d.click('go-recovery');d.click('case-1');assert.match(d.nodes.content.innerHTML,/Resolved/);
d.click('go-service');
for(let i=0;i<4;i++){d.click('rev-'+i);assert.equal(d.run('rev'),i)}
d.click('history');assert.match(d.nodes.media.innerHTML,/observed utc/);
const j=load('journey');
for(let i=0;i<8;i++){
  assert.equal(j.run('step'),i);
  assert.equal(j.nodes.stage.innerHTML.includes('Awaiting refresh'),[1,3,4,5].includes(i));
  if(i===7)assert.match(j.nodes.stage.innerHTML,/observed utc/);
  j.click('next');
}
assert.equal(j.run('step'),0);j.click('next');j.click('prev');assert.equal(j.run('step'),0);
j.click('next');j.click('reset');assert.equal(j.run('step'),0);
assert.ok(fs.existsSync(path.join(root,'media/ticket-validation.mp4')));
console.log('PASS · 5 views, 40 components, 7 dashboard sections, 5 SQL replays and 8 ticket steps');
