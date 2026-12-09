using System;
using System.Collections;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Official.WindowOperations;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class NativeStoryWindowFields
        {
            public StoryWindowPrefabFields WindowPrefab, ExcludeWindowPrefab;
            public int Instant, LifeType;
        }
        private void StartNativeStoryWindowOpen(Map10RuntimeStoryNode node)
            => StartStoryWait(ContinueStoryAfterUi(OpenNativeStoryWindow(node), node));
        private IEnumerator OpenNativeStoryWindow(Map10RuntimeStoryNode node)
        {
            var fields = JsonUtility.FromJson<NativeStoryWindowFields>(node.sourceJson);
            _ = StoryUi;
            storyMasks.Manager.Reset(); storyMasks.Manager.SetInvisibleMask(true);
            LastOpenedStoryWindowPath = fields.WindowPrefab.mWindowPath;
            var operation = hud.ui.NativeWindows.Open(fields.WindowPrefab.mWindowPath, null, null,
                fields.Instant != 0, (Zjcs.Official.WindowOperations.WindowLifeType)fields.LifeType);
            using var cancellation = new CancellationTokenSource();
            var task = operation.ToUniTask(cancellation.Token).Timeout(TimeSpan.FromSeconds(10),
                DelayType.DeltaTime, PlayerLoopTiming.LastPostLateUpdate);
            bool observed = false;
            try
            {
                while (task.Status == UniTaskStatus.Pending) yield return null;
                observed = true;
                task.GetAwaiter().GetResult();
            }
            finally
            {
                cancellation.Cancel();
                if (!observed) task.Forget(error => { if (!(error is OperationCanceledException)) Debug.LogException(error); });
            }
        }
        private GameObject dialoguePortraitOwner, optionDialoguePortraitOwner;
        private OfficialMap10DialoguePortraitView DialoguePortraitsFor(string panel)
        {
            var root = hud.ui.Find(panel, "/" + panel);
            if (panel == "TalkDialog")
            {
                if (!ReferenceEquals(dialoguePortraitOwner, root)) { dialoguePortraits?.Dispose(); dialoguePortraits = null; }
                dialoguePortraitOwner = root;
                return dialoguePortraits ??= new OfficialMap10DialoguePortraitView(hud.ui, panel, mapClassId);
            }
            if (!ReferenceEquals(optionDialoguePortraitOwner, root)) { optionDialoguePortraits?.Dispose(); optionDialoguePortraits = null; }
            optionDialoguePortraitOwner = root;
            return optionDialoguePortraits ??= new OfficialMap10DialoguePortraitView(hud.ui, panel, mapClassId);
        }
        private void OnNativeStoryWindowClosed(GameObject window)
        {
            if (ReferenceEquals(dialoguePortraitOwner, window))
            { dialoguePortraits?.Dispose(); dialoguePortraits = null; dialoguePortraitOwner = null; }
            if (ReferenceEquals(optionDialoguePortraitOwner, window))
            { optionDialoguePortraits?.Dispose(); optionDialoguePortraits = null; optionDialoguePortraitOwner = null; }
            if (dialogueTypeWriter && dialogueTypeWriter.transform.IsChildOf(window.transform))
            { dialogueTypeWriter.StopType(); dialogueTypeWriter = null; }
        }
        private bool QueueNativeDialogue(string panel, Action showing, bool hideMainUi = true)
        {
            if (mapClassId != 10 || hud.ui.IsNativePanelOpen(panel)) return false;
            dialogueContentSwitchWaiting = true;
            hud.ui.OpenNativeDialogue(panel, () =>
            {
                if (closed || !dialogueWaiting) return;
                if (dialogueTypeWriter) dialogueTypeWriter.StopType();
                dialogueTypeWriter = null;
                if (panel == "TalkDialog") { dialoguePortraits?.Dispose(); dialoguePortraits = null; }
                else { optionDialoguePortraits?.Dispose(); optionDialoguePortraits = null; }
                dialogueContentSwitchWaiting = false;
                try { showing(); }
                catch (Exception error) { HandleStoryError(error); }
            }, hideMainUi);
            return true;
        }
        private bool AreStoryWindowsClosed()
        {
            if (hud?.ui?.NativeWindows == null) return true;
            return StoryWindowWait.IsAllNoTipWinClosed(hud.ui.NativeWindows.State);
        }
        private IEnumerator WaitForNativeStoryWindows()
        {
            if (hud?.ui?.NativeWindows == null) yield break;
            _ = StoryUi;
            using var cancellation = new CancellationTokenSource();
            var task = StoryWindowWait.Wait(() => hud.ui.NativeWindows.State, storyMasks.Manager, cancellation.Token);
            bool observed = false;
            try
            {
                while (task.Status == UniTaskStatus.Pending) yield return null;
                observed = true;
                task.GetAwaiter().GetResult();
            }
            finally
            {
                cancellation.Cancel();
                if (!observed) task.Forget(error => { if (!(error is OperationCanceledException)) Debug.LogException(error); });
            }
        }
        private void StartStoryAllWindowsWait(Map10RuntimeStoryNode node)
            => StartStoryWait(ContinueStoryAfterUi(WaitForNativeStoryWindows(), node));
    }
}
