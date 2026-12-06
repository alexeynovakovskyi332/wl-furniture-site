/* Предпросмотр в адмінці: сторінки в дизайні сайту (ті самі стилі та розмітка, що й на сайті). */
(function () {
  if (!window.CMS) return;
  CMS.registerPreviewStyle("https://fonts.googleapis.com/css2?family=Bodoni+Moda:opsz,wght@6..96,500;6..96,600&family=Jost:wght@300;400;500&display=swap");
  CMS.registerPreviewStyle("/assets/style.css");
  CMS.registerPreviewStyle("/admin/preview.css");

  var CATS = { kukhni: "Кухні", shafy: "Шафи", garderobni: "Гардеробні", vitalni: "Вітальні", spalni: "Спальні", tumby: "Тумби", fasady: "Меблеві фасади", indyvidualni: "Індивідуальні меблі" };
  var SV = '<svg viewBox="0 0 48 48" width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">';
  var ICONS = {
    factory: SV + '<path d="M4 42V22l9 6v-6l9 6v-6l9 6V10h7v32"/><path d="M2 42h44"/><rect x="9" y="33" width="8" height="9"/><path d="M22 35h4M30 35h4M22 38h4M30 38h4"/><path d="M33 14h3"/></svg>',
    cycle: SV + '<path d="M39 17a17 17 0 0 0-29-3"/><path d="M10 7v7h7"/><path d="M9 31a17 17 0 0 0 29 3"/><path d="M38 41v-7h-7"/><path d="M17 24.5l5 5 9-10"/></svg>',
    homebiz: SV + '<path d="M3 24 14 14l11 10"/><path d="M6 21.5V42h16V21.5"/><rect x="11" y="31" width="6" height="11"/><path d="M28 42V8h16v34"/><path d="M32 13h3M37 13h3M32 19h3M37 19h3M32 25h3M37 25h3M32 31h3M37 31h3"/><rect x="34" y="36" width="4" height="6"/><path d="M1 42h46"/></svg>'
  };

  function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
  function paras(t) { return String(t || "").split(/\n\s*\n/).map(function (x) { return x.trim(); }).filter(Boolean).map(function (x) { return "<p>" + esc(x) + "</p>"; }).join(""); }
  function list(a) { return (a || []).filter(Boolean).map(function (x) { return "<li>" + esc(x) + "</li>"; }).join(""); }
  function faq(items, title) {
    items = (items || []).filter(function (x) { return x && x.q; });
    if (!items.length) return "";
    return '<section class="section"><div class="container narrow"><h2>' + esc(title || "Часті запитання") + '</h2><div class="faq">' +
      items.map(function (x, i) { return '<details' + (i === 0 ? " open" : "") + '><summary>' + esc(x.q) + '</summary><p>' + esc(x.a) + '</p></details>'; }).join("") + "</div></div></section>";
  }
  function bgHead(key, inner) {
    return '<section class="page-head bg-photo"><img class="bg-img" src="/img/bg/' + key + '-s.webp" alt="">' + '<div class="container">' + inner + "</div></section>";
  }
  function note(t) { return '<p class="wl-preview-note">' + esc(t) + "</p>"; }

  function make(render) {
    return createClass({
      render: function () {
        var p = this.props;
        var data = p.entry.get("data");
        var d = data && data.toJS ? data.toJS() : {};
        var asset = function (v) { if (!v) return ""; try { var a = p.getAsset(v); return a ? (a.url || String(a)) : v; } catch (e) { return v; } };
        return h("div", { className: "wl-preview", dangerouslySetInnerHTML: { __html: render(d, asset) } });
      }
    });
  }

  // ---------- Проєкт ----------
  CMS.registerPreviewTemplate("projects", make(function (d, asset) {
    var photos = (d.photos || []).filter(function (x) { return x && x.image; });
    var cover = photos.filter(function (x) { return x.main; })[0] || photos[0];
    var cats = (d.categories || []).map(function (c) { return '<a href="#">' + esc(CATS[c] || c) + "</a>"; }).join(" · ");
    var gal = photos.map(function (x, i) {
      var tags = (x.cats || []).map(function (c) { return CATS[c] || c; }).join(", ");
      return '<span class="g-item"><img src="' + esc(asset(x.image)) + '" alt="">' + (x.main ? '<span class="wl-badge">Головне</span>' : "") + (tags ? '<span class="wl-tags">' + esc(tags) + "</span>" : "") + "</span>";
    }).join("");
    var vids = (d.videos || []).filter(function (v) { return v && v.file; }).map(function (v) {
      return '<div class="vg-item"><video controls muted playsinline preload="metadata" src="' + esc(asset(v.file)) + '"></video></div>';
    }).join("");
    var feats = list(d.features);
    return (d.published === false ? note("Проєкт приховано — на сайті його не буде.") : "") +
      '<section class="page-head"><div class="container"><p class="eyebrow">' + esc(d.place) + "</p><h1>" + esc(d.title || "Назва проєкту") + '</h1><p class="lead">' + esc(d.lead) + "</p></div></section>" +
      (cover ? '<section class="project-hero container"><img src="' + esc(asset(cover.image)) + '" alt=""></section>' : "") +
      '<section class="section"><div class="container split"><div class="prose">' + paras(d.text) + (cats ? '<p class="muted">Категорії: ' + cats + "</p>" : "") + "</div>" +
      '<div class="facts">' + (feats ? '<h2 class="h3">Особливості проєкту</h2><ul class="ticks">' + feats + "</ul>" : "") + '<button class="btn btn-dark" type="button">Хочу схожий проєкт</button></div></div></section>' +
      (gal ? '<section class="section tight"><div class="container"><h2 class="section-title">Фото</h2><div class="gallery">' + gal + "</div></div></section>" : "") +
      (vids ? '<section class="section tight"><div class="container"><h2 class="section-title">Відео</h2><div class="video-grid">' + vids + "</div></div></section>" : "");
  }));

  // ---------- Категорія ----------
  CMS.registerPreviewTemplate("categories", make(function (d, asset) {
    return '<section class="page-head with-img"><div class="container ph-grid"><div><h1>' + esc(d.h1) + '</h1><p class="lead">' + esc(d.intro) + "</p>" +
      '<div class="hero-cta"><button class="btn btn-dark" type="button">Розрахувати вартість</button><a class="btn btn-outline" href="#">Фото робіт</a></div></div>' +
      '<div class="ph-img">' + (d.cover ? '<img src="' + esc(asset(d.cover)) + '" alt="">' : "") + "</div></div></section>" +
      '<section class="section"><div class="container"><h2 class="section-title">Фото наших робіт</h2>' + note("Тут буде галерея: фото з проєктів, у яких позначено «" + (d.name || "") + "».") + "</div></section>" +
      '<section class="section alt"><div class="container split"><div><h2 class="section-title">Що виготовляємо</h2><ul class="ticks">' + list(d.kinds) + "</ul></div>" +
      '<div><h2 class="section-title">Матеріали та фурнітура</h2>' + paras(d.materials) + "</div></div></section>" +
      faq(d.faq) +
      '<section class="section tight"><div class="container"><h2 class="h3">Картка категорії</h2><div class="cat-grid" style="max-width:300px"><span class="cat-card"><span class="cc-img">' +
      (d.cover ? '<img src="' + esc(asset(d.cover)) + '" alt="">' : "") + '</span><span class="cc-name">' + esc(d.name) + '</span><span class="cc-line">' + esc(d.card) + "</span></span></div></div></section>";
  }));

  // ---------- Сторінки ----------
  CMS.registerPreviewTemplate("home", make(function (d) {
    var adv = (d.advantages || []).map(function (a) {
      var m = a.icon && ICONS[a.icon] ? '<span class="adv-icon">' + ICONS[a.icon] + "</span>" : a.mark ? '<span class="adv-num">' + esc(a.mark) + "</span>" : '<span class="adv-line"></span>';
      return "<li>" + m + "<h3>" + esc(a.title) + "</h3><p>" + esc(a.text) + "</p></li>";
    }).join("");
    return '<section class="hero" style="min-height:560px"><picture><img class="hero-img" src="/img/hero.webp" alt=""></picture><div class="hero-shade"></div>' +
      '<div class="container hero-text"><p class="eyebrow light">' + esc(d.eyebrow) + "</p><h1>" + esc(d.h1) + '</h1><p class="lead">' + esc(d.sub) + "</p>" +
      '<div class="hero-cta"><button class="btn btn-light" type="button">Замовити замір</button><a class="btn btn-ghost-light" href="#">Дивитися проєкти</a></div></div></section>' +
      '<section class="section"><div class="container"><h2 class="section-title">' + esc(d.advantages_title) + '</h2><ul class="adv">' + adv + "</ul></div></section>" +
      '<section class="section alt"><div class="container"><div class="section-head"><h2 class="section-title">' + esc(d.cats_title) + "</h2><p>" + esc(d.cats_sub) + "</p></div>" + note("Тут картки категорій.") + "</div></section>" +
      '<section class="section"><div class="container"><div class="section-head"><h2 class="section-title">' + esc(d.projects_title) + "</h2><p>" + esc(d.projects_sub) + "</p></div>" + note("Тут проєкти з позначкою «Показувати на головній».") + "</div></section>" +
      '<section class="section tour"><div class="container tour-grid"><div class="tour-video"><video muted playsinline preload="metadata" src="/video/tour.mp4" poster="/video/tour.webp"></video></div><div><p class="eyebrow">' + esc(d.tour_eyebrow) + "</p><h2>" + esc(d.tour_title) + "</h2>" + paras(d.tour_text) + "</div></div></section>" +
      '<section class="section alt"><div class="container"><div class="section-head"><h2 class="section-title">' + esc(d.steps_title) + "</h2><p>" + esc(d.steps_sub) + "</p></div>" + note("Тут етапи роботи (редагуються у «Спільні блоки»).") + "</div></section>" +
      '<section class="section bg-photo"><img class="bg-img" src="/img/bg/production-s.webp" alt=""><div class="container split"><div><h2 class="section-title">' + esc(d.production_title) + "</h2>" + paras(d.production_text) + "</div>" +
      '<div><h2 class="section-title">' + esc(d.materials_title) + "</h2><p>" + esc(d.materials_sub) + '</p><ul class="chips">' + list(d.materials) + "</ul></div></div></section>" +
      faq(d.faq);
  }));

  function simpleHead(key) {
    return make(function (d) { return bgHead(key, "<h1>" + esc(d.h1) + '</h1><p class="lead">' + esc(d.lead) + "</p>"); });
  }
  CMS.registerPreviewTemplate("catalog", simpleHead("catalog"));
  CMS.registerPreviewTemplate("portfolio", simpleHead("portfolio"));
  CMS.registerPreviewTemplate("contacts", make(function (d) {
    return bgHead("contacts", "<h1>" + esc(d.h1) + '</h1><p class="lead">' + esc(d.lead) + "</p>") +
      '<section class="section tight"><div class="container"><p class="muted">Місто</p><p class="small">' + esc(d.city_note) + '</p><h2 class="h3">' + esc(d.form_title) + "</h2></div></section>";
  }));

  CMS.registerPreviewTemplate("services", make(function (d) {
    var items = (d.items || []).map(function (x, i) { return '<li><span class="step-n">' + (i < 9 ? "0" : "") + (i + 1) + "</span><h3>" + esc(x.title) + "</h3><p>" + esc(x.text) + "</p></li>"; }).join("");
    return bgHead("services", "<h1>" + esc(d.h1) + '</h1><p class="lead">' + esc(d.lead) + "</p>") +
      '<section class="section tight"><div class="container"><ol class="steps big">' + items + "</ol></div></section>" +
      '<section class="section alt"><div class="container split"><div><h2 class="section-title">' + esc(d.delivery_title) + "</h2>" + paras(d.delivery_text) + "</div>" +
      '<div><h2 class="section-title">' + esc(d.terms_title) + "</h2>" + paras(d.terms_text) + "</div></div></section>" + faq(d.faq);
  }));

  CMS.registerPreviewTemplate("about", make(function (d, asset) {
    return bgHead("about", "<h1>" + esc(d.h1) + "</h1>") +
      '<section class="section tight"><div class="container split"><div class="prose">' + paras(d.text) + '</div><div class="about-img">' + (d.image ? '<img src="' + esc(asset(d.image)) + '" alt="">' : "") + "</div></div></section>";
  }));

  CMS.registerPreviewTemplate("common", make(function (d) {
    var steps = (d.steps || []).map(function (x, i) { return '<li><span class="step-n">0' + (i + 1) + "</span><h3>" + esc(x.title) + "</h3><p>" + esc(x.text) + "</p></li>"; }).join("");
    return '<section class="cta-band bg-photo"><img class="bg-img" src="/img/bg/cta-s.webp" alt=""><div class="container"><div><p class="eyebrow">' + esc(d.cta_eyebrow) + "</p><h2>" + esc(d.cta_title) + "</h2><p>" + esc(d.cta_text) + "</p></div></div></section>" +
      '<section class="section"><div class="container"><h2 class="section-title">' + esc(d.steps_title) + '</h2><ol class="steps">' + steps + "</ol></div></section>" +
      '<section class="section alt"><div class="container narrow"><h2 class="section-title">' + esc(d.price_title) + "</h2><p>" + esc(d.price_intro) + '</p><ul class="ticks">' + list(d.price_factors) + "</ul></div></section>" +
      '<section class="section"><div class="container narrow"><h2 class="h3">Вікно «Замовити замір»</h2><p>' + esc(d.modal_text) + '</p><h2 class="h3">Футер</h2>' + paras(d.footer_text) + "</div></section>";
  }));

  CMS.registerPreviewTemplate("thanks", make(function (d) {
    return '<section class="page-head thanks bg-photo"><img class="bg-img" src="/img/bg/thanks-s.webp" alt=""><div class="container narrow"><h1>' + esc(d.h1) + '</h1><p class="lead">' + esc(d.lead) + "</p><p>" + esc(d.text) + "</p></div></section>";
  }));

  CMS.registerPreviewTemplate("privacy", make(function (d) {
    return '<section class="page-head"><div class="container narrow"><h1>Політика конфіденційності</h1></div></section><section class="section tight"><div class="container narrow prose">' +
      (d.sections || []).map(function (s) { return '<h2 class="h3">' + esc(s.title) + "</h2><p>" + esc(s.text) + "</p>"; }).join("") + "</div></section>";
  }));
})();
