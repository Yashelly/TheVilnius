# Vilnius outdoor advertising in Unity

Open this directory as a Unity project with Unity 6.0 LTS (6000.0.66f2 or a later 6000.0 patch). Open `Assets/Scenes/VilniusAdvertising.unity`. The Outdoor advertising group contains one placed object for each eligible display. Select a display and press **F** in Scene view to inspect its location. In Play Mode, use **Previous** and **Next** or the arrow keys to visit the placements, and **Night** or **N** to switch the light.

The review scene includes local terrain, mapped carriageways and pedestrian space, and simplified building massing around the displays. It uses the same scene-local ground samples as the web game. Unity uses metres with +X east, +Y up, and +Z north. The source bearing is clockwise from north. The reviewed banner keeps its resolved façade anchor. Original fictional campaign PNGs are copied byte for byte from the web game's creative directory. The nighttime review uses local spotlights for external fixtures, face emission for backlit and digital displays, and ambient light for unlit displays. The scene uses estimated brightness levels.

## Rebuild from local data

From the repository root, with the regular Harness Python environment active:

```sh
python -m harness.cli build pilot --offline
python -m harness.unity_advertising generated/pilot/scene.json
```

The exporter reads a complete version-1 detailed Harness scene with the version-1 advertising layer. It updates the serialized scene and the assets it references. Reopen the scene in Unity after exporting. The exporter requires no Unity process or network access. The Unity project uses the Built-in Render Pipeline and built-in modules.

To review another configured area in a separate project:

```sh
python -m harness.cli build west --offline
python -m harness.unity_advertising generated/west/scene.json --project /tmp/vilnius-west-unity
```

The `AdvertisingPlacement.json` manifest records the source scene bounds, advertising-layer hash, geographic coordinates, local transforms and creative hashes. Unresolved records remain in the Harness catalogue. Shelter faces belong to the separate stop model and remain in the web scene and source catalogue.
