"""Install verified current entity texture bytes and update both source catalogs."""
from official_source import current_version
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not work.is_symlink() and not work.is_junction()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    plan_path = work / 'current-entity-textures-staged.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['manifest'] == current_version()
    folder = ROOT / plan['staged_folder']
    assert folder.is_relative_to(work)
    for relative, digest in plan['inputs'].items():
        assert sha((ROOT / relative).read_bytes()) == digest, relative
    receipts = {}
    for number in (13, 14):
        path = ROOT / f'assets/reference/official-map/map{number}-native-entity-textures-source-manifest.json'
        previous = path.read_bytes()
        snapshot = work / f'previous-map{number}-entity-textures-source-manifest.json'
        if snapshot.exists():
            assert snapshot.read_bytes() == previous
        else:
            snapshot.write_bytes(previous)
        receipts[number] = (path, previous)
    for relative, entry in plan['outputs'].items():
        target = ROOT / relative
        assert sha(target.read_bytes()) == entry['previous_sha256'], relative
        assert sha((folder / relative).read_bytes()) == entry['current_sha256'], relative
        assert sha(Path(str(target) + '.meta').read_bytes()) == entry['meta_sha256'], relative
    for relative, entry in plan['outputs'].items():
        target = ROOT / relative
        if entry['current_sha256'] != entry['previous_sha256']:
            assert sha(target.read_bytes()) == entry['previous_sha256']
            temporary = work / 'entity-texture-write.tmp'
            shutil.copyfile(folder / relative, temporary)
            assert sha(temporary.read_bytes()) == entry['current_sha256']
            temporary.replace(target)
    dependencies = {}
    for number in (13, 14):
        dependencies.update(json.loads((work / f'current-map{number}-material-objects.json').read_bytes())['dependencies'])
    for number, (path, previous_raw) in receipts.items():
        previous = json.loads(previous_raw)
        textures = []
        aliases = []
        for old in previous['textures']:
            relative = old['path']
            key = plan['maps'][str(number)]['mapped'][relative]
            entry = plan['outputs'][relative]
            actual = dependencies[key]
            fields = copy.deepcopy(entry['original_fields'])
            textures.append(dict(cab=key.rsplit(':', 1)[0], path_id=key.rsplit(':', 1)[1], name=actual['name'],
                object_sha256=actual['original_sha256'], input=actual['source']['bundle'], source=actual['source'],
                fields=fields, path=relative, native_format=entry['imported_topology']['m_TextureFormat'],
                raw_sha256=entry['source_pixels_sha256'], source_pixels_sha256=actual['image_sha256'],
                profile=entry['profile'], mips=entry['mips']))
            aliases.append(dict(previous=dict(cab=old['cab'], path_id=old['path_id']), current=key, path=relative))
        outputs = [dict(path=entry['path'], sha256=plan['outputs'][entry['path']]['current_sha256'],
                        meta_sha256=plan['outputs'][entry['path']]['meta_sha256']) for entry in previous['outputs']]
        result = dict(format=1, manifest=plan['manifest'], mapClassId=number, apk_sha256=plan['apk_sha256'],
            textures=textures, outputs=outputs, empty_dynamic_atlases=previous['empty_dynamic_atlases'],
            counts=previous['counts'], source_aliases=aliases,
            changed_formats=[entry for entry in plan['changed_formats'] if entry['path'] in {output['path'] for output in outputs}],
            validation=dict(status='pending_changed_format' if plan['changed_formats'] else 'same_format'),
            inputs={**plan['inputs'], Path(__file__).relative_to(ROOT).as_posix(): sha(Path(__file__).read_bytes())},
            previous_receipt_sha256=sha(previous_raw), staged_plan_sha256=sha(plan_path.read_bytes()),
            operation='Use complete current decoded texture payloads; preserve installed GUIDs and paths, all mip levels and source sampling settings. Equivalent duplicate source objects share byte-identical outputs.')
        temporary = work / f'current-map{number}-entity-textures-source-manifest.json'
        temporary.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
        assert path.read_bytes() == previous_raw
        temporary.replace(path)
    print('Installed current entity textures:', len(plan['outputs']), '; changed formats awaiting validation:', len(plan['changed_formats']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
