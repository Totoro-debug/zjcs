using System;
using UnityEngine;

namespace Zjcs.Official.World.Map13MiniMap
{
using Object=UnityEngine.Object;
using Zjcs.Official.World.NativeMap13Labels;
[RequireComponent(typeof(MiniMapSizingContext))]
public class MiniMapKeepSizeHandler : MonoBehaviour, IFullScrMiniMapStateListener
{
	public GAction<MiniMapCameraController> OnCameraOrthographicSizeUpdate = new GAction<MiniMapCameraController>();

	public void OnShowFullScreenMiniMap(MiniMapCameraController cameraController)
	{
		cameraController.OnCameraOrthographicSizeUpdate = (Action<MiniMapCameraController>)Delegate.Combine(cameraController.OnCameraOrthographicSizeUpdate, new Action<MiniMapCameraController>(FireOnCameraOrthographicSizeUpdate));
		OnCameraOrthographicSizeUpdate?.Invoke(cameraController);
	}

	public void OnHideFullScreenMiniMap(MiniMapCameraController cameraController)
	{
		cameraController.OnCameraOrthographicSizeUpdate = (Action<MiniMapCameraController>)Delegate.Remove(cameraController.OnCameraOrthographicSizeUpdate, new Action<MiniMapCameraController>(FireOnCameraOrthographicSizeUpdate));
	}

	private void FireOnCameraOrthographicSizeUpdate(MiniMapCameraController cameraController)
	{
		OnCameraOrthographicSizeUpdate?.Invoke(cameraController);
	}

	public static float GetScale(MiniMapCameraController cameraController, float zoomThreshold, float zoomRate)
	{
		return GetScale(cameraController.MiniMapCamera.orthographicSize, cameraController.mySizeMin,
			cameraController.mySizeMax, zoomThreshold, zoomRate);
	}

	public static bool TryGetMarkScale(float size, float minSize, float maxSize, float zoomThreshold, out float scale)
	{
		float zoomRate = (size - minSize) / (maxSize - minSize);
		if (zoomThreshold > 0f && zoomRate > 0f && zoomRate <= 1f)
		{
			scale = GetScale(size, minSize, maxSize, zoomThreshold, zoomRate);
			return true;
		}
		scale = 1f;
		return false;
	}

	private static float GetScale(float size, float minSize, float maxSize, float zoomThreshold, float zoomRate)
	{
		if (zoomRate <= zoomThreshold)
		{
			return 1f;
		}
		float thresholdSize = minSize + (maxSize - minSize) * zoomThreshold;
		return 1f + (size - thresholdSize) / thresholdSize;
	}
}

}
