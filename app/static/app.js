"use strict";
const $=(s,e=document)=>e.querySelector(s),app=$("#app");
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const rb=n=>Math.round(n).toLocaleString("id-ID"),ps=x=>(x*100).toLocaleString("id-ID",{minimumFractionDigits:2,maximumFractionDigits:2})+"%";
const BL=["Januari","Februari","Maret","April","Mei","Juni","Juli","Agustus","September","Oktober","November","Desember"],nb=b=>BL[+b.slice(5)-1]+" "+b.slice(0,4);
const wkt=s=>new Date(s).toLocaleString("id-ID",{day:"numeric",month:"short",hour:"2-digit",minute:"2-digit"});
let D=null,daftar=[],lang=null,maju=null,pra=null,sibuk="",tolak=[],kt=0;
function kabar(t,salah){const k=$("#kabar");k.textContent=t;k.className=salah?"salah":"";clearTimeout(kt);kt=setTimeout(()=>k.textContent="",salah?9000:4000)}
async function api(u,o={}){
  const h={"X-Aplikasi":"auto-cutting"};if(o.data){h["Content-Type"]="application/json";o.body=JSON.stringify(o.data);o.method="POST"}
  let r;try{r=await fetch("api/"+u,{...o,headers:h})}catch{throw Error("Server tidak bisa dihubungi. Cek jaringan, lalu coba lagi.")}
  const j=await r.json().catch(()=>({}));if(r.status==401&&u!="masuk"){layarMasuk();throw Error("Sesi habis. Silakan masuk lagi.")}
  if(!r.ok)throw Error(j.pesan||"Permintaan gagal ("+r.status+").");return j}
async function jalan(f,t){if(sibuk)return;sibuk=t||"Memproses";document.body.style.cursor="progress";try{await f()}catch(e){kabar(e.message,1)}finally{sibuk="";document.body.style.cursor="";if(D&&$(".atas"))gambar()}}

function layarMasuk(){D=null;app.innerHTML=`<form class="panel masuk"><h2>Auto Cutting</h2><p class="redup">Report bulanan rasio auto cutting</p><label>Password<br><input type="password" id="sandi" autocomplete="current-password" required style="width:100%"></label><p id="sm" class="kecil" style="color:var(--salah)"></p><button class="u">Masuk</button></form>`;
  $("#sandi").focus();$("form").onsubmit=async e=>{e.preventDefault();try{await api("masuk",{data:{password:$("#sandi").value}});await mulai()}catch(x){$("#sm").textContent=x.message}}}
async function mulai(){daftar=await api("bulan");const d=new Date();d.setDate(0);const baw=`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}`;let b=location.hash.slice(1);if(!/^20\d\d-(0[1-9]|1[0-2])$/.test(b))b=daftar[0]?.bulan||baw;await buka(b)}
async function buka(b){D=await api("bulan/"+b);if(location.hash.slice(1)!=b)history.replaceState(null,"","#"+b);lang=null;pra=null;tolak=[];gambar()}
const st=()=>{const s=D.siap;return[
  {n:"File",k:!D.file.length&&!D.acuan?"Belum ada file":s?`${D.file.length} file`:"Belum lengkap",c:s?"ok":"awas"},
  {n:"Model baru",k:!s?"Menunggu file":D.butuh.length?`${D.butuh.length} perlu PFC`:"Selesai",c:!s?"":D.butuh.length?"awas":"ok"},
  {n:"Nama",k:!s?"Menunggu file":D.tanya.length?`${D.tanya.length} perlu dicek`:"Selesai",c:!s?"":D.tanya.length?"awas":"ok"},
  {n:"Report",k:!D.hasil?"Belum dibuat":D.hasil.usang?"Perlu dibuat ulang":"Siap diunduh",c:!D.hasil?"":D.hasil.usang?"awas":"ok"}]};
function gambar(){
  if(lang==null)lang=!D.siap?0:D.butuh.length?1:D.tanya.length?2:3;
  const bs=[...new Set([D.bulan,...daftar.map(x=>x.bulan)])].sort().reverse();
  const sk=scrollY;
  app.innerHTML=`<header class="atas"><b>Auto Cutting</b><label>Bulan <select id="bl">${bs.map(b=>`<option value="${b}" ${b==D.bulan?"selected":""}>${nb(b)}</option>`).join("")}<option value="+">Bulan lain…</option></select></label><button id="km">Kamus nama</button><button id="kl">Keluar</button></header>
  ${lang=="k"?"":`<nav class="langkah" aria-label="Langkah">${st().map((x,i)=>`<button data-l="${i}" ${i==lang?'aria-current="step"':""}>${i+1}. ${x.n}<small class="${x.c}">${x.k}</small></button>`).join("")}</nav>`}<main>${lang=="k"?"":[hFile,hModel,hNama,hReport][lang]()}</main>`;
  $("#bl").onchange=e=>{if(e.target.value!="+")return jalan(()=>buka(e.target.value));const m=$("main");m.innerHTML=`<form class="panel baris"><label>Bulan report <input type="month" id="bm" required min="2020-01" max="2099-12" placeholder="2026-11" pattern="20[0-9]{2}-(0[1-9]|1[0-2])"></label><button class="u">Buka</button><button type="button" id="bt">Batal</button></form>`;$("#bm").focus();$("#bt").onclick=gambar;$("form",m).onsubmit=e=>{e.preventDefault();const v=$("#bm").value;if(/^20\d\d-(0[1-9]|1[0-2])$/.test(v))jalan(()=>buka(v));else kabar("Tulis bulan seperti 2026-11.",1)}};
  $("#km").onclick=()=>jalan(async()=>{K=await api("kamus");lang="k"});$("#kl").onclick=async()=>{try{await api("keluar",{method:"POST"})}finally{layarMasuk()}};
  app.querySelectorAll("[data-l]").forEach(b=>b.onclick=()=>{lang=+b.dataset.l;pra=null;gambar();scrollTo(0,0)});
  if(lang=="k")return pKamus();[pFile,pModel,pNama,pReport][lang]();scrollTo(0,sk)}
const lanjut=(i,t)=>`<div><button class="u" data-l="${i}">${t}</button></div>`;

/* 1. File */
const JN={LPD:"LPD",REPORT:"Report acuan",PADANAN:"Padanan nama"};
function hFile(){
  const f=D.file,kur=[];if(!D.lpd)kur.push("LPD bulan ini");if(!D.acuan)kur.push("report bulanan terakhir");
  return`<div><h2>File ${nb(D.bulan)}</h2><p class="redup">Jenis dan gedung dikenali dari isi file, jadi nama file bebas. Daily boleh diunggah bertahap sepanjang bulan.</p></div>
  <div class="jatuh" id="jt">${maju?`<p>Membaca ${maju.i} dari ${maju.n}: ${esc(maju.t)}</p><div class="maju"><i style="width:${maju.i/maju.n*100}%"></i></div>`:`<p><b>Tarik file ke sini</b></p><p class="redup">LPD, report bulanan, dan daily Gedung ${D.gedung.join(", ")}. Excel (.xlsx) atau satu ZIP.</p><button class="u" id="pl">Pilih file</button><input type="file" id="fi" multiple accept=".xlsx,.xlsm,.zip" hidden>`}</div>
  ${tolak.length?`<div class="pesan">${tolak.map(esc).join("<br>")}</div>`:""}
  ${kur.length&&f.length?`<div class="pesan">Masih perlu: ${kur.join(" dan ")}.</div>`:""}
  ${D.siap?lanjut(D.butuh.length?1:D.tanya.length?2:3,"Lanjut"):""}
  <section class="panel"><h3>Kelengkapan daily</h3><p class="redup kecil">Senin sampai Sabtu. Kotak kosong berarti belum ada data. Komponen yang hanya jalan di tanggal itu akan tertulis Manual.</p><div class="gulir" style="margin-top:12px"><table class="kal"><tr><th>Gedung</th>${D.hari.map(h=>`<th>${h}</th>`).join("")}</tr>${D.gedung.map(g=>`<tr><th>${g}</th>${D.hari.map(h=>D.ada[g].includes(h)?`<td class="ada" title="Gedung ${g} tanggal ${h}: ada">✓</td>`:`<td title="Gedung ${g} tanggal ${h}: belum ada">–</td>`).join("")}</tr>`).join("")}</table></div></section>
  <section class="panel"><h3>Dipakai untuk report ini</h3><table><tr><td>LPD</td><td>${D.lpd?`${esc(D.lpd.nama)} <span class="redup">(${D.lpd.model} model, ${rb(D.lpd.qty)} pasang)</span>`:'<span class="cap awas">belum ada</span>'}</td></tr><tr><td>Report acuan</td><td>${D.acuan?esc(D.acuan):'<span class="cap awas">belum ada</span>'}</td></tr></table></section>
  ${f.length?`<section class="panel"><h3>${f.length} file terunggah</h3>${D.simpan_hari?`<p class="redup kecil">Excel daily asli dihapus otomatis ${D.simpan_hari} hari setelah bulan berakhir, kalau report-nya sudah dibuat. Datanya tetap tersimpan.</p>`:""}<div class="gulir"><table><tr><th>File</th><th>Jenis</th><th>Tanggal data</th><th>Isi</th><th>Diunggah</th><th></th></tr>${f.map(x=>`<tr><td>${esc(x.nama)}</td><td>${x.galat?'<span class="cap salah">tidak terbaca</span>':!x.jenis?'<span class="cap awas">belum dibaca</span>':`<span style="white-space:nowrap">${JN[x.jenis]||"Daily Gedung "+esc(x.jenis)}</span>`}</td><td>${tgl(x.tgl)}${x.luar?' <span class="cap awas">di luar bulan ini</span>':""}</td><td>${esc(x.galat||x.ket||"")}${x.asli_dihapus?'<br><span class="kecil redup">Excel asli sudah dihapus, datanya tetap dipakai</span>':""}</td><td class="kecil redup">${wkt(x.waktu)}</td><td>${x.asli_dihapus?"":`<button class="t" data-bc="${x.id}">${x.jenis||x.galat?"Baca ulang":"Baca"}</button>`}<button class="t" data-hp="${x.id}" aria-label="Hapus ${esc(x.nama)}">Hapus</button></td></tr>`).join("")}</table></div></section>`:""}`}
function tgl(t){if(!t?.length)return"";const f=x=>x.slice(8)+"/"+x.slice(5,7);return t.length>2?`${f(t[0])} – ${f(t.at(-1))}`:t.map(f).join(", ")}
function pFile(){
  const j=$("#jt"),i=$("#fi");if(i){$("#pl").onclick=()=>i.click();i.onchange=()=>kirim([...i.files])}
  j.ondragover=e=>{e.preventDefault();j.classList.add("aktif")};j.ondragleave=()=>j.classList.remove("aktif");j.ondrop=e=>{e.preventDefault();j.classList.remove("aktif");if(!maju)kirim([...e.dataTransfer.files])};
  app.querySelectorAll("[data-bc]").forEach(b=>b.onclick=()=>jalan(async()=>{await api(`bulan/${D.bulan}/baca/${b.dataset.bc}`,{method:"POST"});D=await api("bulan/"+D.bulan)}));
  app.querySelectorAll("[data-hp]").forEach(b=>b.onclick=()=>{if(b.dataset.y)return jalan(async()=>{D=await api(`bulan/${D.bulan}/file/${b.dataset.hp}`,{method:"DELETE"});kabar("File dihapus.")});b.dataset.y=1;b.textContent="Yakin hapus?";setTimeout(()=>{b.dataset.y="";b.textContent="Hapus"},4000)})}
function kirim(fs){if(!fs.length)return;jalan(async()=>{
  const b=D.bulan;tolak=[];let antre=[];try{
  for(let i=0;i<fs.length;i++){maju={i:i+1,n:fs.length,t:"mengirim "+fs[i].name};gambar();const f=new FormData;f.append("file",fs[i]);const r=await api(`bulan/${b}/unggah`,{method:"POST",body:f});antre.push(...r.baru);tolak.push(...r.tolak)}
  for(let i=0;i<antre.length;i++){maju={i:i+1,n:antre.length,t:antre[i].nama};gambar();await api(`bulan/${b}/baca/${antre[i].id}`,{method:"POST"})}
  }finally{maju=null;D=await api("bulan/"+b);daftar=await api("bulan")}
  if(antre.length)kabar(`${antre.length} file selesai dibaca.`)})}
addEventListener("beforeunload",e=>{if(maju)e.preventDefault()});

/* 2. Model baru */
const kosong=`<div class="pesan">Unggah LPD dan report bulanan terakhir dulu di langkah File.</div>`;
const tk=(k,m)=>`<div class="gulir"><table><tr><th class="n">No</th><th>Komponen</th><th class="n">Pcs</th><th>Dev</th>${m?"<th>Mesin di PFC</th>":""}</tr>${k.map((c,i)=>`<tr><td class="n">${i+1}</td><td>${esc(c.nama)}</td><td class="n">${c.pcs}</td><td><span class="cap ${c.dev}">${c.dev||"-"}</span></td>${m?`<td class="kecil redup">${esc(c.mesin||"tidak ada tabel mesin")}</td>`:""}</tr>`).join("")}</table></div>`;
function hModel(){
  if(!D.siap)return kosong;const m=D.butuh[0];let h=`<div><h2>Model baru</h2><p class="redup">Model di LPD yang belum punya daftar komponen di report. Cukup diisi sekali, bulan berikutnya tidak ditanya lagi.</p></div>`;
  if(m){const n=D.butuh.length;h+=`<section class="panel" style="display:grid;gap:16px"><div><p class="redup kecil">${n} model tersisa, mulai dari qty terbesar</p><h2>${esc(m.model)}</h2><p>${rb(m.qty)} pasang</p></div>`;
    if(pra)h+=`<div class="baris jarak"><h3>${esc(pra.nama)}: ${pra.komp.length} komponen</h3><span class="kecil redup">Cocokkan dulu dengan PDF-nya</span></div>${tk(pra.komp,1)}${n>1?`<fieldset style="border:0;padding:0;margin:0"><legend><b>Model lain yang memakai PFC ini</b></legend><div class="pilihan">${D.butuh.slice(1).map(x=>`<label><input type="checkbox" name="ikut" value="${esc(x.model)}"> ${esc(x.model)}</label>`).join("")}</div></fieldset>`:""}<div class="baris"><button class="u" id="sp">Simpan komponen</button><button id="ul">Unggah PDF lain</button></div>`;
    else h+=`<div class="baris"><button class="u" id="up">Unggah PFC (PDF)</button><button id="lw">Lewati dulu</button><input type="file" id="pf" accept=".pdf" hidden></div>
      <p class="kecil redup">${m.sementara?`Kalau dilewati, model ini sementara memakai komponen ${esc(m.sementara)}.`:"Kalau dilewati, qty tetap tercatat, tetapi model ini belum dihitung di rasio."}</p>
      <details><summary>Tidak perlu PFC?</summary><div style="display:grid;gap:14px;margin-top:12px"><label><b>Komponennya sama dengan model lain</b><br><span class="kecil redup">Komponen dan Dev disalin, modelnya tetap terpisah.</span><br><span class="baris"><input type="text" id="sm" list="lb" placeholder="Ketik nama model" style="width:320px"><button id="sb">Samakan</button></span></label>
      <label><b>Hanya beda penulisan nama</b><br><span class="kecil redup">Modelnya sudah ada di report dengan nama lain.</span><br><span class="baris"><input type="text" id="bd" list="lr" placeholder="Ketik nama di report" style="width:320px"><button id="bb">Pakai nama ini</button></span></label></div>
      <datalist id="lb">${D.blok.map(x=>`<option value="${esc(x)}">`).join("")}</datalist><datalist id="lr">${D.baris.map(x=>`<option value="${esc(x)}">`).join("")}</datalist></details>`;
    h+=`</section>`;
    if(n>1)h+=`<section class="panel"><h3>Berikutnya</h3><table>${D.butuh.slice(1).map(x=>`<tr><td>${esc(x.model)}</td><td class="n">${rb(x.qty)} pasang</td></tr>`).join("")}</table></section>`}
  else h+=`<div class="pesan ok">Semua model sudah punya daftar komponen${D.dilewati.length?", kecuali yang dilewati":""}.</div>`+lanjut(D.tanya.length?2:3,"Lanjut");
  if(D.dilewati.length)h+=`<section class="panel"><h3>Dilewati</h3><table>${D.dilewati.map(x=>`<tr><td>${esc(x.model)}</td><td class="n">${rb(x.qty)} pasang</td><td>${x.sementara?"memakai "+esc(x.sementara):"belum dihitung di rasio"}</td><td><button class="t" data-bt="${esc(x.model)}">Isi sekarang</button></td></tr>`).join("")}</table></section>`;
  if(D.selesai.length)h+=`<section class="panel"><h3>Sudah diisi</h3>${D.selesai.map(x=>`<details style="padding:8px 0"><summary>${esc(x.model)} <span class="redup">– ${esc(x.sumber)}, ${x.komp.length} komponen</span></summary>${tk(x.komp)}<button class="t" data-bt="${esc(x.model)}">Isi ulang model ini</button></details>`).join("")}</section>`;
  return h}
function pModel(){
  if(!D.siap)return;const m=D.butuh[0]?.model,k=d=>jalan(async()=>{D=await api(`bulan/${D.bulan}/model`,{data:{model:m,...d}});pra=null;if(!D.butuh.length&&d.aksi!="batal")kabar("Semua model selesai.")});
  app.querySelectorAll("[data-bt]").forEach(b=>b.onclick=()=>k({aksi:"batal",model:b.dataset.bt}));if(!m)return;
  if(pra){$("#sp").onclick=()=>k({aksi:"pfc",token:pra.token,ikut:[...app.querySelectorAll("[name=ikut]:checked")].map(x=>x.value)});$("#ul").onclick=()=>{pra=null;gambar()};return}
  $("#up").onclick=()=>$("#pf").click();$("#pf").onchange=e=>{const f=new FormData;f.append("file",e.target.files[0]);jalan(async()=>{pra=await api(`bulan/${D.bulan}/pfc`,{method:"POST",body:f})})};
  $("#lw").onclick=()=>k({aksi:"lewati"});$("#sb").onclick=()=>k({aksi:"samakan",dari:$("#sm").value});$("#bb").onclick=()=>k({aksi:"beda",nama:$("#bd").value})}

/* 3. Nama */
function kartu(v,i){const s=v.saran?v.saran.split("; "):[];const ur=[...v.daftar.filter(x=>s.includes(x)),...v.daftar.filter(x=>!s.includes(x))];
  return`<div class="tanya" data-i="${i}"><div><h3>${esc(v.nama)}</h3>${v.model?`<p>di model ${esc(v.model)}</p>`:"<p>nama model</p>"}<p class="kecil redup">${esc(v.contoh)}</p></div><div>${s.length?`<p>Saran: <b>${s.map(esc).join(", ")}</b></p>`:"<p>Tidak ada saran. Pilih dari daftar.</p>"}
  <details ${s.length?"":"open"}><summary>${s.length?"Pilih yang lain":"Daftar pilihan"}</summary><div class="pilihan">${ur.map(x=>`<label><input type="checkbox" value="${esc(x)}" ${s.includes(x)?"checked":""}> ${esc(x)}</label>`).join("")}</div></details>
  <div class="baris" style="margin-top:10px"><button class="u" data-a="ok">${s.length?"Benar, simpan":"Simpan pilihan"}</button><button data-a="nanti">Nanti</button><button class="t" data-a="abaikan">${v.model?"Bukan komponen report, abaikan":"Abaikan model ini"}</button></div></div></div>`}
function hNama(){
  if(!D.siap)return kosong;const t=D.tanya,ds=t.filter(v=>v.saran).length;
  let h=`<div><h2>Nama belum dikenal</h2><p class="redup">Penulisan di daily berbeda dengan LPD atau report. Jawaban disimpan di kamus dan dipakai seterusnya.</p></div>`;
  if(t.length)h+=`<section class="panel"><div class="baris jarak" style="padding-bottom:16px"><h3>${t.length} nama</h3>${ds>1?`<button id="sm">Terima ${ds} saran sekaligus</button>`:""}</div>${t.map(kartu).join("")}</section>`;
  else h+=`<div class="pesan ok">Semua nama sudah dikenali${D.tunda.length?", kecuali yang ditunda":""}.</div>`+(D.butuh.length?lanjut(1,"Selesaikan model baru"):lanjut(3,"Lanjut"));
  if(D.tunda.length)h+=`<section class="panel"><h3>Ditunda</h3><p class="redup kecil">Belum dihitung, jadi komponennya bisa tertulis Manual.</p>${D.tunda.map((v,i)=>kartu(v,"t"+i)).join("")}</section>`;return h}
function pNama(){
  if(!D.siap)return;const k=j=>jalan(async()=>{D=await api(`bulan/${D.bulan}/nama`,{data:{jawaban:j}})}),r=(v,x)=>({jenis:v.jenis,model:v.model,nama:v.nama,...x});
  app.querySelectorAll(".tanya").forEach(e=>{const i=e.dataset.i,v=i[0]=="t"?D.tunda[+i.slice(1)]:D.tanya[+i];e.querySelectorAll("[data-a]").forEach(b=>b.onclick=()=>{const p=[...e.querySelectorAll("input:checked")].map(x=>x.value);if(b.dataset.a=="ok"&&!p.length)return kabar("Centang minimal satu pilihan.",1);k([r(v,{aksi:b.dataset.a,padanan:p})])})});
  if($("#sm"))$("#sm").onclick=()=>k(D.tanya.filter(v=>v.saran).map(v=>r(v,{aksi:"ok",padanan:v.saran.split("; ")})))}

/* 4. Report */
function tw(w){if(!w.length)return"";const g={};w.forEach(x=>(g[x[0]]??=[]).push(x));return`<section class="panel"><h3>${w.length} catatan</h3>${Object.entries(g).map(([k,a])=>`<details style="padding:6px 0"><summary>${esc(k)} (${a.length})</summary><ul style="margin:6px 0 0;padding-left:20px">${a.map(x=>`<li>${esc(x[1])}${x[2]?` <span class="kecil redup">${esc(x[2])}</span>`:""}</li>`).join("")}</ul></details>`).join("")}</section>`}
function hReport(){
  if(!D.siap)return kosong;const h=D.hasil,b=D.butuh.length,t=D.tanya.length,kr=D.gedung.filter(g=>!D.ada[g].length);
  let o=`<div><h2>Report ${nb(D.bulan)}</h2>${h?`<p class="redup">Dibuat ${wkt(h.waktu)}</p>`:""}</div>`;
  if(b||t)o+=`<div class="pesan">Sebelum membuat report, selesaikan ${[b?`${b} model baru`:"",t?`${t} nama`:""].filter(Boolean).join(" dan ")}.</div>`+lanjut(b?1:2,"Selesaikan sekarang");
  else if(!h||h.usang)o+=`${h?`<div class="pesan">Ada data yang berubah setelah report ini dibuat. Buat ulang supaya hasilnya sesuai.</div>`:""}${kr.length?`<div class="pesan">Belum ada daily dari Gedung ${kr.join(", ")}.</div>`:""}<div class="baris"><button class="u" id="bu" ${sibuk?"disabled":""}>${sibuk?"Membuat report…":h?"Buat ulang report":"Buat report"}</button></div>`;
  if(h)o+=`<section class="panel" style="display:grid;gap:20px;${h.usang?"opacity:.6":""}"><div class="rasio"><div class="a">Actual<strong>${ps(h.rasio[2])}</strong></div><div>Dev<strong>${ps(h.rasio[0])}</strong></div><div>IE<strong>${ps(h.rasio[1])}</strong></div></div>
    <p>Komponen: <span class="cap OKC">OKC ${rb(h.okc)}</span> <span class="cap Laser">Laser ${rb(h.laser)}</span> <span class="cap">Manual ${rb(h.manual)}</span></p>${h.hijau.length?`<p>Model baru di Data Cutting: ${h.hijau.map(esc).join(", ")}</p>`:""}
    <div class="baris"><a class="tombol" href="api/bulan/${D.bulan}/unduh/report">Unduh report bulanan</a><a class="tombol k" href="api/bulan/${D.bulan}/unduh/cek">Unduh cek data</a></div></section>`;
  return o+tw(h&&!h.usang?h.warn:D.warn)}
function pReport(){const b=$("#bu");if(b)b.onclick=()=>{jalan(async()=>{D=await api(`bulan/${D.bulan}/proses`,{method:"POST"});kabar("Report selesai dibuat.")});gambar()}}

/* Kamus */
let K=null;
function pKamus(){
  $("main").innerHTML=`<div class="baris jarak"><div><h2>Kamus nama</h2><p class="redup">Dipakai untuk semua bulan. Kalau ada yang salah, hapus barisnya, lalu sistem akan menanyakannya lagi.</p></div><div class="baris"><a class="tombol k" href="api/kamus.xlsx">Unduh Excel</a><button id="kb">Kembali</button></div></div>
  <section class="panel"><h3>${K.nama.length} nama</h3>${K.nama.length?`<div class="gulir"><table><tr><th>Nama di file</th><th>Artinya</th><th>Berlaku di model</th><th></th></tr>${K.nama.map(r=>`<tr><td>${esc(r.nama)}</td><td>${r.ok=="OK"?esc(r.padanan):'<span class="cap">diabaikan</span>'}</td><td>${esc(r.model||(r.jenis=="MODEL LPD"?"nama model di LPD":"nama model di daily"))}</td><td><button class="t" data-id="${esc(r.id)}">Hapus</button></td></tr>`).join("")}</table></div>`:'<p class="redup">Belum ada. Terisi sendiri saat Anda menjawab di langkah Nama.</p>'}</section>
  <section class="panel"><h3>${K.model.length} model yang komponennya diisi lewat aplikasi</h3>${K.model.length?`<table><tr><th>Model</th><th>Sumber</th><th class="n">Komponen</th><th></th></tr>${K.model.map(r=>`<tr><td>${esc(r.model)}</td><td>${esc(r.sumber)}</td><td class="n">${r.jumlah}</td><td><button class="t" data-m="${esc(r.model)}">Hapus</button></td></tr>`).join("")}</table>`:""}</section>`;
  const h=(b,d)=>b.onclick=()=>{if(b.dataset.y)return jalan(async()=>{K=await api("kamus/hapus",{data:d});D=await api("bulan/"+D.bulan)});b.dataset.y=1;b.textContent="Yakin hapus?"};
  app.querySelectorAll("[data-id]").forEach(b=>h(b,{id:b.dataset.id}));app.querySelectorAll("[data-m]").forEach(b=>h(b,{model:b.dataset.m}));$("#kb").onclick=()=>{lang=null;gambar()}}
addEventListener("hashchange",()=>{if(D&&location.hash.slice(1)!=D.bulan)jalan(()=>buka(location.hash.slice(1)))});
mulai().catch(e=>{if(!$(".masuk"))app.innerHTML=`<main><div class="pesan salah">${esc(e.message)}</div></main>`});
