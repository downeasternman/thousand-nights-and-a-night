#!/usr/bin/env python3
"""Build Burton Annotated Edition EPUB 3 files for Supplemental Nights Vols 1-6 from Gutenberg pg3445-pg3450."""
import html
from html.parser import HTMLParser
import os
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = Path.home() / "Documents" / "Burton Editions" / "burton-editions" / "src"

SUPP_SPECS = [
    (1, 3445, "I",   "11", "Supplemental Nights, Vol. 1: The Sleeper and the Waker, The Ten Wazirs, and Ja'afar bin Yahya."),
    (2, 3446, "II",  "12", "Supplemental Nights, Vol. 2: Al-Malik al-Zahir Bibars and the Sixteen Captains of Police, and related tales."),
    (3, 3447, "III", "13", "Supplemental Nights, Vol. 3: Zayn al-Asnam, Alaeddin (Aladdin), Ali Baba and the Forty Thieves, and Prince Ahmad."),
    (4, 3448, "IV",  "14", "Supplemental Nights, Vol. 4: The Sultan of Al-Yaman, The Three Sharpers, and the Qazi and the Bhang-Eater."),
    (5, 3449, "V",   "15", "Supplemental Nights, Vol. 5: The King's Son of Sind, The Lovers of Syria, and Harun al-Rashid and the Youth Manjab."),
    (6, 3450, "VI",  "16", "Supplemental Nights, Vol. 6: Haykar the Sage, Al-Bundukani, The Tale of Attaf, and Prince Habib."),
]

CSS = """body { font-family: serif; line-height: 1.45; margin: 0 5%; }
h1, h2, h3 { text-align: center; font-weight: normal; margin: 1.4em 0 0.8em; }
h3.night { margin-top: 1.6em; font-style: italic; }
p { margin: 0.4em 0; text-indent: 1.2em; }
p.noindent, h1 + p, h2 + p, h3 + p { text-indent: 0; }
p.center, div.center { text-align: center; text-indent: 0; margin: 0.6em 0; }
p.right { text-align: right; text-indent: 0; margin: 0.2em 0 0.8em; }
.poem { font-size: 0.92em; line-height: 1.35; margin: 0.8em 0.4em; }
.poem .verse { text-indent: 0; margin: 0.15em 0 0.45em; }
p.invocation { text-align: center; text-indent: 0; }
nav.contents ol { list-style: none; padding-left: 0; }
nav.contents ol ol { padding-left: 1.1em; margin-top: 0.2em; }
nav.contents li { margin: 0.28em 0; }
nav.contents a { text-decoration: none; color: inherit; }
a.noteref { text-decoration: none; color: inherit; }
a.noteref sup { font-size: 0.72em; line-height: 0; vertical-align: super; font-weight: bold; }
section.footnotes { margin-top: 2em; padding-top: 0.8em; border-top: 1px solid #888; font-size: 0.9em; }
section.footnotes h3 { text-align: left; font-size: 0.95em; letter-spacing: 0.08em; text-transform: uppercase; }
aside.footnote { margin: 0 0 0.7em; }
aside.footnote p { text-indent: 0; }
span.fn-num { font-weight: bold; margin-right: 0.3em; }
a.fn-backref { text-decoration: none; margin-left: 0.35em; }
div.cover-page, div.title-page { text-align: center; margin: 0; padding: 0; }
div.title-page p { text-indent: 0; text-align: center; }
img { max-width: 100%; }
"""

NIGHT_RE = re.compile(
    r"^(?:When it was the\b.*\bNight|The\s+[A-Z][a-zA-Z\-\s]+?\bNight\b|Now when it was the\b.*\bNight)",
    re.I,
)

VOID_TAGS = {"br", "hr", "img"}
ALLOWED_TAGS = {
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "span", "blockquote", "pre",
    "em", "i", "strong", "b", "small", "sup", "sub", "u", "cite", "q",
    "ul", "ol", "li", "dl", "dt", "dd", "table", "thead", "tbody", "tr", "th", "td",
    "section", "aside", "nav", "figure", "figcaption", "a", "br", "hr",
}
ALLOWED_ATTRS = {"id", "class", "href", "epub:type", "colspan", "rowspan", "title"}

class XhtmlSanitizer(HTMLParser):
    """Parse arbitrary HTML fragment and emit strictly balanced, valid EPUB 3 XHTML."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []
        self.stack = []
        self.seen_ids = set()

    def _clean_attrs(self, tag, attrs):
        res = []
        for k, v in attrs:
            if not k:
                continue
            kl = k.lower()
            if kl not in ALLOWED_ATTRS:
                continue
            val = "" if v is None else str(v)
            if kl == "id":
                # Keep valid unique XML IDs
                val = re.sub(r"[^A-Za-z0-9_.\-:]", "_", val)
                if not val or not re.match(r"^[A-Za-z_]", val):
                    val = "id_" + val
                if val in self.seen_ids:
                    continue
                self.seen_ids.add(val)
            elif kl == "href":
                # Only keep internal fragment links (#fn-..., #fnref-..., #night-...)
                if not val.startswith("#"):
                    continue
            res.append(f' {kl}="{html.escape(val, quote=True)}"')
        return "".join(res)

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t not in ALLOWED_TAGS:
            return
        # Drop <a> unless it has href starting with #
        if t == "a":
            hrefs = [v for k, v in attrs if k and k.lower() == "href" and v and v.startswith("#")]
            if not hrefs:
                return
        attr_str = self._clean_attrs(t, attrs)
        if t in VOID_TAGS:
            self.out.append(f"<{t}{attr_str}/>")
            return
        # Auto-close <p> if another block tag opens inside <p>
        if t in ("p", "h1", "h2", "h3", "h4", "section", "aside", "div", "blockquote", "table", "ul", "ol") and self.stack and self.stack[-1] == "p":
            self.out.append("</p>")
            self.stack.pop()
        self.out.append(f"<{t}{attr_str}>")
        self.stack.append(t)

    def handle_startendtag(self, tag, attrs):
        t = tag.lower()
        if t in VOID_TAGS:
            attr_str = self._clean_attrs(t, attrs)
            self.out.append(f"<{t}{attr_str}/>")

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in VOID_TAGS or t not in ALLOWED_TAGS:
            return
        if t in self.stack:
            while self.stack:
                top = self.stack.pop()
                self.out.append(f"</{top}>")
                if top == t:
                    break

    def handle_data(self, data):
        # Strip invalid XML control characters
        data = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", data)
        self.out.append(html.escape(data, quote=False))

    def finish(self):
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)

def sanitize_to_xhtml(frag):
    p = XhtmlSanitizer()
    p.feed(frag)
    p.close()
    return p.finish()

def slugify(text, fallback):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:40].strip("-") or fallback)

def clean_text(s):
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()

def strip_pg_boilerplate(full_html):
    full_html = re.sub(r'<section[^>]*class="[^"]*pg-boilerplate[^"]*"[^>]*>.*?</section>', "", full_html, flags=re.S | re.I)
    full_html = re.sub(r'<header[^>]*id="pg-header"[^>]*>.*?</header>', "", full_html, flags=re.S | re.I)
    full_html = re.sub(r'<footer[^>]*id="pg-footer"[^>]*>.*?</footer>', "", full_html, flags=re.S | re.I)
    full_html = re.sub(r'<p[^>]*class="toc"[^>]*>.*?</p>', "", full_html, flags=re.S | re.I)
    return full_html

def parse_footnotes(fn_html):
    """Extract {num_str: [inner_html_paragraphs]} from the FOOTNOTES section."""
    notes = {}
    parts = re.split(r'<a\s+[^>]*id="linknote-(\d+)"[^>]*(?:/>|>\s*</a>)', fn_html, flags=re.I)
    for i in range(1, len(parts), 2):
        num = parts[i]
        chunk = parts[i + 1] if i + 1 < len(parts) else ""
        chunk = re.sub(r"<p>\s*$", "", chunk)
        ps = re.findall(r"<p[^>]*>(.*?)</p>", chunk, flags=re.S | re.I)
        cleaned_ps = []
        for idx, p in enumerate(ps):
            t = p.strip()
            if idx == 0:
                t = re.sub(r"^\s*\d+\s*\(\s*<a[^>]*>.*?</a>\s*\)\s*(?:<br\s*/?>)?\s*", "", t, flags=re.S | re.I)
                if t.startswith("["):
                    t = t[1:].lstrip()
            t = re.sub(r'<a\s+[^>]*class="pginternal"[^>]*>(.*?)</a>', r"\1", t, flags=re.S | re.I)
            if t.strip():
                cleaned_ps.append(t.strip())
        if cleaned_ps and cleaned_ps[-1].endswith("]"):
            cleaned_ps[-1] = cleaned_ps[-1][:-1].rstrip()
        notes[num] = cleaned_ps or [clean_text(chunk)]
    return notes

def convert_noterefs(frag):
    found = []
    def repl(m):
        num = m.group(1)
        if num not in found:
            found.append(num)
        return f'<a class="noteref" epub:type="noteref" href="#fn-{num}" id="fnref-{num}"><sup>{num}</sup></a>'

    frag = re.sub(
        r'<a\s+[^>]*href="[^"]*#linknote-(\d+)"[^>]*>.*?</a>',
        repl,
        frag,
        flags=re.S | re.I,
    )
    return frag, found

def wrap_and_validate(title, body_inner):
    doc = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">\n'
        f'<head><meta charset="utf-8"/><title>{html.escape(title)}</title>'
        '<link href="../css/stylesheet.css" rel="stylesheet" type="text/css"/></head>\n'
        f'<body>\n{body_inner}\n</body>\n</html>\n'
    )
    ET.fromstring(doc.encode("utf-8"))
    return doc

def build_volume(supp_num, pg_num, roman, vol16, desc):
    src_epub = SRC_DIR / f"pg{pg_num}.epub"
    out_dir = ROOT / "volumes" / f"supp-{supp_num:02d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_epub = out_dir / f"Supplemental-Nights-to-the-Book-of-the-Thousand-Nights-and-a-Night-Vol-{supp_num}.epub"
    cover_jpg = out_dir / "cover.jpg"

    z = zipfile.ZipFile(src_epub)
    xhtmls = sorted(
        (n for n in z.namelist() if re.search(r"-h-\d+\.htm\.xhtml$", n)),
        key=lambda s: int(re.search(r"-h-(\d+)\.", s).group(1)),
    )

    bodies = []
    for xn in xhtmls:
        raw = z.read(xn).decode("utf-8", errors="replace")
        m = re.search(r"<body[^>]*>(.*)</body>", raw, flags=re.S | re.I)
        bodies.append(m.group(1) if m else raw)
    full = strip_pg_boilerplate("\n".join(bodies))

    fn_match = re.search(r"<h2[^>]*>[^<]*FOOTNOTES[^<]*</h2>", full, flags=re.I)
    if fn_match:
        main_body = full[:fn_match.start()]
        fn_section = full[fn_match.start():]
        footnotes = parse_footnotes(fn_section)
    else:
        main_body = full
        footnotes = {}

    h2_iter = list(re.finditer(r"<h2[^>]*>(.*?)</h2>", main_body, flags=re.S | re.I))

    chapters = []
    used_slugs = set()

    def next_slug(base):
        s = base
        k = 2
        while s in used_slugs:
            s = f"{base}-{k}"
            k += 1
        used_slugs.add(s)
        return s

    night_counter = 0

    for idx, m in enumerate(h2_iter):
        h2_raw = m.group(1)
        h2_clean = clean_text(h2_raw)
        h2_title_clean = re.sub(r"\d+$", "", h2_clean).strip() or h2_clean
        seg_start = m.end()
        seg_end = h2_iter[idx + 1].start() if idx + 1 < len(h2_iter) else len(main_body)
        seg_body = main_body[seg_start:seg_end]

        if re.match(r"^(?:By Richard F\. Burton|Original (?:List|Table )?of Contents|Contents of|SUPPLEMENTAL NIGHTS TO THE BOOK|SUPPLEMENTAL NIGHTS$|THE (?:ELEVENTH|TWELFTH|THIRTEENTH|FOURTEENTH|FIFTEENTH|SIXTEENTH) VOLUME)", h2_title_clean, re.I):
            if len(clean_text(seg_body)) < 300:
                continue

        if NIGHT_RE.match(h2_title_clean) and chapters:
            night_counter += 1
            nid = f"night-{night_counter}"
            night_h3 = f'<h3 class="night" id="{nid}">{h2_raw.strip()}</h3>'
            chapters[-1]["html_parts"].append(night_h3)
            chapters[-1]["html_parts"].append(seg_body)
            chapters[-1]["nights"].append((nid, h2_title_clean.rstrip(",")))
        else:
            slug = next_slug(slugify(h2_title_clean, f"ch-{len(chapters)+1:02d}"))
            ch_h2 = f"<h2>{h2_raw.strip()}</h2>"
            chapters.append({
                "title": h2_title_clean,
                "slug": slug,
                "html_parts": [ch_h2, seg_body],
                "nights": [],
            })

    built_chapters = []
    total_fn_linked = 0
    for ch in chapters:
        raw_inner = "\n".join(ch["html_parts"])
        raw_inner, fn_nums = convert_noterefs(raw_inner)
        inner = sanitize_to_xhtml(raw_inner)

        if fn_nums:
            fn_blocks = ['<section class="footnotes" epub:type="footnotes">', '<h3>Notes</h3>']
            for num in fn_nums:
                ps = footnotes.get(num)
                if ps:
                    total_fn_linked += 1
                    p0 = sanitize_to_xhtml(ps[0])
                    fn_blocks.append(
                        f'<aside class="footnote" epub:type="footnote" id="fn-{num}">'
                        f'<p><span class="fn-num">{num}.</span> {p0} '
                        f'<a class="fn-backref" href="#fnref-{num}">&#8617;</a></p>'
                    )
                    for extra_p in ps[1:]:
                        fn_blocks.append(f"<p>{sanitize_to_xhtml(extra_p)}</p>")
                    fn_blocks.append("</aside>")
            fn_blocks.append("</section>")
            inner = inner + "\n" + "\n".join(fn_blocks)

        xhtml = wrap_and_validate(ch["title"], inner)
        built_chapters.append({
            "slug": ch["slug"],
            "href": f"text/{ch['slug']}.xhtml",
            "title": ch["title"],
            "nights": ch["nights"],
            "xhtml": xhtml,
        })

    book_title = f"Supplemental Nights to the Book of the Thousand Nights and a Night, Vol. {supp_num}"
    book_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://github.com/downeasternman/thousand-nights-and-a-night/supp-{supp_num}"))
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    cover_xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">\n'
        '<head><meta charset="utf-8"/><title>Cover</title><link href="../css/stylesheet.css" rel="stylesheet" type="text/css"/></head>\n'
        '<body><div class="cover-page"><img src="../images/cover.jpg" alt="Cover"/></div></body>\n</html>\n'
    )

    titlepage_xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">\n'
        '<head><meta charset="utf-8"/><title>Title Page</title><link href="../css/stylesheet.css" rel="stylesheet" type="text/css"/></head>\n'
        '<body><div class="title-page">\n'
        f'<h1><em>SUPPLEMENTAL NIGHTS</em><br/>to the Book of the<br/>Thousand Nights and a Night<br/>&#160;<br/>VOLUME {roman}</h1>\n'
        '<h2>BY RICHARD F. BURTON</h2>\n'
        f'<p class="center">Volume {vol16} of the Complete 16-Volume Edition</p>\n'
        '<p class="center">Burton Annotated Edition &#183; Linked Notes</p>\n'
        '</div></body>\n</html>\n'
    )

    nav_items = ['<li><a href="text/contents.xhtml">Contents</a></li>']
    contents_items = []
    for ch in built_chapters:
        t_esc = html.escape(ch["title"])
        if ch["nights"]:
            sub_nav = "\n".join(f'<li><a href="{ch["href"]}#{nid}">{html.escape(nt)}</a></li>' for nid, nt in ch["nights"])
            nav_items.append(f'<li><a href="{ch["href"]}">{t_esc}</a>\n<ol>\n{sub_nav}\n</ol>\n</li>')
            sub_con = "\n".join(f'<li><a href="{ch["slug"]}.xhtml#{nid}">{html.escape(nt)}</a></li>' for nid, nt in ch["nights"])
            contents_items.append(f'<li><a href="{ch["slug"]}.xhtml">{t_esc}</a>\n<ol>\n{sub_con}\n</ol>\n</li>')
        else:
            nav_items.append(f'<li><a href="{ch["href"]}">{t_esc}</a></li>')
            contents_items.append(f'<li><a href="{ch["slug"]}.xhtml">{t_esc}</a></li>')

    nav_xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">\n'
        '<head><meta charset="utf-8"/><title>Contents</title></head>\n'
        '<body><nav epub:type="toc" id="toc"><h1>Contents</h1>\n<ol>\n' + "\n".join(nav_items) + '\n</ol>\n</nav></body>\n</html>\n'
    )
    ET.fromstring(nav_xhtml.encode("utf-8"))

    contents_xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="en" lang="en">\n'
        '<head><meta charset="utf-8"/><title>Contents</title><link href="../css/stylesheet.css" rel="stylesheet" type="text/css"/></head>\n'
        '<body><h1>Contents</h1>\n<nav class="contents"><ol>\n' + "\n".join(contents_items) + '\n</ol></nav></body>\n</html>\n'
    )
    ET.fromstring(contents_xhtml.encode("utf-8"))

    ncx_points = []
    play_order = 1
    ncx_points.append(
        f'<navPoint id="np-{play_order}" playOrder="{play_order}"><navLabel><text>Contents</text></navLabel><content src="text/contents.xhtml"/></navPoint>'
    )
    for ch in built_chapters:
        play_order += 1
        ncx_points.append(
            f'<navPoint id="np-{play_order}" playOrder="{play_order}"><navLabel><text>{html.escape(ch["title"])}</text></navLabel><content src="{ch["href"]}"/></navPoint>'
        )
    toc_ncx = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        f'<head><meta name="dtb:uid" content="urn:uuid:{book_uuid}"/><meta name="dtb:depth" content="1"/></head>\n'
        f'<docTitle><text>{html.escape(book_title)}</text></docTitle>\n'
        '<navMap>\n' + "\n".join(ncx_points) + '\n</navMap>\n</ncx>\n'
    )
    ET.fromstring(toc_ncx.encode("utf-8"))

    manifest_lines = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '<item id="css" href="css/stylesheet.css" media-type="text/css"/>',
        '<item id="cover-image" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>',
        '<item id="cover" href="text/cover.xhtml" media-type="application/xhtml+xml"/>',
        '<item id="titlepage" href="text/titlepage.xhtml" media-type="application/xhtml+xml"/>',
        '<item id="contents" href="text/contents.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine_lines = [
        '<itemref idref="cover"/>',
        '<itemref idref="titlepage"/>',
        '<itemref idref="contents"/>',
    ]
    for idx, ch in enumerate(built_chapters, start=1):
        cid = f"ch-{idx:03d}"
        manifest_lines.append(f'<item id="{cid}" href="{ch["href"]}" media-type="application/xhtml+xml"/>')
        spine_lines.append(f'<itemref idref="{cid}"/>')

    content_opf = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">\n'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'<dc:identifier id="bookid">urn:uuid:{book_uuid}</dc:identifier>\n'
        f'<dc:title>{html.escape(book_title)}</dc:title>\n'
        '<dc:creator>Richard Francis Burton</dc:creator>\n'
        '<dc:language>en</dc:language>\n'
        '<dc:publisher>Burton annotated edition</dc:publisher>\n'
        '<dc:date>1886-01-01</dc:date>\n'
        f'<dc:description>{html.escape(desc)}</dc:description>\n'
        f'<meta property="dcterms:modified">{modified}</meta>\n'
        '<meta name="cover" content="cover-image"/>\n'
        '</metadata>\n'
        '<manifest>\n' + "\n".join(manifest_lines) + '\n</manifest>\n'
        '<spine toc="ncx">\n' + "\n".join(spine_lines) + '\n</spine>\n'
        '</package>\n'
    )
    ET.fromstring(content_opf.encode("utf-8"))

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>\n'
        '</container>\n'
    )

    with zipfile.ZipFile(out_epub, "w") as oz:
        oz.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        oz.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/toc.ncx", toc_ncx, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/css/stylesheet.css", CSS, compress_type=zipfile.ZIP_DEFLATED)
        oz.write(cover_jpg, "OEBPS/images/cover.jpg", compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/text/cover.xhtml", cover_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/text/titlepage.xhtml", titlepage_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/text/contents.xhtml", contents_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        for ch in built_chapters:
            oz.writestr(f"OEBPS/{ch['href']}", ch["xhtml"], compress_type=zipfile.ZIP_DEFLATED)

    print(
        f"Built Supp {supp_num} ({out_epub.name}): "
        f"{out_epub.stat().st_size:,} bytes | {len(built_chapters)} chapters | "
        f"{night_counter} nights | {total_fn_linked}/{len(footnotes)} footnotes linked"
    )

def main():
    for spec in SUPP_SPECS:
        build_volume(*spec)

if __name__ == "__main__":
    main()
