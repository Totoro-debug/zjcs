using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.HomeFurnaceUI {
public interface IHomeFurnaceViewServices {
    bool PlayerAvailable { get; }
    bool ManagerAvailable { get; }
    SafeAction PlayerUpdated { get; }
    bool IsFunctionLimited(FurnaceFunctionType type);
    bool IsPlayerFunctionLimited(FurnaceFunctionType type);
    IEnumerable<IProfessionItemData> FindGemItems();
}
}
