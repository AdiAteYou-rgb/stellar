using UnityEngine;

/// <summary>
/// Animates swirling slipstream wind ribbons, pulsing shock cones, and trailing air-streak
/// particles behind a zombie performing Feral Dive Lunge.
/// </summary>
public sealed class FeralLungeWindFx : MonoBehaviour
{
    private Transform windRibbons;
    private Transform windCones;
    private Vector3 baseConeScale = Vector3.one;
    private bool cachedCones;
    private ParticleSystem streakParticles;
    private float emitAccum = 0f;

    private static Material s_StreakMat;
    private static Texture2D s_StreakTex;

    private void Awake()
    {
        ResolveParts();
        EnsureStreakParticles();
    }

    private void OnEnable()
    {
        ResolveParts();
        EnsureStreakParticles();
        emitAccum = 0f;
    }

    private void Update()
    {
        if (windRibbons != null)
        {
            windRibbons.Rotate(transform.forward, 540f * Time.deltaTime, Space.World);
        }

        if (windCones != null)
        {
            if (!cachedCones)
            {
                baseConeScale = windCones.localScale;
                cachedCones = true;
            }
            float pulse = 1.0f + Mathf.Sin(Time.time * 24f) * 0.14f;
            windCones.localScale = new Vector3(baseConeScale.x * pulse, baseConeScale.y * pulse, baseConeScale.z);
        }

        if (streakParticles != null)
        {
            emitAccum += Time.deltaTime * 42f;
            int emitCount = Mathf.FloorToInt(emitAccum);
            if (emitCount > 0)
            {
                emitAccum -= emitCount;
                for (int i = 0; i < emitCount; i++)
                {
                    float ang = Random.Range(0f, Mathf.PI * 2f);
                    float rad = Random.Range(0.24f, 0.56f);
                    Vector3 offset = (transform.right * Mathf.Cos(ang) + transform.up * Mathf.Sin(ang)) * rad;
                    ParticleSystem.EmitParams ep = new ParticleSystem.EmitParams
                    {
                        position = transform.position + offset - transform.forward * Random.Range(0.05f, 0.35f),
                        velocity = (-transform.forward * Random.Range(12f, 20f)) + (offset * 0.8f),
                        startSize = Random.Range(0.11f, 0.22f),
                        startLifetime = Random.Range(0.14f, 0.26f),
                        startColor = new Color(0.84f, 0.97f, 1.0f, 0.72f)
                    };
                    streakParticles.Emit(ep, 1);
                }
            }
        }
    }

    private void ResolveParts()
    {
        if (windRibbons == null) windRibbons = FindChildRecursive(transform, "Wind_Ribbons");
        if (windCones == null) windCones = FindChildRecursive(transform, "Wind_Cones");
    }

    private void EnsureStreakParticles()
    {
        if (streakParticles != null) return;

        Transform existing = transform.Find("WindStreakParticles");
        GameObject psGo = existing != null ? existing.gameObject : new GameObject("WindStreakParticles");
        if (existing == null)
        {
            psGo.transform.SetParent(transform, false);
        }

        streakParticles = psGo.GetComponent<ParticleSystem>() ?? psGo.AddComponent<ParticleSystem>();
        ParticleSystem.MainModule main = streakParticles.main;
        main.playOnAwake = false;
        main.loop = false;
        main.simulationSpace = ParticleSystemSimulationSpace.World;
        main.maxParticles = 240;

        ParticleSystem.EmissionModule em = streakParticles.emission;
        em.enabled = false;

        ParticleSystem.ColorOverLifetimeModule colLife = streakParticles.colorOverLifetime;
        colLife.enabled = true;
        Gradient g = new Gradient();
        g.SetKeys(
            new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(new Color(0.75f, 0.95f, 1f), 1f) },
            new[] { new GradientAlphaKey(0.8f, 0f), new GradientAlphaKey(0f, 1f) });
        colLife.color = new ParticleSystem.MinMaxGradient(g);

        ParticleSystemRenderer pr = psGo.GetComponent<ParticleSystemRenderer>();
        if (pr != null)
        {
            pr.sharedMaterial = GetStreakMaterial();
            pr.renderMode = ParticleSystemRenderMode.Stretch;
            pr.lengthScale = 3.2f;
            pr.velocityScale = 0.08f;
            pr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            pr.receiveShadows = false;
        }
    }

    private static Material GetStreakMaterial()
    {
        if (s_StreakMat != null) return s_StreakMat;

        if (s_StreakTex == null)
        {
            const int sz = 32;
            s_StreakTex = new Texture2D(sz, sz, TextureFormat.RGBA32, false);
            float c = (sz - 1) * 0.5f;
            for (int y = 0; y < sz; y++)
            {
                for (int x = 0; x < sz; x++)
                {
                    float dx = (x - c) / c;
                    float dy = (y - c) / c;
                    float a = Mathf.Clamp01(1f - Mathf.Sqrt(dx * dx + dy * dy));
                    s_StreakTex.SetPixel(x, y, new Color(1f, 1f, 1f, a * a));
                }
            }
            s_StreakTex.Apply();
        }

        Shader sh = Shader.Find("Universal Render Pipeline/Particles/Unlit")
                 ?? Shader.Find("Particles/Standard Unlit")
                 ?? Shader.Find("Sprites/Default");
        s_StreakMat = new Material(sh);
        s_StreakMat.mainTexture = s_StreakTex;
        if (s_StreakMat.HasProperty("_BaseMap")) s_StreakMat.SetTexture("_BaseMap", s_StreakTex);
        if (s_StreakMat.HasProperty("_Surface")) s_StreakMat.SetFloat("_Surface", 1f);
        if (s_StreakMat.HasProperty("_Blend")) s_StreakMat.SetFloat("_Blend", 2f);
        s_StreakMat.renderQueue = 3005;
        return s_StreakMat;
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
