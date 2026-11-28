using System;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Presentation.Combat;
using Zjcs.Editor.Combat;
using Object=UnityEngine.Object;

public static class CurrentWorldTipImagesValidation
{
    static void Require(bool condition,string detail) {if(!condition) throw new InvalidDataException(detail);}
    public static void Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var images=OfficialCurrentNativeImageValidation.Validate(Path.Combine(work,"assets/reference/battle-hud/current-world-tip-images-source-manifest.json"));
        Require(images.ByPath.Count==2,"Complete current world-tip aliases");
        var catalog=OfficialBattleHudCatalog.LoadDefault();
        var data=OfficialBattleWorldTips.Load();
        int bindings=0;
        foreach(var binding in data.bindings.Where(b=>b.sprites.Length>0))
        {
            var parent=new GameObject("Current world tip image flow");
            var cameraObject=new GameObject("Current world tip camera");
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.orthographic=true;
            camera.orthographicSize=1.2f;camera.transform.position=new Vector3(0,0,-10);
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);camera.cullingMask=1<<30;
            var target=new RenderTexture(512,512,24);var pixels=new Texture2D(512,512,TextureFormat.RGBA32,false);
            var previous=RenderTexture.active;
            try
            {
                parent.layer=30;
                var renderer=new OfficialBattleHudRenderer(catalog);
                var root=renderer.CreateWorldFloat(binding.prefab,parent.transform,out var nodes);
                foreach(var source in binding.texts) OfficialBattleElementFeedback.BindText(source,nodes);
                OfficialBattleWorldTips.BindSprites(binding,nodes);
                if(binding.prefab.effectType==11)
                {
                    nodes[binding.prefab.iconPath].SetActive(true);
                    nodes[binding.prefab.textPath].GetComponent<TMP_Text>().text=binding.prefab.TextForAction(3);
                }
                foreach(var source in binding.sprites)
                {
                    var actual=nodes[source.path].GetComponent<SpriteRenderer>();
                    var expected=Resources.Load<Sprite>(OfficialBattleElementFeedbackCatalog.ResourceRoot+source.sprite);
                    Require(expected!=null && actual.sprite==expected && images.ByPath.Values.Contains(expected),"Production native world-tip Sprite binding");
                    Require(actual.sharedMaterial!=null && actual.sharedMaterial.shader.isSupported,"World-tip native material");
                    bindings++;
                }
                var animations=renderer.InitializeWorldAnimations(binding.prefab.nodes,root,nodes,true);
                animations.Tick(.35f);
                foreach(var text in root.GetComponentsInChildren<TMP_Text>()) text.ForceMeshUpdate();
                var visible=root.GetComponentsInChildren<Renderer>().Where(r=>r.enabled && r.bounds.size.sqrMagnitude>0).ToArray();
                Require(visible.Length>0,"Visible world-tip renderers");
                var bounds=visible[0].bounds;foreach(var item in visible.Skip(1)) bounds.Encapsulate(item.bounds);
                camera.transform.position=bounds.center+new Vector3(0,0,-10);
                camera.orthographicSize=Mathf.Max(.2f,Mathf.Max(bounds.size.x,bounds.size.y)*.65f);
                camera.targetTexture=target;camera.Render();RenderTexture.active=target;
                pixels.ReadPixels(new Rect(0,0,512,512),0,0);pixels.Apply();
                Require(pixels.GetPixels32().Count(p=>p.r>60 || p.g>60 || p.b>60)>100,"World-tip rendered pixels");
                File.WriteAllBytes(Path.Combine(work,"current-"+binding.prefab.effectType+"-world-tip-images.png"),pixels.EncodeToPNG());
                root.SetActive(false);root.SetActive(true);
                OfficialBattleWorldTips.BindSprites(binding,nodes);
                Require(nodes.Values.SelectMany(n=>n.GetComponents<SpriteRenderer>()).All(s=>s.sprite!=null),"World-tip image reactivation");
            }
            finally {RenderTexture.active=previous;Object.DestroyImmediate(parent);Object.DestroyImmediate(cameraObject);Object.DestroyImmediate(target);Object.DestroyImmediate(pixels);}
        }
        Require(bindings==4,"All four production world-tip image bindings");
        Debug.Log("Current world-tip native image flow passed: two aliases, four real renderer bindings, animations, raster and reactivation.");
    }
}
