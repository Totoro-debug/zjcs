namespace Zjcs.Official.World.NativeCamera
{
public interface IStoryPlayEnv
{
	void Initialize();
	void Dispose();
	void Reset();
}
public interface IStoryPlayEnv<TParam> : IStoryPlayEnv where TParam : struct
{
	void Apply(TParam param);
	bool IsOverwrite(TParam oldParam, TParam newParam);
}
}
