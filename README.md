# Valse Pochoir

Police pochoir pour la découpe laser, dérivée de [Dancing Script](https://github.com/googlefonts/DancingScript)
(graisse 700). Chaque contre-poinçon est relié à la plaque par un pont placé là où les traits se
croisent. Le bord retaillé suit le contour opposé, décalé de la largeur du pont.

![Spécimen](dist/specimen.png)

La police prête à l'emploi et ses notes d'usage sont dans [`dist/`](dist/LISEZMOI.md).

## Principe

- La largeur minimale d'une attache vaut 10 % de la hauteur de la lettre : hauteur d'x pour les
  minuscules, hauteur des capitales pour les majuscules, les chiffres, `&` et `@`.
- Un pont prolonge le bord d'un trait à travers le trait qu'il croise. Il est raccordé en
  tangence à un autre contour quand c'est possible, et prolongé librement sinon.
- Un passage existant trop étroit (a, d, p, D…) est élargi en retaillant l'un de ses bords
  parallèlement au bord d'en face.
- Les intérieurs trop fins pour tenir (queue du q, etc.) sont remplis.

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `stencil.py` | Chargement de la police variable, conversion des glyphes en polygones |
| `bridges.py` | Moteur des ponts : analyse des attaches, candidats, découpe |
| `fit.py` | Reconversion des polygones en courbes de Bézier |
| `export.py` | Génère `dist/ValsePochoir-Regular.ttf` et `dist/rapport.json` |
| `verify.py` | Relit le TTF : contours valides, sans contact, attaches suffisantes |
| `specimen.py` | Génère `dist/specimen.png` et `dist/planche-test-30mm.svg` |
| `preview.py` | Aperçus de travail dans `out/` |
| `debug_bridges.py` | Visualisation des candidats de pont |
| `source/` | Dancing Script (police variable) et sa licence |

## Régénérer la police

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python export.py && .venv/bin/python verify.py && .venv/bin/python specimen.py
```

L'export prend environ 1 min 15 pour les 638 glyphes. `export.py --only "aBq" --out out/essai` limite le
calcul à quelques glyphes sans écraser `dist/` ; `preview.py --letters "D690"` produit un aperçu dans `out/`.

## Licence

La police (source et version dérivée) est sous SIL Open Font License 1.1 : voir
[`source/OFL.txt`](source/OFL.txt). « Dancing Script » est un nom réservé, d'où le nom
« Valse Pochoir » pour cette version modifiée. Copyright de la police d'origine :
The Dancing Script Project Authors.
