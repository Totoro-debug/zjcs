"""Stage selected current entity texture payloads with installed GUIDs and import formats."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from official_apk import ROOT
from official_source import OfficialSource


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def topology(raw):
    header = raw.split(b'_typelessdata:', 1)[0]
    kind, file_id = re.search(rb'--- !u!(\d+) &(-?\d+)', header).groups()
    fields = {}
    for name in ('m_TextureFormat', 'm_MipCount', 'm_ImageCount', 'm_TextureDimension'):
        fields[name] = int(re.search(rb'(?m)^  ' + name.encode() + rb': (-?\d+)\r?$', header)[1])
    return dict(class_id=int(kind), file_id=int(file_id), **fields)


def stage(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not work.is_symlink() and not work.is_junction()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    receipt_path = cache / 'source-manifest.json'
    raw_receipt = receipt_path.read_bytes()
    receipt = json.loads(raw_receipt)
    assert receipt['manifest'] == source.version == current_version() and receipt['completed']
    bank = {entry['source']['cab'].lower() + ':' + entry['source']['path_id']: entry for entry in receipt['textures']}
    mapping_path = work / 'current-entity-texture-mapping.json'
    mapping = json.loads(mapping_path.read_bytes())
    assert not mapping['conflicts']
    for group in mapping['maps'].values():
        assert not group['missing'] and not group['ambiguous'] and not group['uncached']
    root_paths = ('unity/Assets/Official/World/Map/13/NativeEntityTextures',
                  'unity/Assets/Official/World/Map/14/NativeEntityTextures')
    dirty = subprocess.check_output(['git', 'diff', '--name-only', '--no-renames', '--', *root_paths],
        cwd=ROOT, creationflags=subprocess.CREATE_NO_WINDOW)
    assert not dirty, dirty.decode()
    output = work / 'texture-assets'
    plans = {}
    changed_formats = []
    current = {}
    for number in (13, 14):
        current.update(json.loads((work / f'current-map{number}-material-objects.json').read_bytes())['dependencies'])
    for ordinal, (relative, key) in enumerate(mapping['targets'].items(), 1):
        target = ROOT / relative
        assert any(relative.startswith(prefix + '/') for prefix in root_paths), relative
        entry = bank[key]
        assert entry['source']['object_sha256'] == current[key]['original_sha256'], key
        cached = cache / entry['outputs'][0]['path']
        raw = cached.read_bytes()
        assert sha(raw) == entry['outputs'][0]['sha256'], key
        previous = target.read_bytes()
        before, after = topology(previous), topology(raw)
        if before != after:
            changed_formats.append(dict(path=relative, previous=before, current=after))
        staged = output / relative
        staged.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cached, staged)
        meta = Path(str(target) + '.meta')
        meta_raw = meta.read_bytes()
        Path(str(staged) + '.meta').write_bytes(meta_raw)
        plans[relative] = dict(object=key, source=current[key]['source'], original_sha256=current[key]['original_sha256'],
            converted_source=entry['source'], current_sha256=sha(raw), previous_sha256=sha(previous),
            meta_sha256=sha(meta_raw), imported_topology=after, source_pixels_sha256=entry['pixels_sha256'],
            mips=entry['mips'], profile=entry['profile'], original_fields=entry['original_fields'])
        if ordinal % 256 == 0:
            print('Staged current entity textures:', ordinal, '/', len(mapping['targets']), flush=True)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, outputs=plans,
        staged_folder=output.relative_to(ROOT).as_posix(), changed_formats=changed_formats,
        aliases=mapping['aliases'], maps=mapping['maps'],
        inputs={Path(__file__).relative_to(ROOT).as_posix(): sha(Path(__file__).read_bytes()),
                receipt_path.relative_to(ROOT).as_posix(): sha(raw_receipt),
                mapping_path.relative_to(ROOT).as_posix(): sha(mapping_path.read_bytes())})
    (work / 'current-entity-textures-staged.json').write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Prepared current entity textures:', len(plans), '; changed formats:', len(changed_formats), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
