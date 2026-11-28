using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;
using TMPro;
using Zjcs.Presentation.Combat;

namespace Zjcs.Editor.Combat
{
    public static class OfficialBattleWorldTipsAssetTools
    {
        private const string Root="Assets/Official/Combat/ElementFeedback/Resources/Combat/ElementFeedback/";

        public static void Import()
        {
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            var data=JsonUtility.FromJson<BattleWorldTipData>(File.ReadAllText("Assets/Game/Resources/Combat/world-tips.json"));
            var catalog=OfficialBattleHudCatalog.LoadDefault();
            bool native=data.spriteAssets.Any(entry=>entry.sourcePath.EndsWith(".asset",StringComparison.Ordinal));
            var images=native ? OfficialCurrentNativeImageValidation.Validate(Path.Combine(
                OfficialCurrentNativeImageValidation.RepositoryRoot,
                "assets/reference/battle-hud/current-world-tip-images-source-manifest.json")) : null;
            foreach (var entry in data.spriteAssets)
            {
                string sourcePath=entry.sourcePath.Substring("unity/".Length);
                using (var hash=SHA256.Create())
                    if (BitConverter.ToString(hash.ComputeHash(File.ReadAllBytes(sourcePath))).Replace("-","").ToLowerInvariant()!=entry.sourceSha256)
                        throw new InvalidDataException("Original world tip texture changed: "+sourcePath);
                var original=catalog.FindSprite(entry.sourceFile);
                if (original==null || original.rect.width!=entry.rect.width || original.rect.height!=entry.rect.height)
                    throw new InvalidDataException("Original world tip texture binding is missing or cropped.");
                string path=Root+entry.key+".asset";
                if (images!=null)
                {
                    if (!images.ByPath.ContainsKey(path) || AssetDatabase.GetAssetPath(original)!=sourcePath)
                        throw new InvalidDataException("Current native world tip Sprite binding changed: "+entry.key);
                    continue;
                }
                var sprite=AssetDatabase.LoadAssetAtPath<Sprite>(path);
                if (sprite==null)
                {
                    sprite=Sprite.Create(original.texture,original.rect,entry.pivot.Value,entry.pixelsPerUnit,0,
                        SpriteMeshType.FullRect,new Vector4(entry.border[0],entry.border[1],entry.border[2],entry.border[3]));
                    sprite.name=entry.key;
                    AssetDatabase.CreateAsset(sprite,path);
                }
                sprite.OverrideGeometry(entry.vertices.Select(v=>v.Value).ToArray(),entry.triangles);
                EditorUtility.SetDirty(sprite);
            }
            foreach(var group in data.bindings.SelectMany(binding=>binding.texts.Select(text=>new {binding,text})).GroupBy(v=>v.text.font))
            {
                var font=AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(Root+group.Key+".asset");
                if (font==null) throw new InvalidDataException("Original world tip font is missing: "+group.Key);
                string words=string.Concat(group.SelectMany(v=>v.binding.prefab.nodes).Select(v=>v.text_value))
                    +string.Concat(group.SelectMany(v=>v.binding.prefab.actions??Array.Empty<BattleHudCustomActionText>()).Select(v=>v.text));
                if (!font.TryAddCharacters(words,out string missing))
                    throw new InvalidDataException("Original source font lacks world tip characters: "+missing);
                EditorUtility.SetDirty(font);
                foreach(var atlas in font.atlasTextures) EditorUtility.SetDirty(atlas);
            }
            AssetDatabase.SaveAssets();
            Debug.Log("Original world tip Sprite assets imported: "+data.spriteAssets.Length+" original textures, pivots, geometry and borders.");
            OfficialBattleWorldTipsAcceptance.Run();
        }
    }
}
