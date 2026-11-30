# Circuit de Principauté — générateurs

Scripts Python (Pillow) qui ont produit le tracé et le décor du Circuit de Principauté, à lancer depuis ce dossier :

1. `reel.py` (30/11) : VRAI tracé (`reel_mc.json`, lon/lat du jeu de données libre github.com/bacinger/f1-circuits, licence MIT,
   © Tomislav Bacinger) → `points.json` : spline à 1 m, courbure bornée (rayon ≥ 15 m sur l'axe, l'excès d'un virage est étalé
   sur ses voisins, même angle total), boucle refermée, longueur officielle 3 337 m, ligne 210 m avant Sainte-Dévote.
   Les altitudes et les murs sont repris de l'ancien tracé dessiné (`seg.json`) par les repères de virage, et le tracé est tourné
   au plus près de l'ancien pour garder le port du décor. Puis `vers_data.py` copie points, départ et tunnel dans `js/data.js`.
2. Ancien tracé dessiné à la main (n'est plus utilisé que pour les altitudes et les murs) : `design.py` / `fit2.py` / `render.py` → `seg.json`,
   `points.py`.
3. Après `node unreal/tools/export-data.mjs` : `deco.py` place le décor (port, quais, yachts, immeubles, monuments, tribunes,
   arbres, lampadaires) → `Content/Data/tracks/principaute_deco.json` ; aperçu `deco.png`.
   Les tribunes sont choisies avant l'eau (`plan_stand`) : leur emprise est vérifiée sur toute la piste (jamais dans un virage ni dans
   l'épingle) et le quai s'écarte derrière elles ; les lampadaires restent hors de l'asphalte. Les zones de façades (`zone`) ont été
   écrites pour l'ancien tracé : `k_dessin` y ramène chaque échantillon par les repères de virage. Casino et hôtel cherchent une place
   qui ne touche pas la piste (`landmark(..., foot=)`). Rayon minimal du tracé : 14 m
   (épingle, Rascasse), pour que la voiture (`steerAngle`, js/car.js) puisse braquer à toute vitesse.
4. `models.py` : modèles low-poly (yacht, voilier, casino, palais, lampadaire) ajoutés à `Content/Data/decor.json` ; `view3d.py` pour les vérifier.

`common.py` et `geo.py` : chargement de la piste, outils de géométrie (polygones, grille d'occupation).
