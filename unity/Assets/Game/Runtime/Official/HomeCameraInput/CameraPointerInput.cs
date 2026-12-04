using System;
using UnityEngine;
using UnityEngine.EventSystems;
namespace Zjcs.Official.HomeCamera
{
    // The local host supplies process-local input in tests; default delegates
    // read Unity's own input state in the Windows player.
    public static class CameraPointerInput
    {
        public static Func<int, bool> MouseButtonDown = Input.GetMouseButtonDown;
        public static Func<int, bool> MouseButtonUp = Input.GetMouseButtonUp;
        public static Func<int, bool> MouseButton = Input.GetMouseButton;
        public static Func<Vector3> Position = () => Input.mousePosition;
        public static Func<int> Touches = () => Input.touchCount;
        public static Func<int, Touch> Touch = Input.GetTouch;
        public static bool GetMouseButtonDown(int button) => MouseButtonDown(button);
        public static bool GetMouseButtonUp(int button) => MouseButtonUp(button);
        public static bool GetMouseButton(int button) => MouseButton(button);
        public static Vector3 MousePosition => Position();
        public static int TouchCount => Touches();
        public static Touch GetTouch(int index) => Touch(index);
    }
    public interface IEventSystemManager
    {
        bool EventSystemValid { get; }
        bool TryGetFirstRaycastResult(Vector2 screenPos, out RaycastResult result);
    }
    internal static class CameraInputVectorCast
    {
        public static Vector3 Convert(Vector2 value) => value;
        public static Vector2 Convert(Vector3 value) => value;
    }
}
