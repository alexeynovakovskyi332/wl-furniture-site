/* WL Furniture — інтерактив сайту */
(function () {
  var dl = window.dataLayer = window.dataLayer || [];
  function track(ev, extra) { var o = { event: ev, page_path: location.pathname }; for (var k in extra || {}) o[k] = extra[k]; dl.push(o); }

  // шапка при прокрутці
  var header = document.querySelector('[data-header]');
  var onScroll = function () { if (header) header.classList.toggle('scrolled', window.scrollY > 10); };
  window.addEventListener('scroll', onScroll, { passive: true }); onScroll();

  // мобільне меню
  var burger = document.querySelector('[data-burger]'), mnav = document.querySelector('[data-mobile-nav]');
  if (burger && mnav) burger.addEventListener('click', function () {
    var open = mnav.hidden; mnav.hidden = !open; burger.setAttribute('aria-expanded', String(open));
  });

  // події аналітики
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-track]'); if (t) track(t.getAttribute('data-track'));
  });

  // модальна форма
  var modal = document.querySelector('[data-modal]');
  document.querySelectorAll('[data-open-form]').forEach(function (b) {
    b.addEventListener('click', function () {
      if (!modal || !modal.showModal) { location.hash = 'zayavka'; return; }
      var ctx = b.getAttribute('data-ctx'); var sel = modal.querySelector('select[name=what]');
      if (ctx && sel) { var lbl = { kukhni: 'Кухні', shafy: 'Шафи', garderobni: 'Гардеробні', vitalni: 'Вітальні', spalni: 'Спальні', tumby: 'Тумби', fasady: 'Меблеві фасади', indyvidualni: 'Індивідуальні меблі' }[ctx]; if (lbl) sel.value = lbl; }
      modal.showModal(); track('open_form');
    });
  });
  document.querySelectorAll('[data-close-form]').forEach(function (b) { b.addEventListener('click', function () { modal.close(); }); });
  if (modal) modal.addEventListener('click', function (e) { if (e.target === modal) modal.close(); });

  // відправка форми
  document.querySelectorAll('[data-lead-form]').forEach(function (f) {
    var pg = f.querySelector('input[name=page]'); if (pg) pg.value = location.pathname;
    f.addEventListener('submit', function (e) {
      track('form_submit', { form_what: (f.querySelector('select[name=what]') || {}).value || '' });
      if (f.hasAttribute('data-preview')) { e.preventDefault(); location.href = f.getAttribute('data-thanks'); }
    });
  });

  // фільтр портфоліо
  var grid = document.querySelector('[data-grid]');
  document.querySelectorAll('[data-filter]').forEach(function (b) {
    b.addEventListener('click', function () {
      var k = b.getAttribute('data-filter');
      document.querySelectorAll('[data-filter]').forEach(function (x) { var on = x === b; x.classList.toggle('is-active', on); x.setAttribute('aria-pressed', String(on)); });
      grid.querySelectorAll('.project-card').forEach(function (c) { c.hidden = !(k === 'all' || (' ' + c.getAttribute('data-cats') + ' ').indexOf(' ' + k + ' ') > -1); });
    });
  });

  // лайтбокс галереї
  var lb = document.querySelector('[data-lightbox]'), gal = document.querySelector('[data-gallery]');
  if (lb && gal) {
    var items = Array.prototype.slice.call(gal.querySelectorAll('[data-lb]')), i = 0;
    var img = lb.querySelector('[data-lb-img]'), cnt = lb.querySelector('[data-lb-count]');
    var show = function (n) { i = (n + items.length) % items.length; img.src = items[i].getAttribute('href'); img.alt = items[i].querySelector('img').alt; cnt.textContent = (i + 1) + ' / ' + items.length; };
    var open = function (n) { show(n); lb.hidden = false; document.body.style.overflow = 'hidden'; track('view_project_photo'); };
    var close = function () { lb.hidden = true; document.body.style.overflow = ''; };
    items.forEach(function (a, n) { a.addEventListener('click', function (e) { e.preventDefault(); open(n); }); });
    lb.querySelector('[data-lb-close]').addEventListener('click', close);
    lb.querySelector('[data-lb-prev]').addEventListener('click', function () { show(i - 1); });
    lb.querySelector('[data-lb-next]').addEventListener('click', function () { show(i + 1); });
    lb.addEventListener('click', function (e) { if (e.target === lb) close(); });
    document.addEventListener('keydown', function (e) { if (lb.hidden) return; if (e.key === 'Escape') close(); if (e.key === 'ArrowLeft') show(i - 1); if (e.key === 'ArrowRight') show(i + 1); });
    var sx = 0; lb.addEventListener('touchstart', function (e) { sx = e.touches[0].clientX; }, { passive: true });
    lb.addEventListener('touchend', function (e) { var dx = e.changedTouches[0].clientX - sx; if (Math.abs(dx) > 40) show(i + (dx < 0 ? 1 : -1)); });
  }
  if (/\/portfolio\/[^/]+\//.test(location.pathname)) track('view_project');

  // відео запускається само, коли доходить до екрана (без звуку; звук — у контролах)
  var avs = document.querySelectorAll('video[data-autoview]');
  if (avs.length && 'IntersectionObserver' in window) {
    var vio = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        var v = en.target;
        if (en.isIntersecting) { if (!v.dataset.userPaused) { var pr = v.play(); if (pr && pr.catch) pr.catch(function () {}); } }
        else if (!v.paused) { v.dataset.autoPause = '1'; v.pause(); }
      });
    }, { threshold: 0.5 });
    avs.forEach(function (v) {
      v.addEventListener('pause', function () { if (v.dataset.autoPause) { delete v.dataset.autoPause; } else if (!v.ended) { v.dataset.userPaused = '1'; } });
      v.addEventListener('play', function () { delete v.dataset.userPaused; });
      vio.observe(v);
    });
  }

  // підсвічування пункту меню за секцією на екрані (головна)
  var spies = document.querySelectorAll('[data-spy]');
  if (spies.length && 'IntersectionObserver' in window) {
    var navLinks = document.querySelectorAll('[data-nav]'), visible = {}, curKey = null;
    var navUl = document.querySelector('.main-nav > ul'), ind = null;
    if (navUl) { ind = document.createElement('span'); ind.className = 'nav-indicator'; ind.setAttribute('aria-hidden', 'true'); navUl.appendChild(ind); }
    var place = function () {
      if (!ind) return;
      var a = curKey && navUl.querySelector(':scope > li > a[data-nav="' + curKey + '"]');
      if (!a) { ind.style.opacity = '0'; return; }
      var u = navUl.getBoundingClientRect(), r = a.getBoundingClientRect();
      ind.style.top = (r.bottom - u.top - 1) + 'px';
      ind.style.width = r.width + 'px';
      ind.style.transform = 'translateX(' + (r.left - u.left) + 'px)';
      ind.style.opacity = '1';
    };
    var setActive = function (key) {
      curKey = key;
      navLinks.forEach(function (a) { a.classList.toggle('is-active', a.getAttribute('data-nav') === key); });
      place();
    };
    window.addEventListener('resize', place);
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { visible[en.target.getAttribute('data-spy') + '|' + Array.prototype.indexOf.call(spies, en.target)] = en.isIntersecting; });
      var cur = null;
      spies.forEach(function (s, n) { if (visible[s.getAttribute('data-spy') + '|' + n]) cur = s.getAttribute('data-spy'); });
      setActive(cur);
    }, { rootMargin: '-40% 0px -55% 0px' });
    spies.forEach(function (s) { io.observe(s); });
  }
})();
