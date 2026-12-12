"""Port the current official route planner and complete point-selection queries."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_unity_profession_appearance_resolver import method
from prepare_home_entity_bindings import remove_logging

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeNavigation'
RECEIPT = ROOT / 'assets/reference/home-navigation-source-manifest.json'
NAMES = ('HomeNavigatorPlanner', 'HomeNavigatorStartArgs', 'HomeNavigatorPlan',
    'HomeNavigatorPlanStep', 'HomeNavigatorMoveStep', 'HomeNavigatorTraverseStep',
    'HomeNavigatorGraphPath', 'EHomeNavigatorStepKind', 'HomeTemporaryRouteEdgePosition',
    'HomeFailureReason', 'HomeServiceResult', 'HomeTargetQueryResult',
    'HomeNavigatorRunner', 'EHomeNavigatorState', 'IHomeActorHost', 'IHomeActorNavigationExecutionHost',
    'HomeActorChannelActionRequest', 'HomeAsyncRequestStartResult', 'HomeAsyncRequestStatus', 'HomeAsyncRequestState')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected current official navigation source')
    code = source.prepared_path / 'official-code/client-source/Home.ActorBehaviour'
    paths = [code / (name + '.cs') for name in NAMES]
    paths += [code / 'HomeRuntimeBindingSnapshotUtils.cs', code / 'HomeActorBlackboard.cs']
    inputs = source.verify_code_files(paths)
    previous = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another navigation edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-navigation:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        importer = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + importer + ':\n  externalObjects: {}\n').encode())

    def emit(name, body):
        body = re.sub(r'(?m)^using [^\n]+;\n|^namespace [^\n]+;\n|^\s*//IL_[^\n]*\n', '', body)
        body = remove_logging(body, name)
        body = body.replace('AssetGuidProxy<HomeActionGraph>', 'AssetGuidProxy<ScriptableObject>')
        body = '\n'.join(line.rstrip() for line in body.splitlines())
        header = '// Current official navigation implementation; see the source manifest.\n'
        header += 'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\n'
        header += 'using Zjcs.Official.HomeEntityBindings;\nnamespace Zjcs.Official.HomeNavigation\n{\n'
        target = DEST / (name + '.cs')
        write(target, (header + body.strip() + '\n}\n').encode()); meta(target)

    meta(DEST, True)
    for path in paths[:len(NAMES)]:
        emit(path.stem, path.read_text('utf-8-sig'))
    original = (code / 'HomeRuntimeBindingSnapshotUtils.cs').read_text('utf-8-sig')
    queries = [method(original, 'public static HomeServiceResult<HomeTargetQueryResult> ' + name + '(')
        for name in ('SelectUnitPoint', 'SelectReachableUnitPoint')]
    queries[1] = queries[1].replace('HomeActorBlackboard blackboard', 'IHomeNavigatorActorState blackboard')
    emit('HomeNavigationPointSelection', 'public static class HomeNavigationPointSelection\n{\n' + '\n\n'.join(queries) + '\n}')
    template = ROOT / 'scripts/fixtures/home_navigation_ports.cs'
    ports = template.read_text('utf8')
    # Every input is the original blackboard field, with its original type.
    blackboard = (code / 'HomeActorBlackboard.cs').read_text('utf-8-sig')
    for field_type, name in (('long', 'ActorId'), ('HomeCharacterType', 'ActorType'),
        ('string', 'CurrentSpaceId'), ('string', 'CurrentUnitId'), ('string', 'CurrentPointId'),
        ('string', 'CurrentRouteNodeId'), ('bool', 'HasCurrentTemporaryRouteEdgePosition'),
        ('HomeTemporaryRouteEdgePosition', 'CurrentTemporaryRouteEdgePosition')):
        if not re.search(r'public\s+' + field_type + r'\s+' + name + r'\b', blackboard):
            raise ValueError('Original blackboard schema differs: ' + name)
    emit('HomeNavigationPorts', ports)
    definition = DEST / 'Zjcs.Official.HomeNavigation.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeNavigation', references=[
        'Zjcs.Official.HomeEntityBindings', 'Zjcs.Official.HomeActorSchedule']), indent=2) + '\n').encode()); meta(definition)
    for path in (Path(__file__), template, ROOT/'scripts/prepare_unity_profession_appearance_resolver.py',
        ROOT/'scripts/prepare_home_entity_bindings.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validation_inputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in (
        ROOT/'scripts/fixtures/home_navigation_validation.cs', ROOT/'scripts/test_home_navigation.ps1',
        ROOT/'scripts/prepare_home_navigation_validation.py',
        ROOT/'assets/reference/home-actor-graphs-source-manifest.json') if path.exists()}
    receipt = dict(manifest=source.version, inputs=inputs, outputs=outputs, validation_inputs=validation_inputs,
        scope='Complete original route planning, ordered point/reachable-point queries and navigation runner. Channel action graphs and formal actor integration remain pending.',
        adaptations=['Existing official binding snapshot and navigation graph types are shared without duplicate caches.',
            'The original blackboard fields consumed by the query are exposed through a typed read-only interface.',
            'The schedule point-query port executes these complete queries; graph descriptors retain their original GUIDs.',
            'Original conditional logging is mapped to Unity diagnostics without changing navigation branches or callback order.'])
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Prepared current home navigation:', len(outputs), 'outputs')


if __name__ == '__main__':
    prepare()
