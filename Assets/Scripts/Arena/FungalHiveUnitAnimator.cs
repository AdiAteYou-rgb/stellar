using UnityEngine;

/// <summary>
/// Drives the 3D Nightcap Hive Animator states (Idle, Launch, Recharging) and smoothly lowers
/// its visual pivot underground when burrowed in the 3D Arena so only its mushroom cap shows.
/// </summary>
[DisallowMultipleComponent]
public class FungalHiveUnitAnimator : MonoBehaviour
{
    private static readonly int IsRechargingHash = Animator.StringToHash("IsRecharging");
    private static readonly int IdleStateHash = Animator.StringToHash("Idle");
    private static readonly int LaunchStateHash = Animator.StringToHash("Launch");
    private static readonly int RechargingStateHash = Animator.StringToHash("Recharging");

    [SerializeField] public Animator targetAnimator;
    [SerializeField] private float capOnlySinkY = -1.02f;

    private Transform visualPivot;
    private float basePivotLocalY;
    private bool baseCaptured;
    private bool burrowedCapOnly;
    private float currentSinkOffsetY;

    private void Reset()
    {
        ResolveReferencesIfMissing();
    }

    private void Awake()
    {
        ResolveReferencesIfMissing();
    }

    private void OnEnable()
    {
        ResolveReferencesIfMissing();
        burrowedCapOnly = false;
        currentSinkOffsetY = 0f;
        ApplySinkOffset();
        SetRecharging(false);
    }

    public void SetBurrowedCapOnly(bool burrowed, bool instant = false)
    {
        ResolveReferencesIfMissing();
        burrowedCapOnly = burrowed;
        if (instant)
        {
            currentSinkOffsetY = burrowed ? capOnlySinkY : 0f;
            ApplySinkOffset();
        }
    }

    public void SetRecharging(bool recharging)
    {
        ResolveReferencesIfMissing();
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;
        targetAnimator.SetBool(IsRechargingHash, recharging);
        if (!recharging && targetAnimator.GetCurrentAnimatorStateInfo(0).shortNameHash == RechargingStateHash)
        {
            targetAnimator.CrossFadeInFixedTime(IdleStateHash, 0.14f, 0, 0f);
        }
    }

    public void TriggerLaunch()
    {
        ResolveReferencesIfMissing();
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;
        targetAnimator.speed = 1.15f;
        targetAnimator.SetBool(IsRechargingHash, true);
        targetAnimator.CrossFadeInFixedTime(LaunchStateHash, 0.05f, 0, 0f);
    }

    private void Update()
    {
        ResolveReferencesIfMissing();
        float targetY = burrowedCapOnly ? capOnlySinkY : 0f;
        if (Mathf.Abs(currentSinkOffsetY - targetY) > 0.001f)
        {
            currentSinkOffsetY = Mathf.Lerp(currentSinkOffsetY, targetY, 1f - Mathf.Exp(-10f * Time.deltaTime));
            ApplySinkOffset();
        }
    }

    private void ApplySinkOffset()
    {
        if (visualPivot == null || !baseCaptured) return;
        Vector3 lp = visualPivot.localPosition;
        lp.y = basePivotLocalY + currentSinkOffsetY;
        visualPivot.localPosition = lp;
    }

    private void ResolveReferencesIfMissing()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }
        if (visualPivot == null)
        {
            Transform p = transform.Find("ModelOffsetPivot");
            visualPivot = p != null ? p : (targetAnimator != null ? targetAnimator.transform : transform);
        }
        if (visualPivot != null && !baseCaptured)
        {
            basePivotLocalY = visualPivot.localPosition.y;
            baseCaptured = true;
        }
    }
}
