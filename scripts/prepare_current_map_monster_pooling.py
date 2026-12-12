"""Migrate the original map monster pool, sharing the original TTL pool implementation."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import uuid

from official_apk import ROOT
from official_source import OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapMonsterPooling'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-monster-pooling-source-manifest.json'


def sha(raw): return hashlib.sha256(raw).hexdigest()


def meta(path, assembly=False):
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-monster-pooling:' + path.relative_to(ROOT).as_posix()).hex
    return ('fileFormatVersion: 2\nguid: ' + token + '\n' + ('AssemblyDefinitionImporter' if assembly else 'MonoImporter')
        + ':\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()


def build():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned source required')
    original = source.prepared_path / 'official-code'
    path = original / 'client-source/MapMonsterLoadHandler.cs'
    inputs = source.verify_code_files([path, original / 'client-source/AppearanceSystem.Runtime/AppearanceAddressUtils.cs',
        original / 'framework-source/TTLGameObjectPool.cs',
        original / 'framework-source/GameObjectPoolBase.cs',
        original / 'framework-source/GameObjectPool.cs',
        original / 'framework-source/GameObjectDestoryListener.cs',
        original / 'framework-source/TTLGameObjectPoolCollection.cs',
        original / 'game-framework-source/GameFramework/SceneScopeBackgroundServiceBase.cs'])
    reused = []
    for receipt_name, names in (
            ('map14-entity-loading-source-manifest.json', ('TTLGameObjectPool.cs', 'TTLGameObjectPoolCollection.cs')),
            ('map14-story-playable-manager-source-manifest.json', ('GameObjectPoolBase.cs', 'GameObjectPool.cs', 'GameObjectDestoryListener.cs'))):
        receipt_path = ROOT / 'assets/reference/official-map' / receipt_name
        historical = json.loads(receipt_path.read_bytes())
        inputs[receipt_path.relative_to(ROOT).as_posix()] = sha(receipt_path.read_bytes())
        for name in names:
            prior, = [row for row in historical['inputs'] if Path(row['path']).name == name]
            current = original / 'framework-source' / name
            assert sha(current.read_bytes()) == prior['sha256'], 'Current shared pool source changed: ' + name
            migrated, = [row for row in historical['outputs'] if Path(row['path']).name == name]
            runtime = ROOT / migrated['path']; raw = runtime.read_bytes()
            assert sha(raw.replace(b'\r\n', b'\n')) == migrated['sha256'], 'Shared pool migration changed: ' + name
            inputs[migrated['path']] = sha(raw)
            reused.append(dict(source=current.relative_to(ROOT).as_posix(), source_sha256=prior['sha256'],
                runtime=migrated['path'], runtime_lf_sha256=migrated['sha256'], historical_receipt=receipt_path.relative_to(ROOT).as_posix()))
    body = path.read_text('utf-8-sig')
    for namespace in ('AppearanceSystem.Runtime', 'Framework', 'Framework.DependencyInjection', 'Framework.Logging',
            'Framework.Logging.InterpolatedStringHandler', 'GameFramework', 'R3'):
        body = body.replace('using ' + namespace + ';\n', '')
    def replace(old, new):
        nonlocal body
        if body.count(old) != 1: raise ValueError('Original source changed: ' + old[:90])
        body = body.replace(old, new)
    replace('SceneScopeBackgroundServiceBase, IMapScopeBackgroundService, IMapMonsterLoadHandler', 'IDisposable, IMapMonsterLoadHandler')
    assert body.count(' = new TTLGameObjectPoolCollection<int, Transform>();') == 2
    body = body.replace(' = new TTLGameObjectPoolCollection<int, Transform>();', ';')
    replace('private Transform mMonsterModelSlot;', 'private Transform mMonsterModelSlot;\n\tpublic Transform PoolRoot => mMonsterModelSlot;')
    start = body.index('\tprivate DisposableBag mDisposableBag;')
    end = body.index('\tprotected override void Initialize()', start)
    body = body[:start] + '''\tprivate IDisposable mDisposableBag;
\tprivate readonly IMapMonsterPoolServices services;

\tpublic MapMonsterLoadHandler(IMapMonsterPoolServices services, IEntityPoolScheduler scheduler)
\t{
\t\tthis.services = services ?? throw new ArgumentNullException(nameof(services));
\t\tmShadowPoolCollection = new TTLGameObjectPoolCollection<int, Transform>(scheduler);
\t\tmMonsterPoolCollection = new TTLGameObjectPoolCollection<int, Transform>(scheduler);
\t}

''' + body[end:]
    replace('protected override void Initialize()', 'public void Initialize()')
    replace('\t\tbase.Initialize();\n', '')
    replace('((Component)MapRootManagerProxy.MapRoot).transform', 'services.MapRoot')
    replace('Parsers.Instance.MapEntityFunctionDisableInfoParser.IsMapForbidLowMemoryDeal()', 'services.IsMapForbidLowMemoryDeal')
    replace('Disposable.AddTo<IDisposable>(ApplicationService.OnLowMemory.Subscribe(OnLowMemory), ref mDisposableBag);',
        'mDisposableBag = services.SubscribeLowMemory(OnLowMemory);')
    replace('protected override void Dispose()', 'public void Dispose()')
    replace('mDisposableBag.Dispose();', 'mDisposableBag?.Dispose();')
    replace('item.Deconstruct(ref num, ref disposable);', 'num = item.Key; disposable = item.Value;')
    replace('\t\tbase.Dispose();', '''\t\t// Explicit disposal of the two scene-owned timer subscriptions replaces
\t\t// the container's lifetime ownership; pool/asset ordering is unchanged.
\t\tmMonsterPoolCollection.Dispose();
\t\tmShadowPoolCollection.Dispose();''')
    replace('''\t\tstring monsterModelRelativePrefabPath = AppearanceAddressUtils.GetMonsterModelRelativePrefabPath(monsterId);
\t\tAssetOperationHandle<GameObject> assetOperationHandle = ResourceLoader.LoadPrefab(monsterModelRelativePrefabPath);''',
        '\t\tMapMonsterPrefabOperation assetOperationHandle = services.LoadMonsterPrefab(monsterId);')
    start = body.index('\t\t\tGLoggerErrorInterpolatedStringHandler message = ')
    end = body.index('\t\t\tassetOperationHandle.Dispose();', start)
    body = body[:start] + '\t\t\tDebug.LogError("怪物的预制体为空,Id：" + monsterId);\n' + body[end:]
    replace('item2.Deconstruct(ref num, ref num2);', 'num = item2.Key; num2 = item2.Value;')
    replace('mMonsterLoaderDict.Remove(item3, ref disposable)', 'mMonsterLoaderDict.Remove(item3, out disposable)')
    imports = '''// Original map-scoped implementation; only scene/resource injection is explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.EntityLoading;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Official.MapMonsterLoading;
'''
    at = body.index('public class ')
    body = imports + body[:at] + 'namespace Zjcs.Official.MapMonsterPooling\n{\n' + body[at:] + '\n}\n'
    outputs = {DEST / 'MapMonsterLoadHandler.cs': body.encode('utf8')}
    definition = DEST / 'Zjcs.Official.MapMonsterPooling.asmdef'
    outputs[definition] = (json.dumps(dict(name='Zjcs.Official.MapMonsterPooling',
        rootNamespace='Zjcs.Official.MapMonsterPooling', autoReferenced=False, references=[
            'Zjcs.Official.EntityLoading', 'Zjcs.Official.StoryPlayableManager', 'Zjcs.Official.MapMonsterLoading']), indent=2) + '\n').encode()
    binding = DEST / 'MapMonsterPoolBindings.cs'
    outputs[binding] = binding.read_bytes()
    for path in list(outputs): outputs[Path(str(path) + '.meta')] = meta(path, path == definition)
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-monster-pooling:folder').hex
    outputs[Path(str(DEST) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token
        + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    path = ROOT / 'assets/reference/official-map/current-map-monster-loader-source-manifest.json'
    inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    for name in ('NativeMapMonsterPoolScope.cs', 'NativeMapMonsterPoolScope.cs.meta', 'NativeMapModelLease.cs'):
        path = ROOT / 'unity/Assets/Game/Runtime/Presentation/World' / name
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(format=1, manifest=source.version, inputs=inputs,
        reused_current_sources=reused,
        outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
        adaptations=['Namespace/imports reuse the already migrated TTLGameObjectPool and GameObjectPool.',
            'Scene initialization, low-memory subscription and table-selected prefab requests use explicit host boundaries.',
            'The resource boundary implements AppearanceAddressUtils selection from the current MonsterInfo.TempEntityId binding.',
            'Decompiler ref/out dictionary operations are restored; diagnostics use Unity logging.',
            'Scene timer subscriptions are explicitly disposed after original asset/count cleanup.'],
        scope='Original 60-second model/shadow pools, borrow counts, failed-load disposal and low-memory cleanup ordering. '
              'Scene injection and complete entity/stage views remain consuming integrations.')
    return outputs, (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode()


def main(write=False):
    outputs, proof = build(); outputs[RECEIPT] = proof
    for path, raw in outputs.items():
        if write:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        elif path.read_bytes().replace(b'\r\n', b'\n') != raw.replace(b'\r\n', b'\n'):
            raise ValueError('Original map monster pool differs: ' + str(path))
    print('Current original map monster pool verified')


def stage_validation(work):
    work = work.resolve(); project = work / 'world-unity'
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    if not (project / 'Assets/Game/Runtime').is_dir(): raise ValueError('Prepare the isolated island entry project first')
    lock = project / 'Temp/UnityLockfile'
    if lock.exists():
        with lock.open('r+b'): pass
    shadow_proof = json.loads((ROOT / 'assets/reference/official-map/current-map-monster-shadow-source-manifest.json').read_bytes())
    for relative, digest in shadow_proof['outputs'].items():
        source = ROOT / relative
        if sha(source.read_bytes()) != digest: raise ValueError('Changed native shadow resource: ' + relative)
        target = project / source.relative_to(ROOT / 'unity'); target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, target)
    runtime = project / 'Assets/Game/Runtime'
    shutil.copytree(DEST, runtime / 'Official/MapMonsterPooling', dirs_exist_ok=True)
    shutil.copy2(Path(str(DEST) + '.meta'), runtime / 'Official/MapMonsterPooling.meta')
    for name in ('NativeMapMonsterPoolScope.cs', 'NativeMapMonsterPoolScope.cs.meta', 'NativeMapModelLease.cs', 'NativeMapModelLease.cs.meta'):
        shutil.copy2(ROOT / 'unity/Assets/Game/Runtime/Presentation/World' / name, runtime / 'Presentation/World' / name)
    definition = runtime / 'Presentation/World/Zjcs.Presentation.World.asmdef'; raw = definition.read_bytes()
    data = json.loads(raw); missing = [name for name in ('Zjcs.Official.EntityLoading', 'Zjcs.Official.MapMonsterLoading', 'Zjcs.Official.MapMonsterPooling') if name not in data['references']]
    if missing:
        last = json.dumps(data['references'][-1]).encode(); assert raw.count(last) == 1
        newline = b'\r\n' if b'\r\n' in raw else b'\n'
        definition.write_bytes(raw.replace(last, last + b',' + newline + (b',' + newline).join(b'        ' + json.dumps(name).encode() for name in missing)))
    folder = project / 'Assets/Editor/MapMonsterPoolingValidation'; folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/map_monster_pooling_validation.cs', folder / 'MapMonsterPoolingValidation.cs')
    (folder / 'MapMonsterPoolingValidation.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.MapMonsterPooling',
        includePlatforms=['Editor'], references=['Zjcs.Presentation.World', 'Zjcs.Offline.NativeSpine',
            'Zjcs.Official.EntityLoading', 'Zjcs.Official.MapMonsterPooling', 'Zjcs.Official.MapMonsterLoading',
            'Zjcs.Official.StoryAnimation', 'Zjcs.Official.StorySourceFade', 'Zjcs.Official.ProfessionUI',
            'spine-unity', 'spine-csharp', 'Unity.RenderPipelines.Universal.Runtime']), indent=2) + '\n', 'utf8')
    print('Staged MapMonsterPoolingValidation.Run; launch through unity_isolated_desktop.ps1')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--write', action='store_true')
    parser.add_argument('--validation-workspace', type=Path)
    args = parser.parse_args(); main(args.write)
    if args.validation_workspace: stage_validation(args.validation_workspace)
