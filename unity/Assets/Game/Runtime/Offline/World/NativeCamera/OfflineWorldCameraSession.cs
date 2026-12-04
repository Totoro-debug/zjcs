using System;
using System.Collections.Generic;
using System.Linq;
using Cinemachine;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.World.NativeCamera;

namespace Zjcs.Offline.World.NativeCamera
{
    // The map can mount its native camera before its asynchronous original
    // player/character load finishes. No substitute player mode is supplied.
    public sealed class OfflineWorldCameraSession : ICameraMapCharacters, IWorldCameraPlayer, IStoryCameraHandle, IDisposable
    {
        private readonly Camera previousCamera;
        private readonly CinemachineBrain previousBrain;
        private readonly bool cameraEnabled, brainEnabled;
        private readonly List<Behaviour> previousListeners = new List<Behaviour>();
        private SharedWorldCameraSubjects subjects;
        private CameraControlBrain registeredBrain;
        private AudioListener unityAudioOutput;
        private bool disposed, suspended, controlEnabled, dragEnabled, outputBrainEnabled;
        public OfflineWorldCameraRig Rig { get; private set; }
        public StoryPlayEnvStoryCamera StoryCamera { get; }
        public CameraControlBrain CameraControlBrain => registeredBrain;
        public bool IsReady => subjects != null && subjects.MyMeUiCharacter != null && Rig?.Brain?.CameraController != null;
        public ICameraMapCharacter MyMeUiCharacter => subjects?.MyMeUiCharacter;
        public WorldCameraMode WorldCameraMode => subjects != null ? subjects.WorldCameraMode
            : throw new InvalidOperationException("The original world player is not loaded.");
        public event Action<ICameraMapCharacter, ICameraMapCharacter> OnMeMapControllerUpdated;
        public event Action<WorldCameraMode> OnWorldCameraModeChange;

        public OfflineWorldCameraSession(WorldCameraRigBindings bindings, Camera previousCamera)
        {
            this.previousCamera = previousCamera;
            if (previousCamera)
            {
                cameraEnabled = previousCamera.enabled;
                previousBrain = previousCamera.GetComponent<CinemachineBrain>();
                if (previousBrain) { brainEnabled = previousBrain.enabled; previousBrain.enabled = false; }
                previousCamera.enabled = false;
                foreach (var listener in previousCamera.GetComponentsInChildren<AudioListener>())
                    if (listener.enabled) { previousListeners.Add(listener); listener.enabled = false; }
            }
            foreach (var listener in AkAudioListener.DefaultListeners.ListenerList.ToArray())
                if (listener && listener.enabled) { previousListeners.Add(listener); listener.enabled = false; }
            try
            {
                bindings.Characters = this; bindings.Player = this;
                var notifyBrain = bindings.ControlBrainChanged;
                bindings.ControlBrainChanged = brain => { registeredBrain = brain; notifyBrain?.Invoke(brain); };
                Rig = new OfflineWorldCameraRig(bindings);
                // Existing local Unity audio sources need the active scene's
                // output listener while their Wwise migration is completed.
                unityAudioOutput = Rig.Camera.gameObject.AddComponent<AudioListener>();
                StoryCamera = new StoryPlayEnvStoryCamera { StoryHandleProxy = this };
                StoryCamera.Initialize();
            }
            catch { Dispose(); throw; }
        }

        public void BindSubjects(NativeMap14SharedAssemblies assemblies, object player, object entity, GameObject display)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineWorldCameraSession));
            if (subjects != null) throw new InvalidOperationException("The map already has an original camera player.");
            subjects = new SharedWorldCameraSubjects(assemblies, player);
            subjects.OnMeMapControllerUpdated += CharacterChanged;
            subjects.OnWorldCameraModeChange += ModeChanged;
            subjects.BindCharacter(entity, display);
        }

        private void CharacterChanged(ICameraMapCharacter previous, ICameraMapCharacter current)
            => OnMeMapControllerUpdated?.Invoke(previous, current);
        private void ModeChanged(WorldCameraMode mode) => OnWorldCameraModeChange?.Invoke(mode);

        public void SetBattlePresentation(bool active, bool ownsOutput)
        {
            if (disposed) return;
            SetSuspended(active);
            Rig.Camera.enabled = !active || !ownsOutput;
            unityAudioOutput.enabled = Rig.Camera.enabled;
            foreach (var listener in Rig.Root.GetComponentsInChildren<AkAudioListener>(true)) listener.enabled = !active;
        }

        public void SetSuspended(bool value)
        {
            if (disposed || value == suspended || Rig?.Brain == null) return;
            suspended = value;
            var drag = Rig.Brain.MonoProxy.DragController;
            var outputBrain = Rig.Brain.MonoProxy.CinemachineBrain;
            if (value)
            {
                controlEnabled = Rig.Brain.enabled; dragEnabled = drag.enabled;
                outputBrainEnabled = outputBrain.enabled; outputBrain.enabled = false;
                Rig.Brain.enabled = false; drag.enabled = false;
            }
            else { Rig.Brain.enabled = controlEnabled; drag.enabled = dragEnabled; outputBrain.enabled = outputBrainEnabled; }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            try
            {
                StoryCamera?.Reset(); StoryCamera?.Dispose();
                Rig?.Dispose(); Rig = null;
            }
            finally
            {
                try { subjects?.Dispose(); subjects = null; }
                finally
                {
                    OnMeMapControllerUpdated = null; OnWorldCameraModeChange = null;
                    foreach (var listener in previousListeners) if (listener) listener.enabled = true;
                    previousListeners.Clear();
                    if (previousBrain) previousBrain.enabled = brainEnabled;
                    if (previousCamera) previousCamera.enabled = cameraEnabled;
                }
            }
        }
    }
}
