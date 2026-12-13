"""
Note GrailleMap : des calebasses (pleines ou vides) et un mot par niveau, au lieu d'étoiles.
Mêmes mots dans static/js/map.js et dans le backoffice (src/lib/labels.ts).
"""

from django import template

register = template.Library()

# Du plus bas au plus haut : note entière de 1 à 5.
RATING_WORDS = ['À éviter', 'Bof', 'Correct', 'Très bon', 'Ça graille\u00a0!']


@register.filter
def rating_word(value) -> str:
    """Mot de la note (moyenne arrondie à l'entier le plus proche)."""
    if value in (None, ''):
        return ''
    level = min(max(int(float(value) + 0.5), 1), 5)
    return RATING_WORDS[level - 1]


@register.inclusion_tag('_calebasses.html')
def calebasses(value):
    """Cinq calebasses, pleines jusqu'à la note arrondie."""
    rating = float(value or 0)
    full = min(max(int(rating + 0.5), 0), 5)
    shown = f'{rating:.1f}'.replace('.', ',').replace(',0', '') if rating else '0'
    return {'icons': [i < full for i in range(5)], 'label': f'{shown} sur 5'}
