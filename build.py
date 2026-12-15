#!/usr/bin/env python3
"""Genera la web del Class Diary a partir de content/AAAA-MM.md.

Cada archivo de content/ es un mes: empieza con '# Mes Año' y contiene
sesiones '## Sesión N · día…' (la más reciente arriba).
Los deberes se escriben en una línea:  HW[Título|Descripción][Título|Descripción]
Uso: python3 build.py
"""
import html
import pathlib
import re

import json

import markdown
from markdown_it import MarkdownIt

MD = MarkdownIt("commonmark", {"html": True, "typographer": False}).enable("table").enable("strikethrough")

ROOT = pathlib.Path(__file__).parent
CONTENT = ROOT / "content"
SITE_TITLE = "Class Diary · Básico A2"
YEAR = "2026-27"
import hashlib
CSS_V = hashlib.md5((pathlib.Path(__file__).parent / "assets" / "style.css").read_bytes()).hexdigest()[:8]


def slugify(text):
    text = text.lower()
    for a, b in zip("áéíóúüñ", "aeiouun"):
        text = text.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def hw_links(text):
    return re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">abrir ↗</a>', text)


def homework(match):
    items = re.findall(r"\[([^|\]]+)\|([^\]]+)\]", match.group(0))
    rows = []
    for title, desc in items:
        key = slugify(title)[:40]
        rows.append(
            f'<li><label><input type="checkbox" data-key="{{SESSION}}-{key}">'
            f'<span><strong>{html.escape(title)}</strong>'
            f'<small>{hw_links(html.escape(desc))}</small></span></label></li>'
        )
    return (
        '<div class="hw"><div class="hw-head">Homework · Deberes para la próxima clase</div>'
        f'<ul>{"".join(rows)}</ul></div>'
    )


def render_md(text):
    text = re.sub(r"^HW(\[[^\n]*)$", homework, text, flags=re.M)
    out = MD.render(text)
    out = out.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    out = re.sub(r"<h3>• ", "<h3>", out)
    out = re.sub(r'<a href="(http[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', out)
    return out


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def h3_slug(sid, inner):
    return sid + "-" + slugify(html.unescape(plain(inner)))


def find_anchor(sid, hint, body_html):
    for slug in re.findall(r'<h3 id="([^"]+)">', body_html):
        if slug.startswith(sid + "-" + hint):
            return slug
    return sid


def tag_headings(body_html, sid, num):
    def repl(m):
        inner = m.group(1)
        slug = h3_slug(sid, inner)
        tags = []
        for c in COLLECTIONS:
            for n in c["items"]:
                for r in n["refs"]:
                    if r[0] == num and len(r) > 2 and slug.startswith(sid + "-" + r[2]):
                        tags.append(f'<a class="ntag {c["cls"]}" href="{c["prefix"]}-{n["id"]}.html#{slug}"><span>{c["tag"]}&nbsp;·</span> {html.escape(n["title"])}</a>')
                        break
        tag_html = f'<div class="ntags">{"".join(tags)}</div>' if tags else ""
        return f'<h3 id="{slug}">{inner}</h3>{tag_html}'
    return re.sub(r"<h3>(.*?)</h3>", repl, body_html)


def load_months():
    months = []
    for path in sorted(CONTENT.glob("*.md"), reverse=True):
        raw = path.read_text(encoding="utf-8")
        title = re.search(r"^# (.+)$", raw, re.M).group(1).strip()
        parts = re.split(r"^## ", raw, flags=re.M)[1:]
        sessions = []
        for part in parts:
            heading, _, body = part.partition("\n")
            sid = slugify(heading.split("·")[0])
            date = heading.split("·", 1)[1].strip() if "·" in heading else ""
            num = re.search(r"\d+", heading).group(0)
            lead = ""
            m = re.match(r"\s*([^\n#][^\n]*)\n", body)
            if m:
                lead = m.group(1).strip()
                body = body[m.end():]
            body_html = render_md(body).replace("{SESSION}", sid)
            body_html = tag_headings(body_html, sid, int(num))
            sessions.append({"id": sid, "num": num, "date": date, "lead": re.sub(r"^\s*<p>|</p>\s*$", "", render_md(lead)), "html": body_html})
        months.append({"slug": path.stem, "title": title, "sessions": sessions})
    return months


def nav(months, current):
    links = ['<a href="index.html" class="{}">Inicio</a>'.format("on" if current == "index" else "")]
    for m in months:
        links.append(f'<a href="{m["slug"]}.html" class="{"on" if current == m["slug"] else ""}">{m["title"]}</a>')
    for c in COLLECTIONS:
        links.append(f'<a href="{c["key"]}.html" class="{"on" if current == c["key"] else ""}">{c["label"]}</a>')
    links.append('<a href="materiales.html" class="{}">Materiales</a>'.format("on" if current == "materiales" else ""))
    links.append('<a href="practica.html" class="{}">Practise</a>'.format("on" if current == "practica" else ""))
    return '<nav class="months" aria-label="Meses">' + "".join(links) + "</nav>"


def load_materials():
    path = CONTENT / "materiales.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


MATERIALS = load_materials()


COLLECTIONS = [
    {"key": "notions", "label": "Notions", "tag": "Notion", "prefix": "notion", "cls": "",
     "badge": "Artículo", "badge_sub": "Todo lo visto, explicado y ordenado",
     "intro": "Las <b>notions</b> son las <b>ideas</b> que expresamos con la lengua: la cantidad y los números, el tiempo y las fechas, "
              "dónde está algo, el contenido y el envase… Responden a la pregunta <i>¿qué idea quiero expresar?</i> "
              "Cada una es un artículo que reúne la gramática y las palabras que necesitamos, con enlaces a las sesiones."},
    {"key": "functions", "label": "Functions", "tag": "Function", "prefix": "function", "cls": "f",
     "badge": "Artículo", "badge_sub": "Todo lo visto, explicado y ordenado",
     "intro": "Las <b>functions</b> son lo que <b>hacemos</b> con la lengua: saludar y despedirnos, presentarnos, pedir algo, "
              "corregir información, deletrear, confirmar un dato… Responden a la pregunta <i>¿qué quiero hacer?</i> "
              "Cada una es un artículo con las fórmulas y ejemplos, y enlaces a las sesiones."},
    {"key": "grammar", "label": "Grammar", "tag": "Grammar", "prefix": "grammar", "cls": "g",
     "badge": "Artículo", "badge_sub": "Todo lo visto, explicado y ordenado",
     "intro": "La <b>grammar</b> explica <b>cómo se construyen</b> las frases: el verbo <i>be</i>, las preguntas, los demostrativos, "
              "las preposiciones… Responde a la pregunta <i>¿cómo se forma?</i> "
              "Cada punto es un artículo con todo lo visto en clase; pulsa una sesión para ir a esa parte."},
    {"key": "vocabulary", "label": "Vocabulary", "tag": "Vocabulary", "prefix": "vocab", "cls": "v",
     "badge": "Lista", "badge_sub": "Pronunciación británica (RP)",
     "intro": "El <b>vocabulary</b> son las <b>palabras</b>, en listas por temas con su pronunciación en inglés británico (RP) "
              "y su traducción, y con sets de Quizlet para practicar. Responde a la pregunta <i>¿qué palabras necesito?</i>"},
]
for _c in COLLECTIONS:
    _p = CONTENT / f'{_c["key"]}.json'
    _c["items"] = json.loads(_p.read_text(encoding="utf-8")) if _p.exists() else []
NOTIONS = COLLECTIONS[0]["items"]


_SAY = json.loads((CONTENT / "sayit.json").read_text(encoding="utf-8")) if (CONTENT / "sayit.json").exists() else {"url": "", "sounds": []}


def sayit_html(num):
    snds = [x for x in _SAY["sounds"] if int(num) in x["sessions"]]
    if not snds:
        return ""
    links = "".join(
        f'<a href="{_SAY["url"]}#{x["id"]}" target="_blank" rel="noopener">🔊 {html.escape(x["label"])}</a>' for x in snds
    )
    return f'<div class="mats say-it"><span>Say it! · pronunciación de la sesión</span>{links}</div>'


def session_card(s):
    used = [m for m in MATERIALS if int(s["num"]) in m["sessions"]]
    mats = sayit_html(s["num"])
    if used:
        links = "".join(
            f'<a href="{m["file"]}" target="_blank" rel="noopener"><b>{m["code"]}</b> {html.escape(m["title"])}</a>'
            for m in used
        )
        mats += f'<div class="mats"><span>Materiales de la sesión</span>{links}</div>'
    for c in COLLECTIONS:
        nots = [n for n in c["items"] if any(int(s["num"]) == r[0] for r in n["refs"])]
        if nots:
            links = "".join(f'<a href="{c["prefix"]}-{n["id"]}.html">{html.escape(n["title"])}</a>' for n in nots)
            mats += f'<div class="mats nots {c["cls"]}"><span>{c["label"]} de la sesión</span>{links}</div>'
    return (
        f'<article class="session" id="{s["id"]}">'
        f'<header><span class="badge">Sesión {s["num"]}</span><time>{s["date"]}</time></header>'
        f'<p class="lead">{s["lead"]}</p>{mats}{s["html"]}</article>'
    )


def materials_page(months):
    where = {s["num"]: (m["slug"], s["id"]) for m in months for s in m["sessions"]}
    cards = []
    for mat in MATERIALS:
        sess = [str(n) for n in mat["sessions"] if str(n) in where]
        if sess:
            used = "Usada en: " + " · ".join(
                f'<a href="{where[n][0]}.html#{where[n][1]}">Sesión {n}</a>' for n in sess
            )
        else:
            used = "Para las próximas sesiones"
        cards.append(
            f'<article class="mat-card"><span class="mat-code">{mat["code"]}</span>'
            f'<div><h2>{html.escape(mat["title"])}</h2><p>{html.escape(mat["topic"])}</p>'
            f'<p class="used">{used}</p></div>'
            f'<a class="btn" href="{mat["file"]}" target="_blank" rel="noopener">Abrir PDF</a></article>'
        )
    return (
        '<h1 class="month-title">Materiales</h1>'
        '<p class="intro">Las fichas de clase (worksheets) en PDF, para repasar o imprimir. '
        'Cada ficha indica en qué sesiones la usamos.</p>' + "".join(cards)
    )


def practica_page():
    path = CONTENT / "practica.json"
    units = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    jump = "".join(f'<a href="#{u["id"]}">{html.escape(u["title"])}<small>{len(u["items"])}</small></a>' for u in units)
    out = []
    for u in units:
        cards = []
        for it in u["items"]:
            k = html.escape(it["code"] + "-" + it["title"]).lower()
            pad = (f'<a class="btn pad" href="{it["padlet"]}" target="_blank" rel="noopener">Padlet</a>' if it.get("padlet") else "")
            ready = it.get("ready", True)
            soon = '<p class="soon-tag">Aún no lo hemos visto en clase</p>' if not ready else ""
            cards.append(
                f'<article class="mat-card prac{"" if ready else " soon"}"><span class="mat-code">{html.escape(it["code"])}</span>'
                f'<div><h2>{html.escape(it["title"])}</h2><p>{html.escape(it["desc"])}</p>{soon}'
                f'<label class="done"><input type="checkbox" data-k="{k}"> Hecho</label></div>'
                f'<div class="acts"><a class="btn" href="{it["url"]}" target="_blank" rel="noopener">Practise</a>{pad}</div></article>'
            )
        snd = [s for s in _SAY.get("sounds", []) if s.get("unit") == u["id"]]
        say = ""
        if snd:
            say = ('<div class="say-row"><b>🔊 Say it!</b> ' + " ".join(
                f'<a href="{_SAY["url"]}#{s["id"]}" target="_blank" rel="noopener">{html.escape(s["label"])}</a>' for s in snd) + '</div>')
        out.append(f'<h2 class="section-title" id="{u["id"]}">{html.escape(u["title"])}</h2>' + say + "".join(cards))
    js = ("<script>(function(){var K='practica-hecho';var d={};try{d=JSON.parse(localStorage.getItem(K)||'{}')}catch(e){}"
          "document.querySelectorAll('.prac input[data-k]').forEach(function(i){i.checked=!!d[i.dataset.k];"
          "i.closest('.prac').classList.toggle('is-done',i.checked);i.addEventListener('change',function(){"
          "if(i.checked)d[i.dataset.k]=1;else delete d[i.dataset.k];i.closest('.prac').classList.toggle('is-done',i.checked);"
          "try{localStorage.setItem(K,JSON.stringify(d))}catch(e){}})})})();</script>")
    css = ("<style>.prac .mat-code{font-size:1rem;width:76px;white-space:nowrap}.prac .acts{display:flex;flex-direction:column;gap:6px}.prac .btn.pad{background:#6b4c9a}"
           ".prac .done{display:inline-flex;gap:6px;align-items:center;font-size:.9rem;color:var(--muted);margin-top:4px;cursor:pointer}"
           ".prac .done input{width:18px;height:18px}.prac.is-done{opacity:.6}"
           ".prac.soon{background:repeating-linear-gradient(135deg,#f3f3f3 0 10px,#eaeaea 10px 20px);border-style:dashed;filter:grayscale(.6)}"
           ".prac.soon h2{color:var(--muted)}.prac .soon-tag{display:inline-block;font-size:.85rem;font-weight:600;color:#555;background:#fff;border:1px solid #ccc;border-radius:99px;padding:2px 10px;margin:4px 0 0}"
           ".legend-soon{display:inline-block;width:1.4em;height:1em;vertical-align:-2px;border:1px dashed #999;background:repeating-linear-gradient(135deg,#f3f3f3 0 4px,#e0e0e0 4px 8px)}"
           ".say-row{display:flex;flex-wrap:wrap;gap:6px 8px;align-items:center;margin:0 0 12px;padding:8px 12px;border-radius:12px;background:#F3E8FA;font-size:.9rem}.say-row b{color:#6A1B9A}.say-row a{background:#fff;border:1px solid #E7E1D8;border-radius:999px;padding:3px 10px;text-decoration:none;color:#6A1B9A;font-weight:700}"
           "@media(max-width:640px){.prac .acts{grid-column:1/-1;flex-direction:row}.prac .acts .btn{flex:1;text-align:center}}</style>")
    return (
        css + '<h1 class="month-title">Practise at your own pace</h1>'
        '<p class="intro">Todas las fichas interactivas del curso, por unidades, para practicar a tu ritmo. '
        'Se corrigen solas. Las que llevan <b>Padlet</b> terminan con un texto tuyo: escríbelo en la ficha, cópialo y pégalo en el Padlet. '
        'Marca <b>Hecho</b> cuando la termines (se guarda en este dispositivo). '
        'Las fichas <span class="legend-soon"></span> sombreadas son de temas que aún no hemos visto en clase.</p>'
        f'<div class="toc">{jump}</div>' + "".join(out) + js
    )


def related_html(n, c):
    mine = {(r[0], r[2]) for r in n["refs"] if len(r) > 2}
    out = []
    for c2 in COLLECTIONS:
        for m in c2["items"]:
            if m is n:
                continue
            shared = mine & {(r[0], r[2]) for r in m["refs"] if len(r) > 2}
            if shared:
                out.append((c2, m, len(shared)))
    if not out:
        return ""
    order = {c2["key"]: i for i, c2 in enumerate(COLLECTIONS)}
    out.sort(key=lambda x: (order[x[0]["key"]], -x[2]))
    links = "".join(
        f'<a class="ntag {c2["cls"]}" href="{c2["prefix"]}-{m["id"]}.html"><span>{c2["tag"]}&nbsp;·</span> {html.escape(m["title"])}</a>'
        for c2, m, _ in out
    )
    return f'<div class="related"><span>Relacionado en otras secciones</span>{links}</div>'


def quizlet_html(n):
    q = n.get("quizlet") or []
    ia = n.get("interactive") or []
    if not q and not ia:
        return ""
    links = "".join(f'<a class="qz" href="{html.escape(x["url"])}" target="_blank" rel="noopener">Quizlet · {html.escape(x["title"])}</a>' for x in q)
    links += "".join(f'<a class="qz ia" href="{html.escape(x["url"])}" target="_blank" rel="noopener">▶ Interactivo · {html.escape(x["title"])}</a>' for x in ia)
    return f'<div class="qzs">{links}</div>'


def extract_section(body_html, anchor):
    m = re.search(rf'<h3 id="{re.escape(anchor)}">(.*?)</h3>', body_html)
    if not m:
        return None, ""
    rest = body_html[m.end():]
    nxt = re.search(r'<h3 id=|<div class="hw">', rest)
    chunk = rest[: nxt.start()] if nxt else rest
    chunk = re.sub(r'<div class="ntags">.*?</div>', "", chunk, flags=re.S)
    chunk = chunk.replace('id="', 'data-id="')
    return m.group(1), chunk


def notion_article(n, months, c):
    where = {s["num"]: (m["slug"], s["id"], s["html"], s["date"]) for m in months for s in m["sessions"]}
    parts, toc = [], []
    for r in sorted(n["refs"], key=lambda r: r[0]):
        k = str(r[0])
        if k not in where or len(r) < 3:
            continue
        slug, sid, body, date = where[k]
        anchor = find_anchor(sid, r[2], body)
        heading, chunk = extract_section(body, anchor)
        if heading is None:
            continue
        toc.append(f'<a href="#{anchor}">Sesión {k}<small>{html.escape(r[1])}</small></a>')
        parts.append(
            f'<article class="session art" id="{anchor}">'
            f'<header><span class="badge">Sesión {k}</span><time>{date}</time></header>'
            f'<h3>{heading}</h3>{chunk}'
            f'<p class="back"><a href="{slug}.html#{anchor}">Ver en el diario de la sesión {k} →</a></p></article>'
        )
    summary_path = CONTENT / c["key"] / f'{n["id"]}.md'
    summary = ""
    if summary_path.exists():
        summary = (
            f'<article class="session summary {c["cls"]}" id="resumen"><header><span class="badge sum">{c["badge"]}</span>'
            f'<time>{c["badge_sub"]}</time></header>' + quizlet_html(n)
            + render_md(summary_path.read_text(encoding="utf-8")).replace("<h3>", "<h3 class=\"sh\">")
            + "</article>"
        )
        toc.insert(0, f'<a href="#resumen">{c["badge"]}<small>Todo junto</small></a>')
    return (
        f'<p class="crumbs {c["cls"]}"><a href="{c["key"]}.html">{c["label"]}</a> ›</p>'
        f'<h1 class="month-title">{html.escape(n["title"])} <small class="en">{html.escape(n["en"])}</small></h1>'
        f'<p class="intro">{html.escape(n["desc"])} Primero, todo junto; después, lo que vimos en cada sesión.</p>'
        + related_html(n, c)
        + f'<div class="toc">{"".join(toc)}</div>' + summary
        + ('<h2 class="section-title">Sesión a sesión</h2>' if parts else "") + "".join(parts)
    )


def notions_page(months, c):
    where = {s["num"]: (m["slug"], s["id"], s["html"]) for m in months for s in m["sessions"]}
    cards = []
    for n in c["items"]:
        refs = []
        for r in sorted(n["refs"], key=lambda r: r[0]):
            num, label = r[0], r[1]
            k = str(num)
            if k in where:
                anchor = find_anchor(where[k][1], r[2], where[k][2]) if len(r) > 2 else where[k][1]
                refs.append(f'<li><a href="{c["prefix"]}-{n["id"]}.html#{anchor}"><b>Sesión {k}</b> · {html.escape(label)}</a></li>')
        cards.append(
            f'<article class="notion {c["cls"]}" id="{n["id"]}"><h2><a href="{c["prefix"]}-{n["id"]}.html">{html.escape(n["title"])}</a> <small>{html.escape(n["en"])}</small></h2>'
            f'<p>{html.escape(n["desc"])}</p>{quizlet_html(n)}<ul>{"".join(refs)}</ul>{related_html(n, c)}'
            f'<a class="btn read" href="{c["prefix"]}-{n["id"]}.html">{"Ver la lista completa" if c["key"] == "vocabulary" else "Leer el artículo completo"}</a></article>'
        )
    return (
        f'<h1 class="month-title">{c["label"]}</h1>'
        f'<p class="intro">{c["intro"]}</p>' + "".join(cards)
    )


def page(title, months, current, main):
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="icon" href="assets/logo-eoi.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400;1,700&family=Baloo+2:wght@600;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="assets/style.css?v={CSS_V}">
</head>
<body>
<header class="top">
  <div class="wrap top-inner">
    <a href="index.html" class="brand"><img src="assets/logo-eoi.png" alt="EOI de Zamora"><span><b>Class Diary</b><small>Básico A2 · {YEAR}</small></span></a>
  </div>
  <div class="wrap">{nav(months, current)}</div>
  <div class="wrap"><a class="sayit-pin" href="{_SAY["url"]}" target="_blank" rel="noopener"><b>🔊 Say it!</b> Pronunciación A2: todos los sonidos del curso con audio británico. Se amplía con cada sesión.</a></div>
</header>
<main class="wrap">
{main}
</main>
<footer class="wrap foot">
  <img src="assets/licencia-cc.png" alt="Licencia Creative Commons BY-NC-SA, Laura Jambrina Alonso">
  <p>© Laura Jambrina Alonso, EOI de Zamora. Contenido bajo licencia <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/deed.es" target="_blank" rel="noopener">CC BY-NC-SA 4.0</a>. Las referencias al libro <i>English File</i> (Oxford University Press) pertenecen a sus autores.</p>
</footer>
<script>
document.querySelectorAll('.hw input[type=checkbox]').forEach(function (box) {{
  var key = 'cd-' + box.dataset.key;
  try {{ box.checked = localStorage.getItem(key) === '1'; }} catch (e) {{}}
  box.addEventListener('change', function () {{
    try {{ localStorage.setItem(key, box.checked ? '1' : '0'); }} catch (e) {{}}
  }});
}});
</script>
<script>
(function () {{
  var tables = document.querySelectorAll('.summary.v table');
  if (!tables.length) return;
  var synth = window.speechSynthesis, voice = null;
  function pick() {{
    if (!synth) return;
    var vs = synth.getVoices();
    voice = vs.find(function (v) {{ return v.lang === 'en-GB' && /female|libby|sonia|serena|kate|google uk english female/i.test(v.name); }})
         || vs.find(function (v) {{ return v.lang === 'en-GB'; }})
         || vs.find(function (v) {{ return /^en/.test(v.lang); }}) || null;
  }}
  if (synth) {{ pick(); synth.onvoiceschanged = pick; }}
  function say(text) {{
    if (!synth) return;
    synth.cancel();
    var u = new SpeechSynthesisUtterance(text);
    u.lang = 'en-GB'; u.rate = 0.85; if (voice) u.voice = voice;
    synth.speak(u);
  }}
  tables.forEach(function (t) {{
    var head = t.querySelector('thead');
    if (!head || !/Pronunciaci/.test(head.textContent)) return;
    t.querySelectorAll('tbody tr').forEach(function (tr) {{
      var cells = tr.querySelectorAll('td');
      [0, 2].forEach(function (i) {{
        var td = cells[i];
        if (!td || !td.querySelector('em')) return;
        if (i === 2 && !(cells[3] && /\\//.test(cells[3].textContent))) return;
        var text = Array.prototype.map.call(td.querySelectorAll('em'), function (e) {{ return e.textContent; }}).join(', ')
          .replace(/\\s*·\\s*/g, ', ').replace(/\\((UK|US)\\)/g, '').replace(/\\s*\\/\\s*/g, ', ').replace(/[()…]/g, ' ');
        var b = document.createElement('button');
        b.type = 'button'; b.className = 'say'; b.setAttribute('aria-label', 'Escuchar: ' + text); b.textContent = '🔊';
        b.addEventListener('click', function () {{ say(text); }});
        td.insertBefore(b, td.firstChild);
        td.querySelectorAll('em').forEach(function (em) {{
          var w = em.textContent.trim().replace(/^(a|an|the|to) /i, '');
          if (/^[A-Za-z'-]+$/.test(w)) {{
            var a = document.createElement('a');
            a.href = 'https://dictionary.cambridge.org/pronunciation/english/' + w.toLowerCase();
            a.target = '_blank'; a.rel = 'noopener'; a.className = 'camb'; a.title = 'Pronunciación en Cambridge Dictionary';
            em.parentNode.insertBefore(a, em); a.appendChild(em);
          }}
        }});
      }});
    }});
  }});
  var note = document.createElement('p');
  note.className = 'saynote';
  note.innerHTML = '🔊 Pulsa el altavoz para escuchar la palabra con voz británica (depende de tu dispositivo). ' +
    'Pulsa la palabra para oír la pronunciación del <i>Cambridge Dictionary</i> (UK).';
  var first = document.querySelector('.summary.v header');
  if (first) first.insertAdjacentElement('afterend', note);
}})();
</script>
</body>
</html>
"""


def build():
    months = load_months()
    latest_month = months[0]
    latest = latest_month["sessions"][0]
    month_cards = "".join(
        f'<a class="month-card" href="{m["slug"]}.html"><b>{m["title"]}</b>'
        f'<span>{len(m["sessions"])} {"sesión" if len(m["sessions"]) == 1 else "sesiones"}</span></a>'
        for m in months
    )
    index_main = f"""
<section class="hero">
  <h1>Class Diary <span>Básico A2</span></h1>
  <p>Resumen de cada clase para seguir el curso y repasar: qué vimos, lo que se escribió en la pizarra y los deberes.</p>
  <ul class="facts"><li><b>Libro</b> <i>English File</i> 5th edition A1/A2 (Oxford)</li><li><b>Horario</b> 10:05–10:55 y 11:00–12:05</li></ul>
</section>
<h2 class="section-title">Última sesión</h2>
{session_card(latest)}
<h2 class="section-title">Diario por meses</h2>
<div class="month-grid">{month_cards}</div>
"""
    (ROOT / "index.html").write_text(page(SITE_TITLE, months, "index", index_main), encoding="utf-8")
    for m in months:
        toc = "".join(f'<a href="#{s["id"]}">Sesión {s["num"]}<small>{s["date"]}</small></a>' for s in m["sessions"])
        main = (
            f'<h1 class="month-title">{m["title"]}</h1>'
            f'<div class="toc">{toc}</div>'
            + "".join(session_card(s) for s in m["sessions"])
        )
        (ROOT / f'{m["slug"]}.html').write_text(page(f'{m["title"]} · {SITE_TITLE}', months, m["slug"], main), encoding="utf-8")
    (ROOT / "materiales.html").write_text(
        page(f"Materiales · {SITE_TITLE}", months, "materiales", materials_page(months)), encoding="utf-8"
    )
    (ROOT / "practica.html").write_text(
        page(f"Practise · {SITE_TITLE}", months, "practica", practica_page()), encoding="utf-8"
    )
    for c in COLLECTIONS:
        for n in c["items"]:
            (ROOT / f'{c["prefix"]}-{n["id"]}.html').write_text(
                page(f'{n["title"]} · {c["label"]} · {SITE_TITLE}', months, c["key"], notion_article(n, months, c)), encoding="utf-8"
            )
        (ROOT / f'{c["key"]}.html').write_text(
            page(f'{c["label"]} · {SITE_TITLE}', months, c["key"], notions_page(months, c)), encoding="utf-8"
        )
    print("OK:", ", ".join(m["slug"] for m in months))


if __name__ == "__main__":
    build()
