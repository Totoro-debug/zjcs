namespace Zjcs.Official.World.NativeCamera
{
public interface IStoryPlayEnvSetter
{
	IStoryPlayEnv TargetEnv { get; }
	void Apply();
	bool IsOverwrite(IStoryPlayEnvSetter other);
}
}
