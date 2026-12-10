using UnityEngine;

/// <summary>
/// Nightcap Hive (`FungalHive`) 2D plant: clickable launcher with a 30s board recharge timer
/// (automatically frozen whenever `IsWorldPaused` / another 3D combat occurs).
/// Clicking it while ready locks onto any clicked zombie anywhere on the board and dispatches
/// a fast underground FungalTravelRunner2D assassin to intercept and start 3D 1v1 combat.
/// </summary>
public class FungalHivePlant : PlaceholderPlant
{
    [Header("Nightcap Hive 2D Launch Settings")]
    public float launchCooldownDuration = 30.0f;
    public float launchCooldownRemaining = 0.0f;

    private SpriteRenderer spriteRenderer;
    private GameObject rechargeBarRoot;
    private Transform rechargeBarFill;
    private Transform readyBeacon;
    private float pulsePhase;

    public bool IsReadyToLaunch => launchCooldownRemaining <= 0.01f && !IsWorldPaused;
    public float RechargeProgress01 => launchCooldownDuration > 0.01f
        ? 1f - Mathf.Clamp01(launchCooldownRemaining / launchCooldownDuration)
        : 1f;

    public override void Initialize(GridManager manager, PlantType type, int tileRow, int tileColumn)
    {
        base.Initialize(manager, PlantType.FungalHive, tileRow, tileColumn);
        launchCooldownDuration = manager != null ? manager.fungalHiveLaunchCooldown2D : 30.0f;
        launchCooldownRemaining = 0f;
        spriteRenderer = GetComponent<SpriteRenderer>();
        EnsureStatusVisuals();
        UpdateStatusVisuals();
    }

    protected override void ApplyDefinition(PlantDefinitionSO def)
    {
        base.ApplyDefinition(def);
        if (def != null && def.actionInterval2D > 1f)
        {
            launchCooldownDuration = def.actionInterval2D;
        }
    }

    protected override void OnPlantTick()
    {
        if (launchCooldownRemaining > 0f)
        {
            // Automatically freezes whenever IsWorldPaused == true because OnPlantTick() only runs unpaused
            launchCooldownRemaining = Mathf.Max(0f, launchCooldownRemaining - Time.deltaTime);
        }

        pulsePhase += Time.deltaTime * 4.2f;
        UpdateStatusVisuals();
    }

    public bool CanTargetZombieNow()
    {
        return gameObject.activeInHierarchy && currentHealth > 0 && launchCooldownRemaining <= 0.01f;
    }

    public bool TriggerLaunch(WallZombie target)
    {
        if (gridManager == null || target == null || !target.IsAlive || !CanTargetZombieNow())
        {
            return false;
        }

        launchCooldownRemaining = launchCooldownDuration;
        UpdateStatusVisuals();

        PlantBobber bob = GetComponent<PlantBobber>();
        bob?.TriggerRecoil(0.38f);
        bob?.TriggerWobble(8f);

        ArenaSfxPlayer.PlayFungalBurrowLaunch();
        ArenaSfxPlayer.PlayFungalTravelRumble(0.85f);

        gridManager.SpawnFungalTravelRunner(transform.position, target);
        return true;
    }

    private void EnsureStatusVisuals()
    {
        if (rechargeBarRoot != null) return;

        Sprite solid = GameVisuals.GetSolidWhiteTileSprite();
        float invScale = transform.localScale.x > 0.01f ? (1f / transform.localScale.x) : 1f;

        rechargeBarRoot = new GameObject("HiveRechargeBar");
        rechargeBarRoot.transform.SetParent(transform, false);
        rechargeBarRoot.transform.localPosition = new Vector3(0f, -0.14f * invScale, -0.05f);
        rechargeBarRoot.transform.localScale = new Vector3(invScale, invScale, 1f);

        GameObject bg = new GameObject("BarBg");
        bg.transform.SetParent(rechargeBarRoot.transform, false);
        bg.transform.localScale = new Vector3(0.95f, 0.14f, 1f);
        SpriteRenderer bgSr = bg.AddComponent<SpriteRenderer>();
        bgSr.sprite = solid;
        bgSr.color = new Color(0.08f, 0.05f, 0.14f, 0.88f);
        bgSr.sortingOrder = 14;

        GameObject fillObj = new GameObject("BarFill");
        fillObj.transform.SetParent(rechargeBarRoot.transform, false);
        fillObj.transform.localScale = new Vector3(0.90f, 0.09f, 1f);
        SpriteRenderer fSr = fillObj.AddComponent<SpriteRenderer>();
        fSr.sprite = solid;
        fSr.color = new Color(0.18f, 0.96f, 1.0f, 1f);
        fSr.sortingOrder = 15;
        rechargeBarFill = fillObj.transform;

        GameObject beaconObj = new GameObject("ReadyBeacon");
        beaconObj.transform.SetParent(transform, false);
        beaconObj.transform.localPosition = new Vector3(0f, 0.08f * invScale, 0.02f);
        beaconObj.transform.localScale = new Vector3(0.60f * invScale, 0.22f * invScale, 1f);
        SpriteRenderer bSr = beaconObj.AddComponent<SpriteRenderer>();
        bSr.sprite = solid;
        bSr.color = new Color(0.15f, 0.96f, 1.0f, 0.36f);
        bSr.sortingOrder = 9;
        readyBeacon = beaconObj.transform;
    }

    private void UpdateStatusVisuals()
    {
        if (spriteRenderer == null) spriteRenderer = GetComponent<SpriteRenderer>();
        bool ready = launchCooldownRemaining <= 0.01f;
        bool isSelectedForTarget = gridManager != null && gridManager.ActiveTargetingHive == this;

        if (spriteRenderer != null)
        {
            if (isSelectedForTarget)
            {
                float p = 0.85f + 0.15f * Mathf.Sin(Time.unscaledTime * 9f);
                spriteRenderer.color = new Color(0.55f * p, 1.0f, 1.0f, 1f);
            }
            else if (ready)
            {
                spriteRenderer.color = Color.white;
            }
            else
            {
                spriteRenderer.color = new Color(0.60f, 0.56f, 0.72f, 0.92f);
            }
        }

        if (rechargeBarRoot != null)
        {
            rechargeBarRoot.SetActive(!ready);
            if (!ready && rechargeBarFill != null)
            {
                float frac = Mathf.Clamp01(RechargeProgress01);
                rechargeBarFill.localScale = new Vector3(Mathf.Max(0.02f, 0.90f * frac), 0.09f, 1f);
                rechargeBarFill.localPosition = new Vector3(-0.45f * (1f - frac), 0f, 0f);
            }
        }

        if (readyBeacon != null)
        {
            readyBeacon.gameObject.SetActive(ready);
            if (ready)
            {
                float s = isSelectedForTarget ? (1.18f + 0.14f * Mathf.Sin(Time.unscaledTime * 8f)) : (0.95f + 0.08f * Mathf.Sin(pulsePhase));
                float invScale = transform.localScale.x > 0.01f ? (1f / transform.localScale.x) : 1f;
                readyBeacon.localScale = new Vector3(0.64f * invScale * s, 0.24f * invScale * s, 1f);
            }
        }
    }
}
