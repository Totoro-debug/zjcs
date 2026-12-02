using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.MainlandUI;
using Zjcs.Offline.State;
using Zjcs.Official.HomeTipDots;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        internal string InitialMainlandSettingsPath => Path.Combine(slots.GetSlotDirectory(slotId), "camera-settings.json");
        private string InitialMainlandClientPath => Path.Combine(slots.GetSlotDirectory(slotId), "mainland-ui.json");
        internal HomeNewFunctionState InitialMainlandNewFunctions { get; } = new HomeNewFunctionState();
        [Serializable] private sealed class MainlandClientState
        {
            public int Version = 1;
            public List<int> ClientUnlockShown = new List<int>();
        }
        private MainlandClientState initialMainlandClient;
        private static bool ValidMainlandClient(string json)
        {
            try
            {
                var v = JsonUtility.FromJson<MainlandClientState>(json);
                return v != null && v.Version == 1 && v.ClientUnlockShown != null
                    && v.ClientUnlockShown.All(id => id > 0) && v.ClientUnlockShown.Distinct().Count() == v.ClientUnlockShown.Count;
            }
            catch { return false; }
        }
        private MainlandClientState ReadInitialMainlandClient()
        {
            if (initialMainlandClient != null) return initialMainlandClient;
            var loaded = LocalJsonSaveFile.Read(InitialMainlandClientPath, ValidMainlandClient);
            if (loaded.Status == SaveReadStatus.Corrupt) throw new InvalidDataException("Mainland client state is corrupt.");
            return initialMainlandClient = loaded.Json == null ? new MainlandClientState() : JsonUtility.FromJson<MainlandClientState>(loaded.Json);
        }
        internal bool InitialMainlandClientUnlockShown(int map) => ReadInitialMainlandClient().ClientUnlockShown.Contains(map);
        internal void AcknowledgeInitialMainlandClientUnlock(int map)
        {
            var current = ReadInitialMainlandClient();
            if (current.ClientUnlockShown.Contains(map)) return;
            var next = JsonUtility.FromJson<MainlandClientState>(JsonUtility.ToJson(current));
            next.ClientUnlockShown.Add(map);
            LocalJsonSaveFile.Write(InitialMainlandClientPath, JsonUtility.ToJson(next), ValidMainlandClient);
            initialMainlandClient = next;
        }
        internal void EnsureInitialMainlandProgress(OfflineMainlandSelectionData data)
        {
            if (!InitialNativeEquipmentFlowActive) throw new InvalidOperationException("The initial mainland owner requires its onboarding story.");
            var result = profile.InitializeMap(data.DefaultMapClassId, data.InitialMapRegions.ToArray());
            if (!result.IsApplied && result.Status != Zjcs.Offline.Progression.ProgressionResultStatus.Unchanged)
                throw new InvalidOperationException(result.Message);
        }
        internal int CalculateInitialMainlandConditionProgress(int map, int region)
        {
            if (region < 0) return CalculateInitialMainlandProgress(map);
            int raw = MapRegionProgress(map, region);
            if (raw == 0) return 0;
            return OfficialMapProgressCalculator.CalculateRegionProgress(
                OfficialWorldMapAssetCatalog.LoadDefault().LoadMap(map).Definition, region, raw);
        }
        internal int CalculateInitialMainlandProgress(int map)
        {
            var saved = profile.Save.World.Maps.FirstOrDefault(value => value.MapClassId == map);
            if (saved == null) return 0;
            var points = saved.Regions.Select(value => value.Progress).ToArray();
            bool active = InitialMainlandAllRegionsActive(map);
            // FormulaHandler returns zero for a zero numerator regardless of
            // the original positive map denominator; defer map payload loading.
            if (!active && points.All(value => value == 0)) return 0;
            var definition = OfficialWorldMapAssetCatalog.LoadDefault().LoadMap(map).Definition;
            return OfficialMapProgressCalculator.CalculateMapProgress(definition, points, active);
        }
        internal bool InitialMainlandAllRegionsActive(int map)
        {
            // Before the first map handoff there is no region-status dictionary.
            // Player.IsWorldMapAllRegionActived returns false for that empty default.
            if (initialMainlandTips == null && !NeedsInitialMainlandTips) throw new InvalidOperationException("Initial map status queried outside its owner.");
            return false;
        }
    }
}
