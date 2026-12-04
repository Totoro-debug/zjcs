using UnityEngine;
using Zjcs.Official.StorySourceFade;
public sealed class SkeletonRendererFade : CustomRendererFade
{
    [SerializeField] private Component skeletonRenderer;
    private float alpha;
    public override void SetAlpha(float value) { alpha = value; gameObject.SetActive(alpha > 0f); }
    public void SetSkeletonRenderer(Component value) { skeletonRenderer = value; SetAlpha(alpha); }
}
