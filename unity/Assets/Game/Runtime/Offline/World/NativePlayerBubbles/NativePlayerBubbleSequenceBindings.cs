using System;
using System.Collections.Generic;
using UnityEngine;
using Spine;
using Spine.Unity;
using Zjcs.Official.PartnersUI;

namespace Zjcs.Offline.World.NativePlayerBubbles
{
    // The shared original sequence controls real SDK tracks, skeleton and mesh.
    public sealed class NativePlayerBubbleSequenceBindings:IDisposable
    {
        readonly Dictionary<SkeletonGraphic,Graphic> graphics=new Dictionary<SkeletonGraphic,Graphic>();
        bool disposed;
        public void BindTree(GameObject root)
        {
            if(disposed)throw new ObjectDisposedException(nameof(NativePlayerBubbleSequenceBindings));
            if(!root||root.activeInHierarchy)throw new InvalidOperationException("Bind the inactive original bubble sequence before activation.");
            foreach(var sequence in root.GetComponentsInChildren<SkeletonGraphicAnimSequence>(true))sequence.Configure(Resolve);
        }
        IPartnerSequenceGraphic Resolve(Component component)
        {
            if(disposed)throw new ObjectDisposedException(nameof(NativePlayerBubbleSequenceBindings));
            var graphic=component as SkeletonGraphic;
            if(!graphic)throw new ArgumentException("Bind the original native SkeletonGraphic.",nameof(component));
            if(!graphics.TryGetValue(graphic,out var result)){result=new Graphic(graphic);graphics.Add(graphic,result);}
            return result;
        }
        public void Dispose(){if(disposed)return;disposed=true;foreach(var graphic in graphics.Values)graphic.Dispose();graphics.Clear();}
        sealed class Clip:IPartnerSequenceAnimation
        {
            public readonly Spine.Animation Value;public Clip(Spine.Animation value){Value=value;}
            public string Name=>Value.Name;public float Duration=>Value.Duration;
        }
        sealed class Track:IPartnerSequenceTrack
        {
            public readonly TrackEntry Value;public Track(TrackEntry value){Value=value;}
            public IPartnerSequenceAnimation Animation=>new Clip(Value.Animation);public bool Loop=>Value.Loop;
            public float MixTime {get=>Value.MixTime;set=>Value.MixTime=value;}
            public float MixDuration {get=>Value.MixDuration;set=>Value.MixDuration=value;}
        }
        sealed class State:IPartnerSequenceAnimationState,IDisposable
        {
            public readonly Spine.AnimationState Value;
            public State(Spine.AnimationState value){Value=value;Value.Start+=Started;Value.Complete+=Completed;}
            public event Action<IPartnerSequenceTrack> Start,Complete;
            void Started(TrackEntry track)=>Start?.Invoke(new Track(track));
            void Completed(TrackEntry track)=>Complete?.Invoke(new Track(track));
            public IPartnerSequenceTrack GetCurrent(int track){var entry=Value.GetCurrent(track);return entry==null?null:new Track(entry);}
            public IPartnerSequenceTrack SetAnimation(int track,IPartnerSequenceAnimation animation,bool loop)
            {
                if(!(animation is Clip clip))throw new ArgumentException("Animation must be read from the native SDK.",nameof(animation));
                return new Track(Value.SetAnimation(track,clip.Value,loop));
            }
            public void ClearTrack(int track)=>Value.ClearTrack(track);
            public void Dispose(){Value.Start-=Started;Value.Complete-=Completed;}
        }
        sealed class Graphic:IPartnerSequenceGraphic,IPartnerSequenceSkeleton,IDisposable
        {
            readonly SkeletonGraphic source;State state;
            public Graphic(SkeletonGraphic source){this.source=source;source.OnAnimationRebuild+=Rebuild;}
            public IPartnerSequenceAnimationState AnimationState
            {
                get
                {
                    var current=source.AnimationState;
                    if(state!=null&&!ReferenceEquals(state.Value,current)){state.Dispose();state=null;}
                    if(current!=null&&state==null)state=new State(current);
                    return state;
                }
            }
            public IPartnerSequenceSkeleton Skeleton=>source.Skeleton==null?null:this;
            public event Action<IPartnerSequenceGraphic> OnAnimationRebuild;
            public IPartnerSequenceAnimation GetOrLoadAnimation(string name)
            {
                var animation=source.SkeletonDataAsset.GetSkeletonData(true)?.FindAnimation(name);
                return animation==null?null:new Clip(animation);
            }
            public void SetToSetupPose()=>source.Skeleton.SetToSetupPose();
            public void UpdateAnimation(){source.ApplyAnimation();source.UpdateMesh();}
            void Rebuild(ISkeletonAnimation animation){_=AnimationState;OnAnimationRebuild?.Invoke(this);}
            public void Dispose(){state?.Dispose();state=null;if(source)source.OnAnimationRebuild-=Rebuild;}
        }
    }
}
