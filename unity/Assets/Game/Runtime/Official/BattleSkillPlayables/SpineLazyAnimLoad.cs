using System;
using System.Reflection;
using Spine;
using Spine.Unity;
using UnityEngine;
using SpineAnimationSplitBinarySO = Zjcs.Official.ProfessionUI.SpineAnimationSplitBinarySO;
using Animation = Spine.Animation;

// Original 911 application branches. The local resource boundary supplies the
// original timelines already repacked into the shared native skeleton asset.
[ExecuteAlways, DisallowMultipleComponent, DefaultExecutionOrder(-300)]
public sealed class SpineLazyAnimLoad : MonoBehaviour
{
    public enum ELazyLoadSpineType { SkeletonGraphics = 1, SkeletonAnimation, SkeletonMecanim, None }
    [SerializeField] private ELazyLoadSpineType mLazyLoadSpineType = ELazyLoadSpineType.None;
    [SerializeField] private SpineAnimationSplitBinarySO mSplitBinarySo;
    private SkeletonAnimation mSkeletonAnimation;
    private SkeletonGraphic mSkeletonGraphic;
    private SkeletonMecanim mSkeletonMecanim;
    private bool mHasRegisterAnimationDelegate;
    private static readonly FieldInfo sFiAnimationName = typeof(SkeletonAnimation).GetField("_animationName", BindingFlags.Instance | BindingFlags.NonPublic);

    public interface IAnimationResources
    {
        bool TryLoad(ISkeletonComponent skeleton, string name, SpineAnimationSplitBinarySO split, out Animation animation);
    }
    public sealed class PackedAnimationResources : IAnimationResources
    {
        public static readonly PackedAnimationResources Instance = new PackedAnimationResources();
        public bool TryLoad(ISkeletonComponent skeleton, string name, SpineAnimationSplitBinarySO split, out Animation animation)
        {
            animation = null;
            if (skeleton?.SkeletonDataAsset == null || string.IsNullOrEmpty(name)) return false;
            animation = skeleton.SkeletonDataAsset.GetSkeletonData(true)?.FindAnimation(name);
            return animation != null;
        }
    }
    public IAnimationResources ResourceLoader { get; set; } = PackedAnimationResources.Instance;
    public ELazyLoadSpineType LazyLoadSpineType => mLazyLoadSpineType;
    public SpineAnimationSplitBinarySO SplitBinarySo => mSplitBinarySo;

    private bool TryLazyLoadAndRecord(ISkeletonComponent component, string name, out Animation animation)
    {
        animation = null;
        component?.SkeletonDataAsset?.GetSkeletonData(true);
        return ResourceLoader != null && ResourceLoader.TryLoad(component, name, mSplitBinarySo, out animation);
    }
    private void Awake()
    {
        switch (mLazyLoadSpineType)
        {
            case ELazyLoadSpineType.SkeletonGraphics: OnAwakeGraphics(); break;
            case ELazyLoadSpineType.SkeletonAnimation: OnAwakeAnimation(); break;
        }
    }
    private void Start()
    {
        if (mLazyLoadSpineType == ELazyLoadSpineType.SkeletonMecanim) OnStartMecanim();
    }
    private void OnDestroy()
    {
        switch (mLazyLoadSpineType)
        {
            case ELazyLoadSpineType.SkeletonGraphics: mSkeletonGraphic = null; break;
            case ELazyLoadSpineType.SkeletonAnimation: mSkeletonAnimation = null; break;
            case ELazyLoadSpineType.SkeletonMecanim: OnDestroyMecanim(); break;
            case ELazyLoadSpineType.None: break;
            default: throw new ArgumentOutOfRangeException($"unexpected lazy load spine type {mLazyLoadSpineType}");
        }
    }
    private void OnAwakeAnimation()
    {
        mSkeletonAnimation = GetComponent<SkeletonAnimation>();
        if (!mSkeletonAnimation) return;
        if (sFiAnimationName == null)
        {
            Debug.LogError("SpineLazyAnimLoad反射获取SkeletonAnimation._animationName字段失败", gameObject);
            return;
        }
        string name = sFiAnimationName.GetValue(mSkeletonAnimation) as string;
        if (string.IsNullOrEmpty(name)) return;
        TryLazyLoadAndRecord(mSkeletonAnimation, name, out var animation);
        if (animation == null) ReportMissing(" SpineLazyAnimLoad加载SkeletonAnimation的起始动画失败 ", name);
    }
    private void OnAwakeGraphics()
    {
        mSkeletonGraphic = GetComponent<SkeletonGraphic>();
        if (!mSkeletonGraphic || string.IsNullOrEmpty(mSkeletonGraphic.startingAnimation)) return;
        string name = mSkeletonGraphic.startingAnimation;
        TryLazyLoadAndRecord(mSkeletonGraphic, name, out var animation);
        if (animation == null) ReportMissing(" SpineLazyAnimLoad找不到SkeletonGraphic的起始动画 ", name);
        else if (mSkeletonGraphic.startingLoop && mSkeletonGraphic.IsValid)
        {
            var state = mSkeletonGraphic.AnimationState;
            if (state == null)
            {
                mSkeletonGraphic.startingLoop = true;
                mSkeletonGraphic.startingAnimation = name;
                return;
            }
            var entry = state.SetAnimation(0, animation, true);
            entry.MixDuration = 0;
            entry.MixTime = 0;
            mSkeletonGraphic.ApplyAnimation();
            mSkeletonGraphic.UpdateMesh();
        }
    }
    private void ReportMissing(string prefix, string name)
    {
        if (mSplitBinarySo && mSplitBinarySo.GetAnimationAssetGuid(name) != null)
            Debug.LogError(prefix + name + " SplitBinarySo包含了该动画名，但是加载失败", gameObject);
        else Debug.LogWarning(prefix + name + " （预制体上序列化值有问题）", gameObject);
    }
    private void OnStartMecanim()
    {
        if (!mSplitBinarySo) return;
        mSkeletonMecanim = GetComponent<SkeletonMecanim>();
        if (!mHasRegisterAnimationDelegate && mSkeletonMecanim && mSkeletonMecanim.Translator != null)
        {
            mSkeletonMecanim.Translator.GetAnimationDelegate += OnAnimationGet;
            mHasRegisterAnimationDelegate = true;
        }
    }
    private void OnDestroyMecanim()
    {
        if (mHasRegisterAnimationDelegate && mSkeletonMecanim && mSkeletonMecanim.Translator != null)
        {
            mSkeletonMecanim.Translator.GetAnimationDelegate -= OnAnimationGet;
            mHasRegisterAnimationDelegate = false;
            mSkeletonMecanim = null;
        }
    }
    private Animation OnAnimationGet(int hashCode)
    {
        if (!mSkeletonMecanim || mSkeletonMecanim.Translator == null || !mSplitBinarySo ||
            ResourceLoader == null || !mSkeletonMecanim.skeletonDataAsset) return null;
        var translator = mSkeletonMecanim.Translator;
        if (translator.AnimationTable.TryGetValue(hashCode, out var cached)) return cached;
        if (translator.ClipNameHashCodeTable == null) return null;
        string name = null;
        foreach (var pair in translator.ClipNameHashCodeTable)
            if (pair.Value == hashCode) { name = pair.Key.name; break; }
        if (string.IsNullOrEmpty(name))
        {
            Debug.LogError("SpineAnimLazyLoadMono.OnAnimationGet 找不到对应的Spine动画名, hashcode:" + hashCode);
            return null;
        }
        if (!TryLazyLoadAndRecord(mSkeletonMecanim, name, out var animation)) return null;
        if (animation == null)
        {
            Debug.LogError("SpineAnimLazyLoadMono.OnAnimationGet SkeletonData中找不到Animation实例, hashcode:" + hashCode + ", animationName:" + name);
            return null;
        }
        if (!translator.AnimationTable.TryAdd(hashCode, animation))
            Debug.LogError("SpineAnimLazyLoadMono.OnAnimationGet AnimationTable添加失败, hashcode:" + hashCode + ", animationName:" + name);
        return animation;
    }
}
