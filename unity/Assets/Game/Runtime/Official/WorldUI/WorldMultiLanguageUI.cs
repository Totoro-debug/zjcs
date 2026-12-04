namespace Zjcs.Official.WorldUI
{
using Object = UnityEngine.Object;
using LanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;
using UnityEngine;

[ExecuteAlways]
public class WorldMultiLanguageUI : MonoBehaviour
{
	protected IWorldLanguageUIRegistry mMultiLanguageUIService { get; set; }

	protected IWorldLanguageTypeService mLanguageTypeService { get; set; }


        protected IWorldLanguageGraphicResources ResourceLoader { get; private set; }
        public void Configure(IWorldLanguageUIRegistry registry, IWorldLanguageTypeService language,
            IWorldLanguageGraphicResources resources)
        {
            mMultiLanguageUIService = registry ?? throw new System.ArgumentNullException(nameof(registry));
            mLanguageTypeService = language ?? throw new System.ArgumentNullException(nameof(language));
            ResourceLoader = resources ?? throw new System.ArgumentNullException(nameof(resources));
        }

	protected virtual void Awake()
	{
		mMultiLanguageUIService.RegisterMultiLanguageUI(this);
	}

	protected virtual void Start()
	{
		Refresh(mLanguageTypeService.CurrentLanguage);
	}

	protected virtual void OnDestroy()
	{
		mMultiLanguageUIService?.UnregisterMultiLanguageUI(this);
	}

	public virtual void Refresh(LanguageType languageType)
	{
	}
}

}
