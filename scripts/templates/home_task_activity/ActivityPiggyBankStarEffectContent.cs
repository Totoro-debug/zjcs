using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeTaskActivityUI
{
    // Current official async state machines reconstructed at their recorded await
    // boundaries; resource acquisition and random draws belong to the host.
    public class ActivityPiggyBankStarEffectContent : UIBase
    {
        [SerializeField] private float mFlashShowSeconds = 0.6f;
        [SerializeField] private AssetGuidProxy<GameObject> mStarEffectPrefab;
        [SerializeField] private Transform mStarTarget;
        [SerializeField] private float mStarFlySeconds = 0.6f;
        [SerializeField] private int mStarEmitCount = 4;
        [SerializeField] private float mStarEmitInterval = 0.1f;
        [SerializeField] private AnimationCurve mStarXOffsetCurve = AnimationCurve.Linear(0f, 0f, 1f, 0f);
        [SerializeField] private AnimationCurve mStarYOffsetCurve = AnimationCurve.Linear(0f, 0f, 1f, 0f);
        [SerializeField] private bool mIsXDirectionRandom;
        [SerializeField] private RectTransform mEffectSlot;
        private IHomeTaskActivityPrefabHandle mStarEffectHandle;
        private GameObjectPool<ActivityPiggyBankStarEffectGo> mStarEffectPool;
        private readonly List<ActivityPiggyBankStarEffectGo> mBorrowedEffects = new List<ActivityPiggyBankStarEffectGo>();
        public IHomeTaskActivityEffectResources ResourceLoader { get; set; }

        private void Awake()
        {
            mStarEffectHandle = ResourceLoader.LoadPrefabByGuid(mStarEffectPrefab.AssetGuid);
            mStarEffectPool = new GameObjectPool<ActivityPiggyBankStarEffectGo>(transform, mEffectSlot, mStarEffectHandle.Result);
        }

        protected override void OnDestroy()
        {
            if (mStarEffectPool != null) {
                mStarEffectPool.ReturnMany(mBorrowedEffects);
                mStarEffectPool.Destory();
                mStarEffectPool = null;
            }
            mStarEffectHandle?.Dispose();
            mStarEffectHandle = null;
            base.OnDestroy();
        }

        public async UniTask PlayStarAnimation(Transform start, Action onStarFlyEnd, CancellationToken cancellationToken)
        {
            Vector3 startWorld = start.position, endWorld = mStarTarget.position;
            bool flipXOffset = mIsXDirectionRandom && ResourceLoader.NextRandom(2) == 0;
            bool isFlyEndNotified = false;
            var tasks = new List<UniTask>(mStarEmitCount);
            for (int i = 0; i < mStarEmitCount; i++) {
                if (i > 0 && mStarEmitInterval > 0f
                    && await UniTask.WaitForSeconds(mStarEmitInterval, false, (PlayerLoopTiming)8, cancellationToken)
                        .SuppressCancellationThrow()) break;
                var effect = BorrowStarEffect();
                if (!effect) break;
                tasks.Add(PlayStarAnimationAsync(effect, startWorld, endWorld, mStarFlySeconds,
                    flipXOffset, NotifyFlyEnd, cancellationToken));
            }
            await UniTask.WhenAll(tasks);
            void NotifyFlyEnd()
            {
                if (!isFlyEndNotified) { isFlyEndNotified = true; onStarFlyEnd?.Invoke(); }
            }
        }

        private ActivityPiggyBankStarEffectGo BorrowStarEffect()
        {
            var effect = mStarEffectPool.Borrow(mEffectSlot);
            if (effect) mBorrowedEffects.Add(effect);
            return effect;
        }

        private async UniTask PlayStarAnimationAsync(ActivityPiggyBankStarEffectGo effect, Vector3 startWorld,
            Vector3 endWorld, float seconds, bool flipXOffset, Action onStarFlyEnd, CancellationToken cancellationToken)
        {
            Transform effectTransform = effect.transform;
            Vector2 start = mEffectSlot.InverseTransformPoint(startWorld), end = mEffectSlot.InverseTransformPoint(endWorld);
            float localZ = effectTransform.localPosition.z;
            try {
                effect.SetEffectGoPosition(new Vector3(start.x, start.y, localZ));
                effect.FlyParticle.Play();
                float elapsed = 0f;
                while (elapsed < seconds && !cancellationToken.IsCancellationRequested) {
                    Vector2 point = EvaluateOffset(start, end, Mathf.Clamp01(elapsed / seconds), flipXOffset);
                    effectTransform.localPosition = new Vector3(point.x, point.y, localZ);
                    await UniTask.Yield((PlayerLoopTiming)8, cancellationToken).SuppressCancellationThrow();
                    elapsed += Time.deltaTime;
                }
                if (!cancellationToken.IsCancellationRequested) {
                    effectTransform.localPosition = new Vector3(end.x, end.y, localZ);
                    effect.FlyParticle.Stop();
                    onStarFlyEnd?.Invoke();
                    effect.FlashParticle.Play();
                    await UniTask.WaitForSeconds(mFlashShowSeconds, false, (PlayerLoopTiming)8, cancellationToken)
                        .SuppressCancellationThrow();
                }
            }
            finally { RecycleStarEffect(effect); }
        }

        private Vector2 EvaluateOffset(Vector2 start, Vector2 end, float timeRatio, bool flipXOffset)
        {
            Vector2 point = new Vector2(Mathf.LerpUnclamped(start.x, end.x, timeRatio), Mathf.LerpUnclamped(start.y, end.y, timeRatio));
            Vector2 offset = new Vector2(mStarXOffsetCurve.Evaluate(timeRatio), mStarYOffsetCurve.Evaluate(timeRatio));
            if (flipXOffset) offset.x = 0f - offset.x;
            return point + (end - start) * offset;
        }

        private void RecycleStarEffect(ActivityPiggyBankStarEffectGo effect)
        {
            mBorrowedEffects.Remove(effect);
            mStarEffectPool.Return(effect);
        }
    }
}
