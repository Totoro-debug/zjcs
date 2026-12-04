using InputOperationLayer = Zjcs.Official.HomeCamera.InputOperationLayer;
using System.Collections.Generic;
namespace Zjcs.Official.World.NativeCamera
{
public class StoryPlayEnvClickBlock : StoryPlayEnvBase<bool>
{
	public Dictionary<InputOperationLayer, long> InputBlockRequestDict = new Dictionary<InputOperationLayer, long>();
	public Zjcs.Official.HomeCamera.InputOperationModule InputOperationModule { get; set; }
	public override void Apply(bool param)
	{
		if (param)
		{
			BlockClick();
		}
		else
		{
			EnableClick();
		}
	}
	public override void Reset()
	{
		base.Reset();
		EnableClick();
	}
	private void BlockClick()
	{
		InputOperationLayer inputOperationLayer = InputOperationLayer.GameObjectInput;
		if (!InputBlockRequestDict.ContainsKey(inputOperationLayer))
		{
			long value = InputOperationModule.Block(inputOperationLayer);
			InputBlockRequestDict.Add(inputOperationLayer, value);
		}
	}
	private void EnableClick()
	{
		InputOperationLayer key = InputOperationLayer.GameObjectInput;
		if (InputBlockRequestDict.TryGetValue(key, out var value))
		{
			InputOperationModule.Unblock(value);
			InputBlockRequestDict.Remove(key);
		}
	}
	public override bool IsOverwrite(bool oldParam, bool newParam)
	{
		return false;
	}
}
}
