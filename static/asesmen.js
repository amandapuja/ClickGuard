(function(){
const items=JSON.parse(document.getElementById('items').textContent),app=document.getElementById('app'),csrf=app.dataset.csrf;
const $=s=>document.querySelector(s);let i=0,resp=null,conf=null,t0=0;const answers=[];
const steps=$('#steps');items.forEach(()=>steps.appendChild(document.createElement('i')));
function show(){resp=conf=null;$('#stim').textContent=items[i].stimulus;$('#counter').textContent='Contoh '+(i+1)+' dari '+items.length;
 [...steps.children].forEach((e,k)=>e.className=k<i?'on':k===i?'now':'');
 document.querySelectorAll('.ans,#scale button').forEach(b=>b.setAttribute('aria-pressed','false'));
 $('#conf').hidden=true;$('#next').disabled=true;$('#next').textContent=i===items.length-1?'Selesai dan lihat hasil':'Lanjut';t0=performance.now();}
document.querySelectorAll('.ans').forEach(b=>b.addEventListener('click',()=>{
 if(resp===null){window._t=(performance.now()-t0)/1000}  // waktu sampai pilihan pertama
 resp=b.dataset.v;document.querySelectorAll('.ans').forEach(x=>x.setAttribute('aria-pressed',x===b));$('#conf').hidden=false;}));
document.querySelectorAll('#scale button').forEach(b=>b.addEventListener('click',()=>{conf=+b.dataset.c;
 document.querySelectorAll('#scale button').forEach(x=>x.setAttribute('aria-pressed',x===b));$('#next').disabled=false;}));
$('#next').addEventListener('click',async()=>{
 answers.push({case_id:items[i].case_id,response:resp,time:Math.max(0.1,+window._t.toFixed(1)),confidence:conf});
 if(i<items.length-1){i++;show();return}
 $('#next').disabled=true;
 try{const r=await fetch('/api/kirim',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({answers})});
  const d=await r.json();if(!r.ok)throw new Error(d.error||'Gagal menyimpan');render(d);}
 catch(e){$('#err').textContent=e.message+' Muat ulang halaman jika masalah berlanjut.';$('#next').disabled=false;}});
function el(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!==undefined)e.textContent=x;return e}
function render(d){$('#quiz').hidden=true;const r=$('#result');r.hidden=false;r.innerHTML='';
 r.append(el('p','hint','Terima kasih. Jawaban Anda tersimpan dengan kode '+d.code+'.'));
 const s=el('p','score',String(d.score));s.append(el('small','',' dari 5 benar'));r.append(s);
 r.append(el('p','lede','Berikut kunci dan alasannya. Alasan ini bisa Anda pakai untuk memeriksa tautan sungguhan.'));
 d.feedback.forEach(f=>{const b=el('div','fb');const h=el('div');h.append(el('span','tag '+(f.correct?'ok':'no'),f.correct?'Benar':'Kurang tepat'),el('span','tag k','Kunci: '+f.true_label),el('span','tag k','Jawaban Anda: '+f.response));
  const c=el('code','',f.stimulus);c.style.display='block';c.style.margin='10px 0 6px';b.append(h,c,el('p','',f.explanation));r.append(b)});
 r.append(el('p','hint','Tidak ada kata sandi atau tautan aktif yang dikumpulkan. Terima kasih sudah berpartisipasi.'));
 window.scrollTo(0,0);}
show();})();
