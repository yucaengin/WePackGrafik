// WePack Grafik — Illustrator betikleri için ortak yardımcılar (ExtendScript, ES3).
// Python her betiğin başına `var P = {...};` ekler; betik son ifadede JSON metni döndürür.

app.userInteractionLevel = UserInteractionLevel.DONTDISPLAYALERTS;
app.coordinateSystem = CoordinateSystem.DOCUMENTCOORDINATESYSTEM;

var MM = 72 / 25.4;

// Betik başında açık belgelerin listesi: betik hata verirse kendi açtıklarını kapatır (wpkTemizle).
// Açık kalan aynı adlı belge sonraki çalıştırmada Illustrator'ı şaşırtıp "PARM" hatası verdiriyordu.
// Yazı özelliklerine (characterAttributes) erişim Illustrator'da bazen 'MRAP' hatasıyla reddediliyor, tekrarında
// geçiyor: işlemi birkaç kez dene, son hatayı fırlat.
function tekrarla(f) {
  var son;
  for (var k = 0; k < 6; k++) {
    try { return f(); } catch (e) { son = e; $.sleep(20); }
  }
  throw son;
}
function wpkBelgeAnahtari(d) { var y = ""; try { y = d.fullName.fsName; } catch (e) {} return d.name + "|" + y; }
var _WPK_ONCEKI = {};
for (var _wi = 0; _wi < app.documents.length; _wi++) {
  var _wk = wpkBelgeAnahtari(app.documents[_wi]);
  _WPK_ONCEKI[_wk] = (_WPK_ONCEKI[_wk] || 0) + 1;
}
function wpkTemizle() {
  var kalan = {};
  for (var k in _WPK_ONCEKI) kalan[k] = _WPK_ONCEKI[k];
  for (var i = app.documents.length - 1; i >= 0; i--) {
    var d = app.documents[i], a = wpkBelgeAnahtari(d);
    if (kalan[a] > 0) { kalan[a]--; continue; }
    try { d.close(SaveOptions.DONOTSAVECHANGES); } catch (e) {}
  }
}

function J(v) {
  if (v === null || v === undefined) return "null";
  var t = typeof v;
  if (t === "number") return isFinite(v) ? String(Math.round(v * 1000) / 1000) : "null";
  if (t === "boolean") return v ? "true" : "false";
  if (t === "string") {
    var s = v.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\r/g, "\\n").replace(/\n/g, "\\n").replace(/\t/g, " ");
    return '"' + s + '"';
  }
  if (v instanceof Array) {
    var a = [];
    for (var i = 0; i < v.length; i++) a.push(J(v[i]));
    return "[" + a.join(",") + "]";
  }
  var o = [];
  for (var k in v) if (v.hasOwnProperty(k)) o.push(J(k) + ":" + J(v[k]));
  return "{" + o.join(",") + "}";
}

function renkAnahtari(c) {
  if (!c) return "yok";
  switch (c.typename) {
    case "SpotColor": return "spot:" + c.spot.name;
    case "CMYKColor": return "cmyk:" + Math.round(c.cyan) + "," + Math.round(c.magenta) + "," + Math.round(c.yellow) + "," + Math.round(c.black);
    case "RGBColor": return "rgb:" + Math.round(c.red) + "," + Math.round(c.green) + "," + Math.round(c.blue);
    case "GrayColor": return "gray:" + Math.round(c.gray);
    case "NoColor": return "yok";
    default: return c.typename;
  }
}

function hex2(n) { n = Math.max(0, Math.min(255, Math.round(n))); return (n < 16 ? "0" : "") + n.toString(16); }

function renkHex(c) {
  if (!c) return "#000000";
  switch (c.typename) {
    case "SpotColor": return renkHex(c.spot.color);
    case "CMYKColor":
      var k = c.black / 100;
      return "#" + hex2(255 * (1 - c.cyan / 100) * (1 - k)) + hex2(255 * (1 - c.magenta / 100) * (1 - k)) + hex2(255 * (1 - c.yellow / 100) * (1 - k));
    case "RGBColor": return "#" + hex2(c.red) + hex2(c.green) + hex2(c.blue);
    case "GrayColor": var g = 255 * (1 - c.gray / 100); return "#" + hex2(g) + hex2(g) + hex2(g);
    default: return "#000000";
  }
}

function cmyk(c, m, y, k) {
  var r = new CMYKColor();
  r.cyan = c; r.magenta = m; r.yellow = y; r.black = k;
  return r;
}

function spotBul(doc, ad, c, m, y, k) {
  var s;
  try { s = doc.spots.getByName(ad); } catch (e) { s = null; }
  if (!s) {
    s = doc.spots.add();
    s.name = ad;
    s.colorType = ColorModel.SPOT;
    s.color = cmyk(c, m, y, k);
  }
  var sc = new SpotColor();
  sc.spot = s;
  sc.tint = 100;
  return sc;
}

function katmanBul(doc, ad) {
  try { return doc.layers.getByName(ad); } catch (e) {}
  var l = doc.layers.add();
  l.name = ad;
  return l;
}

function birlesikSinir(items) {
  var b = null;
  for (var i = 0; i < items.length; i++) {
    var g = items[i].geometricBounds;
    if (!b) b = [g[0], g[1], g[2], g[3]];
    else {
      b[0] = Math.min(b[0], g[0]); b[1] = Math.max(b[1], g[1]);
      b[2] = Math.max(b[2], g[2]); b[3] = Math.min(b[3], g[3]);
    }
  }
  return b;
}

function kilitAc(doc) {
  for (var i = 0; i < doc.layers.length; i++) {
    doc.layers[i].locked = false;
  }
}

// Illustrator'ın kendi renk dönüşümüyle hex (SVG dışa aktarımıyla uyumlu)
function renkHexIll(c) {
  try {
    var src = c.typename === "SpotColor" ? c.spot.color : c;
    if (src.typename === "CMYKColor") {
      var r = app.convertSampleColor(ImageColorSpace.CMYK, [src.cyan, src.magenta, src.yellow, src.black], ImageColorSpace.RGB, ColorConvertPurpose.defaultpurpose);
      return "#" + hex2(r[0]) + hex2(r[1]) + hex2(r[2]);
    }
  } catch (e) {}
  return renkHex(c);
}

// Belgedeki tüm nesneleri tek bir gruba toplar (dışa kopyalamak için).
// "Tümünü Seç" menü komutuna güvenilmez: Illustrator'ın seçim durumuna göre grupları değil içlerindeki parçaları seçebiliyor.
// Bu yüzden her katmanın (ve alt katmanın) üst düzey nesneleri doğrudan seçilip gruplanır.
function hepsiniGrupla(d) {
  app.activeDocument = d;
  app.executeMenuCommand("unlockAll");
  app.executeMenuCommand("showAll");
  var ogeler = [];
  function topla(l) {
    l.locked = false; l.visible = true;
    var p = l.pageItems;
    for (var i = 0; i < p.length; i++) { try { p[i].locked = false; p[i].hidden = false; } catch (e) {} ogeler.push(p[i]); }
    for (var s = 0; s < l.layers.length; s++) topla(l.layers[s]);
  }
  for (var k = 0; k < d.layers.length; k++) topla(d.layers[k]);
  d.selection = null;
  if (ogeler.length === 1 && ogeler[0].typename === "GroupItem") return ogeler[0];
  d.selection = ogeler;
  app.executeMenuCommand("group");
  var g = d.selection[0];
  d.selection = null;
  return g;
}

// ---------------------------------------------------------------- hazır tasarım (müşterinin baskıya hazır dosyası)
// Spot renk / katman adından ne olduğunu çıkarır: "k" kesim, "p" pilyaj, "n" baskıya girmeyen not/ölçü, null tasarım.
// Kelime bazında bakılır (ör. "Nutella" pilyajdaki "nut" sayılmasın); PANTONE/HKS adları hiçbir zaman bıçak değildir.
var HZ_KESIM = { cut: 1, cutting: 1, cutline: 1, cutter: 1, kesim: 1, "bıçak": 1, bicak: 1, "bıcak": 1, knife: 1, die: 1, dieline: 1, diecut: 1,
  dielines: 1, stanz: 1, stanze: 1, stanzform: 1, stanzkontur: 1, kontur: 1, contour: 1, thru: 1, thrucut: 1, "kesım": 1 };
var HZ_PILYAJ = { crease: 1, creasing: 1, creases: 1, pilyaj: 1, rill: 1, rillen: 1, rillung: 1, fold: 1, folding: 1, score: 1, scoring: 1,
  perf: 1, perfor: 1, perforation: 1, perforasyon: 1, big: 1, bigleme: 1, kat: 1 };
var HZ_NOT = { dim: 1, dims: 1, dimension: 1, dimensions: 1, "ölçü": 1, "ölçüler": 1, olcu: 1, olculer: 1, measure: 1, measures: 1, measurement: 1,
  annotation: 1, annotations: 1, info: 1, information: 1, bleed: 1, tasma: 1, "taşma": 1, safe: 1, safety: 1, guide: 1, guides: 1,
  technical: 1, teknik: 1, notes: 1, note: 1, not: 1, notlar: 1, nonprint: 1, noprint: 1, nonprinting: 1, slug: 1, varnish_free: 1 };

function hzSinif(ad) {
  var a = String(ad || "").toLowerCase();
  if (/^\s*(pantone|hks|ral|toyo|dic)\b/.test(a)) return null;
  var k = a.split(/[^a-z0-9çğıöşüâî_]+/), kes = false, pil = false, nt = false;
  for (var i = 0; i < k.length; i++) {
    if (HZ_PILYAJ[k[i]]) pil = true;
    if (HZ_KESIM[k[i]]) kes = true;
    if (HZ_NOT[k[i]]) nt = true;
  }
  if (kes && pil) return "kp";       // "Cut & Crease": yol yol kesikliye bakılır
  if (pil) return "p";
  if (kes) return "k";
  if (nt) return "n";
  return null;
}

// "Aynı kontur/dolgu rengini seç": parça sayısından bağımsız hızlı arama. Döner: seçilen yaprak nesneler (işaret hariç)
function hzAyniRenk(d, renk, kontur) {
  // işaret kendi katmanında: etkin katman kilitli/gizli olabilir ("Target layer cannot be modified")
  var L = d.layers.add();
  L.name = "wpk_isaret";
  var isaret = L.pathItems.rectangle(0, 0, 1, 1);
  isaret.filled = !kontur; isaret.stroked = !!kontur;
  if (kontur) isaret.strokeColor = renk; else isaret.fillColor = renk;
  d.selection = null;
  isaret.selected = true;
  // Illustrator yeni açılan belgede bu komutun ilk çağrısında yalnız seçili nesneyi döndürüyor: önce bir kez boşa çalıştır
  app.executeMenuCommand(kontur ? "Find Stroke Color menu item" : "Find Fill Color menu item");
  d.selection = null;
  isaret.selected = true;
  app.executeMenuCommand(kontur ? "Find Stroke Color menu item" : "Find Fill Color menu item");
  var s = d.selection, out = [];
  for (var i = 0; i < s.length; i++) if (s[i] !== isaret) out.push(s[i]);
  d.selection = null;
  isaret.remove();
  L.remove();
  return out;
}

function hzSpot(s) { var c = new SpotColor(); c.spot = s; c.tint = 100; return c; }

// Gizli / basılmayan katmanları siler, kilitleri açar. Bıçak/not katmanlarını ve bıçak/not spot renkli nesneleri bulur.
// Döner: { kesim:[PathItem], pilyaj:[PathItem], sil:[nesne], silKatman:[Layer], bicakSpot:[ad] }
function hzAyikla(d) {
  app.activeDocument = d;
  app.executeMenuCommand("unlockAll");
  var r = { kesim: [], pilyaj: [], sil: [], silKatman: [], bicakSpot: [], notSpot: [] };
  function yolEkle(p, sinif) {
    if (p.typename === "CompoundPathItem") { for (var c = 0; c < p.pathItems.length; c++) yolEkle(p.pathItems[c], sinif); return; }
    if (p.typename !== "PathItem" || p.guides || p.clipping || !p.stroked) return;
    var kesikli = p.strokeDashes && p.strokeDashes.length > 0;
    if (sinif === "p" || (sinif === "kp" && kesikli) || (sinif === "k" && kesikli)) r.pilyaj.push(p); else r.kesim.push(p);
  }
  function katmanGez(l) {
    for (var s = l.layers.length - 1; s >= 0; s--) katmanGez(l.layers[s]);
    l.locked = false;
    var sn = hzSinif(l.name);
    if (!l.visible || !l.printable) {
      // basılmayan katman silinir; ama önce görünür yapılır: tasarımcılar bıçağı çoğu zaman gizli katmanda bırakıyor
      l.visible = true;
      r.silKatman.push(l);
      if (sn && sn !== "n") { var gp = l.pathItems; for (var gi = 0; gi < gp.length; gi++) yolEkle(gp[gi], sn); }
      return;
    }
    if (!sn) return;
    if (sn !== "n") { var py = l.pathItems; for (var i = 0; i < py.length; i++) yolEkle(py[i], sn); }
    r.silKatman.push(l);
  }
  for (var k = d.layers.length - 1; k >= 0; k--) katmanGez(d.layers[k]);
  app.executeMenuCommand("unlockAll");     // gizli katmanlar artık görünür: içlerindeki kilitli parçalar da açılsın
  for (var j = 0; j < d.spots.length; j++) {
    var sp = d.spots[j], ad = "";
    try { ad = sp.name; } catch (e) { continue; }
    if (ad === "[Registration]" || ad === "[Kayıt]" || ad === "[Passermarken]") continue;
    var sn2 = hzSinif(ad);
    if (!sn2) continue;
    var renk = hzSpot(sp);
    var kont = hzAyniRenk(d, renk, true), dol = hzAyniRenk(d, renk, false);
    if (sn2 === "n") { r.notSpot.push(ad); r.sil = r.sil.concat(kont, dol); continue; }
    r.bicakSpot.push(ad);
    for (var q = 0; q < kont.length; q++) yolEkle(kont[q], sn2);
    r.sil = r.sil.concat(dol);          // bıçak renginde dolgulu şeyler: bıçak yazıları, oklar
  }
  return r;
}

// Bıçak sınırı bicak.isle ile aynı yöntemle: kesim+pilyaj yollarının çapa ve kol noktaları (pt). [sol, üst, sağ, alt]
function hzBicakSinir(yollar) {
  var b = null;
  for (var i = 0; i < yollar.length; i++) {
    var pp = yollar[i].pathPoints;
    for (var j = 0; j < pp.length; j++) {
      var n = [pp[j].anchor, pp[j].leftDirection, pp[j].rightDirection];
      for (var t = 0; t < 3; t++) {
        var x = n[t][0], y = n[t][1];
        if (!b) b = [x, y, x, y];
        else { b[0] = Math.min(b[0], x); b[1] = Math.max(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.min(b[3], y); }
      }
    }
  }
  return b;
}

// Bıçak ve notları siler; kalan (görünür) tasarımı tek gruba toplar. Gizli tek tek nesneler gizli kalır (basılmaz).
function hzTemizleGrupla(d, ay) {
  app.activeDocument = d;
  d.selection = null;
  var silinen = 0, i;
  var hepsi = ay.kesim.concat(ay.pilyaj, ay.sil);
  for (i = 0; i < hepsi.length; i++) { try { hepsi[i].remove(); silinen++; } catch (e) {} }
  for (i = 0; i < ay.silKatman.length; i++) { try { silinen += ay.silKatman[i].pageItems.length; ay.silKatman[i].remove(); } catch (e2) {} }
  // seçim yerine taşıma: bazı PDF nesneleri (ör. kırpma grupları) seçilemiyor, seçimle gruplayınca dışarıda kalıyordu
  var ogeler = [];
  function topla(l) {
    l.locked = false;
    var p = l.pageItems, liste = [];
    for (var a = 0; a < p.length; a++) liste.push(p[a]);
    for (var b = 0; b < liste.length; b++) {
      var o = liste[b];
      try { if (o.parent.typename !== "Layer" || o.hidden) continue; o.locked = false; } catch (e3) { continue; }
      ogeler.push(o);
    }
    for (var s = 0; s < l.layers.length; s++) topla(l.layers[s]);
  }
  for (var k = 0; k < d.layers.length; k++) topla(d.layers[k]);
  if (!ogeler.length) return { grup: null, silinen: silinen };
  var L = d.layers.add();
  L.name = "wpk_hazir";
  var g = L.groupItems.add(), kalan = 0;
  for (var q = 0; q < ogeler.length; q++) { try { ogeler[q].move(g, ElementPlacement.PLACEATEND); } catch (eM) { kalan++; } }
  if (!g.pageItems.length) return { grup: null, silinen: silinen, kalan: kalan };
  return { grup: g, silinen: silinen, kalan: kalan };
}

// ---- beyaz üst baskı: beyaz nesne "overprint" ise baskıda kaybolur (klasik hazır dosya hatası)
function beyazMi(c) {
  if (!c) return false;
  var t = c.typename;
  if (t === "CMYKColor") return c.cyan < 0.5 && c.magenta < 0.5 && c.yellow < 0.5 && c.black < 0.5;
  if (t === "GrayColor") return c.gray < 0.5;
  if (t === "RGBColor") return c.red > 254 && c.green > 254 && c.blue > 254;
  if (t === "SpotColor") {
    var ad = "";
    try { ad = String(c.spot.name).toLowerCase(); } catch (e) {}
    if (ad.indexOf("white") >= 0 || ad.indexOf("beyaz") >= 0 || ad.indexOf("opak") >= 0 || ad.indexOf("opaque") >= 0) return false;
    if (c.tint < 0.5) return true;
    try { return beyazMi(c.spot.color); } catch (e2) { return false; }
  }
  return false;
}
// d belgesindeki beyaz + üst baskılı yol/yazıları sayar; duzelt ise üst baskıyı kaldırır. Süre ve adet sınırlı.
function beyazUstBaski(d, duzelt, sinir, sureSn) {
  var n = 0, bas = new Date().getTime(), sure = (sureSn || 20) * 1000;
  var yp = d.pathItems, yn = Math.min(yp.length, sinir || 6000);
  for (var i = 0; i < yn; i++) {
    if (i % 200 === 0 && new Date().getTime() - bas > sure) break;
    try {
      var p = yp[i];
      if (p.filled && p.fillOverprint && beyazMi(p.fillColor)) { n++; if (duzelt) p.fillOverprint = false; }
      if (p.stroked && p.strokeOverprint && beyazMi(p.strokeColor)) { n++; if (duzelt) p.strokeOverprint = false; }
    } catch (e) {}
  }
  var tf = d.textFrames, tn = Math.min(tf.length, 600);
  for (var j = 0; j < tn; j++) {
    try {
      if (tekrarla(function () { return tf[j].textRange.characterAttributes.overprintFill; }) &&
          beyazMi(tekrarla(function () { return tf[j].textRange.characterAttributes.fillColor; }))) {
        n++;
        if (duzelt) tekrarla(function () { tf[j].textRange.characterAttributes.overprintFill = false; });
      }
    } catch (e3) {}
  }
  return n;
}

// ---- ek işlem kalıpları (varak, gofre, lokal lak, laksız alan): ayrı katman, ayrı spot, üst baskı
var ISLEM_TUR = {
  varak: ["VARAK", 0, 25, 70, 15],
  gofre: ["GOFRE", 0, 0, 0, 45],
  lokallak: ["LOKAL LAK", 45, 0, 0, 0],
  laksiz: ["LAKSIZ ALAN", 0, 70, 0, 0]
};
function islemBoya(o, renk) {
  var n = 0;
  try {
    var t = o.typename;
    if (t === "GroupItem") { for (var i = 0; i < o.pageItems.length; i++) n += islemBoya(o.pageItems[i], renk); }
    else if (t === "CompoundPathItem") { for (var j = 0; j < o.pathItems.length; j++) n += islemBoya(o.pathItems[j], renk); }
    else if (t === "PathItem") {
      if (o.clipping) return 0;
      if (o.filled) { o.fillColor = renk; o.fillOverprint = true; n++; }
      if (o.stroked) { o.strokeColor = renk; o.strokeOverprint = true; n++; }
    } else if (t === "TextFrame") {
      tekrarla(function () { o.textRange.characterAttributes.fillColor = renk; });
      tekrarla(function () { o.textRange.characterAttributes.overprintFill = true; });
      n++;
    }
  } catch (e) {}
  return n;
}

// onay formu için kalıp izi: dolgu yok, kesikli kontur
function islemIz(o, renk) {
  try {
    var t = o.typename;
    if (t === "GroupItem") { for (var i = 0; i < o.pageItems.length; i++) islemIz(o.pageItems[i], renk); }
    else if (t === "CompoundPathItem") { for (var j = 0; j < o.pathItems.length; j++) islemIz(o.pathItems[j], renk); }
    else if (t === "PathItem") {
      if (o.clipping) return;
      o.filled = false; o.stroked = true; o.strokeColor = renk; o.strokeWidth = 0.75; o.strokeDashes = [3, 2]; o.strokeOverprint = false;
    } else if (t === "TextFrame") {
      tekrarla(function () { o.textRange.characterAttributes.fillColor = new NoColor(); });
      tekrarla(function () { o.textRange.characterAttributes.strokeColor = renk; });
      tekrarla(function () { o.textRange.characterAttributes.strokeWeight = 0.5; });
      tekrarla(function () { o.textRange.characterAttributes.overprintFill = false; });
    }
  } catch (e) {}
}
