// Illustrator'ın kullanabildiği fontları döndürür: [PostScript adı, aile, stil]
(function () {
  var l = [];
  for (var i = 0; i < app.textFonts.length; i++) {
    var f = app.textFonts[i];
    try { l.push([f.name, f.family, f.style]); } catch (e) {}
  }
  return J(l);
})();
