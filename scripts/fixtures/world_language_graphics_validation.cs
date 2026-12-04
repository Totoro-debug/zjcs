using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Zjcs.Official.WorldUI;
using WorldLanguageType = Zjcs.Official.World.NativeLabelUI.Framework.LanguageType;

namespace UnityEngine
{
    public class Object
    {
        public string name = "native";
        public static implicit operator bool(Object value) => value != null;
    }
    public class Component : Object
    {
        public GameObject gameObject;
        public T GetComponent<T>() where T : Component => gameObject.Components.OfType<T>().SingleOrDefault();
    }
    public class Behaviour : Component { public bool enabled; }
    public class MonoBehaviour : Behaviour { }
    public class GameObject : Object
    {
        public readonly List<Component> Components = new List<Component>();
        public T Add<T>() where T : Component, new()
        { var component = new T { gameObject = this }; Components.Add(component); return component; }
    }
    public class Texture : Object { }
    public class Sprite : Object { public Texture texture; }
    public class Material : Object { public Texture mainTexture; }
    public class Renderer : Component { public Material[] materials = { new Material() }; }
    public class MeshRenderer : Renderer { }
    public class SpriteRenderer : Renderer { public Sprite sprite; }
    public class SerializeField : Attribute { }
    public class ExecuteAlways : Attribute { }
    public class RequireComponent : Attribute { public RequireComponent(Type type) { } }
    public static class Debug { public static readonly List<object> Errors = new List<object>(); public static void LogError(object error) => Errors.Add(error); }
}
namespace UnityEngine.UI
{
    public class Image : UnityEngine.Behaviour { public UnityEngine.Sprite sprite; }
}

public static class LanguageGraphicsChecks
{
    private sealed class Context : IWorldLanguageUIRegistry, IWorldLanguageTypeService, IWorldLanguageGraphicResources
    {
        public WorldLanguageType CurrentLanguage => WorldLanguageType.zh_CN;
        public int Registers, Unregisters;
        public readonly Dictionary<string, UnityEngine.Sprite> Sprites = new Dictionary<string, UnityEngine.Sprite>();
        public readonly List<string> Trace = new List<string>();
        public void RegisterMultiLanguageUI(WorldMultiLanguageUI component) { Registers++; }
        public void UnregisterMultiLanguageUI(WorldMultiLanguageUI component) { Unregisters++; }
        public IWorldLanguageSpriteHandle LoadSprite(string path)
        { Trace.Add("load:" + path); Sprites.TryGetValue(path, out var sprite); return new Handle(this, path, sprite); }
        private sealed class Handle : IWorldLanguageSpriteHandle
        {
            private readonly Context owner;
            private readonly string path;
            public UnityEngine.Sprite Result { get; }
            public Handle(Context owner, string path, UnityEngine.Sprite sprite) { this.owner = owner; this.path = path; Result = sprite; }
            public void Release(bool tryUnloadAsset = false) => owner.Trace.Add("release:" + path + ":" + tryUnloadAsset);
            public void Dispose() => owner.Trace.Add("dispose:" + path);
        }
    }
    private static int checks;
    private static void Require(bool value, string message)
    { if (!value) throw new Exception(message); checks++; }
    private static void Lifecycle(WorldMultiLanguageUI component, string method) => component.GetType()
        .GetMethod(method, BindingFlags.NonPublic | BindingFlags.Instance).Invoke(component, null);
    private static void Key(object component, string key) => component.GetType()
        .GetField("mKey", BindingFlags.NonPublic | BindingFlags.Instance).SetValue(component, key);
    public static string Run()
    {
        checks = 0;
        var context = new Context();
        var native = new UnityEngine.GameObject();
        var image = native.Add<UnityEngine.UI.Image>();
        var component = native.Add<WorldMultiLanguageImage>();
        var sprite = new UnityEngine.Sprite { texture = new UnityEngine.Texture() };
        context.Sprites["Language/zh_CN/Logo.png"] = sprite;
        component.Configure(context, context, context); Key(component, "Logo.png");
        var states = new List<bool>(); component.OnImageStateChanged += states.Add;
        Lifecycle(component, "Awake"); Lifecycle(component, "Start");
        Require(context.Registers == 1 && image.enabled && ReferenceEquals(image.sprite, sprite) && component.HasImage,
            "Native startup registers the component and displays the current-language sprite.");
        Require(context.Trace.SequenceEqual(new[] { "load:Language/zh_CN/Logo.png" }) && states.SequenceEqual(new[] { true }),
            "Current-language success stops lookup and emits the native state event.");
        component.SetKey("Logo.png"); Require(context.Trace.Count == 1, "Setting the same key does not reload.");
        component.SetKey(""); Require(!image.enabled && image.sprite == null && !component.HasImage && states.Last() == false,
            "An empty key hides and clears the image and emits false.");
        Require(context.Trace.Count == 1, "The original empty-key branch retains its handle until destruction.");
        Lifecycle(component, "OnDestroy");
        Require(context.Unregisters == 1 && context.Trace.Last() == "dispose:Language/zh_CN/Logo.png",
            "Destruction disposes the sprite before unregistering the native UI.");

        context = new Context(); context.Sprites["Assets/Launch/Image/Language/default/Fallback.png"] = sprite;
        var lease = WorldLanguageImagePathUtils.LoadSprite(context, WorldLanguageType.zh_CN, "Fallback.png");
        string[] expected = { "Language/zh_CN/", "Assets/Image/Language/zh_CN/", "Assets/Launch/Image/Language/zh_CN/",
            "Language/default/", "Assets/Image/Language/default/", "Assets/Launch/Image/Language/default/" };
        Require(context.Trace.Where(value => value.StartsWith("load:")).SequenceEqual(expected.Select(path => "load:" + path + "Fallback.png")),
            "The complete current/default and normal/launch lookup order matches the original.");
        Require(context.Trace.Count(value => value.StartsWith("release:") && value.EndsWith(":True")) == 5
            && ReferenceEquals(lease.Result, sprite), "Each failed sprite lookup releases its handle; the successful handle is retained.");
        lease.Dispose(); Require(context.Trace.Last() == "dispose:Assets/Launch/Image/Language/default/Fallback.png", "The successful fallback belongs to its caller.");
        Require(WorldMultiLanguageImage.ContainsPngExtension("X.PNG?variant=1") && !WorldMultiLanguageImage.ContainsPngExtension("x.jpg"),
            "The source checks a case-insensitive contained PNG extension.");

        context = new Context(); native = new UnityEngine.GameObject();
        var renderer = native.Add<UnityEngine.MeshRenderer>();
        var mesh = native.Add<WorldMultiLanguageUIMesh>(); mesh.Configure(context, context, context); Key(mesh, "Mesh.png");
        context.Sprites["Language/zh_CN/Mesh.png"] = sprite;
        Lifecycle(mesh, "Awake"); Lifecycle(mesh, "Start");
        Require(ReferenceEquals(renderer.materials[0].mainTexture, sprite.texture), "The language mesh uses the loaded native sprite texture.");
        mesh.Refresh(WorldLanguageType.zh_TW);
        Require(context.Trace.SequenceEqual(new[] { "load:Language/zh_CN/Mesh.png", "release:Language/zh_CN/Mesh.png:True",
            "load:Language/zh_TW/Mesh.png", "release:Language/zh_TW/Mesh.png:False" }),
            "The mesh has its original direct lookup, releases the old handle, then releases a failed result without fallback.");
        Require(ReferenceEquals(renderer.materials[0].mainTexture, sprite.texture), "A missing language mesh texture preserves the previous material texture.");
        Lifecycle(mesh, "OnDestroy"); Require(context.Unregisters == 1 && !context.Trace.Any(value => value.StartsWith("dispose:")),
            "The failed mesh lookup clears its handle before destruction.");
        Require(UnityEngine.Debug.Errors.Count == 0, "The bound native graphics flow logs no errors.");
        return "LANGUAGE_GRAPHICS_CHECKS_PASSED: " + checks;
    }
}
