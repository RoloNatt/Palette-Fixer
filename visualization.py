"""
visualization.py
----------------
Streamlit-friendly visualization helpers for color palettes.

Generates HTML/CSS swatches, comparison views, and palette bar displays
that render directly in Streamlit via st.markdown(unsafe_allow_html=True).
"""

import numpy as np
from color_utils import rgb_to_rgb255, hex_to_rgb, hex_to_lch


# ---------------------------------------------------------------------------
# Single swatch HTML
# ---------------------------------------------------------------------------

def swatch_html(hex_color: str, width: str = "100%", height: str = "80px") -> str:
    """Return an HTML div styled as a color swatch."""
    rgb = rgb_to_rgb255(hex_to_rgb(hex_color))
    # Choose text color for readability
    brightness = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    text_color = "#FFFFFF" if brightness < 140 else "#000000"
    return (
        f'<div style="background:{hex_color};width:{width};height:{height};'
        f'display:flex;align-items:center;justify-content:center;'
        f'border-radius:8px;color:{text_color};font-family:monospace;'
        f'font-size:14px;font-weight:600;border:1px solid rgba(0,0,0,0.1);'
        f'box-shadow:0 2px 4px rgba(0,0,0,0.08);">'
        f'{hex_color}</div>'
    )


# ---------------------------------------------------------------------------
# Palette bar (horizontal row of swatches)
# ---------------------------------------------------------------------------

def palette_bar_html(hex_colors: list, height: str = "80px") -> str:
    """Render a horizontal row of color swatches."""
    n = len(hex_colors)
    if n == 0:
        return ""
    cells = []
    for i, hc in enumerate(hex_colors):
        rgb = rgb_to_rgb255(hex_to_rgb(hc))
        brightness = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
        text_color = "#FFFFFF" if brightness < 140 else "#000000"
        radius = ""
        if i == 0:
            radius = "border-radius:10px 0 0 10px;"
        elif i == n - 1:
            radius = "border-radius:0 10px 10px 0;"
        cells.append(
            f'<div style="flex:1;background:{hc};height:{height};'
            f'display:flex;align-items:center;justify-content:center;'
            f'color:{text_color};font-family:monospace;font-size:13px;'
            f'font-weight:600;{radius}">{hc}</div>'
        )
    return (
        f'<div style="display:flex;width:100%;border-radius:10px;'
        f'overflow:hidden;border:1px solid rgba(0,0,0,0.1);'
        f'box-shadow:0 2px 8px rgba(0,0,0,0.10);">{"".join(cells)}</div>'
    )


# ---------------------------------------------------------------------------
# Comparison card (original → corrected with arrow and ΔE)
# ---------------------------------------------------------------------------

def comparison_card_html(
    original_hex: str,
    corrected_hex: str,
    delta_e_val: float,
    role: str = "",
    index: int = 0,
) -> str:
    """
    Render a comparison card showing original → corrected color with ΔE.
    """
    orig_rgb = rgb_to_rgb255(hex_to_rgb(original_hex))
    corr_rgb = rgb_to_rgb255(hex_to_rgb(corrected_hex))
    orig_lch = hex_to_lch(original_hex)
    corr_lch = hex_to_lch(corrected_hex)

    def text_col(rgb_tuple):
        b = 0.299 * rgb_tuple[0] + 0.587 * rgb_tuple[1] + 0.114 * rgb_tuple[2]
        return "#FFFFFF" if b < 140 else "#000000"

    orig_tc = text_col(orig_rgb)
    corr_tc = text_col(corr_rgb)

    # ΔE badge color
    if delta_e_val <= 3:
        de_badge = "#22c55e"  # green
    elif delta_e_val <= 7:
        de_badge = "#f59e0b"  # amber
    else:
        de_badge = "#ef4444"  # red

    role_badge = (
        f'<span style="background:rgba(0,0,0,0.15);padding:2px 8px;'
        f'border-radius:4px;font-size:11px;text-transform:uppercase;'
        f'letter-spacing:1px;">{role}</span>'
        if role else ""
    )

    return f"""
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:12px;
                padding:12px;background:#f8f9fa;border-radius:12px;
                border:1px solid #e9ecef;">
        <div style="text-align:center;min-width:40px;">
            <span style="font-weight:700;font-size:16px;color:#495057;">
                {index + 1}
            </span>
        </div>
        <div style="flex:1;">
            <div style="display:flex;align-items:center;gap:8px;">
                <!-- Original swatch -->
                <div style="background:{original_hex};width:100px;height:60px;
                            border-radius:8px;display:flex;align-items:center;
                            justify-content:center;color:{orig_tc};
                            font-family:monospace;font-size:12px;font-weight:600;
                            border:1px solid rgba(0,0,0,0.1);">
                    {original_hex}
                </div>

                <!-- Arrow -->
                <div style="font-size:24px;color:#6c757d;">→</div>

                <!-- Corrected swatch -->
                <div style="background:{corrected_hex};width:100px;height:60px;
                            border-radius:8px;display:flex;align-items:center;
                            justify-content:center;color:{corr_tc};
                            font-family:monospace;font-size:12px;font-weight:600;
                            border:1px solid rgba(0,0,0,0.1);">
                    {corrected_hex}
                </div>

                <!-- ΔE badge -->
                <div style="background:{de_badge};color:#fff;padding:4px 10px;
                            border-radius:6px;font-size:12px;font-weight:700;
                            font-family:monospace;min-width:70px;text-align:center;">
                    ΔE {delta_e_val:.1f}
                </div>

                <!-- Role badge -->
                {role_badge}
            </div>
            <div style="margin-top:6px;font-size:11px;color:#6c757d;
                        font-family:monospace;display:flex;gap:16px;">
                <span>RGB({orig_rgb[0]},{orig_rgb[1]},{orig_rgb[2]})
                      → ({corr_rgb[0]},{corr_rgb[1]},{corr_rgb[2]})</span>
                <span>L:{orig_lch[0]:.0f}→{corr_lch[0]:.0f}
                      C:{orig_lch[1]:.0f}→{corr_lch[1]:.0f}
                      H:{orig_lch[2]:.0f}→{corr_lch[2]:.0f}</span>
            </div>
        </div>
    </div>
    """


# ---------------------------------------------------------------------------
# Score display
# ---------------------------------------------------------------------------

def score_gauge_html(label: str, value: float, max_val: float = 100.0) -> str:
    """Render a horizontal progress-bar style score gauge."""
    pct = min(100, max(0, value / max_val * 100))
    if pct >= 70:
        bar_color = "#22c55e"
    elif pct >= 40:
        bar_color = "#f59e0b"
    else:
        bar_color = "#ef4444"

    return f"""
    <div style="margin-bottom:8px;">
        <div style="display:flex;justify-content:space-between;
                    font-size:13px;margin-bottom:3px;">
            <span style="font-weight:600;color:#495057;">{label}</span>
            <span style="font-weight:700;color:{bar_color};">{value:.0f}</span>
        </div>
        <div style="background:#e9ecef;border-radius:6px;height:8px;
                    overflow:hidden;">
            <div style="background:{bar_color};width:{pct}%;height:100%;
                        border-radius:6px;transition:width 0.5s;"></div>
        </div>
    </div>
    """


def score_panel_html(scores: dict, title: str = "Palette Score") -> str:
    """Render a full score panel with all sub-scores."""
    gauges = ""
    for key in ["harmony", "chroma", "lightness", "contrast"]:
        gauges += score_gauge_html(key.capitalize(), scores[key])

    overall = scores["overall"]
    if overall >= 70:
        overall_color = "#22c55e"
    elif overall >= 40:
        overall_color = "#f59e0b"
    else:
        overall_color = "#ef4444"

    return f"""
    <div style="padding:16px;background:#f8f9fa;border-radius:12px;
                border:1px solid #e9ecef;">
        <div style="text-align:center;margin-bottom:12px;">
            <div style="font-size:13px;color:#6c757d;font-weight:600;
                        text-transform:uppercase;letter-spacing:1px;">
                {title}
            </div>
            <div style="font-size:48px;font-weight:800;color:{overall_color};
                        line-height:1.1;">{overall:.0f}</div>
            <div style="font-size:12px;color:#adb5bd;">out of 100</div>
        </div>
        {gauges}
    </div>
    """


# ---------------------------------------------------------------------------
# Export formatters
# ---------------------------------------------------------------------------

def export_hex_list(hex_colors: list) -> str:
    """Plain HEX list, one per line."""
    return "\n".join(hex_colors)


def export_json(hex_colors: list) -> str:
    """JSON array of HEX colors."""
    import json
    return json.dumps({"colors": hex_colors}, indent=2)


def export_css_variables(hex_colors: list) -> str:
    """CSS custom properties."""
    lines = [":root {"]
    names = ["primary", "secondary", "accent", "highlight", "dark",
             "light", "muted", "vivid"]
    for i, hc in enumerate(hex_colors):
        name = names[i] if i < len(names) else f"color-{i+1}"
        lines.append(f"  --color-{name}: {hc};")
    lines.append("}")
    return "\n".join(lines)


def export_tailwind_config(hex_colors: list) -> str:
    """Tailwind CSS config snippet."""
    names = ["primary", "secondary", "accent", "highlight", "dark",
             "light", "muted", "vivid"]
    entries = []
    for i, hc in enumerate(hex_colors):
        name = names[i] if i < len(names) else f"color{i+1}"
        entries.append(f'        "{name}": "{hc}"')
    colors_block = ",\n".join(entries)
    return f"""module.exports = {{
  theme: {{
    extend: {{
      colors: {{
{colors_block}
      }}
    }}
  }}
}}"""
