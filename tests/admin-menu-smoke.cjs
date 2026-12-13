/* The admin shell, auth gates and API use entirely local fixtures. */
const {chromium,webkit}=require('playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..'),row={id:'fixture-opportunity',title_tr:'Test Elektrik Alımı',product_name:'Elektrik malzemesi',country_name:'Mozambique','buyer-country':'Mozambique',market_region:'Afrika',source:'WORLD_BANK'};
(async()=>{
  for(const [name,engine] of (process.env.GB_CHROMIUM_ONLY?[['chromium',chromium]]:[['chromium',chromium],['webkit',webkit]])){
    const browser=await engine.launch(name==='chromium'&&process.env.GB_SYSTEM_CHROMIUM?{executablePath:process.env.GB_SYSTEM_CHROMIUM,args:['--no-sandbox']}:undefined);
    try{
      for(const [role,aal,expected] of [['admin','aal2','allowed'],['member','aal2','denied'],['admin','aal1','mfa'],[null,null,'signin']]){
        const page=await browser.newPage({viewport:{width:390,height:740},isMobile:true,hasTouch:true,serviceWorkers:'block'});
        let feedCalls=0;
        page.on('pageerror',e=>console.error('pageerror:',e.stack));
        const token='test.'+Buffer.from(JSON.stringify({aal})).toString('base64url')+'.test';
        if(role)await page.addInitScript(t=>localStorage.setItem('gb_access_token',t),token);
        await page.route('**/*',r=>{
          const u=new URL(r.request().url());
          if(u.pathname==='/auth/v1/user')return r.fulfill({json:{id:'fixture-user'}});
          if(u.pathname==='/rest/v1/user_roles')return r.fulfill({json:[{role}]});
          if(u.pathname==='/api/admin_opportunities'){
            feedCalls++;assert.equal(r.request().headers().authorization,'Bearer '+token);
            return r.fulfill({json:{opportunities:[row]}});
          }
          if(u.hostname!=='fixture.invalid')return r.abort();
          const file=path.join(root,u.pathname==='/app'?'web/app-shell.html':u.pathname);
          return fs.existsSync(file)&&fs.statSync(file).isFile()?r.fulfill({path:file}):r.fulfill({status:404});
        });
        await page.goto('https://fixture.invalid/app');
        const nav=page.getByRole('navigation',{name:'Yönetici ana menüsü'});
        if(expected!=='allowed'){
          if(expected==='denied')await page.getByText('Bu oturum yönetici yetkisine sahip değil.').waitFor();
          else await page.waitForURL(expected==='mfa'?'**/security?next=/app':'**/account?next=/app');
          assert.equal(await nav.isVisible(),false);assert.equal(feedCalls,0);await page.close();continue;
        }
        const frame=page.frameLocator('#app');
        await frame.locator('#stOpp').getByText('1',{exact:true}).waitFor();
        await page.waitForFunction(()=>typeof document.getElementById('app').contentWindow.__GB_PREMIUM_MARKETS==='function');
        assert.equal(await frame.locator('.footerbar').isVisible(),false);
        assert.equal(await nav.getByRole('button',{name:'Ana Sayfa'}).getAttribute('aria-current'),'page');
        for(const width of [320,390]){
          await page.setViewportSize({width,height:740});
          const go=async(label,key)=>{
            const button=nav.getByRole('button',{name:label,exact:true});await button.tap();
            await nav.locator('[aria-current="page"]').filter({hasText:label}).waitFor({timeout:3500});
            assert.equal(await button.getAttribute('aria-current'),'page');
            assert.equal(await nav.locator('[aria-current=page]').count(),1);
            assert.equal(await frame.locator(key==='home'?'#home':'#panel').isVisible(),true);
          };
          await go('Pazarlar','markets');await frame.getByText('Dünyadaki Ticaret Fırsatlarını Keşfedin',{exact:true}).waitFor();
          await go('Fırsatlar','opps');await frame.getByRole('heading',{name:'Test Elektrik Alımı',exact:true}).waitFor();
          await go('Rapor','report');await frame.getByRole('heading',{name:'Yönetici Özeti',exact:true}).waitFor();
          await go('Ayarlar','settings');await frame.getByRole('heading',{name:'Sistem Politikaları',exact:true}).waitFor();
          await go('Ana Sayfa','home');await frame.getByRole('heading',{name:'Broker Operasyon Merkezi',exact:true}).waitFor();
          const box=await nav.boundingBox();assert.ok(box&&box.y+box.height<=741&&box.width<=width);
        }
        assert.ok(feedCalls>=1);await page.close();
      }
      console.log('ADMIN_MENU_TOUCH_AND_AUTH_PASS',name);
    } finally {await browser.close()}
  }
})().catch(e=>{console.error(e);process.exitCode=1});
