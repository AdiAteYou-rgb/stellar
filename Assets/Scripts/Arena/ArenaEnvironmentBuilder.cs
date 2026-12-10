using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Constructs the 3D 1v1 combat arena, its 12 randomized preset/procedural obstacle layouts,
/// remote opponent avatar hitboxes, and floating world-space HP bar.
/// </summary>
public static class ArenaEnvironmentBuilder
{
    public static readonly Vector3 ArenaPlantSpawn = new Vector3(0f, 1.05f, -38.0f);
    public static readonly Vector3 ArenaZombieSpawn = new Vector3(0f, 1.05f, -14.0f);

    private static readonly Dictionary<string, GameObject> s_ObstaclePrefabs = new Dictionary<string, GameObject>();
    private static readonly Dictionary<int, Material> s_StoneBlockMatCache = new Dictionary<int, Material>();
    private static Material s_FloorMatTemplate;
    private static Material s_FloorMatRuntime;
    private static Material s_WallMatTemplate;
    private static Material s_StoneBlockMatTemplate;
    private static bool s_SearchedEnvMats;

    public struct ArenaBuildResult
    {
        public GameObject arena3DRoot;
        public GameObject arenaObstaclesRoot;
        public Renderer arenaFloorRenderer;
        public GameObject remoteArenaAvatar;
        public CapsuleCollider remoteBodyHitbox;
        public SphereCollider remoteHeadHitbox;
        public Transform remoteZombieVisualRoot;
        public Transform remotePlantVisualRoot;
        public Vector3 remoteVisualBaseLocalPos;
        public float standingBodyHeight;
        public float standingBodyCenterY;
        public float standingHeadCenterY;
        public float standingHeadRadius;
        public GameObject remoteParryShieldObj;
        public Transform remoteHpBarFill;
        public Renderer remoteHpBarFillRenderer;
        public Color remoteHpBarBaseColor;
        public string opponentName;
        public string presetName;
    }

    public static ArenaBuildResult BuildEnvironment(
        int seed,
        bool localIsPlant,
        PlantType plantType,
        ZombieType zombieType,
        GameConfigSO config = null)
    {
        var result = new ArenaBuildResult();

        GameObject arenaRoot = new GameObject("Arena3D_1v1");
        arenaRoot.transform.position = new Vector3(0f, 0f, -26.0f);
        result.arena3DRoot = arenaRoot;

        GameObject floor = GameObject.CreatePrimitive(PrimitiveType.Cube);
        floor.name = "ArenaFloor";
        floor.transform.SetParent(arenaRoot.transform, false);
        floor.transform.localPosition = new Vector3(0f, -0.25f, 0f);
        floor.transform.localScale = new Vector3(44f, 0.5f, 44f);
        result.arenaFloorRenderer = floor.GetComponent<Renderer>();
        result.arenaFloorRenderer.sharedMaterial = GetArenaFloorMaterial(new Color(0.22f, 0.28f, 0.24f));

        Color wallCol = new Color(0.32f, 0.36f, 0.42f);
        Material wallMat = GetArenaWallMaterial(wallCol);
        CreateArenaBlock(arenaRoot.transform, "Wall_North", new Vector3(0f, 1.75f, 22f), new Vector3(44f, 3.5f, 0.8f), wallCol, wallMat);
        CreateArenaBlock(arenaRoot.transform, "Wall_South", new Vector3(0f, 1.75f, -22f), new Vector3(44f, 3.5f, 0.8f), wallCol, wallMat);
        CreateArenaBlock(arenaRoot.transform, "Wall_East", new Vector3(22f, 1.75f, 0f), new Vector3(0.8f, 3.5f, 44f), wallCol, wallMat);
        CreateArenaBlock(arenaRoot.transform, "Wall_West", new Vector3(-22f, 1.75f, 0f), new Vector3(0.8f, 3.5f, 44f), wallCol, wallMat);

        RebuildRandomArenaLayout(seed, arenaRoot, ref result.arenaObstaclesRoot, result.arenaFloorRenderer, out result.presetName);

        GameObject avatar = new GameObject("Arena3D_RemotePlayer");
        avatar.transform.SetParent(arenaRoot.transform, false);
        Vector3 remoteSpawn = localIsPlant ? ArenaZombieSpawn : ArenaPlantSpawn;
        avatar.transform.SetPositionAndRotation(remoteSpawn, Quaternion.Euler(0f, localIsPlant ? 180f : 0f, 0f));
        result.remoteArenaAvatar = avatar;

        bool isHeavyPlant = !localIsPlant && (plantType == PlantType.Durian || plantType == PlantType.BambooCannon || plantType == PlantType.FungalHive);
        CapsuleCollider bodyHitbox = avatar.AddComponent<CapsuleCollider>();
        bodyHitbox.radius = isHeavyPlant
            ? (plantType == PlantType.Durian || plantType == PlantType.FungalHive ? 0.78f : 0.72f)
            : (plantType == PlantType.FungalAssassin ? 0.46f : 0.58f);
        result.remoteBodyHitbox = bodyHitbox;

        SphereCollider headHitbox = avatar.AddComponent<SphereCollider>();
        headHitbox.radius = isHeavyPlant
            ? (plantType == PlantType.Durian || plantType == PlantType.FungalHive ? 0.70f : 0.62f)
            : (plantType == PlantType.FungalAssassin ? 0.40f : 0.48f);
        result.remoteHeadHitbox = headHitbox;

        Rigidbody rb = avatar.AddComponent<Rigidbody>();
        rb.isKinematic = true;
        rb.useGravity = false;

        GameObject visual;
        if (localIsPlant)
        {
            visual = ArenaModelFactory.Create3DZombieModel(zombieType, $"Visual_3D_{zombieType}", out result.remoteParryShieldObj, config);
            result.opponentName = $"{zombieType.ToString().ToUpper()} ZOMBIE";
            result.remoteZombieVisualRoot = visual.transform;
            result.remotePlantVisualRoot = null;
        }
        else
        {
            visual = ArenaModelFactory.Create3DPlantModel(plantType, $"Visual_3D_{plantType}", config);
            result.opponentName = plantType == PlantType.BambooCannon
                ? "BAMBOO CANNON PLAYER"
                : (plantType == PlantType.FungalHive
                    ? "NIGHTCAP HIVE PLAYER"
                    : (plantType == PlantType.FungalAssassin ? "SHADOWCAP PLAYER" : $"{plantType.ToString().ToUpper()} PLAYER"));
            result.remoteZombieVisualRoot = null;
            result.remotePlantVisualRoot = visual.transform;
        }

        visual.transform.SetParent(avatar.transform, false);
        visual.transform.localPosition = Vector3.zero;
        visual.transform.localRotation = Quaternion.identity;
        visual.transform.localScale = Vector3.one;

        ComputeVisualLocalBounds(avatar.transform, visual.transform, out float localMinY, out float localMaxY);
        Vector3 snappedLocalPos = new Vector3(0f, -1.0f - localMinY, 0f);
        visual.transform.localPosition = snappedLocalPos;
        result.remoteVisualBaseLocalPos = snappedLocalPos;

        float minHeightClamp = (plantType == PlantType.FungalAssassin) ? 1.25f : 1.65f;
        float visualHeight = Mathf.Clamp(localMaxY - localMinY, minHeightClamp, 2.75f);
        bodyHitbox.height = visualHeight;
        bodyHitbox.center = new Vector3(0f, -1.0f + visualHeight * 0.5f, 0f);
        headHitbox.center = new Vector3(0f, -1.0f + visualHeight - headHitbox.radius * 0.78f, 0f);

        result.standingBodyHeight = bodyHitbox.height;
        result.standingBodyCenterY = bodyHitbox.center.y;
        result.standingHeadCenterY = headHitbox.center.y;
        result.standingHeadRadius = headHitbox.radius;

        float hpBarY = -1.0f + visualHeight + 0.32f;
        CreateRemoteWorldHPBar(
            avatar.transform,
            localIsPlant,
            hpBarY,
            out result.remoteHpBarFill,
            out result.remoteHpBarFillRenderer,
            out result.remoteHpBarBaseColor);

        return result;
    }

    public static void RebuildRandomArenaLayout(
        int seed,
        GameObject arena3DRoot,
        ref GameObject arenaObstaclesRoot,
        Renderer arenaFloorRenderer,
        out string presetName)
    {
        presetName = "Random";
        if (arena3DRoot == null) return;

        if (arenaObstaclesRoot != null)
        {
            Object.Destroy(arenaObstaclesRoot);
            arenaObstaclesRoot = null;
        }

        arenaObstaclesRoot = new GameObject("ArenaObstacles_Random");
        arenaObstaclesRoot.transform.SetParent(arena3DRoot.transform, false);
        arenaObstaclesRoot.transform.localPosition = Vector3.zero;

        System.Random rng = new System.Random(seed);
        int presetIndex = rng.Next(0, 12);
        bool mirrorX = rng.NextDouble() > 0.5;
        bool mirrorZ = rng.NextDouble() > 0.5;

        Color[] floorTints = new Color[]
        {
            new Color(0.22f, 0.28f, 0.24f),
            new Color(0.26f, 0.24f, 0.30f),
            new Color(0.28f, 0.26f, 0.21f),
            new Color(0.19f, 0.25f, 0.30f),
            new Color(0.25f, 0.22f, 0.22f),
            new Color(0.20f, 0.29f, 0.27f)
        };
        if (arenaFloorRenderer != null)
        {
            arenaFloorRenderer.sharedMaterial = GetArenaFloorMaterial(floorTints[rng.Next(0, floorTints.Length)]);
        }

        Color pillarColor = new Color(0.40f + (float)rng.NextDouble() * 0.16f, 0.44f + (float)rng.NextDouble() * 0.16f, 0.42f + (float)rng.NextDouble() * 0.16f);
        Color wallColor = new Color(0.34f + (float)rng.NextDouble() * 0.14f, 0.38f + (float)rng.NextDouble() * 0.14f, 0.42f + (float)rng.NextDouble() * 0.14f);
        Color crateColor = new Color(0.46f + (float)rng.NextDouble() * 0.14f, 0.33f + (float)rng.NextDouble() * 0.10f, 0.20f + (float)rng.NextDouble() * 0.08f);
        Color accentColor = new Color(0.30f + (float)rng.NextDouble() * 0.22f, 0.46f + (float)rng.NextDouble() * 0.20f, 0.38f + (float)rng.NextDouble() * 0.22f);

        float mx = mirrorX ? -1f : 1f;
        float mz = mirrorZ ? -1f : 1f;
        Transform obsParent = arenaObstaclesRoot.transform;

        switch (presetIndex)
        {
            case 0:
                presetName = "Crossfire Bastion";
                SpawnRandomObstacle(obsParent, "Center_Bastion_W", new Vector3(-2.6f * mx, 1.3f, 0f), new Vector3(1.6f, 2.6f, 3.6f), 15f * mx, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Center_Bastion_E", new Vector3(2.6f * mx, 1.3f, 0f), new Vector3(1.6f, 2.6f, 3.6f), -15f * mx, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Wing_NW", new Vector3(-8.5f, 1.0f, 6.2f), new Vector3(4.2f, 2.0f, 1.1f), 28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Wing_NE", new Vector3(8.5f, 1.0f, 6.2f), new Vector3(4.2f, 2.0f, 1.1f), -28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Wing_SW", new Vector3(-8.5f, 1.0f, -6.2f), new Vector3(4.2f, 2.0f, 1.1f), -28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Wing_SE", new Vector3(8.5f, 1.0f, -6.2f), new Vector3(4.2f, 2.0f, 1.1f), 28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Flank_Crate_W", new Vector3(-15.0f, 0.8f, 0f), new Vector3(2.6f, 1.6f, 2.6f), 12f, crateColor, rng);
                SpawnRandomObstacle(obsParent, "Flank_Crate_E", new Vector3(15.0f, 0.8f, 0f), new Vector3(2.6f, 1.6f, 2.6f), -12f, crateColor, rng);
                break;

            case 1:
                presetName = "Twin Fortresses";
                SpawnRandomObstacle(obsParent, "Fort_North_Front", new Vector3(0f, 0.95f, 6.8f), new Vector3(6.4f, 1.9f, 1.1f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Fort_South_Front", new Vector3(0f, 0.95f, -6.8f), new Vector3(6.4f, 1.9f, 1.1f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Fort_NW_Side", new Vector3(-5.2f, 1.2f, 8.2f), new Vector3(1.2f, 2.4f, 3.8f), 18f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Fort_NE_Side", new Vector3(5.2f, 1.2f, 8.2f), new Vector3(1.2f, 2.4f, 3.8f), -18f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Fort_SW_Side", new Vector3(-5.2f, 1.2f, -8.2f), new Vector3(1.2f, 2.4f, 3.8f), -18f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Fort_SE_Side", new Vector3(5.2f, 1.2f, -8.2f), new Vector3(1.2f, 2.4f, 3.8f), 18f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Mid_Obelisk_W", new Vector3(-11.5f, 1.6f, 0f), new Vector3(2.2f, 3.2f, 2.2f), 45f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Mid_Obelisk_E", new Vector3(11.5f, 1.6f, 0f), new Vector3(2.2f, 3.2f, 2.2f), 45f, accentColor, rng);
                break;

            case 2:
                presetName = "Labyrinth Maze";
                SpawnRandomObstacle(obsParent, "Maze_C1", new Vector3(-4.5f * mx, 1.35f, 2.5f * mz), new Vector3(6.2f, 2.7f, 1.0f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Maze_C2", new Vector3(4.5f * mx, 1.35f, -2.5f * mz), new Vector3(6.2f, 2.7f, 1.0f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Maze_V1", new Vector3(-8.5f * mx, 1.35f, -4.0f * mz), new Vector3(1.0f, 2.7f, 6.5f), 0f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Maze_V2", new Vector3(8.5f * mx, 1.35f, 4.0f * mz), new Vector3(1.0f, 2.7f, 6.5f), 0f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Maze_Outer_NW", new Vector3(-13.5f, 1.2f, 9.5f), new Vector3(4.8f, 2.4f, 1.2f), 20f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Maze_Outer_SE", new Vector3(13.5f, 1.2f, -9.5f), new Vector3(4.8f, 2.4f, 1.2f), 20f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Maze_Outer_NE", new Vector3(13.5f, 1.2f, 9.5f), new Vector3(1.2f, 2.4f, 4.8f), -15f, crateColor, rng);
                SpawnRandomObstacle(obsParent, "Maze_Outer_SW", new Vector3(-13.5f, 1.2f, -9.5f), new Vector3(1.2f, 2.4f, 4.8f), -15f, crateColor, rng);
                break;

            case 3:
                presetName = "Colosseum Pillars";
                SpawnRandomObstacle(obsParent, "Colosseum_Altar", new Vector3(0f, 0.75f, 0f), new Vector3(3.4f, 1.5f, 3.4f), 45f, accentColor, rng);
                const int ringCount = 8;
                const float ringRadius = 9.8f;
                for (int i = 0; i < ringCount; i++)
                {
                    float ang = (i * Mathf.PI * 2f / ringCount) + 0.35f;
                    Vector3 pos = new Vector3(Mathf.Cos(ang) * ringRadius, 1.65f, Mathf.Sin(ang) * ringRadius);
                    SpawnRandomObstacle(obsParent, $"Colosseum_Pillar_{i}", pos, new Vector3(1.9f, 3.3f, 1.9f), ang * Mathf.Rad2Deg, pillarColor, rng);
                }
                break;

            case 4:
                presetName = "Three-Lane Trench";
                SpawnRandomObstacle(obsParent, "LaneDiv_W_North", new Vector3(-6.8f, 1.3f, 6.2f), new Vector3(1.2f, 2.6f, 6.8f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "LaneDiv_W_South", new Vector3(-6.8f, 1.3f, -6.2f), new Vector3(1.2f, 2.6f, 6.8f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "LaneDiv_E_North", new Vector3(6.8f, 1.3f, 6.2f), new Vector3(1.2f, 2.6f, 6.8f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "LaneDiv_E_South", new Vector3(6.8f, 1.3f, -6.2f), new Vector3(1.2f, 2.6f, 6.8f), 0f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Mid_Bridge_Cover", new Vector3(0f, 0.8f, 0f), new Vector3(4.2f, 1.6f, 1.5f), 25f * mx, crateColor, rng);
                SpawnRandomObstacle(obsParent, "Side_Bunker_W", new Vector3(-14.5f, 0.95f, 0f), new Vector3(3.2f, 1.9f, 2.0f), 0f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Side_Bunker_E", new Vector3(14.5f, 0.95f, 0f), new Vector3(3.2f, 1.9f, 2.0f), 0f, accentColor, rng);
                break;

            case 5:
                presetName = "Ancient Ruins";
                SpawnRandomObstacle(obsParent, "Ruin_Monolith_1", new Vector3(-3.8f * mx, 1.7f, 3.2f * mz), new Vector3(1.8f, 3.4f, 1.8f), 18f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Ruin_FallenColumn_1", new Vector3(4.5f * mx, 0.65f, 2.0f * mz), new Vector3(5.6f, 1.3f, 1.4f), -32f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Ruin_Monolith_2", new Vector3(3.8f * mx, 1.7f, -3.2f * mz), new Vector3(1.8f, 3.4f, 1.8f), -18f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Ruin_FallenColumn_2", new Vector3(-4.5f * mx, 0.65f, -2.0f * mz), new Vector3(5.6f, 1.3f, 1.4f), 32f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Ruin_Step_NW", new Vector3(-11.0f, 0.85f, 8.5f), new Vector3(3.5f, 1.7f, 2.4f), 40f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Ruin_Step_SE", new Vector3(11.0f, 0.85f, -8.5f), new Vector3(3.5f, 1.7f, 2.4f), 40f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Ruin_Step_NE", new Vector3(12.0f, 1.25f, 7.5f), new Vector3(2.4f, 2.5f, 2.4f), 15f, crateColor, rng);
                SpawnRandomObstacle(obsParent, "Ruin_Step_SW", new Vector3(-12.0f, 1.25f, -7.5f), new Vector3(2.4f, 2.5f, 2.4f), 15f, crateColor, rng);
                break;

            case 6:
                presetName = "Diamond Citadel";
                SpawnRandomObstacle(obsParent, "Diamond_NW", new Vector3(-4.6f, 1.25f, 4.6f), new Vector3(5.5f, 2.5f, 1.0f), -45f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Diamond_NE", new Vector3(4.6f, 1.25f, 4.6f), new Vector3(5.5f, 2.5f, 1.0f), 45f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Diamond_SW", new Vector3(-4.6f, 1.25f, -4.6f), new Vector3(5.5f, 2.5f, 1.0f), 45f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Diamond_SE", new Vector3(4.6f, 1.25f, -4.6f), new Vector3(5.5f, 2.5f, 1.0f), -45f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Diamond_Core", new Vector3(0f, 1.5f, 0f), new Vector3(1.8f, 3.0f, 1.8f), 45f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Outer_Pillar_W", new Vector3(-14.0f, 1.5f, 0f), new Vector3(2.2f, 3.0f, 2.2f), 0f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Outer_Pillar_E", new Vector3(14.0f, 1.5f, 0f), new Vector3(2.2f, 3.0f, 2.2f), 0f, pillarColor, rng);
                break;

            case 7:
                presetName = "Cargo Crate Yard";
                SpawnCrateCluster(obsParent, "Cluster_Center_W", new Vector3(-4.8f * mx, 0f, 1.5f * mz), crateColor, pillarColor, rng);
                SpawnCrateCluster(obsParent, "Cluster_Center_E", new Vector3(4.8f * mx, 0f, -1.5f * mz), crateColor, pillarColor, rng);
                SpawnCrateCluster(obsParent, "Cluster_NW", new Vector3(-11.5f, 0f, 7.5f), crateColor, accentColor, rng);
                SpawnCrateCluster(obsParent, "Cluster_NE", new Vector3(11.5f, 0f, 7.5f), crateColor, accentColor, rng);
                SpawnCrateCluster(obsParent, "Cluster_SW", new Vector3(-11.5f, 0f, -7.5f), crateColor, accentColor, rng);
                SpawnCrateCluster(obsParent, "Cluster_SE", new Vector3(11.5f, 0f, -7.5f), crateColor, accentColor, rng);
                break;

            case 8:
                presetName = "Chevron Gauntlet";
                SpawnRandomObstacle(obsParent, "Chev_N_Left", new Vector3(-3.2f, 1.15f, 5.8f), new Vector3(4.8f, 2.3f, 1.0f), 28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Chev_N_Right", new Vector3(3.2f, 1.15f, 5.8f), new Vector3(4.8f, 2.3f, 1.0f), -28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Chev_S_Left", new Vector3(-3.2f, 1.15f, -5.8f), new Vector3(4.8f, 2.3f, 1.0f), -28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Chev_S_Right", new Vector3(3.2f, 1.15f, -5.8f), new Vector3(4.8f, 2.3f, 1.0f), 28f, wallColor, rng);
                SpawnRandomObstacle(obsParent, "Gauntlet_Mid_W", new Vector3(-9.5f, 1.4f, 0f), new Vector3(2.2f, 2.8f, 4.4f), 0f, pillarColor, rng);
                SpawnRandomObstacle(obsParent, "Gauntlet_Mid_E", new Vector3(9.5f, 1.4f, 0f), new Vector3(2.2f, 2.8f, 4.4f), 0f, pillarColor, rng);
                break;

            case 9:
                presetName = "Spiral Sanctuary";
                for (int b = 0; b < 4; b++)
                {
                    float baseAng = b * 90f + (mirrorX ? 32f : -32f);
                    float rad = baseAng * Mathf.Deg2Rad;
                    Vector3 pos = new Vector3(Mathf.Cos(rad) * 6.5f, 1.25f, Mathf.Sin(rad) * 6.5f);
                    SpawnRandomObstacle(obsParent, $"Spiral_Blade_{b}", pos, new Vector3(6.0f, 2.5f, 1.1f), baseAng + 35f, wallColor, rng);
                }
                SpawnRandomObstacle(obsParent, "Spiral_Outer_NW", new Vector3(-13.0f, 1.1f, 9.0f), new Vector3(2.6f, 2.2f, 2.6f), 20f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Spiral_Outer_NE", new Vector3(13.0f, 1.1f, 9.0f), new Vector3(2.6f, 2.2f, 2.6f), -20f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Spiral_Outer_SW", new Vector3(-13.0f, 1.1f, -9.0f), new Vector3(2.6f, 2.2f, 2.6f), -20f, accentColor, rng);
                SpawnRandomObstacle(obsParent, "Spiral_Outer_SE", new Vector3(13.0f, 1.1f, -9.0f), new Vector3(2.6f, 2.2f, 2.6f), 20f, accentColor, rng);
                break;

            case 10:
                presetName = "Checkered Bunkers";
                float[] xs = new float[] { -12f, -4.5f, 4.5f, 12f };
                float[] zs = new float[] { -6.5f, 0f, 6.5f };
                int idx = 0;
                for (int ix = 0; ix < xs.Length; ix++)
                {
                    for (int iz = 0; iz < zs.Length; iz++)
                    {
                        idx++;
                        if ((ix + iz) % 2 == 0)
                        {
                            SpawnRandomObstacle(obsParent, $"Checker_Pillar_{idx}", new Vector3(xs[ix], 1.55f, zs[iz]), new Vector3(1.8f, 3.1f, 1.8f), 15f * idx, pillarColor, rng);
                        }
                        else
                        {
                            SpawnRandomObstacle(obsParent, $"Checker_Low_{idx}", new Vector3(xs[ix], 0.75f, zs[iz]), new Vector3(3.0f, 1.5f, 1.4f), -20f * idx, crateColor, rng);
                        }
                    }
                }
                break;

            default:
                presetName = "Wildcard Chaos";
                break;
        }

        int extraCount = (presetIndex == 11) ? rng.Next(18, 25) : rng.Next(8, 14);
        for (int i = 0; i < extraCount; i++)
        {
            float rx = -17.5f + (float)rng.NextDouble() * 35.0f;
            float rz = -16.5f + (float)rng.NextDouble() * 33.0f;
            if (!IsArenaPositionSafeFromSpawns(rx, rz, 4.6f)) continue;

            int shapeKind = rng.Next(0, 5);
            float yaw = (float)rng.NextDouble() * 360f;
            Color col = (shapeKind == 0) ? pillarColor
                      : (shapeKind == 1) ? wallColor
                      : (shapeKind == 2) ? crateColor
                      : accentColor;

            if (shapeKind == 0)
            {
                float w = 1.4f + (float)rng.NextDouble() * 1.1f;
                float h = 2.4f + (float)rng.NextDouble() * 1.3f;
                CreateRandomObstacleBlock(obsParent, $"Proc_Pillar_{i}", new Vector3(rx, h * 0.5f, rz), new Vector3(w, h, w), yaw, col, rng);
            }
            else if (shapeKind == 1)
            {
                float len = 3.0f + (float)rng.NextDouble() * 2.8f;
                float h = 1.6f + (float)rng.NextDouble() * 1.0f;
                CreateRandomObstacleBlock(obsParent, $"Proc_Wall_{i}", new Vector3(rx, h * 0.5f, rz), new Vector3(len, h, 0.95f), yaw, col, rng);
            }
            else if (shapeKind == 2)
            {
                float len = 2.4f + (float)rng.NextDouble() * 2.0f;
                float h = 0.95f + (float)rng.NextDouble() * 0.45f;
                CreateRandomObstacleBlock(obsParent, $"Proc_Barrier_{i}", new Vector3(rx, h * 0.5f, rz), new Vector3(len, h, 1.3f), yaw, col, rng);
            }
            else if (shapeKind == 3)
            {
                float s = 1.6f + (float)rng.NextDouble() * 1.2f;
                float h = 1.2f + (float)rng.NextDouble() * 0.9f;
                CreateRandomObstacleBlock(obsParent, $"Proc_Crate_{i}", new Vector3(rx, h * 0.5f, rz), new Vector3(s, h, s), yaw, col, rng);
            }
            else
            {
                float s = 1.8f + (float)rng.NextDouble() * 0.8f;
                CreateRandomObstacleBlock(obsParent, $"Proc_StackBase_{i}", new Vector3(rx, 0.65f, rz), new Vector3(s, 1.3f, s), yaw, crateColor, rng);
                CreateRandomObstacleBlock(obsParent, $"Proc_StackTop_{i}", new Vector3(rx + 0.15f, 1.75f, rz - 0.1f), new Vector3(s * 0.72f, 0.9f, s * 0.72f), yaw + 28f, accentColor, rng);
            }
        }

        Physics.SyncTransforms();
    }

    private static void SpawnCrateCluster(Transform parent, string prefix, Vector3 baseLocalPos, Color primaryCol, Color secondaryCol, System.Random rng)
    {
        float jx = ((float)rng.NextDouble() - 0.5f) * 1.4f;
        float jz = ((float)rng.NextDouble() - 0.5f) * 1.4f;
        Vector3 p = new Vector3(baseLocalPos.x + jx, 0f, baseLocalPos.z + jz);
        if (!IsArenaPositionSafeFromSpawns(p.x, p.z, 4.2f)) return;

        float yaw = (float)rng.NextDouble() * 360f;
        bool spawnTop = rng.NextDouble() > 0.35;
        CreateRandomObstacleBlock(parent, prefix + (spawnTop ? "_StackBase" : "_Base"), new Vector3(p.x, 0.85f, p.z), new Vector3(2.4f, 1.7f, 2.4f), yaw, primaryCol, rng);
        CreateRandomObstacleBlock(parent, prefix + "_Side", new Vector3(p.x + 1.6f, 0.55f, p.z + 0.6f), new Vector3(1.4f, 1.1f, 1.5f), yaw + 22f, secondaryCol, rng);
        if (spawnTop)
        {
            CreateRandomObstacleBlock(parent, prefix + "_Top", new Vector3(p.x - 0.2f, 2.15f, p.z + 0.1f), new Vector3(1.3f, 0.9f, 1.3f), yaw - 30f, secondaryCol, rng);
        }
    }

    private static void SpawnRandomObstacle(Transform parent, string name, Vector3 localPos, Vector3 scale, float baseYaw, Color color, System.Random rng)
    {
        float jx = ((float)rng.NextDouble() - 0.5f) * 1.2f;
        float jz = ((float)rng.NextDouble() - 0.5f) * 1.2f;
        float jYaw = ((float)rng.NextDouble() - 0.5f) * 16.0f;

        Vector3 finalPos = new Vector3(localPos.x + jx, localPos.y, localPos.z + jz);
        if (!IsArenaPositionSafeFromSpawns(finalPos.x, finalPos.z, 4.0f)) return;

        CreateRandomObstacleBlock(parent, name, finalPos, scale, baseYaw + jYaw, color, rng);
    }

    private static bool IsArenaPositionSafeFromSpawns(float localX, float localZ, float minClearance)
    {
        Vector2 pt = new Vector2(localX, localZ);
        if (Vector2.Distance(pt, new Vector2(0f, -12.0f)) < minClearance) return false;
        if (Vector2.Distance(pt, new Vector2(0f, 12.0f)) < minClearance) return false;
        if (Mathf.Abs(localX) > 19.2f || Mathf.Abs(localZ) > 19.2f) return false;
        return true;
    }

    private static void CreateRandomObstacleBlock(Transform parent, string name, Vector3 localPos, Vector3 scale, float yawDegrees, Color color, System.Random rng)
    {
        string key = ChooseObstacleKey(name, scale.x, scale.y, scale.z, rng);
        GameObject prefab = GetObstaclePrefab(key);
        if (prefab != null)
        {
            float finalX = scale.x;
            float finalZ = scale.z;
            float finalYaw = yawDegrees;

            bool isLongModel = key == "FallenLog" || key == "StoneWall" || key == "HedgeWall";
            if (isLongModel && finalZ > finalX)
            {
                finalYaw += 90f;
                float tmp = finalX;
                finalX = finalZ;
                finalZ = tmp;
            }
            else if (key == "Tree")
            {
                float naturalXZ = Mathf.Clamp(Mathf.Min(finalX, finalZ), 1.4f, 2.5f);
                finalX = naturalXZ;
                finalZ = naturalXZ;
            }

            GameObject obs = Object.Instantiate(prefab, parent, false);
            obs.name = name;
            float bottomY = localPos.y - (scale.y * 0.5f);
            obs.transform.localPosition = new Vector3(localPos.x, bottomY, localPos.z);
            obs.transform.localRotation = Quaternion.Euler(0f, finalYaw, 0f);
            obs.transform.localScale = new Vector3(finalX, scale.y, finalZ);
            return;
        }

        GameObject block = GameObject.CreatePrimitive(PrimitiveType.Cube);
        block.name = name;
        block.transform.SetParent(parent, false);
        block.transform.localPosition = localPos;
        block.transform.localRotation = Quaternion.Euler(0f, yawDegrees, 0f);
        block.transform.localScale = scale;
        block.GetComponent<Renderer>().sharedMaterial = GetArenaStoneBlockMaterial(color);
    }

    private static string ChooseObstacleKey(string name, float sx, float sy, float sz, System.Random rng)
    {
        float minHoriz = Mathf.Max(0.01f, Mathf.Min(sx, sz));
        float maxHoriz = Mathf.Max(sx, sz);
        float aspect = maxHoriz / minHoriz;
        double roll = rng != null ? rng.NextDouble() : 0.0;

        if (name.Contains("StackTop") || name.EndsWith("_Top") || name.Contains("StackBase"))
        {
            return "Crate";
        }
        if (name.Contains("Crate"))
        {
            return roll < 0.70 ? "Crate" : "Rock";
        }
        if (aspect <= 1.65f && sy >= 2.0f)
        {
            return roll < 0.55 ? "Tree" : "StonePillar";
        }
        if (aspect <= 1.65f)
        {
            if (roll < 0.45) return "Rock";
            if (roll < 0.75) return "Bush";
            return "Crate";
        }
        if (sy <= 1.65f)
        {
            return roll < 0.55 ? "FallenLog" : "StoneWall";
        }
        return roll < 0.50 ? "HedgeWall" : "StoneWall";
    }

    private static GameObject GetObstaclePrefab(string key)
    {
        if (string.IsNullOrEmpty(key)) return null;
        if (s_ObstaclePrefabs.TryGetValue(key, out GameObject cached) && cached != null)
        {
            return cached;
        }

        GameObject loaded = Resources.Load<GameObject>($"Prefabs/Arena3D/Obstacles/ArenaObstacle_{key}");
        if (loaded != null)
        {
            s_ObstaclePrefabs[key] = loaded;
        }
        return loaded;
    }

    private static void CreateArenaBlock(Transform parent, string name, Vector3 localPos, Vector3 scale, Color color, Material explicitMat = null)
    {
        GameObject block = GameObject.CreatePrimitive(PrimitiveType.Cube);
        block.name = name;
        block.transform.SetParent(parent, false);
        block.transform.localPosition = localPos;
        block.transform.localScale = scale;
        block.GetComponent<Renderer>().sharedMaterial = explicitMat != null ? explicitMat : GetArenaStoneBlockMaterial(color);
    }

    private static void EnsureEnvironmentMaterialTemplates()
    {
        if (s_SearchedEnvMats) return;
        s_SearchedEnvMats = true;
        s_FloorMatTemplate = Resources.Load<Material>("Models/ArenaEnvironment/Materials/Arena_Floor_Mat");
        s_WallMatTemplate = Resources.Load<Material>("Models/ArenaEnvironment/Materials/Arena_Wall_Mat");
        s_StoneBlockMatTemplate = Resources.Load<Material>("Models/ArenaEnvironment/Materials/Arena_StoneBlock_Mat");
    }

    private static Color ComputeTexturePreservingTint(Color rawTint, float strength)
    {
        float maxCh = Mathf.Max(rawTint.r, Mathf.Max(rawTint.g, rawTint.b));
        Color norm = maxCh > 0.001f ? (rawTint / maxCh) : Color.white;
        return Color.Lerp(Color.white, norm, strength);
    }

    private static void SetMaterialBaseColor(Material mat, Color color)
    {
        mat.color = color;
        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", color);
    }

    private static Material GetArenaFloorMaterial(Color biomeTint)
    {
        EnsureEnvironmentMaterialTemplates();
        if (s_FloorMatTemplate == null) return MaterialCache.GetColoredMaterial(biomeTint);
        if (s_FloorMatRuntime == null)
        {
            s_FloorMatRuntime = new Material(s_FloorMatTemplate) { name = "Arena_Floor_RuntimeMat" };
        }
        SetMaterialBaseColor(s_FloorMatRuntime, ComputeTexturePreservingTint(biomeTint, 0.38f));
        return s_FloorMatRuntime;
    }

    private static Material GetArenaWallMaterial(Color fallbackColor)
    {
        EnsureEnvironmentMaterialTemplates();
        return s_WallMatTemplate != null ? s_WallMatTemplate : MaterialCache.GetColoredMaterial(fallbackColor);
    }

    private static Material GetArenaStoneBlockMaterial(Color rawTint)
    {
        EnsureEnvironmentMaterialTemplates();
        if (s_StoneBlockMatTemplate == null) return MaterialCache.GetColoredMaterial(rawTint);

        Color tint = ComputeTexturePreservingTint(rawTint, 0.52f);
        int key = (Mathf.RoundToInt(tint.r * 31f) << 10)
                | (Mathf.RoundToInt(tint.g * 31f) << 5)
                | Mathf.RoundToInt(tint.b * 31f);
        if (s_StoneBlockMatCache.TryGetValue(key, out Material cached) && cached != null)
        {
            return cached;
        }

        Material cloned = new Material(s_StoneBlockMatTemplate) { name = $"Arena_StoneBlock_{key}" };
        SetMaterialBaseColor(cloned, tint);
        s_StoneBlockMatCache[key] = cloned;
        return cloned;
    }

    private static bool ComputeVisualLocalBounds(Transform avatarRoot, Transform visualRoot, out float minY, out float maxY)
    {
        minY = float.MaxValue;
        maxY = float.MinValue;
        bool found = false;

        Renderer[] renderers = visualRoot.GetComponentsInChildren<Renderer>(true);
        for (int i = 0; i < renderers.Length; i++)
        {
            Renderer r = renderers[i];
            if (r == null || !r.enabled || !r.gameObject.activeInHierarchy) continue;
            if (r is ParticleSystemRenderer) continue;

            string objName = r.gameObject.name;
            if (objName.IndexOf("ParryShield", System.StringComparison.OrdinalIgnoreCase) >= 0 ||
                objName.IndexOf("MuzzleFlash", System.StringComparison.OrdinalIgnoreCase) >= 0 ||
                objName.IndexOf("GunAura", System.StringComparison.OrdinalIgnoreCase) >= 0 ||
                objName.IndexOf("Wind", System.StringComparison.OrdinalIgnoreCase) >= 0 ||
                objName.IndexOf("HPBar", System.StringComparison.OrdinalIgnoreCase) >= 0 ||
                objName.IndexOf("Shadow", System.StringComparison.OrdinalIgnoreCase) >= 0)
            {
                continue;
            }

            Bounds b = r.bounds;
            if (b.size.sqrMagnitude < 0.00001f) continue;

            Vector3 c = b.center;
            Vector3 e = b.extents;
            for (int sx = -1; sx <= 1; sx += 2)
            {
                for (int sy = -1; sy <= 1; sy += 2)
                {
                    for (int sz = -1; sz <= 1; sz += 2)
                    {
                        Vector3 corner = new Vector3(c.x + sx * e.x, c.y + sy * e.y, c.z + sz * e.z);
                        float localY = avatarRoot.InverseTransformPoint(corner).y;
                        if (localY < minY) minY = localY;
                        if (localY > maxY) maxY = localY;
                        found = true;
                    }
                }
            }
        }

        if (!found)
        {
            minY = -0.95f;
            maxY = 1.05f;
        }
        return found;
    }

    private static void CreateRemoteWorldHPBar(
        Transform parent,
        bool opponentIsZombie,
        float localY,
        out Transform hpBarFill,
        out Renderer hpBarFillRenderer,
        out Color hpBarBaseColor)
    {
        GameObject hpRoot = new GameObject("WorldHPBar");
        hpRoot.transform.SetParent(parent, false);
        hpRoot.transform.localPosition = new Vector3(0f, localY, 0f);
        hpRoot.AddComponent<FaceCameraBillboard>();

        GameObject bgQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
        bgQuad.name = "HPBar_BG";
        bgQuad.transform.SetParent(hpRoot.transform, false);
        bgQuad.transform.localPosition = Vector3.zero;
        bgQuad.transform.localScale = new Vector3(1.32f, 0.18f, 1f);
        MaterialCache.DestroyCollider(bgQuad);
        bgQuad.GetComponent<Renderer>().sharedMaterial = MaterialCache.GetColoredMaterial(new Color(0.08f, 0.08f, 0.10f));

        GameObject fillQuad = GameObject.CreatePrimitive(PrimitiveType.Quad);
        fillQuad.name = "HPBar_Fill";
        fillQuad.transform.SetParent(hpRoot.transform, false);
        fillQuad.transform.localPosition = new Vector3(0f, 0f, -0.01f);
        fillQuad.transform.localScale = new Vector3(1.24f, 0.12f, 1f);
        MaterialCache.DestroyCollider(fillQuad);

        hpBarBaseColor = opponentIsZombie ? new Color(0.82f, 0.32f, 0.98f) : new Color(0.28f, 0.92f, 0.38f);
        hpBarFillRenderer = fillQuad.GetComponent<Renderer>();
        hpBarFillRenderer.sharedMaterial = MaterialCache.GetColoredMaterial(hpBarBaseColor);
        hpBarFill = fillQuad.transform;
    }
}
