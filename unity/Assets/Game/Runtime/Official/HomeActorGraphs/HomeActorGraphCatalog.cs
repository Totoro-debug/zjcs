// Current official Home graph runtime; see the source manifest.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.Serialization;
using Newtonsoft.Json;
using Object = UnityEngine.Object;
using Random = UnityEngine.Random;
using System.Diagnostics;
using Debug = UnityEngine.Debug;
using Zjcs.Official.NodeGraph;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeNavigation;
using Zjcs.Official.HomeActorSchedule;
using Zjcs.Official.HomeEnvironmentTime;
using Sex = Zjcs.Official.ProfessionUI.Sex;
using ActionEventData = Zjcs.Official.HomeFurniture.ActionEventData;
using BehaviourActTiming = Zjcs.Official.HomeModelEnvironment.BehaviourActTiming;
namespace Zjcs.Official.HomeActorGraphs
{
using NodeGraph = Zjcs.Official.NodeGraph.NodeGraph;
public sealed class HomeActorGraphCatalog : IDisposable
{
    private readonly Newtonsoft.Json.Linq.JObject source;
    private readonly Func<string,Newtonsoft.Json.Linq.JObject,UnityEngine.Object> resolveResource;
    private readonly Dictionary<string,NodeGraph> graphs=new Dictionary<string,NodeGraph>(StringComparer.Ordinal);
    private bool disposed;
    public static HomeActorGraphCatalog Load()
    {
        var data=Resources.Load<TextAsset>("Home/ActorGraphs/catalog");
        if(!data) throw new InvalidOperationException("Original Home actor graphs are unavailable");
        var clips=HomeActorAnimationClipCatalog.Load();
        var playables=HomeActorPlayableAssets.Load();
        return new HomeActorGraphCatalog(data.text,(identity,descriptor) => {
            switch((string)descriptor["kind"]) {
                case "AnimationClip": return clips.Resolve(identity,descriptor);
                case "GameObject": return playables.Resolve(identity,descriptor);
                default: throw new InvalidOperationException("Unsupported original Home graph resource: "+identity);
            }
        });
    }
    public HomeActorGraphCatalog(string json, Func<string,Newtonsoft.Json.Linq.JObject,UnityEngine.Object> resolveResource)
    {
        source=Newtonsoft.Json.Linq.JObject.Parse(json);
        this.resolveResource=resolveResource ?? throw new ArgumentNullException(nameof(resolveResource));
    }
    public string PlayerDecisionGraphKey => (string)source["player_decision_graph"];
    public IEnumerable<string> GraphKeys => ((Newtonsoft.Json.Linq.JObject)source["graphs"]).Properties().Select(value=>value.Name);
    public NodeGraph Load(string key)
    {
        if(disposed) throw new ObjectDisposedException(nameof(HomeActorGraphCatalog));
        if(graphs.TryGetValue(key,out var cached)) return cached;
        var data=source["graphs"]?[key] as Newtonsoft.Json.Linq.JObject
            ?? throw new KeyNotFoundException("Original Home graph is unavailable: "+key);
        string kind=(string)data["graph_type"];
        NodeGraph graph=kind=="HomeActionGraph" ? ScriptableObject.CreateInstance<HomeActionGraph>() :
            kind=="HomeDecisionGraph" ? (NodeGraph)ScriptableObject.CreateInstance<HomeDecisionGraph>() :
            throw new InvalidOperationException("Unsupported original graph type: "+kind);
        graph.name=(string)data["name"];
        var nodes=new Dictionary<int,Node>();
        try {
            foreach(var entry in data["nodes"].OfType<Newtonsoft.Json.Linq.JObject>()) {
                string name=(string)entry["node_type"];
                Type type=typeof(HomeGraphNodeBase).Assembly.GetType("Zjcs.Official.HomeActorGraphs."+name,true);
                if(!typeof(HomeGraphNodeBase).IsAssignableFrom(type)) throw new InvalidOperationException("Invalid original node: "+name);
                var node=graph.AddNode(type);
                node.SetNodeId((int)entry["fields"]["NodeId"]);
                nodes.Add(node.NodeId,node);
            }
            foreach(var entry in data["nodes"].OfType<Newtonsoft.Json.Linq.JObject>()) {
                var node=nodes[(int)entry["fields"]["NodeId"]];
                var fields=(Newtonsoft.Json.Linq.JObject)entry["fields"].DeepClone();
                node.name=(string)fields["m_Name"];
                foreach(string name in new[]{"m_GameObject","m_Enabled","m_Script","m_Name"}) fields.Remove(name);
                fields["graph"]=Reference(graph);
                var ports=new Newtonsoft.Json.Linq.JArray();
                var keys=new Newtonsoft.Json.Linq.JArray();
                foreach(var item in entry["ports"].OfType<Newtonsoft.Json.Linq.JObject>()) {
                    var port=(Newtonsoft.Json.Linq.JObject)item.DeepClone();
                    keys.Add((string)port["_fieldName"]);
                    port["_node"]=Reference(node);
                    port["_typeQualifiedName"]=PortTypeName((string)port["_typeQualifiedName"]);
                    var connections=new Newtonsoft.Json.Linq.JArray();
                    foreach(var link in port["connections"].OfType<Newtonsoft.Json.Linq.JObject>())
                        connections.Add(new Newtonsoft.Json.Linq.JObject {
                            ["fieldName"]=(string)link["field_name"], ["node"]=Reference(nodes[(int)link["node_id"]]),
                            ["reroutePoints"]=link["reroute_points"].DeepClone()
                        });
                    port["connections"]=connections; ports.Add(port);
                }
                fields["ports"]=new Newtonsoft.Json.Linq.JObject { ["keys"]=keys,["values"]=ports };
                var normalized=Normalize(fields,node.GetType(),true);
                JsonUtility.FromJsonOverwrite(normalized.ToString(Newtonsoft.Json.Formatting.None),node);
            }
            // Deserialization restores the original ordered connection lists;
            // it must not invoke graph-editing connection callbacks.
            foreach(var entry in data["nodes"].OfType<Newtonsoft.Json.Linq.JObject>()) {
                var node=nodes[(int)entry["fields"]["NodeId"]];
                foreach(var item in entry["ports"].OfType<Newtonsoft.Json.Linq.JObject>()) {
                    var port=node.GetPort((string)item["_fieldName"]);
                    var links=(Newtonsoft.Json.Linq.JArray)item["connections"];
                    if(port==null || port.node!=node || port.ConnectionCount!=links.Count)
                        throw new InvalidOperationException("Original graph port did not deserialize: "+node.name+" / "+(string)item["_fieldName"]);
                    for(int i=0;i<links.Count;i++) {
                        var link=links[i]; var connection=port.GetConnection(i);
                        if(connection==null || connection.node!=nodes[(int)link["node_id"]] || connection.fieldName!=(string)link["field_name"])
                            throw new InvalidOperationException("Original graph connection order differs: "+node.name);
                    }
                }
            }
            graphs.Add(key,graph);return graph;
        } catch {
            foreach(var node in graph.nodes) Destroy(node);
            Destroy(graph);throw;
        }
    }
    private static Newtonsoft.Json.Linq.JObject Reference(UnityEngine.Object value)
        => new Newtonsoft.Json.Linq.JObject { ["instanceID"]=value ? value.GetInstanceID() : 0 };
    private static string PortTypeName(string name)
    {
        if(name.StartsWith("XNode.NodePort,",StringComparison.Ordinal)) return typeof(NodePort).AssemblyQualifiedName;
        if(name.StartsWith("System.Collections.Generic.List`1[[XNode.NodePort,",StringComparison.Ordinal)) return typeof(List<NodePort>).AssemblyQualifiedName;
        throw new InvalidOperationException("Unmapped original port type: "+name);
    }
    private Newtonsoft.Json.Linq.JToken Normalize(Newtonsoft.Json.Linq.JToken token, Type type, bool objectFields=false)
    {
        if(token==null || token.Type==Newtonsoft.Json.Linq.JTokenType.Null) return token;
        if(!objectFields && typeof(UnityEngine.Object).IsAssignableFrom(type)) {
            var value=token as Newtonsoft.Json.Linq.JObject;
            if(value?["instanceID"]!=null) return token;
            if(value?["resource"]!=null) {
                string key=(string)value["resource"];
                var descriptor=(Newtonsoft.Json.Linq.JObject)source["resources"][key];
                var resource=resolveResource(key,descriptor);
                if(!resource || !type.IsInstanceOfType(resource)) throw new InvalidOperationException("Original graph resource is unavailable or has the wrong type: "+key);
                return Reference(resource);
            }
            if(value?["m_PathID"]!=null && (long)value["m_PathID"]==0) return Reference(null);
            throw new InvalidOperationException("Unresolved original Unity object reference: "+token);
        }
        if(type==typeof(bool) && token.Type==Newtonsoft.Json.Linq.JTokenType.Integer) return new Newtonsoft.Json.Linq.JValue((int)token!=0);
        if(token is Newtonsoft.Json.Linq.JArray array) {
            Type element=type.IsArray ? type.GetElementType() : type.IsGenericType ? type.GetGenericArguments()[0] : null;
            if(element==null) throw new InvalidOperationException("Unsupported original serialized array: "+type);
            return new Newtonsoft.Json.Linq.JArray(array.Select(value=>Normalize(value,element)));
        }
        if(token is Newtonsoft.Json.Linq.JObject fields) {
            var result=new Newtonsoft.Json.Linq.JObject();
            foreach(var field in fields.Properties()) {
                FieldInfo definition=FindField(type,field.Name);
                if(definition==null) throw new InvalidOperationException("Unmapped original serialized graph field: "+type.FullName+"."+field.Name);
                result[field.Name]=Normalize(field.Value,definition.FieldType);
            }
            return result;
        }
        return token;
    }
    private static FieldInfo FindField(Type type,string name)
    {
        for(Type current=type;current!=null;current=current.BaseType) {
            var field=current.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);
            if(field!=null && !field.IsNotSerialized && (field.IsPublic || field.IsDefined(typeof(SerializeField),false))) return field;
        }
        return null;
    }
    private static void Destroy(UnityEngine.Object value)
    {
        if(!value) return;
        if(Application.isPlaying) UnityEngine.Object.Destroy(value); else UnityEngine.Object.DestroyImmediate(value);
    }
    public void Dispose()
    {
        if(disposed) return;disposed=true;
        foreach(var graph in graphs.Values) {
            foreach(var node in graph.nodes) Destroy(node);
            Destroy(graph);
        }
        graphs.Clear();
    }
}
}
