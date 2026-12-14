"""HTML of the page bodies: events for the checks, and the fixed translations of prepare.py.

A page body is the HTML between the front matter and the end of the file. Most pages carry
their navigation inside the body (breadcrumbs, the "Popular" list, share links), so the
Portuguese page has the same HTML with other texts:

  * tags, attributes and the contents of <script>, <style>, <code>, <pre> never change;
  * only the text nodes and the alt / title attributes are translated;
  * links stay English (/en/...): the layouts send them to the translation when it exists.
"""
import html
import re
from html.parser import HTMLParser

RAW = {"script", "style"}
CODE = {"code", "pre", "samp", "kbd"}
TRANSLATABLE_ATTRS = {"alt", "title", "aria-label"}

WS = re.compile(r"\s+")
TAG_RE = re.compile(r"(<[^>]+>)", re.S)   # the group keeps the tags in the result of split()
PH_RE = re.compile(r"(\x00\d+\x00)")      # the placeholders of _Protected, kept in the split
A_START = re.compile(r'<a\b[^>]*\bhref="([^"]*)"', re.I)
ATTR_RE = re.compile(r'\b(alt|title)="([^"]*)"', re.I)

MONTHS_FULL = {
    "january": "janeiro", "february": "fevereiro", "march": "março", "april": "abril", "may": "maio",
    "june": "junho", "july": "julho", "august": "agosto", "september": "setembro", "october": "outubro",
    "november": "novembro", "december": "dezembro",
}
MONTHS_ABBR = {
    "jan": "jan", "feb": "fev", "mar": "mar", "apr": "abr", "may": "mai", "jun": "jun", "jul": "jul",
    "aug": "ago", "sep": "set", "sept": "set", "oct": "out", "nov": "nov", "dec": "dez",
}
_M = r"(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)"
DATE_MDY = re.compile(r"\b" + _M + r"\.?\s+(\d{1,2})(?:st|nd|rd|th)?,\s+(\d{4})\b")
DATE_DMY = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + _M + r"\.?\s+(\d{4})\b")


def norm(s):
    """Text for comparisons: entities decoded, runs of whitespace -> one space, stripped."""
    return WS.sub(" ", html.unescape(s)).strip()


def translate_date(m, dmy=False):
    """"Nov 27, 2026" -> "27 de nov de 2026", "November 27, 2026" -> "27 de novembro de 2026",
    "17 Apr 2026" -> "17 abr 2026"."""
    if dmy:
        d, mon, y = m.group(1), m.group(2), m.group(3)
        mon = MONTHS_FULL.get(mon.lower()) or MONTHS_ABBR[mon.lower()]
        if mon in MONTHS_FULL.values():
            return "%d de %s de %s" % (int(d), mon, y)
        return "%d %s %s" % (int(d), mon, y)
    mon, d, y = m.group(1), m.group(2), m.group(3)
    if mon.lower() in MONTHS_FULL:
        return "%d de %s de %s" % (int(d), MONTHS_FULL[mon.lower()], y)
    return "%d de %s de %s" % (int(d), MONTHS_ABBR[mon.lower()], y)


def translate_dates(text):
    text = DATE_MDY.sub(translate_date, text)
    return DATE_DMY.sub(lambda m: translate_date(m, True), text)


class _Tok(HTMLParser):
    """Events: ("start", tag, attrs, selfclosing) / ("end", tag) / ("text", value) / ("raw", tag, value)
    / ("comment", value). Consecutive text and entities are one text event, entities decoded.
    Text events carry the number of open code elements (0 = normal text)."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.events = []
        self._buf = []
        self._raw = None
        self._code = 0

    def _clean(self, tag, attrs):
        # fragments (#anchor) are internal links: the Portuguese pages may translate them
        return tuple((k, v) for k, v in attrs if not (k == "href" and v and v.startswith("#")))

    def _flush(self):
        if self._buf:
            self.events.append(("text", "".join(self._buf), self._code))
            self._buf = []

    def handle_starttag(self, tag, attrs):
        self._flush()
        self.events.append(("start", tag, attrs, False))
        if tag in RAW:
            self._raw = (tag, [])
        elif tag in CODE:
            self._code += 1

    def handle_startendtag(self, tag, attrs):
        self._flush()
        self.events.append(("start", tag, attrs, True))

    def handle_endtag(self, tag):
        self._flush()
        if self._raw and self._raw[0] == tag:
            self.events.append(("raw", tag, "".join(self._raw[1])))
            self._raw = None
        self.events.append(("end", tag))
        if tag in CODE and self._code:
            self._code -= 1

    def handle_data(self, data):
        if self._raw:
            self._raw[1].append(data)
        else:
            self._buf.append(data)

    def handle_entityref(self, name):
        if not self._raw:
            self._buf.append(html.unescape("&%s;" % name))

    def handle_charref(self, name):
        if not self._raw:
            self._buf.append(html.unescape("&#%s;" % name))

    def handle_comment(self, data):
        self._flush()
        self.events.append(("comment", data))


def tokenize(body):
    t = _Tok()
    t.feed(body)
    t.close()
    t._flush()
    return t.events


def skeleton(events):
    """Everything but the texts: tags with their attributes, except alt / title values;
    the contents of script, style, code and pre as they are; comments."""
    out = []
    for e in events:
        if e[0] == "start":
            out.append(("start", e[1], tuple((k, v) for k, v in e[2] if k not in TRANSLATABLE_ATTRS and not (e[1] == "a" and k == "href" and v and v.startswith("#"))), e[3]))
        elif e[0] in ("end", "raw", "comment"):
            out.append(e)
    return out


class _Protected:
    """Replaces <script>, <style>, <code>, <pre> blocks by placeholders while texts are changed.
    HTML comments are masked too: a comment may contain a literal "<pre ..." (the AI skill page
    does), which the block regex would otherwise pair with the real closing tag."""

    RX = re.compile(r"(?is)(<(script|style|code|pre|samp|kbd)\b[^>]*>)(.*?)(</\2\s*>)")
    COMMENT = re.compile(r"<!--.*?-->", re.S)

    def __init__(self, s):
        self.blocks = []
        self.comments = []

        def keep_c(m):
            self.comments.append(m.group(0))
            return "\x01%d\x01" % (len(self.comments) - 1)

        def keep(m):
            self.blocks.append(m.group(0))
            return "\x00%d\x00" % (len(self.blocks) - 1)

        # comments first: a comment may contain a literal "<pre ..." that would
        # otherwise pair with the real closing tag and swallow half the page
        self.text = self.RX.sub(keep, self.COMMENT.sub(keep_c, s))

    def restore(self, s=None):
        s = self.text if s is None else s
        s = re.sub(r"\x00(\d+)\x00", lambda m: self.blocks[int(m.group(1))], s)
        return re.sub(r"\x01(\d+)\x01", lambda m: self.comments[int(m.group(1))], s)


def translate_fixed(body, en_rel, en_pages, titles, chrome, extra=None):
    """The English body with everything a rule can translate:

    * text nodes and alt / title values equal to a row of chrome.tsv, or of `extra`
      ({normalized English text: Portuguese}, the per-page translation pairs);
    * dates ("Nov 27, 2026", "November 27, 2026", "17 Apr 2026");
    * link texts equal to the title of the page they link to, and the own title of the page
      (the last breadcrumb, the title in the side column): the Portuguese title from titles.tsv.
    """
    p = _Protected(body)
    table = {norm(a): b for a, b in chrome}
    if extra:
        table.update(extra)
    own = en_pages.labels_of_file(en_rel)
    own_pt = titles.get(en_rel, {}).get("short")
    parts = TAG_RE.split(p.text)
    # parts: text, tag, text, tag, ...
    def one_core(core, i):
        """The Portuguese text for one text piece, or None when no rule matches it."""
        new = table.get(norm(core))
        if new is None:
            # the link text may equal the title of the page it links to; the <a> start tag is
            # somewhere to the left, after the icons (<i class="fa ..."></i>)
            href = None
            j = i - 1
            while j >= 1 and j >= i - 8:
                m = A_START.search(parts[j])
                if m:
                    href = m.group(1)
                    break
                if parts[j].lower().startswith("</a"):
                    break
                j -= 2
            if href:
                info = en_pages.by_url.get(href.rstrip("/"))
                if info and norm(core) in {norm(x) for x in info["labels"]}:
                    new = titles.get(info["file"], {}).get("short")
            if new is None and norm(core) in {norm(x) for x in own}:
                new = own_pt
        return new

    for i, part in enumerate(parts):
        if i % 2 == 1:
            parts[i] = ATTR_RE.sub(lambda m: '%s="%s"' % (m.group(1), table.get(norm(m.group(2)), m.group(2))), part)
            continue
        core = part.strip()
        if not core:
            continue
        if "\x00" not in part:
            lead, trail = part[:len(part) - len(part.lstrip())], part[len(part.rstrip()):]
            new = one_core(core, i)
            if new is None:
                new = translate_dates(core)
            parts[i] = lead + new + trail
        else:
            # a sentence with inline code: the placeholders stand for the <code> blocks;
            # translate each text segment around them, keep the placeholders as they are
            pieces = PH_RE.split(part)
            for k, piece in enumerate(pieces):
                if k % 2 == 1 or not piece.strip():
                    continue
                core = piece.strip()
                lead = piece[:len(piece) - len(piece.lstrip())]
                trail = piece[len(piece.rstrip()):]
                new = one_core(core, i)
                if new is None:
                    new = translate_dates(core)
                pieces[k] = lead + new + trail
            parts[i] = "".join(pieces)
    result = p.restore("".join(parts))
    # only texts and the translatable attributes change: the tag skeleton must be the same
    if skeleton(tokenize(result)) != skeleton(tokenize(body)):
        raise RuntimeError("translate_fixed: the tag skeleton of the body changed")
    return result


WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
# English words that a Portuguese text does not contain (the ones that exist in Portuguese too
# are left out: a, as, no, do, per, via ...).
ENGLISH_WORDS = set("""
the and of for with from to in on at is are was were be been this that these those you your we our
they their its by an not all new if then when which what how where please also can will may has have
had does did than only some any each both into over under after before here there more most very
much many so such yes up out about other again once while during between within without must should
would could does doesn don didn isn aren wasn weren who whom whose why
""".split())
# English words of the navigation of the pages (also in a text of two words).
NAV_WORDS = set("""
latest version release notes note download downloads support guide manual manuals tools drivers
community documentation available required date size description sources kits kit installer debug
previous next news events home popular category share search page free reference papers case studies
team members certified professionals report reports roadmap snapshot builds additional server
packages click here read see about how what all other more first last full embedded tarball
compressed recommended users custom includes included components binary symbols superserver
classic superclassic update updates language charset character characters sets collations white
presentations third party external links related information contact mailing lists links
""".split())
FILE_EXT = re.compile(r"\.(exe|zip|tar|gz|xz|bz2|7z|msi|deb|rpm|pdf|iso|jar|dll|docx?|xlsx?|png|jpe?g|svg|html?|txt)$", re.I)


def words_of(s):
    return [w.lower() for w in WORD.findall(s)]


def untranslated_candidates(events_en, events_pt, keep_en):
    """Text nodes of the Portuguese page that are still the English text: [(index, text)].
    Skipped: text in code elements, short texts without an English word, file names,
    the rows of keep-en.txt."""
    en = [e for e in events_en if e[0] == "text"]
    pt = [e for e in events_pt if e[0] == "text"]
    out = []
    for i, (a, b) in enumerate(zip(en, pt)):
        if a[2] or b[2]:
            continue
        s = norm(b[1])
        if not s or s != norm(a[1]) or s in keep_en or FILE_EXT.search(s):
            continue
        w = words_of(s)
        marks = set(w) & ENGLISH_WORDS
        if len(w) >= 3 and marks:
            out.append((i, s))
        elif len(w) == 2 and (marks or set(w) & NAV_WORDS):
            out.append((i, s))
    return out


def leftover_english(text):
    """A translated text node that still looks like an English sentence."""
    w = words_of(text)
    marks = set(w) & ENGLISH_WORDS
    return len(marks) >= 3 and not (set(w) & PORTUGUESE_WORDS)


PORTUGUESE_WORDS = set("não você uma para com por como mais muito já também até depois entre sobre sem ao aos às é são está tem seja foi foram pode podem deve devem na no naquele essa este isso".split())

# European Portuguese and the spelling before 1990: not used in Brazilian Portuguese.
PT_PT = ["ficheiro", "ficheiros", "ecrã", "ecrãs", "utilizador", "utilizadores", "equipa", "equipas",
         "registo", "registos", "planeamento", "controlo", "telemóvel", "óptimo", "objectivo",
         "actual", "direcção", "acção", "activo", "exacto", "contacto", "facto", "factos"]
