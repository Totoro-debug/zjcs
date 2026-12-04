using System;
using System.Collections;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
using Zjcs.Offline.HomeAirshipUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Spine.Unity;

public static partial class HomeAirshipRuntimeValidation
{
 private static IEnumerator CheckIntroduction(bool closeHome = true, bool gallery = true, string prefix = "")
 {
  Focus();yield return Frames(4);
  var assets=Resources.Load<OfflineHomeAirshipIntroductionAssets>("HomeAirship/IntroductionAssets");
  Require(assets && assets.Pages.Length==1 && assets.Pages[0].ActivityId==100,"Use only the currently bound original season 100 introduction");
  var furniture=Field<object>(home,"storage");
  var pages=Field<OfflineHomeAirshipIntroductions>(furniture,"airshipIntroductions");
  var materials=Field<AppearanceAssetManager>(furniture,"materials");
  Require(pages!=null,"The actual native furniture owns the introduction pages");
  Require(ReferenceEquals(Field<IProfessionAppearanceUIAssetManager>(pages,"manager"),materials),"Introduction skeletons reuse the actual furniture material manager and tick");
  Require(pages.CanOpen(100) && !pages.CanOpen(101) && !pages.CanOpen(200) && !pages.CanOpen(202),"Unbound pages and the absent summer preview have no owner");
  var notice=UnityEngine.Object.FindObjectOfType<Zjcs.Official.SystemMessages.SystemMsgPanel>();
  if(notice) yield return Until(()=>!notice||!notice.gameObject.activeInHierarchy||
   (notice.GetComponentInChildren<Animator>(true).GetCurrentAnimatorStateInfo(0).IsName("Hide")&&notice.GetComponentInChildren<Animator>(true).GetCurrentAnimatorStateInfo(0).normalizedTime>=1),"The original system message finishes before page inspection");
  var gradient=Resources.Load<TMPro.TMP_ColorGradient>(TMPro.TMP_Settings.defaultColorGradientPresetsPath+"S1Preview");
  Require(gradient&&gradient.name=="S1Preview"&&gradient.colorMode==TMPro.ColorMode.VerticalGradient,"The native TMP lookup resolves the exact original season gradient preset");
  for(int cycle=0;cycle<(gallery?2:1);cycle++)
  {
   var banners=home.NativeFurnitureInstance(Zjcs.Official.HomeUI.EFurniture.Airship)
    .GetComponentsInChildren<Zjcs.Official.HomeFurniture.AirShipBanner>(true);
   Require(banners.Length>0 && banners.All(value=>value.enabled),"The installed page enables the original banner controller");
   var banner=banners.FirstOrDefault(value=>value.gameObject.activeInHierarchy);
   Require(banner,"The functional original furniture exposes its authored banner");
   Require(banner.BannerServices.ActivityEntries().Select(value=>value.ActivityId).SequenceEqual(new[]{100}),"Only the bound original permanent introduction enters native rotation");
   yield return Until(()=>Field<GameObject>(banner,"mBanner")&&banner.TouchObjects.Any(value=>value.activeInHierarchy),"Original elapsed-time rotation instantiates the season banner");
   var bannerRoot=Field<GameObject>(banner,"mBanner");
   Require(bannerRoot.GetComponentInChildren<Zjcs.Official.HomeAirship.AirshipActivityBannerItem>(),"Native rotation mounts its original banner controller");
   Require(bannerRoot.GetComponentsInChildren<TMPro.TMP_Text>(true).All(value=>!value.text.Contains("activity_entry_")),"The original billboard resolves its source title");
   yield return Capture(prefix+"14-season100-native-banner-"+cycle);
   var collider=Field<System.Collections.Generic.List<GameObject>>(banner,"mTouchList")
    .Select(value=>value.GetComponent<Collider>()).First(value=>value&&value.enabled&&value.gameObject.activeInHierarchy);
   pointer.Click(collider.bounds.center);
   yield return Until(()=>pages.WindowCount==1,"Injected native world click opens the bound introduction");
   var root=pages.Show(100); // The actual native click above already owns this popup.
   Require(ReferenceEquals(pages.Show(100),root) && pages.WindowCount==1,"Repeated entry uses the actual existing native popup");
   yield return Until(()=>root.GetComponent<WorldPopupWindow>().State==WorldPopupWindow.EState.Show,"The original introduction finishes its show animation");
   yield return Frames(8);
   Require(home.Hud.AnyModalOpen,"The introduction participates in the actual Home modal chain");
   var graphics=root.GetComponentsInChildren<SkeletonGraphic>(true);
   Require(graphics.Length==4 && graphics.All(value=>value.IsValid),"All four original UI skeletons initialize through the native SDK");
   foreach(var graphic in graphics){var rect=graphic.GetComponent<RectTransform>();Debug.Log("INTRODUCTION_GRAPHIC: "+graphic.name+" world="+rect.position+" scale="+rect.lossyScale+" rect="+rect.rect+" skeleton="+graphic.Skeleton.Data.Name);}

   Require(root.GetComponentsInChildren<AppearanceUILite>(true).All(value=>value.TextureLoader),"The original lightweight UI appearance resolves every texture loader");
   Require(graphics.All(value=>value.mainTexture && value.mainTexture.width>32),"Original high-resolution model textures replace their authored placeholders");
   var logo=root.GetComponentInChildren<WorldMultiLanguageImage>(true);
   Require(logo && logo.HasImage && logo.Image.sprite && logo.Image.sprite.name.Contains("ImgLogo_S1"),"The native language Image resolves its actual simplified-Chinese sprite");
   Require(root.GetComponentInChildren<WorldMultiLanguageUIMesh>(true).MeshRender.materials[0].mainTexture,"The native language mesh receives its original localized texture");
   var textMap=assets.Pages[0].Texts.ToDictionary(value=>value.Key,value=>value.Value);
   Require(root.GetComponentsInChildren<WorldMultiLanguageText>(true).All(value=>string.IsNullOrEmpty(value.myKey)
    || (value.myKey.All(char.IsDigit) ? value.Text==value.myKey : textMap.ContainsKey(value.myKey)&&value.Text!=value.myKey)),"Introduction labels resolve current source text or original numeric literals");
   if(!gallery) yield return Capture(prefix+"11-season100-introduction-top");
   if(cycle==0&&gallery)
   {
    yield return Capture("11-season100-introduction-top");
    var scroll=root.GetComponentsInChildren<ScrollRect>(true).Single(value=>value.vertical);
    Vector2 initial=scroll.content.anchoredPosition;
    var raycaster=scroll.GetComponentInParent<GraphicRaycaster>();
    Vector2 center=RectTransformUtility.WorldToScreenPoint(raycaster.eventCamera,scroll.viewport.position);
    var hit=new RaycastResult{gameObject=scroll.gameObject,module=raycaster};
    var drag=new PointerEventData(EventSystem.current){button=PointerEventData.InputButton.Left,position=center,pressPosition=center,pointerPressRaycast=hit,pointerCurrentRaycast=hit};
    ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.initializePotentialDrag);
    ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.beginDragHandler);
    for(int step=1;step<=18;step++){drag.delta=new Vector2(0,90);drag.position=center+new Vector2(0,step*90);ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.dragHandler);yield return null;}
    ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.endDragHandler);
    yield return Frames(8);
    Require((scroll.content.anchoredPosition-initial).sqrMagnitude>10000,"Injected input scrolls the actual original introduction content");
    yield return Capture("12-season100-introduction-scrolled");
    for(int page=0;page<12&&scroll.verticalNormalizedPosition>.001f;page++)
    {
     drag.position=center;drag.pressPosition=center;drag.delta=Vector2.zero;
     ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.initializePotentialDrag);
     ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.beginDragHandler);
     for(int step=1;step<=10;step++){drag.delta=new Vector2(0,90);drag.position=center+new Vector2(0,step*90);ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.dragHandler);yield return null;}
     ExecuteEvents.Execute(scroll.gameObject,drag,ExecuteEvents.endDragHandler);
     yield return Frames(8);foreach(var text in root.GetComponentsInChildren<TMPro.TMP_Text>(true).Where(value=>value.text.Contains("<gradient="))){text.ForceMeshUpdate(true);Require(!text.GetParsedText().Contains("<gradient="),"Native TMP renders the gradient tag through its actual original preset");}
     yield return Capture("13-season100-content-"+page);
    }

   }
   var close=root.GetComponentInChildren<CloseWindowBtn>(true);
   Require(close,"The actual introduction supplies its original close button");
   var closeButton=close.GetComponent<Button>();
   Zjcs.Validation.HomeCommon.HomeValidationAudio.Click(closeButton,
    ()=>Zjcs.Validation.HomeCommon.HomeValidationInput.ClickVisible(closeButton,Require),
    ()=>Field<AudioSource>(home.Hud,"partnerUiAudioSource"),Require);
   yield return Until(()=>pages.WindowCount==0&&!home.Hud.AnyModalOpen,"The original close button hides and releases the introduction popup");
   yield return Frames(4);
   Require(pages.OpenAppearanceHandles==0 && pages.OpenTextureHandles==0 && pages.OpenSpriteHandles==0,"Actual native close returns all appearance, texture and sprite handles");
  }
  if(!closeHome) {Require(errors==0,"The original skin introduction returns to its live Home owner without Unity errors");yield break;}
  var leavingRoot=pages.Show(100);
  yield return Until(()=>leavingRoot.GetComponent<WorldPopupWindow>().State==WorldPopupWindow.EState.Show,"A live original introduction remains open when leaving Home");
  Require(pages.OpenAppearanceHandles>0&&pages.OpenTextureHandles>0&&pages.OpenSpriteHandles>0,"Leaving Home must release actual live native resource leases");
  var bindings=Field<System.Collections.IEnumerable>(furniture,"airshipActivityBindings");
  var sources=bindings.Cast<object>().Select(value=>Field<OfflineHomeAirshipActivitySource>(value,"Activities")).ToArray();
  home.Close();home=null;
  yield return Until(()=>pages.Released&&sources.All(value=>value.Released),"Leaving Home releases the real native page and rotating banner owners");
  yield return Frames(3);
  Require(pages.Released,"The page owner finishes cleanup before its shared material manager");

  Require(errors==0,"Actual introduction flow produces no Unity errors");
 }
}
