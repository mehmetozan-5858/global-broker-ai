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
