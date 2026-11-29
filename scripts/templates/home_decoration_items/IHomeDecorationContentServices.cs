using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;

namespace Zjcs.Official.HomeDecorationUI
{
    // Projections of the original ItemPartInfo/config records. The owning
    // catalog preserves record and ItemInfo identity across all parser lookups.
    public sealed class HomeDecorationSkinInfo<T> where T : Enum
    {
        public int SkinItemId;
        public T Type;
        public bool IsDefault;
        public int Order;
        public IProfessionItemInfo ItemInfo;
    }

    public interface IHomeDecorationSkinParser<T> where T : Enum
    {
        HomeDecorationSkinInfo<T> Get(int itemId);
        HomeDecorationSkinInfo<T> GetDefaultSkin(T type);
    }

    public interface IHomeDecorationContentServices : IHomeDecorationSubTabServices
    {
        IProfessionItemPlayer MainPlayer { get; }
        List<EFurniture> FurnitureSortOrder { get; }
        List<HomeThemeType> ThemeSortOrder { get; }
        List<HomeEnvironmentType> EnvironmentSortOrder { get; }
        IHomeDecorationSkinParser<EFurniture> FurnitureParser { get; }
        IHomeDecorationSkinParser<HomeThemeType> ThemeParser { get; }
        IHomeDecorationSkinParser<HomeEnvironmentType> EnvironmentParser { get; }
        IProfessionItemInfo GetItemInfo(int itemId);
        IEnumerable<IProfessionItemData> FindItemsByItemType(HomeDecorationItemType type);
        bool HasFurniture(EFurniture furniture);
        int GetCurFurnitureSkinId(EFurniture furniture);
        int GetCurHomeThemeSkinId(HomeThemeType type);
        int GetCurEnvironmentSkinId(HomeEnvironmentType type);
        void EquipFurnitureSkin(int itemId, Action onSuccess);
        void EquipHomeTheme(int itemId, Action onSuccess);
        void EquipHomeEnvironment(int itemId, Action onSuccess);
        void PublishPreview(HomeSkinPreviewData data);
        void SystemMessage(string textKey);
    }
}
