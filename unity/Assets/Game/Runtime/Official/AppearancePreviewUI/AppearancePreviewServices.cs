using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ProfessionUI;
namespace Zjcs.Official.AppearancePreviewUI
{
    public interface IAppearancePreviewPlayer
    {
        long Id { get; }
        Sex Sex { get; }
        Profession Profession { get; }
        AppearanceData AppearanceData { get; }
        Profession GetSafeProfession();
    }
    public interface IAppearancePreviewProfessions
    {
        ProfessionAppearanceBaseInfo Get(Profession profession);
        Profession GetProfessionsSerial(Profession profession);
        bool BodyClotheIsProfessionAppearance(int id);
        IEnumerable<Profession> GetProfessionsByRank(int rank);
        bool TryGetAppendAppearanceRewardItemId(Profession profession, Sex sex, SkinType type, out int result);
    }
    public interface IAppearancePreviewServices
    {
        IAppearancePreviewPlayer Player { get; }
        ProfessionAppearanceTables Tables { get; }
        IAppearancePreviewProfessions Professions { get; }
        ItemInfo GetItemInfo(int id);
        AppendAppearanceInfo GetAppearanceInfo(int id);
        bool IsHonorItemType(ItemType type);
        IEnumerable<SkinType> ProfessionSkinTypeList { get; }
        List<EquipPos> GetEquipPosByProfession(Profession profession);
        SkinType ToSkinType(ItemType type);
        AppearanceData CloneAppearance();
        bool IsFilterSkinInfo(SpineSkinInfo current, SpineSkinInfo target);
        string GetProfessionIdStr(Profession profession);
        void PlayAnimation(Component graphic, string name, bool loop);
    }
    public interface IAppearancePreviewIcons
    {
        ItemIcon GetIcon(int itemId, Transform parent);
        void RecycleIcon(ItemIcon icon);
    }
}
