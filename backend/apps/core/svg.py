"""
Nettoyage des icônes SVG envoyées par un admin.

Un SVG peut contenir du JavaScript (balise <script>, attributs onload...) qui s'exécuterait si le fichier
était ouvert directement. On ne garde que des formes, des dégradés et des attributs de présentation,
puis on réécrit le fichier.
"""

import re
from xml.etree import ElementTree

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile

SVG_NS = 'http://www.w3.org/2000/svg'
XLINK_NS = 'http://www.w3.org/1999/xlink'
MAX_BYTES = 200 * 1024

ALLOWED_TAGS = {
    'svg', 'g', 'path', 'circle', 'ellipse', 'rect', 'line', 'polyline', 'polygon',
    'defs', 'linearGradient', 'radialGradient', 'stop', 'clipPath', 'mask', 'use', 'title', 'desc',
}
ALLOWED_ATTRIBUTES = {
    'viewBox', 'width', 'height', 'x', 'y', 'x1', 'y1', 'x2', 'y2', 'cx', 'cy', 'r', 'rx', 'ry', 'fx', 'fy',
    'd', 'points', 'transform', 'id', 'class', 'style', 'offset', 'opacity', 'preserveAspectRatio',
    'fill', 'fill-opacity', 'fill-rule', 'clip-rule', 'clip-path', 'mask',
    'stroke', 'stroke-width', 'stroke-linecap', 'stroke-linejoin', 'stroke-opacity', 'stroke-dasharray',
    'stroke-dashoffset', 'stroke-miterlimit', 'stop-color', 'stop-opacity',
    'gradientUnits', 'gradientTransform', 'spreadMethod', 'clipPathUnits', 'maskUnits', 'maskContentUnits',
    'href',
}
# url(...) n'est accepté que vers un élément du même fichier : url(#degrade).
FORBIDDEN_VALUE = re.compile(r'javascript:|data:|@import|expression\s*\(|url\(\s*[\'"]?\s*[^#\s\'")]', re.IGNORECASE)


def _local(name: str) -> tuple[str | None, str]:
    if name.startswith('{'):
        namespace, local = name[1:].split('}', 1)
        return namespace, local
    return None, name


def _clean(element) -> None:
    for child in list(element):
        namespace, tag = _local(child.tag) if isinstance(child.tag, str) else (None, '')
        if namespace != SVG_NS or tag not in ALLOWED_TAGS:
            element.remove(child)
            continue
        _clean(child)
    for name in list(element.attrib):
        namespace, local = _local(name)
        value = element.attrib[name]
        allowed = local in ALLOWED_ATTRIBUTES and namespace in (None, XLINK_NS if local == 'href' else None)
        if local == 'href' and not value.startswith('#'):
            allowed = False
        if not allowed or FORBIDDEN_VALUE.search(value):
            del element.attrib[name]


def clean_svg(uploaded) -> ContentFile:
    """Renvoie un SVG nettoyé, ou lève ValidationError (message en français)."""
    if uploaded.size > MAX_BYTES:
        raise ValidationError(f'Icône trop lourde : {MAX_BYTES // 1024} Ko maximum.')
    raw = uploaded.read()
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        raise ValidationError("Ce fichier n'est pas un SVG.") from exc
    # Pas de DOCTYPE ni d'entités : ils permettent d'aller lire des fichiers ou de saturer le serveur.
    if re.search(r'<!DOCTYPE|<!ENTITY', text, re.IGNORECASE):
        raise ValidationError('SVG refusé : déclaration DOCTYPE ou ENTITY.')
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise ValidationError("Ce fichier n'est pas un SVG valide.") from exc
    if _local(root.tag) != (SVG_NS, 'svg'):
        raise ValidationError("Ce fichier n'est pas un SVG.")
    _clean(root)
    if 'viewBox' not in root.attrib and not {'width', 'height'} <= set(root.attrib):
        raise ValidationError('Le SVG doit avoir un viewBox (ou une largeur et une hauteur).')
    ElementTree.register_namespace('', SVG_NS)
    ElementTree.register_namespace('xlink', XLINK_NS)
    return ContentFile(ElementTree.tostring(root, encoding='unicode').encode('utf-8'), name='icone.svg')
