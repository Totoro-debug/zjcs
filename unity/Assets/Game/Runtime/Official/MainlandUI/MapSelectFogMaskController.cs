using UnityEngine;
using UnityEngine.UI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class MapSelectFogMaskController : MonoBehaviour, IMapSelectFirstUnlockController
    {
        [SerializeField] private Image mMaskImage;
        [SerializeField] private float mFadeOutDuration;
        public IMainlandMapServices Services { get; set; }
        public void Refresh(int mapClassId, bool isFirstUnlocked)
        {
            if (!Services.IsMapAccessible(mapClassId)) mMaskImage.color = Color.white;
            else if (isFirstUnlocked || !Services.ClientUnlockShown(mapClassId))
                mMaskImage.CrossFadeColor(Color.cyan, mFadeOutDuration, false, false);
            else mMaskImage.color = Color.cyan;
        }
    }
}
