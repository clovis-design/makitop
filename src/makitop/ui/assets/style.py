"""Constantes de style (couleurs, polices et images) pour l'interface de Makitop."""

from pathlib import Path

# --- COULEURS ---
COLORS = {
    "bg_main": (22, 30, 85, 255),
    "bg_panel": (16, 25, 61, 255),
    "text_main": (220, 220, 225, 255),
    "border": (57, 57, 63, 255),
    "title_bar": (19, 28, 72, 255),  # entre bg_panel et bg_main
    # Inspecteur (panneau Propriétés)
    "section_header": (34, 44, 105, 255),
    "section_hover": (45, 56, 127, 255),
    "field_bg": (14, 21, 54, 255),
    "field_hover": (28, 37, 85, 255),
    "label_muted": (150, 155, 175, 255),
    "accent": (60, 120, 175, 255),
    "accent_active": (85, 145, 205, 255),
    "danger": (140, 42, 52, 255),
    "danger_hover": (170, 55, 65, 255),
    # Viewer (panneau Preview)
    "viewer_bg": (11, 17, 42, 255),
    "viewer_frame": (70, 78, 110, 255),
    "timecode": (235, 236, 242, 255),
    # Page d'accueil (cartes de projets)
    "card_bg": (26, 35, 86, 255),
    "card_hover": (85, 145, 205, 70),  # voile translucide au survol
    "badge_bg": (0, 0, 0, 180),
}

# --- POLICES ---
# Chemin absolu : un chemin relatif ne marche que lancé depuis la racine du dépôt, sinon
# Dear PyGui retombe sur sa police bitmap par défaut (ProggyClean), pixelisée.
FONT_INTER = str(Path(__file__).resolve().parent / "fonts" / "Inter-VariableFont_slnt,wght.ttf")

# --- IMAGES ---
IMAGES_DIR = Path(__file__).resolve().parent / "images"
LOGO = IMAGES_DIR / "logo.png"
LOGO_TITLE = IMAGES_DIR / "logo+titre.png"
