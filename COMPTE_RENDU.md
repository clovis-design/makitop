# Compte-rendu — Makitop

**Module** : R5.A.05 / R5.A.06  
**Auteur** : Gourdain Théodose  
**Date** : Décembre 2026

---

## 1. Présentation du projet

Makitop est un logiciel de montage vidéo non linéaire développé entièrement en Python. Il permet d'importer des médias (vidéos, images, pistes audio), de les assembler sur une timeline multi-pistes, d'appliquer des effets et des transitions, puis d'exporter le résultat en fichier vidéo.

L'application fonctionne sous Linux, macOS et Windows.

---

## 2. Environnement technique

### Langage et version
- **Python 3.12** (requis strictement ≥ 3.12, < 3.13)

### Dépendances principales

| Bibliothèque | Rôle |
|---|---|
| `dearpygui ≥ 2.3` | Interface graphique (rendu GPU via OpenGL/GLFW) |
| `av ≥ 14` | Décodage/encodage vidéo et audio (binding PyAV autour de FFmpeg) |
| `opencv-python-headless ≥ 4.10` | Traitement d'image, effets vidéo, compositing |
| `numpy ≥ 2` | Manipulation des tableaux d'images et d'échantillons audio |
| `pillow ≥ 11` | Chargement des images fixes, rotation EXIF |
| `sounddevice ≥ 0.5` | Lecture audio en temps réel |
| `pedalboard ≥ 0.9` | Effets audio (réservé à l'extension future) |
| `audiomentations ≥ 0.40` | Effets audio appliqués au rendu (filtres, réverbération, bruit) |
| `moviepy ≥ 2` | Pipeline d'export de la vidéo finale |
| `pydantic ≥ 2` | Validation et sérialisation des fichiers de projet |

### Installation
```bash
uv sync          # installe les dépendances
uv run makitop   # lance l'application
```

> **Dépendance système (Debian/Ubuntu)** : la sortie audio repose sur PortAudio. Installer au préalable :
> ```bash
> sudo apt-get install libportaudio2
> ```

---

## 3. Architecture

### 3.1 Structure des packages

```
src/makitop/
├── app.py                  # Point d'entrée, boucle principale DPG
├── model/                  # Structures de données immuables (dataclasses)
│   ├── timeline.py         # BaseClip, MediaClip, ImageClip, TextClip
│   ├── composition.py      # Transform, formats de canevas
│   ├── keyframes.py        # Keyframe, interpolation, propriétés animables
│   ├── transitions.py      # Transition, TransitionSpan, catalogue xfade
│   ├── effects.py          # EffectSpec, catalogues vidéo et audio
│   ├── media.py            # Media, MediaKind (VIDEO / AUDIO / IMAGE)
│   ├── project.py          # Project (timeline + métadonnées)
│   └── text.py             # TextStyle, préréglages de texte
├── application/            # Logique métier (état mutable, actions utilisateur)
│   ├── composition.py      # CompositionEditor : sélection, undo/redo, keyframes
│   ├── playback.py         # Gestion de la lecture
│   ├── timeline_playback.py# Pré-calcul des images en arrière-plan
│   ├── media.py            # Médiathèque (import, miniatures)
│   └── projects.py         # Chargement / sauvegarde
├── engine/                 # Rendu
│   ├── timeline.py         # TimelineRenderer : compositing multi-pistes
│   ├── audio.py            # Mixage audio, effets audio
│   ├── decoder.py          # Décodage frame-accurate via PyAV
│   ├── transitions.py      # Blending RGBA (xfade via FFmpeg / fallback natif)
│   ├── text.py             # Rendu des zones de texte (PIL + OpenCV)
│   ├── effects/
│   │   ├── video.py        # Pipeline d'effets visuels
│   │   └── audio.py        # Pipeline d'effets audio (audiomentations)
│   └── cache.py            # Cache LRU des images calculées
├── export/                 # Export final (MoviePy)
├── storage/                # Sérialisation JSON des projets (Pydantic)
├── media/                  # Sonde de médias (probe), génération des miniatures
└── ui/
    ├── panels/
    │   ├── timeline/       # Timeline interactive (dessin DPG, interactions souris)
    │   ├── preview.py      # Lecteur vidéo intégré
    │   ├── properties.py   # Panneau de propriétés du clip sélectionné
    │   ├── effects.py      # Galerie d'effets (vidéo et audio)
    │   ├── transitions.py  # Galerie de transitions
    │   ├── media.py        # Médiathèque (liste des fichiers importés)
    │   └── sidebar.py      # Barre latérale gauche
    └── dialogs/            # Boîtes de dialogue (export, import, messages…)
```

### 3.2 Séparation des responsabilités

L'architecture suit un modèle **MVC strict** :

- **Model** : structures immuables (`dataclass(frozen=True)` pour les transitions et keyframes). Aucune logique métier.
- **Application** : seule couche autorisée à muter l'état. Les actions sont enregistrables via un mécanisme d'undo/redo.
- **Engine** : pur calcul d'image — aucune dépendance vers l'UI. Peut être exécuté dans un thread séparé.
- **UI** : lecture seule de l'état, dispatch d'actions vers `CompositionEditor`.

### 3.3 Boucle principale

L'interface utilise Dear PyGui en mode `manual_callback_management=True` : les callbacks sont récupérés depuis la file DPG et exécutés dans la boucle principale, garantissant la thread-safety sans verrou. Le rendu des frames vidéo est délégué à un `ThreadPoolExecutor` via `timeline_playback.py`.

---

## 4. Modèle de données

### 4.1 Clips

Tous les clips héritent de `BaseClip` :

| Type | Contenu |
|---|---|
| `MediaClip` | Portion d'un fichier vidéo ou audio (points d'entrée/sortie, vitesse) |
| `ImageClip` | Image fixe avec durée d'affichage configurable |
| `TextClip` | Zone de texte stylisée, rendue dynamiquement |

Chaque clip porte :
- une `Transform` (position, zoom, rotation, recadrage, miroir)
- un volume de base et une opacité de base
- une liste de keyframes (`tuple[Keyframe, ...]`)
- une liste d'effets (`tuple[Effect, ...]`)

### 4.2 Keyframes

Les propriétés animables par clip sont :

| Clip | Propriétés animables |
|---|---|
| `MediaClip` (vidéo) | x, y, zoom, width, height, opacité, volume |
| `ImageClip` | x, y, zoom, width, height, opacité |
| `MediaClip` (audio) | volume |
| `TextClip` | x, y, zoom, width, height, opacité |

L'interpolation est linéaire par défaut, avec d'autres modes disponibles. Les valeurs sont calculées à la volée par `value_at(keyframes, property, time, default)`.

### 4.3 Projet

Un projet (`Project`) contient :
- une `Timeline` (liste de clips, fps, format)
- un format de canevas : **16:9** (1920×1080), **9:16** (1080×1920) ou **1:1** (1080×1080)
- une liste de `Transition`

Les projets sont sauvegardés en JSON via Pydantic, avec un aperçu miniature embarqué.

---

## 5. Fonctionnalités

### 5.1 Médiathèque

> 📸 *[Capture d'écran : panneau médiathèque avec miniatures vidéo et audio]*

- Import de fichiers vidéo, audio et image via un explorateur de fichiers natif
- Génération automatique des miniatures en arrière-plan
- Affichage de la durée, du format et du type de chaque média
- Glisser-déposer vers la timeline
- **Gestion des fichiers introuvables** : si un fichier source est déplacé ou supprimé, sa miniature affiche un bandeau « Introuvable » et le glisser-déposer est désactivé. Cliquer sur la miniature ouvre directement le sélecteur de fichier pour relier le média à son nouvel emplacement ; les autres médias manquants du même dossier sont retrouvés automatiquement. Dans la timeline, les clips concernés apparaissent en rouge avec le label **INTROUVABLE**.

### 5.2 Timeline

> 📸 *[Capture d'écran : timeline multi-pistes avec clips vidéo, image, texte et audio]*

La timeline est dessinée entièrement via les primitives de dessin de Dear PyGui (couches `draw_layer`).

**Navigation :**
- Zoom horizontal (molette souris)
- Défilement horizontal et vertical
- Règle temporelle avec timecodes

**Clips :**
- Déplacement par glisser-déposer
- Redimensionnement des points d'entrée/sortie par glisser sur les bords
- Double-clic pour ajouter une keyframe sur la piste active
- Découpe au niveau de la tête de lecture
- Changement de piste (haut / bas)
- Codes couleur par type : bleu (vidéo), vert (audio), orange (texte), violet (transitions)

**Lecture :**
- Transport : lecture, pause, retour au début
- Pré-calcul des frames en avance (∼200 ms) pour une lecture fluide
- Lecture audio synchronisée

### 5.3 Lecteur (Preview)

> 📸 *[Capture d'écran : lecteur avec les poignées de transformation]*

- Rendu en temps réel de la composition
- Qualités de prévisualisation : Fluide (360p), HD (720p), Full HD (1080p)
- FPS configurables : 24, 25, 30, 48, 50, 60, 90, 120
- Poignées interactives dans le lecteur : poignées gauche/droite pour la largeur, haut/bas pour la hauteur, coins pour un redimensionnement proportionnel, poignée ronde pour la rotation
- Mode **Recadrer** : active le rognage des bords plutôt que le redimensionnement
- Curseur natif qui change selon la zone survolée (Linux/GLFW)
- Bouton d'export rapide

### 5.4 Propriétés d'un clip

> 📸 *[Capture d'écran : panneau de propriétés — onglet Vidéo avec opacité]*

Le panneau de propriétés adapte ses onglets selon le type du clip sélectionné :

**Onglet Vidéo / Image (non affiché pour l'audio) :**
- Zoom, Position X/Y, Rotation, Miroir horizontal/vertical
- Opacité (0–100 %, animable par keyframe)
- Recadrage (gauche, haut, droite, bas)
- Début sur la timeline, points d'entrée/sortie, vitesse de lecture

**Onglet Audio (uniquement si le clip possède une piste audio) :**
- Volume (0–200 %)
- Bouton Muet
- **Fondu d'entrée** : durée de montée progressive du volume en début de clip (0 s à durée/2)
- **Fondu de sortie** : durée de descente progressive du volume en fin de clip (0 s à durée/2)

**Onglet Texte (TextClip uniquement) :**
- Contenu, police, taille, couleur, alignement
- Préréglages de mise en page : **Titre**, **Intertitre**, **Sous-titre**, **Paragraphe**, **Citation**, **Légende**, **Cartouche**, **Chapitre**, **Générique**
- Styles typographiques avec polices intégrées (indépendantes de la machine) : **Éditorial**, **Élégant**, **Terminal**

**Onglet Effets :**
- Liste des effets appliqués au clip
- Paramètre de chaque effet
- Bouton de suppression par effet

**Onglet Images clés :**
- Visualisation des courbes par propriété animée
- Ajout / suppression / déplacement de keyframes
- Édition directe de la valeur et du temps d'une clé

### 5.5 Effets visuels

> 📸 *[Capture d'écran : galerie d'effets avec miniatures]*

Les effets sont appliqués à la taille d'affichage (coût indépendant de la résolution source).

**Filtres colorés :**
Noir & blanc, Sépia, Vintage, Froid, Chaud, Négatif

**Ajustements :**
Luminosité, Contraste, Saturation

**Effets visuels :**
Flou gaussien, Vignette, Pixelisation, Glitch RGB, Grain, Miroir

**Effets animés :**
Fondu entrant, Fondu sortant, Zoom progressif, Tremblement (caméra)

Chaque effet est disponible pour les clips vidéo et image. Les clips vidéo peuvent recevoir des effets visuels **et** audio.

### 5.6 Effets audio

**Filtres fréquentiels :**
- Passe-haut (20–4 000 Hz) : atténue les basses fréquences
- Passe-bas (500–20 000 Hz) : atténue les hautes fréquences

**Effets spatiaux et de texture :**
- Réverbération (0–100 %) : simulation acoustique de pièce via `RoomSimulator`
- Bruit (0–100 %) : ajout d'un bruit de fond gaussien

Les effets audio sont appliqués par bloc lors du rendu (lecture et export), via la bibliothèque `audiomentations`.

### 5.7 Transitions

> 📸 *[Capture d'écran : galerie de transitions + transition violette sur la timeline]*

Les transitions s'appliquent aux clips vidéo, image et texte (pas aux pistes audio). Elles sont visibles sur la timeline sous forme de bandes violettes à la jonction entre deux clips.

**Ajout :** sélectionner le clip d'arrivée, puis cliquer sur une vignette dans la galerie **Transitions**. Chaque clic ajoute une transition supplémentaire à la même jonction — il est ainsi possible d'**empiler plusieurs transitions** (par exemple Poussée ← + Fondu enchaîné).

**Paramétrage :** cliquer sur le rectangle violet à la jonction dans la timeline ouvre ses propriétés dans le panneau droit :
- Nom de la transition
- Durée totale (0,05 s à min(durée sortant, durée entrant))
- Bouton « Supprimer la transition »

**Catalogue (plus de 50 transitions) organisé en 6 groupes :**

| Groupe | Exemples |
|---|---|
| Fondus | Fondu enchaîné, Fondu au noir, Fondu au blanc, Dissolution… |
| Balayages | Vers la gauche/droite/haut/bas, Doux, Coin… |
| Glissements | Poussée, Couverture, Révélation dans les 4 directions |
| Formes et ouvertures | Cercle, Rectangle, Iris, Ouvertures verticales/horizontales |
| Diagonales et bandes | Diagonales, Bandes, Effets de vent |
| Effets de transition | Pixellisation, Flou horizontal, Compression, Zoom entrant |

Le moteur de transition utilise le filtre `xfade` de FFmpeg lorsque disponible, avec un fallback natif RGBA pour les environnements sans accélération matérielle.

### 5.8 Opacité et animation

L'opacité est disponible pour tous les clips visuels (vidéo, image, texte). Elle peut être :
- Fixe : réglée via le curseur dans les propriétés (0–100 %)
- Animée : en ajoutant des keyframes depuis l'onglet **Images clés**, ce qui permet des fondus d'entrée/sortie personnalisés ou des animations d'opacité complexes

### 5.9 Export

> 📸 *[Capture d'écran : boîte de dialogue d'export]*

**Résolutions disponibles :** Fluide (360p), HD (720p), Full HD (1080p), 4K (2160p)

**FPS :** 24, 25, 30, 48, 50, 60, 90, 120 — ou calqués sur le projet

**Niveaux de qualité (encodage H.264) :**

| Niveau | CRF | Preset |
|---|---|---|
| Haute qualité | 18 | medium |
| Qualité maximale | 16 | slow |
| Rapide | 20 | fast |

**Audio exporté :** AAC stéréo, 48 kHz, 256 kbit/s, avec coupes, calques, recadrages et volumes du montage. Les espaces entre clips restent noirs et silencieux.

L'export se déroule en arrière-plan avec une barre de progression et un bouton d'annulation. L'interface reste utilisable pendant l'export. Le fichier de destination n'est remplacé **qu'en cas de succès** : une annulation ou une erreur laisse l'éventuel fichier existant intact.

---

## 6. Gestion de projet

- **Nouveau projet** : choix du format de canevas (16:9, 9:16, 1:1) et du fps
- **Sauvegarde / Chargement** : fichier `.makitop` (JSON compressé avec Pydantic)
- **Projets récents** : affichés sur l'écran d'accueil avec miniature
- **Undo / Redo** : toutes les actions de montage sont réversibles (Ctrl+Z / Ctrl+Y)

---

## 7. Choix techniques notables

### Rendu frame-accurate
Le décodeur vidéo (`decoder.py`) maintient un curseur par instance de clip, évitant les seeks coûteux quand plusieurs clips issus du même fichier coexistent sur des pistes différentes.

### Cache LRU
Un cache d'images calculées (`engine/cache.py`) évite de recalculer les frames identiques entre deux ticks. La clé de cache intègre l'identité du fichier source, la transformation, les effets, l'opacité et le temps local (pour les effets animés).

### Modèle immuable
Les structures du modèle sont des `dataclass` immuables. Toute modification crée un nouvel objet via `dataclasses.replace()`. Cela simplifie l'undo/redo et élimine les bugs de mutation partagée.

### UI dessinée à la main
La timeline n'utilise aucun widget DPG standard : elle est entièrement dessinée avec les primitives de bas niveau (`draw_rectangle`, `draw_text`, `draw_line`), réparties en plusieurs couches (`draw_layer`) pour séparer les éléments statiques des éléments animés (tête de lecture, survol).

---

## 8. Tests et qualité

```bash
uv run pytest          # suite de tests unitaires et d'intégration
uv run ruff check .    # analyse statique du code
uv run ruff format .   # formatage
```

Les tests sont organisés en trois dossiers :
- `tests/unit/` : logique testable isolément (modèle, calculs)
- `tests/integration/` : assemblage de l'interface et des composants
- `tests/fixtures/` : médias et projets de test

---

## 9. Pistes d'amélioration

- **Transitions en glisser-déposer** : actuellement ajoutées en déposant sur la galerie ; un drop direct sur la jonction serait plus intuitif
- **Rendu GPU des effets** : les effets vidéo passent actuellement par OpenCV sur CPU
- **Sous-titres automatiques** : intégration d'un moteur STT pour générer des clips texte depuis la piste audio
- **Collaboration** : export/import d'un format d'échange standardisé (EDL, AAF)
