using System;
using UnityEngine;

/// <summary>
/// Ballistic skillshot controller for Hazmat Zombie's primary Acid Splat shot.
/// Matches Bamboo's small bomb arc & gravity physics, then triggers an acid droplet burst
/// and leaves a green paint splat / tint on hit opponents, obstacles, walls, and terrain.
/// </summary>
public sealed class HazmatAcidProjectileFx : MonoBehaviour
{
    private Vector3 skillshotPos;
    private Vector3 skillshotVelocity;
    private float skillshotGravity = 19.0f;
    private float skillshotHitRadius = 0.28f;
    private float skillshotMaxLifetime = 3.0f;
    private Transform arenaRoot;

    private Func<Collider, bool> skillshotIgnoreCollider;
    private Func<Collider, bool> skillshotIsTargetHitbox;
    private Action<Vector3, bool> skillshotOnImpact;

    private float elapsed = 0f;
    private Vector3 baseScale = Vector3.one;
    private bool initialized;
    private bool completed;

    public void InitializeSkillshot(
        Vector3 startPos,
        Vector3 launchVelocity,
        float gravity,
        float hitRadius,
        float maxLifetime,
        Transform arenaRoot,
        Func<Collider, bool> ignoreCollider,
        Func<Collider, bool> isTargetHitbox,
        Action<Vector3, bool> onImpact)
    {
        this.skillshotPos = startPos;
        this.skillshotVelocity = launchVelocity;
        this.skillshotGravity = Mathf.Max(0f, gravity);
        this.skillshotHitRadius = Mathf.Clamp(hitRadius, 0.08f, 1.0f);
        this.skillshotMaxLifetime = Mathf.Clamp(maxLifetime, 0.25f, 6.0f);
        this.arenaRoot = arenaRoot;
        this.skillshotIgnoreCollider = ignoreCollider;
        this.skillshotIsTargetHitbox = isTargetHitbox;
        this.skillshotOnImpact = onImpact;
        this.baseScale = transform.localScale;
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
        if (elapsed >= skillshotMaxLifetime)
        {
            CompleteImpact(skillshotPos, Vector3.up, null, directHit: false);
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
            if (TryFindSkillshotHit(prevPos, dir, dist, out Vector3 hitPoint, out Vector3 hitNormal, out Collider hitCollider, out bool directHit))
            {
                skillshotPos = hitPoint;
                transform.position = hitPoint;
                CompleteImpact(hitPoint, hitNormal, hitCollider, directHit);
                return;
            }
        }

        if (nextPos.y <= 0.05f)
        {
            nextPos.y = 0.05f;
            skillshotPos = nextPos;
            transform.position = nextPos;
            CompleteImpact(nextPos, Vector3.up, null, directHit: false);
            return;
        }

        skillshotPos = nextPos;
        Vector3 orientDir = skillshotVelocity.sqrMagnitude > 0.001f ? skillshotVelocity.normalized : Vector3.forward;
        float wobble = Mathf.Sin(elapsed * 22f);
        transform.SetPositionAndRotation(skillshotPos, Quaternion.LookRotation(orientDir, Vector3.up));
        transform.localScale = new Vector3(
            baseScale.x * (1f - 0.08f * wobble),
            baseScale.y * (1f - 0.08f * wobble),
            baseScale.z * (1f + 0.16f * wobble));
    }

    private bool TryFindSkillshotHit(
        Vector3 origin,
        Vector3 dir,
        float distance,
        out Vector3 hitPoint,
        out Vector3 hitNormal,
        out Collider hitCollider,
        out bool directHit)
    {
        hitPoint = Vector3.zero;
        hitNormal = -dir;
        hitCollider = null;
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
            if (col.isTrigger && (skillshotIsTargetHitbox == null || !skillshotIsTargetHitbox(col))) continue;

            if (hits[i].distance < bestDist)
            {
                bestDist = hits[i].distance;
                hitPoint = hits[i].distance <= 0.001f ? origin : hits[i].point;
                hitNormal = hits[i].normal.sqrMagnitude > 0.001f ? hits[i].normal.normalized : -dir;
                hitCollider = col;
                directHit = skillshotIsTargetHitbox != null && skillshotIsTargetHitbox(col);
                found = true;
            }
        }

        return found;
    }

    private void CompleteImpact(Vector3 impactPos, Vector3 impactNormal, Collider hitCol, bool directHit)
    {
        if (completed) return;
        completed = true;

        ArenaVfxFactory.SpawnAcidSplatBurst(arenaRoot, impactPos, impactNormal);
        ArenaVfxFactory.SpawnGreenAcidPaintSplat(arenaRoot, impactPos, impactNormal, hitCol, directHit);

        skillshotOnImpact?.Invoke(impactPos, directHit);
        Destroy(gameObject);
    }
}
