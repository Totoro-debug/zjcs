using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.Combat;
using Object=UnityEngine.Object;

public static partial class CurrentNumberFontsValidation
{
    [Serializable] sealed class FontFixture { public FontEntry[] fonts;public string[] retired_aliases; }
    [Serializable] sealed class FontEntry { public string path,resource,name,material;public FontData font; }
    [Serializable] sealed class FontData
    { public float m_FontSize,m_LineSpacing,m_Ascent,m_Descent,m_PixelScale;public Glyph[] m_CharacterRects; }
    [Serializable] sealed class Glyph { public int index;public Box uv,vert;public float advance;public bool flipped; }
    [Serializable] sealed class Box { public float x,y,width,height; }
    static void Near(float a,float b,string message){Require(Math.Abs(a-b)<.00001f,message+" actual="+a+" expected="+b);}
    static void Rectangle(Rect a,Box b,string message)
    { Near(a.x,b.x,message+" x");Near(a.y,b.y,message+" y");Near(a.width,b.width,message+" width");Near(a.height,b.height,message+" height"); }
    public static void Render()
    {
        Zjcs.Editor.Combat.OfficialBattleWorldDamageAssetTools.Import();
        var fixture=JsonUtility.FromJson<FontFixture>(File.ReadAllText(Path.Combine(Work,"number-fonts-fixture.json")));
        var catalog=OfficialBattleHudCatalog.LoadDefault();
        foreach(string alias in fixture.retired_aliases)Require(catalog.FindSprite(alias)==null,"An unused historical font Sprite alias remains: "+alias);
        var root=new GameObject("Actual current native number fonts");var cameraObject=new GameObject("Number-font render camera");
        var target=new RenderTexture(1024,768,24);var pixels=new Texture2D(1024,768,TextureFormat.RGBA32,false);var previous=RenderTexture.active;
        try
        {
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.orthographic=true;camera.cullingMask=1<<30;
            camera.transform.position=new Vector3(0,0,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);camera.targetTexture=target;
            var renderers=new List<Renderer>();int row=0;
            foreach(var entry in fixture.fonts)
            {
                var font=Resources.Load<Font>(entry.resource);var material=AssetDatabase.LoadAssetAtPath<Material>(entry.material);
                Require(font!=null && font.name==entry.name && font.material==material,"Existing resource key resolves the complete current native font: "+entry.resource);
                Require(font.characterInfo.Length==entry.font.m_CharacterRects.Length,"Every current font glyph is retained");
                var serialized=new SerializedObject(font);
                Near(serialized.FindProperty("m_LineSpacing").floatValue,entry.font.m_LineSpacing,"Original line spacing");
                Near(serialized.FindProperty("m_Ascent").floatValue,entry.font.m_Ascent,"Original ascent");
                Near(serialized.FindProperty("m_Descent").floatValue,entry.font.m_Descent,"Original descent");
                Near(serialized.FindProperty("m_PixelScale").floatValue,entry.font.m_PixelScale,"Original pixel scale");
                foreach(var glyph in entry.font.m_CharacterRects)
                {
                    Require(font.GetCharacterInfo((char)glyph.index,out var actual,font.fontSize,FontStyle.Normal),"Original native glyph lookup: "+entry.name+" / "+glyph.index);
#pragma warning disable 0618
                    Rectangle(actual.uv,glyph.uv,"Original glyph UV");Rectangle(actual.vert,glyph.vert,"Original glyph vertex metrics");
                    Require(actual.flipped==glyph.flipped,"Original glyph rotation");
#pragma warning restore 0618
                    Near(actual.advance,glyph.advance,"Original glyph advance");
                }
                var item=new GameObject(entry.name);item.layer=30;item.transform.SetParent(root.transform,false);item.transform.localPosition=new Vector3(0,2-row++,0);
                var text=item.AddComponent<TextMesh>();text.font=font;text.fontSize=font.fontSize;text.characterSize=.15f;text.anchor=TextAnchor.MiddleCenter;
                text.text=string.Concat(entry.font.m_CharacterRects.Select(g=>(char)g.index));text.color=Color.white;
                var renderer=item.GetComponent<MeshRenderer>();renderer.sharedMaterial=material;renderers.Add(renderer);
                Require(material.mainTexture!=null && material.shader.isSupported,"The actual original font material is renderable");
            }
            Require(row==5,"All five current font styles render");
            var bounds=renderers[0].bounds;foreach(var renderer in renderers.Skip(1))bounds.Encapsulate(renderer.bounds);
            camera.transform.position=bounds.center+new Vector3(0,0,-10);camera.orthographicSize=Mathf.Max(bounds.size.y,bounds.size.x/camera.aspect)*.6f;
            camera.Render();RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,1024,768),0,0);pixels.Apply();
            Require(pixels.GetPixels32().Count(p=>p.r>80 || p.g>80 || p.b>80)>1000,"The five native fonts produce actual colored glyph raster");
            File.WriteAllBytes(Path.Combine(Work,"current-number-fonts.png"),pixels.EncodeToPNG());
        }
        finally{RenderTexture.active=previous;Object.Destroy(root);Object.Destroy(cameraObject);Object.Destroy(target);Object.Destroy(pixels);}
    }
}
