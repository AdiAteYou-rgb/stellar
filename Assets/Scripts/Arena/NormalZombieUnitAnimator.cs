using System;
using UnityEngine;

/// <summary>
/// Drives the 3D Normal Zombie's Animator states (Idle, WalkShuffle, FeralLunge,
/// AttackSlashR, AttackSlashL, AttackSlashBoth) and toggles its trailing Feral Lunge wind VFX.
/// </summary>
[DisallowMultipleComponent]
public class NormalZombieUnitAnimator : MonoBehaviour
{
    private static readonly int IsWalkingHash = Animator.StringToHash("IsWalking");
    private static readonly int IsLungingHash = Animator.StringToHash("IsLunging");
    private static readonly int SlashRHash = Animator.StringToHash("SlashR");
    private static readonly int SlashLHash = Animator.StringToHash("SlashL");
    private static readonly int SlashBothHash = Animator.StringToHash("SlashBoth");
    private static readonly int WalkStateHash = Animator.StringToHash("WalkShuffle");
    private static readonly int LungeStateHash = Animator.StringToHash("FeralLunge");

    [Header("Animator & Wind VFX")]
    [SerializeField] public Animator targetAnimator;
    [SerializeField] public GameObject windTrailObject;

    [Header("Walk Detection")]
    [SerializeField] private float startWalkSpeed = 0.22f;
    [SerializeField] private float stopWalkSpeed = 0.10f;
    [SerializeField] private float speedSmoothing = 14f;
    [SerializeField] private float referenceWalkSpeed = 5.0f;

    private Vector3 lastWorldPosition;
    private bool hasLastPosition;
    private float smoothedHorizontalSpeed;
    private bool isWalking;
    private bool isLunging;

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
        isLunging = false;
        SetWindVisible(false);
    }

    public void SetFeralLunging(bool active)
    {
        ResolveReferencesIfMissing();
        if (isLunging == active) return;

        isLunging = active;
        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsLungingHash, active);
            if (active)
            {
                targetAnimator.speed = 1f;
                targetAnimator.CrossFadeInFixedTime(LungeStateHash, 0.05f, 0, 0.08f);
            }
        }
        SetWindVisible(active);
    }

    public void TriggerSlash(int comboStep)
    {
        ResolveReferencesIfMissing();
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;

        targetAnimator.speed = 1f;
        if (comboStep == 2)
        {
            targetAnimator.CrossFadeInFixedTime(SlashLHash, 0.04f, 0, 0f);
        }
        else if (comboStep == 3)
        {
            targetAnimator.CrossFadeInFixedTime(SlashBothHash, 0.05f, 0, 0f);
        }
        else
        {
            targetAnimator.CrossFadeInFixedTime(SlashRHash, 0.04f, 0, 0f);
        }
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

        if (targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsWalkingHash, isWalking && !isLunging);
            targetAnimator.SetBool(IsLungingHash, isLunging);

            AnimatorStateInfo cur = targetAnimator.GetCurrentAnimatorStateInfo(0);
            if (cur.shortNameHash == WalkStateHash && isWalking && !isLunging)
            {
                float speedNorm = Mathf.Clamp01(smoothedHorizontalSpeed / Mathf.Max(0.1f, referenceWalkSpeed));
                targetAnimator.speed = Mathf.Lerp(0.95f, 1.40f, speedNorm);
            }
            else
            {
                targetAnimator.speed = 1f;
            }
        }
    }

    private void SetWindVisible(bool visible)
    {
        if (windTrailObject != null && windTrailObject.activeSelf != visible)
        {
            windTrailObject.SetActive(visible);
        }
    }

    private void ResolveReferencesIfMissing()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }
        if (windTrailObject == null)
        {
            Transform hit = FindChildRecursive(transform, "FeralLungeWindTrail");
            if (hit != null) windTrailObject = hit.gameObject;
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
