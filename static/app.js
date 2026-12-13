"use strict";
// WePack Grafik — arayüz

const $ = (s, k = document) => k.querySelector(s);
const $$ = (s, k = document) => [...k.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const DURUMLAR = { taslak: "Taslak", onayda: "Onayda", revize: "Revize istendi", onaylandi: "Onaylandı" };
const KAPLAMALAR = ["Mat Selefon", "Parlak Selefon", "Dispersiyon Lak", "UV Lak", "Lokal Lak", "Gofre", "Varak", "Soft Touch"];
const trk = (s) => (s || "").toLocaleLowerCase("tr").trim();
const VARLIK_TURLERI = { logo: "Logo", foto: "Fotoğraf", metin: "Metin", referans: "Örnek (stil)", diger: "Diğer görsel" };
const HAZIR_MOD = { bicak: "bıçak dosyanın içinden", orta: "bıçağın ortasına oturtuldu" };

async function api(yol, ayar = {}) {
  const r = await fetch("/api/" + yol, ayar);
  const t = r.headers.get("Content-Type") || "";
  const veri = t.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw new Error((veri && veri.hata) || "Hata " + r.status);
  return veri;
}
const jpost = (yol, veri, yontem = "POST") => api(yol, { method: yontem, headers: { "Content-Type": "application/json" }, body: JSON.stringify(veri || {}) });

function bildir(m, hata = false) {
  const b = $("#bildirim");
  b.textContent = m;
  b.className = "bildirim" + (hata ? " hata" : "");
  b.hidden = false;
  clearTimeout(bildir.z);
  bildir.z = setTimeout(() => (b.hidden = true), hata ? 7000 : 3000);
}

function modal(html, genis = false) {
  const k = $("#modalKutu");
  k.className = "modal-kutu" + (genis ? " genis" : "");
  k.innerHTML = html;
  $("#modal").hidden = false;
  return k;
}
function modalKapat() { $("#modal").hidden = true; $("#modalKutu").innerHTML = ""; }
$("#modal").addEventListener("mousedown", (e) => { if (e.target.id === "modal") modalKapat(); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape") modalKapat(); });

// uzun işleri izle
async function gorevBekle(gid, yazdir) {
  for (;;) {
    await new Promise((r) => setTimeout(r, 1200));
    const g = await api("gorev/" + gid);
    if (yazdir) yazdir(g);
    if (g.durum === "bitti") return g.sonuc;
    if (g.durum === "hata") throw new Error(g.mesaj);
  }
}

async function dosyaGonder(yol, dosya, basliklar = {}) {
  return api(yol, { method: "POST", headers: { "X-Dosya-Adi": encodeURIComponent(dosya.name), ...basliklar }, body: dosya });
}

function birakAlani(el, cb, coklu = true, kabul = "") {
  const inp = document.createElement("input");
  inp.type = "file"; inp.multiple = coklu; if (kabul) inp.accept = kabul; inp.hidden = true;
  el.appendChild(inp);
  el.addEventListener("click", (e) => { if (e.target !== inp) inp.click(); });
  inp.addEventListener("change", () => { if (inp.files.length) cb([...inp.files]); inp.value = ""; });
  el.addEventListener("dragover", (e) => { e.preventDefault(); el.classList.add("uzerinde"); });
  el.addEventListener("dragleave", () => el.classList.remove("uzerinde"));
  el.addEventListener("drop", (e) => { e.preventDefault(); e.stopPropagation(); katmanKapat(); el.classList.remove("uzerinde"); if (e.dataTransfer.files.length) cb([...e.dataTransfer.files]); });
}

// ------------------------------------------------------------------ yönlendirme
window.addEventListener("hashchange", yonlendir);
function yonlendir() {
  const h = location.hash.replace(/^#/, "") || "/";
  $$(".sekmeler a").forEach((a) => a.classList.toggle("aktif", (h.startsWith("/ayarlar") ? "ayarlar" : h.startsWith("/posta") ? "posta" : "liste") === a.dataset.sekme));
  if (h.startsWith("/is/")) return isEkrani(parseInt(h.split("/")[2]));
  if (h.startsWith("/ayarlar")) return ayarlarEkrani();
  if (h.startsWith("/posta")) return postaEkrani(parseInt(h.split("/")[2]) || null);
  return listeEkrani();
}

async function ustDurum() {
  try {
    const d = await api("durum");
    const r = $("#postaRozet"); r.hidden = !d.posta_yeni; r.textContent = d.posta_yeni || "";
    $("#ustDurum").innerHTML = d.claude ? "" : `<a href="#/ayarlar" class="etiket revize">${d.baglanti === "api" ? "Claude API anahtarı girilmedi" : "Claude aboneliğine giriş yapılmadı"}</a>`;
  } catch (e) {}
}

// ------------------------------------------------------------------ liste
async function listeEkrani() {
  const ana = $("#ana");
  ana.innerHTML = `<div class="liste-ust"><h2>Grafik İşleri</h2>
    <select id="durumSuz"><option value="">Tüm durumlar</option>${Object.entries(DURUMLAR).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select>
    <input type="search" class="ara" id="ara" placeholder="Müşteri, ürün, bıçak kodu ara">
    <button class="dugme ana" id="yeniIs">＋ Yeni iş</button></div>
    <p class="ipucu">Bıçak izini ve dosyaları bu pencereye sürükleyip bırakarak da yeni iş açabilirsiniz.</p><div id="tablo"></div>`;
  const isler = await api("isler");
  const ciz = () => {
    const q = $("#ara").value.toLocaleLowerCase("tr");
    const d = $("#durumSuz").value;
    const l = isler.filter((i) => (!d || i.durum === d) && (!q || `${i.musteri} ${i.urun} ${i.bicak_kodu}`.toLocaleLowerCase("tr").includes(q)));
    $("#tablo").innerHTML = l.length ? `<table class="tablo"><thead><tr><th>Müşteri</th><th>Ürün</th><th>Bıçak kodu</th><th>Baskı</th><th>Sürüm</th><th>Onay</th><th>Durum</th><th>Güncelleme</th></tr></thead><tbody>
      ${l.map((i) => `<tr data-id="${i.id}"><td><b>${esc(i.musteri) || "—"}</b></td><td>${esc(i.urun) || "—"}</td><td>${esc(i.bicak_kodu)}</td>
      <td><span class="etiket ${i.baski_turu}">${i.baski_turu === "flekso" ? "Flekso" : "Ofset"}</span></td><td>${i.son_surum ? "v" + i.son_surum : "—"}</td>
      <td>${i.son_onay ? "ONAY " + String(i.son_onay).padStart(3, "0") : "—"}</td>
      <td><span class="etiket ${i.durum}">${DURUMLAR[i.durum] || i.durum}</span></td><td>${esc((i.guncelleme || "").slice(0, 16))}</td></tr>`).join("")}</tbody></table>`
      : `<div class="kart bos">${isler.length ? "Eşleşen iş yok." : "Henüz iş yok. “Yeni iş” ile başlayın: bıçak izini ekleyin, malzemeleri verin, Claude tasarlasın."}</div>`;
    $$("#tablo tbody tr").forEach((tr) => tr.addEventListener("click", () => (location.hash = "#/is/" + tr.dataset.id)));
  };
  $("#ara").addEventListener("input", ciz);
  $("#durumSuz").addEventListener("change", ciz);
  $("#yeniIs").addEventListener("click", () => yeniIsModal());
  ciz();
}

async function musteriListesi() {
  if (!musteriListesi.v) musteriListesi.v = await api("musteriler").catch(() => ({ "Yurtiçi": [], "Yurtdışı": [] }));
  return musteriListesi.v;
}

async function yeniIsModal(dosyalar = []) {
  const m = await musteriListesi();
  const k = modal(`<h3>Yeni grafik işi</h3>
    ${dosyalar.length ? `<p class="ipucu">${dosyalar.length} dosya iş açılınca eklenecek: ${dosyalar.map((f) => esc(f.name)).join(", ")}</p>` : ""}
    <label class="alan">Müşteri<input type="text" id="yMusteri" list="musteriDL" placeholder="Klasör adıyla aynı yazın" autofocus></label>
    <datalist id="musteriDL">${[...m["Yurtiçi"], ...m["Yurtdışı"]].map((x) => `<option value="${esc(x)}">`).join("")}</datalist>
    <label class="alan">Ürün adı<input type="text" id="yUrun" placeholder="Boş bırakırsanız bıçak izi dosya adından alınır"></label>
    <div class="iki"><label class="alan">Baskı<div class="bolumlu" data-ad="baski_turu"><button data-v="ofset" class="secili">Ofset</button><button data-v="flekso">Flekso</button></div></label>
    <label class="alan">Sıvama<div class="bolumlu" data-ad="sivama"><button data-v="0" class="secili">Yok</button><button data-v="1">Sıvamalı</button></div></label>
    <label class="alan">İş<div class="bolumlu" data-ad="kapsam"><button data-v="yerlesim" class="secili">Yalnız yerleşim</button><button data-v="tasarim">Tam tasarım</button><button data-v="hazir">Hazır tasarım</button></div></label></div>
    <div class="modal-alt"><button class="dugme" onclick="modalKapat()">Vazgeç</button><button class="dugme ana" id="yOlustur">Oluştur</button></div>`);
  bolumluBagla(k);
  $("#yOlustur").addEventListener("click", async () => {
    const musteri = $("#yMusteri").value.trim();
    const bolge = m["Yurtdışı"].some((x) => x.toLocaleLowerCase("tr") === musteri.toLocaleLowerCase("tr")) ? "Yurtdışı" : "Yurtiçi";
    const r = await jpost("isler", { musteri, bolge, urun: $("#yUrun").value.trim(), baski_turu: bolumluDeger(k, "baski_turu"), sivama: parseInt(bolumluDeger(k, "sivama") || "0"), kapsam: bolumluDeger(k, "kapsam") });
    modalKapat();
    if (dosyalar.length) BEKLEYEN = { id: r.id, dosyalar };
    location.hash = "#/is/" + r.id;
  });
}

function bolumluBagla(kok, cb) {
  $$(".bolumlu", kok).forEach((b) => b.addEventListener("click", (e) => {
    const d = e.target.closest("button");
    if (!d) return;
    e.preventDefault();
    $$("button", b).forEach((x) => x.classList.toggle("secili", x === d));
    if (cb) cb(b.dataset.ad, d.dataset.v);
  }));
}
const bolumluDeger = (kok, ad) => $(`.bolumlu[data-ad="${ad}"] .secili`, kok)?.dataset.v;

// ------------------------------------------------------------------ iş ekranı
const D = { is: null, secili: null, bicakGoster: true, ill: false, zoom: null };

async function isEkrani(id, sessiz = false) {
  let veri;
  try { veri = await api("isler/" + id); } catch (e) { $("#ana").innerHTML = `<div class="kart bos">${esc(e.message)}</div>`; return; }
  const ayni = D.is && D.is.is.id === id;
  D.is = veri;
  const s = veri.surumler;
  if (!ayni || !s.some((x) => x.no === D.secili)) D.secili = s.length ? s[s.length - 1].no : null;
  const i = veri.is;
  const baslik = [i.bicak_kodu, i.urun].filter(Boolean).join(" ") || "Yeni iş";
  const kaydirma = $(".is-sol")?.scrollTop;
  $("#ana").innerHTML = `
  <div class="is-ust"><a class="dugme kucuk" href="#/">‹ İşler</a><h2>${esc(baslik)}</h2><span class="alt">${esc(i.musteri)}</span>
    <span class="etiket ${i.durum}">${DURUMLAR[i.durum]}</span>
    <div class="dugmeler">
      <button class="dugme kucuk" data-durum="revize">Revize istendi</button>
      <button class="dugme kucuk" data-durum="onaylandi">✓ Onaylandı</button>
      ${i.durum !== "taslak" ? `<button class="dugme kucuk" data-durum="taslak">Taslağa al</button>` : ""}
      <button class="dugme kucuk tehlike" id="isSil">Sil</button>
    </div></div>
  <div class="is-duzen">
    <div class="is-sol">${bilgilerHTML(i)}${bicakHTML(i)}${varliklarHTML(veri.varliklar)}</div>
    <div class="is-orta">${tuvalHTML()}${claudeHTML()}</div>
    <div class="is-sag">${ciktilarHTML(veri.ciktilar, i)}</div>
  </div>`;
  if (kaydirma) $(".is-sol").scrollTop = kaydirma;
  bilgilerBagla(i);
  bicakBagla(i);
  varliklarBagla(i);
  tuvalBagla();
  claudeBagla(i);
  ciktilarBagla();
  // Onay, müşteriye gönderilen PDF'in kendi numarasına bağlanır (o PDF'in grafik sürümü de onunla gelir)
  const onayla = async (c) => {
    await jpost("isler/" + id, { durum: "onaylandi", onaylanan_onay: c ? c.onay_no : null, onaylanan_surum: c ? c.surum_no : D.secili }, "PUT");
    modalKapat();
    bildir(c ? `ONAY ${String(c.onay_no).padStart(3, "0")} onaylandı` : DURUMLAR.onaylandi);
    isEkrani(id);
  };
  $$("[data-durum]").forEach((b) => b.addEventListener("click", async () => {
    const d = { durum: b.dataset.durum };
    if (d.durum === "onaylandi") {
      const c = veri.ciktilar;
      if (c.length === 1) return onayla(c[0]);
      if (c.length > 1) {
        modal(`<h3>Müşteri hangi onay PDF'ini onayladı?</h3><div class="dugmeler" style="flex-direction:column;align-items:stretch">
          ${c.slice().reverse().map((x) => `<button class="dugme" data-onay-sec="${x.onay_no}">ONAY ${String(x.onay_no).padStart(3, "0")} · v${x.surum_no} · ${esc(x.olusturma.slice(0, 16))}${x.baski_pdf ? "" : " · yalnız onay"}</button>`).join("")}</div>`);
        $$("[data-onay-sec]").forEach((m) => m.addEventListener("click", () => onayla(c.find((x) => x.onay_no === +m.dataset.onaySec))));
        return;
      }
      return onayla(null);
    }
    await jpost("isler/" + id, d, "PUT");
    bildir(DURUMLAR[d.durum]);
    isEkrani(id);
  }));
  $$("[data-onayla]").forEach((b) => b.addEventListener("click", () => onayla(veri.ciktilar.find((x) => x.onay_no === +b.dataset.onayla))));
  $("#isSil").addEventListener("click", async () => {
    if (!confirm("Bu iş, sürümleri ve malzemeleri uygulamadan silinsin mi? (Müşteri klasörüne kaydedilmiş PDF/AI dosyaları silinmez.)")) return;
    await api("isler/" + id, { method: "DELETE" });
    location.hash = "#/";
  });
  if (!sessiz) surumYukle();
  if (BEKLEYEN && BEKLEYEN.id === id) { const b = BEKLEYEN; BEKLEYEN = null; dosyalariIseEkle(id, !!i.bicak, b.dosyalar); }
}

function bilgilerHTML(i) {
  const s = (ad, v, ek = "") => `<input type="text" data-alan="${ad}" value="${esc(v)}" ${ek}>`;
  return `<div class="kart"><h3>Bilgiler</h3>
    <label class="alan">Müşteri ${s("musteri", i.musteri, 'list="musteriDL2"')}</label><datalist id="musteriDL2"></datalist>
    <label class="alan">Ürün adı ${s("urun", i.urun)}</label>
    <div class="iki"><label class="alan">Bıçak kodu ${s("bicak_kodu", i.bicak_kodu)}</label><label class="alan">Kutu ölçüsü ${s("ebat", i.ebat, 'placeholder="ör. 115×75×110 mm"')}</label></div>
    <div class="iki"><label class="alan">Baskı<div class="bolumlu" data-ad="baski_turu"><button data-v="ofset" class="${i.baski_turu === "ofset" ? "secili" : ""}">Ofset</button><button data-v="flekso" class="${i.baski_turu === "flekso" ? "secili" : ""}">Flekso</button></div></label>
    <label class="alan">Bölge<div class="bolumlu" data-ad="bolge"><button data-v="Yurtiçi" class="${i.bolge === "Yurtiçi" ? "secili" : ""}">Yurtiçi</button><button data-v="Yurtdışı" class="${i.bolge === "Yurtdışı" ? "secili" : ""}">Yurtdışı</button></div></label></div>
    <div class="iki"><label class="alan">${i.baski_turu === "flekso" ? "Renk sayısı" : "Renk sayısı (isteğe bağlı)"}<input type="number" min="1" max="8" data-alan="renk_sayisi" value="${i.renk_sayisi ?? ""}"></label>
    <label class="alan">Renk notu ${s("renk_notu", i.renk_notu, 'placeholder="ör. Pantone 287 C + Siyah"')}</label></div>
    ${i.baski_turu === "flekso"
      ? `<div class="iki"><label class="alan">Dalga cinsi ${dalgaSec(i.ondule, FLEKSO_DALGA)}</label>
    <label class="alan">Levha kalitesi ${s("levha_kalitesi", i.levha_kalitesi, 'placeholder="ör. 5 Kat Kraft"')}</label></div>`
      : `<div class="iki"><label class="alan">Karton ${s("malzeme", i.malzeme, 'placeholder="ör. Krome 350 g"')}</label>
    <label class="alan">Karton ebadı ${s("karton_ebadi", i.karton_ebadi, 'placeholder="ör. 70x100"')}</label></div>
    ${i.sivama ? `<div class="iki"><label class="alan">Ondüle dalga cinsi ${dalgaSec(i.ondule, OFSET_DALGA)}</label>
    <label class="alan">Ondüle kalitesi ${s("ondule_kalite", i.ondule_kalite, 'placeholder="ör. Kraft 140/110/140"')}</label></div>` : ""}`}
    <div class="iki"><label class="alan">Adet ${s("adet", i.adet, 'placeholder="ör. 2000 Tabaka"')}</label>
    <label class="alan">Birleştirme ${s("birlestirme", i.birlestirme, 'list="birlestirmeDL" placeholder="ör. Yan Yapıştırma"')}</label></div>
    <label class="alan">Barkod <span class="maliyet">(EAN-13 · kolide 14 hane ITF-14 · Claude yerini ayırır, sistem çizer)</span>${s("barkod", i.barkod, 'inputmode="numeric" placeholder="ör. 8690504000013"')}<span class="maliyet" id="barkodDurum">${barkodDurum(i.barkod)}</span></label>
    <datalist id="birlestirmeDL">${["Yan Yapıştırma", "Dip Kilitli", "4 Nokta Yapıştırma", "6 Nokta Yapıştırma", "Yapıştırmasız"].map((x) => `<option value="${x}">`).join("")}</datalist>
    ${i.baski_turu === "flekso" ? "" : `<div class="iki"><label class="alan">Makas payı (elle, mm) <input type="number" step="0.5" min="0" data-alan="makas_elle" data-ondalik="1" value="${i.makas_elle ?? ""}" placeholder="otomatik"></label>
    <div class="alan makas-bilgi" id="makasBilgi">${makasHTML(i.makas)}</div></div>`}
    <label class="alan">Kaplama / ek işlem<div class="cipler" id="kaplama">${KAPLAMALAR.map((k) => `<button type="button" class="cip ${(i.laminasyon || "").split(",").map(trk).includes(trk(k)) ? "secili" : ""}">${k}</button>`).join("")}</div></label>
    <label class="alan">Sıvama <span class="maliyet">(taşma ${i.baski_turu === "flekso" ? "10" : i.sivama ? "7" : "5"} mm${i.baski_turu === "flekso" ? "" : " · sıvamalıda ondüle kartonun altında sorulur"})</span><div class="bolumlu" data-ad="sivama"><button data-v="0" class="${i.sivama ? "" : "secili"}">Yok</button><button data-v="1" class="${i.sivama ? "secili" : ""}">Sıvamalı</button></div></label>
    <label class="alan">İş<div class="bolumlu" data-ad="kapsam"><button data-v="yerlesim" class="${i.kapsam === "yerlesim" ? "secili" : ""}">Yalnız yerleşim</button><button data-v="tasarim" class="${i.kapsam === "tasarim" ? "secili" : ""}">Tam tasarım</button><button data-v="hazir" class="${i.kapsam === "hazir" ? "secili" : ""}">Hazır tasarım</button></div></label>
    <label class="alan">Genel açıklama (Claude her tasarımda okur)<textarea data-alan="aciklama" rows="4" placeholder="Müşteri ne istiyor? Hangi panelde ne olmalı? Renk, üslup, dil…">${esc(i.aciklama)}</textarea></label>
  </div>`;
}

function barkodDurum(v) {
  const n = String(v || "").replace(/[\s.-]/g, "");
  if (!n) return "";
  if (!/^\d+$/.test(n)) return "⚠ Yalnız rakam olmalı";
  const m = n.length === 12 ? "0" + n : n;
  if (![8, 13, 14].includes(m.length)) return `⚠ ${n.length} hane; EAN-13 (13), EAN-8 (8), UPC-A (12) ya da ITF-14 (14) olmalı`;
  let t = 0;
  [...m.slice(0, -1)].reverse().forEach((c, i) => (t += Number(c) * (i % 2 === 0 ? 3 : 1)));
  const k = (10 - (t % 10)) % 10;
  if (String(k) !== m.slice(-1)) return `⚠ Kontrol rakamı ${k} olmalı (son hane ${m.slice(-1)})`;
  return "✓ " + ({ 8: "EAN-8", 13: "EAN-13", 14: "ITF-14" })[m.length];
}

const OFSET_DALGA = ["E", "B", "E+B"];
const FLEKSO_DALGA = ["E", "B", "C", "E+B", "B+C"];
function dalgaSec(v, liste) {
  const ek = v && !liste.includes(v) ? [v] : [];   // eskiden yazılmış, listede olmayan değer kaybolmasın
  return `<select data-alan="ondule"><option value="">Seçin</option>${[...liste, ...ek].map((d) =>
    `<option value="${esc(d)}" ${d === v ? "selected" : ""}>${esc(d)}${liste.includes(d) ? " Dalga" : " (listede yok)"}</option>`).join("")}</select>`;
}

function makasHTML(m) {
  if (!m) return `<span class="maliyet">Makas payı: bıçak izi eklenince hesaplanır.</span>`;
  const renk = m.durum === "tamam" ? "" : ' style="color:var(--kirmizi,#c0392b)"';
  return `<span${renk}>${m.durum === "tamam" ? "✓ " : "⚠ "}${esc(m.mesaj)}</span>`;
}

function bilgilerBagla(i) {
  musteriListesi().then((m) => { const dl = $("#musteriDL2"); if (dl) dl.innerHTML = [...m["Yurtiçi"], ...m["Yurtdışı"]].map((x) => `<option value="${esc(x)}">`).join(""); });
  let z;
  const kaydet = async (duzelt) => {
    const d = {};
    $$("[data-alan]").forEach((x) => (d[x.dataset.alan] = x.type === "number" ? (x.value ? (x.dataset.ondalik ? parseFloat(x.value) : parseInt(x.value)) : null) : x.value));
    const r = await jpost("isler/" + i.id, d, "PUT");
    if ($("#makasBilgi")) $("#makasBilgi").innerHTML = makasHTML(r.makas);
    Object.assign(D.is.is, d, r.degerler || {});
    // yazım standardı: alandan çıkınca her kelimenin ilk harfi büyük
    if (duzelt && r.degerler) $$("[data-alan]").forEach((x) => { if (x.dataset.alan in r.degerler && x !== document.activeElement) x.value = r.degerler[x.dataset.alan]; });
  };
  $$("[data-alan]").forEach((el) => {
    if (el.dataset.alan === "barkod") el.addEventListener("input", () => { $("#barkodDurum").textContent = barkodDurum(el.value); });
    el.addEventListener("input", () => { clearTimeout(z); z = setTimeout(() => kaydet(false), 500); });
    el.addEventListener("change", () => { clearTimeout(z); kaydet(true); });
  });
  $$("#kaplama .cip").forEach((b) => b.addEventListener("click", async (e) => {
    e.preventDefault();
    b.classList.toggle("secili");
    const v = $$("#kaplama .cip.secili").map((x) => x.textContent).join(", ");
    await jpost("isler/" + i.id, { laminasyon: v }, "PUT");
    D.is.is.laminasyon = v;
  }));
  bolumluBagla($(".is-sol .kart"), async (ad, v) => {
    const deger = ad === "sivama" ? parseInt(v) : v;
    await jpost("isler/" + i.id, { [ad]: deger }, "PUT");
    if (ad === "baski_turu" || ad === "sivama") isEkrani(i.id, ad === "baski_turu"); else D.is.is[ad] = v;
  });
}

function bicakHTML(i) {
  const b = i.bicak;
  if (!b) return `<div class="kart"><h3>Bıçak izi</h3><div class="birak" id="bicakBirak"><b>Bıçak izini bırakın</b><br>PDF, EPS, AI ya da SVG</div>
    <div class="dugmeler" style="margin-top:8px"><button class="dugme kucuk" id="kutuphane">BIÇAK İZLERİ klasöründen seç</button></div><div id="bicakIlerleme"></div></div>`;
  const rol = (g) => `<select data-anahtar="${esc(g.anahtar)}"><option value="kesim" ${g.rol === "kesim" ? "selected" : ""}>Kesim</option><option value="pilyaj" ${g.rol === "pilyaj" ? "selected" : ""}>Pilyaj</option><option value="yok" ${g.rol === "yok" ? "selected" : ""}>Yok say</option></select>`;
  return `<div class="kart"><h3>Bıçak izi <span class="sag maliyet">${b.genislik} × ${b.yukseklik} mm</span></h3>
    <img class="bicak-resim" src="/api/isler/${i.id}/bicak/svg?z=${b.zaman}" title="Kesim düz, pilyaj kesikli">
    <div class="ipucu">${esc(b.dosya_adi)}</div>
    <table class="roller">${b.gruplar.map((g) => `<tr><td><span class="renk-kare" style="background:${g.hex}"></span>${esc(g.anahtar.replace(/^spot:/, ""))}<div class="maliyet">${g.adet} çizgi${g.kesikli ? ", " + g.kesikli + " kesikli" : ""} · ${g.uzunluk_mm} mm</div></td><td style="text-align:right">${rol(g)}</td></tr>`).join("")}</table>
    <div class="dugmeler" style="margin-top:8px"><button class="dugme kucuk" id="bicakDegistir">Değiştir</button><button class="dugme kucuk" id="bicakOrijinal">Orijinali gör</button></div>
    <div id="bicakIlerleme"></div></div>`;
}

function bicakBagla(i) {
  const yukle = async (is) => {
    const yer = $("#bicakIlerleme");
    yer.innerHTML = `<div class="ilerleme"><div class="donen"></div><span>Yükleniyor…</span></div>`;
    try {
      const r = await is();
      await gorevBekle(r.gorev, (g) => { const s = $("#bicakIlerleme span"); if (s) s.textContent = g.mesaj; });
      bildir("Bıçak izi okundu");
      isEkrani(i.id);
    } catch (e) { yer.innerHTML = ""; bildir(e.message, true); }
  };
  const el = $("#bicakBirak");
  if (el) birakAlani(el, (f) => yukle(() => dosyaGonder(`isler/${i.id}/bicak`, f[0])), false, ".pdf,.eps,.ai,.svg");
  const kut = () => {
    const k = modal(`<h3>BIÇAK İZLERİ klasörü</h3><input type="search" id="kAra" placeholder="Kod ya da ürün adı (ör. WE-26 çay)" style="width:100%" autofocus><div class="kutuphane" id="kListe"></div>`);
    const ara = async () => {
      const l = await api("bicak-kutuphanesi?q=" + encodeURIComponent($("#kAra").value)).catch((e) => { bildir(e.message, true); return []; });
      $("#kListe").innerHTML = l.map((x, n) => `<div data-n="${n}">${esc(x.ad)}<small>${esc(x.klasor)}</small></div>`).join("") || `<div class="bos">Bulunamadı</div>`;
      $$("#kListe [data-n]").forEach((d) => d.addEventListener("click", () => { modalKapat(); yukle(() => jpost(`isler/${i.id}/bicak`, { yol: l[d.dataset.n].yol })); }));
    };
    let z; $("#kAra", k).addEventListener("input", () => { clearTimeout(z); z = setTimeout(ara, 250); });
    ara();
  };
  $("#kutuphane")?.addEventListener("click", kut);
  $("#bicakDegistir")?.addEventListener("click", () => {
    const k = modal(`<h3>Bıçak izini değiştir</h3><div class="birak" id="bicakBirak2"><b>Yeni bıçak izini bırakın</b></div><div class="modal-alt"><button class="dugme" id="kut2">Klasörden seç</button><button class="dugme" onclick="modalKapat()">Vazgeç</button></div>`);
    birakAlani($("#bicakBirak2", k), (f) => { modalKapat(); yukle(() => dosyaGonder(`isler/${i.id}/bicak`, f[0])); }, false);
    $("#kut2").addEventListener("click", kut);
  });
  $("#bicakOrijinal")?.addEventListener("click", () => modal(`<h3>Orijinal bıçak izi</h3><img class="buyuk-resim" src="/api/isler/${i.id}/bicak/orijinal">`, true));
  $$(".roller select").forEach((s) => s.addEventListener("change", async () => {
    try { await jpost(`isler/${i.id}/bicak/roller`, { [s.dataset.anahtar]: s.value }, "PUT"); isEkrani(i.id); }
    catch (e) { bildir(e.message, true); }
  }));
}

function varliklarHTML(v) {
  const kart = (x) => {
    const b = x.bilgi || {};
    let bilgi = "";
    if (x.tur === "metin") bilgi = esc((x.metin || "").slice(0, 90));
    else if (x.vektor) bilgi = x.kaynak === "vektorlestirildi" ? `Vektöre çevrildi (${b.vektor_bilgi?.yol_sayisi || "?"} parça)` : `Vektörel${b.mm ? " · " + b.mm[0] + "×" + b.mm[1] + " mm" : ""}${b.icinde_bitmap ? " · içinde bitmap var" : ""}`;
    else if (x.tur === "hazir") bilgi = `Hazır tasarım · ${HAZIR_MOD[b.hazir?.mod] || ""}`;
    else if (b.px) bilgi = `Bitmap ${b.px[0]}×${b.px[1]} px`;
    const kaynak = { pexels: " · Pexels", gemini: " · Gemini" }[x.kaynak] || "";
    const resim = x.tur === "metin" ? `<span class="metin-ikon">¶</span>` : `<img src="/api/varlik/${x.id}/onizleme?tur=png&z=${encodeURIComponent(x.vektor || "")}" loading="lazy">`;
    const vekt = x.tur !== "metin" && x.tur !== "hazir" && (!x.vektor || x.kaynak === "vektorlestirildi");
    return `<div class="varlik" data-id="${x.id}"><div class="resim">${resim}</div><div>
      <div class="ad">${esc(x.ad)}</div><div class="kucuk-bilgi">#${x.id} · ${bilgi}${kaynak}</div>
      <div class="satir">${x.tur === "hazir" ? `<span class="maliyet">Hazır tasarım</span>` : `<select data-v="tur">${Object.entries(VARLIK_TURLERI).map(([k, l]) => `<option value="${k}" ${x.tur === k ? "selected" : ""}>${l}</option>`).join("")}</select>`}
      ${vekt ? `<button class="dugme kucuk" data-islem="vektor">${x.kaynak === "vektorlestirildi" ? "Yeniden vektörle" : "Vektöre çevir"}</button>` : ""}
      ${x.kaynak === "vektorlestirildi" ? `<button class="dugme kucuk" data-islem="geri">Bitmap'e dön</button>` : ""}
      ${x.tur === "metin" ? `<button class="dugme kucuk" data-islem="metin">Düzenle</button>` : ""}
      <button class="dugme kucuk tehlike" data-islem="sil" title="Kaldır">✕</button></div>
      <input type="text" data-v="aciklama" value="${esc(x.aciklama)}" placeholder="Not: ör. ön yüze büyük, arka yüze küçük" style="width:100%;margin-top:4px"></div></div>`;
  };
  return `<div class="kart"><h3>Malzemeler <span class="sag maliyet">${v.length} adet</span></h3>
    <div class="birak" id="varlikBirak"><b>Logo, fotoğraf, örnek bırakın</b><br>Çoklu dosya · AI, EPS, PDF, SVG, PNG, JPG, TIF, PSD</div>
    <div class="dugmeler" style="margin:8px 0"><select id="yeniTur">${Object.entries(VARLIK_TURLERI).filter(([k]) => k !== "metin").map(([k, l]) => `<option value="${k}">${l} olarak ekle</option>`).join("")}</select>
      <button class="dugme kucuk" id="metinEkle">＋ Metin</button><button class="dugme kucuk" id="fotoBul">Fotoğraf bul</button><button class="dugme kucuk" id="fotoUret">Fotoğraf üret</button></div>
    <div id="varlikIlerleme"></div>
    <div class="varliklar">${v.map(kart).join("")}</div></div>`;
}

function varliklarBagla(i) {
  const ilerle = (m) => ($("#varlikIlerleme").innerHTML = m ? `<div class="ilerleme"><div class="donen"></div><span>${esc(m)}</span></div>` : "");
  birakAlani($("#varlikBirak"), async (dosyalar) => {
    const tur = $("#yeniTur").value;
    for (const f of dosyalar) {
      ilerle(`${f.name} ekleniyor…`);
      try {
        const r = await dosyaGonder(`isler/${i.id}/varlik?tur=${tur}`, f);
        if (r.gorev) await gorevBekle(r.gorev, (g) => ilerle(`${f.name}: ${g.mesaj}`));
      } catch (e) { bildir(`${f.name}: ${e.message}`, true); }
    }
    ilerle("");
    isEkrani(i.id, true);
  });
  $("#metinEkle").addEventListener("click", () => metinModal(i));
  $("#fotoBul").addEventListener("click", () => fotoBulModal(i));
  $("#fotoUret").addEventListener("click", () => fotoUretModal(i));
  $$(".varlik").forEach((k) => {
    const vid = k.dataset.id;
    $$("[data-v]", k).forEach((el) => el.addEventListener("change", () => jpost(`varlik/${vid}/guncelle`, { [el.dataset.v]: el.value }, "PUT").then(() => bildir("Kaydedildi"))));
    $$("[data-islem]", k).forEach((b) => b.addEventListener("click", async () => {
      const is = b.dataset.islem;
      if (is === "sil") { await jpost(`varlik/${vid}/sil`); isEkrani(i.id, true); }
      if (is === "geri") { await jpost(`varlik/${vid}/vektor-geri`); isEkrani(i.id, true); }
      if (is === "metin") metinModal(i, D.is.varliklar.find((x) => x.id == vid));
      if (is === "vektor") vektorModal(i, D.is.varliklar.find((x) => x.id == vid));
    }));
  });
}

function metinModal(i, v) {
  modal(`<h3>${v ? "Metni düzenle" : "Metin ekle"}</h3>
    <label class="alan">Başlık<input type="text" id="mAd" value="${esc(v?.ad || "")}" placeholder="ör. Arka yüz içerik bilgisi"></label>
    <label class="alan">Metin (olduğu gibi kullanılır)<textarea id="mMetin" rows="10">${esc(v?.metin || "")}</textarea></label>
    <div class="modal-alt"><button class="dugme" onclick="modalKapat()">Vazgeç</button><button class="dugme ana" id="mKaydet">Kaydet</button></div>`);
  $("#mKaydet").addEventListener("click", async () => {
    if (v) await jpost(`varlik/${v.id}/guncelle`, { ad: $("#mAd").value, metin: $("#mMetin").value }, "PUT");
    else await jpost(`isler/${i.id}/varlik?tur=metin`, { ad: $("#mAd").value || "Metin", metin: $("#mMetin").value });
    modalKapat(); isEkrani(i.id, true);
  });
}

function vektorModal(i, v) {
  const k = modal(`<h3>Logoyu vektöre çevir</h3>
    <p class="ipucu">Illustrator Image Trace ile çevrilir. Düz renkli logolarda birebire yakın çıkar; gradyanlı/çok detaylı logolarda sonucu mutlaka kontrol edin, gerekirse müşteriden vektörel aslını isteyin.</p>
    <div class="iki"><label class="alan">Tür<div class="bolumlu" data-ad="mod"><button data-v="renk" class="secili">Renkli</button><button data-v="siyah">Siyah-beyaz</button></div></label>
    <label class="alan">En fazla renk<input type="number" id="vRenk" min="2" max="30" value="${v.bilgi?.vektor_bilgi?.renk || 6}"></label></div>
    <div class="iki"><div><div class="ipucu">Asıl</div><img src="/api/varlik/${v.id}/onizleme?tur=png" style="width:100%;background:#fff;border:1px solid #e2eaf1;border-radius:6px" id="vAsil"></div>
    <div><div class="ipucu">Vektör</div><div id="vSonuc" style="min-height:80px;border:1px solid #e2eaf1;border-radius:6px;display:flex;align-items:center;justify-content:center;color:#6b8095">—</div></div></div>
    <div class="modal-alt"><button class="dugme" onclick="modalKapat()">Kapat</button><button class="dugme ana" id="vBasla">Çevir</button></div>`);
  if (v.kaynak === "vektorlestirildi") $("#vAsil").src = `/api/varlik/${v.id}/onizleme?tur=svg`;
  bolumluBagla(k);
  $("#vBasla").addEventListener("click", async () => {
    $("#vBasla").disabled = true;
    $("#vSonuc").innerHTML = `<div class="donen"></div>`;
    try {
      const r = await jpost(`varlik/${v.id}/vektor`, { renk: parseInt($("#vRenk").value), mod: bolumluDeger(k, "mod") });
      const s = await gorevBekle(r.gorev);
      $("#vSonuc").innerHTML = `<img src="/api/varlik/${v.id}/onizleme?tur=svg&z=${Date.now()}" style="width:100%">`;
      bildir(`Vektöre çevrildi: ${s.yol_sayisi} parça, ${s.renkler.length} renk`);
      isEkrani(i.id, true);
    } catch (e) { $("#vSonuc").textContent = e.message; }
    $("#vBasla").disabled = false;
  });
}

function fotoBulModal(i) {
  const k = modal(`<h3>Fotoğraf bul (Pexels — ticari kullanım serbest)</h3>
    <div class="dugmeler"><input type="search" id="pAra" placeholder="İngilizce arama daha iyi sonuç verir: ör. black tea cup" style="flex:1"><button class="dugme ana" id="pBtn">Ara</button></div>
    <div class="foto-izgara" id="pSonuc"></div>`, true);
  const ara = async () => {
    $("#pSonuc").innerHTML = `<div class="donen"></div>`;
    try {
      const l = await api(`isler/${i.id}/foto-ara?q=${encodeURIComponent($("#pAra").value)}`);
      $("#pSonuc").innerHTML = l.map((f, n) => `<figure data-n="${n}"><img src="${esc(f.kucuk)}"><figcaption>${f.en}×${f.boy} · ${esc(f.fotografci)}</figcaption></figure>`).join("") || "Sonuç yok";
      $$("#pSonuc figure").forEach((fg) => fg.addEventListener("click", async () => {
        const f = l[fg.dataset.n];
        fg.style.opacity = .4;
        try {
          await jpost(`isler/${i.id}/foto-ekle`, { url: f.buyuk, ad: ($("#pAra").value || "foto") + " " + f.id, aciklama: f.aciklama + " (Pexels, " + f.fotografci + ")" });
          bildir("Fotoğraf eklendi");
          isEkrani(i.id, true);
        } catch (e) { bildir(e.message, true); }
        fg.style.opacity = 1;
      }));
    } catch (e) { $("#pSonuc").textContent = e.message; }
  };
  $("#pBtn").addEventListener("click", ara);
  $("#pAra").addEventListener("keydown", (e) => e.key === "Enter" && ara());
}

function fotoUretModal(i) {
  modal(`<h3>Fotoğraf üret (Gemini)</h3>
    <label class="alan">Ne görünsün?<textarea id="gIstem" rows="5" placeholder="ör. Beyaz zemin üzerinde ince belli cam çay bardağında demli Rize çayı, yanında taze çay yaprakları, stüdyo ışığı, ürün fotoğrafı"></textarea></label>
    <label class="alan">Oran<select id="gOran"><option>1:1</option><option>4:3</option><option>3:4</option><option>16:9</option><option>9:16</option><option>3:2</option><option>2:3</option></select></label>
    <p class="ipucu">Üretilen görselde marka, logo ya da yazı istemeyin; onları tasarımda vektörel ekleriz.</p>
    <div id="gIlerleme"></div>
    <div class="modal-alt"><button class="dugme" onclick="modalKapat()">Kapat</button><button class="dugme ana" id="gBasla">Üret</button></div>`);
  $("#gBasla").addEventListener("click", async () => {
    $("#gBasla").disabled = true;
    $("#gIlerleme").innerHTML = `<div class="ilerleme"><div class="donen"></div><span>Gönderiliyor…</span></div>`;
    try {
      const r = await jpost(`isler/${i.id}/foto-uret`, { istem: $("#gIstem").value, oran: $("#gOran").value });
      await gorevBekle(r.gorev, (g) => { const s = $("#gIlerleme span"); if (s) s.textContent = g.mesaj; });
      modalKapat(); bildir("Fotoğraf üretildi ve malzemelere eklendi"); isEkrani(i.id, true);
    } catch (e) { $("#gIlerleme").innerHTML = `<ul class="uyarilar"><li>${esc(e.message)}</li></ul>`; $("#gBasla").disabled = false; }
  });
}

// ---- tuval
function tuvalHTML() {
  const s = D.is.surumler;
  return `<div class="kart tuval-kart"><div class="tuval-ust">
    ${s.map((x) => `<button class="surum-sekme ${x.no === D.secili ? "secili" : ""}" data-no="${x.no}" title="${esc(x.istek)}">v${x.no}</button>`).join("") || `<span class="maliyet">Henüz tasarım yok</span>`}
    <span style="flex:1"></span>
    <label class="ac-kapa"><input type="checkbox" id="bicakGoster" ${D.bicakGoster ? "checked" : ""}> Bıçak</label>
    <label class="ac-kapa" title="Fontlar ve renkler Illustrator'da nasıl görünüyor"><input type="checkbox" id="illGoster" ${D.ill ? "checked" : ""}> Illustrator görünümü</label>
    <button class="dugme kucuk" id="zEksi" title="Uzaklaştır">－</button><span class="maliyet" id="zYuzde" style="min-width:64px;text-align:center">Sığdırıldı</span><button class="dugme kucuk" id="zArti" title="Yakınlaştır">＋</button><button class="dugme kucuk" id="zSigdir" title="Tasarımı ekrana sığdır">Sığdır</button>
  </div><div class="tuval ${D.bicakGoster ? "" : "bicaksiz"}" id="tuval"><div class="icerik" id="tuvalIcerik"></div>
    ${s.length ? "" : `<div class="bos"><b>Tasarım burada görünecek</b><span>${D.is.is.kapsam === "hazir" ? "Müşterinin hazır tasarımını (PDF/AI/EPS) bırakın ya da aşağıdan “Hazır tasarım yükle”ye basın. İçinde bıçak varsa oradan alınır." : "Bıçak izini ve malzemeleri ekleyin, aşağıya ne istediğinizi yazıp “Tasarla”ya basın."}</span></div>`}</div></div>`;
}

function tuvalBagla() {
  $$(".surum-sekme").forEach((b) => b.addEventListener("click", () => { D.secili = parseInt(b.dataset.no); $$(".surum-sekme").forEach((x) => x.classList.toggle("secili", x === b)); surumYukle(); claudeYenile(); }));
  $("#bicakGoster").addEventListener("change", (e) => { D.bicakGoster = e.target.checked; $("#tuval").classList.toggle("bicaksiz", !D.bicakGoster); });
  $("#illGoster").addEventListener("change", (e) => { D.ill = e.target.checked; surumYukle(); });
  const t = $("#tuval");
  // Tasarım yalnız görüntülenir: sürükleme yok, fare tekerleği sayfayı/tuvali kaydırır.
  // Yakınlaştırma: ＋ / － düğmeleri ya da trackpad'de iki parmakla kıstırma (ctrl+tekerlek).
  t.addEventListener("wheel", (e) => {
    if (!e.ctrlKey || !D.zoom) return;
    e.preventDefault();
    olcekle(Math.exp(-e.deltaY * 0.01));
  }, { passive: false });
  // pencere ya da tuval boyutu değişince, kullanıcı yakınlaştırmadıysa yeniden sığdır
  if (D.tuvalGozcu) D.tuvalGozcu.disconnect();
  D.tuvalGozcu = new ResizeObserver(() => { if (!D.zoom || D.zoom.sigdi) sigdir(); });
  D.tuvalGozcu.observe(t);
  $("#zSigdir").addEventListener("click", sigdir);
  $("#zArti").addEventListener("click", () => olcekle(1.25));
  $("#zEksi").addEventListener("click", () => olcekle(0.8));
}

function olcekle(f) {
  const t = $("#tuval"); if (!t || !D.zoom) return;
  const s = Math.min(8, Math.max(D.zoom.min / 4, D.zoom.s * f));
  // görünen alanın ortası yerinde kalsın
  const ox = (t.scrollLeft + t.clientWidth / 2) / Math.max(1, t.scrollWidth), oy = (t.scrollTop + t.clientHeight / 2) / Math.max(1, t.scrollHeight);
  D.zoom.s = s; D.zoom.sigdi = false; zoomUygula();
  t.scrollLeft = ox * t.scrollWidth - t.clientWidth / 2; t.scrollTop = oy * t.scrollHeight - t.clientHeight / 2;
}
function zoomUygula() {
  const c = $("#tuvalIcerik"), el = c && c.firstElementChild; if (!el || !D.zoom) return;
  el.style.width = Math.round(D.zoom.w * D.zoom.s) + "px"; el.style.height = Math.round(D.zoom.h * D.zoom.s) + "px";
  const y = $("#zYuzde"); if (y) y.textContent = D.zoom.sigdi ? "Sığdırıldı" : "%" + Math.round(D.zoom.s / D.zoom.min * 100);
}
function sigdir() {
  const t = $("#tuval"), c = $("#tuvalIcerik"); if (!t || !c || !c.firstElementChild) return;
  const el = c.firstElementChild;
  if (el.tagName === "DIV") return;   // hata kutusu
  const w = parseFloat(el.getAttribute("width")) || el.naturalWidth || 1000;
  const h = parseFloat(el.getAttribute("height")) || el.naturalHeight || 700;
  if (t.clientWidth < 80 || t.clientHeight < 80) return;   // tuval henüz görünmüyor; ResizeObserver tekrar çağırır
  const s = Math.min((t.clientWidth - 40) / w, (t.clientHeight - 40) / h);
  D.zoom = { s, min: s, w, h, sigdi: true };
  zoomUygula();
  t.scrollLeft = 0; t.scrollTop = 0;
}

async function surumYukle() {
  const c = $("#tuvalIcerik");
  if (!c || !D.secili) return;
  const id = D.is.is.id;
  try {
    if (D.ill) {
      c.innerHTML = `<img src="/api/isler/${id}/surum/${D.secili}/png?z=${Date.now()}">`;
      await new Promise((r) => { const im = $("img", c); im.onload = im.onerror = r; });
      const im = $("img", c); im.setAttribute("width", im.naturalWidth); im.setAttribute("height", im.naturalHeight);
    } else {
      const svg = await api(`isler/${id}/surum/${D.secili}/svg`);
      c.innerHTML = svg;
      const el = $("svg", c);
      const vb = el.viewBox.baseVal;
      el.setAttribute("width", Math.round(vb.width * 4)); el.setAttribute("height", Math.round(vb.height * 4));
    }
    sigdir();
  } catch (e) { c.innerHTML = `<div class="kart" style="margin:20px">${esc(e.message)}</div>`; }
}

// ---- Claude paneli
function claudeHTML() {
  return `<div class="kart claude" id="claude">${claudeIc()}</div>`;
}
function claudeIc() {
  const s = D.is.surumler.find((x) => x.no === D.secili);
  const ilk = !D.is.surumler.length;
  return `${s ? `<div class="aciklama"><b>v${s.no}</b>${s.temel_no ? ` (v${s.temel_no} üzerinden)` : ""}${s.istek ? ` — <i>${esc(s.istek)}</i>` : ""}<br>${esc(s.aciklama)}
      <div class="maliyet">${esc(s.olusturma)}${s.maliyet ? ` · yaklaşık $${s.maliyet}` : ""}</div></div>
      ${s.uyarilar.length ? `<ul class="uyarilar">${s.uyarilar.map((u) => `<li>${esc(u)}</li>`).join("")}</ul>` : ""}
      <div class="dugmeler" style="margin-bottom:8px">${s.tasma_haritasi ? `<button class="dugme kucuk" id="tasmaHarita">Taşma haritası</button>` : ""}<button class="dugme kucuk" id="kontrolEt" title="Illustrator'da yeniden çizip taşma ve görünümü denetler">Taşmayı yeniden kontrol et</button></div>` : ""}
    <div class="istek-satir"><textarea id="istek" placeholder="${ilk ? "Ne yapayım? ör. Ön yüze büyük logo ve ürün adı, arka yüze içerik metni, kapakta logo. Zemin lacivert, yazılar beyaz." : "Ne değişsin? ör. Ön yüzdeki logoyu %20 büyüt, ürün adını altın sarısı yap, yan panele 'Made in Türkiye' ekle."}"></textarea>
    <div style="display:flex;flex-direction:column;gap:6px">
      <button class="dugme kucuk" id="atas" title="Bıçak izi, logo, fotoğraf ekle (sürükleyip bırakabilir ya da yapıştırabilirsiniz)">📎 Dosya ekle</button>
      <button class="dugme ${D.is.is.kapsam === "hazir" ? "ana" : "kucuk"}" id="hazirYukle" title="Müşterinin baskıya hazır dosyası (PDF/AI/EPS): Claude'suz yeni sürüm olur, We Pack formatına getirilir">Hazır tasarım yükle</button>
      ${ilk ? `<button class="dugme ana" id="tasarla">Tasarla</button>` : `<button class="dugme ana" id="revize">Revize et (v${D.secili})</button><button class="dugme kucuk" id="sifirdan">Sıfırdan yeni</button>`}
    </div></div>
    ${s && s.eski_bicak ? `<p class="ipucu" style="margin-top:10px"><span class="etiket revize">Eski bıçak</span> v${s.no} işin önceki bıçak izine göre hazırlandı; bıçak sonradan değişti. Bu sürümden çıktı alınmaz: Claude'dan yeni bıçağa uyarlamasını isteyin.</p>`
      : s ? `<div class="dugmeler" style="margin-top:10px">${s.bicaksiz ? "" : `<button class="dugme marka-d" id="ciktiAl">Baskı dosyası + Onay PDF'i oluştur (v${s.no})</button>`}<button class="dugme ${s.bicaksiz ? "marka-d" : ""}" id="yalnizOnay" title="Grafik başka yerde hazır: yalnız We Pack onay formu çıkar; baskı dosyası, künye ve makas eklenmez">Yalnız onay PDF'i (v${s.no})</button><span class="maliyet">Illustrator'da hazırlanır, müşteri klasörüne kaydedilir.</span></div>` : ""}
    <div id="claudeIlerleme"></div>`;
}
function claudeYenile() { $("#claude").innerHTML = claudeIc(); claudeBagla(D.is.is); }

function claudeBagla(i) {
  $("#atas")?.addEventListener("click", () => dosyaSec((f) => dosyalariIseEkle(i.id, !!D.is.is.bicak, f)));
  $("#hazirYukle")?.addEventListener("click", () => dosyaSec(async (fl) => {
    const f = fl[0];
    if (![".pdf", ".ai", ".eps", ".svg"].includes(uzanti(f.name))) return bildir("Hazır tasarım PDF, AI, EPS ya da SVG olmalı.", true);
    $$("#claude button").forEach((b) => (b.disabled = true));
    const yer = $("#claudeIlerleme");
    yer.innerHTML = `<div class="ilerleme"><div class="donen"></div><span>${esc(f.name)} gönderiliyor…</span><span class="maliyet" id="sure"></span></div>`;
    try {
      const r = await dosyaGonder(`isler/${i.id}/hazir`, f);
      const s = await gorevBekle(r.gorev, (g) => { const sp = $("#claudeIlerleme span"); if (sp) sp.textContent = g.mesaj; const su = $("#sure"); if (su) su.textContent = g.sure + " sn"; });
      D.secili = s.no;
      bildir(`v${s.no} hazır (hazır tasarım)`);
      isEkrani(i.id);
    } catch (e) {
      yer.innerHTML = `<ul class="uyarilar"><li>${esc(e.message)}</li></ul>`;
      $$("#claude button").forEach((b) => (b.disabled = false));
    }
  }));
  const calis = async (temel) => {
    const istek = $("#istek").value.trim();
    if (temel && !istek) return bildir("Ne değişeceğini yazın.", true);
    if (!D.is.is.bicak) return bildir("Önce bıçak izini ekleyin.", true);
    $$("#claude button").forEach((b) => (b.disabled = true));
    const yer = $("#claudeIlerleme");
    yer.innerHTML = `<div class="ilerleme"><div class="donen"></div><span>Gönderiliyor…</span><span class="maliyet" id="sure"></span></div>`;
    try {
      const r = await jpost(`isler/${i.id}/tasarla`, { istek, temel_no: temel });
      const s = await gorevBekle(r.gorev, (g) => { const sp = $("#claudeIlerleme span"); if (sp) sp.textContent = g.mesaj; const su = $("#sure"); if (su) su.textContent = g.sure + " sn"; });
      D.secili = s.no;
      bildir(`v${s.no} hazır` + (s.maliyet ? ` (yaklaşık $${s.maliyet})` : ""));
      isEkrani(i.id);
    } catch (e) {
      yer.innerHTML = `<ul class="uyarilar"><li>${esc(e.message)}</li></ul>`;
      $$("#claude button").forEach((b) => (b.disabled = false));
    }
  };
  $("#tasmaHarita")?.addEventListener("click", () => modal(`<h3>Taşma haritası (v${D.secili})</h3><p class="ipucu">Kırmızı halkalar: içi boyalı ama zemini kesimden 3 mm dışarı taşmayan yerler.</p><img class="buyuk-resim" src="/api/isler/${i.id}/surum/${D.secili}/tasma?z=${Date.now()}">`, true));
  $("#kontrolEt")?.addEventListener("click", async () => {
    const b = $("#kontrolEt"); b.disabled = true; b.textContent = "Kontrol ediliyor…";
    try { const r = await jpost(`isler/${i.id}/surum/${D.secili}/kontrol`); const s = await gorevBekle(r.gorev); bildir(s.uyarilar.length ? `Kontrol: ${s.uyarilar.length} uyarı` : "Kontroller tamam"); isEkrani(i.id); }
    catch (e) { bildir(e.message, true); b.disabled = false; }
  });
  $("#tasarla")?.addEventListener("click", () => calis(null));
  $("#sifirdan")?.addEventListener("click", () => calis(null));
  $("#revize")?.addEventListener("click", () => calis(D.secili));
  $("#istek")?.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) ($("#revize") || $("#tasarla")).click(); });
  const ciktiSor = (yalnizOnay) => {
    const onceki = D.is.ciktilar.length;
    const sr = D.is.surumler.find((x) => x.no === D.secili);
    modal(`<h3>ONAY ${String(onceki + 1).padStart(3, "0")} hazırlanacak (v${D.secili})${yalnizOnay ? " · yalnız onay PDF'i" : ""}</h3>
      <label class="alan">${onceki ? "Bu onayda değişenler (müşteri onay formunda görür)" : "Müşteriye not (isteğe bağlı, onay formunda görünür)"}
      <textarea id="mNot" rows="4" placeholder="ör. Ön yüzdeki logo büyütüldü, gramaj 200 g olarak düzeltildi.">${onceki && sr && sr.istek ? esc(sr.istek) : ""}</textarea></label>
      <p class="ipucu">Müşteri adı, kutu ölçüsü, malzeme ve kaplama soldaki Bilgiler bölümünden forma yazılır; renk plakaları tasarımdan otomatik bulunur.</p>
      <div class="modal-alt"><button class="dugme" onclick="modalKapat()">Vazgeç</button><button class="dugme ana" id="mHazirla">Hazırla</button></div>`);
    $("#mHazirla").addEventListener("click", () => { const n = $("#mNot").value; modalKapat(); ciktiHazirla(n, yalnizOnay); });
  };
  $("#ciktiAl")?.addEventListener("click", () => ciktiSor(false));
  $("#yalnizOnay")?.addEventListener("click", () => ciktiSor(true));
  const ciktiHazirla = async (not, yalnizOnay) => {
    ["#ciktiAl", "#yalnizOnay"].forEach((k) => { const b = $(k); if (b) b.disabled = true; });
    const yer = $("#claudeIlerleme");
    yer.innerHTML = `<div class="ilerleme"><div class="donen"></div><span>Illustrator hazırlanıyor…</span></div>`;
    try {
      const r = await jpost(`isler/${i.id}/surum/${D.secili}/cikti`, { not, yalniz_onay: !!yalnizOnay });
      const s = await gorevBekle(r.gorev, (g) => { const sp = $("#claudeIlerleme span"); if (sp) sp.textContent = g.mesaj; });
      bildir(`ONAY ${String(s.onay_no).padStart(3, "0")} hazır`);
      isEkrani(i.id, true);
    } catch (e) { yer.innerHTML = `<ul class="uyarilar"><li>${esc(e.message)}</li></ul>`; ["#ciktiAl", "#yalnizOnay"].forEach((k) => { const b = $(k); if (b) b.disabled = false; }); }
  };
}

// ---- çıktılar
function ciktilarHTML(c, i) {
  return `<div class="kart"><h3>Onay ve baskı dosyaları</h3>
    ${c.length ? c.slice().reverse().map((x) => `<div class="cikti" data-id="${x.id}">
      <div class="baslik"><span>ONAY ${String(x.onay_no).padStart(3, "0")}${x.baski_pdf ? "" : ` <span class="maliyet">· yalnız onay</span>`}</span><span class="maliyet">v${x.surum_no} · ${esc(x.olusturma.slice(0, 16))}</span></div>
      ${i.durum === "onaylandi" && (i.onaylanan_onay != null ? i.onaylanan_onay === x.onay_no : i.onaylanan_surum === x.surum_no) ? `<span class="etiket onaylandi">Onaylanan</span>` : ""}
      <img src="/api/isler/${i.id}/cikti/${x.id}/onay" data-buyut="1" loading="lazy">
      ${x.uyarilar.length ? `<ul class="uyarilar">${x.uyarilar.map((u) => `<li>${esc(u)}</li>`).join("")}</ul>` : ""}
      <div class="dugmeler"><button class="dugme kucuk" data-ac="${esc(x.onay_pdf)}">Onay PDF</button>${x.baski_pdf ? `<button class="dugme kucuk" data-ac="${esc(x.baski_pdf)}">Baskı PDF</button>` : ""}
      ${x.ai ? `<button class="dugme kucuk" data-ill="${esc(x.ai)}">Illustrator'da aç</button>` : ""}<button class="dugme kucuk" data-finder="${esc(x.onay_pdf)}">Finder</button>${i.durum === "onaylandi" && i.onaylanan_onay === x.onay_no ? "" : `<button class="dugme kucuk" data-onayla="${x.onay_no}" title="Müşteri bu PDF'i onayladı">✓ Bu onaylandı</button>`}</div></div>`).join("")
      : `<p class="ipucu">Tasarım beğenilince “Baskı dosyası + Onay PDF'i oluştur”a basın. Onay PDF'ini WhatsApp ya da e-postayla gönderin; müşteri onaylayınca üstteki “Onaylandı”ya basın.</p>`}
  </div>`;
}
function ciktilarBagla() {
  $$("[data-ac]").forEach((b) => b.addEventListener("click", () => jpost("ac", { yol: b.dataset.ac }).catch((e) => bildir(e.message, true))));
  $$("[data-ill]").forEach((b) => b.addEventListener("click", () => jpost("ac", { yol: b.dataset.ill, illustrator: true }).catch((e) => bildir(e.message, true))));
  $$("[data-finder]").forEach((b) => b.addEventListener("click", () => jpost("ac", { yol: b.dataset.finder, finder: true }).catch((e) => bildir(e.message, true))));
  $$("[data-buyut]").forEach((im) => im.addEventListener("click", () => modal(`<img class="buyuk-resim" src="${im.src}">`, true)));
}

// ------------------------------------------------------------------ ayarlar
async function ayarlarEkrani() {
  const a = await api("ayarlar");
  const ab = a.abonelik || {};
  const abDurum = !ab.kurulu ? `<span class="etiket revize">Claude Code kurulu değil</span>`
    : ab.giris ? `<span class="etiket onaylandi">Giriş yapıldı${ab.abonelik ? " · " + esc(ab.abonelik) : ""}</span>`
    : `<span class="etiket revize">Giriş yapılmadı</span>`;
  $("#ana").innerHTML = `<div class="kart ayar-kart"><h3>Bağlantılar</h3>
    <label class="alan">Claude bağlantısı<div class="bolumlu" id="aBaglanti"><button data-v="abonelik" class="${a.baglanti !== "api" ? "secili" : ""}">Claude aboneliği (ek ücret yok)</button><button data-v="api" class="${a.baglanti === "api" ? "secili" : ""}">API anahtarı</button></div></label>
    <div id="aAbonelik" ${a.baglanti === "api" ? 'style="display:none"' : ""}>
      <p class="ipucu">Durum: ${abDurum}</p>
      <p class="ipucu">Tasarımlar Claude aboneliğinin kullanım hakkından düşer; ayrı ücret yoktur. Giriş için bir kez: Terminal'i açın, <b>~/.local/bin/claude</b> yazıp Enter'a basın, tarayıcıda Claude hesabınızla giriş yapın, sonra Terminal'i kapatın.</p>
    </div>
    <div id="aApi" ${a.baglanti === "api" ? "" : 'style="display:none"'}>
    <label class="alan">Claude API anahtarı<input type="password" id="aClaude" value="${esc(a.claude_anahtar)}" placeholder="sk-ant-…"></label>
    <p class="ipucu">platform.claude.com › API Keys. Claude aboneliğinden ayrıdır, kullandıkça ücretlenir (bir tasarım turu genelde 0,3–1 $).</p>
    </div>
    <div class="iki"><label class="alan">Model<input type="text" id="aModel" value="${esc(a.model)}"></label>
    <label class="alan">Özen düzeyi<select id="aEfor">${["medium", "high", "xhigh", "max"].map((e) => `<option value="${e}" ${a.efor === e ? "selected" : ""}>${{ medium: "Orta (hızlı)", high: "Yüksek (önerilen)", xhigh: "Çok yüksek", max: "En yüksek (yavaş)" }[e]}</option>`).join("")}</select></label></div>
    <label class="alan">Gemini API anahtarı (fotoğraf üretimi)<input type="password" id="aGemini" value="${esc(a.gemini_anahtar)}" placeholder="aistudio.google.com › Get API key"></label>
    <label class="alan">Gemini görsel modeli<input type="text" id="aGModel" value="${esc(a.gemini_model)}"></label>
    <label class="alan">Pexels API anahtarı (hazır fotoğraf, ücretsiz)<input type="password" id="aPexels" value="${esc(a.pexels_anahtar)}" placeholder="pexels.com/api"></label>
    <div class="dugmeler"><button class="dugme ana" id="aKaydet">Kaydet</button><button class="dugme" id="aDene">Bağlantıyı dene</button><button class="dugme" id="aFont">Fontları Illustrator'dan yeniden oku</button></div>
    <p class="ipucu">Anahtarlar yalnız bu Mac'te, uygulamanın veritabanında durur.</p></div>
    <div class="kart ayar-kart"><h3>E-posta (Gelen Kutusu)</h3>
    <p class="ipucu">Uygulama bu posta kutusunu yalnız okur: e-postaları silmez, taşımaz, okundu işaretlemez. Her 3 dakikada bir yeni e-postalara bakar.</p>
    <div class="iki"><label class="alan">Sunucu (IMAP)<input type="text" id="eSunucu" value="${esc(a.eposta_sunucu)}"></label>
    <label class="alan">Port<input type="text" id="ePort" value="${esc(a.eposta_port)}"></label></div>
    <label class="alan">E-posta adresi<input type="text" id="eKullanici" value="${esc(a.eposta_kullanici)}"></label>
    <label class="alan">Şifre<input type="password" id="eSifre" value="${esc(a.eposta_sifre)}" placeholder="grafik@ posta kutusunun şifresi"></label>
    <div class="dugmeler"><button class="dugme ana" id="eKaydet">Kaydet</button><button class="dugme" id="eDene">Bağlantıyı dene</button></div>
    <p class="ipucu">Şifre yalnız bu Mac'te, uygulamanın veritabanında durur.</p></div>`;
  $("#aKaydet").addEventListener("click", async () => {
    await jpost("ayarlar", { baglanti: $("#aBaglanti .secili").dataset.v, claude_anahtar: $("#aClaude").value, gemini_anahtar: $("#aGemini").value, pexels_anahtar: $("#aPexels").value, model: $("#aModel").value, efor: $("#aEfor").value, gemini_model: $("#aGModel").value });
    bildir("Kaydedildi"); ustDurum(); ayarlarEkrani();
  });
  $$("#aBaglanti button").forEach((b) => b.addEventListener("click", (ev) => {
    ev.preventDefault();
    $$("#aBaglanti button").forEach((x) => x.classList.toggle("secili", x === b));
    $("#aAbonelik").style.display = b.dataset.v === "api" ? "none" : "";
    $("#aApi").style.display = b.dataset.v === "api" ? "" : "none";
  }));
  $("#aDene").addEventListener("click", async () => {
    await jpost("ayarlar", { baglanti: $("#aBaglanti .secili").dataset.v });
    const b = $("#aDene"); b.disabled = true; b.textContent = "Deneniyor…";
    try { const r = await jpost("ayarlar/dene"); bildir(`Claude bağlantısı çalışıyor (${r.model})`); }
    catch (e) { bildir(e.message, true); }
    b.disabled = false; b.textContent = "Bağlantıyı dene";
  });
  const eKaydet = () => jpost("ayarlar", { eposta_sunucu: $("#eSunucu").value, eposta_port: $("#ePort").value, eposta_kullanici: $("#eKullanici").value, eposta_sifre: $("#eSifre").value });
  $("#eKaydet").addEventListener("click", async () => { await eKaydet(); bildir("Kaydedildi"); ayarlarEkrani(); });
  $("#eDene").addEventListener("click", async () => {
    const b = $("#eDene"); b.disabled = true; b.textContent = "Deneniyor…";
    try { await eKaydet(); const r = await jpost("ayarlar/posta-dene"); bildir(`Bağlandı · gelen kutusunda ${r.adet} e-posta var`); jpost("posta/yenile").catch(() => {}); }
    catch (e) { bildir(e.message, true); }
    b.disabled = false; b.textContent = "Bağlantıyı dene";
  });
  $("#aFont").addEventListener("click", async () => {
    try { const r = await jpost("fontlar"); const s = await gorevBekle(r.gorev); bildir(`${s.adet} font okundu`); } catch (e) { bildir(e.message, true); }
  });
}

ustDurum();
setInterval(ustDurum, 60000);
yonlendir();


// ------------------------------------------------------------------ dosya ekleme: her yere sürükle-bırak, ataş, yapıştır
let BEKLEYEN = null;
const BICAK_UZ = [".pdf", ".ai", ".eps", ".svg"];
const RESIM_UZ = [".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp", ".bmp", ".psd"];
const ROLLER = { bicak: "Bıçak izi", hazir: "Hazır tasarım", logo: "Logo", foto: "Fotoğraf", referans: "Örnek (stil)", diger: "Diğer görsel", yok: "Ekleme" };
const uzanti = (ad) => ((ad || "").match(/\.[^.]+$/) || [""])[0].toLowerCase();
const boyutYaz = (b) => (b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(b / 1024)) + " KB");

function rolTahmin(adlar, bicakVar) {
  const bicakAdi = (a) => /b[ıi][çc]ak|dieline|die[ -]?cut|kesim|açınım|acinim|\bwe[- ]?\d+|\d+\s*k\s*we/.test(a);
  let roller = adlar.map((ad) => {
    const a = trk(ad), u = uzanti(ad);
    if (!BICAK_UZ.includes(u) && !RESIM_UZ.includes(u)) return "yok";
    if (BICAK_UZ.includes(u) && bicakAdi(a)) return "bicak";
    if (/logo/.test(a)) return "logo";
    if (/örnek|ornek|referans|mockup|taslak|eski|ekran/.test(a)) return "referans";
    return RESIM_UZ.includes(u) ? "foto" : "logo";
  });
  const hazirIs = D.is && D.is.is && D.is.is.kapsam === "hazir";
  const vekMi = (a) => [".pdf", ".ai", ".eps"].includes(uzanti(a)) && !/logo/.test(trk(a));
  if (hazirIs) {
    // hazır tasarım işi: bıçak adı taşımayan ilk vektör dosya hazır tasarımdır
    const n = adlar.findIndex((a, i) => vekMi(a) && roller[i] !== "bicak");
    const n2 = n >= 0 ? n : adlar.findIndex((a) => vekMi(a));
    if (n2 >= 0) roller[n2] = "hazir";
  } else {
    adlar.forEach((a, i) => { if (vekMi(a) && roller[i] !== "bicak" && /bask[ıi]ya haz|print|final|son hal/.test(trk(a))) roller[i] = "hazir"; });
  }
  if (!hazirIs && !bicakVar && !roller.includes("bicak") && !roller.includes("hazir")) {
    const v = adlar.map((a, n) => ([".pdf", ".ai", ".eps"].includes(uzanti(a)) && !/logo/.test(trk(a)) ? n : -1)).filter((n) => n >= 0);
    if (v.length === 1) roller[v[0]] = "bicak";
  }
  let ilk = true;
  return roller.map((r) => (r === "bicak" ? (ilk ? ((ilk = false), "bicak") : "logo") : r));
}

function dosyaSecimModal({ baslik, ogeler, bicakVar, roller, onay, dugme = "Ekle", ek = "" }) {
  roller = roller || rolTahmin(ogeler.map((o) => o.ad), bicakVar);
  const k = modal(`<h3>${esc(baslik)}</h3>${ek}
    <div class="ek-liste">${ogeler.map((o, n) => `<div class="ek-satir"><div class="ek-resim">${o.onizleme ? `<img src="${o.onizleme}" onerror="this.replaceWith(Object.assign(document.createElement('span'),{textContent:'${esc(uzanti(o.ad).slice(1).toUpperCase())}'}))">` : `<span>${esc(uzanti(o.ad).slice(1).toUpperCase() || "?")}</span>`}</div>
      <div class="ek-ad">${esc(o.ad)}<small>${o.boyut ? boyutYaz(o.boyut) : ""}${o.not ? " · " + esc(o.not) : ""}</small></div>
      <select data-n="${n}">${Object.entries(ROLLER).map(([r, l]) => `<option value="${r}" ${roller[n] === r ? "selected" : ""}>${l}</option>`).join("")}</select></div>`).join("")}</div>
    ${bicakVar ? `<p class="ipucu">Bıçak izi seçerseniz işin mevcut bıçak izi değişir.</p>` : ""}
    <div class="modal-alt"><button class="dugme" onclick="modalKapat()">Vazgeç</button><button class="dugme ana" id="ekOnay">${esc(dugme)}</button></div>`, true);
  $("#ekOnay", k).addEventListener("click", () => {
    const sec = $$("select[data-n]", k).map((s) => s.value);
    if (sec.filter((r) => r === "bicak").length > 1) return bildir("Yalnız bir dosya bıçak izi olabilir.", true);
    if (sec.filter((r) => r === "hazir").length > 1) return bildir("Bir seferde bir hazır tasarım yükleyin.", true);
    if (sec.every((r) => r === "yok")) return modalKapat();
    modalKapat();
    onay(sec, k);
  });
  return k;
}

function surec(m) {
  const s = $("#surec");
  s.hidden = !m;
  if (m) $("span", s).textContent = m;
}

async function dosyalariIseEkle(isId, bicakVar, dosyalar) {
  if (!dosyalar.length) return;
  const resimMi = (f) => /^image\/(png|jpe?g|gif|webp)$/.test(f.type);
  dosyaSecimModal({
    baslik: `${dosyalar.length} dosya eklenecek`, bicakVar,
    ogeler: dosyalar.map((f) => ({ ad: f.name, boyut: f.size, onizleme: resimMi(f) ? URL.createObjectURL(f) : "" })),
    onay: async (roller) => {
      const liste = dosyalar.map((f, n) => ({ f, rol: roller[n] })).filter((x) => x.rol !== "yok")
        .sort((a, b) => (a.rol === "bicak" ? 0 : a.rol === "hazir" ? 2 : 1) - (b.rol === "bicak" ? 0 : b.rol === "hazir" ? 2 : 1));
      let hata = 0;
      for (const { f, rol } of liste) {
        surec(`${f.name} ekleniyor…`);
        try {
          if (rol === "bicak") {
            if (!BICAK_UZ.includes(uzanti(f.name))) throw new Error("Bıçak izi PDF, EPS, AI ya da SVG olmalı.");
            const r = await dosyaGonder(`isler/${isId}/bicak`, f);
            await gorevBekle(r.gorev, (g) => surec(`${f.name}: ${g.mesaj}`));
          } else if (rol === "hazir") {
            if (![".pdf", ".ai", ".eps", ".svg"].includes(uzanti(f.name))) throw new Error("Hazır tasarım PDF, AI, EPS ya da SVG olmalı.");
            const r = await dosyaGonder(`isler/${isId}/hazir`, f);
            const s = await gorevBekle(r.gorev, (g) => surec(`${f.name}: ${g.mesaj}`));
            if (s && s.no) D.secili = s.no;
          } else {
            const r = await dosyaGonder(`isler/${isId}/varlik?tur=${rol}`, f);
            if (r.gorev) await gorevBekle(r.gorev, (g) => surec(`${f.name}: ${g.mesaj}`));
          }
        } catch (e) { hata++; bildir(`${f.name}: ${e.message}`, true); }
      }
      surec("");
      if (!hata) bildir(`${liste.length} dosya eklendi`);
      if (location.hash === "#/is/" + isId) isEkrani(isId, true);
    },
  });
}

function dosyaSec(cb) {
  const inp = document.createElement("input");
  inp.type = "file"; inp.multiple = true; inp.hidden = true;
  document.body.appendChild(inp);
  inp.addEventListener("change", () => { const f = [...inp.files]; inp.remove(); if (f.length) cb(f); });
  inp.click();
}

function dosyalarGeldi(f) {
  const h = location.hash;
  if (h.startsWith("#/is/") && D.is) return dosyalariIseEkle(D.is.is.id, !!D.is.is.bicak, f);
  if (!$("#modal").hidden) return;   // açık pencere varken dokunma
  return yeniIsModal(f);
}

let surukleSayac = 0;
const dosyaSurukleniyor = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
function katmanKapat() { surukleSayac = 0; $("#birakKatman").hidden = true; }
document.addEventListener("dragenter", (e) => {
  if (!dosyaSurukleniyor(e)) return;
  e.preventDefault();
  surukleSayac++;
  $("#birakAciklama").textContent = location.hash.startsWith("#/is/") ? "Bu işe eklenir; bıçak izi mi, logo mu, siz seçersiniz." : "Yeni iş açılır, dosyalar ona eklenir.";
  $("#birakKatman").hidden = false;
});
document.addEventListener("dragleave", (e) => {
  if (!dosyaSurukleniyor(e)) return;
  surukleSayac = Math.max(0, surukleSayac - 1);
  if (!surukleSayac) $("#birakKatman").hidden = true;
});
document.addEventListener("dragover", (e) => { if (dosyaSurukleniyor(e)) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; } });
document.addEventListener("drop", (e) => {
  if (!dosyaSurukleniyor(e)) return;
  e.preventDefault();
  katmanKapat();
  const f = [...e.dataTransfer.files];
  if (f.length) dosyalarGeldi(f);
});
document.addEventListener("paste", (e) => {
  const f = [...(e.clipboardData?.files || [])];
  if (!f.length) return;
  e.preventDefault();
  dosyalarGeldi(f.map((x, n) => (x.name && x.name !== "image.png" ? x : new File([x], `yapistirilan-${new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-")}-${n + 1}.png`, { type: x.type }))));
});

// ------------------------------------------------------------------ gelen kutusu (grafik@)
const P = { liste: null, hepsi: false };

async function postaEkrani(secili) {
  const ana = $("#ana");
  if (!P.liste || !secili) {
    ana.innerHTML = `<div class="liste-ust"><h2>Gelen Kutusu</h2><span class="maliyet" id="pDurum"></span>
      <label class="kucuk-secim"><input type="checkbox" id="pHepsi" ${P.hepsi ? "checked" : ""}> Eksiz e-postaları da göster</label>
      <button class="dugme" id="pYenile">↻ Yenile</button></div><div class="posta-duzen"><div class="posta-liste" id="pListe"></div><div class="posta-detay" id="pDetay"></div></div>`;
    $("#pHepsi").addEventListener("change", (e) => { P.hepsi = e.target.checked; P.liste = null; postaEkrani(null); });
    $("#pYenile").addEventListener("click", postaYenile);
  }
  try { P.liste = await api("posta" + (P.hepsi ? "?hepsi=1" : "")); } catch (e) { $("#pListe").innerHTML = `<div class="kart bos">${esc(e.message)}</div>`; return; }
  const L = P.liste;
  $("#pDurum").textContent = !L.ayarli ? "" : L.hata ? "⚠ " + L.hata : L.son_kontrol ? `Son kontrol ${L.son_kontrol.slice(11, 16)} · her 3 dakikada bir` : "";
  if (!L.ayarli) {
    $("#pListe").innerHTML = `<div class="kart bos">grafik@wepackglobal.com bağlı değil.<br><br><a class="dugme ana" href="#/ayarlar">Ayarlar › E-posta</a></div>`;
    $("#pDetay").innerHTML = "";
    return;
  }
  const durumEt = (x) => (x.durum === "is" ? `<span class="etiket onaylandi">İş #${x.is_id}</span>` : x.durum === "yoksay" ? `<span class="etiket taslak">Yok sayıldı</span>` : `<span class="etiket onayda">Yeni</span>`);
  $("#pListe").innerHTML = L.epostalar.length ? L.epostalar.map((x) => `<a class="posta-oge ${x.id === secili ? "secili" : ""} ${x.durum}" href="#/posta/${x.id}">
      <div class="ust-satir"><b>${esc(x.gonderen_ad || x.gonderen)}</b><span>${esc(x.tarih.slice(8, 10) + "." + x.tarih.slice(5, 7) + " " + x.tarih.slice(11, 16))}</span></div>
      <div class="konu">${esc(x.konu)}</div>
      <div class="alt-satir">${x.ek_sayisi ? `<span>📎 ${x.ek_sayisi}</span>` : ""}${durumEt(x)}</div></a>`).join("")
    : `<div class="kart bos">${L.calisiyor ? "E-postalar getiriliyor…" : "Ekli e-posta yok."}</div>`;
  if (secili) postaDetay(secili); else $("#pDetay").innerHTML = `<div class="kart bos">Soldan bir e-posta seçin.</div>`;
}

async function postaYenile() {
  const b = $("#pYenile"); b.disabled = true;
  try {
    const r = await jpost("posta/yenile");
    const s = await gorevBekle(r.gorev, (g) => ($("#pDurum").textContent = g.mesaj));
    bildir(s.mesgul ? "Zaten kontrol ediliyor" : s.yeni ? `${s.yeni} yeni e-posta` : "Yeni e-posta yok");
  } catch (e) { bildir(e.message, true); }
  b.disabled = false; P.liste = null; ustDurum();
  postaEkrani(parseInt(location.hash.split("/")[2]) || null);
}

async function postaDetay(id) {
  const yer = $("#pDetay");
  let e;
  try { e = await api("posta/" + id); } catch (x) { yer.innerHTML = `<div class="kart bos">${esc(x.message)}</div>`; return; }
  const ekler = e.ekler.filter((x) => !x.imza);
  const imza = e.ekler.length - ekler.length;
  const n = e.notlar;
  yer.innerHTML = `<div class="kart">
    <div class="posta-baslik"><h3 style="margin:0;text-transform:none;letter-spacing:0;font-size:16px">${esc(e.konu)}</h3>
      <div class="maliyet">${esc(e.gonderen_ad)} &lt;${esc(e.gonderen)}&gt; · ${esc(e.tarih)}</div></div>
    <div class="dugmeler" style="margin:10px 0">
      ${e.is_id ? `<a class="dugme ana" href="#/is/${e.is_id}">İşe git (#${e.is_id})</a>` : `<button class="dugme ana" id="pIs">✦ İş oluştur — Claude okusun</button>`}
      <button class="dugme" id="pEkle">Mevcut işe ekle</button>
      ${e.durum === "yeni" ? `<button class="dugme" id="pYoksay">Yok say</button>` : e.durum === "yoksay" ? `<button class="dugme" id="pGeri">Geri al</button>` : ""}
    </div>
    <div id="pIlerleme"></div>
    ${n && (n.eksikler.length || n.uyarilar.length) ? `<ul class="uyarilar">${[...n.eksikler, ...n.uyarilar].map((u) => `<li>${esc(u)}</li>`).join("")}</ul>` : ""}
    ${ekler.length ? `<div class="ek-izgara">${ekler.map((x) => `<a class="ek-kutu" href="/api/posta/${id}/ek/${x.no}/dosya" target="_blank" title="${esc(x.ad)}">
        <div class="ek-resim buyuk"><img src="/api/posta/${id}/ek/${x.no}/onizleme" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement('span'),{textContent:'${esc(uzanti(x.ad).slice(1).toUpperCase())}'}))"></div>
        <div class="ek-ad">${esc(x.ad)}<small>${boyutYaz(x.boyut)}</small></div></a>`).join("")}</div>` : ""}
    ${imza ? `<div class="maliyet" style="margin-top:4px">${imza} küçük imza görseli gizlendi.</div>` : ""}
    <pre class="posta-metin">${esc(e.metin || "(metin yok)")}</pre></div>`;
  $("#pIs")?.addEventListener("click", async () => {
    $$("#pDetay button").forEach((b) => (b.disabled = true));
    $("#pIlerleme").innerHTML = `<div class="ilerleme"><div class="donen"></div><span>Başlıyor…</span><span class="maliyet" id="pSure"></span></div>`;
    try {
      const r = await jpost(`posta/${id}/is`);
      const s = await gorevBekle(r.gorev, (g) => { $("#pIlerleme span").textContent = g.mesaj; $("#pSure").textContent = g.sure + " sn"; });
      bildir(`İş #${s.is_id} oluşturuldu`); ustDurum(); P.liste = null;
      location.hash = "#/is/" + s.is_id;
    } catch (x) {
      $("#pIlerleme").innerHTML = `<ul class="uyarilar"><li>${esc(x.message)}</li></ul>`;
      $$("#pDetay button").forEach((b) => (b.disabled = false));
    }
  });
  $("#pYoksay")?.addEventListener("click", async () => { await jpost("posta/" + id, { durum: "yoksay" }, "PUT"); ustDurum(); P.liste = null; postaEkrani(id); });
  $("#pGeri")?.addEventListener("click", async () => { await jpost("posta/" + id, { durum: "yeni" }, "PUT"); ustDurum(); P.liste = null; postaEkrani(id); });
  $("#pEkle").addEventListener("click", async () => {
    const isler = await api("isler");
    const k = modal(`<h3>Hangi işe eklensin?</h3><input type="search" id="pIsAra" placeholder="Müşteri, ürün, bıçak kodu" style="width:100%" autofocus><div class="kutuphane" id="pIsListe"></div>`);
    const ciz = () => {
      const q = trk($("#pIsAra").value);
      const l = isler.filter((x) => !q || trk(`${x.musteri} ${x.urun} ${x.bicak_kodu}`).includes(q)).slice(0, 50);
      $("#pIsListe").innerHTML = l.map((x) => `<div data-id="${x.id}">${esc(x.musteri || "—")} · ${esc(x.urun || "Adsız")}<small>${esc(x.bicak_kodu)} · #${x.id}</small></div>`).join("") || `<div class="bos">Bulunamadı</div>`;
      $$("#pIsListe [data-id]").forEach((d) => d.addEventListener("click", () => {
        const isId = parseInt(d.dataset.id);
        const hedef = isler.find((x) => x.id === isId);
        modalKapat();
        if (!ekler.length) return bildir("Bu e-postada eklenecek dosya yok.", true);
        dosyaSecimModal({
          baslik: `${hedef.musteri || ""} ${hedef.urun || ""} işine eklenecekler`, bicakVar: true,
          ogeler: ekler.map((x) => ({ ad: x.ad, boyut: x.boyut, onizleme: `/api/posta/${id}/ek/${x.no}/onizleme` })),
          roller: rolTahmin(ekler.map((x) => x.ad), true).map((r) => r),
          onay: async (roller) => {
            const sec = {}; ekler.forEach((x, n) => (sec[x.no] = roller[n]));
            surec("Ekler işe aktarılıyor…");
            try {
              const r = await jpost(`posta/${id}/ekle`, { is_id: isId, roller: sec });
              const s = await gorevBekle(r.gorev, (g) => surec(g.mesaj));
              surec("");
              (s.uyarilar || []).forEach((u) => bildir(u, true));
              ustDurum(); P.liste = null;
              location.hash = "#/is/" + isId;
            } catch (x) { surec(""); bildir(x.message, true); }
          },
        });
      }));
    };
    $("#pIsAra", k).addEventListener("input", ciz);
    ciz();
  });
}
