"""Replace only the installed logical entity tag table, preserving its current schema."""
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from official_tables import Constructors
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/official-map/map14-native-display-data-source-manifest.json'
FOLDER = 'unity/Assets/Official/World/Map/14/NativeDisplayData/Resources/Map14/DisplayData/'
TABLE = FOLDER + 'map_logic_entity_tag.g.bytes'
CATALOG = FOLDER + 'catalog.json'
RECEIPT = 'assets/reference/official-map/current-map14-entity-tags-source-manifest.json'


def refresh():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    previous, = [r for r in history['outputs'] if r['path'] == TABLE]
    before, meta, catalog_raw = read(TABLE), read(TABLE + '.meta'), read(CATALOG)
    assert sha(before) == previous['sha256']
    catalog_meta = read(CATALOG + '.meta')
    catalog = json.loads(catalog_raw)
    entry, = [r for r in catalog['Entries'] if r['Resource'] == 'Map14/DisplayData/map_logic_entity_tag.g']
    assert entry['Sha256'] == sha(before)
    old, = [r for r in history['payloads'] if r['asset'] == '/Map/map_logic_entity_tag.g.bytes']
    constructors = Constructors(source.prepared_path / 'official-code')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        obj = apk.asset(old['bundle'], old['asset'])
        assert obj.type.name == 'TextAsset' and str(obj.path_id) == old['path_id']
        data = obj.read().m_Script
        after = data if isinstance(data, bytes) else data.encode('utf8', 'surrogateescape')
        old_rows = constructors.table(before, 'TbMapLogicEntityTagInfo')
        new_rows = constructors.table(after, 'TbMapLogicEntityTagInfo')
        assert old_rows and new_rows
        fields = {'Tag', 'MapClass', 'LogicId', 'EntityClass', 'IsRecordBlackbroad'}
        assert all(set(r) == fields for r in old_rows + new_rows)
        origin = apk.provenance(obj)
        object_hash = sha(obj.get_raw_data())
    paths = [constructors.source_root / (name + '.cs') for name in constructors.sources]
    inputs.update(source.verify_code_files(paths))
    console = 'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes'
    assert read(console) == (source.prepared_path / 'official-code/managed/decoded/Console.dll').read_bytes()
    entry['Sha256'] = sha(after)
    entry['SourceManifest'] = source.version
    payload = encode(catalog)
    if b'\r\n' in catalog_raw:
        payload = payload.replace(b'\n', b'\r\n')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
        outputs=[dict(path=TABLE, previous_sha256=sha(before), sha256=sha(after), meta_sha256=sha(meta),
            source=origin, object_sha256=object_hash),
            dict(path=CATALOG, previous_sha256=sha(catalog_raw), sha256=sha(payload), meta_sha256=sha(catalog_meta))],
        format='Existing complete Luban table read by the authenticated current constructor; all old/new rows have identical ordered primitive fields and consume the complete input. Existing extension, GUID and load path retained.',
        scope='Only the logical entity tag entry is current-tagged; map and area tables and the catalog root historical label are maintained separately.',
        operation='Direct same-format replacement of the installed logical entity tag table and its exact loading digest. Current table constructors and installed Console bytes share the authenticated selected source. No unused tables converted and no runtime version selection added.')
    (ROOT / TABLE).write_bytes(after)
    (ROOT / CATALOG).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Replaced existing logical entity tag table and synchronized its catalog digest.')


if __name__ == '__main__':
    refresh()
