"""
palette_logic.py
----------------
Core palette optimization engine with per-color explanation generation.

Design goal: **minimize perceptual change** while gently improving palette
harmony, chroma balance, lightness distribution, and contrast.

Hard limits per color:
    - Hue shift    : max +/- 6 degrees
    - Lightness    : max +/- 8 L*
    - Chroma       : max +/- 12 C*
    - Delta-E      : max 6  (CIEDE2000)

If any corrected color exceeds the Delta-E threshold the original is kept.

Optimization order (least-aggressive last):
    1. Reduce excessive saturation (chroma)
    2. Balance lightness distribution
    3. Tiny hue nudge toward neighbors
    4. Improve contrast if necessary
"""

import numpy as np

from color_math import (
    hex_to_rgb,
    hex_to_lch,
    lch_to_hex,
    lch_to_lab,
    lch_to_rgb,
    delta_e,
    contrast_ratio,
)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

HARMONY_PATTERNS = {
    "complementary": [0, 180],
    "analogous": [0, 30, 60],
    "triadic": [0, 120, 240],
    "split_complementary": [0, 150, 210],
    "tetradic": [0, 90, 180, 270],
}

ROLE_OPTIONS = ["Hero", "Accent", "Neutral", "Background"]

LIGHTNESS_TARGETS = {
    "Hero": (45, 65),
    "Accent": (40, 60),
    "Neutral": (35, 75),
    "Background": (85, 97),
}

# Hard per-channel caps (absolute maximum change from original)
MAX_HUE_SHIFT = 6.0       # degrees
MAX_LIGHTNESS_SHIFT = 8.0  # L* units
MAX_CHROMA_SHIFT = 12.0    # C* units
DEFAULT_MAX_DE = 6.0        # CIEDE2000


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _hue_distance(h1: float, h2: float) -> float:
    d = abs(h1 - h2) % 360
    return min(d, 360 - d)


def _clamp_channel(original: float, adjusted: float, max_shift: float,
                   lo: float = 0.0, hi: float = 360.0) -> float:
    """Clamp *adjusted* so it stays within +/- max_shift of *original*
    and within [lo, hi]."""
    diff = adjusted - original
    diff = max(-max_shift, min(max_shift, diff))
    return max(lo, min(hi, original + diff))


def detect_role(lch: np.ndarray) -> str:
    """Auto-detect a single color's role from its LCH values."""
    L, C, H = lch
    if L >= 85 and C < 25:
        return "Background"
    elif L <= 30 and C < 20:
        return "Neutral"
    elif C >= 50:
        return "Accent"
    else:
        return "Hero"


# ---------------------------------------------------------------------------
# Harmony scoring (unchanged, used for palette score)
# ---------------------------------------------------------------------------

def _best_harmony_info(hues: np.ndarray) -> tuple:
    """Return (pattern_name, base_hue, offsets, score) for best match."""
    best_name, best_base, best_offsets, best_score = "analogous", 0.0, [0, 30, 60], 0.0
    for name, offsets in HARMONY_PATTERNS.items():
        for base_hue in hues:
            targets = [(base_hue + off) % 360 for off in offsets]
            total = sum(min(_hue_distance(h, t) for t in targets) for h in hues)
            avg = total / len(hues)
            s = max(0, 100 - avg * (100 / 60))
            if s > best_score:
                best_name, best_base, best_offsets, best_score = name, base_hue, offsets, s
    return best_name, best_base, best_offsets, best_score


# ---------------------------------------------------------------------------
# Step 1: Chroma (saturation) normalization — FIRST, most impactful
# ---------------------------------------------------------------------------

def _adjust_chroma(lch_colors: np.ndarray, original_lch: np.ndarray,
                   strength: float = 0.5) -> np.ndarray:
    """
    Soften overly saturated colors and slightly boost washed-out ones.

    Rules (scaled by strength):
        chroma > 80  -> reduce by 10-20%
        chroma < 20  -> increase by up to +10
        otherwise    -> gentle pull toward palette mean (very small)

    All changes hard-capped to +/- MAX_CHROMA_SHIFT from original.
    """
    adjusted = lch_colors.copy()
    mean_c = np.mean(adjusted[:, 1])

    for i in range(len(adjusted)):
        C_orig = original_lch[i][1]
        C = adjusted[i][1]

        if C > 80:
            # Reduce by 10-20% of current value, scaled by strength
            reduction = C * 0.15 * strength
            C_new = C - reduction
        elif C < 20:
            # Increase slightly, max +10 absolute
            boost = min(10.0, (20 - C) * 0.25 * strength)
            C_new = C + boost
        else:
            # Very gentle pull toward mean (almost invisible)
            pull = (mean_c - C) * 0.05 * strength
            C_new = C + pull

        # Hard cap: never move more than MAX_CHROMA_SHIFT from the original
        adjusted[i][1] = _clamp_channel(C_orig, C_new, MAX_CHROMA_SHIFT, lo=0, hi=150)

    return adjusted


# ---------------------------------------------------------------------------
# Step 2: Lightness balancing
# ---------------------------------------------------------------------------

def _adjust_lightness(lch_colors: np.ndarray, original_lch: np.ndarray,
                      roles: list, strength: float = 0.5) -> np.ndarray:
    """
    Gently nudge lightness toward role-appropriate ranges and separate
    colors that share nearly identical lightness.

    If |L_i - L_j| < 5 for two colors, push one apart by 3-6 L* units.

    All changes hard-capped to +/- MAX_LIGHTNESS_SHIFT from original.
    """
    adjusted = lch_colors.copy()
    n = len(adjusted)

    # --- Role-based nudge ---
    for i in range(n):
        L_orig = original_lch[i][0]
        L = adjusted[i][0]
        lo, hi = LIGHTNESS_TARGETS.get(roles[i], (30, 70))
        if L < lo:
            nudge = (lo - L) * 0.20 * strength
            L_new = L + nudge
        elif L > hi:
            nudge = (L - hi) * 0.20 * strength
            L_new = L - nudge
        else:
            L_new = L
        adjusted[i][0] = _clamp_channel(L_orig, L_new, MAX_LIGHTNESS_SHIFT, lo=0, hi=100)

    # --- Separate too-close lightness pairs ---
    for i in range(n):
        for j in range(i + 1, n):
            if abs(adjusted[i][0] - adjusted[j][0]) < 5:
                push = min(3.0 + 3.0 * strength, 6.0)
                half = push / 2.0
                L_orig_i = original_lch[i][0]
                L_orig_j = original_lch[j][0]
                if adjusted[i][0] >= adjusted[j][0]:
                    li_new = adjusted[i][0] + half
                    lj_new = adjusted[j][0] - half
                else:
                    li_new = adjusted[i][0] - half
                    lj_new = adjusted[j][0] + half
                adjusted[i][0] = _clamp_channel(L_orig_i, li_new, MAX_LIGHTNESS_SHIFT, 0, 100)
                adjusted[j][0] = _clamp_channel(L_orig_j, lj_new, MAX_LIGHTNESS_SHIFT, 0, 100)

    return adjusted


# ---------------------------------------------------------------------------
# Step 3: Hue — extremely small, never snap to harmony angles
# ---------------------------------------------------------------------------

def _adjust_hue(lch_colors: np.ndarray, original_lch: np.ndarray,
                strength: float = 0.5) -> np.ndarray:
    """
    Tiny hue nudge toward the nearest neighbor hue in the palette.

    The shift is clamped to a maximum of 4 degrees (at full strength)
    and hard-capped at MAX_HUE_SHIFT from the original.
    This prevents any visible color shift.
    """
    adjusted = lch_colors.copy()
    hues = adjusted[:, 2]
    n = len(hues)

    # Find the best harmony pattern to determine a gentle pull direction
    _, best_base, best_offsets, _ = _best_harmony_info(hues)
    targets = [(best_base + off) % 360 for off in best_offsets]

    for i in range(n):
        H_orig = original_lch[i][2]
        H = hues[i]
        nearest = min(targets, key=lambda t: _hue_distance(H, t))
        diff = (nearest - H + 180) % 360 - 180

        # Very small shift: max 4 degrees at full strength
        shift = diff * strength * 0.3
        shift = np.clip(shift, -4.0, 4.0)

        H_new = (H + shift) % 360

        # Hard cap from original
        hue_diff_from_orig = (H_new - H_orig + 180) % 360 - 180
        hue_diff_from_orig = np.clip(hue_diff_from_orig, -MAX_HUE_SHIFT, MAX_HUE_SHIFT)
        adjusted[i][2] = (H_orig + hue_diff_from_orig) % 360

    return adjusted


# ---------------------------------------------------------------------------
# Step 4: Contrast improvement (gentle)
# ---------------------------------------------------------------------------

def _improve_contrast(lch_colors: np.ndarray, original_lch: np.ndarray,
                      min_contrast: float = 3.0, strength: float = 0.5) -> np.ndarray:
    """
    If two colors have WCAG contrast below min_contrast, slightly push
    their lightness apart.  Changes are hard-capped to MAX_LIGHTNESS_SHIFT.
    """
    adjusted = lch_colors.copy()
    n = len(adjusted)

    for _ in range(3):
        changed = False
        for i in range(n):
            for j in range(i + 1, n):
                rgb_i = np.clip(lch_to_rgb(adjusted[i]), 0, 1)
                rgb_j = np.clip(lch_to_rgb(adjusted[j]), 0, 1)
                cr = contrast_ratio(rgb_i, rgb_j)
                if cr < min_contrast:
                    push = strength * 1.5  # small nudge per iteration
                    L_orig_i = original_lch[i][0]
                    L_orig_j = original_lch[j][0]

                    if adjusted[i][0] >= adjusted[j][0]:
                        li_new = adjusted[i][0] + push
                        lj_new = adjusted[j][0] - push
                    else:
                        li_new = adjusted[i][0] - push
                        lj_new = adjusted[j][0] + push

                    li_clamped = _clamp_channel(L_orig_i, li_new, MAX_LIGHTNESS_SHIFT, 0, 100)
                    lj_clamped = _clamp_channel(L_orig_j, lj_new, MAX_LIGHTNESS_SHIFT, 0, 100)

                    if li_clamped != adjusted[i][0] or lj_clamped != adjusted[j][0]:
                        adjusted[i][0] = li_clamped
                        adjusted[j][0] = lj_clamped
                        changed = True
        if not changed:
            break

    return adjusted


# ---------------------------------------------------------------------------
# Enforce all hard limits + Delta-E acceptance check
# ---------------------------------------------------------------------------

def _enforce_limits(original_lch: np.ndarray, adjusted_lch: np.ndarray,
                    max_de: float = DEFAULT_MAX_DE) -> np.ndarray:
    """
    Final pass:
      1. Clamp every channel to its hard limit from original.
      2. Compute Delta-E; if it exceeds the threshold, REVERT to original.
    """
    result = adjusted_lch.copy()
    n = len(result)

    for i in range(n):
        o = original_lch[i]

        # Per-channel clamps
        result[i][0] = _clamp_channel(o[0], result[i][0], MAX_LIGHTNESS_SHIFT, 0, 100)
        result[i][1] = _clamp_channel(o[1], result[i][1], MAX_CHROMA_SHIFT, 0, 150)

        hue_diff = (result[i][2] - o[2] + 180) % 360 - 180
        hue_diff = np.clip(hue_diff, -MAX_HUE_SHIFT, MAX_HUE_SHIFT)
        result[i][2] = (o[2] + hue_diff) % 360

        # Delta-E acceptance check — discard if too large
        de = delta_e(lch_to_lab(o), lch_to_lab(result[i]))
        if de > max_de:
            result[i] = o.copy()

    return result


# ---------------------------------------------------------------------------
# Palette scoring
# ---------------------------------------------------------------------------

def score_palette(lch_colors: np.ndarray) -> dict:
    n = len(lch_colors)
    hues = lch_colors[:, 2]
    _, _, _, harmony_score = _best_harmony_info(hues)

    chromas = lch_colors[:, 1]
    c_mean = np.mean(chromas) if np.mean(chromas) > 0 else 1
    chroma_score = max(0, 100 - (np.std(chromas) / c_mean) * 100)

    lightnesses = np.sort(lch_colors[:, 0])
    if n > 1:
        ideal = np.linspace(lightnesses.min(), lightnesses.max(), n)
        lightness_score = max(0, 100 - np.mean(np.abs(lightnesses - ideal)) * 2)
    else:
        lightness_score = 100.0

    ratios = []
    for i in range(n):
        for j in range(i + 1, n):
            ri = np.clip(lch_to_rgb(lch_colors[i]), 0, 1)
            rj = np.clip(lch_to_rgb(lch_colors[j]), 0, 1)
            ratios.append(contrast_ratio(ri, rj))
    avg_cr = np.mean(ratios) if ratios else 1.0
    contrast_score = min(100, (avg_cr - 1) / 6 * 100)

    overall = 0.30 * harmony_score + 0.25 * chroma_score + 0.25 * lightness_score + 0.20 * contrast_score
    return {
        "overall": round(overall, 1),
        "harmony": round(harmony_score, 1),
        "chroma": round(chroma_score, 1),
        "lightness": round(lightness_score, 1),
        "contrast": round(contrast_score, 1),
    }


# ---------------------------------------------------------------------------
# Per-color explanation generation
# ---------------------------------------------------------------------------

def _generate_explanation(orig_lch: np.ndarray, corr_lch: np.ndarray,
                          all_orig_lch: np.ndarray, idx: int) -> str:
    """Generate a short, human-readable explanation for why a color was adjusted."""
    dL = corr_lch[0] - orig_lch[0]
    dC = corr_lch[1] - orig_lch[1]
    dH = _hue_distance(orig_lch[2], corr_lch[2])
    de = delta_e(lch_to_lab(orig_lch), lch_to_lab(corr_lch))

    # If essentially no change, say so
    if de < 0.5:
        return "Color already balanced within palette"

    reasons = []

    # Chroma explanation (checked first — highest priority adjustment)
    if dC < -2:
        reasons.append("Reduced saturation slightly for better balance")
    elif dC > 2:
        reasons.append("Saturation boosted slightly to match palette")

    # Lightness explanation
    if abs(dL) > 1.5:
        close = any(
            j != idx and abs(orig_lch[0] - other[0]) < 5
            for j, other in enumerate(all_orig_lch)
        )
        if close:
            reasons.append("Lightness slightly adjusted to improve palette spacing")
        elif dL > 0:
            reasons.append("Lightened slightly for better contrast")
        else:
            reasons.append("Darkened slightly for better contrast")

    # Hue explanation (least aggressive)
    if dH > 1:
        reasons.append("Small hue adjustment for better harmony")

    if not reasons:
        reasons.append("Minor refinement for cohesion")

    return ". ".join(reasons)


# ---------------------------------------------------------------------------
# Full optimization pipeline
# ---------------------------------------------------------------------------

def optimize_palette(
    hex_colors: list,
    roles: list,
    harmony_strength: float = 0.5,
    saturation_strength: float = 0.5,
    lightness_strength: float = 0.5,
    max_delta_e: float = DEFAULT_MAX_DE,
    contrast_strength: float = 0.5,
    min_contrast: float = 3.0,
) -> list:
    """
    Run the full palette optimization pipeline.

    Optimization order (least-aggressive last):
        1. Chroma normalization  (reduce neon / boost washed-out)
        2. Lightness balancing   (role targets + separate close pairs)
        3. Hue nudge             (extremely small, max ~4 deg)
        4. Contrast improvement  (push lightness apart if needed)
        5. Enforce hard limits   (channel caps + Delta-E acceptance)

    Returns a list of dicts, one per color.
    """
    n = len(hex_colors)
    if n < 2:
        lch = hex_to_lch(hex_colors[0])
        return [{
            "original_hex": hex_colors[0],
            "corrected_hex": hex_colors[0],
            "original_lch": lch.tolist(),
            "corrected_lch": lch.tolist(),
            "delta_e": 0.0,
            "role": roles[0] if roles else "Hero",
            "explanation": "Add more colors for suggestions",
        }]

    original_lch = np.array([hex_to_lch(h) for h in hex_colors])
    working = original_lch.copy()

    # 1. Chroma (saturation) — most impactful, do first
    working = _adjust_chroma(working, original_lch, strength=saturation_strength)

    # 2. Lightness
    working = _adjust_lightness(working, original_lch, roles, strength=lightness_strength)

    # 3. Hue (extremely gentle)
    working = _adjust_hue(working, original_lch, strength=harmony_strength)

    # 4. Contrast
    working = _improve_contrast(working, original_lch,
                                min_contrast=min_contrast, strength=contrast_strength)

    # 5. Enforce hard limits + Delta-E acceptance
    working = _enforce_limits(original_lch, working, max_de=max_delta_e)

    results = []
    for i in range(n):
        de = delta_e(lch_to_lab(original_lch[i]), lch_to_lab(working[i]))
        explanation = _generate_explanation(original_lch[i], working[i], original_lch, i)
        results.append({
            "original_hex": hex_colors[i],
            "corrected_hex": lch_to_hex(working[i]),
            "original_lch": original_lch[i].tolist(),
            "corrected_lch": working[i].tolist(),
            "delta_e": round(de, 2),
            "role": roles[i],
            "explanation": explanation,
        })

    return results
