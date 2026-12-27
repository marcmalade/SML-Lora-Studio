# Seventh Moon Lora Studio

**Un seul node pour toutes tes LoRAs.** Retrouve un style à sa couverture, teste le prompt d’une image Civitai et garde tes réglages pour le prochain workflow.

| SML LoRA Library | Ajoute une LoRA en un clic |
|:---:|:---|
| <img src="../media/v060-sidebar.png" width="285" alt="SML LoRA Library · LoRA · +"> | Ouvre **SML LoRA Library** dans la barre latérale de ComfyUI. Repère la couverture de ton choix dans ta bibliothèque et clique sur le **+** à droite de la ligne. La LoRA rejoint directement le node **SML Power LoRA**.<br><br>Clique sur **See** pour parcourir les exemples et leurs prompts disponibles. Si ton workflow contient plusieurs nodes de chargement, sélectionne d’abord celui que tu veux utiliser.<br><br>Garde le même seed et désactive une ligne pour comparer les rendus. Enregistre ta combinaison dans **Presets**. |

- **Cherche par couverture.** Passe de la grille à la liste et combine les filtres par modèle de base, catégorie, source, favoris et présence d’un prompt. Classe une sélection entière en une fois.
- **Retrouve les réglages d’un exemple.** Chaque fiche accueille jusqu’à 15 exemples Civitai ou personnels. Dans **Prompt & settings**, consulte le prompt positif, le négatif, le seed, le sampler et les autres paramètres disponibles pour l’image choisie. **Tools → Import example metadata** complète les fiches en arrière-plan.
- **Choisis ce qui reste visible.** Le filtre SFW démarre verrouillé par défaut. Studio classe les modèles et versions signalés comme explicites sur Civitai et filtre aussi les exemples individuellement. Tu peux marquer plusieurs LoRAs **NSFW**, masquer d’autres catégories et utiliser les presets dont toutes les LoRAs sont visibles et disponibles.
- **Garde tes piles et ta bibliothèque.** Un preset retient l’ordre, les forces, les lignes actives, les groupes et les mots déclencheurs sélectionnés. Pour changer d’installation, exporte le ZIP avec les fiches, les presets et les médias en cache. Copie les poids des LoRAs séparément en conservant leurs chemins relatifs.

<p align="center">
  <a href="#studio-installation">Installation</a> · <a href="#studio-newest">Tester les derniers téléchargements</a> · <a href="#studio-stack">Créer et réorganiser une pile</a> · <a href="#studio-presets">Sauvegarder et réutiliser une pile</a> · <a href="#studio-options">Toutes les options</a> · <a href="#studio-inspiration">Inspiration</a>
</p>
<p align="center">
  <a href="../../README.md">English</a> · <a href="de.md">Deutsch</a> · <a href="zh-CN.md">简体中文</a> · <a href="ja.md">日本語</a> · <a href="ru.md">Русский</a> · <a href="es.md">Español</a>
</p>

---

<a name="studio-installation"></a>

## Installation

1. Dans **ComfyUI Manager**, cherche **Seventh Moon Lora Studio** ou `seventh-moon-lora-studio` et installe le pack.
2. Redémarre ComfyUI. Ouvre **SML LoRA Library** dans la barre latérale ou cherche **SML Power LoRA** dans la catégorie **Seventh Moon Labs**.

Pour installer directement la dernière version, utilise le ZIP de la release. Le guide couvre aussi Git et Windows Portable. [ZIP de la dernière version](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/latest/download/SeventhMoon-LoRA-Studio.zip) · [Comfy Registry](https://registry.comfy.org/publishers/seventh-moon-labs/nodes/seventh-moon-lora-studio) · [Guide utilisateur en anglais](../guide.md#installation)

---

<a name="studio-newest"></a>

## Tester les derniers téléchargements

1. Place le fichier dans l’un des dossiers `loras` configurés dans ComfyUI.
2. Ouvre **SML LoRA Library** ou **+ Add LoRA**, puis choisis **File date · newest first**. Tu accèdes aux fichiers récents sans chercher leur nom ni faire défiler la collection. Si un fichier n’apparaît pas, lance **Tools → Rescan files**.
3. Clique sur une ligne pour la sélectionner, sur **+** pour ajouter la LoRA ou sur **Replace** pour la remplacer. Le titre et **See** ouvrent la fiche.

La liste remonte en haut après un changement de tri et affiche la date de modification de chaque fichier. Le navigateur mémorise ce choix pour la bibliothèque et le sélecteur. Si une copie conserve une ancienne date de modification, c’est cette date qui sert au tri.

Si la recherche ne donne rien, **Clear search and filters** réinitialise les filtres sans révéler les catégories masquées.

Dans **Filters**, le cadenas fermé masque les catégories cochées. L’œil ouvre **Hidden categories**. **NSFW** y figure par défaut. Le réglage **Lock filter at ComfyUI startup** active le filtre au démarrage. Tu peux enregistrer et charger des presets si toutes leurs LoRAs sont visibles et disponibles. Une seule ligne masquée ou introuvable suffit à masquer la pile entière, même si la ligne est désactivée.

<p align="center"><img src="../media/v060-filters.png" width="231" alt="Filters · SFW"> <img src="../media/v060-hidden.png" width="430" alt="Hidden categories"></p>

Tu préfères voir les couvertures ? Dans le sélecteur, choisis **View → Tiles**. Quand tu remplaces une ligne, clique sur **Replace** sous l’image voulue.

Les tuiles verticales affichent les aperçus entiers, à leurs proportions d’origine.

<details>
<summary><strong>Les 11 modes de tri</strong></summary>

<div align="justify">

<p align="justify">Choisis la date du fichier pour retrouver un téléchargement, la date de la fiche pour reprendre une modification, ou la taille pour repérer les adaptateurs les plus lourds.</p>

- **Name · A–Z** et **Name · Z–A** classent les noms affichés dans les deux sens.
- **File size · largest first** et **File size · smallest first** classent les fichiers par taille.
- **File date · newest first** et **File date · oldest first** classent les dates de modification dans les deux sens.
- **Card updates · newest first** remonte les fiches modifiées ou synchronisées récemment.
- **Base model · A–Z / Z–A** · **Category · A–Z / Z–A** — Trie aussi par modèle de base ou par catégorie, dans les deux sens.

</div>

</details>

---

<a name="studio-stack"></a>

## Créer et réorganiser une pile

- **SML Power LoRA (Model Only)** s’insère sur la branche `MODEL` entre le chargeur et le sampler ou le guider. Chaque LoRA a une force.
- **SML Power LoRA (Model and CLIP)** reçoit `MODEL` et `CLIP`. Relie sa sortie `CLIP` au node d’encodage du texte. Les deux forces sont indépendantes pour chaque LoRA.

**Change l’ordre sans retoucher les forces.** Dans le menu **…** d’une ligne, choisis **Move up** ou **Move down**. La ligne change de place dans l’ordre d’application en conservant ses forces **MODEL** et **CLIP**, son activation, sa catégorie et les triggers cochés.

Crée des groupes repliables avec **Stack options → Group by category** et retrouve la liste dans l’ordre d’application avec **Show application order**. Le regroupement agit sur l’affichage.

### En action

<p align="center">
  <a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><img src="../media/v060-comfyui.gif" width="960" alt="Ajout de LoRAs depuis la bibliothèque, changement d’ordre et remplacement dans ComfyUI"></a>
</p>

<p align="center"><a href="https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/download/v0.6.0/Seventh-Moon-Lora-Studio-0.6.0-ComfyUI.webm"><strong>Télécharger la démo en pleine résolution</strong></a> · WebM · 33 s · 1868 × 922 · 2.57 MB</p>

Essaie deux styles avec le même seed. Déplace une LoRA avec **Move down** pour comparer les rendus, puis enregistre la pile dans **Presets**.

[Changelog](../../CHANGELOG.md)

<details>
<summary><strong>Commandes de la pile et triggers</strong></summary>

<div align="justify">

<p align="justify">Teste une pile entière ou un seul adaptateur et choisis les triggers à transmettre au workflow.</p>

- **Enabled** et les cases de ligne activent ou désactivent la pile entière ou un LoRA en gardant les réglages.
- **+ Add LoRA** ajoute un adaptateur. Clique sur le nom d’une ligne pour le remplacer avec ses propres valeurs de départ, tout en gardant l’état activé ou désactivé.
- La **force** commence à la valeur recommandée ou à `1`. Les décimales et valeurs négatives sont acceptées. `0` ignore la branche concernée. **ⓘ → Apply to stack** réapplique la force recommandée sur la branche modèle.
- Dans **ⓘ**, coche les termes de la sortie **Selected triggers**. Elle regroupe les termes sélectionnés des lignes actives. Clique sur un terme pour le copier ou sur **Copy selected** pour copier la sélection.
- La corbeille sur chaque ligne retire le LoRA du stack. Dans **… → Set category**, laisse le champ vide pour retirer la catégorie de la ligne ou clique sur **Use library category** pour reprendre celle de la fiche. **Expand all groups** et **Collapse all groups** agissent sur tous les groupes.

</div>

</details>

---

Ouvre **See** pour examiner un exemple. Dans **Prompt & settings**, choisis **Copy prompt** pour un essai ou **Use as default** pour garder le prompt sur la fiche.

---

<a name="studio-presets"></a>

## Sauvegarder et réutiliser une pile
Charger ou sauvegarder un preset avec le cadenas fermé reste possible si chaque LoRA de la pile est visible et disponible. Une ligne masquée ou introuvable suffit à masquer la pile entière, même si tu as désactivé la ligne.

1. **Enregistre une combinaison.** Dans **Stack options → Presets → Save current stack**, donne un nom à la pile. Le preset garde les LoRAs, l’ordre, les forces, les activations, les triggers et le regroupement. Studio demande confirmation avant d’écraser un preset du même nom.
2. **Réutilise-la dans un autre workflow.** Sur la même instance ComfyUI, ouvre **Presets** sur un autre node SML et choisis le nom enregistré. Cela remplace la pile courante de ce node. Le bouton **×** supprime le preset.
3. **Transfère-la vers une autre installation.** Choisis **SML LoRA Library → Backups → Export ZIP**, puis **Import backup** à destination. **Export JSON** transporte aussi les presets et les références. Installe les fichiers de poids sous les mêmes chemins relatifs dans `loras`. En cas de doublon de nom, le preset de destination est conservé.

Un workflow enregistré transporte aussi sa propre pile. Utilise la variante Model and CLIP pour appliquer les deux branches.

---

<a name="studio-options"></a>

## Toutes les options

<details>
<summary><strong>Bibliothèque, recherche et filtres</strong></summary>

<div align="justify">

<p align="justify">Explore les dossiers et sous-dossiers de LoRAs de ComfyUI depuis la bibliothèque ou le sélecteur.</p>

- **Search LoRAs** recherche dans les noms, le fichier, le modèle de base, l’auteur, la catégorie et les tags.
- **Filters → Base models** permet de chercher par début de nom dans les modèles publics de Civitai et les noms de modèles locaux. Tape les premières lettres du modèle que tu utilises, puis coche les modèles à afficher. Le navigateur mémorise la sélection.
- Dans le menu **Categories** de la barre d’outils, recherche et coche les catégories à afficher. **Unassigned → Assign LoRAs** permet de classer plusieurs fiches sans catégorie en une fois.
- Le bouton **Category** d’un LoRA ouvre une liste à cocher avec **Artistic**, **Characters**, **NSFW**, **Styles** et la commande **+ New Category** en dernière ligne. Lorsqu’une catégorie est supprimée, les LoRA gardent leurs autres catégories et ne passent dans **Unassigned** que s’il n’en reste aucune.
- Filtre aussi par source (Local, Private, Civitai ou Mixed), favori ou présence d’un prompt positif ou négatif.
- **Expand** agrandit la bibliothèque. Le **+** de la barre latérale envoie le LoRA au seul loader du graphe même s’il est désélectionné. Avec plusieurs loaders, Studio cherche une destination parmi le node sélectionné et le dernier utilisé, ou te laisse choisir. **Rescan files** actualise le catalogue.

</div>

</details>

---

<details>
<summary><strong>Fiches, favoris et prompts</strong></summary>

<div align="justify">

<p align="justify">Garde sur chaque fiche de quoi reconnaître le LoRA, reprendre tes réglages et retrouver ce qui a marché.</p>

- **Details** affiche le fichier, la taille, la date, la version, les tags, la description et les notes disponibles.
- **Edit** permet de modifier le nom affiché, le modèle de base, la source, la force recommandée, la catégorie et les notes privées. **More fields** ajoute le nom original, la version, l’auteur, la description, les tags et les triggers.
- **Automatic** utilise la source détectée. **Private**, **Civitai** et **Mixed** sont manuels. Les fiches explicitement privées sont ignorées par la recherche automatique. **↺** restaure la valeur importée ou par défaut. Les modifications s’enregistrent automatiquement, avec **Save now** pour enregistrer immédiatement ou réessayer.
- **☆ / ★** bascule le favori. **Prompts** conserve deux prompts par défaut, positif et négatif, que tu peux copier depuis la fiche. **Relink missing file** réassocie un fichier à une fiche existante.

---

</div>

</details>

---

<details>
<summary><strong>Galerie et réglages par exemple</strong></summary>

<div align="justify">

<p align="justify">Conserve les images, vidéos et paramètres qui t’aident à reproduire tes essais.</p>

- Ajoute ou glisse des PNG, JPEG, GIF, WebP, MP4 ou WebM. La galerie montre jusqu’à 15 exemples et privilégie la couverture, les ajouts personnels et les exemples modifiés. Les archives restent dans les exports.
- Navigue avec les miniatures ou **←/→**. Zoome avec **+/−** ou Ctrl/Cmd et la molette, utilise **0** pour ajuster ou double-clique pour agrandir.
- **Load full size** charge l’image originale de Civitai. **Play video** et **Expand video** lisent ou agrandissent un clip MP4 ou WebM importé.
- **Prompt & settings** permet d’éditer les prompts de l’exemple et ses réglages en texte ou JSON. Copie un prompt ou utilise **Use as default**. **Example actions** définit la couverture, déplace, légende, remplace un exemple local ou retire un exemple.

---

<p align="center">
  <img src="../media/v060-metadata.png" width="480" alt="Prompt &amp; settings">
</p>

</div>

</details>

---

<details>
<summary><strong>Civitai automatique et manuel</strong></summary>

<div align="justify">

<p align="justify">La bibliothèque et les piles fonctionnent sans compte. Les synchronisations conservent tes modifications locales.</p>

- **Auto Civitai lookup**, activé par défaut, recherche les fichiers non liés et admissibles par SHA-256 en arrière-plan.
- Lance **Look up by SHA-256** pour un seul fichier, ou **Link manually** avec une URL de modèle, une URL de version ou un identifiant de version.
- **Refresh** actualise une version liée. **Download examples for offline use** conserve les exemples distants visibles en cache. **Open on Civitai** ouvre la source et **Cancel sync** interrompt une opération en cours.

</div>

</details>

---

<details>
<summary><strong>Sauvegardes et outils</strong></summary>

<div align="justify">

<p align="justify">Le ZIP transporte aussi les médias en cache. Le JSON est plus léger si tu veux le catalogue et ses références.</p>

- **Export ZIP** inclut les fiches, presets, couvertures, ordre et médias en cache. Les poids restent dans les dossiers de modèles.
- **Export JSON** inclut le catalogue, les presets et les références aux médias. **Import backup** fusionne les fiches par identifiant ou chemin relatif en préservant les modifications locales et les presets déjà nommés.
- Si un exemple personnel visible a perdu son original, Studio arrête l’export ZIP. À l’import d’un ancien ZIP incomplet, Studio signale les exemples ignorés et importe le contenu disponible.
- Ajoute à nouveau le fichier original à l’identique pour retrouver l’exemple avec sa légende et son statut de couverture.
- **Tools → About** affiche le logo Seventh Moon Labs et une description du Studio.

Par défaut, Studio conserve le catalogue, les presets, les médias en cache et les préférences de visibilité dans `ComfyUI/user/seventh-moon-lora-studio/`, à part du code installé dans `custom_nodes`. Avant une mise à jour, arrête ComfyUI et sauvegarde ce dossier utilisateur. Garde-le en place lors du remplacement du node. Le navigateur mémorise le tri et la taille des vignettes.

<p align="center">
  <img src="../media/v060-backups.png" width="450" alt="Export ZIP ou JSON et import depuis la bibliothèque.">
</p>

</div>

</details>

---

<a name="studio-inspiration"></a>

## Inspiration

Le **Power Lora Loader** de rgthree était mon outil de référence. J’utilisais sa pile compacte, ses commandes par ligne et ses forces indépendantes pour le modèle et CLIP. J’ai créé Studio pour retrouver les derniers téléchargements et garder les prompts, couvertures et exemples des combinaisons qui me plaisaient.

C’est devenu une bibliothèque visuelle avec deux chargeurs, des groupes repliables, des triggers choisis et des presets réutilisables sur une autre installation.

[Power Lora Loader · rgthree](https://github.com/rgthree/rgthree-comfy#power-lora-loader)

---

<a name="studio-credits"></a>

## Crédits de la démo

[DC Ancient Futurism Style 1](https://civitai.com/models/2384168?modelVersionId=3240267), [DC Obsidian Monochrome](https://civitai.com/models/2411024?modelVersionId=3336109), [DC Vast Expanse](https://civitai.com/models/2871922?modelVersionId=3244890)

Les LoRAs présentés sont disponibles gratuitement sur Civitai et ont été créés par **[dkpc69](https://civitai.com/user/dkpc69)**.

- [DC Weirdcore Arthouse Folklore Fantasy](https://civitai.com/models/3039756) et [DC Sci-Fi Grunge](https://civitai.com/models/3053219) · LoRA de la démo de la pile.
- [DC Organic Mechanical](https://civitai.com/models/3077304?modelVersionId=3507407) · LoRA de la galerie vidéo. Le clip importé dans la galerie est de [yajukun](https://civitai.com/user/yajukun).
- [DC 1980's Sword and Sorcery Movie](https://civitai.com/models/2395594?modelVersionId=3452387) · LoRA présenté dans la galerie et l’éditeur de prompts.

## Liens du projet

[Guide technique et API locale](../../README.fr.md) · [Guide utilisateur en anglais](../guide.md) · [Notes de la dernière version](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/releases/latest) · [Signaler un problème](https://github.com/marcmalade/SeventhMoon-LoRA-Studio/issues) · [Licence MIT](../../LICENSE)

**Seventh Moon Labs**
