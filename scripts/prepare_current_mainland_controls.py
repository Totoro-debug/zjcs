"""Port the fixed-source mainland scrolling controls without changing their math."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory

DEST = 'unity/Assets/Game/Runtime/Official/MainlandUI/'


def clean(text):
    text = re.sub(r'^\s*//IL_[^\n]*\n', '\n', text, flags=re.M)
    text = re.sub(r'^\s*\[CompilerGenerated\]\s*\n', '\n', text, flags=re.M)
    text = text.replace('Object.op_Implicit((Object)(object)scrollbar)', 'scrollbar')
    text = text.replace('Vector2.op_Implicit(', '(Vector2)(')
    text = text.replace('using System.Runtime.CompilerServices;\n', '')
    text = text.replace('using Framework.DependencyInjection;\n', '').replace('using MessagePipe;\n', '')
    return text


def automatic_property(text, declaration):
    start = text.index(declaration)
    opening = text.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[:start] + declaration + ' { get; private set; }' + text[end:]


def type_body(text, name):
    text = clean(text)
    match = re.search(r'public (?:static )?(?:class|enum) ' + name + r'\b', text)
    if not match:
        match = re.search(r'public delegate [^;]+;', text)
        if not match:
            raise ValueError('Original common control type is absent: ' + name)
        return re.sub(r'\s+', '', match.group())
    start = text.index('{', match.end())
    depth, end = 1, start + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return re.sub(r'\s+', '', text[start:end])


def wrap(text):
    imports = re.findall(r'^using [^\n]+;', text, re.M)
    text = re.sub(r'^using [^\n]+;\s*\n', '', text, flags=re.M)
    text = re.sub(r'^namespace FancyScrollView;\s*\n', '', text, flags=re.M)
    return ('// Current source; source math, serialized fields and update order retained.\n'
            + '\n'.join(imports) + '\nusing Object = UnityEngine.Object;\n'
            'namespace Zjcs.Official.MainlandUI\n{\n' + text.strip() + '\n}\n')


def scrolling(text):
    text = clean(text).replace('using EasingCore;', 'using Zjcs.Official.SkillsUI.EasingCore;\nusing Zjcs.Official.SkillsUI.FancyScrollView;')
    text = text.replace('((UIBehaviour)this).Start();', 'base.Start();')
    text = text.replace(', ref beginDragPointerPosition)', ', out beginDragPointerPosition)')
    text = text.replace(', ref val)', ', out val)')
    return wrap(text)


def scalable(text):
    text = clean(text)
    text = text.replace('public struct ScalableScrollItemsEnumerator(List<ScalableScrollItem> scalableScrollItems)',
                        'public struct ScalableScrollItemsEnumerator')
    text = text.replace('private List<ScalableScrollItem> mScalableScrollItems = scalableScrollItems;',
        'private readonly List<ScalableScrollItem> mScalableScrollItems;\n'
        '\t\tpublic ScalableScrollItemsEnumerator(List<ScalableScrollItem> items) { mScalableScrollItems = items; }')
    text = text.replace('public record struct OnScalingEventData(float Scale, Vector2 Pos);',
        'public readonly struct OnScalingEventData\n\t{\n'
        '\t\tpublic readonly float Scale; public readonly Vector2 Pos;\n'
        '\t\tpublic OnScalingEventData(float scale, Vector2 pos) { Scale = scale; Pos = pos; }\n\t}')
    text = re.sub(r'\[Inject\]\s*private IInputOperationModule InputOperationModule \{ get; set; \}',
        'public IMainlandScalableInput InputOperationModule { get; set; }', text)
    text = re.sub(r'\[Inject\]\s*private IPublisher<ScalableScroll, OnScalingEventData> OnScalingEventPublisher \{ get; set; \}',
        'public event Action<ScalableScroll, OnScalingEventData> ScalingEvent;', text)
    text = text.replace('OnScalingEventPublisher.Publish(', 'ScalingEvent?.Invoke(')
    text = text.replace('HookOnInput<OnGlobalZoomResult>', 'HookOnZoom').replace('UnhookOnInput<OnGlobalZoomResult>', 'UnhookOnZoom')
    text = text.replace('UIUtils.GetUiCamera()', 'InputOperationModule?.UiCamera ?? GetComponentInParent<Canvas>()?.rootCanvas.worldCamera')
    text = text.replace('Input.touchCount <= 1', '(InputOperationModule?.TouchCount ?? Input.touchCount) <= 1')
    for method in ('OnEnable', 'OnDisable', 'OnBeginDrag', 'OnEndDrag', 'LateUpdate', 'StopMovement'):
        text = text.replace('((ScrollRect)this).' + method + '(', 'base.' + method + '(')
    text = text.replace(', ref val)', ', out val)').replace(', ref val2)', ', out val2)')
    if '[Inject]' in text or 'Publisher' in text or 'UIUtils.' in text:
        raise ValueError('Review the remaining original scalable-scroll dependency')
    return wrap(text)


def stage(work):
    work = work_directory(work)
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Review the fixed mainland control source')
    code = source.prepared_path / 'official-code'
    paths = [code / 'framework-source/FancyScrollView/Scroller.cs',
             code / 'client-source/ScalableScroll.cs', code / 'client-source/ScalableScrollItem.cs',
             code / 'client-source/OnGlobalZoomResult.cs']
    paths.extend(code / 'client-source' / (name + '.cs')
                 for name in ('WorldMapCommon', 'WorldMapIsland', 'WorldMapBackgroundAdaptor'))
    original = source.verify_code_files(paths)
    shared = {}
    for name in ('Ease', 'Easing', 'EasingFunction', 'MovementType', 'MovementDirection', 'ScrollDirection'):
        family = 'EasingCore' if name in ('Ease', 'Easing', 'EasingFunction') else 'FancyScrollView'
        pinned = code / 'framework-source' / family / (name + '.cs')
        runtime = ROOT / 'unity/Assets/Game/Runtime/Official/SkillsUI' / (name + '.cs')
        if type_body(pinned.read_text('utf-8-sig'), name) != type_body(runtime.read_text('utf-8-sig'), name):
            raise ValueError('Update the common formal control before mainland adoption: ' + name)
        original.update(source.verify_code_files([pinned]))
        shared[runtime.relative_to(ROOT).as_posix()] = identity(runtime)
    outputs = {}
    outputs['Scroller.cs'] = scrolling(paths[0].read_text('utf-8-sig'))
    outputs['ScalableScroll.cs'] = scalable(paths[1].read_text('utf-8-sig'))
    item = automatic_property(clean(paths[2].read_text('utf-8-sig')), 'public Vector3 OriginScale')
    outputs['ScalableScrollItem.cs'] = wrap(item)
    zoom = automatic_property(clean(paths[3].read_text('utf-8-sig')), 'public Vector2 ScreenPos')
    outputs['OnGlobalZoomResult.cs'] = wrap(zoom.replace(' : IInputOperationResult', ''))
    outputs['WorldMapCommon.cs'] = wrap(clean((code / 'client-source/WorldMapCommon.cs').read_text('utf-8-sig')))
    island = clean((code / 'client-source/WorldMapIsland.cs').read_text('utf-8-sig'))
    island = island.replace('public class WorldMapIsland : MonoBehaviour\n{',
        'public class WorldMapIsland : MonoBehaviour\n{\n\tpublic IMainlandMapServices Services { get; set; }')
    island = island.replace('MeManager.MainPlayer.OnWorldMapActived', 'Services.WorldMapActivated')
    island = island.replace('MeManager.MainPlayer != null', 'Services.PlayerAvailable')
    island = island.replace('MeManager.MainPlayer.IsMapAccessible', 'Services.IsMapAccessible')
    outputs['WorldMapIsland.cs'] = wrap(island)
    background = clean((code / 'client-source/WorldMapBackgroundAdaptor.cs').read_text('utf-8-sig'))
    background = background.replace('((UIBehaviour)this).OnEnable();', 'base.OnEnable();')
    background = background.replace('((UIBehaviour)this).OnRectTransformDimensionsChange();', 'base.OnRectTransformDimensionsChange();')
    background = background.replace('(Axis)', '(RectTransform.Axis)')
    outputs['WorldMapBackgroundAdaptor.cs'] = wrap(background)
    outputs['IMainlandScalableInput.cs'] = '''using System;
using UnityEngine;
namespace Zjcs.Official.MainlandUI
{
    // Original global zoom/input and UI-camera boundaries, supplied by the
    // formal scene container before the original OnEnable subscription.
    public interface IMainlandScalableInput
    {
        Camera UiCamera { get; }
        int TouchCount { get; }
        void HookOnZoom(Action<OnGlobalZoomResult> listener);
        void UnhookOnZoom(Action<OnGlobalZoomResult> listener);
    }
}
'''
    outputs['Zjcs.Official.MainlandUI.asmdef'] = json.dumps(dict(name='Zjcs.Official.MainlandUI', autoReferenced=False,
        references=['Unity.ugui', 'UniTask', 'Unity.RenderPipelines.Core.Runtime', 'Zjcs.Official.HomeTipDots', 'Zjcs.Official.SkillsUI',
                    'Zjcs.Official.HomeMainPanelUI', 'Zjcs.Official.ProfessionUI', 'Zjcs.Official.WorldUI']), indent=2) + '\n'
    runtime_bindings = {}
    for path in (ROOT / DEST).glob('*.cs'):
        if path.name in outputs:
            continue
        for consumed in (path, Path(str(path) + '.meta')):
            runtime_bindings[consumed.relative_to(ROOT).as_posix()] = identity(consumed)
        for family in ('client-source', 'framework-source', 'launch-source'):
            pinned = code / family / path.name
            if pinned.is_file():
                original.update(source.verify_code_files([pinned]))
                break
        if path.name == 'MainlandTipConditions.cs':
            names = re.findall(r'public (?:sealed |abstract )?class (TipDot\w+)', path.read_text('utf8'))
            original.update(source.verify_code_files([code / 'client-source' / (name + '.cs') for name in names]))
    folder = work / 'current-mainland-controls'
    records = []
    for name, text in outputs.items():
        relative = DEST + name
        target = folder / 'staged' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = text.encode('utf8'); target.write_bytes(raw)
        records.append(dict(path=relative, staged=identity(target), previous=identity(ROOT / relative) if (ROOT / relative).is_file() else None))
        meta = Path(str(target) + '.meta')
        guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-mainland-control:' + name).hex
        importer = 'AssemblyDefinitionImporter' if name.endswith('.asmdef') else 'MonoImporter'
        meta.write_text('fileFormatVersion: 2\nguid: ' + guid + '\n' + importer + ':\n  externalObjects: {}\n', 'utf8')
        records.append(dict(path=relative + '.meta', staged=identity(meta), previous=identity(ROOT / (relative + '.meta')) if (ROOT / (relative + '.meta')).is_file() else None))
    proof = dict(manifest=source.version, original_sources=original, shared_controls=shared,
                 runtime_bindings=runtime_bindings, outputs=records,
                 generator=identity(Path(__file__)), adaptations=[
                     'Namespace and existing common FancyScrollView enums/Easing; retain all formulas and serialized defaults.',
                     'Translate decompiler-only primary structs/field accessors/base calls and ref/out API spellings.',
                     'Inject original zoom subscriptions and UI camera; publish original scaling data through a scoped event.'])
    (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Staged complete original mainland scrolling controls.', flush=True)


def install(work):
    work = work_directory(work)
    proof = json.loads((work / 'current-mainland-controls/source-manifest.json').read_bytes())
    if proof['manifest'] != OfficialSource().version or identity(Path(__file__)) != proof['generator']:
        raise ValueError('Review the staged mainland control inputs')
    for path, expected in proof['original_sources'].items():
        if identity(ROOT / path)['sha256'] != expected:
            raise ValueError('Original mainland control changed: ' + path)
    for path, expected in proof['shared_controls'].items():
        if identity(ROOT / path) != expected:
            raise ValueError('Preserve the changed shared control: ' + path)
    for path, expected in proof.get('runtime_bindings', {}).items():
        if identity(ROOT / path) != expected:
            raise ValueError('Review changed native mainland binding: ' + path)
    plan = []
    for row in proof['outputs']:
        staged, target = ROOT / row['staged']['path'], ROOT / row['path']
        if identity(staged) != row['staged']:
            raise ValueError('Mainland control staging changed')
        if target.is_file() and target.read_bytes() != staged.read_bytes() and identity(target) != row['previous']:
            raise ValueError('Preserve changed mainland control: ' + row['path'])
        plan.append((staged, target))
    for staged, target in plan:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.is_file() or target.read_bytes() != staged.read_bytes():
            target.write_bytes(staged.read_bytes())
    parent = ROOT / DEST.rstrip('/')
    meta = Path(str(parent) + '.meta')
    if not meta.is_file():
        guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-mainland-control:folder').hex
        meta.write_text('fileFormatVersion: 2\nguid: ' + guid + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n', 'utf8')
    proof['installed_outputs'] = [identity(target) for _, target in plan]
    receipt = ROOT / 'assets/reference/mainland-ui/scroll-controls-source-manifest.json'
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed original mainland scrolling controls.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else stage(args.workspace)
