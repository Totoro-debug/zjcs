namespace Zjcs.Official.World.NativeCamera
{
public class StoryPlayEnvSetter<TEnv, TParam> : IStoryPlayEnvSetter where TEnv : IStoryPlayEnv<TParam> where TParam : struct
{
	private TEnv mTargetEnv;
	private TParam mParam;
	public IStoryPlayEnv TargetEnv => mTargetEnv;
	public StoryPlayEnvSetter(TEnv env, TParam param)
	{
		mTargetEnv = env;
		mParam = param;
	}
	public void Apply()
	{
		ref TEnv reference = ref mTargetEnv;
		TParam param = mParam;
		reference.Apply(param);
	}
	public bool IsOverwrite(IStoryPlayEnvSetter other)
	{
		if (!(other is StoryPlayEnvSetter<TEnv, TParam> storyPlayEnvSetter))
		{
			return false;
		}
		ref TEnv reference = ref mTargetEnv;
		TParam oldParam = storyPlayEnvSetter.mParam;
		TParam newParam = mParam;
		return reference.IsOverwrite(oldParam, newParam);
	}
}
}
