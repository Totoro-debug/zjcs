"""Finalize current texture provenance and the changed-mip Unity validation result."""
from official_source import current_version
import argparse
import collections
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from UnityPy.enums import TextureFormat


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not work.is_symlink() and not work.is_junction()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    result = json.loads((work / 'changed-entity-texture-result.json').read_bytes())
    assert result['passed'] and not result['error'] and result['mipCount'] == 1 and result['pixels'] == 32768
    source = OfficialSource()
    bank_path = source.prepared_path / 'native-conversion/all-assets/windows-textures/source-manifest.json'
    cache = json.loads(bank_path.read_bytes())
    assert cache['manifest'] == source.version == current_version() and cache['completed']
    bank = {entry['source']['cab'].lower() + ':' + entry['source']['path_id']: entry for entry in cache['textures']}
    tools = [ROOT / 'scripts' / name for name in ('extract_current_entity_materials.py',
        'match_current_entity_textures.py', 'prepare_current_entity_textures.py', 'install_current_entity_textures.py',
        'prepare_current_entity_texture_validation.py', 'record_current_entity_texture_validation.py',
        'fixtures/current_entity_texture_mip_validation.cs')]
    for number in (13, 14):
        receipt = ROOT / f'assets/reference/official-map/map{number}-native-entity-textures-source-manifest.json'
        before = receipt.read_bytes()
        proof = json.loads(before)
        assert proof['manifest'] == source.version
        dependencies_path = work / f'current-map{number}-material-objects.json'
        dependencies = json.loads(dependencies_path.read_bytes())['dependencies']
        old = json.loads((work / f'previous-map{number}-entity-textures-source-manifest.json').read_bytes())
        aliases = []
        for row, previous in zip(proof['textures'], old['textures'], strict=True):
            matches = [key for key, entry in dependencies.items() if entry['type'] in ('Texture2D', 'Cubemap')
                and entry['source']['path_id'] == previous['path_id'] and entry['name'] == previous['name']]
            preferred = [key for key in matches if dependencies[key]['source'].get('manifest') == source.version]
            matches = preferred or matches
            assert len(matches) == 1, (previous['name'], matches)
            key = matches[0]
            actual, converted = dependencies[key], bank[key]
            assert actual['original_sha256'] == converted['source']['object_sha256']
            target = ROOT / row['path']
            assert sha(target.read_bytes()) == converted['outputs'][0]['sha256'], row['path']
            row.update(cab=key.rsplit(':', 1)[0], path_id=key.rsplit(':', 1)[1], name=actual['name'],
                object_sha256=actual['original_sha256'], input=actual['source']['bundle'], source=actual['source'],
                fields=converted['original_fields'], native_format=converted['native_format'],
                raw_sha256=converted['pixels_sha256'], source_pixels_sha256=actual['image_sha256'],
                profile=converted['profile'], mips=converted['mips'])
            aliases.append(dict(previous=dict(cab=previous['cab'], path_id=previous['path_id']), current=key, path=row['path']))
        empty = [dict(cab=key.rsplit(':', 1)[0], path_id=key.rsplit(':', 1)[1], name=entry['name'],
                      object_sha256=entry['original_sha256'], source=entry['source'],
                      width=entry['width'], height=entry['height'], mip_count=entry['mips'])
                 for key, entry in dependencies.items() if entry.get('empty_dynamic_atlas')]
        proof['empty_dynamic_atlases'] = empty
        proof['source_aliases'] = aliases
        proof['counts'] = dict(original_textures=len(proof['textures']) + len(empty), native_textures=len(proof['textures']),
            output_assets=len(proof['outputs']), empty_dynamic_atlases=len(empty),
            mips=sum(len(entry['mips']) for entry in proof['textures']),
            source_formats=dict(collections.Counter(TextureFormat(entry['fields']['m_TextureFormat']).name for entry in proof['textures'])))
        proof['validation'] = dict(passed=True, changed_format_result=result,
            scope='Changed-mip texture: Unity import, original sampler, exact GPU-upload bytes and actual rendering. Remaining texture formats replaced directly.',
            texture='Fx_TuoWei_0020_7')
        proof['inputs'].update({path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in tools})
        proof['source_extraction'] = dict(path=dependencies_path.relative_to(ROOT).as_posix(), sha256=sha(dependencies_path.read_bytes()))
        for entry in proof['outputs']:
            assert sha((ROOT / entry['path']).read_bytes()) == entry['sha256'], entry['path']
            assert sha((ROOT / (entry['path'] + '.meta')).read_bytes()) == entry['meta_sha256'], entry['path']
        temporary = work / f'validated-map{number}-entity-textures-source-manifest.json'
        temporary.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
        assert receipt.read_bytes() == before
        temporary.replace(receipt)
    print('Recorded current entity texture sources and changed-mip validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    record(parser.parse_args().work)
