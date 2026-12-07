"""Bind existing pointer-free monster animation clips to identical current originals."""
import collections
import hashlib
import json
from pathlib import Path

from bind_current_region_label_graphs import pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_battle_game_animators import documents


BASE = 'unity/Assets/Official/Combat/NativeMonsters/animators/'
HISTORY = 'assets/reference/battle-animation/live-monsters-source-manifest.json'
STATE_RECEIPT = 'assets/reference/battle-animation/current-monster-animator-bindings-source-manifest.json'
STATE_CONFIG = 'unity/Assets/Game/Resources/Combat/monster-animator-bindings.json'
RECEIPT = 'assets/reference/battle-animation/current-monster-animation-clips-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource()
    if source.version != '911_156995':
        raise ValueError('Review the selected monster animation source')
    inputs = {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    states = json.loads(read(STATE_RECEIPT))
    config = json.loads(read(STATE_CONFIG))
    state_output, = [row for row in states['outputs'] if row['path'] == STATE_CONFIG]
    if (history['manifest'] != '884_156692' or states['manifest'] != source.version
            or states['apk_sha256'] != source.apk_sha256 or config['manifest'] != source.version
            or inputs[STATE_CONFIG] != state_output['sha256']):
        raise ValueError('Existing current monster state receipt differs')
    if sha(read(STATE_CONFIG + '.meta')) != state_output['meta_sha256']:
        raise ValueError('Existing current monster state metadata differs')
    selected = {}
    for actor in states['originals']:
        for clip in actor['clips']:
            path = clip['path']
            if not path.startswith(BASE) or not path.endswith('.anim'):
                raise ValueError('A selected monster clip is outside the existing animation directory')
            if path in selected and selected[path] != clip:
                raise ValueError('An existing monster clip has ambiguous source identities: ' + path)
            selected[path] = clip
    expected_paths = {BASE + state['clip'].removeprefix('animators/')
                      for model in config['models'] for state in model['states'] if state['clip']}
    if set(selected) != expected_paths:
        raise ValueError('Selected current clips differ from the installed state bindings')

    cache = source.prepared_path / 'native-conversion'
    groups = collections.defaultdict(list)
    for row in selected.values():
        groups[row['source']['bundle']].append(row)
    extraction = history['source_extraction']
    outputs = []
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        if sha(read(union['path'])) != union['sha256']:
            raise ValueError('Current original bundle union differs')
        for bundle, rows in sorted(groups.items()):
            objects = {(obj.assets_file.name.lower(), str(obj.path_id)): obj for obj in apk.objects(bundle)
                       if obj.type.name == 'AnimationClip'}
            for row in rows:
                path = row['path']
                obj = objects[(row['cab'].lower(), row['source']['path_id'])]
                if (apk.provenance(obj) != row['source'] or sha(obj.get_raw_data()) != row['sha256']
                        or row['source']['manifest'] != source.version):
                    raise ValueError('Current original monster clip differs: ' + path)
                native_key = 'ExportedProject/Assets/' + path.removeprefix(BASE)
                native = extraction['nativeAnimatorSources'][native_key]
                original = extraction['sources'][native['original']]
                old_cab, old_id = native['original'].rsplit(':', 1)
                if (row['original'] != native['original'] or obj.assets_file.name.lower() != old_cab.lower()
                        or obj.path_id != int(old_id) or sha(obj.get_raw_data()) != original['payload_sha256']):
                    raise ValueError('Current and historical original clip identities or bytes differ: ' + path)
                if any(value['m_PathID'] for value in pointers(obj.read_typetree())):
                    raise ValueError('Resolve the current original clip object references: ' + path)
                raw = read(path)
                meta = read(path + '.meta')
                if sha(raw) != history['outputs'][path] or sha(meta) != history['outputs'][path + '.meta']:
                    raise ValueError('Existing monster clip or metadata changed: ' + path)
                local, = documents(raw).values()
                original_clip = obj.read()
                if (local['m_Name'] != original_clip.m_Name
                        or abs(local['m_AnimationClipSettings']['m_StopTime'] - original_clip.m_MuscleClip.m_StopTime) > .000001):
                    raise ValueError('Existing monster clip name or duration differs: ' + path)
                outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                    historical_original=native['original'], original_sha256=sha(obj.get_raw_data()),
                    source=apk.provenance(obj), cab=obj.assets_file.name,
                    historical_native_sha256=native['sha256'], non_null_object_references=0))

    for path in ('scripts/bind_current_monster_animation_clips.py', 'scripts/bind_current_region_label_graphs.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/prepare_battle_game_animators.py'):
        read(path)
    for path, expected in inputs.items():
        if sha((ROOT / path).read_bytes()) != expected:
            raise ValueError('Monster animation source changed during extraction: ' + path)
    target = ROOT / RECEIPT
    if target.exists():
        raise ValueError('Preserve the existing current monster animation receipt')
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        operation='For each existing state-referenced monster clip, verify the actual current native object identity, complete bytes and absence of non-null object references against its historical original. Preserve the identical installed Unity clip, format, GUID and metadata without converting unused assets.')
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Bound existing identical monster animation clips to current originals:', len(outputs))


if __name__ == '__main__':
    build()
