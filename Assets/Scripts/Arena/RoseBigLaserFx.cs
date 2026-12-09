using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Renders Rose's dual-layered Big Laser beam (hot gold-white inner laser inside a glowing
/// translucent hot-magenta outer plasma sheath, muzzle glow core, and crisp magenta shock rings)
/// matching Rose_BigLaser_Strip.png.
/// </summary>
public sealed class RoseBigLaserFx : MonoBehaviour
{
    private struct RingEntry
    {
        public Transform transform;
        public float baseRadius;
        public float initialZ;
        public bool isImpactRing;
    }

    private const float Duration = 0.54f;

    private static Mesh s_TorusMesh;
    private static Material s_SharedCoreMat;

    private Material instanceSheathMat;
    private Material instanceRingMat;

    private Transform muzzleCore;
    private Transform muzzleHalo;
    private Transform innerBeam;
    private Transform outerSheath;
    private Transform impactCore;
    private Transform impactHalo;
    private readonly List<RingEntry> rings = new List<RingEntry>();

    private float beamLength = 1f;
    private float elapsed = 0f;
    private bool initialized;

    public void Initialize(Vector3 start, Vector3 end, bool hasImpact, Vector3 impactNormal)
    {
        Vector3 delta = end - start;
        float dist = delta.magnitude;
        Vector3 dir = dist > 0.001f ? (delta / dist) : Vector3.forward;
        beamLength = Mathf.Clamp(dist, 0.25f, 120f);

        transform.SetPositionAndRotation(start, Quaternion.LookRotation(dir, Vector3.up));

        Material coreMat = GetOrCreateCoreMaterial();
        instanceSheathMat = CreateTransparentUnlitMaterial(
            new Color(1.0f, 0.18f, 0.63f, 0.52f),
            renderQueue: 3000);
        instanceRingMat = CreateTransparentUnlitMaterial(
            new Color(1.0f, 0.27f, 0.73f, 0.95f),
            renderQueue: 3010);

        // 1. Muzzle core + outer magenta halo at origin
        muzzleCore = CreatePrimitivePart(PrimitiveType.Sphere, "MuzzleCore", Vector3.zero, Quaternion.identity, Vector3.one * 0.26f, coreMat);
        muzzleHalo = CreatePrimitivePart(PrimitiveType.Sphere, "MuzzleHalo", Vector3.zero, Quaternion.identity, Vector3.one * 0.42f, instanceSheathMat);

        // 2. Dual-layered cylinder beam along local +Z
        float halfLen = beamLength * 0.5f;
        Quaternion alignZ = Quaternion.Euler(90f, 0f, 0f);
        innerBeam = CreatePrimitivePart(
            PrimitiveType.Cylinder,
            "InnerCoreBeam",
            new Vector3(0f, 0f, halfLen),
            alignZ,
            new Vector3(0.13f, halfLen, 0.13f),
            coreMat);

        outerSheath = CreatePrimitivePart(
            PrimitiveType.Cylinder,
            "OuterPlasmaSheath",
            new Vector3(0f, 0f, halfLen),
            alignZ,
            new Vector3(0.29f, halfLen, 0.29f),
            instanceSheathMat);

        // 3. Crisp glowing magenta shock rings around beam
        Mesh torus = GetOrCreateTorusMesh();
        float ring1Z = Mathf.Min(0.20f, beamLength * 0.35f);
        float ring2Z = Mathf.Min(0.58f, beamLength * 0.80f);
        AddShockRing("MuzzleShockRing_0", torus, ring1Z, 0.22f, Quaternion.identity, isImpact: false);
        if (beamLength >= 0.45f)
        {
            AddShockRing("MuzzleShockRing_1", torus, ring2Z, 0.30f, Quaternion.identity, isImpact: false);
        }

        int extraRings = 0;
        for (float z = 3.2f; z < beamLength - 0.8f && extraRings < 5; z += 3.8f)
        {
            AddShockRing($"BeamShockRing_{extraRings}", torus, z, 0.28f, Quaternion.identity, isImpact: false);
            extraRings++;
        }

        // 4. Impact flare + expanding impact ring
        if (hasImpact)
        {
            impactCore = CreatePrimitivePart(
                PrimitiveType.Sphere,
                "ImpactCore",
                new Vector3(0f, 0f, beamLength),
                Quaternion.identity,
                Vector3.one * 0.32f,
                coreMat);
            impactHalo = CreatePrimitivePart(
                PrimitiveType.Sphere,
                "ImpactHalo",
                new Vector3(0f, 0f, beamLength),
                Quaternion.identity,
                Vector3.one * 0.56f,
                instanceSheathMat);

            Vector3 localNormal = impactNormal.sqrMagnitude > 0.001f
                ? transform.InverseTransformDirection(impactNormal.normalized)
                : Vector3.back;
            Quaternion impactRot = Quaternion.FromToRotation(Vector3.forward, localNormal);
            AddShockRing("ImpactShockRing", torus, beamLength, 0.24f, impactRot, isImpact: true);
        }

        elapsed = 0f;
        initialized = true;
        ApplyAnimationFrame(0f);
    }

    private void Update()
    {
        if (!initialized) return;

        elapsed += Time.deltaTime;
        if (elapsed >= Duration)
        {
            Destroy(gameObject);
            return;
        }

        ApplyAnimationFrame(Time.deltaTime);
    }

    private void OnDestroy()
    {
        if (instanceSheathMat != null)
        {
            Destroy(instanceSheathMat);
            instanceSheathMat = null;
        }
        if (instanceRingMat != null)
        {
            Destroy(instanceRingMat);
            instanceRingMat = null;
        }
    }

    private void ApplyAnimationFrame(float dt)
    {
        float tNorm = Mathf.Clamp01(elapsed / Duration);
        float widthMul;
        float ringScaleMul;
        float alphaFade;

        if (elapsed < 0.05f)
        {
            float p = elapsed / 0.05f;
            widthMul = Mathf.Lerp(0.30f, 1.18f, p);
            ringScaleMul = Mathf.Lerp(0.45f, 1.0f, p);
            alphaFade = 1f;
        }
        else if (elapsed < 0.32f)
        {
            widthMul = 1.0f + Mathf.Sin(elapsed * 75f) * 0.07f;
            float holdT = (elapsed - 0.05f) / (Duration - 0.05f);
            ringScaleMul = Mathf.Lerp(1.0f, 1.32f, holdT);
            alphaFade = 1f;
        }
        else
        {
            float fadeT = Mathf.Clamp01((elapsed - 0.32f) / (Duration - 0.32f));
            widthMul = Mathf.Lerp(1.0f, 0f, fadeT);
            float totalT = (elapsed - 0.05f) / (Duration - 0.05f);
            ringScaleMul = Mathf.Lerp(1.0f, 1.32f, totalT);
            alphaFade = 1f - fadeT;
        }

        float halfLen = beamLength * 0.5f;
        if (muzzleCore != null) muzzleCore.localScale = Vector3.one * (0.26f * widthMul);
        if (muzzleHalo != null) muzzleHalo.localScale = Vector3.one * (0.42f * widthMul);
        if (innerBeam != null) innerBeam.localScale = new Vector3(0.13f * widthMul, halfLen, 0.13f * widthMul);
        if (outerSheath != null) outerSheath.localScale = new Vector3(0.29f * widthMul, halfLen, 0.29f * widthMul);
        if (impactCore != null) impactCore.localScale = Vector3.one * (0.32f * widthMul);
        if (impactHalo != null) impactHalo.localScale = Vector3.one * (0.56f * widthMul);

        for (int i = 0; i < rings.Count; i++)
        {
            RingEntry r = rings[i];
            if (r.transform == null) continue;

            if (r.isImpactRing)
            {
                float impactScale = r.baseRadius * Mathf.Lerp(1.0f, 3.0f, tNorm);
                r.transform.localScale = Vector3.one * impactScale;
            }
            else
            {
                Vector3 lp = r.transform.localPosition;
                if (dt > 0f)
                {
                    lp.z = Mathf.Min(beamLength * 0.96f, lp.z + 1.15f * dt);
                    r.transform.localPosition = lp;
                }
                float rad = r.baseRadius * ringScaleMul;
                r.transform.localScale = Vector3.one * rad;
            }
        }

        if (instanceSheathMat != null && instanceSheathMat.HasProperty("_BaseColor"))
        {
            instanceSheathMat.SetColor("_BaseColor", new Color(1.0f, 0.18f, 0.63f, 0.52f * alphaFade));
        }
        if (instanceRingMat != null && instanceRingMat.HasProperty("_BaseColor"))
        {
            instanceRingMat.SetColor("_BaseColor", new Color(1.0f, 0.27f, 0.73f, 0.95f * alphaFade));
        }
    }

    private Transform CreatePrimitivePart(
        PrimitiveType primitive,
        string partName,
        Vector3 localPos,
        Quaternion localRot,
        Vector3 localScale,
        Material mat)
    {
        GameObject part = GameObject.CreatePrimitive(primitive);
        part.name = partName;
        part.transform.SetParent(transform, false);
        part.transform.localPosition = localPos;
        part.transform.localRotation = localRot;
        part.transform.localScale = localScale;
        MaterialCache.DestroyCollider(part);
        Renderer r = part.GetComponent<Renderer>();
        r.sharedMaterial = mat;
        r.shadowCastingMode = ShadowCastingMode.Off;
        r.receiveShadows = false;
        return part.transform;
    }

    private void AddShockRing(
        string ringName,
        Mesh torusMesh,
        float zPos,
        float baseRadius,
        Quaternion localRot,
        bool isImpact)
    {
        GameObject ringGo = new GameObject(ringName);
        ringGo.transform.SetParent(transform, false);
        ringGo.transform.localPosition = new Vector3(0f, 0f, zPos);
        ringGo.transform.localRotation = localRot;
        ringGo.transform.localScale = Vector3.one * baseRadius;

        MeshFilter mf = ringGo.AddComponent<MeshFilter>();
        mf.sharedMesh = torusMesh;

        MeshRenderer mr = ringGo.AddComponent<MeshRenderer>();
        mr.sharedMaterial = instanceRingMat;
        mr.shadowCastingMode = ShadowCastingMode.Off;
        mr.receiveShadows = false;

        rings.Add(new RingEntry
        {
            transform = ringGo.transform,
            baseRadius = baseRadius,
            initialZ = zPos,
            isImpactRing = isImpact
        });
    }

    private static Material GetOrCreateCoreMaterial()
    {
        if (s_SharedCoreMat != null) return s_SharedCoreMat;

        Shader unlit = FindUrpUnlitShader();
        s_SharedCoreMat = new Material(unlit);
        s_SharedCoreMat.name = "RoseLaserCoreRuntime_Mat";
        Color coreCol = new Color(1.0f, 0.968f, 0.894f, 1.0f); // #FFF7E4 hot gold-white
        s_SharedCoreMat.color = coreCol;
        if (s_SharedCoreMat.HasProperty("_BaseColor")) s_SharedCoreMat.SetColor("_BaseColor", coreCol);
        if (s_SharedCoreMat.HasProperty("_Surface")) s_SharedCoreMat.SetFloat("_Surface", 0f);
        return s_SharedCoreMat;
    }

    private static Material CreateTransparentUnlitMaterial(Color rgba, int renderQueue)
    {
        Shader unlit = FindUrpUnlitShader();
        Material mat = new Material(unlit);
        mat.color = rgba;
        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", rgba);
        if (mat.HasProperty("_Surface")) mat.SetFloat("_Surface", 1f);
        if (mat.HasProperty("_Blend")) mat.SetFloat("_Blend", 0f);
        if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
        if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
        if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
        mat.DisableKeyword("_ALPHATEST_ON");
        mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
        mat.renderQueue = renderQueue;
        return mat;
    }

    private static Shader FindUrpUnlitShader()
    {
        return Shader.Find("Universal Render Pipeline/Unlit")
            ?? Shader.Find("Unlit/Color")
            ?? Shader.Find("Sprites/Default")
            ?? Shader.Find("Standard");
    }

    private static Mesh GetOrCreateTorusMesh()
    {
        if (s_TorusMesh != null) return s_TorusMesh;
        s_TorusMesh = BuildTorusMesh(majorRadius: 1.0f, tubeRadius: 0.065f, majorSegments: 28, tubeSegments: 10);
        return s_TorusMesh;
    }

    private static Mesh BuildTorusMesh(float majorRadius, float tubeRadius, int majorSegments, int tubeSegments)
    {
        int ringVerts = tubeSegments + 1;
        int vertCount = (majorSegments + 1) * ringVerts;
        Vector3[] vertices = new Vector3[vertCount];
        Vector3[] normals = new Vector3[vertCount];
        int[] triangles = new int[majorSegments * tubeSegments * 6];

        int vIdx = 0;
        for (int i = 0; i <= majorSegments; i++)
        {
            float theta = (i == majorSegments) ? 0f : (2f * Mathf.PI * i / majorSegments);
            float cosT = Mathf.Cos(theta);
            float sinT = Mathf.Sin(theta);

            for (int j = 0; j <= tubeSegments; j++)
            {
                float phi = (j == tubeSegments) ? 0f : (2f * Mathf.PI * j / tubeSegments);
                float cosP = Mathf.Cos(phi);
                float sinP = Mathf.Sin(phi);

                float r = majorRadius + tubeRadius * cosP;
                vertices[vIdx] = new Vector3(cosT * r, sinT * r, tubeRadius * sinP);
                normals[vIdx] = new Vector3(cosT * cosP, sinT * cosP, sinP);
                vIdx++;
            }
        }

        int tIdx = 0;
        for (int i = 0; i < majorSegments; i++)
        {
            for (int j = 0; j < tubeSegments; j++)
            {
                int v00 = i * ringVerts + j;
                int v10 = (i + 1) * ringVerts + j;
                int v11 = (i + 1) * ringVerts + (j + 1);
                int v01 = i * ringVerts + (j + 1);

                triangles[tIdx++] = v00;
                triangles[tIdx++] = v10;
                triangles[tIdx++] = v11;

                triangles[tIdx++] = v00;
                triangles[tIdx++] = v11;
                triangles[tIdx++] = v01;
            }
        }

        Mesh mesh = new Mesh { name = "RoseLaserShockRingTorus" };
        mesh.vertices = vertices;
        mesh.normals = normals;
        mesh.triangles = triangles;
        mesh.RecalculateBounds();
        return mesh;
    }
}
