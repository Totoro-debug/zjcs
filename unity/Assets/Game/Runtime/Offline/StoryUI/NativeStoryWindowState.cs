using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.World.Map13MiniMapWindows;

namespace Zjcs.Offline.Story
{
    // Direct view of the original manager. In particular, an opening operation
    // and a running PopupWindow show animation are different source states.
    public sealed class NativeStoryWindowState : IStoryWindowState
    {
        private readonly WindowManager manager;
        private static readonly HashSet<WindowType> Ignored = new HashSet<WindowType> { WindowType.Tip };
        public NativeStoryWindowState(WindowManager manager) => this.manager = manager ?? throw new ArgumentNullException(nameof(manager));
        public bool IsPopingUp => manager.IsPopingUp;
        public bool OpeningWindow => manager.OpeningWindow;
        public bool HasWindowType(int windowType) => manager.HasWindowType((WindowType)windowType);
        public GameObject LastNonTipWindow
        {
            get { PopupWindow window = manager.GetLastWindowWithIgnore(Ignored); return window ? window.gameObject : null; }
        }
        public event Action<bool> OnOpeningWindowStateChanged
        { add => manager.OnOpeningWindowStateChanged += value; remove => manager.OnOpeningWindowStateChanged -= value; }
        public event Action<GameObject> OnWindowClosing
        { add => manager.OnWindowClosing += value; remove => manager.OnWindowClosing -= value; }
        public event Action<GameObject> OnWindowClosed
        { add => manager.OnWindowClosed += value; remove => manager.OnWindowClosed -= value; }
    }
}
