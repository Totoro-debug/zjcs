"""Bind the remaining installed recorded clip from a changed containing bundle."""
import argparse
import json
from pathlib import Path
import subprocess

import UnityPy

from bind_current_materials import pointers
from bind_current_map14_unchanged_entity_timelines import HISTORY, FIELDS, NATIVE, BASE
from current_native_apk import CurrentNativeApk
from official_apk import Apk
from official_source import OfficialSource, ROOT
from prepare_current_partner_native import pointer
from refresh_current_battle_bgm_assets import sha, encode

RECEIPT = 'assets/reference/official-map/current-map14-recorded-clip-source-manifest.json'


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

    history, fields, native = [json.loads(read(p)) for p in (HISTORY, FIELDS, NATIVE)]
    path = BASE + 'Timeline/Recorded_0.anim'
    rows = [r for r in fields['bindings'] if r['path'].endswith('/Timeline/Recorded_0.anim')]
    binding, = rows
    serialized, = [r for r in native['serialized_files'] if r['serialized_file'].lower() == binding['cab']]
    old, = [r for r in native['inputs'] if r['name'] == serialized['source']]
    download = work / (old['raw_md5'] + '.bundle')
    raw = read(download.relative_to(ROOT).as_posix())
    assert sha(raw) == old['raw_sha256']
    environment = UnityPy.load(Apk.decode(raw))
    before, = [o for o in environment.objects if o.path_id == binding['path_id'] and o.assets_file.name.lower() == binding['cab']]
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        after, = [o for o in apk.objects(old['name']) if o.path_id == before.path_id and o.assets_file.name.lower() == binding['cab']]
        assert before.type.name == after.type.name == 'AnimationClip'
        assert before.get_raw_data() == after.get_raw_data()
        references = []
        before_pointers = list(pointers(before.read_typetree(check_read=True)))
        after_pointers = list(pointers(after.read_typetree(check_read=True)))
        assert before_pointers == after_pointers
        for previous, current in zip(before_pointers, after_pointers):
            left, right = pointer(previous, before), pointer(current, after)
            assert left.type.name == right.type.name == 'MonoScript'
            assert left.get_raw_data() == right.get_raw_data()
            references.append(dict(source=apk.provenance(right), object_sha256=sha(right.get_raw_data()),
                type=right.read().m_ClassName))
        origin = apk.provenance(after)
        object_hash = sha(after.get_raw_data())
    payload, meta = read(path), read(path + '.meta')
    for name, raw in ((path, payload), (path + '.meta', meta)):
        row, = [r for r in history['outputs'] if r['path'] == name]
        assert row['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
    assert any(r['path'] == binding['path'] for r in history['templates'])
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
        outputs=[dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), source=origin,
            object_sha256=object_hash, historical_source=old, historical_binding=binding,
            script_references=references)],
        operation='Bind only the installed Recorded_0 AnimationClip through its exact historical native subasset mapping. The containing bundle changed, but the complete current clip bytes and all referenced script objects equal the authenticated historical original objects. Installed payload and metadata still equal the native conversion receipt. Preserve same-format file, curves, ID and GUID without unused conversion or runtime validation; script implementations, containing Timeline tracks and other dependencies retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound the existing recorded clip through complete current original-object equality.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
