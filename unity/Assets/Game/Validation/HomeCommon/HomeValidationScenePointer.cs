using System;
using UnityEngine;
using Zjcs.Official.HomeSceneInput;

namespace Zjcs.Validation.HomeCommon
{
    // Drive the production scene input inside the validation process only.
    public sealed class HomeValidationScenePointer : IHomeSceneClickPointer
    {
        public bool LeftDown { get; private set; }
        public bool LeftUp { get; private set; }
        public Vector2 Position { get; private set; }
        public int Width => Screen.width;
        public int Height => Screen.height;

        public void ClickWorldPoint(Camera camera, Vector3 point, Action tick, Action lateTick)
        {
            if (!camera || tick == null || lateTick == null) throw new ArgumentNullException();
            Position = camera.WorldToScreenPoint(point);
            Physics.SyncTransforms();
            try {
                LeftDown = true; tick();
                LeftDown = false; lateTick();
                LeftUp = true; tick();
            }
            finally { LeftDown = LeftUp = false; lateTick(); }
        }
    }
}
