// Vektörel dosyayı (ai/eps/pdf/svg) açar; SVG ve önizleme PNG'si kaydeder.
// P = { src, svg, png }
(function () {
  var doc = app.open(File(P.src));
  try {
    var b = doc.visibleBounds;
    var ab = doc.artboards[0].artboardRect;
    // içerik çizim alanından küçükse çizim alanını içeriğe daralt
    if (doc.pageItems.length) doc.artboards[0].artboardRect = [b[0], b[1], b[2], b[3]];
    var so = new ExportOptionsSVG();
    so.coordinatePrecision = 3;
    so.documentEncoding = SVGDocumentEncoding.UTF8;
    so.embedRasterImages = true;
    so.cssProperties = SVGCSSPropertyLocation.PRESENTATIONATTRIBUTES;
    so.fontType = SVGFontType.OUTLINEFONT;
    doc.exportFile(File(P.svg), ExportType.SVG, so);
    var po = new ExportOptionsPNG24();
    var gen = Math.abs(b[2] - b[0]);
    var olcek = Math.max(10, Math.min(400, 80000 / Math.max(gen, 1)));
    po.horizontalScale = olcek; po.verticalScale = olcek; po.artBoardClipping = true; po.transparency = true;
    doc.exportFile(File(P.png), ExportType.PNG24, po);
    var renkler = {}, rl = [];
    function ekle(c) {
      var a = renkAnahtari(c);
      if (a === "yok" || renkler[a]) return;
      renkler[a] = 1;
      var src = c.typename === "SpotColor" ? c.spot.color : c;
      var o = { anahtar: a, ad: c.typename === "SpotColor" ? c.spot.name : "", hex: renkHexIll(c) };
      if (src.typename === "CMYKColor") { o.c = src.cyan; o.m = src.magenta; o.y = src.yellow; o.k = src.black; }
      rl.push(o);
    }
    for (var i = 0; i < doc.pathItems.length && i < 5000; i++) {
      var p = doc.pathItems[i];
      if (p.filled) ekle(p.fillColor);
      if (p.stroked) ekle(p.strokeColor);
    }
    return J({ genislik_pt: gen, yukseklik_pt: Math.abs(b[1] - b[3]), raster: doc.rasterItems.length + doc.placedItems.length, yol: doc.pathItems.length, renkler: rl.slice(0, 40) });
  } finally {
    doc.close(SaveOptions.DONOTSAVECHANGES);
  }
})();
