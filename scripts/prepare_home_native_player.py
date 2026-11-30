"""Bind the original Home player prefab to the formal native appearance modules."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

import yaml
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_battle_player_model_prefab import SCRIPTS
from prepare_partner_input_dialog import metadata
from prepare_unity_profession_character_resources import guid
from prepare_unity_map13_sources import encode, meta


HIERARCHY = ROOT / 'unity/Assets/Official/Home/Source/PlayerModel_Home-source.json'
MODELS = ROOT / 'assets/reference/character-creation/home-actor-models-source-manifest.json'
ANIMATORS = ROOT / 'assets/reference/character-creation/home-animators-source-manifest.json'
DEST = ROOT / 'unity/Assets/Official/Home/NativePlayer/Resources/Home/NativePlayer'
RECEIPT = ROOT / 'assets/reference/character-creation/home-native-player-source-manifest.json'
OFFLINE = ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def token(path):
    return hashlib.md5(('zjcs:home-native-player:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()


def build(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    version = OfficialSource().version
    model_proof, animator_proof = json.loads(MODELS.read_bytes()), json.loads(ANIMATORS.read_bytes())
    if model_proof['manifest'] != version or animator_proof['manifest'] != version:
        raise ValueError('Home player source differs from the selected official input')
    for path, digest in {**model_proof['outputs'], **animator_proof['outputs']}.items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Original Home player input changed: ' + path)
    hierarchy = json.loads(HIERARCHY.read_bytes())
    with Apk.current() as apk:
        apk.load_builtin('assets/bin/Data/data.unity3d')
        tags, = [obj for obj in apk.env.objects if obj.type.name == 'TagManager']
        names = tags.read_typetree()['tags']
        tag_names = {0: 'Untagged', **{20000 + index: name for index, name in enumerate(names)}}
        tag_proof = dict(source=apk.provenance(tags), object_sha256=sha(tags.get_raw_data()), tags=names)
        official_code = apk.source.verify_code_files([apk.source.prepared_path / 'official-code/client-source' / name
            for name in ('Home/HomePlayerBehaviour.cs', 'HomePlayerSpineLightAtten.cs')])
    scripts = dict(SCRIPTS)
    scripts['HomePlayerSpineLightAtten'] = OFFLINE / 'ProfessionNativeHomeLightAttenuation.cs'
    scripts['AttachAgent'] = ROOT / 'unity/Assets/Game/Runtime/Official/StoryAttachment/AttachAgent.cs'
    own = [OFFLINE / (name + '.cs') for name in ('ProfessionNativeHomePlayerAssets',
        'ProfessionNativeHomeLightAttenuation', 'ProfessionNativeHomePlayerActor')]
    for path in own:
        metadata(path, 'MonoImporter')
    mesh_script = OFFLINE / 'ProfessionNativeSceneMeshPart.cs'
    inputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in
        (HIERARCHY, MODELS, ANIMATORS, Path(__file__).resolve(), *own,
         OFFLINE / 'OfflineProfessionBattlePlayerResources.cs', OFFLINE / 'OfflineProfessionScenePlayerBindings.cs',
         OFFLINE / 'OfflineProfessionAppearanceBindings.cs',
         OFFLINE / 'ProfessionNativeSceneRenderer.cs', OFFLINE / 'ProfessionNativeSceneRenderer.Animator.cs',
         OFFLINE / 'ProfessionNativeScenePlayerPlayback.cs', OFFLINE / 'ProfessionNativeAnimatorPose.cs',
         OFFLINE / 'ProfessionNativeSceneRendererSettings.cs', mesh_script)}
    for path in {*scripts.values(), mesh_script, *own}:
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        inputs[Path(str(path) + '.meta').relative_to(ROOT).as_posix()] = sha(Path(str(path) + '.meta').read_bytes())
    inputs.update(official_code)
    all_ids = {int(row['source']['path_id']) for node in hierarchy['nodes']
               for row in [node['game_object'], *node['components']]}
    dependencies = model_proof['models']['PlayerModel_Home']['external_references']
    controller_reference, = [row for row in dependencies.values() if row['type'] == 'AnimatorOverrideController']
    controller_object, = [row for row in animator_proof['objects'] if row['type'] == 'AnimatorOverrideController'
        and row['source']['path_id'] == controller_reference['source']['path_id']
        and row['source']['bundle'] == controller_reference['source']['bundle']
        and row['object_sha256'] == controller_reference['payload_sha256']]
    controller_binding = animator_proof['controllers']['AnimatorOverrideController:' + controller_object['name']]

    def pointers(value):
        if isinstance(value, dict):
            if set(value) == {'m_FileID', 'm_PathID'}:
                if value['m_FileID'] or value['m_PathID'] and value['m_PathID'] not in all_ids:
                    raise ValueError('Bind the original Home model external reference: ' + repr(value))
                return dict(fileID=value['m_PathID'])
            return {key: pointers(item) for key, item in value.items()}
        if isinstance(value, list):
            return [pointers(item) for item in value]
        return int(value) if isinstance(value, bool) else value

    def script(path):
        return dict(fileID=11500000, guid=guid(path), type=3)

    def common(go):
        return dict(m_ObjectHideFlags=0, m_CorrespondingSourceObject=dict(fileID=0),
            m_PrefabInstance=dict(fileID=0), m_PrefabAsset=dict(fileID=0), m_GameObject=dict(fileID=go))

    backend_id = 114000000000000001
    if backend_id in all_ids:
        raise ValueError('Native Home mesh endpoint ID collides with an original object')
    docs = []
    for index, node in enumerate(hierarchy['nodes']):
        go = int(node['game_object']['source']['path_id'])
        fields = copy.deepcopy(node['game_object']['fields'])
        tag = fields.pop('m_Tag')
        if tag not in tag_names:
            raise ValueError('Recover the original Home player tag before binding it: ' + str(tag))
        fields['m_TagString'] = tag_names[tag]
        fields = pointers(fields)
        if index == 0:
            fields['m_Component'].append(dict(component=dict(fileID=backend_id)))
        docs.append((1, go, 'GameObject', dict(serializedVersion=6,
            **{key: value for key, value in common(go).items() if key != 'm_GameObject'}, **fields)))
        for row in node['components']:
            kind = row['type']
            fields = copy.deepcopy(row['fields'])
            if kind in scripts:
                fields.pop('m_Script')
            if kind == 'Animator':
                fields.pop('m_Controller')
            if kind == 'Spine.Unity.SkeletonMecanim':
                fields = {key: value for key, value in fields.items() if key in ('m_GameObject', 'm_Enabled')}
            fields = {**common(go), **pointers(fields)}
            if kind in scripts:
                fields['m_Script'] = script(scripts[kind])
                class_id, typename = 114, 'MonoBehaviour'
            else:
                class_id, typename = {'Transform': (4, 'Transform'), 'MeshFilter': (33, 'MeshFilter'),
                    'MeshRenderer': (23, 'MeshRenderer'), 'Animator': (95, 'Animator'), 'SortingGroup': (210, 'SortingGroup')}[kind]
            if kind == 'Animator':
                fields['m_Controller'] = dict(fileID=22100000, guid=controller_binding['guid'], type=2)
            docs.append((class_id, int(row['source']['path_id']), typename, fields))
        if index == 0:
            docs.append((114, backend_id, 'MonoBehaviour', dict(**common(go), m_Enabled=1, m_Script=script(mesh_script))))
    prefab = DEST / 'PlayerModel_Home.prefab'
    asset = DEST / 'assets.asset'
    text = '%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
    for kind, object_id, typename, fields in docs:
        text += f'--- !u!{kind} &{object_id}\n' + yaml.safe_dump({typename: fields}, sort_keys=False, allow_unicode=True, width=120)
    staged = work / 'home-native-player'
    outputs = {}

    def stage(path, raw):
        relative = path.relative_to(ROOT).as_posix()
        destination = staged / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        outputs[relative] = sha(raw)

    stage(prefab, text.encode('utf8'))
    stage(Path(str(prefab) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token(prefab)
        + '\nPrefabImporter:\n  externalObjects: {}\n').encode('utf8'))
    controllers = []
    for key, binding in animator_proof['controllers'].items():
        if not key.startswith('AnimatorOverrideController:'):
            continue
        address = 'Assets/AppearanceAssets/Character/Model/' + binding['resource'].removeprefix('Home/NativeAnimators/') + '.overrideController'
        controllers.append(dict(Address=address, Controller=dict(fileID=22100000, guid=binding['guid'], type=2)))
    motions = [dict(Name=name, Clip=dict(fileID=7400000, guid=binding['guid'], type=2))
               for name, binding in animator_proof['forced_motions'].items()]
    native = dict(**common(0), m_Enabled=1, m_EditorHideFlags=0,
        m_Script=script(OFFLINE / 'ProfessionNativeHomePlayerAssets.cs'), m_Name='Original Home Player Assets',
        m_EditorClassIdentifier='', Prefab=dict(fileID=int(hierarchy['nodes'][0]['game_object']['source']['path_id']), guid=token(prefab), type=3),
        Hierarchy=dict(fileID=4900000, guid=guid(HIERARCHY), type=3), Controllers=controllers, Motions=motions)
    stage(asset, ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\n'
        + yaml.safe_dump(dict(MonoBehaviour=native), sort_keys=False, allow_unicode=True, width=120)).encode('utf8'))
    stage(Path(str(asset) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token(asset)
        + '\nNativeFormatImporter:\n  externalObjects: {}\n  mainObjectFileID: 11400000\n').encode('utf8'))
    if any(sha((ROOT / path).read_bytes()) != digest for path, digest in inputs.items()):
        raise RuntimeError('Native Home player binding input changed during preparation')
    receipt = dict(manifest=version, inputs=inputs, tag_manager=tag_proof, root_source=controller_reference,
        script_bindings={name: path.relative_to(ROOT).as_posix() for name, path in scripts.items()},
        outputs=outputs, adaptations=['Retain the complete original two-node Home model, component order, transforms, enabled fields and local references.',
            'Bind SDK renderer and Mecanim ports to the same native renderer/pose and player appearance services used by formal combat.',
            'Retain Home-specific renderer depth, offscreen update mode, phase, append mode, material attenuation and forced-animation controller wrapping.'])
    (work / RECEIPT.name).write_bytes(encode(receipt))
    print('Prepared original native Home player model and shared application bindings', flush=True)


def install(work):
    if not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    receipt = json.loads((work / RECEIPT.name).read_bytes())
    if receipt['manifest'] != OfficialSource().version:
        raise ValueError('Staged native Home player source is no longer selected')
    for path, digest in receipt['inputs'].items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Native Home player input changed: ' + path)
    for relative, digest in receipt['outputs'].items():
        path = ROOT / relative
        raw = (work / 'home-native-player' / relative).read_bytes()
        if sha(raw) != digest:
            raise ValueError('Staged native Home player changed: ' + relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    path = DEST
    while path.is_relative_to(DEST.parents[2]):
        meta(path, folder=True)
        path = path.parent
    RECEIPT.write_bytes(encode(receipt))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else build(args.workspace)
