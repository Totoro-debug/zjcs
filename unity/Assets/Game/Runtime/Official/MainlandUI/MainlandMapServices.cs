using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;

namespace Zjcs.Official.MainlandUI
{
    public interface IMainlandWorldState
    {
        IEnumerable<int> WorldMapClassIds { get; }
        bool TryGetNormalWorldOrder(int mapClassId, out int order);
        float MaximumMapScale { get; }
        bool TryGetIslandFocusScale(int mapClassId, out float scale);
    }
    public interface IMapSelectFirstUnlockController
    {
        void Refresh(int mapClassId, bool isFirstUnlocked);
    }

    public readonly struct MainlandMapRankingReply
    {
        public readonly bool Error;
        public readonly object SignificantPercentArgument;
        public MainlandMapRankingReply(bool error, object argument)
        { Error = error; SignificantPercentArgument = argument; }
    }

    public interface IMainlandMapServices
    {
        event Action<int> WorldMapActivated;
        bool PlayerAvailable { get; }
        bool IsHookFirstUnlock { get; }
        bool HasCondition(int conditionId);
        bool ConditionMet(int conditionId);
        IDisposable ObserveCondition(int conditionId, Action changed);
        void RegisterMapItem(MapSelectPanelItem item);
        void UnregisterMapItem(MapSelectPanelItem item);
        bool IsMapAccessible(int mapClassId);
        string MapNameKey(int mapClassId);
        void BindMapTipDot(Component linker, int mapClassId);
        bool ClientUnlockShown(int mapClassId);
        UniTask<bool> RequestClientUnlockShown(int mapClassId, CancellationToken token);
        void AcknowledgeClientUnlockShown(int mapClassId);
        int WorldMapProgress(int mapClassId);
        int LastActiveWorldMapClassId { get; }
        UniTask<MainlandMapRankingReply> QueryMapRankingSurpass(CancellationToken token);
        int OverrideEnterMapClassId(int mapClassId);
        void PublishMapSelected(int mapClassId);
        void SystemMessage(string key);
    }
}
