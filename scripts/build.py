"""Build Seijaku Serif from CMU Serif 0.7.0.

Reads the upstream OpenType files in sources/upstream (checked against SHA256SUMS), and writes:

  fonts/otf/SeijakuSerif-Regular.otf, SeijakuSerif-Italic.otf   the whole fonts, renamed, with the added letters
  fonts/webfonts/SeijakuSerif-*.woff2                            web subsets (Latin, combining marks, transliteration)

What changes against upstream:

  1. The family is renamed. The CMU licence reserves the name "Computer Modern Unicode fonts", so a modified
     version carries its own name; the upstream copyright notices stay, and the OFL travels with the fonts.
  2. The italic gets the Latin Extended-A letters the roman has and the italic lacks (comma below, ogonek, bar,
     middle dot, apostrophe n). Each is composed from the italic's own letters and accents: the accent is placed
     where the font's mark-to-base anchors say it attaches, so it follows the italic's slant. Bars and the middle
     dot have no anchor and are placed from the letter's bounds.

Run through mise: `mise run setup`, then `mise run build`, then `mise run check`.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "sources" / "upstream"
OUT_OTF = ROOT / "fonts" / "otf"
OUT_WEB = ROOT / "fonts" / "webfonts"

VERSION = "0.1.0"
FAMILY = "Seijaku Serif"
PS_FAMILY = "SeijakuSerif"
COPYRIGHT = (
    "Copyright (c) 2026, Raffael Schneider, for the additions in Seijaku Serif. "
    "Based on CMU Serif 0.7.0, Copyright (c) 2003-2009, Andrey V. Panov, with Reserved Font Family Name "
    '"Computer Modern Unicode fonts", and the authors of the original Metafont fonts (Donald E. Knuth and others).'
)

STYLES = {
    "Regular": {"source": "cmunrm.otf", "italic": False},
    "Italic": {"source": "cmunti.otf", "italic": True},
}

# Letters the italic lacks. (codepoint, base, accent, how[, anchor letter]): "anchor" puts the accent where the GPOS
# mark-to-base anchors attach it (to the anchor letter when the base is itself composed, as ǭ on ǫ); "bar" lays the
# macron across the stem; "dot" sets the middle dot after the letter; "before" sets the accent (an apostrophe) in
# front of the letter; "roman" takes the roman's glyph, leans it to the italic angle, and raises it to the height of
# the apostrophe (the half rings, which CMU draws on the baseline). Order matters: a composed letter can be a base.
COMPOSE_ITALIC = [
    (0x0122, "G", "uni0326", "anchor"),  # Ģ
    (0x0123, "g", "quoteleft", "turned"),  # ģ, a turned comma above
    (0x0126, "H", "macron", "bar"),  # Ħ
    (0x0127, "h", "macron", "bar"),  # ħ
    (0x012E, "Iogonek_base", "uni0328", "anchor"),  # Į
    (0x012F, "i", "uni0328", "anchor"),  # į
    (0x0136, "K", "uni0326", "anchor"),  # Ķ
    (0x0137, "k", "uni0326", "anchor"),  # ķ
    (0x013B, "L", "uni0326", "anchor"),  # Ļ
    (0x013C, "l", "uni0326", "anchor"),  # ļ
    (0x013F, "L", "periodcentered", "dot"),  # Ŀ
    (0x0140, "l", "periodcentered", "dot"),  # ŀ
    (0x0145, "N", "uni0326", "anchor"),  # Ņ
    (0x0146, "n", "uni0326", "anchor"),  # ņ
    (0x0149, "n", "quoteright", "before"),  # ŉ
    (0x0156, "R", "uni0326", "anchor"),  # Ŗ
    (0x0157, "r", "uni0326", "anchor"),  # ŗ
    (0x0166, "T", "macron", "bar"),  # Ŧ
    (0x0167, "t", "macron", "bar"),  # ŧ
    (0x0172, "U", "uni0328", "anchor"),  # Ų
    (0x0173, "u", "uni0328", "anchor"),  # ų
    # Pinyin: a tone over ü, stacked on the dieresis by ü's own anchor; the capitals take the flatter .cap accents.
    (0x01D5, "Udieresis", "uni0304.cap", "anchor"),  # Ǖ
    (0x01D6, "udieresis", "uni0304", "anchor"),  # ǖ
    (0x01D7, "Udieresis", "uni0301.cap", "anchor"),  # Ǘ
    (0x01D8, "udieresis", "acutecomb", "anchor"),  # ǘ
    (0x01D9, "Udieresis", "uni030C.cap", "anchor"),  # Ǚ
    (0x01DA, "udieresis", "uni030C", "anchor"),  # ǚ
    (0x01DB, "Udieresis", "uni0300.cap", "anchor"),  # Ǜ
    (0x01DC, "udieresis", "gravecomb", "anchor"),  # ǜ
    # o with ogonek, and with ogonek and macron (Lithuanian dialects, Old Norse, Navajo).
    (0x01EA, "O", "uni0328", "anchor"),  # Ǫ
    (0x01EB, "o", "uni0328", "anchor"),  # ǫ
    (0x01EC, "uni01EA", "uni0304.cap", "anchor", "O"),  # Ǭ
    (0x01ED, "uni01EB", "uni0304", "anchor", "o"),  # ǭ
    # The half rings of transliteration: ʾ alif and hamza, ʿ ʿayn.
    (0x02BE, "uni02BE", None, "roman"),  # ʾ
    (0x02BF, "uni02BF", None, "roman"),  # ʿ
]

# The web subsets: Basic Latin, Latin-1, Latin Extended-A, the pinyin and transliteration letters of Extended-B,
# combining marks, Latin Extended Additional (dot below, macron below), and typographic punctuation.
WEB_UNICODES = sorted(set(
    list(range(0x0020, 0x007F))
    + list(range(0x00A0, 0x0180))
    + [0x01CD, 0x01CE, 0x01CF, 0x01D0, 0x01D1, 0x01D2, 0x01D3, 0x01D4, 0x01D5, 0x01D6, 0x01D7, 0x01D8, 0x01D9, 0x01DA,
       0x01DB, 0x01DC, 0x01E2, 0x01E3, 0x01EA, 0x01EB, 0x01EC, 0x01ED, 0x0218, 0x0219, 0x021A, 0x021B, 0x0232, 0x0233,
       0x0259, 0x018F, 0x02BC, 0x02BE, 0x02BF, 0x02C6, 0x02C7, 0x02D8, 0x02D9, 0x02DA, 0x02DB, 0x02DC, 0x02DD]
    + list(range(0x0300, 0x0370))
    + list(range(0x1E00, 0x1F00))
    + [0x2010, 0x2011, 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2020, 0x2021, 0x2022, 0x2026,
       0x2030, 0x2032, 0x2033, 0x2039, 0x203A, 0x2044, 0x20AC, 0x2122, 0x2212]
))


def check_sources() -> None:
    want = {}
    for line in (UPSTREAM / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        want[name] = digest
    for name, digest in want.items():
        got = hashlib.sha256((UPSTREAM / name).read_bytes()).hexdigest()
        if got != digest:
            sys.exit(f"{name}: checksum {got} does not match SHA256SUMS")


def mark_base_anchors(font: TTFont):
    """(mark anchors by glyph, base anchors by glyph and class) from the mark-to-base lookups."""
    marks, bases = {}, {}
    for lookup in font["GPOS"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            t = getattr(st, "ExtSubTable", st)
            if t.__class__.__name__ != "MarkBasePos":
                continue
            for g, rec in zip(t.MarkCoverage.glyphs, t.MarkArray.MarkRecord):
                marks.setdefault(g, (rec.Class, rec.MarkAnchor.XCoordinate, rec.MarkAnchor.YCoordinate))
            for g, rec in zip(t.BaseCoverage.glyphs, t.BaseArray.BaseRecord):
                for cls, a in enumerate(rec.BaseAnchor):
                    if a is not None:
                        bases.setdefault((g, cls), (a.XCoordinate, a.YCoordinate))
    return marks, bases


def bounds(gs, name):
    p = BoundsPen(gs)
    gs[name].draw(p)
    return p.bounds


def compose(font: TTFont, items, roman: TTFont) -> list[str]:
    gs = font.getGlyphSet()
    rgs = roman.getGlyphSet()
    cmap = font.getBestCmap()
    cff = font["CFF "].cff
    top = cff.topDictIndex[0]
    cs = top.CharStrings
    marks, bases = mark_base_anchors(font)
    hmtx = font["hmtx"]
    slant = 0.25 if font["post"].italicAngle else 0.0  # CMU's italic leans about 14 degrees
    added = []
    order = font.getGlyphOrder()
    for cp, base, accent, how, *rest in items:
        if cp in cmap:
            continue
        gs = font.getGlyphSet()  # again, so a letter composed above can be a base
        if base == "Iogonek_base":
            base = "I"
        name = f"uni{cp:04X}"
        width = hmtx[base][0] if how != "roman" else roman["hmtx"][base][0]
        parts = [(base, 1, 0, 0, 1, 0, 0)] if how != "roman" else []
        source = {}
        if how == "anchor":
            cls, mx, my = marks[accent]
            bx, by = bases[(rest[0] if rest else base, cls)]
            # A tone over ü needs air above the dots; the capital macron already sits high.
            lift = {"udieresis": 95, "Udieresis": 20}.get(base, 0) - (60 if accent == "uni0304.cap" and "dieresis" in base else 0)
            parts.append((accent, 1, 0, 0, 1, bx - mx + lift * slant, by - my + lift))
        elif how == "turned":
            # A comma above, turned: the opening quote, set over the letter where the acute goes.
            cls, mx, my = marks["acutecomb"]
            bx, by = bases[(base, cls)]
            xmin, ymin, xmax, ymax = bounds(gs, accent)
            s = 0.8
            parts.append((accent, s, 0, 0, s, bx - (xmin + xmax) / 2 * s, by - ymin * s + 20))
        elif how == "bar":
            # The macron, laid across the stem: at about three quarters of the letter's height for the
            # capitals and the ascender of h, and under the crossbar of t, as ŧ is drawn. The italic leans, so the bar moves
            # right with its height.
            xmin, ymin, xmax, ymax = bounds(gs, accent)
            bxmin, bymin, bxmax, bymax = bounds(gs, base)
            h = {"H": 0.72, "T": 0.5, "h": 0.78, "t": 0.36}.get(base, 0.7)
            y = bymin + (bymax - bymin) * h
            ay = (ymin + ymax) / 2
            scale = {"T": 1.1}.get(base, 1.0)
            cx = (bxmin + bxmax) / 2 if base in "HT" else bxmin + (bxmax - bxmin) * {"t": 0.5}.get(base, 0.42)
            cx += (y - (bymax + bymin) / 2) * slant
            parts.append((accent, scale, 0, 0, 1, cx - (xmin + xmax) / 2 * scale, y - ay))
        elif how == "dot":
            xmin, ymin, xmax, ymax = bounds(gs, accent)
            dw = hmtx[accent][0]
            # After the letter, with room for the lean of the l's ascender.
            gap = {"l": 60}.get(base, -40)
            parts.append((accent, 1, 0, 0, 1, width - xmin * 0.5 + gap, 0))
            width += int(dw * 0.6) + max(gap, 0)
        elif how == "roman":
            # Raised so its top meets the apostrophe's, then leant about the baseline: x + slant * y.
            ymax = bounds(rgs, base)[3]
            dy = bounds(gs, "quoteright")[3] - ymax
            parts = [(base, 1, 0, slant, 1, slant * dy + 20, dy)]
            source[base] = rgs
        elif how == "before":
            aw = hmtx[accent][0]
            parts = [(accent, 1, 0, 0, 1, 0, 0), (base, 1, 0, 0, 1, aw - 40, 0)]
            width += aw - 40
        pen = T2CharStringPen(width, gs)
        for g, a, b, c, d, e, f in parts:
            source.get(g, gs)[g].draw(TransformPen(pen, (a, b, c, d, e, f)))
        charstring = pen.getCharString(private=top.Private, globalSubrs=cff.GlobalSubrs)
        cs.charStringsIndex.append(charstring)
        cs.charStrings[name] = len(cs.charStringsIndex) - 1
        top.charset.append(name)
        order.append(name)
        hmtx[name] = (width, 0)
        hmtx[name] = (width, int(bounds(font.getGlyphSet(), name)[0]))
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap[cp] = name
        if "GDEF" in font and font["GDEF"].table.GlyphClassDef:
            font["GDEF"].table.GlyphClassDef.classDefs[name] = 1
        added.append(f"U+{cp:04X}")
    font.setGlyphOrder(order)
    font["maxp"].numGlyphs = len(order)
    return added


def rename(font: TTFont, style: str) -> None:
    ps = f"{PS_FAMILY}-{style}"
    name = font["name"]
    keep = {0, 7, 8, 9, 10, 11, 12, 13, 14}  # copyright, trademark, maker, designer, description, URLs, licence
    for rec in list(name.names):
        if rec.nameID not in keep:
            name.names.remove(rec)
    for nid, value in {
        0: COPYRIGHT,
        1: FAMILY,
        2: style,
        3: f"{VERSION};{ps}",
        4: f"{FAMILY} {style}",
        5: f"Version {VERSION}; from CMU Serif 0.7.0",
        6: ps,
        11: "https://github.com/raskell-io/seijaku-serif",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1.",
        14: "https://openfontlicense.org",
    }.items():
        name.setName(value, nid, 3, 1, 0x409)
        name.setName(value, nid, 1, 0, 0)
    top = font["CFF "].cff.topDictIndex[0]
    font["CFF "].cff.fontNames = [ps]
    top.FullName = f"{FAMILY} {style}"
    top.FamilyName = FAMILY
    top.Weight = "Regular"
    top.Notice = "Seijaku Serif, from CMU Serif 0.7.0. SIL Open Font License 1.1."
    top.version = VERSION
    font["head"].fontRevision = float(VERSION.rsplit(".", 1)[0])


def web_subset(src: Path, dest: Path) -> None:
    font = TTFont(src)
    opts = Options()
    opts.flavor = "woff2"
    opts.hinting = False
    opts.desubroutinize = True
    opts.layout_features = ["kern", "mark", "mkmk", "liga", "ccmp", "locl"]
    opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
    opts.notdef_outline = True
    sub = Subsetter(opts)
    sub.populate(unicodes=WEB_UNICODES)
    sub.subset(font)
    font.flavor = "woff2"
    font.save(dest)


def main() -> None:
    check_sources()
    OUT_OTF.mkdir(parents=True, exist_ok=True)
    OUT_WEB.mkdir(parents=True, exist_ok=True)
    for style, spec in STYLES.items():
        font = TTFont(UPSTREAM / spec["source"])
        added = compose(font, COMPOSE_ITALIC, TTFont(UPSTREAM / STYLES["Regular"]["source"])) if spec["italic"] else []
        rename(font, style)
        otf = OUT_OTF / f"{PS_FAMILY}-{style}.otf"
        font.save(otf)
        web = OUT_WEB / f"{PS_FAMILY}-{style}.woff2"
        web_subset(otf, web)
        print(f"{style}: {len(added)} letters added {' '.join(added)}")
        print(f"  {otf.relative_to(ROOT)} {otf.stat().st_size // 1024} KB, {web.relative_to(ROOT)} {web.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
