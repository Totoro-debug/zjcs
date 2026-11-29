using System;
using System.Collections;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.Home;
using Zjcs.Offline.Progression;

public sealed class CurrentDungeonRewardCatalogRunner:MonoBehaviour
{
    [Serializable]sealed class Fixture{public DailyDungeonRewardAssetCatalog.Item[] items;}
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current reward catalog UI: "+reason);}
    IEnumerator Start()
    {
        var checks=Check();while(true){bool next;try{next=checks.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return checks.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var expected=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work,"dungeon-reward-catalog-fixture.json")));
        var catalog=DailyDungeonRewardAssetCatalog.LoadDefault();var character=OfficialCharacterAssetCatalog.LoadDefault();
        var camera=new GameObject("Current native reward-icon camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.06f,.09f,.12f);
        var texture=new RenderTexture(720,720,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current real reward icon canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive current reward icons");staging.SetActive(false);
        using(var binder=new DailyDungeonUiBindingModule(Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic")))
        {
            int index=0;
            foreach(string family in new[]{"EquipDetailDialog","CommonEquipPieceUseDetailDialog","CommonItemPieceUseDetailDialog","ItemDetailDialog"})
            {
                var item=catalog.Find(expected.items.First(row=>row.detailDialogType==family).itemId);
                var root=Instantiate(Resources.Load<GameObject>(DailyDungeonResultItemIconAdapter.ResourcePath),staging.transform,false);
                binder.Apply(root,"ItemIcon");var view=root.AddComponent<DailyDungeonResultItemIconAdapter>();
                view.ConfigureVisuals(item.sprite,character.FindQualityBackgroundSprite(item.quality),item.itemType,42,true,item.canOverlap);
                root.transform.SetParent(canvas.transform,false);var rect=(RectTransform)root.transform;
                rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=new Vector2(index%2==0?-150:150,index/2==0?150:-150);root.SetActive(true);
                var image=root.transform.Find("Content/mask/icon").GetComponent<Image>();
                Require(image.sprite==item.sprite&&image.enabled,"actual catalog native Sprite reaches the production item view: "+family);
                Require(root.transform.Find("Content/BgCountText").gameObject.activeSelf==(item.canOverlap&&!item.isRandomReward),"current official stackability and random-preview count rule: "+family);
                if(family=="EquipDetailDialog")Require(!item.canOverlap&&!root.transform.Find("Content/BgCountText").gameObject.activeSelf,"non-stackable current equipment hides quantity");
                index++;
            }
            yield return null;yield return new WaitForEndOfFrame();Canvas.ForceUpdateCanvases();camera.Render();
            var previous=RenderTexture.active;RenderTexture.active=texture;var pixels=new Texture2D(720,720,TextureFormat.RGBA32,false);
            pixels.ReadPixels(new Rect(0,0,720,720),0,0);pixels.Apply();var colors=pixels.GetPixels32();var background=colors[0];
            Require(colors.Count(c=>Math.Abs(c.r-background.r)+Math.Abs(c.g-background.g)+Math.Abs(c.b-background.b)>60)>2000,"current metadata renders through actual native UGUI item icons");
            File.WriteAllBytes(Path.Combine(work,"current-dungeon-reward-catalog-ui.png"),pixels.EncodeToPNG());RenderTexture.active=previous;Destroy(pixels);
            canvas.gameObject.SetActive(false);yield return null;
        }
        Destroy(staging);Destroy(canvas.gameObject);Destroy(camera.gameObject);Destroy(texture);yield return null;
        Debug.Log("CURRENT_DUNGEON_REWARD_CATALOG_UI_PASSED actual current catalog, native item prefab and production visual adapter across the four selected dialog families, original quality backgrounds, equipment count visibility and rendered UGUI output.");
    }
}
