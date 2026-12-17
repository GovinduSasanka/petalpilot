"""Bake a lit five-lobed glass surface. No renderer is needed at runtime."""

import numpy as np
from PIL import Image
from pathlib import Path

S = 216
y, x = np.mgrid[-1 : 1 : complex(S), -1 : 1 : complex(S)]
r = np.hypot(x, y)
a = np.arctan2(y, x)
clip = lambda x: np.clip(x, 0, 1)


def render(t, loud):
    k = 0.103 + 0.047 * loud
    tilt = 0.09 * np.sin(t) + 0.065 * loud * np.cos(t * 2)
    rim = (
        0.77
        + 0.046 * loud
        + k * np.cos(5 * a + 1.56 + t)
        + (0.019 + 0.03 * loud) * np.sin(3 * a - 2 * t)
        + 0.023 * np.cos(2 * a + t)
    )
    u = r / rim
    z = (
        0.55 * np.sqrt(clip(1 - u**2.7))
        - 0.31 * np.exp(-14 * r * r)
        + tilt * x
        + 0.046 * np.sin(3 * a + t) * u**2
    )
    dy, dx = np.gradient(z, 2 / (S - 1))
    nz = 1 / np.sqrt(1 + dx * dx + dy * dy)
    nx = -dx * nz
    ny = -dy * nz
    key = clip(-0.48 * nx - 0.72 * ny + 0.5 * nz)
    fresnel = (1 - nz) ** 1.4
    edge = clip((u - 0.71) / 0.29) ** 2
    inner = np.exp(-12 * r * r)
    glint = clip(nx * (-0.32 + 0.14 * np.sin(t)) + ny * (-0.53) + 0.78 * nz) ** 18
    back = clip(0.60 * nx + 0.69 * ny + 0.36 * nz) ** 9
    base = np.stack(
        [
            238 + 17 * key - 35 * y,
            42 + 131 * key - 24 * y + 22 * loud,
            119 + 11 * key + 46 * x + 24 * y,
        ],
        -1,
    )
    base = base * (1 - 0.56 * inner[..., None])
    shine = clip(0.8 * fresnel + 0.8 * edge + 0.7 * glint + 0.87 * back + 0.15 * key**5)
    rgb = base * (1 - shine[..., None]) + np.array([255, 247, 237]) * shine[..., None]
    alpha = clip((1 - u) * 80)
    return Image.fromarray(
        np.dstack((np.clip(rgb, 0, 255), alpha * 255)).astype("uint8")
    ).resize((96, 96), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    atlas = Image.new("RGBA", (96 * 12, 96 * 12))
    for i in range(144):
        atlas.paste(
            render((i % 48) * np.pi / 24, (i // 48) * 0.5),
            ((i % 12) * 96, (i // 12) * 96),
        )
    atlas.save(Path(__file__).with_name("bloom.png"))
