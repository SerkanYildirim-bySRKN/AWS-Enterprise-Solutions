/* Run with Node.js. Exercise the actual embedded policy and UI without AWS. */
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const file=path.join(__dirname,'../simulator/index.html');
const html=fs.readFileSync(file,'utf8');
function element(tag){
 return {tag,dataset:{},attrs:{},children:[],textContent:'',
  append(...nodes){this.children.push(...nodes)},replaceChildren(){this.children=[]},
  setAttribute(k,v){this.attrs[k]=String(v)},focus(){},scrollIntoView(){},showModal(){this.open=true},close(){this.open=false}
 };
}
const nodes=Object.fromEntries([...html.matchAll(/\bid="([^"]+)"/g)].map(m=>[m[1],element()]));
for(const id of ['same','compareReport','compareOverview']){
 nodes[id].textContent=html.split('id="'+id+'"')[1].split('>')[1].split('<')[0]
}
nodes.onlyDifferences.checked=false;
assert.equal(nodes.same.textContent,'Both departments have identical access permissions.');
assert.doesNotMatch(html,/How the simulator works|Read the validation record|Compare roles|id="switch"|scrollIntoView|docs\/VALIDATION/);
const document={getElementById:id=>nodes[id],createElement:element,documentElement:element()};
document.documentElement.dataset.theme='dark';
const window={addEventListener(k,v){this[k]=v}},location={hash:''};
const c=vm.createContext({document,window,location});
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
vm.runInContext(script,c);
const cases=['metadata','preview','text','download','export'],users=['finance','it'];
const expected=[[200,200,200,403,403],[200,403,403,403,403]];
const mails=[[null,68,null,71,null],[69,null,null,70,null]];
let count=0,evidence=0;
function topState(){
 return JSON.stringify([location.hash,...['roles','docs','actions','context','decision','why','code','classification','policy','notice','proof','out'].map(id=>nodes[id])]);
}
function compare(shared,filtered){
 const before=topState();
 nodes[shared?'compareOverview':'compareReport'].onclick();
 nodes.onlyDifferences.checked=filtered;
 nodes.onlyDifferences.onchange();
 assert.equal(topState(),before);
 assert.equal(nodes.compareReport.attrs['aria-pressed'],String(!shared));
 assert.equal(nodes.compareOverview.attrs['aria-pressed'],String(shared));
 const size=filtered?(shared?0:3):5;
 assert.equal(nodes.matrix.hidden,size===0);
 assert.equal(nodes.same.hidden,size!==0);
 assert.equal(nodes.grid.children.length,size);
 assert.equal(nodes.comparisonCaption.textContent.startsWith(shared?'Shared Service Overview':'Confidential Customer Report'),true);
 for(const [rowIndex,row] of nodes.grid.children.entries()){
  assert.equal(row.children[0].textContent,['View metadata','Preview original','View extracted text','Download original','Export results'][rowIndex]);
  for(let i=0;i<2;i++){
   const cell=row.children[i+1],value=cell.children[0];
   assert.equal(value.tag,'span');assert.equal(value.onclick,undefined);
   const code=expected[i][rowIndex];
   assert.equal(value.textContent,shared?'Allow':i===1&&rowIndex===0?'Limited':code===403?'Deny':'Allow');
   if(shared)assert.equal(cell.children.length,1);
   else assert.equal(cell.children[1].textContent,code)
  }
 }
}
assert.equal(nodes.grid.children.length,5);
compare(true,true);
const retained=()=>JSON.stringify([nodes.grid,nodes.matrix,nodes.same,nodes.compareReport,nodes.compareOverview,nodes.onlyDifferences]);
const beforeComparison=retained();
for(const [i,r] of users.entries())for(const [j,d] of ['report','overview'].entries())for(const [k,a] of cases.entries()){
 nodes.roles.children[i].onclick();nodes.docs.children[j].onclick();nodes.actions.children[k].onclick();
 assert.equal(location.hash,'#'+[r,d,a].join('/'));window.hashchange();
 const x=c.resolvePolicy(r,d,a);
 const exp=j?null:expected[i][k];
 assert.equal(x.code,exp);
 assert.equal(x.level,j?'allow':exp===403?'deny':i&&k===0?'limited':'allow');
 assert.equal(nodes.out.dataset.level,x.level);
 assert.equal(x.email,j?null:mails[i][k]);
 assert.equal(x.portal,j?63+i:62-i);assert.equal(x.api,j?null:66-i);
 assert.equal(nodes.decision.textContent,x.title);
 if(j)assert(!nodes.code.textContent.includes('HTTP'));else assert(nodes.code.textContent.includes(String(exp)));
 for(const key of ['roles','docs','actions'])assert.equal(nodes[key].children.filter(b=>b.attrs['aria-pressed']==='true').length,1);
 assert.equal(retained(),beforeComparison);
 for(const button of nodes.proof.children){
  button.onclick();assert(nodes.modal.open);
  let name=nodes.full.href.split('/').pop();
  assert.deepEqual(Buffer.from(nodes.capture.src.split(',')[1],'base64'),fs.readFileSync(path.join(__dirname,'../evidence',name)));
  nodes.close.onclick();assert(!nodes.modal.open);evidence++;
 }
 for(const shared of [false,true])for(const filtered of [false,true])compare(shared,filtered);
 count++;
}
for(const h of ['#it/report/metadata','#finance/overview/text','#invalid','#constructor/report/text','#finance/report/__proto__']){
 location.hash=h;window.hashchange();
 assert.equal(nodes.decision.textContent,h.includes('metadata')?'Limited metadata':h.includes('overview')?'Access allowed':'Preview allowed')
}
assert.equal(retained(),beforeComparison);
nodes.theme.onclick();assert.equal(document.documentElement.dataset.theme,'light');nodes.theme.onclick();assert.equal(document.documentElement.dataset.theme,'dark');
nodes.reset.onclick();assert.equal(location.hash,'#finance/report/preview');
assert.equal(retained(),beforeComparison);
compare(false,true);
const three=retained();
nodes.docs.children[1].onclick();nodes.roles.children[1].onclick();nodes.reset.onclick();
assert.equal(retained(),three);
console.log('Passed',count,'scenarios and',evidence,'evidence checks, independent comparison controls in all 80 combinations, deep links, theme and reset.');
