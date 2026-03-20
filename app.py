"""
app.py
------
Color Palette Fixer -- Single-Page Palette Editor

A beginner-friendly workspace where users add colors, click
**Improve Colors**, and instantly see clean before/after suggestions
with human-readable tags.

Run with:
    streamlit run app.py
"""

import json
import streamlit as st
import numpy as np

from color_math import (
    hex_to_rgb, hex_to_lch, rgb_to_rgb255, text_color_for,
    contrast_ratio, contrast_ratio_hex,
)
from palette_logic import (
    optimize_palette, detect_role, score_palette, ROLE_OPTIONS,
)
from ui_components import (
    GLOBAL_CSS,
    color_card_html,
    suggestion_panel_html,
    palette_strip_html,
    score_panel_html,
    export_hex_list,
    export_json,
    export_css_variables,
    export_tailwind_config,
)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Color Palette Fixer",
    page_icon="🎨",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(GLOBAL_CSS, unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------------------------

DEFAULT_COLORS = [
    {"hex": "#3A86FF", "role": "Hero"},
    {"hex": "#FF006E", "role": "Accent"},
    {"hex": "#FB5607", "role": "Accent"},
    {"hex": "#FFBE0B", "role": "Hero"},
]

if "palette" not in st.session_state:
    st.session_state.palette = [dict(c) for c in DEFAULT_COLORS]
if "analysis_complete" not in st.session_state:
    st.session_state.analysis_complete = False
if "suggestions" not in st.session_state:
    st.session_state.suggestions = []


def _invalidate_analysis():
    """Mark previous analysis as stale so suggestions are hidden."""
    st.session_state.analysis_complete = False
    st.session_state.suggestions = []


def _normalize_hex(hex_str: str) -> str:
    """Add '#' prefix and uppercase."""
    hex_str = hex_str.strip().upper()
    if not hex_str.startswith("#"):
        hex_str = "#" + hex_str
    return hex_str


def _is_valid_hex(hex_str: str) -> bool:
    """Return True if hex_str is a valid 6-digit HEX color."""
    h = hex_str.replace("#", "")
    return len(h) == 6 and all(c in "0123456789ABCDEFabcdef" for c in h)


def _sync_palette():
    """Read color pickers, HEX text inputs, and role selectors back
    into session state.  HEX text input takes priority over color
    picker when the text field was edited (length == 7 and valid).

    If any value changed the previous analysis is invalidated.
    """
    changed = False
    for i in range(len(st.session_state.palette)):
        current_hex = st.session_state.palette[i]["hex"]
        pk = f"cp_{i}"
        hk = f"hex_{i}"
        rk = f"role_{i}"

        # --- HEX text input has priority (user typed a value) ---
        if hk in st.session_state:
            raw = st.session_state[hk]
            normed = _normalize_hex(raw)
            if _is_valid_hex(normed) and normed != current_hex:
                st.session_state.palette[i]["hex"] = normed
                changed = True
                current_hex = normed

        # --- Color picker (only apply if text input did NOT change) ---
        if pk in st.session_state:
            picker_hex = st.session_state[pk].upper()
            if picker_hex != current_hex:
                st.session_state.palette[i]["hex"] = picker_hex
                changed = True

        # --- Role ---
        if rk in st.session_state:
            new_role = st.session_state[rk]
            if new_role != st.session_state.palette[i]["role"]:
                st.session_state.palette[i]["role"] = new_role
                changed = True
    if changed:
        _invalidate_analysis()


_sync_palette()

# ---------------------------------------------------------------------------
# Sidebar -- Advanced Settings (hidden by default)
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("### Settings")

    with st.expander("Advanced Settings", expanded=False):
        harmony_strength = st.slider(
            "Harmony strength", 0.0, 1.0, 0.3, 0.05,
        )
        saturation_strength = st.slider(
            "Saturation adjustment", 0.0, 1.0, 0.4, 0.05,
        )
        lightness_strength = st.slider(
            "Lightness balancing", 0.0, 1.0, 0.4, 0.05,
        )
        contrast_strength = st.slider(
            "Contrast improvement", 0.0, 1.0, 0.3, 0.05,
        )
        max_delta_e = st.slider(
            "Max change per color", 1.0, 12.0, 6.0, 0.5,
        )
        min_contrast = st.slider(
            "Min contrast ratio", 1.5, 7.0, 3.0, 0.5,
        )

# ---------------------------------------------------------------------------
# Top bar: Brand Colors + Import / Clear / Add / Improve
# ---------------------------------------------------------------------------

top_left, top_right = st.columns([3, 2])

with top_left:
    st.markdown(
        '<h1 style="margin:0;font-size:28px;font-weight:800;color:#1e293b;">'
        'Brand Colors</h1>',
        unsafe_allow_html=True,
    )

with top_right:
    btn_cols = st.columns([1, 1, 1, 1])

    with btn_cols[0]:
        import_clicked = st.button("Import Palette", use_container_width=True)

    with btn_cols[1]:
        clear_clicked = st.button("Clear Palette", use_container_width=True)

    with btn_cols[2]:
        add_clicked = st.button("+ Add Color", use_container_width=True)

    with btn_cols[3]:
        palette = st.session_state.palette
        can_fix = len(palette) >= 3
        fix_clicked = st.button(
            "Improve Colors",
            use_container_width=True,
            type="primary",
            disabled=not can_fix,
        )

# --- Handle Import (popover-style with expander) ---
if import_clicked:
    st.session_state["show_import"] = True

if st.session_state.get("show_import", False):
    with st.expander("Import Palette", expanded=True):
        import_mode = st.radio(
            "Import method", ["Paste HEX codes", "Upload JSON"], horizontal=True,
            label_visibility="collapsed",
        )
        if import_mode == "Paste HEX codes":
            hex_text = st.text_area(
                "Paste HEX codes (one per line)",
                value="#3A86FF\n#FF006E\n#FB5607\n#FFBE0B",
                height=120,
            )
            if st.button("Apply import", key="apply_hex_import"):
                new_palette = []
                for line in hex_text.strip().splitlines():
                    token = line.strip().strip(",").strip("\"'")
                    if not token:
                        continue
                    if not token.startswith("#"):
                        token = "#" + token
                    token = token.upper()
                    if len(token) == 7:
                        try:
                            int(token[1:], 16)
                            lch = hex_to_lch(token)
                            new_palette.append({
                                "hex": token,
                                "role": detect_role(lch),
                            })
                        except ValueError:
                            pass
                if new_palette:
                    st.session_state.palette = new_palette
                    st.session_state["show_import"] = False
                    _invalidate_analysis()
                    st.rerun()
        else:
            uploaded = st.file_uploader("Upload JSON", type=["json"], key="json_upload")
            if uploaded is not None:
                try:
                    data = json.load(uploaded)
                    colors = data if isinstance(data, list) else data.get("colors", [])
                    new_palette = []
                    for c in colors:
                        c = c.strip().upper()
                        if not c.startswith("#"):
                            c = "#" + c
                        lch = hex_to_lch(c)
                        new_palette.append({"hex": c, "role": detect_role(lch)})
                    if new_palette:
                        st.session_state.palette = new_palette
                        st.session_state["show_import"] = False
                        _invalidate_analysis()
                        st.rerun()
                except Exception as e:
                    st.error(f"JSON parse error: {e}")

# --- Handle Clear ---
if clear_clicked:
    st.session_state.palette = [{"hex": "#888888", "role": "Hero"}]
    _invalidate_analysis()
    st.rerun()

# --- Handle Add Color ---
if add_clicked:
    st.session_state.palette.append({"hex": "#888888", "role": "Neutral"})
    _invalidate_analysis()
    st.rerun()

# --- Handle Improve Colors ---
if fix_clicked and can_fix:
    hex_list = [c["hex"] for c in palette]
    role_list = [c["role"] for c in palette]
    st.session_state.suggestions = optimize_palette(
        hex_list,
        role_list,
        harmony_strength=harmony_strength,
        saturation_strength=saturation_strength,
        lightness_strength=lightness_strength,
        max_delta_e=max_delta_e,
        contrast_strength=contrast_strength,
        min_contrast=min_contrast,
    )
    st.session_state.analysis_complete = True
    st.rerun()

# Convenience aliases
palette = st.session_state.palette
analysis_done = st.session_state.analysis_complete
suggestions = st.session_state.suggestions

# ---------------------------------------------------------------------------
# Before vs After palette preview (only after analysis)
# ---------------------------------------------------------------------------

if analysis_done and suggestions:
    st.markdown("---")
    st.markdown("### Before vs After")

    ba_left, ba_arrow, ba_right = st.columns([5, 1, 5])
    with ba_left:
        st.caption("Before")
        st.markdown(
            palette_strip_html([s["original_hex"] for s in suggestions]),
            unsafe_allow_html=True,
        )
    with ba_arrow:
        st.markdown(
            '<div style="display:flex;align-items:center;justify-content:center;'
            'height:80px;color:#94a3b8;font-size:24px;">&#8594;</div>',
            unsafe_allow_html=True,
        )
    with ba_right:
        st.caption("After")
        st.markdown(
            palette_strip_html([s["corrected_hex"] for s in suggestions]),
            unsafe_allow_html=True,
        )

    # --- Apply All Suggestions button ---
    any_changed = any(
        s["original_hex"].upper() != s["corrected_hex"].upper()
        for s in suggestions
    )
    if any_changed:
        if st.button("Apply All Suggestions", type="primary", use_container_width=True):
            for i, s in enumerate(suggestions):
                st.session_state.palette[i]["hex"] = s["corrected_hex"]
            st.session_state.analysis_complete = False
            st.rerun()

# ---------------------------------------------------------------------------
# Palette cards row
# ---------------------------------------------------------------------------

st.markdown("")

n = len(palette)
cols = st.columns(min(n, 6) if n <= 6 else n)

for i in range(n):
    with cols[i] if i < len(cols) else cols[i % len(cols)]:
        entry = palette[i]
        hex_val = entry["hex"]

        # --- Color preview block (no text) ---
        st.markdown(color_card_html(hex_val, i), unsafe_allow_html=True)

        # --- Color picker (small square) + HEX input side by side ---
        pick_col, hex_col = st.columns([1, 3])
        with pick_col:
            st.color_picker(
                f"c{i}", value=hex_val.lower(),
                key=f"cp_{i}",
                label_visibility="collapsed",
            )
        with hex_col:
            st.text_input(
                f"hex{i}",
                value=hex_val,
                key=f"hex_{i}",
                max_chars=7,
                label_visibility="collapsed",
            )

        # --- Action buttons: Duplicate / Delete ---
        act_cols = st.columns(2)
        with act_cols[0]:
            if st.button("Duplicate", key=f"dup_{i}", use_container_width=True):
                st.session_state.palette.insert(i + 1, dict(entry))
                _invalidate_analysis()
                st.rerun()
        with act_cols[1]:
            if len(palette) > 1:
                if st.button("Delete", key=f"del_{i}", use_container_width=True):
                    st.session_state.palette.pop(i)
                    _invalidate_analysis()
                    st.rerun()

        # --- Role selector ---
        current_role = entry["role"]
        role_idx = ROLE_OPTIONS.index(current_role) if current_role in ROLE_OPTIONS else 0
        st.selectbox(
            f"Role", ROLE_OPTIONS,
            index=role_idx,
            key=f"role_{i}",
            label_visibility="collapsed",
        )

        # --- Suggestion panel (only after analysis) ---
        if analysis_done and i < len(suggestions):
            sug = suggestions[i]
            st.markdown(
                suggestion_panel_html(
                    original_hex=sug["original_hex"],
                    corrected_hex=sug["corrected_hex"],
                    delta_e_val=sug["delta_e"],
                    delta_e_label=sug["delta_e_label"],
                    tags=sug["tags"],
                ),
                unsafe_allow_html=True,
            )

            # Apply single suggestion (does NOT clear other suggestions)
            if sug["original_hex"].upper() != sug["corrected_hex"].upper():
                if st.button(
                    "Apply suggestion",
                    key=f"apply_{i}",
                    use_container_width=True,
                ):
                    st.session_state.palette[i]["hex"] = sug["corrected_hex"]
                    st.rerun()

            # Expandable technical details
            with st.expander("Show details", expanded=False):
                st.markdown(f"**Original:** `{sug['original_hex']}`")
                st.markdown(f"**Suggested:** `{sug['corrected_hex']}`")
                st.markdown(f"**Delta-E:** `{sug['delta_e']:.2f}`")
                st.markdown(f"**Role:** `{sug['role']}`")

# ---------------------------------------------------------------------------
# Prompt message (before analysis)
# ---------------------------------------------------------------------------

if not analysis_done:
    st.markdown("---")
    if len(palette) < 3:
        st.info(
            "Add at least **3 colors** to analyze palette harmony. "
            "Then click **Improve Colors** to generate suggestions."
        )
    else:
        st.info(
            "Select or edit your colors above, then click **Improve Colors** "
            "to analyze the full palette and generate suggestions."
        )

# ---------------------------------------------------------------------------
# Scores (only after analysis)
# ---------------------------------------------------------------------------

if analysis_done and suggestions:
    st.markdown("---")
    st.markdown("### Palette Score")

    orig_lch = np.array([hex_to_lch(c["hex"]) for c in palette])
    corr_lch = np.array([s["corrected_lch"] for s in suggestions])

    score_before = score_palette(orig_lch)
    score_after = score_palette(corr_lch)

    sc1, sc2 = st.columns(2)
    with sc1:
        st.markdown(score_panel_html(score_before, "Current"), unsafe_allow_html=True)
    with sc2:
        st.markdown(score_panel_html(score_after, "After Fix"), unsafe_allow_html=True)

    improvement = score_after["overall"] - score_before["overall"]
    if improvement > 0.5:
        st.success(f"Score would improve by **+{improvement:.1f}** points after applying all suggestions.")
    elif improvement < -0.5:
        st.info(f"Score change: {improvement:.1f} (trade-offs for specific metrics).")

# ---------------------------------------------------------------------------
# Contrast matrix (only after analysis)
# ---------------------------------------------------------------------------

def _render_contrast_table(hex_colors: list):
    """Render an NxN WCAG contrast ratio table as HTML."""
    cn = len(hex_colors)
    rgbs = [hex_to_rgb(h) for h in hex_colors]
    html = '<table style="border-collapse:separate;border-spacing:3px;width:100%;font-family:monospace;font-size:12px;">'
    html += "<tr><td></td>"
    for hc in hex_colors:
        tc = text_color_for(hc)
        html += (
            f'<td style="background:{hc};color:{tc};padding:6px 4px;'
            f'border-radius:6px;text-align:center;font-weight:600;font-size:10px;">'
            f'{hc}</td>'
        )
    html += "</tr>"
    for i in range(cn):
        tc = text_color_for(hex_colors[i])
        html += (
            f'<tr><td style="background:{hex_colors[i]};color:{tc};'
            f'padding:6px 4px;font-weight:600;border-radius:6px;'
            f'text-align:center;font-size:10px;">{hex_colors[i]}</td>'
        )
        for j in range(cn):
            if i == j:
                html += '<td style="padding:6px;text-align:center;color:#cbd5e1;font-size:11px;">-</td>'
            else:
                val = contrast_ratio(rgbs[i], rgbs[j])
                if val >= 7:
                    bg, fc = "#dcfce7", "#166534"
                elif val >= 4.5:
                    bg, fc = "#dbeafe", "#1e40af"
                elif val >= 3:
                    bg, fc = "#fef9c3", "#854d0e"
                else:
                    bg, fc = "#fee2e2", "#991b1b"
                html += (
                    f'<td style="background:{bg};color:{fc};padding:6px 4px;'
                    f'text-align:center;font-weight:600;border-radius:6px;font-size:11px;">'
                    f'{val:.1f}:1</td>'
                )
        html += "</tr>"
    html += "</table>"
    st.markdown(html, unsafe_allow_html=True)


if analysis_done and suggestions:
    with st.expander("Contrast Matrix", expanded=False):
        cm_c1, cm_c2 = st.columns(2)
        with cm_c1:
            st.caption("Current palette")
            _render_contrast_table([c["hex"] for c in palette])
        with cm_c2:
            st.caption("After applying all suggestions")
            _render_contrast_table([s["corrected_hex"] for s in suggestions])

# ---------------------------------------------------------------------------
# Export (only after analysis)
# ---------------------------------------------------------------------------

if analysis_done and suggestions:
    with st.expander("Export Palette", expanded=False):
        corrected_hex_list = [s["corrected_hex"] for s in suggestions]
        current_hex_list = [c["hex"] for c in palette]

        exp_which = st.radio(
            "Export which palette?",
            ["Current (as-is)", "Suggested (after fix)"],
            horizontal=True,
            label_visibility="collapsed",
        )
        export_colors = current_hex_list if "Current" in exp_which else corrected_hex_list

        ec1, ec2, ec3, ec4 = st.columns(4)
        with ec1:
            st.markdown("**HEX**")
            st.code(export_hex_list(export_colors), language="text")
        with ec2:
            st.markdown("**JSON**")
            st.code(export_json(export_colors), language="json")
        with ec3:
            st.markdown("**CSS Variables**")
            st.code(export_css_variables(export_colors), language="css")
        with ec4:
            st.markdown("**Tailwind Config**")
            st.code(export_tailwind_config(export_colors), language="javascript")
