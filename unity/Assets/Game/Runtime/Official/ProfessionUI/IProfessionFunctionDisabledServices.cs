using System;

namespace Zjcs.Official.ProfessionUI
{
    // ServerInfoManager and BroadcastManager boundary. The host supplies actual
    // disabled-function records and the shared native system-message service.
    public interface IProfessionFunctionDisabledServices
    {
        event Action<ServerFunctionType> OnFunctionDisabledUpdate;
        bool CheckFunctionDisabled(ServerFunctionType type);
        void SystemMessage(string textKey);
    }
}
