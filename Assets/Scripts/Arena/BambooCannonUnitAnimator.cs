using System;
using UnityEngine;

/// <summary>
/// Drives the 2-tile Titan Bamboo Cannon's 3D animations (Idle, WalkStomp, AttackSlug, AttackMortar),
/// continuous rear fuse flame flicker, baked muzzle flash visibility, and world muzzle position.
/// </summary>
[DisallowMultipleComponent]
public class BambooCannonUnitAnimator : MonoBehaviour
{
    private static readonly int IsWalkingHash = Animator.StringToHash("IsWalking");
    private static readonly int AttackSlugHash = Animator.StringToHash("AttackSlug");
    private static readonly int AttackMortarHash = Animator.StringToHash("AttackMortar");
    private static readonly int WalkStateHash = Animator.StringToHash("WalkStomp");
    private static readonly int AttackSlugStateHash = Animator.StringToHash("AttackSlug");
    private static readonly int AttackMortarStateHash = Animator.StringToHash("AttackMortar");

    [Header("Animator & Muzzle Targets")]
    [SerializeField] public Animator targetAnimator;
    [SerializeField] public Transform muzzlePoint;
    [SerializeField] public Renderer muzzleFlashRenderer;
    [SerializeField] public Transform fuseFlameOuter;
    [SerializeField] public Transform fuseFlameCore;

    [Header("Walk Detection Thresholds")]
    [SerializeField] private float startWalkSpeed = 0.22f;
    [SerializeField] private float stopWalkSpeed = 0.10f;
    [SerializeField] private float maxVerticalSpeedForWalk = 1.8f;
    [SerializeField] private float speedSmoothing = 14f;

    [Header("Walk Playback Speed Scaling")]
    [SerializeField] private float referenceWalkSpeed = 5.0f;
    [SerializeField] private float minAnimSpeed = 0.90f;
    [SerializeField] private float maxAnimSpeed = 1.35f;

    [Header("Testing / Debug")]
    [SerializeField] private bool previewWalkInEditor = false;

    private Vector3 lastWorldPosition;
    private bool hasLastPosition;
    private float smoothedHorizontalSpeed;
    private bool isWalking;
    private bool? walkingOverride;
    private Vector3 baseOuterFlameScale = Vector3.one;
    private Vector3 baseCoreFlameScale = Vector3.one;
    private bool cachedFlameScales;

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
        lastWorldPosition = transform.position;
        hasLastPosition = true;
        smoothedHorizontalSpeed = 0f;
        isWalking = false;

        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsWalkingHash, previewWalkInEditor);
            targetAnimator.speed = 1f;
        }

        SetMuzzleFlashVisible(false);
    }

    public void SetWalkingOverride(bool? forceWalking)
    {
        walkingOverride = forceWalking;
    }

    public void TriggerSlugAttack()
    {
        ResolveReferencesIfMissing();
        SetMuzzleFlashVisible(false);
        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.speed = 1f;
            targetAnimator.CrossFadeInFixedTime(AttackSlugHash, 0.05f, 0, 0f);
        }
    }

    public void TriggerMortarAttack(float normalizedStartTime = 0f)
    {
        ResolveReferencesIfMissing();
        float clampedStart = Mathf.Clamp01(normalizedStartTime);
        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.speed = 1f;
            targetAnimator.CrossFadeInFixedTime(AttackMortarHash, 0.06f, 0, clampedStart);
        }

        bool showFlashNow = clampedStart >= 0.30f && clampedStart <= 0.58f;
        SetMuzzleFlashVisible(showFlashNow);
    }

    public Vector3 GetMuzzleWorldPosition()
    {
        ResolveReferencesIfMissing();
        if (muzzlePoint != null)
        {
            return muzzlePoint.position;
        }
        return transform.position + transform.up * 0.25f + transform.forward * 1.25f;
    }

    private void LateUpdate()
    {
        ResolveReferencesIfMissing();
        AnimateFuseFlicker();

        if (targetAnimator == null) return;

        float dt = Time.deltaTime;
        Vector3 currentPos = transform.position;

        if (!hasLastPosition)
        {
            lastWorldPosition = currentPos;
            hasLastPosition = true;
            return;
        }

        if (dt > 0.0001f)
        {
            Vector3 delta = currentPos - lastWorldPosition;
            if (delta.sqrMagnitude > 25f)
            {
                smoothedHorizontalSpeed = 0f;
                isWalking = false;
            }
            else
            {
                float horizontalSpeed = new Vector2(delta.x, delta.z).magnitude / dt;
                float verticalSpeed = Mathf.Abs(delta.y) / dt;
                if (verticalSpeed >= maxVerticalSpeedForWalk)
                {
                    horizontalSpeed = 0f;
                }

                float blend = 1f - Mathf.Exp(-speedSmoothing * dt);
                smoothedHorizontalSpeed = Mathf.Lerp(smoothedHorizontalSpeed, horizontalSpeed, blend);

                if (!isWalking && smoothedHorizontalSpeed >= startWalkSpeed)
                {
                    isWalking = true;
                }
                else if (isWalking && smoothedHorizontalSpeed <= stopWalkSpeed)
                {
                    isWalking = false;
                }
            }

            lastWorldPosition = currentPos;
        }

        bool desiredWalking = walkingOverride.HasValue
            ? walkingOverride.Value
            : (previewWalkInEditor || isWalking);

        if (targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsWalkingHash, desiredWalking);

            AnimatorStateInfo cur = targetAnimator.GetCurrentAnimatorStateInfo(0);
            bool isTrans = targetAnimator.IsInTransition(0);
            AnimatorStateInfo next = isTrans ? targetAnimator.GetNextAnimatorStateInfo(0) : default;

            if (cur.shortNameHash == WalkStateHash && !isTrans && desiredWalking)
            {
                float speedNorm = Mathf.Clamp01(smoothedHorizontalSpeed / Mathf.Max(0.1f, referenceWalkSpeed));
                float animSpeed = smoothedHorizontalSpeed < startWalkSpeed
                    ? 1.05f
                    : Mathf.Lerp(minAnimSpeed, maxAnimSpeed, speedNorm);
                targetAnimator.speed = Mathf.Clamp(animSpeed, minAnimSpeed, maxAnimSpeed);
            }
            else
            {
                targetAnimator.speed = 1f;
            }

            bool inSlug = cur.shortNameHash == AttackSlugStateHash || (isTrans && next.shortNameHash == AttackSlugStateHash);
            bool inMortar = cur.shortNameHash == AttackMortarStateHash || (isTrans && next.shortNameHash == AttackMortarStateHash);

            bool showFlash = false;
            if (inSlug)
            {
                float t = cur.shortNameHash == AttackSlugStateHash ? cur.normalizedTime : next.normalizedTime;
                showFlash = t >= 0.20f && t <= 0.56f;
            }
            else if (inMortar)
            {
                float t = cur.shortNameHash == AttackMortarStateHash ? cur.normalizedTime : next.normalizedTime;
                showFlash = t >= 0.30f && t <= 0.58f;
            }

            SetMuzzleFlashVisible(showFlash);
        }
        else
        {
            SetMuzzleFlashVisible(false);
        }
    }

    private void AnimateFuseFlicker()
    {
        if (!cachedFlameScales)
        {
            if (fuseFlameOuter != null) baseOuterFlameScale = fuseFlameOuter.localScale;
            if (fuseFlameCore != null) baseCoreFlameScale = fuseFlameCore.localScale;
            cachedFlameScales = true;
        }

        float pulseA = 1.0f + Mathf.Sin(Time.time * 18.0f) * 0.14f + Mathf.Cos(Time.time * 29.0f) * 0.08f;
        float pulseB = 1.0f + Mathf.Sin(Time.time * 22.0f + 1.2f) * 0.16f;
        if (fuseFlameOuter != null)
        {
            fuseFlameOuter.localScale = new Vector3(
                baseOuterFlameScale.x * (1f + (pulseA - 1f) * 0.6f),
                baseOuterFlameScale.y * pulseA,
                baseOuterFlameScale.z * (1f + (pulseA - 1f) * 0.6f));
        }
        if (fuseFlameCore != null)
        {
            fuseFlameCore.localScale = baseCoreFlameScale * pulseB;
        }
    }

    private void SetMuzzleFlashVisible(bool visible)
    {
        if (muzzleFlashRenderer != null && muzzleFlashRenderer.enabled != visible)
        {
            muzzleFlashRenderer.enabled = visible;
        }
    }

    private void ResolveReferencesIfMissing()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }
        if (muzzlePoint == null)
        {
            muzzlePoint = FindChildRecursive(transform, "BC_MuzzleFlash");
        }
        if (muzzleFlashRenderer == null && muzzlePoint != null)
        {
            muzzleFlashRenderer = muzzlePoint.GetComponent<Renderer>();
        }
        if (fuseFlameOuter == null)
        {
            fuseFlameOuter = FindChildRecursive(transform, "BC_FuseFlame_Outer");
        }
        if (fuseFlameCore == null)
        {
            fuseFlameCore = FindChildRecursive(transform, "BC_FuseFlame_Core");
        }
    }

    private static Transform FindChildRecursive(Transform root, string targetName)
    {
        if (root == null) return null;
        if (string.Equals(root.name, targetName, StringComparison.Ordinal)) return root;
        for (int i = 0; i < root.childCount; i++)
        {
            Transform hit = FindChildRecursive(root.GetChild(i), targetName);
            if (hit != null) return hit;
        }
        return null;
    }
}
