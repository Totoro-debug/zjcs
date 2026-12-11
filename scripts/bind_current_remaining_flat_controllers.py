"""Bind the existing star and butterfly controllers to complete current native graphs."""
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from inventory_resource_source_versions import records
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_battle_bgm_assets import sha, encode

RECEIPT = 'assets/reference/current-remaining-flat-controllers-source-manifest.json'
TARGETS = (
    ('unity/Assets/Official/ProfessionUI/Native/Animation/UI/StarTwinkleController.controller',
     'defaultpackage_assets_animation_ui.bundle', 'Animation/UI/StarTwinkleController.controller',
     'assets/reference/profession-ui/skill-resources-source-manifest.json',
     'assets/reference/current-existing-tab-motion-clips-source-manifest.json'),
    ('unity/Assets/Official/World/Map/14/NativeEnvironmentScene/Effect/Animation/Eff_Scene_Butterfly01.controller',
     'defaultpackage_share_59d476a8ec81fca5d04ff10b20762f4c.bundle', 'Effect/Animation/Eff_Scene_Butterfly01.controller',
     'assets/reference/official-map/map14-native-environment-scene-source-manifest.json',
     'assets/reference/current-identical-native-payloads-source-manifest.json'),
)


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion'
    export = json.loads(read((cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()))
    assert export['manifest'] == source.version
    exported = {r['path']: r for r in export['outputs']}

    def converted(relative):
        name = 'ExportedProject/Assets/' + relative
        raw = read((cache / 'native-export' / name).relative_to(ROOT).as_posix())
        assert sha(raw) == exported[name]['sha256']
        return raw

    with CurrentNativeApk(cache, source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == export['input_manifest_sha256']
        for path, bundle, relative, owner, provider in TARGETS:
            history, current = json.loads(read(owner)), json.loads(read(provider))
            assert current['manifest'] == source.version and current['apk_sha256'] == source.apk_sha256
            raw, meta = read(path), read(path + '.meta')
            assert any(p == path and digest in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
                       for p, digest, _, _, _ in records(history))
            docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
            root, = [i for i, d in docs.items() if 'AnimatorController' in d]
            name = docs[root]['AnimatorController']['m_Name']
            obj, = [o for o in apk.objects(bundle) if o.type.name == 'AnimatorController' and o.read().m_Name == name]
            native_binding = SimpleNamespace(recovery=SimpleNamespace(fields=lambda o: o.read_typetree(check_read=True)), objects={})
            subassets = verify_controller(native_binding, obj, docs, root)
            native_export = converted(relative)
            export_docs = documents(native_export.decode('utf-8-sig').replace('\r\n', '\n'))
            export_root, = [i for i, d in export_docs.items() if 'AnimatorController' in d]
            export_binding = SimpleNamespace(recovery=native_binding.recovery, objects={})
            verify_controller(export_binding, obj, export_docs, export_root)
            assert {identity(pointer(p, obj)) for p in pointers(obj.read_typetree(check_read=True))} == {
                identity(o) for o in native_binding.objects.values()}
            dependencies, aliases = [], {}
            for guid, clip in native_binding.objects.items():
                clip_path = str(Path(path).with_name(clip.read().m_Name + '.anim')).replace('\\', '/')
                payload, clip_meta = read(clip_path), read(clip_path + '.meta')
                record, = [r for r in current['outputs'] if r['path'] == clip_path]
                assert sha(payload) == record['sha256'] and sha(clip_meta) == record['meta_sha256']
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', clip_meta)[1].decode() == guid
                export_guid, = [g for g, o in export_binding.objects.items() if identity(o) == identity(clip)]
                aliases[export_guid] = guid
                if record.get('source'):
                    assert record['source'] == apk.provenance(clip)
                    assert record['object_sha256'] == sha(clip.get_raw_data())
                else:
                    clip_export = converted(str(Path(relative).with_name(clip.read().m_Name + '.anim')).replace('\\', '/'))
                    assert payload.replace(b'\r\n', b'\n') == clip_export.replace(b'\r\n', b'\n')
                    assert not list(pointers(clip.read_typetree(check_read=True)))
                dependencies.append(dict(path=clip_path, sha256=sha(payload), meta_sha256=sha(clip_meta),
                    receipt=provider, source=apk.provenance(clip), object_sha256=sha(clip.get_raw_data())))
            mapped = native_export.decode('utf-8-sig').replace('\r\n', '\n')
            for old_guid, new_guid in aliases.items():
                mapped = mapped.replace(old_guid, new_guid)
            assert documents(mapped) == docs, ('Full controller projection differs', path)
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), native_subassets=subassets,
                current_export_sha256=sha(native_export), animation_aliases=aliases, dependencies=dependencies))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        operation='Bind only the two existing star and environment butterfly AnimatorControllers. Complete current native states, ordered transitions, parameters, entry/default/exit branches and motions match each installed graph. Complete authenticated current exported YAML equals all installed serialized fields after exact actual AnimationClip GUID aliases. Referenced current installed clips have native object identity or complete export equality. Preserve same-format files, GUIDs, local IDs and importers without unused conversion or runtime validation. Prefab hierarchies, effects and script implementations retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound two remaining existing flat controllers to complete current projections.')


if __name__ == '__main__':
    bind()
