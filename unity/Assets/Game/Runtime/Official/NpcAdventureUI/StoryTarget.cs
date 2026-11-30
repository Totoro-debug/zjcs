namespace Zjcs.Official.NpcAdventureUI
{
using UnityEngine;

public class StoryTarget : MonoBehaviour
{
	[SerializeField]
	private GameObject mTarget;

	public GameObject GetTarget()
	{
		return mTarget;
	}
}

}
