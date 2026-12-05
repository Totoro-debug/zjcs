"""Refresh installed UI clips whose complete current fields differ only in weights."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess

from home_native_cache_verification import code_receipt_matches
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents
from refresh_current_trial_selection_animation import shape

TARGETS = (
    'unity/Assets/Official/Partners/UI/Card/Prefabs/UI/Npc/NpcPanelNpcItem_In.anim',
    'unity/Assets/Official/ProfessionUI/Native/AnimationClip/ProfessionPanel_LevelGo.anim',
    'unity/Assets/Official/ProfessionUI/Native/Prefabs/UI/Common/Other/SelAnimGo_Loop.anim',
    'unity/Assets/Official/World/Shared/NativeMiniMapMarkersCurrent/AnimationClip/MiniMapEntry_Loop.anim',
)
RECEIPT = 'assets/reference/current-existing-ui-clip-weights-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def without_weights(value):
    if isinstance(value, dict):
        result = {k: without_weights(v) for k, v in value.items()}
        if {'weightedMode', 'inWeight', 'outWeight'} <= result.keys():
            result['inWeight'] = result['outWeight'] = 0
        return result
    if isinstance(value, list): return [without_weights(v) for v in value]
    return value


def refresh(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    checkpoint_path = cache / 'native-export-source-manifest.json'
    checkpoint = json.loads(checkpoint_path.read_bytes())
    union = cache / 'source-manifest.json'
    assert checkpoint['manifest'] == source.version and checkpoint['input_manifest_sha256'] == sha(union.read_bytes())
    assert json.loads(union.read_bytes())['apk_sha256'] == source.apk_sha256
    assert code_receipt_matches(source.prepared_path / 'code-manifest.json', checkpoint['code_manifest_sha256'], source.version)
    binding_path = ROOT / 'assets/reference/character-creation/current-trial-selection-animation-source-manifest.json'
    binding = json.loads(binding_path.read_bytes())
    assert binding['manifest'] == source.version and binding['apk_sha256'] == source.apk_sha256
    # The existing complete current clip proof authenticates this exact exported
    # Image class reference and its counterpart in the installed UGUI package.
    assert len(binding['native_scripts']) == 2
    for path, digest in binding['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in binding['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    dirty = subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0')
    inputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in (checkpoint_path, union, binding_path)}
    outputs, writes = [], {}
    for path in TARGETS:
        assert path not in dirty and path + '.meta' not in dirty
        matches = [r for r in checkpoint['outputs'] if Path(r['path']).name == Path(path).name]
        native_row, = matches
        native = cache / 'native-export' / native_row['path']
        raw = native.read_bytes()
        assert sha(raw) == native_row['sha256']
        inputs[native.relative_to(ROOT).as_posix()] = sha(raw)
        mapped = raw.replace(b'{fileID: -765806418, guid: d3e719b59ab71ba3f6b398058c866280, type: 3}',
            b'{fileID: 11500000, guid: fe87c0e1cc204ed48ad3b37840f39efc, type: 3}')
        before, metadata = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
        old, current = (documents(v.decode('utf-8-sig')) for v in (before, mapped))
        assert set(old) == set(current) and len(old) == 1
        assert next(iter(old.values())).keys() == {'AnimationClip'}
        assert shape(old) == shape(current)
        assert without_weights(old) == without_weights(current)
        outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(mapped), meta_sha256=sha(metadata),
            native=dict(path=native.relative_to(ROOT).as_posix(), sha256=sha(raw)),
            image_reference_mapping=raw != mapped))
        writes[path] = mapped
        backup = work / 'clip-weight-preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(before)
    for path, digest in inputs.items(): assert sha((ROOT / path).read_bytes()) == digest
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace only the selected existing UI animation clips with individually authenticated current exports. Every typed field, object identity, curve target, key time/value/slope/mode, event and playback flag must match exactly after the established Image script mapping, except current inWeight/outWeight values. Retain complete current weights and existing metadata. Same format: no runtime validation; no unused conversion.')
    for path, payload in writes.items(): (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Refreshed existing same-format UI animation clips:', len(outputs), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    refresh(p.parse_args().work.resolve())
