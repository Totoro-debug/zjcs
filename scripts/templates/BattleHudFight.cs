using UnityEngine;
namespace Zjcs.Official.BattleHudUI
{
    // Unity object lifetime is retained at the desktop fight-view boundary.
    public abstract class BattleHudFight : MonoBehaviour
    {
        public abstract IBattleHudFightComponent Component {get;}
    }
}
