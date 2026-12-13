# Valse Pochoir 0.100

Police pochoir dérivée de **Dancing Script** (graisse 700), pour la découpe laser.
Chaque contre-poinçon (intérieur de lettre) est relié à la plaque par un pont d'au moins
10 % de la hauteur de la lettre (hauteur d'x pour les minuscules, hauteur des capitales pour
les majuscules et les chiffres), placé là où les traits se croisent.

- `ValsePochoir-Regular.ttf` : la police à installer.
- `planche-test-30mm.svg` : alphabet en contours, capitales de 30 mm, pour un essai de coupe.
- `specimen.png` : aperçu rendu à partir du TTF.
- `rapport.json` : bilan de génération (ponts, intérieurs remplis, glyphes à surveiller).

## À l'usage

- Les lettres liées se chevauchent d'une lettre à l'autre : **souder (weld) le texte** dans le
  logiciel laser avant de découper, sinon les zones de recouvrement sont coupées deux fois.
- Les ponts sont proportionnels à la taille du texte. Pour des capitales de 3 cm, ils mesurent
  environ 1,4 mm sur les minuscules et 3 mm sur les capitales.
- Les ponts sont calculés lettre par lettre : une zone fermée formée par deux lettres
  voisines n'est pas traitée par la police.
- Glyphe à surveiller : Ằ (A brève grave, vietnamien), dont l'accent grave reste très proche
  de la brève.

## Licence

SIL Open Font License 1.1 (voir `OFL.txt`). « Dancing Script » est un nom réservé : cette
version modifiée porte donc un autre nom. Copyright de la police d'origine : The Dancing
Script Project Authors.
