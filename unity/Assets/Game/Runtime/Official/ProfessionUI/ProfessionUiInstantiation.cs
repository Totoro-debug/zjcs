using UnityEngine;

namespace Zjcs.Official.ProfessionUI
{
    // Official UIUtils.ResetUI, shared by hosts that bind dependencies before activation.
    public static class ProfessionUiInstantiation
    {
        public static void ResetUI(GameObject go, EUIInstantiateFlag flag = EUIInstantiateFlag.All)
        {
            Transform transform = go.transform;
            if ((flag & EUIInstantiateFlag.Position) != 0) transform.localPosition = Vector3.zero;
            if ((flag & EUIInstantiateFlag.Rotation) != 0) transform.localRotation = Quaternion.identity;
            if ((flag & EUIInstantiateFlag.Scale) != 0) transform.localScale = Vector3.one;
            if ((flag & EUIInstantiateFlag.AutoActive) != 0) go.SetActive(true);
        }
    }
}
