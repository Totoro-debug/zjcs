using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;

namespace Zjcs.Official.MapCharacterEquipment
{
using Object = UnityEngine.Object;
using System;
using UnityEngine;

public class EquipPartCombine : EquipPart
{
	public SkinnedMeshRenderer myRenderer;

	public override void Wear(MyEquipAgent equipAgent)
	{
		base.Wear(equipAgent);
		((Component)this).transform.SetParent(((Component)equipAgent).transform, false);
	}

	public override void Takeoff()
	{
		Object.Destroy((Object)(object)((Component)this).gameObject);
	}

	public override void Attach()
	{
		throw new Exception("EquipPartCombine Detach not implemented");
	}

	public override void Detach()
	{
		throw new Exception("EquipPartCombine Detach not implemented");
	}
}
}
