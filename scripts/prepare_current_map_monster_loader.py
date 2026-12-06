"""Migrate the current native map monster loader and its explicit host ports."""
import argparse
import hashlib
import json
import shutil
import uuid
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/MapMonsterLoading'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-monster-loader-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def metadata(path, assembly=False):
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-monster-loader:' + path.relative_to(ROOT).as_posix()).hex
    importer = 'AssemblyDefinitionImporter' if assembly else 'MonoImporter'
    return ('fileFormatVersion: 2\nguid: ' + token + '\n' + importer
            + ':\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()


def build():
    source = OfficialSource()
    original = source.prepared_path / 'official-code/client-source'
    names = ('MapMonsterLoader', 'IMapMonsterLoadHandler')
    inputs = source.verify_code_files([original / (name + '.cs') for name in names])
    outputs = {}
    for name in names:
        body = (original / (name + '.cs')).read_text('utf-8-sig')
        body = body.replace('using Framework.DependencyInjection;\n', '')
        if name == 'MapMonsterLoader':
            assert body.count('public class MapMonsterLoader : MonoBehaviour') == 1
            body = body.replace('public class MapMonsterLoader : MonoBehaviour', 'public class MapMonsterLoader : MonoBehaviour, IMonsterModelLifetime')
            old = '\t[Inject]\n\tprivate IMapMonsterLoadHandler MapMonsterLoadHandler { get; set; }'
            assert body.count(old) == 1
            body = body.replace(old, '''\tprivate IMapMonsterLoadHandler MapMonsterLoadHandler { get; set; }
\tprivate Func<SkeletonRenderer, NativeActorFadeRenderer> fadeRenderer;

\tpublic void Configure(IMapMonsterLoadHandler handler, Func<SkeletonRenderer, NativeActorFadeRenderer> bindFadeRenderer)
\t{
\t\tMapMonsterLoadHandler = handler ?? throw new ArgumentNullException(nameof(handler));
\t\tfadeRenderer = bindFadeRenderer ?? throw new ArgumentNullException(nameof(bindFadeRenderer));
\t}''')
            old = 'SpriteRendererList.SkeletonRenderer = component;'
            assert body.count(old) == 1
            body = body.replace(old, 'SpriteRendererList.SkeletonRenderer = fadeRenderer(component);')
        imports = '''// Current original implementation; service injection and the shared fade boundary are explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.BattleMaterialPlayables;
using Zjcs.Official.EntityMapViews;
'''
        at = body.index('public ')
        body = imports + body[:at] + 'namespace Zjcs.Official.MapMonsterLoading\n{\n' + body[at:] + '\n}\n'
        outputs[DEST / (name + '.cs')] = body.encode('utf8')
    definition = DEST / 'Zjcs.Official.MapMonsterLoading.asmdef'
    outputs[definition] = (json.dumps(dict(name='Zjcs.Official.MapMonsterLoading',
        rootNamespace='Zjcs.Official.MapMonsterLoading', autoReferenced=False, references=[
            'Zjcs.Official.StorySourceFade', 'Zjcs.Official.StoryAnimation',
            'Zjcs.Official.ProfessionUI', 'Zjcs.Official.BattleMaterialPlayables',
            'Zjcs.Official.EntityMapViews',
            'spine-unity', 'spine-csharp']), indent=2) + '\n').encode()
    for path in list(outputs):
        outputs[Path(str(path) + '.meta')] = metadata(path, path == definition)
    token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-map-monster-loader:folder').hex
    outputs[Path(str(DEST) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token
        + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
    for path in (ROOT / 'scripts/prepare_current_map_monster_loader.py',):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(format=1, manifest=source.version, inputs=inputs,
        outputs={p.relative_to(ROOT).as_posix(): sha(raw) for p, raw in outputs.items()},
        adaptations=[
            'Namespace and imports bind the already migrated animation, appearance, follower and sprite-fade components.',
            'Configure replaces injected handler assignment; the handler retains the original four borrow/return methods.',
            'The existing shared NativeActorFadeRenderer boundary receives the same actual Spine skeleton through an explicit adapter.',
            'The existing pre-unload event implements the shared IMonsterModelLifetime contract consumed by the original shallow-water view.',
        ],
        scope='Original MapMonsterLoader.Load/Release/Clear and follower, monster and shadow cleanup. The scene pool, original display hierarchy and stage-view integration are separate consumers.')
    return outputs, (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode()


def main(write=False):
    outputs, proof = build()
    outputs[RECEIPT] = proof
    for path, raw in outputs.items():
        if write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        elif not path.is_file() or path.read_bytes().replace(b'\r\n', b'\n') != raw.replace(b'\r\n', b'\n'):
            raise ValueError('Current map monster loader differs: ' + str(path))
    print('Current map monster loader verified:', len(outputs) - 1, 'source/module files')


def stage_validation(work):
    work = work.resolve()
    project = work / 'world-unity'
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned island validation workspace')
    model = project / 'Assets/Official/World/Map/10/NativeNpcViewsCurrent/Resources/Map10/Native/Npcs/8402-model.asset'
    if not model.is_file():
        raise ValueError('Stage the original island entry resources before probing the native loader boundary')
    runtime = project / 'Assets/Game/Runtime'
    for relative in ('Official/MapMonsterLoading', 'Official/MapMonsterLoading.meta',
                     'Presentation/World/NativeSpineMapMonsterFadeRenderer.cs',
                     'Presentation/World/NativeSpineMapMonsterFadeRenderer.cs.meta'):
        source = ROOT / 'unity/Assets/Game/Runtime' / relative
        target = runtime / relative
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    # Keep the existing isolated runtime baseline. Only add this adapter's
    # direct dependency; do not import other sessions' unfinished runtime work.
    definition = runtime / 'Presentation/World/Zjcs.Presentation.World.asmdef'
    raw = definition.read_bytes()
    data = json.loads(raw)
    if 'Zjcs.Official.StorySourceFade' not in data['references']:
        last = json.dumps(data['references'][-1]).encode()
        if raw.count(last) != 1:
            raise ValueError('Resolve the isolated world assembly reference list')
        newline = b'\r\n' if b'\r\n' in raw else b'\n'
        definition.write_bytes(raw.replace(last, last + b',' + newline + b'        "Zjcs.Official.StorySourceFade"'))
    folder = project / 'Assets/Editor/MapMonsterLoaderValidation'
    folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/map_monster_loader_validation.cs', folder / 'MapMonsterLoaderValidation.cs')
    (folder / 'MapMonsterLoaderValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.MapMonsterLoader', includePlatforms=['Editor'], references=[
            'Zjcs.Presentation.World', 'Zjcs.Official.MapMonsterLoading', 'Zjcs.Official.ProfessionUI',
            'Zjcs.Official.StoryAnimation', 'Zjcs.Official.StorySourceFade',
            'Zjcs.Official.BattleMaterialPlayables', 'spine-unity', 'spine-csharp']), indent=2) + '\n', 'utf8')
    print('Staged the original loader and native SDK boundary fixture:', project)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--validation-workspace', type=Path,
                        help='Stage the native loader fixture in an existing owned island entry project')
    args = parser.parse_args()
    main(args.write)
    if args.validation_workspace:
        stage_validation(args.validation_workspace)
