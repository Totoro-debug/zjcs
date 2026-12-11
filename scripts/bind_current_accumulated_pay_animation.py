"""Bind the existing accumulated-pay opening animation to its current native object."""
import argparse
import json
from pathlib import Path
import subprocess

import UnityPy

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from official_apk import Apk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode
from replace_current_remaining_normal_clips import clip

HISTORY = 'assets/reference/commerce-components/accumulated-panel-animation-source-manifest.json'
ASSET = 'unity/Assets/Official/Commerce/Art/animations/AccumulatedPayPanel_Show.anim'
RECEIPT = 'assets/reference/commerce-components/current-accumulated-panel-animation-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    raw, meta = read(ASSET), read(ASSET + '.meta')
    assert history['outputs'][ASSET] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
    assert history['outputs'][ASSET + '.meta'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
    old_bundle = read((work / (history['input_md5'] + '.bundle')).relative_to(ROOT).as_posix())
    assert sha(old_bundle) == history['input_sha256']
    environment = UnityPy.load(Apk.decode(old_bundle))
    before, = [o for o in environment.objects if str(o.path_id) == history['path_id']]
    export_path = source.prepared_path / 'native-conversion/native-export-source-manifest.json'
    export = json.loads(read(export_path.relative_to(ROOT).as_posix()))
    assert export['manifest'] == source.version
    exported, = [r for r in export['outputs'] if r['path'] == 'ExportedProject/Assets/AnimationClip/AccumulatedPayPanel_Show.anim']
    converted_path = source.prepared_path / 'native-conversion/native-export' / exported['path']
    converted = read(converted_path.relative_to(ROOT).as_posix())
    assert sha(converted) == exported['sha256']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union_raw = read(apk.native_union_identity['path'])
        assert export['input_manifest_sha256'] == sha(union_raw)
        after, = [o for o in apk.objects('defaultpackage_assets_prefabs_ui_pay_accumulatedpay.bundle')
                  if str(o.path_id) == history['path_id']]
        assert before.type.name == after.type.name == 'AnimationClip'
        assert before.get_raw_data() == after.get_raw_data()
        assert not list(pointers(after.read_typetree(check_read=True)))
        assert after.read().m_Name == history['object']
        origin, object_hash = apk.provenance(after), sha(after.get_raw_data())
    installed_fields, current_fields = clip(raw), clip(converted)
    assert installed_fields['m_Legacy'] == 1 and current_fields['m_Legacy'] == 0
    current_fields['m_Legacy'] = 1
    assert installed_fields == current_fields
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
        outputs=[dict(path=ASSET, sha256=sha(raw), meta_sha256=sha(meta), source=origin,
            object_sha256=object_hash, historical_native_sha256=sha(before.get_raw_data()),
            current_export=exported, adaptation='Retain m_Legacy=1 for the existing Animation consumer; all other complete clip fields equal the current official conversion.')],
        operation='Bind only the already installed accumulated-pay opening AnimationClip. Current complete original bytes equal the authenticated historical object, with no non-null dependencies; existing installed payload and importer still equal their historical conversion receipt. Complete current exported curves, bindings, events and settings equal the installed projection after its documented legacy-player flag adaptation. Retain identical-format file, GUID and local ID without conversion or runtime validation; panel hierarchy and single-player commerce rules retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound the existing accumulated-pay opening clip to the current complete native object.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
