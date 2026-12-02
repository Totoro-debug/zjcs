using System;
using UnityEngine;
using Zjcs.Official.SkillsUI.EasingCore;

namespace Zjcs.Official.MainlandUI
{
    public sealed class WorldMapLoopViewContext { public int SelectedIndex; }
    public sealed class WorldMapScrollParams
    {
        public float ScrollDuration, ScaleSize;
        public EasingFunction OnScrollEasing, OnScaleEasing;
    }

    // The original MessagePipe channels are scoped to the native scene UI.
    // Each panel/cell subscribes for its own lifecycle and filters its index.
    public sealed class WorldMapNavigationEvents
    {
        public Func<GameObject, Transform, GameObject> InstantiateUi;
        public event Action<WorldMapScrollParams> ScrollParamsRequested;
        public event Action<int> Focused, LostFocus, WorldSelected;
        public event Action<WorldMapBase.OnContentUpdateEventData> ContentUpdated;
        public event Action<WorldMapLoopCell.WorldMapRequester> WorldMapRequested;
        public void RequestScrollParams(WorldMapScrollParams data) => ScrollParamsRequested?.Invoke(data);
        public void Focus(int index) => Focused?.Invoke(index);
        public void LoseFocus(int index) => LostFocus?.Invoke(index);
        public void SelectWorld(int index) => WorldSelected?.Invoke(index);
        public void UpdateContent(WorldMapBase.OnContentUpdateEventData data) => ContentUpdated?.Invoke(data);
        public void RequestWorldMap(WorldMapLoopCell.WorldMapRequester data) => WorldMapRequested?.Invoke(data);
    }
}
