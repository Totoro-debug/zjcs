using Zjcs.Official.World.NativeLabelUI.Framework;
namespace Zjcs.Official.ItemMergeUI {

public class RightSubstringArg : ArgBase
{
	private CultureTextArg mInner;

	public int Count { get; }

	public RightSubstringArg(string key, int count)
	{
		Count = count;
		mInner = new CultureTextArg(key);
	}

	public override string ToString()
	{
		string text = mInner.ToString();
		if (text.Length <= Count)
		{
			return text;
		}
		return text.Substring(text.Length - Count);
	}
}

}
