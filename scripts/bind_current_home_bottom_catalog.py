"""Bind the installed home bottom-bar catalog to current resources and events."""
import hashlib
import json
import re

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents


HISTORY = 'assets/reference/home-bottom-bar-native-source-manifest.json'
PREFABS = 'assets/reference/current-884-index-shifted-ui-prefabs-source-manifest.json'
TEXTS = 'assets/reference/current-home-text-catalogs-source-manifest.json'
TIPS = 'assets/reference/current-home-tip-graph-snapshots-source-manifest.json'
SPRITES = 'assets/reference/current-home-bottom-bar-images-source-manifest.json'
AUDIO = 'assets/reference/current-existing-native-audio-source-manifest.json'
CATALOG = 'unity/Assets/Game/Resources/Home/OfficialHomeBottomBarAssetCatalog.asset'
BASE = 'unity/Assets/Official/Home/UI/BottomBar/'
RECEIPT = 'assets/reference/current-home-bottom-catalog-source-manifest.json'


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

    history = json.loads(read(HISTORY))
    if history['manifest'] != '884_156692':
        raise ValueError('Historical bottom bar source changed')
    current = {}
    for path in (PREFABS, TEXTS, TIPS, SPRITES, AUDIO):
        current[path] = json.loads(read(path))
        if current[path]['manifest'] != source.version or current[path]['apk_sha256'] != source.apk_sha256:
            raise ValueError('A bottom bar dependency belongs to another source: ' + path)
    if not current[TIPS]['validation']['passed']:
        raise ValueError('Current tip graph snapshot has not passed its verification')
    for path in (CATALOG, CATALOG + '.meta'):
        if sha(read(path)) != history['installed_output_sha256'][path]:
            raise ValueError('The existing bottom bar catalog changed: ' + path)
    catalog = documents(read(CATALOG).decode('utf-8'))[11400000]['MonoBehaviour']
    dependencies = {}

    def verify(path, record, owner, pointer):
        digest = sha(read(path))
        if digest != record['sha256'] or guid(path) != pointer['guid']:
            raise ValueError('A current bottom bar reference changed: ' + path)
        if record.get('meta_sha256') and inputs[path + '.meta'] != record['meta_sha256']:
            raise ValueError('A current bottom bar metadata file changed: ' + path)
        dependencies[path] = dict(receipt=owner, sha256=digest, meta_sha256=inputs[path + '.meta'],
                                  guid=pointer['guid'])

    prefab_path = BASE + 'PublicBottomBar.prefab'
    prefab, = [row['output'] for row in current[PREFABS]['items'] if row['output']['path'] == prefab_path]
    text_path = BASE + 'home-bottom-bar-texts.json'
    text, = [row for row in current[TEXTS]['outputs'] if row['path'] == text_path]
    tip_path = BASE + 'home-bottom-tip-source-objects.json'
    tip, = [row for row in current[TIPS]['outputs'] if row['path'] == tip_path]
    verify(prefab_path, prefab, PREFABS, catalog['prefab'])
    verify(text_path, text, TEXTS, catalog['texts'])
    verify(tip_path, tip, TIPS, catalog['tipSourceObjects'])

    if len(catalog['sprites']) != 2 or len(catalog['sounds']) != 3:
        raise ValueError('The existing bottom bar mapping selection changed')
    original_sprites = history['dynamic_sprites']
    current_sprites = {row['path']: row for row in current[SPRITES]['outputs']}
    sprite_records = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current native input union changed')
        manifest_bytes = source.manifest_bytes('DefaultPackage', apk.archive)
        locations = {row['path']: row for row in read_asset_manifest(manifest_bytes)}
        for item in catalog['sprites']:
            old = original_sprites[item['guid']]
            if item['sprite'] != old['pointer']:
                raise ValueError('An existing dynamic sprite pointer changed')
            current_entry = locations[old['manifest_asset']['path']]
            if any(current_entry[key] != old['manifest_asset'][key] for key in ('address', 'path', 'guid', 'bundle')):
                raise ValueError('A current dynamic sprite address changed')
            local, = [row for row in history['reused'] if row['guid'] == item['sprite']['guid']]
            path = local['path']
            verify(path, current_sprites[path], SPRITES, item['sprite'])
            sprite_records.append(dict(local=path, current_manifest_entry=current_entry))

    module, = [row for row in current[AUDIO]['modules'] if row['conversion']['path'] == HISTORY]
    audio_outputs = {row['path']: row for row in current[AUDIO]['outputs']}
    for item in catalog['sounds']:
        audio, = [row for row in module['bindings'] if row['event_id'] == item['eventId']]
        if len(audio['outputs']) != 1:
            raise ValueError('A current bottom bar sound maps to multiple outputs')
        path = audio['outputs'][0]
        if audio_outputs[path]['guid'] != item['clip']['guid']:
            raise ValueError('A current bottom bar sound GUID changed')
        verify(path, audio_outputs[path], AUDIO, item['clip'])
    for path in ('official-source.json', 'scripts/bind_current_home_bottom_catalog.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_manifest.py', 'scripts/prepare_current_partner_native.py'):
        read(path)
    guid(CATALOG)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('A bottom bar source changed during verification: ' + path)
    return dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=CATALOG, sha256=inputs[CATALOG], meta_sha256=inputs[CATALOG + '.meta'])],
        official_asset_manifest_sha256=sha(manifest_bytes), dynamic_sprites=sprite_records,
        dependencies=dependencies,
        operation='Preserve the existing bottom bar catalog format and GUID. Bind its prefab, text, tip graph, current official dynamic sprite addresses and sound event outputs to their current source receipts.')


def main():
    receipt = build()
    target = ROOT / RECEIPT
    if target.exists():
        raise ValueError('Preserve the existing current bottom bar catalog receipt')
    target.write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound the existing bottom bar catalog and', len(receipt['dependencies']), 'current dependencies', flush=True)


if __name__ == '__main__':
    main()
