"""Port the selected original entry and blessing tooltips with explicit scene services."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_treasure_detail_controls import original_method
from prepare_treasure_item_sources import write_output

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/PropertyTooltipUI'
RECEIPT = ROOT / 'assets/reference/property-tooltip-controls-source-manifest.json'
NAMES = ('EntryDetailDialog', 'EntryDetailDialogItem', 'EntryDetailAdditionBaseItem',
         'EntryDetailAdditionEndTimeItem', 'PopTipNormal', 'PopTipBlessProp', 'RankIsMatchDesc')
HEADER = '''// Original property tooltip controllers; explicit scene input, resource and window boundaries.
using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.SkillsUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Rank = System.Int32;
namespace Zjcs.Official.PropertyTooltipUI {
'''


def replace(text, before, after):
    if before not in text:
        raise ValueError('Review changed original tooltip source: ' + before[:90])
    return text.replace(before, after)


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    originals = [code / (name + '.cs') for name in NAMES]
    inputs = source.verify_code_files(originals)
    outputs = {}
    for name, path in zip(NAMES, originals):
        text = path.read_text('utf-8-sig').replace('\r\n', '\n')
        text = re.sub(r'^using [^\n]+;\n|^\[UIWindow\([^\n]+\)\]\n|^\s*//IL_[^\n]*\n', '', text, flags=re.M)
        text = re.sub(r'\s*\[Inject\]\n\s*(?:protected IInputOperationModule InputOperationModule|private IResourceLoader ResourceLoader) \{ get; set; \}', '', text)
        text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
        if name not in ('EntryDetailAdditionBaseItem', 'EntryDetailAdditionEndTimeItem'):
            text = re.sub(r'(public class \w+ : [^\n]+\n\{)', r'\1\n    public IPropertyTooltipServices Services { get; set; }', text, count=1)
        if name == 'EntryDetailDialog':
            start = text.index('\t[StructLayout(')
            end = text.index('\tpublic RectTransform Rect;', start)
            text = text[:start] + text[end:]
            start = text.index('\tpublic struct EntryDetailData(')
            end = text.index('\n\tpublic RectTransform Rect;', start)
            text = text[:start] + '''    public struct EntryDetailData {
        public string IconSpritePath, BgSpritePath;
        public int StackCount;
        public ProfessionItemText NameStr, DescStr;
        public Dictionary<EntryDetailAdditionInfoType,EntryDetailAdditionBaseInfo> AdditionInfoDic;
        public EntryDetailData(string spritePath, ProfessionItemText nameStr, ProfessionItemText descStr,
            string bgSpritePath=null, Dictionary<EntryDetailAdditionInfoType,EntryDetailAdditionBaseInfo> additionInfoDic=null, int stackCount=0) {
            IconSpritePath=spritePath;BgSpritePath=bgSpritePath;StackCount=stackCount;
            NameStr=nameStr;DescStr=descStr;AdditionInfoDic=additionInfoDic;
        }
    }
''' + text[end:]
            body = original_method(text, 'private UniTaskVoid Refresh(CancellationToken cancellationToken)')
            text = replace(text, body, '''private async UniTaskVoid Refresh(CancellationToken cancellationToken)
    {
        while (!mLoopVerticalScrollRect.isActiveAndEnabled)
            await UniTask.Yield((PlayerLoopTiming)8, cancellationToken);
        mLoopVerticalScrollRect.dataSource=this;
        mLoopVerticalScrollRect.totalCount=mItemDatas.Count;
        mLoopVerticalScrollRect.RefillCells();
    }''')
            text = re.sub(r'\s*\[AsyncStateMachine\([^\n]+\)\]\n', '\n\t', text)
            start = text.index('\t\t\tGLoggerDebugInterpolatedStringHandler message')
            end = text.index('\n\t\t}', start)
            text = text[:start] + '\t\t\tDebug.LogWarning("无法获取组件EntryDetailDialogItem:" + transform.name);' + text[end:]
            text = replace(text, 'Services.UnhookGlobalPointerDown(OnGameObjectPointerDown);' if 'Services.UnhookGlobalPointerDown' in text else 'InputOperationModule.UnhookOnInput<OnGlobalPointerDownResult>(OnGameObjectPointerDown);',
                           'Services.UnhookGlobalPointerDown(OnGameObjectPointerDown);\n        mCancellationTokenSource?.Cancel();mCancellationTokenSource?.Dispose();mCancellationTokenSource=null;')
        text = text.replace('InputOperationModule.HookOnInput<OnGlobalPointerDownResult>(OnGameObjectPointerDown);', 'Services.HookGlobalPointerDown(OnGameObjectPointerDown);')
        text = text.replace('InputOperationModule.UnhookOnInput<OnGlobalPointerDownResult>(OnGameObjectPointerDown);', 'Services.UnhookGlobalPointerDown(OnGameObjectPointerDown);')
        text = text.replace('OnGlobalPointerDownResult result', 'Vector2 screenPosition').replace('result.ScreenPos', 'screenPosition')
        text = text.replace('WindowManager.Instance.Close(', 'Services.Close(')
        text = text.replace('Input.mousePosition', 'Services.PointerPosition')
        text = text.replace('Vector2.op_Implicit(Services.PointerPosition)', 'Services.PointerPosition')
        text = text.replace('Vector2.op_Implicit(mousePosition)', '(Vector2)mousePosition').replace('Vector2.op_Implicit(screenPos)', '(Vector2)screenPos')
        text = text.replace('UIUtils.GetRealCanvasSize(', 'PartnerAdventureUiUtils.GetRealCanvasSize(')
        text = text.replace('UIUtils.SetRectPopPosInScreen(', 'PartnerAdventureUiUtils.SetRectPopPosInScreen(')
        text = text.replace('UIUtils.CheckIfClickInsideUI(Rect, screenPosition)', 'PartnerAdventureUiUtils.CheckIfClickInsideUI(Rect, screenPosition, mCanvas.worldCamera)')
        text = text.replace('UIUtils.CheckIfClickInsideUI((RectTransform)((Component)mTransform).transform, screenPosition)', 'PartnerAdventureUiUtils.CheckIfClickInsideUI((RectTransform)((Component)mTransform).transform, screenPosition, mCanvas.worldCamera)')
        text = text.replace('ref pos);', 'out pos);').replace('ref val2);', 'out val2);')
        text = text.replace('LanguageUtils.GetSeasonNameByRank(showRank)', 'Services.SeasonName(showRank)')
        text = text.replace('List<HyperLinkParameterBase>', 'List<IPropertyTooltipHyperlinkParameter>')
        text = text.replace('is HyperLinkBlessPropParam hyperLinkBlessPropParam', 'is IPropertyTooltipBlessParameter hyperLinkBlessPropParam')
        if name == 'EntryDetailDialogItem':
            text = text.replace('DisposableBag mDisposableBag', 'ProfessionResourceOperationBag mDisposableBag')
            text = text.replace('mDisposableBag = default;', 'mDisposableBag = new ProfessionResourceOperationBag();')
            text = re.sub(r'Disposable.AddTo<AssetOperationHandle<Sprite>>\(ResourceLoader.LoadSprite\((mData\.(?:IconSpritePath|BgSpritePath))\), ref mDisposableBag\)',
                          r'mDisposableBag.Add(Services.Resources.LoadAsset<Sprite>(PropertyTooltipResources.ImagePath(\1)))', text)
            text = replace(text, 'UIUtils.Instantiate(Disposable.AddTo<AssetOperationHandle<GameObject>>(ResourceLoader.LoadAssetByGuid<GameObject>(value2.AssetGuid), ref mDisposableBag).Result, mAdditionGoContainer)',
                           'Services.Instantiate(mDisposableBag.Add(Services.Resources.LoadAssetByGuid<GameObject>(value2.AssetGuid)).Result, mAdditionGoContainer)')
        for forbidden in ('Framework.', '[Inject]', 'InputOperationModule', 'WindowManager.', 'GLogger', 'AssetOperationHandle', 'UIUtils.'):
            if forbidden in text:
                raise ValueError('Bind the original tooltip dependency: ' + name + ': ' + forbidden)
        outputs[DEST / (name + '.cs')] = (HEADER + text + '\n}\n').encode('utf8')
    return inputs, outputs


def prepare(check):
    inputs, outputs = build()
    inputs['scripts/prepare_property_tooltip_controls.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for path in list(outputs):
        token = hashlib.md5(('zjcs:property-tooltip:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    record = dict(manifest=OfficialSource().version, inputs=inputs,
                  outputs={p.relative_to(ROOT).as_posix(): hashlib.sha256(raw).hexdigest() for p, raw in outputs.items()},
                  adaptations=['Keep original tooltip hierarchy, list data, display text, positioning and outside-pointer dismissal.',
                               'Supply scene input/resources/windows and the shared original rank-to-season name owner.',
                               'Restore the compiler-generated async list refresh; cancel deferred work after popup disable.'])
    outputs[RECEIPT] = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if check:
            if not path.exists() or path.read_bytes() != raw:
                raise ValueError('Original property tooltip controls differ: ' + str(path))
        else:
            if path != RECEIPT and path.exists() and path.read_bytes() != raw and hashlib.sha256(path.read_bytes()).hexdigest() != previous.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another property tooltip edit: ' + str(path))
            write_output(path, raw)
    print('PROPERTY_TOOLTIP_CONTROLS_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
