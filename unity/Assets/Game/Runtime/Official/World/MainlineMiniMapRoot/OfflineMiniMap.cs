// Complete selected original coordinator with an injected local-data request port.
namespace Zjcs.Official.World.Map13MiniMap
{
using Zjcs.Official.World.NativeLabelUI;
using UnityEngine;

public class OfflineMiniMap : MiniMapManagerBase
{
	public IMiniMapOfflineDataSource DataSource { get; set; }

	public OfflineMiniMapMaskManager OfflineMiniMapMask;

	public OfflineMiniMapMarkManager OfflineMiniMapEntity;

	[Header("True为得到数据时展示的内容")]
	public StateSwitcher<bool> HaveDataShow;

	private MiniMapOfflineDataRequest currentRequest;

	protected override void OnEnableAndInited()
	{
		base.OnEnableAndInited();
		if (!MapActived && MiniMap.MapClassId > 0)
		{
			HaveDataShow.SetState(state: false);
			currentRequest = DataSource.Request(MiniMap.MapClassId);
			currentRequest.OnComplete += GetOfflineMiniMapData_OnComplete;
		}
	}

	protected override void OnDisableAndInited()
	{
		ReleaseRequest();
		base.OnDisableAndInited();
	}

	protected override void OnDestroy()
	{
		ReleaseRequest();
		base.OnDestroy();
	}

	private void GetOfflineMiniMapData_OnComplete(PlayerOfflineMiniMapDataResponse resp, int errCode)
	{
		if (resp == null || errCode != 0 || resp.MapClassId != MiniMap.MapClassId)
			return;

		ReleaseRequest();
		HaveDataShow.SetState(state: true);
		OfflineMiniMapMask.Init(resp.MapClassId, resp);
		OfflineMiniMapEntity.Init(resp.MapClassId, resp);
	}

	private void ReleaseRequest()
	{
		if (currentRequest == null) return;
		currentRequest.OnComplete -= GetOfflineMiniMapData_OnComplete;
		currentRequest = null;
	}
}

}
