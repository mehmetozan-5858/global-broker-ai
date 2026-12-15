const {chromium,webkit}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process');
const root=path.join(__dirname,'..');
const rows=JSON.parse(cp.execFileSync('python3',['-c',`
import json
from src.public_opportunity_projection import project_public_opportunity as p
def row(oid,code,deadline):
 return p(dict(source='WORLD_BANK',opportunity_id=oid,sector_id='electronics',country_code=code,goods_status='goods_candidate',submission_deadline_date=deadline,source_lot_selection_required=True,buyer_name='PRIVATE-BUYER',url='https://private.invalid'))
print(json.dumps([row('OP00485428','MZ','2027-01-27T00:00:00Z'),row('OP00452338','TZ','2027-04-30T00:00:00Z'),row('fixture-ordinary','MZ','2027-04-30T00:00:00Z'),row('OP00484178','MW','2027-01-18T00:00:00Z')]))
`],{cwd:root,encoding:'utf8'}));
(async()=>{
 for(const [name,engine] of [['chromium',chromium],['webkit',webkit]]){
  const b=await engine.launch(name==='chromium'&&process.env.GB_SYSTEM_CHROMIUM?{executablePath:process.env.GB_SYSTEM_CHROMIUM,args:['--no-sandbox']}:undefined);
  try{
   const p=await b.newPage({viewport:{width:390,height:814},isMobile:true,hasTouch:true,serviceWorkers:'block'});
   await p.addInitScript(()=>{localStorage.setItem('gb_access_token','fixture');localStorage.setItem('gb_customer_onboarding_v1','done')});
   await p.route('**/*',r=>{const u=new URL(r.request().url());
     if(u.pathname.endsWith('/rpc/my_broker_access'))return r.fulfill({json:{entitlement:{plan_id:'free',all_sectors:false,contact_credits_remaining:0},preferences:{selected_sectors:['electronics'],selected_countries:[]}}});
     if(u.pathname.endsWith('/rpc/my_introduction_requests'))return r.fulfill({json:[]});
     if(u.pathname==='/api/opportunities')return r.fulfill({json:{opportunities:rows}});
     assert.equal(r.request().method(),'GET');
     if(u.hostname!=='fixture.invalid')return r.abort();
     const file=path.join(root,u.pathname==='/customer'?'web/customer-shell.html':u.pathname);
     return fs.existsSync(file)&&fs.statSync(file).isFile()?r.fulfill({path:file}):r.fulfill({status:404});
   });
   await p.goto('https://fixture.invalid/customer');const f=p.frameLocator('#portal');
   await f.locator('nav span').filter({hasText:'Fırsatlar'}).tap();
   const mz=f.locator('.cp-card').filter({hasText:'Elektrik dağıtım şebekesi malzemeleri'});
   await mz.getByText('5 lot · 81 ürün/teslim yeri satırı · 3 miktar farkı',{exact:true}).first().waitFor();
   await mz.locator('.cp-scope > summary').tap();
   assert.equal(await mz.locator('.cp-scope-items > li').count(),12);
   assert.equal(await mz.locator('.cp-scope-items > li ul > li').count(),81);
   await mz.locator('.cp-scope-items details summary').first().tap();
   await mz.getByText('Sofala: 10.000 adet',{exact:true}).first().waitFor();
   assert.match(await mz.innerText(),/Maputo, UTC\+2/);
   assert.match(await mz.innerText(),/92\.015.*63\.215/);
   assert.doesNotMatch(await mz.innerText(),/PRIVATE-|01-27T00:00:00Z|Kalem kapsamı inceleme bekliyor/);
   const tz=f.locator('.cp-card').filter({hasText:'Proje ofisi için bilişim ve çevrim içi toplantı ekipmanı'});
   await tz.getByText('199.061.280 TZS (imzalanan sözleşme bedeli)',{exact:true}).first().waitFor();
   assert.equal(await tz.getByRole('button',{name:'Araştırma kaydı'}).isDisabled(),true);
   assert.doesNotMatch(await tz.innerText(),/30 Nisan 2027|Paket yükselt/);
   await f.getByText('30 Nisan 2027',{exact:true}).first().waitFor();
   const mw=f.locator('.cp-card').filter({hasText:'Meteoroloji ekipmanı tedariki'});
   await mw.getByText('2 lot · 17 ürün kalemi',{exact:true}).first().waitFor();
   await mw.locator('.cp-scope > summary').tap();
   assert.equal(await mw.locator('.cp-scope-items > li').count(),17);
   assert.match(await mw.innerText(),/27\.500 adet/);
   assert.match(await mw.innerText(),/teklif dosyası ücretli/);
   console.log('REVIEWED_DOSSIER_MOBILE_PASS',name);
  } finally { await b.close(); }
 }
})().catch(e=>{console.error(e);process.exitCode=1});
