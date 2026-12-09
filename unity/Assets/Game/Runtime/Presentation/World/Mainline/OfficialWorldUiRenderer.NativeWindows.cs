using System;
using UnityEngine;
using UnityEngine.UI;

namespace Zjcs.Presentation.World
{
    public partial class OfficialWorldUiRenderer
    {
        public NativeMapWindowScope NativeWindows { get; private set; }
        public event Action<string, GameObject> NativeWindowInjected;
        public event Action<GameObject> NativeWindowClosed;

        private void InitializeNativeWindows(GameObject world, int mapClassId, string prefix, Action<string, GameObject> bind)
        {
            NativeWindows = new NativeMapWindowScope(world, mapClassId, prefix);
            NativeWindows.InjectingWindow += (name, window) =>
            {
                nativePanels[name] = window;
                if (name == "TalkDialog" || name == "OptionTalkDialog")
                {
                    var fields = Array.Find(nativeData.components, row => row.panel == name
                        && (row.type == "TalkDialog" || row.type == "OptionTalkDialogPanel")).fields;
                    DialogueBackgroundAppearance.Apply(window);
                    window.transform.Find(fields.mBlackBgImg.Substring(name.Length + 2)).GetComponent<Image>().color = fields.mBlackBgColorDarkLess;
                }
                foreach (var child in window.GetComponentsInChildren<Transform>(true))
                    bind?.Invoke("/" + name + UnityPath(window.transform, child), child.gameObject);
                NativeWindowInjected?.Invoke(name, window);
            };
            NativeWindows.ClosedWindow += window =>
            {
                NativeWindowClosed?.Invoke(window);
                if (window && nativePanels.TryGetValue(window.name, out var current) && ReferenceEquals(current, window))
                    nativePanels.Remove(window.name);
                RefreshNativeWorldHudVisibility();
            };
            NativeWindowInjected?.Invoke("WorldCanvas", world);
        }
        public bool IsNativePanelOpen(string name) => NativeWindows != null && NativeWindows.Find(name);
        public void OpenNativeDialogue(string name, Action showing)
        {
            NativeWindows.OpenPrefab(name, null, _ => { RefreshNativeWorldHudVisibility(); showing?.Invoke(); });
        }
        internal void RefreshNativeWorldHudVisibility()
        {
            if (!nativePanels.TryGetValue("WorldCanvas", out var root) || !root) return;
            bool visible = IsNativePanelOpen("TalkDialog") || IsNativePanelOpen("OptionTalkDialog")
                || IsNativePanelOpen("MiniMapFullScreenPanel");
            var world = root.GetComponent<Zjcs.Official.WorldUI.WorldPanel>();
            if (visible) world.HideUI(); else world.ShowUI();
            root.transform.Find("Content/Content/WorldPanel").gameObject.SetActive(!visible);
        }
    }
}
