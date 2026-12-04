using System;
using System.Collections;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.BattleUnitUI;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;

public static class MapPlayerHpSubscriptionChecks
{
    static void Need(bool ok,string message){if(!ok)throw new InvalidOperationException("Current map player HP: "+message);}
    // Strict test ports: unconsumed service operations throw instead of inventing data.
    public class Calls:DispatchProxy
    {
        public Func<MethodInfo,object[],object> Run;
        protected override object Invoke(MethodInfo method,object[] args)=>Run(method,args);
    }
    public static IEnumerator Verify(HpSliderEffectMap effect)
    {
        Action<float> listeners=null;int adds=0,removes=0,reads=0;float hp=.8f;
        var player=DispatchProxy.Create<IHomePanelPlayer,Calls>();
        ((Calls)(object)player).Run=(method,args)=>
        {
            switch(method.Name)
            {
                case "get_HpPercent":return hp;
                case "add_OnHpUpdate":listeners+=(Action<float>)args[0];adds++;return null;
                case "remove_OnHpUpdate":listeners-=(Action<float>)args[0];removes++;return null;
                default:throw new NotSupportedException(method.ToString());
            }
        };
        IHomePanelPlayer current=player;var update=new SafeAction();
        var services=DispatchProxy.Create<IHomePlayerPanelBindings,Calls>();
        ((Calls)(object)services).Run=(method,args)=>
        {
            switch(method.Name)
            {
                case "get_MainPlayer":reads++;return current;
                case "get_ManagerAvailable":return true;
                case "get_OnPlayerUpdate":return update;
                default:throw new NotSupportedException(method.ToString());
            }
        };
        bool originalFront=effect.WhenMapFront;float originalDuration=effect.OnceUpdateDurationS;
        effect.WhenMapFront=false;effect.OnceUpdateDurationS=-1;effect.MinValue=0;effect.MaxValue=1;
        var root=new GameObject("Source self HP subscriber");root.SetActive(false);
        var widget=root.AddComponent<PlayerIconMeHpSliderEffect>();widget.HpSlider=effect;widget.Configure(services);
        widget.Init();Need(effect.Value==.8f&&effect.HpSlider.FillAmount==.8f&&adds==0,"explicit Init reads the actual HP endpoint without subscribing before Start");
        root.SetActive(true);yield return null;
        Need(adds==1&&listeners.GetInvocationList().Length==1,"shared source Start initializes and subscribes exactly once");
        hp=.3f;listeners(hp);Need(effect.Value==.3f&&effect.HpSlider.FillAmount==.3f,"source HP event drives the complete real map effect");
        update.Invoke();Need(adds==2&&removes==1&&listeners.GetInvocationList().Length==1,"source player update disables then re-enables an initialized subscription");
        widget.enabled=false;Need(listeners==null&&removes==2,"source disable removes HP listener");
        hp=.6f;widget.enabled=true;Need(adds==3&&effect.Value==.3f,"source enable only subscribes, preserving explicit Init semantics");
        listeners(hp);Need(effect.Value==.6f,"re-enabled source listener resumes HP events");
        root.SetActive(false);Need(listeners==null,"inactive source owner releases event");
        current=null;update.Invoke();root.SetActive(true);yield return null;
        Need(adds==3,"null-player reset leaves the owner uninitialized");
        current=player;update.Invoke();Need(adds==4&&listeners!=null,"source player arrival reinitializes inherited lifecycle");
        widget.Init();Need(effect.Value==.6f,"explicit Init reads current player after arrival");
        Object.Destroy(root);yield return null;Need(listeners==null&&adds==removes,"destroy releases source HP listener");
        int before=reads;update.Invoke();Need(reads==before,"destroy removes shared manager player-update listener");
        effect.WhenMapFront=originalFront;effect.OnceUpdateDurationS=originalDuration;
        Debug.Log("MAP_PLAYER_HP_SUBSCRIPTION_CHECKS_PASSED");
    }
}
