// Original framework toggle animation; shared status lifecycle unchanged.
using UnityEngine;
using Object = UnityEngine.Object;
namespace Zjcs.Official.SkillsUI
{

public class UIToggleAnimator : UIToggleStatusBase
{
	public GameObject Target;

	public string ToggleOn = "ToggleOn";

	public string ToggleOff = "ToggleOff";

	public override void PlayEffect(bool value, bool instant = false)
	{
		if (!((Object)(object)Target == (Object)null))
		{
			Animator component = Target.GetComponent<Animator>();
			((Component)component).GetComponent<Animator>().SetBool(ToggleOn, value);
			((Component)component).GetComponent<Animator>().SetBool(ToggleOff, !value);
			if (instant)
			{
				string text = (value ? ToggleOn : ToggleOff);
				component.Play(text, 0, 1f);
			}
		}
	}
}

}
