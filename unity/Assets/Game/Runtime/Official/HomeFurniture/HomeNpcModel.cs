using UnityEngine;

// Original Home model component; actor behaviour owns positioning and actions.
public sealed class HomeNpcModel : MonoBehaviour
{
    [SerializeField] private GameObject mRedDot;
    [SerializeField] private GameObject mBlueDot;
    private Animator mAnimator;
    private void Awake() { mAnimator = gameObject.GetComponentInChildren<Animator>(); }
    public void SetRedDotActive(bool active) { if (mRedDot) mRedDot.SetActive(active); }
    public void SetBlueDotActive(bool active) { if (mBlueDot) mBlueDot.SetActive(active); }
    public void PlayAnimation(string triggerName) { if (mAnimator) mAnimator.SetTrigger(triggerName); }
}
