using System.Threading;
using Cysharp.Threading.Tasks;

namespace Zjcs.Official.World.Map13MiniMapWindows
{
    // Current WindowMask.Prepare awaits CompletedTask; attach callbacks are empty.
    public sealed class WindowMask : WindowMaskBase
    {
        protected override void OnAttachToWindow(PopupWindow target) { }
        protected override void OnUnattachToWindow(PopupWindow target) { }
        public override UniTask Prepare(PopupWindow window, bool reopenWindowInTop, CancellationToken token)
            => UniTask.CompletedTask;
    }
}
