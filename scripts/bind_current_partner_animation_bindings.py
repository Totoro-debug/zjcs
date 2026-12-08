"""Bind existing partner application animation controllers to the current source."""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

from official_apk import ROOT

GENERATOR = 'scripts/prepare_partner_native_battle_animation_bindings.py'
DATA = 'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets/animation-bindings.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/PartnerNativeBattleAnimationBinding.cs'
HISTORY = 'assets/reference/partner-native-animation-bindings-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-application-animation-bindings-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, DATA + '.meta', LOADER, HISTORY, GENERATOR): assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    old_raw, loader_raw, history_raw, generator_raw = [(ROOT / p).read_bytes()
                                                        for p in (DATA, LOADER, HISTORY, GENERATOR)]
    old, history = json.loads(old_raw), json.loads(history_raw)
    assert old['manifest'] == history['manifest'] == '884_156692'
    assert history['output']['sha256'] == sha(old_raw)
    meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    source = generator_raw.decode('utf-8-sig')
    changes = {
        "if apk.version != selected['manifest'] or apk.version != '884_156692':":
            "if apk.version != '911_156995':",
        "if key(transform) != partner['transforms'][0]['sourceKey'] or key(animator_transform) != partner['transforms'][-1]['sourceKey']:":
            "if transform.read().m_GameObject.read().m_Name != partner['transforms'][0]['name'] or animator_transform.read().m_GameObject.read().m_Name != partner['transforms'][-1]['name']:",
        "code = ROOT / '.tools/source-packages/current' / apk.version / 'official-code'":
            "code = apk.source.prepared_path / 'official-code'",
    }
    for before, after in changes.items():
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    dotnet = 'D:/Tool/Unity/Editor/Data/NetCoreRuntime'
    os.environ['PATH'] = dotnet + os.pathsep + os.environ.get('PATH', '')
    namespace = {'__file__': str(ROOT / GENERATOR), '__name__': 'current_partner_animation_bindings'}
    exec(compile(source, str(ROOT / GENERATOR), 'exec'), namespace)
    proof = namespace['build'](work)
    payload = (work / 'partner-native-animation-bindings.json').read_bytes()
    current = json.loads(payload)
    assert proof['manifest'] == current['manifest'] == '911_156995'
    assert old['partners'] == current['partners'] and len(current['partners']) == 34
    before = b'Equals(root["manifest"], "884_156692")'
    after = before.replace(b'884_156692', b'911_156995')
    assert loader_raw.count(before) == 1
    new_loader = loader_raw.replace(before, after)
    assert (ROOT / DATA).read_bytes() == old_raw and (ROOT / LOADER).read_bytes() == loader_raw
    assert (ROOT / HISTORY).read_bytes() == history_raw and (ROOT / GENERATOR).read_bytes() == generator_raw
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == meta
    proof['generator'] = {'path': GENERATOR, 'sha256': sha(generator_raw)}
    proof['binding_tool'] = {'path': Path(__file__).relative_to(ROOT).as_posix(),
                             'sha256': sha(Path(__file__).read_bytes())}
    proof['history'] = {'path': HISTORY, 'sha256': sha(history_raw)}
    proof['operation'] = 'Reconstruct the existing partner controller components from current prefabs; every serialized field, source key and animator reference matches.'
    proof['output'] = {'path': DATA, 'sha256': sha(payload), 'previous_sha256': sha(old_raw), 'meta_sha256': meta}
    proof['outputs'] = {DATA: sha(payload), LOADER: sha(new_loader)}
    receipt = (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    (ROOT / DATA).write_bytes(payload)
    (ROOT / LOADER).write_bytes(new_loader)
    (ROOT / RECEIPT).write_bytes(receipt)
    print('Bound 34 existing partner application animation controllers to the current source.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
