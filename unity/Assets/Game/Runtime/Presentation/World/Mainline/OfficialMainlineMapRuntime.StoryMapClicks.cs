using System;
using System.Collections;
using System.IO;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Offline.World;
using Zjcs.Official.StoryMasks;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class StoryMapClickFields
        {
            public StoryMapPosition Pos;
            public Vector2 Size, Offset;
            public int NeedMask;
        }

        private bool storyWaitingForMapClick;

        private sealed class MapMoveClickSubscription : IDisposable
        {
            private Action release;
            public MapMoveClickSubscription(Action release) { this.release = release; }
            public void Dispose() { var action = release; release = null; action?.Invoke(); }
        }

        private IEnumerator WaitForStoryMapClick(Map10RuntimeStory graph, Map10RuntimeStoryNode node)
        {
            Action<int> resume = storyResume;
            var fields = JsonUtility.FromJson<StoryMapClickFields>(node.sourceJson);
            if (fields?.Pos == null) throw new InvalidDataException("Original map-click target is missing.");
            MapGridPoint position = new MapGridPoint(fields.Pos.X, fields.Pos.Y);
            int input = StoryNext(node, "Pos");
            if (input != 0)
            {
                object value = EvaluateStoryValue(graph, FindStoryNode(graph, input));
                if (!(value is MapGridPoint grid)) throw new InvalidDataException("Original map-click position input is not a grid.");
                position = grid;
            }
            var target = new GameObject("ClickMapPosNode");
            target.transform.SetParent(mapRoot, false);
            target.transform.position = navigation.GridToWorld(position);
            IEnumerator wait = null;
            storyWaitingForMapClick = true;
            try
            {
                _ = StoryUi;
                wait = StoryMapClickWait.Wait(storyMasks.Manager.Reset,
                    () => storyMasks.Manager.OpenRectMask(target, new MaskSetting { Offset = fields.Offset }, fields.Size),
                    storyMasks.Manager.CloseRectMask,
                    clicked =>
                    {
                        navigation.MoveClickSucceeded += clicked;
                        return new MapMoveClickSubscription(() => navigation.MoveClickSucceeded -= clicked);
                    }, fields.NeedMask != 0);
                while (wait.MoveNext()) yield return wait.Current;
            }
            finally
            {
                (wait as IDisposable)?.Dispose();
                storyWaitingForMapClick = false;
                Destroy(target);
            }
            resume(StoryNext(node, "Exit"));
        }
    }
}
