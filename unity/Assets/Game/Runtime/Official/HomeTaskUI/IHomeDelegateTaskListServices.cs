namespace Zjcs.Official.HomeTaskUI
{
    // Original delegate state filter and comparer, separate from the normal list.
    public interface IHomeDelegateTaskListServices : IHomeTaskListServices
    {
        bool IsReceived(PlayerTask task);
        int CompareDelegateTasks(PlayerTask left, PlayerTask right);
    }
}
