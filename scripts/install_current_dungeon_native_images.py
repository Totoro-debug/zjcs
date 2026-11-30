"""Install validated current native Sprite references and delete superseded image payloads."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import uuid

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory
from preflight_current_dungeon_native_image_retirement import preflight
from prepare_current_dungeon_native_images import POINTER, matching_configuration, SOURCE


def install(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-native-images'
    # Repeat reachability at the production mutation boundary to preserve any
    # consumer another session introduced while the rendered checks ran.
    preflight(work)
    source_path = folder / 'source-manifest.json'
    retirement_path = folder / 'texture-retirement.json'
    source = json.loads(source_path.read_bytes())
    catalog_path=ROOT/source['image_catalog']['path']
    if identity(catalog_path)!=source['image_catalog']:raise ValueError('Changed effective current image catalog')
    catalog=json.loads(catalog_path.read_bytes())
    if catalog.get('entry_extension'):
        record=catalog['entry_extension']['base_catalog']
        if identity(ROOT/record['path'])!=record:raise ValueError('Preserve changed base image provenance')
    retirement = json.loads(retirement_path.read_bytes())
    if retirement['source'] != identity(source_path):
        raise ValueError('Recompute texture reachability from the exact native image replacements')
    results = [work / name for name in ('dungeon-native-images-import-result.json', 'dungeon-native-images-flow-result.json')]
    if not all(json.loads(path.read_bytes()).get('passed') for path in results):
        raise ValueError('Complete actual native import and rendered Home checks before installation')
    validated = json.loads((folder / 'validation-inputs.json').read_bytes())
    if validated['source'] != identity(source_path):
        raise ValueError('Validate the exact current Sprite substitutions')
    for record in validated['compiled']:
        if identity(ROOT / record['path']) != record:
            raise ValueError('Validated native consumer changed')
    dirty = set(subprocess.check_output(['git','diff','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    dirty.update(subprocess.check_output(['git','diff','--cached','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    deletions = [row[key] for row in source['mappings'].values() for key in ('previous','metadata')]
    deletions += [row[key] for row in retirement['unused'] for key in ('image','metadata')]
    for row in source['outputs']:
        previous=ROOT/row['path']
        if row['path'] in dirty or (identity(previous)if previous.is_file()else None) != row['previous'] or identity(ROOT / row['staged']['path']) != row['staged']:
            raise ValueError('Preserve changed native consumer: ' + row['path'])
        if row.get('entry_image_output'):continue
        mapping=source['mappings']
        raw=(ROOT/row['path']).read_bytes()
        expected=POINTER.sub(lambda match: match[1]+mapping[match[2].decode()]['current_guid'].encode()+match[3]
            if match[2].decode() in mapping else match[0],raw)
        if row['path'].endswith('.json'):
            expected,_=matching_configuration(raw,catalog)
        if (ROOT/row['staged']['path']).read_bytes()!=expected:
            raise ValueError('Reject changes outside current native Sprite pointers')
    for row in deletions:
        path = (ROOT / row['path']).resolve()
        if not path.is_relative_to((ROOT / 'unity/Assets/Official/Dungeons/884_156692').resolve()):
            raise ValueError('Retirement escaped the explicitly selected legacy tree')
        if row['path'] in dirty or identity(path) != row:
            raise ValueError('Preserve changed legacy image: ' + row['path'])
    # All identities are checked before any production mutation. Replacement is
    # atomic per file; removed payloads have no remaining serialized consumer.
    for row in source['outputs']:
        path = ROOT / row['path']
        temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
        temporary.write_bytes((ROOT / row['staged']['path']).read_bytes())
        os.replace(temporary, path)
    for row in deletions:
        (ROOT / row['path']).unlink()
    result = dict(manifest=source['manifest'],apk_sha256=source['apk_sha256'],generator=identity(Path(__file__).resolve()),
        staging_generator=source['generator'],image_catalog=source['image_catalog'],
        source_inputs=[identity(source_path),identity(retirement_path),identity(folder/'validation-inputs.json')],
        mappings=source['mappings'],installed_outputs=[identity(ROOT/row['path'])for row in source['outputs']],
        removed_outputs=deletions,retained_texture_pages=retirement['retained'],
        validation=[identity(path)for path in results],
        scope='Retained dungeon windows reference exact current native Sprite assets in generic paths. '
              'Superseded native sprites and unreferenced texture pages are deleted without backups. '
              'Retained window hierarchy/controller versions are not changed by this image replacement.')
    result['validation_limits']='Existing missing components are compared against unchanged baseline prefabs. '
    result['validation_limits']+='Their inaccessible serialized fields are verified by exact YAML pointer substitution; '
    result['validation_limits']+='this does not certify those historical controllers or complete window migration.'
    result['validation_limits']+=' Actual Home screenshots cover detail, travel and the retained NPC result; the retained travel cards and NPC result actors/content still require full migration and are not certified complete.'
    result['entry_extension']=catalog.get('entry_extension')
    receipt = ROOT/'assets/reference/dungeon-ui/current-native-image-bindings-source-manifest.json'
    receipt.write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
    extension=catalog.get('entry_extension')
    if extension:
        base=ROOT/extension['base_catalog']['path']
        if identity(base)!=extension['base_catalog']:raise ValueError('Preserve changed base image provenance')
        installed=json.loads(base.read_bytes())
        for key in ('bindings','sprites','textures'):
            installed[key]=catalog[key]
        outputs={row['path']:row for row in installed['outputs']}
        for row in extension['outputs']:outputs[row['path']]=identity(ROOT/row['path'])
        installed['outputs']=list(outputs.values())
        installed['native_entry_extension']=dict(receipt=identity(receipt),
            scope='Two current native entry sprites and complete textures additionally consumed by retained embedded layouts; original image validation remains scoped to its recorded inputs.')
        base.write_bytes((json.dumps(installed,ensure_ascii=False,indent=2)+'\n').encode())
    (folder/'installed.json').write_bytes((json.dumps(dict(receipt=identity(receipt),deletions=deletions,outputs=result['installed_outputs']),indent=2)+'\n').encode())
    print('Installed current native Sprite references:',len(source['outputs']),'consumers; deleted',len(deletions),'superseded files.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work.resolve())
