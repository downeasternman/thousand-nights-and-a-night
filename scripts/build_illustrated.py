#!/usr/bin/env python3
"""Build all 11 Illustrated EPUBs (Vols 1-10 + Supplemental Vol 3 = 920 illustrations)."""
import html
import io
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PROMPTS_MD = ROOT / "prompts" / "illustrated-nights-image-prompts.md"
ASPECTS_MD = ROOT / "prompts" / "batch-names-and-aspects.md"
PNG_DIR = Path.home() / "Documents" / "Burton Editions" / "illustrated-nights-image-prompts" / "batch-output"

STOPWORDS = {
    "the", "and", "of", "to", "a", "in", "his", "her", "with", "on", "for", "by", "at",
    "from", "as", "is", "are", "was", "were", "that", "this", "it", "he", "she", "they",
    "their", "them", "him", "into", "out", "up", "down", "who", "when", "where", "while",
    "after", "before", "over", "under", "through", "about", "an", "or", "but", "not",
    "all", "one", "two", "three", "story", "tale", "history", "night", "which", "has",
    "have", "had", "be", "been", "being", "will", "would", "then", "there", "upon",
}

ILLUS_CSS = """
figure.illustration { margin: 1.2em auto; text-align: center; break-inside: avoid; page-break-inside: avoid; }
figure.illustration img { max-width: 100%; max-height: 85vh; width: auto; height: auto; display: block; margin: 0 auto; }
figure.illustration figcaption { font-size: 0.88em; font-style: italic; text-align: center; margin-top: 0.45em; line-height: 1.35; color: #444; }
"""

VOLUME_SPECS = [
    ("1",  ROOT / "volumes" / "vol-01" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-1.epub",
           ROOT / "volumes" / "vol-01" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-1-Illustrated.epub"),
    ("2",  ROOT / "volumes" / "vol-02" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-2.epub",
           ROOT / "volumes" / "vol-02" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-2-Illustrated.epub"),
    ("3",  ROOT / "volumes" / "vol-03" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-3.epub",
           ROOT / "volumes" / "vol-03" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-3-Illustrated.epub"),
    ("4",  ROOT / "volumes" / "vol-04" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-4.epub",
           ROOT / "volumes" / "vol-04" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-4-Illustrated.epub"),
    ("5",  ROOT / "volumes" / "vol-05" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-5.epub",
           ROOT / "volumes" / "vol-05" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-5-Illustrated.epub"),
    ("6",  ROOT / "volumes" / "vol-06" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-6.epub",
           ROOT / "volumes" / "vol-06" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-6-Illustrated.epub"),
    ("7",  ROOT / "volumes" / "vol-07" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-7.epub",
           ROOT / "volumes" / "vol-07" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-7-Illustrated.epub"),
    ("8",  ROOT / "volumes" / "vol-08" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-8.epub",
           ROOT / "volumes" / "vol-08" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-8-Illustrated.epub"),
    ("9",  ROOT / "volumes" / "vol-09" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-9.epub",
           ROOT / "volumes" / "vol-09" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-9-Illustrated.epub"),
    ("10", ROOT / "volumes" / "vol-10" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-10.epub",
           ROOT / "volumes" / "vol-10" / "The-Book-of-the-Thousand-Nights-and-a-Night-Vol-10-Illustrated.epub"),
    ("Supplemental 3",
           ROOT / "volumes" / "supp-03" / "Supplemental-Nights-to-the-Book-of-the-Thousand-Nights-and-a-Night-Vol-3.epub",
           ROOT / "volumes" / "supp-03" / "Supplemental-Nights-to-the-Book-of-the-Thousand-Nights-and-a-Night-Vol-3-Illustrated.epub"),
]

def norm(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'").replace("\u2014", " ").replace("\u2013", " ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def tokens(s):
    return {w for w in norm(s).split() if len(w) >= 3 and w not in STOPWORDS}

def norm_night(s):
    t = norm(s)
    m = re.search(r"(?:when it was the|now when it was the|the)\s+(.*?)\s+night", t)
    if m:
        return re.sub(r"\bfull\b", "", m.group(1)).strip()
    m2 = re.search(r"([a-z0-9\s]+?)\s+night", t)
    return m2.group(1).strip() if m2 else t

def load_entries():
    md = PROMPTS_MD.read_text(encoding="utf-8")
    blocks = re.split(r"^### Image ", md, flags=re.M)[1:]
    asp = ASPECTS_MD.read_text(encoding="utf-8")
    rows = re.findall(r"^\| \x60([^\x60]+)\x60 \| (2:3|3:2) \| (.*) \|$", asp, re.M)
    assert len(blocks) == 920 and len(rows) == 920, f"Counts mismatch: {len(blocks)} vs {len(rows)}"

    entries_by_vol = {}
    for b, (png_name, aspect, asp_scene) in zip(blocks, rows):
        num = int(b.split("\n", 1)[0].strip())
        vol = re.search(r"^- Volume: (.*)$", b, re.M).group(1).strip()
        tale = re.search(r"^- Tale: (.*)$", b, re.M).group(1).strip()
        nm = re.search(r"^- Night marker: (.*)$", b, re.M)
        night = nm.group(1).strip() if nm else "none"
        scene = re.search(r"^- Scene: (.*)$", b, re.M).group(1).strip()
        caption = re.search(r"^- Caption: (.*)$", b, re.M).group(1).strip()
        jpg_name = png_name.rsplit(".", 1)[0] + ".jpg"
        entries_by_vol.setdefault(vol, []).append({
            "num": num,
            "vol": vol,
            "tale": tale,
            "night": night,
            "scene": scene,
            "caption": caption,
            "png_name": png_name,
            "jpg_name": jpg_name,
        })
    return entries_by_vol

def png_to_jpeg_bytes(png_path, quality=85):
    im = Image.open(png_path)
    if im.mode != "RGB":
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()

def parse_spine_text_files(z):
    opf = z.read("OEBPS/content.opf").decode("utf-8")
    root = ET.fromstring(opf.encode("utf-8"))
    ns = {"opf": "http://www.idpf.org/2007/opf"}
    manifest = {}
    for it in root.findall(".//opf:manifest/opf:item", ns):
        manifest[it.attrib["id"]] = it.attrib["href"]
    spine_hrefs = []
    for ir in root.findall(".//opf:spine/opf:itemref", ns):
        href = manifest[ir.attrib["idref"]]
        if href.startswith("text/") and href.endswith(".xhtml"):
            base = href.split("/")[-1]
            if base in ("cover.xhtml", "titlepage.xhtml", "epigraphs.xhtml", "dedication.xhtml", "contents.xhtml"):
                continue
            spine_hrefs.append("OEBPS/" + href)
    return spine_hrefs

def build_illustrated_volume(vol_key, src_epub, dst_epub, entries, quality=85):
    z = zipfile.ZipFile(src_epub)
    spine_files = parse_spine_text_files(z)

    file_data = {}
    night_index = {}
    for fi, path in enumerate(spine_files):
        txt = z.read(path).decode("utf-8")
        fn_m = re.search(r'<section\s+class="footnotes"', txt)
        body_end = fn_m.start() if fn_m else txt.rfind("</body>")
        title_m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.S)
        h2s = re.findall(r"<h2[^>]*>(.*?)</h2>", txt[:body_end], re.S)
        label = (title_m.group(1) if title_m else "") + " " + " ".join(h2s)
        nights = list(re.finditer(r'<h3[^>]*class="night"[^>]*>(.*?)</h3>', txt[:body_end], re.S))
        p_spans = [(m.start(), m.end(), tokens(m.group(0))) for m in re.finditer(r"<p\b[^>]*>.*?</p>", txt[:body_end], re.S)]

        for ni, nm in enumerate(nights):
            nk = norm_night(nm.group(1))
            sec_start = nm.end()
            sec_end = nights[ni + 1].start() if ni + 1 < len(nights) else body_end
            night_index.setdefault(nk, []).append((fi, sec_start, sec_end))

        file_data[fi] = {
            "path": path,
            "txt": txt,
            "body_end": body_end,
            "label_norm": norm(label),
            "label_tokens": tokens(label),
            "nights": nights,
            "p_spans": p_spans,
        }

    insertions = {fi: [] for fi in range(len(spine_files))}
    stats = {"night_exact": 0, "tale_match": 0, "fallback": 0}
    last_fi = 0

    for order_idx, entry in enumerate(entries):
        q_tokens = tokens(entry["scene"] + " " + entry["caption"])
        t_norm = norm(entry["tale"])
        t_tokens = tokens(entry["tale"])
        nm_raw = entry["night"]
        has_night = nm_raw.lower() not in ("none", "", "n/a")

        chosen_fi = None
        win_start = 0
        win_end = None
        tier = None

        if has_night:
            nk = norm_night(nm_raw)
            cands = night_index.get(nk)
            if cands:
                pick = next((c for c in cands if c[0] >= last_fi), cands[0])
                chosen_fi, win_start, win_end = pick
                tier = "night_exact"

        if chosen_fi is None:
            best_score = -1.0
            best_fi = None
            for fi in range(len(spine_files)):
                fd = file_data[fi]
                ov = len(t_tokens & fd["label_tokens"])
                sub_bonus = 2.0 if (t_norm and (t_norm in fd["label_norm"] or fd["label_norm"] in t_norm)) else 0.0
                score = ov * 2.0 + sub_bonus
                if score > 0:
                    dist = abs(fi - last_fi) if fi >= last_fi else abs(fi - last_fi) + 3
                    score -= dist * 0.05
                    if score > best_score:
                        best_score = score
                        best_fi = fi
            if best_fi is not None and best_score >= 1.5:
                chosen_fi = best_fi
                win_start = 0
                win_end = file_data[chosen_fi]["body_end"]
                tier = "tale_match"

        if chosen_fi is None:
            best_p_score = -1
            best_fi = last_fi
            for fi in range(max(0, last_fi - 1), min(len(spine_files), last_fi + 8)):
                fd = file_data[fi]
                for ps, pe, pt in fd["p_spans"]:
                    sc = len(q_tokens & pt)
                    if sc > best_p_score:
                        best_p_score = sc
                        best_fi = fi
            chosen_fi = best_fi
            win_start = 0
            win_end = file_data[chosen_fi]["body_end"]
            tier = "fallback"

        stats[tier] += 1
        last_fi = chosen_fi

        fd = file_data[chosen_fi]
        if win_end is None:
            win_end = fd["body_end"]

        cand_ps = [(ps, pe, pt) for (ps, pe, pt) in fd["p_spans"] if ps >= win_start and pe <= win_end]
        if cand_ps:
            best_idx = 0
            best_sc = -1
            for idx_p, (ps, pe, pt) in enumerate(cand_ps):
                sc = len(q_tokens & pt)
                if sc > best_sc:
                    best_sc = sc
                    best_idx = idx_p
            ins_pos = cand_ps[best_idx][1]
        else:
            ins_pos = win_start if win_start > 0 else fd["body_end"]

        fig_html = (
            f'\n<figure class="illustration" id="fig-{entry["num"]:03d}">'
            f'<img src="../images/{html.escape(entry["jpg_name"])}" alt="{html.escape(entry["caption"], quote=True)}"/>'
            f'<figcaption>{html.escape(entry["caption"])}</figcaption>'
            f'</figure>\n'
        )
        insertions[chosen_fi].append((ins_pos, order_idx, fig_html))

    modified_xhtml = {}
    for fi, ins_list in insertions.items():
        if not ins_list:
            continue
        txt = file_data[fi]["txt"]
        ins_list.sort(key=lambda x: (x[0], x[1]), reverse=True)
        for pos, _ord, snippet in ins_list:
            txt = txt[:pos] + snippet + txt[pos:]
        ET.fromstring(txt.encode("utf-8"))
        modified_xhtml[file_data[fi]["path"]] = txt

    css = z.read("OEBPS/css/stylesheet.css").decode("utf-8")
    if "figure.illustration" not in css:
        css = css.rstrip() + "\n" + ILLUS_CSS

    new_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://github.com/downeasternman/thousand-nights-and-a-night/illustrated/{vol_key}"))
    modified_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    opf = z.read("OEBPS/content.opf").decode("utf-8")
    opf = re.sub(r"(<dc:identifier[^>]*>).*?(</dc:identifier>)", rf"\g<1>urn:uuid:{new_uuid}\g<2>", opf, count=1, flags=re.S)
    opf = re.sub(r"(<dc:title[^>]*>)(.*?)(</dc:title>)", rf"\g<1>\g<2> (Illustrated Edition)\g<3>", opf, count=1, flags=re.S)
    if 'property="dcterms:modified"' in opf:
        opf = re.sub(r'(<meta\s+property="dcterms:modified"[^>]*>).*?(</meta>)', rf"\g<1>{modified_ts}\g<2>", opf, count=1, flags=re.S)

    img_manifest_items = "\n".join(
        f'<item id="img-{e["num"]:03d}" href="images/{e["jpg_name"]}" media-type="image/jpeg"/>'
        for e in entries
    )
    opf = opf.replace("</manifest>", img_manifest_items + "\n</manifest>")
    ET.fromstring(opf.encode("utf-8"))

    ncx = z.read("OEBPS/toc.ncx").decode("utf-8")
    ncx = re.sub(r'(<meta\s+name="dtb:uid"\s+content=")[^"]*(")', rf"\g<1>urn:uuid:{new_uuid}\g<2>", ncx, count=1)
    ET.fromstring(ncx.encode("utf-8"))

    with zipfile.ZipFile(dst_epub, "w") as oz:
        oz.writestr("mimetype", "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        for info in z.infolist():
            name = info.filename
            if name == "mimetype":
                continue
            elif name == "OEBPS/content.opf":
                oz.writestr(name, opf.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            elif name == "OEBPS/toc.ncx":
                oz.writestr(name, ncx.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            elif name == "OEBPS/css/stylesheet.css":
                oz.writestr(name, css.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            elif name in modified_xhtml:
                oz.writestr(name, modified_xhtml[name].encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            else:
                oz.writestr(name, z.read(name), compress_type=zipfile.ZIP_DEFLATED)

        for e in entries:
            jpg_bytes = png_to_jpeg_bytes(PNG_DIR / e["png_name"], quality=quality)
            oz.writestr(f"OEBPS/images/{e['jpg_name']}", jpg_bytes, compress_type=zipfile.ZIP_DEFLATED)

    size_mb = dst_epub.stat().st_size / (1024 * 1024)
    if size_mb > 85.0 and quality > 80:
        print(f"  {dst_epub.name} was {size_mb:.1f} MB at q={quality}; rebuilding at q=80...")
        return build_illustrated_volume(vol_key, src_epub, dst_epub, entries, quality=80)

    print(
        f"Vol {vol_key:>14s}: {dst_epub.name} | {size_mb:5.2f} MB | "
        f"{len(entries):3d} imgs (night={stats['night_exact']}, tale={stats['tale_match']}, fb={stats['fallback']})"
    )
    return len(entries), stats

def main():
    entries_by_vol = load_entries()
    total = 0
    for vol_key, src_epub, dst_epub in VOLUME_SPECS:
        n, _ = build_illustrated_volume(vol_key, src_epub, dst_epub, entries_by_vol[vol_key], quality=85)
        total += n
    print(f"TOTAL illustrations embedded across 11 volumes: {total}/920")

if __name__ == "__main__":
    main()
