"""Bind the two installed report tab clips through their identical official bundle."""
import json
import re
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode
from prepare_current_partner_native import documents

HISTORY = 'assets/reference/battle-hud/report-panels-source-manifest.json'
RECEIPT = 'assets/reference/battle-hud/current-report-tab-animations-source-manifest.json'


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    selected = [r for r in history['outputs'] if '/Public/TabBottomBarCell_' in r['path'] and r['path'].endswith(' 3.anim')]
    assert len(selected) == 2
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for row in selected:
            path = row['path']
            raw, meta = read(path), read(path + '.meta')
            assert row['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            assert row['meta_sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == row['guid']
            bundle = re.search(rb'assetBundleName: (\S+)', meta)[1].decode() + '.bundle'
            previous, = [r for r in history['bundle_inputs'] if r['name'] == bundle]
            fields, = [v['AnimationClip'] for v in documents(raw.decode().replace('\r\n', '\n')).values()]
            obj, = [o for o in apk.objects(bundle) if o.type.name == 'AnimationClip' and o.read().m_Name == fields['m_Name']]
            origin = apk.provenance(obj)
            assert origin['raw_sha256'] == previous['raw_sha256']
            assert origin['bundle_hash'] == previous['raw_md5']
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                source=origin, object_sha256=sha(obj.get_raw_data()), historical_output=row,
                format='Complete original official bundle bytes, installed AnimationClip and metadata unchanged; retain ordered references, local script bindings, GUID and object ID'))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()),
        inputs=[dict(path=p, sha256=h) for p, h in inputs.items()], outputs=outputs,
        operation='Bind only the two existing report tab animations to the selected APK/resource source using complete original bundle equality and historical installed output identities. Existing version-free loading and importer configuration retained; no new conversion or runtime validation required. Report prefabs and scripts maintain their independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound two existing report tab animations to the current identical official bundle.')


if __name__ == '__main__':
    bind()
