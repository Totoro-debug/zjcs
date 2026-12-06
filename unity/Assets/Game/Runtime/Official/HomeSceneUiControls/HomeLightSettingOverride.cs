// Selected official outdoor light override; see its source receipt.
using System;
using System.Reflection;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Zjcs.Official.HomeSceneUiControls
{
[ExecuteInEditMode]
public class HomeLightSettingOverride : MonoBehaviour
{
    public IHomeRendererLightingSettings Settings { get; set; } = HomeRendererLightingSettings.Current;

	private float mLastShadowlessLightTextureScale;

	public float ShadowlessLightTextureScale = 0.3f;

	private bool mIsFeatureSupported;

	private void Awake()
	{
		mIsFeatureSupported = Settings.IsSupported;
	}

	private void OnEnable()
	{
		if (mIsFeatureSupported)
		{
			Activate();
		}
	}

	private void OnDisable()
	{
		if (mIsFeatureSupported)
		{
			Deactivate();
		}
	}

	private void Activate()
	{
		mLastShadowlessLightTextureScale = Settings.ShadowlessLightTextureScale;
		Settings.ShadowlessLightTextureScale = ShadowlessLightTextureScale;
	}

	private void Deactivate()
	{
		Settings.ShadowlessLightTextureScale = mLastShadowlessLightTextureScale;
	}
}

public interface IHomeRendererLightingSettings
{
    bool IsSupported { get; }
    float ShadowlessLightTextureScale { get; set; }
}

// The original component checks this optional URP extension before using it.
// Keep that compatibility branch when the local pipeline lacks the extension.
internal sealed class HomeRendererLightingSettings : IHomeRendererLightingSettings
{
    public static readonly IHomeRendererLightingSettings Current = new HomeRendererLightingSettings();
    readonly Type type = typeof(Light2D).Assembly.GetType("UnityEngine.Rendering.Universal.RendererLightingSettings");
    const string Member = "shadowlessLightTextureScale";
    const BindingFlags Flags = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.FlattenHierarchy;
    public bool IsSupported => type != null;
    public float ShadowlessLightTextureScale
    {
        get {
            var field = type?.GetField(Member, Flags);
            if (field != null) return (float)field.GetValue(null);
            var property = type?.GetProperty(Member, Flags);
            if (property != null) return (float)property.GetValue(null);
            throw new MissingMemberException(type?.FullName, Member);
        }
        set {
            var field = type?.GetField(Member, Flags);
            if (field != null) { field.SetValue(null, value); return; }
            var property = type?.GetProperty(Member, Flags);
            if (property != null) { property.SetValue(null, value); return; }
            throw new MissingMemberException(type?.FullName, Member);
        }
    }
}
}
