using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Drives the 3D Hazmat Zombie's Animator states (Idle, WalkShuffle, AttackAcidShot,
/// AttackBioCharge, AttackBioFire), resolves its Acid Blaster muzzle world position,
/// and pulses/rotates the strong-attack Gun Aura during Bio-Disruptor charge-up.
/// </summary>
[DisallowMultipleComponent]
public class HazmatUnitAnimator : MonoBehaviour
{
    private static readonly int IsWalkingHash = Animator.StringToHash("IsWalking");
    private static readonly int IsChargingBioHash = Animator.StringToHash("IsChargingBio");
    private static readonly int WalkStateHash = Animator.StringToHash("WalkShuffle");
    private static readonly int AcidShotStateHash = Animator.StringToHash("AttackAcidShot");
    private static readonly int BioChargeStateHash = Animator.StringToHash("AttackBioCharge");
    private static readonly int BioFireStateHash = Animator.StringToHash("AttackBioFire");

    [SerializeField] public Animator targetAnimator;

    [Header("Walk Detection")]
    [SerializeField] private float startWalkSpeed = 0.22f;
    [SerializeField] private float stopWalkSpeed = 0.10f;
    [SerializeField] private float speedSmoothing = 14f;
    [SerializeField] private float referenceWalkSpeed = 5.2f;

    private Vector3 lastWorldPosition;
    private bool hasLastPosition;
    private float smoothedHorizontalSpeed;
    private bool isWalking;
    private bool isChargingBio;
    private float bioChargeElapsed;
    private float bioFireFlashTimer;

    private Transform muzzleTransform;
    private readonly List<Renderer> auraRenderers = new List<Renderer>();
    private readonly List<Transform> auraTransforms = new List<Transform>();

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
        isChargingBio = false;
        bioChargeElapsed = 0f;
        bioFireFlashTimer = 0f;
        SetAuraVisible(false);
    }

    public Vector3 GetMuzzleWorldPosition()
    {
        ResolveReferencesIfMissing();
        if (muzzleTransform != null)
        {
            return muzzleTransform.position;
        }
        return transform.position + transform.up * 0.10f + transform.forward * 0.88f;
    }

    public void TriggerAcidShot()
    {
        ResolveReferencesIfMissing();
        SetBioCharging(false);
        bioFireFlashTimer = 0f;
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;

        targetAnimator.speed = 1.15f;
        targetAnimator.CrossFadeInFixedTime(AcidShotStateHash, 0.04f, 0, 0f);
    }

    public void SetBioCharging(bool active)
    {
        ResolveReferencesIfMissing();
        if (isChargingBio == active) return;

        isChargingBio = active;
        if (active)
        {
            bioChargeElapsed = 0f;
        }
        SetAuraVisible(active || bioFireFlashTimer > 0f);

        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsChargingBioHash, active);
            if (active)
            {
                targetAnimator.speed = 1.2f;
                targetAnimator.CrossFadeInFixedTime(BioChargeStateHash, 0.06f, 0, 0f);
            }
        }
    }

    public void TriggerBioFire()
    {
        ResolveReferencesIfMissing();
        isChargingBio = false;
        bioChargeElapsed = 0f;
        bioFireFlashTimer = 0.16f;
        SetAuraVisible(true);

        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;

        targetAnimator.SetBool(IsChargingBioHash, false);
        targetAnimator.speed = 1.05f;
        targetAnimator.CrossFadeInFixedTime(BioFireStateHash, 0.04f, 0, 0f);
    }

    private void LateUpdate()
    {
        ResolveReferencesIfMissing();

        float dt = Time.deltaTime;
        Vector3 currentPos = transform.position;
        if (!hasLastPosition)
        {
            lastWorldPosition = currentPos;
            hasLastPosition = true;
        }

        if (dt > 0.0001f)
        {
            float instantSpeed = new Vector2(currentPos.x - lastWorldPosition.x, currentPos.z - lastWorldPosition.z).magnitude / dt;
            smoothedHorizontalSpeed = Mathf.Lerp(smoothedHorizontalSpeed, instantSpeed, 1f - Mathf.Exp(-speedSmoothing * dt));
        }
        lastWorldPosition = currentPos;

        bool nextWalking = isWalking
            ? smoothedHorizontalSpeed > stopWalkSpeed
            : smoothedHorizontalSpeed > startWalkSpeed;

        if (nextWalking != isWalking)
        {
            isWalking = nextWalking;
            if (targetAnimator != null)
            {
                targetAnimator.SetBool(IsWalkingHash, isWalking);
            }
        }

        if (targetAnimator != null)
        {
            AnimatorStateInfo info = targetAnimator.GetCurrentAnimatorStateInfo(0);
            if (!targetAnimator.IsInTransition(0) && info.shortNameHash == WalkStateHash)
            {
                targetAnimator.speed = Mathf.Clamp(smoothedHorizontalSpeed / Mathf.Max(0.1f, referenceWalkSpeed), 0.75f, 1.55f);
            }
            else if (!isChargingBio && bioFireFlashTimer <= 0f)
            {
                targetAnimator.speed = 1f;
            }
        }

        if (bioFireFlashTimer > 0f)
        {
            bioFireFlashTimer = Mathf.Max(0f, bioFireFlashTimer - dt);
        }

        bool showAura = isChargingBio || bioFireFlashTimer > 0f;
        SetAuraVisible(showAura);
        if (showAura)
        {
            bioChargeElapsed += dt;
            float pulse = isChargingBio
                ? (1.0f + 0.18f * Mathf.Sin(bioChargeElapsed * 24f))
                : Mathf.Lerp(0.25f, 1.45f, bioFireFlashTimer / 0.16f);

            for (int i = 0; i < auraTransforms.Count; i++)
            {
                Transform t = auraTransforms[i];
                if (t == null) continue;
                float spinDir = (i % 2 == 0) ? 1f : -1.35f;
                t.localRotation *= Quaternion.Euler(0f, 0f, dt * 420f * spinDir);
                t.localScale = Vector3.one * pulse;
            }
        }
    }

    private void SetAuraVisible(bool visible)
    {
        for (int i = 0; i < auraRenderers.Count; i++)
        {
            if (auraRenderers[i] != null && auraRenderers[i].enabled != visible)
            {
                auraRenderers[i].enabled = visible;
            }
        }
    }

    private void ResolveReferencesIfMissing()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }

        if (muzzleTransform == null || auraRenderers.Count == 0)
        {
            auraRenderers.Clear();
            auraTransforms.Clear();

            foreach (Transform t in GetComponentsInChildren<Transform>(true))
            {
                if (string.Equals(t.name, "HZ_BlasterNozzle", StringComparison.Ordinal))
                {
                    muzzleTransform = t;
                }
                else if (t.name.StartsWith("HZ_GunAura_", StringComparison.Ordinal))
                {
                    auraTransforms.Add(t);
                    if (t.TryGetComponent<Renderer>(out var r))
                    {
                        auraRenderers.Add(r);
                    }
                }
            }
        }
    }
}
