// Bitmap logoyu Illustrator Image Trace ile vektöre çevirir; SVG ve önizleme PNG kaydeder.
// P = { src, svg, png, renk (en çok renk sayısı), mod: "renk" | "siyah", aslina: 0..100 }
(function () {
  var doc = app.documents.add(DocumentColorSpace.RGB, 1000, 1000);
  try {
    var pi = doc.placedItems.add();
    pi.file = File(P.src);
    pi.embed();
    var ras = doc.rasterItems[0];
    var t = ras.trace();
    var o = t.tracing.tracingOptions;
    if (P.mod === "siyah") {
      o.tracingMode = TracingModeType.TRACINGMODEBLACKANDWHITE;
      o.threshold = 128;
    } else {
      o.tracingMode = TracingModeType.TRACINGMODECOLOR;
      o.tracingColorTypeValue = TracingColorType.TRACINGLIMITEDCOLOR;
      o.colorFidelity = 100;
      o.colors = Math.max(2, Math.min(30, P.renk || 6));
    }
    o.ignoreWhite = true;
    o.fills = true;
    o.strokes = false;
    o.pathFidelity = P.aslina || 90;
    o.cornerFidelity = 75;
    o.noiseFidelity = 4;
    o.tracingMethod = TracingMethodType.TRACINGMETHODABUTTING;
    o.snapCurveToLines = false;
    app.redraw();
    var g = t.tracing.expandTracing();
    var b = g.geometricBounds;
    doc.artboards[0].artboardRect = [b[0], b[1], b[2], b[3]];
    var renkler = {};
    for (var i = 0; i < doc.pathItems.length; i++) {
      var p = doc.pathItems[i];
      if (p.filled) renkler[renkHex(p.fillColor)] = (renkler[renkHex(p.fillColor)] || 0) + 1;
    }
    var so = new ExportOptionsSVG();
    so.coordinatePrecision = 3;
    so.documentEncoding = SVGDocumentEncoding.UTF8;
    so.embedRasterImages = true;
    so.cssProperties = SVGCSSPropertyLocation.PRESENTATIONATTRIBUTES;
    doc.exportFile(File(P.svg), ExportType.SVG, so);
    var po = new ExportOptionsPNG24();
    var gen = Math.abs(b[2] - b[0]);
    var olcek = Math.max(10, Math.min(400, 80000 / Math.max(gen, 1)));
    po.horizontalScale = olcek; po.verticalScale = olcek; po.artBoardClipping = true; po.transparency = true;
    doc.exportFile(File(P.png), ExportType.PNG24, po);
    var rl = [];
    for (var k in renkler) if (renkler.hasOwnProperty(k)) rl.push(k);
    return J({ yol_sayisi: doc.pathItems.length, renkler: rl, genislik_pt: gen, yukseklik_pt: Math.abs(b[1] - b[3]) });
  } finally {
    doc.close(SaveOptions.DONOTSAVECHANGES);
  }
})();
