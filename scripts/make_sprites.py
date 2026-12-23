"""
Gera assets/sprites/*.png, os objetos vistos pelas câmeras simuladas.
Garrafa e caneca: sólidos de revolução com sombreamento difuso; celular: desenho plano;
os demais: glifos da Noto Color Emoji (licença OFL).
"""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path("assets/sprites")
FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
EMOJI = {"laptop": "💻", "umbrella": "☂️", "scissors": "✂️", "clock": "🕒", "vase": "🏺", "chair": "🪑"}


def lathe(profile, bands, height):
    """profile: (altura relativa, raio relativo); bands: (altura relativa inicial, cor RGB)."""
    v = np.linspace(0, 1, height)
    r = np.interp(v, *zip(*profile)) * height
    half = int(r.max()) + 2
    X, R = np.meshgrid(np.arange(-half, half + 1), r)
    n = np.clip(X / R, -1, 1)
    nz = np.sqrt(1 - n**2)
    base = np.zeros((height, 3))
    for start, color in bands:
        base[v >= start] = color
    rgb = base[:, None] * (0.35 + 0.75 * np.clip(-0.5 * n + 0.86 * nz, 0, 1))[..., None]
    rgb += 200 * (np.clip(-0.35 * n + 0.94 * nz, 0, 1) ** 60)[..., None]
    out = np.zeros((height, 2 * half + 1, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255)
    out[..., 3] = (np.abs(X) <= R) * 255
    return out


def bottle():
    glass, label = (25, 60, 30), (235, 230, 215)
    return lathe([(0, .042), (.05, .042), (.051, .034), (.30, .040), (.42, .105), (.46, .112), (.98, .112), (1, .10)],
                 [(0, (150, 30, 40)), (.13, glass), (.55, label), (.82, glass)], 400)


def cup():
    color = (210, 60, 50)
    body = lathe([(0, .40), (.9, .36), (1, .33)], [(0, color)], 300)
    h, w = body.shape[:2]
    out = np.zeros((h, w + 110, 4), np.uint8)
    cv2.ellipse(out, (w - 5, h // 2), (80, 95), 0, -95, 95, (147, 42, 35, 255), 28)
    out[:, :w][body[..., 3] > 0] = body[body[..., 3] > 0]
    cv2.ellipse(out, (w // 2, 16), (117, 15), 0, 0, 360, (70, 40, 25, 255), -1)
    cv2.ellipse(out, (w // 2, 16), (118, 16), 0, 0, 360, (240, 200, 195, 255), 4)
    return out


def phone():
    im = Image.new("RGBA", (200, 400))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 199, 399), 30, fill=(20, 20, 22), outline=(150, 150, 155), width=5)
    y = np.linspace(0, 1, 376)[:, None, None]
    screen = np.full((376, 176, 4), 255, np.uint8)
    screen[..., :3] = np.array((60, 120, 220)) * (1 - y) + np.array((200, 90, 160)) * y
    mask = Image.new("L", (176, 376))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 175, 375), 22, fill=255)
    im.paste(Image.fromarray(screen), (12, 12), mask)
    d.ellipse((92, 20, 108, 36), fill=(10, 10, 10))
    d.rounded_rectangle((50, 70, 150, 100), 6, fill=(255, 255, 255))
    for j, color in enumerate([(90, 200, 110), (240, 240, 245), (250, 200, 60), (240, 90, 70)]):
        d.rounded_rectangle((26 + j * 39, 330, 54 + j * 39, 358), 7, fill=color)
    return np.array(im)


def emoji(char):
    im = Image.new("RGBA", (150, 150))
    ImageDraw.Draw(im).text((5, 10), char, font=ImageFont.truetype(FONT, 109), embedded_color=True)
    return np.array(im.crop(im.getbbox()))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    sprites = {"bottle": bottle(), "cup": cup(), "cell phone": phone()} | {k: emoji(c) for k, c in EMOJI.items()}
    for name, img in sprites.items():
        Image.fromarray(img).save(OUT / f"{name}.png")
        print(name, img.shape)
