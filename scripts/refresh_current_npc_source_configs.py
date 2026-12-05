"""Synchronize existing NPC extraction metadata with already installed current data."""
import argparse
import copy
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

from convert_official_skeletons import reader_type
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


DATA = 'assets/reference/official-map/current-shared-npc-skeleton-data-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-npc-source-configs-source-manifest.json'
CONFIGS = (
    'unity/Assets/Official/World/Map/12/Source/team-npc-skeletons.json',
    'unity/Assets/Official/World/Map/13/Source/native-entity-skeletons.json',
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def legacy_record(source, name):
    result = dict(identity=source['cab'] + ':' + source['path_id'], name=name,
                  type=source['type'], payloadSha256=source['raw_sha256'],
                  source=source['source'])
    if 'fields' in source:
        result['fields'] = source['fields']
    return result


def refresh(work):
    work = work.resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    if (ROOT / RECEIPT).exists():
        raise FileExistsError(RECEIPT)
    source = OfficialSource()
    data_raw = (ROOT / DATA).read_bytes()
    data = json.loads(data_raw)
    if (data['manifest'], data['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('NPC data receipt belongs to another source')
    dirty = set(subprocess.check_output(
        ['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode().split('\0'))
    if dirty.intersection(CONFIGS) or dirty.intersection(p + '.meta' for p in CONFIGS):
        raise ValueError('Concurrent NPC source configuration edits')
    installed = {r['path']: r for r in data['outputs']}
    verified = {}

    def output(row):
        name = row['path']
        raw = (ROOT / name).read_bytes()
        proof = installed[name]
        if sha(raw) != proof['sha256']:
            raise ValueError('Installed NPC payload changed: ' + name)
        if 'meta_sha256' in proof and sha(Path(str(ROOT / name) + '.meta').read_bytes()) != proof['meta_sha256']:
            raise ValueError('Installed NPC metadata changed: ' + name)
        verified[name] = proof['sha256']
        row['sha256'] = proof['sha256']
        return raw

    reader_class, _ = reader_type()
    apk = CurrentNativeApk(source.prepared_path / 'native-conversion', source.version)
    objects = {}

    def native(record):
        identity = record['cab'].casefold(), str(record['path_id'])
        if identity not in objects:
            bundle = apk.load(record['source']['bundle'])
            files = [f for f in bundle.files.values()
                     if getattr(f, 'name', '').casefold() == identity[0]]
            if len(files) != 1:
                raise ValueError('Current CAB identity is absent or ambiguous')
            obj = files[0].objects[int(identity[1])]
            if sha(obj.get_raw_data()) != record['raw_sha256'] or apk.provenance(obj) != record['source']:
                raise ValueError('Current native NPC source differs from the data receipt')
            objects[identity] = obj
        return objects[identity]

    def text(record):
        obj = native(record)
        if obj.type.name != 'TextAsset':
            raise ValueError('Expected a current TextAsset')
        return obj.read().m_Script.encode('utf-8', 'surrogateescape')

    def metadata(record):
        name = record['fields']['m_Name'] if 'fields' in record else native(record).read().m_Name
        return legacy_record(record, name)

    def references(record):
        obj = native(record)
        result = []

        def walk(value, field=''):
            if isinstance(value, dict):
                if set(value) == {'m_FileID', 'm_PathID'}:
                    if value['m_PathID']:
                        index = value['m_FileID']
                        cab = (obj.assets_file.externals[index - 1].path.replace('\\', '/').rsplit('/', 1)[-1]
                               if index else obj.assets_file.name)
                        result.append(dict(field=field, cab=cab, path_id=str(value['m_PathID'])))
                else:
                    for key, child in value.items():
                        walk(child, field + '.' + key)
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    walk(child, field + f'[{index}]')

        walk(record['fields'])
        return result

    plans, current_objects, summaries = [], {}, {}
    try:
        for path in CONFIGS:
            before = (ROOT / path).read_bytes()
            config = json.loads(before)
            if config['manifest'] != '871_156598':
                raise ValueError('Unexpected original NPC configuration source')
            is_map12 = config['mapClassId'] == 12
            rows = {r['identity']: r for r in data['skeletons']}
            count = 0
            for old in config['skeletons']:
                if not is_map12 and old['name'] not in ('npc_middle_model_SkeletonData', 'npc_big_model_SkeletonData'):
                    continue
                identity = old['identity'] if is_map12 else old['cab'] + ':' + old['path_id']
                if identity not in rows:
                    continue
                item = rows[identity]
                raw = text(item['original_source'])
                decoded_raw = output(old['decoded'])
                decoded_bytes = gzip.decompress(decoded_raw) if is_map12 else decoded_raw
                decoded = json.loads(decoded_bytes)
                if raw.lstrip().startswith(b'{'):
                    embedded = json.loads(raw)
                else:
                    reader = reader_class()
                    embedded = reader.convert(raw)
                    if reader.inp.index != len(raw):
                        raise ValueError('Current skeleton binary was not fully consumed')
                embedded_names = list(embedded.get('animations', {}))
                counts = {k: len(decoded.get(k, [])) for k in
                          ('bones', 'slots', 'skins', 'ik', 'transform', 'path', 'physics', 'animations')}
                old['fields'] = copy.deepcopy(item['source']['fields'])
                old['counts'] = counts
                old['manifest'] = source.version
                old['current_data_source'] = DATA
                loader = item['lazy_loader']
                absent = [n for n in loader['fields']['ListNoSplitAnimationNames']
                          if n not in embedded_names] if loader else []
                original = metadata(item['source'])
                current_objects[identity] = original
                current_objects[item['original_source']['cab'] + ':' + item['original_source']['path_id']] = metadata(item['original_source'])
                if is_map12:
                    old.update(original=original, originalSkeletonBytesSha256=sha(raw),
                               decodedSha256=sha(decoded_bytes), embeddedAnimationNames=embedded_names,
                               declaredNonSplitNamesAbsentFromBinary=absent,
                               lazyLoader=metadata(loader) if loader else None)
                else:
                    if output(old['original']) != raw:
                        raise ValueError('Map13 original binary differs from current native data')
                    old.update(references=references(item['source']), embedded_animations=embedded_names,
                               declared_non_split_names_absent_from_binary=absent,
                               lazy_loader=dict(cab=loader['cab'], path_id=loader['path_id'],
                                                fields=loader['fields']) if loader else None)
                if loader:
                    current_objects[loader['cab'] + ':' + loader['path_id']] = metadata(loader)
                if len(old['atlases']) != len(item['atlases']):
                    raise ValueError('Atlas selection changed')
                for atlas, current in zip(old['atlases'], item['atlases']):
                    if output(atlas['output']) != text(current['text_source']):
                        raise ValueError('Installed atlas differs from its current text source')
                    atlas['fields'] = current['source']['fields']
                    atlas_source = current['source']
                    atlas_record = metadata(atlas_source)
                    if is_map12:
                        atlas['original'] = atlas_record
                    else:
                        atlas.update(cab=atlas_source['cab'], path_id=atlas_source['path_id'],
                                     references=references(atlas_source))
                    current_objects[atlas_record['identity']] = atlas_record
                    text_source = current['text_source']
                    current_objects[text_source['cab'] + ':' + text_source['path_id']] = metadata(text_source)
                splits = {s['name']: s for s in item['selected_splits']}
                selected = old['splitAnimations'] if is_map12 else old['split_animations']
                if {s['name'] for s in selected} != set(splits):
                    raise ValueError('Existing selected animation scope changed')
                for split in selected:
                    current = splits[split['name']]
                    payload = text(current['source'])
                    record = metadata(current['source'])
                    current_objects[record['identity']] = record
                    split['asset'] = current['asset']
                    if is_map12:
                        split.update(original=record, bytesSha256=sha(payload))
                    else:
                        if output(split['output']) != payload:
                            raise ValueError('Installed split binary differs from current source')
                        split.update(source=current['source']['source'], payload_sha256=current['source']['raw_sha256'])
                count += 1
                print('Updated metadata:', config['mapClassId'], item['name'], flush=True)
            if count != (34 if is_map12 else 2):
                raise ValueError('Unexpected existing NPC metadata scope')
            if is_map12:
                config.update(renderer_manifest=config['manifest'], manifest=source.version, current_data_source=DATA)
                config['sourceObjects'] = [copy.deepcopy(current_objects.get(r['identity'], r))
                                           for r in config['sourceObjects']]
            payload = encode(config)
            if b'\r\n' in before:
                payload = payload.replace(b'\n', b'\r\n')
            staged = work / (f'map-{config["mapClassId"]}-skeletons.json')
            staged.write_bytes(payload)
            plans.append(dict(path=path, sha256=sha(payload), previous_sha256=sha(before),
                              meta_sha256=sha(Path(str(ROOT / path) + '.meta').read_bytes()),
                              staged=staged.relative_to(ROOT).as_posix()))
            summaries[str(config['mapClassId'])] = count
    finally:
        apk.close()
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
                 source_proofs=[dict(path=DATA, sha256=sha(data_raw))],
                 tools=[dict(path='scripts/refresh_current_npc_source_configs.py',
                             sha256=sha(Path(__file__).read_bytes()))],
                 installed_inputs=verified, updated_skeletons=summaries,
                 outputs=[{k: v for k, v in p.items() if k != 'staged'} for p in plans],
                 scope='Existing NPC metadata only. Map13 non-NPC rows and renderer bindings retain their individual historical provenance. No new skeleton, split animation, texture or material is converted.')
    (work / 'source-config-plan.json').write_bytes(encode(dict(proof=proof, plans=plans)))
    print(json.dumps(dict(updated=summaries, installed=False)), flush=True)


def install(work):
    work = work.resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    if (ROOT / RECEIPT).exists():
        raise FileExistsError(RECEIPT)
    plan = json.loads((work / 'source-config-plan.json').read_bytes())
    proof, plans = plan['proof'], plan['plans']
    source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Staged configuration belongs to another source')
    for row in proof['tools'] + proof['source_proofs']:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256']:
            raise ValueError('Configuration preparation input changed')
    for path, digest in proof['installed_inputs'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Installed NPC data changed before configuration installation')
    if {p['path'] for p in plans} != set(CONFIGS):
        raise ValueError('Configuration installation scope changed')
    for p in plans:
        if not (ROOT / p['staged']).resolve().is_relative_to(work):
            raise ValueError('Staged configuration escapes the work directory')
        if sha((ROOT / p['path']).read_bytes()) != p['previous_sha256'] or sha(
                Path(str(ROOT / p['path']) + '.meta').read_bytes()) != p['meta_sha256']:
            raise ValueError('Concurrent source configuration edit')
        if sha((ROOT / p['staged']).read_bytes()) != p['sha256']:
            raise ValueError('Staged configuration changed')
    for p in plans:
        (ROOT / p['path']).write_bytes((ROOT / p['staged']).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print(json.dumps(dict(updated=proof['updated_skeletons'], installed=True)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else refresh)(args.work)
