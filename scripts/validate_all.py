#!/usr/bin/env python3
"""Validate all 16 volumes (43 EPUB/KEPUB files) in Adult 1001 Nights."""
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def check_epub(path: Path, is_illustrated: bool = False):
    errors = []
    size = path.stat().st_size
    if size >= 95 * 1024 * 1024:
        errors.append(f"size {size/(1024*1024):.1f} MB >= 95 MB")
    z = zipfile.ZipFile(path)
    infos = z.infolist()
    if not infos or infos[0].filename != "mimetype":
        errors.append("mimetype is not first entry")
    elif infos[0].compress_type != zipfile.ZIP_STORED:
        errors.append("mimetype is compressed")
    elif z.read("mimetype") != b"application/epub+zip":
        errors.append("mimetype content mismatch")

    names = set(z.namelist())
    xml_files = [n for n in z.namelist() if n.endswith((".opf", ".ncx", ".xhtml"))]
    for xf in xml_files:
        try:
            ET.fromstring(z.read(xf))
        except Exception as e:
            errors.append(f"XML error in {xf}: {e}")

    img_count = 0
    if is_illustrated:
        opf = ET.fromstring(z.read("OEBPS/content.opf"))
        ns = {"opf": "http://www.idpf.org/2007/opf"}
        manifest_hrefs = {it.attrib["href"] for it in opf.findall(".//opf:manifest/opf:item", ns)}
        referenced = set()
        for xf in xml_files:
            if xf.startswith("OEBPS/text/"):
                txt = z.read(xf).decode("utf-8")
                for src in re.findall(r'<img\s+[^>]*src="([^"]+)"', txt):
                    if src == "../images/cover.jpg":
                        continue
                    rel = src.replace("../", "")
                    referenced.add(rel)
                    if ("OEBPS/" + rel) not in names:
                        errors.append(f"Missing image in zip: {rel}")
                    if rel not in manifest_hrefs:
                        errors.append(f"Missing image in manifest: {rel}")
        img_count = len(referenced)
    return size, len(xml_files), img_count, errors

def main():
    epubs = sorted(ROOT.glob("volumes/*/*.epub"))
    total_illus = 0
    total_errors = 0
    print(f"Checking {len(epubs)} EPUB/KEPUB files...")
    for p in epubs:
        is_illus = p.name.endswith("-Illustrated.epub")
        is_kepub = p.name.endswith(".kepub.epub")
        if is_kepub:
            z = zipfile.ZipFile(p)
            sz = p.stat().st_size
            errs = [] if (z.namelist()[0] == "mimetype" and sz < 95*1024*1024) else ["bad kepub"]
            print(f"  [KEPUB] {p.relative_to(ROOT)} | {sz/1024/1024:5.2f} MB | {'OK' if not errs else errs}")
            total_errors += len(errs)
        else:
            sz, nxml, nimg, errs = check_epub(p, is_illustrated=is_illus)
            tag = "ILLUS" if is_illus else "EPUB "
            extra = f" | {nimg:3d} imgs" if is_illus else ""
            print(f"  [{tag}] {p.relative_to(ROOT)} | {sz/1024/1024:5.2f} MB | {nxml:3d} xml{extra} | {'OK' if not errs else errs}")
            total_illus += nimg
            total_errors += len(errs)
    print(f"\nSUMMARY: {len(epubs)} files checked | {total_illus}/920 illustrations verified | {total_errors} errors")
    if total_errors or total_illus != 920:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
