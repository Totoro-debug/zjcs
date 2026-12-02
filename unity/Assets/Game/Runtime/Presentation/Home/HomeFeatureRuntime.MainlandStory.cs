using System;
using System.Collections;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.MainlandUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed partial class FurnitureStories
        {
            // HomeToMapNode: original mask order, delay, entry parameter and
            // subscription to any real MapSelectPanelItem click.
            private IEnumerator WaitHomeToMap(JObject data)
            {
                var nodes = home.NativeStorageStoryNodes;
                var manager = EnsureMaskHost().Manager;
                bool clicked = false;
                Action<int> selected = _ => clicked = true;
                try
                {
                    if (!nodes.TryGetNode((string)data["HomeMapToggleKey"], out var toggle))
                    { Debug.LogWarning("HomeToMapNode cannot find its registered Home toggle."); yield break; }
                    manager.OpenRectMask(toggle.GetComponent<RectTransform>(), ReadMaskSetting(data["ToggleMaskSet"]));
                    // The approved new profile has no map-region public state
                    // or active entries. The source helper therefore selects its
                    // default entry (0); it does not activate an island region.
                    int entry = 0;
                    if (!nodes.TryGetNode((string)data["MainlandPanelKey"], out var panelObject))
                    { Debug.LogWarning("HomeToMapNode cannot find its registered mainland panel."); yield break; }
                    var panel = panelObject.GetComponent<MainlandPanel>();
                    if (!panel) throw new InvalidOperationException("Original MainlandPanel is required by HomeToMapNode.");
                    manager.CloseRectMask(); manager.SetInvisibleMask(true); panel.ExpectEntryId = entry;
                    yield return new WaitForSeconds((float)data["MainlandMapEntryWaitTime"]);
                    if (!nodes.TryGetNode((string)data["MainlandMapEntryKey"], out var mapEntry))
                    { Debug.LogWarning("HomeToMapNode cannot find its registered mainland entry."); yield break; }
                    manager.OpenRectMask(mapEntry.GetComponent<RectTransform>(), ReadMaskSetting(data["PanelSelectItemMaskSet"]));
                    home.hud.InitialMainlandMapSelected += selected;
                    while (!clicked) yield return null;
                }
                finally
                {
                    if (home.hud != null) home.hud.InitialMainlandMapSelected -= selected;
                    manager.Reset();
                }
            }
        }
    }
}
