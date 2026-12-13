/* Exercises the actual iframe shell and its navigation using synthetic responses. */
const {chromium,webkit}=require('playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..');
const fixture=[
  {opportunity_id:'mz',product_name:'Elektrik dağıtım malzemesi',country:'Mozambik',country_code:'MZ',market_region:'Afrika',sector_id:'electronics',goods_status:'goods_candidate'},
  {opportunity_id:'de',product_name:'Almanya elektrik ekipmanı',country:'Almanya',country_code:'DE',market_region:'Avrupa',sector_id:'electronics',goods_status:'goods_candidate'},
  {opportunity_id:'other',product_name:'Paket dışı mobilya',country:'Mozambik',country_code:'MZ',market_region:'Afrika',sector_id:'furniture',goods_status:'goods_candidate'}
];
(async()=>{
 for(const [name,engine] of (process.env.GB_CHROMIUM_ONLY?[['chromium',chromium]]:[['chromium',chromium],['webkit',webkit]])){
  const browser=await engine.launch(name==='chromium'&&process.env.GB_SYSTEM_CHROMIUM?{executablePath:process.env.GB_SYSTEM_CHROMIUM,args:['--no-sandbox']}:undefined);
  try{
   const page=await browser.newPage({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
   let mode='ok',reads=0,settle;
   await page.addInitScript(()=>{localStorage.setItem('gb_access_token','synthetic-fixture-only');localStorage.setItem('gb_customer_onboarding_v1','done')});
   await page.route('**/*',async r=>{
    const u=new URL(r.request().url());
    if(u.pathname.endsWith('/rpc/my_broker_access'))return r.fulfill({json:{entitlement:{all_sectors:false,plan_id:'free',contact_credits_remaining:0},preferences:{selected_sectors:['electronics'],selected_countries:['MZ']}}});
    if(u.pathname.endsWith('/rpc/my_introduction_requests'))return r.fulfill({json:[]});
    if(u.pathname==='/api/opportunities'){
     reads++;assert.equal(r.request().headers().authorization,'Bearer synthetic-fixture-only');
     if(mode==='defer')await new Promise(resolve=>{settle=resolve});
     return r.fulfill({status:mode===401?401:mode===503?503:200,json:{opportunities:mode==='empty'?[]:fixture}});
    }
    assert.equal(r.request().method(),'GET');
    if(u.hostname!=='fixture.invalid')return r.abort();
    const file=path.join(root,u.pathname==='/customer'?'web/customer-shell.html':u.pathname);
    return fs.existsSync(file)&&fs.statSync(file).isFile()?r.fulfill({path:file}):r.fulfill({status:404});
   });
   const frame=page.frameLocator('#portal');
   const ops=()=>frame.locator('nav span').filter({hasText:'Fırsatlar'}).click();
   const markets=()=>frame.locator('#cards .card').filter({hasText:'Global Pazarlar'}).click();
   const home=()=>frame.locator('nav span').filter({hasText:'Ana Sayfa'}).click();
   mode='defer';await page.goto('https://fixture.invalid/customer');await ops();
   await frame.locator('#pc').getByText('Fırsatlar yükleniyor',{exact:true}).waitFor();
   settle();await frame.locator('#pc').getByText('Elektrik dağıtım malzemesi',{exact:true}).waitFor();
   assert.equal(await frame.locator('#pc .cp-card').count(),1);
   await home();await markets();await frame.locator('#pc').getByRole('button',{name:'Afrika · 1 fırsat'}).click();
   await frame.locator('#pc').getByText('Elektrik dağıtım malzemesi',{exact:true}).waitFor();
   await frame.locator('#pc').getByRole('button',{name:'Avrupa · 0 fırsat'}).click();
   await frame.locator('#pc').getByText('Bu filtrelerle eşleşen fırsat yok.',{exact:true}).waitFor();
   await ops();await frame.locator('#pc').getByText('Elektrik dağıtım malzemesi',{exact:true}).waitFor();
   assert.equal(reads,1);
   for(const [status,label] of [[401,'Yeniden giriş yapın'],[503,'Fırsatlar yüklenemedi'],['empty','Bu filtrelerle eşleşen fırsat yok.']]){
    mode=status;await page.goto('https://fixture.invalid/customer');await ops();
    await frame.locator('#pc').getByText(label,{exact:true}).waitFor();
    assert.equal(await frame.locator('#pc .cp-card').count(),0);
    await home();await markets();await frame.locator('#pc').getByText(label,{exact:true}).waitFor();
    if(status!== 'empty')assert.equal(await frame.locator('#pc .cp-count').count(),0);
   }
   console.log('CUSTOMER_MENU_FEED_PASS',name);
  }finally{await browser.close()}
 }
})().catch(e=>{console.error(e);process.exitCode=1});
