using UnityEngine;

/// <summary>
/// Drives the 3D Speed / Bunny Zombie's Animator states (Idle, WalkShuffle, BunnySlide,
/// AttackSlashR, AttackSlashL, AttackSlashBoth) with brisk agile playback.
/// </summary>
[DisallowMultipleComponent]
public class BunnyUnitAnimator : MonoBehaviour
{
    private static readonly int IsWalkingHash = Animator.StringToHash("IsWalking");
    private static readonly int IsSlidingHash = Animator.StringToHash("IsSliding");
    private static readonly int WalkStateHash = Animator.StringToHash("WalkShuffle");
    private static readonly int SlideEntryStateHash = Animator.StringToHash("BunnySlideEntry");
    private static readonly int SlideStateHash = Animator.StringToHash("BunnySlide");
    private static readonly int SlashRHash = Animator.StringToHash("AttackSlashR");
    private static readonly int SlashLHash = Animator.StringToHash("AttackSlashL");
    private static readonly int SlashBothHash = Animator.StringToHash("AttackSlashBoth");

    [SerializeField] public Animator targetAnimator;

    [Header("Walk Detection")]
    [SerializeField] private float startWalkSpeed = 0.22f;
    [SerializeField] private float stopWalkSpeed = 0.10f;
    [SerializeField] private float speedSmoothing = 14f;
    [SerializeField] private float referenceWalkSpeed = 6.2f;

    private Vector3 lastWorldPosition;
    private bool hasLastPosition;
    private float smoothedHorizontalSpeed;
    private bool isWalking;
    private bool isSliding;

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
        isSliding = false;
    }

    public void SetSliding(bool active)
    {
        ResolveReferencesIfMissing();
        if (isSliding == active) return;

        isSliding = active;
        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsSlidingHash, active);
            if (active)
            {
                targetAnimator.speed = 1f;
                int targetHash = targetAnimator.HasState(0, SlideEntryStateHash) ? SlideEntryStateHash : SlideStateHash;
                targetAnimator.CrossFadeInFixedTime(targetHash, 0.05f, 0, 0f);
            }
        }
    }

    public void TriggerSlash(int comboStep)
    {
        ResolveReferencesIfMissing();
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;

        targetAnimator.speed = 1.45f;
        if (comboStep == 2)
        {
            targetAnimator.CrossFadeInFixedTime(SlashLHash, 0.03f, 0, 0f);
        }
        else if (comboStep == 3)
        {
            targetAnimator.CrossFadeInFixedTime(SlashBothHash, 0.04f, 0, 0f);
        }
        else
        {
            targetAnimator.CrossFadeInFixedTime(SlashRHash, 0.03f, 0, 0f);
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
            targetAnimator.SetBool(IsWalkingHash, isWalking);
        }

        AnimatorStateInfo info = targetAnimator.GetCurrentAnimatorStateInfo(0);
        if (!targetAnimator.IsInTransition(0) && info.shortNameHash == WalkStateHash)
        {
            targetAnimator.speed = Mathf.Clamp(smoothedHorizontalSpeed / Mathf.Max(0.1f, referenceWalkSpeed), 0.85f, 1.85f);
        }
        else if (info.shortNameHash != SlashRHash && info.shortNameHash != SlashLHash && info.shortNameHash != SlashBothHash)
        {
            targetAnimator.speed = 1f;
        }
    }

    private void ResolveReferencesIfMissing()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }
    }
}
