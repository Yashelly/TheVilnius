#!/usr/bin/env python3
"""Apply the measured summit's non-terrain V3 changes to a separate city snapshot.

Usage: terrain-hill-patch.py INPUT DONOR OUTPUT. INPUT and DONOR stay untouched.
"""
import argparse
import copy
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

CELLS = ((4, 2), (4, 3))
TOWER = 'building-grpk-5f630807-1418-432b-a2dd-06f2c399b242'
STATION = 'building-grpk-bf588f3a-73ae-42d6-9885-73566e27ca83'
PALACE = 'building-grpk-e3b4e6be-d7f3-48fd-bf84-43229e58302e'
ARCH = (TOWER, STATION, PALACE)
BUILDINGS = (STATION, PALACE)
PATHS = ('osm-way-119430042-path-0', 'osm-way-146482546-path-0', 'osm-way-1484288530-path-0')
COVER = ('estimated-upper-castle-courtyard', 'estimated-upper-castle-courtyard-hole-0',
         'estimated-upper-castle-courtyard-hole-1')
SOURCE_URL = 'https://www.skrastas.lt/kultura/pirma-karta-istorijoje-andriaus-mamontovo-koncertas-ant-gedimino-pilies-kalno'


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':')) + '\n').encode()


def store(directory, prefix, data):
    raw = encoded(data)
    sha = hashlib.sha256(raw).hexdigest()
    name = f'{prefix}-{sha[:16]}.json'
    (directory/name).write_bytes(raw)
    return name, len(raw), len(gzip.compress(raw, compresslevel=6, mtime=0))


def file_record(directory, entry, key):
    path = directory/entry[key]
    raw = path.read_bytes()
    token = path.stem.rsplit('-', 1)[-1]
    if not hashlib.sha256(raw).hexdigest().startswith(token):
        raise ValueError(f'Invalid content hash: {path}')
    return json.loads(raw)


def unique(rows, key, value):
    found = [row for row in rows if row.get(key) == value]
    if len(found) != 1:
        raise ValueError(f'Expected exactly one {key}={value}, got {len(found)}')
    return found[0]


def unchanged_payload(tile, props):
    """Normalize only explicitly authorized summit fields before comparing snapshots."""
    tile, props = copy.deepcopy(tile), copy.deepcopy(props)
    tile['architecture'] = [v for v in tile.get('architecture', []) if v['target'] not in ARCH]
    tile['land_cover'] = [v for v in tile.get('land_cover', []) if v['id'] not in COVER]
    for building in tile.get('buildings', []):
        if building['id'] in BUILDINGS:
            building['properties'].pop('fabric', None)
    for section in ('geography', 'context'):
        for path in tile.get(section, []):
            if path['id'] in PATHS:
                path['properties'].pop('plazaPavingSpans', None)
    for target in ARCH:
        props.get('architecture', {}).pop(target, None)
    for target in COVER:
        props.get('land_cover', {}).pop(target, None)
    for target in BUILDINGS:
        props.get('buildings', {}).get(target, {}).get('properties', {}).pop('fabric', None)
    for target in PATHS:
        props.get('geography', {}).get(target, {}).get('properties', {}).pop('estimatedPlazaOverlay', None)
    return tile, props


def run(source, donor, destination):
    source, donor, destination = map(lambda p: Path(p).resolve(), (source, donor, destination))
    if destination.exists() or destination.is_relative_to(source) or destination.is_relative_to(donor):
        raise ValueError('Output must be a new directory outside INPUT and DONOR')
    original = json.loads((source/'scene.json').read_text())
    reference = json.loads((donor/'scene.json').read_text())
    if original['version'] != 3 or reference['version'] != 3 or original['origin'] != reference['origin'] or original['tile_size_m'] != reference['tile_size_m']:
        raise ValueError('Expected compatible V3 city frames')
    if original.get('hlod'):
        raise ValueError('Input has baked HLOD; rebuild affected parents after applying the summit patch')
    entries = {(t['column'],t['row']):t for t in original['tiles']}
    donor_entries = {(t['column'],t['row']):t for t in reference['tiles']}
    for cell in CELLS:
        if cell not in entries or cell not in donor_entries:
            raise ValueError(f'Missing summit tile {cell}')
    originals = {cell: (file_record(source, entries[cell], 'file'), file_record(source, entries[cell], 'props')) for cell in CELLS}
    donors = {cell: (file_record(donor, donor_entries[cell], 'file'), file_record(donor, donor_entries[cell], 'props')) for cell in CELLS}
    # Detect additions before editing to keep manifest-wide totals accurate.
    existing_cover, existing_arch = set(), set()
    for entry in original['tiles']:
        tile = file_record(source, entry, 'file')
        existing_cover.update(f['id'] for f in tile.get('land_cover',[]) if f['id'] in COVER)
        existing_arch.update(f['target'] for f in tile.get('architecture',[]) if f['target'] in ARCH)
    max_order = max((f.get('order',0) for tile,_ in originals.values() for f in tile.get('land_cover',[])), default=0)
    # Identical shared ranks across both halo windows, after all existing local parcels.
    ranks = {fid: max_order + 1 + i for i, fid in enumerate(COVER)}
    donor_owner, donor_props = donors[(4,2)]
    donor_paths = {i: unique(donor_owner['geography'], 'id', i) for i in PATHS}
    for i in PATHS:
        if 'plazaPavingSpans' not in donor_paths[i]['properties']:
            raise ValueError(f'Missing summit paving spans on {i}')
    view = unique(reference['street_views'], 'id', 'gediminas-hill')
    citation = unique(reference['sources'], 'url', SOURCE_URL)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.hill-patch-', dir=destination.parent) as tmp:
        staged = Path(tmp)/'bundle'
        shutil.copytree(source, staged)
        manifest = copy.deepcopy(original)
        entry_map = {(t['column'],t['row']):t for t in manifest['tiles']}
        for cell in CELLS:
            tile, props = map(copy.deepcopy, originals[cell]); donor_tile, donor_prop = donors[cell]
            # Never change terrain, height patches, unrelated feature objects, or geometry of existing paths.
            if cell == (4,2):
                for target in ARCH:
                    model = copy.deepcopy(unique(donor_tile['architecture'], 'target', target))
                    matches = [i for i,a in enumerate(tile['architecture']) if a['target'] == target]
                    if len(matches) > 1: raise ValueError(f'Duplicate architecture {target}')
                    if matches: tile['architecture'][matches[0]] = model
                    else: tile['architecture'].append(model)
                    props.setdefault('architecture',{})[target] = copy.deepcopy(donor_prop['architecture'][target])
                for target in BUILDINGS:
                    building = unique(tile['buildings'],'id',target)
                    donor_building = unique(donor_tile['buildings'],'id',target)
                    if building['geometry'] != donor_building['geometry']:
                        raise ValueError(f'Building footprint drift: {target}')
                    building['properties'].pop('fabric',None)
                    props['buildings'][target]['properties'].pop('fabric',None)
                for target in PATHS:
                    owner = unique(tile['geography'], 'id', target)
                    if owner['geometry'] != donor_paths[target]['geometry']:
                        raise ValueError(f'Path geometry drift: {target}')
                    owner['properties']['plazaPavingSpans'] = copy.deepcopy(donor_paths[target]['properties']['plazaPavingSpans'])
                    props['geography'][target]['properties']['estimatedPlazaOverlay'] = True
            # Existing context copies of those exact paths need matching material spans;
            # differently named origin continuations are retained intact.
            for path in tile.get('context',[]):
                target = path['id']
                if target in PATHS:
                    if path['geometry'] != donor_paths[target]['geometry']:
                        raise ValueError(f'Context path geometry drift: {target}')
                    path['properties']['plazaPavingSpans'] = copy.deepcopy(donor_paths[target]['properties']['plazaPavingSpans'])
            tile['land_cover'] = [f for f in tile['land_cover'] if f['id'] not in COVER]
            for target in COVER:
                parcel = copy.deepcopy(unique(donor_tile['land_cover'], 'id', target))
                parcel['order'] = ranks[target]
                tile['land_cover'].append(parcel)
                props.setdefault('land_cover',{})[target] = copy.deepcopy(donor_prop['land_cover'][target])
            tile['land_cover'].sort(key=lambda f:f.get('order',0))
            if unchanged_payload(*originals[cell]) != unchanged_payload(tile, props):
                raise ValueError(f'Unexpected non-summit data change in tile {cell}')
            entry = entry_map[cell]
            entry['file'], entry['bytes'], entry['gzip_bytes'] = store(staged, f'tile-{cell[0]}-{cell[1]}',tile)
            entry['props'], entry['props_bytes'], entry['props_gzip_bytes'] = store(staged, f'props-{cell[0]}-{cell[1]}',props)
            entry['counts']['architecture'] = len(tile['architecture'])
            entry['counts']['land_cover'] = len(tile['land_cover'])
        manifest['street_views'] = [v for v in manifest.get('street_views',[]) if v.get('id') != 'gediminas-hill'] + [copy.deepcopy(view)]
        if not any(s.get('url') == SOURCE_URL for s in manifest['sources']): manifest['sources'].append(copy.deepcopy(citation))
        manifest['totals']['architecture'] += len(set(ARCH)-existing_arch)
        manifest['totals']['land_cover'] += len(set(COVER)-existing_cover)
        for key in ('street_views','sources'):
            if key in manifest.get('layers',{}).get('global',{}):
                manifest['layers']['global'][key]['bytes'] = len(encoded(manifest[key]))-1
        (staged/'scene.json').write_bytes(encoded(manifest))
        staged.rename(destination)
    print(json.dumps(dict(output=str(destination), changed_tiles=[list(x) for x in CELLS],
                          architecture=list(ARCH), buildings=list(BUILDINGS), paths=list(PATHS),
                          land_cover=list(COVER), view='gediminas-hill', source=SOURCE_URL,
                          heights_and_base='unchanged'), indent=2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input'); parser.add_argument('donor'); parser.add_argument('output')
    args=parser.parse_args(); run(args.input,args.donor,args.output)
