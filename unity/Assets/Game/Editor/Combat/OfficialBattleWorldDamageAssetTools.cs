using System;
using System.IO;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

namespace Zjcs.Editor.Combat
{
    public static class OfficialBattleWorldDamageAssetTools
    {
        [Serializable] sealed class Proof { public string manifest;public Output[] outputs;public Alias[] aliases; }
        [Serializable] sealed class Output { public string path,sha256; }
        [Serializable] sealed class Alias { public string path,name,material;public Data font; }
        [Serializable] sealed class Data { public float m_FontSize,m_LineSpacing;public Glyph[] m_CharacterRects; }
        [Serializable] sealed class Glyph { public int index; }
        static string Project=>Path.GetFullPath(Path.Combine(Application.dataPath,".."));
        static string Physical(string path)=>Path.Combine(Project,path.Substring("unity/".Length));
        static void Require(bool value,string detail){if(!value)throw new InvalidDataException(detail);}
        public static void Import()
        {
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            string path=Path.Combine(Project,"../assets/reference/battle-hud/current-number-fonts-source-manifest.json");
            Require(File.Exists(path),"Install the complete current native number-font conversion and its source receipt first.");
            var proof=JsonUtility.FromJson<Proof>(File.ReadAllText(path));
            Require(proof!=null && !string.IsNullOrEmpty(proof.manifest) && proof.aliases!=null && proof.aliases.Length==5,"Current native number-font source differs.");
            foreach(var row in proof.outputs)
            {
                if(row.path.EndsWith(".cs",StringComparison.Ordinal))continue;
                using(var hash=SHA256.Create())
                    Require(BitConverter.ToString(hash.ComputeHash(File.ReadAllBytes(Physical(row.path)))).Replace("-","").ToLowerInvariant()==row.sha256,
                        "Current native number-font bytes differ: "+row.path);
            }
            foreach(var row in proof.aliases)
            {
                var font=AssetDatabase.LoadAssetAtPath<Font>(row.path.Substring("unity/".Length));
                var material=AssetDatabase.LoadAssetAtPath<Material>(row.material.Substring("unity/".Length));
                Require(font!=null && font.name==row.name && font.fontSize==(int)row.font.m_FontSize
                    && font.characterInfo.Length==row.font.m_CharacterRects.Length,"Current native bitmap font differs: "+row.path);
                Require(material!=null && font.material==material && material.mainTexture!=null && material.shader.isSupported,
                    "Current native bitmap material dependencies are incomplete: "+row.path);
            }
            Debug.Log("Validated five complete current native number fonts and their original material dependencies.");
        }
    }
}
