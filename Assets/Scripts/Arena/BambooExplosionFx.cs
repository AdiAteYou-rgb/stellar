using UnityEngine;

/// <summary>
/// Animates the multi-part 3D Bamboo Blast explosion model (core flash, orange starburst,
/// counter-rotating neon-lime shockwave ring, and scattering bamboo leaves).
/// </summary>
public sealed class BambooExplosionFx : MonoBehaviour
{
    private Transform blastCore;
    private Transform blastSpikes;
    private Transform blastRing;
    private Transform blastLeaves;

    private float targetScale = 3.2f;
    private float duration = 0.44f;
    private float elapsed = 0f;
    private bool initialized;

    public void Initialize(float targetScale, float duration = 0.44f)
    {
        this.targetScale = Mathf.Max(0.4f, targetScale);
        this.duration = Mathf.Max(0.12f, duration);

        blastCore = FindChildRecursive(transform, "Blast_Core");
        blastSpikes = FindChildRecursive(transform, "Blast_Spikes");
        blastRing = FindChildRecursive(transform, "Blast_Ring");
        blastLeaves = FindChildRecursive(transform, "Blast_Leaves");

        elapsed = 0f;
        initialized = true;
        ApplyFrame(0f);
    }

    private void Update()
    {
        if (!initialized) return;

        elapsed += Time.deltaTime;
        float t = Mathf.Clamp01(elapsed / duration);
        ApplyFrame(t);

        if (elapsed >= duration)
        {
            Destroy(gameObject);
        }
    }

    private void ApplyFrame(float t)
    {
        float eased = 1f - Mathf.Pow(1f - t, 3f);
        float rootScale = Mathf.Lerp(targetScale * 0.22f, targetScale, eased);
        float tailFade = t > 0.65f ? Mathf.Lerp(1f, 0f, (t - 0.65f) / 0.35f) : 1f;

        transform.localScale = Vector3.one * (rootScale * Mathf.Max(0.05f, tailFade));

        if (blastCore != null)
        {
            float coreMul = t < 0.35f
                ? Mathf.Lerp(0.75f, 1.25f, t / 0.35f)
                : Mathf.Lerp(1.25f, 0.25f, (t - 0.35f) / 0.65f);
            blastCore.localScale = Vector3.one * coreMul;
        }
        if (blastSpikes != null)
        {
            blastSpikes.Rotate(transform.up, 190f * Time.deltaTime, Space.World);
            blastSpikes.Rotate(transform.forward, 85f * Time.deltaTime, Space.World);
        }
        if (blastRing != null)
        {
            blastRing.Rotate(transform.up, -240f * Time.deltaTime, Space.World);
            blastRing.localScale = Vector3.one * Mathf.Lerp(0.75f, 1.18f, eased);
        }
        if (blastLeaves != null)
        {
            blastLeaves.Rotate(transform.up, 140f * Time.deltaTime, Space.World);
            blastLeaves.localScale = Vector3.one * Mathf.Lerp(0.70f, 1.38f, eased);
        }
    }

    private static Transform FindChildRecursive(Transform root, string targetName)
    {
        if (root == null) return null;
        if (string.Equals(root.name, targetName, System.StringComparison.Ordinal)) return root;
        for (int i = 0; i < root.childCount; i++)
        {
            Transform hit = FindChildRecursive(root.GetChild(i), targetName);
            if (hit != null) return hit;
        }
        return null;
    }
}
