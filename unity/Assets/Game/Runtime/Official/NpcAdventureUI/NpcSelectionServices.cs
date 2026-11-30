using System;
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
