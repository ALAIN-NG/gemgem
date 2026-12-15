## Gemgem {{TAG}}

**Jouer dans le navigateur :** https://alain-ng.github.io/gemgem/

**Windows :** téléchargez `Gemgem-windows.zip`, décompressez-le dans un dossier, puis lancez `Gemgem.exe` (Python n'est pas nécessaire).

### Nouveautés de la 2.0.1
- Version web : le jeu démarre désormais dans le navigateur (l'écran restait gris).
- Panneau de pause : les trois boutons tiennent dans le panneau.
- En cas d'erreur au démarrage, le détail est enregistré dans `%APPDATA%\Gemgem\erreur.txt`.

### Avertissement « Éditeur inconnu » / SmartScreen
L'exécutable n'est pas encore signé numériquement : Windows peut afficher « Windows a protégé votre ordinateur ». Cliquez sur **Informations complémentaires**, puis **Exécuter quand même**.

Pour vérifier que l'archive est authentique :
- empreinte SHA-256 de `Gemgem-windows.zip` : `{{SHA256}}`
  (sous Windows : `Get-FileHash Gemgem-windows.zip` dans PowerShell) ;
- attestation de provenance GitHub (prouve que l'archive a été construite par GitHub Actions à partir de ce dépôt) :
  `gh attestation verify Gemgem-windows.zip -R ALAIN-NG/gemgem`
