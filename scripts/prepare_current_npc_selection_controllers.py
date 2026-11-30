"""Stage current native NPC selector controllers with explicit local services."""
import argparse
import json
from pathlib import Path
from official_source import OfficialSource
from prepare_current_battle_hud import identity, work_directory


SERVICES = """using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.NpcAdventureUI
{
    public interface PlayerBriefInfo
    {
        int NpcClassId { get; }
        IProfessionItemData GetActiveSkillItem(int slot, int plan);
        IProfessionItemData GetPassiveSkillItem(int slot, int plan);
    }
    public sealed class NpcInfo
    {
        public int Id, TravelProfession;
        public string FigureImage, SmallBgImage, NameKey;
    }
    public sealed class OwnedSelectionNpc { public bool IsCollected; }
    public interface INpcSelectionSpriteLease : IDisposable { Sprite Result { get; } }
    public interface INpcAdventureSelectionBindings
    {
        int MaximumPlayers { get; }
        int DefaultSkillPlanOfInfoPanel { get; }
        bool CanPinNpc { get; }
        int SlotsCount(ItemType kind);
        NpcInfo NpcInfo(int npcClassId);
        OwnedSelectionNpc OwnedNpc(int npcClassId);
        string ProfessionIconGuid(int travelProfession);
        INpcSelectionSpriteLease LoadSprite(string path);
        INpcSelectionSpriteLease LoadSpriteByGuid(string guid);
        IItemIconManager ItemIcons { get; }
        void BindWidgets(GameObject root);
        void SystemMessage(string key);
        void CommitAssistSelection(IReadOnlyList<int> npcIds, Action success);
        void Close(GameObject root);
    }
    public interface INpcSelectionSkillPlayer
    {
        Profession Profession { get; }
        event Action<Profession, Profession> OnProfessionChange;
        event Action<int, ItemType, int, ulong, ulong> OnSkillUpdate;
        event Action<Profession> OnProfessionPromote;
        event Action<int, ItemType, int, int> OnSkillExchange;
        event Action<EquipPos, ulong, ulong> OnEquipUpdate;
        IProfessionItemData GetItem(ulong itemIndex);
        Dictionary<ItemType, Dictionary<int, IProfessionItemData>> GetEquipSkills(int plan);
        void GetSkillItems(int plan, List<IProfessionItemData> results);
        bool IsSkillAvailableForCurProfession(int skillId);
    }
    public interface INpcSelectionSkillBindings
    {
        INpcSelectionSkillPlayer Player { get; }
        bool ManagerAvailable { get; }
        Zjcs.Official.ProfessionUI.SafeAction OnPlayerUpdate { get; }
        IProfessionTipDotSystem TipDots { get; }
        int SkillPlanMaxCount { get; }
        bool IsSkillAvailableForProfession(int skillId, Profession profession);
    }
    public struct SkillSlotInfo { public ItemType SkillKind; public int Slot; }
}
"""


def stage(work):
    work = work_directory(work)
    folder = work / 'current-npc-selection-controllers'
    folder.mkdir(exist_ok=True)
    source = OfficialSource()
    client = source.prepared_path / 'official-code/client-source'
    inputs = [client / (name + '.cs') for name in
              ('NpcAdventureSelectNpcDialog', 'NpcAdventureSelectNpcItem',
               'SkillPanelMismatchRedDotItem', 'SkillPanelRedDotItem')]
    common = source.prepared_path / 'official-code/common-source/Common'
    inputs.extend(common / (name + '.cs') for name in ('Profession', 'EquipPos'))
    source.verify_code_files(inputs)
    outputs = []

    def write(name, text):
        path = folder / name
        path.write_bytes(text.encode())
        outputs.append(identity(path))

    write('NpcSelectionServices.cs', SERVICES)
    text = inputs[0].read_text('utf-8-sig')
    text = text.replace('using Common;',
                        'using UIBase = Zjcs.Official.ProfessionUI.UIBase;\n'
                        'using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;')
    text = text.replace('[UIWindow("NpcAdventure/NpcAdventureSelectNpcDialog")]\n', '')
    text = text.replace('private PlayerRobotInvite mInviteInfo;', 'private int mMaximumPlayers;')
    text = text.replace('mInviteInfo.MaxPlayer', 'mMaximumPlayers')
    text = text.replace(
        'mInviteInfo = Parsers.Instance.PlayerRobotInviteParser.Get(RobotInvitePlayType.NpcAdventure);',
        'mMaximumPlayers = Bindings.MaximumPlayers;')
    text = text.replace('(playerBriefInfo.TargetData as NpcTargetData).NpcClassId',
                        'playerBriefInfo.NpcClassId')
    text = text.replace(
        '((Component)transform).GetComponent<NpcAdventureSelectNpcItem>().Init(index, flag, playerBriefInfo, mSelectction);',
        'var item = ((Component)transform).GetComponent<NpcAdventureSelectNpcItem>();\n'
        '\t\titem.Bind(Bindings);\n'
        '\t\titem.Init(index, flag, playerBriefInfo, mSelectction);')
    text = text.replace('WindowManager.Instance.Close(((Component)this).gameObject);',
                        'Bindings.Close(((Component)this).gameObject);')
    start = text.index('\t\tPlayerNpcAdventureUpdateAssistNpcDataRequest req =')
    end = text.index('\n\t}\n}', start)
    text = text[:start] + """\t\tBindings.CommitAssistSelection(mSelectedNpcIds, () =>
        {
            mConfirmAction?.Invoke(mSelectedNpcIds);
            CloseWindow();
        });""" + text[end:]
    begin = text.index('\n{', text.index('public class NpcAdventureSelectNpcDialog')) + 2
    text = text[:begin] + """
    public const string WindowName = "NpcAdventure/NpcAdventureSelectNpcDialog";
    private INpcAdventureSelectionBindings mBindings;
    private INpcAdventureSelectionBindings Bindings => mBindings ?? throw new InvalidOperationException("Bind current NPC selection services before initialization.");
    public void Bind(INpcAdventureSelectionBindings bindings)
    {
        mBindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
        bindings.BindWidgets(gameObject);
    }
""" + text[begin:]
    write('NpcAdventureSelectNpcDialog.cs',
          'namespace Zjcs.Official.NpcAdventureUI\n{\n' + text + '\n}\n')

    text = inputs[1].read_text('utf-8-sig').replace(
        'using Common;',
        'using UIBase = Zjcs.Official.ProfessionUI.UIBase;\n'
        'using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;\n'
        'using BooleanStateSwitcher = Zjcs.Official.WorldUI.WorldStateSwitcher<bool>;')
    text = text.replace('using Framework;\n', '').replace('using Framework.DependencyInjection;\n', '')
    text = text.replace(
        'using R3;',
        'using DisposableBag = Zjcs.Official.WorldUI.WorldStatusDisposableBag;\n'
        'using Disposable = Zjcs.Official.WorldUI.WorldStatusDisposable;')
    text = text.replace('StateSwitcher<bool>', 'BooleanStateSwitcher')
    text = text.replace('Zjcs.Official.WorldUI.WorldBooleanStateSwitcher',
                        'Zjcs.Official.WorldUI.WorldStateSwitcher<bool>')
    start = text.index('\t[Inject]')
    end = text.index('\n\tprivate void Awake()', start)
    text = text[:start] + """    private INpcAdventureSelectionBindings mBindings;
    private INpcAdventureSelectionBindings Bindings => mBindings ?? throw new InvalidOperationException("Bind current NPC selection item services before initialization.");
    public void Bind(INpcAdventureSelectionBindings bindings)
    {
        mBindings = bindings ?? throw new ArgumentNullException(nameof(bindings));
        bindings.BindWidgets(gameObject);
        mSkillGrid.ItemIconManager = bindings.ItemIcons;
    }
""" + text[end:]
    text = text.replace('(mBriefInfo.TargetData as NpcTargetData).NpcClassId', 'mBriefInfo.NpcClassId')
    text = text.replace('Parsers.Instance.NpcInfoParser.Get(npcClassId)', 'Bindings.NpcInfo(npcClassId)')
    text = text.replace('Disposable.AddTo<AssetOperationHandle<Sprite>>',
                        'Disposable.AddTo<INpcSelectionSpriteLease>')
    text = text.replace('ResourceLoader.LoadSprite(', 'Bindings.LoadSprite(')
    text = text.replace('ResourceLoader.LoadAssetByGuid<Sprite>(', 'Bindings.LoadSpriteByGuid(')
    text = text.replace(
        'PlayerNpcDataWrap byNpcClassId = MeManager.MainPlayer.NpcManager.GetByNpcClassId(npcClassId);',
        'OwnedSelectionNpc byNpcClassId = Bindings.OwnedNpc(npcClassId);')
    text = text.replace('!MeManager.MainPlayer.IsFunctionLimit(FunctionType.PinNpc)',
                        'Bindings.CanPinNpc')
    text = text.replace(
        'Settings.Value.GetProfessionData(mNpcInfo.TravelProfession).IconSpriteProxy.AssetGuid',
        'Bindings.ProfessionIconGuid(mNpcInfo.TravelProfession)')
    text = text.replace('Parsers.GameSettings.DefaultSkillPlanOfInfoPanel',
                        'Bindings.DefaultSkillPlanOfInfoPanel')
    text = text.replace('Formula.Instance.CalcPlayerSkillSlotsCount(', 'Bindings.SlotsCount(')
    text = text.replace(
        'BroadcastManager.Instance.SystemMsg(LanguageManager.Instance.GetText("ui_npc_adventure_npc_count_max_limit_tip"));',
        'Bindings.SystemMessage("ui_npc_adventure_npc_count_max_limit_tip");')
    write('NpcAdventureSelectNpcItem.cs',
          'namespace Zjcs.Official.NpcAdventureUI\n{\n' + text + '\n}\n')

    for name in ('Profession', 'EquipPos'):
        text = (common / (name + '.cs')).read_text('utf-8-sig')
        text = text.replace('namespace Common;', 'namespace Zjcs.Official.NpcAdventureUI\n{')
        write(name + '.cs', text + '\n}\n')
    text = inputs[2].read_text('utf-8-sig').replace(
        'using Common;',
        'using Player = Zjcs.Official.NpcAdventureUI.INpcSelectionSkillPlayer;\n'
        'using PlayerItemDataWrap = Zjcs.Official.ProfessionUI.IProfessionItemData;\n'
        'using RedDotItemBase = Zjcs.Official.ProfessionUI.ProfessionRedDotItemBase;')
    text = text.replace('SkillPanelRedDotItem.SkillInfo', 'SkillSlotInfo')
    text = text.replace('MeManager.MainPlayer', 'Services.Player')
    text = text.replace('Parsers.GameSettings.SkillPlanMaxCount', 'Services.SkillPlanMaxCount')
    text = text.replace('Parsers.Instance.ProfessionBaseInfoParser.IsSkillAvailableForProfession(',
                        'Services.IsSkillAvailableForProfession(')
    begin = text.index('\n{', text.index('public class SkillPanelMismatchRedDotItem')) + 2
    text = text[:begin] + """
    public INpcSelectionSkillBindings SkillBindings { get; set; }
    private INpcSelectionSkillBindings Services => SkillBindings ?? throw new System.InvalidOperationException("Bind native skill availability before activation.");
    protected override bool PlayerAvailable => Services.Player != null;
    protected override bool PlayerManagerAvailable => Services.ManagerAvailable;
    protected override Zjcs.Official.ProfessionUI.SafeAction PlayerUpdateEvent => Services.OnPlayerUpdate;
    protected override Zjcs.Official.ProfessionUI.IProfessionTipDotSystem TipDotSystem => Services.TipDots;
""" + text[begin:]
    write('SkillPanelMismatchRedDotItem.cs',
          'namespace Zjcs.Official.NpcAdventureUI\n{\n' + text + '\n}\n')
    proof = dict(
        manifest=source.version, apk_sha256=source.apk_sha256,
        generator=identity(Path(__file__).resolve()),
        original=[identity(path) for path in inputs], outputs=outputs,
        boundaries=[
            'Original selector state/list/order/scroll and item initialization/lifetime methods retained with local data/resource interfaces.',
            'Online assist-selection request is replaced by a local save callback; the production host must preserve existing local qualification rules.',
            'The window attribute is retained as WindowName for the local popup system.',
            'Managed state uses WorldStateSwitcher; sprite leases use the existing WorldStatusDisposableBag adapter for the original disposable-bag lifetime.',
        ],
        scope='Controller code staged only. Production host, native prefab installation, skill mismatch controls, resource/data binding and full-window runtime validation remain required.')
    (folder / 'source-manifest.json').write_bytes(
        (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Staged current NPC selector controllers and local services; production resources unchanged.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve())
