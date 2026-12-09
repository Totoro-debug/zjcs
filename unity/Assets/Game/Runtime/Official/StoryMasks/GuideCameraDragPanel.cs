using UIBase = Zjcs.Official.ProfessionUI.UIBase;
using IInputOperationModule = Zjcs.Official.HomeCamera.InputOperationModule;
using InputOperationLayer = Zjcs.Official.HomeCamera.InputOperationLayer;
namespace Zjcs.Official.StoryMasks
{

using UnityEngine;


public enum GuideDragDirection { None, Up, Down, Right, Left }
public class GuideCameraDragPanel : UIBase
{
	[SerializeField]
	private RectTransform mUpTransform;

	[SerializeField]
	private RectTransform mDownTransform;

	[SerializeField]
	private RectTransform mRightTransform;

	[SerializeField]
	private RectTransform mLeftTransform;

	private GuideDragDirection mDirection = GuideDragDirection.Right;

	private long mBlockId;


	public IInputOperationModule InputOperationModule { get; set; }

	public void Init(GuideDragDirection dir)
	{
		InitWrapper(() =>
		{
			mDirection = dir;
		});
	}

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		mBlockId = InputOperationModule.Block(InputOperationLayer.GameObjectInput);
	}

	protected override void OnDisableAndInited()
	{
		InputOperationModule.Unblock(mBlockId);
		base.OnDisableAndInited();
	}

	public (RectTransform start, RectTransform end) GetStartAndEndPos()
	{
		return mDirection switch
		{
			GuideDragDirection.Up => (start: mDownTransform, end: mUpTransform),
			GuideDragDirection.Down => (start: mUpTransform, end: mDownTransform),
			GuideDragDirection.Right => (start: mLeftTransform, end: mRightTransform),
			GuideDragDirection.Left => (start: mRightTransform, end: mLeftTransform),
			_ => (start: mRightTransform, end: mLeftTransform),
		};
	}
}

}
