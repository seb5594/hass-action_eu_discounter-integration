# Brand assets

- `logo.png` and `logo@2x.png` contain the current logo at 128 and 256 pixels square.
- `icon.png` uses the 256-pixel logo. `icon@2x.png` uses the same artwork at 512 pixels square.

To update the icons when the logo changes, run the following from this directory:

```bash
cp logo@2x.png icon.png
magick logo@2x.png -filter Lanczos -resize 512x512 -define png:color-type=6 icon@2x.png
```

The Action wordmark remains the property of Action. See [the disclaimer](../../../DISCLAIMER.md).
