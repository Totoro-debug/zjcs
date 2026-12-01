using System;

namespace Zjcs.Official.HomeTaskUI
{
    // The original panel reads these services; the host owns the actual profile,
    // task model, function rules and native rule-window transaction.
    public interface IHomeTaskPanelServices
    {
        IHomeTaskPlayer Player { get; }
        bool IsTaskFunctionLimited(TaskType type);
        int TaskCount(TaskType type);
        bool IsReceived(PlayerTaskDataWrap task);
        int DelegateRemainingCount { get; }
        int DelegateInitialCount { get; }
        string TaskTypeTitleKey(TaskType type);
        void ShowRule(string ruleKey);
        string GetFullName(UnityEngine.GameObject value);
        string DescribeTaskTypes(TaskType[] types);
    }
}
