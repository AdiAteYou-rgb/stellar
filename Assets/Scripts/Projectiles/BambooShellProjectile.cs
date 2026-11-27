using UnityEngine;

/// <summary>
/// Parabolic mortar shell fired by Bamboo Cannon on the 2D wall, dealing AoE splash damage on impact.
/// </summary>
public class BambooShellProjectile : GridProjectileBase
{
    public float splashRadius = 2.6f;
    public float arcHeight = 1.85f;

    private Vector3 startPos;
    private Vector3 targetPos;
    private float flightDuration = 0.65f;
    private float elapsed = 0f;
    private bool exploded = false;

    private void Reset()
    {
        speed = 8.5f;
        damage = 55;
    }

    public void Initialize(GridManager manager, int laneRow, Vector3 start, Vector3 target, int directDamage, float aoeRadius)
    {
        gridManager = manager;
        row = laneRow;
        startPos = start;
        targetPos = new Vector3(target.x, target.y, start.z);
        damage = directDamage;
        splashRadius = aoeRadius;

        float dist = Vector2.Distance(new Vector2(startPos.x, startPos.y), new Vector2(targetPos.x, targetPos.y));
        flightDuration = Mathf.Clamp(dist / Mathf.Max(2f, speed), 0.42f, 1.0f);
        elapsed = 0f;
        exploded = false;
        transform.position = startPos;
    }

    protected override void MoveProjectile()
    {
        elapsed += Time.deltaTime;
        float t = Mathf.Clamp01(elapsed / Mathf.Max(0.05f, flightDuration));

        Vector3 prevPos = transform.position;
        Vector3 pos = Vector3.Lerp(startPos, targetPos, t);
        pos.y += arcHeight * 4f * t * (1f - t);
        transform.position = pos;

        Vector3 delta = pos - prevPos;
        if (delta.sqrMagnitude > 0.00001f)
        {
            float angle = Mathf.Atan2(delta.y, delta.x) * Mathf.Rad2Deg;
            transform.rotation = Quaternion.Euler(0f, 0f, angle);
        }
    }

    protected override bool TryHitTarget()
    {
        if (exploded) return true;
        if (elapsed < flightDuration) return false;

        exploded = true;
        for (int i = WallZombie.ActiveZombies.Count - 1; i >= 0; i--)
        {
            WallZombie z = WallZombie.ActiveZombies[i];
            if (z == null || !z.IsAlive) continue;

            float dist = Vector2.Distance(
                new Vector2(targetPos.x, targetPos.y),
                new Vector2(z.transform.position.x, z.transform.position.y));
            if (dist <= splashRadius)
            {
                int dmg = dist <= 1.25f ? damage : Mathf.RoundToInt(damage * 0.65f);
                z.TakeDamage(dmg);
            }
        }

        gridManager?.SpawnBambooBlastEffect(new Vector3(targetPos.x, targetPos.y, startPos.z - 0.05f), splashRadius);
        return true;
    }

    protected override bool IsOutOfBounds() => elapsed > flightDuration + 0.25f;
}
