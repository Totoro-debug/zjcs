using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;

namespace Zjcs.Official.MapCharacterEquipment
{
using Object = UnityEngine.Object;
using UnityEngine;

public class EquipPartAttach : EquipPart
{
	public string myAttachBone;

	public Vector3 myOffset;

	public Vector3 myRotation;

	public override void Wear(MyEquipAgent equipAgent)
	{
		base.Wear(equipAgent);
		Transform bone = equipAgent.myAttachAgent.GetBone(myAttachBone);
		if ((Object)(object)bone == (Object)null)
		{
			UnityEngine.Debug.LogError("Official playable diagnostic");
		}
		else
		{
			((Component)this).transform.SetParent(bone);
			((Component)this).transform.localPosition = myOffset;
			((Component)this).transform.localRotation = Quaternion.Euler(myRotation);
			((Component)this).transform.localScale = Vector3.one;
		}
	}

	public override void Takeoff()
	{
		Object.Destroy((Object)(object)((Component)this).gameObject);
	}

	public override void Attach()
	{
		Transform bone = myEquipAgent.myAttachAgent.GetBone(myAttachBone);
		if (!((Object)(object)bone == (Object)null))
		{
			((Component)this).transform.SetParent(bone);
			((Component)this).transform.localPosition = myOffset;
			((Component)this).transform.localRotation = Quaternion.Euler(myRotation);
			((Component)this).transform.localScale = Vector3.one;
		}
	}

	public override void Detach()
	{
		((Component)this).transform.SetParent((Transform)null, true);
	}
}
}
