using System;
using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.WindowOperations;

// Controlled operation driver for isolated story-mask cancellation tests.
// Product window flow uses the complete original WindowManager.

namespace Zjcs.Offline.Story
{
    // The original WindowContainer owns factory preparation, masks, duplicate
    // handling, membership and show/hide. The pump does not infer those states
    // from active GameObjects or from PopupWindow's animation state.
    public interface IStoryWindowContainer
    {
        UnityEngine.Object Identity { get; }
        int ContainerPriority { get; }
        WindowContainerType ContainerType { get; }
        bool HasWindowType(int type);
        UniTask OpenWindow(PopupWindowOperation operation, CancellationToken token);
    }

    // Transport for WindowManager.ExecuteWindow and its consumed state queries.
    // The owning scene supplies real containers and forwards their close event.
    public sealed class StoryWindowOperationPump : IStoryWindowState, IDisposable
    {
        private sealed class ContainerComparer : IComparer<IStoryWindowContainer>
        {
            public int Compare(IStoryWindowContainer x, IStoryWindowContainer y) =>
                x.ContainerPriority != y.ContainerPriority ? x.ContainerPriority - y.ContainerPriority
                    : x.Identity.GetHashCode() - y.Identity.GetHashCode();
        }

        private sealed class OpeningOperation
        {
            public PopupWindowOperation Operation { get; }
            public int ContainerId { get; }
            public CancellationTokenSource Cancellation { get; private set; }
            public OpeningOperation(PopupWindowOperation operation, IStoryWindowContainer container)
            {
                Operation = operation; ContainerId = container.Identity.GetHashCode(); Cancellation = new CancellationTokenSource();
            }
            public void Stop()
            {
                if (Cancellation != null) { Cancellation.Cancel(); Cancellation.Dispose(); Cancellation = null; }
            }
            public void Done(PopupWindowOperationResult result)
            {
                Operation.Done(result); Cancellation?.Dispose(); Cancellation = null;
            }
        }

        private readonly SortedSet<IStoryWindowContainer> containers = new SortedSet<IStoryWindowContainer>(new ContainerComparer());
        private readonly IDisposable closedSubscription;
        private OpeningOperation current;
        private bool disposed;
        public WindowPopupQueue Queue { get; } = new WindowPopupQueue();
        public GAction<bool> OnOpeningWindowStateChanged = new GAction<bool>();
        public GAction<GameObject> OnWindowClosed = new GAction<GameObject>();
        event Action<bool> IStoryWindowState.OnOpeningWindowStateChanged
        { add => OnOpeningWindowStateChanged += value; remove => OnOpeningWindowStateChanged -= value; }
        event Action<GameObject> IStoryWindowState.OnWindowClosed
        { add => OnWindowClosed += value; remove => OnWindowClosed -= value; }
        public bool OpeningWindow => current != null;
        public bool IsPopingUp => Queue.OpList.Count <= 0 ? OpeningWindow : true;
        public bool HasQueueOp => Queue.QueueOps.Count > 0;

        public StoryWindowOperationPump()
        {
            closedSubscription = OnWindowClosed.Subscribe(Queue.OnWindowClosed);
            ExecuteWindow().Forget();
        }

        public bool AddContainer(IStoryWindowContainer container) => containers.Add(container);
        public bool RemoveContainer(IStoryWindowContainer container)
        {
            if (OpeningWindow && current.ContainerId == container.Identity.GetHashCode()) current.Stop();
            return containers.Remove(container);
        }
        public bool HasWindowType(int type)
        {
            foreach (var container in containers) if (container.HasWindowType(type)) return true;
            return false;
        }
        public IStoryWindowContainer GetContainer(WindowLifeType type)
        {
            WindowContainerType target = type != WindowLifeType.Local && (uint)(type - 1) <= 1u
                ? WindowContainerType.Global : WindowContainerType.Local;
            foreach (var container in containers) if (container.ContainerType == target) return container;
            return null;
        }

        // The caller resolves original WindowOperator/context inheritance before
        // this boundary. This is WindowManager's final enqueue step only.
        public void EnqueuePreparedOperation(PopupWindowOperation operation) => Queue.Push(operation);
        public void CancelOperationsByName(string name)
        {
            Queue.Remove(name);
            if (OpeningWindow && current.Operation.WindowName == name) current.Stop();
        }
        public void ClearPendingOperations()
        {
            Queue.Clear();
            if (OpeningWindow) current.Stop();
        }

        private async UniTaskVoid ExecuteWindow()
        {
            while (!disposed)
            {
                var operation = Queue.Pop();
                var container = operation == null ? null : GetContainer(operation.LifeType);
                if (operation == null || container == null || !container.Identity)
                {
                    operation?.Done(PopupWindowOperationResult.Cacnel);
                    await UniTask.NextFrame();
                    continue;
                }
                current = new OpeningOperation(operation, container);
                OnOpeningWindowStateChanged.SafeInvoke(true);
                PopupWindowOperationResult result;
                try
                {
                    await container.OpenWindow(current.Operation, current.Cancellation.Token);
                    result = PopupWindowOperationResult.Success;
                    Queue.TrySetCurrentQueueOp(operation);
                }
                catch (Exception error)
                {
                    if (error is OperationCanceledException) result = PopupWindowOperationResult.Cacnel;
                    else
                    {
                        Debug.LogError("OpenWindow Exception, path:" + current.Operation.WindowPath + "\n" + error);
                        result = PopupWindowOperationResult.Fail;
                    }
                }
                current.Done(result);
                current = null;
                OnOpeningWindowStateChanged.SafeInvoke(false);
            }
        }

        public void Dispose()
        {
            // The source manager belongs to application lifetime. A scoped
            // offline host additionally stops only its owned execution loop.
            disposed = true;
            if (OpeningWindow) current.Stop();
            closedSubscription.Dispose();
        }
    }
}
