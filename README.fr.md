# Seventh Moon Lora Studio

**Un seul node pour toutes tes LoRAs.** Retrouve un style à sa couverture, teste le prompt d’une image Civitai et garde tes réglages pour le prochain workflow.

**[Télécharger le ZIP 0.6.0](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/SeventhMoon-LoRA-Studio.zip)** · [Nouveautés de la 0.6.0](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/tag/v0.6.0) · [English documentation](README.md)

| SML LoRA Library | Ajoute une LoRA en un clic |
|:---:|:---|
| <img src="docs/media/v060-sidebar.png" width="285" alt="SML LoRA Library · LoRA · +"> | Ouvre **SML LoRA Library** dans la barre latérale de ComfyUI. Repère la couverture de ton choix dans ta bibliothèque et clique sur le **+** à droite de la ligne. La LoRA rejoint directement le node **SML Power LoRA**.<br><br>Clique sur **See** pour parcourir les exemples et leurs prompts disponibles. Si ton workflow contient plusieurs nodes de chargement, sélectionne d’abord celui que tu veux utiliser.<br><br>Garde le même seed et désactive une ligne pour comparer les rendus. Enregistre ta combinaison dans **Presets**. |

- **Cherche par couverture.** Passe de la grille à la liste et combine les filtres par modèle de base, catégorie, source, favoris et présence d’un prompt. Classe une sélection entière en une fois.
- **Retrouve les réglages d’un exemple.** Chaque fiche accueille jusqu’à 15 exemples Civitai ou personnels. Dans **Prompt & settings**, consulte le prompt positif, le négatif, le seed, le sampler et les autres paramètres disponibles pour l’image choisie. **Tools → Import example metadata** complète les fiches en arrière-plan.
- **Choisis ce qui reste visible.** Le filtre SFW démarre verrouillé par défaut. Studio classe les modèles et versions signalés comme explicites sur Civitai et filtre aussi les exemples individuellement. Tu peux marquer plusieurs LoRAs **NSFW**, masquer d’autres catégories et utiliser les presets dont toutes les LoRAs sont visibles et disponibles.
- **Garde tes piles et ta bibliothèque.** Un preset retient l’ordre, les forces, les lignes actives, les groupes et les mots déclencheurs sélectionnés. Pour changer d’installation, exporte le ZIP avec les fiches, les presets et les médias en cache. Copie les poids des LoRAs séparément en conservant leurs chemins relatifs.

[Menus en images](docs/guide.md#menu-reference) · [Historique](CHANGELOG.md)

## Démonstration

<p align="center">
  <a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><img src="docs/media/v060-comfyui.gif" width="960" alt="Ajout de LoRAs depuis la bibliothèque, changement d’ordre et remplacement dans ComfyUI"></a>
</p>

<p align="center"><a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><strong>Télécharger la démo en pleine résolution</strong></a> · WebM · 33 s · 1868 × 922 · 2,57 Mo</p>

Clique sur le nom d’une LoRA dans la pile pour ouvrir **Replace LoRA**. Avec **See**, tu peux examiner les exemples de chaque fiche. Clique sur **Replace** sous la LoRA de ton choix pour remplacer cette ligne.

Pour tester les mêmes LoRAs dans l’ordre inverse, ouvre **… → Move down** sur la première ligne. Les valeurs MODEL et CLIP suivent chaque LoRA. Pour retrouver cette combinaison dans un autre workflow, ouvre **…** à côté de **+ Add LoRA** et choisis **Presets → Save current stack**.

## Installation

Dans une installation ComfyUI classique, ouvrir un terminal à la racine de ComfyUI en utilisant son environnement Python.

```cmd
git clone https://github.com/marcmalade/SeventhMoon-LoRA-Studio.git custom_nodes/SeventhMoon-LoRA-Studio
python -m pip install -r custom_nodes/SeventhMoon-LoRA-Studio/requirements.txt
```

- **ZIP**. Télécharger la dernière version ci-dessus et extraire le dossier `SeventhMoon-LoRA-Studio` dans `ComfyUI/custom_nodes/`. Vérifier que `__init__.py` est à la racine du dossier du node, puis exécuter la commande `pip install` ci-dessus avec le Python de ComfyUI (3.11 ou plus récent).
- **Windows Portable**. Depuis la racine `ComfyUI_windows_portable`, après la copie ou le clonage dans `ComfyUI/custom_nodes/`, exécuter `python_embeded\python.exe -m pip install -r ComfyUI\custom_nodes\SeventhMoon-LoRA-Studio\requirements.txt`.
- **ComfyUI Manager**. Si l’installation par URL Git est disponible, utiliser l’adresse du dépôt, puis redémarrer ComfyUI. [Guide officiel d’installation](https://docs.comfy.org/installation/install_custom_node)

Redémarrer ComfyUI. Le node accepte les versions de Pillow et d’aiohttp utilisées par ComfyUI, y compris quand d’autres extensions ont besoin de Pillow 12. Avant Pillow 13, les aperçus affichent dans le navigateur les fichiers déjà stockés. À partir de Pillow 13, LoRA Studio peut produire des miniatures plus légères sur le serveur. Le catalogue, les fiches privées, les prompts et les nodes sont utilisables sans compte ni clé API.

Pour mettre à jour une installation Git, lancer `git pull --ff-only` dans le dossier du node. Pour une installation ZIP, remplacer ce dossier par celui du dernier ZIP. Réinstaller les dépendances et redémarrer ComfyUI. La bibliothèque est stockée dans le dossier utilisateur de ComfyUI.

## Brancher le node dans un workflow

| Node | Branchement |
| --- | --- |
| **SML Power LoRA (Model Only)** | Relier `MODEL` entre le chargeur de modèle et le sampler ou le guider. |
| **SML Power LoRA (Model and CLIP)** | Relier `MODEL` et `CLIP`. Brancher la sortie `CLIP` sur le node d’encodage de texte. |

Dans le menu du graphe, chercher **SML Power LoRA** ou ouvrir la catégorie **Seventh Moon Labs**. Le node applique les LoRA sans exiger de prompt. La sortie `STRING` peut rester débranchée et ne renvoie que les trigger words cochés explicitement.

1. Ouvrir **Add LoRA**, puis cliquer sur **+** dans la ligne ou la tuile. Sa force recommandée est copiée dans la ligne si elle existe. La valeur initiale est `1` pour une fiche sans force enregistrée. Les flèches des champs **MODEL** et **CLIP** ajustent chaque force par pas de `0,05`.
2. Modifier la **force** directement dans la ligne. La variante Model and CLIP possède des valeurs `MODEL` et `CLIP` indépendantes. Mettre une force à `0` pour ignorer cette branche. Dans `ⓘ`, **Apply to stack** recopie la force recommandée sur la branche modèle.
3. La corbeille d’une ligne retire le LoRA du stack. Dans **… → Set category**, laisser le champ vide place la ligne sans catégorie. **Use library category** reprend celle de la fiche. **Stack options → Group by category** affiche des groupes repliables en conservant l’ordre d’application et les forces.
4. Enregistrer les piles dans **Stack options → Presets**. Le workflow conserve sa propre pile, ses catégories et l’état des groupes repliés. Un clic hors d’un menu le ferme.

Même avec le cadenas fermé, **Presets** permet de créer, remplacer, charger et supprimer les piles dont toutes les LoRAs sont visibles et disponibles. Studio masque la pile entière si une seule de ses LoRAs est masquée ou introuvable, même sur une ligne désactivée. Le contrôle utilise les catégories actuelles de la bibliothèque et s’effectue à nouveau au chargement. Les presets masqués conservent leur nom et leurs réglages. Ils réapparaissent au déverrouillage dans **Filters**.

## Bibliothèque et fiches

Dans **View**, sélectionne **Thumbnails** puis **File date · newest first** pour voir les fichiers modifiés le plus récemment en haut de la liste.

- Ouvrir **SML LoRA Library** dans la barre latérale. Le catalogue utilise les chemins et les extensions enregistrés par ComfyUI pour `loras`, sous-dossiers compris. **Rescan files** actualise la présence des fichiers. En cas de collision de chemin relatif entre deux racines, ComfyUI choisit le fichier de la première racine correspondante.
- Dans la barre latérale, **+** envoie le LoRA au seul loader du graphe, même s’il est désélectionné. Si plusieurs loaders sont présents, Studio privilégie celui qui est sélectionné ou le dernier utilisé, puis demande de choisir si nécessaire. Cliquer sur la ligne sélectionne le LoRA. Maj + clic sélectionne une plage. Ctrl/Cmd + clic ajoute ou retire une fiche. Ctrl/Cmd + A dans les résultats sélectionne toutes les fiches filtrées. Vérifier le nombre de fiches hors filtre avant de valider le classement. Le titre et **See** ouvrent la fiche modifiable.
- Dans **View**, choisir **List** pour afficher les titres et les informations sans charger les vignettes. **Thumbnails** les rétablit dans la barre latérale. Dans **Expand** et le sélecteur, cette option s’appelle **Tiles**. Le navigateur mémorise le choix.
- **Group by…** groupe les fiches par modèle de base, par catégorie, ou par les deux dans l’ordre choisi. **Add LoRAs** ouvre une sélection multiple avec recherche instantanée. **Unassigned → Assign LoRAs** permet d’affecter plusieurs fiches sans catégorie à une catégorie existante ou nouvelle.
- Le menu **Categories** de la bibliothèque et du sélecteur permet de rechercher puis de cocher les catégories à afficher. **Artistic**, **Characters**, **NSFW** et **Styles** sont proposées par défaut. Ce filtre se combine avec le filtre de modèles de base.
- Le bouton **Category** d’un LoRA et le menu **Categories** de sa fiche permettent de lui affecter plusieurs catégories. Dans chaque menu, **+ New Category** se trouve en dernière ligne. Dans la bibliothèque, le **×** à côté d’une catégorie permet de la supprimer après confirmation. Chaque LoRA conserve ses autres catégories et passe dans **Unassigned** s’il n’en reste aucune.
- Dans **Filters**, le cadenas active ou désactive le filtre SFW pour tout le catalogue. Fermé, il masque les LoRAs des catégories cochées et les exemples sensibles. Ouvert, il retire ce masquage. Les autres filtres de recherche continuent de s’appliquer.
- L’œil à côté du cadenas ouvre **Hidden categories**. Choisir les catégories à masquer, puis **Save**. **NSFW** reste cochée pour que le filtre actif couvre toujours les contenus classés 18+. **Lock filter at ComfyUI startup** est coché par défaut et règle uniquement le prochain démarrage.
- Les classements explicites du modèle ou de la version Civitai ajoutent automatiquement **NSFW**. Une image explicite isolée est masquée individuellement. Les contenus non identifiés peuvent rester visibles. Pour classer plusieurs LoRAs, les sélectionner, puis choisir **Categories → NSFW → Apply** dans la barre de sélection. Les autres catégories sont conservées. Pour retirer une affectation manuelle, ouvrir le cadenas, sélectionner les fiches et cocher **Remove from selected LoRAs** et **NSFW** puis **Apply**. Une classification automatique reste active.
- Ouvrir le cadenas pour utiliser les sauvegardes complètes, la suppression globale de catégories ou la recherche automatique par empreinte.
- **Tools → Import example metadata** lance sur le serveur ComfyUI la récupération des réglages des exemples Civitai accessibles dans la bibliothèque. Les fiches privées ou hors ligne sont ignorées, les modifications manuelles sont préservées. On peut fermer le panneau puis le rouvrir pour suivre la progression. **Stop metadata import** arrête le traitement et conserve les fiches déjà enregistrées. Changer le mode SFW en cours arrête aussi l’import.
- Si la recherche ne donne aucun résultat, **Clear search and filters** efface la recherche et les filtres actifs. Les catégories masquées restent masquées.
- **Filters → Base models** propose le catalogue public Civitai et les noms de modèles locaux. Saisis le début du nom de ton modèle de base pour réduire la liste. Le navigateur mémorise les modèles cochés pour la bibliothèque et le sélecteur.
- Le menu de tri près du nombre de résultats classe les LoRAs par nom affiché, taille ou date de modification du fichier, dans les deux sens. Choisir **File date · newest first** pour voir les fichiers récemment modifiés en haut. Le navigateur mémorise ce choix pour la bibliothèque et le sélecteur. **Tools → Rescan files** met à jour les métadonnées des fichiers immédiatement.

Cliquer en dehors d’une fenêtre de Studio ou sur sa **×** la ferme.
- Dans **Prompts**, écrire ou coller un **Default prompt** et éventuellement un **Default negative prompt**, y compris pour un LoRA privé. Le formulaire enregistre automatiquement les modifications. **Save now** permet de lancer l’écriture immédiatement ou de réessayer après une erreur. Les actions de copie de la fiche permettent de réutiliser ces prompts.
- Dans une fiche, ajouter ou déposer des PNG, JPEG, GIF, WebP, MP4 et WebM. La visionneuse conserve les proportions. Utiliser `←` et `→` pour naviguer, `+` et `−` pour zoomer, `0` pour revenir à l’ajustement et `Échap` pour quitter le plein écran ou fermer la fiche. Au zoom, faire glisser l’image pour la déplacer. Le ruban accepte la molette et le trackpad.
- Les commandes de galerie permettent de déplacer une image, lui donner une légende, la choisir comme couverture, remplacer une image personnelle ou la retirer. La copie locale originale reste disponible en pleine définition pendant la consultation.
- **Prompt & settings** présente les données de génération fournies par Civitai quand elles sont disponibles. Pour n’importe quelle image d’exemple, écris ou colle tes propres valeurs, puis utilise **Copy prompt** ou **Use as default** pour le transférer dans la fiche. Les prompts négatifs ont les mêmes commandes. L’éditeur d’image enregistre automatiquement les saisies et propose **Save now**. Les données locales et les métadonnées récupérées sont incluses dans la sauvegarde ZIP.
- Chaque trigger a sa propre zone de texte, retours à la ligne compris. Cliquer sur son libellé le copie. **Copy selected** copie les triggers cochés. Quand la fiche est ouverte depuis un node, ces cases déterminent aussi sa sortie `STRING`.
- Une fiche conserve son identifiant lors d’un renommage reconnu par le système de fichiers. Si un déplacement change son identité, ouvrir la fiche signalée absente et utiliser **Relink missing file**. La fiche de destination doit être non renseignée pour éviter de fusionner deux fiches personnelles par inadvertance.

### Retrouver les paramètres d’un exemple

Ouvrir **See**, choisir une image puis **Prompt & settings**. Le bouton **Copy prompt** copie le texte pour un essai. **Use as default** l’enregistre sur la fiche. Pour compléter une fiche associée à Civitai, utiliser **Find metadata**. Pour traiter la bibliothèque, choisir **Tools → Import example metadata**.

<img src="docs/media/v060-card.png" width="800" alt="Exemples et paramètres dans une fiche LoRA">

## Compatibilité

Les deux variantes utilisent le chargement LoRA natif de ComfyUI. Choisir un LoRA compatible avec le modèle ou l’encodeur relié. Pour un format ou un adaptateur qui exige un chargeur dédié, utiliser ce chargeur dans le workflow. Si aucun poids ne correspond aux entrées actives, SML indique le nom du fichier. [Chargeurs LoRA natifs](https://docs.comfy.org/built-in-nodes/LoraLoader)

Ouvrir dans ComfyUI les workflows enregistrés avec les anciens nodes propres à un modèle, puis les réenregistrer. Leurs nodes sont convertis en **SML Power LoRA (Model Only)** en gardant leurs connexions et les réglages de leur pile. Pour les anciens payloads API envoyés directement à ComfyUI, réexporter le workflow mis à jour ou remplacer le `class_type` de l’ancien node par `SMLPowerLoRA`.

Le widget s’appuie sur `addDOMWidget` et l’entrée de workflow reste un `STRING`. Sur un frontend où le widget DOM est indisponible, le champ JSON natif reste visible et les fiches sont accessibles depuis la bibliothèque. [Extensions JavaScript ComfyUI](https://docs.comfy.org/custom-nodes/js/javascript_overview) · [Barre latérale ComfyUI](https://docs.comfy.org/custom-nodes/js/javascript_sidebar_tabs)

## Civitai

L’ouverture de la bibliothèque, du sélecteur ou d’une fiche déclenche en arrière-plan une recherche par SHA-256 sur Civitai. Les fiches marquées explicitement **Private** sont ignorées. Un fichier inchangé sans résultat peut être recherché à nouveau après sept jours. Décochez **Auto Civitai lookup** dans **Tools** pour désactiver la recherche automatique. Le menu **Civitai** d’une fiche permet aussi d’associer une URL ou un identifiant de version.

La galerie affiche jusqu’à 15 exemples. La couverture, les ajouts personnels et les exemples dont les réglages ou la légende ont été modifiés passent en priorité. Les anciens exemples restent dans les exports. Les miniatures sont mises en cache pendant la synchronisation. **Load full size** télécharge l’original de l’image sélectionnée. Pour une fiche déjà liée, **Civitai → Refresh** récupère les vidéos disponibles. Le bouton **Play video** charge les clips MP4 et WebM dans le lecteur intégré. **Download examples for offline use** met les exemples distants affichés en cache. Le serveur traite les pages que Civitai expose avec les permissions du compte et de la région. Pour authentifier les requêtes API, définir la variable `SML_CIVITAI_API_TOKEN` dans l’environnement qui démarre ComfyUI. [API publique Civitai](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/index.md) · [Pagination et permissions des exemples](https://github.com/civitai/civitai/blob/main/src/pages/api/v1/images/index.ts)

## Sauvegarde et migration

Par défaut, Studio conserve le catalogue, les presets, les médias en cache et les préférences de visibilité dans `ComfyUI/user/seventh-moon-lora-studio/`, à part du code installé dans `custom_nodes`. Avant une mise à jour, arrête ComfyUI et sauvegarde ce dossier utilisateur. Garde-le en place lors du remplacement du node. Ton navigateur mémorise le tri et la taille des vignettes.

Les anciennes catégories masquées dans le navigateur sont reprises à la première ouverture de la bibliothèque. Les exports ZIP et JSON incluent aussi la liste des catégories masquées.

La base SQLite distingue les valeurs personnelles des métadonnées Civitai. Les copies d’images sont stockées séparément dans `media`. Chaque import d’image valide le format réel et autorise jusqu’à 48 Mio et 64 mégapixels.

Toute personne ayant accès à l’instance ComfyUI peut consulter ce catalogue partagé. Pour un accès à distance, protège ComfyUI par une passerelle authentifiée ou utilise un réseau privé.

Ouvrir le cadenas dans **Filters** pour accéder aux sauvegardes. Dans **SML LoRA Library → Backups**, **Export ZIP** sauvegarde les fiches, les exemples déjà mis en cache, leur ordre, les couvertures et les presets. L’export s’arrête si un exemple personnel visible a perdu son original. **Export JSON** sauvegarde les métadonnées et les références. **Import backup** fusionne les fiches en préservant les modifications locales et signale les originaux manquants dans les anciens ZIP. Les poids sont à copier séparément vers les chemins `loras` de la nouvelle installation. Les presets de même nom déjà présents sont prioritaires à l’import.

## API locale

Les routes sont accessibles sous `/api/sml-lora` dans ComfyUI. Les mutations exigent l’en-tête `X-SML-Studio: 1`. Le flux d’import des images et des archives reçoit directement les octets du fichier. Les autres corps de mutation sont des objets JSON.

| Méthode et route | Fonction |
| --- | --- |
| `GET /catalog`, `POST /scan` | Lire ou rescanner le catalogue. Ajouter `?view=library` pour la liste allégée ou `?view=stack` pour les libellés des nodes. |
| `GET /lookup?file=…`, `GET /cards/{id}` | Retrouver une fiche |
| `PATCH /cards/{id}`, `POST /cards/{id}/relink` | Modifier les champs ou relier un fichier |
| `GET /cards/{id}/media?offset=…&limit=…` | Consulter jusqu’à 15 exemples de la galerie |
| `POST /cards/{id}/media[?replace=…]` | Importer ou remplacer une image |
| `PATCH /cards/{id}/media/{id}` | Actions `cover`, `remove`, `caption`, `move`, `generation` |
| `GET /cards/{id}/media/{id}/generation` | Lire les prompts et réglages associés à une image |
| `GET /images/{id}/original`, `GET /images/{id}/thumbnail` | Lire une image, une vidéo ou une miniature en cache |
| `POST /cards/{id}/media/{id}/download` | Mettre en cache une image Civitai en HD |
| `POST /cards/{id}/civitai` | Démarrer `url`, `hash`, `refresh` ou `offline` |
| `GET` / `DELETE /jobs/{id}` | Suivre ou annuler une opération Civitai |
| `GET /presets?view=names`, `GET /presets?name=…`, `POST` / `DELETE /presets` | Lister, charger, enregistrer ou supprimer les presets autorisés |
| `GET` / `POST /backup/{json\|zip}` | Exporter ou importer une sauvegarde |
| `GET` / `POST /policy`, `POST /policy/categories`, `POST /policy/startup`, `POST /policy/recheck` | Consulter et régler le filtre du catalogue |
| `GET` / `POST` / `DELETE /civitai/metadata/import` | Suivre, lancer ou arrêter l’import des réglages |
| `POST /cards/{id}/metadata` | Rechercher les métadonnées d’un exemple |

<img src="docs/media/v060-batch.png" width="290" alt="Deux LoRAs sélectionnées"> <img src="docs/media/v060-selection.png" width="248" alt="Attribution de catégories au lot">

## Retour à une version précédente

Avant la mise à jour, fermer ComfyUI et copier le dossier du node et le dossier utilisateur **seventh-moon-lora-studio** dans un emplacement séparé. Pour revenir en arrière, fermer ComfyUI, conserver une copie des données récentes, puis restaurer ensemble les deux dossiers d’origine. Redémarrer ComfyUI et actualiser la page avec Ctrl + F5.

## Installation sur une autre instance ComfyUI

Installer l’extension et ses dépendances dans l’environnement Python de l’autre instance. Placer les poids dans ses chemins `loras` avec les mêmes noms relatifs et la même casse. Le workflow transporte les chemins, les forces, l’ordre et les triggers sélectionnés. Pour transférer aussi les fiches et les médias, utiliser l’export ZIP puis l’import sur la nouvelle instance.

## Licence et références

Le code et la documentation sont distribués sous licence MIT. Le logo Seventh Moon Labs est un élément de marque et reste la propriété de Seventh Moon Labs. [Licence](LICENSE)

L’interface de rgthree a servi de référence fonctionnelle. Seventh Moon Lora Studio utilise son propre code et ses propres routes. Les maquettes et les images de test ne font pas partie de l’extension. [rgthree Power LoRA Loader](https://github.com/rgthree/rgthree-comfy/blob/main/src_web/comfyui/power_lora_loader.ts) · [Licence rgthree](https://github.com/rgthree/rgthree-comfy/blob/main/LICENSE)

Les LoRAs de la série DC présentées dans les exemples sont signées **[dkpc69](https://civitai.com/user/dkpc69)**. [DC Ancient Futurism Style 1](https://civitai.com/models/2384168?modelVersionId=3240267), [DC Obsidian Monochrome](https://civitai.com/models/2411024?modelVersionId=3336109), [DC Vast Expanse](https://civitai.com/models/2871922?modelVersionId=3244890).
