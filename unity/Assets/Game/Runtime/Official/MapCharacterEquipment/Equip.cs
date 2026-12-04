using Object = UnityEngine.Object;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;

namespace Zjcs.Official.MapCharacterEquipment
{
using Object = UnityEngine.Object;
using System.Collections.Generic;
using UnityEngine;

public class Equip : MonoBehaviour
{
	public List<EquipPart> PartList;

	public List<EquipPart> Attach(MyEquipAgent equipAgent, PlayerViewPart viewPart = PlayerViewPart.None)
	{
		List<EquipPart> list = new List<EquipPart>();
		foreach (EquipPart part in PartList)
		{
			if (viewPart == PlayerViewPart.None || part.ViewPart == viewPart)
			{
				((Component)part).gameObject.SetActive(true);
				part.Wear(equipAgent);
				list.Add(part);
			}
		}
		return list;
	}
}
}
