using System;
using UnityEngine;

/// <summary>
/// Drives 3D Bamboo projectiles in two modes:
/// 1. Fixed end-point flight (Initialize) used by Mortar / remote legacy arcs.
/// 2. Real-time ballistic gravity skillshot (InitializeSkillshot) with frame SphereCast hit detection
///    and small explosion trigger on impact.
/// </summary>
public sealed class BambooProjectileFx : MonoBehaviour
{
    private enum FlightMode
    {
        FixedArc,
        BallisticSkillshot
    }

    private FlightMode mode = FlightMode.FixedArc;
    private Vector3 startPos;
    private Vector3 endPos;
    private bool isMortar;
    private Transform arenaRoot;
    private float blastScale;

    private float duration = 0.12f;
    private float arcHeight = 0f;
    private float spinRate = 720f;
    private float rollAngle = 0f;
    private float elapsed = 0f;
    private Vector3 baseScale = Vector3.one;
    private bool initialized;
    private bool completed;

    // Ballistic Skillshot state
    private Vector3 skillshotPos;
    private Vector3 skillshotVelocity;
    private float skillshotGravity = 18f;
    private float skillshotHitRadius = 0.28f;
    private float skillshotMaxLifetime = 2.8f;
    private Func<Collider, bool> skillshotIgnoreCollider;
    private Func<Collider, bool> skillshotIsTargetHitbox;
    private Action<Vector3, bool> skillshotOnImpact;

    public void Initialize(Vector3 start, Vector3 end, bool isMortar, Transform arenaRoot, float blastScale)
    {
        this.mode = FlightMode.FixedArc;
        this.startPos = start;
        this.endPos = end;
        this.isMortar = isMortar;
        this.arenaRoot = arenaRoot;
        this.blastScale = blastScale;
        this.baseScale = transform.localScale;

        float dist = Vector3.Distance(start, end);
        if (isMortar)
        {
            this.duration = Mathf.Clamp(dist / 42f, 0.18f, 0.36f);
            this.arcHeight = Mathf.Clamp(dist * 0.22f, 1.3f, 5.2f);
            this.spinRate = 420f;
        }
        else
        {
            this.duration = Mathf.Clamp(dist / 58f, 0.10f, 0.24f);
            this.arcHeight = Mathf.Clamp(dist * 0.035f, 0.10f, 0.55f);
            this.spinRate = 720f;
        }

        elapsed = 0f;
        rollAngle = 0f;
        initialized = true;
        completed = false;

        if (dist < 0.05f)
        {
            CompleteImpact(endPos, directHit: false);
            return;
        }

        ApplyFrame(0f);
    }

    public void InitializeSkillshot(
        Vector3 startPos,
        Vector3 launchVelocity,
        float gravity,
        float hitRadius,
        float maxLifetime,
        Transform arenaRoot,
        float blastScale,
        Func<Collider, bool> ignoreCollider,
        Func<Collider, bool> isTargetHitbox,
        Action<Vector3, bool> onImpact)
    {
        this.mode = FlightMode.BallisticSkillshot;
        this.skillshotPos = startPos;
        this.skillshotVelocity = launchVelocity;
        this.skillshotGravity = Mathf.Max(0f, gravity);
        this.skillshotHitRadius = Mathf.Clamp(hitRadius, 0.08f, 1.0f);
        this.skillshotMaxLifetime = Mathf.Clamp(maxLifetime, 0.25f, 6.0f);
        this.arenaRoot = arenaRoot;
        this.blastScale = blastScale;
        this.skillshotIgnoreCollider = ignoreCollider;
        this.skillshotIsTargetHitbox = isTargetHitbox;
        this.skillshotOnImpact = onImpact;
        this.baseScale = transform.localScale;
        this.spinRate = 820f;
        this.rollAngle = 0f;
        this.elapsed = 0f;
        this.initialized = true;
        this.completed = false;

        Vector3 dir = launchVelocity.sqrMagnitude > 0.001f ? launchVelocity.normalized : Vector3.forward;
        transform.SetPositionAndRotation(startPos, Quaternion.LookRotation(dir, Vector3.up));
    }

    private void Update()
    {
        if (!initialized || completed) return;

        float dt = Mathf.Min(Time.deltaTime, 0.05f);
        elapsed += dt;
        rollAngle += spinRate * dt;

        if (mode == FlightMode.BallisticSkillshot)
        {
            UpdateSkillshot(dt);
            return;
        }

        float t = Mathf.Clamp01(elapsed / Mathf.Max(0.01f, duration));
        ApplyFrame(t);

        if (t >= 1f)
        {
            CompleteImpact(endPos, directHit: false);
        }
    }

    private void UpdateSkillshot(float dt)
    {
        if (elapsed >= skillshotMaxLifetime)
        {
            CompleteImpact(skillshotPos, directHit: false);
            return;
        }

        Vector3 prevPos = skillshotPos;
        Vector3 prevVel = skillshotVelocity;
        skillshotVelocity.y -= skillshotGravity * dt;
        Vector3 nextPos = prevPos + (prevVel + skillshotVelocity) * (0.5f * dt);

        Vector3 step = nextPos - prevPos;
        float dist = step.magnitude;
        if (dist > 0.0001f)
        {
            Vector3 dir = step / dist;
            if (TryFindSkillshotHit(prevPos, dir, dist, out Vector3 hitPoint, out bool directHit))
            {
                skillshotPos = hitPoint;
                transform.position = hitPoint;
                CompleteImpact(hitPoint, directHit);
                return;
            }
        }

        // Arena ground / rim boundary floor check
        if (nextPos.y <= 0.14f)
        {
            nextPos.y = 0.14f;
            skillshotPos = nextPos;
            transform.position = nextPos;
            CompleteImpact(nextPos, directHit: false);
            return;
        }

        skillshotPos = nextPos;
        Vector3 orientDir = skillshotVelocity.sqrMagnitude > 0.001f ? skillshotVelocity.normalized : Vector3.forward;
        transform.SetPositionAndRotation(skillshotPos, Quaternion.LookRotation(orientDir, Vector3.up) * Quaternion.Euler(0f, 0f, rollAngle));
    }

    private bool TryFindSkillshotHit(Vector3 origin, Vector3 dir, float distance, out Vector3 hitPoint, out bool directHit)
    {
        hitPoint = Vector3.zero;
        directHit = false;

        RaycastHit[] hits = Physics.SphereCastAll(origin, skillshotHitRadius, dir, distance, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Collide);
        if (hits == null || hits.Length == 0) return false;

        float bestDist = float.MaxValue;
        bool found = false;
        for (int i = 0; i < hits.Length; i++)
        {
            Collider col = hits[i].collider;
            if (col == null) continue;
            if (skillshotIgnoreCollider != null && skillshotIgnoreCollider(col)) continue;

            // Ignore self-created visual trigger hulls
            if (col.isTrigger && (skillshotIsTargetHitbox == null || !skillshotIsTargetHitbox(col))) continue;

            if (hits[i].distance < bestDist)
            {
                bestDist = hits[i].distance;
                hitPoint = hits[i].distance <= 0.001f ? origin : hits[i].point;
                directHit = skillshotIsTargetHitbox != null && skillshotIsTargetHitbox(col);
                found = true;
            }
        }

        return found;
    }

    private void ApplyFrame(float t)
    {
        Vector3 pos = SamplePosition(t);
        float nextT = Mathf.Min(1f, t + 0.03f);
        float prevT = Mathf.Max(0f, t - 0.03f);
        Vector3 tangent = SamplePosition(nextT) - SamplePosition(prevT);
        if (tangent.sqrMagnitude < 0.00001f)
        {
            tangent = endPos - startPos;
        }

        Vector3 dir = tangent.sqrMagnitude > 0.00001f ? tangent.normalized : Vector3.forward;
        Quaternion orient = Quaternion.LookRotation(dir, Vector3.up) * Quaternion.Euler(0f, 0f, rollAngle);
        transform.SetPositionAndRotation(pos, orient);

        if (isMortar)
        {
            float swell = 1.0f + 0.18f * Mathf.Sin(t * Mathf.PI);
            transform.localScale = baseScale * swell;
        }
    }

    private Vector3 SamplePosition(float t)
    {
        Vector3 p = Vector3.Lerp(startPos, endPos, t);
        if (arcHeight > 0f)
        {
            p.y += 4f * arcHeight * t * (1f - t);
        }
        return p;
    }

    private void CompleteImpact(Vector3 impactPos, bool directHit)
    {
        if (completed) return;
        completed = true;

        if (blastScale > 0f)
        {
            ArenaVfxFactory.SpawnBambooExplosion(arenaRoot, impactPos, blastScale);
        }

        skillshotOnImpact?.Invoke(impactPos, directHit);
        Destroy(gameObject);
    }
}
