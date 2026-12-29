const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../web/customer-portal.js'),'utf8');
const flush=async()=>{for(let i=0;i<8;i++)await new Promise(r=>setImmediate(r))};
function harness({status=503,payload={},noToken=false,network=false,hung=false,invalidJSON=false,history=[],post,storage=new Map()}={}){
 const ids=new Map(),all=[],timers=new Map();let timerId=0,feedCalls=0,rpcCalls=0,historyCalls=0,writes=0;
 function element(tag){const node={tag,children:[],textContent:'',setAttribute(){},appendChild(child){this.children.push(child)},remove(){ids.delete(this.id)}};Object.defineProperty(node,'id',{get(){return this._id},set(id){this._id=id;ids.set(id,this)}});all.push(node);return node}
 const parent={insertBefore(node){ids.set(node.id,node)}},cards=element('section');cards.id='cards';cards.parentNode=parent;
 const response=(code,data)=>({ok:code>=200&&code<300,status:code,json:async()=>{if(invalidJSON&&code===status)throw Error('PRIVATE SERVER TRACE');return data}});
 const fetch=async(url,opts)=>{
  if(hung)return new Promise((resolve,reject)=>opts.signal.addEventListener('abort',()=>reject(Error('aborted'))));
  if(url==='/api/introduction'){writes++;if(post)return post(opts);throw Error('unexpected mutation')}
  if(url.includes('/rpc/')){rpcCalls++;if(url.includes('my_broker_access'))return response(200,{entitlement:{all_sectors:true},preferences:{}});if(historyCalls>=history.length)return response(200,[]);const [code,data]=history[historyCalls++];return response(code,data)}
  feedCalls++;if(network)throw Error('PRIVATE NETWORK ERROR');return response(status,payload);
 };
 const context={sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},window:{},document:{getElementById:id=>ids.get(id)||null,createElement:element,head:{appendChild(){}}},localStorage:{getItem:()=>noToken?'':'synthetic-fixture'},fetch,AbortController,setTimeout:(fn,ms)=>{timers.set(++timerId,{fn,ms});return timerId},clearTimeout:id=>timers.delete(id),console};
 vm.runInNewContext(source.replace('style();loadPortal();','window.historyFixture={state:()=>requestState,loadRequests,activeRequest,deadline,deadlineLabel,quoteDraft,pastDeadline,requestIntroduction,pendingRequests,reload:loadPortal,access:()=>accessState};style();loadPortal();'),context);
 return {ids,all,timers,context,writes:()=>writes,text:()=>{const walk=n=>n.textContent+' '+n.children.map(walk).join(' ');return walk(ids.get('customerSearch'))},feedCalls:()=>feedCalls,rpcCalls:()=>rpcCalls};
}
for(const [status,label] of [[401,'Yeniden giriş yapın'],[403,'Hesap erişiminizi kontrol edin'],[429,'İstek sınırına ulaşıldı'],[503,'Fırsatlar yüklenemedi']]){
 test('feed status '+status+' is distinct from an empty result',async()=>{const h=harness({status});await flush();assert.match(h.text(),new RegExp(label));assert.doesNotMatch(h.text(),/eşleşen fırsat yok|PRIVATE/);assert.equal(h.timers.size,0);assert.equal(h.feedCalls(),1)});
}
test('missing session prompts login without network calls',async()=>{const h=harness({noToken:true});await flush();assert.match(h.text(),/Yeniden giriş yapın/);assert.equal(h.feedCalls()+h.rpcCalls(),0);assert.equal(h.all.find(n=>n.tag==='a').href,'/account?next=%2Fcustomer')});
test('network errors and malformed successful payloads never become empty lists',async()=>{for(const options of [{network:true},{status:200,payload:{}},{status:200,payload:{opportunities:[null]}},{status:200,invalidJSON:true}]){const h=harness(options);await flush();assert.match(h.text(),/Fırsatlar yüklenemedi/);assert.doesNotMatch(h.text(),/PRIVATE/);assert.equal(h.timers.size,0)}});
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
 const load=section('function withoutAmbiguousOpportunityIds(', '\nif(window.GBCustomerView)');
 const action=section("if(pastDeadline(o,Date.now())&&!researchRecord(o)){button.textContent=", "foot.appendChild(button)");
 const run=new Function('rpc','loadAccess','readJSON','token','mount','requestIntroduction',
   'needsFirstSector','loadState','setHeadlineStats','researchRecord','statusLabel',
   'var loading=false,requestState=null,accessState,pendingRequests=new Map(),pendingStorageOK=true,activeStatuses=["requested"],knownStatuses=["requested"];function pastDeadline(){return false}\n'+history+'\n'+active+'\n'+load+
   '\nfunction makeCard(o){const button={},status={},credits=2,req=activeRequest(o);'+action+
   'return {button,status}}\nreturn {loadPortal,makeCard};')(
   async name=>{
     assert.equal(name,'my_introduction_requests');
     if(++reads===1)throw {status:503};
     return [{opportunity_id:'fixture',status:'requested'}];
   },
   async()=>({entitlement:{active:true}}),
   async()=>{feedReads++;return {ok:true,data:{opportunities:[{opportunity_id:'duplicate'},opportunity,{opportunity_id:' duplicate '}]}}},
   ()=>'synthetic',
   (rows,omittedCount)=>{assert.deepEqual(rows,[opportunity]);assert.equal(omittedCount,2);card=run.makeCard(rows[0])},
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
 const helpers=section('function txt(', '\n')+'\n'+section('function pastDeadline(', '\nfunction quoteDraft(')+'\n'+section('function readableDate(', '\nfunction deadline(')+'\n'+section('function researchRecord(', '\n}')+'\n}'+section('function recordSummary(', '\nfunction readableDate');
 const apply=new Function('window','document','rows','omittedCount',helpers+'\n'+headline+'\nreturn ()=>{'+reset+'}');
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
 apply({GBCustomerView:true},{getElementById:()=>total},[{}],2);
 assert.equal(total.textContent,'1');
 assert.match(label.textContent,/^Kısmi liste/);
 apply({GBCustomerView:true},{getElementById:()=>total},[],2);
 assert.equal(total.textContent,'—');
 assert.match(label.textContent,/^Kısmi liste/);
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
 const render=new Function('document','results','rows','filtered','e','p','omittedCount',emptyState);
 const read=(rows,omittedCount)=>{
  const results={appendChild(node){this.copy=node.textContent||node.innerHTML}};
  render({createElement:()=>({})},results,rows,[],{all_sectors:true},{},omittedCount);
  return results.copy;
 };
 assert.match(read([]),/Hesabınız için şu anda gösterilecek fırsat yok/);
 assert.match(read([],2),/Fırsat listesi eksik yüklendi/);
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

test('a reviewed table or award does not hide missing official annexes',()=>{
 const fields=section("      if(annex||table){", "      card.appendChild(facts);");
 const render=new Function('document','o','field',section('function coverageWarnings(o){','\nfunction missingDetails')+
  '\nvar facts={},scope=o.customer_scope,annex=scope.basis==="reviewed_bidding_schedule",table=scope.basis==="reviewed_notice_table",award=scope.basis==="reviewed_award",deadline=()=>"",delivery=()=>"";\n'+fields);
 for(const basis of ['reviewed_award','reviewed_notice_table','reviewed_bidding_schedule']){
  const values=[];
  render({documentElement:{lang:'tr'}},{customer_scope:{basis},document_coverage_blockers:['attachment_candidates_skipped']},(_,key,value)=>values.push([key,value]));
  assert.equal(values.filter(([k])=>k.includes('Belge kapsamı')).length,1);
  assert.match(values.at(-1)[1],/incelenemedi/);
 }
});

test('partial feed, country filter and reset never turn omitted records into verified zero',async()=>{
 const elements=new Map();
 const element=()=>({children:[],value:'',style:{},setAttribute(){},removeAttribute(){},before(){},appendChild(child){this.children.push(child)},
  addEventListener(event,fn){this[event]=fn},querySelector(selector){return elements.get(selector.slice(1))},
  set textContent(value){this.text=value;this.children=[]},get textContent(){return this.text||''}});
 for(const id of ['cards','sOpp','cpCountry','cpQuality','cpQuery','cpCount','cpResults'])elements.set(id,element());
 const headline=elements.get('sOpp'),count=elements.get('cpCount'),list=elements.get('cpResults'),country=elements.get('cpCountry');
 headline.nextElementSibling=element();
 elements.get('cards').parentNode={insertBefore(){}};
 const document={getElementById:id=>elements.get(id),createElement:element,head:element(),querySelector:()=>null};
 const row=(id,country,basis)=>({opportunity_id:id,goods_status:'goods_candidate',country,product_name:'Fixture',
  customer_scope:{basis,scope_summary:'Fixture'},document_coverage_blockers:['attachment_candidates_skipped']});
 const items=[row('a','Çekya','reviewed_award'),row('b','Türkiye','reviewed_notice_table'),row('c','Türkiye'),row(' c ','Çekya')];
 let writes=0;
 const fetch=async url=>{
  if(url.includes('my_broker_access'))return Response.json({entitlement:{active:true,all_sectors:true},preferences:{}});
  if(url.includes('my_introduction_requests'))return Response.json([]);
  if(url.startsWith('/data/'))return Response.json({opportunities:items});
  writes++;throw Error('unexpected request');
 };
 vm.runInNewContext(source,{window:{GBCustomerView:()=>'opps'},document,fetch,localStorage:{getItem:()=>'fixture'},AbortController,setTimeout,clearTimeout});
 await flush();
 assert.equal(headline.textContent,'2');
 assert.match(headline.nextElementSibling.textContent,/^Kısmi liste/);
 assert.equal(list.children.length,2);
 country.value='Çekya';country.change();
 assert.equal(list.children.length,1);
 assert.match(count.textContent,/Kısmi liste · 0 alım kaydı · 1 araştırma kaydı/);
 assert.equal(list.children[0].children[3].children[1].disabled,true);
 country.value='';country.change();
 assert.equal(list.children.length,2);
 assert.equal(writes,0);
});

test('an expired tender cannot create a quote or debit a credit; mixed lot dates remain separate',async()=>{
 const h=harness({status:200,payload:{opportunities:[]}});await flush();
 const {pastDeadline,quoteDraft,requestIntroduction}=h.context.window.historyFixture;
 const now=Date.parse('2026-12-29T20:00:00Z');
 const row={opportunity_id:'fixture-expired',deadline:'2026-11-27'};
 assert.equal(pastDeadline(row,now),true);
 assert.equal(pastDeadline({...row,deadline:'2026-12-29'},now),false);
 const dated={...row,deadline:'2026-12-29',customer_scope:{deadline:'29 Aralık 2026, 10.00 (Çekya, UTC+1)'}};
 assert.equal(pastDeadline(dated,now),true);
 assert.equal(pastDeadline(dated,Date.parse('2026-12-29T08:59:59Z')),false);
 assert.equal(pastDeadline({...dated,reviewed_scope_stale:true},now),false);
 assert.equal(pastDeadline({...dated,deadline:'2026-12-30'},now),false);
 assert.equal(pastDeadline({...row,deadline:'2026-12-29T19:00:00Z'},now),true);
 assert.equal(pastDeadline({...row,deadline:'2026-12-29T19:00:00-05:00'},now),false);
 assert.equal(pastDeadline({...row,customer_scope:{deadline:'30 Aralık 2026'}},now),false);
 assert.equal(pastDeadline({...row,ted_earliest_lot_date:'2026-11-27'},now),false);
 assert.equal(quoteDraft(row),'');
 await requestIntroduction(row,{},{});assert.equal(h.writes(),0);
});
test('edited price inquiry is downloaded as UTF-8 without a credit or network request',async()=>{
 const h=harness({noToken:true});await flush();
 const ctx=h.context;
 let file,anchor,clicks=0;
 const host={document:{body:{appendChild(){}},createElement:()=>anchor={click(){clicks++}}},Blob,URL:{createObjectURL(b){file=b;return 'blob:fixture'}},setTimeout(){}};
 ctx.window.parent=host;host.document.getElementById=()=>null;ctx.window.frameElement=null;
 const create=ctx.document.createElement;ctx.document.createElement=tag=>{const el=create(tag);el.style={};el.addEventListener=(k,fn)=>el[k]=fn;Object.defineProperty(el,'childElementCount',{get:()=>el.children.length});return el};
 const run=vm.runInNewContext(source.replace('style();loadPortal();','window.draft=attachQuoteDraft;'),ctx);
 const card=create('article');
 ctx.window.draft(card,{product_name:'Çelik pompa',deadline:'2099-01-01',country:'DEU'});
 const panel=card.children[0];panel.open=true;panel.toggle();panel.toggle();
 const area=panel.children.find(n=>n.tag==='textarea');
 assert.match(area.value,/Çelik pompa/);area.value+='\nÖlçü: 2 adet';
 panel.children.find(n=>n.textContent.includes('Taslağı indir')).onclick();
 assert.equal(clicks,1);assert.match(anchor.download,/^fiyat-talebi-.*txt$/);
 assert.equal(await file.text(),area.value);
 assert.equal(h.writes()+h.feedCalls()+h.rpcCalls(),0);
});
for(const [label,post] of [['lost response',async()=>{throw Error('network')}],['incorrect identity',async()=>Response.json({status:'INTRODUCTION_REQUESTED',opportunity_id:'other',request_id:'x',request_status:'requested',credits_remaining:0})],['server failure',async()=>Response.json({status:'INTRODUCTION_SERVICE_UNAVAILABLE'},{status:503})]]){
 test(label+' cannot silently trigger a second debit',async()=>{
  const row={opportunity_id:'fixture-opportunity'};
  const h=harness({status:200,payload:{opportunities:[]},post,history:[[200,[]],[200,[]],[200,[{...row,request_id:'first',status:'requested'}]]]});await flush();
  const f=h.context.window.historyFixture;const button={},box={};
  await Promise.all([f.requestIntroduction(row,button,box),f.requestIntroduction(row,{},box)]);
  assert.equal(h.writes(),1);assert.match(button.textContent,/kontrol et/);assert.equal(f.pendingRequests.size,1);
  await button.onclick();await f.requestIntroduction(row,{},box);assert.equal(h.writes(),1);
  await button.onclick();assert.equal(f.pendingRequests.size,0);assert.equal(f.activeRequest(row).status,'requested');
  await f.requestIntroduction(row,{},box);assert.equal(h.writes(),1);assert.equal(h.timers.size,0);
 });
}
test('only the confirmed credit balance is displayed; a refunded request is not a success',async()=>{
 const row={opportunity_id:'fixture-opportunity'};
 const h=harness({status:200,payload:{opportunities:[]},post:async()=>Response.json({...row,status:'INTRODUCTION_REQUESTED',request_id:'x',request_status:'refunded',credits_remaining:2})});await flush();
 const f=h.context.window.historyFixture,button={},box={};await f.requestIntroduction(row,button,box);
 assert.equal(f.access().entitlement.contact_credits_remaining,2);assert.match(box.textContent,/iade/);
 assert.equal(h.writes(),1);assert.equal(h.timers.size,0);
});
test('reloading the same tab preserves an uncertain request without storing any access token',async()=>{
 const storage=new Map(),row={opportunity_id:'fixture-opportunity'};
 const options={status:200,payload:{opportunities:[]},storage,post:async()=>{throw Error('lost')}};
 const first=harness(options);await flush();await first.context.window.historyFixture.requestIntroduction(row,{},{});
 assert.equal(first.writes(),1);assert.doesNotMatch(JSON.stringify([...storage]),/synthetic-fixture/);
 const second=harness({...options,history:[[200,[]],[200,[{...row,status:'requested',request_id:'seen'}]]]});
 await flush();const f=second.context.window.historyFixture;
 await f.requestIntroduction(row,{},{});assert.equal(second.writes(),0);assert.equal(f.pendingRequests.size,1);
 await f.loadRequests();await f.requestIntroduction(row,{},{});assert.equal(second.writes(),0);
});
test('a blocked storage write fails before the credit operation',async()=>{
 const h=harness({status:200,payload:{opportunities:[]},storage:{get(){return null},set(){throw Error('denied')}}});
 await flush();const b={};await h.context.window.historyFixture.requestIntroduction({opportunity_id:'fixture-opportunity'},b,{});
 assert.equal(h.writes(),0);assert.equal(b.disabled,true);
});
test('a retried terminal request is reconciled by newer request time even if the server reuses the same UUID',async()=>{
 const row={opportunity_id:'fixture-reopened',request_id:'same-id',status:'refunded',requested_at:'2026-12-28T09:00:00Z'};
 const storage=new Map();
 const first=harness({storage,status:200,payload:{opportunities:[]},history:[[200,[row]]],post:async()=>{throw Error('lost')}});
 await flush();await first.context.window.historyFixture.requestIntroduction(row,{},{});assert.equal(first.writes(),1);
 const second=harness({storage,status:200,payload:{opportunities:[]},history:[[200,[row]],[200,[{...row,requested_at:'2026-12-29T09:00:00Z'}]]]});
 await flush();const state=second.context.window.historyFixture;assert.equal(state.pendingRequests.size,1);
 await state.requestIntroduction(row,{},{});assert.equal(second.writes(),0);
 await state.reload();
 assert.equal(state.pendingRequests.size,0);assert.equal(second.writes(),0);
});
