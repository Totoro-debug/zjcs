"""Port the selected official timed-behaviour selection and frequency rules."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_source import OfficialSource
from current_component_schemas import CurrentSchemas
from prepare_current_partner_native import pointer
from prepare_unity_profession_appearance_resolver import method


DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeActorSchedule'
PAYLOAD = ROOT / 'unity/Assets/Game/Resources/Home/ActorSchedule/player-catalog.json'
RECEIPT = ROOT / 'assets/reference/home-actor-schedule-source-manifest.json'
SOURCES = ('HomeActionBehaviourCatalog', 'HomeActionBehaviourDefinition', 'HomeActionBehaviourType',
    'HomeTimedBehaviourSegment', 'HomeWeightedBehaviourReference', 'HomeBehaviourFrequencyLimit',
    'Home.ActorBehaviour/HomeActorBehaviourFrequencyData', 'Home.ActorBehaviour/HomeBehaviourFrequencyLimiter',
    'Home.ActorBehaviour/HomeTimedBehaviourSelector', 'Home.ActorBehaviour/HomeTimedBehaviourSelectionContext',
    'Home.ActorBehaviour/HomeTimedBehaviourSelectionResult')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Use the selected current actor schedule')
    code = source.prepared_path / 'official-code'
    paths = [code / 'client-source' / (name + '.cs') for name in SOURCES]
    paths += [code / 'framework-firstpass-source/AssetGuidProxy.cs', code / 'common-source/Common/RandomUtils.cs']
    inputs = source.verify_code_files(paths)
    prior = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    previous = prior.get('outputs', {})
    retired = prior.get('retired_outputs', {})
    outputs = {}

    def write(path, raw):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(key):
            raise ValueError('Preserve another schedule edit: ' + key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        outputs[key] = sha(raw)

    def meta(path, folder=False):
        token = hashlib.md5(('zjcs:home-actor-schedule:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        importer = 'DefaultImporter' if folder else 'AssemblyDefinitionImporter' if path.suffix == '.asmdef' else 'TextScriptImporter' if path.suffix == '.json' else 'MonoImporter'
        write(Path(str(path) + '.meta'), ('fileFormatVersion: 2\nguid: ' + token + '\n' +
            ('folderAsset: yes\n' if folder else '') + importer + ':\n  externalObjects: {}\n').encode())

    def emit(name, body):
        body = re.sub(r'(?m)^using [^\n]+;\n|^namespace [^\n]+;\n|^\s*//IL_[^\n]*\n', '', body)
        body = body.replace('.Deconstruct(ref ', '.Deconstruct(out ').replace(', ref num2)', ', out num2)')
        header = '// Current official timed-behaviour rules; see the source manifest.\n'
        header += 'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\n'
        header += 'using Zjcs.Official.HomeUI;\nusing Zjcs.Official.HomeEnvironmentTime;\n'
        header += 'using Zjcs.Official.HomeEntityBindings;\n'
        header += 'using Object = UnityEngine.Object;\nnamespace Zjcs.Official.HomeActorSchedule\n{\n'
        path = DEST / (name + '.cs')
        write(path, (header + body.strip() + '\n}\n').encode()); meta(path)

    meta(DEST, True); meta(PAYLOAD.parent, True)
    for name, path in zip(SOURCES, paths):
        leaf = path.stem
        text = path.read_text('utf-8-sig')
        if leaf == 'HomeActionBehaviourDefinition':
            text = text.replace('AssetGuidProxy<HomeActionGraph>', 'AssetGuidProxy<ScriptableObject>')
            text = text.replace('GetRandomDuration()', 'GetRandomDuration(Func<int, int, int> range)')
            text = text.replace('RandomUtils.Range(DefaultDurationRange.x, DefaultDurationRange.y)',
                'HomeScheduleRandom.Range(DefaultDurationRange.x, DefaultDurationRange.y, range)')
        elif leaf == 'HomeTimedBehaviourSelector':
            text = text.replace('HomeRuntimeBindingSnapshot snapshot, out ', 'IHomeSchedulePointSelection snapshot, Func<int, int, int> range, out ')
            text = text.replace('new HomeTimedBehaviourSelectionContext(homeData, snapshot, null, 0, enableFrequencyLimit: false)',
                'new HomeTimedBehaviourSelectionContext(homeData, snapshot, null, 0, false, range)')
            text = text.replace('RandomUtils.Range(0, num)', 'HomeScheduleRandom.Range(0, num, selectionContext.Range)')
            text = text.replace('selectionContext.Snapshot.SelectUnitPoint(behaviourId).IsSuccess', 'selectionContext.Snapshot.SelectUnitPoint(behaviourId)')
            text = text.replace('selectionContext.Snapshot.SelectReachableUnitPoint(behaviourId, selectionContext.Blackboard).IsSuccess',
                'selectionContext.Snapshot.SelectReachableUnitPoint(behaviourId, selectionContext.Blackboard)')
        elif leaf == 'HomeBehaviourFrequencyLimiter':
            text = text.replace('HomeActorBlackboard blackboard', 'IHomeScheduleFrequencyOwner blackboard')
            old = method(text, 'public static bool ShouldEnableFrequencyLimit()')
            expected = '''public static bool ShouldEnableFrequencyLimit() {
                if (!Application.isPlaying) { return true; }
                Player mainPlayer = MeManager.MainPlayer;
                if (mainPlayer != null) { return !mainPlayer.IsFunctionLimit(FunctionType.HomeNaturalTime); }
                return true;
            }'''
            if re.sub(r'\s+', '', old) != re.sub(r'\s+', '', expected):
                raise ValueError('Verify current official natural-time frequency gating before adapting its inputs')
            text = text.replace(old, '''public static bool ShouldEnableFrequencyLimit(bool isPlaying, bool? mainPlayerNaturalTimeLimited)
    {
        if (!isPlaying) return true;
        if (mainPlayerNaturalTimeLimited.HasValue) return !mainPlayerNaturalTimeLimited.Value;
        return true;
    }''')
        elif leaf == 'HomeTimedBehaviourSelectionContext':
            properties = re.findall(r'public [^\n{}]+ (\w+) \{ get; \} = (\w+);', text)
            if properties != [('HomeData','homeData'),('Snapshot','snapshot'),('FrequencyData','frequencyData'),
                ('CurrentDay','currentDay'),('EnableFrequencyLimit','enableFrequencyLimit'),('Blackboard','blackboard')]:
                raise ValueError('Verify all original timed selection context inputs before lowering its constructor')
            # Lower the decompiler's primary constructor for Unity's C# compiler.
            text = '''public readonly struct HomeTimedBehaviourSelectionContext
{
    public IHomeData HomeData { get; }
    public IHomeSchedulePointSelection Snapshot { get; }
    public HomeActorBehaviourFrequencyData FrequencyData { get; }
    public int CurrentDay { get; }
    public bool EnableFrequencyLimit { get; }
    public object Blackboard { get; }
    public Func<int, int, int> Range { get; }
    public HomeTimedBehaviourSelectionContext(IHomeData homeData, IHomeSchedulePointSelection snapshot,
        HomeActorBehaviourFrequencyData frequencyData, int currentDay, bool enableFrequencyLimit,
        Func<int, int, int> range, object blackboard = null)
    {
        HomeData = homeData; Snapshot = snapshot; FrequencyData = frequencyData; CurrentDay = currentDay;
        EnableFrequencyLimit = enableFrequencyLimit; Range = range; Blackboard = blackboard;
    }
}'''
        emit(leaf, text)
    for path in (DEST/'AssetGuidProxy.cs', DEST/'AssetGuidProxy.cs.meta'):
        key = path.relative_to(ROOT).as_posix()
        if key in previous:
            retired[key] = previous[key]
        if path.exists():
            if sha(path.read_bytes()) != retired.get(key):
                raise ValueError('Preserve another action graph proxy edit: ' + key)
            retired[key] = sha(path.read_bytes())
            path.unlink()
    shared = ROOT/'unity/Assets/Game/Runtime/Official/HomeEntityBindings/AssetGuidProxy.cs'
    expected = paths[-2].read_text('utf-8-sig').strip()
    body = shared.read_text('utf8')
    if re.sub(r'\s+', '', expected[expected.index('[Serializable]'):]) not in re.sub(r'\s+', '', body):
        raise ValueError('The shared graph descriptor differs from its current official definition')
    inputs[shared.relative_to(ROOT).as_posix()] = sha(shared.read_bytes())
    template = ROOT / 'scripts/templates/home_actor_schedule/HomeSchedulePorts.cs'
    ports = template.read_text('utf-8-sig')
    original_range = method(paths[-1].read_text('utf-8-sig'),
        'public static float Range(float start, float end, IRandom externalRandom = null)')
    adapted_range = method(ports, 'public static float Range(float start, float end, Func<int, int, int> range)')
    expected_range = original_range.replace('IRandom externalRandom = null', 'Func<int, int, int> range').replace('externalRandom', 'range')
    # Braces around the single return do not alter the original early-out.
    normalize = lambda value: re.sub(r'[\s{}]', '', value)
    if normalize(expected_range) != normalize(adapted_range):
        raise ValueError('Preserve the original quantized floating random range')
    emit('HomeSchedulePorts', ports)
    inputs[template.relative_to(ROOT).as_posix()] = sha(template.read_bytes())
    definition = DEST / 'Zjcs.Official.HomeActorSchedule.asmdef'
    write(definition, (json.dumps(dict(name='Zjcs.Official.HomeActorSchedule', references=[
        'Zjcs.Official.HomeUI', 'Zjcs.Official.HomeEnvironmentTime', 'Zjcs.Official.HomeEntityBindings']), indent=2) + '\n').encode()); meta(definition)
    with Apk.current() as apk:
        schemas = CurrentSchemas()
        manager, = [obj for obj in apk.objects('defaultpackage_assets_scenes_main.bundle')
            if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'HomeEnvironmentManagerMono']
        player = schemas.read(manager)['PlayerBehaviour']
        catalog = pointer(player['mActionBehaviourCatalog'], manager)
        fields = schemas.read(catalog)
        for segment in fields['TimedSegments']:
            for limit in segment['FrequencyLimits']:
                limit['IsOpposite'] = bool(limit['IsOpposite'])
        payload = dict(Definitions=fields['Definitions'], TimedSegments=fields['TimedSegments'])
        write(PAYLOAD, (json.dumps(payload, ensure_ascii=False, indent=2) + '\n').encode()); meta(PAYLOAD)
        config = dict(manager=apk.provenance(manager), manager_sha256=sha(manager.get_raw_data()),
            catalog=apk.provenance(catalog), catalog_sha256=sha(catalog.get_raw_data()),
            default_space=player['mDefaultSpace'], default_route=player['mDefaultRouteId'])
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    for path in (ROOT/'scripts/current_component_schemas.py', ROOT/'scripts/official_unity_schema.py',
        ROOT/'scripts/prepare_unity_profession_appearance_resolver.py',
        source.prepared_path/'code-manifest.json', code/'global-metadata.dat'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validation_inputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in (
        ROOT/'scripts/fixtures/home_actor_schedule_validation.cs', ROOT/'scripts/test_home_actor_schedule.ps1') if path.exists()}
    receipt = dict(manifest=source.version, inputs=inputs, configuration=config, outputs=outputs, retired_outputs=retired, validation_inputs=validation_inputs,
        scope='Exact current timed schedule, weighted selection, duration and frequency rules; point/reachability queries and random source are mandatory host inputs. Graph runners and formal actor/house integration remain pending.',
        adaptations=['Serialized action graph proxies share the official binding descriptor and preserve the original GUID using the ScriptableObject resource boundary.',
            'Original point-selection calls retain order and side effects through explicit host queries; callers must execute the full original query, not an existence shortcut.',
            'Random range and natural-time function-limit inputs are explicit; selection branches, candidate order, cache and frequency semantics remain original.',
            'Primary constructor and decompiled ref/out syntax are lowered for Unity.'])
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Prepared current actor schedule:', len(outputs), 'outputs;', len(payload['Definitions']), 'behaviours;', len(payload['TimedSegments']), 'time segments')


if __name__ == '__main__':
    prepare()
