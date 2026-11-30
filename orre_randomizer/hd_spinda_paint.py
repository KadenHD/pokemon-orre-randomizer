"""Shared skin reference for authentic Spinda HD material authoring."""
from __future__ import annotations

from PIL import Image

SKIN_REFERENCE_AT512 = (256, 128)
PAINT_RECIPE_REVISION = 2


def sample_skin_rgb(image: Image.Image) -> tuple[int, int, int]:
    """Sample the unspotted central cream, in the donor's own palette."""
    width, height = image.size
    if width != height or width < 512 or width % 512:
        raise ValueError("Spinda skin reference requires a square genuine x4 donor")
    factor = width // 512
    point = tuple(value * factor for value in SKIN_REFERENCE_AT512)
    rgba = image.convert("RGBA").getpixel(point)
    if rgba[3] != 255:
        raise ValueError("Spinda skin reference must be opaque")
    return rgba[:3]


def skin_reference_recipe(image: Image.Image) -> dict:
    """Record the exact author input before its native shiny colour route."""
    return {"revision": PAINT_RECIPE_REVISION,
            "reference_at512": list(SKIN_REFERENCE_AT512),
            "sampled_RGB": list(sample_skin_rgb(image)),
            "colour_policy": "authentic donor normal palette; existing shiny route unchanged"}
