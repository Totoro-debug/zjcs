using System;
using UnityEngine;
using Zjcs.Official.StoryMasks;
using Zjcs.Official.WorldUI;
using Input = Zjcs.Official.HomeCamera;

namespace Zjcs.Presentation.World
{
    // Scene transport for GuideDragCameraNode/DragGuideNode. The indicator and
    // panel are complete original prefabs with their original components.
    internal sealed class StoryCameraDragSession : IDisposable
    {
        private readonly Input.InputOperationModule input;
        private readonly float minimumDistance;
        private GameObject panelObject, indicatorObject;
        private GuideCameraDragPanel panel;
        private DragGuide indicator;
        private WorldPopupWindow popup;
        private bool moved, listening, disposed;
        public bool Completed { get; private set; }
        public bool PanelReady => popup && popup.State == WorldPopupWindow.EState.Show;

        public StoryCameraDragSession(Transform parent, Input.InputOperationModule input,
            GuideDragDirection direction, float minimumDistance)
        {
            this.input = input ?? throw new ArgumentNullException(nameof(input));
            this.minimumDistance = minimumDistance;
            GameObject staging = null;
            try
            {
                staging = new GameObject("StoryCameraDragBinding");
                staging.transform.SetParent(parent, false);
                staging.SetActive(false);
                var panelPrefab = Resources.Load<GameObject>("StoryUI/CameraDrag/GuideCameraDragPanel");
                var indicatorPrefab = Resources.Load<GameObject>("StoryUI/CameraDrag/DragGuide");
                if (!panelPrefab || !indicatorPrefab)
                    throw new InvalidOperationException("Original camera drag guide assets are missing.");
                panelObject = UnityEngine.Object.Instantiate(panelPrefab, staging.transform, false);
                panel = panelObject.GetComponent<GuideCameraDragPanel>();
                popup = panelObject.GetComponent<WorldPopupWindow>();
                if (!panel || !popup) throw new InvalidOperationException("Original drag guide panel is unbound.");
                panel.InputOperationModule = input;
                panel.Init(direction);
                panelObject.transform.SetParent(parent, false);
                panelObject.SetActive(true);
                popup.Show();
                indicatorObject = UnityEngine.Object.Instantiate(indicatorPrefab, parent, false);
                indicator = indicatorObject.GetComponent<DragGuide>();
                if (!indicator) throw new InvalidOperationException("Original drag indicator is unbound.");
                indicator.Inactive();
            }
            catch { Dispose(); throw; }
            finally { if (staging) UnityEngine.Object.Destroy(staging); }
        }

        public void BeginGuide(Action resetMask)
        {
            if (disposed || listening) throw new InvalidOperationException("Start the camera drag guide once.");
            input.HookOnInput<Input.OnGlobalDragBeginResult>(OnBegin);
            input.HookOnInput<Input.OnGlobalDragResult>(OnDrag);
            input.HookOnInput<Input.OnGlobalDragEndResult>(OnEnd);
            listening = true;
            resetMask();
            var (start, end) = panel.GetStartAndEndPos();
            indicator.Active(start, StoryRegisterKeyType.UI, end, StoryRegisterKeyType.UI, false, false);
        }

        private void OnBegin(Input.OnGlobalDragBeginResult result) => indicator.Stop();
        private void OnDrag(Input.OnGlobalDragResult result) =>
            moved = minimumDistance <= Vector2.Distance(result.BeginScreenPos, result.DraggingScreenPos);
        private void OnEnd(Input.OnGlobalDragEndResult result)
        {
            if (moved) Completed = true;
            else indicator.Restart();
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (listening)
            {
                input.UnhookOnInput<Input.OnGlobalDragBeginResult>(OnBegin);
                input.UnhookOnInput<Input.OnGlobalDragResult>(OnDrag);
                input.UnhookOnInput<Input.OnGlobalDragEndResult>(OnEnd);
            }
            moved = false;
            if (indicator) indicator.Inactive();
            if (indicatorObject) UnityEngine.Object.Destroy(indicatorObject);
            GameObject closingPanel = panelObject;
            if (popup && popup.isActiveAndEnabled)
                popup.Hide(() => { if (closingPanel) UnityEngine.Object.Destroy(closingPanel); });
            else if (closingPanel) UnityEngine.Object.Destroy(closingPanel);
        }
    }
}
