# mes-patures.github.io

Le site HTTPS de Pâtures : https://mes-patures.github.io/

- La version web de Pâtures, d'une version déjà livrée (paquet
  `Patures-web-X.Y.Z.zip` du projet), publiée par le flux « publier »
  (Actions → publier → Run workflow → la version).
- `site/.well-known/assetlinks.json` : la déclaration qui relie ce site à
  l'application Android Pâtures (`app.patures.patures`, certificat de
  signature épinglé), pour que Google puisse proposer sur l'un les mots de
  passe enregistrés sur l'autre.
- `site/confidentialite/index.html` : la politique de confidentialité de
  Pâtures (https://mes-patures.github.io/confidentialite/), faite du même
  texte que celui de l'application (`assets/juridique/confidentialite.md`
  du dépôt de Pâtures ; un banc refuse tout écart).
- `site/telecharger/index.html` : la page de téléchargement de l'APK
  (https://mes-patures.github.io/telecharger/), un modèle que le flux
  « publier » remplit avec la version publiée, la taille et l'empreinte de
  l'APK qu'il vient de contrôler. Son adresse, sans « .apk », s'envoie là
  où un lien direct vers le fichier est bloqué (courriel).
- `versions.json` (https://mes-patures.github.io/versions.json), que le flux
  « publier » écrit d'après l'APK contrôlée : la dernière version publiée,
  sa taille et son empreinte, une entrée par plateforme. L'application
  Android la lit pour proposer sa mise à jour.
- `site/robots.txt` : aucune indexation par les moteurs de recherche, sauf
  la déclaration et la politique.
- `outils/index_phyto.py` et le flux « index phyto » : l'index des produits
  phytosanitaires autorisés, fait chaque semaine du catalogue E-Phy de
  l'Anses (« Données E-Phy – Anses », Licence Ouverte, data.gouv.fr). Il est
  sur la branche `ephy-v1`, qui ne contient que lui ; l'application y
  cherche la dernière édition. Il aide à reconnaître un produit : l'usage
  autorisé, la dose et les délais se lisent sur l'étiquette et sur
  https://ephy.anses.fr/.
- La branche `sons` : le fichier que l'application télécharge, à la demande,
  pour reconnaître un animal au son. Sa licence et ce qui y a été changé y sont
  dits.

Aucun code de l'application ici, aucun secret. Ce dépôt est la copie du
dossier `pages/` du dépôt de Pâtures (`docs/SITE-HTTPS.md`) : c'est là qu'il
se modifie.
