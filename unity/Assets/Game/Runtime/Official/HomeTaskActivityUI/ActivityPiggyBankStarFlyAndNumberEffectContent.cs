using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.HomeTaskActivityUI
{
    public class ActivityPiggyBankStarFlyAndNumberEffectContent : MonoBehaviour
    {
        [SerializeField] private ActivityPiggyBankStarEffectContent mStarEffectContent;
        [SerializeField] private FlickerCounter mFlickerCounter;
        private CancellationTokenSource mAnimationCts;
        private long mScoreNumber = -1L;
        public FlickerCounter FlickerCounter => mFlickerCounter;

        private void OnDestroy()
        {
            if (mAnimationCts != null) {
                mAnimationCts.Cancel(); mAnimationCts.Dispose(); mAnimationCts = null;
            }
        }
        public void SetNumberImmediately(long number)
        {
            mScoreNumber = number;
            mFlickerCounter.SetNumber(number, still: true);
        }
        public async UniTask PlayAnimation(Transform startTransform, long startNumber, long endNumber)
        {
            if (mAnimationCts == null) mAnimationCts = new CancellationTokenSource();
            await mStarEffectContent.PlayStarAnimation(startTransform,
                () => PlayNumberIncrease(startNumber, endNumber), mAnimationCts.Token);
        }
        private void PlayNumberIncrease(long startNumber, long endNumber)
        {
            if (mScoreNumber < 0) {
                mScoreNumber = startNumber;
                mFlickerCounter.SetNumber(startNumber, still: true);
            }
            if (endNumber > mScoreNumber) {
                mScoreNumber = endNumber;
                mFlickerCounter.SetNumber(endNumber);
            }
        }
    }
}
