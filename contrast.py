"""
contrast.py
-----------
WCAG contrast ratio calculations and contrast improvement utilities.

Implements relative luminance and contrast ratio per WCAG 2.1 guidelines,
plus gentle lightness adjustments to improve contrast while respecting
the Delta-E threshold.
"""

import numpy as np
from color_utils import (
    hex_to_rgb,
    rgb_to_hex,
    rgb_to_lch,
    lch_to_rgb,
    rgb_to_lab,
    lch_to_lab,
    delta_e,
)


# ---------------------------------------------------------------------------
# WCAG Relative Luminance & Contrast Ratio
# ---------------------------------------------------------------------------

def relative_luminance(rgb: np.ndarray) -> float:
    """
    Compute WCAG 2.1 relative luminance from linear sRGB [0, 1].

    The sRGB values are first linearized (gamma-expanded), then combined
    using the standard luminance coefficients.
    """
    def linearize(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r_lin = linearize(rgb[0])
    g_lin = linearize(rgb[1])
    b_lin = linearize(rgb[2])
    return 0.2126 * r_lin + 0.7152 * g_lin + 0.0722 * b_lin


def contrast_ratio(rgb1: np.ndarray, rgb2: np.ndarray) -> float:
    """
    Compute the WCAG contrast ratio between two sRGB colors.
    Returns a value in [1, 21].
    """
    l1 = relative_luminance(rgb1)
    l2 = relative_luminance(rgb2)
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def contrast_ratio_hex(hex1: str, hex2: str) -> float:
    """Convenience: contrast ratio between two HEX colors."""
    return contrast_ratio(hex_to_rgb(hex1), hex_to_rgb(hex2))


# ---------------------------------------------------------------------------
# Contrast Improvement
# ---------------------------------------------------------------------------

def improve_contrast(
    lch_colors: np.ndarray,
    max_delta_e: float = 10.0,
    min_contrast: float = 3.0,
    strength: float = 0.5,
) -> np.ndarray:
    """
    Gently adjust lightness values to improve contrast between palette colors.

    For each pair of colors whose contrast ratio is below `min_contrast`,
    the lightness difference is slightly increased. Changes are bounded by
    `max_delta_e` so the corrected color stays perceptually close to the
    original.

    Parameters
    ----------
    lch_colors : np.ndarray
        Array of shape (N, 3) with LCH values for each color.
    max_delta_e : float
        Maximum allowed ΔE per color (CIEDE2000).
    min_contrast : float
        Target minimum WCAG contrast ratio between any two colors.
    strength : float
        How aggressively to push lightness (0 = none, 1 = full).

    Returns
    -------
    np.ndarray
        Adjusted LCH array of the same shape.
    """
    adjusted = lch_colors.copy()
    n = len(adjusted)

    for iteration in range(5):
        changed = False
        for i in range(n):
            for j in range(i + 1, n):
                rgb_i = np.clip(lch_to_rgb(adjusted[i]), 0, 1)
                rgb_j = np.clip(lch_to_rgb(adjusted[j]), 0, 1)
                cr = contrast_ratio(rgb_i, rgb_j)

                if cr < min_contrast:
                    # Determine which color is lighter
                    li, lj = adjusted[i][0], adjusted[j][0]
                    # Push them apart in lightness
                    push = strength * 2.0  # small lightness nudge per step

                    if li >= lj:
                        new_li = min(adjusted[i][0] + push, 100.0)
                        new_lj = max(adjusted[j][0] - push, 0.0)
                    else:
                        new_li = max(adjusted[i][0] - push, 0.0)
                        new_lj = min(adjusted[j][0] + push, 100.0)

                    # Check ΔE constraint before applying
                    candidate_i = adjusted[i].copy()
                    candidate_i[0] = new_li
                    de_i = delta_e(lch_to_lab(lch_colors[i]), lch_to_lab(candidate_i))

                    candidate_j = adjusted[j].copy()
                    candidate_j[0] = new_lj
                    de_j = delta_e(lch_to_lab(lch_colors[j]), lch_to_lab(candidate_j))

                    if de_i <= max_delta_e:
                        adjusted[i][0] = new_li
                        changed = True
                    if de_j <= max_delta_e:
                        adjusted[j][0] = new_lj
                        changed = True

        if not changed:
            break

    return adjusted


def compute_contrast_matrix(hex_colors: list) -> np.ndarray:
    """
    Compute an NxN matrix of WCAG contrast ratios for a list of HEX colors.
    """
    n = len(hex_colors)
    matrix = np.ones((n, n))
    rgbs = [hex_to_rgb(h) for h in hex_colors]
    for i in range(n):
        for j in range(i + 1, n):
            cr = contrast_ratio(rgbs[i], rgbs[j])
            matrix[i][j] = cr
            matrix[j][i] = cr
    return matrix
