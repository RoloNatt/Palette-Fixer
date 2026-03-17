# 🎨 Color Palette Fixer

A Streamlit web app that subtly improves user-provided color palettes by adjusting hue, saturation, and lightness in **perceptual color space (LCH)** — keeping corrected colors **very similar** to the originals.

## Features

- **Paste HEX codes**, upload JSON, or use color pickers
- **Perceptual optimization** in CIE LCH color space
- **Harmony detection** — nudges hues toward analogous, complementary, or triadic patterns
- **Chroma normalization** — tames neon colors, boosts washed-out ones
- **Lightness balancing** — spreads colors across the lightness range by role
- **Contrast improvement** — boosts WCAG contrast ratios between color pairs
- **Delta-E constraint** — all changes bounded by CIEDE2000 perceptual distance
- **Palette scoring** — 0–100 score with sub-scores for harmony, chroma, lightness, contrast
- **Role detection** — automatic classification as background / primary / accent / text / neutral
- **Export** — HEX list, JSON, CSS variables, Tailwind config

## Algorithm

### Pipeline

```
HEX → RGB → CIE L*a*b* → LCH (Lightness, Chroma, Hue)
```

### Optimization Steps

1. **Role Detection** — Classify each color by lightness and chroma (background, primary, accent, text, neutral)
2. **Harmony Adjustment** — Find the closest harmony pattern (analogous, complementary, triadic, split-complementary, tetradic) and gently shift hues toward it (max ±10°)
3. **Chroma Normalization** — Reduce overly saturated colors (C > 80), boost washed-out ones (C < 20), pull others toward the mean
4. **Lightness Balancing** — Nudge lightness values toward role-appropriate ranges (e.g., background: L 85–95, text: L 15–30)
5. **Contrast Improvement** — Increase lightness separation between color pairs that fail the minimum WCAG contrast ratio
6. **Delta-E Enforcement** — Binary-search interpolation ensures every corrected color stays within the user-defined ΔE threshold (CIEDE2000)

### Constraints

| Parameter | Default |
|-----------|---------|
| Max hue shift | ±10° |
| Max ΔE (CIEDE2000) | 10.0 |
| Min contrast ratio | 3.0:1 |
| Chroma cap | 80 (soft) |

All thresholds are user-adjustable via sidebar sliders.

## Project Structure

```
├── app.py                  # Streamlit main application
├── color_utils.py          # HEX↔RGB↔LAB↔LCH conversions, Delta-E
├── palette_optimizer.py    # Harmony, chroma, lightness, optimization engine
├── contrast.py             # WCAG luminance, contrast ratio, improvement
├── visualization.py        # HTML swatches, comparison cards, export formatters
├── requirements.txt        # Python dependencies
└── README.md               # This file
```

## Setup

### Prerequisites

- Python 3.9+

### Installation

```bash
# Clone or download the project
cd "Palette Fixer"

# Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate   # Linux/macOS
venv\Scripts\activate      # Windows

# Install dependencies
pip install -r requirements.txt
```

### Run

```bash
streamlit run app.py
```

The app will open at `http://localhost:8501`.

## Usage

1. **Enter colors** — Paste HEX codes, upload a JSON file, or use the color pickers
2. **Adjust sliders** — Fine-tune harmony strength, saturation, lightness, contrast, and ΔE threshold in the sidebar
3. **Click "Fix Palette"** — The algorithm optimizes your palette
4. **Review results** — Compare original vs. fixed swatches, per-color ΔE, scores, and contrast matrices
5. **Export** — Copy the corrected palette as HEX, JSON, CSS variables, or Tailwind config

## Example

**Input:**
```
#3A86FF
#FF006E
#FB5607
#FFBE0B
```

**Output** (with default settings):
```
#3F87F2
#F5006A
#F2570C
#F5B70A
```

Colors remain visually similar but become more harmonious and balanced.

## Libraries

| Library | Purpose |
|---------|---------|
| [Streamlit](https://streamlit.io/) | Web UI framework |
| [colour-science](https://www.colour-science.org/) | Accurate color space conversions & Delta-E |
| [NumPy](https://numpy.org/) | Numerical operations |
| [SciPy](https://scipy.org/) | Scientific computing |
| [matplotlib](https://matplotlib.org/) | Plotting support |
| [scikit-learn](https://scikit-learn.org/) | Clustering for role detection |

## License

MIT — free for personal and commercial use.
