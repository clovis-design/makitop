"""Constantes de style (couleurs, polices et images) pour l'interface de Makitop."""

from pathlib import Path

# --- COULEURS ---
COLORS = {
    "bg_main": (17, 23, 65, 255),
    "bg_panel": (11, 17, 41, 255),
    "text_main": (220, 220, 225, 255),
    "border": (45, 45, 50, 255),
    "title_bar": (14, 20, 52, 255),  # entre bg_panel et bg_main
    # Inspecteur (panneau Propriétés)
    "section_header": (28, 36, 86, 255),
    "section_hover": (38, 48, 108, 255),
    "field_bg": (9, 13, 34, 255),
    "field_hover": (22, 29, 66, 255),
    "label_muted": (150, 155, 175, 255),
    "accent": (60, 120, 175, 255),
    "accent_active": (85, 145, 205, 255),
    "danger": (140, 42, 52, 255),
    "danger_hover": (170, 55, 65, 255),
    # Viewer (panneau Preview)
    "viewer_bg": (6, 9, 22, 255),
    "viewer_frame": (70, 78, 110, 255),
    "timecode": (235, 236, 242, 255),
    # Page d'accueil (cartes de projets)
    "card_bg": (20, 27, 66, 255),
    "card_hover": (85, 145, 205, 70),  # voile translucide au survol
    "badge_bg": (0, 0, 0, 180),
}

# --- POLICES ---
FONT_INTER = "src/makitop/ui/assets/fonts/Inter-VariableFont_slnt,wght.ttf"

# --- IMAGES ---
IMAGES_DIR = Path(__file__).resolve().parent / "images"
LOGO = IMAGES_DIR / "logo.png"
LOGO_TITLE = IMAGES_DIR / "logo+titre.png"
