using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.HomeEntityCreation;

namespace Zjcs.Official.HomeDecorationUI
{
    // Reads the original item/category tables; eligibility remains the player's
    // CanWearHomeDecorationItem decision exposed by the shared mark service.
    public interface IHomeDecorationSubTabServices : IHomeDecorationItemServices
    {
        HomeDecorationItemType GetItemType(IProfessionItemInfo info);
        EFurniture GetSkinItemFurnitureType(IProfessionItemInfo info);
        HomeThemeType GetThemeType(int itemId);
        HomeEnvironmentType GetEnvironmentType(int itemId);
    }
}
