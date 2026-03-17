"""
palette_optimizer.py
--------------------
Core palette optimization engine.

Analyzes a color palette in LCH space and applies subtle corrections to
improve harmony, chroma balance, and lightness distribution while keeping
each corrected color within a configurable Delta-E threshold of its original.

Optimization pipeline:
    1. Detect palette roles (background / primary / accent / text)
    2. Find nearest harmony targets for hue
    3. Normalize chroma (saturation)
    4. Balance lightness distribution
    5. Verify all changes respect the ΔE budget
"""

import numpy as np
from sklearn.cluster import KMeans

from color_utils import (
    hex_to_rgb,
    hex_to_lch,
    lch_to_hex,
    lch_to_lab,
    lch_to_rgb,
    rgb_to_lch,
    delta_e,
)
from contrast import improve_contrast


# ---------------------------------------------------------------------------
# Harmony patterns (hue offsets in degrees)
# ---------------------------------------------------------------------------

HARMONY_PATTERNS = {
    "complementary": [0, 180],
    "analogous": [0, 30, 60],
    "triadic": [0, 120, 240],
    "split_complementary": [0, 150, 210],
    "tetradic": [0, 90, 180, 270],
}


# ---------------------------------------------------------------------------
# Palette role detection
# ---------------------------------------------------------------------------

def detect_roles(lch_colors: np.ndarray) -> list:
    """
    Assign a semantic role to each color based on its lightness and chroma.

    Roles:
        - background : very light, low chroma
        - text       : very dark, low chroma
        - primary    : mid-lightness, moderate-high chroma
        - accent     : vivid / saturated
        - neutral    : low chroma, mid lightness

    Returns a list of role strings, one per color.
    """
    roles = []
    for lch in lch_colors:
        L, C, H = lch
        if L >= 85 and C < 25:
            roles.append("background")
        elif L <= 30 and C < 25:
            roles.append("text")
        elif C >= 50:
            roles.append("accent")
        elif 40 <= L <= 75 and C >= 25:
            roles.append("primary")
        else:
            roles.append("neutral")
    return roles


# ---------------------------------------------------------------------------
# Palette scoring
# ---------------------------------------------------------------------------

def score_palette(lch_colors: np.ndarray) -> dict:
    """
    Compute a palette quality score (0–100) based on four sub-scores:

    - harmony   : how well hues relate to a harmony pattern
    - chroma    : how balanced the saturation is
    - lightness : how well lightness values are distributed
    - contrast  : average contrast between color pairs

    Returns a dict with sub-scores and an overall score.
    """
    n = len(lch_colors)

    # --- Harmony sub-score ---
    hues = lch_colors[:, 2]
    best_harmony = _best_harmony_score(hues)
    harmony_score = best_harmony

    # --- Chroma sub-score ---
    chromas = lch_colors[:, 1]
    chroma_std = np.std(chromas)
    # Lower std relative to mean → more balanced
    chroma_mean = np.mean(chromas) if np.mean(chromas) > 0 else 1
    chroma_cv = chroma_std / chroma_mean  # coefficient of variation
    chroma_score = max(0, 100 - chroma_cv * 100)

    # --- Lightness distribution sub-score ---
    lightnesses = np.sort(lch_colors[:, 0])
    if n > 1:
        ideal_spread = np.linspace(lightnesses.min(), lightnesses.max(), n)
        diff = np.mean(np.abs(lightnesses - ideal_spread))
        lightness_score = max(0, 100 - diff * 2)
    else:
        lightness_score = 100.0

    # --- Contrast sub-score ---
    from contrast import contrast_ratio
    ratios = []
    for i in range(n):
        for j in range(i + 1, n):
            rgb_i = np.clip(lch_to_rgb(lch_colors[i]), 0, 1)
            rgb_j = np.clip(lch_to_rgb(lch_colors[j]), 0, 1)
            ratios.append(contrast_ratio(rgb_i, rgb_j))
    avg_contrast = np.mean(ratios) if ratios else 1.0
    # Map contrast ratio to 0-100 (ratio of 1 → 0, ratio ≥ 7 → 100)
    contrast_score = min(100, (avg_contrast - 1) / 6 * 100)

    overall = (
        0.30 * harmony_score
        + 0.25 * chroma_score
        + 0.25 * lightness_score
        + 0.20 * contrast_score
    )

    return {
        "overall": round(overall, 1),
        "harmony": round(harmony_score, 1),
        "chroma": round(chroma_score, 1),
        "lightness": round(lightness_score, 1),
        "contrast": round(contrast_score, 1),
    }


def _best_harmony_score(hues: np.ndarray) -> float:
    """Score how close a set of hues is to any standard harmony pattern."""
    best = 0.0
    for name, offsets in HARMONY_PATTERNS.items():
        if len(offsets) < 2:
            continue
        # Try every hue as the base hue for this pattern
        for base_hue in hues:
            targets = [(base_hue + off) % 360 for off in offsets]
            # For each palette hue, find its distance to the nearest target
            total_dist = 0.0
            for h in hues:
                min_dist = min(_hue_distance(h, t) for t in targets)
                total_dist += min_dist
            avg_dist = total_dist / len(hues)
            # Map average distance to score (0° → 100, ≥ 60° → 0)
            s = max(0, 100 - avg_dist * (100 / 60))
            best = max(best, s)
    return best


def _hue_distance(h1: float, h2: float) -> float:
    """Shortest angular distance between two hues in degrees."""
    d = abs(h1 - h2) % 360
    return min(d, 360 - d)


# ---------------------------------------------------------------------------
# Harmony target finding
# ---------------------------------------------------------------------------

def find_harmony_targets(
    hues: np.ndarray,
    strength: float = 0.5,
) -> np.ndarray:
    """
    Find the best-matching harmony pattern and return target hues.

    Each original hue is gently shifted toward its nearest target in the
    winning pattern. The `strength` parameter (0–1) controls how far hues
    move toward the target.

    Returns an array of adjusted hues.
    """
    best_pattern = None
    best_base = 0.0
    best_score = -1.0

    for name, offsets in HARMONY_PATTERNS.items():
        for base_hue in hues:
            targets = [(base_hue + off) % 360 for off in offsets]
            total_dist = sum(
                min(_hue_distance(h, t) for t in targets) for h in hues
            )
            avg_dist = total_dist / len(hues)
            s = max(0, 100 - avg_dist * (100 / 60))
            if s > best_score:
                best_score = s
                best_pattern = offsets
                best_base = base_hue

    # Build target hues from the best pattern
    targets = [(best_base + off) % 360 for off in best_pattern]

    adjusted = np.copy(hues)
    for i, h in enumerate(hues):
        # Find nearest target
        nearest = min(targets, key=lambda t: _hue_distance(h, t))
        dist = _hue_distance(h, nearest)
        # Determine direction of shortest arc
        diff = (nearest - h + 180) % 360 - 180
        shift = diff * strength
        # Clamp shift to ±10° maximum
        shift = np.clip(shift, -10, 10)
        adjusted[i] = (h + shift) % 360

    return adjusted


# ---------------------------------------------------------------------------
# Chroma normalization
# ---------------------------------------------------------------------------

def adjust_chroma(
    lch_colors: np.ndarray,
    strength: float = 0.5,
) -> np.ndarray:
    """
    Normalize chroma values to avoid overly neon or washed-out colors.

    Rules:
        - chroma > 80 → reduce by up to 20% (scaled by strength)
        - chroma < 20 → increase slightly (scaled by strength)
        - otherwise   → gently pull toward the palette mean

    Returns adjusted LCH array.
    """
    adjusted = lch_colors.copy()
    chromas = adjusted[:, 1]
    mean_c = np.mean(chromas)

    for i in range(len(adjusted)):
        C = adjusted[i][1]
        if C > 80:
            reduction = C * 0.20 * strength
            adjusted[i][1] = C - reduction
        elif C < 20:
            boost = (20 - C) * 0.30 * strength
            adjusted[i][1] = C + boost
        else:
            # Pull gently toward mean
            pull = (mean_c - C) * 0.10 * strength
            adjusted[i][1] = C + pull

    # Ensure chroma ≥ 0
    adjusted[:, 1] = np.clip(adjusted[:, 1], 0, 150)
    return adjusted


# ---------------------------------------------------------------------------
# Lightness distribution
# ---------------------------------------------------------------------------

# Ideal lightness ranges by role
LIGHTNESS_TARGETS = {
    "background": (85, 95),
    "primary": (55, 70),
    "accent": (45, 60),
    "text": (15, 30),
    "neutral": (40, 70),
}


def adjust_lightness(
    lch_colors: np.ndarray,
    roles: list,
    strength: float = 0.5,
) -> np.ndarray:
    """
    Gently nudge lightness values toward their role-appropriate range.

    Only applies small corrections; the magnitude is scaled by `strength`.
    """
    adjusted = lch_colors.copy()

    for i, (lch, role) in enumerate(zip(adjusted, roles)):
        L = lch[0]
        lo, hi = LIGHTNESS_TARGETS.get(role, (30, 70))
        if L < lo:
            nudge = (lo - L) * 0.3 * strength
            adjusted[i][0] = L + nudge
        elif L > hi:
            nudge = (L - hi) * 0.3 * strength
            adjusted[i][0] = L - nudge

    adjusted[:, 0] = np.clip(adjusted[:, 0], 0, 100)
    return adjusted


# ---------------------------------------------------------------------------
# Delta-E enforcement
# ---------------------------------------------------------------------------

def enforce_delta_e(
    original_lch: np.ndarray,
    adjusted_lch: np.ndarray,
    max_de: float = 10.0,
) -> np.ndarray:
    """
    Ensure every adjusted color is within `max_de` of its original.

    If a color exceeds the threshold, it is linearly interpolated back
    toward the original until the constraint is satisfied.
    """
    result = adjusted_lch.copy()

    for i in range(len(result)):
        lab_orig = lch_to_lab(original_lch[i])
        lab_adj = lch_to_lab(result[i])
        de = delta_e(lab_orig, lab_adj)

        if de > max_de:
            # Binary search for the largest interpolation factor within budget
            lo_t, hi_t = 0.0, 1.0
            for _ in range(20):
                mid_t = (lo_t + hi_t) / 2.0
                candidate = original_lch[i] + mid_t * (result[i] - original_lch[i])
                # Handle hue wraparound
                candidate[2] = candidate[2] % 360
                lab_cand = lch_to_lab(candidate)
                if delta_e(lab_orig, lab_cand) <= max_de:
                    lo_t = mid_t
                else:
                    hi_t = mid_t

            result[i] = original_lch[i] + lo_t * (result[i] - original_lch[i])
            result[i][2] = result[i][2] % 360

    return result


# ---------------------------------------------------------------------------
# Full optimization pipeline
# ---------------------------------------------------------------------------

def optimize_palette(
    hex_colors: list,
    harmony_strength: float = 0.5,
    saturation_strength: float = 0.5,
    lightness_strength: float = 0.5,
    max_delta_e: float = 10.0,
    contrast_strength: float = 0.5,
    min_contrast: float = 3.0,
) -> dict:
    """
    Run the full palette optimization pipeline.

    Parameters
    ----------
    hex_colors : list of str
        Input HEX color strings.
    harmony_strength : float
        How aggressively to push hues toward harmony (0–1).
    saturation_strength : float
        Chroma normalization strength (0–1).
    lightness_strength : float
        Lightness balancing strength (0–1).
    max_delta_e : float
        Maximum allowed ΔE (CIEDE2000) per color.
    contrast_strength : float
        How aggressively to improve contrast (0–1).
    min_contrast : float
        Target minimum WCAG contrast ratio.

    Returns
    -------
    dict with keys:
        original_hex, corrected_hex, original_lch, corrected_lch,
        roles, delta_es, score_before, score_after
    """
    n = len(hex_colors)

    # Convert to LCH
    original_lch = np.array([hex_to_lch(h) for h in hex_colors])
    working = original_lch.copy()

    # 1. Detect roles
    roles = detect_roles(working)

    # 2. Harmony adjustment (hue)
    target_hues = find_harmony_targets(working[:, 2], strength=harmony_strength)
    working[:, 2] = target_hues

    # 3. Chroma normalization
    working = adjust_chroma(working, strength=saturation_strength)

    # 4. Lightness balancing
    working = adjust_lightness(working, roles, strength=lightness_strength)

    # 5. Contrast improvement
    working = improve_contrast(
        working,
        max_delta_e=max_delta_e,
        min_contrast=min_contrast,
        strength=contrast_strength,
    )

    # 6. Enforce ΔE budget
    working = enforce_delta_e(original_lch, working, max_de=max_delta_e)

    # Compute per-color ΔE
    delta_es = []
    for i in range(n):
        de = delta_e(lch_to_lab(original_lch[i]), lch_to_lab(working[i]))
        delta_es.append(round(de, 2))

    # Convert back to HEX
    corrected_hex = [lch_to_hex(working[i]) for i in range(n)]

    # Scores
    score_before = score_palette(original_lch)
    score_after = score_palette(working)

    return {
        "original_hex": hex_colors,
        "corrected_hex": corrected_hex,
        "original_lch": original_lch,
        "corrected_lch": working,
        "roles": roles,
        "delta_es": delta_es,
        "score_before": score_before,
        "score_after": score_after,
    }
