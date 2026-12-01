// Migrated from the fixed official source; dependency services are bound by the window host.
namespace Zjcs.Official.ProfessionUI
{
using Object = UnityEngine.Object;
using NoDrawingRayCast = Zjcs.Official.WorldUI.NoDrawingRayCast;
using TabItem = Zjcs.Official.WorldUI.WorldTabItem;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using CultureNumberArg = Zjcs.Official.World.NativeLabelUI.Framework.CultureNumberArg;
using System;
using TMPro;
using UnityEngine;

[RequireComponent(typeof(TextMeshProUGUI))]
public class FlickerCounter : MonoBehaviour
{
	private long _originNum;

	private long _transitionalNum;

	private long _targetNum = -1L;

	private float _totalElapsed;

	private float _singleElapsed;

	private MultiLanguageText _text;

	private Animator _animator;

	private Animation _shakeAnimation;

	private bool _updating;

	private int _changeTimes = 1;

	private int _timer;

	public float Delay;

	public float Duration = 1f;

	public float ChangeInterval = 0.05f;

	[Header("当前数值到达目标值时是否强制停止")]
	public bool IsForceStopOnEqualTarget = true;

	[SerializeField]
	[Header("是否使用国际单位")]
	private bool mIsUseSI;

	private bool _inited;

	public event Action OnFlickCompleted;

	private void Awake()
	{
		Initialize();
	}

	private void Initialize()
	{
		if (!_inited)
		{
			_text = ((Component)this).GetComponent<MultiLanguageText>();
			_animator = ((Component)this).GetComponent<Animator>();
			_shakeAnimation = ((Component)this).GetComponent<Animation>();
			ResetTime();
			_inited = true;
		}
	}

	private void ResetState()
	{
		_totalElapsed = 0f;
		_singleElapsed = 0f;
		_timer = 0;
	}

	private void Update()
	{
		if (!_updating)
		{
			return;
		}
		float deltaTime = Time.deltaTime;
		_totalElapsed += deltaTime;
		if (_totalElapsed <= Delay)
		{
			return;
		}
		_singleElapsed += deltaTime;
		if (_totalElapsed >= Duration + Delay || _timer >= _changeTimes || (_transitionalNum == _targetNum && IsForceStopOnEqualTarget))
		{
			ResetState();
			SetText(_targetNum);
			_originNum = _targetNum;
			_updating = false;
			OnFlickCompleted?.Invoke();
			EnableAnimator(value: false);
		}
		else if (_singleElapsed >= ChangeInterval)
		{
			_singleElapsed -= ChangeInterval;
			_timer++;
			long num = _targetNum - _originNum;
			long num2 = num / _changeTimes;
			if (Mathf.Abs((float)num) < (float)_changeTimes)
			{
				num2 = ((num > 0) ? 1 : (-1));
			}
			_transitionalNum += num2;
			if (num2 < 0 && _transitionalNum < _targetNum)
			{
				_transitionalNum = _targetNum;
			}
			if (num2 > 0 && _transitionalNum > _targetNum)
			{
				_transitionalNum = _targetNum;
			}
			SetText(_transitionalNum);
		}
	}

	public void SetNumber(long num, bool still = false)
	{
		if (!_inited)
		{
			Initialize();
		}
		if ((_targetNum == -1) | still)
		{
			_targetNum = num;
			_originNum = num;
			_timer = 0;
			_updating = false;
			EnableAnimator(value: false);
			SetText(num);
		}
		else if (_targetNum == num)
		{
			if (!_updating)
			{
				EnableAnimator(value: false);
			}
		}
		else
		{
			_originNum = _targetNum;
			_targetNum = num;
			_transitionalNum = _originNum;
			SetText(_originNum);
			_updating = true;
			EnableAnimator(value: true);
		}
	}

	private void SetText(long num)
	{
		if (mIsUseSI)
		{
			_text.Format(CultureNumberArg.Compact(num));
		}
		else
		{
			_text.Format(num);
		}
	}

	public void SetTargetNumber(long num)
	{
		ResetTime();
		_originNum = _transitionalNum;
		_targetNum = num;
		_updating = true;
		EnableAnimator(value: true);
	}

	public void ResetTime()
	{
		EnableAnimator(value: false);
		_changeTimes = Convert.ToInt32(Mathf.Ceil(Duration / ChangeInterval));
		ResetState();
	}

	private void EnableAnimator(bool value)
	{
		if ((Object)(object)_animator != (Object)null)
		{
			if (value)
			{
				((Behaviour)_animator).enabled = true;
				_animator.ResetTrigger("idle");
				_animator.SetTrigger("anim");
			}
			else
			{
				_animator.ResetTrigger("anim");
				_animator.SetTrigger("idle");
			}
		}
		if ((Object)(object)_shakeAnimation != (Object)null)
		{
			if (value)
			{
				ShakeText();
			}
			else
			{
				_shakeAnimation.Stop();
			}
		}
	}

	public void ShakeText()
	{
		if (!((Object)(object)_shakeAnimation == (Object)null))
		{
			if (_shakeAnimation.isPlaying)
			{
				_shakeAnimation.Stop();
			}
			_shakeAnimation.Play();
		}
	}
}

}
