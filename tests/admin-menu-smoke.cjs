/* The admin shell, auth gates and API use entirely local fixtures. */
const {chromium,webkit}=require('playwright');
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.join(__dirname,'..'),row={id:'fixture-opportunity',title_tr:'Test Elektrik Alımı',product_name:'Elektrik malzemesi',country_name:'Mozambique','buyer-country':'Mozambique',market_region:'Afrika',source:'WORLD_BANK'};
const otherMarkets=['Avrupa','Orta Doğu','Çin / Doğu Asya','ABD / Kuzey Amerika','Asya-Pasifik','Diğer'];
const otherRows=otherMarkets.map((region,i)=>({title_tr:'Test pazar '+i,'buyer-country':'Ülke '+i,market_region:region,source:'WORLD_BANK'}));
const rows=[row,...otherRows];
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
            return r.fulfill({json:{opportunities:rows}});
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
        await frame.locator('#stOpp').getByText(String(rows.length),{exact:true}).waitFor();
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
          const marketBack=frame.locator('.pm2back'),dossierBack=frame.locator('.gbd-back'),dossier=frame.locator('.gbd-dossier');
          for(const item of rows){
            await frame.getByRole('button',{name:item.market_region+' fırsatlarını keşfet',exact:true}).tap();
            await frame.locator('#title').getByText(item.market_region+' Fırsatları',{exact:true}).waitFor();
            assert.equal(await frame.locator('#content .opp').count(),1);
            await frame.locator('#content .opp').getByRole('button',{name:'Dosyayı aç →'}).tap();
            await dossier.getByRole('heading',{name:item.title_tr,exact:true}).waitFor();
            assert.equal(await dossier.getByRole('link',{name:'Bu fırsata teklif kaydet →'}).count(),item.id?1:0);
            await dossierBack.tap();await frame.locator('#title').getByText(item.market_region+' Fırsatları',{exact:true}).waitFor();
            await marketBack.tap();await frame.locator('#title').getByText('Global Pazarlar',{exact:true}).waitFor();
          }
          const country=frame.locator('#pm2c');
          await country.selectOption('Mozambique');
          assert.equal(await frame.locator('.pm2card').count(),1);
          await frame.getByRole('button',{name:'Afrika fırsatlarını keşfet',exact:true}).tap();
          await marketBack.tap();
          assert.equal(await country.inputValue(),'Mozambique');
          assert.equal(await frame.locator('.pm2card').count(),1);
          await go('Fırsatlar','opps');
          const opp=frame.locator('.brCard').filter({has:frame.getByRole('heading',{name:row.title_tr,exact:true})});
          await opp.getByRole('button',{name:'Dosyayı aç →'}).tap();await dossier.getByRole('heading',{name:row.title_tr,exact:true}).waitFor();
          await dossierBack.tap();await opp.waitFor();
          await frame.getByRole('link',{name:'Fırsat Dosyaları',exact:true}).tap();await opp.waitFor();
          await go('Rapor','report');await frame.getByRole('heading',{name:'Yönetici Özeti',exact:true}).waitFor();
          const priority=frame.locator('.gbp-item').filter({hasText:row.title_tr});
          await priority.getByRole('button',{name:'Dosyayı aç →'}).tap();await dossier.getByRole('heading',{name:row.title_tr,exact:true}).waitFor();
          await dossierBack.tap();await priority.waitFor();
          await go('Ayarlar','settings');await frame.getByRole('heading',{name:'Sistem Politikaları',exact:true}).waitFor();
          assert.equal(await frame.getByRole('link',{name:'Hesap ayarları',exact:true}).getAttribute('href'),'/account');
          assert.equal(await frame.getByRole('link',{name:'Güvenlik ve iki aşamalı doğrulama',exact:true}).getAttribute('href'),'/security');
          await go('Ana Sayfa','home');await frame.getByRole('heading',{name:'Broker Operasyon Merkezi',exact:true}).waitFor();
          const box=await nav.boundingBox();assert.ok(box&&box.y+box.height<=741&&box.width<=width);
        }
        assert.ok(feedCalls>=1);await page.close();
      }
      console.log('ADMIN_MENU_TOUCH_AND_AUTH_PASS',name);
    } finally {await browser.close()}
  }
})().catch(e=>{console.error(e);process.exitCode=1});
