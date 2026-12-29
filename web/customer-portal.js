(function(){
"use strict";

var SB_URL='https://yhzdqrqzjruduohypvqf.supabase.co';
var SB_KEY='sb_publishable_fFtN0JmDBp8TP01lKJhTFQ_sx6mkt-w';
var accessState=null;
var requestState=null;
var pendingRequests=new Map(),pendingKey='gb:pending-introduction:v1',pendingStorageOK=true;
try{
  var savedPending=JSON.parse(sessionStorage.getItem(pendingKey)||'[]');
  if(!Array.isArray(savedPending)||savedPending.some(function(pair){return !Array.isArray(pair)||typeof pair[0]!=='string'||!pair[0]||pair[0].length>200||!(pair[1]===null||typeof pair[1]==='string')||pair.length>3||pair[2]!=null&&typeof pair[2]!=='string'}))throw new Error('pending');
  pendingRequests=new Map(savedPending.map(function(pair){return [pair[0],{id:pair[1],at:pair[2]||null}]}));
}catch(ignore){pendingStorageOK=false}
function persistPending(){
  if(!pendingStorageOK)return false;
  try{sessionStorage.setItem(pendingKey,JSON.stringify(Array.from(pendingRequests,function(pair){return [pair[0],pair[1].id,pair[1].at]})));return true}
  catch(ignore){pendingStorageOK=false;return false}
}
function clearPending(id){pendingRequests.delete(id);persistPending()}
var activeStatuses=['requested','verifying','buyer_consent_pending','approved','introduced'];
var knownStatuses=activeStatuses.concat(['declined','expired','refunded']);
var regions=['Avrupa','Orta Doğu','Çin / Doğu Asya','ABD / Kuzey Amerika','Asya-Pasifik','Afrika','Diğer Pazarlar'];
var currentView='home', searchPanel=null, marketList=null, regionFilter=null, resetFilters=null;
function regionOf(row){return regions.indexOf(row.market_region)>=0?row.market_region:'Diğer Pazarlar'}
function placePanel(panel){
  var cards=document.getElementById('cards'),slot=document.getElementById('pc');
  if(currentView!=='home'&&slot){slot.textContent='';slot.appendChild(panel)}
  else if(panel.className.indexOf('cp-first-sector')!==-1&&document.querySelector('.hero')){
    var hero=document.querySelector('.hero');hero.parentNode.insertBefore(panel,hero);
  }else if(cards)cards.parentNode.insertBefore(panel,cards);
}
function showFeed(view){
  var changed=currentView!==view;
  currentView=view;
  if(!searchPanel)return;
  if(marketList)marketList.hidden=view!=='markets';
  if(changed&&resetFilters)resetFilters();
  placePanel(searchPanel);
}
window.GBShowCustomerFeed=showFeed;
function installPanel(panel){searchPanel=panel;placePanel(panel)}


function token(){try{return localStorage.getItem('gb_access_token')||''}catch(e){return ''}}
var loading=false;
async function readJSON(url,options){var controller=new AbortController(),timer=setTimeout(function(){controller.abort()},15000);try{var response=await fetch(url,Object.assign({},options,{signal:controller.signal}));var data;try{data=await response.json()}catch(error){if(response.ok)throw error}return {ok:response.ok,status:response.status,data:data}}finally{clearTimeout(timer)}}
async function rpc(name,body){var t=token();if(!t)throw {status:401};var result=await readJSON(SB_URL+'/rest/v1/rpc/'+name,{method:'POST',headers:{apikey:SB_KEY,Authorization:'Bearer '+t,'Content-Type':'application/json'},body:JSON.stringify(body||{}),cache:'no-store'});if(!result.ok)throw {status:result.status};return result.data}
async function loadAccess(){return rpc('my_broker_access',{})}
async function loadRequests(){var rows=await rpc('my_introduction_requests',{});if(!Array.isArray(rows)||rows.some(function(r){return !r||typeof r.opportunity_id!=='string'||!r.opportunity_id||knownStatuses.indexOf(r.status)<0}))throw new Error('request history');var latest=Object.create(null);rows.forEach(function(r){if(!Object.hasOwn(latest,r.opportunity_id))latest[r.opportunity_id]=r});requestState=latest;return requestState}

function txt(v){return v==null?'':String(v).trim()}
function safe(v,fallback){var s=txt(v);return s||fallback}
function product(o){return safe((o.customer_scope||{}).title||o.product_detail||o.product_name,'Ürün bilgisi kaynakta henüz netleşmedi')}
function country(o){return safe(o.country||o.country_code,'Ülke bilgisi kaynakta henüz netleşmedi')}
function quantity(o){return o.lot_selection_required===true?'Kalem kapsamı inceleme bekliyor':safe(o.approx_quantity,'Miktar kaynakta belirtilmemiş')}
function sourceReview(o){return {official_notice_read:'Ayrıntılı resmî ilan metni okundu',source_text_read:'Kaynak metni okundu',pending:'Kaynak okuması doğrulanamadı'}[o.source_text_status]||'Kaynak okuması doğrulanamadı'}
function coverageWarnings(o){
  var codes=Array.isArray(o.document_coverage_blockers)?o.document_coverage_blockers:[];
  var english=/^en(?:-|$)/i.test((document.documentElement&&document.documentElement.lang)||'');
  var labels=english?{
    source_text_truncated:'Official document text is incomplete; full specification review is required.',
    attachment_candidates_skipped:'Some official annexes have not been reviewed; sourcing readiness is pending.'
  }:{
    source_text_truncated:'Resmî belge metni eksik okundu; tam şartname kontrolü gerekiyor.',
    attachment_candidates_skipped:'Bazı resmî teknik ekler incelenemedi; tedarikçi hazırlığı bekliyor.'
  };
  return Object.keys(labels).filter(function(k){return codes.indexOf(k)>=0}).map(function(k){return labels[k]});
}
function missingDetails(o){var labels={lot_selection:'Alım kalemi kapsamı',buyer_identity:'Alıcı kurum bilgisi',product:'Ürün ayrıntısı',quantity_or_budget:'Miktar veya bütçe',deadline:'Son tarih',country:'Ülke',official_source:'Resmî kaynak'};return (Array.isArray(o.dossier_missing_fields)?o.dossier_missing_fields:[]).filter(function(k){return Object.prototype.hasOwnProperty.call(labels,k)}).map(function(k){return labels[k]}).join(' · ')}
function lotReview(o){return Number.isInteger(o.lot_count)&&o.lot_count>0?o.lot_count+' ayrı kalem; miktar ve bütçe için kalem seçimi gerekiyor':'Alım kalemi kapsamı inceleme bekliyor; toplam miktar ve bütçe doğrulanmadı'}
// Never assume a time zone for an official calendar date. Mixed lots are not a single closing time.
function pastDeadline(o,now){
  if(!o||earliestLotDate(o)||o.reviewed_scope_stale)return false;
  var raw=txt(o.deadline),scope=txt(reviewed(o).deadline);
  var reviewedTime=/^(\d{1,2}) ([^ ]+) (\d{4}), (\d{2})[.:](\d{2}) \([^()]*UTC([+-])(\d{1,2})(?::(\d{2}))?\)$/.exec(scope);
  if(reviewedTime){
    var month=['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'].indexOf(reviewedTime[2])+1;
    var iso=reviewedTime[3]+'-'+String(month).padStart(2,'0')+'-'+reviewedTime[1].padStart(2,'0');
    if(!month||raw&&raw.slice(0,10)!==iso||+reviewedTime[7]>14||+reviewedTime[4]>23)return false;
    var localStamp=iso+'T'+reviewedTime[4]+':'+reviewedTime[5]+':00'+reviewedTime[6]+reviewedTime[7].padStart(2,'0')+':'+(reviewedTime[8]||'00');
    var cutOff=Date.parse(localStamp);
    return Number.isFinite(cutOff)&&new Date(iso+'T00:00:00Z').toISOString().slice(0,10)===iso&&cutOff<=now;
  }
  if(scope&&!raw)return false;
  if(scope&&!sameDeadline(scope,raw)&&!scope.startsWith(readableDate(raw)+' '))return false;
  if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/.test(raw)&&!/T00:00:00(?:\.0+)?Z$/.test(raw)){
    var time=Date.parse(raw);return Number.isFinite(time)&&time<now;
  }
  var m=/^(\d{4}-\d{2}-\d{2})(?:[+-]\d{2}:\d{2}|T00:00:00(?:\.0+)?Z)?$/.exec(raw);
  if(!m)return false;
  var start=Date.parse(m[1]+'T00:00:00Z');
  return Number.isFinite(start)&&new Date(start).toISOString().slice(0,10)===m[1]&&now>=start+36*3600000;
}
function researchRecord(o){
  return !!(o.notice_context && o.notice_context.research_only===true) || reviewed(o).basis==='reviewed_award';
}
function quoteDraft(o){
  if(researchRecord(o)||pastDeadline(o,Date.now()))return '';
  var lines=['FİYAT TALEBİ TASLAĞI · Gönderilmedi', 'Ürün: '+product(o),'Ülke: '+country(o),
    'Kaynak: '+source(o),(earliestLotDate(o)?deadlineLabel(o):'İlanın son teklif tarihi')+': '+deadline(o),'Miktar bilgisi: '+quantity(o)];
  var items=scopedItems(o);
  if(items.length){
    lines.push('İlgili kalemler (teklif kapsamını ayrıca seçin):');
    items.forEach(function(item,i){lines.push((item.lot?'Lot '+item.lot:String(i+1))+'. '+(item.product||'Ürün teyidi gerekiyor')+(item.quantity?' — '+item.quantity:''))});
  }
  return lines.concat(['','Merhaba,','Yukarıdaki ürünler için karşılayabileceğiniz kalemleri, teknik özellikleri, miktarı ve ölçü birimini teyit eder misiniz?',
    'Lütfen birim fiyat, para birimi, toplam bedel, vergi ve navlun kapsamı, teslim yeri ve şekli, termin, ödeme koşulları ve fiyat geçerlilik tarihini belirtin.',
    'Bu talep sipariş veya satın alma taahhüdü oluşturmaz.','',
    'İç kontrol: Göndermeden önce ilan durumunu, şartnameyi ve teslim koşullarını kontrol edin.']).join(String.fromCharCode(10));
}
function attachQuoteDraft(card,o){
  if(researchRecord(o)||pastDeadline(o,Date.now()))return;
  var panel=document.createElement('details'),summary=document.createElement('summary');
  summary.textContent='Tedarikçiden fiyat iste · taslak hazırla';
  panel.style.cssText='margin:12px 0;cursor:pointer';panel.appendChild(summary);
  panel.addEventListener('toggle',function(){
    if(!panel.open||panel.childElementCount>1)return;
    var area=document.createElement('textarea'),save=document.createElement('button'),note=document.createElement('p');
    area.setAttribute('aria-label','Düzenlenebilir fiyat talebi');area.rows=12;area.style.cssText='box-sizing:border-box;width:100%;font:inherit;margin:8px 0';
    area.value=quoteDraft(o);
    note.textContent='Kredi harcanmaz, mesaj gönderilmez. Sayfadan ayrılmadan veya filtre değiştirmeden önce düzenlemelerinizi indirin.';
    save.type='button';save.className='cp-unlock';save.textContent='Taslağı indir (.txt)';
    save.onclick=function(){
      var host=window;
      try{if(window.parent.document.getElementById('portal')===window.frameElement)host=window.parent}catch(ignore){}
      var a=host.document.createElement('a'),url=host.URL.createObjectURL(new host.Blob([String.fromCharCode(65279),area.value],{type:'text/plain;charset=utf-8'}));
      a.href=url;a.download='fiyat-talebi-'+new Date().toISOString().slice(0,10)+'.txt';host.document.body.appendChild(a);a.click();host.setTimeout(function(){a.remove();host.URL.revokeObjectURL(url)},60000)
    };
    panel.appendChild(note);panel.appendChild(area);panel.appendChild(save);
    var copy=document.createElement('button');copy.type='button';copy.className='cp-unlock';copy.textContent='Metni kopyala';copy.onclick=async function(){try{await navigator.clipboard.writeText(area.value);note.textContent='Taslak kopyalandı. Gönderim yapılmadı.'}catch(err){area.focus();area.select();note.textContent='Metin seçildi. Cihazınızın Kopyala komutunu kullanın.'}};panel.appendChild(copy)
  });card.appendChild(panel)
}
function recordSummary(list){
  var now=Date.now(),research=list.filter(function(o){return researchRecord(o)||pastDeadline(o,now)}).length;
  return (list.length-research)+' alım kaydı · '+research+' araştırma kaydı';
}
function reviewed(o){return o.customer_scope||{}}
function readableDate(value){
  var raw=txt(value),m=/^(\d{4})-(\d{2})-(\d{2})(?:T00:00:00(?:\.0+)?Z)?$/.exec(raw);
  var months=['Ocak','Şubat','Mart','Nisan','Mayıs','Haziran','Temmuz','Ağustos','Eylül','Ekim','Kasım','Aralık'];
  return m&&months[Number(m[2])-1]?Number(m[3])+' '+months[Number(m[2])-1]+' '+m[1]:raw;
}
function sameDeadline(left,right){
  if(readableDate(left)===readableDate(right))return true;
  var explicitTime=/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/;
  return explicitTime.test(txt(left))&&explicitTime.test(txt(right))&&Date.parse(left)===Date.parse(right);
}
function earliestLotDate(o){
  var raw=o.ted_earliest_lot_date;
  return !txt(reviewed(o).deadline)&&typeof raw==='string'&&/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(raw)?raw:'';
}
function deadlineLabel(o){return earliestLotDate(o)?'En erken kalem tarihi':'Son teklif tarihi'}
function deadline(o){
  var reviewedDate=txt(reviewed(o).deadline);
  var earliest=earliestLotDate(o);
  if(earliest)return readableDate(earliest)+' · Kaleme göre değişir';
  var date=safe(readableDate(reviewedDate||o.deadline),'Son tarih kaynakta belirtilmemiş');
  var local=(o.world_bank_bid_terms||{}).bid_closing_time_local;
  return !reviewedDate&&o.deadline&&/^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(local||'')?date+' · '+local+' (yerel saat)':date;
}
function delivery(o){return txt(reviewed(o).delivery_summary)||txt(o.delivery_term)}
function source(o){var raw=safe(o.source_name||o.source_type,'Kaynak belirtilmemiş');return {WORLD_BANK:'Dünya Bankası',TED:'AB İhale Bülteni (TED)',SAM_GOV:'SAM.gov'}[raw]||raw}
function opportunityType(o){var raw=safe(o.opportunity_type,'Fırsat türü belirtilmemiş');return {'FİZİKSEL_MAL_ADAYI':'Fiziksel ürün alımı','FIZIKSEL_MAL_ADAYI':'Fiziksel ürün alımı'}[raw]||raw}
function verification(o){return safe(o.verification_category,'Doğrulama kategorisi belirtilmemiş')}
function isGoods(o){return !!(o&&o.goods_status==='goods_candidate')}
function coverage(o){var n=Number(o&&o.source_backed_fields||0);return isFinite(n)&&n>=0?n:0}
function coverageTotal(o){var n=Number(o&&o.source_field_total||0);return isFinite(n)&&n>0?n:6}
function pricing(){return window.GlobalBrokerPricing||null}
function sectorOf(o){return String(o&&o.sector_id||'other')}
function countryCodeOf(o){return String(o&&o.country_code||'').toUpperCase()}
function entitlement(){return accessState&&accessState.entitlement||{plan_id:'free',sector_limit:1,country_limit:3,contact_credits_remaining:0,all_sectors:false}}
function preferences(){return accessState&&accessState.preferences||{selected_sectors:[],selected_countries:[]}}
function allowedByPlan(o){var e=entitlement(),p=preferences(),sec=sectorOf(o),cc=countryCodeOf(o);if(!e.all_sectors){if(!(p.selected_sectors||[]).length)return false;if((p.selected_sectors||[]).indexOf(sec)<0)return false}if((p.selected_countries||[]).length){if(!cc||(p.selected_countries||[]).indexOf(cc)<0)return false}return true}
function maskedBuyer(){return 'Alıcı kimliği kontrollü tanıştırma ile paylaşılır'}
function statusLabel(s){return {requested:'Talep alındı',verifying:'Doğrulanıyor',buyer_consent_pending:'Alıcı onayı bekleniyor',approved:'Onaylandı',introduced:'Tanıştırıldı',declined:'Uygun bulunmadı · kredi iade edildi',expired:'Süre doldu · kredi iade edildi',refunded:'Kredi iade edildi'}[s]||'Tanıştırma talebi'}
function activeRequest(o){return requestState&&o&&o.opportunity_id?requestState[o.opportunity_id]:null}
function option(select,value,label){var el=document.createElement('option');el.value=value;el.textContent=label||value;select.appendChild(el)}
function field(parent,label,value,missing){var row=document.createElement('div');row.className='cp-fact';var k=document.createElement('span');k.className='cp-key';k.textContent=label;var v=document.createElement('strong');v.textContent=value;if(missing)v.className='cp-missing';row.appendChild(k);row.appendChild(v);parent.appendChild(row)}
function unique(rows,fn){var seen={},list=[];rows.forEach(function(o){var v=fn(o);if(v&&!seen[v]){seen[v]=true;list.push(v)}});return list.sort(function(a,b){return a.localeCompare(b,'tr')})}

function scopedItems(o){var scope=o.customer_scope||{};return Array.isArray(scope.items)?scope.items.filter(function(item){return item&&typeof item==='object'}):[];}
function detailsFor(o){
  var scope=o.customer_scope||{},items=scopedItems(o);
  var details=document.createElement('details');details.className='cp-scope';
  var disclosure=document.createElement('summary');
  disclosure.textContent=items.length?'İlan ayrıntılarını aç · '+items.length+(scope.item_kind==='scope_groups'?' ürün grubu':' kalem'):'İlan ayrıntılarını aç';
  details.appendChild(disclosure);
  var body=document.createElement('div');body.className='cp-scope-body';details.appendChild(body);
  field(body,'Ürün / ne isteniyor?',product(o),!o.product_name);
  if(o.product_detail&&o.product_name&&product(o)!==o.product_name)field(body,'Ürün grubu',o.product_name,false);
  field(body,'Kaynak',source(o),!o.source_name&&!o.source_type);
  var deliveryPlace=txt(scope.delivery_summary)||txt(scope.delivery_city);
  field(body,'Teslim yeri',deliveryPlace||'Teslim yeri kaynakta belirtilmemiş',!deliveryPlace);
  if(scope.scope_summary)field(body,'Alım kapsamı',scope.scope_summary,false);
  else field(body,'Miktar',quantity(o),!o.approx_quantity);
  if(scope.basis!=='reviewed_award'&&(o.source_name!=='TED'||!researchRecord(o)))field(body,deadlineLabel(o),deadline(o),!scope.deadline&&!o.deadline&&!earliestLotDate(o));
  if(scope.signed_value)field(body,'Sonuç',scope.signed_value,false);
  if(scope.total_estimate)field(body,'İhalenin toplam tahmini',scope.total_estimate,false);
  else if(o.estimated_budget&&o.budget_currency&&!o.lot_selection_required&&scope.basis!=='reviewed_award')field(body,'İlan tahmini',o.estimated_budget+' '+o.budget_currency,false);
  if(scope.submission)field(body,'Teklif teslimi',scope.submission,false);
  var automatic=o.world_bank_bid_terms||{};
  if(!scope.submission&&automatic.bid_submission_mode==='physical_only')field(body,'Teklif teslimi','Fiziki teklif; elektronik teklif kabul edilmiyor.',false);
  if(!scope.submission&&automatic.bid_submission_mode==='physical_submission_stated')field(body,'Teklif teslimi','Resmî duyuruda fiziki teklif teslimi tarif ediliyor.',false);
  if(!scope.submission&&automatic.bid_security_type==='declaration_required')field(body,'Teklif güvencesi','Güvence beyanı isteniyor.',false);
  var sourceMoney=function(v){return typeof v==='string'&&/^[0-9]{1,9}(\.[0-9]{1,2})?$/.test(v)&&Number(v)>0?Number(v).toLocaleString('tr-TR')+' SZL':''};
  var guarantee=sourceMoney(automatic.bid_security_szl),fee=sourceMoney(automatic.document_fee_szl);
  if(!scope.submission&&automatic.bid_security_type==='bank_guarantee_required')field(body,'Teklif teminatı',guarantee?guarantee+' banka teminatı':'Banka teminatı isteniyor.',false);
  if(!scope.review_note&&automatic.document_fee_conflict===true)field(body,'İhale dosyası ücreti','Kaynakta rakam ve yazı uyuşmuyor; tutar gösterilmiyor.',true);
  else if(!scope.review_note&&fee)field(body,'İhale dosyası ücreti',fee+' (iade edilmez)',false);
  if(items.length){
    var list=document.createElement('ol');list.className='cp-scope-items';
    items.forEach(function(item){
      var row=document.createElement('li'),heading=document.createElement('strong');
      heading.textContent=(item.lot?'Lot '+item.lot+' · ':'')+(txt(item.product)||'Ürün adı resmî özet metninde belirtilmemiş');row.appendChild(heading);
      var facts=document.createElement('small');
      facts.textContent=[item.quantity&&'Miktar: '+item.quantity,txt(item.deadline)&&!sameDeadline(item.deadline,txt(scope.deadline)||o.deadline)&&'Kalem son tarihi: '+readableDate(item.deadline),item.estimate&&'Kalem tahmini: '+item.estimate,item.delivery_window&&'Teslim: '+item.delivery_window,item.source_page&&'Şartname sayfa '+item.source_page].filter(Boolean).join(' · ');
      if(facts.textContent)row.appendChild(facts);
      if(item.conflict){var warning=document.createElement('p');warning.className='cp-contact-msg';warning.textContent=item.conflict;row.appendChild(warning);}
      if(Array.isArray(item.delivery_lines)&&item.delivery_lines.length){
        var split=document.createElement('details'),summary=document.createElement('summary'),places=document.createElement('ul');
        summary.textContent='Teslim yeri ve miktar dağılımını aç';split.appendChild(summary);
        item.delivery_lines.forEach(function(line){var place=document.createElement('li');place.textContent=line.place+': '+line.quantity;places.appendChild(place)});
        split.appendChild(places);row.appendChild(split);
      }
      list.appendChild(row);
    });
    body.appendChild(list);
  }
  var note=document.createElement('p');note.className='cp-contact-msg';
  note.textContent=scope.review_note||(scope.basis==='reviewed_notice'
    ?'Bu bilgiler resmî ihale ilanından. İlan ile teknik şartname aynı belge değildir; belirtilmeyen ölçü ve adetler tahmin edilmez.'
    :'Dosya, uygulamada doğrulanmış ve bu hesaba açık kaynak bilgilerini gösterir. Şartname incelemesi ayrı yürütülür.');
  body.appendChild(note);
  return details;
}

async function requestIntroduction(o,button,box){
  var t=token();if(!t){box.textContent='Önce hesabınıza giriş yapın.';return}
  if(button.disabled||pendingRequests.has(o.opportunity_id)||!requestState||researchRecord(o)||pastDeadline(o,Date.now())||entitlement().contact_credits_remaining===0)return;
  var previous=activeRequest(o);
  if(previous&&activeStatuses.indexOf(previous.status)>=0)return;
  if(!o.opportunity_id){box.textContent='Bu fırsat için güvenli tanıştırma kimliği henüz hazır değil.';return}
  pendingRequests.set(o.opportunity_id,{id:previous&&typeof previous.request_id==='string'?previous.request_id:null,at:previous&&typeof previous.requested_at==='string'?previous.requested_at:null});
  if(!persistPending()){button.disabled=true;box.textContent='İşlem güvenliği için tarayıcı oturum saklamasına izin verin.';return}
  button.disabled=true;button.textContent='Talep gönderiliyor…';box.textContent='';
  var timer;
  var uncertain=function(){
    box.textContent='Talebin sonucu belirsiz. Yeniden göndermeden önce talep geçmişini kontrol edin.';
    button.textContent='Talep durumunu kontrol et';button.onclick=loadPortal;button.disabled=false;
  };
  try{
    var controller=new AbortController();
    timer=setTimeout(function(){controller.abort()},15000);
    var r=await fetch('/api/introduction',{method:'POST',headers:{Authorization:'Bearer '+t,'Content-Type':'application/json'},body:JSON.stringify({opportunity_id:o.opportunity_id}),cache:'no-store',signal:controller.signal});
    var data=await r.json().catch(function(){return {}});
    if(!r.ok){
      var messages={INTRODUCTION_CREDIT_REQUIRED:'Tanıştırma Krediniz kalmadı. Paketinizi yükseltebilirsiniz.',OPPORTUNITY_CLOSED:'Bu ihalenin sonucu yayımlandı; kredi düşülmedi.',OPPORTUNITY_NOT_FOUND:'Fırsat doğrulama kuyruğunda. Kredi düşülmedi.',SECTOR_NOT_IN_PLAN:'Bu fırsat mevcut sektör paketinizin dışında.',COUNTRY_NOT_SELECTED:'Bu fırsat seçili ülke kapsamınızın dışında.',AUTHENTICATION_REQUIRED:'Oturumunuzu yenileyin.'};
      if(!Object.hasOwn(messages,data.status)||r.status>=500||data.status==='AUTHENTICATION_REQUIRED')return uncertain();
      clearPending(o.opportunity_id);
      box.textContent=messages[data.status];
      if(data.status==='OPPORTUNITY_CLOSED'){button.textContent='Alım kapalı';return;}
      button.disabled=false;button.textContent='Tanıştırma talebi gönder (1 kredi)';return;
    }
    if(token()!==t||data.status!=='INTRODUCTION_REQUESTED'||data.opportunity_id!==o.opportunity_id||typeof data.request_id!=='string'||!data.request_id.trim()||!knownStatuses.includes(data.request_status)||!(data.credits_remaining===null||Number.isSafeInteger(data.credits_remaining)&&data.credits_remaining>=0))return uncertain();
    if(data.verification?.credit_refunded===true&&activeStatuses.includes(data.request_status))return uncertain();
    clearPending(o.opportunity_id);
    requestState[o.opportunity_id]={request_id:data.request_id,opportunity_id:o.opportunity_id,status:data.request_status||'requested'};
    if(data.verification?.credit_refunded===true){box.textContent=statusLabel(data.request_status);button.textContent=statusLabel(data.request_status);button.onclick=loadPortal;button.disabled=false;return}
    if(accessState&&accessState.entitlement)accessState.entitlement.contact_credits_remaining=data.credits_remaining;
    var credit=document.getElementById('cpCredits');if(credit)credit.textContent=data.credits_remaining==null?'Sınırsız':String(data.credits_remaining);
    box.className='cp-intro-status';box.textContent=activeStatuses.indexOf(data.request_status)<0?statusLabel(data.request_status):data.already_requested?'Mevcut talep: '+statusLabel(data.request_status):'Tanıştırma talebiniz alındı. Alıcı ve erişim yolu doğrulanacak; uygun değilse kredi iade edilecek.';
    button.textContent=statusLabel(data.request_status||'requested');button.disabled=true;
  }catch(e){uncertain()}finally{clearTimeout(timer)}
}

function mount(rows, omittedCount){
  rows=(rows||[]).filter(isGoods).filter(allowedByPlan);
  var cards=document.getElementById('cards');if(!cards)return;
  var old=document.getElementById('customerSearch');if(old)old.remove();
  var e=entitlement(),p=preferences(),policy=pricing();
  var selectedNames=(p.selected_sectors||[]).map(function(id){return policy&&policy.sectorClusters&&policy.sectorClusters[id]?policy.sectorClusters[id].name:id}).join(', ');
  var panel=document.createElement('section');panel.id='customerSearch';panel.className='cp-panel';
  panel.innerHTML='<div class="cp-head"><div><small>MÜŞTERİ FIRSAT PORTALI · '+String(e.plan_id||'free').toUpperCase()+'</small><h2>Sektörünüze uygun doğrulanabilir ticaret fırsatları</h2><p>'+(selectedNames?'Aktif sektörler: '+selectedNames+'. ':'Henüz sektör seçmediniz. Hesabım ekranından sektör kümenizi seçin. ')+'Bu ekranda yalnız müşteri için güvenli alanlar gösterilir. Alıcı kimliği ve iletişim bilgileri Tanıştırma Kredisi sonrasında kontrollü doğrulama süreciyle paylaşılır.</p></div><div class="cp-count" id="cpCount">0 fırsat</div></div><div class="cp-access"><span>Kalan Tanıştırma Kredisi: <b id="cpCredits">'+String(e.contact_credits_remaining==null?'Sınırsız':e.contact_credits_remaining)+'</b></span><a href="/account">Sektör / paket ayarları →</a></div><div class="cp-help"><b>Nasıl kullanılır?</b> Ürün ve ülke filtrelerini daraltın, karttaki kaynak kapsamını kontrol edin ve uygun fırsatta “Tanıştırma talebi gönder” düğmesini kullanın. Eksik alanlar tahmin edilmez; “belirtilmemiş” olarak gösterilir.</div><div class="cp-filters"><label>Ürün ara<input id="cpQuery" type="search" placeholder="Örn. pompa, mobilya, laboratuvar..." autocomplete="off"></label><label>Ülke<select id="cpCountry"><option value="">Tüm seçili ülkeler</option></select></label><label>Kaynak kapsamı<select id="cpQuality"><option value="0">Tümü</option><option value="2">En az 2 alan</option><option value="4">En az 4 alan</option><option value="6">6 alan</option></select></label></div><div id="cpResults" class="cp-results"></div>';
  marketList=document.createElement('div');marketList.className='cp-access';marketList.style.flexWrap='wrap';marketList.hidden=currentView!=='markets';
  var resultsNode=panel.querySelector('#cpResults');
  if(omittedCount>0){
    var notice=document.createElement('p');
    notice.className='cp-help';
    notice.setAttribute('role','status');
    notice.textContent='Kimlik çakışması nedeniyle '+omittedCount+' kayıt gösterilemiyor.';
    resultsNode.before(notice);
  }
  resultsNode.before(marketList);
  if(window.GBCustomerView){var total=document.getElementById('sOpp');if(total){total.textContent=omittedCount>0&&!rows.length?'—':String(rows.length);var label=total.nextElementSibling;if(label)label.textContent=omittedCount>0?'Kısmi liste · '+recordSummary(rows):recordSummary(rows);total.title=omittedCount>0?'Kısmi liste':'Toplam kayıt'}}
  installPanel(panel);
  var countrySel=document.getElementById('cpCountry'),qualitySel=document.getElementById('cpQuality'),query=document.getElementById('cpQuery'),results=document.getElementById('cpResults'),count=document.getElementById('cpCount');
  unique(rows,country).filter(function(v){return v.indexOf('henüz netleşmedi')<0}).forEach(function(v){option(countrySel,v)});
  regionFilter='';
  var marketButtons=[];
  function addMarket(name,key,total){
    var button=document.createElement('button');button.type='button';button.className='cp-unlock';
    button.textContent=name+' · '+total+' kayıt';
    button.onclick=function(){regionFilter=key;countrySel.value='';page=0;render()};
    marketButtons.push([button,key]);marketList.appendChild(button);
  }
  addMarket('Tüm pazarlar','',rows.length);
  regions.forEach(function(region){addMarket(region,region,rows.filter(function(row){return regionOf(row)===region}).length)});
  resetFilters=function(){regionFilter='';query.value='';countrySel.value='';qualitySel.value='0';page=0;render()};
  var page=0,pageSize=24;
  function render(){
    marketButtons.forEach(function(pair){pair[0].setAttribute('aria-pressed',String(pair[1]===regionFilter))});

    var q=query.value.trim().toLocaleLowerCase('tr'),c=countrySel.value,minCoverage=Number(qualitySel.value||0);
    var filtered=rows.filter(function(o){var hay=(product(o)+' '+country(o)+' '+source(o)+' '+((scopedItems(o)).map(function(item){return item.product||''}).join(' '))).toLocaleLowerCase('tr');return (!regionFilter||regionOf(o)===regionFilter)&&(!q||hay.indexOf(q)>=0)&&(!c||country(o)===c)&&coverage(o)>=minCoverage}).sort(function(a,b){var d=coverage(b)-coverage(a);return d||product(a).localeCompare(product(b),'tr')});
    count.textContent=(omittedCount>0?'Kısmi liste · ':'')+recordSummary(filtered);results.textContent='';
    if(!filtered.length){var empty=document.createElement('div');empty.className='cp-empty';if(!e.all_sectors&&!(p.selected_sectors||[]).length)empty.innerHTML='<b>Henüz sektör seçmediniz.</b><br>Hesabım ekranından sektör kümenizi seçtiğinizde uygun fırsatlar burada görünür.';else if(!rows.length&&omittedCount>0)empty.textContent='Fırsat listesi eksik yüklendi.';else if(!rows.length)empty.innerHTML='<b>Hesabınız için şu anda gösterilecek fırsat yok.</b><br>Güncel ilanları daha sonra tekrar kontrol edin.';else empty.innerHTML='<b>Bu filtrelerle eşleşen fırsat yok.</b><br>Ürün aramasını temizleyin, ülke filtresini genişletin veya daha sonra yeniden kontrol edin.';results.appendChild(empty);return}
    filtered.slice(page*pageSize,(page+1)*pageSize).forEach(function(o){
      var card=document.createElement('article');card.className='cp-card';
      var top=document.createElement('div');top.className='cp-card-top';var title=document.createElement('h3');title.textContent=product(o);top.appendChild(title);var badge=document.createElement('span');badge.className='cp-badge';badge.textContent=(policy&&policy.sectorClusters&&policy.sectorClusters[sectorOf(o)]?policy.sectorClusters[sectorOf(o)].name:'Fiziksel ürün');top.appendChild(badge);card.appendChild(top);
      var facts=document.createElement('div');facts.className='cp-facts';
      var scope=reviewed(o), award=scope.basis==='reviewed_award', annex=scope.basis==='reviewed_bidding_schedule',table=scope.basis==='reviewed_notice_table';
      if(o.notice_context)field(facts,'İlan türü',o.notice_context.label_tr,o.notice_context.research_only===true);
      field(facts,'Ülke',country(o),!o.country&&!o.country_code);
      field(facts,'Kaynak',source(o),!o.source_name&&!o.source_type);
      if(annex||table){
        field(facts,'Alım kapsamı',scope.scope_summary,false);
        field(facts,'Son teklif tarihi',deadline(o),false);
        field(facts,'Toplam ihale tahmini',scope.total_estimate,false);
        var summary=delivery(o);field(facts,'Teslim',summary||'Teslim / Incoterm bilgisi belirtilmemiş',!summary);
      }else if(award){
        field(facts,'Sözleşme bedeli',scope.signed_value,false);
      }else{
        field(facts,'Alıcı',maskedBuyer(),true);field(facts,'Yaklaşık miktar',quantity(o),!o.approx_quantity);
        if(!researchRecord(o)||o.source_name!=='TED')field(facts,deadlineLabel(o),deadline(o),!scope.deadline&&!o.deadline&&!earliestLotDate(o));
        field(facts,'İlanın tahmini bütçesi',scope.total_estimate||(o.lot_selection_required?'Kalem kapsamı inceleme bekliyor':o.estimated_budget&&o.budget_currency?o.estimated_budget+' '+o.budget_currency:'Bütçe kaynakta belirtilmemiş'),!scope.total_estimate&&!o.estimated_budget);
        if(o.lot_selection_required)field(facts,'İhale kalemleri',lotReview(o),true);
        var terms=delivery(o);field(facts,'Teslim / Incoterm',terms||'Teslim / Incoterm bilgisi belirtilmemiş',!terms);field(facts,'Fırsat türü',opportunityType(o),!o.opportunity_type);
        field(facts,'Doğrulama',verification(o),!o.verification_category);
        field(facts,'Kaynak incelemesi',sourceReview(o),!o.source_text_status||o.source_text_status==='pending');
        if(Number.isInteger(o.source_line_item_count)&&o.source_line_item_count>0)field(facts,'Kaynak tablosu',o.source_line_item_count+' ürün satırı ayrı okundu; kapsam seçimi gerekiyor',true);
        if(missingDetails(o))field(facts,'Tamamlanacak bilgiler',missingDetails(o),true);
        if(o.source_data_state==='previously_verified_document')field(facts,'Bilginin tarihi','Önceki doğrulanmış belge • '+String(o.source_verified_at||'').slice(0,10),true);
      }
      coverageWarnings(o).forEach(function(message){field(facts,'Belge kapsamı / Document coverage',message,true)});
      card.appendChild(facts);card.appendChild(detailsFor(o));
      if(!annex&&!table&&!award){var reviewNote=document.createElement('p');reviewNote.className='cp-contact-msg';reviewNote.textContent='Kaynak metninin okunması; tam şartname, alıcı veya teklif uygunluğu onayı değildir.';card.appendChild(reviewNote);}
      if(o.supplier_match_status==='capability_only_exact_spec_pending')field(facts,'Tedarik araştırması',String(o.supplier_capability_count)+' üreticinin ürün kabiliyeti kaynakla eşleşti; tam şartname ve teklif onayı bekleniyor',true);
      var foot=document.createElement('div');foot.className='cp-foot';var cov=document.createElement('span');cov.textContent=annex?'Şartname kalemleri okundu':table?'Resmî ilan tablosu okundu':award?'Resmî ihale sonucu':'Kaynak destekli alan: '+coverage(o)+'/'+coverageTotal(o);foot.appendChild(cov);
      var button=document.createElement('button');button.className='cp-unlock';var credits=entitlement().contact_credits_remaining,req=activeRequest(o);var status=document.createElement('div');status.className='cp-contact-msg';
      if(pastDeadline(o,Date.now())&&!researchRecord(o)){button.textContent='Süre geçti';button.disabled=true;status.textContent='İlan tarihi geçti. Güncel kaynak doğrulanmadan yeni talep açılamaz.'}
      else if(researchRecord(o)){button.textContent='Araştırma kaydı';button.disabled=true;status.textContent=(o.notice_context||{}).label_tr||'Sonuç ilanı — yeni alım çağrısı değil'}else if(req&&activeStatuses.indexOf(req.status)>=0){button.textContent=statusLabel(req.status);button.disabled=true;status.textContent=statusLabel(req.status)}
      else if(!pendingStorageOK){button.textContent='İşlem beklemede';button.disabled=true;status.textContent='Tarayıcı oturum saklaması kullanılamıyor.'}
      else if(pendingRequests.has(o.opportunity_id)){button.textContent='Talep durumunu kontrol et';button.onclick=loadPortal;status.textContent='Önceki işlem doğrulanmadan tekrar gönderilemez.'}
      else if(requestState===null){button.textContent='Talep durumunu yeniden yükle';button.onclick=loadPortal;status.textContent='Tanıştırma talepleri doğrulanamadı.'}
      else if(credits===0){button.textContent='Paket yükselt';button.onclick=function(){window.top.location.href='/pricing'}}
      else{button.textContent='Tanıştırma talebi gönder (1 kredi)';button.onclick=function(){requestIntroduction(o,button,status)}}
      foot.appendChild(button);card.appendChild(foot);card.appendChild(status);attachQuoteDraft(card,o);results.appendChild(card);
    });
    if(filtered.length>pageSize){
      var pager=document.createElement('div');pager.className='cp-scope-page';
      var pages=Math.ceil(filtered.length/pageSize),label=document.createElement('span');label.textContent='Sayfa '+(page+1)+' / '+pages;
      function control(label,step,off){var b=document.createElement('button');b.type='button';b.className='cp-unlock';b.textContent=label;b.disabled=off;b.onclick=function(){page+=step;render();count.scrollIntoView({block:'nearest'})};return b}
      pager.appendChild(control('Önceki',-1,page===0));pager.appendChild(label);pager.appendChild(control('Sonraki',1,page+1>=pages));results.appendChild(pager);
    }
  }
  [query,countrySel,qualitySel].forEach(function(el){el.addEventListener(el===query?'input':'change',function(){page=0;render()})});render();
}

function style(){if(document.getElementById('cp-style'))return;var css=document.createElement('style');css.id='cp-style';css.textContent='.cp-panel{margin:12px 14px 26px;padding:22px;border:1px solid #24465d;border-radius:18px;background:linear-gradient(145deg,#0c2b3e,#0a2030);box-shadow:0 16px 40px #0003}.cp-stats-paused{display:none!important}.cp-first-sector h2{margin:0 0 8px}.cp-first-sector label{display:block;font-weight:750}.cp-first-sector select{display:block;width:100%;max-width:460px;box-sizing:border-box;min-height:44px;margin:7px 0 12px;padding:8px;color:white;background:#071b29;border:1px solid #476b88;border-radius:9px;font:inherit}.cp-first-sector .cp-unlock{min-height:44px}.cp-first-sector [role=status]:empty{display:none}.cp-head{display:flex;justify-content:space-between;gap:18px;align-items:flex-start}.cp-head small{color:#f3bd67;letter-spacing:.12em;font-weight:800}.cp-scope{margin-top:11px;border:1px solid #355978;border-radius:10px}.cp-scope summary{cursor:pointer;min-height:44px;box-sizing:border-box;padding:12px;color:#fff;font-weight:750}.cp-scope-body{padding:10px 12px;border-top:1px solid #355978}.cp-scope-body .cp-fact{padding:4px 0}.cp-scope-items{padding-left:24px}.cp-scope-items li{margin:7px 0;overflow-wrap:anywhere}.cp-scope-items small{display:block;color:#bbced8}.cp-scope-page{grid-column:1/-1;display:flex;justify-content:center;align-items:center;gap:12px;padding:8px}.cp-head h2{margin:5px 0 6px;font-size:25px}.cp-head p{margin:0;color:#b8c9d4;max-width:760px;line-height:1.45}.cp-count{background:#173d55;border:1px solid #38627b;border-radius:999px;padding:8px 12px;font-weight:800;white-space:nowrap}.cp-access{display:flex;justify-content:space-between;gap:12px;align-items:center;margin:15px 0 0;padding:10px 12px;border-radius:10px;background:#102f43;color:#bcd0db;font-size:12px}.cp-access[hidden]{display:none}.cp-access a{color:#8bc8ff;text-decoration:none}.cp-help{margin:10px 0 0;padding:11px 12px;border-radius:10px;border:1px solid #34576c;background:#0b2435;color:#b8c9d4;font-size:12px;line-height:1.5}.cp-help b{color:#fff}.cp-filters{display:grid;grid-template-columns:2fr 1fr 1fr;gap:10px;margin:18px 0}.cp-filters label{font-size:11px;color:#b8c9d4;font-weight:700}.cp-filters input,.cp-filters select{width:100%;margin-top:6px;padding:12px;border-radius:10px;border:1px solid #3b6077;background:#071b29;color:#fff;font:inherit}.cp-results{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:11px;max-height:720px;overflow:auto}.cp-card{border:1px solid #2e5268;background:#0a2234;border-radius:14px;padding:15px}.cp-card-top{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}.cp-card h3{margin:0;font-size:16px;line-height:1.35}.cp-badge{font-size:10px;padding:5px 8px;border-radius:999px;background:#154938;color:#aef0c9;white-space:nowrap}.cp-facts{display:grid;grid-template-columns:1fr 1fr;gap:7px 12px;margin-top:13px}.cp-key{display:block;color:#8fa8b8;font-size:10px}.cp-fact strong{display:block;font-size:12px;line-height:1.4;overflow-wrap:anywhere}.cp-missing{color:#f5c877}.cp-foot{border-top:1px solid #26475c;margin-top:12px;padding-top:10px;display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:11px;color:#9fb4c1}.cp-unlock{border:1px solid #d2a24d;background:#d2a24d;color:#071827;border-radius:9px;padding:8px 10px;font-weight:850;cursor:pointer}.cp-unlock:disabled{opacity:.65;cursor:default}.cp-contact-msg,.cp-intro-status{margin-top:9px;color:#efc675;font-size:11px;line-height:1.45}.cp-intro-status{padding:10px;background:#0b2a24;border:1px solid #285e4d;border-radius:9px;color:#aee7c6}.cp-empty{grid-column:1/-1;padding:20px;border:1px dashed #3b6077;border-radius:12px;color:#b8c9d4;line-height:1.55}.cp-empty b{color:#fff}@media(max-width:820px){.cp-filters{grid-template-columns:1fr 1fr}}@media(max-width:700px){.cp-panel{margin-left:8px;margin-right:8px;padding:16px}.cp-head{display:block}.cp-count{display:inline-block;margin-top:12px}.cp-access{align-items:flex-start;flex-direction:column}.cp-filters{grid-template-columns:1fr}.cp-results{grid-template-columns:1fr;max-height:none}.cp-facts{grid-template-columns:1fr 1fr}}';document.head.appendChild(css)}

function needsFirstSector(state){
  var e=state.entitlement,p=state.preferences||{};
  return e.all_sectors!==true&&!(Array.isArray(p.selected_sectors)&&p.selected_sectors.length);
}
function setHeadlineStats(visible){
  if(!window.GBCustomerView)return;
  var stats=document.querySelector('.stats');
  if(stats)stats.classList.toggle('cp-stats-paused',!visible);
}
function firstSector(){
  var clusters=(pricing()||{}).sectorClusters||{},limit=Number(entitlement().sector_limit);
  if(!Number.isFinite(limit)||limit<1||!Object.keys(clusters).length){loadState('access');return}
  var old=document.getElementById('customerSearch');if(old)old.remove();
  var panel=document.createElement('section');panel.id='customerSearch';panel.className='cp-panel cp-first-sector';
  var top=document.createElement('h2');top.textContent='Fırsatları görmek için sektörünü seç';panel.appendChild(top);
  var note=document.createElement('p');note.textContent='Bir sektör seçip kaydet. İlanlar bu ekranda açılır; bunun için ödeme veya tanıştırma kredisi gerekmez.';panel.appendChild(note);
  var form=document.createElement('form');panel.appendChild(form);
  var label=document.createElement('label');label.textContent='Sektör';label.htmlFor='gbFirstSector';form.appendChild(label);
  var select=document.createElement('select');select.required=true;select.id='gbFirstSector';form.appendChild(select);
  option(select,'','Sektör seçin');
  Object.keys(clusters).forEach(function(id){option(select,id,clusters[id].name)});
  var submit=document.createElement('button');submit.type='submit';submit.className='cp-unlock';submit.textContent='Kaydet ve ilanları göster';form.appendChild(submit);
  var status=document.createElement('p');status.setAttribute('role','status');form.appendChild(status);
  var busy=false;
  form.addEventListener('submit',async function(ev){
    ev.preventDefault();
    var id=select.value;
    if(busy||!id||!Object.prototype.hasOwnProperty.call(clusters,id))return;
    busy=true;submit.disabled=true;select.disabled=true;status.textContent='Sektör kaydediliyor…';
    try{
      var fresh=await loadAccess();
      if(!fresh||!fresh.entitlement||fresh.entitlement.active===false)throw {status:403};
      if(needsFirstSector(fresh)){
        if(Number(fresh.entitlement.sector_limit)<1)throw {status:403};
        var countries=(fresh.preferences||{}).selected_countries;
        var saved=await rpc('set_customer_preferences',{p_sectors:[id],p_countries:Array.isArray(countries)?countries:[]});
        if(!saved||saved.ok!==true)throw new Error('save');
      }
      await loadPortal();
    }catch(error){
      if(error&&error.status===401){loadState('auth');return}
      status.textContent='Seçim kaydedilemedi. Biraz sonra yeniden dene.';
    }finally{busy=false;submit.disabled=false;select.disabled=false}
  });
  installPanel(panel);
}
function loadState(kind){
  var cards=document.getElementById('cards');if(!cards)return;marketList=null;resetFilters=null;
  var old=document.getElementById('customerSearch');if(old)old.remove();
  if(window.GBCustomerView){var total=document.getElementById('sOpp');if(total){total.textContent='—';var label=total.nextElementSibling;if(label)label.textContent='Toplam kayıt';total.removeAttribute('title')}}
  var messages={loading:['Fırsatlar yükleniyor','Hesap erişiminiz ve güncel ilanlar kontrol ediliyor.'],auth:['Yeniden giriş yapın','Oturumunuz doğrulanamadı. Giriş yaptıktan sonra fırsat ekranına dönebilirsiniz.'],access:['Hesap erişiminizi kontrol edin','Bu hesap için fırsat erişimi doğrulanamadı. Paket ve hesap durumunuzu kontrol edin.'],limited:['İstek sınırına ulaşıldı','Kısa süre sonra yeniden deneyin.'],unavailable:['Fırsatlar yüklenemedi','Bağlantı veya hizmet geçici olarak kullanılamıyor. Bu durum fırsat bulunmadığı anlamına gelmez.']};
  var copy=messages[kind]||messages.unavailable,panel=document.createElement('section');panel.id='customerSearch';panel.className='cp-panel';panel.setAttribute('role','status');panel.setAttribute('aria-live','polite');
  var heading=document.createElement('h2');heading.textContent=copy[0];panel.appendChild(heading);var message=document.createElement('p');message.textContent=copy[1];panel.appendChild(message);
  if(kind==='auth'||kind==='access'){var link=document.createElement('a');link.href='/account?next=%2Fcustomer';link.target='_top';link.textContent=kind==='auth'?'Hesabınıza giriş yapın':'Hesap ve paket bilgileri';link.className='cp-unlock';panel.appendChild(link)}
  if(kind!=='loading'){var retry=document.createElement('button');retry.type='button';retry.className='cp-unlock';retry.textContent='Yeniden dene';retry.onclick=loadPortal;panel.appendChild(retry)}
  installPanel(panel);
}
function withoutAmbiguousOpportunityIds(rows){
  var counts=new Map();
  rows.forEach(function(row){
    var id=row.opportunity_id.trim();
    counts.set(id,(counts.get(id)||0)+1);
  });
  return rows.filter(function(row){return counts.get(row.opportunity_id.trim())===1});
}

async function loadPortal(){
  if(loading)return;loading=true;requestState=null;setHeadlineStats(false);loadState('loading');
  try{
    if(!token())throw {status:401};
    var results=await Promise.all([loadAccess(),loadRequests().catch(function(){return null})]);
    accessState=results[0];if(!accessState||!accessState.entitlement||typeof accessState.entitlement!=='object'||Array.isArray(accessState.entitlement))throw new Error('access');
    if(accessState.entitlement.active===false)throw {status:403};
    if(needsFirstSector(accessState)){firstSector();return}
    var feed=await readJSON('/data/latest-opportunities.json?t='+Date.now(),{cache:'no-store'});
    if(!feed.ok)throw {status:feed.status};
    if(!feed.data||!Array.isArray(feed.data.opportunities)||feed.data.opportunities.some(function(row){return !row||typeof row!=='object'||Array.isArray(row)||typeof row.opportunity_id!=='string'||!row.opportunity_id.trim()}))throw new Error('feed');
    if(requestState)pendingRequests.forEach(function(old,id){
      var current=requestState[id];
      if(!current||!current.request_id)return;
      var newer=old.at&&Date.parse(current.requested_at)>Date.parse(old.at);
      if(activeStatuses.includes(current.status)||current.request_id!==old.id||newer)clearPending(id);
    });
    var rows=withoutAmbiguousOpportunityIds(feed.data.opportunities);
    mount(rows,feed.data.opportunities.length-rows.length);setHeadlineStats(true);
  }catch(error){var status=error&&error.status;loadState(status===401?'auth':status===403?'access':status===429?'limited':'unavailable')}
  finally{loading=false}
}
if(window.GBCustomerView){var active=window.GBCustomerView();if(active==='opps'||active==='markets')currentView=active}
style();loadPortal();
})();
