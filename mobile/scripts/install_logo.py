"""Génère icônes Android / iOS / web + asset logo à partir du logo Gemini."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

SRC = Path(
    r'C:\Users\DarkSide\.cursor\projects\c-Users-DarkSide-Downloads-GrailleMap'
    r'\assets\Gemini_Generated_Image_30d8eb3bd10ab084-583f2aed-bd28-4573-86f4-3b1f2bb87073.png'
)
ROOT = Path(__file__).resolve().parents[1]
NUIT = (23, 10, 16)


def remove_black_bg(im: Image.Image, threshold: int = 28) -> Image.Image:
    im = im.convert('RGBA')
    pixels = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            r, g, b, _a = pixels[x, y]
            if r <= threshold and g <= threshold and b <= threshold:
                pixels[x, y] = (0, 0, 0, 0)
    return im


def crop_alpha(im: Image.Image, pad: int = 12) -> Image.Image:
    bbox = im.getbbox()
    if not bbox:
        return im
    l, t, r, b = bbox
    return im.crop(
        (
            max(0, l - pad),
            max(0, t - pad),
            min(im.width, r + pad),
            min(im.height, b + pad),
        ),
    )


def make_square(im: Image.Image, size: int, *, scale: float = 0.86) -> Image.Image:
    canvas = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    target = max(1, int(size * scale))
    logo = im.copy()
    logo.thumbnail((target, target), Image.Resampling.LANCZOS)
    x = (size - logo.width) // 2
    y = (size - logo.height) // 2
    canvas.paste(logo, (x, y), logo)
    return canvas


def make_opaque_icon(im: Image.Image, size: int, *, scale: float = 0.92) -> Image.Image:
    base = Image.new('RGBA', (size, size), (*NUIT, 255))
    base.alpha_composite(make_square(im, size, scale=scale))
    return base.convert('RGB')


def main() -> None:
    clean = crop_alpha(remove_black_bg(Image.open(SRC)))

    assets = ROOT / 'assets' / 'icones'
    assets.mkdir(parents=True, exist_ok=True)
    master = make_square(clean, 1024, scale=0.98)
    master.save(assets / 'logo.png', optimize=True)
    master.save(assets / 'app_icon.png', optimize=True)
    # Remplace l’ancien cochon (icône historique).
    make_opaque_icon(clean, 512).save(assets / 'cochon.png')

    res = ROOT / 'android' / 'app' / 'src' / 'main' / 'res'
    android = {
        'mdpi': (48, 108),
        'hdpi': (72, 162),
        'xhdpi': (96, 216),
        'xxhdpi': (144, 324),
        'xxxhdpi': (192, 432),
    }
    for dens, (launcher, fg) in android.items():
        d = res / f'mipmap-{dens}'
        d.mkdir(parents=True, exist_ok=True)
        make_opaque_icon(clean, launcher).save(d / 'ic_launcher.png')
        make_square(clean, fg, scale=0.72).save(d / 'ic_launcher_foreground.png')

    ios_dir = ROOT / 'ios' / 'Runner' / 'Assets.xcassets' / 'AppIcon.appiconset'
    ios_sizes = {
        'Icon-App-20x20@1x.png': 20,
        'Icon-App-20x20@2x.png': 40,
        'Icon-App-20x20@3x.png': 60,
        'Icon-App-29x29@1x.png': 29,
        'Icon-App-29x29@2x.png': 58,
        'Icon-App-29x29@3x.png': 87,
        'Icon-App-40x40@1x.png': 40,
        'Icon-App-40x40@2x.png': 80,
        'Icon-App-40x40@3x.png': 120,
        'Icon-App-60x60@2x.png': 120,
        'Icon-App-60x60@3x.png': 180,
        'Icon-App-76x76@1x.png': 76,
        'Icon-App-76x76@2x.png': 152,
        'Icon-App-83.5x83.5@2x.png': 167,
        'Icon-App-1024x1024@1x.png': 1024,
    }
    for name, size in ios_sizes.items():
        make_opaque_icon(clean, size).save(ios_dir / name)

    web = ROOT / 'web'
    (web / 'icons').mkdir(parents=True, exist_ok=True)
    make_opaque_icon(clean, 48).save(web / 'favicon.png')
    for size, name in [(192, 'Icon-192.png'), (512, 'Icon-512.png')]:
        make_opaque_icon(clean, size).save(web / 'icons' / name)
    for size, name in [(192, 'Icon-maskable-192.png'), (512, 'Icon-maskable-512.png')]:
        make_opaque_icon(clean, size, scale=0.72).save(web / 'icons' / name)

    launch_dir = ROOT / 'ios' / 'Runner' / 'Assets.xcassets' / 'LaunchImage.imageset'
    for name, size in [
        ('LaunchImage.png', 168),
        ('LaunchImage@2x.png', 336),
        ('LaunchImage@3x.png', 504),
    ]:
        make_opaque_icon(clean, size, scale=0.45).save(launch_dir / name)

    print(f'OK logo {clean.size} → assets/android/ios/web')


if __name__ == '__main__':
    main()
