using System;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeTutorialHost
    {
        private bool nativeCompleted;
        private string nativeFailure;

        private HomeTutorialHostResult BeginNativeNode(out string reason)
        {
            nativeCompleted = false;
            nativeFailure = null;
            string startedReceipt = receipt;
            try
            {
                runtime.BeginInitialTutorialNode(guide, node, option =>
                {
                    if (disposed || receipt != startedReceipt) return;
                    if (node.type == "OptionDialogNode" && (!option.HasValue || RecordOptionSelection == null
                        || !RecordOptionSelection(guide, node, receipt, option.Value)))
                    {
                        nativeFailure = "The original dialogue choice could not be saved.";
                        return;
                    }
                    nativeCompleted = true;
                }, failure =>
                {
                    if (!disposed && receipt == startedReceipt) nativeFailure = failure;
                });
            }
            catch (Exception error) { nativeFailure = error.Message; }
            return PollNativeNode(out reason);
        }

        private HomeTutorialHostResult PollNativeNode(out string reason)
        {
            reason = nativeFailure;
            if (nativeFailure != null) return HomeTutorialHostResult.Unsupported;
            return nativeCompleted ? HomeTutorialHostResult.Succeeded : HomeTutorialHostResult.Pending;
        }
    }
}
