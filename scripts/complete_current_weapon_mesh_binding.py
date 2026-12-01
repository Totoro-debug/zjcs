"""Bind the remaining existing weapon Mesh after separating the current prefab references."""
import json
from pathlib import Path
import re

from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_weapon_meshes import documents, same_native_fields
from replace_current_shader_supplements import encode


def complete():
    previous_path = 'assets/reference/current-weapon-meshes-source-manifest.json'
    previous_raw = (ROOT / previous_path).read_bytes()
    previous = json.loads(previous_raw)
    assert len(previous['pending']) == 1
    row = previous['pending'][0]
    path = row['path']
    source = OfficialSource()
    native = source.prepared_path / 'native-conversion/native-export/ExportedProject/Assets' / path.removeprefix(
        'unity/Assets/Official/Combat/WeaponPrefabs/Resources/Combat/WeaponPrefabs/')
    meta = Path(str(native) + '.meta').read_bytes()
    bundle = re.search(rb'(?m)^  assetBundleName: ([^\r\n]+)', meta)[1].decode().strip() + '.bundle'
    raw, installed_meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
    data, = documents(raw).values()
    assert data['__class__'] == 43 and data['__id__'] == 4300000
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        obj, = [o for o in apk.objects(bundle) if o.type.name == 'Mesh' and o.read().m_Name == data['Mesh']['m_Name']]
        same_native_fields(obj.read_typetree(check_read=True), data['Mesh'])
        current = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
        union = apk.native_union_identity
    prefabs_path = 'assets/reference/current-weapon-prefabs-source-manifest.json'
    prefab_raw = (ROOT / prefabs_path).read_bytes()
    prefabs = json.loads(prefab_raw)
    assert len(prefabs['roots']) == 390 and not prefabs['pending_dependencies']
    assert sha((ROOT / path).read_bytes()) == sha(raw) and sha((ROOT / (path + '.meta')).read_bytes()) == sha(installed_meta)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=previous_path, sha256=sha(previous_raw)), dict(path=prefabs_path, sha256=sha(prefab_raw)), union],
        generator=dict(path='scripts/complete_current_weapon_mesh_binding.py', sha256=sha(Path(__file__).read_bytes())),
        outputs=[dict(path=path, sha256=sha(raw), meta_sha256=sha(installed_meta), **current)],
        supersedes_pending=dict(receipt=previous_path, path=path),
        scope='Remaining existing Mesh only. Every current native Mesh field, binary buffer and Float32 value equals the installed asset. The current prefab references are already independently rebuilt; a new native mesh is reused from its own current installed dependency instead of overwriting this distinct old local binding. Retain identical data, GUID and path; no conversion or runtime validation.')
    target = ROOT / 'assets/reference/current-weapon-mesh-completion-source-manifest.json'
    assert not target.exists()
    target.write_bytes(encode(result))
    print('Completed existing weapon Mesh binding:', path, flush=True)


if __name__ == '__main__':
    complete()
