"""Reapply reviewed facade, building and public-art passes to a joined atlas.

The input must be an unmodified atlas and its companion render bundle. The
output is a new directory. All mutable indices are private to the new build.
Only content-addressed, unchanged assets can be hard linked to the source.
"""
import argparse
import gzip
import json
import os
from collections import Counter
from hashlib import sha256
from pathlib import Path
import shutil

from .atlas_io import read_detail
from .context import write_json
from .scene_tiles import (Frame, encode, layer_index, merge_feature, spec_bounds,
                          split_feature, split_spec, store, union)


def read(path):
    return json.loads(path.read_bytes())


def share(source, dest):
    if not dest.exists():
        try:
            os.link(source, dest)
        except OSError:
            shutil.copyfile(source, dest)


def process(scene, key, profile, passes):
    logs = {}
    if "sites" in passes:
        from .visible_sites import apply
        logs["sites"] = apply(scene, profile["sites"])
    if "heritage" in passes:
        from .visible_heritage import apply
        logs["heritage"] = apply(scene, profile["heritage"], window=key)
    if "ruins" in passes:
        from .visible_ruins import apply
        logs["ruins"] = apply(scene, profile["ruins"])
    if "paint" in passes:
        from .street_art import apply
        logs["paint"] = apply(scene, profile["paint"])
    if "monuments" in passes:
        from .visible_monuments import apply
        logs["monuments"] = [s["target"] for s in apply(scene, profile["monuments"], window=key)]
    if "power" in passes:
        from .visible_power import apply
        logs["power"] = apply(scene, profile["power"], window=key)
    return logs


def validate_targets(profile, passes, owners, models):
    """Fail closed if a newer baseline loses a reviewed host or model."""
    for name in passes:
        data = read(profile[name])
        hosts, shapes = set(), set()
        if name == "sites":
            for row in data["sites"]:
                if row["disposition"] == "model":
                    shapes.update(row["targets"])
                elif row["disposition"] == "status":
                    hosts.update(row["targets"])
        elif name == "heritage":
            hosts.update(data["buildings"])
        elif name == "paint":
            hosts.update(row["target"] for row in data["works"])
        elif name == "monuments":
            shapes.update(row["target"] for row in data)
        elif name == "power":
            shapes.update(row["target"] for row in data["stacks"])
        elif name == "ruins":
            shapes.update(k for k, row in data["sites"].items()
                          if row["treatment"] == "roof_damage")
        missing = (hosts - owners.keys()) | (shapes - models.keys())
        if missing:
            raise ValueError(f"Unresolved {name} targets: {sorted(missing)}")


def assemble(config, base, out, passes=None):
    if out.exists() or base.resolve() in out.resolve().parents:
        raise ValueError("Choose a fresh output directory outside the baseline")
    settings = read(config)
    city = settings["city"]
    profile = {k:config.parent / v for k,v in settings["profiles"].items()}
    passes = passes or list(profile)
    if set(passes) - profile.keys():
        raise ValueError("Unknown building pass")
    old, src = base/city, base/(city+"-tiles")
    atlas, dest = out/old.name, out/src.name
    joined, manifest = read(old/"scene.json"), read(src/"scene.json")
    frame = Frame(manifest["origin"])
    details = {d["id"]:d for d in manifest["details"]}
    if {d["id"]:d["sha256"] for d in joined["details"]} != {k:d["sha256"] for k,d in details.items()}:
        raise ValueError("The bundled district list and atlas differ")
    atlas.mkdir(parents=True)
    dest.mkdir()
    changed, models, owners, added, views, logs = {}, {}, {}, {}, {}, {}
    sources = []
    cleared = set()
    if "power" in passes:
        data = read(profile["power"])
        sources.append(dict(name="Industrial heights · ID Vilnius",url=data["source"],license=data["terms"]))
        for link in data["stacks"][0]["sources"][1:] + data["stacks"][-1]["sources"][1:]:
            sources.append(dict(**link,license="Dimensions and colour reference only."))
    if "monuments" in passes:
        for record in read(profile["monuments"]):
            for source in record["sources"]:
                if isinstance(source, dict) and source.get("url"):
                    sources.append(dict(name=record["name"],url=source["url"],license="Form and dimensions reference."))
    before_counts = manifest["totals"].copy()
    for d in joined["details"]:
        key = d["id"]
        scene = read_detail(old,d)
        bs = scene["buildings"]["features"]
        original = {f["id"]:encode(f) for f in bs}
        current = {m["target"]:encode(m) for m in scene.get("architecture",[])}
        geo = scene["geography"]["features"]
        n = len(geo)
        old_views = {v["id"]:encode(v) for v in scene.get("monument_views",[])}
        trees = scene.get("vegetation", {}).get("features", [])
        prior_trees = {f["id"] for f in trees}
        result = process(scene,key,profile,passes)
        cleared.update(prior_trees.difference(f["id"] for f in trees))
        dirty = set()
        for f in bs:
            ident = f["id"]
            if ident not in original:
                if ident not in result.get("power",[]):
                    raise ValueError(f"Unexpected new footprint {ident}")
                added[ident] = f
                dirty.add(ident)
                continue
            if original[ident] == encode(f):
                continue
            prev = json.loads(original[ident])
            if f["geometry"] != prev["geometry"] or (prev["properties"].get("roof_plan") and
                    not f["properties"].get("roof_plan")):
                raise ValueError(f"Lost geometry or roof on {ident}")
            changed[ident] = f
            dirty.add(ident)
            if info := f["properties"].get("wall_art_record"):
                sources.append(dict(name=info["name"]+" · "+info["artist"],url=info["sources"][1],
                                    license="Location and palette reference. Original schematic artwork in the game."))
        for model in scene.get("architecture",[]):
            ident = model["target"]
            if current.get(ident) != encode(model):
                if ident in models:
                    raise ValueError(f"Duplicate architectural change {ident}")
                models[ident] = model
                dirty.add(ident)
        for f in geo[n:]:
            ident = f["id"]
            if ident in added or ident not in models:
                raise ValueError(f"Duplicate or unmodelled geography {ident}")
            added[ident] = f
        for v in scene.get("monument_views",[]):
            if old_views.get(v["id"]) != encode(v):
                views[v["id"]] = v
        if not dirty:
            continue
        if dirty.intersection(owners):
            raise ValueError(f"Duplicate owners in {key}: {dirty.intersection(owners)}")
        owners.update(dict.fromkeys(dirty,key))
        logs[key] = result
        data = encode(scene)
        digest = sha256(data).hexdigest()
        filename = f"detail-{key}-{digest[:16]}.json.gz"
        (atlas/filename).write_bytes(gzip.compress(data,compresslevel=2,mtime=0))
        d.update(scene=filename,sha256=digest)
        details[key]["sha256"] = digest
        read_detail(atlas,d)
    print("Details patched",len(logs),"targets",len(owners),flush=True)
    for folder,target in ((old,atlas),(src,dest)):
        for path in folder.iterdir():
            if path.name == "scene.json" or not path.is_file():
                continue
            if "-" in path.stem and len(path.stem.split("-")[-1].split(".")[0]) == 16:
                share(path,target/path.name)
            else:
                shutil.copyfile(path,target/path.name)
    validate_targets(profile, passes, owners, models)
    for doc in (joined,manifest):
        group = doc.setdefault("monument_views",[])
        group[:] = [views.get(v["id"],v) for v in group]
        have = {v["id"] for v in group}
        group.extend(v for k,v in views.items() if k not in have)
        doc.setdefault("sources",[]).extend(sources)
    write_json(atlas/"scene.json",joined)
    write_json(out/"changes.json",owners)
    write_json(out/"evidence.json",logs)
    update_tiles(out,src,dest,manifest,frame,changed,models,added,owners,before_counts,cleared)
    return out


def update_tiles(out, src, dest, manifest, frame, changes, models, additions, owners, before_counts, cleared):
    removed = set()
    touched, seen_hosts, seen_models = [],set(),set()
    def cell(f):
        return frame.cell(*models[f["id"]]["origin"])
    cells = Counter(cell(f) for f in additions.values())
    next_order = before_counts["geography"] + 1
    needles = [key.encode() for key in owners.keys() | cleared]
    import re
    pattern = re.compile(b'"(?:' + b'|'.join(map(re.escape,needles)) + b')"')
    for t in manifest["tiles"]:
        x,z = t["column"], t["row"]
        raw = (src/t["file"]).read_bytes()
        if (x,z) not in cells and not pattern.search(raw):
            continue
        tile = json.loads(raw)
        bs = {f["id"]:i for i,f in enumerate(tile["buildings"])}
        geo = {f["id"] for f in tile["geography"]}
        new = [f for f in additions.values() if cell(f)==(x,z)]
        ids = (bs.keys() | geo) & owners.keys()
        trees = cleared.intersection(tree["id"] for tree in tile["vegetation"])
        if not ids and not new and not trees:
            continue
        props = read(src/t["props"])
        if trees:
            tile["vegetation"] = [v for v in tile["vegetation"] if v["id"] not in trees]
            for key in trees:
                props["vegetation"].pop(key, None)
            removed.update(trees)
        for f in new:
            ident = f["id"]
            if ident in geo:
                raise ValueError(f"Geometry already exists {ident}")
            section = "geography" if f["geometry"]["type"]=="Point" else "buildings"
            render,rest = split_feature(section,f)
            render["order"] = next_order
            next_order += 1
            tile[section].append(render)
            props[section][ident] = rest
            ids.add(ident)
        bounds = frame.metric(tile["content_bounds"])
        for ident in sorted(ids & changes.keys()):
            old = tile["buildings"][bs[ident]]
            render,rest = split_feature("buildings",changes[ident])
            render["order"] = old["order"]
            if old["geometry"] != render["geometry"] or merge_feature(render,rest) != changes[ident]:
                raise ValueError(f"Unmatched tile {ident}")
            if ident in seen_hosts:
                raise ValueError(f"Duplicate tile owner {ident}")
            seen_hosts.add(ident)
            tile["buildings"][bs[ident]] = render
            props["buildings"][ident] = rest
        prev = {spec["target"]:i for i,spec in enumerate(tile["architecture"])}
        for ident in sorted(ids & models.keys()):
            model = models[ident]
            spec,rest = split_spec(model)
            if ident in prev:
                tile["architecture"][prev[ident]] = spec
            else:
                tile["architecture"].append(spec)
            props.setdefault("architecture",{})[ident] = rest
            if ident in seen_models:
                raise ValueError(f"Duplicate model {ident}")
            seen_models.add(ident)
            bounds = union(bounds,spec_bounds(frame,model))
        content = frame.geographic(bounds)
        if any(abs(a-b)>1e-10 for a,b in zip(content,tile["content_bounds"])):
            t["content_bounds"] = tile["content_bounds"] = content
        for category in ("geography","architecture","buildings","vegetation"):
            manifest["totals"][category] += len(tile[category])-t["counts"][category]
            t["counts"][category] = len(tile[category])
        t["file"],t["bytes"],t["gzip_bytes"],_ = store(dest,f"tile-{x}-{z}",tile)
        t["props"],t["props_bytes"],t["props_gzip_bytes"],_ = store(dest,f"props-{x}-{z}",props)
        touched.append(f"{x},{z}")
    if cleared != removed:
        raise ValueError(f"Unmatched vegetation: {cleared - removed}")
    if not touched or seen_hosts != changes.keys() or seen_models != models.keys():
        raise ValueError(f"Missing owner tiles {changes.keys()-seen_hosts}, models {models.keys()-seen_models}")
    if (src/"near-ground").exists():
        shutil.copytree(src/"near-ground",dest/"near-ground")
    manifest["metrics"].pop("tile_geometry",None)
    manifest.pop("facts",None)
    manifest["layers"] = layer_index(manifest)
    write_json(dest/"scene.json",manifest)
    write_json(out/"audit.json",dict(changed=touched,removed_trees=sorted(removed),models=sorted(models),buildings=sorted(changes),
            new_features=sorted(additions),previous=before_counts,totals=manifest["totals"]))
    print("Changed leaves",len(touched),manifest["totals"],flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",type=Path)
    parser.add_argument("base",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--passes",nargs="+")
    args = parser.parse_args()
    assemble(args.profile,args.base,args.output,args.passes)
