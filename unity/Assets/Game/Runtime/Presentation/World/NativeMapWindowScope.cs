using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Official.WindowContainers;
using Zjcs.Official.WindowOperations;
using Zjcs.Official.World.Map13MiniMapWindows;
using WindowLifeType = Zjcs.Official.WindowOperations.WindowLifeType;

namespace Zjcs.Presentation.World
{
    public sealed class NativeMapWindowScope : IDisposable
    {
        private readonly NativeStoryWindowBindings bindings;
        private readonly NativeStoryWindowFactoryHost host;
        private readonly PopupWindowsFactory factory;
        private readonly WindowContainer[] containers;
        private readonly GameObject blurObject;
        private readonly IDisposable closeSubscription;
        private bool disposed;
        public WindowManager Manager { get; }
        public NativeStoryWindowState State { get; }
        public NativeStorySceneUi SceneUi { get; }
        public event Action<string, GameObject> InjectingWindow;
        public event Action<GameObject> ClosedWindow;

        public NativeMapWindowScope(GameObject inactiveWorldCanvas, int mapClassId, string resourcePrefix)
        {
            Manager = NativeStoryWindowRuntime.GetOrCreate();
            State = new NativeStoryWindowState(Manager);
            bindings = new NativeStoryWindowBindings(mapClassId);
            SceneUi = bindings.BindSceneUi(inactiveWorldCanvas, "WorldCanvas");
            host = new NativeStoryWindowFactoryHost(bindings, Manager, resourcePrefix,
                (window, name) => InjectingWindow?.Invoke(name, window));
            factory = new PopupWindowsFactory(host);
            blurObject = new GameObject("Original map window blur capture");
            var blur = blurObject.AddComponent<MainlineMapTrackingBlurCapture>();
            blur.Initialize(Resources.Load<Material>("World/Mainline/ScreenBlur"));
            containers = bindings.BindContainers(inactiveWorldCanvas, "WorldCanvas", Manager, factory, host, blur);
            closeSubscription = Manager.OnWindowClosed.Subscribe(window => ClosedWindow?.Invoke(window));
        }

        public GameObject Find(string path)
        {
            var window = Manager.GetWindow(System.IO.Path.GetFileName(path));
            return window ? window.gameObject : null;
        }
        public void BindRegistrations(GameObject window, string name, Zjcs.Official.ProfessionUI.IProfessionStoryNodeRegister nodes)
            => bindings.BindRegistrations(window, name, nodes);
        public PopupWindowOperation OpenPrefab(string name, Action<GameObject> initialize = null, Action<GameObject> showing = null)
            => Open(bindings.WindowPathForPrefab(name), initialize, showing);
        public PopupWindowOperation Open(string path, Action<GameObject> initialize = null, Action<GameObject> showing = null,
            bool instant = false, WindowLifeType lifeType = WindowLifeType.Local)
        {
            if (disposed) throw new ObjectDisposedException(nameof(NativeMapWindowScope));
            var operation = new PopupWindowOperation(path, window =>
            {
                initialize?.Invoke(window);
                if (showing == null) return;
                var popup = window.GetComponent<PopupWindow>();
                Action<PopupWindow> once = null;
                once = value => { popup.OnShowing -= once; showing(window); };
                popup.OnShowing += once;
            }, instant, lifeType, null, false, Manager.WindowQueuePriorityProvider);
            return Manager.Popup(null, operation);
        }
        public void Close(string path, bool instant = false) => Manager.Close(System.IO.Path.GetFileName(path), instant);
        public void CloseAll(string excludePath = null, bool instant = false)
        {
            string exclude = string.IsNullOrEmpty(excludePath) ? null : System.IO.Path.GetFileName(excludePath);
            Manager.CloseAll(instant, window => window.WindowName != exclude);
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            closeSubscription.Dispose();
            SceneUi.ResetStory();
            foreach (var container in containers)
            {
                if (!container) continue;
                container.CloseAll(true);
                container.enabled = false;
            }
            factory.Dispose(); host.Dispose();
            UnityEngine.Object.Destroy(blurObject);
        }
    }
}
