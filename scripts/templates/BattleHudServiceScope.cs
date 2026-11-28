using System;
using UnityEngine;
namespace Zjcs.Official.BattleHudUI
{
    public sealed class BattleHudServiceScope : MonoBehaviour
    {
        public IBattleHudServices Services {get;set;}
        public void Bind(GameObject instance)
        {
            if(Services==null) throw new InvalidOperationException("Bind the current battle HUD services before instantiation.");
            foreach(var view in instance.GetComponentsInChildren<GameUIBase>(true)) view.mFightRoot=Services.FightRoot;
            foreach(var panel in instance.GetComponentsInChildren<FightMainPanel>(true))
            { panel.Host=Services;panel.mSettings=Services.Settings;panel.ResourceLoader=Services.Resources; }
            foreach(var module in instance.GetComponentsInChildren<FightPanelModuleBase>(true))
            { module.mFightRoot=Services.FightRoot;module.ResourceLoader=Services.Resources; }
            Services.Inject(instance);
        }
    }
}
