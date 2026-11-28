using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.Combat;
using Object=UnityEngine.Object;

public static partial class CurrentEmbeddedHudImagesValidation
{
    public static void Render()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Work,"embedded-hud-images-fixture.json")));
        var catalog=OfficialBattleHudCatalog.LoadDefault();var parent=new GameObject("Actual embedded HUD image owners",typeof(RectTransform),typeof(Canvas));
        var sheet=new GameObject("Current embedded Sprite raster");var cameraObject=new GameObject("Current embedded Sprite camera");
        var target=new RenderTexture(1024,512,24);var pixels=new Texture2D(1024,512,TextureFormat.RGBA32,false);var previous=RenderTexture.active;
        try
        {
            parent.GetComponent<Canvas>().renderMode=RenderMode.ScreenSpaceOverlay;
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.orthographic=true;camera.orthographicSize=4;
            camera.transform.position=new Vector3(0,0,-10);camera.targetTexture=target;camera.cullingMask=1<<30;
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);
            int index=0;
            foreach(var alias in fixture.bindings)
            {
                var sprite=catalog.FindSprite(alias.file);
                Require(sprite!=null && sprite==AssetDatabase.LoadAssetAtPath<Sprite>(alias.path),"Actual current embedded Sprite alias: "+alias.file);
                if(!string.IsNullOrEmpty(alias.prefab))
                {
                    var renderer=new OfficialBattleHudRenderer(catalog);var root=renderer.Create(alias.prefab,parent.transform);
                    var image=renderer.Find(alias.node).GetComponent<Image>();
                    Require(image!=null && image.sprite==sprite && image.material.shader.isSupported,"Actual retained HUD node binds its original current Sprite: "+alias.node);
                    root.SetActive(false);Object.Destroy(root);
                }
                var item=new GameObject(sprite.name);item.layer=30;item.transform.SetParent(sheet.transform,false);
                item.transform.position=new Vector3((index++-1)*5,0,0);
                item.transform.localScale=Vector3.one*(3.5f/Mathf.Max(sprite.bounds.size.x,sprite.bounds.size.y));
                item.AddComponent<SpriteRenderer>().sprite=sprite;
            }
            Require(index==3,"All three embedded image aliases are exercised");
            camera.Render();RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,1024,512),0,0);pixels.Apply();
            Require(pixels.GetPixels32().Count(p=>p.r>80 || p.g>80 || p.b>80)>1000,"All current embedded Sprite art uploads and renders");
            File.WriteAllBytes(Path.Combine(Work,"current-embedded-hud-images.png"),pixels.EncodeToPNG());
        }
        finally
        {
            RenderTexture.active=previous;parent.SetActive(false);Object.Destroy(parent);Object.Destroy(sheet);Object.Destroy(cameraObject);Object.Destroy(target);Object.Destroy(pixels);
        }
    }
}
