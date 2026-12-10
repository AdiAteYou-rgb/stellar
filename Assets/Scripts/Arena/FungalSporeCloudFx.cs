using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Lingering short-range poison spore cloud spawned around Mother Hive (`Nightcap Hive`) in 3D Combat.
/// Pulses cyan-violet mist puffs & drifting spores while ticking periodic poison damage on nearby targets.
/// </summary>
public class FungalSporeCloudFx : MonoBehaviour
{
    private readonly List<Transform> mistPuffs = new List<Transform>();
    private readonly List<Renderer> mistRenderers = new List<Renderer>();
    private readonly List<Material> ownedMaterials = new List<Material>();
    private Transform targetTransform;
    private Action<int> onTickDamage;

    private float radius = 4.2f;
    private float duration = 4.5f;
    private float tickInterval = 0.75f;
    private int tickDamage = 8;

    private float elapsed;
    private float tickTimer;

    public static FungalSporeCloudFx Spawn(
        Transform parent,
        Vector3 worldCenter,
        Transform target,
        Action<int> onDamageTick,
        float radius = 4.2f,
        float duration = 4.5f,
        float tickInterval = 0.75f,
        int tickDamage = 8)
    {
        GameObject root = new GameObject("FungalSporeCloudFX");
        if (parent != null) root.transform.SetParent(parent, false);
        root.transform.position = worldCenter;

        FungalSporeCloudFx fx = root.AddComponent<FungalSporeCloudFx>();
        fx.Initialize(target, onDamageTick, radius, duration, tickInterval, tickDamage);
        return fx;
    }

    private void Initialize(Transform target, Action<int> onDamageTick, float cloudRadius, float cloudDuration, float interval, int damagePerTick)
    {
        targetTransform = target;
        onTickDamage = onDamageTick;
        radius = Mathf.Max(1.0f, cloudRadius);
        duration = Mathf.Max(0.5f, cloudDuration);
        tickInterval = Mathf.Max(0.2f, interval);
        tickDamage = Mathf.Max(0, damagePerTick);
        tickTimer = 0.35f;

        // Ground ring indicator + swirling translucent poison spore puffs
        CreateTranslucentPart(
            PrimitiveType.Cylinder,
            "SporeRingBase",
            Vector3.zero,
            new Vector3(radius * 1.95f, 0.03f, radius * 1.95f),
            new Color(0.28f, 0.92f, 1.0f, 0.32f));

        for (int i = 0; i < 10; i++)
        {
            float ang = (i / 10f) * Mathf.PI * 2f;
            float dist = (i == 0) ? 0f : radius * (0.34f + (i % 3) * 0.20f);
            float h = 0.55f + (i % 3) * 0.42f;
            float sz = (i == 0) ? 2.1f : (1.15f + (i % 4) * 0.25f);
            Color c = (i % 2 == 0)
                ? new Color(0.46f, 0.24f, 0.85f, 0.36f)
                : new Color(0.18f, 0.92f, 0.96f, 0.34f);

            CreateTranslucentPart(
                PrimitiveType.Sphere,
                $"SporePuff_{i}",
                new Vector3(Mathf.Cos(ang) * dist, h, Mathf.Sin(ang) * dist),
                Vector3.one * sz,
                c);
        }
    }

    private void CreateTranslucentPart(PrimitiveType prim, string partName, Vector3 localPos, Vector3 scale, Color color)
    {
        GameObject obj = GameObject.CreatePrimitive(prim);
        obj.name = partName;
        MaterialCache.DestroyCollider(obj);
        obj.transform.SetParent(transform, false);
        obj.transform.localPosition = localPos;
        obj.transform.localScale = scale;

        Renderer r = obj.GetComponent<Renderer>();
        if (r != null)
        {
            Material mat = new Material(MaterialCache.GetColoredMaterial(color));
            ConfigureTranslucent(mat, color);
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            ownedMaterials.Add(mat);
            mistRenderers.Add(r);
        }
        mistPuffs.Add(obj.transform);
    }

    private static void ConfigureTranslucent(Material mat, Color c)
    {
        if (mat == null) return;
        mat.color = c;
        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", c);
        if (mat.HasProperty("_Surface")) mat.SetFloat("_Surface", 1f);
        if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
        if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
        if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
        if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", new Color(c.r, c.g, c.b, 1f) * 0.85f);
        mat.renderQueue = 3000;
    }

    private void Update()
    {
        float dt = Time.deltaTime;
        elapsed += dt;

        if (targetTransform != null && onTickDamage != null && tickDamage > 0)
        {
            tickTimer -= dt;
            if (tickTimer <= 0f)
            {
                tickTimer += tickInterval;
                Vector3 delta = targetTransform.position - transform.position;
                delta.y = 0f;
                if (delta.magnitude <= radius + 0.45f)
                {
                    onTickDamage.Invoke(tickDamage);
                }
            }
        }

        float norm = Mathf.Clamp01(elapsed / duration);
        float alphaMul = norm < 0.15f ? (norm / 0.15f) : (norm > 0.72f ? Mathf.Clamp01((1f - norm) / 0.28f) : 1f);
        transform.Rotate(0f, dt * 24f, 0f, Space.Self);

        for (int i = 0; i < mistPuffs.Count; i++)
        {
            Transform p = mistPuffs[i];
            if (p == null) continue;
            if (i > 0)
            {
                float wave = Mathf.Sin(elapsed * 2.8f + i * 1.1f);
                p.localPosition += new Vector3(0f, wave * dt * 0.18f, 0f);
            }
        }

        for (int i = 0; i < ownedMaterials.Count; i++)
        {
            Material m = ownedMaterials[i];
            if (m == null) continue;
            Color c = m.color;
            c.a = (i == 0 ? 0.30f : 0.34f) * alphaMul;
            m.color = c;
            if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", c);
        }

        if (elapsed >= duration)
        {
            Destroy(gameObject);
        }
    }

    private void OnDestroy()
    {
        for (int i = 0; i < ownedMaterials.Count; i++)
        {
            if (ownedMaterials[i] != null) Destroy(ownedMaterials[i]);
        }
        ownedMaterials.Clear();
    }
}
