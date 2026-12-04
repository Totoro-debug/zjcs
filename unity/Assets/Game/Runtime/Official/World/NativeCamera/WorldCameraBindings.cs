using System;
using UnityEngine;

namespace Zjcs.Official.World.NativeCamera
{
    // Actual map/player owners supply the consumed original controller surfaces.
    public interface ICameraMapCharacter
    {
        GameObject GameObject { get; }
        bool IsTeamMember { get; }
    }
    public interface ICameraMapCharacters
    {
        ICameraMapCharacter MyMeUiCharacter { get; }
        event Action<ICameraMapCharacter, ICameraMapCharacter> OnMeMapControllerUpdated;
    }
    public interface IWorldCameraPlayer
    {
        WorldCameraMode WorldCameraMode { get; }
        event Action<WorldCameraMode> OnWorldCameraModeChange;
    }
    public interface IWorldCameraRootManager : IMapRootManagerProxy
    {
        void SetCameraControlBrain(CameraControlBrain brain);
    }
}
