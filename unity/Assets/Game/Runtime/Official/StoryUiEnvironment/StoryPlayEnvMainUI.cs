// Current official control flow; logging, environment base and DI are host bindings.
using System.Collections.Generic;

namespace Zjcs.Official.StoryUiEnvironment
{
    public struct StoryPlayMainUIEnvParam
    {
        public int NodeId;
        public bool IsHide;
        public bool IsForce;
    }

    public interface IStoryUiEnvironmentRoot
    {
        void SetActiveUIVisible(object reference, bool visible);
        void SetOtherUIVisible(object reference, bool visible);
    }

    public sealed class StoryPlayEnvMainUI
    {
        private static readonly string sForceLockKey = "StoryPlayEnvMainUI";
        private readonly HashSet<int> mHideAllUiReference = new HashSet<int>();
        private bool mAllUiMainLock;
        public IStoryUiEnvironmentRoot UIRootManager { get; set; }

        public void Apply(StoryPlayMainUIEnvParam param)
        {
            if (param.IsForce)
            {
                mAllUiMainLock = param.IsHide;
                mHideAllUiReference.Clear();
                UpdateMainUIState();
            }
            else if (param.IsHide) HideAllUI(param.NodeId);
            else ShowMainUI(param.NodeId);
        }
        public void Reset()
        {
            CleanUIStateSetting();
            UpdateMainUIState();
        }
        public void ShowMainUI(int nodeId)
        {
            if (mHideAllUiReference.Remove(nodeId)) UpdateMainUIState();
        }
        public void HideAllUI(int nodeId)
        {
            if (mHideAllUiReference.Add(nodeId)) UpdateMainUIState();
        }
        public void CleanUIStateSetting()
        {
            mHideAllUiReference.Clear();
            mAllUiMainLock = false;
        }
        private void UpdateMainUIState()
        {
            bool flag = mHideAllUiReference.Count > 0;
            UIRootManager.SetActiveUIVisible(sForceLockKey, !flag && !mAllUiMainLock);
        }
        public bool IsOverwrite(StoryPlayMainUIEnvParam oldParam, StoryPlayMainUIEnvParam newParam) => false;
    }
}
