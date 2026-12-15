# Gemgem 2

Jeu de gemmes à aligner en Python / Pygame : quatre modes de jeu, une aventure de 5 000 niveaux, des gemmes spéciales qui se combinent, et une version jouable directement dans le navigateur.

![Menu principal](docs/captures/01_menu.jpg)

## Jouer

- **Dans le navigateur** : https://alain-ng.github.io/gemgem/
- **Sous Windows** : téléchargez `Gemgem-windows.zip` dans la page [Releases](https://github.com/ALAIN-NG/gemgem/releases), décompressez, lancez `Gemgem.exe`. Python n'est pas nécessaire.
  L'exécutable n'est pas signé numériquement : Windows affiche « Éditeur inconnu » ou « Windows a protégé votre ordinateur ». Cliquez sur **Informations complémentaires** puis **Exécuter quand même**. Chaque version publiée indique l'empreinte SHA-256 de l'archive et possède une attestation de provenance GitHub (`gh attestation verify Gemgem-windows.zip -R ALAIN-NG/gemgem`), qui prouve qu'elle a été construite à partir de ce dépôt.
- **Depuis les sources** (Windows, Linux, macOS) :

  ```bash
  pip install -r requirements.txt
  python main.py
  ```

## Modes de jeu

| Mode | Principe |
|---|---|
| Classique | Atteignez le score du niveau avant la fin du temps ; chaque niveau franchi rend du temps. Trois difficultés (plateau, nombre de couleurs, temps). |
| Aventure | 5 000 niveaux en 250 chapitres, avec un nombre de coups limité et des objectifs : score, gemmes à collecter, glace à briser (une ou deux couches), gemmes spéciales à créer. Chaque chapitre se termine par un défi plus difficile. Jusqu'à trois étoiles par niveau. |
| Contre-la-montre | Deux minutes pour marquer le plus de points ; chaque gemme spéciale créée ajoute 2 secondes. |
| Zen | Sans temps ni limite de coups, pour jouer tranquillement. La partie est sauvegardée quand vous quittez. |

| | |
|---|---|
| ![Cascade](docs/captures/04_cascade.jpg) | ![Carte de l'aventure](docs/captures/10_carte_aventure.jpg) |
| ![Niveau avec glace](docs/captures/12_niveau4_glace.jpg) | ![Hypercube](docs/captures/16_hypercube.jpg) |

## Gemmes spéciales

| Alignement | Gemme créée | Effet quand elle est détruite |
|---|---|---|
| 4 en ligne | Bombe | Explose la zone 3 × 3 autour d'elle |
| Forme en L ou en T | Étoile | Détruit sa ligne et sa colonne |
| 5 ou plus | Hypercube | Échangé avec une gemme, détruit toutes les gemmes de cette couleur |

Deux gemmes spéciales échangées l'une avec l'autre se combinent : deux bombes font une explosion 5 × 5, bombe + étoile détruit trois lignes et trois colonnes, hypercube + gemme spéciale transforme toutes les gemmes de la couleur, deux hypercubes vident le plateau. Les cascades multiplient les points.

Chaque couleur a sa propre forme (rond, carré, octogone, losange, triangle, hexagone, goutte), ce qui rend le jeu lisible pour les personnes daltoniennes.

## Commandes

| Action | Souris | Clavier |
|---|---|---|
| Échanger deux gemmes | Clic puis clic, ou glisser | Flèches pour se déplacer, Entrée pour sélectionner |
| Indice | Bouton « Indice » | H |
| Pause | Bouton « Pause » | P ou Échap |
| Plein écran | | F11 |

La fenêtre est redimensionnable ; le jeu se met en pause s'il perd le focus. Les réglages permettent de choisir le volume, la vitesse des animations, le délai avant les indices et un mode « animations réduites ».

## Sauvegarde

Scores (10 meilleurs par mode), progression de l'aventure, statistiques et partie en cours sont enregistrés dans `%APPDATA%\Gemgem` (Windows), `~/.local/share/gemgem` (Linux, macOS) ou le stockage local du navigateur.

## Développement

```
main.py              point d'entrée (boucle asynchrone, compatible pygbag)
gemgem/board.py      logique du plateau, sans affichage (gemmes spéciales, combos, cascades, glace)
gemgem/modes.py      règles des modes de jeu
gemgem/levels.py     niveaux de l'aventure : 20 faits main + générateur des niveaux 21 à 5 000
assets/levels.json   coups et seuils d'étoiles de chaque niveau généré (calibrés par simulation)
gemgem/scenes/       menu, partie, carte, scores, réglages, aide
assets/              gemmes, sons, musiques, polices
tests/               tests de la logique (pytest)
tools/               génération des ressources, partie automatique, calibrage des niveaux, construction de l'exécutable
```

```bash
pip install -r requirements-dev.txt
python -m pytest                        # tests de la logique du plateau
python tools/autoplay.py captures       # parcourt tous les écrans et modes sans affichage, enregistre des captures
python tools/calibrate_levels.py        # simule un joueur sur les 20 niveaux faits main
python tools/generate_levels.py         # recalibre les niveaux 21 à 5 000 (environ 20 min sur 2 cœurs)
python tools/build_exe.py               # exécutable dans dist/Gemgem/
python -m pygbag --build .              # version web dans build/web/
```

### Niveaux générés

Les niveaux 21 à 5 000 sont produits par un générateur déterministe : le niveau 1 234 est le même pour tout le monde. Il choisit la taille du plateau, le nombre de couleurs, les objectifs et un des dix motifs de glace selon la progression. La difficulté monte au fil des chapitres et à l'intérieur de chaque chapitre, et le 20ᵉ niveau de chaque chapitre est un défi.

Le nombre de coups et les seuils d'étoiles de chaque niveau viennent de `tools/generate_levels.py`. Ce script joue 16 parties par niveau avec un joueur automatique, puis fixe le nombre de coups pour obtenir le taux de réussite voulu : environ 85 % pour ce joueur au début, environ 45 % vers la fin, 30 % pour les derniers défis. Si un tirage donne un niveau trop court ou trop long, le script essaie une autre variante.

Les gemmes (`tools/make_gems.py`) ainsi que les sons et musiques (`tools/make_audio.py`) sont générés par programme ; relancer ces scripts recrée les fichiers de `assets/`.

Intégration continue (GitHub Actions) :
- `ci.yml` : tests et partie automatique à chaque envoi ;
- `web.yml` : construction de la version web et publication sur GitHub Pages à chaque envoi sur `main` (activer Pages avec la source « GitHub Actions » dans les réglages du dépôt) ;
- `windows.yml` : construction de `Gemgem.exe`, jointe à une version GitHub quand une étiquette `v*` est poussée (par exemple `git tag v2.0 && git push --tags`).

## Crédits

- Code et conception de cette version : Alain Gildas NGUEUDJANG DJOMO.
- D'après le jeu **Gemgem** d'**Al Sweigart** (*Making Games with Python & Pygame*, licence BSD simplifiée).
- Police Fredoka : SIL Open Font License.

Licence : BSD 2-Clause, voir [LICENSE](LICENSE).
