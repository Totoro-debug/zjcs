"""Bind existing Map13 skeleton texts and identical decoded data to current inputs."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha
from convert_official_skeletons import reader_type
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource


def bind(work):
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    destination = ROOT / 'assets/reference/official-map/current-map13-identical-skeleton-texts-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    receipt_path = ROOT / 'assets/reference/official-map/map13-entity-skeletons-source-manifest.json'
    table_path = ROOT / 'unity/Assets/Official/World/Map/13/Source/native-entity-skeletons.json'
    receipt_raw, table_raw = receipt_path.read_bytes(), table_path.read_bytes()
    previous, table = json.loads(receipt_raw), json.loads(table_raw)
    if previous['manifest'] != table['manifest'] or table['mapClassId'] != 13:
        raise ValueError('Unexpected retained skeleton selection')
    installed = {r['path']:r for r in previous['outputs']}
    if not matching_hash(table_raw, installed[table_path.relative_to(ROOT).as_posix()]['sha256']):
        raise ValueError('Retained skeleton catalog changed')
    originals = defaultdict(list)
    for row in previous['original_texts']:
        originals[row['content_sha256']].append(row)
    tasks = defaultdict(list)
    for skeleton in table['skeletons']:
        main_ref, = [r for r in skeleton['references'] if r['field']=='.skeletonJSON']
        texts = [(skeleton['original'],main_ref)]
        for atlas in skeleton['atlases']:
            atlas_ref, = [r for r in atlas['references'] if r['field']=='.atlasFile']
            texts.append((atlas['output'],atlas_ref))
        for output,reference in texts:
            source, = [r for r in originals[output['sha256']]
                if r['cab'].casefold()==reference['cab'].casefold() and str(r['path_id'])==str(reference['path_id'])]
            tasks[source['input']].append(dict(output=output, original=source,
                path_id=str(source['path_id']), content_sha256=source['content_sha256'],
                original_sha256=source['payload_sha256'], kind='main'))
        for split in skeleton['split_animations']:
            tasks[split['source']['bundle']].append(dict(output=split['output'], original=split,
                path_id=str(split['source']['path_id']), content_sha256=split['output']['sha256'],
                original_sha256=split['payload_sha256'], kind='split'))
    dirty = set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    source = OfficialSource()
    rows, outputs, content = [], {}, {}

    def retain(output):
        path = output['path']
        if path in dirty or path + '.meta' in dirty:
            raise ValueError('Concurrent skeleton edit: ' + path)
        if installed[path] != output:
            raise ValueError('Skeleton output differs from its original receipt')
        raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        if not matching_hash(raw, output['sha256']) or not matching_hash(meta, output['meta_sha256']):
            raise ValueError('Retained skeleton payload/metadata changed: ' + path)
        outputs[path] = dict(path=path,sha256=sha(raw),meta_sha256=sha(meta))
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion',source.version) as apk:
        manifest_raw = apk.source.manifest_bytes('DefaultPackage',apk.archive)
        by_guid = defaultdict(list)
        for asset in read_asset_manifest(manifest_raw):
            if asset['guid']:
                by_guid[asset['guid']].append(asset)
        for bundle,tasks_in_bundle in tasks.items():
            objects = {str(o.path_id):o for o in apk.objects(bundle)}
            for task in tasks_in_bundle:
                obj = objects.get(task['path_id'])
                if obj is None or obj.type.name != 'TextAsset':
                    continue
                raw = obj.get_raw_data()
                data = obj.read().m_Script.encode('utf8','surrogateescape')
                if sha(raw) != task['original_sha256'] or sha(data) != task['content_sha256']:
                    continue
                record = dict(kind=task['kind'], source=apk.provenance(obj),
                    cab=obj.assets_file.name, name=obj.read().m_Name,
                    original_sha256=sha(raw),content_sha256=sha(data),output=task['output']['path'])
                if task['kind'] == 'split':
                    old = task['original']['asset']
                    assets = by_guid[old['guid']]
                    if assets != [old]:
                        raise ValueError('Current split animation asset identity changed')
                    matches = [p.deref() for path,p in apk.container(bundle) if path.casefold()==old['path'].casefold()]
                    if len(matches)!=1 or matches[0].path_id!=obj.path_id or matches[0].assets_file.name!=obj.assets_file.name:
                        raise ValueError('Current split GUID/container/object differs')
                    record['asset'] = old
                local = retain(task['output'])
                if task['kind']=='split' and local!=data:
                    raise ValueError('Binary animation output is not byte-identical')
                if task['kind']=='main' and local!=data and local.replace(b'\r\n',b'\n')!=data.replace(b'\r\n',b'\n'):
                    raise ValueError('Skeleton text has changes beyond installed line endings')
                rows.append(record)
                content[task['output']['path']] = data
        reader_class,_ = reader_type()
        decoded_rows = []
        for skeleton in table['skeletons']:
            original_path = skeleton['original']['path']
            if original_path not in content or skeleton['split_animations'] or skeleton['lazy_loader']:
                continue
            raw = content[original_path]
            if raw.lstrip().startswith(b'{'):
                decoded = json.loads(raw)
                source_format='json'
            else:
                reader = reader_class()
                decoded = reader.convert(raw)
                if reader.inp.index!=len(raw):
                    raise ValueError('Current skeleton binary was not completely consumed')
                source_format='binary'
            if source_format!=skeleton['source_format']:
                raise ValueError('Skeleton format changed; separate replacement validation required')
            existing = retain(skeleton['decoded'])
            if json.loads(existing)!=decoded:
                raise ValueError('Existing decoded skeleton differs from the current complete input')
            decoded_rows.append(dict(path=skeleton['decoded']['path'],source=original_path,
                source_format=source_format,operation='Retain existing identical decoded data; no new asset conversion'))
        union_identity=apk.native_union_identity
    if not rows:
        raise ValueError('No identical current skeleton texts were found')
    proof = dict(format=1,manifest=source.version,apk_manifest=source.apk_version,
        apk_sha256=source.apk_sha256,mapClassId=13,
        inputs=[dict(path=receipt_path.relative_to(ROOT).as_posix(),sha256=sha(receipt_raw)),
                dict(path=table_path.relative_to(ROOT).as_posix(),sha256=sha(table_raw)),union_identity],
        asset_table_sha256=sha(manifest_raw),
        tools=[dict(path=p,sha256=sha((ROOT / p).read_bytes())) for p in
            ['scripts/bind_current_map13_identical_skeletons.py','scripts/convert_official_skeletons.py',
             'scripts/current_native_apk.py']],
        sources=rows,decoded=decoded_rows,outputs=list(outputs.values()),
        operation='Bind only full-byte-identical current TextAssets and their existing decoded skeleton outputs. Preserve payloads, metadata, GUIDs and local keys. Split animations additionally match the current asset GUID, path and actual container object.',
        scope='Changed source texts, changed NPC skeletons and their derived outputs remain outside this receipt. Atlas materials, textures, renderer fields and other dependent resources retain their own source receipts.')
    destination.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode('utf8'))
    (work / 'own-paths.nul').write_bytes((destination.relative_to(ROOT).as_posix()+'\0scripts/bind_current_map13_identical_skeletons.py\0').encode())
    print(json.dumps(dict(texts=len(rows),decoded=len(decoded_rows),outputs=len(outputs)),ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    bind(parser.parse_args().work)
