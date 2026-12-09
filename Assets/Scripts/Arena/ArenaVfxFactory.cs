using System;
using System.Collections.Generic;
using UnityEngine;
using Object = UnityEngine.Object;

/// <summary>
/// Factory for spawning 3D Arena combat VFX (explosions, paint splats, parry bursts, durian spikes, zombie slashes).
/// </summary>
public static class ArenaVfxFactory
{
    private const int MaxActivePaintSplats = 45;
    private static readonly Queue<GameObject> s_ActivePaintSplats = new Queue<GameObject>();
    public static void SpawnMoonExplosion(Transform arenaRoot, Vector3 center)
    {
        ArenaSfxPlayer.PlayBigExplosion(0.9f);
        SpawnExpandingBurstExplosion(
            arenaRoot,
            "MoonflowerOutburstFX",
            center,
            new Color(1.0f, 0.94f, 0.48f),
            new Color(0.32f, 0.95f, 1.0f),
            new Color(0.65f, 0.42f, 1.0f),
            endScale: 3.8f);
    }

    public static void SpawnBambooExplosion(Transform arenaRoot, Vector3 center, float endScale = 4.4f)
    {
        if (endScale < 3.2f)
        {
            ArenaSfxPlayer.PlaySmallExplosion();
        }
        else
        {
            ArenaSfxPlayer.PlayBigExplosion();
        }

        GameObject prefab = Resources.Load<GameObject>("Prefabs/Arena3D/FX/ArenaFX_BambooBlast");
        if (prefab != null)
        {
            GameObject blastGo = Object.Instantiate(prefab);
            blastGo.name = "BambooMortarBlastFX";
            if (arenaRoot != null)
            {
                blastGo.transform.SetParent(arenaRoot, true);
            }
            blastGo.transform.position = center;
            BambooExplosionFx fx = blastGo.AddComponent<BambooExplosionFx>();
            fx.Initialize(endScale, duration: endScale < 3.2f ? 0.30f : 0.44f);
            return;
        }

        SpawnExpandingBurstExplosion(
            arenaRoot,
            "BambooMortarBlastFX",
            center,
            new Color(1.0f, 0.82f, 0.25f),
            new Color(1.0f, 0.48f, 0.12f),
            new Color(0.40f, 0.95f, 0.28f),
            endScale: endScale);
    }

    public static void SpawnBambooSkillshot(
        Transform arenaRoot,
        Vector3 startPos,
        Vector3 launchVelocity,
        float gravity,
        float hitRadius,
        float maxLifetime,
        float blastScale,
        Func<Collider, bool> ignoreCollider,
        Func<Collider, bool> isTargetHitbox,
        Action<Vector3, bool> onImpact)
    {
        GameObject prefab = Resources.Load<GameObject>("Prefabs/Arena3D/FX/ArenaFX_BambooSlug");
        GameObject projGo = prefab != null
            ? Object.Instantiate(prefab)
            : GameObject.CreatePrimitive(PrimitiveType.Sphere);
        projGo.name = "BambooSkillshotBombFX";
        if (prefab == null)
        {
            MaterialCache.DestroyCollider(projGo);
            projGo.transform.localScale = Vector3.one * 0.34f;
            Renderer r = projGo.GetComponent<Renderer>();
            if (r != null) r.sharedMaterial = MaterialCache.GetColoredMaterial(new Color(0.28f, 0.85f, 0.32f));
        }
        if (arenaRoot != null)
        {
            projGo.transform.SetParent(arenaRoot, true);
        }

        BambooProjectileFx fx = projGo.AddComponent<BambooProjectileFx>();
        fx.InitializeSkillshot(
            startPos,
            launchVelocity,
            gravity,
            hitRadius,
            maxLifetime,
            arenaRoot,
            blastScale,
            ignoreCollider,
            isTargetHitbox,
            onImpact);
    }

    public static void SpawnBambooProjectile(Transform arenaRoot, Vector3 start, Vector3 end, bool isMortar, float blastScale = 0f)
    {
        string path = isMortar
            ? "Prefabs/Arena3D/FX/ArenaFX_BambooMortarShell"
            : "Prefabs/Arena3D/FX/ArenaFX_BambooSlug";
        GameObject prefab = Resources.Load<GameObject>(path);
        if (prefab != null)
        {
            GameObject projGo = Object.Instantiate(prefab);
            projGo.name = isMortar ? "BambooMortarShellFX" : "BambooSlugFX";
            if (arenaRoot != null)
            {
                projGo.transform.SetParent(arenaRoot, true);
            }
            BambooProjectileFx fx = projGo.AddComponent<BambooProjectileFx>();
            fx.Initialize(start, end, isMortar, arenaRoot, blastScale);
            return;
        }

        if (blastScale > 0f)
        {
            SpawnBambooExplosion(arenaRoot, end, blastScale);
        }
    }

    public static void SpawnAcidExplosion(Transform arenaRoot, Vector3 center)
    {
        ArenaSfxPlayer.PlaySmallExplosion(0.75f);
        SpawnExpandingBurstExplosion(
            arenaRoot,
            "HazmatAcidBurstFX",
            center,
            new Color(0.76f, 1.0f, 0.42f),
            new Color(0.30f, 1.0f, 0.22f),
            new Color(0.14f, 0.65f, 0.12f),
            endScale: 3.2f);
    }

    public static void SpawnHazmatAcidSkillshot(
        Transform arenaRoot,
        Vector3 startPos,
        Vector3 launchVelocity,
        float gravity,
        float hitRadius,
        float maxLifetime,
        Func<Collider, bool> ignoreCollider,
        Func<Collider, bool> isTargetHitbox,
        Action<Vector3, bool> onImpact)
    {
        GameObject projRoot = new GameObject("HazmatAcidSkillshotFX");
        if (arenaRoot != null)
        {
            projRoot.transform.SetParent(arenaRoot, true);
        }

        Material outerMat = MaterialCache.GetColoredMaterial(new Color(0.16f, 0.89f, 0.14f));
        Material coreMat = MaterialCache.GetColoredMaterial(new Color(0.53f, 1.0f, 0.28f));

        GameObject outerGlob = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        outerGlob.name = "AcidGlobOuter";
        outerGlob.transform.SetParent(projRoot.transform, false);
        outerGlob.transform.localScale = new Vector3(0.30f, 0.28f, 0.36f);
        MaterialCache.DestroyCollider(outerGlob);
        outerGlob.GetComponent<Renderer>().sharedMaterial = outerMat;

        GameObject innerCore = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        innerCore.name = "AcidGlobCore";
        innerCore.transform.SetParent(projRoot.transform, false);
        innerCore.transform.localPosition = new Vector3(0f, 0f, 0.03f);
        innerCore.transform.localScale = new Vector3(0.19f, 0.18f, 0.23f);
        MaterialCache.DestroyCollider(innerCore);
        innerCore.GetComponent<Renderer>().sharedMaterial = coreMat;

        GameObject trailDrop1 = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        trailDrop1.name = "AcidTrailDrop1";
        trailDrop1.transform.SetParent(projRoot.transform, false);
        trailDrop1.transform.localPosition = new Vector3(0f, 0.04f, -0.24f);
        trailDrop1.transform.localScale = new Vector3(0.13f, 0.12f, 0.16f);
        MaterialCache.DestroyCollider(trailDrop1);
        trailDrop1.GetComponent<Renderer>().sharedMaterial = outerMat;

        GameObject trailDrop2 = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        trailDrop2.name = "AcidTrailDrop2";
        trailDrop2.transform.SetParent(projRoot.transform, false);
        trailDrop2.transform.localPosition = new Vector3(0.03f, -0.02f, -0.38f);
        trailDrop2.transform.localScale = new Vector3(0.08f, 0.08f, 0.10f);
        MaterialCache.DestroyCollider(trailDrop2);
        trailDrop2.GetComponent<Renderer>().sharedMaterial = coreMat;

        HazmatAcidProjectileFx fx = projRoot.AddComponent<HazmatAcidProjectileFx>();
        fx.InitializeSkillshot(
            startPos,
            launchVelocity,
            gravity,
            hitRadius,
            maxLifetime,
            arenaRoot,
            ignoreCollider,
            isTargetHitbox,
            onImpact);
    }

    public static void SpawnAcidSplatBurst(Transform arenaRoot, Vector3 center, Vector3 normal)
    {
        if (arenaRoot == null) return;
        Vector3 safeNormal = normal.sqrMagnitude > 0.001f ? normal.normalized : Vector3.up;

        ArenaSfxPlayer.PlaySmallExplosion(0.45f);

        GameObject root = new GameObject("HazmatAcidSplatBurstFX");
        root.transform.SetParent(arenaRoot, true);
        root.transform.SetPositionAndRotation(center + safeNormal * 0.05f, Quaternion.FromToRotation(Vector3.up, safeNormal));

        Material ringMat = MaterialCache.GetColoredMaterial(new Color(0.17f, 0.91f, 0.15f));
        Material dropMat = MaterialCache.GetColoredMaterial(new Color(0.55f, 1.0f, 0.29f));

        GameObject ring = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        ring.transform.SetParent(root.transform, false);
        ring.transform.localPosition = Vector3.zero;
        ring.transform.localScale = new Vector3(0.85f, 0.03f, 0.85f);
        MaterialCache.DestroyCollider(ring);
        ring.GetComponent<Renderer>().sharedMaterial = ringMat;

        const int dropletCount = 8;
        for (int i = 0; i < dropletCount; i++)
        {
            float ang = i * (Mathf.PI * 2f / dropletCount);
            Vector3 dir = new Vector3(Mathf.Cos(ang) * 0.85f, 0.45f, Mathf.Sin(ang) * 0.85f).normalized;
            GameObject drop = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            drop.transform.SetParent(root.transform, false);
            drop.transform.localPosition = dir * 0.34f;
            float sz = (i % 2 == 0) ? 0.14f : 0.10f;
            drop.transform.localScale = new Vector3(sz, sz, sz * 1.4f);
            drop.transform.localRotation = Quaternion.LookRotation(dir);
            MaterialCache.DestroyCollider(drop);
            drop.GetComponent<Renderer>().sharedMaterial = (i % 2 == 0) ? ringMat : dropMat;
        }

        ExpandingBurstFx anim = root.AddComponent<ExpandingBurstFx>();
        anim.duration = 0.32f;
        anim.startScale = 0.42f;
        anim.endScale = 2.05f;
    }

    public static void SpawnGreenAcidPaintSplat(
        Transform arenaRoot,
        Vector3 hitPoint,
        Vector3 hitNormal,
        Collider hitCollider,
        bool hitOpponent)
    {
        if (!hitOpponent && arenaRoot == null) return;
        Vector3 safeNormal = hitNormal.sqrMagnitude > 0.001f ? hitNormal.normalized : Vector3.up;

        while (!hitOpponent && s_ActivePaintSplats.Count >= MaxActivePaintSplats)
        {
            GameObject oldest = s_ActivePaintSplats.Dequeue();
            if (oldest != null)
            {
                Object.Destroy(oldest);
            }
        }

        GameObject splatRoot = new GameObject(hitOpponent ? "GreenPaintSplat_Hit" : "GreenPaintSplat");
        float randomYaw = UnityEngine.Random.Range(0f, 360f);
        splatRoot.transform.SetPositionAndRotation(
            hitPoint + safeNormal * 0.015f,
            Quaternion.FromToRotation(Vector3.up, safeNormal) * Quaternion.Euler(0f, randomYaw, 0f));

        Transform parentTf = (hitOpponent && hitCollider != null) ? hitCollider.transform : arenaRoot;
        if (parentTf != null)
        {
            splatRoot.transform.SetParent(parentTf, true);
        }

        float baseWidth = hitOpponent ? 0.52f : UnityEngine.Random.Range(0.85f, 1.05f);
        Material deepMat = MaterialCache.GetColoredMaterial(new Color(0.08f, 0.61f, 0.09f));     // #149B18
        Material limeMat = MaterialCache.GetColoredMaterial(new Color(0.17f, 0.91f, 0.15f));     // #2AE826
        Material highlightMat = MaterialCache.GetColoredMaterial(new Color(0.55f, 1.0f, 0.29f)); // #8CFF4A

        // Central flattened organic puddle
        GameObject mainPuddle = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        mainPuddle.name = "SplatCenter";
        mainPuddle.transform.SetParent(splatRoot.transform, false);
        mainPuddle.transform.localScale = new Vector3(baseWidth, 0.035f, baseWidth * UnityEngine.Random.Range(0.84f, 1.15f));
        MaterialCache.DestroyCollider(mainPuddle);
        mainPuddle.GetComponent<Renderer>().sharedMaterial = deepMat;

        // 3 irregular overlapping sub-lobes so silhouette reads like splashed liquid paint
        for (int i = 0; i < 3; i++)
        {
            float lobeAngle = i * 118f + UnityEngine.Random.Range(-18f, 18f);
            float lobeDist = baseWidth * UnityEngine.Random.Range(0.24f, 0.36f);
            Vector3 offset = Quaternion.Euler(0f, lobeAngle, 0f) * new Vector3(lobeDist, 0.002f, 0f);
            float lw = baseWidth * UnityEngine.Random.Range(0.54f, 0.72f);

            GameObject lobe = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            lobe.name = $"SplatLobe_{i}";
            lobe.transform.SetParent(splatRoot.transform, false);
            lobe.transform.localPosition = offset;
            lobe.transform.localRotation = Quaternion.Euler(0f, lobeAngle, 0f);
            lobe.transform.localScale = new Vector3(lw, 0.030f, lw * UnityEngine.Random.Range(0.75f, 1.18f));
            MaterialCache.DestroyCollider(lobe);
            lobe.GetComponent<Renderer>().sharedMaterial = (i == 1) ? deepMat : limeMat;
        }

        // 6 scattered outer paint droplets & 3 bright lime glossy highlights
        int dropCount = 6;
        float spreadScale = hitOpponent ? 0.56f : 1.0f;
        for (int i = 0; i < dropCount; i++)
        {
            float dAngle = (i * (360f / dropCount)) + UnityEngine.Random.Range(-22f, 22f);
            float dDist = UnityEngine.Random.Range(0.38f, 0.72f) * spreadScale;
            Vector3 dPos = Quaternion.Euler(0f, dAngle, 0f) * new Vector3(dDist, 0.002f, 0f);
            float dw = UnityEngine.Random.Range(0.11f, 0.22f) * spreadScale;

            GameObject droplet = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            droplet.name = $"SplatDrop_{i}";
            droplet.transform.SetParent(splatRoot.transform, false);
            droplet.transform.localPosition = dPos;
            droplet.transform.localScale = new Vector3(dw, 0.024f, dw * UnityEngine.Random.Range(0.85f, 1.4f));
            droplet.transform.localRotation = Quaternion.Euler(0f, dAngle, 0f);
            MaterialCache.DestroyCollider(droplet);
            droplet.GetComponent<Renderer>().sharedMaterial = (i % 3 == 0) ? deepMat : limeMat;
        }

        for (int i = 0; i < 3; i++)
        {
            float hAngle = i * 112f + 24f;
            float hDist = baseWidth * UnityEngine.Random.Range(0.08f, 0.22f);
            Vector3 hPos = Quaternion.Euler(0f, hAngle, 0f) * new Vector3(hDist, 0.008f, 0f);
            float hw = baseWidth * UnityEngine.Random.Range(0.18f, 0.28f);

            GameObject hl = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            hl.name = $"SplatHighlight_{i}";
            hl.transform.SetParent(splatRoot.transform, false);
            hl.transform.localPosition = hPos;
            hl.transform.localScale = new Vector3(hw, 0.042f, hw * 0.75f);
            MaterialCache.DestroyCollider(hl);
            hl.GetComponent<Renderer>().sharedMaterial = highlightMat;
        }

        if (!hitOpponent)
        {
            s_ActivePaintSplats.Enqueue(splatRoot);
            TintHitObstacleGreen(hitCollider);
        }

        if (Application.isPlaying)
        {
            Object.Destroy(splatRoot, hitOpponent ? 6.0f : 18.0f);
        }
    }

    private static void TintHitObstacleGreen(Collider hitCollider)
    {
        if (hitCollider == null) return;

        Transform obstacleRoot = null;
        Transform cur = hitCollider.transform;
        while (cur != null)
        {
            if (cur.name == "ArenaFloor" || cur.name.StartsWith("Wall_", StringComparison.Ordinal))
            {
                return;
            }
            if (cur.parent != null && cur.parent.name == "ArenaObstacles_Random")
            {
                obstacleRoot = cur;
                break;
            }
            cur = cur.parent;
        }

        if (obstacleRoot == null) return;

        Color targetGreen = new Color(0.28f, 0.96f, 0.24f, 1f);
        Renderer[] renderers = obstacleRoot.GetComponentsInChildren<Renderer>(true);
        for (int i = 0; i < renderers.Length; i++)
        {
            Renderer rend = renderers[i];
            if (rend == null) continue;

            MaterialPropertyBlock mpb = new MaterialPropertyBlock();
            rend.GetPropertyBlock(mpb);

            Color curCol = Color.clear;
            Color mpbBase = mpb.GetColor("_BaseColor");
            if (mpbBase.a > 0.001f)
            {
                curCol = mpbBase;
            }
            else if (rend.sharedMaterial != null)
            {
                if (rend.sharedMaterial.HasProperty("_BaseColor")) curCol = rend.sharedMaterial.GetColor("_BaseColor");
                else if (rend.sharedMaterial.HasProperty("_Color")) curCol = rend.sharedMaterial.GetColor("_Color");
            }

            if (curCol.a <= 0.001f) curCol = new Color(0.45f, 0.45f, 0.45f, 1f);

            Color blended = Color.Lerp(curCol, new Color(targetGreen.r, targetGreen.g, targetGreen.b, curCol.a), 0.48f);
            mpb.SetColor("_BaseColor", blended);
            mpb.SetColor("_Color", blended);
            rend.SetPropertyBlock(mpb);
        }
    }

    public static void SpawnParryBurst(Transform arenaRoot, Vector3 center)
    {
        SpawnExpandingBurstExplosion(
            arenaRoot,
            "BucketParryFX",
            center,
            new Color(0.55f, 0.95f, 1.0f),
            new Color(0.25f, 0.85f, 1.0f),
            new Color(0.85f, 0.95f, 1.0f),
            endScale: 2.2f);
    }

    public static void SpawnExpandingBurstExplosion(
        Transform arenaRoot,
        string fxName,
        Vector3 center,
        Color coreColor,
        Color ringColor,
        Color shardAltColor,
        float endScale)
    {
        if (arenaRoot == null) return;

        GameObject root = new GameObject(fxName);
        root.transform.SetParent(arenaRoot, true);
        root.transform.position = center;

        Material coreMat = MaterialCache.GetColoredMaterial(coreColor);
        Material ringMat = MaterialCache.GetColoredMaterial(ringColor);
        Material altMat = MaterialCache.GetColoredMaterial(shardAltColor);

        GameObject core = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        core.transform.SetParent(root.transform, false);
        core.transform.localScale = new Vector3(0.45f, 0.45f, 0.45f);
        MaterialCache.DestroyCollider(core);
        core.GetComponent<Renderer>().sharedMaterial = coreMat;

        GameObject ring = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        ring.transform.SetParent(root.transform, false);
        ring.transform.localPosition = new Vector3(0f, -0.35f, 0f);
        ring.transform.localScale = new Vector3(1.1f, 0.04f, 1.1f);
        MaterialCache.DestroyCollider(ring);
        ring.GetComponent<Renderer>().sharedMaterial = ringMat;

        const int sparkCount = 8;
        for (int i = 0; i < sparkCount; i++)
        {
            float rad = (i * (360f / sparkCount)) * Mathf.Deg2Rad;
            Vector3 dir = new Vector3(Mathf.Cos(rad), 0.25f, Mathf.Sin(rad)).normalized;
            GameObject shard = GameObject.CreatePrimitive(PrimitiveType.Cube);
            shard.transform.SetParent(root.transform, false);
            shard.transform.localPosition = dir * 0.42f;
            shard.transform.localRotation = Quaternion.LookRotation(dir);
            shard.transform.localScale = new Vector3(0.11f, 0.11f, 0.34f);
            MaterialCache.DestroyCollider(shard);
            shard.GetComponent<Renderer>().sharedMaterial = (i % 2 == 0) ? ringMat : altMat;
        }

        ExpandingBurstFx anim = root.AddComponent<ExpandingBurstFx>();
        anim.duration = 0.36f;
        anim.startScale = 0.45f;
        anim.endScale = endScale;
    }

    public static void SpawnRoseBigLaser(
        Transform arenaRoot,
        Vector3 start,
        Vector3 end,
        bool hasImpact = true,
        Vector3 impactNormal = default)
    {
        GameObject laserRoot = new GameObject("RoseBigLaserFX");
        if (arenaRoot != null)
        {
            laserRoot.transform.SetParent(arenaRoot, true);
        }

        RoseBigLaserFx fx = laserRoot.AddComponent<RoseBigLaserFx>();
        fx.Initialize(start, end, hasImpact, impactNormal);
    }

    public static void SpawnDurianSpikeBurst(
        Transform arenaRoot,
        Vector3 center,
        Quaternion viewRot,
        Transform followTarget = null,
        Vector3? localOffset = null,
        Quaternion? localRotationOffset = null)
    {
        GameObject burstRoot = new GameObject("DurianSpikeBashFX");
        if (arenaRoot != null)
        {
            burstRoot.transform.SetParent(arenaRoot, true);
        }
        burstRoot.transform.SetPositionAndRotation(center, viewRot);

        Material shellMat = MaterialCache.GetColoredMaterial(new Color(0.68f, 0.56f, 0.16f));
        Material spikeGoldMat = MaterialCache.GetColoredMaterial(new Color(0.95f, 0.84f, 0.22f));
        Material spikeLimeMat = MaterialCache.GetColoredMaterial(new Color(0.55f, 0.85f, 0.24f));

        GameObject core = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        core.transform.SetParent(burstRoot.transform, false);
        core.transform.localPosition = Vector3.zero;
        core.transform.localScale = new Vector3(0.52f, 0.52f, 0.52f);
        MaterialCache.DestroyCollider(core);
        core.GetComponent<Renderer>().sharedMaterial = shellMat;

        GameObject cageA = GameObject.CreatePrimitive(PrimitiveType.Cube);
        cageA.transform.SetParent(burstRoot.transform, false);
        cageA.transform.localRotation = Quaternion.Euler(45f, 45f, 0f);
        cageA.transform.localScale = new Vector3(0.46f, 0.46f, 0.46f);
        MaterialCache.DestroyCollider(cageA);
        cageA.GetComponent<Renderer>().sharedMaterial = spikeGoldMat;

        GameObject cageB = GameObject.CreatePrimitive(PrimitiveType.Cube);
        cageB.transform.SetParent(burstRoot.transform, false);
        cageB.transform.localRotation = Quaternion.Euler(0f, 45f, 45f);
        cageB.transform.localScale = new Vector3(0.46f, 0.46f, 0.46f);
        MaterialCache.DestroyCollider(cageB);
        cageB.GetComponent<Renderer>().sharedMaterial = spikeLimeMat;

        const int spikeCount = 8;
        for (int i = 0; i < spikeCount; i++)
        {
            float rad = i * (360f / spikeCount) * Mathf.Deg2Rad;
            Vector3 dir = new Vector3(Mathf.Cos(rad) * 0.65f, Mathf.Sin(rad) * 0.65f, 0.85f).normalized;

            GameObject thorn = GameObject.CreatePrimitive(PrimitiveType.Cube);
            thorn.transform.SetParent(burstRoot.transform, false);
            thorn.transform.localPosition = dir * 0.36f;
            thorn.transform.localRotation = Quaternion.LookRotation(dir) * Quaternion.Euler(0f, 0f, 45f);
            thorn.transform.localScale = new Vector3(0.11f, 0.11f, 0.52f);
            MaterialCache.DestroyCollider(thorn);
            thorn.GetComponent<Renderer>().sharedMaterial = (i % 2 == 0) ? spikeGoldMat : spikeLimeMat;
        }

        if (followTarget != null)
        {
            FollowTransformFx follower = burstRoot.AddComponent<FollowTransformFx>();
            follower.Initialize(
                followTarget,
                localOffset ?? new Vector3(0f, 0f, 1.25f),
                localRotationOffset ?? Quaternion.identity);
        }

        Object.Destroy(burstRoot, 0.24f);
    }

    public static GameObject SpawnFeralLungeWind(Transform parent)
    {
        GameObject prefab = Resources.Load<GameObject>("Prefabs/Arena3D/FX/ArenaFX_FeralLungeWind");
        if (prefab != null)
        {
            GameObject windGo = Object.Instantiate(prefab);
            windGo.name = "FeralLungeWindFX";
            if (parent != null)
            {
                windGo.transform.SetParent(parent, false);
            }
            return windGo;
        }
        return null;
    }

    public static void SpawnSlashEffect(
        Transform arenaRoot,
        Vector3 center,
        Quaternion viewRot,
        Transform followTarget = null,
        Vector3? localOffset = null,
        Quaternion? localRotationOffset = null,
        int comboStep = 1,
        float lifetimeScale = 1f)
    {
        GameObject slashRoot = new GameObject("ZombieSlashFX");
        if (arenaRoot != null)
        {
            slashRoot.transform.SetParent(arenaRoot, true);
        }
        slashRoot.transform.SetPositionAndRotation(center, viewRot);

        Material slashMat = MaterialCache.GetColoredMaterial(
            comboStep == 3 ? new Color(1.0f, 0.28f, 0.72f) : new Color(0.85f, 0.35f, 1.0f));

        if (comboStep == 3)
        {
            // Double top-down 6-claw heavy slam!
            for (int hand = -1; hand <= 1; hand += 2)
            {
                for (int i = -1; i <= 1; i++)
                {
                    GameObject claw = GameObject.CreatePrimitive(PrimitiveType.Cube);
                    claw.transform.SetParent(slashRoot.transform, false);
                    claw.transform.localPosition = new Vector3(hand * 0.28f + i * 0.10f, 0f, 0f);
                    claw.transform.localRotation = Quaternion.Euler(0f, 0f, hand * 12f);
                    claw.transform.localScale = new Vector3(0.085f, 1.25f, 0.085f);
                    MaterialCache.DestroyCollider(claw);
                    claw.GetComponent<Renderer>().sharedMaterial = slashMat;
                }
            }
        }
        else
        {
            float rollAngle = (comboStep == 2) ? 38f : -38f;
            for (int i = -1; i <= 1; i++)
            {
                GameObject claw = GameObject.CreatePrimitive(PrimitiveType.Cube);
                claw.transform.SetParent(slashRoot.transform, false);
                claw.transform.localPosition = new Vector3(i * 0.22f, 0f, 0f);
                claw.transform.localRotation = Quaternion.Euler(0f, 0f, rollAngle);
                claw.transform.localScale = new Vector3(0.08f, 0.98f, 0.08f);
                MaterialCache.DestroyCollider(claw);
                claw.GetComponent<Renderer>().sharedMaterial = slashMat;
            }
        }

        if (followTarget != null)
        {
            FollowTransformFx follower = slashRoot.AddComponent<FollowTransformFx>();
            follower.Initialize(
                followTarget,
                localOffset ?? new Vector3(0f, 0f, 1.15f),
                localRotationOffset ?? Quaternion.identity);
        }

        float baseLife = comboStep == 3 ? 0.28f : 0.20f;
        Object.Destroy(slashRoot, baseLife * Mathf.Clamp(lifetimeScale, 0.45f, 1.5f));
    }
}
