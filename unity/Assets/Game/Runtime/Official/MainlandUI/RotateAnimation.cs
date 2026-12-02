using UnityEngine;
using UnityEngine.Serialization;
namespace Zjcs.Official.MainlandUI
{
    public sealed class RotateAnimation : MonoBehaviour
    {
        [FormerlySerializedAs("mySpeeds"), SerializeField] private Vector3 mSpeeds = new Vector3(0, 100, 0);
        private void Update()
        { if (mSpeeds.x != 0 || mSpeeds.y != 0 || mSpeeds.z != 0) transform.Rotate(mSpeeds * Time.deltaTime, Space.World); }
        public void SetSpeeds(Vector3 speeds) => mSpeeds = speeds;
    }
}
