// Selected original decoration icon; namespace wrapper only.
namespace Zjcs.Official.ProfessionUI
{
using UnityEngine;

public class ItemIconHomeSkin : ItemIcon
{
	[SerializeField]
	private GameObject mSelectedObj;

	public override void Clear()
	{
		base.Clear();
		mSelectedObj.SetActive(false);
	}

	public void SetSelectStatus(bool isSelect)
	{
		mSelectedObj.SetActive(isSelect);
	}

	public void SetEquipStatus(bool isEquip)
	{
		SetAttachment(ItemIconAttachmentType.WearingHomeSkin, isEquip);
	}

	public bool IsSelected()
	{
		return mSelectedObj.activeSelf;
	}
}

}
