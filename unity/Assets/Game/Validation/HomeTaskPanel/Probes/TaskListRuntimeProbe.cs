using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;

public sealed class TaskListRuntimeProbe : TaskPartialList<TaskListTitleProbe, TaskListCellProbe>
{
    public Dictionary<int, TaskItemInfo> Snapshot() => GetLoopScrollFuncInfo().dict;
}
