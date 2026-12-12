"""Migrate the original stage-monster view over the existing shared input/view bases."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import uuid

from official_apk import ROOT
from official_source import OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/EntityStageMonsterViews'
RECEIPT = ROOT / 'assets/reference/official-map/current-stage-monster-views-source-manifest.json'
NAMES = ('ECStageBehStageView', 'MyStageBehaviour', 'MyStageBehStage', 'ECWorldStageInteractionOperationClick')


def sha(raw): return hashlib.sha256(raw).hexdigest()
def meta(path, assembly=False):
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-stage-monster-views:' + path.relative_to(ROOT).as_posix()).hex
    return ('fileFormatVersion: 2\nguid: ' + token + '\n' + ('AssemblyDefinitionImporter' if assembly else 'MonoImporter')
        + ':\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()


def build():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned current source required')
    code = source.prepared_path / 'official-code'
    paths = [code / 'client-source' / (name + '.cs') for name in (*NAMES, 'ECStageBehaviourBaseView', 'IMyStageBehaviour')]
    paths += [code / 'common-source/Common' / (name + '.cs') for name in
        ('StageBehStageComponent', 'StageInfoParser', 'StageMonsterArrayInfoParser', 'FormulaHandler')]
    inputs = source.verify_code_files(paths); outputs = {}
    imports = '''// Current original implementation; shared state and formula calls use explicit bindings.
using Object = UnityEngine.Object;
using System;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.MapMonsterLoading;
using Zjcs.Official.World;
using WorldStageComponent = Zjcs.Official.EntityWorldStages.ECWorldStageStateData;
using StageBehStageComponent = Zjcs.Official.EntityStageMonsterViews.StageBehStageComponentData;
'''
    for name in NAMES:
        body = (code / 'client-source' / (name + '.cs')).read_text('utf-8-sig').replace('using Common;\n', '')
        body = body.replace('Object.op_Implicit((Object)(object)mMonsterLoader)', '((Object)(object)mMonsterLoader != (Object)null)')
        body = body.replace('public override List<GameMonsterInfo> GetMonsterList()', 'public override object GetMonsterList()')
        body = body.replace('Formula.Instance.GetMainMonster(Parsers.Instance, GetMonsterList())',
            '((IStageMonsterViewQueries)StageQueries).GetMainMonster(GetMonsterList())')
        body = body.replace('StageBehStageComponentInfo>', 'object>')
        body = body.replace('where T1 : StageBehaviourComponent where T2 : StageBehaviourComponentInfo',
            'where T1 : StageBehaviourComponentData')
        at = body.index('public class ')
        if name in ('ECStageBehStageView', 'ECWorldStageInteractionOperationClick'):
            body = body[:at] + '[Serializable]\n' + body[at:]; at = body.index('[Serializable]')
        body = imports + body[:at] + 'namespace Zjcs.Official.EntityStageMonsterViews\n{\n' + body[at:] + '\n}\n'
        outputs[DEST / (name + '.cs')] = body.encode('utf8')
    binding = DEST / 'StageMonsterViewBindings.cs'; outputs[binding] = binding.read_bytes()
    definition = DEST / 'Zjcs.Official.EntityStageMonsterViews.asmdef'
    outputs[definition] = (json.dumps(dict(name='Zjcs.Official.EntityStageMonsterViews',
        rootNamespace='Zjcs.Official.EntityStageMonsterViews', autoReferenced=False, references=[
            'Zjcs.Official.EntityViews', 'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityWorldInput',
            'Zjcs.Official.EntityWorldStages', 'Zjcs.Official.EntityStageOperations', 'Zjcs.Official.MapMonsterLoading', 'Zjcs.Official.World']), indent=2) + '\n').encode()
    for path in list(outputs): outputs[Path(str(path) + '.meta')] = meta(path, path == definition)
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-stage-monster-views:folder').hex
    outputs[Path(str(DEST) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    native = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeStageMonsterViews'
    adapter = native / 'NativeStageMonsterViewBindings.cs'; outputs[adapter] = adapter.read_bytes()
    definition = native / 'Zjcs.Offline.World.NativeStageMonsterViews.asmdef'
    outputs[definition] = (json.dumps(dict(name='Zjcs.Offline.World.NativeStageMonsterViews', autoReferenced=False,
        references=['Config', 'Zjcs.Offline.World.NativeMap14SharedEntities', 'Zjcs.Offline.World.NativeMap14SharedViews',
            'Zjcs.Official.EntityStageMonsterViews', 'Zjcs.Official.EntityWorldInput', 'Zjcs.Official.EntityViews',
            'Zjcs.Official.EntityLifecycle']), indent=2) + '\n').encode()
    for path in (adapter, definition): outputs[Path(str(path) + '.meta')] = meta(path, path == definition)
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-stage-monster-views:native-folder').hex
    outputs[Path(str(native) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    path = ROOT / 'scripts/stage_committed_asset_closure.py'
    inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    for path in (ROOT / 'unity/Assets/Game/Runtime/Official/EntityWorldInput/ECStageBehaviourBaseView.cs',
            ROOT / 'unity/Assets/Game/Runtime/Official/EntityWorldInput/IMyStageBehaviour.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/MainlineSharedEntityCreation.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/World/MapTracking/SharedMapTrackingWorld.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(format=1, manifest=source.version, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
        adaptations=['Namespace/imports reuse the migrated ECStageBehaviourBaseView, IMyStageBehaviour and native model loader.',
            'Original shared component/list identities cross explicit data boundaries; no monster array or formula is recreated.',
            'The current shared Formula.GetMainMonster consumes the actual original monster list.',
            'Shared local snapshot creation supplies original StageInfoParser.Get-generated monster data before views or tracking run; tracking no longer mutates the roster.',
            'Original Unity implicit null tests and SerializeReference type metadata are restored for this managed view.'],
        scope='Original stage index, current stage, team-support node, monster selection, load and release ordering. '
              'The complete native entity and formal scene supply the owning shared world, resource pool and view lifecycle.')
    return outputs, (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode()


def main(write=False):
    outputs, proof = build(); outputs[RECEIPT] = proof
    for path, raw in outputs.items():
        if write: path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        elif path.read_bytes().replace(b'\r\n', b'\n') != raw.replace(b'\r\n', b'\n'): raise ValueError('Original stage monster view differs: ' + str(path))
    print('Current original stage monster views verified')


def stage_tracking_dependencies(work, head):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    lock = work / 'world-unity/Temp/UnityLockfile'
    if lock.exists():
        with lock.open('r+b'): pass
    def copy(source, target):
        source, target = Path(source), Path(target)
        if target.exists():
            a, b = source.stat(), target.stat()
            if a.st_size == b.st_size and a.st_mtime_ns == b.st_mtime_ns: return str(target)
        return shutil.copy2(source, target)
    snapshot = work / ('stage-monster-runtime-' + head)
    snapshot.mkdir(exist_ok=True)
    names = ('MapTrackingDataCurrent', 'MapTrackingNativeCurrent', 'MapTrackingResourcePointsCurrent', 'NativeMiniMapMarkersCurrent')
    data = ['unity/Assets/Game/Resources/MainlineMiniMap/' + name + '.json' + suffix
        for name in ('current-marker-data', 'current-entity-data', 'current-region-displays') for suffix in ('', '.meta')]
    if not (snapshot / '.tracking-complete-v2').exists():
        with (snapshot / 'tracking-committed.tar').open('wb') as output:
            subprocess.run(['git', 'archive', head, *[
                'unity/Assets/Official/World/Shared/' + name + suffix
                for name in names for suffix in ('', '.meta')], *data], cwd=ROOT, stdout=output, check=True)
        with tarfile.open(snapshot / 'tracking-committed.tar') as source: source.extractall(snapshot, filter='data')
        (snapshot / '.tracking-complete-v2').write_text(head, 'utf8')
    for name in names:
        relative = 'Assets/Official/World/Shared/' + name
        shutil.copytree(snapshot / 'unity' / relative, work / 'world-unity' / relative, dirs_exist_ok=True, copy_function=copy)
        copy(snapshot / 'unity' / (relative + '.meta'), work / 'world-unity' / (relative + '.meta'))
    for relative in data:
        target = work / 'world-unity' / relative.removeprefix('unity/')
        target.parent.mkdir(parents=True, exist_ok=True)
        copy(snapshot / relative, target)
    font = 'unity/Assets/Official/World/Map/13/NativeText'
    catalog = 'unity/Assets/Game/Resources/Map13/Native/native-text-catalog.asset'
    if not (snapshot / '.tracking-font-complete').exists():
        with (snapshot / 'tracking-font-committed.tar').open('wb') as output:
            subprocess.run(['git', 'archive', head, font, font + '.meta', catalog, catalog + '.meta'],
                cwd=ROOT, stdout=output, check=True)
        with tarfile.open(snapshot / 'tracking-font-committed.tar') as source: source.extractall(snapshot, filter='data')
        (snapshot / '.tracking-font-complete').write_text(head, 'utf8')
    shutil.copytree(snapshot / font, work / 'world-unity' / font.removeprefix('unity/'), dirs_exist_ok=True, copy_function=copy)
    for relative in (font + '.meta', catalog, catalog + '.meta'):
        target = work / 'world-unity' / relative.removeprefix('unity/')
        target.parent.mkdir(parents=True, exist_ok=True)
        copy(snapshot / relative, target)
    from stage_committed_asset_closure import stage
    stage(work, head, ['unity/Assets/Game/Resources/Home/' + name + '.asset'
        for name in ('OfflineHomeCurrencyImages', 'OfflineHomeCurrencyAssets')] + [
        'unity/Assets/Official/Partners/Appearance/Resources/Partners/appearance-resources.asset',
        'unity/Assets/Game/Resources/Partners/OfficialPartnerPlayerPortraitResources.asset',
        'unity/Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
        'unity/Assets/Game/Resources/ProfessionUI/scene-weapon-sources.asset'])


def stage_validation(work, baseline_head=None):
    work = work.resolve(); project = work / 'world-unity'
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file(): raise ValueError('Use an owned validation workspace')
    if not (project / 'Assets/Game/Runtime').is_dir(): raise ValueError('Prepare the isolated island entry project first')
    lock = project / 'Temp/UnityLockfile'
    if lock.exists():
        with lock.open('r+b'): pass
    head = subprocess.check_output(['git', 'rev-parse', (baseline_head or 'HEAD') + '^{commit}'], cwd=ROOT).decode().strip()
    snapshot = work / ('stage-monster-runtime-' + head)
    if not (snapshot / '.complete').exists():
        snapshot.mkdir(exist_ok=True); archive = snapshot / 'committed.tar'
        with archive.open('wb') as output:
            subprocess.run(['git', 'archive', head, 'unity/Assets/Game/Runtime',
                'unity/Assets/Official/World/Shared/MapTrackingDataCurrent'], cwd=ROOT, stdout=output, check=True)
        with tarfile.open(archive) as source: source.extractall(snapshot, filter='data')
        (snapshot / '.complete').write_text(head, 'utf8')
    runtime = project / 'Assets/Game/Runtime'
    backup = work / ('entry-runtime-before-stage-monster-' + uuid.uuid4().hex)
    assert runtime.resolve().is_relative_to(work) and backup.resolve().is_relative_to(work)
    runtime.rename(backup)
    shutil.copytree(snapshot / 'unity/Assets/Game/Runtime', runtime)
    # Preserve the isolated clone's existing compatibility input when the
    # committed project still consumes this previously staged icon catalog.
    for name in ('EquipmentIconAssets.cs', 'EquipmentIconAssets.cs.meta'):
        relative = Path('Official/EquipmentUI') / name
        if not (runtime / relative).exists() and (backup / relative).exists(): shutil.copy2(backup / relative, runtime / relative)
    for name in ('current-stage-monster-views-source-manifest.json', 'current-map-monster-loader-source-manifest.json'):
        proof = json.loads((ROOT / 'assets/reference/official-map' / name).read_bytes())
        for relative, digest in proof['outputs'].items():
            source = ROOT / relative
            if sha(source.read_bytes()) != digest: raise ValueError('Changed stage view source: ' + relative)
            if relative.startswith('unity/Assets/'):
                target = project / relative.removeprefix('unity/'); target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, target)
    for relative in ('Offline/World/NativeMap14SharedEntities/MainlineSharedEntityCreation.cs',
            'Offline/World/MapTracking/SharedMapTrackingWorld.cs'):
        shutil.copy2(ROOT / 'unity/Assets/Game/Runtime' / relative, runtime / relative)
    stage_tracking_dependencies(work, head)
    proof = json.loads((ROOT / 'assets/reference/official-map/current-world-monster-view-5001-source-manifest.json').read_bytes())
    for relative, digest in proof['outputs'].items():
        source = ROOT / relative
        if sha(source.read_bytes()) != digest: raise ValueError('Changed original monster view: ' + relative)
        target = project / relative.removeprefix('unity/'); target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, target)
    folder = project / 'Assets/Editor/StageMonsterViewsValidation'; folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/stage_monster_views_validation.cs', folder / 'StageMonsterViewsValidation.cs')
    (folder / 'StageMonsterViewsValidation.asmdef').write_text(json.dumps(dict(name='Zjcs.Validation.StageMonsterViews', includePlatforms=['Editor'],
        references=['Zjcs.Official.EntityViews', 'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityWorldInput', 'Zjcs.Official.EntityTransformViews',
            'Zjcs.Official.EntityStageMonsterViews', 'Zjcs.Official.EntityWorldStages', 'Zjcs.Official.LegacyWorldStages',
            'Zjcs.Official.MapMonsterLoading', 'Zjcs.Official.EntityLoading', 'Zjcs.Official.World', 'Zjcs.Official.StorySourceFade',
            'Zjcs.Official.MapMonsterPooling', 'Zjcs.Official.StoryPlayableManager',
            'Zjcs.Offline.World.NativeMap14SharedEntities', 'Zjcs.Offline.World.NativeMap14SharedViews',
            'Zjcs.Offline.World.NativeStageMonsterViews', 'Zjcs.Offline.World.MapTracking', 'Zjcs.Offline.World.MainlinePlayerState',
            'Zjcs.Offline.State', 'Zjcs.Offline.Progression', 'Zjcs.Presentation.World', 'spine-unity', 'spine-csharp',
            'Unity.RenderPipelines.Universal.Runtime']), indent=2) + '\n', 'utf8')
    (work / 'entry-runtime-snapshot.json').write_text(json.dumps(dict(head=head, path=str(snapshot), previous_runtime=str(backup)), indent=2), 'utf8')
    print('Staged StageMonsterViewsValidation.Run with committed runtime baseline', head)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--write', action='store_true'); parser.add_argument('--validation-workspace', type=Path)
    parser.add_argument('--baseline-head', help='Committed runtime baseline for the isolated validation clone')
    args = parser.parse_args(); main(args.write)
    if args.validation_workspace: stage_validation(args.validation_workspace, args.baseline_head)
