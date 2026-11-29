using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeDecorationUI
{
    // The owning window supplies its existing player-session marks and inventory.
    public interface IHomeDecorationItemNewMark
    {
        void BeforeNewItemUpdate();
        void OnNewItemUpdate(IProfessionItemData itemData);
        void AfterNewItemUpdate();
    }

    public interface IHomeDecorationItemServices
    {
        void Register(IHomeDecorationItemNewMark marker);
        void UnRegister(IHomeDecorationItemNewMark marker);
        bool CanShowNewMark(IProfessionItemInfo info);
        IEnumerable<IProfessionItemData> FindItemsById(int itemId);
        void RemoveNewItem(IProfessionItemData item);
    }
}
