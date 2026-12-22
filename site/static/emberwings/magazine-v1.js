(function () {
  var root = document.querySelector('.ew');
  root.classList.remove('ew-nojs');
  var links = Array.prototype.slice.call(document.querySelectorAll('.ew-nav a[href^="#"]'));
  var heads = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
  function update() {
    var cur = 0;
    for (var i = 0; i < heads.length; i++) {
      if (heads[i] && heads[i].getBoundingClientRect().top < 120) cur = i;
    }
    links.forEach(function (a, i) {
      a.classList.toggle('active', i === cur);
    });
    var art = links[cur].closest('.ew-art');
    document.querySelectorAll('.ew-art').forEach(function (li) { li.classList.toggle('open', li === art); });
    var nav = document.querySelector('.ew-nav'), a = links[cur];
    if (a.offsetTop < nav.scrollTop || a.offsetTop > nav.scrollTop + nav.clientHeight - 40)
      nav.scrollTop = a.offsetTop - 80;
  }
  var t;
  window.addEventListener('scroll', function () { clearTimeout(t); t = setTimeout(update, 60); });
  update();
})();
