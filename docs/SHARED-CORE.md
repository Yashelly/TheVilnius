# One engine for Vilnius and other cities

[Tyaicoon](https://github.com/shalenchanka/Tyaicoon) owns the browser engine, shared scene builders, traffic, timetable simulation and related tests. Vilnius provides the local landmark catalogue, service adapters and site integrations. Setup creates relative links locally. Git tracks the pin and list of required paths. Follow a link such as `game/src/camera-rig.js` or `harness/traffic_network.py` to edit its single source. The local [settings](../game/src/city-settings.js) supply the city name, review walk and consent hook.

## Test the combined branches

Use fresh checkouts of `codex/ship-vilnius` and the engine's `codex/ship-viewer` side by side.
On a filesystem with symlink support, run this from TheVilnius.

```sh
python3 scripts/tyaicoon.py --dev --source ../Tyaicoon
```

This links the extra viewer modules and their Python dependencies for local builds.
The published pin stays unchanged. Use a separate checkout to test the pinned engine.
The additional city adapters retain the Vilnius inventory, advertising and landmark recipes.
Shared paths still require explicit review in the two link lists in `.gitignore`.
Regenerate the scene with the paired generator to see recent apartments and courtyard paths.
The WebGPU traffic comparison runs separately from the main viewer.

## Connect a checkout

On macOS or Linux place the repositories side by side and run `python3 scripts/tyaicoon.py`. Alternatively use `--source /path/to/Tyaicoon`. The ignored `.tyaicoon` link points at that checkout. Its revision must match [tyaicoon.lock](../tyaicoon.lock). The script never switches branches, stashes edits or resets your shared work.

For a clean, independent CI build use `python3 scripts/tyaicoon.py --fetch`. It fetches the exact commit into an empty location, verifies source paths and stops on a version mismatch. There is no network dependency during play. The game and local data stay in this project. The website contains compiled assets only.

Use the normal setup for dependencies. The Vilnius CLI accepts its original commands and the `municipal` prefix. Run `./city core --help` to reach the upstream CLI, including `research`, `survey` and `lidar`. Core commands resolve paths in Tyaicoon. Use absolute paths to a separate study, never place city data inside the public checkout. Use `./city build town-hall` for the local 27-stage pipeline. It still supplies the Vilnius-specific terrain, registries, cache, landmark recipes and municipal atlas.

The [adapter list](../scripts/city-adapters.txt) records paths where the local and public Python implementations still differ, including source ingestion, the 27-stage orchestration, landmark registration and municipal packaging. Check both behaviours before moving another path into the core. The setup check refuses a second implementation at a shared path. Add an exception only for a documented local requirement.

## Resume the city study

Use one [work log](https://github.com/shalenchanka/Tyaicoon/blob/main/docs/TRACKING.md) outside both repositories. Use an absolute path because `core` resolves paths from Tyaicoon. On a new machine initialise the study once with `./city core track "$STUDY" --init Vilnius`.

```sh
STUDY="$HOME/Library/Application Support/Vilnius Tycoon/studies/vilnius"
./city core track "$STUDY"
```

Read the evidence, check the deployed and working revisions, then add notes with `--next` or a scoped backlog task with `--label`. For a new district you can inspect opening subjects with `./city core intro "$PWD/generated/town-hall/scene.json" --list`. The [authoring commands](https://github.com/shalenchanka/Tyaicoon/blob/main/docs/PRESENTATION.md) provide drafts. Keep the approved municipal board in `configs/openings.json` and the local credits in `configs/vilnius-credits.json`. Check the actual city before changing the opening.

## Make a change once

1. Check both worktrees. If the feature is missing, follow [the upstream agent instructions](https://github.com/shalenchanka/Tyaicoon/blob/main/AGENTS.md#when-a-module-is-missing). Change reusable code in Tyaicoon, add a small fictional fixture and connect it to the ordinary commands and the game. Keep local measurements and site code here.
2. While testing local edits, run `python3 scripts/tyaicoon.py --dev`. The linked modules use those edits immediately. If a new shared module is required, add its exact path between the Tyaicoon markers in `.gitignore`, for example `/game/src/example.js`, then run setup again. The same list keeps generated links out of Git. Avoid switching a linked worktree back to an older branch that tracks these paths as ordinary files.
3. Run the upstream tests and both offline examples. Run the checks below here. Inspect a landmark, its neighbours, normal roofs, the camera, transport and credits. Record absent data and skipped tests.
4. Once the upstream change is reviewed and published, run `python3 scripts/tyaicoon.py --pin` from Vilnius. It requires a clean Tyaicoon checkout at the public main revision. Review the pin and city-specific changes together. The public source snapshot has no production deployment job. Updating Tyaicoon alone never publishes the Vilnius website.

```sh
npm --prefix game test
npm --prefix game run build
NODE_OPTIONS="--preserve-symlinks --preserve-symlinks-main" .venv/bin/python -m unittest discover -s tests
./city build town-hall --offline --tiles
./city build town-hall --offline --tiles
./city build st-anne --offline --tiles
./city preview town-hall-tiles
```

An offline build uses the external Vilnius cache. Compare the scene hashes after a warm build. Tile reports also contain measured build times, which vary. Use `./city camera-path town-hall-tiles --out output/cameras --query ground=1` when no near-ground imagery is staged. The CLI and npm scripts preserve symlink paths so Vite and Node resolve the city's own settings, local addresses and dependencies. For standalone Node tools use `node --preserve-symlinks --preserve-symlinks-main`.
