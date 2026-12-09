using System;
using UnityEngine;

/// <summary>
/// Drives Rose's 3D animations (Idle, WalkWobble, AttackNormal, AttackLaser),
/// controls visibility of her baked rosebud charge core & laser meshes, and exposes world muzzle positions.
/// </summary>
[DisallowMultipleComponent]
public class RoseUnitAnimator : MonoBehaviour
{
    private static readonly int IsWalkingHash = Animator.StringToHash("IsWalking");
    private static readonly int AttackNormalHash = Animator.StringToHash("AttackNormal");
    private static readonly int AttackLaserHash = Animator.StringToHash("AttackLaser");
    private static readonly int WalkStateHash = Animator.StringToHash("WalkWobble");
    private static readonly int AttackLaserStateHash = Animator.StringToHash("AttackLaser");

    [Header("Animator & Muzzle Targets")]
    [SerializeField] public Animator targetAnimator;
    [SerializeField] public Transform armMuzzlePoint;
    [SerializeField] public Transform laserMuzzlePoint;

    [Header("Baked Laser Meshes")]
    [SerializeField] public Renderer laserCoreRenderer;
    [SerializeField] public Renderer laserFlareRenderer;
    [SerializeField] public Renderer laserInnerBeamRenderer;
    [SerializeField] public bool useExternalBeamVfx = true;

    [Header("Walk Detection Thresholds")]
    [SerializeField] private float startWalkSpeed = 0.22f;
    [SerializeField] private float stopWalkSpeed = 0.10f;
    [SerializeField] private float maxVerticalSpeedForWalk = 1.8f;
    [SerializeField] private float speedSmoothing = 14f;

    [Header("Walk Playback Speed Scaling")]
    [SerializeField] private float referenceWalkSpeed = 5.5f;
    [SerializeField] private float minAnimSpeed = 0.95f;
    [SerializeField] private float maxAnimSpeed = 1.40f;

    [Header("Testing / Debug")]
    [SerializeField] private bool previewWalkInEditor = false;

    private Vector3 lastWorldPosition;
    private bool hasLastPosition;
    private float smoothedHorizontalSpeed;
    private bool isWalking;
    private bool? walkingOverride;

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

        SetLaserRenderers(showCore: false, showBeam: false);
    }

    public void SetWalkingOverride(bool? forceWalking)
    {
        walkingOverride = forceWalking;
    }

    public void TriggerNormalAttack()
    {
        ResolveReferencesIfMissing();
        useExternalBeamVfx = true;
        SetLaserRenderers(showCore: false, showBeam: false);
        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.speed = 1f;
            targetAnimator.CrossFadeInFixedTime(AttackNormalHash, 0.06f, 0, 0f);
        }
    }

    public void TriggerLaserAttack(float normalizedStartTime = 0f, bool showBakedStubBeam = false)
    {
        ResolveReferencesIfMissing();
        useExternalBeamVfx = !showBakedStubBeam;
        float clampedStart = Mathf.Clamp01(normalizedStartTime);
        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.speed = 1f;
            targetAnimator.CrossFadeInFixedTime(AttackLaserHash, 0.06f, 0, clampedStart);
        }

        bool showCoreNow = clampedStart >= 0.14f && clampedStart <= 0.78f;
        bool showBeamNow = !useExternalBeamVfx && clampedStart >= 0.30f && clampedStart <= 0.72f;
        SetLaserRenderers(showCoreNow, showBeamNow);
    }

    public Vector3 GetArmMuzzleWorldPosition()
    {
        if (armMuzzlePoint != null)
        {
            return armMuzzlePoint.position;
        }
        return transform.position + transform.up * 0.15f + transform.right * 0.35f + transform.forward * 0.45f;
    }

    public Vector3 GetLaserMuzzleWorldPosition()
    {
        if (laserMuzzlePoint != null)
        {
            return laserMuzzlePoint.position;
        }
        return transform.position + transform.up * 0.43f + transform.forward * 0.30f;
    }

    private void LateUpdate()
    {
        ResolveReferencesIfMissing();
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
                    ? 1.08f
                    : Mathf.Lerp(minAnimSpeed, maxAnimSpeed, speedNorm);
                targetAnimator.speed = Mathf.Clamp(animSpeed, minAnimSpeed, maxAnimSpeed);
            }
            else
            {
                targetAnimator.speed = 1f;
            }

            bool inLaser = (cur.shortNameHash == AttackLaserStateHash)
                        || (isTrans && next.shortNameHash == AttackLaserStateHash);
            float t = (cur.shortNameHash == AttackLaserStateHash)
                ? cur.normalizedTime
                : (isTrans ? next.normalizedTime : 0f);

            bool showCore = inLaser && t >= 0.14f && t <= 0.78f;
            bool showBeam = inLaser && !useExternalBeamVfx && t >= 0.30f && t <= 0.72f;
            SetLaserRenderers(showCore, showBeam);
        }
        else
        {
            SetLaserRenderers(showCore: false, showBeam: false);
        }
    }

    private void SetLaserRenderers(bool showCore, bool showBeam)
    {
        if (laserCoreRenderer != null && laserCoreRenderer.enabled != showCore)
        {
            laserCoreRenderer.enabled = showCore;
        }
        if (laserFlareRenderer != null && laserFlareRenderer.enabled != showBeam)
        {
            laserFlareRenderer.enabled = showBeam;
        }
        if (laserInnerBeamRenderer != null && laserInnerBeamRenderer.enabled != showBeam)
        {
            laserInnerBeamRenderer.enabled = showBeam;
        }
    }

    private void ResolveReferencesIfMissing()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }

        if (armMuzzlePoint == null)
        {
            armMuzzlePoint = FindChildRecursive(transform, "RS_WristCrystal");
        }
        if (laserMuzzlePoint == null)
        {
            laserMuzzlePoint = FindChildRecursive(transform, "RS_LaserCore");
        }
        if (laserCoreRenderer == null && laserMuzzlePoint != null)
        {
            laserCoreRenderer = laserMuzzlePoint.GetComponent<Renderer>();
        }
        if (laserFlareRenderer == null)
        {
            Transform flare = FindChildRecursive(transform, "RS_LaserFlare");
            if (flare != null) laserFlareRenderer = flare.GetComponent<Renderer>();
        }
        if (laserInnerBeamRenderer == null)
        {
            Transform inner = FindChildRecursive(transform, "RS_LaserInnerBeam");
            if (inner != null) laserInnerBeamRenderer = inner.GetComponent<Renderer>();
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
