const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../web/customer-portal.js'),'utf8');
const flush=async()=>{for(let i=0;i<8;i++)await new Promise(r=>setImmediate(r))};
function harness({status=503,payload={},noToken=false,network=false,hung=false,invalidJSON=false,history=[]}={}){
 const ids=new Map(),all=[],timers=new Map();let timerId=0,feedCalls=0,rpcCalls=0,historyCalls=0,writes=0;
 function element(tag){const node={tag,children:[],textContent:'',setAttribute(){},appendChild(child){this.children.push(child)},remove(){ids.delete(this.id)}};Object.defineProperty(node,'id',{get(){return this._id},set(id){this._id=id;ids.set(id,this)}});all.push(node);return node}
 const parent={insertBefore(node){ids.set(node.id,node)}},cards=element('section');cards.id='cards';cards.parentNode=parent;
 const response=(code,data)=>({ok:code>=200&&code<300,status:code,json:async()=>{if(invalidJSON&&code===status)throw Error('PRIVATE SERVER TRACE');return data}});
 const fetch=async(url,opts)=>{
  if(hung)return new Promise((resolve,reject)=>opts.signal.addEventListener('abort',()=>reject(Error('aborted'))));
  if(url==='/api/introduction'){writes++;throw Error('unexpected mutation')}
  if(url.includes('/rpc/')){rpcCalls++;if(url.includes('my_broker_access'))return response(200,{entitlement:{all_sectors:true},preferences:{}});if(historyCalls>=history.length)return response(200,[]);const [code,data]=history[historyCalls++];return response(code,data)}
  feedCalls++;if(network)throw Error('PRIVATE NETWORK ERROR');return response(status,payload);
 };
 const context={window:{},document:{getElementById:id=>ids.get(id)||null,createElement:element,head:{appendChild(){}}},localStorage:{getItem:()=>noToken?'':'synthetic-fixture'},fetch,AbortController,setTimeout:(fn,ms)=>{timers.set(++timerId,{fn,ms});return timerId},clearTimeout:id=>timers.delete(id),console};
 vm.runInNewContext(source.replace('style();loadPortal();','window.historyFixture={state:()=>requestState,loadRequests,activeRequest,deadline,deadlineLabel,quoteDraft};style();loadPortal();'),context);
 return {ids,all,timers,context,writes:()=>writes,text:()=>{const walk=n=>n.textContent+' '+n.children.map(walk).join(' ');return walk(ids.get('customerSearch'))},feedCalls:()=>feedCalls,rpcCalls:()=>rpcCalls};
}
for(const [status,label] of [[401,'Yeniden giriş yapın'],[403,'Hesap erişiminizi kontrol edin'],[429,'İstek sınırına ulaşıldı'],[503,'Fırsatlar yüklenemedi']]){
 test('feed status '+status+' is distinct from an empty result',async()=>{const h=harness({status});await flush();assert.match(h.text(),new RegExp(label));assert.doesNotMatch(h.text(),/eşleşen fırsat yok|PRIVATE/);assert.equal(h.timers.size,0);assert.equal(h.feedCalls(),1)});
}
test('missing session prompts login without network calls',async()=>{const h=harness({noToken:true});await flush();assert.match(h.text(),/Yeniden giriş yapın/);assert.equal(h.feedCalls()+h.rpcCalls(),0);assert.equal(h.all.find(n=>n.tag==='a').href,'/account?next=%2Fcustomer')});
test('network errors and malformed successful payloads never become empty lists',async()=>{for(const options of [{network:true},{status:200,payload:{}},{status:200,payload:{opportunities:[null]}},{status:200,payload:{opportunities:[{}]}},{status:200,payload:{opportunities:[{product:"Fixture"}]}},{status:200,payload:{opportunities:[{opportunity_id:" "}]}},{status:200,invalidJSON:true}]){const h=harness(options);await flush();assert.match(h.text(),/Fırsatlar yüklenemedi/);assert.doesNotMatch(h.text(),/PRIVATE/);assert.equal(h.timers.size,0)}});
test('non-JSON unauthorized response still prompts login',async()=>{const h=harness({status:401,invalidJSON:true});await flush();assert.match(h.text(),/Yeniden giriş yapın/)});
test('bounded access requests abort and release all timers',async()=>{const h=harness({hung:true});assert.ok(h.timers.size>0);for(const timer of [...h.timers.values()]){assert.equal(timer.ms,15000);timer.fn()}await flush();assert.match(h.text(),/Fırsatlar yüklenemedi/);assert.equal(h.timers.size,0)});
test('rapid retry clicks start one additional read and no writes',async()=>{const h=harness();await flush();const retry=h.all.find(n=>n.tag==='button');retry.onclick();retry.onclick();await flush();assert.equal(h.feedCalls(),2);assert.equal(h.rpcCalls(),4);assert.equal(h.timers.size,0);assert.match(h.text(),/Fırsatlar yüklenemedi/)});

test('history retry keeps the newest request when an older refunded record also exists',async()=>{
 const row={opportunity_id:'fixture-op'};
 const h=harness({history:[[503,{}],[200,[
  {...row,status:'requested'},{...row,status:'refunded'}
 ]]]});
 await flush();
 assert.equal(h.context.window.historyFixture.state(),null);
 await h.context.window.historyFixture.loadRequests();
 assert.equal(h.context.window.historyFixture.activeRequest(row).status,'requested');
 assert.equal(h.writes(),0);
});

test('official local clock supplements the date, never overrides reviewed deadline',()=>{
 const {deadline}=harness({noToken:true}).context.window.historyFixture;
 const row={deadline:'2027-01-29T00:00:00Z',world_bank_bid_terms:{bid_closing_time_local:'09:00'}};
 assert.equal(deadline(row),'29 Ocak 2027 · 09:00 (yerel saat)');
 assert.equal(deadline({...row,customer_scope:{deadline:'29 Ocak 2027, 09.00 (Mbabane, UTC+2)'}}),'29 Ocak 2027, 09.00 (Mbabane, UTC+2)');
 assert.equal(deadline({...row,world_bank_bid_terms:{bid_closing_time_local:'25:00'}}),'29 Ocak 2027');
});

test('TED mixed dates are qualified in customer cards and quote drafts without replacing reviewed dates',()=>{
 const {deadline,deadlineLabel,quoteDraft}=harness({noToken:true}).context.window.historyFixture;
 const row={ted_earliest_lot_date:'2027-01-21',notice_context:{research_only:false}};
 assert.equal(deadline(row),'21 Ocak 2027 · Kaleme göre değişir');
 assert.equal(deadlineLabel(row),'En erken kalem tarihi');
 assert.match(quoteDraft(row),/^En erken kalem tarihi: 21 Ocak 2027 · Kaleme göre değişir$/m);
 assert.doesNotMatch(quoteDraft(row),/İlanın son teklif tarihi|01:00/);
 const reviewed={...row,customer_scope:{deadline:'22 Ocak 2027, 10.00'}};
 assert.equal(deadline(reviewed),'22 Ocak 2027, 10.00');
 assert.equal(deadlineLabel(reviewed),'Son teklif tarihi');
 assert.equal(quoteDraft({...row,notice_context:{research_only:true}}),'');
});

function section(start,end){
 const offset=source.indexOf(start);
 const finish=source.indexOf(end,offset);
 assert.ok(offset>=0&&finish>offset);
 return source.slice(offset,finish);
}

test('failed introduction history leaves the feed readable and retries without spending credit',async()=>{
 let reads=0,feedReads=0,writes=0,card;
 const opportunity={opportunity_id:'fixture'};
 const history=section('async function loadRequests()', '\n');
 const active=section('function activeRequest(', '\n');
 const load=section('async function loadPortal()', '\nif(window.GBCustomerView)');
 const action=section("if(researchRecord(o)){button.textContent=", "foot.appendChild(button)");
 const run=new Function('rpc','loadAccess','readJSON','token','mount','requestIntroduction',
   'needsFirstSector','loadState','setHeadlineStats','researchRecord','statusLabel',
   'var loading=false,requestState=null,accessState;\n'+history+'\n'+active+'\n'+load+
   '\nfunction makeCard(o){const button={},status={},credits=2,req=activeRequest(o);'+action+
   'return {button,status}}\nreturn {loadPortal,makeCard};')(
   async name=>{
     assert.equal(name,'my_introduction_requests');
     if(++reads===1)throw {status:503};
     return [{opportunity_id:'fixture',status:'requested'}];
   },
   async()=>({entitlement:{active:true}}),
   async()=>{feedReads++;return {ok:true,data:{opportunities:[opportunity]}}},
   ()=>'synthetic',
   rows=>{card=run.makeCard(rows[0])},
   ()=>{writes++},
   ()=>false,()=>{},()=>{},()=>false,()=> 'Talep alındı'
 );
 await run.loadPortal();
 assert.equal(card.button.textContent,'Talep durumunu yeniden yükle');
 await card.button.onclick();
 assert.equal(card.button.textContent,'Talep alındı');
 assert.equal(card.button.disabled,true);
 assert.deepEqual([reads,feedReads,writes],[2,2,0]);
});

test('headline separates procurement and research and clears stale counts',()=>{
 const label={textContent:''};
 const total={nextElementSibling:label,removeAttribute(name){delete this[name]}};
 const headline=section("if(window.GBCustomerView){var total=document.getElementById('sOpp')", '\n');
 const resetStart=source.indexOf("if(window.GBCustomerView){var total=document.getElementById('sOpp')",source.indexOf('function loadState(kind)'));
 assert.ok(resetStart>0);
 const reset=source.slice(resetStart,source.indexOf('\n',resetStart));
 const helpers=section('function researchRecord(', '\n}')+'\n}'+section('function recordSummary(', '\nfunction readableDate');
 const apply=new Function('window','document','rows',helpers+'\n'+headline+'\nreturn ()=>{'+reset+'}');
 const clear=apply({GBCustomerView:true},{getElementById:()=>total},[{}, {notice_context:{research_only:true}}]);
 assert.equal(total.textContent,'2');
 assert.equal(label.textContent,'1 alım kaydı · 1 araştırma kaydı');
 clear();
 assert.equal(total.textContent,'—');
 assert.equal(label.textContent,'Toplam kayıt');
 assert.equal(total.title,undefined);
 apply({GBCustomerView:true},{getElementById:()=>total},[]);
 assert.equal(total.textContent,'0');
 assert.equal(label.textContent,'0 alım kaydı · 0 araştırma kaydı');
});

test('lot details show only deadlines that differ from the notice', () => {
 const element = () => ({
  children: [],
  appendChild(child) { this.children.push(child); },
 });
 const renderLots = new Function('document', 'items', 'scope', 'o', 'body',
  section('function txt(', '\n') + '\n' +
  section('function readableDate(', '\nfunction deadline(') + '\n' +
  section('  if(items.length){\n    var list=', "\n  var note=document.createElement('p');"));
 const body = element();
 renderLots({createElement: element}, [
  {lot: 1, deadline: '2026-12-28', quantity: '12 adet'},
  {lot: 2, deadline: '2026-12-29T00:00:00.000Z', quantity: '5 adet'},
  {lot: 3, quantity: '3 adet'},
 ], {deadline: '2026-12-29'}, {deadline: '2026-12-28'}, body);
 const facts = body.children[0].children.map(row => row.children[1].textContent);
 assert.deepEqual(facts, ['Miktar: 12 adet · Kalem son tarihi: 28 Aralık 2026', 'Miktar: 5 adet', 'Miktar: 3 adet']);

 const timed = element();
 renderLots({createElement: element}, [
  {lot: 1, deadline: '2026-12-29T11:00:00+01:00', quantity: '12 adet'},
  {lot: 2, deadline: '2026-12-29T12:00:00+01:00', quantity: '5 adet'},
  {lot: 3, deadline: '2026-12-29', quantity: '3 adet'},
 ], {deadline: '2026-12-29T10:00:00Z'}, {}, timed);
 assert.deepEqual(timed.children[0].children.map(row => row.children[1].textContent), [
  'Miktar: 12 adet',
  'Miktar: 5 adet · Kalem son tarihi: 2026-12-29T12:00:00+01:00',
  'Miktar: 3 adet · Kalem son tarihi: 29 Aralık 2026',
 ]);
});

test('blank reviewed deadline falls back to the notice deadline', () => {
 const read=new Function('o',
  section('function txt(', '\n') + '\n' +
  section('function safe(', '\n') + '\n' +
  section('function reviewed(', '\nfunction delivery(') + '\nreturn deadline(o);');
 assert.equal(read({customer_scope:{deadline:'  '}, deadline:'2026-12-29'}),'29 Aralık 2026');
});

test('delivery location requires an explicit source summary or city', () => {
 const render = new Function('scope', 'o', 'body', 'field',
  section('function txt(', '\n') + '\n' +
  section('  var deliveryPlace=', '\n  if(scope.scope_summary)'));
 const opportunity = {country:'Çekya', country_code:'CZ'};
 const read = scope => {
  const fields = [];
  render(scope, opportunity, null, (_, label, value, missing) => fields.push([label, value, missing]));
  return fields;
 };
 assert.deepEqual(read({}), [['Teslim yeri', 'Teslim yeri kaynakta belirtilmemiş', true]]);
 assert.deepEqual(read({delivery_summary:' ', delivery_city:'Ostrov'}), [['Teslim yeri', 'Ostrov', false]]);
 assert.deepEqual(read({delivery_summary:'Depo A', delivery_city:'Ostrov'}), [['Teslim yeri', 'Depo A', false]]);
});

test('verified empty account and empty filter results offer different next steps', () => {
 const emptyState=section('    if(!filtered.length){var empty=', '\n    filtered.slice');
 const render=new Function('document','results','rows','filtered','e','p',emptyState);
 const read=rows=>{
  const results={appendChild(node){this.copy=node.innerHTML}};
  render({createElement:()=>({})},results,rows,[],{all_sectors:true},{});
  return results.copy;
 };
 assert.match(read([]),/Hesabınız için şu anda gösterilecek fırsat yok/);
 assert.match(read([{}]),/Bu filtrelerle eşleşen fırsat yok/);
});

test('delivery terms fall back to feed data when the reviewed summary is blank', () => {
 const read=new Function('o',section('function txt(', '\n')+'\n'+
  section('function reviewed(', '\nfunction readableDate(')+'\n'+
  section('function delivery(', '\n')+'\nreturn delivery(o);');
 assert.equal(read({customer_scope:{delivery_summary:'  '},delivery_term:'DAP'}),'DAP');
 assert.equal(read({customer_scope:{delivery_summary:'Depoya teslim'}}),'Depoya teslim');
 assert.equal(read({delivery_term:'  '}),'');
});
