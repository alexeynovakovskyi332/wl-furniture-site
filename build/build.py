# -*- coding: utf-8 -*-
"""Генератор статичного сайту WL Furniture.

Тексти, проєкти та налаштування лежать у папці content/ (JSON) і редагуються через адмінку /admin.
Фото та відео — у media/uploads. Зібраний сайт записується в public/.

Запуск:  python3 build/build.py [вихідна папка] [--preview]
--preview: посилання з index.html (для перегляду без сервера).
"""
import os, sys, json, shutil, subprocess, html, glob, hashlib, re, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT = os.path.abspath(args[0]) if args else os.path.join(ROOT, "public")
PREVIEW = "--preview" in sys.argv
CONTENT = os.path.join(ROOT, "content")
CACHE = os.path.join(ROOT, ".cache", "media")
os.makedirs(CACHE, exist_ok=True)
e = html.escape

# ---------------- дані ----------------
def load(rel, default=None):
    p = os.path.join(CONTENT, rel)
    if not os.path.exists(p):
        if default is not None: return default
        raise SystemExit(f"Немає файлу content/{rel}")
    with open(p, encoding="utf-8") as f: return json.load(f)

def paras(text):
    """Текст з адмінки -> список абзаців (розділені порожнім рядком)."""
    if isinstance(text, list): return [t for t in text if t and t.strip()]
    return [re.sub(r"\s*\n\s*", " ", t).strip() for t in re.split(r"\n\s*\n", text or "") if t.strip()]

def qa(lst): return [(x.get("q", ""), x.get("a", "")) for x in (lst or []) if x.get("q")]
def tt(lst): return [(x.get("title", ""), x.get("text", "")) for x in (lst or []) if x.get("title")]

TECH = load("site.json")
CONTACTS = load("settings/contacts.json")
DESIGN = load("settings/design.json")
SITE = dict(TECH); SITE.update(CONTACTS)
SITE["phone"] = "+380" + re.sub(r"\D", "", SITE.get("phone_display", ""))[-9:] if SITE.get("phone_display") else SITE.get("phone", "")
COMMON = load("pages/common.json")
HOME = load("pages/home.json")
PG = {k: load(f"pages/{k}.json") for k in ["catalog", "portfolio", "services", "about", "contacts", "thanks", "privacy"]}

def fill(s):
    return (s or "").replace("{телефон}", SITE.get("phone_display", "")).replace("{графік}", SITE.get("hours", ""))

NAV = [
    ("mebli-na-zamovlennya", "Меблі на замовлення"),
    ("portfolio", "Портфоліо"),
    ("poslugy", "Послуги"),
    ("pro-nas", "Про нас"),
    ("kontakty", "Контакти"),
]
PORTFOLIO_FILTERS = [
    ("all", "Усі"), ("kukhni", "Кухні"), ("shafy", "Шафи та гардеробні"),
    ("spalni", "Спальні"), ("vitalni", "Вітальні"), ("indyvidualni", "Індивідуальні проєкти"),
]
FILTER_MAP = {"kukhni": "kukhni", "shafy": "shafy", "garderobni": "shafy", "spalni": "spalni",
              "vitalni": "vitalni", "tumby": "indyvidualni", "indyvidualni": "indyvidualni"}

CATEGORIES = []
for f in sorted(glob.glob(os.path.join(CONTENT, "categories", "*.json"))):
    c = json.load(open(f, encoding="utf-8"))
    c["slug"] = c.get("slug") or os.path.splitext(os.path.basename(f))[0]
    c["faq"] = qa(c.get("faq")); c["kinds"] = [k for k in c.get("kinds", []) if k]
    CATEGORIES.append(c)
CATEGORIES.sort(key=lambda c: (c.get("order", 99), c["name"]))
CAT = {c["slug"]: c for c in CATEGORIES}

PROJECTS = []
for f in sorted(glob.glob(os.path.join(CONTENT, "projects", "*.json"))):
    p = json.load(open(f, encoding="utf-8"))
    if p.get("published") is False: continue
    p["slug"] = re.sub(r"[^a-z0-9-]+", "-", (p.get("slug") or os.path.splitext(os.path.basename(f))[0]).lower()).strip("-")
    p["cats"] = [c for c in p.get("categories", []) if c in CAT] or ["indyvidualni"]
    p["filter"] = sorted({FILTER_MAP[c] for c in p["cats"] if c in FILTER_MAP}) or ["indyvidualni"]
    p["text"] = paras(p.get("text"))
    p["features"] = [x for x in p.get("features", []) if x]
    p["place"] = p.get("place", ""); p["lead"] = p.get("lead", "")
    if not p.get("photos"):
        print("! Проєкт без фото пропущено:", p.get("title")); continue
    PROJECTS.append(p)
PROJECTS.sort(key=lambda p: (p.get("order", 999), p["title"]))
PRJ = {p["slug"]: p for p in PROJECTS}

# ---------------- медіа ----------------
from PIL import Image, ImageOps
try:
    import pillow_heif; pillow_heif.register_heif_opener()
except Exception:
    pass
try:
    import imageio_ffmpeg; FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = shutil.which("ffmpeg") or "ffmpeg"

def src_path(v):
    """'/media/uploads/x.jpg' -> повний шлях у репозиторії."""
    if not v: return None
    p = os.path.join(ROOT, v.lstrip("/"))
    if not os.path.exists(p):
        print("! Файл не знайдено:", v); return None
    return p

_H = {}
def fhash(p):
    if p not in _H:
        h = hashlib.sha1()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
        _H[p] = h.hexdigest()[:16]
    return _H[p]

def img_out(rel):
    p = os.path.join(OUT, rel); os.makedirs(os.path.dirname(p), exist_ok=True); return p

def cached(src, variant, rel, make):
    """Обробляє файл один раз; результат зберігається в .cache (між збірками на Netlify)."""
    ext = os.path.splitext(rel)[1]
    c = os.path.join(CACHE, f"{fhash(src)}-{variant}{ext}")
    if not os.path.exists(c):
        tmp = c + ".tmp" + ext
        make(src, tmp); os.replace(tmp, c)
    shutil.copyfile(c, img_out(rel))
    return c

def make_webp(src, rel, maxw, q=80):
    def mk(s, d):
        im = ImageOps.exif_transpose(Image.open(s)).convert("RGB")
        im.thumbnail((maxw, maxw * 2), Image.LANCZOS)
        im.save(d, "WEBP", quality=q, method=4)
    c = cached(src, f"w{maxw}q{q}", rel, mk)
    with Image.open(c) as im: return im.size

def make_jpg(src, rel, size):
    def mk(s, d):
        im = ImageOps.exif_transpose(Image.open(s)).convert("RGB")
        ImageOps.fit(im, size, Image.LANCZOS).save(d, "JPEG", quality=82, optimize=True, progressive=True)
    cached(src, f"og{size[0]}x{size[1]}", rel, mk)

def probe(src):
    r = subprocess.run([FFMPEG, "-hide_banner", "-i", src], capture_output=True, text=True)
    info = r.stderr
    m = re.search(r"Video: (\w+).*?, (\d{2,5})x(\d{2,5})", info)
    codec, w, h = (m.group(1), int(m.group(2)), int(m.group(3))) if m else ("", 720, 1280)
    rot = re.search(r"rotat(?:e\s*:\s*|ion of )(-?\d+)", info)
    if rot and abs(int(float(rot.group(1)))) in (90, 270): w, h = h, w
    return codec, w, h, ("Audio:" in info)

def make_video(src, rel, audio=True):
    codec, w, h, has_audio = probe(src)
    simple = src.lower().endswith(".mp4") and codec == "h264" and os.path.getsize(src) < 40e6 and max(w, h) <= 1920 and (audio or not has_audio)
    def mk(s, d):
        if simple:
            shutil.copyfile(s, d); return
        cmd = [FFMPEG, "-y", "-loglevel", "error", "-i", s, "-vf", "scale='if(gt(iw,ih),min(1280,iw),-2)':'if(gt(iw,ih),-2,min(1280,ih))'",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-f", "mp4"]
        cmd += (["-c:a", "aac", "-b:a", "96k"] if audio else ["-an"])
        subprocess.run(cmd + [d], check=True)
    c = cached(src, "v1" if audio else "v1na", rel, mk)
    if not simple: codec, w, h, has_audio = probe(c)
    def mkp(s, d):
        tmp = os.path.join(tempfile.gettempdir(), "wl_poster.jpg")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", "1", "-i", c, "-frames:v", "1", tmp], check=True)
        Image.open(tmp).convert("RGB").save(d, "WEBP", quality=78); os.remove(tmp)
    cached(src, "poster", rel[:-4] + ".webp", mkp)
    return {"src": rel, "poster": rel[:-4] + ".webp", "w": w, "h": h, "audio": has_audio}

def photo(v, rel_base, big=1600):
    s = src_path(v)
    if not s: return None
    w, h = make_webp(s, rel_base + ".webp", big)
    make_webp(s, rel_base + "-s.webp", 720, 76)
    return {"l": rel_base + ".webp", "s": rel_base + "-s.webp", "w": w, "h": h, "src": s}

print("Зображення…")
CAT_GALLERY = {c["slug"]: [] for c in CATEGORIES}
for p in PROJECTS:
    p["images"] = []
    cover = None
    for i, ph in enumerate(p["photos"], 1):
        im = photo(ph.get("image"), f"img/p/{p['slug']}/{i:02d}")
        if not im: continue
        p["images"].append(im)
        if ph.get("main") and cover is None: cover = im
        for c in ph.get("cats") or []:
            if c in CAT_GALLERY: CAT_GALLERY[c].append(im)
    if not p["images"]:
        print("! Проєкт без фото пропущено:", p["title"]); continue
    p["cover_img"] = cover or p["images"][0]
    make_jpg(p["cover_img"]["src"], f"img/og/{p['slug']}.jpg", (1200, 630))
    p["vids"] = []
    for k, v in enumerate(p.get("videos") or [], 1):
        s = src_path(v.get("file") if isinstance(v, dict) else v)
        if s: p["vids"].append(make_video(s, f"video/{p['slug']}-{k:02d}.mp4"))
PROJECTS = [p for p in PROJECTS if p.get("images")]
PRJ = {p["slug"]: p for p in PROJECTS}

for c in CATEGORIES:
    c["cover_img"] = photo(c.get("cover"), f"img/c/{c['slug']}") if c.get("cover") else None
    if not c["cover_img"]:
        c["cover_img"] = (CAT_GALLERY[c["slug"]] or [p["cover_img"] for p in PROJECTS if c["slug"] in p["cats"]] or [PROJECTS[0]["cover_img"]])[0]
    make_jpg(c["cover_img"]["src"], f"img/og/cat-{c['slug']}.jpg", (1200, 630))

hero_src = src_path(DESIGN.get("hero_image"))
HERO = {"l": "img/hero.webp", "s": "img/hero-s.webp"}
make_webp(hero_src, HERO["l"], 2400, 78); make_webp(hero_src, HERO["s"], 1000, 76)
make_jpg(hero_src, "img/og/home.jpg", (1200, 630))
hv = src_path(DESIGN.get("hero_video"))
HERO_VIDEO = make_video(hv, "video/hero-mobile.mp4", audio=False) if hv else None
tv = src_path(DESIGN.get("tour_video"))
TOUR = make_video(tv, "video/tour.mp4") if tv else None

BG = {}
for key in ["catalog", "portfolio", "services", "about", "contacts", "thanks", "cta", "production"]:
    s = src_path(DESIGN.get("bg_" + key))
    if s:
        make_webp(s, f"img/bg/{key}.webp", 2000, 76); make_webp(s, f"img/bg/{key}-s.webp", 900, 74)
        BG[key] = key
def bg_style(depth, name):
    if name in BG: l, sm = "img/bg/" + name + ".webp", "img/bg/" + name + "-s.webp"
    else: l, sm = HERO["l"], HERO["s"]
    return 'data-bg="' + href(depth, l) + '|' + href(depth, sm) + '"'
def pick_bg(name): return name

ABOUT_IMG = photo(PG["about"].get("image"), "img/about") if PG["about"].get("image") else PROJECTS[0]["cover_img"]

# статичні файли: лого, іконки, адмінка
shutil.copytree(os.path.join(ROOT, "static"), OUT, dirs_exist_ok=True)
# вихідні фото/відео теж публікуються: з них адмінка показує мініатюри та предпросмотр
shutil.copytree(os.path.join(ROOT, "media"), os.path.join(OUT, "media"), dirs_exist_ok=True)
for f in ["style.css", "main.js"]:
    shutil.copy(os.path.join(ROOT, "build", "assets", f), img_out("assets/" + f))

# ---------------- допоміжне ----------------
def href(depth, path):
    """path: '' (головна) або 'kontakty/' або 'img/x.webp'"""
    pre = "../" * depth
    if path == "" or path.endswith("/"):
        target = pre + path
        if PREVIEW: target += "index.html"
        return target or "./"
    return pre + path

def abs_url(path): return SITE["url"].rstrip("/") + "/" + path

def cat_path(slug): return f"mebli-na-zamovlennya/{slug}/"
def prj_path(slug): return f"portfolio/{slug}/"

def picture(depth, im, alt, cls="", sizes="(max-width: 720px) 100vw, 50vw", eager=False):
    load = 'fetchpriority="high"' if eager else 'loading="lazy"'
    return (f'<img class="{cls}" src="{href(depth, im["s"])}" srcset="{href(depth, im["s"])} 720w, {href(depth, im["l"])} 1600w" '
            f'sizes="{sizes}" alt="{e(alt)}" width="{im["w"]}" height="{im["h"]}" decoding="async" {load}>')

ICON = {
    "phone": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/></svg>',
    "ig": '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="1.8"/><circle cx="17.5" cy="6.5" r="1.1"/></svg>',
    "arrow": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7h18M3 12h18M3 17h18" stroke="currentColor" stroke-width="1.6"/></svg>',
    "close": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5l14 14M19 5L5 19" stroke="currentColor" stroke-width="1.6"/></svg>',
    "play": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>',
}

GTM_HEAD = ""
GTM_BODY = ""
if SITE["gtm_id"]:
    g = SITE["gtm_id"]
    GTM_HEAD = f"<script>(function(w,d,s,l,i){{w[l]=w[l]||[];w[l].push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});var f=d.getElementsByTagName(s)[0],j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);}})(window,document,'script','dataLayer','{g}');</script>"
    GTM_BODY = f'<noscript><iframe src="https://www.googletagmanager.com/ns.html?id={g}" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>'

ORG_LD = {
    "@context": "https://schema.org", "@type": "FurnitureStore", "@id": abs_url("#org"),
    "name": SITE["name"], "url": abs_url(""), "logo": abs_url("img/wl-furniture-logo.svg"), "image": abs_url("img/og/home.jpg"),
    "telephone": SITE["phone"], "priceRange": "$$",
    "address": {"@type": "PostalAddress", "addressLocality": "Одеса", "addressCountry": "UA"},
    "areaServed": ["Одеса", "Україна"], "openingHours": SITE["hours_schema"], "sameAs": [SITE["instagram"]],
}

def ld(obj): return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>'

def crumbs_ld(items):
    return ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": abs_url(p)} for i, (n, p) in enumerate(items)]})

def faq_ld(faq):
    return ld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})

def breadcrumbs(depth, items):
    parts = [f'<a href="{href(depth, "")}">Головна</a>']
    for n, p in items[:-1]: parts.append(f'<a href="{href(depth, p)}">{e(n)}</a>')
    parts.append(f'<span aria-current="page">{e(items[-1][0])}</span>')
    return '<nav class="crumbs container" aria-label="Навігація">' + '<span class="sep">/</span>'.join(parts) + '</nav>'

# ---------------- макет ----------------
CUR_ATTR = ' aria-current="page"'
def header(depth, current):
    links = []
    for path, name in NAV:
        cur = ' aria-current="page"' if current == path else ""
        if path == "mebli-na-zamovlennya":
            sub = "".join(f'<li><a href="{href(depth, cat_path(c["slug"]))}">{e(c["name"])}</a></li>' for c in CATEGORIES)
            links.append(f'<li class="has-sub"><a href="{href(depth, path + "/")}" data-nav="{path}"{cur}>{e(name)}</a><ul class="sub">{sub}</ul></li>')
        else:
            links.append(f'<li><a href="{href(depth, path + "/")}" data-nav="{path}"{cur}>{e(name)}</a></li>')
    return f'''<a class="skip" href="#main">Перейти до змісту</a>
<header class="site-header" data-header>
  <div class="container header-row">
    <a class="logo" href="{href(depth, "")}" aria-label="WL Furniture — на головну"><img src="{href(depth, "img/wl-furniture-logo.svg")}" alt="WL Furniture" width="132" height="64"></a>
    <nav class="main-nav" aria-label="Головне меню"><ul>{"".join(links)}</ul></nav>
    <div class="header-actions">
      <a class="header-phone" href="tel:{SITE["phone"]}" data-track="click_phone">{ICON["phone"]}<span>{SITE["phone_display"]}</span></a>
      <button class="btn btn-dark btn-sm" type="button" data-open-form>Замовити замір</button>
      <button class="burger" type="button" aria-label="Відкрити меню" aria-expanded="false" data-burger>{ICON["menu"]}</button>
    </div>
  </div>
  <div class="mobile-nav" data-mobile-nav hidden>
    <ul>{"".join(f'<li><a href="{href(depth, p + "/")}" data-nav="{p}"{CUR_ATTR if current == p else ""}>{e(n)}</a></li>' for p, n in NAV)}</ul>
    <a class="btn btn-dark" href="tel:{SITE["phone"]}" data-track="click_phone">{ICON["phone"]} {SITE["phone_display"]}</a>
  </div>
</header>'''

def form_html(depth, ctx="", inline=True):
    opts = "".join(f'<option value="{e(c["name"])}"{" selected" if ctx == c["slug"] else ""}>{e(c["name"])}</option>' for c in CATEGORIES)
    fid = "f-inline" if inline else "f-modal"
    action = SITE["form_endpoint"] or href(depth, "dyakuyemo/")
    return f'''<form class="lead-form" name="zayavka" method="POST" action="{action}" data-netlify="true" data-lead-form{' data-preview' if PREVIEW else ''} data-thanks="{href(depth, "dyakuyemo/")}">
  <input type="hidden" name="form-name" value="zayavka"><input type="hidden" name="page" value="">
  <p class="hp"><label>Не заповнюйте: <input name="bot-field"></label></p>
  <div class="field"><label for="{fid}-name">Ім’я</label><input id="{fid}-name" name="name" autocomplete="name" required placeholder="Ваше ім’я"></div>
  <div class="field"><label for="{fid}-phone">Телефон</label><input id="{fid}-phone" name="phone" type="tel" autocomplete="tel" required placeholder="+380" pattern="[+0-9 ()-]{{9,}}"></div>
  <div class="field"><label for="{fid}-what">Що потрібно</label><select id="{fid}-what" name="what"><option value="">Оберіть</option>{opts}<option value="Інше">Інше</option></select></div>
  <div class="field"><label for="{fid}-for">Для дому чи для бізнесу</label><select id="{fid}-for" name="for"><option>Для дому</option><option>Для бізнесу</option></select></div>
  <div class="field field-wide"><label for="{fid}-msg">Коментар</label><textarea id="{fid}-msg" name="message" rows="3" placeholder="Коротко опишіть, що хочете (необов’язково)"></textarea></div>
  <div class="field field-wide"><label for="{fid}-file">Фото або план приміщення (необов’язково)</label><input id="{fid}-file" name="file" type="file" accept="image/*,.pdf"></div>
  <div class="form-foot field-wide"><button class="btn btn-dark" type="submit">Надіслати заявку</button>
  <p class="small">Натискаючи кнопку, ви погоджуєтесь з <a href="{href(depth, "polityka-konfidentsiinosti/")}">політикою конфіденційності</a>.</p></div>
</form>'''

def cta_band(depth, ctx=""):
    return f'''<section class="cta-band bg-photo" id="zayavka" {bg_style(depth, "cta")}><div class="container cta-grid">
  <div><p class="eyebrow">{e(COMMON.get("cta_eyebrow", ""))}</p><h2>{e(COMMON.get("cta_title", ""))}</h2>
  <p>{e(COMMON.get("cta_text", ""))}</p>
  <p class="cta-contacts">Або телефонуйте: <a href="tel:{SITE["phone"]}" data-track="click_phone">{SITE["phone_display"]}</a><br>{SITE["hours"]} · <a href="{SITE["instagram"]}" target="_blank" rel="noopener" data-track="click_instagram">Instagram {SITE["instagram_handle"]}</a></p></div>
  {form_html(depth, ctx)}
</div></section>'''

def footer(depth):
    cats = "".join(f'<li><a href="{href(depth, cat_path(c["slug"]))}">{e(c["name"])}</a></li>' for c in CATEGORIES)
    nav = "".join(f'<li><a href="{href(depth, p + "/")}">{e(n)}</a></li>' for p, n in NAV)
    return f'''<footer class="site-footer"><div class="container footer-grid">
  <div><img src="{href(depth, "img/wl-furniture-logo-light.svg")}" alt="WL Furniture" width="140" height="68" loading="lazy">
  {"".join(f"<p>{e(x)}</p>" for x in paras(COMMON.get("footer_text")))}</div>
  <div><h3>Меблі</h3><ul>{cats}</ul></div>
  <div><h3>Компанія</h3><ul>{nav}</ul></div>
  <div><h3>Контакти</h3><ul class="contacts">
    <li><a href="tel:{SITE["phone"]}" data-track="click_phone">{SITE["phone_display"]}</a></li>
    <li><a href="{SITE["instagram"]}" target="_blank" rel="noopener" data-track="click_instagram">{ICON["ig"]} {SITE["instagram_handle"]}</a></li>
    <li>{SITE["city"]}</li><li>{SITE["hours"]}</li></ul></div>
</div><div class="container footer-bottom"><span>© WL Furniture</span><a href="{href(depth, "polityka-konfidentsiinosti/")}">Політика конфіденційності</a></div></footer>
<dialog class="modal" data-modal aria-labelledby="modal-title"><div class="modal-box">
  <button class="modal-close" type="button" aria-label="Закрити" data-close-form>{ICON["close"]}</button>
  <h2 id="modal-title">Замовити замір</h2><p>{e(fill(COMMON.get("modal_text", "")))}</p>
  {form_html(depth, inline=False)}
</div></dialog>
<div class="lightbox" data-lightbox hidden><button class="lb-close" type="button" aria-label="Закрити" data-lb-close>{ICON["close"]}</button>
<button class="lb-prev" type="button" aria-label="Попереднє фото" data-lb-prev>‹</button><img alt="" data-lb-img><button class="lb-next" type="button" aria-label="Наступне фото" data-lb-next>›</button><p class="lb-count" data-lb-count></p></div>
<a class="float-call" href="tel:{SITE["phone"]}" aria-label="Зателефонувати" data-track="click_phone">{ICON["phone"]}</a>
<script src="{href(depth, "assets/main.js")}" defer></script>'''

def page(path, title, desc, body, depth, current="", og=None, extra_ld="", robots="index,follow"):
    if SITE.get("demo"): robots = "noindex,nofollow"
    canon = abs_url(path)
    ogimg = abs_url(og or "img/og/home.jpg")
    doc = f'''<!doctype html>
<html lang="uk">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{canon}">
<meta property="og:type" content="website"><meta property="og:locale" content="uk_UA"><meta property="og:site_name" content="WL Furniture">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{canon}"><meta property="og:image" content="{ogimg}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#F6F1E9">
<link rel="icon" href="{href(depth, "favicon.ico")}" sizes="any"><link rel="icon" href="{href(depth, "favicon.svg")}" type="image/svg+xml"><link rel="apple-touch-icon" href="{href(depth, "apple-touch-icon.png")}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bodoni+Moda:opsz,wght@6..96,500;6..96,600&family=Jost:wght@300;400;500&display=swap">
<link rel="stylesheet" href="{href(depth, "assets/style.css")}">
{GTM_HEAD}{extra_ld}
</head>
<body>{GTM_BODY}
{header(depth, current)}
<main id="main">
{body}
</main>
{footer(depth)}
</body>
</html>'''
    import re
    doc = re.sub(r'(<section[^>]*?) data-bg="([^"|]*)\|([^"]*)"([^>]*>)',
                 lambda m: m.group(1) + m.group(4) + f'<img class="bg-img" src="{m.group(3)}" srcset="{m.group(3)} 900w, {m.group(2)} 2000w" sizes="100vw" alt="" aria-hidden="true" loading="lazy" decoding="async">', doc)
    dst = os.path.join(OUT, path if path.endswith(".html") else path + "index.html")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, "w", encoding="utf-8") as f: f.write(doc)
    if not path.endswith(".html") and (robots.startswith("index") or SITE.get("demo")) and path not in ("dyakuyemo/", "polityka-konfidentsiinosti/"): SITEMAP.append(path)

SITEMAP = []

def project_card(depth, p, sizes="(max-width: 720px) 100vw, 33vw"):
    cats = " ".join(p["filter"])
    return f'''<a class="project-card" href="{href(depth, prj_path(p["slug"]))}" data-cats="{cats}">
  <span class="pc-img">{picture(depth, p["cover_img"], p["title"], sizes=sizes)}</span>
  <span class="pc-meta"><span class="pc-title">{e(p["title"])}</span><span class="pc-place">{e(p["place"])}</span></span></a>'''

def steps_html():
    return '<ol class="steps">' + "".join(f'<li><span class="step-n">{i:02d}</span><h3>{e(t)}</h3><p>{e(d)}</p></li>' for i, (t, d) in enumerate(tt(COMMON["steps"]), 1)) + '</ol>'

def faq_html(faq, title=None):
    title = title or COMMON.get("faq_title") or "Часті запитання"
    if not faq: return ""
    items = "".join(f'<details><summary>{e(q)}</summary><p>{e(a)}</p></details>' for q, a in faq)
    return f'<section class="section"><div class="container narrow"><h2>{e(title)}</h2><div class="faq">{items}</div></div></section>'

def video_tag(depth, v, cls="", autoplay=False, autoview=False):
    a = 'autoplay muted loop playsinline' if autoplay else ('controls muted playsinline preload="metadata" data-autoview' if autoview else 'controls playsinline preload="none"')
    if not autoplay: a += ' controlslist="nodownload" oncontextmenu="return false"'
    return f'<video class="{cls}" {a} poster="{href(depth, v["poster"])}" width="{v["w"]}" height="{v["h"]}"><source src="{href(depth, v["src"])}" type="video/mp4"></video>'

# ---------------- сторінки ----------------
_SV = '<svg viewBox="0 0 48 48" width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'
ADV_ICONS = {
    # цех: будівля з шедовим дахом, ворота, вікна
    "factory": _SV + '<path d="M4 42V22l9 6v-6l9 6v-6l9 6V10h7v32"/><path d="M2 42h44"/><rect x="9" y="33" width="8" height="9"/><path d="M22 35h4M30 35h4M22 38h4M30 38h4"/><path d="M33 14h3"/></svg>',
    # повний цикл: стрілки по колу та галочка
    "cycle": _SV + '<path d="M39 17a17 17 0 0 0-29-3"/><path d="M10 7v7h7"/><path d="M9 31a17 17 0 0 0 29 3"/><path d="M38 41v-7h-7"/><path d="M17 24.5l5 5 9-10"/></svg>',
    # дім і бізнес: будинок поруч з офісною будівлею
    "homebiz": _SV + '<path d="M3 24 14 14l11 10"/><path d="M6 21.5V42h16V21.5"/><rect x="11" y="31" width="6" height="11"/><path d="M28 42V8h16v34"/><path d="M32 13h3M37 13h3M32 19h3M37 19h3M32 25h3M37 25h3M32 31h3M37 31h3"/><rect x="34" y="36" width="4" height="6"/><path d="M1 42h46"/></svg>',
}


def adv_html():
    out = []
    for a in HOME.get("advantages", []):
        icon, mark = a.get("icon") or "", a.get("mark") or ""
        if icon in ADV_ICONS: m = '<span class="adv-icon" aria-hidden="true">' + ADV_ICONS[icon] + '</span>'
        elif mark: m = f'<span class="adv-num">{e(mark)}</span>'
        else: m = '<span class="adv-line"></span>'
        out.append(f'<li>{m}<h3>{e(a.get("title", ""))}</h3><p>{e(a.get("text", ""))}</p></li>')
    return "".join(out)

# посилання із запрошення в адмінку (Netlify Identity) ведуть на головну — перекидаємо в /admin
IDENTITY_REDIRECT = '<script>if(/(invite|recovery|confirmation|email_change)_token=/.test(location.hash))location.replace("/admin/"+location.hash);</script>'

def cat_cover(c): return c["cover_img"]

def build_home():
    d = 0
    adv = adv_html()
    cats = "".join(f'''<a class="cat-card" href="{href(d, cat_path(c["slug"]))}">
      <span class="cc-img">{picture(d, cat_cover(c), c["name"], sizes="(max-width: 720px) 50vw, 25vw")}</span>
      <span class="cc-name">{e(c["name"])}</span><span class="cc-line">{e(c["card"])}</span></a>''' for c in CATEGORIES)
    featured = [p for p in PROJECTS if p.get("featured")][:4]
    feat = "".join(project_card(d, p, "(max-width: 720px) 100vw, 50vw") for p in featured)
    mats = "".join(f"<li>{e(m)}</li>" for m in HOME.get("materials", []) if m)
    H = HOME
    hero_media = f'''<picture><source media="(max-width: 720px)" srcset="{href(d, HERO["s"])}"><img class="hero-img" src="{href(d, HERO["l"])}" alt="{e(DESIGN.get("hero_alt", "Меблі WL Furniture"))}" fetchpriority="high"></picture>'''
    if HERO_VIDEO: hero_media += video_tag(d, HERO_VIDEO, "hero-video", autoplay=True)
    tour = ""
    if TOUR:
        tour = f'''<section data-spy="portfolio" class="section tour"><div class="container tour-grid"><div class="tour-video">{video_tag(d, TOUR, autoview=True)}</div>
        <div><p class="eyebrow">{e(H.get("tour_eyebrow", ""))}</p><h2>{e(H.get("tour_title", ""))}</h2>{"".join(f"<p>{e(x)}</p>" for x in paras(H.get("tour_text")))}
        <a class="link-arrow" href="{href(d, "portfolio/")}">Усі проєкти {ICON["arrow"]}</a></div></div></section>'''
    body = f'''
<section class="hero">{hero_media}<div class="hero-shade"></div>
  <div class="container hero-text"><p class="eyebrow light">{e(HOME["eyebrow"])}</p><h1>{e(HOME["h1"])}</h1><p class="lead">{e(HOME["sub"])}</p>
  <div class="hero-cta"><button class="btn btn-light" type="button" data-open-form>Замовити замір</button><a class="btn btn-ghost-light" href="{href(d, "portfolio/")}">Дивитися проєкти</a></div></div>
</section>
<section class="section"><div class="container"><h2 class="section-title">{e(HOME["advantages_title"])}</h2><ul class="adv">{adv}</ul></div></section>
<section data-spy="mebli-na-zamovlennya" class="section alt"><div class="container"><div class="section-head"><h2 class="section-title">{e(H.get("cats_title", ""))}</h2><p>{e(H.get("cats_sub", ""))}</p></div><div class="cat-grid">{cats}</div></div></section>
<section data-spy="portfolio" class="section"><div class="container"><div class="section-head"><h2 class="section-title">{e(H.get("projects_title", ""))}</h2><p>{e(H.get("projects_sub", ""))}</p></div>
  <div class="project-grid two">{feat}</div><p class="center"><a class="btn btn-outline" href="{href(d, "portfolio/")}">Усі проєкти</a></p></div></section>
{tour}
<section data-spy="poslugy" class="section alt"><div class="container"><div class="section-head"><h2 class="section-title">{e(H.get("steps_title", ""))}</h2><p>{e(H.get("steps_sub", ""))}</p></div>{steps_html()}
  <p class="center"><a class="link-arrow" href="{href(d, "poslugy/")}">Детальніше про послуги {ICON["arrow"]}</a></p></div></section>
<section data-spy="pro-nas" class="section bg-photo" {bg_style(d, "production")}><div class="container split"><div><h2 class="section-title">{e(HOME["production_title"])}</h2>{"".join(f"<p>{e(x)}</p>" for x in paras(HOME["production_text"]))}<a class="link-arrow" href="{href(d, "pro-nas/")}">Про нас {ICON["arrow"]}</a></div>
  <div><h2 class="section-title">{e(HOME["materials_title"])}</h2><p>{e(HOME["materials_sub"])}</p><ul class="chips">{mats}</ul></div></div></section>
{faq_html(qa(HOME.get("faq")))}
{cta_band(d)}'''
    body = body.replace('<section class="cta-band', '<section data-spy="kontakty" class="cta-band', 1)
    page("", HOME["title"], HOME["desc"], body, d, "", extra_ld=ld(ORG_LD) + faq_ld(qa(HOME.get("faq"))) + IDENTITY_REDIRECT)

def build_catalog():
    d = 1
    cards = "".join(f'''<a class="cat-card" href="{href(d, cat_path(c["slug"]))}"><span class="cc-img">{picture(d, cat_cover(c), c["name"], sizes="(max-width: 720px) 50vw, 25vw")}</span>
      <span class="cc-name">{e(c["name"])}</span><span class="cc-line">{e(c["card"])}</span></a>''' for c in CATEGORIES)
    body = f'''{breadcrumbs(d, [("Меблі на замовлення", "mebli-na-zamovlennya/")])}
<section class="page-head bg-photo" {bg_style(d, "catalog")}><div class="container"><h1>{e(PG["catalog"]["h1"])}</h1><p class="lead">{e(PG["catalog"].get("lead", ""))}</p></div></section>
<section class="section tight"><div class="container"><div class="cat-grid">{cards}</div></div></section>
{cta_band(d)}'''
    page("mebli-na-zamovlennya/", PG["catalog"]["title"], PG["catalog"]["desc"],
         body, d, "mebli-na-zamovlennya", extra_ld=crumbs_ld([("Головна", ""), ("Меблі на замовлення", "mebli-na-zamovlennya/")]))

def build_category(c):
    d = 2
    path = cat_path(c["slug"])
    prjs = [p for p in PROJECTS if c["slug"] in p["cats"]]
    kinds = "".join(f"<li>{e(k)}</li>" for k in c["kinds"])
    price = "".join(f"<li>{e(x)}</li>" for x in COMMON.get("price_factors", []) if x)
    photos = list(CAT_GALLERY.get(c["slug"], []))
    if not photos:
        for p in prjs: photos += p["images"]
    gal = "".join(f'<a class="g-item" href="{href(d, im["l"])}" data-lb="{i}">{picture(d, im, c["name"] + " на замовлення — фото " + str(i + 1), sizes="(max-width: 720px) 100vw, 33vw")}</a>' for i, im in enumerate(photos))
    others = "".join(f'<li><a href="{href(d, cat_path(o["slug"]))}">{e(o["name"])}</a></li>' for o in CATEGORIES if o["slug"] != c["slug"])
    cover = cat_cover(c)
    body = f'''{breadcrumbs(d, [("Меблі на замовлення", "mebli-na-zamovlennya/"), (c["name"], path)])}
<section class="page-head with-img"><div class="container ph-grid"><div><h1>{e(c["h1"])}</h1><p class="lead">{e(c["intro"])}</p>
  <div class="hero-cta"><button class="btn btn-dark" type="button" data-open-form data-ctx="{c["slug"]}">Розрахувати вартість</button><a class="btn btn-outline" href="#roboty">Фото робіт</a></div></div>
  <div class="ph-img">{picture(d, cover, c["h1"], sizes="(max-width: 720px) 100vw, 45vw", eager=True)}</div></div></section>
<section class="section" id="roboty"><div class="container"><h2 class="section-title">Фото наших робіт</h2><div class="gallery" data-gallery>{gal}</div></div></section>
<section class="section alt"><div class="container split"><div><h2 class="section-title">Що виготовляємо</h2><ul class="ticks">{kinds}</ul></div>
  <div><h2 class="section-title">Матеріали та фурнітура</h2>{"".join(f"<p>{e(x)}</p>" for x in paras(c.get("materials", "")))}</div></div></section>
<section class="section"><div class="container"><h2 class="section-title">{e(COMMON.get("steps_title", "Як ми працюємо"))}</h2>{steps_html()}</div></section>
<section class="section alt"><div class="container narrow"><h2 class="section-title">{e(COMMON.get("price_title", ""))}</h2><p>{e(COMMON.get("price_intro", ""))}</p><ul class="ticks">{price}</ul></div></section>
{faq_html(c["faq"])}
{cta_band(d, c["slug"])}
<section class="section tight"><div class="container"><h2 class="h3">Інші категорії</h2><ul class="tags">{others}</ul></div></section>'''
    page(path, c["title"], c["desc"], body, d, "mebli-na-zamovlennya", og=f'img/og/cat-{c["slug"]}.jpg',
         extra_ld=crumbs_ld([("Головна", ""), ("Меблі на замовлення", "mebli-na-zamovlennya/"), (c["name"], path)]) + faq_ld(c["faq"]))

def build_portfolio():
    d = 1
    filt = "".join(f'<button type="button" class="chip{" is-active" if k == "all" else ""}" data-filter="{k}" aria-pressed="{"true" if k == "all" else "false"}">{e(n)}</button>' for k, n in PORTFOLIO_FILTERS)
    grid = "".join(project_card(d, p) for p in PROJECTS)
    body = f'''{breadcrumbs(d, [("Портфоліо", "portfolio/")])}
<section class="page-head bg-photo" {bg_style(d, "portfolio")}><div class="container"><h1>{e(PG["portfolio"]["h1"])}</h1><p class="lead">{e(PG["portfolio"].get("lead", ""))}</p></div></section>
<section class="section tight"><div class="container"><div class="filters" role="group" aria-label="Фільтр проєктів">{filt}</div><div class="project-grid" data-grid>{grid}</div></div></section>
{cta_band(d)}'''
    page("portfolio/", PG["portfolio"]["title"], PG["portfolio"]["desc"],
         body, d, "portfolio", extra_ld=crumbs_ld([("Головна", ""), ("Портфоліо", "portfolio/")]))

def build_project(p, idx):
    d = 2
    path = prj_path(p["slug"])
    gal = "".join(f'<a class="g-item" href="{href(d, im["l"])}" data-lb="{i}">{picture(d, im, p["title"] + " — фото " + str(i + 1), sizes="(max-width: 720px) 100vw, 33vw")}</a>' for i, im in enumerate(p["images"]))
    vids = ""
    if p["vids"]:
        vids = '<section class="section tight"><div class="container"><h2 class="section-title">Відео</h2><div class="video-grid">' + "".join(f'<div class="vg-item">{video_tag(d, v)}</div>' for v in p["vids"]) + '</div></div></section>'
    feats = "".join(f"<li>{e(x)}</li>" for x in p["features"])
    paras = "".join(f"<p>{e(x)}</p>" for x in p["text"])
    cats = " · ".join(f'<a href="{href(d, cat_path(s))}">{e(CAT[s]["name"])}</a>' for s in p["cats"] if s in CAT)
    similar = [q for q in PROJECTS if q is not p and set(q["filter"]) & set(p["filter"])][:3]
    sim = "".join(project_card(d, q) for q in similar)
    first = p["images"][0] if p["images"] else p["cover_img"]
    body = f'''{breadcrumbs(d, [("Портфоліо", "portfolio/"), (p["title"], path)])}
<section class="page-head"><div class="container"><p class="eyebrow">{e(p["place"])}</p><h1>{e(p["title"])}</h1><p class="lead">{e(p["lead"])}</p></div></section>
<section class="project-hero container">{picture(d, p["cover_img"], p["title"], sizes="100vw", eager=True)}</section>
<section class="section"><div class="container split"><div class="prose">{paras}<p class="muted">Категорії: {cats}</p></div>
  <div class="facts">{f'<h2 class="h3">Особливості проєкту</h2><ul class="ticks">{feats}</ul>' if feats else ""}<button class="btn btn-dark" type="button" data-open-form data-ctx="{p["cats"][0]}">Хочу схожий проєкт</button></div></div></section>
<section class="section tight"><div class="container"><h2 class="section-title">Фото</h2><div class="gallery" data-gallery>{gal}</div></div></section>
{vids}
<section class="section alt"><div class="container"><h2 class="section-title">Схожі проєкти</h2><div class="project-grid">{sim}</div></div></section>
{cta_band(d, p["cats"][0])}'''
    desc = (p["lead"] + " " + (p["text"][0] if p["text"] else ""))[:155].rsplit(" ", 1)[0] + "…"
    page(path, f'{p["title"]} — проєкт WL Furniture, Одеса', desc, body, d, "portfolio", og=f'img/og/{p["slug"]}.jpg',
         extra_ld=crumbs_ld([("Головна", ""), ("Портфоліо", "portfolio/"), (p["title"], path)]))

def build_services():
    d = 1
    S = PG["services"]
    items = "".join(f'<li><span class="step-n">{i:02d}</span><h3>{e(t)}</h3><p>{e(x)}</p></li>' for i, (t, x) in enumerate(tt(S.get("items")), 1))
    faq = qa(S.get("faq"))
    body = f'''{breadcrumbs(d, [("Послуги", "poslugy/")])}
<section class="page-head bg-photo" {bg_style(d, "services")}><div class="container"><h1>{e(S["h1"])}</h1><p class="lead">{e(S.get("lead", ""))}</p></div></section>
<section class="section tight"><div class="container"><ol class="steps big">{items}</ol></div></section>
<section class="section alt"><div class="container split"><div><h2 class="section-title">{e(S.get("delivery_title", ""))}</h2>{"".join(f"<p>{e(x)}</p>" for x in paras(S.get("delivery_text")))}</div>
  <div><h2 class="section-title">{e(S.get("terms_title", ""))}</h2>{"".join(f"<p>{e(x)}</p>" for x in paras(S.get("terms_text")))}</div></div></section>
{faq_html(faq)}
{cta_band(d)}'''
    page("poslugy/", S["title"], S["desc"], body, d, "poslugy", extra_ld=crumbs_ld([("Головна", ""), ("Послуги", "poslugy/")]) + (faq_ld(faq) if faq else ""))

def build_about():
    d = 1
    A = PG["about"]
    ps = "".join(f"<p>{e(x)}</p>" for x in paras(A.get("text")))
    adv = adv_html()
    body = f'''{breadcrumbs(d, [("Про нас", "pro-nas/")])}
<section class="page-head bg-photo" {bg_style(d, "about")}><div class="container"><h1>{e(A["h1"])}</h1></div></section>
<section class="section tight"><div class="container split"><div class="prose">{ps}</div><div class="about-img">{picture(d, ABOUT_IMG, A.get("image_alt") or "Меблі WL Furniture", sizes="(max-width: 720px) 100vw, 45vw")}</div></div></section>
<section class="section alt"><div class="container"><ul class="adv">{adv}</ul></div></section>
{cta_band(d)}'''
    page("pro-nas/", A["title"], A["desc"], body, d, "pro-nas", extra_ld=crumbs_ld([("Головна", ""), ("Про нас", "pro-nas/")]))

def build_contacts():
    d = 1
    C = PG["contacts"]
    body = f'''{breadcrumbs(d, [("Контакти", "kontakty/")])}
<section class="page-head bg-photo" {bg_style(d, "contacts")}><div class="container"><h1>{e(C["h1"])}</h1><p class="lead">{e(C.get("lead", ""))}</p></div></section>
<section class="section tight"><div class="container contact-grid">
  <ul class="contact-list">
    <li><span class="muted">Телефон</span><a class="big-link" href="tel:{SITE["phone"]}" data-track="click_phone">{SITE["phone_display"]}</a></li>
    <li><span class="muted">Instagram</span><a class="big-link" href="{SITE["instagram"]}" target="_blank" rel="noopener" data-track="click_instagram">{SITE["instagram_handle"]}</a></li>
    <li><span class="muted">Місто</span><span class="big-link">{SITE["city"]}</span><span class="small">{e(C.get("city_note", ""))}</span></li>
    <li><span class="muted">Графік роботи</span><span class="big-link">{SITE["hours"]}</span></li>
  </ul>
  <div class="form-card"><h2 class="h3">{e(C.get("form_title", "Заявка на замір"))}</h2>{form_html(d)}</div>
</div></section>'''
    page("kontakty/", C["title"], fill(C["desc"]), body, d, "kontakty", extra_ld=ld(ORG_LD) + crumbs_ld([("Головна", ""), ("Контакти", "kontakty/")]))

def build_service_pages():
    d = 1
    T = PG["thanks"]
    page("dyakuyemo/", "Дякуємо за заявку | WL Furniture", "Заявку отримано.",
         f'''<section class="page-head thanks bg-photo" {bg_style(d, "thanks")}><div class="container narrow"><h1>{e(T["h1"])}</h1><p class="lead">{e(fill(T.get("lead", "")))}</p>
         <p>{e(fill(T.get("text", "")))}</p><a class="btn btn-dark" href="{href(d, "portfolio/")}">Дивитися проєкти</a></div></section>''',
         d, robots="noindex,follow")
    pol = [(t, fill(x)) for t, x in tt(PG["privacy"].get("sections"))]
    body = f'''{breadcrumbs(d, [("Політика конфіденційності", "polityka-konfidentsiinosti/")])}
<section class="page-head"><div class="container narrow"><h1>Політика конфіденційності</h1></div></section>
<section class="section tight"><div class="container narrow prose">{"".join(f"<h2 class=h3>{e(t)}</h2><p>{e(x)}</p>" for t, x in pol)}</div></section>'''
    page("polityka-konfidentsiinosti/", "Політика конфіденційності | WL Furniture", "Як WL Furniture обробляє персональні дані з форми заявки.", body, d, robots="noindex,follow")

def build_404():
    body = f'''<section class="page-head thanks"><div class="container narrow"><h1>Сторінку не знайдено</h1><p class="lead">Можливо, її перенесли. Почніть з головної або подивіться наші проєкти.</p>
    <a class="btn btn-dark" href="/">На головну</a> <a class="btn btn-outline" href="/portfolio/">Портфоліо</a></div></section>'''
    # 404 з абсолютними посиланнями (сервер віддає її для будь-якого шляху)
    page("404.html", "Сторінку не знайдено | WL Furniture", "Сторінку не знайдено.", body, 0, robots="noindex,follow")

print("Сторінки…")
build_home(); build_catalog()
for c in CATEGORIES: build_category(c)
build_portfolio()
for i, p in enumerate(PROJECTS): build_project(p, i)
build_services(); build_about(); build_contacts(); build_service_pages(); build_404()

with open(os.path.join(OUT, "sitemap.xml"), "w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    for pth in SITEMAP: f.write(f"  <url><loc>{abs_url(pth)}</loc></url>\n")
    f.write("</urlset>\n")
with open(os.path.join(OUT, "robots.txt"), "w") as f:
    if SITE.get("demo"):
        f.write("# ДЕМО: сторінки закриті від індексації мета-тегом noindex\nUser-agent: *\nAllow: /\n")
    else:
        f.write(f"User-agent: *\nAllow: /\nDisallow: /dyakuyemo/\n\nSitemap: {abs_url('sitemap.xml')}\n")
with open(os.path.join(OUT, "_headers"), "w") as f:
    f.write("/*\n  X-Robots-Tag: noindex, nofollow\n" if SITE.get("demo") else "# Netlify headers\n")
print("Готово:", len(SITEMAP), "сторінок у sitemap")
if SITE.get("demo"):
    print("\n!!! ДЕМО-РЕЖИМ: сайт закрито від Google. При запуску на домені: content/site.json -> demo: false")
