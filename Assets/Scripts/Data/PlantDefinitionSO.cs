using UnityEngine;
using Stellar.Combat;

/// <summary>
/// Data asset defining stats, costs, 2D behavior, 3D arena abilities, and prefabs for a Plant unit.
/// </summary>
[CreateAssetMenu(fileName = "PlantDefinition", menuName = "Stellar/Data/Plant Definition")]
public class PlantDefinitionSO : UnitDefinitionSO
{
    [Header("Plant Specifics")]
    public PlantType plantType = PlantType.Moonflower;
    [Tooltip("Number of horizontal grid tiles occupied by this plant.")]
    public int tileSpanX = 1;

    [Header("2D Behavior Settings")]
    [Tooltip("Moon production interval for Moonflower, or shoot interval for Rose / Bamboo Cannon.")]
    public float actionInterval2D = 15.0f;
    public int moonProduceAmount = 50;
    public int projectileDamage2D = 55;
    public float splashRadius2D = 2.6f;

    [Header("3D Arena Special Parameters")]
    public float chargeDuration = 0.25f;
    public float burstRadius = 4.6f;
    public float rollDuration = 2.6f;
    public float stunDuration = 2.0f;

    [Header("3D Hitscan Configs")]
    public HitscanAttackConfig primaryHitscanConfig;
    public HitscanAttackConfig secondaryHitscanConfig;

    public static PlantDefinitionSO CreateDefault(PlantType type)
    {
        PlantDefinitionSO def = CreateInstance<PlantDefinitionSO>();
        def.plantType = type;

        switch (type)
        {
            case PlantType.Moonflower:
                def.name = "MoonflowerData";
                def.displayName = "Moonflower [1]";
                def.cost = 50;
                def.cooldown = 5.0f;
                def.maxHealth2D = 100;
                def.maxArenaHP = 125;
                def.arenaSpeedMultiplier = 1.0f;
                def.buttonReadyTint = new Color(0.4f, 0.85f, 1.0f);
                def.actionInterval2D = 15.0f;
                def.moonProduceAmount = 50;
                def.burstRadius = 4.6f;
                def.primaryAbilityTitle = "Solar Bolt [LMB]\n18 DMG";
                def.primaryAbilityDamage = 18;
                def.primaryAbilityCooldown = 0.80f;
                def.secondaryAbilityTitle = "Lunar Outburst [RMB/E]\n20 DMG • Knockback";
                def.secondaryAbilityDamage = 20;
                def.secondaryAbilityCooldown = 10.0f;
                def.arenaAbilityHint = "[L-Click] Solar Bolt (18 DMG)  •  [R-Click / E] Lunar Outburst (20 DMG Blast + Self/Zombie Knockback)";
                def.primaryHitscanConfig = new HitscanAttackConfig("Solar Bolt", true, 60f);
                def.secondaryHitscanConfig = new HitscanAttackConfig();
                break;

            case PlantType.Rose:
                def.name = "RoseData";
                def.displayName = "Rose [2]";
                def.cost = 100;
                def.cooldown = 7.5f;
                def.maxHealth2D = 100;
                def.maxArenaHP = 125;
                def.arenaSpeedMultiplier = 1.0f;
                def.buttonReadyTint = new Color(1.0f, 0.4f, 0.5f);
                def.actionInterval2D = 1.8f;
                def.chargeDuration = 0.25f;
                def.primaryAbilityTitle = "Thorn Shot [LMB]\n25 DMG";
                def.primaryAbilityDamage = 25;
                def.primaryAbilityCooldown = 0.90f;
                def.secondaryAbilityTitle = "Thorn Volley [RMB/E]\n45 DMG";
                def.secondaryAbilityDamage = 45;
                def.secondaryAbilityCooldown = 4.5f;
                def.arenaAbilityHint = "[L-Click] Hitscan Thorn (25 DMG)  •  [R-Click / E] Heavy Thorn Volley (45 DMG)";
                def.primaryHitscanConfig = new HitscanAttackConfig("Rose Thorn", true, 65f);
                def.secondaryHitscanConfig = new HitscanAttackConfig("Rose Heavy Volley", true, 65f);
                break;

            case PlantType.BambooCannon:
                def.name = "BambooCannonData";
                def.displayName = "Bamboo [4]";
                def.tileSpanX = 2;
                def.cost = 200;
                def.cooldown = 15.0f;
                def.maxHealth2D = 220;
                def.maxArenaHP = 220;
                def.arenaSpeedMultiplier = 0.90f;
                def.buttonReadyTint = new Color(0.45f, 0.92f, 0.35f);
                def.actionInterval2D = 3.4f;
                def.projectileDamage2D = 55;
                def.splashRadius2D = 2.6f;
                def.burstRadius = 5.2f;
                def.stunDuration = 1.2f;
                def.primaryAbilityTitle = "Bamboo Slug [LMB]\n34 DMG";
                def.primaryAbilityDamage = 34;
                def.primaryAbilityCooldown = 1.15f;
                def.secondaryAbilityTitle = "Mortar Blast [RMB/E]\n52 DMG • AoE+Stun";
                def.secondaryAbilityDamage = 52;
                def.secondaryAbilityCooldown = 6.5f;
                def.arenaAbilityHint = "[L-Click] Bamboo Slug (34 DMG)  •  [R-Click / E] Concussion Mortar (52 DMG Direct / AoE Splash + Knockback + 1.2s Stun)";
                def.primaryHitscanConfig = new HitscanAttackConfig("Bamboo Slug", true, 65f);
                def.secondaryHitscanConfig = new HitscanAttackConfig("Bamboo Mortar", true, 60f);
                break;

            case PlantType.FungalHive:
                def.name = "FungalHiveData";
                def.displayName = "Nightcap Hive [5]";
                def.cost = 150;
                def.cooldown = 20.0f;
                def.maxHealth2D = 140;
                def.maxArenaHP = 135;
                def.arenaSpeedMultiplier = 0.0f;
                def.buttonReadyTint = new Color(0.28f, 0.92f, 0.96f);
                def.actionInterval2D = 30.0f;
                def.burstRadius = 4.2f;
                def.primaryAbilityTitle = "Poison Spore Cloud [LMB]\n12 + 8/0.75s AoE";
                def.primaryAbilityDamage = 12;
                def.primaryAbilityCooldown = 2.4f;
                def.secondaryAbilityTitle = "Spawn Shadowcap [RMB/E]\n30s Recharge";
                def.secondaryAbilityDamage = 0;
                def.secondaryAbilityCooldown = 30.0f;
                def.arenaAbilityHint = "[L-Click] Lingering Poison Spore Cloud (Short-Range AoE)  •  [R-Click / E] Spawn Shadowcap & Control (30s Recharge)";
                def.primaryHitscanConfig = new HitscanAttackConfig();
                def.secondaryHitscanConfig = new HitscanAttackConfig();
                break;

            case PlantType.FungalAssassin:
                def.name = "FungalAssassinData";
                def.displayName = "Shadowcap";
                def.cost = 150;
                def.cooldown = 30.0f;
                def.maxHealth2D = 90;
                def.maxArenaHP = 85;
                def.arenaSpeedMultiplier = 1.28f;
                def.buttonReadyTint = new Color(0.55f, 0.35f, 0.96f);
                def.burstRadius = 4.4f;
                def.stunDuration = 0.50f;
                def.primaryAbilityTitle = "Sickle 4-Hit [LMB]\nL → R → 2× Heavy";
                def.primaryAbilityDamage = 18;
                def.primaryAbilityCooldown = 0.36f;
                def.secondaryAbilityTitle = "Shadow Burrow [RMB/E]\nInvuln → Ambush (38 DMG)";
                def.secondaryAbilityDamage = 38;
                def.secondaryAbilityCooldown = 6.0f;
                def.arenaAbilityHint = "[L-Click] 4-Hit Sickle Combo (L -> R -> 2x Top-Down)  •  [R-Click / E] Burrow (Invulnerable+Fast), Press Again to Ambush Lunge (38 DMG)";
                def.primaryHitscanConfig = new HitscanAttackConfig();
                def.secondaryHitscanConfig = new HitscanAttackConfig();
                break;

            case PlantType.Durian:
            default:
                def.name = "DurianData";
                def.displayName = "Durian [3]";
                def.cost = 50;
                def.cooldown = 20.0f;
                def.maxHealth2D = 400;
                def.maxArenaHP = 400;
                def.arenaSpeedMultiplier = 0.92f;
                def.buttonReadyTint = new Color(0.9f, 0.78f, 0.3f);
                def.rollDuration = 2.6f;
                def.stunDuration = 2.0f;
                def.primaryAbilityTitle = "Spike Bash [LMB]\n28 DMG";
                def.primaryAbilityDamage = 28;
                def.primaryAbilityCooldown = 1.0f;
                def.secondaryAbilityTitle = "Durian Roll [RMB/E]\n50 DMG + Stun";
                def.secondaryAbilityDamage = 50;
                def.secondaryAbilityCooldown = 6.0f;
                def.arenaAbilityHint = "[L-Click] Spike Bash (28 DMG)  •  [R-Click / E] Durian Roll (50 DMG + 2.0s Stun)";
                def.primaryHitscanConfig = new HitscanAttackConfig();
                def.secondaryHitscanConfig = new HitscanAttackConfig();
                break;
        }

        return def;
    }
}
