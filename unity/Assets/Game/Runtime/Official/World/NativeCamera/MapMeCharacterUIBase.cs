using UIBase = Zjcs.Official.World.NativeMap13Labels.UIBase;
using System;
namespace Zjcs.Official.World.NativeCamera
{
public class MapMeCharacterUIBase : UIBase
{
	protected ICameraMapCharacter myMapController;
	public ICameraMapCharacters MapMyCharacterManager { get; set; }
	protected override void Start()
	{
		base.Start();
		if (MapMyCharacterManager.MyMeUiCharacter != null)
		{
			Instance_OnMeCharacterUpdated(null, MapMyCharacterManager.MyMeUiCharacter);
		}
		MapMyCharacterManager.OnMeMapControllerUpdated += new Action<ICameraMapCharacter, ICameraMapCharacter>(Instance_OnMeCharacterUpdated);
	}
	protected override void OnDestroy()
	{
		MapMyCharacterManager.OnMeMapControllerUpdated -= new Action<ICameraMapCharacter, ICameraMapCharacter>(Instance_OnMeCharacterUpdated);
		base.OnDestroy();
	}
	private void Instance_OnMeCharacterUpdated(ICameraMapCharacter preCtrl, ICameraMapCharacter curCtrl)
	{
		if (MapMyCharacterManager.MyMeUiCharacter == null)
		{
			ResetInitState();
			return;
		}
		InitWrapper(() =>
		{
			myMapController = MapMyCharacterManager.MyMeUiCharacter;
			InitSub();
		});
	}
	protected virtual void InitSub()
	{
	}
}
}
