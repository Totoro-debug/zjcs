using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;

namespace Zjcs.Official.MapCharacterEquipment
{
using Object = UnityEngine.Object;
using UnityEngine;

public class EquipPart : MonoBehaviour
{
	public PlayerViewPart ViewPart;

	protected MyEquipAgent myEquipAgent;

	public virtual void Wear(MyEquipAgent equipAgent)
	{
		myEquipAgent = equipAgent;
	}

	public virtual void Takeoff()
	{
	}

	public virtual void Attach()
	{
	}

	public virtual void Detach()
	{
	}
}
}
