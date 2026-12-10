using System.Collections.Generic;
using UnityEngine;
using Stellar.Combat;

/// <summary>
/// Manages the 3D 1v1 Arena combat lifecycle: clash camera zoom, 3D environment & opponent avatar,
/// Plant & Zombie arena abilities, raycast/melee hit detection, pose/combat sync, and resolution.
/// </summary>
public class ArenaCombatController : MonoBehaviour
{
    private GridManager grid;
    private readonly ArenaSparringBot sparringBot = new ArenaSparringBot();
    private readonly ArenaHudRenderer hudRenderer = new ArenaHudRenderer();
    private readonly ArenaLowHealthEffect lowHealthEffect = new ArenaLowHealthEffect();

    [Header("Low Health Red Vignette & SFX")]
    [Range(0.10f, 0.90f)] [SerializeField] private float lowHpVignetteStartPercent = 0.50f;
    [Range(0.10f, 0.90f)] [SerializeField] private float lowHpSfxStartPercent = 0.45f;
    [Range(0.0f, 1.0f)] [SerializeField] private float lowHpHeartbeatVolume = 0.85f;
    [SerializeField] private AudioClip lowHpHeartbeatClipOverride;

    // Clash & zoom state
    private bool isZoomingIntoClash = false;
    private bool isIn3DArena = false;
    private float clashZoomTimer = 0f;
    private Vector3 clashZoomStartCamPos;
    private Vector3 clashZoomTargetCamPos;
    private float clashZoomStartOrthoSize;
    private WallZombie clashingZombie;
    private PlaceholderPlant clashingPlant;
    private int clashingPlantRow = -1;
    private int clashingPlantCol = -1;
    private PlantType clashingPlantType = PlantType.Rose;
    private ZombieType clashingZombieType = ZombieType.Normal;
    private float clashRetrySendTimer = 0f;
    private bool localInitiatedCurrentClash = false;

    // 3D Arena objects & layout
    private GameObject arena3DRoot;
    private GameObject arenaObstaclesRoot;
    private Renderer arenaFloorRenderer;
    private int currentArenaLayoutSeed = 0;
    private int currentClashId = 0;
    private readonly HashSet<int> activeClashIds = new HashSet<int>();
    private readonly HashSet<int> resolvedClashIds = new HashSet<int>();
    private float lastArenaExitUnscaledTime = -999f;
    private int lastResolvedPlantRow = -1;
    private int lastResolvedPlantCol = -1;
    private string currentArenaPresetName = "Random";
    private string currentArenaOpponentName = "OPPONENT";

    // Remote opponent state
    private GameObject remoteArenaAvatar;
    private CapsuleCollider remoteBodyHitbox;
    private SphereCollider remoteHeadHitbox;
    private Transform remoteZombieVisualRoot;
    private Transform remotePlantVisualRoot;
    private Vector3 remoteVisualBaseLocalPos = Vector3.zero;
    private float remoteStandingBodyHeight = 2.0f;
    private float remoteStandingBodyCenterY = 0f;
    private float remoteStandingHeadCenterY = 0.55f;
    private GameObject remoteParryShieldObj;
    private bool remoteIsBunnySliding = false;
    private bool remoteIsBucketParrying = false;
    private bool remoteHasParrySpeedBuff = false;
    private bool remoteIsFeralLunging = false;
    private bool remoteIsDurianRolling = false;
    private float remoteDurianRollAngle = 0f;
    private Vector3 remoteArenaTargetPos;
    private float remoteArenaTargetYaw;
    private bool hasRemoteArenaPose = false;
    private float arenaPoseSendTimer = 0f;

    // HP, Hitboxes, Abilities & Hit Indicator State
    private int localArenaMaxHP = 100;
    private int localArenaCurrentHP = 100;
    private int remoteArenaMaxHP = 150;
    private int remoteArenaCurrentHP = 150;
    private Transform remoteHpBarFill;
    private Renderer remoteHpBarFillRenderer;
    private Color remoteHpBarBaseColor = Color.green;

    private int arenaHitsLanded = 0;
    private float arenaHitIndicatorTimer = 0f;
    private string arenaLastHitLabel = "HIT!";
    private float remoteHitFlashTimer = 0f;
    private float remoteImmobilizedTimer = 0f;
    private float localAbilityLockTimer = 0f;
    private float remoteAbilityLockedTimer = 0f;

    private float arenaAbilityCooldownTimer = 0f;
    private float arenaPrimaryMaxCooldown = 1.0f;
    private float arenaSecondaryCooldownTimer = 0f;
    private float arenaSecondaryMaxCooldown = 5.0f;

    // Ability runtime states
    private bool isChargingRoseThorn = false;
    private float roseThornChargeTimer = 0f;
    private bool isDurianRollingLocal = false;
    private float durianRollTimer = 0f;
    private GameObject localDurianRollVisual;
    private GameObject localDurianShadowVisual;

    private bool isBucketParryingLocal = false;
    private float bucketParryTimer = 0f;
    private GameObject localBucketParryVisual;

    private bool isBunnySlidingLocal = false;
    private float bunnySlideTimer = 0f;
    private GameObject localBunnySlideVisual;

    private bool isFeralLungingLocal = false;
    private float feralLungeTimer = 0f;
    private bool feralLungeHitDealt = false;
    private GameObject localFeralLungeVisual;
    private GameObject localFeralLungeWindVisual;
    private GameObject localZombieHandsPovVisual;
    private ZombieHandsPovController localZombieHandsController;
    private int zombieSlashComboStep = 0;
    private float zombieSlashComboResetTimer = 0f;

    private float hazmatGunRecoilTimer = 0f;
    private bool isChargingHazmatBioLocal = false;
    private float hazmatBioChargeTimer = 0f;
    private GameObject localHazmatPovVisual;
    private float bambooCannonRecoilTimer = 0f;
    private bool bambooCannonLastShotWasMortar = false;
    private bool bambooReloadSfxPlayed = false;
    private GameObject localBambooCannonPovVisual;

    // Fungal Plant (Nightcap Hive & Shadowcap Assassin) states
    private bool isControllingMotherAssassin = false;
    private int motherHiveSavedHP = 135;
    private Vector3 motherHiveArenaPos;
    private GameObject burrowedMotherPropObj;
    private bool isAssassinBurrowedLocal = false;
    private float assassinBurrowTimer = 0f;
    private const float AssassinBurrowDuration = 4.0f;
    private const float AssassinBurrowCooldown = 6.0f;
    private GameObject localFungalHandsPovVisual;
    private FungalAssassinHandsPovController localFungalHandsController;
    private int assassinSlashComboStep = 0;
    private float assassinSlashComboResetTimer = 0f;

    private bool arenaResolving = false;
    private bool arenaZombieWon = false;
    private float arenaResolveTimer = 0f;

    public bool IsIn3DArena => isIn3DArena;
    public bool IsZoomingIntoClash => isZoomingIntoClash;

    public void Initialize(GridManager manager)
    {
        grid = manager;
    }

    public void ResetSessionState()
    {
        clashingZombie = null;
        clashingPlant = null;
        clashingPlantRow = -1;
        clashingPlantCol = -1;
        currentClashId = 0;
        activeClashIds.Clear();
        resolvedClashIds.Clear();
        lastResolvedPlantRow = -1;
        lastResolvedPlantCol = -1;
        lastArenaExitUnscaledTime = -999f;
        isZoomingIntoClash = false;
        isIn3DArena = false;
        arenaResolving = false;
        sparringBot.Reset();
        lowHealthEffect.Reset();
    }

    private void OnDisable()
    {
        lowHealthEffect.Reset();
    }

    // ==================== CLASH TRIGGER & ZOOM ====================

    public void TriggerZombiePlantClash(WallZombie zombie, PlaceholderPlant plant, PlantType fallbackType, bool notifyNetwork = true)
    {
        if (grid == null || grid.is2DWorldPaused || isZoomingIntoClash || isIn3DArena)
        {
            return;
        }

        PlantType pType = (plant != null) ? plant.plantType : fallbackType;
        ZombieType zType = (zombie != null) ? zombie.zombieType : clashingZombieType;
        int r = (plant != null) ? plant.row : (zombie != null ? zombie.row : 0);
        int c = (plant != null) ? plant.column : 0;

        clashingPlantRow = r;
        clashingPlantCol = c;
        clashingPlantType = pType;
        clashingZombieType = zType;

        if (notifyNetwork)
        {
            currentClashId = Random.Range(100000, 999999999);
            activeClashIds.Clear();
            activeClashIds.Add(currentClashId);
            localInitiatedCurrentClash = true;
            clashRetrySendTimer = 0.22f;
            currentArenaLayoutSeed = Random.Range(1000, 9999999);
            grid.NotifyClashStarted(r, c, pType, grid.GetEffectiveLocalRole(), zType, currentClashId);
            grid.NotifyArenaSeed(currentArenaLayoutSeed);
        }
        else
        {
            localInitiatedCurrentClash = false;
            if (currentArenaLayoutSeed == 0)
            {
                currentArenaLayoutSeed = Random.Range(1000, 9999999);
            }
        }

        grid.is2DWorldPaused = true;
        grid.isPlantSelected = false;
        grid.isZombieSelected = false;
        grid.HideAllPreviewGhosts();

        clashingZombie = zombie;
        clashingPlant = plant;
        if (zombie != null)
        {
            zombie.MarkClashResolved();
        }

        Camera cam = grid.GetTargetCamera();
        if (cam != null)
        {
            clashZoomStartCamPos = cam.transform.position;
            clashZoomStartOrthoSize = cam.orthographicSize;

            Vector3 zPos = zombie != null ? zombie.transform.position : (plant != null ? plant.transform.position : transform.position);
            Vector3 pPos = plant != null ? plant.transform.position : zPos;
            Vector3 midpoint = (zPos + pPos) * 0.5f;
            clashZoomTargetCamPos = new Vector3(midpoint.x, midpoint.y, clashZoomStartCamPos.z);
        }

        clashZoomTimer = 0f;
        isZoomingIntoClash = true;
    }

    public void TriggerRemoteClash(
        int row,
        int col,
        PlantType plantType,
        MultiplayerMenuManager.PlayerRole remoteInitiatorRole = MultiplayerMenuManager.PlayerRole.None,
        ZombieType zombieType = ZombieType.Normal,
        int clashId = 0)
    {
        if (grid == null) return;
        if (clashId != 0 && resolvedClashIds.Contains(clashId)) return;
        if (clashId == 0 && (Time.unscaledTime - lastArenaExitUnscaledTime) < 0.75f && row == lastResolvedPlantRow && col == lastResolvedPlantCol)
        {
            return;
        }

        grid.gameplayActive = true;

        if (remoteInitiatorRole == MultiplayerMenuManager.PlayerRole.Zombie)
        {
            grid.SetLocalRole(MultiplayerMenuManager.PlayerRole.Plant);
        }
        else if (remoteInitiatorRole == MultiplayerMenuManager.PlayerRole.Plant)
        {
            grid.SetLocalRole(MultiplayerMenuManager.PlayerRole.Zombie);
        }

        PlaceholderPlant plant = grid.GetPlacedPlantAt(row, col);
        Vector3 refPos = plant != null ? plant.transform.position : grid.GetTileWorldPosition(row, col, 0f);
        WallZombie best = grid.FindClosestZombieInRow(row, refPos);

        if (grid.is2DWorldPaused || isZoomingIntoClash || isIn3DArena)
        {
            if (grid.matchResult != GridManager.MatchResult.InProgress || arenaResolving)
            {
                return;
            }

            if (clashId != 0)
            {
                activeClashIds.Add(clashId);
                if (currentClashId == 0) currentClashId = clashId;
            }

            bool wasMissingMetadata = clashingPlantRow < 0;
            if (wasMissingMetadata)
            {
                clashingPlantRow = row;
                clashingPlantCol = col;
                clashingPlantType = plantType;
                clashingZombieType = (best != null) ? best.zombieType : zombieType;
            }
            if (clashingPlant == null && plant != null)
            {
                clashingPlant = plant;
            }
            if (clashingZombie == null && best != null)
            {
                clashingZombie = best;
                clashingZombieType = best.zombieType;
                best.MarkClashResolved();
            }
            if (wasMissingMetadata && isIn3DArena && arenaHitsLanded == 0)
            {
                Enter3D1v1Arena();
            }
            return;
        }

        currentClashId = clashId;
        activeClashIds.Clear();
        if (clashId != 0)
        {
            activeClashIds.Add(clashId);
        }

        clashingPlantRow = row;
        clashingPlantCol = col;
        clashingPlantType = plantType;
        clashingZombieType = (best != null) ? best.zombieType : zombieType;

        TriggerZombiePlantClash(best, plant, plantType, notifyNetwork: false);
    }

    public void UpdateClashZoomAnimation()
    {
        if (grid == null) return;

        clashZoomTimer += Time.deltaTime;
        float t = Mathf.Clamp01(clashZoomTimer / Mathf.Max(0.1f, grid.clashZoomDuration));
        float smoothT = Mathf.SmoothStep(0f, 1f, t);

        if (localInitiatedCurrentClash && !hasRemoteArenaPose && !arenaResolving)
        {
            clashRetrySendTimer -= Time.deltaTime;
            if (clashRetrySendTimer <= 0f)
            {
                clashRetrySendTimer = 0.25f;
                grid.NotifyClashStarted(clashingPlantRow, clashingPlantCol, clashingPlantType, grid.GetEffectiveLocalRole(), clashingZombieType, currentClashId);
                grid.NotifyArenaSeed(currentArenaLayoutSeed);
            }
        }

        Camera cam = grid.GetTargetCamera();
        if (cam != null)
        {
            cam.transform.position = Vector3.Lerp(clashZoomStartCamPos, clashZoomTargetCamPos, smoothT);
            cam.orthographicSize = Mathf.Lerp(clashZoomStartOrthoSize, grid.clashTargetOrthoSize, smoothT);
        }

        if (t >= 1.0f)
        {
            isZoomingIntoClash = false;
            Enter3D1v1Arena();
        }
    }

    // ==================== ARENA ENTRY, TICK & EXIT ====================

    public void TickArena(bool isHostOrSolo)
    {
        if (!isIn3DArena || grid == null) return;

        UpdateArenaNetworking();

        if (arenaResolving)
        {
            lowHealthEffect.Update(
                transform,
                isActive: false,
                hpPercent: 1f,
                dt: Time.deltaTime,
                vignetteStartPct: lowHpVignetteStartPercent,
                sfxStartPct: lowHpSfxStartPercent,
                maxVolume: lowHpHeartbeatVolume,
                clipOverride: lowHpHeartbeatClipOverride);
            arenaResolveTimer -= Time.deltaTime;
            if (arenaResolveTimer <= 0f)
            {
                FinishArenaResolution();
            }
            return;
        }

        UpdateArenaCombat();
        float localHpPct = (float)localArenaCurrentHP / Mathf.Max(1, localArenaMaxHP);
        lowHealthEffect.Update(
            transform,
            isActive: true,
            hpPercent: localHpPct,
            dt: Time.deltaTime,
            vignetteStartPct: lowHpVignetteStartPercent,
            sfxStartPct: lowHpSfxStartPercent,
            maxVolume: lowHpHeartbeatVolume,
            clipOverride: lowHpHeartbeatClipOverride);

        if (isHostOrSolo)
        {
            if (Input.GetKeyDown(KeyCode.N))
            {
                ResolveArena(zombieWon: true, notifyNetwork: true);
            }
            else if (Input.GetKeyDown(KeyCode.M))
            {
                ResolveArena(zombieWon: false, notifyNetwork: true);
            }
            else if (Input.GetKeyDown(KeyCode.R))
            {
                currentArenaLayoutSeed = Random.Range(1000, 9999999);
                RebuildRandomArenaLayout(currentArenaLayoutSeed);
                grid.NotifyArenaSeed(currentArenaLayoutSeed);
            }
        }

        if (Input.GetKeyDown(KeyCode.Backspace))
        {
            Exit3DArenaBackTo2DWall(destroyZombie: true);
        }
    }

    public void LateTickArena()
    {
        if (!isIn3DArena || !isDurianRollingLocal || grid == null) return;
        UpdateLocalDurianRollVisualTransform(grid.GetPrimaryPlayerController());
    }

    public void DrawArenaHUD()
    {
        if (!isIn3DArena || grid == null) return;

        bool isZombie = grid.GetEffectiveLocalRole() == MultiplayerMenuManager.PlayerRole.Zombie;
        PlantType activePlant = (clashingPlant != null) ? clashingPlant.plantType : clashingPlantType;
        ZombieType activeZombie = (clashingZombie != null) ? clashingZombie.zombieType : clashingZombieType;

        var state = new ArenaHudRenderer.ArenaHudState
        {
            isZombie = isZombie,
            activePlant = activePlant,
            activeZombie = activeZombie,
            presetName = currentArenaPresetName,
            localHP = localArenaCurrentHP,
            localMaxHP = localArenaMaxHP,
            remoteHP = remoteArenaCurrentHP,
            remoteMaxHP = remoteArenaMaxHP,
            hitsLanded = arenaHitsLanded,
            hitIndicatorTimer = arenaHitIndicatorTimer,
            lastHitLabel = arenaLastHitLabel,
            remoteHitFlashTimer = remoteHitFlashTimer,
            primaryCooldown = arenaAbilityCooldownTimer,
            primaryMaxCooldown = arenaPrimaryMaxCooldown,
            secondaryCooldown = arenaSecondaryCooldownTimer,
            secondaryMaxCooldown = arenaSecondaryMaxCooldown,
            localAbilityLockTimer = localAbilityLockTimer,
            remoteAbilityLockedTimer = remoteAbilityLockedTimer,
            remoteImmobilizedTimer = remoteImmobilizedTimer,
            hazmatDisruptDuration = grid.hazmatDisruptDuration,
            isChargingRoseThorn = isChargingRoseThorn,
            roseThornChargeTimer = roseThornChargeTimer,
            roseThornChargeDuration = grid.roseThornChargeDuration,
            isDurianRolling = isDurianRollingLocal,
            durianRollTimer = durianRollTimer,
            durianRollDuration = grid.durianRollDuration,
            isBucketParrying = isBucketParryingLocal,
            bucketParryTimer = bucketParryTimer,
            bucketParryDuration = grid.bucketParryDuration,
            bucketParrySpeedDuration = grid.bucketParrySpeedDuration,
            isBunnySliding = isBunnySlidingLocal,
            bunnySlideTimer = bunnySlideTimer,
            bunnySlideDuration = grid.bunnySlideDuration,
            isFeralLunging = isFeralLungingLocal,
            feralLungeTimer = feralLungeTimer,
            feralLungeDuration = grid.feralLungeDuration,
            isAssassinForm = !isZombie && (activePlant == PlantType.FungalAssassin || isControllingMotherAssassin),
            isAssassinBurrowed = isAssassinBurrowedLocal,
            assassinBurrowTimer = assassinBurrowTimer,
            assassinBurrowDuration = AssassinBurrowDuration,
            isControllingMotherAssassin = isControllingMotherAssassin,
            arenaResolving = arenaResolving,
            arenaZombieWon = arenaZombieWon,
            lowHpSeverity = lowHealthEffect.VignetteSeverity,
            lowHpHeartbeatPulse = lowHealthEffect.HeartbeatPulse,
            localDamageFlash = lowHealthEffect.DamageFlash,
            playerController = grid.GetPrimaryPlayerController(),
            gameConfig = grid.GameConfig
        };

        hudRenderer.Draw(in state);
    }

    public void Enter3D1v1Arena()
    {
        if (grid == null) return;

        isIn3DArena = true;
        arenaResolving = false;
        arenaPoseSendTimer = 0f;
        lowHealthEffect.Reset();
        grid.Pause2DMusic();

        bool isZombie = grid.GetEffectiveLocalRole() == MultiplayerMenuManager.PlayerRole.Zombie;
        PlantType activePlant = (clashingPlant != null) ? clashingPlant.plantType : clashingPlantType;
        ZombieType activeZombie = (clashingZombie != null) ? clashingZombie.zombieType : clashingZombieType;
        clashingPlantType = activePlant;
        clashingZombieType = activeZombie;

        PlantDefinitionSO plantDef = grid.GetPlantDefinition(activePlant);
        ZombieDefinitionSO zombieDef = grid.GetZombieDefinition(activeZombie);

        localArenaMaxHP = isZombie ? zombieDef.maxArenaHP : plantDef.maxArenaHP;
        localArenaCurrentHP = isZombie ? localArenaMaxHP : GetPlantStartingArenaHP(localArenaMaxHP, clashingPlant);
        remoteArenaMaxHP = isZombie ? plantDef.maxArenaHP : zombieDef.maxArenaHP;
        remoteArenaCurrentHP = isZombie ? GetPlantStartingArenaHP(remoteArenaMaxHP, clashingPlant) : remoteArenaMaxHP;

        arenaHitsLanded = 0;
        arenaHitIndicatorTimer = 0f;
        remoteHitFlashTimer = 0f;
        remoteImmobilizedTimer = 0f;
        localAbilityLockTimer = 0f;
        remoteAbilityLockedTimer = 0f;
        arenaAbilityCooldownTimer = 0f;
        arenaSecondaryCooldownTimer = 0f;
        arenaSecondaryMaxCooldown = (!isZombie && activePlant == PlantType.Moonflower)
            ? grid.moonflowerBurstCooldown
            : ((!isZombie && activePlant == PlantType.BambooCannon)
                ? grid.bambooMortarCooldown
                : ((!isZombie && activePlant == PlantType.FungalHive)
                    ? 30.0f
                    : ((!isZombie && activePlant == PlantType.FungalAssassin)
                        ? AssassinBurrowCooldown
                        : ((isZombie && activeZombie == ZombieType.Hazmat) ? grid.hazmatSludgeCooldown : 5.0f))));

        hazmatGunRecoilTimer = 0f;
        isChargingHazmatBioLocal = false;
        hazmatBioChargeTimer = 0f;
        localHazmatPovVisual = null;
        bambooCannonRecoilTimer = 0f;
        bambooCannonLastShotWasMortar = false;
        bambooReloadSfxPlayed = false;
        localBambooCannonPovVisual = null;
        isControllingMotherAssassin = false;
        motherHiveSavedHP = plantDef != null ? plantDef.maxArenaHP : 135;
        if (burrowedMotherPropObj != null) { Destroy(burrowedMotherPropObj); burrowedMotherPropObj = null; }
        isAssassinBurrowedLocal = false;
        assassinBurrowTimer = 0f;
        if (localFungalHandsPovVisual != null) { Destroy(localFungalHandsPovVisual); localFungalHandsPovVisual = null; }
        localFungalHandsController = null;
        assassinSlashComboStep = 0;
        assassinSlashComboResetTimer = 0f;
        isChargingRoseThorn = false;
        roseThornChargeTimer = 0f;
        isDurianRollingLocal = false;
        durianRollTimer = 0f;
        isBucketParryingLocal = false;
        bucketParryTimer = 0f;
        isBunnySlidingLocal = false;
        bunnySlideTimer = 0f;
        isFeralLungingLocal = false;
        feralLungeTimer = 0f;
        feralLungeHitDealt = false;
        if (localFeralLungeVisual != null)
        {
            Destroy(localFeralLungeVisual);
            localFeralLungeVisual = null;
        }
        if (localFeralLungeWindVisual != null)
        {
            Destroy(localFeralLungeWindVisual);
            localFeralLungeWindVisual = null;
        }
        if (localZombieHandsPovVisual != null)
        {
            Destroy(localZombieHandsPovVisual);
            localZombieHandsPovVisual = null;
        }
        localZombieHandsController = null;
        zombieSlashComboStep = 0;
        zombieSlashComboResetTimer = 0f;
        remoteIsBunnySliding = false;
        remoteIsBucketParrying = false;
        remoteHasParrySpeedBuff = false;
        remoteIsFeralLunging = false;
        remoteIsDurianRolling = false;
        remoteDurianRollAngle = 0f;
        sparringBot.Reset();

        if (localDurianShadowVisual != null)
        {
            Destroy(localDurianShadowVisual);
            localDurianShadowVisual = null;
        }
        if (burrowedMotherPropObj != null)
        {
            Destroy(burrowedMotherPropObj);
            burrowedMotherPropObj = null;
        }
        if (localFungalHandsPovVisual != null)
        {
            Destroy(localFungalHandsPovVisual);
            localFungalHandsPovVisual = null;
        }
        localFungalHandsController = null;
        isControllingMotherAssassin = false;
        isAssassinBurrowedLocal = false;
        assassinBurrowTimer = 0f;

        BuildOrShow3DArenaEnvironment();
        UpdateRemoteWorldHPBarScale();

        Vector3 arenaSpawnPos = isZombie ? ArenaEnvironmentBuilder.ArenaZombieSpawn : ArenaEnvironmentBuilder.ArenaPlantSpawn;
        Quaternion arenaSpawnRot = Quaternion.Euler(0f, isZombie ? 180f : 0f, 0f);

        PlayerController chosenPlayer = grid.GetPrimaryPlayerController();
        Camera cam = grid.GetTargetCamera();
        if (chosenPlayer != null && cam != null)
        {
            chosenPlayer.inputFrozen = false;
            chosenPlayer.characterSpeedMultiplier = isZombie ? zombieDef.arenaSpeedMultiplier : plantDef.arenaSpeedMultiplier;
            chosenPlayer.characterBaseFovBonus = isZombie ? zombieDef.arenaFovBonus : 0f;
            chosenPlayer.EnterFirstPersonArena(cam, arenaSpawnPos, arenaSpawnRot, currentArenaOpponentName);

            if (!isZombie && activePlant == PlantType.Durian)
            {
                SetupLocalDurianShadowVisual(chosenPlayer);
            }
        }
    }

    private int GetPlantStartingArenaHP(int maxArenaHP, PlaceholderPlant plant)
    {
        if (plant != null && plant.maxHealth > 0 && plant.currentHealth < plant.maxHealth)
        {
            float ratio = Mathf.Clamp01((float)plant.currentHealth / plant.maxHealth);
            return Mathf.Clamp(Mathf.Max(Mathf.RoundToInt(maxArenaHP * 0.25f), Mathf.RoundToInt(maxArenaHP * ratio)), 1, maxArenaHP);
        }
        return maxArenaHP;
    }

    public void ResolveArena(bool zombieWon, bool notifyNetwork = true, int resolvedRow = -1, int resolvedCol = -1, int clashId = 0)
    {
        if (grid == null) return;
        if (clashId != 0 && resolvedClashIds.Contains(clashId)) return;
        if (arenaResolving) return;
        if (!isIn3DArena && !isZoomingIntoClash) return;

        if (clashingPlantRow < 0 && resolvedRow >= 0)
        {
            clashingPlantRow = resolvedRow;
            clashingPlantCol = resolvedCol;
            if (clashingPlant == null)
            {
                clashingPlant = grid.GetPlacedPlantAt(resolvedRow, resolvedCol);
            }
        }

        if (currentClashId != 0) resolvedClashIds.Add(currentClashId);
        foreach (int id in activeClashIds) resolvedClashIds.Add(id);
        if (clashId != 0) resolvedClashIds.Add(clashId);
        lastResolvedPlantRow = clashingPlantRow;
        lastResolvedPlantCol = clashingPlantCol;

        if (notifyNetwork)
        {
            int sendClashId = (clashId != 0) ? clashId : currentClashId;
            grid.NotifyArenaResolved(zombieWon, clashingPlantRow, clashingPlantCol, sendClashId);
        }

        if (isZoomingIntoClash)
        {
            isZoomingIntoClash = false;
            Enter3D1v1Arena();
        }

        arenaResolving = true;
        arenaZombieWon = zombieWon;
        arenaResolveTimer = grid.arenaResultPauseDuration;
        lowHealthEffect.StopAudio();

        PlayerController pc = grid.GetPrimaryPlayerController();
        if (pc != null) pc.inputFrozen = true;
    }

    private void FinishArenaResolution()
    {
        arenaResolving = false;

        if (arenaZombieWon)
        {
            if (clashingPlantType != PlantType.FungalAssassin || clashingPlant != null)
            {
                PlaceholderPlant slotPlant = grid.GetPlacedPlantAt(clashingPlantRow, clashingPlantCol);
                if (slotPlant != null)
                {
                    grid.ClearPlantSlot(clashingPlantRow, clashingPlantCol, slotPlant);
                    slotPlant.gameObject.SetActive(false);
                    Destroy(slotPlant.gameObject);
                }
            }
            if (clashingPlant != null)
            {
                grid.ClearPlantSlot(clashingPlant.row, clashingPlant.column, clashingPlant);
                GameObject cpObj = clashingPlant.gameObject;
                clashingPlant = null;
                cpObj.SetActive(false);
                Destroy(cpObj);
            }

            WallZombie survivingZombie = clashingZombie;
            if (survivingZombie == null && clashingPlantRow >= 0)
            {
                Vector3 refPos = grid.GetTileWorldPosition(clashingPlantRow, Mathf.Max(0, clashingPlantCol), 0f);
                survivingZombie = grid.FindClosestZombieInRow(clashingPlantRow, refPos);
            }
            if (survivingZombie != null)
            {
                survivingZombie.ResetForNextClash();
            }

            Exit3DArenaBackTo2DWall(destroyZombie: false);
        }
        else
        {
            clashingPlant = null;
            Exit3DArenaBackTo2DWall(destroyZombie: true);
        }
    }

    public void Exit3DArenaBackTo2DWall(bool destroyZombie = true)
    {
        if (grid == null) return;

        PlayerController chosenPlayer = grid.GetPrimaryPlayerController();
        CancelAllActiveArenaAbilities(chosenPlayer);

        lastArenaExitUnscaledTime = Time.unscaledTime;
        if (currentClashId != 0) resolvedClashIds.Add(currentClashId);
        foreach (int id in activeClashIds) resolvedClashIds.Add(id);
        activeClashIds.Clear();
        currentClashId = 0;

        isIn3DArena = false;
        isZoomingIntoClash = false;
        arenaResolving = false;
        hasRemoteArenaPose = false;
        localInitiatedCurrentClash = false;
        sparringBot.Reset();
        lowHealthEffect.Reset();
        localAbilityLockTimer = 0f;
        remoteAbilityLockedTimer = 0f;

        if (localHazmatPovVisual != null)
        {
            Destroy(localHazmatPovVisual);
            localHazmatPovVisual = null;
        }
        isChargingHazmatBioLocal = false;
        hazmatBioChargeTimer = 0f;
        if (localBambooCannonPovVisual != null)
        {
            Destroy(localBambooCannonPovVisual);
            localBambooCannonPovVisual = null;
        }
        if (localFeralLungeWindVisual != null)
        {
            Destroy(localFeralLungeWindVisual);
            localFeralLungeWindVisual = null;
        }
        if (localZombieHandsPovVisual != null)
        {
            Destroy(localZombieHandsPovVisual);
            localZombieHandsPovVisual = null;
        }
        localZombieHandsController = null;
        if (localDurianShadowVisual != null)
        {
            Destroy(localDurianShadowVisual);
            localDurianShadowVisual = null;
        }
        if (burrowedMotherPropObj != null)
        {
            Destroy(burrowedMotherPropObj);
            burrowedMotherPropObj = null;
        }
        if (localFungalHandsPovVisual != null)
        {
            Destroy(localFungalHandsPovVisual);
            localFungalHandsPovVisual = null;
        }
        localFungalHandsController = null;
        isControllingMotherAssassin = false;
        isAssassinBurrowedLocal = false;
        assassinBurrowTimer = 0f;

        if (arena3DRoot != null)
        {
            DisposeCurrentArenaRoot();
        }

        if (destroyZombie)
        {
            WallZombie targetZombie = clashingZombie;
            if (targetZombie == null && clashingPlantRow >= 0)
            {
                Vector3 refPos = grid.GetTileWorldPosition(clashingPlantRow, Mathf.Max(0, clashingPlantCol), 0f);
                targetZombie = grid.FindClosestZombieInRow(clashingPlantRow, refPos);
            }
            if (targetZombie != null)
            {
                targetZombie.MarkClashResolved();
                targetZombie.gameObject.SetActive(false);
                Destroy(targetZombie.gameObject);
            }
        }

        clashingZombie = null;
        clashingPlant = null;
        clashingPlantRow = -1;
        clashingPlantCol = -1;

        if (chosenPlayer != null)
        {
            chosenPlayer.inputFrozen = false;
            chosenPlayer.ExitFirstPersonArena();
        }

        grid.is2DWorldPaused = false;
        grid.SyncWallScaleAndCamera();
        grid.Update2DBackgroundMusicPublic();
    }

    // ==================== ENVIRONMENT & REMOTE AVATAR ====================

    private void DisposeCurrentArenaRoot()
    {
        if (remoteArenaAvatar != null)
        {
            remoteArenaAvatar.name = "Arena3D_RemotePlayer_Destroyed";
        }
        if (arena3DRoot != null)
        {
            arena3DRoot.name = "Arena3D_1v1_Destroyed";
            arena3DRoot.SetActive(false);
            Destroy(arena3DRoot);
            arena3DRoot = null;
        }
        arenaObstaclesRoot = null;
        arenaFloorRenderer = null;
        remoteArenaAvatar = null;
        remoteBodyHitbox = null;
        remoteHeadHitbox = null;
        remoteZombieVisualRoot = null;
        remotePlantVisualRoot = null;
        remoteVisualBaseLocalPos = Vector3.zero;
        remoteStandingBodyHeight = 2.0f;
        remoteStandingBodyCenterY = 0f;
        remoteStandingHeadCenterY = 0.55f;
        remoteIsDurianRolling = false;
        remoteDurianRollAngle = 0f;
        remoteParryShieldObj = null;
        remoteHpBarFill = null;
        remoteHpBarFillRenderer = null;
    }

    private void BuildOrShow3DArenaEnvironment()
    {
        if (arena3DRoot != null)
        {
            DisposeCurrentArenaRoot();
        }

        if (currentArenaLayoutSeed == 0)
        {
            currentArenaLayoutSeed = Random.Range(1000, 9999999);
        }

        bool localIsPlant = grid.GetEffectiveLocalRole() == MultiplayerMenuManager.PlayerRole.Plant;
        PlantType touchedType = (clashingPlant != null) ? clashingPlant.plantType : clashingPlantType;
        ZombieType touchedZombieType = (clashingZombie != null) ? clashingZombie.zombieType : clashingZombieType;

        var built = ArenaEnvironmentBuilder.BuildEnvironment(
            currentArenaLayoutSeed,
            localIsPlant,
            touchedType,
            touchedZombieType,
            grid.GameConfig);

        arena3DRoot = built.arena3DRoot;
        arenaObstaclesRoot = built.arenaObstaclesRoot;
        arenaFloorRenderer = built.arenaFloorRenderer;
        remoteArenaAvatar = built.remoteArenaAvatar;
        remoteBodyHitbox = built.remoteBodyHitbox;
        remoteHeadHitbox = built.remoteHeadHitbox;
        remoteZombieVisualRoot = built.remoteZombieVisualRoot;
        remotePlantVisualRoot = built.remotePlantVisualRoot;
        remoteVisualBaseLocalPos = built.remoteVisualBaseLocalPos;
        remoteStandingBodyHeight = built.standingBodyHeight > 0.1f ? built.standingBodyHeight : 2.0f;
        remoteStandingBodyCenterY = built.standingBodyCenterY;
        remoteStandingHeadCenterY = built.standingHeadCenterY;
        remoteParryShieldObj = built.remoteParryShieldObj;
        remoteHpBarFill = built.remoteHpBarFill;
        remoteHpBarFillRenderer = built.remoteHpBarFillRenderer;
        remoteHpBarBaseColor = built.remoteHpBarBaseColor;
        currentArenaOpponentName = built.opponentName;
        currentArenaPresetName = built.presetName;
    }

    public void ApplyRemoteArenaSeed(int seed)
    {
        currentArenaLayoutSeed = seed;
        if (isIn3DArena && arena3DRoot != null)
        {
            RebuildRandomArenaLayout(seed);
        }
    }

    public void RebuildRandomArenaLayout(int seed)
    {
        currentArenaLayoutSeed = seed;
        ArenaEnvironmentBuilder.RebuildRandomArenaLayout(
            seed,
            arena3DRoot,
            ref arenaObstaclesRoot,
            arenaFloorRenderer,
            out currentArenaPresetName);
    }

    // ==================== NETWORK POSE & REMOTE EVENTS ====================

    private void UpdateArenaNetworking()
    {
        if (arenaResolving || grid == null) return;

        if (localInitiatedCurrentClash && !hasRemoteArenaPose)
        {
            clashRetrySendTimer -= Time.deltaTime;
            if (clashRetrySendTimer <= 0f)
            {
                clashRetrySendTimer = 0.35f;
                grid.NotifyClashStarted(clashingPlantRow, clashingPlantCol, clashingPlantType, grid.GetEffectiveLocalRole(), clashingZombieType, currentClashId);
                grid.NotifyArenaSeed(currentArenaLayoutSeed);
            }
        }

        PlayerController pc = grid.GetPrimaryPlayerController();
        arenaPoseSendTimer -= Time.deltaTime;
        if (pc != null && arenaPoseSendTimer <= 0f)
        {
            arenaPoseSendTimer = 0.05f;
            int stateFlags = 0;
            if (isBunnySlidingLocal) stateFlags |= 1;
            if (isBucketParryingLocal) stateFlags |= 2;
            if (pc.parrySpeedBonusTimer > 0f) stateFlags |= 4;
            if (isFeralLungingLocal) stateFlags |= 8;
            if (isDurianRollingLocal) stateFlags |= 16;
            grid.NotifyArenaPose(pc.transform.position, pc.transform.eulerAngles.y, stateFlags, currentClashId);
        }

        if (remoteArenaAvatar != null && hasRemoteArenaPose && remoteImmobilizedTimer <= 0f)
        {
            Transform t = remoteArenaAvatar.transform;
            t.position = Vector3.Lerp(t.position, remoteArenaTargetPos, Time.deltaTime * 15f);
            t.rotation = Quaternion.Slerp(t.rotation, Quaternion.Euler(0f, remoteArenaTargetYaw, 0f), Time.deltaTime * 15f);
        }

        UpdateRemoteAvatarVisualsAndHitbox();
    }

    private void UpdateRemoteAvatarVisualsAndHitbox()
    {
        if (remoteArenaAvatar == null) return;

        if (remoteBodyHitbox != null && remoteHeadHitbox != null)
        {
            if (remoteIsBunnySliding)
            {
                remoteBodyHitbox.height = 1.05f;
                remoteBodyHitbox.center = new Vector3(0f, -0.475f, 0f);
                remoteHeadHitbox.center = new Vector3(0f, -0.15f, 0.22f);
            }
            else if (remoteIsFeralLunging)
            {
                remoteBodyHitbox.height = 1.45f;
                remoteBodyHitbox.center = new Vector3(0f, -0.10f, 0.22f);
                remoteHeadHitbox.center = new Vector3(0f, 0.20f, 0.45f);
            }
            else
            {
                remoteBodyHitbox.height = remoteStandingBodyHeight;
                remoteBodyHitbox.center = new Vector3(0f, remoteStandingBodyCenterY, 0f);
                remoteHeadHitbox.center = new Vector3(0f, remoteStandingHeadCenterY, 0f);
            }
        }

        bool hasBucketAnim = false;
        if (remoteZombieVisualRoot != null)
        {
            NormalZombieUnitAnimator nzAnim = remoteZombieVisualRoot.GetComponentInChildren<NormalZombieUnitAnimator>(true);
            BucketheadUnitAnimator bhAnim = remoteZombieVisualRoot.GetComponentInChildren<BucketheadUnitAnimator>(true);
            BunnyUnitAnimator bzAnim = remoteZombieVisualRoot.GetComponentInChildren<BunnyUnitAnimator>(true);
            hasBucketAnim = bhAnim != null;

            if (nzAnim != null)
            {
                nzAnim.SetFeralLunging(remoteIsFeralLunging);
                remoteZombieVisualRoot.localPosition = remoteVisualBaseLocalPos;
                remoteZombieVisualRoot.localRotation = Quaternion.identity;
            }
            else if (bhAnim != null)
            {
                bhAnim.SetBlocking(remoteIsBucketParrying);
                remoteZombieVisualRoot.localPosition = remoteVisualBaseLocalPos;
                remoteZombieVisualRoot.localRotation = Quaternion.identity;
            }
            else if (bzAnim != null)
            {
                bzAnim.SetSliding(remoteIsBunnySliding);
                remoteZombieVisualRoot.localPosition = remoteVisualBaseLocalPos;
                remoteZombieVisualRoot.localRotation = Quaternion.identity;
            }
            else
            {
                Vector3 targetLocalPos = remoteVisualBaseLocalPos + (remoteIsBunnySliding
                    ? new Vector3(0f, -0.52f, 0.18f)
                    : (remoteIsFeralLunging ? new Vector3(0f, 0.16f, 0.42f) : Vector3.zero));

                Quaternion targetLocalRot = remoteIsBunnySliding
                    ? Quaternion.Euler(-58f, 0f, 0f)
                    : (remoteIsFeralLunging ? Quaternion.Euler(64f, 0f, 0f) : Quaternion.identity);

                remoteZombieVisualRoot.localPosition = Vector3.Lerp(remoteZombieVisualRoot.localPosition, targetLocalPos, Time.deltaTime * 18f);
                remoteZombieVisualRoot.localRotation = Quaternion.Slerp(remoteZombieVisualRoot.localRotation, targetLocalRot, Time.deltaTime * 18f);

                Transform leftLeg = remoteZombieVisualRoot.Find("LeftLeg");
                Transform rightLeg = remoteZombieVisualRoot.Find("RightLeg");
                if (leftLeg != null && rightLeg != null)
                {
                    Quaternion legRot = remoteIsBunnySliding
                        ? Quaternion.Euler(-32f, 0f, 0f)
                        : (remoteIsFeralLunging ? Quaternion.Euler(28f, 0f, 0f) : Quaternion.identity);
                    leftLeg.localRotation = Quaternion.Slerp(leftLeg.localRotation, legRot, Time.deltaTime * 18f);
                    rightLeg.localRotation = Quaternion.Slerp(rightLeg.localRotation, legRot, Time.deltaTime * 18f);
                }

                Transform leftArm = remoteZombieVisualRoot.Find("LeftArm");
                Transform rightArm = remoteZombieVisualRoot.Find("RightArm");
                if (leftArm != null && rightArm != null)
                {
                    Quaternion leftArmRot = remoteIsFeralLunging ? Quaternion.Euler(35f, 18f, -15f) : Quaternion.Euler(82f, 0f, 0f);
                    Quaternion rightArmRot = remoteIsFeralLunging ? Quaternion.Euler(35f, -18f, 15f) : Quaternion.Euler(85f, 0f, 0f);
                    leftArm.localRotation = Quaternion.Slerp(leftArm.localRotation, leftArmRot, Time.deltaTime * 18f);
                    rightArm.localRotation = Quaternion.Slerp(rightArm.localRotation, rightArmRot, Time.deltaTime * 18f);
                }
            }
        }

        if (remoteParryShieldObj != null)
        {
            bool showLegacyShield = remoteIsBucketParrying && !hasBucketAnim;
            if (remoteParryShieldObj.activeSelf != showLegacyShield)
            {
                remoteParryShieldObj.SetActive(showLegacyShield);
            }
            if (showLegacyShield)
            {
                float s = 1.0f + Mathf.Sin(Time.time * 22f) * 0.06f;
                remoteParryShieldObj.transform.localScale = new Vector3(1.35f * s, 1.85f * s, 0.35f);
            }
        }

        if (remotePlantVisualRoot != null)
        {
            if (remoteIsDurianRolling)
            {
                remoteDurianRollAngle = Mathf.Repeat(remoteDurianRollAngle + Time.deltaTime * 540f, 360f);
                float bounce = Mathf.Abs(Mathf.Sin(remoteDurianRollAngle * Mathf.Deg2Rad)) * 0.16f;
                remotePlantVisualRoot.localPosition = remoteVisualBaseLocalPos + new Vector3(0f, -0.15f + bounce, 0f);
                remotePlantVisualRoot.localRotation = Quaternion.Euler(remoteDurianRollAngle, 0f, 0f);
            }
            else
            {
                remoteDurianRollAngle = 0f;
                remotePlantVisualRoot.localPosition = Vector3.Lerp(remotePlantVisualRoot.localPosition, remoteVisualBaseLocalPos, Time.deltaTime * 14f);
                remotePlantVisualRoot.localRotation = Quaternion.Slerp(remotePlantVisualRoot.localRotation, Quaternion.identity, Time.deltaTime * 14f);
            }
        }
    }

    public void SetRemoteArenaPose(Vector3 pos, float yaw, int stateFlags = 0, int clashId = 0)
    {
        if (grid == null || arenaResolving) return;
        if (clashId != 0 && resolvedClashIds.Contains(clashId)) return;

        if (!isIn3DArena && !isZoomingIntoClash)
        {
            if ((Time.unscaledTime - lastArenaExitUnscaledTime) < 2.5f) return;

            grid.gameplayActive = true;
            grid.is2DWorldPaused = true;
            if (clashId != 0)
            {
                currentClashId = clashId;
                activeClashIds.Add(clashId);
            }
            Enter3D1v1Arena();
        }
        else if (clashId != 0)
        {
            activeClashIds.Add(clashId);
            if (currentClashId == 0) currentClashId = clashId;
        }

        remoteArenaTargetPos = pos;
        remoteArenaTargetYaw = yaw;
        remoteIsBunnySliding = (stateFlags & 1) != 0;
        remoteIsBucketParrying = (stateFlags & 2) != 0;
        remoteHasParrySpeedBuff = (stateFlags & 4) != 0;
        remoteIsFeralLunging = (stateFlags & 8) != 0;
        remoteIsDurianRolling = (stateFlags & 16) != 0;

        if (!hasRemoteArenaPose && remoteArenaAvatar != null)
        {
            remoteArenaAvatar.transform.SetPositionAndRotation(pos, Quaternion.Euler(0f, yaw, 0f));
        }
        hasRemoteArenaPose = true;
    }

    public void ApplyLocalArenaImmobilize(float duration)
    {
        if (isBucketParryingLocal)
        {
            TriggerLocalBucketParrySuccess(50);
            return;
        }

        PlayerController pc = grid != null ? grid.GetPrimaryPlayerController() : null;
        if (pc != null)
        {
            pc.Immobilize(duration);
            CancelAllActiveArenaAbilities(pc);
        }
    }

    public void ApplyLocalArenaDisrupt(float duration)
    {
        if (!isIn3DArena || arenaResolving) return;

        localAbilityLockTimer = Mathf.Max(localAbilityLockTimer, duration);

        bool wasDurianRolling = isDurianRollingLocal;
        bool wasCharging = isChargingRoseThorn;

        PlayerController pc = grid != null ? grid.GetPrimaryPlayerController() : null;
        if (pc != null)
        {
            pc.CancelMobilityMomentum();
            CancelAllActiveArenaAbilities(pc);
        }

        if (wasDurianRolling)
        {
            arenaSecondaryCooldownTimer = 6.0f;
            arenaSecondaryMaxCooldown = 6.0f;
        }

        arenaHitIndicatorTimer = 1.25f;
        arenaLastHitLabel = (wasDurianRolling || wasCharging)
            ? $"☣️ ABILITY CANCELED! LOCKED ({duration:F1}s) ☣️"
            : $"☣️ DISRUPTED! ABILITIES LOCKED ({duration:F1}s) ☣️";
    }

    public void ApplyRemoteArenaDamage(int damage, float stunDuration)
    {
        if (!isIn3DArena || arenaResolving || grid == null) return;

        bool localIsZombie = grid.GetEffectiveLocalRole() == MultiplayerMenuManager.PlayerRole.Zombie;
        if (!localIsZombie && isAssassinBurrowedLocal)
        {
            arenaHitIndicatorTimer = 0.7f;
            arenaLastHitLabel = "🌑 DODGED UNDERGROUND (INVULNERABLE)!";
            return;
        }

        if (isBucketParryingLocal)
        {
            TriggerLocalBucketParrySuccess(damage);
            grid.NotifyArenaParried(damage, localArenaCurrentHP);
            return;
        }

        if (stunDuration > 0f)
        {
            ApplyLocalArenaImmobilize(stunDuration);
        }

        localArenaCurrentHP = Mathf.Max(0, localArenaCurrentHP - damage);
        lowHealthEffect.TriggerDamageHit((float)damage / Mathf.Max(1, localArenaMaxHP));
        arenaHitIndicatorTimer = 0.75f;
        arenaLastHitLabel = $"TOOK {damage} DMG!";

        if (localArenaCurrentHP <= 0)
        {
            if (!localIsZombie && isControllingMotherAssassin)
            {
                ReturnControlFromAssassinToMotherHive();
                return;
            }
            ResolveArena(zombieWon: !localIsZombie, notifyNetwork: true);
        }
    }

    public void ApplyRemoteArenaKnockback(Vector3 knockbackVel)
    {
        if (!isIn3DArena || arenaResolving || isBucketParryingLocal || isAssassinBurrowedLocal || grid == null) return;

        PlayerController pc = grid.GetPrimaryPlayerController();
        if (pc != null)
        {
            pc.ApplyKnockback(new Vector3(knockbackVel.x, 0f, knockbackVel.z), knockbackVel.y);
            arenaHitIndicatorTimer = Mathf.Max(arenaHitIndicatorTimer, 0.85f);
            arenaLastHitLabel = "💥 BLASTED BACK BY MOONFLOWER!";
        }
    }

    public void ApplyRemoteParryNotification(int blockedDamage, int restoredRemoteHP)
    {
        if (!isIn3DArena) return;
        remoteArenaCurrentHP = Mathf.Clamp(restoredRemoteHP, 1, remoteArenaMaxHP);
        UpdateRemoteWorldHPBarScale();

        float bonusPct = Mathf.Clamp(blockedDamage * 1.8f, 25f, 140f);
        arenaHitIndicatorTimer = 1.25f;
        arenaLastHitLabel = $"🛡 PARRIED BY BUCKETHEAD! (+{bonusPct:F0}% ZOMBIE SPEED)";
    }

    public void SpawnRemoteArenaAbilityFx(string fxType, Vector3 startPos, Vector3 endPos)
    {
        if (!isIn3DArena || arena3DRoot == null || grid == null) return;

        if (fxType == "BEAM")
        {
            ArenaSfxPlayer.PlayMoonflowerLaser();
            DispatchHitscanVisuals(grid.GetMoonflowerSolarBoltConfig(), startPos, endPos, false);
        }
        else if (fxType == "LUNGE")
        {
            ArenaSfxPlayer.PlayZombieFlyLunge();
        }
        else if (fxType == "THORN")
        {
            RoseUnitAnimator roseAnim = remotePlantVisualRoot != null ? remotePlantVisualRoot.GetComponentInChildren<RoseUnitAnimator>(true) : null;
            roseAnim?.TriggerNormalAttack();
            DispatchHitscanVisuals(grid.GetRoseThornConfig(), startPos, endPos, false);
        }
        else if (fxType == "ROSE_LASER")
        {
            RoseUnitAnimator roseAnim = remotePlantVisualRoot != null ? remotePlantVisualRoot.GetComponentInChildren<RoseUnitAnimator>(true) : null;
            roseAnim?.TriggerLaserAttack(normalizedStartTime: 0.20f, showBakedStubBeam: false);
            Vector3 muzzlePos = roseAnim != null ? roseAnim.GetLaserMuzzleWorldPosition() : startPos;
            Vector3 hitNormal = (muzzlePos - endPos).sqrMagnitude > 0.001f ? (muzzlePos - endPos).normalized : Vector3.back;
            ArenaVfxFactory.SpawnRoseBigLaser(arena3DRoot.transform, muzzlePos, endPos, true, hitNormal);
            DispatchHitscanVisuals(grid.GetRoseHeavyVolleyConfig(), muzzlePos, endPos, false);
        }
        else if (fxType == "SLASH" || fxType == "SLASH_R" || fxType == "SLASH_L" || fxType == "SLASH_BOTH")
        {
            int comboStep = fxType == "SLASH_BOTH" ? 3 : (fxType == "SLASH_L" ? 2 : 1);
            NormalZombieUnitAnimator nzAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<NormalZombieUnitAnimator>(true) : null;
            nzAnim?.TriggerSlash(comboStep);
            BucketheadUnitAnimator bhAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<BucketheadUnitAnimator>(true) : null;
            bhAnim?.TriggerSlash(comboStep);
            BunnyUnitAnimator bzAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<BunnyUnitAnimator>(true) : null;
            bzAnim?.TriggerSlash(comboStep);
            ZombieType activeZombie = (clashingZombie != null) ? clashingZombie.zombieType : clashingZombieType;
            float fxLifeScale = activeZombie == ZombieType.Bunny ? 0.65f : 1.0f;
            Quaternion rot = endPos.sqrMagnitude > 0.001f ? Quaternion.LookRotation(endPos) : Quaternion.identity;
            ArenaVfxFactory.SpawnSlashEffect(
                arena3DRoot.transform,
                startPos,
                rot,
                followTarget: remoteArenaAvatar != null ? remoteArenaAvatar.transform : null,
                localOffset: new Vector3(0f, 0.35f, 1.15f),
                comboStep: comboStep,
                lifetimeScale: fxLifeScale);
        }
        else if (fxType == "DURIAN_BASH")
        {
            Quaternion rot = endPos.sqrMagnitude > 0.001f ? Quaternion.LookRotation(endPos) : Quaternion.identity;
            ArenaVfxFactory.SpawnDurianSpikeBurst(
                arena3DRoot.transform,
                startPos,
                rot,
                followTarget: remoteArenaAvatar != null ? remoteArenaAvatar.transform : null,
                localOffset: new Vector3(0f, 0.25f, 1.25f));
        }
        else if (fxType == "PARRY")
        {
            ArenaVfxFactory.SpawnParryBurst(arena3DRoot.transform, startPos + Vector3.up * 0.9f);
        }
        else if (fxType == "MOON_BURST")
        {
            ArenaVfxFactory.SpawnMoonExplosion(arena3DRoot.transform, startPos);
        }
        else if (fxType == "HAZMAT_BIO_CHARGE")
        {
            HazmatUnitAnimator hzAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<HazmatUnitAnimator>(true) : null;
            hzAnim?.SetBioCharging(true);
        }
        else if (fxType == "HAZMAT_BIO_CANCEL")
        {
            HazmatUnitAnimator hzAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<HazmatUnitAnimator>(true) : null;
            hzAnim?.SetBioCharging(false);
        }
        else if (fxType == "ACID_SHOT_ARC")
        {
            HazmatUnitAnimator hzAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<HazmatUnitAnimator>(true) : null;
            hzAnim?.TriggerAcidShot();
            Vector3 muzzle = hzAnim != null ? hzAnim.GetMuzzleWorldPosition() : startPos;
            ArenaVfxFactory.SpawnHazmatAcidSkillshot(
                arena3DRoot.transform,
                muzzle,
                endPos,
                gravity: 19.0f,
                hitRadius: 0.26f,
                maxLifetime: 3.0f,
                ignoreCollider: c => remoteArenaAvatar != null && c.transform.IsChildOf(remoteArenaAvatar.transform),
                isTargetHitbox: null,
                onImpact: null);
        }
        else if (fxType == "ACID_SHOT")
        {
            HazmatUnitAnimator hzAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<HazmatUnitAnimator>(true) : null;
            hzAnim?.TriggerAcidShot();
            Vector3 muzzle = hzAnim != null ? hzAnim.GetMuzzleWorldPosition() : startPos;
            DispatchHitscanVisuals(grid.GetHazmatAcidShotConfig(), muzzle, endPos, false);
        }
        else if (fxType == "ACID_BURST")
        {
            HazmatUnitAnimator hzAnim = remoteZombieVisualRoot != null ? remoteZombieVisualRoot.GetComponentInChildren<HazmatUnitAnimator>(true) : null;
            hzAnim?.TriggerBioFire();
            Vector3 muzzle = hzAnim != null ? hzAnim.GetMuzzleWorldPosition() : startPos;
            DispatchHitscanVisuals(grid.GetHazmatSludgeBlastConfig(), muzzle, endPos, false);
            ArenaVfxFactory.SpawnAcidExplosion(arena3DRoot.transform, endPos);
        }
        else if (fxType == "BAMBOO_SLUG_ARC")
        {
            BambooCannonUnitAnimator bambooAnim = remotePlantVisualRoot != null ? remotePlantVisualRoot.GetComponentInChildren<BambooCannonUnitAnimator>(true) : null;
            bambooAnim?.TriggerSlugAttack();
            Vector3 muzzlePos = bambooAnim != null ? bambooAnim.GetMuzzleWorldPosition() : startPos;
            ArenaVfxFactory.SpawnBambooSkillshot(
                arena3DRoot.transform,
                muzzlePos,
                endPos,
                gravity: 19.0f,
                hitRadius: 0.26f,
                maxLifetime: 3.0f,
                blastScale: 2.4f,
                ignoreCollider: c => remoteArenaAvatar != null && c.transform.IsChildOf(remoteArenaAvatar.transform),
                isTargetHitbox: null,
                onImpact: null);
        }
        else if (fxType == "BAMBOO_SLUG")
        {
            BambooCannonUnitAnimator bambooAnim = remotePlantVisualRoot != null ? remotePlantVisualRoot.GetComponentInChildren<BambooCannonUnitAnimator>(true) : null;
            bambooAnim?.TriggerSlugAttack();
            Vector3 muzzlePos = bambooAnim != null ? bambooAnim.GetMuzzleWorldPosition() : startPos;
            ArenaVfxFactory.SpawnBambooProjectile(arena3DRoot.transform, muzzlePos, endPos, isMortar: false, blastScale: 2.4f);
        }
        else if (fxType == "BAMBOO_MORTAR")
        {
            BambooCannonUnitAnimator bambooAnim = remotePlantVisualRoot != null ? remotePlantVisualRoot.GetComponentInChildren<BambooCannonUnitAnimator>(true) : null;
            bambooAnim?.TriggerMortarAttack(normalizedStartTime: 0.28f);
            Vector3 muzzlePos = bambooAnim != null ? bambooAnim.GetMuzzleWorldPosition() : startPos;
            ArenaVfxFactory.SpawnBambooProjectile(arena3DRoot.transform, muzzlePos, endPos, isMortar: true, blastScale: 4.6f);
        }
    }

    // ==================== COMBAT LOOP & ABILITIES ====================

    private void UpdateArenaCombat()
    {
        PlayerController pc = grid.GetPrimaryPlayerController();
        if (pc == null) return;
        Camera cam = grid.GetTargetCamera();

        if (arenaHitIndicatorTimer > 0f) arenaHitIndicatorTimer = Mathf.Max(0f, arenaHitIndicatorTimer - Time.deltaTime);
        if (remoteImmobilizedTimer > 0f) remoteImmobilizedTimer = Mathf.Max(0f, remoteImmobilizedTimer - Time.deltaTime);
        if (localAbilityLockTimer > 0f) localAbilityLockTimer = Mathf.Max(0f, localAbilityLockTimer - Time.deltaTime);
        if (remoteAbilityLockedTimer > 0f) remoteAbilityLockedTimer = Mathf.Max(0f, remoteAbilityLockedTimer - Time.deltaTime);

        if (remoteHitFlashTimer > 0f)
        {
            remoteHitFlashTimer = Mathf.Max(0f, remoteHitFlashTimer - Time.deltaTime);
            if (remoteHpBarFillRenderer != null)
            {
                Color col = (remoteHitFlashTimer > 0f) ? new Color(1.0f, 0.95f, 0.35f) : remoteHpBarBaseColor;
                remoteHpBarFillRenderer.sharedMaterial = MaterialCache.GetColoredMaterial(col);
            }
        }

        if (arenaAbilityCooldownTimer > 0f) arenaAbilityCooldownTimer = Mathf.Max(0f, arenaAbilityCooldownTimer - Time.deltaTime);
        if (arenaSecondaryCooldownTimer > 0f) arenaSecondaryCooldownTimer = Mathf.Max(0f, arenaSecondaryCooldownTimer - Time.deltaTime);

        bool isZombie = grid.GetEffectiveLocalRole() == MultiplayerMenuManager.PlayerRole.Zombie;
        PlantType activePlant = (clashingPlant != null) ? clashingPlant.plantType : clashingPlantType;
        ZombieType activeZombie = (clashingZombie != null) ? clashingZombie.zombieType : clashingZombieType;

        if (!hasRemoteArenaPose && remoteArenaAvatar != null)
        {
            sparringBot.UpdateBot(
                pc,
                remoteArenaAvatar,
                arena3DRoot != null ? arena3DRoot.transform : null,
                isZombie,
                activePlant,
                activeZombie,
                isBunnySlidingLocal,
                isBucketParryingLocal,
                isDurianRollingLocal,
                isChargingRoseThorn,
                remoteImmobilizedTimer,
                remoteAbilityLockedTimer,
                localArenaMaxHP,
                grid.moonflowerBurstRadius,
                grid.moonflowerBurstDamage,
                grid.hazmatDisruptDuration,
                grid.bambooMortarRadius,
                grid.bambooMortarSplashDamage,
                grid.GetMoonflowerSolarBoltConfig(),
                grid.GetRoseThornConfig(),
                grid.GetRoseHeavyVolleyConfig(),
                grid.GetHazmatAcidShotConfig(),
                grid.GetHazmatSludgeBlastConfig(),
                grid.GetBambooSlugConfig(),
                grid.GetBambooMortarConfig(),
                ref remoteIsBucketParrying,
                ref remoteIsBunnySliding,
                (start, target) =>
                {
                    bool los = TryRaycastArenaBeam(start, target, out Vector3 beamEnd);
                    return (los, beamEnd);
                },
                DispatchHitscanVisuals,
                ApplyRemoteArenaDamage,
                ApplyLocalArenaDisrupt,
                label =>
                {
                    arenaHitIndicatorTimer = 0.85f;
                    arenaLastHitLabel = label;
                });
        }

        if (hazmatGunRecoilTimer > 0f)
        {
            hazmatGunRecoilTimer = Mathf.Max(0f, hazmatGunRecoilTimer - Time.deltaTime);
        }
        if (bambooCannonRecoilTimer > 0f)
        {
            bambooCannonRecoilTimer = Mathf.Max(0f, bambooCannonRecoilTimer - Time.deltaTime);
        }

        if (zombieSlashComboResetTimer > 0f)
        {
            zombieSlashComboResetTimer = Mathf.Max(0f, zombieSlashComboResetTimer - Time.deltaTime);
            if (zombieSlashComboResetTimer <= 0f)
            {
                zombieSlashComboStep = 0;
            }
        }

        if (isZombie && activeZombie == ZombieType.Hazmat && cam != null)
        {
            if (localHazmatPovVisual == null && arena3DRoot != null)
            {
                localHazmatPovVisual = ArenaModelFactory.CreateLocalHazmatGunPovVisual(arena3DRoot.transform);
            }
            if (localHazmatPovVisual != null)
            {
                float recoilBack = Mathf.Clamp01(hazmatGunRecoilTimer / 0.28f) * 0.14f;
                float bobY = Mathf.Sin(Time.time * 4.5f) * 0.01f;
                float chargePct = isChargingHazmatBioLocal ? (1f - Mathf.Clamp01(hazmatBioChargeTimer / 0.45f)) : 0f;
                float vibX = isChargingHazmatBioLocal ? (Mathf.Sin(Time.time * 68f) * 0.008f * chargePct) : 0f;
                localHazmatPovVisual.transform.position = cam.transform.position
                    + cam.transform.forward * (0.60f - recoilBack - 0.04f * chargePct)
                    + cam.transform.right * (0.34f + vibX)
                    - cam.transform.up * (0.26f + bobY);
                localHazmatPovVisual.transform.rotation = cam.transform.rotation * Quaternion.Euler(-recoilBack * 45f - chargePct * 5f, -4f, 0f);
                UpdateLocalHazmatPovAura(localHazmatPovVisual, isChargingHazmatBioLocal, chargePct);
            }
        }
        else if (isZombie && activeZombie != ZombieType.Hazmat && cam != null)
        {
            if (localZombieHandsPovVisual == null && arena3DRoot != null)
            {
                localZombieHandsPovVisual = ArenaModelFactory.CreateLocalZombieHandsPovVisual(arena3DRoot.transform, activeZombie);
                if (localZombieHandsPovVisual != null)
                {
                    localZombieHandsController = localZombieHandsPovVisual.GetComponent<ZombieHandsPovController>();
                    if (localZombieHandsController == null)
                    {
                        localZombieHandsController = localZombieHandsPovVisual.AddComponent<ZombieHandsPovController>();
                        localZombieHandsController.ConfigureVariant(activeZombie);
                    }
                }
            }
            if (localZombieHandsPovVisual != null)
            {
                localZombieHandsController?.BindCamera(cam.transform);
                localZombieHandsController?.SetLunging(isFeralLungingLocal);
            }
        }
        else if (!isZombie && activePlant == PlantType.BambooCannon && cam != null)
        {
            if (localBambooCannonPovVisual == null && arena3DRoot != null)
            {
                localBambooCannonPovVisual = ArenaModelFactory.CreateLocalBambooCannonPovVisual(arena3DRoot.transform);
            }
            if (localBambooCannonPovVisual != null)
            {
                float recoilBack = Mathf.Clamp01(bambooCannonRecoilTimer / 0.36f) * 0.18f;
                float bobY = Mathf.Sin(Time.time * 3.6f) * 0.008f;
                float pitchAngle = bambooCannonLastShotWasMortar ? -recoilBack * 72f : -recoilBack * 38f;
                float yawAngle = -5f;
                float rollAngle = 0f;
                Vector3 reloadOffset = Vector3.zero;

                Transform reloadShellTf = localBambooCannonPovVisual.transform.Find("BC_PovReloadShell");
                bool isReloading = !bambooCannonLastShotWasMortar && bambooCannonRecoilTimer <= 0.01f && arenaAbilityCooldownTimer > 0.03f && arenaPrimaryMaxCooldown > 0.1f;
                if (isReloading)
                {
                    if (!bambooReloadSfxPlayed)
                    {
                        bambooReloadSfxPlayed = true;
                        ArenaSfxPlayer.PlayBambooReload();
                    }

                    float reloadProgress = 1f - Mathf.Clamp01(arenaAbilityCooldownTimer / Mathf.Max(0.1f, arenaPrimaryMaxCooldown));
                    float openAmt = reloadProgress < 0.24f
                        ? Mathf.SmoothStep(0f, 1f, reloadProgress / 0.24f)
                        : (reloadProgress < 0.72f ? 1f : Mathf.SmoothStep(1f, 0f, (reloadProgress - 0.72f) / 0.28f));

                    // Seating dip when the bomb drops into breech + crisp lock snap back into aim!
                    float dipImpulse = -0.048f * Mathf.Exp(-Mathf.Pow((reloadProgress - 0.64f) / 0.06f, 2f));
                    float lockFwd = reloadProgress >= 0.72f ? Mathf.Sin(((reloadProgress - 0.72f) / 0.28f) * Mathf.PI) * 0.065f : 0f;

                    pitchAngle += 34f * openAmt + (dipImpulse * 160f);
                    yawAngle += -26f * openAmt;
                    rollAngle += 42f * openAmt;
                    reloadOffset = new Vector3(-0.10f * openAmt, 0.06f * openAmt + dipImpulse, -0.06f * openAmt + lockFwd);

                    if (reloadShellTf != null)
                    {
                        if (reloadProgress >= 0.14f && reloadProgress <= 0.72f)
                        {
                            float shellT = Mathf.Clamp01((reloadProgress - 0.14f) / 0.54f);
                            float arc = Mathf.Sin(shellT * Mathf.PI) * 0.14f;
                            if (!reloadShellTf.gameObject.activeSelf) reloadShellTf.gameObject.SetActive(true);
                            reloadShellTf.localPosition = Vector3.Lerp(
                                new Vector3(-0.16f, -0.32f, -0.10f),
                                new Vector3(0f, 0.02f, 0.08f),
                                shellT) + new Vector3(0f, arc, 0f);
                            reloadShellTf.localRotation = Quaternion.Euler(shellT * 110f, 0f, shellT * -25f);
                        }
                        else if (reloadShellTf.gameObject.activeSelf)
                        {
                            reloadShellTf.gameObject.SetActive(false);
                        }
                    }
                }
                else
                {
                    if (reloadShellTf != null && reloadShellTf.gameObject.activeSelf)
                    {
                        reloadShellTf.gameObject.SetActive(false);
                    }
                }

                localBambooCannonPovVisual.transform.position = cam.transform.position
                    + cam.transform.forward * (0.58f - recoilBack + reloadOffset.z)
                    + cam.transform.right * (0.36f + reloadOffset.x)
                    - cam.transform.up * (0.28f + bobY - reloadOffset.y);
                localBambooCannonPovVisual.transform.rotation = cam.transform.rotation * Quaternion.Euler(pitchAngle, yawAngle, rollAngle);

                Transform povFlashTf = localBambooCannonPovVisual.transform.Find("VisualPivot/BC_PovMuzzleFlash");
                if (povFlashTf != null && povFlashTf.TryGetComponent<Renderer>(out Renderer flashRend))
                {
                    float flashThreshold = bambooCannonLastShotWasMortar ? 0.24f : 0.13f;
                    bool showFlash = bambooCannonRecoilTimer > flashThreshold;
                    if (flashRend.enabled != showFlash)
                    {
                        flashRend.enabled = showFlash;
                    }
                }
            }
        }

        if (assassinSlashComboResetTimer > 0f)
        {
            assassinSlashComboResetTimer = Mathf.Max(0f, assassinSlashComboResetTimer - Time.deltaTime);
            if (assassinSlashComboResetTimer <= 0f)
            {
                assassinSlashComboStep = 0;
            }
        }

        bool showAssassinHands = !isZombie && (activePlant == PlantType.FungalAssassin || isControllingMotherAssassin);
        if (showAssassinHands && cam != null)
        {
            if (localFungalHandsPovVisual == null && arena3DRoot != null)
            {
                localFungalHandsPovVisual = FungalAssassinHandsPovController.CreateVisual(arena3DRoot.transform);
                localFungalHandsController = localFungalHandsPovVisual != null ? localFungalHandsPovVisual.GetComponent<FungalAssassinHandsPovController>() : null;
            }
            if (localFungalHandsController != null)
            {
                localFungalHandsController.BindCamera(cam.transform);
                localFungalHandsController.SetBurrowed(isAssassinBurrowedLocal);
            }
        }
        else if (!showAssassinHands && localFungalHandsPovVisual != null)
        {
            Destroy(localFungalHandsPovVisual);
            localFungalHandsPovVisual = null;
            localFungalHandsController = null;
        }

        if (pc.IsImmobilized)
        {
            CancelAllActiveArenaAbilities(pc);
            return;
        }

        if (TickActiveAbilityStates(pc, cam, activeZombie))
        {
            return;
        }

        if (localAbilityLockTimer > 0f)
        {
            return;
        }

        HandleAbilityInputs(pc, isZombie, activePlant, activeZombie);
    }

    private bool TickActiveAbilityStates(PlayerController pc, Camera cam, ZombieType activeZombie)
    {
        if (isAssassinBurrowedLocal)
        {
            assassinBurrowTimer -= Time.deltaTime;
            pc.characterSpeedMultiplier = 1.68f;
            pc.externalCameraHeightOffset = -0.82f;

            bool wantAmbush = (Input.GetMouseButtonDown(1) && Cursor.lockState == CursorLockMode.Locked) || Input.GetKeyDown(KeyCode.E);
            if (wantAmbush || assassinBurrowTimer <= 0f)
            {
                TriggerAssassinAmbushLunge(pc);
            }
            return true;
        }

        if (isBucketParryingLocal)
        {
            bucketParryTimer -= Time.deltaTime;
            pc.isBucketParrying = true;
            if (localBucketParryVisual == null && arena3DRoot != null)
            {
                localBucketParryVisual = ArenaModelFactory.CreateLocalParryShieldVisual(arena3DRoot.transform);
            }
            if (localBucketParryVisual != null && cam != null)
            {
                localBucketParryVisual.transform.position = cam.transform.position + cam.transform.forward * 0.72f + new Vector3(0f, -0.08f, 0f);
                localBucketParryVisual.transform.rotation = cam.transform.rotation;
            }
            if (bucketParryTimer <= 0f)
            {
                isBucketParryingLocal = false;
                pc.isBucketParrying = false;
                if (localBucketParryVisual != null)
                {
                    Destroy(localBucketParryVisual);
                    localBucketParryVisual = null;
                }
            }
            return true;
        }

        if (isBunnySlidingLocal)
        {
            bunnySlideTimer -= Time.deltaTime;
            pc.isBunnySliding = true;

            if (localBunnySlideVisual == null && arena3DRoot != null)
            {
                localBunnySlideVisual = ArenaModelFactory.CreateLocalBunnySlideLegsVisual(arena3DRoot.transform);
            }
            if (localBunnySlideVisual != null)
            {
                localBunnySlideVisual.transform.position = pc.transform.position + new Vector3(0f, -0.78f, 0f) + pc.transform.forward * 0.65f;
                localBunnySlideVisual.transform.rotation = Quaternion.Euler(0f, pc.transform.eulerAngles.y, 0f);
            }

            if (bunnySlideTimer <= 0f)
            {
                StopBunnySlide(pc);
            }
        }

        if (isFeralLungingLocal)
        {
            feralLungeTimer -= Time.deltaTime;
            pc.isFeralLunging = true;

            if (localFeralLungeWindVisual == null && arena3DRoot != null)
            {
                localFeralLungeWindVisual = ArenaVfxFactory.SpawnFeralLungeWind(arena3DRoot.transform);
            }
            if (localFeralLungeWindVisual != null && cam != null)
            {
                localFeralLungeWindVisual.transform.position = cam.transform.position
                    - cam.transform.forward * 0.35f
                    - cam.transform.up * 0.12f;
                localFeralLungeWindVisual.transform.rotation = cam.transform.rotation;
            }

            if (localZombieHandsController == null && localFeralLungeVisual == null && arena3DRoot != null)
            {
                localFeralLungeVisual = ArenaModelFactory.CreateLocalFeralLungePovVisual(arena3DRoot.transform, activeZombie);
            }
            if (localZombieHandsController == null && localFeralLungeVisual != null && cam != null)
            {
                float diveBob = Mathf.Sin((1f - (feralLungeTimer / Mathf.Max(0.01f, grid.feralLungeDuration))) * Mathf.PI) * 0.14f;
                localFeralLungeVisual.transform.position = cam.transform.position
                    + cam.transform.forward * (0.64f + diveBob)
                    - cam.transform.up * 0.24f;
                localFeralLungeVisual.transform.rotation = cam.transform.rotation * Quaternion.Euler(14f, 0f, 0f);
            }

            if (!feralLungeHitDealt && IsOpponentWithinHorizontalRange(pc, 2.35f, 2.2f))
            {
                feralLungeHitDealt = true;
                localZombieHandsController?.TriggerSlash(3);
                Vector3 slashCenter = cam != null ? cam.transform.position + cam.transform.forward * 1.15f : pc.transform.position + pc.transform.forward * 1.15f;
                Quaternion slashRot = cam != null ? cam.transform.rotation : pc.transform.rotation;
                Transform slashFollow = cam != null ? cam.transform : pc.transform;
                Vector3 slashOffset = cam != null ? new Vector3(0f, 0f, 1.15f) : new Vector3(0f, 0.55f, 1.15f);
                ArenaVfxFactory.SpawnSlashEffect(
                    arena3DRoot != null ? arena3DRoot.transform : null,
                    slashCenter,
                    slashRot,
                    followTarget: slashFollow,
                    localOffset: slashOffset,
                    comboStep: 3);
                grid.NotifyArenaAbilityFx("SLASH_BOTH", slashCenter, pc.transform.forward);
                DealDamageToOpponent(38, "FERAL DIVE LUNGE HIT (38 DMG)!", 0f);
                StopFeralLunge(pc);
                return true;
            }

            if (feralLungeTimer <= 0f)
            {
                StopFeralLunge(pc);
            }
        }

        if (isChargingHazmatBioLocal)
        {
            hazmatBioChargeTimer -= Time.deltaTime;
            if (hazmatBioChargeTimer <= 0f)
            {
                isChargingHazmatBioLocal = false;
                hazmatBioChargeTimer = 0f;
                FireHazmatSludgeBlast(pc);
            }
            return true;
        }

        if (isChargingRoseThorn)
        {
            roseThornChargeTimer -= Time.deltaTime;
            if (roseThornChargeTimer <= 0f)
            {
                isChargingRoseThorn = false;
                FireRoseHitscanThorn(pc, isHeavyVolley: false);
            }
            return true;
        }

        if (isDurianRollingLocal)
        {
            durianRollTimer -= Time.deltaTime;
            pc.isDurianRolling = true;

            EnsureLocalDurianRollVisualCreated();
            UpdateLocalDurianRollVisualTransform(pc);

            if (IsOpponentWithinHorizontalRange(pc, 1.95f, 2.2f))
            {
                StopDurianRoll(pc);
                arenaSecondaryCooldownTimer = 6.0f;
                arenaSecondaryMaxCooldown = 6.0f;

                if (remoteIsBucketParrying)
                {
                    RegisterArenaParriedByOpponent(50);
                }
                else
                {
                    remoteImmobilizedTimer = 2.0f;
                    grid.NotifyArenaStun(2.0f);
                    DealDamageToOpponent(50, "DURIAN ROLL SLAM! (50 DMG + 2s STUN)", 2.0f);
                }
                return true;
            }

            if (durianRollTimer <= 0f)
            {
                StopDurianRoll(pc);
                arenaSecondaryCooldownTimer = 6.0f;
                arenaSecondaryMaxCooldown = 6.0f;
            }
            return true;
        }

        return false;
    }

    private bool IsOpponentWithinHorizontalRange(PlayerController pc, float maxHorizDist, float maxVertDist)
    {
        if (remoteArenaAvatar == null || pc == null) return false;
        Vector3 a = new Vector3(pc.transform.position.x, 0f, pc.transform.position.z);
        Vector3 b = new Vector3(remoteArenaAvatar.transform.position.x, 0f, remoteArenaAvatar.transform.position.z);
        return Vector3.Distance(a, b) <= maxHorizDist && Mathf.Abs(pc.transform.position.y - remoteArenaAvatar.transform.position.y) <= maxVertDist;
    }

    private void HandleAbilityInputs(PlayerController pc, bool isZombie, PlantType activePlant, ZombieType activeZombie)
    {
        bool leftClick = Input.GetMouseButtonDown(0) && Cursor.lockState == CursorLockMode.Locked;
        bool rightClick = Input.GetMouseButtonDown(1) && Cursor.lockState == CursorLockMode.Locked;
        bool keyE = Input.GetKeyDown(KeyCode.E);
        bool keyQ = Input.GetKeyDown(KeyCode.Q);
        bool keyCtrl = Input.GetKeyDown(KeyCode.LeftControl) || Input.GetKeyDown(KeyCode.C);

        if (isZombie)
        {
            if (activeZombie == ZombieType.Buckethead)
            {
                if ((rightClick || keyE || keyQ) && arenaSecondaryCooldownTimer <= 0f && !isBucketParryingLocal)
                {
                    StartBucketheadParry(pc);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f)
                {
                    PerformZombieMeleeSlash(pc, 30, 1.0f, "BUCKETHEAD SLAM (30 DMG)!");
                }
            }
            else if (activeZombie == ZombieType.Bunny)
            {
                bool keyF = Input.GetKeyDown(KeyCode.F) || Input.GetMouseButtonDown(2);
                if (keyF && arenaAbilityCooldownTimer <= 0f && !isFeralLungingLocal)
                {
                    StartFeralLunge(pc);
                }
                else if ((keyQ || keyCtrl) && arenaSecondaryCooldownTimer <= 0f && !isBunnySlidingLocal)
                {
                    StartBunnySlide(pc);
                }
                else if (rightClick || keyE)
                {
                    if (isBunnySlidingLocal && !isFeralLungingLocal && arenaAbilityCooldownTimer <= 0f)
                    {
                        StopBunnySlide(pc);
                        StartFeralLunge(pc);
                    }
                    else if (arenaAbilityCooldownTimer <= 0f)
                    {
                        PerformZombieMeleeSlash(pc, 22, 0.65f, "BUNNY CLAW SLASH (22 DMG)!");
                    }
                }
                else if (leftClick)
                {
                    if (!isBunnySlidingLocal && arenaSecondaryCooldownTimer <= 0f)
                    {
                        StartBunnySlide(pc);
                    }
                    else if (arenaAbilityCooldownTimer <= 0f)
                    {
                        PerformZombieMeleeSlash(pc, 22, 0.65f, "BUNNY CLAW SLASH (22 DMG)!");
                    }
                }
            }
            else if (activeZombie == ZombieType.Hazmat)
            {
                if ((rightClick || keyE || keyQ) && arenaSecondaryCooldownTimer <= 0f && !isChargingHazmatBioLocal)
                {
                    isChargingHazmatBioLocal = true;
                    hazmatBioChargeTimer = 0.45f;
                    grid.NotifyArenaAbilityFx("HAZMAT_BIO_CHARGE", pc.transform.position, pc.transform.forward);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f)
                {
                    FireHazmatAcidShot(pc);
                }
            }
            else
            {
                if ((rightClick || keyQ) && arenaSecondaryCooldownTimer <= 0f && !isFeralLungingLocal)
                {
                    StartFeralLunge(pc);
                }
                else if ((leftClick || keyE) && arenaAbilityCooldownTimer <= 0f)
                {
                    PerformZombieMeleeSlash(pc, 25, 0.85f, "ZOMBIE CLAW SLASH (25 DMG)!");
                }
            }
        }
        else
        {
            if (activePlant == PlantType.Moonflower)
            {
                if ((rightClick || keyE) && arenaSecondaryCooldownTimer <= 0f)
                {
                    TriggerMoonflowerOutburst(pc);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f)
                {
                    FireMoonflowerSolarBolt(pc);
                }
            }
            else if (activePlant == PlantType.Rose || activePlant == PlantType.Roze)
            {
                if ((rightClick || keyE) && arenaSecondaryCooldownTimer <= 0f)
                {
                    FireRoseHitscanThorn(pc, isHeavyVolley: true);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f)
                {
                    isChargingRoseThorn = true;
                    roseThornChargeTimer = grid.roseThornChargeDuration;
                }
            }
            else if (activePlant == PlantType.Durian)
            {
                if ((rightClick || keyE) && arenaSecondaryCooldownTimer <= 0f)
                {
                    StartDurianRoll(pc);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f)
                {
                    PerformDurianSpikeBash(pc);
                }
            }
            else if (activePlant == PlantType.BambooCannon)
            {
                if ((rightClick || keyE) && arenaSecondaryCooldownTimer <= 0f)
                {
                    FireBambooMortar(pc);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f)
                {
                    FireBambooSlug(pc);
                }
            }
            else if (activePlant == PlantType.FungalAssassin || isControllingMotherAssassin)
            {
                if ((rightClick || keyE) && arenaSecondaryCooldownTimer <= 0f && !isAssassinBurrowedLocal)
                {
                    StartAssassinBurrow(pc);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f && !isAssassinBurrowedLocal)
                {
                    PerformAssassinMeleeSlash(pc);
                }
            }
            else if (activePlant == PlantType.FungalHive && !isControllingMotherAssassin)
            {
                if ((rightClick || keyE) && arenaSecondaryCooldownTimer <= 0f)
                {
                    TriggerMotherSpawnAssassin(pc);
                }
                else if (leftClick && arenaAbilityCooldownTimer <= 0f)
                {
                    TriggerMotherSporeCloud(pc);
                }
            }
        }
    }

    private void TriggerLocalBucketParrySuccess(int incomingDamage)
    {
        float bonusPct = Mathf.Clamp(incomingDamage * 1.8f, 25f, 140f);
        float speedMul = 1.0f + (bonusPct / 100f);

        PlayerController pc = grid.GetPrimaryPlayerController();
        if (pc != null)
        {
            pc.ApplyParrySpeedBoost(speedMul, grid.bucketParrySpeedDuration);
            grid.NotifyArenaAbilityFx("PARRY", pc.transform.position, pc.transform.forward);
        }

        arenaHitIndicatorTimer = 1.5f;
        arenaLastHitLabel = $"⚡ PARRIED {incomingDamage} DMG! +{bonusPct:F0}% SPEED FOR 3.0s! ⚡";
    }

    private void UpdateLocalHazmatPovAura(GameObject gunRoot, bool active, float chargePct)
    {
        if (gunRoot == null) return;
        float dt = Time.deltaTime;
        float pulse = active ? (0.45f + 0.85f * chargePct + 0.14f * Mathf.Sin(Time.time * 28f)) : 0f;
        foreach (string childName in new[] { "HZ_PovAuraCore", "HZ_PovAuraRing1", "HZ_PovAuraRing2" })
        {
            Transform t = gunRoot.transform.Find(childName);
            if (t == null) continue;
            if (t.gameObject.activeSelf != active)
            {
                t.gameObject.SetActive(active);
            }
            if (!active) continue;

            if (childName == "HZ_PovAuraCore")
            {
                t.localScale = Vector3.one * (0.24f * pulse);
                t.Rotate(0f, dt * 320f, dt * 240f, Space.Self);
            }
            else if (childName == "HZ_PovAuraRing1")
            {
                t.localScale = new Vector3(0.28f * pulse, 0.016f, 0.28f * pulse);
                t.Rotate(0f, dt * 460f, dt * 360f, Space.Self);
            }
            else
            {
                t.localScale = new Vector3(0.34f * pulse, 0.014f, 0.34f * pulse);
                t.Rotate(dt * 340f, -dt * 420f, 0f, Space.Self);
            }
        }
    }

    private void CancelAllActiveArenaAbilities(PlayerController pc)
    {
        isChargingRoseThorn = false;
        roseThornChargeTimer = 0f;
        bool wasChargingBio = isChargingHazmatBioLocal;
        isChargingHazmatBioLocal = false;
        hazmatBioChargeTimer = 0f;
        UpdateLocalHazmatPovAura(localHazmatPovVisual, false, 0f);
        if (wasChargingBio && grid != null && pc != null)
        {
            grid.NotifyArenaAbilityFx("HAZMAT_BIO_CANCEL", pc.transform.position, pc.transform.forward);
        }

        StopDurianRoll(pc);

        isBucketParryingLocal = false;
        bucketParryTimer = 0f;
        if (pc != null) pc.isBucketParrying = false;
        if (localBucketParryVisual != null)
        {
            Destroy(localBucketParryVisual);
            localBucketParryVisual = null;
        }

        StopBunnySlide(pc);
        StopFeralLunge(pc);

        if (isAssassinBurrowedLocal)
        {
            isAssassinBurrowedLocal = false;
            assassinBurrowTimer = 0f;
            if (pc != null)
            {
                pc.externalCameraHeightOffset = 0f;
                bool isZombieRole = grid != null && grid.GetEffectiveLocalRole() == MultiplayerMenuManager.PlayerRole.Zombie;
                if (!isZombieRole)
                {
                    PlantType ap = (clashingPlant != null) ? clashingPlant.plantType : clashingPlantType;
                    if (ap == PlantType.FungalAssassin || isControllingMotherAssassin) pc.characterSpeedMultiplier = 1.28f;
                }
            }
        }
    }

    private void StartAssassinBurrow(PlayerController pc)
    {
        isAssassinBurrowedLocal = true;
        assassinBurrowTimer = AssassinBurrowDuration;
        if (pc != null)
        {
            pc.characterSpeedMultiplier = 1.68f;
            pc.externalCameraHeightOffset = -0.82f;
        }
        ArenaSfxPlayer.PlayFungalBurrowDive();
        if (arena3DRoot != null && pc != null)
        {
            ArenaVfxFactory.SpawnMoonExplosion(arena3DRoot.transform, pc.transform.position - Vector3.up * 0.8f);
        }
        arenaHitIndicatorTimer = 0.9f;
        arenaLastHitLabel = "🌑 SHADOW BURROWED — INVULNERABLE + SPEED! [RMB/E] AMBUSH!";
    }

    private void TriggerAssassinAmbushLunge(PlayerController pc)
    {
        isAssassinBurrowedLocal = false;
        assassinBurrowTimer = 0f;
        arenaSecondaryCooldownTimer = AssassinBurrowCooldown;
        arenaSecondaryMaxCooldown = AssassinBurrowCooldown;
        arenaAbilityCooldownTimer = 0.28f;

        if (pc != null)
        {
            pc.externalCameraHeightOffset = 0f;
            pc.characterSpeedMultiplier = 1.28f;
            Vector3 fwd = new Vector3(pc.transform.forward.x, 0f, pc.transform.forward.z).normalized;
            pc.ApplyKnockback(fwd * 10.5f, 3.8f);
        }

        localFungalHandsController?.TriggerAmbushLunge();
        ArenaSfxPlayer.PlayFungalAmbushErupt();

        if (arena3DRoot != null && pc != null)
        {
            ArenaVfxFactory.SpawnMoonExplosion(arena3DRoot.transform, pc.transform.position + pc.transform.forward * 0.6f);
        }

        if (remoteArenaAvatar != null && pc != null)
        {
            float d = Vector3.Distance(
                new Vector3(pc.transform.position.x, 0f, pc.transform.position.z),
                new Vector3(remoteArenaAvatar.transform.position.x, 0f, remoteArenaAvatar.transform.position.z));
            if (d <= 4.4f)
            {
                DealDamageToOpponent(38, "SHADOWCAP AMBUSH ERUPTION! (38 DMG + STAGGER)", 0.50f);
            }
            else
            {
                arenaHitIndicatorTimer = 0.7f;
                arenaLastHitLabel = "🌑 AMBUSH LUNGE!";
            }
        }
    }

    private void PerformAssassinMeleeSlash(PlayerController pc)
    {
        assassinSlashComboStep = (assassinSlashComboStep % 4) + 1;
        int step = assassinSlashComboStep;
        assassinSlashComboResetTimer = (step == 4) ? 0f : 1.85f;
        if (step == 4)
        {
            assassinSlashComboStep = 0;
        }

        float cd = (step <= 2) ? 0.36f : (step == 3 ? 0.42f : 0.95f);
        int dmg = (step <= 2) ? 18 : (step == 3 ? 24 : 28);
        string tag = step == 1 ? "LEFT SICKLE SLASH" : (step == 2 ? "RIGHT SICKLE SLASH" : (step == 3 ? "TOP-DOWN REND #1" : "TOP-DOWN HEAVY FINISHER"));

        arenaAbilityCooldownTimer = cd;
        arenaPrimaryMaxCooldown = cd;

        if (step <= 2) ArenaSfxPlayer.PlayFungalSlash();
        else ArenaSfxPlayer.PlayFungalSlashHeavy();

        localFungalHandsController?.TriggerSlash(step);

        Camera cam = grid.GetTargetCamera();
        if (cam == null) return;

        Vector3 slashCenter = cam.transform.position + cam.transform.forward * 1.15f;
        ArenaVfxFactory.SpawnSlashEffect(
            arena3DRoot != null ? arena3DRoot.transform : null,
            slashCenter,
            cam.transform.rotation,
            followTarget: cam.transform,
            localOffset: new Vector3(0f, 0f, 1.15f),
            comboStep: step <= 2 ? step : 3,
            lifetimeScale: 0.72f);

        if (CheckMeleeOrConeHitOpponent(pc, cam, 0.90f, 3.85f, 64f))
        {
            DealDamageToOpponent(dmg, $"{tag} ({dmg} DMG)!", 0f);
        }
    }

    private void TriggerMotherSporeCloud(PlayerController pc)
    {
        if (pc == null || arena3DRoot == null) return;

        arenaAbilityCooldownTimer = 2.4f;
        arenaPrimaryMaxCooldown = 2.4f;
        ArenaSfxPlayer.PlayFungalSporeCloud();

        Vector3 cloudCenter = new Vector3(pc.transform.position.x, 0.05f, pc.transform.position.z);
        FungalSporeCloudFx.Spawn(
            arena3DRoot.transform,
            cloudCenter,
            remoteArenaAvatar != null ? remoteArenaAvatar.transform : null,
            tickDmg =>
            {
                if (!isIn3DArena || arenaResolving || remoteArenaAvatar == null) return;
                DealDamageToOpponent(tickDmg, $"POISON SPORE CLOUD ({tickDmg} DMG)", 0f);
            },
            radius: 4.2f,
            duration: 4.5f,
            tickInterval: 0.75f,
            tickDamage: 8);

        if (IsOpponentWithinHorizontalRange(pc, 4.6f, 2.8f))
        {
            DealDamageToOpponent(12, "SPORE BURST + POISON CLOUD (12 DMG)!", 0f);
        }
        else
        {
            arenaHitIndicatorTimer = 0.8f;
            arenaLastHitLabel = "☁ POISON SPORE CLOUD RELEASED!";
        }
    }

    private void TriggerMotherSpawnAssassin(PlayerController pc)
    {
        if (pc == null || arena3DRoot == null) return;

        motherHiveSavedHP = Mathf.Max(1, localArenaCurrentHP);
        motherHiveArenaPos = pc.transform.position;

        if (burrowedMotherPropObj != null)
        {
            Destroy(burrowedMotherPropObj);
            burrowedMotherPropObj = null;
        }

        Vector3 lookDir = remoteArenaAvatar != null ? (remoteArenaAvatar.transform.position - motherHiveArenaPos) : Vector3.forward;
        lookDir.y = 0f;
        Quaternion rot = lookDir.sqrMagnitude > 0.01f ? Quaternion.LookRotation(lookDir.normalized, Vector3.up) : Quaternion.identity;

        burrowedMotherPropObj = ArenaModelFactory.Create3DPlantModel(PlantType.FungalHive, "BurrowedMotherHiveProp", grid.GameConfig);
        if (burrowedMotherPropObj != null)
        {
            burrowedMotherPropObj.transform.SetParent(arena3DRoot.transform, false);
            burrowedMotherPropObj.transform.SetPositionAndRotation(motherHiveArenaPos, rot);
            FungalHiveUnitAnimator hiveAnim = burrowedMotherPropObj.GetComponent<FungalHiveUnitAnimator>();
            hiveAnim?.SetBurrowedCapOnly(true, instant: true);
        }

        ArenaSfxPlayer.PlayFungalBurrowLaunch();
        ArenaSfxPlayer.PlayFungalMotherSwitch();
        ArenaVfxFactory.SpawnMoonExplosion(arena3DRoot.transform, motherHiveArenaPos + lookDir.normalized * 1.15f);

        isControllingMotherAssassin = true;
        isAssassinBurrowedLocal = false;
        assassinBurrowTimer = 0f;
        assassinSlashComboStep = 0;

        PlantDefinitionSO assDef = grid.GetPlantDefinition(PlantType.FungalAssassin);
        localArenaMaxHP = assDef != null ? assDef.maxArenaHP : 85;
        localArenaCurrentHP = localArenaMaxHP;
        pc.characterSpeedMultiplier = assDef != null ? assDef.arenaSpeedMultiplier : 1.28f;
        pc.externalCameraHeightOffset = 0f;

        Vector3 spawnFwdPos = motherHiveArenaPos + (lookDir.sqrMagnitude > 0.01f ? lookDir.normalized : Vector3.forward) * 1.35f;
        spawnFwdPos.x = Mathf.Clamp(spawnFwdPos.x, -20f, 20f);
        spawnFwdPos.z = Mathf.Clamp(spawnFwdPos.z, -46f, -6f);
        pc.TeleportInArena(spawnFwdPos, rot);

        arenaAbilityCooldownTimer = 0.25f;
        arenaSecondaryCooldownTimer = 0f;
        arenaSecondaryMaxCooldown = AssassinBurrowCooldown;
        arenaHitIndicatorTimer = 1.6f;
        arenaLastHitLabel = "🍄 SPAWNED SHADOWCAP! (MOTHER HIVE BURROWED)";
    }

    private void ReturnControlFromAssassinToMotherHive()
    {
        PlayerController pc = grid != null ? grid.GetPrimaryPlayerController() : null;
        isControllingMotherAssassin = false;
        isAssassinBurrowedLocal = false;
        assassinBurrowTimer = 0f;
        assassinSlashComboStep = 0;

        if (burrowedMotherPropObj != null)
        {
            Destroy(burrowedMotherPropObj);
            burrowedMotherPropObj = null;
        }
        if (localFungalHandsPovVisual != null)
        {
            Destroy(localFungalHandsPovVisual);
            localFungalHandsPovVisual = null;
        }
        localFungalHandsController = null;

        ArenaSfxPlayer.PlayFungalMotherSwitch();
        lowHealthEffect.Reset();

        PlantDefinitionSO hiveDef = grid != null ? grid.GetPlantDefinition(PlantType.FungalHive) : null;
        localArenaMaxHP = hiveDef != null ? hiveDef.maxArenaHP : 135;
        localArenaCurrentHP = Mathf.Clamp(motherHiveSavedHP, 1, localArenaMaxHP);

        if (pc != null)
        {
            pc.characterSpeedMultiplier = 0.0f;
            pc.externalCameraHeightOffset = 0f;
            Vector3 lookDir = remoteArenaAvatar != null ? (remoteArenaAvatar.transform.position - motherHiveArenaPos) : Vector3.forward;
            lookDir.y = 0f;
            Quaternion rot = lookDir.sqrMagnitude > 0.01f ? Quaternion.LookRotation(lookDir.normalized, Vector3.up) : Quaternion.identity;
            pc.TeleportInArena(motherHiveArenaPos, rot);
        }

        arenaAbilityCooldownTimer = 0.4f;
        arenaSecondaryCooldownTimer = 30.0f;
        arenaSecondaryMaxCooldown = 30.0f;
        arenaHitIndicatorTimer = 2.2f;
        arenaLastHitLabel = "SHADOWCAP FALLEN — RETURNED TO MOTHER HIVE! (30s RECHARGE)";
    }

    private void StartBucketheadParry(PlayerController pc)
    {
        isBucketParryingLocal = true;
        bucketParryTimer = grid.bucketParryDuration;
        arenaSecondaryCooldownTimer = grid.bucketParryCooldown;
        arenaSecondaryMaxCooldown = grid.bucketParryCooldown;
        if (pc != null) pc.isBucketParrying = true;
        grid.NotifyArenaAbilityFx("PARRY_START", pc.transform.position, pc.transform.forward);
    }

    private void StartBunnySlide(PlayerController pc)
    {
        isBunnySlidingLocal = true;
        bunnySlideTimer = grid.bunnySlideDuration;
        arenaSecondaryCooldownTimer = grid.bunnySlideCooldown;
        arenaSecondaryMaxCooldown = grid.bunnySlideCooldown;
        pc.isBunnySliding = true;
        grid.NotifyArenaAbilityFx("SLIDE", pc.transform.position, pc.transform.forward);
    }

    private void StopBunnySlide(PlayerController pc)
    {
        isBunnySlidingLocal = false;
        bunnySlideTimer = 0f;
        if (pc != null) pc.isBunnySliding = false;
        if (localBunnySlideVisual != null)
        {
            Destroy(localBunnySlideVisual);
            localBunnySlideVisual = null;
        }
    }

    private void StartFeralLunge(PlayerController pc)
    {
        isFeralLungingLocal = true;
        feralLungeTimer = grid.feralLungeDuration;
        feralLungeHitDealt = false;
        arenaSecondaryCooldownTimer = grid.feralLungeCooldown;
        arenaSecondaryMaxCooldown = grid.feralLungeCooldown;
        arenaAbilityCooldownTimer = Mathf.Max(arenaAbilityCooldownTimer, 0.55f);
        pc.isFeralLunging = true;

        Camera cam = grid.GetTargetCamera();
        Vector3 flatForward = cam != null ? cam.transform.forward : pc.transform.forward;
        flatForward.y = 0f;
        if (flatForward.sqrMagnitude < 0.001f) flatForward = pc.transform.forward;
        flatForward.Normalize();
        pc.ApplyKnockback(flatForward * 4.5f, 3.6f, suppressLandingSlow: true);
        localZombieHandsController?.SetLunging(true);
        ArenaSfxPlayer.PlayZombieFlyLunge();

        grid.NotifyArenaAbilityFx("LUNGE", pc.transform.position, flatForward);
    }

    private void StopFeralLunge(PlayerController pc)
    {
        isFeralLungingLocal = false;
        feralLungeTimer = 0f;
        if (pc != null) pc.isFeralLunging = false;
        localZombieHandsController?.SetLunging(false);
        if (localFeralLungeVisual != null)
        {
            Destroy(localFeralLungeVisual);
            localFeralLungeVisual = null;
        }
        if (localFeralLungeWindVisual != null)
        {
            Destroy(localFeralLungeWindVisual);
            localFeralLungeWindVisual = null;
        }
    }

    private void StartDurianRoll(PlayerController pc)
    {
        isDurianRollingLocal = true;
        durianRollTimer = grid.durianRollDuration;
        if (pc != null) pc.isDurianRolling = true;
        if (localDurianShadowVisual != null)
        {
            localDurianShadowVisual.SetActive(false);
        }
        EnsureLocalDurianRollVisualCreated();
        UpdateLocalDurianRollVisualTransform(pc);
        if (pc != null)
        {
            grid.NotifyArenaAbilityFx("ROLL", pc.transform.position, pc.transform.forward);
        }
    }

    private void EnsureLocalDurianRollVisualCreated()
    {
        if (localDurianRollVisual != null || arena3DRoot == null) return;
        localDurianRollVisual = ArenaModelFactory.Create3DPlantModel(PlantType.Durian, "DurianRollVisual", grid.GameConfig);
        localDurianRollVisual.transform.SetParent(arena3DRoot.transform, true);
        foreach (Collider c in localDurianRollVisual.GetComponentsInChildren<Collider>())
        {
            Destroy(c);
        }
    }

    private void UpdateLocalDurianRollVisualTransform(PlayerController pc)
    {
        if (localDurianRollVisual == null || pc == null) return;

        localDurianRollVisual.transform.position = pc.transform.position
            + new Vector3(0f, -0.50f + pc.DurianRollVisualBounceY, 0f)
            + pc.transform.forward * 1.02f;
        localDurianRollVisual.transform.rotation = Quaternion.Euler(0f, pc.transform.eulerAngles.y, pc.DurianRollSteerTilt);
        localDurianRollVisual.transform.localScale = Vector3.one * 0.74f;

        Transform spinPivot = localDurianRollVisual.transform.Find("DurianModel");
        if (spinPivot == null && localDurianRollVisual.transform.childCount > 0)
        {
            spinPivot = localDurianRollVisual.transform.GetChild(0);
        }
        if (spinPivot != null)
        {
            spinPivot.localRotation = Quaternion.Euler(pc.DurianRollAngleDeg, 0f, 0f);
        }
    }

    private void SetupLocalDurianShadowVisual(PlayerController pc)
    {
        if (pc == null) return;
        MeshRenderer capsuleMr = pc.GetComponent<MeshRenderer>();
        if (capsuleMr != null) capsuleMr.enabled = false;

        if (localDurianShadowVisual != null)
        {
            Destroy(localDurianShadowVisual);
            localDurianShadowVisual = null;
        }
        if (burrowedMotherPropObj != null)
        {
            Destroy(burrowedMotherPropObj);
            burrowedMotherPropObj = null;
        }
        if (localFungalHandsPovVisual != null)
        {
            Destroy(localFungalHandsPovVisual);
            localFungalHandsPovVisual = null;
        }
        localFungalHandsController = null;
        isControllingMotherAssassin = false;
        isAssassinBurrowedLocal = false;
        assassinBurrowTimer = 0f;

        localDurianShadowVisual = ArenaModelFactory.Create3DPlantModel(PlantType.Durian, "LocalDurianShadow", grid.GameConfig);
        localDurianShadowVisual.transform.SetParent(pc.transform, false);
        localDurianShadowVisual.transform.localPosition = new Vector3(0f, -0.20f, 0f);
        localDurianShadowVisual.transform.localRotation = Quaternion.identity;
        localDurianShadowVisual.transform.localScale = Vector3.one * 0.90f;

        foreach (Collider c in localDurianShadowVisual.GetComponentsInChildren<Collider>(true))
        {
            Destroy(c);
        }
        foreach (Renderer r in localDurianShadowVisual.GetComponentsInChildren<Renderer>(true))
        {
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.ShadowsOnly;
        }
    }

    private void StopDurianRoll(PlayerController pc)
    {
        isDurianRollingLocal = false;
        durianRollTimer = 0f;
        if (pc != null) pc.isDurianRolling = false;
        if (localDurianRollVisual != null)
        {
            Destroy(localDurianRollVisual);
            localDurianRollVisual = null;
        }
        if (localDurianShadowVisual != null)
        {
            localDurianShadowVisual.SetActive(true);
        }
    }

    private void FireHazmatAcidShot(PlayerController pc)
    {
        arenaAbilityCooldownTimer = 0.75f;
        arenaPrimaryMaxCooldown = 0.75f;
        hazmatGunRecoilTimer = 0.16f;
        Camera aimCam = GetCharacterAimCamera(pc);
        if (aimCam == null) return;

        Vector3 start = pc.transform.position + new Vector3(0f, 0.50f, 0f) + aimCam.transform.forward * 0.60f + aimCam.transform.right * 0.26f;
        if (localHazmatPovVisual != null)
        {
            Transform povMuzzle = localHazmatPovVisual.transform.Find("Muzzle");
            if (povMuzzle != null)
            {
                start = povMuzzle.position;
            }
        }

        Ray aimRay = aimCam.ViewportPointToRay(new Vector3(0.5f, 0.5f, 0f));
        Vector3 aimTarget = aimRay.origin + aimRay.direction * 28f;
        RaycastHit[] aimHits = Physics.RaycastAll(aimRay, 55f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Collide);
        if (aimHits != null && aimHits.Length > 0)
        {
            float closestDist = float.MaxValue;
            for (int i = 0; i < aimHits.Length; i++)
            {
                Collider c = aimHits[i].collider;
                if (c == null || c.GetComponent<PlayerController>() != null || c.GetComponentInParent<PlayerController>() != null) continue;
                if (c.isTrigger && !IsOpponentHitbox(c)) continue;
                if (aimHits[i].distance < closestDist)
                {
                    closestDist = aimHits[i].distance;
                    aimTarget = aimHits[i].point;
                }
            }
        }

        Vector3 aimVec = aimTarget - start;
        Vector3 aimDir = aimVec.sqrMagnitude >= 2.25f ? aimVec.normalized : aimCam.transform.forward.normalized;
        Vector3 launchVel = aimDir * 32.0f + Vector3.up * 4.0f;

        ArenaVfxFactory.SpawnHazmatAcidSkillshot(
            arena3DRoot != null ? arena3DRoot.transform : null,
            start,
            launchVel,
            gravity: 19.0f,
            hitRadius: 0.28f,
            maxLifetime: 3.0f,
            ignoreCollider: c => c.GetComponent<PlayerController>() != null || c.GetComponentInParent<PlayerController>() != null,
            isTargetHitbox: IsOpponentHitbox,
            onImpact: (impactPos, directHit) =>
            {
                if (!isIn3DArena || arenaResolving || remoteArenaAvatar == null) return;

                int dmg = 20 + Mathf.RoundToInt(remoteArenaMaxHP * 0.04f);
                if (directHit)
                {
                    DealDamageToOpponent(dmg, $"CORROSIVE ACID HIT ({dmg} DMG)!", 0f);
                    return;
                }

                float splashDist = Vector3.Distance(impactPos, remoteArenaAvatar.transform.position);
                if (splashDist <= 1.55f)
                {
                    int splashDmg = Mathf.Max(8, Mathf.RoundToInt(dmg * 0.5f));
                    DealDamageToOpponent(splashDmg, $"ACID SPLAT SPLASH ({splashDmg} DMG)!", 0f);
                }
            });

        grid.NotifyArenaAbilityFx("ACID_SHOT_ARC", start, launchVel);
    }

    private void FireHazmatSludgeBlast(PlayerController pc)
    {
        arenaSecondaryCooldownTimer = grid.hazmatSludgeCooldown;
        arenaSecondaryMaxCooldown = grid.hazmatSludgeCooldown;
        hazmatGunRecoilTimer = 0.28f;
        Camera aimCam = GetCharacterAimCamera(pc);
        if (aimCam == null) return;

        Vector3 aimForward = aimCam.transform.forward;
        Vector3 flatForward = new Vector3(aimForward.x, 0f, aimForward.z);
        if (flatForward.sqrMagnitude < 0.001f) flatForward = pc.transform.forward;
        flatForward.Normalize();
        pc.ApplyKnockback(-flatForward * 6.5f, 4.0f, suppressLandingSlow: true);

        Vector3 start = pc.transform.position + new Vector3(0f, 0.50f, 0f) + aimCam.transform.forward * 0.55f + aimCam.transform.right * 0.22f;
        HitscanResult hitResult = HitscanRayUtility.PerformHitscan(
            aimCam,
            start,
            grid.GetHazmatSludgeBlastConfig(),
            IsOpponentHitbox,
            c => c.GetComponent<PlayerController>() != null);

        grid.NotifyArenaHitscanFired(hitResult);
        ArenaVfxFactory.SpawnAcidExplosion(arena3DRoot != null ? arena3DRoot.transform : null, hitResult.endPoint);
        grid.NotifyArenaAbilityFx("ACID_BURST", start, hitResult.endPoint);

        if (hitResult.hitOpponent)
        {
            sparringBot.knockbackVelocity = Vector3.zero;
            remoteAbilityLockedTimer = grid.hazmatDisruptDuration;
            grid.NotifyArenaDisrupt(grid.hazmatDisruptDuration);

            arenaHitsLanded++;
            arenaHitIndicatorTimer = 1.25f;
            arenaLastHitLabel = $"☣️ DISRUPTED! CHARGE / ROLL / MOBILITY CANCELED ({grid.hazmatDisruptDuration:F1}s) ☣️";
            remoteHitFlashTimer = 0.20f;
        }
    }

    private void FireMoonflowerSolarBolt(PlayerController pc)
    {
        arenaAbilityCooldownTimer = 0.80f;
        arenaPrimaryMaxCooldown = 0.80f;
        Camera aimCam = GetCharacterAimCamera(pc);
        if (aimCam == null) return;

        Vector3 start = pc.transform.position + new Vector3(0f, 0.55f, 0f) + aimCam.transform.forward * 0.45f;
        HitscanResult hitResult = HitscanRayUtility.PerformHitscan(
            aimCam,
            start,
            grid.GetMoonflowerSolarBoltConfig(),
            IsOpponentHitbox,
            c => c.GetComponent<PlayerController>() != null);

        ArenaSfxPlayer.PlayMoonflowerLaser();
        grid.NotifyArenaHitscanFired(hitResult);
        grid.NotifyArenaAbilityFx("BEAM", start, hitResult.endPoint);

        if (hitResult.hitOpponent)
        {
            if (remoteIsBucketParrying)
            {
                RegisterArenaParriedByOpponent(18);
            }
            else
            {
                DealDamageToOpponent(18, "SOLAR BOLT HIT (18 DMG)!", 0f);
            }
        }
    }

    private void TriggerMoonflowerOutburst(PlayerController pc)
    {
        arenaSecondaryCooldownTimer = grid.moonflowerBurstCooldown;
        arenaSecondaryMaxCooldown = grid.moonflowerBurstCooldown;
        Camera cam = grid.GetTargetCamera();

        Vector3 aimForward = (cam != null) ? cam.transform.forward : pc.transform.forward;
        Vector3 flatForward = new Vector3(aimForward.x, 0f, aimForward.z);
        if (flatForward.sqrMagnitude < 0.001f) flatForward = pc.transform.forward;
        flatForward.Normalize();

        Vector3 explosionCenter = pc.transform.position + flatForward * 0.45f;
        ArenaVfxFactory.SpawnMoonExplosion(arena3DRoot != null ? arena3DRoot.transform : null, explosionCenter);
        grid.NotifyArenaAbilityFx("MOON_BURST", explosionCenter, flatForward);

        pc.ApplyKnockback(-flatForward * 9.8f, 6.4f, suppressLandingSlow: true);

        if (remoteArenaAvatar == null) return;

        Physics.SyncTransforms();
        Vector3 oppPos = remoteArenaAvatar.transform.position;
        float dist = Vector3.Distance(explosionCenter, oppPos);
        if (dist > grid.moonflowerBurstRadius) return;

        if (dist > 1.6f &&
            Physics.Linecast(explosionCenter + Vector3.up * 0.6f, oppPos + Vector3.up * 0.6f, out RaycastHit blockHit) &&
            !IsOpponentHitbox(blockHit.collider) &&
            blockHit.collider.GetComponent<PlayerController>() == null)
        {
            return;
        }

        if (remoteIsBucketParrying)
        {
            RegisterArenaParriedByOpponent(grid.moonflowerBurstDamage);
            return;
        }

        DealDamageToOpponent(grid.moonflowerBurstDamage, $"LUNAR OUTBURST HIT ({grid.moonflowerBurstDamage} DMG)!", 0f);

        Vector3 pushDir = oppPos - explosionCenter;
        pushDir.y = 0f;
        pushDir = (pushDir.sqrMagnitude > 0.01f) ? pushDir.normalized : flatForward;
        Vector3 zombieKnockbackVel = (pushDir * 10.5f) + (Vector3.up * 6.5f);

        grid.NotifyArenaKnockback(zombieKnockbackVel);
        if (!hasRemoteArenaPose)
        {
            sparringBot.knockbackVelocity = zombieKnockbackVel;
        }
    }

    private void FireRoseHitscanThorn(PlayerController pc, bool isHeavyVolley)
    {
        if (isHeavyVolley)
        {
            arenaSecondaryCooldownTimer = 4.5f;
            arenaSecondaryMaxCooldown = 4.5f;
        }
        else
        {
            arenaAbilityCooldownTimer = 0.90f;
            arenaPrimaryMaxCooldown = 0.90f;
        }

        Camera aimCam = GetCharacterAimCamera(pc);
        if (aimCam == null) return;

        HitscanAttackConfig config = isHeavyVolley ? grid.GetRoseHeavyVolleyConfig() : grid.GetRoseThornConfig();
        Vector3 shotStart = isHeavyVolley
            ? (aimCam.transform.position + aimCam.transform.forward * 0.62f - aimCam.transform.up * 0.18f)
            : (pc.transform.position + new Vector3(0f, 0.52f, 0f) + aimCam.transform.forward * 0.45f + aimCam.transform.right * 0.18f);

        HitscanResult hitResult = HitscanRayUtility.PerformHitscan(
            aimCam,
            shotStart,
            config,
            IsOpponentHitbox,
            c => c.GetComponent<PlayerController>() != null);

        if (isHeavyVolley)
        {
            ArenaVfxFactory.SpawnRoseBigLaser(
                arena3DRoot != null ? arena3DRoot.transform : null,
                shotStart,
                hitResult.endPoint,
                hitResult.didHit || hitResult.hitOpponent,
                hitResult.hitNormal);
            grid.NotifyArenaHitscanFired(hitResult);
            grid.NotifyArenaAbilityFx("ROSE_LASER", shotStart, hitResult.endPoint);
        }
        else
        {
            grid.NotifyArenaHitscanFired(hitResult);
            grid.NotifyArenaAbilityFx("THORN", shotStart, hitResult.endPoint);
        }

        if (hitResult.hitOpponent)
        {
            int dmg = isHeavyVolley ? 45 : 25;
            if (remoteIsBucketParrying)
            {
                RegisterArenaParriedByOpponent(dmg);
            }
            else
            {
                DealDamageToOpponent(dmg, isHeavyVolley ? "THORN VOLLEY HIT (45 DMG)!" : "ROSE THORN HIT (25 DMG)!", 0f);
            }
        }
    }

    private void PerformDurianSpikeBash(PlayerController pc)
    {
        arenaAbilityCooldownTimer = 1.0f;
        arenaPrimaryMaxCooldown = 1.0f;
        Camera cam = grid.GetTargetCamera();
        if (cam == null) return;

        Vector3 bashCenter = cam.transform.position + cam.transform.forward * 1.25f;
        ArenaVfxFactory.SpawnDurianSpikeBurst(
            arena3DRoot != null ? arena3DRoot.transform : null,
            bashCenter,
            cam.transform.rotation,
            followTarget: cam.transform,
            localOffset: new Vector3(0f, 0f, 1.25f));
        grid.NotifyArenaAbilityFx("DURIAN_BASH", bashCenter, cam.transform.forward);

        if (CheckMeleeOrConeHitOpponent(pc, cam, 0.95f, 3.8f, 62f))
        {
            if (remoteIsBucketParrying)
            {
                RegisterArenaParriedByOpponent(28);
            }
            else
            {
                DealDamageToOpponent(28, "DURIAN SPIKE BASH (28 DMG)!", 0f);
            }
        }
    }

    private void FireBambooSlug(PlayerController pc)
    {
        arenaAbilityCooldownTimer = 1.15f;
        arenaPrimaryMaxCooldown = 1.15f;
        bambooCannonRecoilTimer = 0.22f;
        bambooCannonLastShotWasMortar = false;
        bambooReloadSfxPlayed = false;
        Camera aimCam = GetCharacterAimCamera(pc);
        if (aimCam == null) return;

        Vector3 start = pc.transform.position + new Vector3(0f, 0.50f, 0f) + aimCam.transform.forward * 0.65f + aimCam.transform.right * 0.26f;
        if (localBambooCannonPovVisual != null)
        {
            Transform povMuzzle = localBambooCannonPovVisual.transform.Find("VisualPivot/BC_PovMuzzleFlash");
            if (povMuzzle != null)
            {
                start = povMuzzle.position;
            }
        }

        Ray aimRay = aimCam.ViewportPointToRay(new Vector3(0.5f, 0.5f, 0f));
        Vector3 aimTarget = aimRay.origin + aimRay.direction * 28f;
        RaycastHit[] aimHits = Physics.RaycastAll(aimRay, 55f, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Collide);
        if (aimHits != null && aimHits.Length > 0)
        {
            float closestDist = float.MaxValue;
            for (int i = 0; i < aimHits.Length; i++)
            {
                Collider c = aimHits[i].collider;
                if (c == null || c.GetComponent<PlayerController>() != null || c.GetComponentInParent<PlayerController>() != null) continue;
                if (c.isTrigger && !IsOpponentHitbox(c)) continue;
                if (aimHits[i].distance < closestDist)
                {
                    closestDist = aimHits[i].distance;
                    aimTarget = aimHits[i].point;
                }
            }
        }

        Vector3 aimVec = aimTarget - start;
        Vector3 aimDir = aimVec.sqrMagnitude >= 2.25f ? aimVec.normalized : aimCam.transform.forward.normalized;
        Vector3 launchVel = aimDir * 32.0f + Vector3.up * 4.0f;

        ArenaVfxFactory.SpawnBambooSkillshot(
            arena3DRoot != null ? arena3DRoot.transform : null,
            start,
            launchVel,
            gravity: 19.0f,
            hitRadius: 0.28f,
            maxLifetime: 3.0f,
            blastScale: 2.4f,
            ignoreCollider: c => c.GetComponent<PlayerController>() != null || c.GetComponentInParent<PlayerController>() != null,
            isTargetHitbox: IsOpponentHitbox,
            onImpact: (impactPos, directHit) =>
            {
                if (!isIn3DArena || arenaResolving || remoteArenaAvatar == null) return;

                if (directHit)
                {
                    if (remoteIsBucketParrying)
                    {
                        RegisterArenaParriedByOpponent(40);
                    }
                    else
                    {
                        DealDamageToOpponent(40, "BAMBOO BOMB DIRECT HIT (40 DMG)!", 0f);
                    }
                    return;
                }

                float splashDist = Vector3.Distance(impactPos, remoteArenaAvatar.transform.position);
                if (splashDist <= 2.25f)
                {
                    int splashDmg = Mathf.RoundToInt(Mathf.Lerp(24f, 14f, splashDist / 2.25f));
                    if (remoteIsBucketParrying)
                    {
                        RegisterArenaParriedByOpponent(splashDmg);
                    }
                    else
                    {
                        DealDamageToOpponent(splashDmg, $"BAMBOO BOMB SPLASH ({splashDmg} DMG)!", 0f);
                    }
                }
            });

        grid.NotifyArenaAbilityFx("BAMBOO_SLUG_ARC", start, launchVel);
    }

    private void FireBambooMortar(PlayerController pc)
    {
        arenaSecondaryCooldownTimer = grid.bambooMortarCooldown;
        arenaSecondaryMaxCooldown = grid.bambooMortarCooldown;
        bambooCannonRecoilTimer = 0.36f;
        bambooCannonLastShotWasMortar = true;
        Camera aimCam = GetCharacterAimCamera(pc);
        if (aimCam == null) return;

        Vector3 aimForward = aimCam.transform.forward;
        Vector3 flatForward = new Vector3(aimForward.x, 0f, aimForward.z);
        if (flatForward.sqrMagnitude < 0.001f) flatForward = pc.transform.forward;
        flatForward.Normalize();
        pc.ApplyKnockback(-flatForward * 3.5f, 1.8f, suppressLandingSlow: true);

        Vector3 start = pc.transform.position + new Vector3(0f, 0.50f, 0f) + aimCam.transform.forward * 0.65f + aimCam.transform.right * 0.26f;
        if (localBambooCannonPovVisual != null)
        {
            Transform povMuzzle = localBambooCannonPovVisual.transform.Find("VisualPivot/BC_PovMuzzleFlash");
            if (povMuzzle != null)
            {
                start = povMuzzle.position;
            }
        }
        HitscanResult hitResult = HitscanRayUtility.PerformHitscan(
            aimCam,
            start,
            grid.GetBambooMortarConfig(),
            IsOpponentHitbox,
            c => c.GetComponent<PlayerController>() != null);

        ArenaVfxFactory.SpawnBambooProjectile(arena3DRoot != null ? arena3DRoot.transform : null, start, hitResult.endPoint, isMortar: true, blastScale: 4.6f);
        grid.NotifyArenaAbilityFx("BAMBOO_MORTAR", start, hitResult.endPoint);

        if (remoteArenaAvatar == null) return;

        if (hitResult.hitOpponent)
        {
            if (remoteIsBucketParrying)
            {
                RegisterArenaParriedByOpponent(grid.bambooMortarDirectDamage);
                return;
            }

            remoteImmobilizedTimer = grid.bambooMortarStunDuration;
            grid.NotifyArenaStun(grid.bambooMortarStunDuration);
            DealDamageToOpponent(
                grid.bambooMortarDirectDamage,
                $"CONCUSSION MORTAR DIRECT! ({grid.bambooMortarDirectDamage} DMG + {grid.bambooMortarStunDuration:F1}s STUN)",
                grid.bambooMortarStunDuration);

            Vector3 pushDir = remoteArenaAvatar.transform.position - pc.transform.position;
            pushDir.y = 0f;
            pushDir = pushDir.sqrMagnitude > 0.01f ? pushDir.normalized : flatForward;
            Vector3 kbVel = (pushDir * 8.5f) + (Vector3.up * 5.5f);
            grid.NotifyArenaKnockback(kbVel);
            if (!hasRemoteArenaPose) sparringBot.knockbackVelocity = kbVel;
            return;
        }

        float dist = Vector3.Distance(hitResult.endPoint, remoteArenaAvatar.transform.position);
        if (dist <= grid.bambooMortarRadius)
        {
            int splashDmg = Mathf.RoundToInt(Mathf.Lerp(grid.bambooMortarSplashDamage, 22f, dist / Mathf.Max(0.1f, grid.bambooMortarRadius)));
            if (remoteIsBucketParrying)
            {
                RegisterArenaParriedByOpponent(splashDmg);
                return;
            }

            DealDamageToOpponent(splashDmg, $"MORTAR SPLASH HIT ({splashDmg} DMG)!", 0f);
            Vector3 pushDir = remoteArenaAvatar.transform.position - hitResult.endPoint;
            pushDir.y = 0f;
            pushDir = pushDir.sqrMagnitude > 0.01f ? pushDir.normalized : flatForward;
            Vector3 kbVel = (pushDir * 8.5f) + (Vector3.up * 5.5f);
            grid.NotifyArenaKnockback(kbVel);
            if (!hasRemoteArenaPose) sparringBot.knockbackVelocity = kbVel;
        }
    }

    private void PerformZombieMeleeSlash(PlayerController pc, int damage = 25, float cooldown = 0.8f, string hitLabel = "ZOMBIE MELEE SLASH!")
    {
        ZombieType activeZombie = (clashingZombie != null) ? clashingZombie.zombieType : clashingZombieType;
        bool isSpeedZombie = activeZombie == ZombieType.Bunny;

        zombieSlashComboStep = (zombieSlashComboStep % 3) + 1;
        int comboStep = zombieSlashComboStep;
        float baseEffective = (comboStep == 3) ? cooldown * 1.75f : cooldown * 0.72f;
        float effectiveCooldown = isSpeedZombie ? baseEffective * 0.72f : baseEffective;
        float fxLifetimeScale = isSpeedZombie ? 0.62f : 1.0f;
        zombieSlashComboResetTimer = (comboStep == 3) ? 0f : (isSpeedZombie ? 1.85f : 2.4f);
        if (comboStep == 3)
        {
            zombieSlashComboStep = 0;
        }

        arenaAbilityCooldownTimer = effectiveCooldown;
        arenaPrimaryMaxCooldown = effectiveCooldown;
        Camera cam = grid.GetTargetCamera();
        if (cam == null) return;

        localZombieHandsController?.TriggerSlash(comboStep);

        Vector3 slashCenter = cam.transform.position + cam.transform.forward * 1.15f;
        ArenaVfxFactory.SpawnSlashEffect(
            arena3DRoot != null ? arena3DRoot.transform : null,
            slashCenter,
            cam.transform.rotation,
            followTarget: cam.transform,
            localOffset: new Vector3(0f, 0f, 1.15f),
            comboStep: comboStep,
            lifetimeScale: fxLifetimeScale);
        string fxType = (comboStep == 3) ? "SLASH_BOTH" : ((comboStep == 2) ? "SLASH_L" : "SLASH_R");
        grid.NotifyArenaAbilityFx(fxType, slashCenter, cam.transform.forward);

        if (CheckMeleeOrConeHitOpponent(pc, cam, 0.85f, 3.6f, 58f))
        {
            DealDamageToOpponent(damage, hitLabel, 0f);
        }
    }

    private bool CheckMeleeOrConeHitOpponent(PlayerController pc, Camera cam, float sphereRadius, float maxRange, float maxConeAngle)
    {
        Ray aimRay = cam.ViewportPointToRay(new Vector3(0.5f, 0.5f, 0f));
        if (CheckCursorRayHitOpponent(aimRay, sphereRadius, maxRange, out _))
        {
            return true;
        }

        if (remoteArenaAvatar != null)
        {
            Vector3 toOpp = remoteArenaAvatar.transform.position - pc.transform.position;
            if (toOpp.magnitude <= maxRange && Vector3.Angle(cam.transform.forward, toOpp) <= maxConeAngle)
            {
                if (!Physics.Linecast(cam.transform.position, remoteArenaAvatar.transform.position + Vector3.up * 0.5f, out RaycastHit blockHit) ||
                    IsOpponentHitbox(blockHit.collider) ||
                    blockHit.collider.GetComponent<PlayerController>() != null)
                {
                    return true;
                }
            }
        }

        return false;
    }

    private void DealDamageToOpponent(int damage, string label, float stunDuration)
    {
        arenaHitsLanded++;
        arenaHitIndicatorTimer = 0.95f;
        arenaLastHitLabel = label;
        remoteHitFlashTimer = 0.25f;

        remoteArenaCurrentHP = Mathf.Max(0, remoteArenaCurrentHP - damage);
        UpdateRemoteWorldHPBarScale();

        grid.NotifyArenaAttackHit(damage, stunDuration);

        if (remoteArenaCurrentHP <= 0)
        {
            bool localIsZombie = grid.GetEffectiveLocalRole() == MultiplayerMenuManager.PlayerRole.Zombie;
            ResolveArena(zombieWon: localIsZombie, notifyNetwork: true);
        }
    }

    private void RegisterArenaParriedByOpponent(int blockedDamage)
    {
        float bonusPct = Mathf.Clamp(blockedDamage * 1.8f, 25f, 140f);
        arenaHitIndicatorTimer = 1.2f;
        arenaLastHitLabel = $"🛡 BUCKETHEAD PARRIED YOUR {blockedDamage} DMG! (+{bonusPct:F0}% ZOMBIE SPEED) 🛡";
        grid.NotifyArenaAttackHit(blockedDamage, 0f);
    }

    private void UpdateRemoteWorldHPBarScale()
    {
        if (remoteHpBarFill == null) return;
        float pct = Mathf.Clamp01((float)remoteArenaCurrentHP / Mathf.Max(1, remoteArenaMaxHP));
        remoteHpBarFill.localScale = new Vector3(1.24f * pct, 0.12f, 1f);
        remoteHpBarFill.localPosition = new Vector3(-0.62f * (1f - pct), 0f, -0.01f);
    }

    // ==================== RAYCAST & HITBOX HELPERS ====================

    private Camera GetCharacterAimCamera(PlayerController pc)
    {
        if (pc != null && pc.playerCamera != null) return pc.playerCamera;
        return grid != null ? grid.GetTargetCamera() : Camera.main;
    }

    private void DispatchHitscanVisuals(HitscanAttackConfig config, Vector3 start, Vector3 end, bool hitOpponent)
    {
        Vector3 dir = end - start;
        float dist = dir.magnitude;
        HitscanResult fxResult = new HitscanResult
        {
            abilityId = config != null ? config.AbilityName : string.Empty,
            aimRay = dist > 0.0001f ? new Ray(start, dir / dist) : new Ray(start, Vector3.forward),
            startPoint = start,
            endPoint = end,
            didHit = hitOpponent,
            hitOpponent = hitOpponent,
            hitCollider = null,
            hitNormal = dist > 0.0001f ? (-dir / dist) : Vector3.back,
            hitDistance = dist
        };
        config?.TriggerVisuals(fxResult);
        grid?.NotifyArenaHitscanFired(fxResult);
    }

    private bool TryRaycastArenaBeam(Vector3 start, Vector3 target, out Vector3 beamEnd)
    {
        Physics.SyncTransforms();
        Vector3 dir = target - start;
        float dist = dir.magnitude;
        bool blockedByObstacle = false;
        beamEnd = target;

        if (dist > 0.1f)
        {
            RaycastHit[] hits = Physics.RaycastAll(start, dir.normalized, dist);
            float closestWall = dist;
            for (int i = 0; i < hits.Length; i++)
            {
                Collider c = hits[i].collider;
                if (c == null) continue;
                if (IsOpponentHitbox(c)) continue;
                if (c.GetComponent<PlayerController>() != null) continue;
                if (hits[i].distance < closestWall)
                {
                    closestWall = hits[i].distance;
                    beamEnd = hits[i].point;
                    blockedByObstacle = true;
                }
            }
        }
        return !blockedByObstacle;
    }

    private bool CheckCursorRayHitOpponent(Ray aimRay, float sphereRadius, float maxDist, out Vector3 endPoint)
    {
        Physics.SyncTransforms();

        endPoint = aimRay.GetPoint(maxDist);
        bool hitOpponent = false;
        float closestEnvDist = maxDist;
        float closestOpponentDist = maxDist;

        RaycastHit[] directHits = Physics.RaycastAll(aimRay, maxDist);
        for (int i = 0; i < directHits.Length; i++)
        {
            Collider c = directHits[i].collider;
            if (c == null || c.GetComponent<PlayerController>() != null) continue;

            if (!IsOpponentHitbox(c) && directHits[i].distance < closestEnvDist)
            {
                closestEnvDist = directHits[i].distance;
                endPoint = directHits[i].point;
            }
        }

        for (int i = 0; i < directHits.Length; i++)
        {
            Collider c = directHits[i].collider;
            if (c == null) continue;
            if (IsOpponentHitbox(c) && directHits[i].distance < closestEnvDist && directHits[i].distance <= closestOpponentDist)
            {
                hitOpponent = true;
                closestOpponentDist = directHits[i].distance;
                endPoint = directHits[i].point;
            }
        }

        if (hitOpponent) return true;

        RaycastHit[] sphereHits = Physics.SphereCastAll(aimRay, sphereRadius, closestEnvDist);
        for (int i = 0; i < sphereHits.Length; i++)
        {
            Collider c = sphereHits[i].collider;
            if (IsOpponentHitbox(c) && sphereHits[i].distance < closestEnvDist)
            {
                Vector3 targetCheckPt = c.bounds.center;
                Vector3 toTarget = targetCheckPt - aimRay.origin;
                float distToTarget = toTarget.magnitude;

                bool blockedByWall = false;
                if (distToTarget > 0.05f)
                {
                    RaycastHit[] losHits = Physics.RaycastAll(aimRay.origin, toTarget.normalized, distToTarget);
                    for (int j = 0; j < losHits.Length; j++)
                    {
                        Collider lc = losHits[j].collider;
                        if (lc == null || lc.GetComponent<PlayerController>() != null) continue;
                        if (!IsOpponentHitbox(lc))
                        {
                            blockedByWall = true;
                            break;
                        }
                    }
                }

                if (!blockedByWall)
                {
                    endPoint = sphereHits[i].point != Vector3.zero ? sphereHits[i].point : targetCheckPt;
                    return true;
                }
            }
        }

        return false;
    }

    private bool IsOpponentHitbox(Collider col)
    {
        if (col == null || remoteArenaAvatar == null) return false;
        return col.transform == remoteArenaAvatar.transform || col.transform.IsChildOf(remoteArenaAvatar.transform);
    }
}
