using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeVisitorViews;

namespace Zjcs.Official.HomeVisitorHost
{
    public interface IHomeVisitorHostServices
    {
        long MainPlayerId { get; }
        int MaxDisplayVisitorCount { get; }
        IEnumerable<IHomeVisitorData> VisitorList { get; }
        IDisposable SubscribePostHomeChange(Action callback);
        IDisposable SubscribeVisitorAdd(Action<IHomeVisitorData> callback);
        IDisposable SubscribeVisitorRemove(Action<IHomeVisitorData> callback);
        IDisposable SubscribeVisitorRefresh(Action callback);
        HomeVisitorView Instantiate(HomeVisitorView prefab, Transform parent, bool worldPositionStays);
    }
}
