const test=require('node:test'),assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../web/customer-portal.js'),'utf8');
const flush=async()=>{for(let i=0;i<8;i++)await new Promise(r=>setImmediate(r))};
function harness({status=503,payload={},noToken=false,network=false,hung=false,invalidJSON=false,requestMode='ok'}={}){
 const ids=new Map(),all=[],timers=new Map();let timerId=0,feedCalls=0,rpcCalls=0;
 function element(tag){const node={tag,children:[],textContent:'',setAttribute(){},appendChild(child){this.children.push(child)},remove(){ids.delete(this.id)}};Object.defineProperty(node,'id',{get(){return this._id},set(id){this._id=id;ids.set(id,this)}});all.push(node);return node}
 const parent={insertBefore(node){ids.set(node.id,node)}},cards=element('section');cards.id='cards';cards.parentNode=parent;
 for(const id of ['cpCountry','cpQuality','cpQuery','cpResults','cpCount']){
  const control=element('div');control.id=id;control.value='';control.addEventListener=(name,handler)=>{control[name]=handler};
 }
 const response=(code,data)=>({ok:code>=200&&code<300,status:code,json:async()=>{if(invalidJSON&&code===status)throw Error('PRIVATE SERVER TRACE');return data}});
 const fetch=async(url,opts)=>{
  if(hung)return new Promise((resolve,reject)=>opts.signal.addEventListener('abort',()=>reject(Error('aborted'))));
  if(url.includes('/rpc/')){rpcCalls++;if(url.includes('my_introduction_requests')){if(requestMode==='network')throw Error('PRIVATE HISTORY TRACE');if(requestMode==='http503')return response(503,{message:'PRIVATE HISTORY TRACE'});if(requestMode==='malformed')return response(200,{});if(requestMode==='duplicate')return response(200,[{opportunity_id:'same',status:'requested'},{opportunity_id:'same',status:'introduced'}]);if(requestMode==='invalid')return response(200,[{opportunity_id:'same'}]);return response(200,[])}return response(200,{entitlement:{all_sectors:true},preferences:{}})}
  feedCalls++;if(network)throw Error('PRIVATE NETWORK ERROR');return response(status,payload);
 };
 const context={window:{},document:{getElementById:id=>ids.get(id)||null,createElement:element,head:{appendChild(){}}},localStorage:{getItem:()=>noToken?'':'synthetic-fixture'},fetch,AbortController,setTimeout:(fn,ms)=>{timers.set(++timerId,{fn,ms});return timerId},clearTimeout:id=>timers.delete(id),console};
 vm.runInNewContext(source,context);
 return {ids,all,timers,text:()=>{const walk=n=>n.textContent+' '+n.children.map(walk).join(' ');return walk(ids.get('customerSearch'))},feedCalls:()=>feedCalls,rpcCalls:()=>rpcCalls};
}
for(const [status,label] of [[401,'Yeniden giriş yapın'],[403,'Hesap erişiminizi kontrol edin'],[429,'İstek sınırına ulaşıldı'],[503,'Fırsatlar yüklenemedi']]){
 test('feed status '+status+' is distinct from an empty result',async()=>{const h=harness({status});await flush();assert.match(h.text(),new RegExp(label));assert.doesNotMatch(h.text(),/eşleşen fırsat yok|PRIVATE/);assert.equal(h.timers.size,0);assert.equal(h.feedCalls(),1)});
}
test('missing session prompts login without network calls',async()=>{const h=harness({noToken:true});await flush();assert.match(h.text(),/Yeniden giriş yapın/);assert.equal(h.feedCalls()+h.rpcCalls(),0);assert.equal(h.all.find(n=>n.tag==='a').href,'/account?next=%2Fcustomer')});
test('network errors and malformed successful payloads never become empty lists',async()=>{for(const options of [{network:true},{status:200,payload:{}},{status:200,payload:{opportunities:[null]}},{status:200,invalidJSON:true}]){const h=harness(options);await flush();assert.match(h.text(),/Fırsatlar yüklenemedi/);assert.doesNotMatch(h.text(),/PRIVATE/);assert.equal(h.timers.size,0)}});
test('non-JSON unauthorized response still prompts login',async()=>{const h=harness({status:401,invalidJSON:true});await flush();assert.match(h.text(),/Yeniden giriş yapın/)});
test('bounded access requests abort and release all timers',async()=>{const h=harness({hung:true});assert.ok(h.timers.size>0);for(const timer of [...h.timers.values()]){assert.equal(timer.ms,15000);timer.fn()}await flush();assert.match(h.text(),/Fırsatlar yüklenemedi/);assert.equal(h.timers.size,0)});
test('rapid retry clicks start one additional read and no writes',async()=>{const h=harness();await flush();const retry=h.all.find(n=>n.tag==='button');retry.onclick();retry.onclick();await flush();assert.equal(h.feedCalls(),2);assert.equal(h.rpcCalls(),4);assert.equal(h.timers.size,0);assert.match(h.text(),/Fırsatlar yüklenemedi/)});

test('unreadable introduction request history never renders actionable opportunity feed',async()=>{
 for(const requestMode of ['network','http503','malformed','duplicate','invalid']){
  const h=harness({requestMode,status:200,payload:{opportunities:[]}});
  await flush();
  assert.match(h.text(),/Fırsatlar yüklenemedi/,requestMode);
  assert.doesNotMatch(h.text(),/PRIVATE|eşleşen fırsat yok/,requestMode);
  assert.equal(h.feedCalls(),0,requestMode);
  assert.equal(h.timers.size,0,requestMode);
 }
});

test('published product detail is displayed and searchable in customer cards',async()=>{
 const h=harness({status:200,payload:{opportunities:[
  {goods_status:'goods_candidate',product_name:'CPV-123',public_product_detail:'Endüstriyel pompa seti'},
  {goods_status:'goods_candidate',product_name:'Yedek vana'}
 ]}});
 await flush();
 assert.ok(h.all.some(n=>n.tag==='h3'&&n.textContent==='Endüstriyel pompa seti'));
 const query=h.ids.get('cpQuery');
 query.value='pompa';query.input();
 assert.equal(h.ids.get('cpCount').textContent,'1 fırsat');
 query.value='CPV-123';query.input();
 assert.equal(h.ids.get('cpCount').textContent,'1 fırsat');
});

test('filter zero shows the account total and can be reset', async () => {
 const h = harness({status: 200, payload: {opportunities: [
  {goods_status: 'goods_candidate', product_name: 'Pompa'}
 ]}});
 await flush();
 const query = h.ids.get('cpQuery');
 query.value = 'vana';
 query.input();
 assert.equal(h.ids.get('cpCount').textContent, '0 fırsat');
 assert.ok(h.all.some(node => node.innerHTML?.includes('Hesap kapsamınızda 1 fırsat var.')));
 h.all.find(node => node.textContent === 'Filtreleri temizle').onclick();
 assert.equal(h.ids.get('cpCount').textContent, '1 fırsat');
});
