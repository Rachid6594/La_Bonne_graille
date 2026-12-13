"""
Bibliothèque d'icônes des catégories : des SVG en couleur dans static/icons/categories/.

Pour en ajouter une, déposer un fichier `cle.svg` dans ce dossier (viewBox carré, 64 x 64 conseillé)
et lui donner un libellé dans ICON_LABELS. Un admin peut aussi envoyer un SVG propre à une catégorie
depuis le backoffice (voir apps/core/svg.py pour le nettoyage).
"""

from functools import lru_cache
from pathlib import Path

from django.conf import settings
from django.templatetags.static import static

ICON_DIR = Path(settings.BASE_DIR) / 'static' / 'icons' / 'categories'
DEFAULT_ICON = 'plat'

ICON_LABELS = {
    'beignet': 'Beignets',
    'boisson': 'Boissons',
    'brochette': 'Brochettes',
    'cafe': 'Café',
    'fruits': 'Fruits',
    'jus': 'Jus et bissap',
    'pain': 'Pain',
    'plat': 'Plat',
    'poisson': 'Poisson',
    'poulet': 'Poulet',
    'riz': 'Riz',
    'to': 'Tô',
}


@lru_cache(maxsize=1)
def library_keys() -> tuple[str, ...]:
    """Clés des icônes disponibles (noms des fichiers SVG), triées par libellé."""
    keys = [path.stem for path in ICON_DIR.glob('*.svg')]
    return tuple(sorted(keys, key=lambda key: icon_label(key).lower()))


def icon_label(key: str) -> str:
    return ICON_LABELS.get(key, key.replace('-', ' ').capitalize())


def library_icon_url(key: str) -> str:
    """Adresse de l'icône de la bibliothèque (l'icône par défaut si la clé est inconnue)."""
    return static(f'icons/categories/{key if key in library_keys() else DEFAULT_ICON}.svg')


def library() -> list[dict]:
    return [{'key': key, 'label': icon_label(key), 'url': library_icon_url(key)} for key in library_keys()]
