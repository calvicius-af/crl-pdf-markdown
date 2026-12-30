"""Gera os ícones da aplicação a partir da geometria do logótipo CRL.

O logótipo original tem 124 x 96 píxeis, pouco para um ícone de 1024. As três
barras foram medidas nessa imagem e são desenhadas de novo em cada tamanho,
com as mesmas cores e proporções, sobre um quadrado branco de cantos redondos.

Uso: python scripts/gerar_icones.py   (precisa do Pillow, que vem com o Docling)
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw

DESTINATION = Path(__file__).resolve().parents[1] / "src/crl_markdown/icones"

# Medidas em píxeis da imagem original: centro de cada barra em y=0 e a sua cor.
BARS = ((8.79, (194, 206, 209)), (43.36, (112, 141, 147)), (77.93, (51, 92, 100)))
SLOPE, WIDTH, TOP, BOTTOM = 1 / 3, 9.19, 10.33, 90.07

# Grelha da Apple: 824 em 1024, com margem à volta. No Windows o ícone enche o quadrado.
MAC = {"tile": 824 / 1024, "radius": 185 / 824, "mark": 0.62}
WINDOWS = {"tile": 1.0, "radius": 0.18, "mark": 0.76}
MAC_SIZES = (16, 32, 64, 128, 256, 512, 1024)
WINDOWS_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def bars():
    """Os quatro cantos de cada barra, em coordenadas da imagem original."""
    for center, color in BARS:
        top, bottom = center + SLOPE * TOP, center + SLOPE * BOTTOM
        yield color, ((top - WIDTH / 2, TOP), (top + WIDTH / 2, TOP),
                      (bottom + WIDTH / 2, BOTTOM), (bottom - WIDTH / 2, BOTTOM))


def draw(size, *, tile, radius, mark):
    scale = max(4, 2048 // size)
    full = size * scale
    side = full * tile
    margin = (full - side) / 2
    box = (margin, margin, full - margin - 1, full - margin - 1)
    image = Image.new("RGB", (full, full), "white")
    canvas = ImageDraw.Draw(image)
    shapes = list(bars())
    xs = [x for _, points in shapes for x, _ in points]
    left, right = min(xs), max(xs)
    factor = side * mark / (right - left)
    for color, points in shapes:
        canvas.polygon([(full / 2 + (x - (left + right) / 2) * factor,
                         full / 2 + (y - (TOP + BOTTOM) / 2) * factor) for x, y in points], fill=color)
    mask = Image.new("L", (full, full), 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius=side * radius, fill=255)
    # Cor e transparência reduzidas em separado: assim os cantos não ficam com orla escura.
    image = image.resize((size, size), Image.Resampling.BOX).convert("RGBA")
    image.putalpha(mask.resize((size, size), Image.Resampling.BOX))
    return image


def generate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    mac = {size: draw(size, **MAC) for size in MAC_SIZES}
    windows = {size: draw(size, **WINDOWS) for size in WINDOWS_SIZES}
    mac[1024].save(folder / "crl.icns", append_images=[mac[size] for size in MAC_SIZES[:-1]])
    windows[256].save(folder / "crl.ico", sizes=[(size, size) for size in WINDOWS_SIZES],
                      append_images=[windows[size] for size in WINDOWS_SIZES[:-1]])
    mac[512].save(folder / "crl-mac.png", optimize=True)
    windows[256].save(folder / "crl.png", optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", type=Path, default=DESTINATION)
    generate(parser.parse_args().saida)
