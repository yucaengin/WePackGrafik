// SVG'yi açıp PNG'ye çevirir (Claude'a revizyonda mevcut tasarımı göstermek için).
// İstenirse yazıların gerçek sınırlarını da döner (eğriye çevrilmiş kopyadan, mm, bıçak sol üstüne göre): yer kontrolleri için.
// P = { src, png, en_px, pay_mm?, yazilar? }
(function () {
  var doc = app.open(File(P.src));
  try {
    var ab = doc.artboards[0].artboardRect;
    var gen = Math.abs(ab[2] - ab[0]);
    var olcek = Math.max(10, Math.min(400, (P.en_px || 1600) * 100 / Math.max(gen, 1)));
    var po = new ExportOptionsPNG24();
    po.horizontalScale = olcek; po.verticalScale = olcek; po.artBoardClipping = true; po.transparency = false;
    doc.exportFile(File(P.png), ExportType.PNG24, po);
    var yazilar = [];
    if (P.yazilar) {
      var pay = P.pay_mm || 0, ptmm = 25.4 / 72;
      var tf = doc.textFrames, n = Math.min(tf.length, 600);
      var liste = [];
      for (var i = 0; i < n; i++) liste.push(tf[i]);
      for (var j = 0; j < liste.length; j++) {
        var t = liste[j], metin = "";
        try { metin = String(t.contents).replace(/[\r\n]+/g, " ").substring(0, 40); } catch (eM) {}
        if (!metin.replace(/\s/g, "")) continue;
        try {
          var g = t.duplicate().createOutline();
          var vb = g.visibleBounds;
          g.remove();
          yazilar.push({ metin: metin, kutu: [(vb[0] - ab[0]) * ptmm - pay, (ab[1] - vb[1]) * ptmm - pay,
                                              (vb[2] - ab[0]) * ptmm - pay, (ab[1] - vb[3]) * ptmm - pay] });
        } catch (eO) {}
      }
    }
    var islemler = [];
    var IA = P.islem_adlari || [];
    for (var k = 0; k < IA.length; k++) {
      try {
        var o = doc.pageItems.getByName(IA[k]), b = o.visibleBounds, pm = P.pay_mm || 0, pt = 25.4 / 72;
        islemler.push({ ad: IA[k], kutu: [(b[0] - ab[0]) * pt - pm, (ab[1] - b[1]) * pt - pm, (b[2] - ab[0]) * pt - pm, (ab[1] - b[3]) * pt - pm] });
      } catch (eI) {}
    }
    return J({ tamam: true, yazilar: yazilar, islemler: islemler });
  } finally {
    doc.close(SaveOptions.DONOTSAVECHANGES);
  }
})();
