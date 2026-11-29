"""Port the original treasure window and collection-page owner without changing transition order."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_source import ROOT, OfficialSource

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/TreasurePanelUI'
RECEIPT = ROOT / 'assets/reference/treasure-window-source-manifest.json'
TEMPLATE = ROOT / 'scripts/templates/treasure_panel/ITreasureWindowServices.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(check=False):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    paths = {name: code / folder / (name + '.cs') for name, folder in (
        ('TreasurePanel', 'client-source'), ('TreasurePanelTreasureContent', 'client-source'),
        ('TreasureTabToggle', 'client-source'), ('TreasureTabType', 'common-source/Common'),
        ('TreasureAnyRedDotItem', 'client-source'), ('TreasurePieceAnyRedDotItem', 'client-source'),
        ('AchievementPanelWithTypes', 'client-source'), ('AchievementToggleType', 'client-source'))}
    inputs = source.verify_code_files(list(paths.values()))
    achievement_type = code / 'common-source/Common/AchievementType.cs'
    inputs.update(source.verify_code_files([achievement_type]))
    if not re.search(r'\bNone\s*=\s*0\b', achievement_type.read_text('utf-8-sig')):
        raise ValueError('Review the original achievement None value before adapting its type port.')
    outputs = {}
    header = '''using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.TreasureCultivation;
using Zjcs.Official.TreasureSlotsUI;
using ElementType=Zjcs.Official.TreasureSlots.ElementType;
'''
    for name, path in paths.items():
        text = path.read_text('utf-8-sig')
        if name == 'TreasureTabType':
            text = text.replace('namespace Common;', '')
        text = re.sub(r'^using (?:Common|Framework.DependencyInjection|UnityEngine.UI.Ext);\s*$', '', text, flags=re.M)
        text = re.sub(r'^\s*//IL_.*$', '', text, flags=re.M)
        text = re.sub(r'^\[UIWindow\([^\n]+\)\]\s*', '', text, flags=re.M)
        text = text.replace('[Rename(', '[Header(')
        text = re.sub(r'\bTabGroup\b', 'WorldTabGroup', text)
        text = re.sub(r'\bTabItem\b', 'WorldTabItem', text)
        text = text.replace('StateSwitcher<', 'WorldStateSwitcher<')
        if name in ('TreasureAnyRedDotItem', 'TreasurePieceAnyRedDotItem'):
            text = re.sub(r'^using (?:Framework\.[\w.]+|MessagePipe|R3);\s*', '', text, flags=re.M)
            text = re.sub(r'\s*\[Inject\]\s*private [^\n]+\{ get; set; \}', '', text)
            text = text.replace(': RedDotItemBase', ': TreasurePlayerRedDotItemBase, ITreasureCollectionTipActor')
            at = text.index('\n{', text.index('class ')) + 2
            text = text[:at] + '''
    private ITreasureCollectionTipServices CollectionTips;
    public void ConfigureCollectionTips(ITreasureCollectionTipServices value)=>CollectionTips=value??throw new System.ArgumentNullException(nameof(value));
''' + text[at:]
            text = text.replace('DisposableBag mDisposableBag', 'ProfessionResourceOperationBag mDisposableBag').replace('mDisposableBag = default', 'mDisposableBag = new ProfessionResourceOperationBag()')
            text = text.replace('MeManager.MainPlayer.OnTreasureRefresh', 'CollectionTips.Icons.OnTreasureRefresh').replace('MeManager.MainPlayer.OnItemCountUpdate', 'CollectionTips.Icons.OnItemCountUpdate')
            text = text.replace('MeManager.MainPlayer != null', 'CollectionTips.Icons.PlayerAvailable')
            text = re.sub(r'Disposable.AddTo<IDisposable>\(SubscriberExtensions.Subscribe<TreasureClientSetting>.*?ref mDisposableBag\);',
                'mDisposableBag.Add(CollectionTips.Icons.SubscribeSettings(OnSettingUpdate));', text)
            text = text.replace('MeManager.MainPlayer.AnyTreasureRedDot(mRedDots, PersistentState.State.AutoMergeWhenLevelUp, MeManager.MainPlayer.TreasureSlotData.AwakeAutoMergeEnable)',
                'CollectionTips.AnyTreasureTip(mRedDots,CollectionTips.Icons.AutoMergeWhenLevelUp,CollectionTips.Icons.AwakeAutoMergeEnable)')
            text = text.replace('MeManager.MainPlayer.TreasurePieceRedDot(ElementType)', 'CollectionTips.PieceTip((int)ElementType)')
            text = text.replace('PlayerItemDataWrap itemData, long preCount, AwardSourceData sourceData', 'IProfessionItemData itemData, long preCount, object sourceData').replace('PlayerItemDataWrap itemData, bool isNew', 'IProfessionItemData itemData, bool isNew')
            text = text.replace('TreasureHelper.IsItemEffectTreasurePromote(itemData)', 'CollectionTips.Icons.IsPromotionItem(itemData)').replace('OnSettingUpdate(TreasureClientSetting settings)', 'OnSettingUpdate()')
            text = text.replace('itemData.Info.ItemType == ItemType.TreasurePiece || Parsers.Instance.TreasureUpgradeInfoParser.MaterialsClassId.Contains(itemData.Id) || Parsers.Instance.TreasureLevelInfoParser.MaterialsClassId.Contains(itemData.Id)', 'CollectionTips.IsAnyTipInventoryItem(itemData)')
        if name == 'AchievementPanelWithTypes':
            text = re.sub(r'^using Framework.Logging(?:.InterpolatedStringHandler)?;\s*', '', text, flags=re.M)
            text = re.sub(r'\bAchievementType\b', 'int', text)
            text = text.replace('.ParamItem.int', '.ParamItem.AchievementType').replace('component.ParamItem.int', 'component.ParamItem.AchievementType')
            text = re.sub(r'\bAchievementDataKey\b', 'AchievementPanelKey', text)
            at = text.index('\n{', text.index('class ')) + 2
            text = text[:at] + '''
    private IAchievementTypePanelServices services;
    public void Configure(IAchievementTypePanelServices value)=>services=value??throw new ArgumentNullException(nameof(value));
''' + text[at:]
            text = text.replace('AchievementPanelKey.Create(', 'services.CreateKey(')
            text = text.replace('AchievementPanelBase.InitDataKey(mDataKeyFunc(achievementType));', 'AchievementPanelBase.InitDataKey(mDataKeyFunc(achievementType),services.Source);')
            text = text.replace('AchievementPanelBase.InitDataKey(value2);', 'AchievementPanelBase.InitDataKey(value2,services.Source);')
            text = text.replace('achievementType == int.None', 'achievementType == 0')
            text = re.sub(r'GLoggerErrorInterpolatedStringHandler message = .*?Log.Error\([^\n]+;', 'UnityEngine.Debug.LogError("AchievementPanelWithTypes has no configured achievement key.");', text, flags=re.S)
        text = text.replace('mCurrentCatalog.ToElementType()', 'TreasureElementTabRules.ToElementType(mCurrentCatalog)')
        text = text.replace('item.Key.ToElementType()', 'TreasureElementTabRules.ToElementType(item.Key)')
        text = text.replace('new TreasureElementNodeInstanceInfo(elementType)',
                'new Zjcs.Official.HomeTipDots.TreasureElementNodeInstanceInfo((Zjcs.Official.BattleSkillPlayables.ElementType)(int)elementType)')
        if name == 'TreasurePanel':
            text = text.replace(': UIBase', ': UIBase, ITreasureWindowActor', 1)
            pos = text.index('\n{', text.index('public class')) + 2
            text = text[:pos] + '''
    private ITreasureWindowServices services;
    private ITreasureWindowServices Services=>services??throw new InvalidOperationException("Bind the original treasure window before activation.");
    public void ConfigureWindow(ITreasureWindowServices value)=>services=value??throw new ArgumentNullException(nameof(value));
''' + text[pos:]
            text = text.replace('[Inject]\n\tprivate ITreasureReplaceEventLisener ReplaceListener { get; set; }',
                'private ITreasureReplaceEventLisener ReplaceListener=>Services.Icons.ReplaceListener;')
            text = text.replace('MeManager.MainPlayer.OnSetupTreasureSlot', 'Services.OnSetupTreasureSlot')
            text = text.replace('MeManager.MainPlayer.IsTreasureInSlot(', 'Services.IsTreasureInSlot(')
            text = text.replace('MeManager.MainPlayer != null', 'Services.Icons.PlayerAvailable')
        if any(token in text for token in ('MeManager.', '[Inject]', 'namespace Common;', 'using Common;')):
            raise ValueError('Unbound original window dependency: ' + name)
        text = '\n'.join(line.rstrip() for line in text.splitlines()) + '\n'
        outputs[DEST / (name + '.cs')] = ('// Original window ownership and transition order; explicit local player ports.\n' +
            header + 'namespace Zjcs.Official.TreasurePanelUI\n{\n' + text + '\n}\n').encode()
    outputs[DEST / TEMPLATE.name] = TEMPLATE.read_bytes()
    for path in list(outputs):
        token = hashlib.md5(('zjcs:treasure-window:' + path.name).encode()).hexdigest()
        outputs[Path(str(path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + token + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    for path in (Path(__file__), TEMPLATE):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    record = dict(manifest=source.version, inputs=inputs,
        outputs={p.relative_to(ROOT).as_posix(): sha(raw) for p, raw in outputs.items()},
        adaptations=['Preserve original Awake, initialized enable/disable, reset-tab notification, slot-before-page initialization and replacement cancellation order.',
            'Reuse original serialized dictionaries, tab/state controls and element tip-dot instance identity; bind the same local slot and icon owners.'])
    outputs[RECEIPT] = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    prior = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if path.exists() and path.read_bytes() == raw:
            continue
        if check:
            raise ValueError('Original treasure window differs: ' + str(path))
        if path != RECEIPT and path.exists() and sha(path.read_bytes()) != prior.get('outputs', {}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another window edit: ' + str(path))
    if not check:
        work = ROOT / 'output/validation' / ('treasure-window-write-' + uuid.uuid4().hex)
        work.mkdir(parents=True)
        (work / '.zjcs-validation.json').write_text(json.dumps(dict(format=1, repository=str(ROOT))), 'utf8')
        for path, raw in outputs.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    print('Verified original treasure window and collection owner', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    prepare(parser.parse_args().check)
