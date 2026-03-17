"""
color_utils.py
--------------
Color conversion utilities and perceptual difference calculations.

Pipeline: HEX → RGB → LAB → LCH (and reverse)
Uses the colour-science library for accurate perceptual color space transforms.
Delta-E is computed using CIEDE2000 for perceptual accuracy.
"""

import numpy as np
import colour


# ---------------------------------------------------------------------------
# HEX ↔ RGB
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
    rgb_clamped = np.clip(rgb, 0.0, 1.0)
    r = int(round(rgb_clamped[0] * 255))
    g = int(round(rgb_clamped[1] * 255))
    b = int(round(rgb_clamped[2] * 255))
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb_to_rgb255(rgb: np.ndarray) -> tuple:
    """Convert RGB [0,1] to (R, G, B) integers in [0, 255]."""
    rgb_clamped = np.clip(rgb, 0.0, 1.0)
    return (
        int(round(rgb_clamped[0] * 255)),
        int(round(rgb_clamped[1] * 255)),
        int(round(rgb_clamped[2] * 255)),
    )


# ---------------------------------------------------------------------------
# RGB ↔ LAB ↔ LCH   (CIE L*a*b* / CIE LCHab)
# ---------------------------------------------------------------------------

def rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """Convert linear-light sRGB [0,1] to CIE L*a*b* (D65 illuminant)."""
    xyz = colour.sRGB_to_XYZ(rgb)
    lab = colour.XYZ_to_Lab(xyz)
    return lab


def lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    """Convert CIE L*a*b* back to sRGB [0,1]."""
    xyz = colour.Lab_to_XYZ(lab)
    rgb = colour.XYZ_to_sRGB(xyz)
    return np.clip(rgb, 0.0, 1.0)


def lab_to_lch(lab: np.ndarray) -> np.ndarray:
    """
    Convert CIE L*a*b* to LCH (Lightness, Chroma, Hue°).
    Hue is returned in degrees [0, 360).
    """
    L = lab[0]
    a = lab[1]
    b = lab[2]
    C = np.sqrt(a ** 2 + b ** 2)
    H = np.degrees(np.arctan2(b, a)) % 360
    return np.array([L, C, H])


def lch_to_lab(lch: np.ndarray) -> np.ndarray:
    """Convert LCH (L, C, H°) back to CIE L*a*b*."""
    L = lch[0]
    C = lch[1]
    H_rad = np.radians(lch[2])
    a = C * np.cos(H_rad)
    b = C * np.sin(H_rad)
    return np.array([L, a, b])


# ---------------------------------------------------------------------------
# Composite conversions
# ---------------------------------------------------------------------------

def hex_to_lch(hex_color: str) -> np.ndarray:
    """HEX → RGB → LAB → LCH."""
    rgb = hex_to_rgb(hex_color)
    lab = rgb_to_lab(rgb)
    return lab_to_lch(lab)


def lch_to_hex(lch: np.ndarray) -> str:
    """LCH → LAB → RGB → HEX."""
    lab = lch_to_lab(lch)
    rgb = lab_to_rgb(lab)
    return rgb_to_hex(rgb)


def lch_to_rgb(lch: np.ndarray) -> np.ndarray:
    """LCH → LAB → RGB."""
    lab = lch_to_lab(lch)
    return lab_to_rgb(lab)


def rgb_to_lch(rgb: np.ndarray) -> np.ndarray:
    """RGB → LAB → LCH."""
    lab = rgb_to_lab(rgb)
    return lab_to_lch(lab)


# ---------------------------------------------------------------------------
# Delta-E (CIEDE2000)
# ---------------------------------------------------------------------------

def delta_e(lab1: np.ndarray, lab2: np.ndarray) -> float:
    """
    Compute the CIEDE2000 perceptual color difference between two L*a*b* colors.
    Returns a scalar ΔE value.
    """
    return float(colour.delta_E(lab1, lab2, method="CIE 2000"))


def delta_e_from_hex(hex1: str, hex2: str) -> float:
    """Convenience: compute ΔE between two HEX colors."""
    lab1 = rgb_to_lab(hex_to_rgb(hex1))
    lab2 = rgb_to_lab(hex_to_rgb(hex2))
    return delta_e(lab1, lab2)


def delta_e_from_lch(lch1: np.ndarray, lch2: np.ndarray) -> float:
    """Compute ΔE between two LCH colors (via LAB)."""
    lab1 = lch_to_lab(lch1)
    lab2 = lch_to_lab(lch2)
    return delta_e(lab1, lab2)
