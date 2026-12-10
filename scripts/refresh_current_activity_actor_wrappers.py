"""Refresh existing activity/rank weapon wrappers and bind their NPC page subsets."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import zipfile

from UnityPy.classes.PPtr import PPtr
import yaml

from bind_current_existing_font_copies import pointer as at
from bind_current_reindexed_control_subtrees import exact_numbers
from current_component_schemas import CurrentSchemas
from current_installed_output_proofs import InstalledOutputs
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_activity_weapon_loaders import Dumper
from replace_current_native_images import serialization_format

PACKETS = 'assets/reference/current-existing-ui-skeleton-packets-source-manifest.json'
RECEIPT = 'assets/reference/daily-challenges/current-activity-actor-wrappers-source-manifest.json'


def refresh(work, selection_work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert selection_work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(selection_work, source)
    installed.add_receipt('assets/reference/profession-ui/current-weapon-loaders-source-manifest.json')
    packets, _ = installed.owner(PACKETS)
    assert packets['manifest'] == source.version and packets['apk_sha256'] == source.apk_sha256
    code = json.loads(installed.read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(installed.read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(installed.read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    outputs, payloads, native_sources, selections = [], {}, {}, []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(installed.read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def native(identity):
            row = packets['sources'][identity]
            origin = row['source']
            obj, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
            assert obj.assets_file.name.lower() + ':' + str(obj.path_id) == identity.lower()
            assert apk.provenance(obj) == origin and sha(obj.get_raw_data()) == row['object_sha256']
            native_sources[identity] = row
            return obj

        for group, history in [('Activity', 'activity-page-native-source-manifest.json'), ('Rank', 'activity-rank-native-source-manifest.json')]:
            history = 'assets/reference/daily-challenges/' + history
            base = 'unity/Assets/Official/DailyChallenges/UI/' + group + '/'
            current_atlas = installed.body(base + 'ActorData/796482ee8e4ba864.asset')
            for basename in ('4c9efe1c068b3d89', 'e213859aac02cf67'):
                path = base + 'ActorData/' + basename + '.asset'
                old = installed.historical(path, history)
                document = documents(installed.read(path).decode('utf-8-sig').replace('\r\n', '\n'))
                wrapper = document[11400000]['MonoBehaviour']
                script = 'unity/Assets/Game/Runtime/Offline/PartnersUI/PartnerNativeUiSkeletonAsset.cs'
                assert wrapper['m_Script'] == installed.reference(script, 11500000, 3)
                packet_path = installed.dependency(wrapper['payload'])
                assert packet_path == base + 'ActorData/' + basename + '.bytes'
                proof = installed.dependencies[packet_path]['proof']
                assert proof['receipt'] == PACKETS
                packet = at(packets, proof['pointer'])
                binding = packet['source_binding']
                data_obj = native(binding['skeleton_data']['identity'])
                data = schemas.read(data_obj)
                assert data == binding['skeleton_data']['fields']
                assert wrapper['m_Name'] == data['m_Name'] and wrapper['npcId'] == packet['npc_id']
                assert not wrapper['combineSkins']
                assert exact_numbers(wrapper['defaultMix']) == exact_numbers(data['defaultMix'])
                atlas_obj = native(binding['atlas']['identity'])
                atlas = schemas.read(atlas_obj)
                assert atlas == binding['atlas']['fields']
                split = binding['split_animations']
                if split:
                    split_obj = native(split['identity'])
                    assert schemas.read(split_obj) == split['fields']
                    assert wrapper['splitAnimationNames'] == [r['content']['ContentName'] for r in split['inputs']]
                else:
                    assert not wrapper['splitAnimationNames']
                previous = {r['Name']: r['Placeholder'] for r in wrapper['pages']}
                assert len(previous) == len(wrapper['pages'])
                pages, all_names = [], []
                for index, value in enumerate(atlas['materials']):
                    material = PPtr(**value, assetsfile=atlas_obj.assets_file).deref()
                    placeholder, = [v.m_Texture.deref() for k, v in material.read().m_SavedProperties.m_TexEnvs if k == '_MainTex']
                    name = placeholder.peek_name().removesuffix('_placeholder')
                    assert placeholder.peek_name() == name + '_placeholder'
                    assert name not in all_names
                    all_names.append(name)
                    ref = previous.get(name)
                    if ref is None and packet['npc_id'] == 0:
                        # All additional weapon placeholders already exist in the
                        # refreshed atlas/loader. Reuse those exact instances.
                        material_ref = current_atlas['materials'][index]
                        material_path = installed.dependency(material_ref, native=material, apk=apk)
                        body = documents(installed.read(material_path).decode('utf-8-sig').replace('\r\n', '\n'))[2100000]['Material']
                        envs = body['m_SavedProperties']['m_TexEnvs']
                        ref = envs['_MainTex']['m_Texture'] if isinstance(envs, dict) else next(r['_MainTex']['m_Texture'] for r in envs if '_MainTex' in r)
                    if ref is not None:
                        installed.dependency(ref, native=placeholder, apk=apk)
                        pages.append(dict(Name=name, Placeholder=deepcopy(ref)))
                assert previous.keys() <= set(all_names)
                if packet['npc_id'] == 0:
                    assert len(pages) == len(atlas['materials']) == len(current_atlas['materials']) == 436
                else:
                    # Keep the existing NPC page subset; new unrelated NPC pages
                    # do not cause new texture extraction or conversion.
                    assert len(pages) == len(previous) == 168
                wrapper['pages'] = pages
                before = installed.read(path)
                if pages == documents(before.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']['pages']:
                    updated = before
                else:
                    updated = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n' +
                        yaml.dump(document[11400000], Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
                    if b'\r\n' in before:
                        updated = updated.replace(b'\n', b'\r\n')
                assert serialization_format(before) == serialization_format(updated)
                payloads[path] = updated
                outputs.append(dict(**dict(old, sha256=sha(updated)), source=apk.provenance(data_obj),
                    object_sha256=sha(data_obj.get_raw_data()), previous_pages=len(previous), current_pages=len(pages)))
                selections.append(dict(path=path, packet=packet_path, skeleton_data=binding['skeleton_data']['identity'],
                    atlas=binding['atlas']['identity'], current_master_pages=len(all_names), selected_pages=[r['Name'] for r in pages],
                    retained_npc_id=wrapper['npcId'], split_animation_names=wrapper['splitAnimationNames']))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/current_installed_output_proofs.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py', 'scripts/bind_current_existing_font_copies.py',
                 'scripts/bind_current_reindexed_control_subtrees.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/refresh_current_activity_weapon_loaders.py', 'scripts/replace_current_native_images.py'):
        installed.read(name)
    installed.verify()
    backup = work / 'activity-actor-wrappers-installed-preimage.zip'
    assert not backup.exists()
    with zipfile.ZipFile(backup, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in payloads:
            archive.writestr(path, installed.read(path))
            archive.writestr(path + '.meta', installed.read(path + '.meta'))
    with zipfile.ZipFile(backup) as archive:
        assert archive.testzip() is None
        for row in outputs:
            assert sha(archive.read(row['path'])) == row['previous_sha256']
            assert sha(archive.read(row['path'] + '.meta')) == row['meta_sha256']
    installed.verify()
    for path in payloads:
        # Installed resources are outputs after this point. Their authenticated
        # original bytes remain in the output previous_sha256 and backup.
        installed.inputs.pop(path)
    for path, updated in payloads.items():
        (ROOT / path).write_bytes(updated)
        assert sha((ROOT / path).read_bytes()) == sha(updated)
        assert sha((ROOT / (path + '.meta')).read_bytes()) == next(r['meta_sha256'] for r in outputs if r['path'] == path)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs, outputs=outputs,
        dependencies=list(installed.dependencies.values()), native_sources=native_sources, selections=selections, format_changed=False,
        operation='Refresh only existing activity/rank weapon skeleton wrappers to the 436 current master pages by reusing already-current atlas/loader placeholder instances. Authenticate complete current packet outputs and strict native skeleton/atlas/modifier fields, default mix, selected NPC identity and split-animation names. Keep all existing private page references and the 168 existing NPC page subset; extra unrelated NPC pages trigger no conversion. Every selected placeholder and reused material has complete current installed provenance and exact native identity. Preserve wrapper schema, all other fields, GUIDs and packet compatibility tags; no new assets or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated two weapon wrappers to 436 pages; bound two existing 168-page NPC wrappers.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.work.resolve(), args.selection_work.resolve())
