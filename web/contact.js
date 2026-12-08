(function(){'use strict';var form=document.getElementById('contactForm'),button=document.getElementById('sendContact'),status=document.getElementById('contactStatus'),attempt=null;
var params=new URLSearchParams(location.search);
var topics=new Map([
  ['buy','Alım talebi'],
  ['sell','Satış teklifi'],
  ['brokerage','Profesyonel aracılık talebi']
]);
var topic=topics.get(params.get('request'));
var reference=params.get('reference')||'';
if(topic){
  var heading=document.querySelector('h1');
  heading.textContent=topic;
  heading.nextElementSibling.textContent='Bilgiler ekibimize özel olarak iletilir ve incelemeye alınır.';
  if(params.get('request')==='brokerage'){
    heading.nextElementSibling.textContent+=' Ücret, kapsam ve ödeme koşulları işleme özel sözleşmede belirlenir.';
  }
  document.getElementById('contactTopic').hidden=true;
  form.elements.topic.value=topic;
  form.elements.message.placeholder='Ürün özelliklerini, teslim koşullarını ve varsa kaynak bağlantısını yazın.';
  document.getElementById('tradeDetails').hidden=false;
  ['product','market','quantity'].forEach(function(name){
    form.elements[name].disabled=false;
    form.elements[name].required=name!=='quantity';
  });
  form.elements.message.maxLength=4200;
}
form.addEventListener('submit',async function(event){event.preventDefault();var fields=new FormData(form),data={};['name','email','topic','message','website'].forEach(function(k){data[k]=String(fields.get(k)||'').trim()});if(topic){
  var details=['Ürün veya hizmet: '+String(fields.get('product')).trim(),
    'Menşe veya hedef ülke: '+String(fields.get('market')).trim(),
    'Miktar ve birim: '+(String(fields.get('quantity')).trim()||'Belirtilmedi')];
  if(params.get('request')==='brokerage'&&/^[a-zA-Z0-9_.:-]{1,160}$/.test(reference))details.push('Fırsat referansı: '+reference);
  data.message=details.join('\n')+'\n\n'+data.message;
}
var fingerprint=JSON.stringify(data);if(!attempt||attempt.fingerprint!==fingerprint)attempt={fingerprint:fingerprint,id:crypto.randomUUID()};data.id=attempt.id;button.disabled=true;status.hidden=false;status.className='status';status.textContent='Mesajınız gönderiliyor…';
try{var response=await fetch('/api/contact',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),cache:'no-store'});var result=await response.json();if(!response.ok||!result.ok)throw Error(result.error||'contact-unavailable');if(result.state==='email_accepted'){status.className='status ok';status.textContent='Mesajınız kaydedildi ve e-posta servisine iletildi. Başvuru numarası: '+result.id;form.reset();if(topic)form.elements.topic.value=topic;attempt=null}else if(result.state==='queued'){status.textContent='Mesajınız kaydedildi. E-posta iletimi şu anda bekliyor; tekrar göndermeniz gerekmiyor. Başvuru numarası: '+result.id;form.reset();if(topic)form.elements.topic.value=topic;attempt=null}else throw Error('contact-unavailable')}
catch(error){status.className='status error';status.textContent=error.message==='contact-rate-limit'?'Kısa sürede çok fazla mesaj gönderdiniz. Biraz sonra yeniden deneyin.':error.message==='invalid-contact'?'Lütfen alanları kontrol edin; mesaj en az 10 karakter olmalı.':error.message==='contact-conflict'?'Bu gönderim numarası başka bir içerikle kullanılmış. Formu düzenleyip yeniden deneyin.':'Mesajınızın kaydedildiği doğrulanamadı. Yazdıklarınız korunuyor; tekrar deneyebilirsiniz.'}
finally{button.disabled=false}});
})();
