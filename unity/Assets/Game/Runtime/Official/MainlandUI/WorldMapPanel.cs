using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.WorldUI;
using TabGroup = Zjcs.Official.WorldUI.WorldTabGroup;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;

namespace Zjcs.Official.MainlandUI
{
    // Original WorldMapPanel event order, map selection and transition formulas.
    public sealed class WorldMapPanel : MonoBehaviour
    {
        [Serializable] private sealed class PrefabGuid
        {
            public string mAssetGuid;
            public bool IsValid => !string.IsNullOrEmpty(mAssetGuid);
        }
        [Serializable] private sealed class WorldMapData
        {
            [SerializeField] private List<int> MapClassIds;
            [field: SerializeField] public PrefabGuid WorldPrefabGuidProxy { get; private set; }
            [field: SerializeField] public PrefabGuid CutScenePrefabGuidProxy { get; private set; }
            [field: SerializeField] public TabItem TabItem { get; private set; }
            public bool Contains(int id) => MapClassIds.Contains(id);
        }
        [SerializeField] private WorldMapLoopView mWorldMapLoopView;
        [SerializeField] private float mBoundEdgeRatio, mMoveNextEdgeRatio;
        [SerializeField] private Transform mReadySlot, mCutsceneContent;
        [SerializeField] private GameObject mTabContent;
        [SerializeField] private TabGroup mTabGroup;
        [SerializeField] private List<WorldMapData> mWorldMapsPrefabGuidProxies;
        [SerializeField] private WorldStateSwitcher<int> mTabViewStateSwicher;
        private readonly List<int> mUnlockedWordMapIndexes = new List<int>();
        private readonly Dictionary<int, WorldMapBase> mWorldMaps = new Dictionary<int, WorldMapBase>();
        private readonly Dictionary<string, WorldMapCutSence> mWorldMapCutSences = new Dictionary<string, WorldMapCutSence>();
        private CancellationTokenSource refreshCancellation, openCancellation, moveCancellation;
        private int mLastUnlockedWorldMapIndex;
        public WorldMapNavigationEvents Events { get; set; }
        public IMainlandWorldState Player { get; set; }
        public IMainlandMapServices Maps { get; set; }
        public Func<string, GameObject> LoadPrefabByGuid { get; set; }

        private void OnEnable()
        {
            Events.Focused += OnWorldMapLoopViewFocus;
            Events.WorldMapRequested += OnWorldMapRequest;
            Events.WorldSelected += OnSelectWorld;
            mTabGroup.OnTabItemChanged.AddListener(OnTabItemChanged);
            Maps.WorldMapActivated += OnWorldMapActived;
            mCutsceneContent.gameObject.SetActive(false); Refresh();
        }
        private void OnDisable()
        {
            Maps.WorldMapActivated -= OnWorldMapActived;
            Clear(ref refreshCancellation); Clear(ref openCancellation); Clear(ref moveCancellation);
            foreach (var pair in mWorldMapCutSences) Destroy(pair.Value.gameObject);
            mWorldMapCutSences.Clear();
            foreach (var pair in mWorldMaps) Destroy(pair.Value.gameObject);
            mWorldMaps.Clear();
            Events.Focused -= OnWorldMapLoopViewFocus;
            Events.WorldMapRequested -= OnWorldMapRequest;
            Events.WorldSelected -= OnSelectWorld;
            mTabGroup.OnTabItemChanged.RemoveListener(OnTabItemChanged);
        }
        private void OnWorldMapActived(int id)
        { if (TryGetWordMapIndex(id, out int index) && !mUnlockedWordMapIndexes.Contains(index)) Refresh(); }
        private void OnTabItemChanged(TabItem tab, bool isOn)
        {
            if (!isOn || mUnlockedWordMapIndexes.Count <= 0 || moveCancellation != null) return;
            int index = 0;
            for (int i = 0; i < mWorldMapsPrefabGuidProxies.Count; i++)
                if (mWorldMapsPrefabGuidProxies[i].TabItem == tab) { index = i; break; }
            mTabViewStateSwicher.SetState(index);
            moveCancellation = new CancellationTokenSource(); MoveWorld(index, moveCancellation.Token).Forget();
        }
        private void OnSelectWorld(int index) => mWorldMapsPrefabGuidProxies[index].TabItem.SetIsOn(true);
        private void SetTabsInteractable(bool value)
        { foreach (var data in mWorldMapsPrefabGuidProxies) data.TabItem.interactable = value; }
        private async UniTaskVoid MoveWorld(int target, CancellationToken token)
        {
            int start = mWorldMapLoopView.SelectedIndex;
            if (mWorldMaps.TryGetValue(start, out var world))
            {
                await UniTask.WaitUntil(() => !world.ScalableScroll.IsDragging, (PlayerLoopTiming)12, token);
                world.ScalableScroll.Interactive = false; world.ScalableScroll.StopMovement();
                await OnPrepareToMoveWorld(target, token);
                float scale = world.ScalableScroll.Scale;
                Vector2 pos = world.ScalableScroll.content.anchoredPosition;
                mWorldMapLoopView.Select(target, mWorldMapLoopView.ScrollDuration);
                float end = Time.time + mWorldMapLoopView.ScrollDuration;
                await UniTask.WaitUntil(() => {
                    float t = 1 - (end - Time.time) / mWorldMapLoopView.ScrollDuration;
                    float move = mWorldMapLoopView.OnScrollEasingFunc(t), zoom = mWorldMapLoopView.OnScaleEasingFunc(t);
                    float nextScale = Mathf.Lerp(scale, mWorldMapLoopView.ScaleSize, zoom);
                    world.ScalableScroll.SetScale(nextScale);
                    Vector2 destination = new Vector2(0, (start - target) * world.ScalableScroll.viewport.rect.height * nextScale);
                    Vector2 nextPos = Vector2.Lerp(pos, destination, move);
                    world.ScalableScroll.SetPos(nextPos);
                    foreach (var pair in mWorldMaps)
                        if (pair.Key != start) pair.Value.OnContentUpdate(new WorldMapBase.OnContentUpdateEventData(start, world.ScalableScroll.Scale, nextPos));
                    return move >= 1;
                }, (PlayerLoopTiming)8, token);
                world.ScalableScroll.StopMovement();
            }
            Clear(ref moveCancellation);
        }
        private async UniTask OnPrepareToMoveWorld(int target, CancellationToken token)
        {
            mWorldMapsPrefabGuidProxies[target].TabItem.SetIsOn(true); SetTabsInteractable(false);
            if (Mathf.Abs(target - mWorldMapLoopView.SelectedIndex) > 1 && TryGetWorldMapCutSence(target, out var cutscene))
            {
                cutscene.gameObject.SetActive(true); mCutsceneContent.gameObject.SetActive(true);
                await UniTask.WaitForSeconds(cutscene.Close(), cancellationToken: token);
            }
        }
        private void OnWorldMapLoopViewFocus(int index)
        {
            SetTabsInteractable(true); Clear(ref openCancellation);
            openCancellation = new CancellationTokenSource(); PlayCutSenceOpen(index, openCancellation.Token).Forget();
        }
        private async UniTaskVoid PlayCutSenceOpen(int index, CancellationToken token)
        {
            if (mCutsceneContent.gameObject.activeInHierarchy && TryGetWorldMapCutSence(index, out var cutscene))
            {
                await UniTask.WaitForSeconds(cutscene.Open(), cancellationToken: token);
                mCutsceneContent.gameObject.SetActive(false); cutscene.gameObject.SetActive(false);
            }
            Clear(ref openCancellation);
        }
        private bool TryGetWorldMapCutSence(int index, out WorldMapCutSence cutscene)
        {
            cutscene = null;
            var proxy = mWorldMapsPrefabGuidProxies[index].CutScenePrefabGuidProxy;
            if (proxy.IsValid && !mWorldMapCutSences.TryGetValue(proxy.mAssetGuid, out cutscene))
            {
                cutscene = Events.InstantiateUi(LoadPrefabByGuid(proxy.mAssetGuid), mCutsceneContent).GetComponent<WorldMapCutSence>();
                mWorldMapCutSences.Add(proxy.mAssetGuid, cutscene);
            }
            return cutscene;
        }
        private void Refresh()
        {
            mLastUnlockedWorldMapIndex = GetLastUnlockedWorldMapIndex(); mUnlockedWordMapIndexes.Clear(); mTabContent.SetActive(false);
            if (mLastUnlockedWorldMapIndex > 0)
            {
                for (int i = 0; i < mWorldMapsPrefabGuidProxies.Count; i++)
                    mWorldMapsPrefabGuidProxies[i].TabItem.gameObject.SetActive(i <= mLastUnlockedWorldMapIndex);
                mTabContent.SetActive(true); mWorldMapsPrefabGuidProxies[mLastUnlockedWorldMapIndex].TabItem.SetIsOn(true);
                mTabViewStateSwicher.SetState(mLastUnlockedWorldMapIndex);
            }
            mWorldMapLoopView.Loop = mLastUnlockedWorldMapIndex == 1; SetTabsInteractable(true);
            Clear(ref refreshCancellation); refreshCancellation = new CancellationTokenSource();
            RefreshWorldMap(refreshCancellation.Token).Forget();
        }
        private async UniTaskVoid RefreshWorldMap(CancellationToken token)
        {
            await UniTask.WaitUntil(() => mWorldMapLoopView.gameObject.activeInHierarchy, (PlayerLoopTiming)8, token);
            for (int i = 0; i <= mLastUnlockedWorldMapIndex; i++) mUnlockedWordMapIndexes.Add(i);
            mWorldMapLoopView.Refresh(mUnlockedWordMapIndexes, mLastUnlockedWorldMapIndex); Clear(ref refreshCancellation);
        }
        private void OnWorldMapRequest(WorldMapLoopCell.WorldMapRequester request)
        {
            int index = request.RequestWorldMapIndex;
            if (!mWorldMaps.TryGetValue(index, out var world))
            {
                world = Events.InstantiateUi(LoadPrefabByGuid(mWorldMapsPrefabGuidProxies[index].WorldPrefabGuidProxy.mAssetGuid), mReadySlot).GetComponent<WorldMapBase>();
                mWorldMaps.Add(index, world);
            }
            request.MaxWorldMapIndex = mLastUnlockedWorldMapIndex; request.SelectedWorldMapIndex = mWorldMapLoopView.SelectedIndex;
            request.BoundEdgeRatio = mBoundEdgeRatio; request.MoveNextEdgeRatio = mMoveNextEdgeRatio; request.Result = world;
            var cells = mWorldMapLoopView.CellContainer.GetComponentsInChildren<WorldMapLoopCell>();
            Array.Sort(cells, (x, y) => y.Index.CompareTo(x.Index));
            foreach (var cell in cells) cell.transform.SetAsLastSibling();
        }
        private int GetLastUnlockedWorldMapIndex()
        {
            int result = -1, highest = -1;
            foreach (int id in Player.WorldMapClassIds)
                if (Player.TryGetNormalWorldOrder(id, out int order) && order > highest && TryGetWordMapIndex(id, out int index))
                { highest = order; result = index; }
            return result;
        }
        private bool TryGetWordMapIndex(int id, out int index)
        {
            for (int i = 0; i < mWorldMapsPrefabGuidProxies.Count; i++)
                if (mWorldMapsPrefabGuidProxies[i].Contains(id)) { index = i; return true; }
            index = -1; return false;
        }
        private static void Clear(ref CancellationTokenSource source)
        { var old = source; source = null; old?.Cancel(); old?.Dispose(); }
    }
}
