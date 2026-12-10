using UnityEngine;

/// <summary>
/// Drives the 3D Shadowcap Assassin Animator states (Idle, RunSprint, AttackSlashCombo,
/// ShadowBurrowAmbush) cleanly from world locomotion & combat cues.
/// </summary>
[DisallowMultipleComponent]
public class FungalAssassinUnitAnimator : MonoBehaviour
{
    private static readonly int IsSprintingHash = Animator.StringToHash("IsSprinting");
    private static readonly int IsBurrowedHash = Animator.StringToHash("IsBurrowed");
    private static readonly int IdleStateHash = Animator.StringToHash("Idle");
    private static readonly int SprintStateHash = Animator.StringToHash("RunSprint");
    private static readonly int SlashStateHash = Animator.StringToHash("AttackSlashCombo");
    private static readonly int BurrowStateHash = Animator.StringToHash("ShadowBurrowAmbush");

    [SerializeField] public Animator targetAnimator;
    [SerializeField] private float startSprintSpeed = 0.25f;
    [SerializeField] private float stopSprintSpeed = 0.12f;

    private Vector3 lastWorldPos;
    private bool hasLastPos;
    private float smoothedSpeed;
    private bool isSprinting;
    private bool isBurrowed;

    private void Reset()
    {
        ResolveAnimator();
    }

    private void Awake()
    {
        ResolveAnimator();
    }

    private void OnEnable()
    {
        ResolveAnimator();
        lastWorldPos = transform.position;
        hasLastPos = true;
        smoothedSpeed = 0f;
        isSprinting = false;
        isBurrowed = false;
        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsSprintingHash, false);
            targetAnimator.SetBool(IsBurrowedHash, false);
        }
    }

    public void SetBurrowed(bool burrowed)
    {
        ResolveAnimator();
        if (isBurrowed == burrowed) return;
        isBurrowed = burrowed;
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;

        targetAnimator.SetBool(IsBurrowedHash, burrowed);
        if (burrowed)
        {
            targetAnimator.speed = 1.1f;
            targetAnimator.CrossFadeInFixedTime(BurrowStateHash, 0.06f, 0, 0.25f);
        }
        else
        {
            targetAnimator.speed = 1.2f;
            targetAnimator.CrossFadeInFixedTime(BurrowStateHash, 0.04f, 0, 0.68f);
        }
    }

    public void TriggerSlash()
    {
        ResolveAnimator();
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;
        targetAnimator.speed = 1.45f;
        targetAnimator.CrossFadeInFixedTime(SlashStateHash, 0.04f, 0, 0f);
    }

    public void TriggerAmbushErupt()
    {
        isBurrowed = false;
        ResolveAnimator();
        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;
        targetAnimator.SetBool(IsBurrowedHash, false);
        targetAnimator.speed = 1.35f;
        targetAnimator.CrossFadeInFixedTime(BurrowStateHash, 0.03f, 0, 0.65f);
    }

    private void Update()
    {
        ResolveAnimator();
        float dt = Mathf.Max(0.0001f, Time.deltaTime);
        if (hasLastPos)
        {
            Vector3 d = transform.position - lastWorldPos;
            d.y = 0f;
            float instant = d.magnitude / dt;
            smoothedSpeed = Mathf.Lerp(smoothedSpeed, instant, 1f - Mathf.Exp(-14f * dt));
        }
        lastWorldPos = transform.position;
        hasLastPos = true;

        bool nextSprint = isSprinting ? (smoothedSpeed > stopSprintSpeed) : (smoothedSpeed > startSprintSpeed);
        isSprinting = nextSprint;

        if (targetAnimator == null || targetAnimator.runtimeAnimatorController == null) return;
        targetAnimator.SetBool(IsSprintingHash, isSprinting);

        AnimatorStateInfo state = targetAnimator.GetCurrentAnimatorStateInfo(0);
        if (!targetAnimator.IsInTransition(0) && (state.shortNameHash == IdleStateHash || state.shortNameHash == SprintStateHash))
        {
            targetAnimator.speed = isSprinting ? Mathf.Clamp(0.85f + smoothedSpeed * 0.14f, 0.9f, 1.9f) : 1.0f;
        }
    }

    private void ResolveAnimator()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }
    }
}
