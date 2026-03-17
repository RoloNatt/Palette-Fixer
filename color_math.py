"""
color_math.py
-------------
Unified color conversion, perceptual difference, and WCAG contrast utilities.

Pipeline: HEX -> RGB -> LAB -> LCH (and reverse)
Uses the colour-science library for accurate perceptual color space transforms.
Delta-E is computed using CIEDE2000.
WCAG contrast uses the standard relative luminance formula.
"""

import numpy as np
import colour


# ---------------------------------------------------------------------------
# HEX <-> RGB
# ---------------------------------------------------------------------------

def hex_to_rgb(hex_color: str) -> np.ndarray:
    """Convert a HEX color string to an RGB array in [0, 1] range."""
    hex_color = hex_color.strip().lstrip("#")
    if len(hex_color) != 6:
        raise ValueError(f"Invalid HEX color: #{hex_color}")
    r = int(hex_color[0:2], 16) / 255.0
    g = int(hex_color[2:4], 16) / 255.0
    b = int(hex_color[4:6], 16) / 255.0
    return np.array([r, g, b])


def rgb_to_hex(rgb: np.ndarray) -> str:
    """Convert an RGB array in [0, 1] range to a HEX string."""
    rgb_c = np.clip(rgb, 0.0, 1.0)
    r = int(round(rgb_c[0] * 255))
    g = int(round(rgb_c[1] * 255))
    b = int(round(rgb_c[2] * 255))
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb_to_rgb255(rgb: np.ndarray) -> tuple:
    """Convert RGB [0,1] to (R, G, B) integers in [0, 255]."""
    rgb_c = np.clip(rgb, 0.0, 1.0)
    return (
        int(round(rgb_c[0] * 255)),
        int(round(rgb_c[1] * 255)),
        int(round(rgb_c[2] * 255)),
    )


# ---------------------------------------------------------------------------
# RGB <-> LAB <-> LCH
# ---------------------------------------------------------------------------

def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert sRGB [0,1] to CIE L*a*b* (D65 illuminant)."""
    xyz = colour.sRGB_to_XYZ(rgb)
    return colour.XYZ_to_Lab(xyz)


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    """Convert CIE L*a*b* back to sRGB [0,1]."""
    xyz = colour.Lab_to_XYZ(lab)
    return np.clip(colour.XYZ_to_sRGB(xyz), 0.0, 1.0)


def lab_to_lch(lab: np.ndarray) -> np.ndarray:
    """Convert CIE L*a*b* to LCH (Lightness, Chroma, Hue degrees)."""
    L, a, b = lab[0], lab[1], lab[2]
    C = np.sqrt(a ** 2 + b ** 2)
    H = np.degrees(np.arctan2(b, a)) % 360
    return np.array([L, C, H])


def lch_to_lab(lch: np.ndarray) -> np.ndarray:
    """Convert LCH (L, C, H degrees) back to CIE L*a*b*."""
    L, C = lch[0], lch[1]
    H_rad = np.radians(lch[2])
    return np.array([L, C * np.cos(H_rad), C * np.sin(H_rad)])


# ---------------------------------------------------------------------------
# Composite conversions
# ---------------------------------------------------------------------------

def hex_to_lch(hex_color: str) -> np.ndarray:
    return lab_to_lch(rgb_to_lab(hex_to_rgb(hex_color)))


def lch_to_hex(lch: np.ndarray) -> str:
    return rgb_to_hex(lab_to_rgb(lch_to_lab(lch)))


def lch_to_rgb(lch: np.ndarray) -> np.ndarray:
    return lab_to_rgb(lch_to_lab(lch))


def rgb_to_lch(rgb: np.ndarray) -> np.ndarray:
    return lab_to_lch(rgb_to_lab(rgb))


# ---------------------------------------------------------------------------
# Delta-E (CIEDE2000)
# ---------------------------------------------------------------------------

def delta_e(lab1: np.ndarray, lab2: np.ndarray) -> float:
    """CIEDE2000 perceptual color difference between two L*a*b* colors."""
    return float(colour.delta_E(lab1, lab2, method="CIE 2000"))


def delta_e_hex(hex1: str, hex2: str) -> float:
    """Delta-E between two HEX colors."""
    return delta_e(rgb_to_lab(hex_to_rgb(hex1)), rgb_to_lab(hex_to_rgb(hex2)))


def delta_e_lch(lch1: np.ndarray, lch2: np.ndarray) -> float:
    """Delta-E between two LCH colors (via LAB)."""
    return delta_e(lch_to_lab(lch1), lch_to_lab(lch2))


# ---------------------------------------------------------------------------
# WCAG Contrast
# ---------------------------------------------------------------------------

def relative_luminance(rgb: np.ndarray) -> float:
    """WCAG 2.1 relative luminance from sRGB [0, 1]."""
    def linearize(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * linearize(rgb[0]) + 0.7152 * linearize(rgb[1]) + 0.0722 * linearize(rgb[2])


def contrast_ratio(rgb1: np.ndarray, rgb2: np.ndarray) -> float:
    """WCAG contrast ratio between two sRGB [0,1] colors. Returns [1, 21]."""
    l1 = relative_luminance(rgb1)
    l2 = relative_luminance(rgb2)
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def contrast_ratio_hex(hex1: str, hex2: str) -> float:
    return contrast_ratio(hex_to_rgb(hex1), hex_to_rgb(hex2))


def perceived_brightness(hex_color: str) -> float:
    """Return 0-255 perceived brightness for text contrast decisions."""
    rgb = rgb_to_rgb255(hex_to_rgb(hex_color))
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def text_color_for(hex_color: str) -> str:
    """Return '#FFFFFF' or '#000000' for readable text on the given background."""
    return "#FFFFFF" if perceived_brightness(hex_color) < 140 else "#000000"
