using UnityEngine;
using Zjcs.Official.HomeTaskUI;

public sealed class TaskRowRuntimeProbe : TaskListLiteItemForUsually
{
    public bool ShowJump = true;
    public Status CurrentStatus => mStatus;
    public (long current, long target) ReadProgress() => GetProgressValue();
    public void RefreshRow() => Refresh();
    protected override bool CheckShowJumpBtn() => ShowJump;
}
