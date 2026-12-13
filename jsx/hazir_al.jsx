// Müşterinin hazır tasarımını okur: içindeki bıçağı ayrı .ai'ye çıkarır, bıçak/notları ayıklar, önizleme PNG'si,
// kullanılan plakalar ve eksik fontlar.
// P = { src, bicak_ai, png, pay_pt, bicak_pt:[gen, yuk]|null, px_mm }
(function () {
  var doc = app.open(File(P.src));
  try {
    app.activeDocument = doc;
    var ay = hzAyikla(doc);
    var yollar = ay.kesim.concat(ay.pilyaj);
    var R = yollar.length ? hzBicakSinir(yollar) : null;
    var sonuc = { kalip: !!R, bicak_spot: ay.bicakSpot, not_spot: ay.notSpot, kesim: ay.kesim.length, pilyaj: ay.pilyaj.length };

    // 1) bıçak çizgilerini ayrı belgeye kopyala (KESIM / PİLYAJ spot): işin bıçak izi bu olur
    if (R) {
      var bd = app.documents.add(DocumentColorSpace.CMYK, Math.max(100, R[2] - R[0] + 40), Math.max(100, R[1] - R[3] + 40));
      var kS = spotBul(bd, "KESIM", 0, 100, 0, 0), pS = spotBul(bd, "PILYAJ", 0, 100, 0, 0);
      var hedefL = bd.layers[0];
      app.activeDocument = doc;
      var kopyalar = [];
      for (var i = 0; i < yollar.length; i++) {
        try { kopyalar.push([yollar[i].duplicate(hedefL, ElementPlacement.PLACEATEND), i < ay.kesim.length]); } catch (e) {}
      }
      app.activeDocument = bd;
      for (var j = 0; j < kopyalar.length; j++) {
        var k = kopyalar[j][0];
        k.filled = false; k.stroked = true;
        k.strokeColor = kopyalar[j][1] ? kS : pS;
        if (!kopyalar[j][1] && !(k.strokeDashes && k.strokeDashes.length)) k.strokeDashes = [6, 3];
        if (kopyalar[j][1]) k.strokeDashes = [];
      }
      try {
        var tumB = null, pi = hedefL.pathItems;
        for (var b = 0; b < pi.length; b++) {
          var g = pi[b].visibleBounds;
          tumB = tumB ? [Math.min(tumB[0], g[0]), Math.max(tumB[1], g[1]), Math.max(tumB[2], g[2]), Math.min(tumB[3], g[3])] : g;
        }
        if (tumB) bd.artboards[0].artboardRect = [tumB[0] - 20, tumB[1] + 20, tumB[2] + 20, tumB[3] - 20];
      } catch (eA) {}
      var so = new IllustratorSaveOptions();
      so.pdfCompatible = true;
      bd.saveAs(File(P.bicak_ai), so);
      bd.close(SaveOptions.DONOTSAVECHANGES);
      app.activeDocument = doc;
      sonuc.bicak_sinir = R;
    }

    // 2) baskıya girmeyenleri at, kalan tasarımı grupla
    var tg = hzTemizleGrupla(doc, ay);
    sonuc.silinen = tg.silinen;
    if (!tg.grup) return J({ hata: "Dosyada bıçak dışında basılacak bir şey bulunamadı." });
    var vb = tg.grup.visibleBounds;
    sonuc.icerik = vb;

    // 3) önizleme alanı: bıçak varsa bıçak + pay; yoksa içeriğin kendisi (bıçağın ortasına oturtulacak)
    var pay = P.pay_pt || 17;
    var alan = R ? [R[0] - pay, R[1] + pay, R[2] + pay, R[3] - pay] : [vb[0], vb[1], vb[2], vb[3]];
    sonuc.alan = alan;
    doc.artboards[0].artboardRect = alan;
    var po = new ExportOptionsPNG24();
    var gen = Math.abs(alan[2] - alan[0]);
    var olcek = Math.max(20, Math.min(700, (P.px_mm || 8) * 25.4 / 72 * 100));
    if (gen * olcek / 100 > 6000) olcek = 6000 * 100 / gen;
    po.horizontalScale = olcek; po.verticalScale = olcek; po.artBoardClipping = true; po.transparency = false;
    doc.exportFile(File(P.png), ExportType.PNG24, po);

    // 4) plakalar: kullanılan spotlar (aynı renk seçimiyle) + CMYK kanalları (ilk 2500 yol, metin, foto)
    var spotlar = [], kanal = {}, tum = false;
    for (var s = 0; s < doc.spots.length; s++) {
      var sp = doc.spots[s], ad = "";
      try { ad = sp.name; } catch (eS) { continue; }
      if (ad === "[Registration]" || ad === "[Kayıt]" || ad === "[Passermarken]" || hzSinif(ad)) continue;
      var renk = hzSpot(sp);
      if (!hzAyniRenk(doc, renk, false).length && !hzAyniRenk(doc, renk, true).length) continue;
      var c = sp.color;
      if (sp.colorType !== ColorModel.SPOT) {
        // "global" CMYK örneği: ayrı plaka değil, CMYK kanallarına sayılır
        if (c.typename === "CMYKColor") {
          if (c.cyan > 0.5) kanal.C = 1; if (c.magenta > 0.5) kanal.M = 1; if (c.yellow > 0.5) kanal.Y = 1; if (c.black > 0.5) kanal.K = 1;
        } else tum = true;
        continue;
      }
      var o = { ad: ad, hex: renkHexIll(renk) };
      if (c.typename === "CMYKColor") { o.c = c.cyan; o.m = c.magenta; o.y = c.yellow; o.k = c.black; }
      spotlar.push(o);
    }
    function bak(col) {
      if (!col) return;
      var t = col.typename;
      if (t === "CMYKColor") {
        if (col.cyan > 0.5) kanal.C = 1; if (col.magenta > 0.5) kanal.M = 1; if (col.yellow > 0.5) kanal.Y = 1; if (col.black > 0.5) kanal.K = 1;
      } else if (t === "GrayColor") { if (col.gray > 0.5) kanal.K = 1; }
      else if (t === "RGBColor" || t === "GradientColor" || t === "LabColor") tum = true;
    }
    var foto = doc.rasterItems.length + doc.placedItems.length;
    if (foto) tum = true;
    var yp = doc.pathItems, yn = Math.min(yp.length, 2500);
    for (var y = 0; y < yn && !tum; y++) {
      try { var p = yp[y]; if (p.filled) bak(p.fillColor); if (p.stroked) bak(p.strokeColor); } catch (eY) {}
      if (kanal.C && kanal.M && kanal.Y && kanal.K) break;
    }
    var tf = doc.textFrames, fontlar = {}, eksik = [];
    for (var t = 0; t < tf.length && t < 400; t++) {
      try {
        if (!tum) bak(tekrarla(function () { return tf[t].textRange.characterAttributes.fillColor; }));
        var fa = tekrarla(function () { return tf[t].textRange.characterAttributes.textFont.name; });
        if (!fontlar[fa]) {
          fontlar[fa] = 1;
          try { app.textFonts.getByName(fa); } catch (eF) { eksik.push(fa); }
        }
      } catch (eT) {}
    }
    sonuc.beyaz_ustbaski = beyazUstBaski(doc, false, 6000, 15);
    sonuc.kanallar = tum ? "CMYK" : ((kanal.C ? "C" : "") + (kanal.M ? "M" : "") + (kanal.Y ? "Y" : "") + (kanal.K ? "K" : ""));
    sonuc.spotlar = spotlar;
    sonuc.foto = foto;
    sonuc.yazi = tf.length;
    sonuc.eksik_font = eksik;
    sonuc.rgb = doc.documentColorSpace === DocumentColorSpace.RGB;
    return J(sonuc);
  } finally {
    try { doc.close(SaveOptions.DONOTSAVECHANGES); } catch (eK) {}
  }
})();
