#!/usr/bin/env bash
# Fabrique le livret : chapitres Markdown → livret.html → livret.pdf
# Besoin de : pandoc et weasyprint  (sudo dnf install pandoc weasyprint)
set -euo pipefail
cd "$(dirname "$0")"
cat > couverture.html <<HTML
<div class="couverture">
  <div class="collection">kidcode <span>ado</span></div>
  <img src="kidcode-ado.svg" alt="">
  <div class="titre">salonpi</div>
  <div class="sous-titre">Le salon connecté, pas à pas</div>
  <div class="tags">Raspberry Pi · barre LED · Steam &amp; Discord · GNOME</div>
  <div class="pied">github.com/delminator/salonpi</div>
</div>
HTML
# La liste des ingrédients vient juste après la couverture, avant le sommaire
pandoc ingredients.md --from markdown --to html5 >> couverture.html
pandoc chapitres/*.md --from markdown --to html5 --standalone \
    --metadata title="salonpi — kidcode ado" --metadata lang=fr \
    --toc --toc-depth=2 --metadata toc-title="Sommaire" --css style.css --include-before-body couverture.html \
    --variable pagetitle="salonpi — kidcode ado" \
    -o livret.html
# pandoc affiche le titre en haut : on le retire, la couverture suffit
sed -i '/<header id="title-block-header">/,/<\/header>/d' livret.html
weasyprint livret.html livret.pdf
rm -f couverture.html
echo "✓ livret.html et livret.pdf générés"
