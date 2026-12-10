using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Fast subterranean fungal assassin traveling across the 2D board from a clicked Nightcap Hive
/// to any targeted WallZombie:
/// - Renders an upturned dirt + glowing electric-cyan mycelium burrow LineRenderer trail,
///   a leading pointed dark-violet/cyan cap-fin cutting through the grass, and a pulsing cyan
///   target lock reticle under the zombie's feet.
/// - Freezes cleanly while `gridManager.is2DWorldPaused` is true.
/// - On reaching the target zombie, erupts with SFX and initiates 3D 1v1 combat as Shadowcap Assassin!
/// </summary>
public class FungalTravelRunner2D : MonoBehaviour
{
    private GridManager gridManager;
    private WallZombie targetZombie;
    private Vector3 lastKnownTargetPos;
    private Vector3 currentPos;

    private float travelSpeed = 7.4f;
    private float sampleTimer = 0f;
    private float rumbleCooldown = 0f;

    private readonly List<Vector3> dirtTrailPoints = new List<Vector3>();
    private LineRenderer dirtSeamLine;
    private LineRenderer glowVeinLine;
    private GameObject capFinObj;
    private GameObject targetReticleObj;

    public void Initialize(GridManager manager, Vector3 startWorldPos, WallZombie target)
    {
        gridManager = manager;
        targetZombie = target;

        float zLayer = manager != null ? (manager.transform.position.z - manager.wallThickness * 0.5f - 0.34f) : startWorldPos.z;
        currentPos = new Vector3(startWorldPos.x, startWorldPos.y - (manager != null ? manager.TileHeight * 0.15f : 0.2f), zLayer);
        transform.position = currentPos;
        lastKnownTargetPos = target != null ? new Vector3(target.transform.position.x, target.transform.position.y, zLayer) : currentPos + Vector3.right * 4f;

        BuildVisuals();
        RecordTrailPoint(currentPos);
    }

    private void BuildVisuals()
    {
        // 1. Dark upturned soil seam line behind runner
        GameObject dirtObj = new GameObject("DirtSeamTrail");
        dirtObj.transform.SetParent(transform, false);
        dirtSeamLine = dirtObj.AddComponent<LineRenderer>();
        ConfigureLine(dirtSeamLine, new Color(0.28f, 0.19f, 0.12f, 0.96f), 0.34f, 0.18f, 16);

        // 2. Electric cyan glowing mycelium core trail
        GameObject veinObj = new GameObject("CyanMyceliumTrail");
        veinObj.transform.SetParent(transform, false);
        glowVeinLine = veinObj.AddComponent<LineRenderer>();
        ConfigureLine(glowVeinLine, new Color(0.16f, 0.96f, 1.0f, 0.98f), 0.13f, 0.05f, 17);

        // 3. Subterranean dorsal cap-fin slicing above ground
        capFinObj = new GameObject("BurrowCapFin");
        capFinObj.transform.SetParent(transform, false);
        capFinObj.transform.position = currentPos + new Vector3(0f, 0.08f, -0.02f);
        SpriteRenderer finSr = capFinObj.AddComponent<SpriteRenderer>();
        Sprite finSpr = GameVisuals.GetPlantSprite(PlantType.FungalAssassin);
        finSr.sprite = finSpr != null ? finSpr : GameVisuals.GetSolidWhiteTileSprite();
        finSr.color = new Color(0.75f, 0.92f, 1.0f, 0.95f);
        finSr.sortingOrder = 19;
        float finScale = (gridManager != null ? gridManager.TileHeight * 0.32f : 0.45f) * 0.52f;
        capFinObj.transform.localScale = new Vector3(finScale, finScale * 0.72f, 1f);

        // 4. Target reticle locked under zombie
        targetReticleObj = new GameObject("FungalTargetReticle");
        targetReticleObj.transform.SetParent(transform, false);
        SpriteRenderer retSr = targetReticleObj.AddComponent<SpriteRenderer>();
        retSr.sprite = GameVisuals.GetSolidWhiteTileSprite();
        retSr.color = new Color(0.18f, 0.96f, 1.0f, 0.78f);
        retSr.sortingOrder = 18;
        float rScale = gridManager != null ? gridManager.TileWidth * 0.78f : 0.85f;
        targetReticleObj.transform.localScale = new Vector3(rScale, rScale * 0.36f, 1f);
        targetReticleObj.transform.position = lastKnownTargetPos + new Vector3(0f, -0.22f, 0.02f);
    }

    private static void ConfigureLine(LineRenderer lr, Color color, float startWidth, float endWidth, int sortingOrder)
    {
        lr.useWorldSpace = true;
        lr.positionCount = 0;
        lr.startWidth = startWidth;
        lr.endWidth = endWidth;
        lr.numCapVertices = 4;
        lr.numCornerVertices = 4;
        lr.sortingOrder = sortingOrder;
        lr.material = new Material(Shader.Find("Sprites/Default"));
        lr.startColor = color;
        lr.endColor = new Color(color.r, color.g, color.b, 0.15f);
    }

    private void RecordTrailPoint(Vector3 pos)
    {
        dirtTrailPoints.Add(new Vector3(pos.x, pos.y, pos.z + 0.02f));
        if (dirtTrailPoints.Count > 28)
        {
            dirtTrailPoints.RemoveAt(0);
        }

        if (dirtSeamLine != null)
        {
            dirtSeamLine.positionCount = dirtTrailPoints.Count;
            dirtSeamLine.SetPositions(dirtTrailPoints.ToArray());
        }
        if (glowVeinLine != null)
        {
            glowVeinLine.positionCount = dirtTrailPoints.Count;
            glowVeinLine.SetPositions(dirtTrailPoints.ToArray());
        }
    }

    private void Update()
    {
        if (gridManager == null)
        {
            Destroy(gameObject);
            return;
        }

        // Freeze runner progress whenever another 3D combat pauses the 2D board!
        if (gridManager.is2DWorldPaused || gridManager.matchResult != GridManager.MatchResult.InProgress)
        {
            return;
        }

        if (targetZombie == null || !targetZombie.IsAlive)
        {
            Destroy(gameObject);
            return;
        }

        float dt = Time.deltaTime;
        float zLayer = currentPos.z;
        lastKnownTargetPos = new Vector3(targetZombie.transform.position.x, targetZombie.transform.position.y - gridManager.TileHeight * 0.12f, zLayer);

        Vector3 toTarget = lastKnownTargetPos - currentPos;
        toTarget.z = 0f;
        float dist = toTarget.magnitude;

        if (dist <= 0.35f)
        {
            ArenaSfxPlayer.PlayFungalAmbushErupt();
            WallZombie victim = targetZombie;
            Destroy(gameObject);
            gridManager.TriggerZombiePlantClash(victim, null, PlantType.FungalAssassin, notifyNetwork: true);
            return;
        }

        Vector3 step = toTarget.normalized * (travelSpeed * dt);
        currentPos += step;
        currentPos.z = zLayer;
        transform.position = currentPos;

        sampleTimer += dt;
        if (sampleTimer >= 0.045f)
        {
            sampleTimer = 0f;
            RecordTrailPoint(currentPos);
        }

        rumbleCooldown -= dt;
        if (rumbleCooldown <= 0f)
        {
            rumbleCooldown = 0.65f;
            ArenaSfxPlayer.PlayFungalTravelRumble(0.55f);
        }

        if (capFinObj != null)
        {
            float bob = Mathf.Sin(Time.time * 24f) * 0.04f;
            capFinObj.transform.position = currentPos + new Vector3(0f, 0.07f + bob, -0.02f);
            float faceSign = step.x >= 0f ? 1f : -1f;
            Vector3 sc = capFinObj.transform.localScale;
            sc.x = Mathf.Abs(sc.x) * faceSign;
            capFinObj.transform.localScale = sc;
        }

        if (targetReticleObj != null)
        {
            float pulse = 1.0f + 0.16f * Mathf.Sin(Time.time * 12f);
            float baseW = gridManager.TileWidth * 0.78f;
            targetReticleObj.transform.localScale = new Vector3(baseW * pulse, baseW * 0.36f * pulse, 1f);
            targetReticleObj.transform.position = lastKnownTargetPos + new Vector3(0f, -0.10f, 0.02f);
            targetReticleObj.transform.Rotate(0f, 0f, dt * 80f, Space.Self);
        }
    }
}
