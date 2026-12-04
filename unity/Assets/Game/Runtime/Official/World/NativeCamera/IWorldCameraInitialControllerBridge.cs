namespace Zjcs.Official.World.NativeCamera
{
public interface IWorldCameraInitialControllerBridge
{
	WorldCameraInitialControllerType InitialControllerType { get; }
	bool TryPrepareInitialController(CameraControlBrain controlBrain);
}
}
