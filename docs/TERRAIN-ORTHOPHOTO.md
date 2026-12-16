# Local terrain colour overlay

The Gediminas Hill overlay is an adaptation of the National Land Service / SSVA ORT10LT 2024–2026 orthophoto. It is not a land-cover survey. Hand-drawn masks select the south-western and northern slopes, including pale reinforced areas, while excluding the courtyard, buildings, trees, the eastern work site and strong cast shadows. Only grayscale luminance and alpha are packaged; the game blends them into its own lit grass. Attribution, licence, extent, retrieval date, exact export URL and source SHA-256 are in `configs/terrain/overlays.json`.

The request uses EPSG:4326 for both bounding box and image, with the documented 1400 × 800 pixel dimensions. Its bbox aspect ratio is exactly 1400 / 800. A repeat request with `f=json` on 2026-12-06 returned the same extent (within floating-point rounding), dimensions and EPSG:4326. The server may update its imagery: a later download may legitimately have a different hash, and must be reviewed before replacing this snapshot. Check the returned extent again when acquiring a new snapshot.

To retrieve the original into the external source cache and check it before regenerating the derived image:

```sh
CITY_CACHE="${CITY_CACHE:-$HOME/Library/Application Support/Vilnius Tycoon/sources}"
mkdir -p "$CITY_CACHE/orthophoto"
curl --fail --location 'https://www.geoportal.lt/mapproxy/rest/services/nzt_ort10lt_2024_2026/MapServer/export?bbox=25.289%2C54.685%2C25.29425%2C54.688&bboxSR=4326&imageSR=4326&size=1400%2C800&format=png32&f=image' -o "$CITY_CACHE/orthophoto/gediminas-ort10lt-2024-2026.png"
shasum -a 256 "$CITY_CACHE/orthophoto/gediminas-ort10lt-2024-2026.png"
python3 scripts/mask-hill-ortho.py "$CITY_CACHE/orthophoto/gediminas-ort10lt-2024-2026.png"
```

The default above is the macOS cache. On other platforms set `CITY_CACHE` to the external cache directory first. Regeneration requires Pillow. Check the SHA-256 against the configuration before running the mask script and visually review the result if it differs.
