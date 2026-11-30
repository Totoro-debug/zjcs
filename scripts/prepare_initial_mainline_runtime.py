"""Bind the recovered initial mainline to the shared Home dialogue and guide runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import wave

from official_apk import Apk, ROOT
from current_component_schemas import CurrentSchemas
from UnityPy.classes.PPtr import PPtr
from official_source import OfficialSource
from official_bundle_reader import OfficialBundleReader
from prepare_character_creation_opening_audio import parse_pck
from prepare_current_home_furniture_story_audio import audio_meta
from prepare_unity_map11_dialogue_audio import event_actions
from prepare_unity_map13_sources import encode, meta
from prepare_partner_input_dialog import metadata

SOURCE = ROOT / 'unity/Assets/Official/Home/Source/initial-mainline-stories.json'
SOURCE_RECEIPT = ROOT / 'assets/reference/character-creation/initial-mainline-source-manifest.json'
CATALOG = ROOT / 'unity/Assets/StreamingAssets/Home/initial-tutorials.json'
ASSET = ROOT / 'unity/Assets/Game/Resources/Home/HomeInitialMainlineStoryAssets.asset'
AUDIO = ROOT / 'unity/Assets/Official/Home/InitialMainlineAudio'
RECEIPT = ROOT / 'assets/reference/character-creation/initial-mainline-runtime-source-manifest.json'
GUIDES = ('FirstStory', 'RepaireFurniture2', 'InitialWeapon', 'FirstWearEquip', 'FirstEquipSkill', 'FirstEnterMap')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    source = OfficialSource()
    proof = json.loads(SOURCE_RECEIPT.read_bytes())
    if proof['manifest'] != source.version or sha(SOURCE.read_bytes()) != proof['output']['sha256']:
        raise ValueError('Initial mainline source differs from the selected official input')
    data = json.loads(SOURCE.read_bytes())
    rows = {row['StoryName']: row for row in data['storyRows']}
    guides = []
    for name in GUIDES:
        graph = data['graphs'][name]
        nodes = []
        for key, node in graph['nodes'].items():
            nodes.append(dict(id=int(key), type=node['_type'], name=node['m_Name'],
                payload=json.dumps(node, ensure_ascii=False, separators=(',', ':')),
                ports=[dict(name=port, connections=[dict(node=int(link['node']), port=link['port'])
                    for link in value['connections']]) for port, value in node['ports'].items()]))
        guides.append(dict(name=name, order=rows[name]['Order'], resPath=rows[name]['ResPath'],
            nativeStory=True, nodes=nodes, dialogues=[],
            graphPropertiesJson=json.dumps(graph['properties'], ensure_ascii=False, separators=(',', ':'))))
    staged = work / 'initial-mainline-runtime'
    staged.mkdir(exist_ok=True)
    files = {}

    def stage(path, raw):
        relative = path.relative_to(ROOT).as_posix()
        target = staged / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        files[relative] = sha(raw)

    stage(CATALOG, encode(dict(guides=guides, sourceSha256=proof['output']['sha256'])))
    schemas = CurrentSchemas()
    with Apk.current() as apk:
        objects = apk.objects('defaultpackage_assets_scenes_main.bundle')
        initializer, = [obj for obj in objects if obj.type.name == 'MonoBehaviour'
            and obj.read(check_read=False).m_Script.read().m_ClassName == 'HomeInitCamera']
        fields = schemas.read(initializer)
        focus = PPtr(**fields['CameraTrans'], assetsfile=initializer.assets_file).deref()
        focus_name = focus.read().m_GameObject.read().m_Name
        if focus_name != 'FocusObj':
            raise ValueError('Bind the changed original Home initial camera target')
        camera = dict(StoryKey=fields['StoryKey'], FocusPosition=fields['InitPos'])
        stage(ROOT / 'unity/Assets/Game/Resources/Home/initial-story-camera.json', encode(camera))
        initial_camera = dict(source=apk.provenance(initializer), object_sha256=sha(initializer.get_raw_data()),
            fields=fields, focus=dict(source=apk.provenance(focus), object_sha256=sha(focus.get_raw_data()),
                name=focus_name, fields=focus.read_typetree()), schemas=schemas.records)
    keys = {row['VoiceEventKey'] for groups in data['dialogues'].values() for lines in groups.values()
            for row in lines if row['DialogType'] == 1 and row['VoiceEventKey']}
    voice_records, packages = [], []
    previous = tempfile.tempdir
    tempfile.tempdir = str(work)
    try:
        with OfficialBundleReader(source) as reader:
            for chapter, selected in [('chapter_01', {k for k in keys if k.startswith('chapter_1_')}),
                                      ('prologue', {k for k in keys if k.startswith('prologue_')})]:
                if not selected:
                    continue
                name = 'wwisebnk_assets_wwisedata_android_zh_cn_voice_' + chapter + '_pck.rawfile'
                verified = reader.read('WwiseBnk', name)
                raw = verified.data
                packages.append(dict(source=dict(verified.provenance), sha256=sha(raw)))
                events = event_actions(raw, selected)
                media = {item[0]: item for item in parse_pck(raw)[1]}
                for key in sorted(selected):
                    actions = events[key]['actions']
                    if len(actions) != 1 or actions[0]['actionType'] != 1027 or actions[0]['mediaId'] not in media:
                        raise ValueError('Original initial voice requires an additional audio adapter: ' + key)
                    _, _, size, offset, _ = media[actions[0]['mediaId']]
                    wem = raw[offset:offset + size]
                    wem_path, wav_path = work / 'initial-voice.wem', work / 'initial-voice.wav'
                    wem_path.write_bytes(wem)
                    subprocess.run([str(ROOT / '.tools/vgmstream/vgmstream-cli.exe'), '-o', str(wav_path), str(wem_path)],
                        check=True, capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                    with wave.open(str(wav_path), 'rb') as sound:
                        if sound.getcomptype() != 'NONE' or sound.getnframes() <= 0:
                            raise ValueError('Initial story voice conversion failed: ' + key)
                    target = AUDIO / (key + '.wav')
                    stage(target, wav_path.read_bytes())
                    voice_records.append(dict(event=key, path=target.relative_to(ROOT).as_posix(),
                        wem_sha256=sha(wem), wav_sha256=sha(wav_path.read_bytes()), actions=actions))
                    wem_path.unlink()
                    wav_path.unlink()
    finally:
        tempfile.tempdir = previous
    if {row['event'] for row in voice_records} != keys:
        raise ValueError('Initial mainline voice package closure is incomplete')
    template = ROOT / 'unity/Assets/Game/Resources/Home/HomeStoryDialogAssets.asset'
    asset = template.read_text('utf8').split('  Voices:', 1)[0].replace('m_Name: HomeStoryDialogAssets', 'm_Name: HomeInitialMainlineStoryAssets')
    source_guid = re.search(r'^guid: (\w+)$', Path(str(SOURCE) + '.meta').read_text('utf8'), re.M)[1]
    asset = re.sub(r'  StorySource: .*\n', '  StorySource: {fileID: 4900000, guid: ' + source_guid + ', type: 3}\n', asset)
    asset += '  Voices:\n'
    for row in voice_records:
        identity = (ROOT / row['path']).relative_to(ROOT / 'unity').as_posix()
        guid = hashlib.md5(('zjcs-official:' + identity).encode()).hexdigest()
        asset += '  - EventKey: ' + row['event'] + '\n    Clip: {fileID: 8300000, guid: ' + guid + ', type: 3}\n'
    stage(ASSET, asset.encode('utf8'))
    inputs = {p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in
        (SOURCE, SOURCE_RECEIPT, template, Path(__file__), ROOT / 'scripts/prepare_unity_map11_dialogue_audio.py',
         ROOT / 'scripts/prepare_character_creation_opening_audio.py', ROOT / 'scripts/prepare_current_home_furniture_story_audio.py')}
    inputs.update(source.verify_code_files([source.prepared_path / 'official-code/client-source/HomeInitCamera.cs']))
    receipt = dict(manifest=source.version, inputs=inputs, initial_camera=initial_camera,
        packages=packages, voices=voice_records, outputs=files)
    (work / RECEIPT.name).write_bytes(encode(receipt))
    print('Prepared initial mainline:', len(guides), 'graphs,', len(voice_records), 'native voice clips', flush=True)


def install(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    receipt = json.loads((work / RECEIPT.name).read_bytes())
    if receipt['manifest'] != OfficialSource().version:
        raise ValueError('Staged initial runtime source is no longer selected')
    for relative, digest in receipt['inputs'].items():
        if sha((ROOT / relative).read_bytes()) != digest:
            raise ValueError('Initial runtime input changed: ' + relative)
    for relative, digest in receipt['outputs'].items():
        raw = (work / 'initial-mainline-runtime' / relative).read_bytes()
        if sha(raw) != digest:
            raise ValueError('Staged initial runtime output changed: ' + relative)
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_bytes() != raw:
            path.write_bytes(raw)
        if path.suffix == '.wav':
            audio_meta(path)
        elif path.suffix == '.asset':
            metadata(path, 'NativeFormatImporter')
        else:
            meta(path)
    metadata(AUDIO, 'DefaultImporter', folder=True)
    RECEIPT.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else build(args.workspace)
