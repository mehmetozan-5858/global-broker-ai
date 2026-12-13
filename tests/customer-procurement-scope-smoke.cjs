const {chromium,webkit}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const root=path.join(__dirname,'..');
const rows=JSON.parse(cp.execFileSync('python3',['-c',`
import json
from src.public_opportunity_projection import project_public_opportunity as p
r={'source':'TED','form-type':'competition','publication-number':'828220-2026','sector_id':'machinery','country_code':'DE','goods_status':'goods_candidate','product_name':'Makine / ekipman alımı','buyer_name':'PRIVATE-BUYER','official_url':'https://private.invalid','opportunity_id':'gb_9abdf6093b1978ac0c9c8933d68e4574','ted_lot_selection_required':True}
generic=[dict(opportunity_id='fixture-'+str(i),sector_id='machinery',country_code='DE',product_name=f'ZZ Örnek {i:02}',goods_status='goods_candidate') for i in range(26)]
print(json.dumps([p(r),*map(p,generic),p(dict(r,sector_id='food'))]))
`],{cwd:root,encoding:'utf8'}));
(async()=>{
 for(const [name,engine] of [['chromium',chromium],['webkit',webkit]]){
  const b=await engine.launch(name==='chromium'&&process.env.GB_SYSTEM_CHROMIUM?{executablePath:process.env.GB_SYSTEM_CHROMIUM,args:['--no-sandbox']}:undefined);
  try{
   const p=await b.newPage({viewport:{width:390,height:814},isMobile:true,hasTouch:true,serviceWorkers:'block'});
   let requests=0;
   await p.addInitScript(()=>{localStorage.setItem('gb_access_token','fixture');localStorage.setItem('gb_customer_onboarding_v1','done')});
   await p.route('**/*',r=>{const u=new URL(r.request().url());
     if(u.pathname.endsWith('/rpc/my_broker_access'))return r.fulfill({json:{entitlement:{plan_id:'free',all_sectors:false,contact_credits_remaining:0},preferences:{selected_sectors:['machinery'],selected_countries:['DE']}}});
     if(u.pathname.endsWith('/rpc/my_introduction_requests'))return r.fulfill({json:[]});
     if(u.pathname==='/api/opportunities'){requests++;assert.equal(r.request().headers().authorization,'Bearer fixture');return r.fulfill({json:{opportunities:rows}})}
     assert.equal(r.request().method(),'GET');
     if(u.hostname!=='fixture.invalid')return r.abort();
     const file=path.join(root,u.pathname==='/customer'?'web/customer-shell.html':u.pathname);
     return fs.existsSync(file)&&fs.statSync(file).isFile()?r.fulfill({path:file}):r.fulfill({status:404});
   });
   await p.goto('https://fixture.invalid/customer');const f=p.frameLocator('#portal');
   await f.locator('nav span').filter({hasText:'Fırsatlar'}).tap();
   const card=f.locator('.cp-card').filter({has:f.getByRole('heading',{name:'Atölye ve mesleki eğitim ekipmanı',exact:true})});
   await card.waitFor();assert.equal(await f.locator('.cp-card').count(),24);
   await card.locator('summary').tap();await card.getByText('MIG/MAG kaynak sistemi',{exact:true}).waitFor();
   assert.equal(await card.locator('.cp-scope-items li').count(),33);
   assert.match(await card.innerText(),/1\.167\.000 EUR/);assert.doesNotMatch(await card.innerText(),/PRIVATE-|private\.invalid/);
   assert.equal(await card.getByRole('button',{name:'Paket yükselt',exact:true}).isVisible(),true);
   const q=f.locator('#cpQuery');await q.fill('MIG/MAG');assert.equal(await f.locator('.cp-card').count(),1);
   await q.fill('');await f.getByRole('button',{name:'Sonraki',exact:true}).tap();
   await f.getByText('Sayfa 2 / 2',{exact:true}).waitFor();assert.equal(await f.locator('.cp-card').count(),3);
   assert.equal(requests,1);console.log('CUSTOMER_SCOPE_MOBILE_PASS',name);
  } finally { await b.close(); }
 }
})().catch(e=>{console.error(e);process.exitCode=1});
