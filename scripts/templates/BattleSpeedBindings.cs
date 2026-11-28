using System;
using UnityEngine;

namespace Zjcs.Official.BattleSpeedUI
{
    public static class BattleSpeedBindings
    {
        // Called by the owning scene's HUD service scope before initialization.
        public static void Bind(GameObject instance, IBattleSpeedServices services)
        {
            if(instance==null) throw new ArgumentNullException(nameof(instance));
            if(services==null) throw new ArgumentNullException(nameof(services));
            foreach(var component in instance.GetComponentsInChildren<MonoBehaviour>(true))
            {
                if(component is IBattleSpeedBound bound) bound.SpeedServices=services;
                if(component is FightMainPanelSpeedUI speed) speed.mGamePlayManager=services.GamePlay;
                if(component is RedDotItemBase dot) dot.TipDotSystem=services.TipDots;
                if(component is GameSpeedRedDotItem gameDot) gameDot.mFightRoot=services.FightRoot;
            }
        }
    }
}
