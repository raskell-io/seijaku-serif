"""Render proofs with ImageMagick (which draws through FreeType): the letters the build adds, and romanised words
from the pages that set the italic. Writes proofs/added.png and proofs/words.png; look at them after each build."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ITALIC = ROOT / "fonts" / "otf" / "SeijakuSerif-Italic.otf"
PROOFS = {
    "added": (110, "ĢģĦħĮįĶķĻļĿŀ\nŅņŉŖŗŦŧŲų\nǕǖǗǘǙǚǛǜ ǪǫǬǭ ʾʿ"),
    "words": (64, "Kishōtenketsu, arigatō, kankyō ongaku\nmaido ōkini, mētis, shī-ī-ō, Ōsaka\n"
                  "Ṣūfī, Ḥadīth, ʿAlī, Qurʾān, nǚ hǎo, lǜ, Łódź, Ķegums"),
}


def main() -> int:
    magick = shutil.which("magick")
    if not magick:
        print("ImageMagick (magick) is needed for proofs")
        return 1
    (ROOT / "proofs").mkdir(exist_ok=True)
    for name, (size, text) in PROOFS.items():
        out = ROOT / "proofs" / f"{name}.png"
        subprocess.run([magick, "-background", "white", "-fill", "black", "-font", str(ITALIC), "-pointsize",
                        str(size), f"label:{text}", "-bordercolor", "white", "-border", "30", str(out)], check=True)
        print(out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
