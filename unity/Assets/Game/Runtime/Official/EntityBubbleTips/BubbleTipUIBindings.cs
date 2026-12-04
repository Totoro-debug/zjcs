using System.Collections.Generic;
namespace Zjcs.Official.EntityBubbleTips
{
    public sealed class BubbleDialogInfo { public int Id, Order; }
    public interface IBubbleTipUIService
    {
        List<BubbleDialogInfo> GetDialogInfosById(int id);
        string GetText(string key);
    }
}
