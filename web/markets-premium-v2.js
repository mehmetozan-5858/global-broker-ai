(function(){
'use strict';
function $id(id){return document.getElementById(id)}
function esc(v){return String(v==null?'':v).replace(/[&<>\"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c]})}
function uniq(a){return Array.from(new Set((a||[]).filter(Boolean)))}
var META={
'Avrupa':['https://images.unsplash.com/photo-1499856871958-5b9627545d1a?auto=format&fit=crop&w=1000&q=82','Pazar Analizini Gör'],
'Orta Doğu':['https://images.unsplash.com/photo-1512453979798-5ea266f8880c?auto=format&fit=crop&w=1000&q=82','Alıcıları İncele'],
'Çin / Doğu Asya':['https://images.unsplash.com/photo-1536663815808-535e2280d2c2?auto=format&fit=crop&w=1000&q=82','Fırsatları Gör'],
'ABD / Kuzey Amerika':['https://images.unsplash.com/photo-1485738422979-f5c462d49f74?auto=format&fit=crop&w=1000&q=82','Pazar Raporunu Gör'],
'Asya-Pasifik':['https://images.unsplash.com/photo-1506973035872-a4ec16b8e8d9?auto=format&fit=crop&w=1000&q=82','Detaylı Analiz'],
'Afrika':['https://images.unsplash.com/photo-1539650116574-75c0c6d73f6e?auto=format&fit=crop&w=1000&q=82','Fırsatları Keşfet'],
'Diğer':['https://images.unsplash.com/photo-1494412519320-aa613dfb7738?auto=format&fit=crop&w=1000&q=82','Pazarları İncele']
};
function pg(o){var t=((window.product&&window.product(o))||'')+' '+((window.title&&window.title(o))||'');t=t.toLowerCase();if(/medikal|medical|hospital|surgical/.test(t))return'Medikal';if(/gıda|food|grain|wheat|corn|tarım|agric/.test(t))return'Gıda / Tarım';if(/makine|machine|cnc|equipment|ekipman/.test(t))return'Makine';if(/tekstil|textile|garment|fabric/.test(t))return'Tekstil';if(/elektr|electr|cable|battery/.test(t))return'Elektrik';if(/inşaat|construction|building/.test(t))return'İnşaat';if(/kimya|chemical|fertilizer|gübre/.test(t))return'Kimya';return'Çeşitli Ürünler'}
function rows(){return Array.isArray(window.FILTERED)?window.FILTERED:[]}
function model(rws){var order=['Avrupa','Orta Doğu','Çin / Doğu Asya','ABD / Kuzey Amerika','Asya-Pasifik','Afrika','Diğer'];return order.map(function(r){var rr=rws.filter(function(o){return window.regionOf&&window.regionOf(o)===r});return{r:r,rr:rr,c:uniq(rr.map(window.country)),ct:uniq(rr.map(window.city).filter(function(x){return x&&x.indexOf('bilgisi yok')<0})),b:rr.filter(function(o){return o.buyer_verified===true}).length,ready:rr.filter(function(o){return window.completeness&&window.completeness(o)>=70}).length,g:uniq(rr.map(pg)).slice(0,3)}}).filter(function(x){return x.rr.length})}
function css(){if($id('pmv2css'))return;var s=document.createElement('style');s.id='pmv2css';s.textContent='.pm2hero{margin:-4px 0 16px;border-radius:20px;overflow:hidden;border:1px solid #294d64;min-height:230px;padding:24px 20px;display:flex;align-items:flex-end;background:linear-gradient(90deg,#061725f2,#06172577),url(https://images.unsplash.com/photo-1494412519320-aa613dfb7738?auto=format&fit=crop&w=1600&q=82) center/cover}.pm2hero small{color:#f0bb61;font-weight:900;letter-spacing:.16em}.pm2hero h3{font-size:32px;line-height:1.08;margin:7px 0 9px}.pm2hero p{margin:0;color:#d2dde4;line-height:1.45;max-width:640px}.pm2filters{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:14px}.pm2filters select{min-width:0;padding:11px;background:#0b2435;color:#fff;border:1px solid #31536a;border-radius:12px}.pm2grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}.pm2card{overflow:hidden;border-radius:18px;background:#0b2233;border:1px solid #31536a;box-shadow:0 16px 34px #0003}.pm2photo{height:140px;background-size:cover;background-position:center;position:relative}.pm2shade{position:absolute;inset:0;background:linear-gradient(0deg,#071827f7,#07182766)}.pm2title{position:absolute;left:14px;right:14px;bottom:12px}.pm2title h3{margin:0;font-size:21px}.pm2title p{margin:4px 0 0;color:#c8d4db;font-size:11px}.pm2stats{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:#17384d}.pm2stats div{background:#0b2233;padding:11px 8px;min-height:76px}.pm2stats b{display:block;color:#f1bd61;font-size:18px}.pm2stats div:last-child b{font-size:11px;color:#eef4f7}.pm2stats span{display:block;color:#8fa7b6;font-size:9px;margin-top:4px}.pm2meta{padding:10px 12px;color:#9cb0bd;font-size:10px;display:flex;justify-content:space-between;gap:8px}.pm2btn{min-height:44px;touch-action:manipulation;margin:0 12px 12px;width:calc(100% - 24px);padding:11px 13px;border-radius:11px;border:1px solid #d6a04d;background:#0d2739;color:#efbd65;font-weight:900;display:flex;justify-content:space-between}.pm2empty{padding:28px;text-align:center;border:1px dashed #31536a;border-radius:14px;color:#93a8b5}@media(max-width:720px){.pm2hero{min-height:200px;padding:18px 15px}.pm2hero h3{font-size:27px}.pm2filters{grid-template-columns:1fr 1fr}.pm2grid{grid-template-columns:1fr}.pm2stats{grid-template-columns:1fr 1fr}}';document.head.appendChild(s)}
function filters(rws){var cs=uniq(rws.map(window.country)).sort(),cts=uniq(rws.map(window.city).filter(function(x){return x&&x.indexOf('bilgisi yok')<0})).sort(),gs=uniq(rws.map(pg)).sort();return '<div class="pm2filters"><select id="pm2c"><option value="">Ülke · Tümü</option>'+cs.map(function(x){return'<option>'+esc(x)+'</option>'}).join('')+'</select><select id="pm2ct"><option value="">Şehir · Tümü</option>'+cts.map(function(x){return'<option>'+esc(x)+'</option>'}).join('')+'</select><select id="pm2g"><option value="">Ürün Grubu · Tümü</option>'+gs.map(function(x){return'<option>'+esc(x)+'</option>'}).join('')+'</select><select id="pm2s"><option value="">Durum · Tümü</option><option value="ready">Dosya %70+</option><option value="missing">Eksik dosya</option></select></div>'}
function card(x){var m=META[x.r]||META.Diğer,n=x.c.slice(0,3).join(', ')+(x.c.length>3?' +'+(x.c.length-3)+' ülke':'');return '<article class="pm2card"><div class="pm2photo" style="background-image:url(\''+m[0]+'\')"><div class="pm2shade"></div><div class="pm2title"><h3>'+esc(x.r)+'</h3><p>'+esc(n||'Kayıt yok')+'</p></div></div><div class="pm2stats"><div><b>'+x.rr.length+'</b><span>Aktif Fırsat</span></div><div><b>'+x.b+'</b><span>Doğrulanan Alıcı</span></div><div><b>'+x.ready+'</b><span>Dosya %70+</span></div><div><b>'+esc(x.g.join(' · ')||'Ayrıştırılıyor')+'</b><span>Öne Çıkan Ürünler</span></div></div><div class="pm2meta"><span>'+x.c.length+' ülke</span><span>'+(x.ct.length?x.ct.slice(0,2).join(', '):'Şehir bilgisi bekleniyor')+'</span></div><button class="pm2btn" type="button">Fırsatları Keşfet <span>›</span></button></article>'}
function renderCards(rws){
 var box=$id('pm2cards');if(!box)return;var a=model(rws);
 box.innerHTML=a.length?a.map(card).join(''):'<div class="pm2empty">Bu filtrede gösterilecek gerçek pazar kaydı yok.</div>';
 Array.from(box.querySelectorAll('.pm2btn')).forEach(function(button,i){
   button.setAttribute('aria-label',a[i].r+' fırsatlarını keşfet');
   button.onclick=function(){showRegion(a[i],button)};
 });
}
function showRegion(market,trigger){
 var content=$id('content'),title=$id('title');if(!content||!title||typeof window.groupedHtml!=='function')return;
 var saved=document.createDocumentFragment(),top=window.scrollY,previousTitle=title.textContent;
 while(content.firstChild)saved.appendChild(content.firstChild);
 title.textContent=market.r+' Fırsatları';
 content.innerHTML='<div class="pm2region"><button type="button" class="pm2btn pm2back">← Pazarlar’a dön</button><h3>'+esc(market.r)+' · '+market.rr.length+' fırsat</h3><p>Yalnız bu pazar ve seçili filtrelerle eşleşen kayıtlar.</p></div>'+window.groupedHtml(market.rr,'opps');
 var back=content.querySelector('.pm2back');
 back.onclick=function(){
   content.replaceChildren(saved);title.textContent=previousTitle;
   if(trigger.isConnected)trigger.focus({preventScroll:true});
   window.requestAnimationFrame(function(){window.scrollTo(0,top)});
 };
 window.scrollTo(0,0);
 back.focus({preventScroll:true});
}
function apply(){var c=$id('pm2c').value,ct=$id('pm2ct').value,g=$id('pm2g').value,st=$id('pm2s').value;var r=rows().filter(function(o){if(c&&window.country(o)!==c)return false;if(ct&&window.city(o)!==ct)return false;if(g&&pg(o)!==g)return false;if(st==='ready'&&window.completeness(o)<70)return false;if(st==='missing'&&window.completeness(o)>=70)return false;return true});renderCards(r)}
function show(){css();var home=$id('home'),panel=$id('panel'),title=$id('title'),content=$id('content');if(!panel||!content)return false;if(home)home.style.display='none';panel.style.display='block';if(title)title.textContent='Global Pazarlar';var r=rows();content.innerHTML='<section class="pm2hero"><div><small>KÜRESEL PAZARLAR</small><h3>Dünyadaki Ticaret Fırsatlarını Keşfedin</h3><p>Gerçek fırsatları bölge, ülke, şehir ve ürün grubuna göre inceleyin. Sayılar canlı veriden hesaplanır; boş pazarlar uydurma verilerle doldurulmaz.</p></div></section>'+filters(r)+'<div id="pm2cards" class="pm2grid"></div>';['pm2c','pm2ct','pm2g','pm2s'].forEach(function(id){$id(id).addEventListener('change',apply)});renderCards(r);window.scrollTo(0,0);return true}
window.__GB_PREMIUM_MARKETS=show;
})();
