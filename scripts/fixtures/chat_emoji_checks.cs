using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using GConfig;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.World.NativeChatEmoji;
using Zjcs.Offline.World.NativeMap14SharedEntities;

public static partial class ChatEmojiChecks
{
    [Serializable]sealed class Row { public int Id,Index,PackageId;public string ResourcePath,SubResourcePath;public LanguagePath[] Languages; }
    [Serializable]sealed class LanguagePath { public string Language,Path; }
    [Serializable]sealed class Data { public string Manifest="911_156995";public Row[] Rows; }
    static void Need(bool condition,string message){if(!condition)throw new Exception("Original emoji: "+message);}
    static object Get(object owner,string name)
    {
        for(var t=owner.GetType();t!=null;t=t.BaseType){var f=t.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(f!=null)return f.GetValue(owner);}
        return NativeMap14SharedPrefabs.Get(owner,name);
    }
    // Configuration projection checks do not manufacture renderer resources.
    sealed class NoResources:IProfessionImageResourceLoader
    {
        public IProfessionAssetOperation<T> LoadAsset<T>(string p)where T:UnityEngine.Object=>throw new InvalidOperationException(p);
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string p)where T:UnityEngine.Object=>throw new InvalidOperationException(p);
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string p)where T:UnityEngine.Object=>throw new InvalidOperationException(p);
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string p)where T:UnityEngine.Object=>throw new InvalidOperationException(p);
    }
    public static IEnumerator Verify(MainlineSharedWorld world)
    {
        var shared=world.Assemblies;var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);
        var manager=(ConfigManager)Get(parsers,"mManager");var loader=manager.FileLoader;var factory=GConfig.FileLoader.sFileLoader;var transform=manager.PathTransformFunc;
        NativeChatEmojiConfiguration.Load(shared,manager);
        Need(ReferenceEquals(loader,manager.FileLoader)&&ReferenceEquals(factory,GConfig.FileLoader.sFileLoader)&&ReferenceEquals(transform,manager.PathTransformFunc),"restore shared config loader after both raw tables parse");
        var parser=parsers.GetType().GetProperty("ChatEmojiInfoParser").GetValue(parsers);var all=(IEnumerable)parser.GetType().GetMethod("GetAll").Invoke(parser,null);
        var languageType=shared.CommonType("ChatEmojiInfo").GetMethod("GetSubResPath").GetParameters()[0].ParameterType;
        object language=Enum.GetValues(languageType).GetValue(0);
        var services=new NativeChatEmojiServices(shared,new NoResources(),()=>language,()=>Color.black,_=>false,_=>{});
        var rows=new List<Row>();int multilanguage=0;var paths=new HashSet<string>();
        foreach(var original in all)
        {
            int id=(int)Get(original,"Id");var info=services.Emoji(id);Need(ReferenceEquals(((NativeChatEmojiServices.Info)info).Original,original),"retains actual parser object "+id);
            Need(info.Id==id&&info.Index==(int)Get(original,"Index")&&info.PackageId==(int)Get(original,"PackageId")&&info.ResourcePath==(string)Get(original,"ResourcePath"),"full renderer config fields "+id);
            var choices=new List<LanguagePath>();
            foreach(var choice in Enum.GetValues(languageType))
            {
                language=choice;var actual=info.GetSubResPath(services.CurrentLanguage);var expected=(string)original.GetType().GetMethod("GetSubResPath").Invoke(original,new[]{choice});Need(actual==expected,"executes source language selector "+id+" "+choice);choices.Add(new LanguagePath{Language=choice.ToString(),Path=actual});
            }
            var translations=Get(original,"MultiLanguageSubResourcePath") as IDictionary;if(translations!=null&&translations.Count>0)multilanguage++;
            var package=services.Package(info.PackageId);Need(package!=null,"source package exists "+info.PackageId);
            Need(ChatEmojiText.GetEmojiStr(services,info)=="<sprite=\""+package.AssetName+"\" index="+info.Index+">","original TMP sprite tag "+id);
            Need(ChatEmojiText.GetEmojiStr(services,info,new Color32(1,2,3,4))=="<sprite=\""+package.AssetName+"\" index="+info.Index+" color=#01020304>","original mask RGBA "+id);
            Need(ChatEmojiText.GetEmojiTxtKey(id)=="emoji_txt_"+id,"original localized label key");
            paths.Add(info.ResourcePath);rows.Add(new Row{Id=id,Index=info.Index,PackageId=info.PackageId,ResourcePath=info.ResourcePath,SubResourcePath=(string)Get(original,"SubResourcePath"),Languages=choices.ToArray()});
        }
        Need(rows.Count>0&&ChatEmojiText.GetEmojiStr(services,null)==string.Empty,"null info has no sprite tag");
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"chat-emoji-config.json"),JsonUtility.ToJson(new Data{Rows=rows.ToArray()},true));
        Debug.Log("CHAT_EMOJI_CONFIG_CHECKS_PASSED rows="+rows.Count+" prefabs="+paths.Count+" multilingual="+multilanguage);
        yield return VerifyNative(world,rows);
        yield return null;
    }
}
