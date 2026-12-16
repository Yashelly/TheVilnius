# Local measured terrain normals

On December 6, 2026 the pilot configuration added a localized normal patch for Gediminas Hill.
Its WGS84 bounds are `[25.2885, 54.6858, 25.292, 54.6877]`; the 112 × 112 grid covers approximately
225 × 211 m, with a 20 m edge fade. It uses the existing Vilnius municipal lidar 2 m classified-ground
surface (LAS header date 2019-06-10). Ground gaps are interpolated, the vertical datum is unverified, and
the municipal source's redistribution terms are unverified. The derived normals supply the local slope for lighting.
The 9.6 m city elevation lattice supplies the physical ground height.

The build samples ground heights on the WGS84 patch grid, differentiates in local east/south metres, and
encodes normalized world X and Z as interleaved unsigned bytes, `component * 127.5 + 127.5`. The base64
`rg8` string is 33,452 characters. Rows run north to south, columns west to east. Reconstruct the positive
world Y as `sqrt(max(0, 1 - x*x - z*z))`. Fade against the original surface normal near the rectangle edge.
A version 1 scene stores the patch in `terrain_detail_normal`. The tiled export includes it only in render
tiles intersecting the footprint, and excludes it from the manifest. The same bytes must be decoded as
linear values. Source and coverage metadata travel with the patch.

Rebuild with `./city build pilot --offline`, `./city build vilnius --offline`, then
`./city export-tiles vilnius --out generated/vilnius-tiles --cache "$CITY_CACHE"` (omit `--cache` if using
the default external source cache) and `./city base vilnius --offline`. The game camera checks covered the two detailed city tiles and the standalone pilot scene.

The local detail also carries a 112 × 112 `terrain_detail_height` grid. Heights are signed little-endian
centimetres relative to `origin_m`, with a 20 m smooth blend into the original terrain at the footprint
edge. The same decoded sampler supplies terrain, buildings, paths and camera height; only intersecting
ground triangles are subdivided. A 5,625-point comparison on December 6, 2026 found a mean absolute
error of 0.03 m and 95th percentile of 0.113 m against bilinear samples of the cached 2 m ground grid,
before edge blending; the maximum was 1.614 m. This measures reproduction of the existing interpolated
lidar grid, not independent survey accuracy. The visible mesh samples the blended surface at a coarser
spacing than the source and steep retaining edges remain approximate.
