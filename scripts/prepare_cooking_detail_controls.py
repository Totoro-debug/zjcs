"""Port original cooking detail, effect and efficiency controllers with explicit owners."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import ROOT, OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/CookingDetailUI'
RECEIPT = ROOT / 'assets/reference/cooking-detail-controls-source-manifest.json'
NAMES = ('CookingUseDetailDialog', 'CookingFormulaUseDetailDialog', 'CookingEffectInfoContentUI',
         'CookingEffectInfoUIBase', 'CookingEffectInfoUIRecovery', 'CookingEffectInfoUIBuff',
         'CookingEffectInfoUIProp', 'CookingBuffActivateForStageItem', 'CookingPropEffectFullDialog',
         'CookingPropEffectFullItem')
OWNERS = set(NAMES) - {'CookingEffectInfoUIRecovery', 'CookingEffectInfoUIBuff', 'CookingEffectInfoUIProp'}
HEADER = '''// Original cooking detail controller. Scene, parser and role owners are explicit.
using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.Events;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.Cooking;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using PlayerPropItem = Zjcs.Official.ProfessionUI.ProfessionPlayerPropItem;
using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;
using CookingExtraInfoBase = Zjcs.Official.CookingDetailUI.CookingDetailEffect;
using CookingExtraInfoRecovery = Zjcs.Official.CookingDetailUI.CookingDetailRecovery;
using CookingExtraInfoBuff = Zjcs.Official.CookingDetailUI.CookingDetailBuff;
using CookingExtraInfoProp = Zjcs.Official.CookingDetailUI.CookingDetailProp;
using PlayerCookingDataWrap = Zjcs.Official.CookingDetailUI.CookingDetailPlayerData;
using CookingPropEffectFullInfo = Zjcs.Official.Cooking.CookingEffectTier;
using CookingInfo = Zjcs.Official.CookingDetailUI.CookingDetailRecipe;
using PropType = Zjcs.Official.ProfessionUI.ProfessionPropertyType;
namespace Zjcs.Official.CookingDetailUI {
'''


def port(name, text):
    text = re.sub(r'^using [^\n]+\n', '', text, flags=re.M)
    text = re.sub(r'^\s*//IL_[^\n]*\n', '', text, flags=re.M)
    text = re.sub(r'^\s*\[Inject\]\n', '', text, flags=re.M)
    text = re.sub(r'^\s*\[UIWindow\([^\n]+\)\]\n', '', text, flags=re.M)
    if name in OWNERS:
        start = text.index('\n{', text.index('public ')) + 2
        visibility = 'protected' if name == 'CookingEffectInfoUIBase' else 'private'
        text = text[:start] + f'''
    private ICookingDetailServices services;
    {visibility} ICookingDetailServices Services => services ?? throw new InvalidOperationException("Bind original cooking detail owners before activation.");
    public void Configure(ICookingDetailServices value) {{
        if (gameObject.activeInHierarchy) throw new InvalidOperationException("Bind the original cooking detail while inactive.");
        services = value ?? throw new ArgumentNullException(nameof(value));
    }}
''' + text[start:]
    text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
    text = text.replace('private IItemIconManager ItemIconManager { get; set; }',
                        'private IProfessionMaterialServices ItemIconManager => Services.Icons;')
    text = text.replace('private IScriptableObjectConfig<GlobalColors> GlobalColors { get; set; }', '')
    text = text.replace('MeManager.MainPlayer != null', 'Services.PlayerAvailable')
    text = text.replace('MeManager.MainPlayer.OnCookingDataUpdate', 'Services.CookingDataUpdated')
    text = text.replace('MeManager.MainPlayer.CookingManager.TryGetValue', 'Services.TryGetCookingData')
    text = text.replace('MeManager.MainPlayer.OnItemCountUpdate', 'Services.Player.OnItemCountUpdate')
    text = text.replace('MeManager.MainPlayer', 'Services.Player')
    text = text.replace('PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData',
                        'PlayerItemDataWrap itemData, long preCount, object sourceData')
    text = text.replace('Parsers.Instance.CookingInfoParser.Formula2CookingLookup', 'Services.Catalog.Formula2CookingLookup')
    text = text.replace('Parsers.Instance.CookingInfoParser.Get(mCookingId).IsLimit', 'Services.Catalog.Get(mCookingId).IsLimit')
    text = text.replace('Parsers.Instance.CookingInfoParser.Get(', 'Services.GetRecipe(')
    text = text.replace('_ = Parsers.Instance.CookingInfoParser;', '_ = Services.Catalog;')
    text = text.replace('Parsers.Instance.CookingPropEffectFullInfoParser.TryGetInfoInRange', 'Services.TryGetTierInRange')
    text = text.replace('Parsers.Instance.CookingPropEffectFullInfoParser.TryGetInfos', 'Services.TryGetTiers')
    text = text.replace('LanguageUtils.SetItemFuncDesc(', 'Services.SetFunctionDescription(')
    text = text.replace('LanguageUtils.GetCookingVaildShowScopesName(Services.Player, ', 'Services.VisibleScopesName(')
    text = text.replace('LanguageUtils.GetCookingEffectTitleKey(', 'Services.EffectTitleKey(')
    text = text.replace('LanguageUtils.GetStatusEffectScopeNameKey(', 'Services.ScopeNameKey(')
    text = text.replace('LanguageUtils.GetPropTypeNameKey(PropType.MaxHp)', 'Services.PropertyNameKey((int)PropType.MaxHp)')
    text = text.replace('LanguageUtils.GetPropTypeNameKey(propType)', 'Services.PropertyNameKey((int)propType)')
    text = text.replace('LanguageUtils.GetPropTypeNameKey(key)', 'Services.PropertyNameKey((int)key)')
    text = text.replace('CultureNumberArg.Compact(', 'Services.Compact(')
    text = text.replace('Formula.Instance.GetPercentText(', 'Services.PercentText(')
    text = text.replace('Formula.Int2Float(', 'OfficialCookingEffects.Int2Float(')
    text = text.replace('LanguageManager.Instance.GetTextFormated(', 'Services.Format(')
    text = text.replace('LanguageManager.Instance.GetText(', 'Services.Text(')
    text = text.replace('StatusEffectInfo statusEffectInfo = Parsers.Instance.StatusEffectInfoParser.Get(mInfo.StatusEffectId);',
                        'CookingDescriptionStatus statusEffectInfo = Services.Descriptions.Status(mInfo.StatusEffectId);')
    text = text.replace('StatusEffectActivateModeType.All', '0').replace('StatusEffectActivateModeType.ActivateOnly', '1')
    text = text.replace('statusEffectInfo.GetVaildShowScopes(Services.Player)',
                        'statusEffectInfo.GetVaildShowScopes(Services.Descriptions.ScopeLimited)')
    text = text.replace('EntityProp propCfg = Parsers.Instance.EntityPropParser.Get(fightStatusId);', '')
    text = text.replace('foreach (KeyValuePair<PropType, long> item in BattleFormula.Instance.CalcSkillProps(propCfg, 1, 1, SubRank.Norank))',
                        'foreach (KeyValuePair<int, long> item in Services.Descriptions.SkillProperties(fightStatusId))')
    text = text.replace('PropType key = item.Key;', 'PropType key = (PropType)item.Key;')
    text = text.replace('new LanguageUtils.PropValue(key, item.Value, includeUnit: false, includePropDesc: false, -1L).ToString()',
                        'Services.PropertyValue((int)key, item.Value, null)')
    text = text.replace('int count = (Services.Player.StatusEffectManager.TryGetValue(statusEffectInfo.ClassId, out var obj) ? obj.GetDisplayRemainTimes() : 0);',
                        'int count = Services.DisplayRemainTimes(statusEffectInfo.ClassId);')
    text = text.replace('BattleFormula.Instance.CalcCookingPropValue(info, 1L, ref mPropValueDict);',
                        'Services.CalculateCookingPropValue(info.Id, 1L, ref mPropValueDict);')
    text = text.replace('GlobalColors.Value.Red', 'Services.Red')
    text = text.replace('new LanguageUtils.PropValue(propType, val2, includeUnit: false, includePropDesc: false, -1L).ToString(val)',
                        'Services.PropertyValue((int)propType, val2, val)')
    text = text.replace('Parsers.GameSettings.CookingBuffCommonEntryId', 'Services.CookingBuffCommonEntryId')
    text = text.replace('Parsers.Instance.StatusEffectScopeInfoParser.Get(mScopeId).EntryId', 'Services.ScopeEntryId(mScopeId)')
    text = text.replace('ItemDetailDialog.ItemInfo.RecycleReward != null && ItemDetailDialog.ItemInfo.RecycleReward.Count > 0',
                        'Services.CanSplit(ItemDetailDialog.ItemInfo.ClassId)')
    text = text.replace('Parsers.Instance.AuctionGoodsInfoParser.TryGet(ItemDetailDialog.ItemInfo.ClassId, out var _)',
                        'Services.IsAuctionable(ItemDetailDialog.ItemInfo.ClassId)')
    # Windows, request and logging boundaries preserve the original call order.
    from prepare_pet_score_chest_preview import original_method
    if name == 'CookingEffectInfoContentUI':
        start = text.index('\t\t\tGLoggerErrorInterpolatedStringHandler message')
        end = text.index('\n\t\t\treturn null;', start)
        text = text[:start] + '\t\t\tDebug.LogError("CookingEffectInfoContentUI not support type:" + type);' + text[end:]
    if name == 'CookingPropEffectFullDialog':
        start = text.index('\t\t\tGLoggerErrorInterpolatedStringHandler message')
        end = text.index('\n\t\t\treturn;', start)
        text = text[:start] + '\t\t\tDebug.LogError("CookingPropEffectFullDialog: Cant find cfg of cooking:" + mCookingId);' + text[end:]
        text = text.replace('mRuleDialog.SetRuleWithShowDelegate(', 'BindRules();\n\t\tmRuleDialog.SetRuleWithShowDelegate(')
        text = text.replace('\n\tprivate void ShowRuleDelegate(', '\n    private void BindRules() => mRuleDialog.Rules = Services.RuleTips;\n\tprivate void ShowRuleDelegate(')
    replacements = {}
    if name == 'CookingEffectInfoUIProp':
        replacements['private void OnEffectFullBtnClick()'] = 'private void OnEffectFullBtnClick() { Services.PopupFullEffect(this, mId); }'
    if name == 'CookingBuffActivateForStageItem':
        replacements['private void OnBtnClick()'] = 'private void OnBtnClick() { Services.ValidateEntry(mEntryId); Services.PopupEntry(mEntryId); }'
    if name == 'CookingFormulaUseDetailDialog':
        replacements['private void OnTradingPostClick()'] = '''private void OnTradingPostClick()
    {
        if (Services.TradeLimited || Services.TradingInteractionLimited) Services.Broadcast(Services.TradeLimitText);
        else Services.PopupAuctionSell();
    }'''
        replacements['private void OnDecomposeClick()'] = '''private void OnDecomposeClick()
    {
        Services.PopupSplit(ItemDetailDialog.ItemData, () => Services.Close(gameObject));
    }'''
    for signature, body in replacements.items():
        text = text.replace(original_method(text, signature), body)
    if re.search(r'\b(Parsers|MeManager|WindowManager|LanguageManager|BattleFormula|ServiceProxyBase|GlobalColors)\b', text):
        raise ValueError('Resolve the original cooking detail owner: ' + name)
    return HEADER + text.strip() + '\n}\n'


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    enum = source.prepared_path / 'official-code/common-source/Common/CookingEffectType.cs'
    from prepare_pet_item_detail_native import enum_names
    if enum_names(enum) != {0: 'Recovery', 1: 'Buff', 2: 'Prop'}:
        raise ValueError('Resolve current cooking effect identities')
    inputs = source.verify_code_files([code / (name + '.cs') for name in NAMES] + [enum])
    outputs = {}
    for name in NAMES:
        outputs[DEST / (name + '.cs')] = port(name, (code / (name + '.cs')).read_text('utf-8-sig')).encode()
    for path in (*tuple(outputs), DEST / 'ICookingDetailServices.cs', DEST / 'Zjcs.Official.CookingDetailUI.asmdef'):
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL,
            'zjcs:cooking-detail:' + path.relative_to(ROOT).as_posix()).hex + '\n').encode()
    outputs[Path(str(DEST) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL,
        'zjcs:cooking-detail:folder').hex + '\nfolderAsset: yes\n').encode()
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    digest = lambda raw: hashlib.sha256(raw).hexdigest()
    for path, raw in outputs.items():
        if path.exists() and path.read_bytes() == raw:
            continue
        if check or path.exists() and digest(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve or reconcile the cooking detail controller: ' + str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = digest(Path(__file__).read_bytes())
    for path in (DEST / 'ICookingDetailServices.cs', DEST / 'Zjcs.Official.CookingDetailUI.asmdef'):
        inputs[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    record = dict(manifest=source.version, inputs=inputs,
        outputs={path.relative_to(ROOT).as_posix(): digest(raw) for path, raw in outputs.items()},
        scope='Original cooking detail controllers with explicit parser, inventory, formatting, pooling and window owners; native resources and complete interactive integration are separate.')
    raw = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if RECEIPT.read_bytes() != raw:
            raise ValueError('Cooking detail controller provenance differs')
    else:
        RECEIPT.write_bytes(raw)
    print('Verified original cooking detail controllers:', len(NAMES), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
