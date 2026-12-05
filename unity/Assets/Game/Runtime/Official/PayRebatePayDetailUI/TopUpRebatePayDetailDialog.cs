using System;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.PayRebatePayDetailUI
{
    // Original detail controller; the scene supplies its pointer dispatcher,
    // actual UI camera and owning window's close operation before activation.
    public sealed class TopUpRebatePayDetailDialog : MonoBehaviour
    {
        [SerializeField] Canvas mCanvas;
        [SerializeField] RectTransform mContentTransform;
        [SerializeField] WorldMultiLanguageText mPreviousPayStarTxt;
        [SerializeField] WorldMultiLanguageText mCurrentPayStarTxt;
        Func<Action<Vector2>,IDisposable> subscribe;
        Action<GameObject> close;
        Camera uiCamera;
        IDisposable pointer;

        public void Bind(Func<Action<Vector2>,IDisposable> subscribe,Action<GameObject> close,Camera uiCamera)
        {
            if(gameObject.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original payment detail before activation.");
            this.subscribe=subscribe??throw new ArgumentNullException(nameof(subscribe));
            this.close=close??throw new ArgumentNullException(nameof(close));
            this.uiCamera=uiCamera?uiCamera:throw new ArgumentNullException(nameof(uiCamera));
        }
        void OnEnable()
        {
            if(subscribe==null)throw new InvalidOperationException("Original payment detail pointer input is unbound.");
            pointer=subscribe(OnGameObjectPointerDown);
        }
        void OnDisable(){pointer?.Dispose();pointer=null;}
        public void Init(long preValue,long curValue,Vector3 targetPoint)
        {
            mPreviousPayStarTxt.Format(preValue);
            mCurrentPayStarTxt.Format(curValue);
            Vector2 screenPoint=RectTransformUtility.WorldToScreenPoint(mCanvas.worldCamera,targetPoint);
            RectTransformUtility.ScreenPointToLocalPointInRectangle((RectTransform)transform,screenPoint,mCanvas.worldCamera,out var position);
            var scaler=GetComponentInParent<CanvasScaler>();
            Vector2 size=HomeCartRectUtils.GetRealCanvasSize(mCanvas,scaler,out _);
            mContentTransform.anchoredPosition=HomeCartRectUtils.ClampRectPosInScreenByCorner(mContentTransform,position,size);
        }
        void OnGameObjectPointerDown(Vector2 screenPosition)
        {
            if(!HomeCartRectUtils.CheckIfClickInsideUI(mContentTransform,screenPosition,uiCamera))close(gameObject);
        }
    }
}
