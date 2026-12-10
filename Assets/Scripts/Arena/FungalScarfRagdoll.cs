using UnityEngine;

/// <summary>
/// Secondary damped spring-pendulum ragdoll solver for Shadowcap's 2-bone flowing scarf
/// (`Bone_Scarf1` -> `Bone_Scarf2`). Runs in LateUpdate after Animator so the scarf lags,
/// trails turns, lifts on falls, and whips organically during sprints and slashes.
/// </summary>
[DisallowMultipleComponent]
public class FungalScarfRagdoll : MonoBehaviour
{
    [Header("Scarf Spring Settings")]
    [SerializeField] private float springStiffness = 28f;
    [SerializeField] private float springDamping = 6.2f;
    [SerializeField] private float velocityDrag = 3.2f;
    [SerializeField] private float maxAngleDeg = 46f;

    private Transform scarfBone1;
    private Transform scarfBone2;
    private Quaternion restLocalRot1 = Quaternion.identity;
    private Quaternion restLocalRot2 = Quaternion.identity;
    private bool restCaptured;

    private Vector3 lastRootPos;
    private float lastRootYaw;
    private bool hasPrevState;

    private Vector3 angleOffset1; // x=pitch, y=yaw, z=roll in degrees
    private Vector3 angleVel1;
    private Vector3 angleOffset2;
    private Vector3 angleVel2;
    private float breezePhase;

    private void Awake()
    {
        ResolveBones();
    }

    private void OnEnable()
    {
        ResolveBones();
        lastRootPos = transform.position;
        lastRootYaw = transform.eulerAngles.y;
        hasPrevState = true;
        angleOffset1 = Vector3.zero;
        angleVel1 = Vector3.zero;
        angleOffset2 = Vector3.zero;
        angleVel2 = Vector3.zero;
    }

    private void LateUpdate()
    {
        if (!ResolveBones()) return;

        float dt = Mathf.Clamp(Time.deltaTime, 0.0005f, 0.045f);
        breezePhase = Mathf.Repeat(breezePhase + dt * 4.4f, Mathf.PI * 2f);

        Vector3 worldVel = Vector3.zero;
        float yawDelta = 0f;
        if (hasPrevState)
        {
            worldVel = (transform.position - lastRootPos) / dt;
            yawDelta = Mathf.DeltaAngle(lastRootYaw, transform.eulerAngles.y) / dt;
        }
        lastRootPos = transform.position;
        lastRootYaw = transform.eulerAngles.y;
        hasPrevState = true;

        // Convert root world velocity into local coordinates (Z = forward, X = right, Y = up)
        Vector3 localVel = transform.InverseTransformDirection(worldVel);
        float forwardSpeed = localVel.z;
        float rightSpeed = localVel.x;
        float upSpeed = localVel.y;

        // Wind & inertia force pulling scarf backward (-Z), opposite turn yaw, and opposite vertical velocity
        float breezePitch = Mathf.Sin(breezePhase) * 4.5f + Mathf.Cos(breezePhase * 1.7f) * 2.2f;
        float breezeYaw = Mathf.Cos(breezePhase * 0.85f) * 5.2f;

        Vector3 target1 = new Vector3(
            Mathf.Clamp(-forwardSpeed * 2.1f + upSpeed * 2.6f + breezePitch, -maxAngleDeg * 0.72f, maxAngleDeg * 0.72f),
            Mathf.Clamp(-rightSpeed * 3.0f - yawDelta * 0.14f + breezeYaw, -maxAngleDeg * 0.78f, maxAngleDeg * 0.78f),
            Mathf.Clamp(rightSpeed * 2.2f + yawDelta * 0.09f, -maxAngleDeg * 0.55f, maxAngleDeg * 0.55f));

        Vector3 target2 = new Vector3(
            Mathf.Clamp(angleOffset1.x * 0.85f - forwardSpeed * 2.9f + upSpeed * 3.8f + Mathf.Sin(breezePhase - 0.9f) * 7.5f, -maxAngleDeg, maxAngleDeg),
            Mathf.Clamp(angleOffset1.y * 0.90f - rightSpeed * 3.8f - yawDelta * 0.22f + Mathf.Cos(breezePhase - 1.1f) * 8.5f, -maxAngleDeg, maxAngleDeg),
            Mathf.Clamp(angleOffset1.z * 0.85f + rightSpeed * 2.8f + yawDelta * 0.12f, -maxAngleDeg * 0.75f, maxAngleDeg * 0.75f));

        StepSpring(ref angleOffset1, ref angleVel1, target1, springStiffness, springDamping, dt);
        StepSpring(ref angleOffset2, ref angleVel2, target2, springStiffness * 0.78f, springDamping * 0.82f, dt);

        // Layer simulated secondary motion softly on top of current Animator pose
        scarfBone1.localRotation = scarfBone1.localRotation * Quaternion.Euler(angleOffset1);
        scarfBone2.localRotation = scarfBone2.localRotation * Quaternion.Euler(angleOffset2);
        if (!restCaptured)
        {
            restLocalRot1 = scarfBone1.localRotation;
            restLocalRot2 = scarfBone2.localRotation;
            restCaptured = true;
        }
    }

    private void StepSpring(ref Vector3 pos, ref Vector3 vel, Vector3 target, float k, float d, float dt)
    {
        Vector3 accel = (target - pos) * k - vel * (d + velocityDrag * 0.15f);
        vel += accel * dt;
        pos += vel * dt;
        pos.x = Mathf.Clamp(pos.x, -maxAngleDeg, maxAngleDeg);
        pos.y = Mathf.Clamp(pos.y, -maxAngleDeg, maxAngleDeg);
        pos.z = Mathf.Clamp(pos.z, -maxAngleDeg, maxAngleDeg);
    }

    private bool ResolveBones()
    {
        if (scarfBone1 != null && scarfBone2 != null) return true;

        foreach (Transform t in GetComponentsInChildren<Transform>(true))
        {
            if (t.name == "Bone_Scarf1") scarfBone1 = t;
            else if (t.name == "Bone_Scarf2") scarfBone2 = t;
        }
        return scarfBone1 != null && scarfBone2 != null;
    }
}
