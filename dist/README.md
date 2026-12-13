# Valse Pochoir 0.100

A stencil font derived from **Dancing Script** (weight 700), for laser cutting. Every counter
(the inside of a letter) is tied to the plate by a bridge at least 10 % of the letter height wide
(x-height for lowercase, cap height for capitals and digits), placed where strokes cross.

- `ValsePochoir-Regular.ttf`: the font to install.
- `planche-test-30mm.svg`: the alphabet as outlines, 30 mm capitals, for a test cut.
- `specimen.png`: a preview rendered from the TTF.
- `rapport.json`: build summary (bridges, filled counters, glyphs to watch).

## Using it

- Joined letters overlap from one letter to the next: **weld the text** in your laser software
  before cutting, otherwise the overlapping areas are cut twice.
- Bridges scale with the text. With 3 cm capitals they are about 1.4 mm wide on lowercase
  letters and 3 mm on capitals.
- Bridges are computed letter by letter: a closed area formed by two neighbouring letters is not
  handled by the font.
- Glyph to watch: Ằ (A with breve and grave, Vietnamese), whose grave accent stays very close to
  the breve.

## Licence

SIL Open Font License 1.1 (see `OFL.txt`). "Dancing Script" is a Reserved Font Name, so this
modified version has a different name. Original font copyright: The Dancing Script Project
Authors.
