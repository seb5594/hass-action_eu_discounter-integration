# Brand assets

- `logo.png` / `logo@2x.png` - Action's official wordmark SVG, rendered at
  256 × 1347 (1x) and 512 × 2694 (2x). Source: `_source.svg`, extracted verbatim from
  the `data-testid="ActionLogo"` element on `https://www.action.com/<market>/`.
- `icon.png` / `icon@2x.png` - A square community icon using Action's brand colour
  (`#001489`) with a stylized "A" glyph. Source: `_icon_source.svg`. The wordmark cannot
  be used as a square HA tile because it would be illegible at 16-32 px.

## Re-rendering

```bash
pip install cairosvg
python3 - <<'PY'
import cairosvg
for src, dst, w, h in [
    ("_icon_source.svg", "icon.png", 256, 256),
    ("_icon_source.svg", "icon@2x.png", 512, 512),
    ("_source.svg", "logo.png", None, 256),
    ("_source.svg", "logo@2x.png", None, 512),
]:
    kw = {"url": src, "write_to": dst}
    if w: kw["output_width"] = w
    if h: kw["output_height"] = h
    cairosvg.svg2png(**kw)
PY
```

## Legal

The wordmark remains the sole property of Action; see `/DISCLAIMER.md` at the repo root.
