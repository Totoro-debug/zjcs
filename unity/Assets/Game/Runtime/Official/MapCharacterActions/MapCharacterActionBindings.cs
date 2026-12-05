using System;
using System.Collections;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityClientComponents;
using Zjcs.Official.StoryPlayables;
namespace Zjcs.Official.MapCharacterActions
{
    // Borrow the entire unchanged Common provider; project only the event consumed here.
    public interface IMapCharacterActionProvider
    {
        object Original { get; }
        IDisposable Subscribe(Action<IMapCharacterActionProvider> callback);
    }
    public interface IMapCharacterActionFacts
    {
        IEnumerable ActionDatas(ActionAgentComponentData agent);
        object RuntimeEntityId(object data);
        object GetEntity(ECViewEntityData owner,object originalId);
        object GetActionComponent(object entity);
        EcEntityIdentifier EntityId(object action);
        int ClassId(object action);
        IMapCharacterActionProvider GetProvider(object action);
    }
}
