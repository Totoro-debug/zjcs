using System;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Object=UnityEngine.Object;

namespace Zjcs.Offline.World.NativeChatEmoji
{
    public sealed class NativeChatEmojiServices:IChatEmojiServices
    {
        readonly NativeMap14SharedAssemblies shared;
        readonly Func<object> language;
        readonly Func<Color> mask;
        readonly Func<string,bool> contains;
        readonly Action<GameObject> inject;
        public IProfessionImageResourceLoader Resources { get; }
        public NativeChatEmojiServices(NativeMap14SharedAssemblies shared,IProfessionImageResourceLoader resources,
            Func<object> language,Func<Color> mask,Func<string,bool> contains,Action<GameObject> inject)
        {
            this.shared=shared??throw new ArgumentNullException(nameof(shared));
            Resources=resources??throw new ArgumentNullException(nameof(resources));
            this.language=language??throw new ArgumentNullException(nameof(language));
            this.mask=mask??throw new ArgumentNullException(nameof(mask));
            this.contains=contains??throw new ArgumentNullException(nameof(contains));
            this.inject=inject??throw new ArgumentNullException(nameof(inject));
        }
        public object CurrentLanguage=>language();
        public Color EmojiMaskColor=>mask();
        object Get(string name,int id)
        {
            var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);
            var parser=parsers.GetType().GetProperty(name+"Parser").GetValue(parsers)
                ??throw new InvalidOperationException("Load the original emoji parser: "+name);
            return parser.GetType().GetMethod("Get",new[]{typeof(int)}).Invoke(parser,new object[]{id});
        }
        public IChatEmojiInfo Emoji(int id)
        {
            var original=Get("ChatEmojiInfo",id);return original==null?null:new Info(shared,original);
        }
        public IChatEmojiPackageInfo Package(int id)
        {
            var original=Get("ChatEmojiPackageInfo",id);return original==null?null:new PackageInfo(original);
        }
        public IProfessionAssetOperation<GameObject> LoadPrefab(string path)
        {
            // Complete original ResourceLoaderExtensions.ResolvePrefabAddress.
            string prefabAddress="Assets/Prefabs/"+path+".prefab";
            if(contains(prefabAddress))return Resources.LoadAsset<GameObject>(prefabAddress);
            string fallback=path+".prefab";
            if(contains(fallback))return Resources.LoadAsset<GameObject>(fallback);
            return Resources.LoadAsset<GameObject>(prefabAddress);
        }
        public void BindTree(GameObject root)
        {
            if(!root)throw new ArgumentNullException(nameof(root));
            foreach(var renderer in root.GetComponentsInChildren<ChatEmojiUIBase>(true))renderer.Configure(this);
            foreach(var item in root.GetComponentsInChildren<ChatEmojiItem>(true))item.Configure(this);
            inject(root);
        }
        public T Instantiate<T>(GameObject prefab,Transform parent) where T:Component
        {
            // Original UIUtils.Instantiate(GameObject, parent, All): inject,
            // reset position/rotation/scale, then activate before returning T.
            var staging=new GameObject("Original emoji service injection",typeof(RectTransform));
            staging.SetActive(false);staging.transform.SetParent(parent,false);
            GameObject instance=null;
            try
            {
                instance=Object.Instantiate(prefab,staging.transform,false);instance.SetActive(false);
                BindTree(instance);instance.transform.SetParent(parent,false);
                instance.transform.localPosition=Vector3.zero;
                instance.transform.localRotation=Quaternion.identity;
                instance.transform.localScale=Vector3.one;
                instance.SetActive(true);return instance.GetComponent<T>();
            }
            catch{if(instance)Object.Destroy(instance);throw;}
            finally{Object.Destroy(staging);}
        }
        public sealed class Info:IChatEmojiInfo
        {
            readonly Type languageType;
            readonly MethodInfo subResource;
            public object Original { get; }
            public Info(NativeMap14SharedAssemblies shared,object original)
            {
                if(original==null||!shared.CommonType("ChatEmojiInfo").IsInstanceOfType(original))throw new ArgumentException("Bind original emoji config.",nameof(original));
                Original=original;
                subResource=original.GetType().GetMethod("GetSubResPath")??throw new MissingMethodException("Original emoji language selector.");
                languageType=subResource.GetParameters()[0].ParameterType;
                if(languageType.FullName!="Framework.LanguageType")throw new InvalidOperationException("Original emoji language ABI differs.");
            }
            public int Id=>(int)NativeMap14SharedPrefabs.Get(Original,"Id");
            public int Index=>(int)NativeMap14SharedPrefabs.Get(Original,"Index");
            public int PackageId=>(int)NativeMap14SharedPrefabs.Get(Original,"PackageId");
            public string ResourcePath=>(string)NativeMap14SharedPrefabs.Get(Original,"ResourcePath");
            public string GetSubResPath(object language)
            {
                if(language==null||language.GetType()!=languageType)throw new ArgumentException("Bind original shared LanguageType.",nameof(language));
                return (string)subResource.Invoke(Original,new[]{language});
            }
        }
        sealed class PackageInfo:IChatEmojiPackageInfo
        {
            readonly object original;
            public PackageInfo(object original){this.original=original;}
            public string AssetName=>(string)NativeMap14SharedPrefabs.Get(original,"AssetName");
        }
    }
}
