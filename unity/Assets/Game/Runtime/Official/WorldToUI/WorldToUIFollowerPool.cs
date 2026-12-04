// Complete current original implementation; see world-to-ui-followers receipt.
namespace Zjcs.Official.WorldToUI
{
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;
using UnityEngine;

public class WorldToUIFollowerPool : MonoBehaviour
{
	[SerializeField]
	private WorldToUIFollower mFollowerPrefab;

	private GameObjectPool<WorldToUIFollower> mFollowerPool;

	private void Awake()
	{
		mFollowerPool = new GameObjectPool<WorldToUIFollower>(((Component)this).transform, mFollowerPrefab);
	}

	public WorldToUIFollower BorrowFollower(Transform slot)
	{
		return mFollowerPool.Borrow(slot);
	}

	public void RecycleFollower(WorldToUIFollower follower)
	{
		mFollowerPool.Return(follower);
	}
}
}
