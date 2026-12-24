<p align="center">
  <a href="https://raskell.io">
    <img src=".github/assets/banner.png" alt="Seijaku Serif, a typeface: Computer Modern for the web." width="100%">
  </a>
</p>

Computer Modern for the web, with the letters quoted words need.

Seijaku Serif is [CMU Serif](https://ctan.org/pkg/cm-unicode) 0.7.0, the Unicode Computer Modern, renamed and
extended. It sets the italics of [raskell.io](https://raskell.io) and the [seijaku](https://github.com/raskell-io/seijaku)
theme: foreign words, titles, and quoted phrases in the LaTeX italic against a sans body, and the upright for
mathematics.

It exists because a quoted *Kishōtenketsu* or *ʿAlī* should not change typeface halfway through the word. The web
subset the site used before had lost ō and Ō, and CMU's italic itself lacks letters its roman has. Seijaku Serif keeps
every outline of CMU and adds what was missing, built from the italic's own letters and accents.

## What it adds

35 letters in the italic (0.1.0):

| Group | Letters |
|---|---|
| Comma below, turned comma above | Ģ ģ Ķ ķ Ļ ļ Ņ ņ Ŗ ŗ |
| Ogonek | Į į Ų ų Ǫ ǫ Ǭ ǭ |
| Bar, middle dot, apostrophe | Ħ ħ Ŧ ŧ Ŀ ŀ ŉ |
| Pinyin ü with tones | Ǖ ǖ Ǘ ǘ Ǚ ǚ Ǜ ǜ |
| Half rings, raised to apostrophe height | ʾ ʿ |

Accents sit where the font's own anchors attach them, so they lean with the italic. The full list, and what is still
missing, is in [FONTLOG.txt](FONTLOG.txt).

## Files

| File | What |
|---|---|
| `fonts/otf/SeijakuSerif-Regular.otf`, `SeijakuSerif-Italic.otf` | The whole fonts |
| `fonts/webfonts/SeijakuSerif-Regular.woff2`, `SeijakuSerif-Italic.woff2` | Web subsets, about 35 KB each: Latin, combining marks, transliteration, punctuation |

```css
@font-face {
  font-family: "Seijaku Serif";
  src: url("SeijakuSerif-Italic.woff2") format("woff2");
  font-style: italic;
  font-weight: 400;
  font-display: swap;
}
```

## Build

The fonts are built from the upstream OpenType files in `sources/upstream/` (checked against `SHA256SUMS`) with
[fontTools](https://github.com/fonttools/fonttools), through [mise](https://mise.jdx.dev):

```sh
mise run setup   # a virtual environment with fontTools
mise run build   # fonts/otf and fonts/webfonts
mise run check   # names, coverage, and an outline for every letter promised
mise run proof   # proofs/added.png and proofs/words.png, with ImageMagick
```

Look at the proofs after every change to `scripts/build.py`.

## Licence

SIL Open Font License 1.1, in [OFL.txt](OFL.txt), with the copyright notices of Computer Modern and CMU. The CMU
licence reserves the name "Computer Modern Unicode fonts", which is why this version has a name of its own.
