namespace Zjcs.Official.World.NativeCamera
{
public abstract class StoryPlayEnvBase<TParam> : IStoryPlayEnv<TParam>, IStoryPlayEnv where TParam : struct
{
	public virtual void Initialize()
	{
	}
	public virtual void Dispose()
	{
	}
	public virtual void Reset()
	{
	}
	public abstract void Apply(TParam param);
	public IStoryPlayEnvSetter BuildSetter(TParam param)
	{
		return new StoryPlayEnvSetter<StoryPlayEnvBase<TParam>, TParam>(this, param);
	}
	public abstract bool IsOverwrite(TParam oldParam, TParam newParam);
}
}
