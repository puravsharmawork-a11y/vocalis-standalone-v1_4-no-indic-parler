"""Draws the Vocalis icon (rounded square + sound-wave bars) and saves .png, .ico and .icns. Run: python assets/make_icon.py"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).parent
S = 1024


def draw() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = Image.new("RGBA", (S, S))
    gp = g.load()
    for y in range(S):                                       # vertical gradient, deep blue -> teal
        t = y / (S - 1)
        c = (int(28 + 10 * t), int(40 + 120 * t), int(120 + 60 * t), 255)
        for x in range(S):
            gp[x, y] = c
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((40, 40, S - 40, S - 40), radius=220, fill=255)
    img.paste(g, (0, 0), mask)
    d = ImageDraw.Draw(img)
    heights = [180, 330, 520, 380, 600, 420, 300, 190]       # sound-wave bars
    bw, gap = 62, 34
    total = len(heights) * bw + (len(heights) - 1) * gap
    x0 = (S - total) // 2
    for i, h in enumerate(heights):
        x = x0 + i * (bw + gap)
        d.rounded_rectangle((x, S // 2 - h // 2, x + bw, S // 2 + h // 2), radius=bw // 2, fill=(255, 255, 255, 245))
    return img


if __name__ == "__main__":
    im = draw()
    im.save(OUT / "vocalis.png")
    im.resize((512, 512), Image.LANCZOS).save(OUT / "vocalis_512.png")
    im.save(OUT / "vocalis.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    im.save(OUT / "vocalis.icns")
    print("icons written to", OUT)
