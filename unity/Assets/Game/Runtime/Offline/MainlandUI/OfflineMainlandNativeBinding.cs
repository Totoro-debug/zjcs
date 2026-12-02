using System;
using UnityEngine;
using Zjcs.Official.MainlandUI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryNodes;
using StoryNodeRegister = Zjcs.Official.StoryNodes.StoryNodeRegister;

namespace Zjcs.Offline.MainlandUI
{
    public sealed class OfflineMainlandNativeBindings
    {
        public WorldMapNavigationEvents Navigation;
        public IMainlandPanelServices Panel;
        public IMainlandMapServices Maps;
        public IMainlandWorldState World;
        public IMainlandAuxiliaryServices Auxiliary;
        public IMainlandMatchServices Match;
        public IMainlandAloneMapServices Alone;
        public IMainlandScalableInput Input;
        public IMainlandFogServices Fog;
        public IUIBloomManager UiBloom;
        public IBloomIntensityService Bloom;
        public ITopBarManager TopBar;
        public IStoryNodeRegisterMgr StoryNodes;
        public Func<string, GameObject> PrefabByGuid;
        public Action<GameObject> BindCommon;
    }
    public static class OfflineMainlandNativeBinding
    {
        public static void Bind(GameObject root, OfflineMainlandNativeBindings bindings)
        {
            if (!root || bindings == null) throw new ArgumentNullException();
            if (root.activeInHierarchy) throw new InvalidOperationException("Bind the original mainland hierarchy before activation.");
            if (bindings.Navigation == null || bindings.BindCommon == null || bindings.StoryNodes == null)
                throw new ArgumentException("The original mainland scene container is incomplete.");
            bindings.BindCommon(root);
            foreach (var node in root.GetComponentsInChildren<StoryNodeRegister>(true)) node.NodeRegisterManager = bindings.StoryNodes;
            foreach (var bar in root.GetComponentsInChildren<TopBarHandler>(true)) bar.Bind(bindings.TopBar);
            foreach (var panel in root.GetComponentsInChildren<MainlandPanel>(true)) panel.Services = bindings.Panel;
            foreach (var panel in root.GetComponentsInChildren<WorldMapPanel>(true))
            { panel.Events = bindings.Navigation; panel.Player = bindings.World; panel.Maps = bindings.Maps; panel.LoadPrefabByGuid = bindings.PrefabByGuid; }
            foreach (var loop in root.GetComponentsInChildren<WorldMapLoopView>(true)) loop.Events = bindings.Navigation;
            foreach (var cell in root.GetComponentsInChildren<WorldMapLoopCell>(true)) cell.Events = bindings.Navigation;
            foreach (var world in root.GetComponentsInChildren<WorldMapBase>(true))
            { world.Events = bindings.Navigation; world.Player = bindings.World; }
            foreach (var island in root.GetComponentsInChildren<WorldMapIsland>(true)) island.Services = bindings.Maps;
            foreach (var item in root.GetComponentsInChildren<MapSelectPanelItem>(true)) item.Services = bindings.Maps;
            foreach (var mask in root.GetComponentsInChildren<MapSelectFogMaskController>(true)) mask.Services = bindings.Maps;
            foreach (var scroll in root.GetComponentsInChildren<ScalableScroll>(true)) scroll.InputOperationModule = bindings.Input;
            foreach (var fog in root.GetComponentsInChildren<FogMap>(true)) fog.Services = bindings.Fog;
            foreach (var debug in root.GetComponentsInChildren<DebugUIHandler>(true)) debug.Services = bindings.Auxiliary;
            foreach (var visibility in root.GetComponentsInChildren<GmGameobjectVisibilitySwitcherByKeySupport>(true)) visibility.Services = bindings.Auxiliary;
            foreach (var match in root.GetComponentsInChildren<GameMatchMiniPanel>(true)) match.Services = bindings.Match;
            foreach (var offline in root.GetComponentsInChildren<OfflineMapObj>(true))
            { offline.Services = bindings.Auxiliary; offline.Init(); }
            foreach (var alone in root.GetComponentsInChildren<AloneWorldMapEntryUIManager>(true))
            { alone.Services = bindings.Alone; alone.Init(); }
            foreach (var bloom in root.GetComponentsInChildren<UIBloomSwitch>(true)) bloom.UIBloomManager = bindings.UiBloom;
            foreach (var volume in root.GetComponentsInChildren<BloomIntensityVolumeRefreshTrigger>(true)) volume.BloomIntensityService = bindings.Bloom;
        }
    }
}
