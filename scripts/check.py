"""Check the built fonts: names, coverage of the ranges the web subsets promise, and that every mapped letter in
those ranges has an outline (a letter mapped to an empty glyph would show as a blank). Exits non-zero on a failure."""

from __future__ import annotations

import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build import FAMILY, PS_FAMILY, STYLES, WEB_UNICODES  # noqa: E402

# Letters the site's prose depends on: Latin-1, Latin Extended-A, the Japanese long vowels written with a
# macron, pinyin tone marks, and the dot-below and macron-below letters of transliteration.
MUST = list(range(0x00C0, 0x0180)) + [0x01CE, 0x01D0, 0x01D2, 0x01D4, 0x1E0C, 0x1E0D, 0x1E24, 0x1E25, 0x1E62,
                                      0x1E63, 0x1E6C, 0x1E6D, 0x1E92, 0x1E93, 0x0304, 0x0301, 0x0323]
SPACES = {0x0020, 0x00A0}
OPTIONAL = {0x0138}  # kra: obsolete Greenlandic, not in the italic


def main() -> int:
    failures = 0
    for style in STYLES:
        for path in [ROOT / "fonts" / "otf" / f"{PS_FAMILY}-{style}.otf",
                     ROOT / "fonts" / "webfonts" / f"{PS_FAMILY}-{style}.woff2"]:
            font = TTFont(path)
            cmap = font.getBestCmap()
            gs = font.getGlyphSet()
            name = font["name"]
            problems = []
            if name.getDebugName(1) != FAMILY:
                problems.append(f"family name is {name.getDebugName(1)!r}")
            if any("CMU" in (name.getDebugName(i) or "") for i in (1, 4, 6, 16, 17)):
                problems.append("a name still says CMU")
            missing = [f"U+{u:04X}" for u in MUST if u not in cmap and u not in OPTIONAL]
            if missing:
                problems.append("missing " + " ".join(missing))
            empty = []
            for u in WEB_UNICODES:
                if u in cmap and u not in SPACES and not (0x2000 <= u <= 0x200F):
                    pen = BoundsPen(gs)
                    gs[cmap[u]].draw(pen)
                    if pen.bounds is None:
                        empty.append(f"U+{u:04X}")
            if empty:
                problems.append("no outline: " + " ".join(empty))
            covered = sum(1 for u in WEB_UNICODES if u in cmap)
            status = "ok" if not problems else "FAIL"
            print(f"{status:4} {path.relative_to(ROOT)}: {len(cmap)} mapped, {covered}/{len(WEB_UNICODES)} of the web range")
            for p in problems:
                print(f"     {p}")
            failures += bool(problems)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
