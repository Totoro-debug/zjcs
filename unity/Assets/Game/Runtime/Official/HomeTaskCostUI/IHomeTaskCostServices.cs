using Zjcs.Official.HomeTaskUI;

namespace Zjcs.Official.HomeTaskCostUI
{
    // The task owner projects the actual daily record and inventory. This view
    // does not spend a scroll or create a free completion.
    public interface IHomeTaskCostServices
    {
        IHomeTaskPlayer Player { get; }
        int DelegateTaskAddCountItemId { get; }
        int GetTaskRemainCompleteCount(TaskType type);
        bool HasItem(int itemId, long count);
    }
}
