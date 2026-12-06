// Current original implementation; service injection and the shared fade boundary are explicit.
using Object = UnityEngine.Object;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.StoryAnimation;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.BattleMaterialPlayables;
using Zjcs.Official.EntityMapViews;
using UnityEngine;

namespace Zjcs.Official.MapMonsterLoading
{
public interface IMapMonsterLoadHandler
{
	GameObject BorrowMonster(int monsterId, Transform slot, bool autoActive);

	void ReturnMonster(int monsterId, GameObject go);

	GameObject BorrowShadow(GameObject prefab, Transform slot, bool autoActive);

	void ReturnShadow(GameObject prefab, GameObject go);
}

}
