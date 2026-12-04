"""Refresh the installed raw partner controller records from their actual animators."""
import json
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from refresh_current_battle_bgm_assets import sha, encode


HISTORY = 'assets/reference/partner-native-battle-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-controller-records-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/NativePartners/'


def refresh():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, sources = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent partner controller record edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    historical = json.loads(read(HISTORY))
    assert historical['manifest'] == '884_156692'
    installed = {row['path']: row for row in historical['installed']}
    from official_source import OfficialSource
    source = OfficialSource()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for fighter in historical['fighters']:
            path = PREFIX + fighter['controller']
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw) == installed[path]['sha256'] or sha(raw.replace(b'\r\n', b'\n')) == installed[path]['sha256'], path
            objects = apk.objects(f"defaultpackage_assets_prefabs_ecentity_fight_fightnpc_{fighter['entityId']}.bundle")
            renderers = [obj for obj in objects if obj.type.name == 'MonoBehaviour' and
                obj.read(check_read=False).m_Script.read().m_ClassName == 'SkeletonMecanim']
            renderer, = renderers
            owner = renderer.read(check_read=False).m_GameObject.deref()
            animator, = [obj for obj in objects if obj.type.name == 'Animator' and obj.read().m_GameObject.path_id == owner.path_id]
            controller = animator.read().m_Controller.deref()
            current = json.loads(json.dumps(controller.read_typetree(), ensure_ascii=False, allow_nan=False))
            before = json.loads(raw)
            assert before == current, ('Current controller content differs; update its catalog aliases and actual clip bindings together', path)
            key = controller.assets_file.name + ':' + str(controller.path_id)
            sources[key] = dict(source=apk.provenance(controller), object_sha256=sha(controller.get_raw_data()),
                animator_source=apk.provenance(animator), animator_sha256=sha(animator.get_raw_data()),
                renderer_source=apk.provenance(renderer), renderer_sha256=sha(renderer.get_raw_data()),
                actual_clips=[dict(source=apk.provenance(clip.deref()), object_sha256=sha(clip.deref().get_raw_data()), name=clip.read().m_Name)
                    for clip in controller.read().m_AnimationClips])
            outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta), source_key=key,
                format='Existing complete raw AnimatorController JSON; identical current fields, state graph and actual animator binding'))
    read('scripts/refresh_current_partner_controller_records.py')
    read('scripts/current_native_apk.py')
    for row in outputs:
        inputs.pop(row['path'])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, native_objects=sources,
        operation='Compare the complete current AnimatorController trees selected through the actual existing partner Mecanim renderers and animators. Retain byte-identical installed JSON, paths and GUIDs. Same format, no runtime validation. Aliases and clip payloads retain their separately maintained binding/source scopes.')))
    print('Current partner controller records:', len(outputs), 'all retained unchanged', flush=True)


if __name__ == '__main__':
    refresh()
