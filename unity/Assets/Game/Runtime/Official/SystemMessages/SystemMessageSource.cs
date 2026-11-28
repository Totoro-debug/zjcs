using System;
namespace Zjcs.Official.SystemMessages
{
    public interface ISystemMessageSource { event Action<string> OnSystemMsg; }
    // BroadcastManager.SystemMsg: the owning local scene supplies the event source.
    public sealed class SystemMessageSource : ISystemMessageSource
    {
        public event Action<string> OnSystemMsg;
        public void SystemMsg(string message) { OnSystemMsg?.Invoke(message); }
    }
}
