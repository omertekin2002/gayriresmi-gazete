/* Atıf kopyalama: her biçimin yanındaki düğme metni ve «resmî değildir» dipnotunu panoya kopyalar.
   JavaScript yoksa bütün biçimler <details> içinde görünür ve elle seçilebilir. */
(function () {
  'use strict';
  function kopyala(metin, dugme) {
    function bitti(ok) {
      var eski = dugme.getAttribute('data-ad') || dugme.textContent;
      dugme.setAttribute('data-ad', eski);
      dugme.textContent = ok ? 'Kopyalandı' : 'Kopyalanamadı';
      setTimeout(function () { dugme.textContent = eski; }, 1600);
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(metin).then(function () { bitti(true); }, function () { bitti(yedek()); });
    } else bitti(yedek());
    function yedek() {
      var t = document.createElement('textarea');
      t.value = metin; t.setAttribute('readonly', ''); t.style.position = 'fixed'; t.style.opacity = '0';
      document.body.appendChild(t); t.select();
      var ok = false;
      try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
      document.body.removeChild(t);
      return ok;
    }
  }
  var dugmeler = document.querySelectorAll('button.kopyala');
  for (var i = 0; i < dugmeler.length; i++) {
    dugmeler[i].hidden = false;
    dugmeler[i].addEventListener('click', function (e) {
      var d = e.currentTarget, satir = d.closest('[data-bicim]'), kod = d.parentNode.querySelector('code'), kap = d.closest('details');
      kopyala(kod.textContent + '\n' + (kap ? kap.getAttribute('data-dipnot') : ''), d);
      try { localStorage.setItem('rg-atif', satir.getAttribute('data-bicim') || ''); } catch (err) { /* depolama kapalı olabilir */ }
    });
  }
  // son kullanılan biçimi öne çıkar
  try {
    var son = localStorage.getItem('rg-atif');
    if (son) {
      var s = document.querySelectorAll('[data-bicim="' + son.replace(/[^a-z]/g, '') + '"]');
      for (var j = 0; j < s.length; j++) s[j].classList.add('son-secilen');
    }
  } catch (err) { /* yok */ }
})();
