"""
ui_components.py
----------------
Streamlit UI components for the single-page palette editor.

Provides functions to render color cards, suggestion panels, the palette row,
export panels, and score gauges -- all via HTML/CSS injected through
st.markdown(unsafe_allow_html=True).
"""

import json
from color_math import hex_to_rgb, rgb_to_rgb255, hex_to_lch, text_color_for


# ---------------------------------------------------------------------------
# Global custom CSS
# ---------------------------------------------------------------------------

GLOBAL_CSS = """
<style>
    /* Page layout */
    .block-container { max-width: 1200px; padding-top: 2rem; }
    section[data-testid="stSidebar"] { min-width: 280px; }

    /* Hide default Streamlit header padding */
    header[data-testid="stHeader"] { background: transparent; }

    /* Card base */
    .pf-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        box-shadow: 0 1px 4px rgba(0,0,0,0.06);
        padding: 0;
        overflow: hidden;
        transition: box-shadow 0.2s;
    }
    .pf-card:hover { box-shadow: 0 4px 16px rgba(0,0,0,0.10); }

    /* Suggestion panel */
    .pf-suggestion {
        background: #f8fafc;
        border-radius: 12px;
        padding: 14px;
        margin-top: 8px;
    }
    .pf-suggestion-good {
        border: 1.5px solid #86efac;
    }
    .pf-suggestion-minor {
        border: 1.5px solid #e2e8f0;
    }
    .pf-suggestion-adjusted {
        border: 1.5px solid #fcd34d;
    }
    .pf-tag {
        display: inline-block;
        font-size: 12px;
        color: #334155;
        line-height: 1.6;
    }
    .pf-palette-strip {
        display: flex;
        border-radius: 10px;
        overflow: hidden;
        height: 48px;
        border: 1px solid rgba(0,0,0,0.08);
    }
    .pf-palette-strip div {
        flex: 1;
    }

    /* Action button row */
    .pf-actions {
        display: flex;
        gap: 6px;
        justify-content: center;
        padding: 6px 0;
    }
    .pf-actions span {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 28px; height: 28px;
        border-radius: 6px;
        font-size: 14px;
        cursor: pointer;
        background: #f1f5f9;
        border: 1px solid #e2e8f0;
        transition: background 0.15s;
    }
    .pf-actions span:hover { background: #e2e8f0; }

    /* Score gauge */
    .pf-gauge-track {
        background: #e9ecef;
        border-radius: 6px;
        height: 8px;
        overflow: hidden;
    }
    .pf-gauge-fill {
        height: 100%;
        border-radius: 6px;
        transition: width 0.5s;
    }

    /* Export block */
    .pf-export-block {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        padding: 12px 16px;
        font-family: monospace;
        font-size: 12px;
        white-space: pre-wrap;
        word-break: break-all;
        max-height: 240px;
        overflow-y: auto;
    }

    /* Top bar */
    .pf-topbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 24px;
    }
    .pf-topbar h1 {
        margin: 0;
        font-size: 28px;
        font-weight: 800;
        color: #1e293b;
    }
</style>
"""


# ---------------------------------------------------------------------------
# Color card HTML
# ---------------------------------------------------------------------------

def color_card_html(hex_color: str, index: int) -> str:
    """
    Render a color card with a large color preview block (no text).
    """
    return f"""
    <div class="pf-card" style="min-width:140px;">
        <div style="background:{hex_color};height:120px;border-radius:14px 14px 0 0;">
        </div>
    </div>
    """


# ---------------------------------------------------------------------------
# Suggestion panel HTML
# ---------------------------------------------------------------------------

def suggestion_panel_html(
    original_hex: str,
    corrected_hex: str,
    delta_e_val: float,
    delta_e_label: str,
    tags: list,
) -> str:
    """
    Render a clean suggestion panel with swatches, friendly tags, and
    a human-readable change label.  No raw technical values exposed.
    """
    orig_tc = text_color_for(original_hex)
    corr_tc = text_color_for(corrected_hex)
    no_change = original_hex.upper() == corrected_hex.upper()

    # Border style based on change size
    if delta_e_val < 1:
        border_cls = "pf-suggestion-good"
    elif delta_e_val < 3:
        border_cls = "pf-suggestion-minor"
    else:
        border_cls = "pf-suggestion-adjusted"

    # Tags HTML
    tags_html = "\n".join(
        f'<div class="pf-tag">&#10004; {t}</div>' for t in tags
    )

    # "Already looks good" shortcut
    if no_change:
        return f"""
        <div class="pf-suggestion {border_cls}">
            <div style="text-align:center;padding:4px 0;font-size:13px;
                        color:#16a34a;font-weight:600;">
                &#10003; Already looks good
            </div>
        </div>"""

    return f"""
    <div class="pf-suggestion {border_cls}">
        <div style="display:flex;gap:8px;align-items:stretch;">
            <div style="flex:1;text-align:center;">
                <div style="font-size:10px;text-transform:uppercase;letter-spacing:0.5px;
                            color:#94a3b8;font-weight:600;margin-bottom:4px;">Current</div>
                <div style="background:{original_hex};height:40px;border-radius:8px;
                            display:flex;align-items:center;justify-content:center;
                            border:1px solid rgba(0,0,0,0.08);">
                    <span style="color:{orig_tc};font-family:monospace;font-size:11px;
                                 font-weight:600;">{original_hex}</span>
                </div>
            </div>
            <div style="display:flex;align-items:center;padding-top:16px;
                        color:#94a3b8;font-size:16px;">&#8594;</div>
            <div style="flex:1;text-align:center;">
                <div style="font-size:10px;text-transform:uppercase;letter-spacing:0.5px;
                            color:#94a3b8;font-weight:600;margin-bottom:4px;">Suggested</div>
                <div style="background:{corrected_hex};height:40px;border-radius:8px;
                            display:flex;align-items:center;justify-content:center;
                            border:1px solid rgba(0,0,0,0.08);">
                    <span style="color:{corr_tc};font-family:monospace;font-size:11px;
                                 font-weight:600;">{corrected_hex}</span>
                </div>
            </div>
        </div>
        <div style="margin-top:8px;">
            {tags_html}
        </div>
        <div style="margin-top:4px;font-size:11px;color:#94a3b8;font-style:italic;">
            {delta_e_label}
        </div>
    </div>
    """


def palette_strip_html(hex_colors: list) -> str:
    """Render a horizontal strip of color swatches for before/after preview."""
    cells = "".join(
        f'<div style="background:{hc};"></div>' for hc in hex_colors
    )
    return f'<div class="pf-palette-strip">{cells}</div>'


# ---------------------------------------------------------------------------
# Score gauge
# ---------------------------------------------------------------------------

def score_gauge_html(label: str, value: float) -> str:
    pct = min(100, max(0, value))
    color = "#16a34a" if pct >= 70 else ("#d97706" if pct >= 40 else "#dc2626")
    return f"""
    <div style="margin-bottom:6px;">
        <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:2px;">
            <span style="font-weight:600;color:#475569;">{label}</span>
            <span style="font-weight:700;color:{color};">{value:.0f}</span>
        </div>
        <div class="pf-gauge-track">
            <div class="pf-gauge-fill" style="background:{color};width:{pct}%;"></div>
        </div>
    </div>
    """


def score_panel_html(scores: dict, title: str = "Score") -> str:
    gauges = "".join(score_gauge_html(k.capitalize(), scores[k])
                     for k in ["harmony", "chroma", "lightness", "contrast"])
    overall = scores["overall"]
    color = "#16a34a" if overall >= 70 else ("#d97706" if overall >= 40 else "#dc2626")
    return f"""
    <div style="padding:14px;background:#f8fafc;border-radius:12px;border:1px solid #e2e8f0;">
        <div style="text-align:center;margin-bottom:10px;">
            <div style="font-size:11px;color:#94a3b8;font-weight:600;
                        text-transform:uppercase;letter-spacing:1px;">{title}</div>
            <div style="font-size:42px;font-weight:800;color:{color};line-height:1.1;">
                {overall:.0f}
            </div>
            <div style="font-size:11px;color:#cbd5e1;">out of 100</div>
        </div>
        {gauges}
    </div>
    """


# ---------------------------------------------------------------------------
# Export formatters
# ---------------------------------------------------------------------------

def export_hex_list(hex_colors: list) -> str:
    return "\n".join(hex_colors)


def export_json(hex_colors: list) -> str:
    return json.dumps({"colors": hex_colors}, indent=2)


def export_css_variables(hex_colors: list) -> str:
    names = ["primary", "secondary", "accent", "highlight", "dark", "light", "muted", "vivid"]
    lines = [":root {"]
    for i, hc in enumerate(hex_colors):
        name = names[i] if i < len(names) else f"color-{i+1}"
        lines.append(f"  --color-{name}: {hc};")
    lines.append("}")
    return "\n".join(lines)


def export_tailwind_config(hex_colors: list) -> str:
    names = ["primary", "secondary", "accent", "highlight", "dark", "light", "muted", "vivid"]
    entries = []
    for i, hc in enumerate(hex_colors):
        name = names[i] if i < len(names) else f"color{i+1}"
        entries.append(f'        "{name}": "{hc}"')
    block = ",\n".join(entries)
    return f"""module.exports = {{
  theme: {{
    extend: {{
      colors: {{
{block}
      }}
    }}
  }}
}}"""
