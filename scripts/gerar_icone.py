"""Gerar o ícone da aplicação a partir da geometria do logótipo (três barras inclinadas).

A imagem original tem 124 por 96 píxeis, pouco para um ícone. As medidas e as cores
abaixo foram lidas dessa imagem, para o desenho ficar nítido em qualquer tamanho.
Só é preciso voltar a executar se o logótipo mudar: `python scripts/gerar_icone.py`.
"""

from pathlib import Path

from PIL import Image, ImageDraw

FOLDER = Path(__file__).resolve().parents[1] / "src/crl_markdown/icones"
TOP, BOTTOM, WIDTH, SLOPE = 10.33, 90.06, 9.19, 1 / 3
BARS = ((12.42, "#c2ced1"), (46.99, "#708d93"), (81.55, "#335c64"))  # centro no topo e cor
SCALE = 4


def draw(size, tile, radius, logo):
    """Quadro branco de cantos redondos, com o logótipo ao centro; medidas em fração do lado."""
    side = size * SCALE
    image = Image.new("RGBA", (side, side), (255, 255, 255, 0))
    pen = ImageDraw.Draw(image)
    margin = side * (1 - tile) / 2
    pen.rounded_rectangle((margin, margin, side - margin, side - margin), side * radius, fill="#ffffff",
                          outline="#d5dcde", width=max(1, round(side * 0.004)))
    lean = (BOTTOM - TOP) * SLOPE
    left, right = BARS[0][0] - WIDTH / 2, BARS[-1][0] + lean + WIDTH / 2
    unit = side * logo / (right - left)

    def point(x, y):
        return side / 2 + (x - (left + right) / 2) * unit, side / 2 + (y - (TOP + BOTTOM) / 2) * unit

    for center, color in BARS:
        a, b = center - WIDTH / 2, center + WIDTH / 2
        pen.polygon([point(a, TOP), point(b, TOP), point(b + lean, BOTTOM), point(a + lean, BOTTOM)], fill=color)
    return image.resize((size, size), Image.Resampling.LANCZOS)


def main():
    FOLDER.mkdir(exist_ok=True)
    # No macOS o quadro ocupa 80% do lado, como nas aplicações do sistema.
    mac = draw(1024, 0.805, 0.18, 0.52)
    mac.save(FOLDER / "crl.icns")
    mac.resize((256, 256), Image.Resampling.LANCZOS).save(FOLDER / "crl-mac.png", optimize=True)
    draw(256, 1, 0.16, 0.70).save(FOLDER / "crl.png", optimize=True)


if __name__ == "__main__":
    main()
