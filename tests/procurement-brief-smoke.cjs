/* Auth and feed are synthetic. The reviewed facts come from the production Python module. */
const {chromium,webkit}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),cp=require('node:child_process');
const root=path.join(__dirname,'..');
const data=JSON.parse(cp.execFileSync('python3',['-c',`
import json
from src.procurement_brief import build_procurement_brief
rows=[]
for i,form in enumerate(('result','competition')):
 r={'id':str(i),'publication-number':'828220-2026' if i else '828221-2026','source':'TED','form-type':form,'title_tr':'Makine / ekipman alımı','title_original':'Machinery notice result' if not i else 'Workshop tender','demand_summary_tr':'Makine / ekipman alımı. Kategori / ürün grubu: '+'43800000 '*30,'notice_context':{'call_for_tenders':bool(i),'research_only':not i,'label_tr':'İhale çağrısı' if i else 'Sonuç ilanı — yeni alım çağrısı değil'},'market_region':'Avrupa','buyer-country':'DEU','notice_number':str(i)}
 r['procurement_brief']=build_procurement_brief(r)
 rows.append(r)
print(json.dumps(rows))
`],{cwd:root,encoding:'utf8'}));
(async()=>{
 for(const [name,engine] of [['chromium',chromium],['webkit',webkit]]){
  const b=await engine.launch(name==='chromium'&&process.env.GB_SYSTEM_CHROMIUM?{executablePath:process.env.GB_SYSTEM_CHROMIUM,args:['--no-sandbox']}:undefined);
  try{
   const page=await b.newPage({viewport:{width:390,height:810},isMobile:true,hasTouch:true,serviceWorkers:'block'});
   await page.addInitScript(t=>localStorage.setItem('gb_access_token',t),'mock.'+Buffer.from('{"aal":"aal2"}').toString('base64url')+'.mock');
   await page.route('**/*',r=>{const u=new URL(r.request().url());if(u.pathname==='/auth/v1/user')return r.fulfill({json:{id:'fixture'}});
    if(u.pathname==='/rest/v1/user_roles')return r.fulfill({json:[{role:'admin'}]});
    if(u.pathname==='/api/admin_opportunities')return r.fulfill({json:{opportunities:data}});
    if(u.hostname!=='fixture.invalid')return r.abort();
    const file=path.join(root,u.pathname==='/app'?'web/app-shell.html':u.pathname);
    return fs.existsSync(file)&&fs.statSync(file).isFile()?r.fulfill({path:file}):r.fulfill({status:404});
   });
   await page.goto('https://fixture.invalid/app');const frame=page.frameLocator('#app');
   await frame.locator('#stOpp').getByText('2',{exact:true}).waitFor();
   await page.waitForFunction(()=>typeof document.querySelector('#app').contentWindow.__GB_PREMIUM_MARKETS==='function');
   await page.getByRole('button',{name:'Pazarlar',exact:true}).tap();
   await frame.getByRole('button',{name:'Avrupa fırsatlarını keşfet',exact:true}).tap();
   const first=frame.locator('.opp').filter({hasText:'Machinery notice result'}), card=frame.locator('.opp').filter({hasText:'Weilheim eğitim merkezi için atölye ve eğitim ekipmanı'});
   await first.locator('.gb-ready-badge').waitFor();await card.locator('.gb-ready-badge').waitFor();
   assert.match(await first.innerText(),/Sonuç ilanı/);
   assert.doesNotMatch(await card.innerText(),/Sonuç ilanı|43800000/);
   await card.getByRole('button',{name:'Dosyayı aç →'}).tap();
   const dossier=frame.locator('.gbd-dossier');
   await dossier.getByText('Resmî kalemler · 33',{exact:true}).waitFor();
   assert.equal(await dossier.locator('ol li').count(),33);
   await dossier.getByText('LOT-0016 · MIG/MAG kaynak sistemi',{exact:true}).waitFor();
   await dossier.getByText('1.167.000 EUR (KDV hariç, ihale toplam tahmini)',{exact:true}).waitFor();
   assert.equal(await dossier.getByRole('link',{name:'Şartname portalı'}).count(),1);
   console.log('SOURCE_BRIEF_MOBILE_PASS',name);
  } finally { await b.close(); }
 }
})().catch(e=>{console.error(e);process.exitCode=1});
