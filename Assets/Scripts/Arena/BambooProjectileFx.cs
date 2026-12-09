using UnityEngine;

/// <summary>
/// Animates 3D Bamboo Slug (fast flat spin) and Bamboo Mortar Shell (parabolic artillery arc)
/// projectiles from cannon muzzle to impact point, then triggers the 3D explosion burst.
/// </summary>
public sealed class BambooProjectileFx : MonoBehaviour
{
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

    public void Initialize(Vector3 start, Vector3 end, bool isMortar, Transform arenaRoot, float blastScale)
    {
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
            this.duration = Mathf.Clamp(dist / 95f, 0.07f, 0.16f);
            this.arcHeight = 0f;
            this.spinRate = 720f;
        }

        elapsed = 0f;
        rollAngle = 0f;
        initialized = true;
        completed = false;

        if (dist < 0.05f)
        {
            CompleteImpact();
            return;
        }

        ApplyFrame(0f);
    }

    private void Update()
    {
        if (!initialized || completed) return;

        elapsed += Time.deltaTime;
        float t = Mathf.Clamp01(elapsed / Mathf.Max(0.01f, duration));
        rollAngle += spinRate * Time.deltaTime;
        ApplyFrame(t);

        if (t >= 1f)
        {
            CompleteImpact();
        }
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

    private void CompleteImpact()
    {
        if (completed) return;
        completed = true;

        if (blastScale > 0f)
        {
            ArenaVfxFactory.SpawnBambooExplosion(arenaRoot, endPos, blastScale);
        }

        Destroy(gameObject);
    }
}
