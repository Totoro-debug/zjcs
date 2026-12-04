using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.World.NativeCamera;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.HomePlayerHealthUI;
using Object=UnityEngine.Object;

public static class MapPlayerLowHpChecks
{
    static void Need(bool ok,string reason){if(!ok)throw new InvalidOperationException("Current map low HP: "+reason);}
    static void Set(object owner,string name,object value)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(owner,value);
    static int Capture(Camera camera,string name)
    {
        var rt=new RenderTexture(128,128,24);camera.targetTexture=rt;camera.Render();var previous=RenderTexture.active;RenderTexture.active=rt;
        var image=new Texture2D(128,128,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,128,128),0,0);image.Apply();RenderTexture.active=previous;camera.targetTexture=null;
        int green=image.GetPixels32().Count(p=>p.g>100&&p.r<20&&p.b<20);
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),image.EncodeToPNG());Object.Destroy(rt);Object.Destroy(image);return green;
    }
    sealed class Map:ICameraMapCharacters,ICameraMapCharacter
    {
        public ICameraMapCharacter Current;Action<ICameraMapCharacter,ICameraMapCharacter> changed;
        public int Listeners=>changed?.GetInvocationList().Length??0;
        public ICameraMapCharacter MyMeUiCharacter=>Current;
        public event Action<ICameraMapCharacter,ICameraMapCharacter> OnMeMapControllerUpdated {add=>changed+=value;remove=>changed-=value;}
        public GameObject GameObject {get;set;}public bool IsTeamMember=>false;
        public void Publish(ICameraMapCharacter value){var previous=Current;Current=value;changed?.Invoke(previous,value);}
    }
    public static IEnumerator Verify(CharacterComponentData original,long playerId)
    {
        Need(original!=null&&original.PlayerId==playerId,"identity comes from the actual shared CharacterComponent property");
        var config=OfflineHomePlayerHealthConfiguration.LoadDefault();float threshold=config.playerHpRedDotThreshold;
        Action<float> updated=null;float hp=threshold-.01f;long currentId=playerId;int hpReads=0;
        var player=DispatchProxy.Create<IHomePanelPlayer,MapPlayerHpSubscriptionChecks.Calls>();
        ((MapPlayerHpSubscriptionChecks.Calls)(object)player).Run=(method,args)=>
        {
            switch(method.Name)
            {
                case "get_Id":return currentId;
                case "get_HpPercent":hpReads++;return hp;
                case "add_OnHpUpdate":updated+=(Action<float>)args[0];return null;
                case "remove_OnHpUpdate":updated-=(Action<float>)args[0];return null;
                default:throw new NotSupportedException(method.ToString());
            }
        };
        IHomePanelPlayer currentPlayer=player;
        var services=DispatchProxy.Create<IHomePlayerPanelBindings,MapPlayerHpSubscriptionChecks.Calls>();
        ((MapPlayerHpSubscriptionChecks.Calls)(object)services).Run=(method,args)=>
        {
            switch(method.Name)
            {
                case "get_MainPlayer":return currentPlayer;
                case "get_PlayerHpRedDotThreshold":return threshold;
                default:throw new NotSupportedException(method.ToString());
            }
        };
        var root=new GameObject("Original low HP visibility");root.SetActive(false);var map=new Map{GameObject=root};
        var widget=root.AddComponent<MapMePlayerLowHpShowHpSlider>();widget.Configure(services,map);
        var bar=new GameObject("HP visible state");bar.transform.SetParent(root.transform,false);
        bar.layer=30;var renderer=bar.AddComponent<SpriteRenderer>();renderer.color=Color.green;
        var sprite=Sprite.Create(Texture2D.whiteTexture,new Rect(0,0,Texture2D.whiteTexture.width,Texture2D.whiteTexture.height),new Vector2(.5f,.5f),1,0,SpriteMeshType.FullRect);
        renderer.sprite=sprite;bar.transform.localScale=new Vector3(1,.2f,1);
        var cameraObject=new GameObject("Low HP state render check");var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;
        camera.orthographic=true;camera.orthographicSize=1;camera.transform.position=new Vector3(0,0,-10);camera.cullingMask=1<<30;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
        var hidden=new GameObject("HP hidden state");hidden.transform.SetParent(root.transform,false);
        var state=WorldStateSwitcher<bool>.FromBindings(root,new[]{WorldStateGameObjectConfig.FromBindings(new WorldStateGameObjectData{GoConfig=new List<WorldStateGameObjectData.StateGameObjectKV>{
            new WorldStateGameObjectData.StateGameObjectKV{State=0,GameObjects=new List<GameObject>{hidden}},
            new WorldStateGameObjectData.StateGameObjectKV{State=1,GameObjects=new List<GameObject>{bar}}
        }})});Set(widget,"mStateSwitcher",state);
        root.SetActive(true);yield return null;
        Need(map.Listeners==1&&updated==null,"source starts with a map-manager listener while waiting for its player view");
        map.Publish(map);Need(updated==null,"missing MyCharacter does not subscribe");
        root.SetActive(false);var character=root.AddComponent<MyCharacter>();Set(widget,"mMyCharacter",character);root.SetActive(true);
        Need(updated==null,"unbound shared character does not subscribe");
        root.SetActive(false);character.Component=original;currentId=playerId+1;root.SetActive(true);
        Need(updated==null,"different player identity does not subscribe");
        currentId=playerId;map.Publish(map);
        Need(updated!=null&&updated.GetInvocationList().Length==1&&state.State&&bar.activeSelf&&!hidden.activeSelf,"original local identity binds HP and shows low-HP state immediately");
        Need(Capture(camera,"map-player-low-hp-shown.png")>100,"actual state-switcher shows the rendered validation sprite");
        hp=threshold;updated(-100);Need(!state.State&&!bar.activeSelf&&hidden.activeSelf,"source strict threshold excludes equality and reads the current player instead of event argument");
        Need(Capture(camera,"map-player-low-hp-hidden.png")==0,"source threshold state removes the rendered validation sprite");
        hp=threshold-.01f;updated(100);Need(state.State&&bar.activeSelf,"source low HP event restores visible state");
        hp=threshold+.01f;updated(0);Need(!state.State,"above-threshold HP hides the source bar");
        widget.enabled=false;Need(updated==null,"source disable releases HP subscription");widget.enabled=true;
        Need(updated!=null&&updated.GetInvocationList().Length==1,"source re-enable subscribes once and refreshes");
        map.Publish(map);Need(updated.GetInvocationList().Length==1,"source manager update removes the previous initialized listener before adding it again");
        map.Publish(null);Need(updated==null,"source map-player loss resets initialization and releases HP");
        map.Publish(map);Need(updated!=null,"source map-player arrival restores subscription");
        widget.enabled=false;currentPlayer=null;map.Publish(null);widget.enabled=true;
        Need(updated==null,"null main-player cleanup guard tolerates the reset after the map view is removed");
        currentPlayer=player;map.Publish(map);
        Object.Destroy(root);yield return null;
        Need(updated==null&&map.Listeners==0,"source destroy releases HP and map-manager subscriptions");
        int before=hpReads;map.Publish(map);Need(hpReads==before,"destroyed widget receives no later map-manager callback");
        Object.Destroy(cameraObject);Object.Destroy(sprite);yield return null;
        Debug.Log("MAP_PLAYER_LOW_HP_CHECKS_PASSED threshold="+config.playerHpRedDotThreshold);
    }
}
