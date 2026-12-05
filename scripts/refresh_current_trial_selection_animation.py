"""Replace the installed trial selection clip with the same-format current clip."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents

TARGET = 'unity/Assets/Game/Resources/CharacterCreation/Trial/SelAnimGo_Loop.anim'
RECEIPT = 'assets/reference/character-creation/current-trial-selection-animation-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def shape(value):
    if isinstance(value, dict): return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list): return [shape(v) for v in value]
    if isinstance(value, (float, int)) and not isinstance(value, bool): return 'number'
    return type(value).__name__


def refresh(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0')
    assert TARGET not in dirty and TARGET + '.meta' not in dirty
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = cache / 'native-export-source-manifest.json'
    checkpoint = json.loads(checkpoint_path.read_bytes())
    union = cache / 'source-manifest.json'
    assert checkpoint['manifest'] == source.version and checkpoint['input_manifest_sha256'] == sha(union.read_bytes())
    assert json.loads(union.read_bytes())['apk_sha256'] == source.apk_sha256
    assert code_receipt_matches(source.prepared_path / 'code-manifest.json', checkpoint['code_manifest_sha256'], source.version)
    name = 'ExportedProject/Assets/Prefabs/UI/Common/Other/SelAnimGo_Loop.anim'
    native = cache / 'native-export' / name
    current = native.read_bytes()
    assert sha(current) == next(r['sha256'] for r in checkpoint['outputs'] if r['path'] == name)
    with CurrentNativeApk(cache, source.version) as apk:
        root = apk.asset('prefabs_ui_common', '/SelAnimGo.prefab')
        animation, = [r for pair in root.read().m_Component if (r := pair.component.deref()).type.name == 'Animation']
        clip, = [p.deref() for p in animation.read().m_Animations if p.read().m_Name == 'SelAnimGo_Loop']
        scripts = []
        for curve in clip.read().m_FloatCurves:
            if curve.script.m_PathID:
                script = curve.script.deref()
                info = script.read()
                assert (info.m_ClassName, info.m_Namespace, info.m_AssemblyName) == ('Image', 'UnityEngine.UI', 'UnityEngine.UI')
                scripts.append(dict(source=apk.provenance(script), sha256=sha(script.get_raw_data())))
        assert len(scripts) == 2
        origin = dict(source=apk.provenance(clip), sha256=sha(clip.get_raw_data()))
    image = ROOT / 'unity/Library/PackageCache/com.unity.ugui@1.0.0/Runtime/UI/Core/Image.cs'
    assert re.search(r'public\s+class\s+Image\s*:', image.read_text(encoding='utf-8-sig'))
    image_meta = Path(str(image) + '.meta')
    assert re.search(rb'(?m)^guid: fe87c0e1cc204ed48ad3b37840f39efc\r?$', image_meta.read_bytes())
    mapped, count = re.subn(rb'\{fileID: -765806418, guid: d3e719b59ab71ba3f6b398058c866280, type: 3\}',
        b'{fileID: 11500000, guid: fe87c0e1cc204ed48ad3b37840f39efc, type: 3}', current)
    assert count == 2
    before = (ROOT / TARGET).read_bytes()
    a, b = (documents(raw.decode('utf-8-sig')) for raw in (before, mapped))
    assert shape(a) == shape(b) and set(a) == {7400000}
    old, new = a[7400000]['AnimationClip'], b[7400000]['AnimationClip']
    assert {k: v for k, v in old.items() if k != 'm_FloatCurves'} == {k: v for k, v in new.items() if k != 'm_FloatCurves'}
    for left, right in zip(old['m_FloatCurves'], new['m_FloatCurves']):
        assert {k: v for k, v in left.items() if k != 'curve'} == {k: v for k, v in right.items() if k != 'curve'}
        for x, y in zip(left['curve']['m_Curve'], right['curve']['m_Curve']):
            assert {k: v for k, v in x.items() if k not in ('inWeight', 'outWeight')} == {k: v for k, v in y.items() if k not in ('inWeight', 'outWeight')}
    meta = (ROOT / (TARGET + '.meta')).read_bytes()
    inputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in (native, checkpoint_path, union, image, image_meta, ROOT / 'official-source.json')}
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        native_clip=origin, native_scripts=scripts,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(mapped), meta_sha256=sha(meta))],
        operation='Replace only the existing selection animation with the authenticated current complete clip, mapping its two verified UnityEngine.UI.Image script references to the installed package type. Preserve object ID, native curve targets, keys, flags, sample rate, events, field/type layout and local resource GUID. Current curve weights replace the old zero values. Same format requires no runtime validation; no unused conversion.')
    (work / 'trial-selection-animation-before.anim').write_bytes(before)
    assert (ROOT / TARGET).read_bytes() == before
    for name, digest in inputs.items(): assert sha((ROOT / name).read_bytes()) == digest
    (ROOT / TARGET).write_bytes(mapped)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced existing current trial selection clip; same serialized format.', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    refresh(p.parse_args().work.resolve())
