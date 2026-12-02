using System;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    public interface IMainlandEnterMapRequest
    {
        event Action<object> OnSuccess;
    }

    // Transport boundaries of the original MainlandPanel. Accessibility and
    // profession checks belong to the formal local player/rules services.
    public interface IMainlandPanelServices
    {
        event Action<int> MapSelected;
        bool IsMapAccessible(int mapClassId);
        void JudgeProfessionEquipAndDoAction(Action action, bool toMap);
        IMainlandEnterMapRequest EnterMap(int mapClassId, int entryId);
        bool ShowNewOnMapUI(int mapClassId);
        void RemoveMapNewFunction(int mapClassId);
        void SystemMessage(string key);
        void OpenProcessAwards(IWindowOperator owner);
    }
}
