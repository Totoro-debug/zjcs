using System;
using UnityEngine;
namespace Zjcs.Presentation.Combat
{
    [Serializable]
    public sealed class OfficialBattleNativeSpeedLayout
    {
        public string SlotPath;
        public string SlotGridJson;
        public Vector3 RotationSpeed;
        public float MaxSpeed;
        public string MemberErrorText;
        public static OfficialBattleNativeSpeedLayout Load()
        {
            var asset=Resources.Load<TextAsset>("Combat/Speed/native-mount");
            var value=asset==null?null:JsonUtility.FromJson<OfficialBattleNativeSpeedLayout>(asset.text);
            if(value==null || string.IsNullOrEmpty(value.SlotPath) || string.IsNullOrEmpty(value.SlotGridJson) || value.MaxSpeed<=0 || string.IsNullOrEmpty(value.MemberErrorText))
                throw new InvalidOperationException("The original native speed mount bindings are unavailable.");
            return value;
        }
    }
}
