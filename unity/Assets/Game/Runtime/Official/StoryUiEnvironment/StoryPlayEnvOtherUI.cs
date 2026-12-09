// Current official reference bookkeeping. The active scene supplies its UI roots.
using System.Collections.Generic;

namespace Zjcs.Official.StoryUiEnvironment
{
    public struct StoryPlayEnvOtherUIParam
    {
        public bool IsShow;
        public object RefSource;
    }
    public sealed class StoryPlayEnvOtherUI
    {
        private readonly HashSet<object> mRefSources = new HashSet<object>();
        public IStoryUiEnvironmentRoot UIRootManager { get; set; }
        public void Apply(StoryPlayEnvOtherUIParam param)
        {
            if (param.IsShow)
            {
                mRefSources.Remove(param.RefSource);
                ShowOtherUI(param.RefSource);
            }
            else
            {
                mRefSources.Add(param.RefSource);
                HideOtherUI(param.RefSource);
            }
        }
        public void Reset()
        {
            foreach (object source in mRefSources) ShowOtherUI(source);
            mRefSources.Clear();
        }
        public void ShowOtherUI(object graph) => UIRootManager.SetOtherUIVisible(graph, true);
        public void HideOtherUI(object graph) => UIRootManager.SetOtherUIVisible(graph, false);
        public bool IsOverwrite(StoryPlayEnvOtherUIParam oldParam, StoryPlayEnvOtherUIParam newParam) => false;
    }
}
