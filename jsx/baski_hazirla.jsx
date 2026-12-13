// Bıçak izi + tasarım SVG'sinden: düzenlenebilir .ai, müşteri onay PDF'i/PNG'si ve baskıya hazır PDF/X-4 üretir.
// P = { src, kesim:[anahtar], pilyaj:[anahtar], sinir:[sol,üst,sağ,alt](pt), tasma_mm, tasarim_svg,
//       renkler:[{hex,ad,tip,c,m,y,k}], kunye_svg, olcu_svg|null, ozgun_olcu:bool,
//       ai, onay_pdf, onay_png, baski_pdf, baski_png }
(function () {
  var uyarilar = [];
  var sureler = {}, _t = new Date().getTime();
  function adim(ad) { var n = new Date().getTime(); sureler[ad] = Math.round((n - _t) / 1000); _t = n; }
  var T = (P.tasma_mm != null ? P.tasma_mm : 3) * MM;
  var S = P.sinir, doc;
  if (P.src) {
    doc = app.open(File(P.src));
    kilitAc(doc);
  } else {
    // bıçaksız hazır tasarım (yalnız onay): tasarımın kendi kutusu kadar boş belge
    doc = app.documents.add(DocumentColorSpace.CMYK, P.bicaksiz_pt[0], P.bicaksiz_pt[1]);
    S = doc.artboards[0].artboardRect;
  }
  adim("bicak_ac");

  // 1) Bıçak çizgilerini ayır
  var kesim = {}, pilyaj = {};
  for (var i = 0; i < P.kesim.length; i++) kesim[P.kesim[i]] = 1;
  for (var i2 = 0; i2 < P.pilyaj.length; i2++) pilyaj[P.pilyaj[i2]] = 1;
  var bicakYollari = [];
  var dYol = doc.pathItems, dAdet = dYol.length;   // koleksiyonu bir kez al: her turda yeniden istemek büyük belgede çok yavaş
  for (var j = 0; j < dAdet; j++) {
    var p = dYol[j];
    if (!p.stroked || p.guides || p.clipping) continue;
    var a = renkAnahtari(p.strokeColor);
    if (kesim[a]) bicakYollari.push([p, "k"]);
    else if (pilyaj[a]) bicakYollari.push([p, "p"]);
  }
  app.executeMenuCommand("doc-color-cmyk");
  var bicakL = katmanBul(doc, "Bıçak");
  var olcuL = katmanBul(doc, "Ölçüler");
  var kSpot = spotBul(doc, "BIÇAK", 0, 100, 0, 0);
  var pSpot = spotBul(doc, "PİLYAJ", 0, 100, 0, 0);
  for (var b = 0; b < bicakYollari.length; b++) {
    var y = bicakYollari[b][0];
    try { y.locked = false; y.hidden = false; } catch (e) {}
    y.move(bicakL, ElementPlacement.PLACEATEND);
    y.filled = false;
    y.strokeColor = bicakYollari[b][1] === "k" ? kSpot : pSpot;
    y.strokeOverprint = true;
    y.strokeWidth = 0.5;
    if (bicakYollari[b][1] === "p") y.strokeDashes = [6, 3]; else y.strokeDashes = [];
  }
  // geri kalan her şey (ölçüler, yazılar) gizli "Ölçüler" katmanına
  function tasi(l) {
    for (var s = l.layers.length - 1; s >= 0; s--) tasi(l.layers[s]);
    for (var q = l.pageItems.length - 1; q >= 0; q--) {
      try { l.pageItems[q].locked = false; l.pageItems[q].move(olcuL, ElementPlacement.PLACEATEND); } catch (e) {}
    }
  }
  for (var L = doc.layers.length - 1; L >= 0; L--) {
    var ly = doc.layers[L];
    if (ly === bicakL || ly === olcuL) continue;
    ly.visible = true; ly.locked = false;
    tasi(ly);
  }
  for (var L2 = doc.layers.length - 1; L2 >= 0; L2--) {
    var l2 = doc.layers[L2];
    if (l2 !== bicakL && l2 !== olcuL) { try { l2.remove(); } catch (e) {} }
  }
  var grafikL = doc.layers.add();
  grafikL.name = "Grafik";
  bicakL.zOrder(ZOrderMethod.BRINGTOFRONT);
  olcuL.visible = false;
  olcuL.printable = false;

  adim("bicak_ayir");
  // Makas payı etiketi: bıçak renginde, bıçak katmanında, makas kenarının dışında (taşma alanında)
  var makasYazi = null;
  if (P.makas && P.makas.metin) {
    // yazı işlemleri tekrarla() ile ve gerekirse baştan: Illustrator bazen 'MRAP' hatasıyla reddediyor, tekrarında geçiyor
    var arialB = null;
    try { arialB = app.textFonts.getByName("Arial-BoldMT"); } catch (eF) {}
    var makasHata = null;
    for (var md = 0; md < 4 && !makasYazi; md++) {
      try {
        makasYazi = bicakL.textFrames.add();
        tekrarla(function () { makasYazi.contents = P.makas.metin; });
        if (arialB) try { tekrarla(function () { makasYazi.textRange.characterAttributes.textFont = arialB; }); } catch (eF2) {}
        tekrarla(function () { makasYazi.textRange.characterAttributes.size = 8; });
        tekrarla(function () { makasYazi.textRange.characterAttributes.fillColor = kSpot; });
        tekrarla(function () { makasYazi.textRange.characterAttributes.overprintFill = true; });
        var mBos = 1 * MM;
        tekrarla(function () {
          if (P.makas.kenar === "sol") {
            if (makasYazi.rotation !== 90) makasYazi.rotate(90);
            makasYazi.position = [S[0] - mBos - makasYazi.width, (S[1] + S[3]) / 2 + makasYazi.height / 2];
          } else {
            makasYazi.position = [(S[0] + S[2]) / 2 - makasYazi.width / 2, S[3] - mBos];
          }
        });
      } catch (eMk) {
        makasHata = eMk;
        try { if (makasYazi) makasYazi.remove(); } catch (eMr) {}
        makasYazi = null;
        $.sleep(50);
      }
    }
    if (!makasYazi) uyarilar.push("Makas yazısı (" + P.makas.metin + ") eklenemedi; baskı dosyasına elle ekleyin." + (makasHata ? " [" + makasHata.message + " / satır " + makasHata.line + "]" : ""));
  }

  // 2) Tasarımı içe al, renkleri kesin CMYK / Pantone değerlerine çevir
  var kopya = null;
  if (P.tasarim_svg) {
  var renkMap = {};
  for (var r = 0; r < P.renkler.length; r++) renkMap[P.renkler[r].hex.toLowerCase()] = P.renkler[r];
  var sd = app.open(File(P.tasarim_svg));
  adim("svg_ac");
  var abS = sd.artboards[0].artboardRect;
  var hedefler = [];
  // Python her renk için iki işaretleyici kare ekler (wpkf<i> dolgu, wpks<i> kontur). Illustrator'ın "aynı dolgu/kontur
  // rengini seç" komutu o renkteki her şeyi seçer: süre parça sayısına değil renk sayısına bağlı (12 bin parçada 756 sn → 10 sn).
  var isaretler = [], isaretVar = P.renkler.length > 0;
  app.activeDocument = sd;
  // Illustrator yeni açılan belgede "aynı rengi seç"in ilk çağrısında yalnız seçili nesneyi döndürüyor: ilk rengi kaçırmasın
  try {
    var isit = sd.pathItems.getByName("wpkf0");
    sd.selection = null; isit.selected = true; app.executeMenuCommand("Find Fill Color menu item");
    sd.selection = null; isit.selected = true; app.executeMenuCommand("Find Stroke Color menu item");
    sd.selection = null;
  } catch (eIs) { sd.selection = null; }
  for (var ri0 = 0; ri0 < P.renkler.length && isaretVar; ri0++) {
    var cift = [["wpkf" + ri0, "f", "Find Fill Color menu item"], ["wpks" + ri0, "s", "Find Stroke Color menu item"]];
    for (var ci = 0; ci < 2; ci++) {
      var isaret = null;
      try { isaret = sd.pathItems.getByName(cift[ci][0]); } catch (eI) { isaret = null; }
      if (!isaret) { isaretVar = false; break; }
      isaretler.push(isaret);
      sd.selection = null;
      isaret.selected = true;
      app.executeMenuCommand(cift[ci][2]);
      var secim = sd.selection;
      for (var si = 0; si < secim.length; si++) {
        var o = secim[si];
        if (o === isaret) continue;
        if (o.typename === "CompoundPathItem") {
          var alt = o.pathItems;
          for (var ai0 = 0; ai0 < alt.length; ai0++) hedefler.push([alt[ai0], cift[ci][1], P.renkler[ri0]]);
        } else if (o.typename === "PathItem") {
          hedefler.push([o, cift[ci][1], P.renkler[ri0]]);
        }
      }
    }
  }
  sd.selection = null;
  for (var ii = 0; ii < isaretler.length; ii++) { try { isaretler[ii].remove(); } catch (eR) {} }
  if (!isaretVar) {
    // işaretleyici yoksa eski yol: her parçayı tek tek oku (yavaş ama eksiksiz)
    hedefler = [];
    for (var ii2 = 0; ii2 < P.renkler.length; ii2++) {
      try { sd.pathItems.getByName("wpkf" + ii2).remove(); } catch (eR2) {}
      try { sd.pathItems.getByName("wpks" + ii2).remove(); } catch (eR3) {}
    }
    var sYol = sd.pathItems, sAdet = sYol.length;
    for (var k = 0; k < sAdet; k++) {
      var pi = sYol[k];
      if (pi.filled) { var e1 = renkMap[renkHex(pi.fillColor)]; if (e1) hedefler.push([pi, "f", e1]); }
      if (pi.stroked) { var e2 = renkMap[renkHex(pi.strokeColor)]; if (e2) hedefler.push([pi, "s", e2]); }
    }
  }
  var sMetin = sd.textFrames, sMetinAdet = sMetin.length;
  for (var t = 0; t < sMetinAdet; t++) {
    var tr = sMetin[t].textRanges;
    for (var u = 0; u < tr.length; u++) {
      try { var e3 = renkMap[renkHex(tekrarla(function () { return tr[u].characterAttributes.fillColor; }))]; if (e3) hedefler.push([tr[u], "t", e3]); } catch (e) {}
    }
  }
  adim("renk_tara");
  if (sd.gradients.length > 2) uyarilar.push("Tasarımda geçişli renk (gradyan) var; renkleri baskı öncesi kontrol edin.");
  app.activeDocument = sd;
  app.executeMenuCommand("doc-color-cmyk");
  var donusmeyen = 0, donusmeyenAd = [];
  for (var h = 0; h < hedefler.length; h++) {
    var e = hedefler[h][2];
    var renk = (e.tip === "spot") ? spotBul(sd, e.ad, e.c, e.m, e.y, e.k) : cmyk(e.c, e.m, e.y, e.k);
    try {
      if (hedefler[h][1] === "f") hedefler[h][0].fillColor = renk;
      else if (hedefler[h][1] === "s") hedefler[h][0].strokeColor = renk;
      else tekrarla(function () { hedefler[h][0].characterAttributes.fillColor = renk; });
    } catch (e4) {
      donusmeyen++;
      if (donusmeyenAd.length < 3) {
        var dAd = "";
        try { dAd = hedefler[h][1] === "t" ? "yazı \"" + String(hedefler[h][0].contents).substring(0, 16) + "\"" : (hedefler[h][0].name || hedefler[h][0].typename); } catch (eA) {}
        donusmeyenAd.push((dAd || "nesne") + " → " + e.ad);
      }
    }
  }
  adim("renk_cevir");
  if (donusmeyen) uyarilar.push(donusmeyen + " nesnenin rengi kesin değere çevrilemedi (" + donusmeyenAd.join("; ") + ").");
  // K100 yazı (24 pt'ye kadar) ve ince K100 çizgi üst baskı: kayıt kaçsa da altta beyaz çizgi kalmaz
  var ustBaski = 0;
  for (var hb = 0; hb < hedefler.length; hb++) {
    var eb = hedefler[hb][2];
    if (eb.tip !== "cmyk" || eb.c > 0.5 || eb.m > 0.5 || eb.y > 0.5 || eb.k < 99.5) continue;
    try {
      if (hedefler[hb][1] === "t") {
        if (tekrarla(function () { return hedefler[hb][0].characterAttributes.size; }) <= 24) {
          tekrarla(function () { hedefler[hb][0].characterAttributes.overprintFill = true; });
          ustBaski++;
        }
      } else if (hedefler[hb][1] === "s" && hedefler[hb][0].strokeWidth <= 1) {
        hedefler[hb][0].strokeOverprint = true;
        ustBaski++;
      }
    } catch (eU) {}
  }
  var sRas = sd.rasterItems, sRasAdet = sRas.length;
  for (var ri = 0; ri < sRasAdet; ri++) {
    try { if (sRas[ri].imageColorSpace !== ImageColorSpace.CMYK) { uyarilar.push("Fotoğraflar RGB; baskı PDF'inde dönüştürülecek, renkleri kontrol edin."); break; } } catch (e) {}
  }
  adim("raster");
  var sg = hepsiniGrupla(sd);
  adim("grupla");
  var dx = sg.position[0] - abS[0], dy = sg.position[1] - abS[1];
  var kopya = sg.duplicate(grafikL, ElementPlacement.PLACEATEND);
  app.activeDocument = doc;
  kopya.position = [S[0] - T + dx, S[1] + T + dy];
  sd.close(SaveOptions.DONOTSAVECHANGES);
  adim("kopyala");
  }

  // 2b) Hazır tasarım: müşterinin asıl dosyası olduğu gibi (renkler, Pantone'lar, fotoğraflar dokunulmaz).
  // Bıçak/not renkleri ve gizli katmanlar ayıklanır; bıçak + taşma payı dışı kırpılır (eski künye, renk skalası basılmaz).
  var hazirG = null;
  if (P.hazir) {
    var hd = app.open(File(P.hazir.src));
    var beyazN = beyazUstBaski(hd, true, 8000, 25);
    if (beyazN) uyarilar.push(beyazN + " beyaz nesne üst baskıya (overprint) ayarlıydı, baskıda kaybolurdu; üst baskıları kaldırıldı.");
    var hay = hzAyikla(hd);
    var hR = P.hazir.mod === "bicak" ? hzBicakSinir(hay.kesim.concat(hay.pilyaj)) : null;
    var htg = hzTemizleGrupla(hd, hay);
    if (!htg.grup) throw new Error("Hazır tasarımda basılacak nesne kalmadı.");
    var hp = htg.grup.position, hv = htg.grup.visibleBounds, hdx, hdy;
    if (hR) { hdx = hp[0] - hR[0]; hdy = hp[1] - hR[1]; }
    else { hdx = hp[0] - (hv[0] + hv[2]) / 2; hdy = hp[1] - (hv[1] + hv[3]) / 2; }
    var hk = htg.grup.duplicate(grafikL, ElementPlacement.PLACEATEND);
    app.activeDocument = doc;
    hk.position = hR ? [S[0] + hdx, S[1] + hdy] : [(S[0] + S[2]) / 2 + hdx, (S[1] + S[3]) / 2 + hdy];
    hd.close(SaveOptions.DONOTSAVECHANGES);
    app.activeDocument = doc;
    hazirG = hk;
    var kp = P.hazir.kirp || [];
    if (kp.length) {
      var noktala = function (yol, cok) {
        var n = [];
        for (var q = 0; q < cok.length; q++) n.push([S[0] + cok[q][0] * MM, S[1] - cok[q][1] * MM]);
        yol.setEntirePath(n);
        yol.closed = true; yol.filled = false; yol.stroked = false;
        try { yol.evenodd = true; } catch (eE) {}   // içteki çokgenler delik (fire pencereleri)
      };
      if (kp.length === 1) {
        var kirpG = grafikL.groupItems.add();
        hk.move(kirpG, ElementPlacement.PLACEATEND);
        var kyol = kirpG.pathItems.add();
        noktala(kyol, kp[0]);
        kyol.move(kirpG, ElementPlacement.PLACEATBEGINNING);
        kirpG.clipped = true;
      } else {
        // delikli kırpma (fire pencereleri): bileşik yol betikle maske olamıyor, menü komutuyla
        var kyol = grafikL.compoundPathItems.add();
        for (var kq = 0; kq < kp.length; kq++) noktala(kyol.pathItems.add(), kp[kq]);
        kyol.move(hk, ElementPlacement.PLACEBEFORE);
        doc.selection = null;
        kyol.selected = true;
        hk.selected = true;
        var mg = null;
        try { app.executeMenuCommand("makeMask"); mg = doc.selection.length ? doc.selection[0] : null; } catch (eMk) {}
        doc.selection = null;
        if (mg && mg.typename === "GroupItem" && mg.clipped) kyol = mg.pageItems[0];
        else uyarilar.push("Hazır tasarım kırpılamadı; bıçak dışı fire alanını (eski künye, notlar) kontrol edin.");
      }
      hazirG = kyol;          // sınır için kırpma yolu: kırpılmış grubun visibleBounds'u görünmeyen uzak nesneleri de sayıyor
    }
    adim("hazir");
  }

  // 2c) Ek işlem kalıpları: Claude'un işaretlediği öğeler (varak1, gofre1, lokallak1, laksiz1) ve
  // Python'un verdiği laksız alanlar (yapıştırma kanadı, barkod) ayrı katman + ayrı spot + üst baskı.
  // Varak CMYK basılmaz (öğe kalıba taşınır); gofre ve lokal lakta baskı kalır, kalıp kopyadır.
  var islemKat = {};
  function islemKatmani(tur) {
    if (!islemKat[tur]) {
      var l = doc.layers.add();
      l.name = ISLEM_TUR[tur][0];
      islemKat[tur] = l;
    }
    return islemKat[tur];
  }
  function islemRenk(tur) { var d = ISLEM_TUR[tur]; return spotBul(doc, d[0], d[1], d[2], d[3], d[4]); }
  var islemSay = {}, islemBulunmayan = [];
  var IL = P.islemler || [];
  for (var il = 0; il < IL.length; il++) {
    var iid = IL[il][0], itur = IL[il][1], oge = null;
    try { oge = doc.pageItems.getByName(iid); } catch (eG) { oge = null; }
    if (!oge) { islemBulunmayan.push(iid); continue; }
    var hedefKat = islemKatmani(itur);
    var kalip = (itur === "varak" || itur === "laksiz") ? oge : oge.duplicate(hedefKat, ElementPlacement.PLACEATEND);
    if (kalip === oge) kalip.move(hedefKat, ElementPlacement.PLACEATEND);
    islemBoya(kalip, islemRenk(itur));
    if (itur === "laksiz") { try { kalip.stroked = false; } catch (eS) {} }
    islemSay[itur] = (islemSay[itur] || 0) + 1;
  }
  var LK = P.laksiz || [];
  for (var lk = 0; lk < LK.length; lk++) {
    var q = LK[lk];
    var dr = islemKatmani("laksiz").pathItems.rectangle(S[1] - q[1] * MM, S[0] + q[0] * MM, (q[2] - q[0]) * MM, (q[3] - q[1]) * MM);
    dr.stroked = false; dr.filled = true; dr.fillColor = islemRenk("laksiz"); dr.fillOverprint = true;
    islemSay.laksiz = (islemSay.laksiz || 0) + 1;
  }
  if (islemBulunmayan.length) uyarilar.push("Ek işlem öğesi bulunamadı: " + islemBulunmayan.join(", ") + " (kalıp katmanını kontrol edin).");
  bicakL.zOrder(ZOrderMethod.BRINGTOFRONT);
  adim("ek_islem");

  // Baskı künyesi: bıçak dışı firede, K100 (onay PDF'inde gizli, baskı PDF'inde görünür)
  var kunyeL = null, kunyeG = null;
  if (P.baski_kunye_svg && P.kunye_yer) {
    var bkd = app.open(File(P.baski_kunye_svg));
    var bkg = hepsiniGrupla(bkd);
    kunyeL = doc.layers.add();
    kunyeL.name = "Künye";
    kunyeG = bkg.duplicate(kunyeL, ElementPlacement.PLACEATEND);
    app.activeDocument = doc;
    bkd.close(SaveOptions.DONOTSAVECHANGES);
    app.activeDocument = doc;
    // CMYK işte logo renkli, yazı/çizgi K100; tek renkli işte hepsi o plakada (kunye_renk)
    var KR = P.kunye_renk || { mod: "tek", cmyk: [0, 0, 0, 100] };
    function renkYap(r) { return r.spot ? spotBul(doc, r.spot, r.cmyk[0], r.cmyk[1], r.cmyk[2], r.cmyk[3]) : cmyk(r.cmyk[0], r.cmyk[1], r.cmyk[2], r.cmyk[3]); }
    var yaziR = KR.mod === "renkli" ? cmyk(0, 0, 0, 100) : renkYap(KR);
    var acikR = KR.mod === "renkli" ? cmyk(KR.acik[0], KR.acik[1], KR.acik[2], KR.acik[3]) : yaziR;
    var koyuR = KR.mod === "renkli" ? cmyk(KR.koyu[0], KR.koyu[1], KR.koyu[2], KR.koyu[3]) : yaziR;
    function boya(o, r) {
      try {
        if (o.typename === "GroupItem") {
          var gn = o.name || "", r2 = gn.indexOf("logoacik") >= 0 ? acikR : (gn.indexOf("logokoyu") >= 0 ? koyuR : r);
          for (var gi = 0; gi < o.pageItems.length; gi++) boya(o.pageItems[gi], r2);
        }
        else if (o.typename === "CompoundPathItem") { for (var ci2 = 0; ci2 < o.pathItems.length; ci2++) boya(o.pathItems[ci2], r); }
        else if (o.typename === "PathItem") { if (o.filled) o.fillColor = r; if (o.stroked) o.strokeColor = r; }
        else if (o.typename === "TextFrame") { tekrarla(function () { o.textRange.characterAttributes.fillColor = r; }); }
      } catch (eK) {}
    }
    boya(kunyeG, yaziR);
    var ky = P.kunye_yer;
    if (ky.olcek && ky.olcek !== 1) kunyeG.resize(ky.olcek * 100, ky.olcek * 100, true, true, true, true, ky.olcek * 100, Transformation.TOPLEFT);
    if (ky.dondur) kunyeG.rotate(90);
    kunyeG.position = [S[0] + ky.x * MM, S[1] - ky.y * MM];
  }

  doc.artboards[0].artboardRect = [S[0], S[1], S[2], S[3]];
  if (!P.yalniz_onay) {
    var aiOpt = new IllustratorSaveOptions();
    aiOpt.pdfCompatible = true;
    aiOpt.embedICCProfile = true;
    doc.saveAs(File(P.ai), aiOpt);
    adim("ai_kaydet");
  }

  // 3) Onay PDF'i: ölçüler + künye. Laksız alan onayda gösterilmez (üretim bilgisi); gofre/lokal lak yarı saydam iz
  if (kunyeL) kunyeL.visible = false;
  var izL = doc.layers.add();
  izL.name = "Onay iz";
  // V: onayda gösterilen alan. Montajda müşteriye tek açınım gider: diğer üniteler beyaz maskeyle örtülür
  var V = S, maskeL = null;
  if (P.tek) {
    V = [S[0] + P.tek.kutu[0] * MM, S[1] - P.tek.kutu[1] * MM, S[0] + P.tek.kutu[2] * MM, S[1] - P.tek.kutu[3] * MM];
    maskeL = doc.layers.add();
    maskeL.name = "Onay maske";
    var mcp = maskeL.compoundPathItems.add(), DM = 5000;
    var mdis = mcp.pathItems.add();
    mdis.setEntirePath([[S[0] - DM, S[1] + DM], [S[2] + DM, S[1] + DM], [S[2] + DM, S[3] - DM], [S[0] - DM, S[3] - DM]]);
    mdis.closed = true;
    for (var mp = 0; mp < P.tek.poligonlar.length; mp++) {
      var mpl = P.tek.poligonlar[mp], mnk = [];
      for (var mq = 0; mq < mpl.length; mq++) mnk.push([S[0] + mpl[mq][0] * MM, S[1] - mpl[mq][1] * MM]);
      var mde = mcp.pathItems.add();
      mde.setEntirePath(mnk);
      mde.closed = true;
    }
    for (var mr = 0; mr < mcp.pathItems.length; mr++) {
      var mpi = mcp.pathItems[mr];
      mpi.evenodd = true; mpi.stroked = false; mpi.filled = true; mpi.fillColor = cmyk(0, 0, 0, 0); mpi.fillOverprint = false;
    }
  }
  var onayL = doc.layers.add();
  onayL.name = "Onay";
  // onayda gofre/lokal lak: renkleri bozmasın diye dolgu yerine kesikli iz (Onay katmanında, baskıda yok)
  for (var ik in islemKat) {
    if (ik === "varak") continue;
    if (ik !== "laksiz") {
      var izRenk = cmyk(0, 100, 0, 0), kat = islemKat[ik];
      for (var iz = 0; iz < kat.pageItems.length; iz++) {
        try { islemIz(kat.pageItems[iz].duplicate(izL, ElementPlacement.PLACEATEND), izRenk); } catch (eIz) {}
      }
    }
    islemKat[ik].visible = false;
  }
  var ok = null;
  if (P.ozgun_olcu) {
    olcuL.visible = true;
  } else if (P.olcu_svg) {
    var od = app.open(File(P.olcu_svg));
    var abO = od.artboards[0].artboardRect;
    var og = hepsiniGrupla(od);
    var odx = og.position[0] - abO[0], ody = og.position[1] - abO[1];
    var bosluk = (P.teknik_bosluk_mm || 20) * MM;
    ok = og.duplicate(onayL, ElementPlacement.PLACEATEND);
    app.activeDocument = doc;
    // teknik çizim (bıçak + ölçüler) tasarımın altına
    ok.position = [V[0] - P.olcu_pay_mm * MM + odx, V[3] - T - bosluk + ody];
    od.close(SaveOptions.DONOTSAVECHANGES);
  }
  app.activeDocument = doc;
  var kd = app.open(File(P.kunye_svg));
  var kg = hepsiniGrupla(kd);
  var kk = kg.duplicate(onayL, ElementPlacement.PLACEATEND);
  app.activeDocument = doc;
  var tasGen = V[2] - V[0];
  var hedefGen = Math.max(250 * MM, Math.min(tasGen * 0.62, 420 * MM));
  var oran = hedefGen / kk.width * 100;
  kk.resize(oran, oran, true, true, true, true, oran, Transformation.TOPLEFT);
  var kh = kk.height;
  kk.position = [(V[0] + V[2]) / 2 - kk.width / 2, V[1] + T + 12 * MM + kh];
  kd.close(SaveOptions.DONOTSAVECHANGES);
  app.activeDocument = doc;
  // sınırlar bilinen birkaç nesneden: binlerce iç nesneyi tek tek gezmek çok yavaştı
  var tum = [kk];
  if (kopya && !P.tek) tum.push(kopya);
  if (hazirG && !P.tek) tum.push(hazirG);
  if (ok) tum.push(ok);
  if (makasYazi && !P.tek) tum.push(makasYazi);
  var ts = birlesikSinir(tum);
  ts = [Math.min(ts[0], V[0] - T), Math.max(ts[1], V[1] + T), Math.max(ts[2], V[2] + T), Math.min(ts[3], V[3] - T)];
  var pay = 10 * MM;
  doc.artboards[0].artboardRect = [ts[0] - pay, ts[1] + pay, ts[2] + pay, ts[3] - pay];
  var onayOpt = new PDFSaveOptions();
  onayOpt.pDFPreset = "[Smallest File Size]";
  onayOpt.preserveEditability = false;
  adim("onay_yerlesim");
  doc.saveAs(File(P.onay_pdf), onayOpt);
  adim("onay_pdf");
  var po = new ExportOptionsPNG24();
  var gen = Math.abs(ts[2] - ts[0]) + 2 * pay;
  var olcek = Math.max(10, Math.min(300, 240000 / gen));
  po.horizontalScale = olcek; po.verticalScale = olcek; po.artBoardClipping = true; po.transparency = false;
  doc.exportFile(File(P.onay_png), ExportType.PNG24, po);
  if (P.yalniz_onay) {
    doc.close(SaveOptions.DONOTSAVECHANGES);
    adim("onay_png");
    return J({ tamam: true, uyarilar: uyarilar, sureler: sureler, islem: islemSay, ust_baski: ustBaski || 0 });
  }

  // 4) Baskı PDF'i: künye/ölçü yok, yazılar eğriye çevrili, 3 mm taşma, kesim işaretleri
  onayL.remove();
  izL.remove();
  if (maskeL) maskeL.remove();
  olcuL.visible = false;
  for (var ik2 in islemKat) { islemKat[ik2].visible = true; islemKat[ik2].opacity = 100; }
  doc.artboards[0].artboardRect = [S[0], S[1], S[2], S[3]];
  if (kunyeL) {
    kunyeL.visible = true;
    if (P.kunye_yer.disarida) {
      // künye bıçak kutusunun dışında: baskı alanını onu da kapsayacak kadar genişlet
      var kb = kunyeG.visibleBounds, kp = 3 * MM;
      doc.artboards[0].artboardRect = [Math.min(S[0], kb[0] - kp), Math.max(S[1], kb[1] + kp), Math.max(S[2], kb[2] + kp), Math.min(S[3], kb[3] - kp)];
    }
  }
  var dMetin = doc.textFrames;
  for (var tf = dMetin.length - 1; tf >= 0; tf--) {
    try { if (dMetin[tf].layer.visible) dMetin[tf].createOutline(); } catch (e) {}
  }
  var bo = new PDFSaveOptions();
  bo.pDFPreset = "[PDF/X-4:2008]";
  bo.preserveEditability = false;
  bo.bleedLink = false;
  var BT = P.tasma_pt || 9;           // Illustrator taşmayı tam puntoya yuvarlar
  bo.bleedOffsetRect = [BT, BT, BT, BT];
  bo.trimMarks = true;
  bo.registrationMarks = true;
  bo.colorBars = true;
  bo.pageInformation = true;
  adim("onay_png_ve_yazi");
  doc.saveAs(File(P.baski_pdf), bo);
  adim("baski_pdf");
  for (var ik3 in islemKat) { if (ik3 !== "varak") islemKat[ik3].opacity = 35; }   // önizlemede altı görünsün (PDF'te %100)
  var bp = new ExportOptionsPNG24();
  var bgen = Math.abs(S[2] - S[0]);
  var bol = Math.max(10, Math.min(300, 200000 / bgen));
  bp.horizontalScale = bol; bp.verticalScale = bol; bp.artBoardClipping = true; bp.transparency = false;
  doc.exportFile(File(P.baski_png), ExportType.PNG24, bp);
  doc.close(SaveOptions.DONOTSAVECHANGES);
  adim("baski_png");
  return J({ tamam: true, uyarilar: uyarilar, sureler: sureler, islem: islemSay, ust_baski: ustBaski || 0 });
})();
