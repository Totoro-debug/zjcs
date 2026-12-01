using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.HomeTaskUI
{
    public interface IHomeTaskRowInfo
    {
        int ClassId { get; }
        TaskType TaskType { get; }
        ICondition FinishCondition { get; }
        bool IsUnlimit { get; }
        long CompletedTimes { get; }
        bool IsHighValueTask { get; }
        int PublishNpcId { get; }
    }

    // Actual task queries and native operations consumed by the original row.
    // These ports do not grant rewards, synthesize task state or make requests.
    public interface IHomeTaskRowServices : IHomeTaskServices
    {
        event Action<int> OnFinishedTaskAdded;
        IHomeTaskRowInfo Info(PlayerTask task);
        IDisposable SubscribeCondition(ICondition condition, Action refresh);
        bool CanBePinned(TaskType type);
        bool IsFinished(PlayerTask task);
        bool CanContinue(PlayerTask task);
        bool CanHandIn(PlayerTask task);
        (long current, long target) Progress(PlayerTask task);
        bool TryPreviewLimit(PlayerTask task, out bool limited);
        string PreviewLimitDescription(PlayerTask task);
        bool TryJumpKey(PlayerTask task, out string key);
        bool IsHandInCondition(ICondition condition);
        void HandIn(PlayerTask task);
        void OpenHandInDialog(PlayerTask task);
        void Navigate(PlayerTask task, Action<int> completed);
        void PopulateRewardIcons(PlayerTask task, Transform slot, List<ItemIcon> icons, int ignoredAwardId);
        void CloseParent(GameObject value);
        void PinTask(long taskId, bool force, Action success);
        void CancelPinTasks(List<long> taskIds, bool invokeByPlayer, Action success);
        void SystemMessage(string key);
    }
}
