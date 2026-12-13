// Bıçak izi dosyasını açar, çizgilerin geometrisini ve renklerini döndürür, önizleme PNG'si çıkarır.
// P = { src, png }
(function () {
  var doc = app.open(File(P.src));
  try {
    var yollar = [];
    var n = doc.pathItems.length;
    for (var i = 0; i < n; i++) {
      var p = doc.pathItems[i];
      if (p.guides || p.clipping) continue;
      var gizli = false;
      try { gizli = p.hidden || !p.layer.visible; } catch (e) {}
      var nok = [];
      var pp = p.pathPoints;
      for (var j = 0; j < pp.length; j++) {
        var a = pp[j].anchor, l = pp[j].leftDirection, r = pp[j].rightDirection;
        nok.push([a[0], a[1], l[0], l[1], r[0], r[1]]);
      }
      yollar.push({
        r: p.stroked ? renkAnahtari(p.strokeColor) : ("dolgu:" + (p.filled ? renkAnahtari(p.fillColor) : "yok")),
        h: p.stroked ? renkHex(p.strokeColor) : (p.filled ? renkHex(p.fillColor) : "#999999"),
        c: p.stroked,
        d: p.stroked && p.strokeDashes && p.strokeDashes.length > 0,
        w: p.stroked ? p.strokeWidth : 0,
        k: p.closed,
        g: gizli,
        p: nok
      });
    }
    var yazilar = [];
    for (var t = 0; t < doc.textFrames.length && t < 80; t++) {
      try { yazilar.push(doc.textFrames[t].contents); } catch (e) {}
    }
    if (P.png) {
      var po = new ExportOptionsPNG24();
      var ab = doc.artboards[0].artboardRect;
      var gen = Math.abs(ab[2] - ab[0]);
      var olcek = Math.max(10, Math.min(300, 220000 / Math.max(gen, 1) / 1.0));
      po.horizontalScale = olcek; po.verticalScale = olcek;
      po.artBoardClipping = true; po.transparency = false;
      doc.exportFile(File(P.png), ExportType.PNG24, po);
    }
    return J({ yollar: yollar, yazilar: yazilar, artboard: doc.artboards[0].artboardRect });
  } finally {
    doc.close(SaveOptions.DONOTSAVECHANGES);
  }
})();
