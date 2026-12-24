#!/usr/bin/env python3
"""Build museum-grade Coffee Table Art Book EPUB 3 with all 920 illustrations, story titles, and captions."""
import html
import io
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
PROMPTS_MD = ROOT / "prompts" / "illustrated-nights-image-prompts.md"
ASPECTS_MD = ROOT / "prompts" / "batch-names-and-aspects.md"
PNG_DIR = Path.home() / "Documents" / "Burton Editions" / "illustrated-nights-image-prompts" / "batch-output"
GALLERY_DIR = ROOT / "gallery"
COVER_PATH = GALLERY_DIR / "cover.jpg"
OUT_EPUB = GALLERY_DIR / "The-Thousand-Nights-and-a-Night-Art-Book.epub"

VOL_META = [
    ("1",              "vol-01",  "Volume I",              "The Book of the Thousand Nights and a Night — Volume I"),
    ("2",              "vol-02",  "Volume II",             "The Book of the Thousand Nights and a Night — Volume II"),
    ("3",              "vol-03",  "Volume III",            "The Book of the Thousand Nights and a Night — Volume III"),
    ("4",              "vol-04",  "Volume IV",             "The Book of the Thousand Nights and a Night — Volume IV"),
    ("5",              "vol-05",  "Volume V",              "The Book of the Thousand Nights and a Night — Volume V"),
    ("6",              "vol-06",  "Volume VI",             "The Book of the Thousand Nights and a Night — Volume VI"),
    ("7",              "vol-07",  "Volume VII",            "The Book of the Thousand Nights and a Night — Volume VII"),
    ("8",              "vol-08",  "Volume VIII",           "The Book of the Thousand Nights and a Night — Volume VIII"),
    ("9",              "vol-09",  "Volume IX",             "The Book of the Thousand Nights and a Night — Volume IX"),
    ("10",             "vol-10",  "Volume X",              "The Book of the Thousand Nights and a Night — Volume X"),
    ("Supplemental 3", "supp-03", "Supplemental Vol. III", "Supplemental Nights — Volume III (Aladdin, Ali Baba & More)"),
]

ART_CSS = """body {
  font-family: Georgia, "Palatino Linotype", "Book Antiqua", Palatino, serif;
  line-height: 1.5;
  margin: 0 5%;
}
div.cover-page { text-align: center; margin: 0; padding: 0; }
div.cover-page img { max-width: 100%; max-height: 98vh; width: auto; height: auto; }

div.title-page {
  text-align: center;
  margin: 8% auto 4%;
  max-width: 34em;
}
.kicker {
  font-size: 0.78em;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: #9e7d3b;
  margin: 0 0 0.9em;
}
div.title-page h1 {
  font-weight: normal;
  font-size: 2.0em;
  line-height: 1.2;
  letter-spacing: 0.04em;
  margin: 0.2em 0 0.4em;
}
div.title-page .subtitle {
  font-style: italic;
  font-size: 1.1em;
  margin: 0.4em 0 1.4em;
}
.ornament {
  width: 6em;
  height: 1px;
  border: 0;
  border-top: 1px solid #b5924c;
  margin: 1.2em auto;
}
.colophon {
  font-size: 0.88em;
  line-height: 1.55;
  margin: 1.8em auto 0;
  max-width: 30em;
  text-align: center;
}

section.vol-divider {
  text-align: center;
  margin: 10% auto 4%;
  max-width: 34em;
}
section.vol-divider h1 {
  font-weight: normal;
  font-size: 1.75em;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  margin: 0.2em 0 0.35em;
}
section.vol-divider .vol-sub {
  font-style: italic;
  font-size: 1.02em;
  margin: 0 0 1.2em;
}
section.vol-divider .vol-stats {
  font-size: 0.82em;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #9e7d3b;
  margin: 0.8em 0 1.6em;
}
ul.vol-tales {
  list-style: none;
  padding: 0;
  margin: 1.2em auto 0;
  text-align: center;
  font-size: 0.9em;
  line-height: 1.65;
}
ul.vol-tales li { margin: 0.15em 0; }
ul.vol-tales a { text-decoration: none; color: inherit; }

header.story-head {
  text-align: center;
  margin: 1.2em auto 1.8em;
  padding-bottom: 0.8em;
  border-bottom: 1px solid rgba(181, 146, 76, 0.45);
  max-width: 38em;
}
header.story-head h2 {
  font-weight: normal;
  font-size: 1.38em;
  line-height: 1.28;
  letter-spacing: 0.03em;
  margin: 0.25em 0 0.35em;
}
header.story-head .story-meta {
  font-size: 0.78em;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #9e7d3b;
  margin: 0;
}

figure.plate {
  margin: 1.4em auto 2.4em;
  padding: 0;
  text-align: center;
  break-inside: avoid;
  page-break-inside: avoid;
  max-width: 44em;
}
figure.plate div.frame {
  margin: 0 auto;
  text-align: center;
}
figure.plate img {
  max-width: 100%;
  max-height: 75vh;
  width: auto;
  height: auto;
  display: block;
  margin: 0 auto;
  border: 1px solid rgba(181, 146, 76, 0.38);
}
figure.plate figcaption {
  margin: 0.65em auto 0;
  max-width: 36em;
  text-align: center;
}
.plate-meta {
  display: block;
  font-size: 0.72em;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: #9e7d3b;
  margin-bottom: 0.3em;
}
.plate-caption {
  display: block;
  font-size: 0.94em;
  font-style: italic;
  line-height: 1.45;
}

nav.contents h1 {
  text-align: center;
  font-weight: normal;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  margin: 1em 0 1.2em;
}
nav.contents ol { list-style: none; padding-left: 0; }
nav.contents > ol > li { margin: 0.85em 0 0.35em; font-weight: bold; }
nav.contents ol ol { padding-left: 1.2em; margin-top: 0.25em; font-weight: normal; font-size: 0.92em; }
nav.contents ol ol li { margin: 0.22em 0; }
nav.contents a { text-decoration: none; color: inherit; }
"""

def load_font(names, size):
    dirs = [Path("/System/Library/Fonts/Supplemental"), Path("/System/Library/Fonts")]
    for name in names:
        for d in dirs:
            p = d / name
            if p.is_file():
                try:
                    return ImageFont.truetype(str(p), size)
                except Exception:
                    pass
    return ImageFont.load_default()

def draw_centered(draw, text, y, font, fill, W, line_spacing=14):
    cur_y = y
    for line in text.split("\n"):
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text(((W - tw) / 2, cur_y), line, font=font, fill=fill)
        cur_y += th + line_spacing
    return cur_y

def generate_cover():
    W, H = 1000, 1500
    bg_top = (14, 17, 28)
    bg_mid = (22, 26, 42)
    gold = (218, 182, 102)
    gold_dim = (146, 118, 62)
    cream = (247, 239, 222)

    img = Image.new("RGB", (W, H), bg_top)
    draw = ImageDraw.Draw(img)

    for y in range(H):
        t = abs(y - H * 0.44) / (H * 0.56)
        f = max(0.0, 1.0 - t ** 1.5)
        c = tuple(int(bg_top[i] + (bg_mid[i] - bg_top[i]) * f) for i in range(3))
        draw.line([(0, y), (W, y)], fill=c)

    # Triple museum gold frame
    draw.rectangle([42, 42, W - 42, H - 42], outline=gold, width=4)
    draw.rectangle([60, 60, W - 60, H - 60], outline=gold_dim, width=2)
    draw.rectangle([74, 74, W - 74, H - 74], outline=gold, width=3)

    # Corner gold stars / diamonds
    for cx, cy in [(74, 74), (W - 74, 74), (74, H - 74), (W - 74, H - 74)]:
        r = 16
        draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=gold)
        draw.polygon([(cx, cy - 7), (cx + 7, cy), (cx, cy + 7), (cx - 7, cy)], fill=bg_top)

    # Geometric crescent/medallion motif at top center
    mx, my = W // 2, 220
    draw.ellipse([mx - 58, my - 58, mx + 58, my + 58], outline=gold, width=3)
    draw.ellipse([mx - 44, my - 44, mx + 44, my + 44], outline=gold_dim, width=1)
    # 8-point star inside medallion
    import math
    pts = []
    for k in range(16):
        ang = k * math.pi / 8
        rad = 34 if k % 2 == 0 else 15
        pts.append((mx + rad * math.cos(ang), my + rad * math.sin(ang)))
    draw.polygon(pts, fill=gold)

    f_kicker = load_font(["Georgia.ttf", "Baskerville.ttc"], 26)
    f_title = load_font(["Georgia Bold.ttf", "Baskerville.ttc"], 66)
    f_sub = load_font(["Georgia Italic.ttf", "Baskerville.ttc"], 34)
    f_body = load_font(["Georgia.ttf", "Baskerville.ttc"], 28)
    f_foot = load_font(["Georgia.ttf", "Baskerville.ttc"], 22)

    draw_centered(draw, "AN ILLUSTRATED GALLERY EDITION", 330, f_kicker, gold, W)
    draw.line([(240, 384), (W - 240, 384)], fill=gold_dim, width=2)

    draw_centered(draw, "THE THOUSAND\nNIGHTS AND\nA NIGHT", 445, f_title, cream, W, line_spacing=20)
    draw_centered(draw, "The Coffee Table Art Book", 740, f_sub, gold, W)

    # Ornamental divider
    ym = 835
    draw.line([(180, ym), (W - 180, ym)], fill=gold, width=2)
    draw.polygon([(W // 2, ym - 12), (W // 2 + 16, ym), (W // 2, ym + 12), (W // 2 - 16, ym)], fill=gold)

    draw_centered(draw, "920 Story Plates & Captions", 895, f_body, cream, W)
    draw_centered(draw, "Volumes I–X  ·  Supplemental Volume III", 955, f_sub, gold, W)
    draw_centered(draw, "After the Unexpurgated Translation of\nSir Richard Francis Burton", 1045, f_body, cream, W, line_spacing=12)

    draw.line([(240, 1295), (W - 240, 1295)], fill=gold_dim, width=1)
    draw_centered(draw, "BURTON ANNOTATED EDITION", 1326, f_foot, gold, W)

    GALLERY_DIR.mkdir(parents=True, exist_ok=True)
    img.save(COVER_PATH, format="JPEG", quality=92, optimize=True, progressive=True)
    print(f"Generated Art Book cover: {COVER_PATH} ({COVER_PATH.stat().st_size:,} bytes)")

def load_entries():
    md = PROMPTS_MD.read_text(encoding="utf-8")
    blocks = re.split(r"^### Image ", md, flags=re.M)[1:]
    asp = ASPECTS_MD.read_text(encoding="utf-8")
    rows = re.findall(r"^\| \x60([^\x60]+)\x60 \| (2:3|3:2) \| (.*) \|$", asp, re.M)
    assert len(blocks) == 920 and len(rows) == 920

    entries = []
    for b, (png_name, aspect, _) in zip(blocks, rows):
        num = int(b.split("\n", 1)[0].strip())
        vol = re.search(r"^- Volume: (.*)$", b, re.M).group(1).strip()
        tale = re.search(r"^- Tale: (.*)$", b, re.M).group(1).strip()
        nm = re.search(r"^- Night marker: (.*)$", b, re.M)
        night = nm.group(1).strip() if nm else "none"
        caption = re.search(r"^- Caption: (.*)$", b, re.M).group(1).strip()
        jpg_name = png_name.rsplit(".", 1)[0] + ".jpg"
        entries.append({
            "num": num,
            "vol": vol,
            "tale": tale,
            "night": night,
            "caption": caption,
            "png_name": png_name,
            "jpg_name": jpg_name,
        })
    return entries

def encode_plate(png_path, max_edge=960, quality=78):
    im = Image.open(png_path)
    if im.mode != "RGB":
        im = im.convert("RGB")
    w, h = im.size
    if max(w, h) > max_edge:
        scale = max_edge / float(max(w, h))
        im = im.resize((int(round(w * scale)), int(round(h * scale))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()

def wrap_xhtml(title, body):
    doc = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">\n'
        f'<head><meta charset="utf-8"/><title>{html.escape(title)}</title>'
        '<link href="../css/stylesheet.css" rel="stylesheet" type="text/css"/></head>\n'
        f'<body>\n{body}\n</body>\n</html>\n'
    )
    ET.fromstring(doc.encode("utf-8"))
    return doc

def build_art_book(max_edge=960, quality=78):
    entries = load_entries()
    by_vol = {}
    for e in entries:
        by_vol.setdefault(e["vol"], []).append(e)

    # Group each volume's entries into consecutive tale chapters (preserving exact reading order 1..920)
    vol_chapters = []  # list of (vol_info, divider_dict, [story_dicts])
    total_stories = 0
    for vol_key, vol_slug, vol_short, vol_long in VOL_META:
        ventries = by_vol[vol_key]
        groups = []
        for e in ventries:
            if groups and groups[-1]["tale"] == e["tale"]:
                groups[-1]["plates"].append(e)
            else:
                groups.append({"tale": e["tale"], "plates": [e]})

        story_docs = []
        for sidx, g in enumerate(groups, start=1):
            total_stories += 1
            href = f"text/{vol_slug}-s{sidx:03d}.xhtml"
            n_plates = len(g["plates"])
            plate_word = "Plate" if n_plates == 1 else "Plates"
            parts = [
                '<header class="story-head">',
                f'<p class="story-meta">{html.escape(vol_short)} &#183; {n_plates} {plate_word}</p>',
                f'<h2>{html.escape(g["tale"])}</h2>',
                '</header>',
            ]
            for pl in g["plates"]:
                nm = pl["night"]
                if nm.lower() not in ("none", "", "n/a"):
                    # Clean concise night label
                    nm_clean = re.sub(r"^(?:When it was the|Now when it was the)\s+", "", nm, flags=re.I).rstrip(",")
                    meta_line = f'Plate {pl["num"]} &#183; {html.escape(nm_clean)}'
                else:
                    meta_line = f'Plate {pl["num"]}'
                parts.append(
                    f'<figure class="plate" id="plate-{pl["num"]:03d}">'
                    f'<div class="frame"><img src="../images/{html.escape(pl["jpg_name"])}" alt="{html.escape(pl["caption"], quote=True)}"/></div>'
                    f'<figcaption>'
                    f'<span class="plate-meta">{meta_line}</span>'
                    f'<span class="plate-caption">{html.escape(pl["caption"])}</span>'
                    f'</figcaption>'
                    f'</figure>'
                )
            story_docs.append({
                "id": f"{vol_slug}-s{sidx:03d}",
                "href": href,
                "title": g["tale"],
                "xhtml": wrap_xhtml(g["tale"], "\n".join(parts)),
            })

        # Volume divider page
        div_href = f"text/{vol_slug}-divider.xhtml"
        tale_links = "\n".join(
            f'<li><a href="{sd["href"].split("/")[-1]}">{html.escape(sd["title"])}</a></li>'
            for sd in story_docs
        )
        div_body = (
            '<section class="vol-divider">\n'
            f'<p class="kicker">Gallery Section</p>\n'
            f'<h1>{html.escape(vol_short)}</h1>\n'
            f'<p class="vol-sub">{html.escape(vol_long)}</p>\n'
            '<hr class="ornament"/>\n'
            f'<p class="vol-stats">{len(story_docs)} Stories &#183; {len(ventries)} Plates</p>\n'
            f'<ul class="vol-tales">\n{tale_links}\n</ul>\n'
            '</section>'
        )
        divider_doc = {
            "id": f"{vol_slug}-divider",
            "href": div_href,
            "title": vol_short,
            "xhtml": wrap_xhtml(vol_long, div_body),
        }
        vol_chapters.append((vol_short, vol_long, divider_doc, story_docs))

    book_title = "The Thousand Nights and a Night: The Illustrated Art Book (920 Plates)"
    book_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/downeasternman/thousand-nights-and-a-night/art-book"))
    modified = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    cover_xhtml = wrap_xhtml("Cover", '<div class="cover-page"><img src="../images/cover.jpg" alt="Cover"/></div>')
    titlepage_body = (
        '<div class="title-page">\n'
        '<p class="kicker">An Illustrated Gallery Edition</p>\n'
        '<h1>The Book of the<br/>Thousand Nights and a Night</h1>\n'
        '<p class="subtitle">The Coffee Table Art Book</p>\n'
        '<hr class="ornament"/>\n'
        f'<p><strong>920 Plates &amp; Captions</strong> across <strong>{total_stories} Tales</strong></p>\n'
        '<p>Covering Volumes I–X &amp; Supplemental Volume III<br/>after the Unexpurgated Translation of Sir Richard Francis Burton</p>\n'
        '<p class="colophon">Designed as a visual companion to the complete 16-volume Burton Annotated Edition. '
        'Every plate is presented in reading order with its story title, Night marker, and scene caption—without the full text prose—for effortless browsing on tablets, e-readers, and desktops.</p>\n'
        '</div>'
    )
    titlepage_xhtml = wrap_xhtml("Title Page", titlepage_body)

    # Nested TOC (Volume -> Stories)
    nav_ol = ['<li><a href="text/contents.xhtml">Contents</a></li>']
    con_ol = []
    ncx_points = [
        '<navPoint id="np-1" playOrder="1"><navLabel><text>Contents</text></navLabel><content src="text/contents.xhtml"/></navPoint>'
    ]
    play_order = 1

    for vol_short, vol_long, div_doc, sdocs in vol_chapters:
        play_order += 1
        sub_nav = "\n".join(f'<li><a href="{sd["href"]}">{html.escape(sd["title"])}</a></li>' for sd in sdocs)
        nav_ol.append(f'<li><a href="{div_doc["href"]}">{html.escape(vol_short)}</a>\n<ol>\n{sub_nav}\n</ol>\n</li>')

        sub_con = "\n".join(f'<li><a href="{sd["href"].split("/")[-1]}">{html.escape(sd["title"])}</a></li>' for sd in sdocs)
        con_ol.append(f'<li><a href="{div_doc["href"].split("/")[-1]}">{html.escape(vol_long)}</a>\n<ol>\n{sub_con}\n</ol>\n</li>')

        ncx_points.append(
            f'<navPoint id="np-{play_order}" playOrder="{play_order}"><navLabel><text>{html.escape(vol_short)}</text></navLabel><content src="{div_doc["href"]}"/></navPoint>'
        )

    nav_xhtml = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en">\n'
        '<head><meta charset="utf-8"/><title>Contents</title></head>\n'
        '<body><nav epub:type="toc" id="toc"><h1>Contents</h1>\n<ol>\n' + "\n".join(nav_ol) + '\n</ol>\n</nav></body>\n</html>\n'
    )
    ET.fromstring(nav_xhtml.encode("utf-8"))

    contents_xhtml = wrap_xhtml(
        "Contents",
        '<nav class="contents"><h1>Gallery Contents</h1>\n<ol>\n' + "\n".join(con_ol) + '\n</ol></nav>'
    )

    toc_ncx = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">\n'
        f'<head><meta name="dtb:uid" content="urn:uuid:{book_uuid}"/><meta name="dtb:depth" content="2"/></head>\n'
        f'<docTitle><text>{html.escape(book_title)}</text></docTitle>\n'
        '<navMap>\n' + "\n".join(ncx_points) + '\n</navMap>\n</ncx>\n'
    )
    ET.fromstring(toc_ncx.encode("utf-8"))

    manifest = [
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
        '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
        '<item id="css" href="css/stylesheet.css" media-type="text/css"/>',
        '<item id="cover-image" href="images/cover.jpg" media-type="image/jpeg" properties="cover-image"/>',
        '<item id="cover" href="text/cover.xhtml" media-type="application/xhtml+xml"/>',
        '<item id="titlepage" href="text/titlepage.xhtml" media-type="application/xhtml+xml"/>',
        '<item id="contents" href="text/contents.xhtml" media-type="application/xhtml+xml"/>',
    ]
    spine = [
        '<itemref idref="cover"/>',
        '<itemref idref="titlepage"/>',
        '<itemref idref="contents"/>',
    ]

    for _, _, div_doc, sdocs in vol_chapters:
        manifest.append(f'<item id="{div_doc["id"]}" href="{div_doc["href"]}" media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="{div_doc["id"]}"/>')
        for sd in sdocs:
            manifest.append(f'<item id="{sd["id"]}" href="{sd["href"]}" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="{sd["id"]}"/>')

    for e in entries:
        manifest.append(f'<item id="img-{e["num"]:03d}" href="images/{e["jpg_name"]}" media-type="image/jpeg"/>')

    content_opf = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid">\n'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
        f'<dc:identifier id="bookid">urn:uuid:{book_uuid}</dc:identifier>\n'
        f'<dc:title>{html.escape(book_title)}</dc:title>\n'
        '<dc:creator>Richard Francis Burton</dc:creator>\n'
        '<dc:language>en</dc:language>\n'
        '<dc:publisher>Burton annotated edition</dc:publisher>\n'
        '<dc:date>2026-12-24</dc:date>\n'
        '<dc:description>Coffee table art book featuring all 920 story plates, titles, and captions from Volumes 1–10 and Supplemental Volume 3 of Burton’s Thousand Nights and a Night.</dc:description>\n'
        f'<meta property="dcterms:modified">{modified}</meta>\n'
        '<meta name="cover" content="cover-image"/>\n'
        '</metadata>\n'
        '<manifest>\n' + "\n".join(manifest) + '\n</manifest>\n'
        '<spine toc="ncx">\n' + "\n".join(spine) + '\n</spine>\n'
        '</package>\n'
    )
    ET.fromstring(content_opf.encode("utf-8"))

    container_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>\n'
        '</container>\n'
    )

    with zipfile.ZipFile(OUT_EPUB, "w") as oz:
        oz.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        oz.writestr("META-INF/container.xml", container_xml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/content.opf", content_opf, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/nav.xhtml", nav_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/toc.ncx", toc_ncx, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/css/stylesheet.css", ART_CSS, compress_type=zipfile.ZIP_DEFLATED)
        oz.write(COVER_PATH, "OEBPS/images/cover.jpg", compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/text/cover.xhtml", cover_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/text/titlepage.xhtml", titlepage_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        oz.writestr("OEBPS/text/contents.xhtml", contents_xhtml, compress_type=zipfile.ZIP_DEFLATED)
        for _, _, div_doc, sdocs in vol_chapters:
            oz.writestr(f"OEBPS/{div_doc['href']}", div_doc["xhtml"], compress_type=zipfile.ZIP_DEFLATED)
            for sd in sdocs:
                oz.writestr(f"OEBPS/{sd['href']}", sd["xhtml"], compress_type=zipfile.ZIP_DEFLATED)
        for e in entries:
            jpg = encode_plate(PNG_DIR / e["png_name"], max_edge=max_edge, quality=quality)
            oz.writestr(f"OEBPS/images/{e['jpg_name']}", jpg, compress_type=zipfile.ZIP_DEFLATED)

    size_mb = OUT_EPUB.stat().st_size / (1024 * 1024)
    print(f"Built Art Book ({max_edge}px, q={quality}): {OUT_EPUB.name} | {size_mb:.2f} MB | {total_stories} story chapters | 920 plates")
    if size_mb > 88.0 and max_edge > 820:
        print("Exceeds 88 MB target; rebuilding at 840px q=74...")
        return build_art_book(max_edge=840, quality=74)

def main():
    generate_cover()
    build_art_book(max_edge=960, quality=78)

if __name__ == "__main__":
    main()
