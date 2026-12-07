"""Bind the installed acceleration-window catalog and bubble actor wrappers."""
import hashlib
import json
import re
import struct
import urllib.request
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents


HISTORY = 'assets/reference/home-fast-hangup-progress-native-source-manifest.json'
PACKETS = 'assets/reference/current-existing-ui-skeleton-packets-source-manifest.json'
PREFAB = 'assets/reference/current-home-fast-hangup-progress-prefab-source-manifest.json'
DEPENDENCIES = 'assets/reference/current-identical-native-assets-source-manifest.json'
TEXTS = 'assets/reference/current-home-text-catalogs-source-manifest.json'
RECEIPT = 'assets/reference/current-home-fast-hangup-actor-bindings-source-manifest.json'
BASE = 'unity/Assets/Official/Home/UI/FastHangUpProgress/'
CATALOG = 'unity/Assets/Game/Resources/Home/OfficialHomeFastHangUpProgressAssetCatalog.asset'
ATLAS = BASE + 'ActorData/d5e466e0c4966710.asset'
SKELETON = BASE + 'ActorData/09819bb8ccc67e9d.asset'
PACKET = BASE + 'ActorData/09819bb8ccc67e9d.bytes'
PREFAB_PATH = BASE + 'FastHangUpProgressBarDialog.prefab'
TEXT_PATH = BASE + 'home-fast-hangup-progress-texts.json'
MATERIAL = BASE + 'AppearanceAssets/UI/bubble_09/bubble_09_Material.mat'
TEXTURE = BASE + 'Converted/735c8fe1f35eadb5.asset'
SELECTOR = 'cab-05fe1e4d4cbb6f217cc47b59e92deb23:6502585130963416902'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected official source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def guid(path):
        match = re.search(rb'^guid: ([0-9a-f]{32})\s*$', read(path + '.meta'), re.MULTILINE)
        if not match:
            raise ValueError('Missing or invalid Unity GUID: ' + path)
        return match.group(1).decode()

    def asset(path):
        return documents(read(path).decode('utf-8'))[11400000]['MonoBehaviour']

    history = json.loads(read(HISTORY))
    if history['manifest'] != '884_156692':
        raise ValueError('Historical progress-window source changed')
    current = {}
    for path in (PACKETS, PREFAB, DEPENDENCIES, TEXTS):
        current[path] = json.loads(read(path))
        if current[path]['manifest'] != source.version or current[path]['apk_sha256'] != source.apk_sha256:
            raise ValueError('Current dependency belongs to another source: ' + path)
    prefab_receipt = current[PREFAB]
    if (not prefab_receipt['installed'] or not prefab_receipt['validation']['visual_inspected']
            or prefab_receipt['output']['path'] != PREFAB_PATH):
        raise ValueError('Current progress-window prefab was not installed and verified')
    dependency_outputs = {PREFAB_PATH: prefab_receipt['output']}
    for receipt_path, paths in ((PACKETS, (PACKET,)), (DEPENDENCIES, (MATERIAL, TEXTURE)), (TEXTS, (TEXT_PATH,))):
        for path in paths:
            matches = [row for row in current[receipt_path]['outputs'] if row['path'] == path]
            if len(matches) != 1:
                raise ValueError('A current actor dependency is missing or ambiguous: ' + path)
            dependency_outputs[path] = matches[0]
    for path, row in dependency_outputs.items():
        if sha(read(path)) != row['sha256'] or sha(read(path + '.meta')) != row['meta_sha256']:
            raise ValueError('Current actor dependency changed: ' + path)
    packet = dependency_outputs[PACKET]
    binding = packet['source_binding']
    if packet['format_change'] or binding['skeleton_data']['identity'] != history['native_skeleton_inputs']['actors'][0]['source']:
        raise ValueError('The current skeleton packet binding or format changed')
    original = history['native_skeleton_inputs']['sources']
    if binding['atlas']['identity'] not in original or binding['skeleton']['identity'] not in original:
        raise ValueError('The current skeleton packet source identities changed')
    output_paths = (CATALOG, ATLAS, SKELETON)
    for path in output_paths:
        for name in (path, path + '.meta'):
            if sha(read(name)) != history['installed_output_sha256'][name]:
                raise ValueError('The existing actor wrapper changed: ' + name)

    catalog, atlas, skeleton = asset(CATALOG), asset(ATLAS), asset(SKELETON)
    if (catalog['progressPrefab']['guid'] != guid(PREFAB_PATH) or catalog['texts']['guid'] != guid(TEXT_PATH)
            or atlas['m_Name'] != binding['atlas']['fields']['m_Name']
            or atlas['sourcePath'] != 'AppearanceAssets/UI/bubble_09/bubble_09_Atlas.asset'
            or [item['guid'] for item in atlas['materials']] != [guid(MATERIAL)]
            or skeleton['m_Name'] != binding['skeleton_data']['fields']['m_Name']
            or skeleton['payload']['guid'] != guid(PACKET)
            or skeleton['defaultMix'] != binding['skeleton_data']['fields']['defaultMix']
            or len(skeleton['pages']) != 1 or skeleton['pages'][0]['Name'] != 'bubble_09'
            or skeleton['pages'][0]['Placeholder']['guid'] != guid(TEXTURE)):
        raise ValueError('The installed wrapper fields do not match the current original bindings')
    for path in output_paths:
        guid(path)

    selector_source = original[SELECTOR]['source']
    bundle_file = selector_source['bundle_hash'] + '.bundle'
    old_url = 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + bundle_file
    cache = ROOT / '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage' / bundle_file
    if cache.is_file():
        raw = cache.read_bytes()
    else:
        with urllib.request.urlopen(old_url, timeout=30) as response:
            raw = response.read()
    if (len(raw) != selector_source['raw_size'] or sha(raw) != selector_source['raw_sha256']
            or hashlib.md5(raw).hexdigest() != selector_source['bundle_hash']):
        raise ValueError('Historical selector bundle differs from its receipt')
    old_env = UnityPy.load(Apk.decode(raw))
    old_selector, = [obj for obj in old_env.objects if str(obj.path_id) == selector_source['path_id']]
    objects = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current native input union changed')
        for identity, row in original.items():
            cab, path_id = identity.rsplit(':', 1)
            matches = [obj for obj in apk.objects(row['source']['bundle'])
                       if obj.assets_file.name.lower() == cab.lower() and str(obj.path_id) == path_id]
            if len(matches) != 1 or sha(matches[0].get_raw_data()) != row['payload_sha256']:
                raise ValueError('Current actor original changed: ' + identity)
            obj = matches[0]
            provenance = apk.provenance(obj)
            if identity != SELECTOR and (provenance['bundle_hash'] != row['source']['bundle_hash']
                    or provenance['raw_sha256'] != row['source']['raw_sha256']):
                raise ValueError('The current original actor bundle changed: ' + identity)
            objects.append(dict(identity=identity, type=obj.type.name, original_sha256=row['payload_sha256'], source=provenance))
            if identity == SELECTOR:
                selector = obj
        if old_selector.get_raw_data() != selector.get_raw_data():
            raise ValueError('Current actor selector differs')
        raw_selector = selector.get_raw_data()
        target_id = int(binding['skeleton_data']['identity'].rsplit(':', 1)[1])
        pointers = [(offset, *struct.unpack_from('<iq', raw_selector, offset))
                    for offset in range(0, len(raw_selector) - 11, 4)
                    if struct.unpack_from('<iq', raw_selector, offset)[1] == target_id]
        if len(pointers) != 1:
            raise ValueError('The original actor selector pointer is ambiguous')
        offset, file_id, _ = pointers[0]
        if file_id <= 0 or file_id > min(len(old_selector.assets_file.externals), len(selector.assets_file.externals)):
            raise ValueError('The original actor selector pointer is invalid')
        old_target = old_selector.assets_file.externals[file_id - 1].path
        new_target = selector.assets_file.externals[file_id - 1].path
        target_cab = binding['skeleton_data']['identity'].rsplit(':', 1)[0]
        if old_target.lower() != new_target.lower() or not new_target.lower().endswith('/' + target_cab):
            raise ValueError('The current actor selector points at a different serialized file')

    for path in ('official-source.json', 'scripts/bind_current_fast_hangup_actor_assets.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/prepare_current_partner_native.py'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('An actor binding source changed during verification: ' + path)
    outputs = [dict(path=path, sha256=inputs[path], meta_sha256=inputs[path + '.meta']) for path in output_paths]
    return dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        originals=objects, selector_pointer=dict(offset=offset, file_id=file_id, path_id=str(target_id),
        historical_external=old_target, current_external=new_target, historical_source=selector_source,
        historical_url=old_url),
        dependencies={path: dict(sha256=row['sha256'], meta_sha256=row['meta_sha256'])
                      for path, row in dependency_outputs.items()},
        operation='Bind the existing acceleration-window catalog and two bubble actor wrappers to the current verified prefab, text catalog, skeleton packet, material and texture. Preserve the existing Unity serialization, local GUIDs and historical native-export source alias.')


def main():
    receipt = build()
    target = ROOT / RECEIPT
    if target.exists():
        raise ValueError('Preserve the existing current actor binding receipt')
    target.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound acceleration-window catalog and actor wrappers:', len(receipt['outputs']), flush=True)


if __name__ == '__main__':
    main()
