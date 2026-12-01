using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;

public sealed class TaskListCellProbe : MonoBehaviour, ITaskListLiteItem
{
    public static int Cleared, ClearedActive;
    public int ClassId;
    public void Show(PlayerTaskDataWrap task) { ClassId = task.TaskClassId; }
    public void Clear() { Cleared++; if (gameObject.activeInHierarchy) ClearedActive++; ClassId = -1; }
}
