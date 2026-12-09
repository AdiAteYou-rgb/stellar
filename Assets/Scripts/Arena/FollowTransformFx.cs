using UnityEngine;

/// <summary>
/// Keeps spawned front-facing VFX (such as melee claw slashes or durian spike bashes)
/// locked to the attacker's transform or camera in front of them as they move and turn.
/// </summary>
public sealed class FollowTransformFx : MonoBehaviour
{
    private Transform followTarget;
    private Vector3 localOffset;
    private Quaternion localRotationOffset = Quaternion.identity;
    private bool initialized;

    public void Initialize(Transform target, Vector3 offset, Quaternion rotationOffset)
    {
        followTarget = target;
        localOffset = offset;
        localRotationOffset = rotationOffset;
        initialized = true;
        ApplyFollow();
    }

    private void LateUpdate()
    {
        ApplyFollow();
    }

    private void ApplyFollow()
    {
        if (!initialized || followTarget == null) return;

        // Use rotation-only offset so non-unit parent scale never distorts front distance.
        Vector3 worldPos = followTarget.position + followTarget.rotation * localOffset;
        Quaternion worldRot = followTarget.rotation * localRotationOffset;
        transform.SetPositionAndRotation(worldPos, worldRot);
    }
}
