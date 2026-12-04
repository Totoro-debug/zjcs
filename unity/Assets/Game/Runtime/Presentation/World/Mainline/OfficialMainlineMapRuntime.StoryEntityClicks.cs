using System;
using System.Collections;
using System.IO;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class StoryEntityClickFields
        {
            public Vector3 Offset;
            public Vector3 Scale = Vector3.one;
            public int mIsCheckInteractiveRange = 1;
        }

        private object OriginalStoryEntity(int placementId)
        {
            if (mainlineSharedWorld?.IsLoaded != true)
                throw new InvalidOperationException("Load the original map before guiding an entity click.");
            if (placementId == StoryPlayerPlacementId) return mainlineSharedWorld.ClientCharacter;
            foreach (DictionaryEntry entry in (IDictionary)NativeMap14SharedPrefabs.Get(mainlineSharedWorld.Root.Container, "EntityDict"))
                if (mainlineSharedWorld.GetPlacementId(NativeMap14SharedPrefabs.Get(entry.Value, "Id")) == placementId)
                    return entry.Value;
            return null;
        }

        private IEnumerator WaitForStoryEntityClick(Map10RuntimeStory graph, Map10RuntimeStoryNode node)
        {
            Action<int> resume = storyResume;
            Map10RuntimeEntity target = ResolveStoryEntityPort(graph, node, "Entity");
            object original = target == null ? null : OriginalStoryEntity(target.PlacementId);
            if (original == null)
            {
                Debug.LogWarning("ClickMapEntity: original target is absent: " + graph.key + "/" + node.id);
                resume(StoryNext(node, "Exit"));
                yield break;
            }
            object Read(object value, string name) => NativeMap14SharedPrefabs.Get(value, name);
            object Component(string name) => original.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(original, new object[] { mainlineSharedWorld.Assemblies.CommonType(name) });
            var fields = JsonUtility.FromJson<StoryEntityClickFields>(node.sourceJson);
            Vector3 VectorInput(string port, Vector3 fallback)
            {
                int input = StoryNext(node, port);
                if (input == 0) return fallback;
                object value = EvaluateStoryValue(graph, FindStoryNode(graph, input));
                if (value is Vector3 vector) return vector;
                throw new InvalidDataException("Original entity-click " + port + " input is not a Vector3.");
            }
            Vector3 offset = VectorInput("Offset", fields.Offset), scale = VectorInput("Scale", fields.Scale);
            object grid = Component("GridTransformComponent");
            object ground = Read(grid, "GridGround");
            Type posType = mainlineSharedWorld.Assemblies.CommonType("Pos2d");
            var gridToPos = ground.GetType().GetMethod("GridToPos", new[] { posType });
            Vector3 WorldPosition(object pos) => mapRoot.position + (Vector3)gridToPos.Invoke(ground, new[] { pos });
            var ranges = (IList)Read(grid, "RangeList");
            Vector3 bottom = Vector3.zero, top = Vector3.zero;
            if (ranges != null && ranges.Count > 0)
            {
                int minX = int.MaxValue, minY = int.MaxValue, maxX = int.MinValue, maxY = int.MinValue;
                foreach (object pos in ranges)
                {
                    int x = (int)Read(pos, "X"), y = (int)Read(pos, "Y");
                    minX = Math.Min(minX, x); minY = Math.Min(minY, y);
                    maxX = Math.Max(maxX, x); maxY = Math.Max(maxY, y);
                }
                bottom = WorldPosition(Activator.CreateInstance(posType, minX, minY)) - new Vector3(.5f, .5f, 0);
                top = WorldPosition(Activator.CreateInstance(posType, maxX, maxY)) + new Vector3(.5f, .5f, 0);
            }
            else Debug.LogWarning("ClickMapEntity: original target has no configured body range.");
            GameObject display = target.PlacementId == StoryPlayerPlacementId ? avatar : entityView.FindEntityObject(target.PlacementId);
            if (display == null) throw new InvalidDataException("Original entity-click target has no local display.");
            storyCameraTarget = display.transform.position + new Vector3(0, 0, -20);
            storyCameraSizeTarget = worldCamera != null ? worldCamera.orthographicSize : DefaultWorldCameraSize();
            storyCameraActive = true;
            if (nativeWorldCamera != null) nativeWorldCamera.CameraControlBrain.SetViewPos(display.transform.position);
            else if (worldCamera != null) worldCamera.transform.position = storyCameraTarget;
            var anchor = new GameObject("ClickMapEntityNode");
            anchor.transform.SetParent(mapRoot, false);
            anchor.transform.localPosition = (Vector3)gridToPos.Invoke(ground, new[] { Read(grid, "Pos") });
            IEnumerator wait = null;
            storyWaitingForMapClick = true;
            try
            {
                _ = StoryUi;
                wait = StoryEntityClickWait.Wait(() =>
                {
                    if (target.PlacementId == StoryPlayerPlacementId) return true;
                    object stage = Component("WorldStageComponent");
                    if (stage == null) return false;
                    if (fields.mIsCheckInteractiveRange == 0) return true;
                    object playerPos = Activator.CreateInstance(posType, navigation.currentGrid.X, navigation.currentGrid.Y);
                    return (bool)stage.GetType().GetMethod("InInteractiveRange").Invoke(stage, new[] { playerPos });
                }, clicked =>
                {
                    navigation.EntityClickSucceeded += clicked;
                    return new MapMoveClickSubscription(() => navigation.EntityClickSucceeded -= clicked);
                }, () =>
                {
                    storyMasks.Manager.Reset();
                    storyMasks.Manager.OpenRectMask(anchor, offset, scale, bottom, top);
                }, storyMasks.Manager.CloseRectMask, () => storyMasks.Manager.SetInvisibleMask(true));
                while (wait.MoveNext()) yield return wait.Current;
            }
            finally
            {
                (wait as IDisposable)?.Dispose();
                storyWaitingForMapClick = false;
                Destroy(anchor);
            }
            resume(StoryNext(node, "Exit"));
        }
    }
}
