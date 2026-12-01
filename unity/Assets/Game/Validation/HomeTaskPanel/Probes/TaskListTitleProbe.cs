using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeTaskUI;

public sealed class TaskListTitleProbe : MonoBehaviour, ITaskListTitleItem
{
    public TaskType Type;
    public void Show(TaskType type) { Type = type; }
}
