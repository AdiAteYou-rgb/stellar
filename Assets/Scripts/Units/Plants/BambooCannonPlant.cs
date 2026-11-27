using UnityEngine;

/// <summary>
/// Bamboo Cannon plant: horizontal 2-tile artillery unit that lobs arcing bamboo mortar shells
/// with AoE splash damage across its lane and adjacent rows.
/// </summary>
public class BambooCannonPlant : PlaceholderPlant
{
    [Header("Bamboo Cannon Settings")]
    public int shellDamage = 55;
    public float splashRadius = 2.6f;

    public override void Initialize(GridManager manager, PlantType type, int tileRow, int tileColumn)
    {
        base.Initialize(manager, PlantType.BambooCannon, tileRow, tileColumn);
    }

    protected override void ApplyDefinition(PlantDefinitionSO def)
    {
        base.ApplyDefinition(def);
        if (def == null) return;
        shootInterval = def.actionInterval2D;
        shellDamage = def.projectileDamage2D;
        splashRadius = def.splashRadius2D;
    }

    protected override void OnPlantTick()
    {
        if (gridManager == null) return;

        WallZombie target = gridManager.FindBambooCannonTarget(row, transform.position.x);
        if (target != null)
        {
            actionTimer += Time.deltaTime;
            if (actionTimer >= shootInterval)
            {
                actionTimer = 0f;
                Vector3 muzzlePos = transform.position + new Vector3(gridManager.TileWidth * 0.72f, 0.52f, -0.15f);

                float minBoardX = gridManager.DefenseLineX + 0.4f;
                float maxBoardX = gridManager.transform.position.x + gridManager.wallWidth * 0.5f - 0.3f;
                Vector3 targetPos = new Vector3(
                    Mathf.Clamp(target.transform.position.x - 0.25f, minBoardX, maxBoardX),
                    target.transform.position.y,
                    muzzlePos.z);

                gridManager.SpawnBambooShellProjectile(row, muzzlePos, targetPos, shellDamage, splashRadius);

                PlantBobber bob = GetComponent<PlantBobber>();
                bob?.TriggerRecoil(0.45f);
                bob?.TriggerWobble(-6f);
            }
        }
        else
        {
            // Pre-charge cannon so it fires promptly when a zombie enters range
            actionTimer = Mathf.Min(actionTimer + Time.deltaTime, shootInterval * 0.80f);
        }
    }
}
