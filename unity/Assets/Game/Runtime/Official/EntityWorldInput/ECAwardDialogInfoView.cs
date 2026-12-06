// Migrated current application source; see map-gathering-native-source-manifest.json.
using System;
using UnityEngine;
using Zjcs.Official.EntityViews;

namespace Zjcs.Official.EntityWorldInput
{
    public interface IMyStageResultAward
    {
        AwardDialogType DialogType { get; }
        float DelayTime { get; }
    }

    [Serializable]
    public class ECAwardDialogInfoView : ECViewBase, IMyStageResultAward
    {
        public AwardDialogType ShowDialogType;
        [SerializeField] private float mShowDelayTime;
        public AwardDialogType DialogType => ShowDialogType;
        public float DelayTime => mShowDelayTime;
    }
}
