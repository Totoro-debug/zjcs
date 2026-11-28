namespace Zjcs.Official.WorldUI
{
using MultiLanguageText = WorldMultiLanguageText;
using UnityEngine;

public abstract class FightStatusItemBase : MonoBehaviour
{
	protected WorldStatusDisposableBag mDisposableBag;

	protected IWorldStatusResourceLoader ResourceLoader { get; private set; }

	public void BindResources(IWorldStatusResourceLoader resources)
	{
		ResourceLoader = resources ?? throw new System.ArgumentNullException(nameof(resources));
	}


	private void OnEnable()
	{
		mDisposableBag = default;
	}

	private void OnDisable()
	{
		mDisposableBag.Dispose();
	}

	public abstract void Show(Sprite iconSprite, Sprite bgSprite, int count);

	public abstract void Show(string icon, string iconBg, int count);

	public abstract void UpdateCount(int count);

	protected static string GetCountText(int count)
	{
		string result = string.Empty;
		if (count > 0)
		{
			result = count.ToString();
		}
		return result;
	}
}

}
