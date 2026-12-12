using System;
using System.Collections;
using System.IO;
using TMPro;
using UnityEngine;
using Zjcs.Presentation.Home;
using Zjcs.Official.World.NativeLabelUI;

public sealed class CurrentDungeonTitlesRunner : MonoBehaviour
{
    public Action<string> Completed;
    [Serializable] sealed class Document { public string difficultyTitlesManifest; public Title[] difficulties; }
    [Serializable] sealed class Title { public int dungeonId,difficulty; public string key,title; }
    [Serializable] sealed class Reference { public FileRecord[] files; public TextValue[] texts; public HashValue[] hashes; public BinaryValue[] samples; }
    [Serializable] sealed class FileRecord { public string path,sha256; }
    [Serializable] sealed class TextValue { public string key,value; }
    [Serializable] sealed class HashValue { public string text,seed,value; }
    [Serializable] sealed class BinaryValue { public string hash,value; }
    IEnumerator Start()
    {
        try
        {
            Check();Completed?.Invoke(null);
        }
        catch(Exception error) { Debug.LogException(error);Completed?.Invoke(error.ToString()); }
        yield break;
    }
    static void Check()
    {
        var document=JsonUtility.FromJson<Document>(File.ReadAllText(Path.Combine(Application.streamingAssetsPath,"Dungeons/UI/result-bindings.json")));
        if(string.IsNullOrEmpty(document.difficultyTitlesManifest)||document.difficulties.Length!=208)throw new InvalidDataException("Current dungeon result title membership differs.");
        var font=Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");
        using(var bindings=new DailyDungeonUiBindingModule(font))
        {
            foreach(var row in document.difficulties)
            {
                if(bindings.DifficultyTitle(row.dungeonId,row.difficulty)!=row.title)
                    throw new InvalidDataException("Actual result title lookup differs: "+row.key);
                if(bindings.LocalizedText(row.key)!=row.title)
                    throw new InvalidDataException("Original C# language reader and independently decoded title differ: "+row.key);
            }
            var reference=JsonUtility.FromJson<Reference>(File.ReadAllText(Path.Combine(Application.dataPath,"Official/World/Map/13/Source/native-label-language.json")));
            foreach(var row in reference.texts)
                if(bindings.LocalizedText(row.key)!=row.value)throw new InvalidDataException("Current shared region/culture text differs: "+row.key);
            foreach(var row in reference.hashes)
                if(XXHash64.ComputeHash(row.text,ulong.Parse(row.seed)).ToString()!=row.value)throw new InvalidDataException("Original shared localization key hash differs.");
            foreach(var sample in reference.samples)
            {
                string text=null;
                foreach(var file in reference.files)
                {
                    string path=Path.Combine(Application.dataPath,file.path.Substring("unity/Assets/".Length));
                    using(var reader=new LocalizationBinaryFileReader(path))text=reader.GetTextByHash(ulong.Parse(sample.hash));
                    if(text!=null)break;
                }
                if(text!=sample.value||System.Text.Encoding.UTF8.GetByteCount(text)<=256)throw new InvalidDataException("Original shared localization long UTF8/buffer read differs.");
            }
        }
        Debug.Log("Current dungeon result titles passed: 208 actual result lookups, original C# shared language reader comparisons, shared region/culture texts, hash vectors and long UTF8 buffer reads.");
    }
}
