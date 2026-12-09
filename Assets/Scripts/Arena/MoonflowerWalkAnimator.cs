using UnityEngine;

/// <summary>
/// Plays Moonflower's 3D left/right wobble walk animation only while the character
/// is actually moving horizontally on the ground, returning smoothly to upright Idle when stopped.
/// </summary>
[DisallowMultipleComponent]
public class MoonflowerWalkAnimator : MonoBehaviour
{
    private static readonly int IsWalkingHash = Animator.StringToHash("IsWalking");

    [Header("Animator Target")]
    [SerializeField] public Animator targetAnimator;

    [Header("Walk Detection Thresholds")]
    [SerializeField] private float startWalkSpeed = 0.22f;
    [SerializeField] private float stopWalkSpeed = 0.10f;
    [SerializeField] private float maxVerticalSpeedForWalk = 1.8f;
    [SerializeField] private float speedSmoothing = 14f;

    [Header("Playback Speed Scaling")]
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
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }
    }

    private void Awake()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
        }
    }

    private void OnEnable()
    {
        lastWorldPosition = transform.position;
        hasLastPosition = true;
        smoothedHorizontalSpeed = 0f;
        isWalking = false;

        if (targetAnimator != null && targetAnimator.runtimeAnimatorController != null)
        {
            targetAnimator.SetBool(IsWalkingHash, previewWalkInEditor);
            targetAnimator.speed = 1f;
        }
    }

    /// <summary>
    /// Optional runtime override for cutscenes/testing. Pass null to resume automatic speed detection.
    /// </summary>
    public void SetWalkingOverride(bool? forceWalking)
    {
        walkingOverride = forceWalking;
    }

    private void LateUpdate()
    {
        if (targetAnimator == null)
        {
            targetAnimator = GetComponentInChildren<Animator>(true);
            if (targetAnimator == null) return;
        }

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
                // Treat large single-frame jumps as teleports rather than walking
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
        }

        if (desiredWalking)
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
    }
}
