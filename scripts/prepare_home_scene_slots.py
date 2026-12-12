"""Extract the official main scene's outdoor furniture and theme slot hierarchies."""
from official_source import current_version
import hashlib
import json
import re
from pathlib import Path

from UnityPy.classes.PPtr import PPtr
from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT
from official_source import OfficialSource


DEST = ROOT / 'unity/Assets/Game/Resources/Home/native-scene-slots.json'
THEMES = ROOT / 'unity/Assets/Game/Resources/Home/native-theme-slots.json'
RECEIPT = ROOT / 'assets/reference/home-scene-slots-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected main-city slots and entity registry source')
    code = source.prepared_path / 'official-code/client-source'
    registry_sources = source.verify_code_files([code / (name + '.cs') for name in (
        'HomeEntityManager', 'HomeEntityManagerMono', 'HomeEntityDataProvider', 'Home.Furniture/HomeEntityNodeRegister',
        'HomePlayable/TimelinePlayable')])
    apk = Apk.current()
    proofs = []
    try:
        objects = apk.objects('defaultpackage_assets_scenes_main.bundle')
        schemas = CurrentSchemas()
        manager, = [obj for obj in objects if obj.type.name == 'MonoBehaviour' and
                    obj.read(check_read=False).m_Script.deref().read(check_read=False).m_ClassName == 'HomeEnvironmentManagerMono']
        def pointer(value, owner):
            return PPtr(**value, assetsfile=owner.assets_file).deref()
        playable = pointer(schemas.read(manager)['HomeTimeDriver']['Playable'], manager)
        timeline = pointer(schemas.read(playable)['DefaultTimelineAsset'], playable)
        timeline_data = schemas.read(timeline)
        if timeline_data['m_DurationMode'] != 0:
            raise ValueError('Migrate the selected timeline duration mode explicitly')
        tracks = [pointer(value, timeline) for value in timeline_data['m_Tracks']]
        clip_ends = []
        for track in tracks:
            fields = schemas.read(track)
            if fields.get('m_Children') or len(fields['m_Clips']) != 1:
                raise ValueError('Migrate additional original home timeline tracks explicitly')
            clip_ends.extend(float(clip['m_Start']) + float(clip['m_Duration']) for clip in fields['m_Clips'])
        duration = max(clip_ends)
        runtime_timeline = ROOT / 'unity/Assets/Game/Resources/Home/HomeNativeEnvironmentAssets.asset'
        configured_duration = float(re.search(r'(?m)^  Duration: ([0-9.]+)$', runtime_timeline.read_text('utf8'))[1])
        if duration != configured_duration:
            raise ValueError('The retained shared timeline duration differs from the selected original')
        for obj in (manager, playable, timeline, *tracks):
            proofs.append(dict(source=apk.provenance(obj), type=obj.type.name, sha256=sha(obj.get_raw_data())))
        def find_root(name):
            roots = [obj for obj in objects if obj.type.name == 'GameObject' and obj.read().m_Name == name]
            candidates = [pair.component.deref() for root in roots for pair in root.read().m_Component
                          if pair.component.deref().type.name == 'Transform']
            transform, = [value for value in candidates
                          if value.read().m_Father.read().m_GameObject.read().m_Name == 'Home']
            return transform

        def node(obj):
            value = obj.read()
            go = value.m_GameObject.deref()
            game = go.read()
            for original in (obj, go):
                proofs.append(dict(source=apk.provenance(original), type=original.type.name,
                                   sha256=sha(original.get_raw_data())))
            return dict(name=game.m_Name,
                        position=[getattr(value.m_LocalPosition, key) for key in 'xyz'],
                        rotation=[getattr(value.m_LocalRotation, key) for key in 'xyzw'],
                        scale=[getattr(value.m_LocalScale, key) for key in 'xyz'],
                        children=[node(child.deref()) for child in value.m_Children])

        outputs = []
        for target, name, identity in ((DEST, 'NormalFurniture', 'scene'), (THEMES, 'Theme', 'theme')):
            data = dict(root=node(find_root(name)))
            target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
            meta = Path(str(target) + '.meta')
            if not meta.exists():
                token = hashlib.md5(('zjcs:home-native-' + identity + '-slots').encode()).hexdigest()
                meta.write_text('fileFormatVersion: 2\nguid: ' + token
                                + '\nTextScriptImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
            outputs.extend((target, meta))
        inputs = [Path(__file__), ROOT / 'scripts/official_apk.py', ROOT / 'scripts/official_source.py',
                  ROOT / 'scripts/current_component_schemas.py', runtime_timeline]
        receipt = dict(manifest=apk.version, source_objects=proofs,
                       registry_sources=registry_sources,
                       timeline_duration=duration,
                       inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in inputs},
                       outputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in outputs},
                       scope='Exact outdoor furniture and theme slot Transform subtrees under the original Home scene; no building completion assertion.')
        RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
        print('Prepared original outdoor furniture and theme slots')
    finally:
        apk.reader.close()


if __name__ == '__main__':
    prepare()
