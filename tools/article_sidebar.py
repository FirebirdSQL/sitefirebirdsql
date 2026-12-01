#!/usr/bin/env python3
"""Convert a CMS page with a pasted Asciidoctor article into a clean layout with a side menu.

The CMS copy has inline styles on every tag and the full Asciidoctor CSS. The tool:
- removes the inline styles (keeps column widths of tables, as percents) and the old CSS;
- moves the table of contents (#toc) into a sticky side menu, like the EmberWings pages;
- adds new CSS (scoped to `.mg`) and a small script that marks the current section.
The front matter, breadcrumb and site wrapper stay as they are.
Usage: python tools/article_sidebar.py PAGE.html [OUT.html] [--kicker Artikel]
"""
import re
import sys

OPEN = '<div class="post-layout-top-content post-layout-top-content-3">'

CSS = r"""
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bitter:wght@400;600&family=Lato:ital,wght@0,400;0,700;1,400&display=swap">
<style>
.mg { --accent: #93223a; --ink: #1d1a19; --muted: #6b6560; --line: #e6e3db; --soft: #faf8f4;
  display: flex; gap: 40px; align-items: flex-start; max-width: 1160px; margin: 8px auto 0;
  font-family: Lato, "Segoe UI", Arial, sans-serif; color: var(--ink); }

/* side menu */
.mg-nav { flex: 0 0 280px; position: sticky; top: 16px; max-height: calc(100vh - 32px);
  overflow-y: auto; font-size: 14.5px; line-height: 1.35; border-right: 1px solid var(--line);
  padding: 4px 14px 16px 0; scrollbar-width: thin; }
.mg-nav .mg-kicker { font-size: 12px; letter-spacing: .08em; text-transform: uppercase;
  color: var(--accent); font-weight: 700; margin: 0 0 4px; }
.mg-nav .mg-ntitle { font-family: Bitter, Georgia, serif; font-size: 19px; font-weight: 600;
  line-height: 1.25; margin: 0 0 12px; color: var(--ink); }
.mg-progress { height: 3px; background: var(--line); border-radius: 2px; margin: 0 0 12px; overflow: hidden; }
.mg-progress span { display: block; height: 100%; width: 0; background: var(--accent); transition: width .15s; }
.mg-nav summary { display: none; }
.mg-nav ul { list-style: none; margin: 0; padding: 0; }
.mg-nav li { margin: 0; }
.mg-nav a { display: flex; gap: 8px; color: var(--ink); text-decoration: none; padding: 5px 8px;
  border-radius: 5px; border-left: 3px solid transparent; }
.mg-nav a:hover { background: #f3efe6; color: var(--ink); }
.mg-nav a .n { flex: 0 0 auto; min-width: 20px; color: var(--muted); font-variant-numeric: tabular-nums; }
.mg-nav .sub { display: none; padding-left: 28px; font-size: 13.5px; }
.mg-nav li.open > .sub, .mg-nojs .mg-nav .sub { display: block; }
.mg-nav a.active { background: #f6ecee; border-left-color: var(--accent); color: var(--accent); font-weight: 700; }
.mg-nav a.active .n { color: var(--accent); }

/* article */
.mg-main { flex: 1 1 auto; min-width: 0; max-width: 780px; font-size: 17px; line-height: 1.7; }
.mg-main #header, .mg-main #content { margin: 0; padding: 0; }
.mg-main h1 { font-family: Bitter, Georgia, serif; font-weight: 600; font-size: 40px; line-height: 1.15;
  margin: 0 0 12px; color: var(--ink); letter-spacing: -.01em; }
.mg-main .details { color: var(--muted); font-size: 15px; padding: 0 0 16px; margin: 0 0 20px;
  border-bottom: 3px solid var(--accent); }
.mg-main .details { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px; }
.mg-langs { display: flex; flex-wrap: wrap; gap: 6px; font-size: 14px; }
.mg-main .mg-langs a, .mg-langs span { display: inline-block; padding: 2px 10px; border-radius: 14px;
  border: 1px solid var(--line); line-height: 1.6; }
.mg-main .mg-langs a { color: var(--ink); text-decoration: none; }
.mg-main .mg-langs a:hover { border-color: var(--accent); color: var(--accent); }
.mg-langs span { background: var(--accent); border-color: var(--accent); color: #fff; font-weight: 700; }
.mg-main .dedication { background: var(--soft); border: 1px solid var(--line); border-radius: 6px;
  padding: 12px 16px; margin: 0 0 28px; font-size: 13.5px; line-height: 1.5; color: var(--muted); }
.mg-main .dedication p { margin: 0 0 4px; }
.mg-main .dedication p:last-child { margin: 0; }
.mg-main h2, .mg-main h3 { font-family: Bitter, Georgia, serif; font-weight: 600; color: var(--ink);
  scroll-margin-top: 16px; }
.mg-main h2 { font-size: 28px; line-height: 1.25; margin: 0 0 16px; }
.mg-main .sect1 { padding-top: 28px; margin-top: 40px; border-top: 1px solid var(--line); }
.mg-main #preamble + .sect1 { margin-top: 0; border-top: 0; padding-top: 0; }
.mg-main h2 .n { color: var(--accent); margin-right: 6px; }
.mg-main h3 { font-size: 21px; margin: 28px 0 10px; }
.mg-main p { margin: 0 0 16px; overflow-wrap: break-word; }
.mg-main a.bare { overflow-wrap: anywhere; }
.mg-main a { color: #1f5fa8; text-decoration: underline; text-decoration-thickness: 1px;
  text-underline-offset: 2px; }
.mg-main a:hover { color: var(--accent); }
.mg-main strong { font-weight: 700; }
.mg-main ul, .mg-main ol { margin: 0 0 16px 24px; padding: 0; }
.mg-main li { margin: 0 0 6px; }
.mg-main li p { margin: 0; }
.mg-main .line-through { text-decoration: line-through; }
.mg-main .mg-note p { background: #fdf6e7; border-left: 4px solid #e0a526; border-radius: 0 6px 6px 0;
  padding: 12px 16px; margin: 4px 0 20px; }
.mg-main mark { background: linear-gradient(transparent 45%, #ffe08a 45%); color: inherit; font-weight: 700;
  padding: 0 2px; }

/* code */
.mg-main code { font-family: "JetBrains Mono", Consolas, "Courier New", monospace; font-size: .86em;
  background: #f3efe6; color: #7a1f33; padding: .1em .35em; border-radius: 4px; }
.mg-main .listingblock, .mg-main .literalblock { margin: 0 0 20px; }
.mg-main .listingblock > .title, .mg-main .imageblock > .title, .mg-main .tableblock > caption {
  font-size: 13.5px; font-weight: 700; color: var(--muted); margin: 0 0 6px; text-align: left; }
.mg-main pre { margin: 0; background: #f7f7f5; border: 1px solid var(--line); border-left: 3px solid var(--accent);
  border-radius: 6px; padding: 14px 16px; overflow-x: auto; font-size: 14px; line-height: 1.5;
  white-space: pre; color: #24292f; }
.mg-main pre code { background: none; color: inherit; padding: 0; font-size: inherit; border-radius: 0; }
.mg-main .hljs-keyword { color: #cf222e; font-weight: 600; }
.mg-main .hljs-built_in { color: #8250df; }
.mg-main .hljs-number, .mg-main .hljs-literal { color: #0550ae; }
.mg-main .hljs-string { color: #0a3069; }
.mg-main .hljs-comment { color: #6e7781; font-style: italic; }

/* tables */
.mg-main table.tableblock { width: 100%; border-collapse: collapse; margin: 0 0 24px; font-size: 15px;
  line-height: 1.5; table-layout: fixed; }
.mg-main .tableblock th, .mg-main .tableblock td { border: 1px solid var(--line); padding: 10px 12px;
  vertical-align: top; }
.mg-main .tableblock thead th { background: #f4ede2; font-weight: 700; }
.mg-main .tableblock .halign-center { text-align: center; }
.mg-main .tableblock td p { margin: 0 0 8px; }
.mg-main .tableblock td .listingblock { margin: 0 0 8px; }
.mg-main .tableblock pre { font-size: 12.5px; padding: 10px 12px; }

/* other blocks */
.mg-main .imageblock { margin: 8px 0 24px; text-align: center; }
.mg-main .imageblock img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: 6px;
  box-shadow: 0 2px 10px rgba(0,0,0,.06); }
.mg-main .quoteblock blockquote { margin: 0 0 20px; padding: 12px 18px; border-left: 4px solid var(--accent);
  background: var(--soft); border-radius: 0 6px 6px 0; font-style: italic; color: #3d3836; }
.mg-main .quoteblock blockquote p { margin: 0; }
.mg-main .quoteblock .attribution { font-size: 14px; color: var(--muted); margin: -12px 0 20px 22px; }

@media (max-width: 960px) {
  .mg { flex-direction: column; align-items: stretch; gap: 16px; }
  .mg-nav { position: static; flex: none; width: 100%; max-height: none; border-right: 0;
    border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; background: var(--soft); }
  .mg-nav .mg-kicker, .mg-nav .mg-ntitle, .mg-progress { display: none; }
  .mg-nav summary { display: list-item; cursor: pointer; font-weight: 700; }
  .mg-nav details[open] summary { margin-bottom: 8px; }
  .mg-nav .sub { display: block; }
  .mg-main { max-width: none; }
  .mg-table { overflow-x: auto; margin: 0 0 24px; }
  .mg-table table.tableblock { min-width: 560px; margin: 0; }
  .mg-main h1 { font-size: 30px; }
  .mg-main h2 { font-size: 24px; }
}
</style>
"""

JS = r"""
<script>
(function () {
  var root = document.querySelector('.mg');
  root.classList.remove('mg-nojs');
  var nav = root.querySelector('.mg-nav'), det = nav.querySelector('details');
  var wide = window.matchMedia('(min-width: 961px)');
  function syncDetails() { det.open = wide.matches; }
  syncDetails();
  wide.addEventListener('change', syncDetails);
  var links = Array.prototype.slice.call(nav.querySelectorAll('a[href^="#"]'));
  var heads = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
  var bar = nav.querySelector('.mg-progress span'), main = root.querySelector('.mg-main');
  function update() {
    var cur = 0;
    for (var i = 0; i < heads.length; i++) {
      if (heads[i] && heads[i].getBoundingClientRect().top < 120) cur = i;
    }
    links.forEach(function (a, i) { a.classList.toggle('active', i === cur); });
    var top = links[cur].closest('.mg-nav > details > ul > li');
    nav.querySelectorAll('.mg-nav > details > ul > li').forEach(function (li) { li.classList.toggle('open', li === top); });
    var r = main.getBoundingClientRect(), h = r.height - window.innerHeight;
    bar.style.width = Math.max(0, Math.min(100, h > 0 ? -r.top / h * 100 : 100)) + '%';
    if (wide.matches) {
      var a = links[cur];
      if (a.offsetTop < nav.scrollTop + 60 || a.offsetTop > nav.scrollTop + nav.clientHeight - 60)
        nav.scrollTop = a.offsetTop - 120;
    }
  }
  var t;
  window.addEventListener('scroll', function () { clearTimeout(t); t = setTimeout(update, 50); }, { passive: true });
  update();
})();
</script>
"""


def col_percents(body):
    """Replace pixel widths of <col> in each <colgroup> with percents."""
    def group(m):
        widths = [float(w) for w in re.findall(r'width:\s*([\d.]+)px', m.group(0))]
        total = sum(widths) or 1
        cols = "".join('<col style="width: %.1f%%">' % (w / total * 100) for w in widths)
        return "<colgroup>%s</colgroup>" % cols
    return re.sub(r'<colgroup[^>]*>.*?</colgroup>', group, body, flags=re.S)


def numbered(text):
    """'12. Title' -> '<span class="n">12</span>Title' (keeps '12.3.')."""
    m = re.match(r'^(\d+(?:\.\d+)*)\.\s+(.*)$', text, re.S)
    if not m:
        return '<span class="n"></span>' + text
    return '<span class="n">%s</span>%s' % (m.group(1), m.group(2))


def build_nav(toc, title, kicker, contents):
    """Build the side menu from the Asciidoctor TOC (two levels)."""
    items = []
    for li in re.findall(r'\n\t<li>(.*?)</li>(?=\n\t<li>|\n</ul>)', toc, re.S):
        href, text = re.match(r'<a href="([^"]+)">(.*?)</a>', li).groups()
        subs = re.findall(r'<a href="([^"]+)">(.*?)</a>', li)[1:]
        s = '<li><a href="%s">%s</a>' % (href, numbered(text))
        if subs:
            s += '<ul class="sub">' + "".join(
                '<li><a href="%s">%s</a></li>' % (h, numbered(t)) for h, t in subs) + '</ul>'
        items.append(s + '</li>')
    return ('<nav class="mg-nav" aria-label="Contents">\n'
            '<p class="mg-kicker">%s</p>\n<p class="mg-ntitle">%s</p>\n'
            '<div class="mg-progress"><span></span></div>\n'
            '<details open><summary>%s</summary>\n<ul>\n%s\n</ul>\n</details>\n</nav>'
            % (kicker, title, contents, "\n".join(items)))


def main():
    args = sys.argv[1:]
    kicker = "Article"
    if "--kicker" in args:
        i = args.index("--kicker")
        kicker = args[i + 1]
        del args[i:i + 2]
    src = args[0]
    out = args[1] if len(args) > 1 else src
    page = open(src, encoding="utf-8").read()
    head, rest = page.split(OPEN, 1)
    m = re.search(r'\s*</div>\s*</div>\s*</div>\s*</div>\s*</section>\s*$', rest)
    body, tail = rest[:m.start()], rest[m.start():]

    body = re.sub(r'<style>.*?</style>', '', body, flags=re.S)
    body = col_percents(body)
    body = re.sub(r'(<(?!col\b)[a-z0-9]+\b[^>]*?)\s+style="[^"]*"', r'\1', body)
    body = re.sub(r'<span>&nbsp;</span>', ' ', body)
    body = re.sub(r'\s*/>', '>', body)
    toc_m = re.search(r'<div class="toc" id="toc">.*?\n</ul>\s*</div>', body, re.S)
    toc = toc_m.group(0)
    body = body[:toc_m.start()] + body[toc_m.end():]
    body = re.sub(r'(<h2 id="[^"]+">)(\d+)\.\s+', r'\1<span class="n">\2.</span>', body)
    body = re.sub(r'(<table class="tableblock[^"]*">.*?</table>)', r'<div class="mg-table">\1</div>',
                  body, flags=re.S)
    body = re.sub(r'\n{3,}', '\n\n', body).strip()

    h1 = re.search(r'<h1>(.*?)</h1>', body, re.S).group(1)
    tt = re.search(r'<div id="toctitle">(.*?)</div>', toc, re.S)
    nav = build_nav(toc, h1, kicker, tt.group(1).strip() if tt else "Contents")

    new = (head + OPEN + "\n" + CSS + '<div class="mg mg-nojs">\n' + nav +
           '\n<article class="mg-main">\n' + body + '\n</article>\n</div>\n' + JS + tail)
    open(out, "w", encoding="utf-8", newline="\n").write(new)
    print("%s: %d -> %d bytes" % (out, len(page), len(new)))


if __name__ == "__main__":
    main()
