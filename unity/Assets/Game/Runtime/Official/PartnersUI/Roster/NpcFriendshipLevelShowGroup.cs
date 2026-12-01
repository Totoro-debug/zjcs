// Migrated fixed-source task dependency; reuse the existing partner friendship display.
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
namespace Zjcs.Official.PartnersUI
{
using UnityEngine;

public class NpcFriendshipLevelShowGroup : MonoBehaviour
{
	[SerializeField]
	private MonoDictionary<FriendshipShowStyle, NpcFriendshipLevelShow> mLevelShowDict;

	[SerializeField]
	private WorldStateSwitcher<FriendshipShowStyle> mLevelShowStates;

	public void Init(FriendshipShowStyle showStyle, int npcClassId, long npcFriendship, int npcFriendshipLevel, long addFriendship = 0L)
	{
		NpcFriendshipLevelShow npcFriendshipLevelShow = mLevelShowDict[showStyle];
		if ((UnityEngine.Object)(object)npcFriendshipLevelShow == (UnityEngine.Object)null)
		{
			Debug.LogError(string.Concat(new object[] { "NpcFriendshipLevelShowGroup Init Error: no level show item for style ", showStyle }));
		}
		else
		{
			mLevelShowStates.SetState(showStyle);
			npcFriendshipLevelShow.Init(npcClassId, npcFriendship, npcFriendshipLevel, addFriendship);
		}
	}
}
}
