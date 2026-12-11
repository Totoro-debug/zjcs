using System;
using System.Reflection;
using GConfig;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativeMapCharacterWaiting
{
    public static class NativeMapCharacterWaitingConfiguration
    {
        [Serializable]sealed class Catalog { public string Manifest,Resource,Sha256; }
        public static void Load(NativeMap14SharedAssemblies shared,ConfigManager manager)
        {
            if(shared==null)throw new ArgumentNullException(nameof(shared));
            if(!manager)throw new ArgumentNullException(nameof(manager));
            var text=Resources.Load<TextAsset>("MapCharacterWaiting/Config/catalog");
            if(!text)throw new InvalidOperationException("Original waiting-icon action configuration is absent.");
            var catalog=JsonUtility.FromJson<Catalog>(text.text);
            if(string.IsNullOrEmpty(catalog.Manifest)||catalog.Resource!="MapCharacterWaiting/Config/chat_action")throw new FormatException("Unexpected waiting-icon configuration.");
            var payload=Resources.Load<TextAsset>(catalog.Resource);
            if(!payload)throw new InvalidOperationException("Original chat_action table is absent.");
            NativeMap14SharedAssemblies.Verify(payload.bytes,catalog.Sha256);
            var type=shared.CommonType("ChatActionInfoParser");
            if(manager.GetParser(type)!=null)throw new InvalidOperationException("Original chat-action parser already registered.");
            var attribute=shared.CommonType("ChatActionInfo").GetCustomAttribute<ConfigAttribute>()??throw new InvalidOperationException("Original chat-action config attribute is absent.");
            var originalPath=manager.RootDir+attribute.Path.Replace("Config/","Config/Luban/");
            var previous=manager.PathTransformFunc;var previousFactory=GConfig.FileLoader.sFileLoader;var previousLoader=manager.FileLoader;var root=manager.RootDir;
            try
            {
                GConfig.FileLoader.SetupFileLoader(new DefaultFileLoader());manager.Initialize(root,false,0);
                manager.PathTransformFunc=path=>path==originalPath?catalog.Resource+".bytes":previous(path);
                manager.RegisterTypes(new[]{type});var parser=manager.GetParser(type);
                var request=parser.Parse(attribute.LoadPhases,false)??throw new InvalidOperationException("Original chat-action parse phase rejected.");
                manager.Wait(new[]{request});if(!request.Success)throw new InvalidOperationException("Original chat-action parse failed.");parser.PostParse();
            }
            finally
            {
                try{GConfig.FileLoader.SetupFileLoader(previousLoader);manager.Initialize(root,false,0);manager.PathTransformFunc=previous;}
                finally{GConfig.FileLoader.SetupFileLoader(previousFactory);}
            }
        }
    }
}
