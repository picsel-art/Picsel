# Écran des prix · Boucherie La Cousinerie

Boucle animée de 92 secondes pour l'écran du magasin : accueil avec le logo, bœuf à griller, bœuf à mijoter, veau, agneau, volaille, offres volaille, offres viande (colis de 3 kg), grillades, fait maison.

## Fichiers

* `export/ecran-prix-boucherie-1080p30.mp4` : la vidéo à mettre sur une clé USB branchée sur la TV, lecture en mode répétition. 1920 × 1080, 30 i/s, H.264, la fin raccorde avec le début.
* `ecran-prix.html` : la même boucle en page autonome (polices, logo et photos inclus, marche hors ligne). À ouvrir dans Chrome en plein écran (F11) sur un mini PC ou une clé HDMI.
* `src/` : gabarit, polices (licence OFL), logo détouré (`assets/`), photos produits (`photos/`) et scripts de fabrication.

## Changer un prix

1. Ouvrir `src/ecran-prix.src.html` dans un éditeur de texte et aller au bloc `DATA`, en haut du script.
2. Modifier le prix entre apostrophes, avec la virgule : `['Entrecôte','19,90']`.
3. Régénérer la page : `python3 src/build.py`
4. Régénérer la vidéo : `node src/render-mp4.js ecran-prix.html export/ecran-prix-boucherie-1080p30.mp4` (Playwright et ffmpeg, environ 6 minutes).

Chaque écran garde 8 produits au maximum pour rester lisible à 4 mètres. Les noms trop longs se réduisent seuls.

## Logo et photos

* Logo : découpé en morceaux transparents depuis le fichier « vous souhaite la bienvenue » (dossier `src/assets/`). Pour une version encore plus nette, remplacer ces PNG par un export du logo vectoriel aux mêmes noms.
* Photos produits : une par écran, générées par IA dans Figma puis détourées (dossier `src/photos/`, format WebP transparent). Ce sont des photos d'illustration, pas les produits du magasin.
* Pour remplacer une photo par une vraie photo du comptoir : la détourer sur fond transparent, l'enregistrer dans `src/photos/` sous le même nom, puis refaire les étapes 3 et 4 ci dessus.

```js
vedette:{ nom:'Entrecôte', prix:'19,90', photo:'photos/entrecote.webp' }
```

Sans photo indiquée, l'écran revient au grand disque prix seul.

## Prix corrigés par rapport aux anciens écrans rouges

Les prix affichés viennent de la balance BMS (photos du 23/12/2026), pas des anciens écrans.

| Produit | Ancien écran | Caisse |
|---|---|---|
| Filet de bœuf | 32,90 | 34,90 |
| Rumsteck | 17,90 | 18,90 |
| Foie de bœuf | 7,90 | 6,90 |
| Foie de veau | 18,90 | 20,99 |
| Souris d'agneau | 18,90 | 19,90 |
| Côtelettes d'agneau | 17,90 | 18,90 |
| Gigot d'agneau entier | 17,90 | 18,90 |
| Épaule d'agneau | 16,90 | 17,90 |
| Tranches d'agneau marinées | 18,90 | 19,90 |
| Escalope de dinde | 11,99 | 11,90 |

## Mise à jour des prix du client (30/12/2026)

* Steak haché 14,90 · Côte filet d'agneau 18,90 · Saucisse à l'échalote 13,90 · Faux filet 19,90 · Escalope de veau 18,90 · Collier de veau 12,90 (ajouté).
* Bourguignon confirmé à 14,90.
* Offres volaille : 3 kg de cuisses 12 €, 3 kg de pilons 12 €, 3 kg de filet de poulet 25 €, 3 poulets PAC 20 €.
* Offres viande : 3 kg de viande hachée 38,70 €, 3 kg de collier de veau 36 €, 3 kg d'épaule de veau 39 €, 3 kg de jarret avec os 33 €.
* À confirmer : pilons 3 kg, le message disait « 2 € », lu 12 €.

## Non affichés

Illisibles ou sans unité claire sur la caisse : gigot raccourci, brochette kefta, saucisse kebab, cailles, tchicha, boudin blanc, poulet farci.
