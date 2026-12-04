using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.EntityLifecycle;
public sealed class FollowPlayerWeapon : PlayerWeapon
{
    public MyTransform FollowTarget;
    public SkeletonRendererFade SkeletonRendererFade;
    public float Duration = .5f;
    private Vector3 left, right, from, to; private float timer, moveDuration; private bool moving, initialized;
    private void Awake()
    {
        if (!FollowTarget) return;
        FollowTarget.OnScaleUpdated += OnScale;
        right = transform.localPosition; left = new Vector3(-right.x, right.y, right.z); initialized = mProfession != 0; OnScale(FollowTarget);
    }
    protected override void OnDestroy() { if (FollowTarget) FollowTarget.OnScaleUpdated -= OnScale; base.OnDestroy(); }
    public override void RefreshAppearance(Sex sex, int profession, AppearanceRuntimeData data)
    { base.RefreshAppearance(sex, profession, data); initialized = true; OnScale(FollowTarget); }
    private void OnScale(MyTransform source)
    {
        if (!initialized || !source) return;
        bool rightSide = source.Scale.x > 0f; var scale = transform.localScale; scale.x = Mathf.Abs(scale.x) * (rightSide ? 1f : -1f); transform.localScale = scale;
        from = left; to = right; moveDuration = timer = (transform.localPosition.x - right.x) / (left.x * 2f) * Duration; moving = true;
    }
    private void Update()
    { if (!moving) return; timer -= Time.deltaTime; transform.localPosition = Vector3.Lerp(from, to, 1f - timer / moveDuration); if (timer <= 0f) { transform.localPosition = to; moving = false; } }
}
