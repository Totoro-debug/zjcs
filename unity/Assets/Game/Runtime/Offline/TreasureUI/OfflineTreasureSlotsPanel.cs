using System;
using TMPro;
using UnityEngine;
using Zjcs.Official.BattlePlanUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureSlots;
using Zjcs.Official.TreasureSlotsUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

namespace Zjcs.Offline.TreasureUI
{
    // Original enclosing panel supplies its slot, scene resource loader, font, moderation, audio and player owner.
    public sealed class OfflineTreasureSlotsPanel : IDisposable
    {
        public GameObject Root{get;}
        public TreasureSlotsPanelContent Content{get;}
        public PlanSwitchWidget PlanWidget{get;}
        public OfflineTreasureSlotsPanel(Transform parent,ITreasureSlotsPanelServices services,IHomeHudResourceLoader resources,
            IWorldContentModerationServices moderation,TMP_FontAsset font,Func<string,string> localize,Action<AudioClip,GameObject> sound)
        {
            if(!parent||services==null||resources==null||moderation==null||!font||localize==null||sound==null)throw new ArgumentNullException();
            var prefab=Resources.Load<GameObject>("Treasure/NativeSlots/TreasureSlotsPanelContent");
            if(!prefab)throw new InvalidOperationException("The original treasure slots panel is unavailable.");
            var staging=new GameObject("Original treasure slots service injection");staging.SetActive(false);
            try {
                Root=Object.Instantiate(prefab,staging.transform,false);
                BindTree(Root,services,resources,moderation,font,localize,sound);
                Content=Root.GetComponent<TreasureSlotsPanelContent>();
                if(!Content)throw new InvalidOperationException("The original slot panel controller is unbound.");
                PlanWidget=Root.GetComponentInChildren<PlanSwitchWidget>(true);
                Root.SetActive(false);Root.transform.SetParent(parent,false);
            }
            catch{if(Root)Object.Destroy(Root);throw;}
            finally{Object.Destroy(staging);}
        }
        // Also bind the original slot subtree embedded in the element page.
        public static void BindTree(GameObject root,ITreasureSlotsPanelServices services,IHomeHudResourceLoader resources,
            IWorldContentModerationServices moderation,TMP_FontAsset font,Func<string,string> localize,Action<AudioClip,GameObject> sound)
        {
            if(!root||root.activeInHierarchy||services==null||resources==null||moderation==null||!font||localize==null||sound==null)
                throw new ArgumentException("Bind the complete original slot tree before activation.");
            root.AddComponent<HomeHudResourceScope>().Loader=resources;
            foreach(var content in root.GetComponentsInChildren<TreasureSlotsPanelContent>(true))content.Configure(services);
            foreach(var slot in root.GetComponentsInChildren<TreasureSlotItem>(true))slot.Configure(services);
            foreach(var widget in root.GetComponentsInChildren<PlanSwitchWidget>(true))widget.Configure(services.Plans);
            foreach(var mask in root.GetComponentsInChildren<WorldContentModerationClickMask>(true))mask.Configure(moderation);
            foreach(var text in root.GetComponentsInChildren<TMP_Text>(true))text.font=font;
            foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)){text.Localizer=localize;text.FontProvider=()=>font;}
            foreach(var click in root.GetComponentsInChildren<WorldButtonSound>(true))click.Post=sound;
        }
        public void Show(ElementType element)
        {
            if(!Root)throw new ObjectDisposedException(nameof(OfflineTreasureSlotsPanel));
            // The original active window receives its catalog selection after scene services are enabled.
            Root.SetActive(true);Content.Init(element);
        }
        public void Dispose(){if(Root){Root.SetActive(false);Object.Destroy(Root);}}
    }
}
