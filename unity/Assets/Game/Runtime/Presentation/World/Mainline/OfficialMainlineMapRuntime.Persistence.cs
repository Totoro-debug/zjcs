using System;
using UnityEngine;
using Zjcs.Offline.State;
using Zjcs.Offline.World;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private OfficialMainlinePersistenceModule persistenceModule;
        private OfficialMainlinePersistenceModule Persistence =>
            persistenceModule ??= OfficialMainlinePersistenceModule.Create(this);

        private void LoadLocalProgress() => Persistence.Load();
        private void SaveLocalProgress() => Persistence.Save();
        private bool ValidLocalSave(string json) => Persistence.IsValid(json);

        private class OfficialMainlinePersistenceModule : OfficialMainlineModule
        {
            protected OfficialMainlinePersistenceModule(OfficialMainlineMapRuntime host) : base(host) { }

            public static OfficialMainlinePersistenceModule Create(OfficialMainlineMapRuntime host) => host.mapClassId switch
            {
                12 => new MountainPersistenceModule(host),
                _ => new OfficialMainlinePersistenceModule(host)
            };

            private Vector2Int GroundSize => host.session == null
                ? new Vector2Int(host.mapClassId == 11 ? 256 : 60, host.mapClassId == 11 ? 256 : 60)
                : new Vector2Int(Mathf.CeilToInt(host.session.Definition.Navigation.Width),
                    Mathf.CeilToInt(host.session.Definition.Navigation.Height));

            public void Load()
            {
                var size = GroundSize;
                host.localSave = MainlineMapLocalSaveFile.Read(host.mapSavePath, host.slotId, host.mapClassId, size.x, size.y);
                host.localSaveCreated = host.localSave == null;
                if (host.localSaveCreated)
                {
                    host.localSave = new Map10LocalSave { slotId = host.slotId, gridX = 24, gridY = 23 };
                    MainlineMapLocalSaveFile.Normalize(host.localSave);
                }
                MainlineMapEntityRestore.RecoverGatherables(host.mapClassId, host.GatheringCatalog, host.localSave, host.progressionSave.Save);
                RecoverMapCompletions();
            }

            public void Save()
            {
                if (host.localSave == null || string.IsNullOrEmpty(host.mapSavePath)) return;
                host.localSave.gridX = host.navigation.currentGrid.X;
                host.localSave.gridY = host.navigation.currentGrid.Y;
                if (host.puzzleModule != null) host.puzzleModule.CaptureSave(host.localSave, host.SnapshotMapVisibility);
                else host.SnapshotMapVisibility();
                LocalJsonSaveFile.Write(host.mapSavePath, JsonUtility.ToJson(host.localSave, true), IsValid);
                host.SynchronizeOriginalMapEntities();
            }

            public bool IsValid(string json)
            {
                var size = GroundSize;
                return MainlineMapLocalSaveFile.IsValid(json, host.slotId, host.mapClassId, size.x, size.y);
            }

            protected virtual void RecoverMapCompletions() { }
        }

        private sealed class MountainPersistenceModule : OfficialMainlinePersistenceModule
        {
            public MountainPersistenceModule(OfficialMainlineMapRuntime host) : base(host) { }

            protected override void RecoverMapCompletions()
            {
                host.RecoverMap12ChestCompletions();
                host.RecoverMap12SteleCompletions();
            }
        }
    }
}
