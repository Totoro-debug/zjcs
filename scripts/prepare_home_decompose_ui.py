"""Migrate the complete original furnace decompose controllers and preview flow."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_cooking_ui_controls import clean
from npc_travel_language import language

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDecomposeUI'
RECEIPT = ROOT / 'assets/reference/home-decompose-ui-controls-source-manifest.json'
NAMES = ('DecomposePanel', 'DecomposePanelListItem', 'DecomposePreviewContent',
    'DecomposePreviewItem', 'DecomposePreviewContentSimpleController',
    'DecomposePreviewContentScrollRectController', 'IDecomposePreviewContentController',
    'EquipSplitPanelDetailPanelQuickSelectItem', 'EquipSplitPanelSelectedType')
HEADER = """// Fixed official source 911_156995; original furnace decompose controller.
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using UnityEngine.Serialization;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using PlayerItemDataWrap = Zjcs.Official.HomeDecomposeUI.HomeDecomposeItemData;
using Player = Zjcs.Official.HomeDecomposeUI.IHomeDecomposePlayer;
using ItemInfo = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemInfo;
using DecomposeItemComparer = Zjcs.Official.HomeDecomposeUI.IHomeDecomposeItemComparer;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using EquipPos = System.Int32;
using PlayerItemStatus = System.Int32;
using Rank = System.Int32;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Object = UnityEngine.Object;
namespace Zjcs.Official.HomeDecomposeUI {
"""
INJECT = """
    private IHomeDecomposeViewServices services;
    private IHomeDecomposeViewServices Services => services ?? throw new InvalidOperationException("Bind the original decompose owner before activation.");
    public void Configure(IHomeDecomposeViewServices value) {
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original decompose owner while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }
"""


def replace_method(text, signature, body):
    before = original_method(text, signature)
    if text.count(before) != 1:
        raise ValueError('Ambiguous original decompose method: ' + signature)
    return text.replace(before, body)


def adapt(name, text):
    text = clean(text).replace('StateSwitcher<', 'WorldStateSwitcher<')
    text = re.sub(r'TryGetComponent<([^>]+)>\(ref ([^)]+)\)', r'TryGetComponent<\1>(out \2)', text)
    needs_services = name not in ('IDecomposePreviewContentController',
        'EquipSplitPanelDetailPanelQuickSelectItem', 'EquipSplitPanelSelectedType')
    if needs_services:
        at = text.index('\n{', text.index('public class ')) + 2
        text = text[:at] + INJECT + text[at:]
    if name == 'DecomposePanel':
        text = text.replace('List<ConditionHandlerRegistration>', 'List<IDisposable>')
        start = text.index('\t\tList<FunctionLimitInfo> infoListByType')
        end = text.index('\n\t\tRefreshQuickSelectItems();', start)
        text = text[:start] + """        foreach (var condition in Services.SplitFunctionConditions)
            mConditionRegistrationList.Add(Services.SubscribeCondition(condition, RefreshQuickSelectItems));""" + text[end:]
        text = text.replace('ConditionHandlerRegistration mConditionRegistration', 'IDisposable mConditionRegistration')
        text = text.replace('new DecomposeItemComparer(MeManager.MainPlayer)', 'Services.CreateComparer(MeManager.MainPlayer)')
        text = text.replace('MeManager.MainPlayer.IsFunctionLimit(FunctionType.SplitEquip, (int)', 'MeManager.MainPlayer.IsFunctionLimit((int)')
        text = text.replace('!PlayerItemTreasurePieceGroupSplitUtil.CheckTreasurePieceCountVaild(MeManager.MainPlayer, splitItems, out var _, out var groupCount, out var itemId)',
            '!Services.CheckTreasurePieceCountValid(MeManager.MainPlayer, splitItems, out var groupCount, out var itemId)')
        text = text.replace('LanguageManager.Instance.GetText(LanguageUtils.GetItemNameKey(itemId))', 'Services.GetItemName(itemId)')
        # Match decompiled whitespace without changing the surrounding branch.
        text, count = re.subn(r'WindowManager\.Instance\.Popup\(\(ConfirmDialog go\) =>\s*\{\s*go\.Init\("ui_decomposepanel_equip_piece_tip", DecomposeEquip\);\s*\}\);',
            'Services.Confirm("ui_decomposepanel_equip_piece_tip", DecomposeEquip);', text)
        if count != 1: raise ValueError('Original equipment piece confirmation changed')
        start = text.index('\t\tPlayerItemSplitRequest req =')
        end = text.index('\n\t}', start)
        text = text[:start] + """        Services.Decompose(dictionary, () =>
        {
            SelectedItems.Clear();
            RefreshEquips();
        });""" + text[end:]
        start = text.index('\t\t\t\t\tGLoggerErrorInterpolatedStringHandler')
        end = text.index('\n\t\t\t\t}', start)
        text = text[:start] + '                    Services.ReportInvalidIndex(key);' + text[end:]
        text = replace_method(text, 'public static long GetItemCanSplitCount(',
            'public long GetItemCanSplitCount(PlayerItemDataWrap itemData) => Services.GetFinallyCanSplitCount(itemData);')
        text = replace_method(text, 'public static bool IsItemDataSplitValid(',
            'public bool IsItemDataSplitValid(PlayerItemDataWrap itemData) => Services.CheckCanShow(itemData, Services.GetFinallyCanSplitCount(itemData), out _);')
        text = re.sub(r'\s*PlayerItemSplitStrategyContext playerItemSplitStrategyContext = new PlayerItemSplitStrategyContext\s*\{\s*Player = MeManager.MainPlayer\s*\};', '', text)
        text = text.replace('static IEnumerable<PlayerItemDataWrap> GetSelectedItems(', 'IEnumerable<PlayerItemDataWrap> GetSelectedItems(')
        text = text.replace('.AsValueEnumerable()', '').replace('Utils.', 'HomeDecomposeCollections.')
    if name == 'DecomposePanelListItem':
        start = text.index('\t\t\t\tEquipTypeInfoParser equipTypeInfoParser')
        end = text.index('\n\t\t\t}', start)
        text = text[:start] + """                EquipPos targetPos = Services.GetEquipPosition(mItemData.Info.ItemType);
                Services.PopupEquipmentCompare(targetPos, mItemData.ItemIndex);""" + text[end:]
    if name == 'DecomposePreviewContent':
        text = text.replace('public SortKey(int classId)', 'public SortKey(int classId, IHomeDecomposeViewServices owner)')
        text = text.replace('ClassId = classId;', 'ClassId = classId; services = owner;')
        text = text.replace('public int ClassId { get; }', 'private readonly IHomeDecomposeViewServices services;\n        public int ClassId { get; }')
        text = text.replace('\t\t\tItemInfoParser itemInfoParser = Parsers.Instance.ItemInfoParser;', '')
        text = text.replace('itemInfoParser.Get(', 'services.GetItemInfo(')
        text = text.replace('new SortKey(item.Key)', 'new SortKey(item.Key, Services)').replace('new SortKey(item3.Key)', 'new SortKey(item3.Key, Services)')
        text = text.replace('PlayerItemTreasurePieceGroupSplitUtil.GetPieceGroupSplitAward(items)', 'Services.GetPieceGroupSplitAward(items)')
    if name == 'DecomposePreviewItem':
        text = text.replace('DisposableBag mBag', 'ProfessionResourceOperationBag mBag')
        text = text.replace('IResourceLoader ResourceLoader', 'IProfessionImageResourceLoader ResourceLoader')
        text = text.replace('mBag = default;', 'mBag = new ProfessionResourceOperationBag();')
        text = text.replace('mBag.Dispose();', 'mBag?.Dispose();')
        text = text.replace('Parsers.Instance.ItemInfoParser.Get(', 'Services.GetItemInfo(')
        text = text.replace('AssetOperationHandle<Sprite> assetOperationHandle = Disposable.AddTo<AssetOperationHandle<Sprite>>(ResourceLoader.LoadSprite(itemInfo.Icon), ref mBag);',
            'var assetOperationHandle = mBag.Add(ResourceLoader.LoadAsset<Sprite>("Assets/Image/" + itemInfo.Icon));')
    if name == 'DecomposePreviewContentSimpleController':
        text = text.replace('public IServiceProvider ServiceProvider { get; set; }', '')
        text = text.replace('ServiceProviderExtensions.Instantiate<DecomposePreviewItem>(ServiceProvider, mPrefab, mSlot, false)',
            'Services.InstantiateUi(mPrefab.gameObject, mSlot, false).GetComponent<DecomposePreviewItem>()')
    text = text.replace('LanguageUtils.GetEnumKey(QuickSelectSplitType)', '"SplitType." + QuickSelectSplitType')
    text = text.replace('BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetTextFormated(', 'Services.Broadcast(')
    text = text.replace('BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText(', 'Services.Broadcast(')
    # Those two source forms wrap a single language call inside SystemMsg.
    text = re.sub(r'(Services\.Broadcast\([^;]+)\)\);', r'\1);', text)
    text = text.replace('string text = LanguageManager.Instance.GetText("ui_decomposepanel_equip_locked_hint");\n\t\t\t\tBroadcastManager.Instance.SystemMsg(text);',
        'Services.Broadcast("ui_decomposepanel_equip_locked_hint");')
    text = text.replace('MeManager.MainPlayer', 'Services.Player')
    text = text.replace('Parsers.GameSettings.EquipTypes', 'Services.EquipTypes')
    text = text.replace('Parsers.GameSettings.SplitSetting.SplitItemTypes', 'Services.SplitItemTypes')
    for token in ('Parsers.', 'MeManager.', 'BroadcastManager.', 'WindowManager.', 'ServiceProxyBase', 'GLogger', 'PlayerItemSplitStrategy', 'Framework.', 'ZLinq', 'Common;', 'LanguageManager.', 'Disposable.AddTo'):
        if token in text: raise ValueError('Unbound original decompose leaf: ' + name + ': ' + token)
    text = '\n'.join(line.rstrip() for line in text.splitlines()).rstrip()
    return (HEADER + text + '\n}\n').encode()


def prepare(check=False):
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    originals = {name: code / 'client-source' / (name + '.cs') for name in NAMES}
    extra = [code / 'common-source/Common/Utils.cs', code / 'common-source/Common/LanguageUtils.cs', code / 'common-source/Common/FunctionType.cs', code / 'framework-firstpass-source/ResourceLoaderExtensions.cs']
    inputs = source.verify_code_files([*originals.values(), *extra])
    loader = original_method(extra[3].read_text('utf-8-sig'), 'public static AssetOperationHandle<Sprite> LoadSprite(')
    if 'return resourceLoader.LoadAsset<Sprite>("Assets/Image/" + spriteName);' not in loader:
        raise ValueError('Review original decompose sprite address semantics')

    recovery_path = ROOT / 'assets/reference/home-furnace-ui-recovery-source-manifest.json'
    recovery = json.loads(recovery_path.read_bytes())
    original_prefab = next(row for row in recovery['prefabs'] if row['name'] == 'DecomposePanel')
    prefab = ROOT / original_prefab['nativeSource']
    if recovery['manifest'] != source.version or hashlib.sha256(prefab.read_bytes()).hexdigest() != original_prefab['native_sha256']:
        raise ValueError('Use the verified current original decompose hierarchy')
    keys = {match.strip("'\"") for match in re.findall(r'(?m)^\s*myKey: (.+)$', prefab.read_text('utf8'))
        if 'decomp' in match.lower() or 'split' in match.lower()}
    keys.update(('EquipSplitPanel.materials_empty', 'ui_decomposepanel_equip_locked_hint',
        'ui_once_decompose_batch_limit_key', 'ui_decomposepanel_equip_piece_tip', 'ui_text_treasure_split_count_tip'))
    texts, language_inputs = language(keys, source)
    if keys - texts.keys(): raise ValueError('Resolve original decompose language: '+repr(keys-texts.keys()))
    inputs.update(language_inputs)
    inputs[recovery_path.relative_to(ROOT).as_posix()] = hashlib.sha256(recovery_path.read_bytes()).hexdigest()

    outputs = {DEST / (name + '.cs'): adapt(name, path.read_text('utf-8-sig')) for name, path in originals.items()}
    helpers = '\n'.join(original_method(extra[0].read_text('utf-8-sig'), signature) for signature in (
        'public static void AddToDictCollection<', 'public static bool RemoveFromDictCollection<'))
    outputs[DEST / 'HomeDecomposeCollections.cs'] = (HEADER + 'internal static class HomeDecomposeCollections {\n' + helpers + '\n} }\n').encode()
    template = ROOT / 'scripts/templates/home_decompose_ui/HomeDecomposeViewServices.cs'
    outputs[DEST / template.name] = template.read_bytes()
    outputs[DEST / 'Zjcs.Official.HomeDecomposeUI.asmdef'] = (json.dumps(dict(name='Zjcs.Official.HomeDecomposeUI', autoReferenced=False,
        references=['Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.TreasurePanelData','Unity.ugui']), indent=2)+'\n').encode()
    for p,raw in list(outputs.items()):
        identity=p.relative_to(ROOT/'unity').as_posix();guid=hashlib.md5(('zjcs-official:'+identity).encode()).hexdigest()
        importer='AssemblyDefinitionImporter' if p.suffix=='.asmdef' else 'MonoImporter'
        details='  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n  icon: {instanceID: 0}\n' if importer=='MonoImporter' else ''
        outputs[p.with_name(p.name+'.meta')]=('fileFormatVersion: 2\nguid: '+guid+'\n'+importer+':\n  externalObjects: {}\n'+details+'  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
    identity=DEST.relative_to(ROOT/'unity').as_posix();guid=hashlib.md5(('zjcs-official:'+identity).encode()).hexdigest()
    outputs[DEST.with_name(DEST.name+'.meta')]=('fileFormatVersion: 2\nguid: '+guid+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
    record=dict(manifest=source.version, inputs=inputs, original_prefab=original_prefab, texts=texts, generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        templates={template.relative_to(ROOT).as_posix():hashlib.sha256(template.read_bytes()).hexdigest()},
        verification_inputs={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (
            ROOT/'scripts/fixtures/home_decompose_controls_validation.cs', ROOT/'scripts/fixtures/home_decompose_probe.cs',
            ROOT/'scripts/fixtures/home_decompose_oracle_ports.cs', ROOT/'scripts/fixtures/DecomposeScrollProbe.cs',
            ROOT/'scripts/test_home_decompose_controls.ps1')},
        outputs={p.relative_to(ROOT).as_posix():hashlib.sha256(raw).hexdigest() for p,raw in outputs.items()},
        scope='Full fixed-source client controller migration. Isolated Unity compares compiled original selection, preview aggregation and request/lifecycle traces with explicit player/parser/transport/rendering inputs. Native rows/layout, actual profile/split strategies, save transactions, rewards and full furnace remain pending.')
    outputs[RECEIPT]=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    for p,raw in outputs.items():
        if check:
            if p.read_bytes()!=raw:raise ValueError('Original decompose migration differs: '+str(p))
        else:
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
    print('Original furnace decompose controllers:',len(NAMES),'controllers;',len(outputs),'files',flush=True)


def oracle(folder):
    folder = folder.resolve()
    if not folder.is_relative_to(ROOT / 'output/validation'):
        raise ValueError('Keep compiled original decompose code in owned validation work')
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    originals = [code / 'client-source' / (name + '.cs') for name in NAMES]
    enum = code / 'common-source/Common/FunctionType.cs'
    source.verify_code_files([*originals, enum, code / 'common-source/Common/Utils.cs'])
    header = HEADER.replace('namespace Zjcs.Official.HomeDecomposeUI {', 'namespace OriginalHomeDecompose {')
    folder.mkdir(parents=True, exist_ok=True)
    for name, path in zip(NAMES, originals):
        text = clean(path.read_text('utf-8-sig')).replace('StateSwitcher<', 'WorldStateSwitcher<')
        text = re.sub(r'TryGetComponent<([^>]+)>\(ref ([^)]+)\)', r'TryGetComponent<\1>(out \2)', text)
        text = text.replace('.AsValueEnumerable()', '')
        text = text.replace('new DecomposeItemComparer(MeManager.MainPlayer)', 'MeManager.CreateComparer(MeManager.MainPlayer)')
        if name == 'DecomposePanel':
            start = text.index('\t\t\t\t\tGLoggerErrorInterpolatedStringHandler')
            end = text.index('\n\t\t\t\t}', start)
            text = text[:start] + '                    Oracle.Services.ReportInvalidIndex(key);' + text[end:]
        text = text.replace('IResourceLoader ResourceLoader', 'IProfessionImageResourceLoader ResourceLoader')
        text = text.replace('AssetOperationHandle<Sprite>', 'IProfessionAssetOperation<Sprite>')
        text = text.replace('ResourceLoader.LoadSprite(itemInfo.Icon)', 'ResourceLoader.LoadAsset<Sprite>("Assets/Image/" + itemInfo.Icon)')
        (folder / (name + '.cs')).write_text(header + text + '\n}\n', 'utf8', newline='\n')
    body = enum.read_text('utf-8-sig').replace('namespace Common;', '')
    helpers = '\n'.join(original_method((code / 'common-source/Common/Utils.cs').read_text('utf-8-sig'), signature)
        for signature in ('public static void AddToDictCollection<', 'public static bool RemoveFromDictCollection<'))
    (folder / 'OriginalTypes.cs').write_text(header + body + '\ninternal static class Utils {\n' + helpers + '\n} }\n', 'utf8', newline='\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');parser.add_argument('--oracle',type=Path)
    args=parser.parse_args()
    if args.oracle: oracle(args.oracle)
    else: prepare(args.check)
