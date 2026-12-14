const {chromium,webkit}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..');
(async()=>{
 for(const [name,engine] of [['chromium',chromium],['webkit',webkit]]){
  const browser=await engine.launch(name==='chromium'&&process.env.GB_SYSTEM_CHROMIUM?{executablePath:process.env.GB_SYSTEM_CHROMIUM,args:['--no-sandbox']}:undefined);
  try{
   const page=await browser.newPage({viewport:{width:320,height:720},isMobile:true,hasTouch:true,serviceWorkers:'block'});
   let sectors=[],saves=0,reads=0,fail=true;
   await page.addInitScript(()=>{localStorage.setItem('gb_access_token','fixture');localStorage.setItem('gb_customer_onboarding_v1','done')});
   await page.route('**/*',route=>{
    const url=new URL(route.request().url());
    if(url.pathname.endsWith('/rpc/my_broker_access'))return route.fulfill({json:{entitlement:{plan_id:'free',active:true,sector_limit:1,all_sectors:false,contact_credits_remaining:0},preferences:{selected_sectors:sectors,selected_countries:['MZ']}}});
    if(url.pathname.endsWith('/rpc/my_introduction_requests'))return route.fulfill({json:[]});
    if(url.pathname.endsWith('/rpc/set_customer_preferences')){
      saves++;assert.deepEqual(route.request().postDataJSON(),{p_sectors:['electronics'],p_countries:['MZ']});
      if(fail)return route.fulfill({status:503,json:{}});
      sectors=['electronics'];return route.fulfill({json:{ok:true,sectors,countries:['MZ']}});
    }
    if(url.pathname==='/api/opportunities'){
      reads++;assert.deepEqual(sectors,['electronics']);
      return route.fulfill({json:{opportunities:[{opportunity_id:'fixture-mz',product_name:'Elektrik dağıtım malzemesi',country_code:'MZ',sector_id:'electronics',goods_status:'goods_candidate',market_region:'Afrika'}]}});
    }
    assert.equal(route.request().method(),'GET');
    if(url.hostname!=='fixture.invalid')return route.abort();
    const file=path.join(root,url.pathname==='/customer'?'web/customer-shell.html':url.pathname);
    return fs.existsSync(file)&&fs.statSync(file).isFile()?route.fulfill({path:file}):route.fulfill({status:404});
   });
   await page.goto('https://fixture.invalid/customer');const frame=page.frameLocator('#portal');
   await frame.getByRole('heading',{name:'Fırsatları görmek için sektörünü seç',exact:true}).waitFor();
   assert.equal(await frame.locator('.stats').isVisible(),false);
   assert.equal(await frame.locator('.cp-count').count(),0);
   assert.equal(reads+saves,0);
   await frame.locator('nav span').filter({hasText:'Fırsatlar'}).tap();
   const form=frame.locator('#pc form');
   await form.getByLabel('Sektör',{exact:true}).selectOption('electronics');
   const save=form.getByRole('button',{name:'Kaydet ve ilanları göster',exact:true});
   await save.tap();
   await frame.getByText('Seçim kaydedilemedi. Biraz sonra yeniden dene.',{exact:true}).waitFor();
   assert.equal(saves,1);assert.equal(reads,0);
   fail=false;await save.tap();
   await frame.getByRole('heading',{name:'Elektrik dağıtım malzemesi',exact:true}).waitFor();
   assert.equal(saves,2);assert.equal(reads,1);
   assert.equal(await frame.locator('nav span').count(),5);
   assert.ok(await frame.locator('nav span').last().evaluate(x=>x.getBoundingClientRect().right<=innerWidth+1));
   await frame.getByText('İlan ayrıntılarını aç',{exact:true}).tap();
   await frame.locator('.cp-scope[open]').waitFor();
   console.log('FIRST_SECTOR_MOBILE_PASS',name);
  }finally{await browser.close()}
 }
})().catch(e=>{console.error(e);process.exitCode=1});
