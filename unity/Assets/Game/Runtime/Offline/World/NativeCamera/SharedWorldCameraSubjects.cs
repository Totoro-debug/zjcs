using System;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.World.NativeCamera;

namespace Zjcs.Offline.World.NativeCamera
{
    // Borrows the verified original player and entity; the map owns their lifetime.
    // A display is published only when its original entity is actually available.
    public sealed class SharedWorldCameraSubjects : ICameraMapCharacters, IWorldCameraPlayer, IDisposable
    {
        private readonly NativeMap14SharedAssemblies assemblies;
        private readonly object player;
        private readonly PropertyInfo mode;
        private readonly EventInfo modeChanged;
        private readonly Delegate receiver;
        private Character character;
        private bool disposed;

        public ICameraMapCharacter MyMeUiCharacter => character;
        public event Action<ICameraMapCharacter, ICameraMapCharacter> OnMeMapControllerUpdated;
        public event Action<WorldCameraMode> OnWorldCameraModeChange;
        public WorldCameraMode WorldCameraMode
        {
            get { RequireActive(); return (WorldCameraMode)Convert.ToInt32(mode.GetValue(player)); }
        }

        public SharedWorldCameraSubjects(NativeMap14SharedAssemblies assemblies, object player)
        {
            this.assemblies = assemblies ?? throw new ArgumentNullException(nameof(assemblies));
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            var type = assemblies.CommonType("Player");
            if (!type.IsInstanceOfType(player)) throw new ArgumentException("Bind the map's original local player.", nameof(player));
            mode = type.GetProperty("WorldCameraMode");
            modeChanged = type.GetEvent("OnWorldCameraModeChange");
            var nativeModes = Enum.GetNames(typeof(WorldCameraMode));
            if (mode == null || modeChanged == null || !mode.PropertyType.IsEnum
                || !nativeModes.SequenceEqual(Enum.GetNames(mode.PropertyType))
                || nativeModes.Any(name => Convert.ToInt32(Enum.Parse(mode.PropertyType, name))
                    != Convert.ToInt32(Enum.Parse(typeof(WorldCameraMode), name))))
                throw new InvalidOperationException("The original camera-mode contract differs from its migrated consumer.");
            receiver = GetType().GetMethod(nameof(ModeChanged), BindingFlags.Instance | BindingFlags.NonPublic)
                .MakeGenericMethod(mode.PropertyType).CreateDelegate(modeChanged.EventHandlerType, this);
            modeChanged.AddEventHandler(player, receiver);
        }

        private void ModeChanged<T>(T value)
        { if (!disposed) OnWorldCameraModeChange?.Invoke((WorldCameraMode)Convert.ToInt32(value)); }

        public void BindCharacter(object entity, GameObject display)
        {
            RequireActive();
            if ((entity == null) != (display == null))
                throw new ArgumentException("Bind or clear the original entity and its actual display together.");
            if (character != null && ReferenceEquals(character.Entity, entity) && character.GameObject == display) return;
            if (character == null && entity == null) return;
            var next = entity == null ? null : new Character(assemblies, entity, display);
            var previous = character;
            character = next;
            OnMeMapControllerUpdated?.Invoke(previous, next);
        }

        public void Dispose()
        {
            if (disposed) return;
            try { BindCharacter(null, null); }
            finally
            {
                disposed = true;
                modeChanged.RemoveEventHandler(player, receiver);
                OnWorldCameraModeChange = null;
                OnMeMapControllerUpdated = null;
            }
        }

        private void RequireActive()
        { if (disposed) throw new ObjectDisposedException(nameof(SharedWorldCameraSubjects)); }

        private sealed class Character : ICameraMapCharacter
        {
            internal readonly object Entity;
            private readonly object agent, teamMember;
            private readonly MethodInfo findAction, isValid;
            public GameObject GameObject { get; }
            public bool IsTeamMember => (bool)isValid.Invoke(findAction.Invoke(agent, new[] { teamMember }), null);

            internal Character(NativeMap14SharedAssemblies assemblies, object entity, GameObject display)
            {
                Entity = entity; GameObject = display;
                if (!assemblies.CommonType("EcEntity").IsInstanceOfType(entity))
                    throw new ArgumentException("Bind the actual original character entity.", nameof(entity));
                var agentType = assemblies.CommonType("ActionAgentComponent");
                agent = entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                    .Invoke(entity, new object[] { agentType });
                if (agent == null) throw new InvalidOperationException("The original character has no action agent.");
                var actionType = assemblies.CommonType("ActionType");
                teamMember = Enum.Parse(actionType, "TeamMember");
                findAction = agentType.GetMethod("FindAction", new[] { actionType });
                isValid = assemblies.CommonType("EcEntityIdentifier").GetMethod("IsValid", Type.EmptyTypes);
            }
        }
    }
}
