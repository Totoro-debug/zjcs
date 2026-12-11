using System;
using System.Collections.Generic;
using System.Reflection;
using GConfig;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Offline.World.NativePlayerBubbles
{
    public static class NativePlayerBubbleStatusConfiguration
    {
        [Serializable]sealed class Catalog { public string Manifest;public Entry[] Entries; }
        [Serializable]sealed class Entry { public string Config,Resource,Sha256; }
        public static void Load(NativeMap14SharedAssemblies shared,ConfigManager manager)
        {
            if(shared==null)throw new ArgumentNullException(nameof(shared));
            if(!manager)throw new ArgumentNullException(nameof(manager));
            var asset=Resources.Load<TextAsset>("PlayerBubbles/Status/catalog");
            if(!asset)throw new InvalidOperationException("Original bubble status configuration is absent.");
            var catalog=JsonUtility.FromJson<Catalog>(asset.text);
            if(string.IsNullOrEmpty(catalog.Manifest)||catalog.Entries==null||catalog.Entries.Length!=2)throw new InvalidOperationException("Original bubble status config closure differs.");
            var paths=new Dictionary<string,string>(StringComparer.Ordinal);var types=new List<Type>();var phases=new List<ParsePhase>();
            foreach(var entry in catalog.Entries)
            {
                if(entry.Config!="PlayerBehaviourStatusInfo"&&entry.Config!="ChatChannelInfo")throw new InvalidOperationException("Unexpected bubble config type.");
                var payload=Resources.Load<TextAsset>(entry.Resource);if(!payload)throw new InvalidOperationException("Original bubble table is absent: "+entry.Config);
                NativeMap14SharedAssemblies.Verify(payload.bytes,entry.Sha256);
                var type=shared.CommonType(entry.Config+"Parser");if(manager.GetParser(type)!=null)throw new InvalidOperationException("Original bubble parser already registered.");
                var attribute=shared.CommonType(entry.Config).GetCustomAttribute<ConfigAttribute>()??throw new InvalidOperationException("Original config attribute is absent.");
                paths.Add(manager.RootDir+attribute.Path.Replace("Config/","Config/Luban/"),entry.Resource+".bytes");types.Add(type);phases.Add(attribute.LoadPhases);
            }
            var previous=manager.PathTransformFunc;
            var previousFactory=GConfig.FileLoader.sFileLoader;var previousLoader=manager.FileLoader;var root=manager.RootDir;
            try
            {
                GConfig.FileLoader.SetupFileLoader(new DefaultFileLoader());manager.Initialize(root,false,0);
                manager.PathTransformFunc=path=>paths.TryGetValue(path,out var resource)?resource:previous(path);
                manager.RegisterTypes(types.ToArray());
                for(int i=0;i<types.Count;i++)
                {
                    var parser=manager.GetParser(types[i]);var request=parser.Parse(phases[i],false)??throw new InvalidOperationException("Original bubble parse phase rejected.");
                    manager.Wait(new[]{request});if(!request.Success)throw new InvalidOperationException("Original bubble table failed to parse.");
                }
                foreach(var type in types)manager.GetParser(type).PostParse();
            }
            finally
            {
                try{GConfig.FileLoader.SetupFileLoader(previousLoader);manager.Initialize(root,false,0);manager.PathTransformFunc=previous;}
                finally{GConfig.FileLoader.SetupFileLoader(previousFactory);}
            }
        }
    }
}
