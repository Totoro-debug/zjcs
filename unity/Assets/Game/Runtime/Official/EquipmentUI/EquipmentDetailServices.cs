using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.EquipmentUI
{
    public interface IEquipPropDataProvider
    {
        int Level { get; }
        int SubRank { get; }
        int Profession { get; }
        int GetUpgradeLevel(int position);
        List<int> GetGems(int position);
        void GetSuitEquipClassIds(int suitId, ref List<int> result);
        List<int> GetEffectPropIds(int position, IEquipmentIconItem selected);
        bool IsPutOnEquip(ulong index);
    }
    public interface IEquipmentDetailServices : IEquipmentDetailTextServices
    {
        IEquipmentIconPlayer Player { get; }
        IEquipPropDataProvider MainPlayerProvider { get; }
        int PlanesRank { get; }
        EquipmentDetailInfo EquipInfo(int itemId);
        EquipmentParam EquipParam(IEquipmentIconItem item);
        EquipmentParam PreviewParam(EquipmentDetailInfo info);
        int FinalEquipLevel(EquipmentDetailInfo info, int playerLevel, int parameterLevel);
        int MaxEquipBaseLevel(int subRank);
        long EquipScore(PlayerEquipPropContext context, IEquipPropDataProvider provider,
            int upgradeLevel, List<int> gems, bool compareMainPlayer, out long blessScore);
        object Compact(long value);
        bool EquipPurifyLimited { get; }
        bool CanPurify(IEquipmentIconItem item);
        bool IsEquipInPurify(ulong index);
        bool HasItem(ulong index);
        bool AppendAppearanceLimited { get; }
        long Amount(int itemId);
        string Text(string key);
        string EquipBlessPropEffectDescription(int rank);
        string SeasonLevelUneffectDescription(int rank);
        IProfessionHyperLinkHandler EntryHandler(int entryId);
        void InitIntroduction(Component button, string titleKey, IReadOnlyList<string> content);
        void InitShare(Component button, IEquipmentIconItem item);
        void OpenPromote(EquipDetailDialog owner, IEquipmentIconItem item, int position, int rank, bool worn);
        void PopupAppearanceTip(EquipDetailDialog owner, string description, Vector3 anchor, Vector2 pivot, Vector2 offset);
        void Close(GameObject window);
    }
}
