using System.Collections.Generic;

namespace Zjcs.Official.HomeTaskUI
{
    // Original task manager/type index and comparer; mutation stays in its host.
    public interface IHomeTaskListServices
    {
        IHomeTaskPlayer Player { get; }
        IEnumerable<PlayerTask> Tasks { get; }
        TaskType TaskTypeOf(PlayerTask task);
        int CompareTasks(PlayerTask left, PlayerTask right);
    }
}
