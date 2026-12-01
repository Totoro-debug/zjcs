using System.Collections.Generic;
using Zjcs.Official.HomeTaskUI;
public sealed class TaskDelegateListRuntimeProbe : TaskPartialListForDelegateTask
{
    public IReadOnlyDictionary<int,TaskItemInfo> Snapshot() => mRefreshInfo;
}
