using System;

namespace Zjcs.Official.HomeVisitorEntrance
{
    public interface IHomeVisitorNpcSource
    {
        int NotSetNPCCount { get; }
        IDisposable SubscribeRefresh(Action callback);
        void Refresh();
    }

    public interface IHomeVisitorEntranceServices
    {
        IHomeVisitorNpcSource NpcSource { get; }
        bool IsHomeVisitFunctionLimited { get; }
        bool IsHomeVisitServerDisabled { get; }
        void PopupVisitorTip(IHomeVisitorNpcSource source);
        void PopupHomeVisitList();
        void ShowError(int textId);
    }
}
