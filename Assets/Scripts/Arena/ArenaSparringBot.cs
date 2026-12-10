using System;
using UnityEngine;
using Stellar.Combat;

/// <summary>
/// Solo sparring AI controller for testing the 3D 1v1 Arena when no remote peer is connected.
/// </summary>
public class ArenaSparringBot
{
    public Vector3 knockbackVelocity = Vector3.zero;
    private float actionTimer = 2.2f;
    private float strafePhase = 0f;
    private int bambooShotCounter = 0;
    private bool bambooMortarCharging = false;
    private float bambooMortarChargeTimer = 0f;
    private int roseShotCounter = 0;
    private bool roseLaserCharging = false;
    private float roseLaserChargeTimer = 0f;
    private bool normalZombieLunging = false;
    private float normalZombieLungeTimer = 0f;
    private bool hazmatBioCharging = false;
    private float hazmatBioChargeTimer = 0f;
    private int zombieBotSlashCombo = 0;
    private int zombieBotActionCounter = 0;
    private bool assassinBotBurrowed = false;
    private float assassinBotBurrowTimer = 0f;
    private int assassinBotCombo = 0;

    public void Reset()
    {
        knockbackVelocity = Vector3.zero;
        actionTimer = 2.2f;
        strafePhase = 0f;
        bambooShotCounter = 0;
        bambooMortarCharging = false;
        bambooMortarChargeTimer = 0f;
        roseShotCounter = 0;
        roseLaserCharging = false;
        roseLaserChargeTimer = 0f;
        normalZombieLunging = false;
        normalZombieLungeTimer = 0f;
        hazmatBioCharging = false;
        hazmatBioChargeTimer = 0f;
        zombieBotSlashCombo = 0;
        zombieBotActionCounter = 0;
        assassinBotBurrowed = false;
        assassinBotBurrowTimer = 0f;
        assassinBotCombo = 0;
    }

    public void UpdateBot(
        PlayerController pc,
        GameObject remoteAvatar,
        Transform arenaRoot,
        bool localIsZombie,
        PlantType activePlant,
        ZombieType activeZombie,
        bool localBunnySliding,
        bool localBucketParrying,
        bool localDurianRolling,
        bool localChargingRose,
        float remoteImmobilizedTimer,
        float remoteAbilityLockedTimer,
        int localArenaMaxHP,
        float moonflowerBurstRadius,
        int moonflowerBurstDamage,
        float hazmatDisruptDuration,
        float bambooMortarRadius,
        int bambooMortarSplashDamage,
        HitscanAttackConfig moonflowerSolarBoltHitscan,
        HitscanAttackConfig roseThornHitscan,
        HitscanAttackConfig roseHeavyVolleyHitscan,
        HitscanAttackConfig hazmatAcidShotHitscan,
        HitscanAttackConfig hazmatSludgeBlastHitscan,
        HitscanAttackConfig bambooSlugHitscan,
        HitscanAttackConfig bambooMortarHitscan,
        ref bool remoteIsBucketParrying,
        ref bool remoteIsBunnySliding,
        Func<Vector3, Vector3, (bool hasLos, Vector3 beamEnd)> raycastLos,
        Action<HitscanAttackConfig, Vector3, Vector3, bool> dispatchVisuals,
        Action<int, float> applyDamageToLocal,
        Action<float> applyDisruptToLocal,
        Action<string> showDodgedLabel)
    {
        if (remoteAvatar == null || pc == null) return;

        if (knockbackVelocity.sqrMagnitude > 0.001f || remoteAvatar.transform.position.y > 1.001f)
        {
            knockbackVelocity.y += -9.81f * Time.deltaTime;
            Vector3 nextPos = remoteAvatar.transform.position + knockbackVelocity * Time.deltaTime;
            nextPos.x = Mathf.Clamp(nextPos.x, -20.5f, 20.5f);
            nextPos.z = Mathf.Clamp(nextPos.z, -46.5f, -5.5f);
            if (nextPos.y <= 1.0f)
            {
                nextPos.y = 1.0f;
                knockbackVelocity.y = 0f;
                knockbackVelocity.x = Mathf.Lerp(knockbackVelocity.x, 0f, Time.deltaTime * 10f);
                knockbackVelocity.z = Mathf.Lerp(knockbackVelocity.z, 0f, Time.deltaTime * 10f);
                if (new Vector2(knockbackVelocity.x, knockbackVelocity.z).sqrMagnitude < 0.01f)
                {
                    knockbackVelocity = Vector3.zero;
                }
            }
            else
            {
                knockbackVelocity.x = Mathf.Lerp(knockbackVelocity.x, 0f, Time.deltaTime * 2.4f);
                knockbackVelocity.z = Mathf.Lerp(knockbackVelocity.z, 0f, Time.deltaTime * 2.4f);
            }
            remoteAvatar.transform.position = nextPos;
        }

        if (remoteImmobilizedTimer > 0f)
        {
            roseLaserCharging = false;
            bambooMortarCharging = false;
            if (hazmatBioCharging)
            {
                hazmatBioCharging = false;
                hazmatBioChargeTimer = 0f;
                remoteAvatar.GetComponentInChildren<HazmatUnitAnimator>(true)?.SetBioCharging(false);
            }
            if (normalZombieLunging)
            {
                normalZombieLunging = false;
                remoteAvatar.GetComponentInChildren<NormalZombieUnitAnimator>(true)?.SetFeralLunging(false);
            }
            return;
        }

        strafePhase += Time.deltaTime * 1.6f;
        Vector3 toPlayer = pc.transform.position - remoteAvatar.transform.position;
        toPlayer.y = 0f;
        if (toPlayer.sqrMagnitude > 0.05f)
        {
            Quaternion lookRot = Quaternion.LookRotation(toPlayer.normalized, Vector3.up);
            remoteAvatar.transform.rotation = Quaternion.Slerp(remoteAvatar.transform.rotation, lookRot, Time.deltaTime * 8f);
        }

        if (remoteAbilityLockedTimer > 0f)
        {
            roseLaserCharging = false;
            bambooMortarCharging = false;
            if (hazmatBioCharging)
            {
                hazmatBioCharging = false;
                hazmatBioChargeTimer = 0f;
                remoteAvatar.GetComponentInChildren<HazmatUnitAnimator>(true)?.SetBioCharging(false);
            }
            if (normalZombieLunging)
            {
                normalZombieLunging = false;
                remoteAvatar.GetComponentInChildren<NormalZombieUnitAnimator>(true)?.SetFeralLunging(false);
            }
            return;
        }

        if (!localIsZombie && activeZombie == ZombieType.Hazmat && hazmatBioCharging)
        {
            hazmatBioChargeTimer -= Time.deltaTime;
            HazmatUnitAnimator hzAnim = remoteAvatar.GetComponentInChildren<HazmatUnitAnimator>(true);
            hzAnim?.SetBioCharging(true);
            if (hazmatBioChargeTimer <= 0f)
            {
                hazmatBioCharging = false;
                actionTimer = 2.35f;
                Vector3 forwardFallback = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 hStart = hzAnim != null
                    ? hzAnim.GetMuzzleWorldPosition()
                    : (remoteAvatar.transform.position + new Vector3(0f, 0.35f, 0f) + forwardFallback * 0.85f);
                Vector3 hTarget = pc.transform.position + new Vector3(0f, 0.20f, 0f);
                var (hHasLos, hBeamEnd) = raycastLos(hStart, hTarget);
                hzAnim?.TriggerBioFire();
                dispatchVisuals(hazmatSludgeBlastHitscan, hStart, hBeamEnd, hHasLos);
                ArenaVfxFactory.SpawnAcidExplosion(arenaRoot, hBeamEnd);
                if (hHasLos)
                {
                    applyDisruptToLocal(hazmatDisruptDuration);
                }
            }
            return;
        }

        if (!localIsZombie && activeZombie == ZombieType.Normal && normalZombieLunging)
        {
            normalZombieLungeTimer -= Time.deltaTime;
            NormalZombieUnitAnimator nzAnim = remoteAvatar.GetComponentInChildren<NormalZombieUnitAnimator>(true);
            nzAnim?.SetFeralLunging(true);

            float distToPlant = Vector3.Distance(pc.transform.position, remoteAvatar.transform.position);
            if (distToPlant <= 2.45f && normalZombieLungeTimer <= 0.45f)
            {
                normalZombieLunging = false;
                nzAnim?.SetFeralLunging(false);
                zombieBotSlashCombo = (zombieBotSlashCombo % 3) + 1;
                int comboStep = zombieBotSlashCombo;
                nzAnim?.TriggerSlash(comboStep);
                Vector3 slashFwd = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 slashCenter = remoteAvatar.transform.position + new Vector3(0f, 0.55f, 0f) + slashFwd * 1.15f;
                ArenaVfxFactory.SpawnSlashEffect(
                    arenaRoot,
                    slashCenter,
                    Quaternion.LookRotation(slashFwd, Vector3.up),
                    followTarget: remoteAvatar.transform,
                    localOffset: new Vector3(0f, 0.55f, 1.15f),
                    comboStep: comboStep);
                if (!localBunnySliding)
                {
                    applyDamageToLocal(24, 0f);
                }
                actionTimer = (comboStep == 3) ? 1.65f : 0.85f;
                return;
            }

            if (normalZombieLungeTimer <= 0f)
            {
                normalZombieLunging = false;
                nzAnim?.SetFeralLunging(false);
                actionTimer = 1.6f;
            }
            return;
        }

        if (localIsZombie && activePlant == PlantType.BambooCannon && bambooMortarCharging)
        {
            bambooMortarChargeTimer -= Time.deltaTime;
            if (bambooMortarChargeTimer <= 0f)
            {
                bambooMortarCharging = false;
                actionTimer = 3.1f;
                BambooCannonUnitAnimator bambooAnim = remoteAvatar.GetComponentInChildren<BambooCannonUnitAnimator>(true);
                Vector3 forwardFallback = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 bStart = bambooAnim != null
                    ? bambooAnim.GetMuzzleWorldPosition()
                    : (remoteAvatar.transform.position + new Vector3(0f, 0.55f, 0f) + forwardFallback * 0.9f);
                Vector3 bTarget = pc.transform.position + new Vector3(0f, localBunnySliding ? 0.45f : 0.1f, 0f);
                var (bHasLos, bBeamEnd) = raycastLos(bStart, bTarget);
                ArenaVfxFactory.SpawnBambooProjectile(arenaRoot, bStart, bBeamEnd, isMortar: true, blastScale: 4.4f);

                float impactDist = Vector3.Distance(bBeamEnd, pc.transform.position);
                if (impactDist <= bambooMortarRadius)
                {
                    if (!localBucketParrying)
                    {
                        Vector3 pushDir = pc.transform.position - bBeamEnd;
                        pushDir.y = 0f;
                        pushDir = pushDir.sqrMagnitude > 0.01f ? pushDir.normalized : toPlayer.normalized;
                        pc.ApplyKnockback(pushDir * 8.5f, 5.5f);
                    }
                    applyDamageToLocal(bambooMortarSplashDamage, bHasLos ? 0.8f : 0f);
                }
            }
            return;
        }

        if (localIsZombie && (activePlant == PlantType.Rose || activePlant == PlantType.Roze) && roseLaserCharging)
        {
            roseLaserChargeTimer -= Time.deltaTime;
            if (roseLaserChargeTimer <= 0f)
            {
                roseLaserCharging = false;
                actionTimer = 3.2f;
                RoseUnitAnimator roseAnim = remoteAvatar.GetComponentInChildren<RoseUnitAnimator>(true);
                Vector3 forwardFallback = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 start = roseAnim != null
                    ? roseAnim.GetLaserMuzzleWorldPosition()
                    : (remoteAvatar.transform.position + new Vector3(0f, 0.45f, 0f) + forwardFallback * 0.35f);
                Vector3 target = pc.transform.position + new Vector3(0f, localBunnySliding ? 0.45f : 0.1f, 0f);
                var (hasLos, beamEnd) = raycastLos(start, target);
                ArenaVfxFactory.SpawnRoseBigLaser(
                    arenaRoot,
                    start,
                    beamEnd,
                    hasLos && !localBunnySliding,
                    (start - beamEnd).sqrMagnitude > 0.001f ? (start - beamEnd).normalized : Vector3.back);
                dispatchVisuals(roseHeavyVolleyHitscan, start, beamEnd, hasLos && !localBunnySliding);
                if (hasLos)
                {
                    if (localBunnySliding)
                    {
                        showDodgedLabel("💨 DODGED BIG LASER WITH BUNNY SLIDE! 💨");
                    }
                    else
                    {
                        applyDamageToLocal(45, 0f);
                    }
                }
            }
            return;
        }

        actionTimer -= Time.deltaTime;
        if (actionTimer > 0f) return;

        if (localIsZombie)
        {
            if (activePlant == PlantType.Rose || activePlant == PlantType.Roze)
            {
                roseShotCounter++;
                RoseUnitAnimator roseAnim = remoteAvatar.GetComponentInChildren<RoseUnitAnimator>(true);
                if (roseShotCounter % 3 == 0)
                {
                    roseLaserCharging = true;
                    roseLaserChargeTimer = 0.42f;
                    roseAnim?.TriggerLaserAttack(0f, false);
                    return;
                }

                actionTimer = 2.3f;
                roseAnim?.TriggerNormalAttack();
                Vector3 forwardFallback = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 rightFallback = Vector3.Cross(Vector3.up, forwardFallback).normalized;
                Vector3 rStart = roseAnim != null
                    ? roseAnim.GetArmMuzzleWorldPosition()
                    : (remoteAvatar.transform.position + new Vector3(0f, 0.55f, 0f) + rightFallback * 0.25f + forwardFallback * 0.35f);
                Vector3 rTarget = pc.transform.position + new Vector3(0f, localBunnySliding ? 0.45f : 0.1f, 0f);
                var (rHasLos, rBeamEnd) = raycastLos(rStart, rTarget);
                dispatchVisuals(roseThornHitscan, rStart, rBeamEnd, rHasLos && !localBunnySliding);
                if (rHasLos)
                {
                    if (localBunnySliding)
                    {
                        showDodgedLabel("💨 DODGED SHOT WITH BUNNY SLIDE! 💨");
                    }
                    else
                    {
                        applyDamageToLocal(25, 0f);
                    }
                }
                return;
            }

            float distToZombie = Vector3.Distance(pc.transform.position, remoteAvatar.transform.position);
            if (activePlant == PlantType.Moonflower && distToZombie <= moonflowerBurstRadius)
            {
                actionTimer = 4.2f;
                Vector3 forwardFromBot = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 burstOrigin = remoteAvatar.transform.position + forwardFromBot * 0.45f;
                ArenaVfxFactory.SpawnMoonExplosion(arenaRoot, burstOrigin);
                knockbackVelocity = (-forwardFromBot * 9.8f) + (Vector3.up * 6.4f);

                if (!localBucketParrying)
                {
                    Vector3 pushZombieDir = pc.transform.position - burstOrigin;
                    pushZombieDir.y = 0f;
                    pushZombieDir = pushZombieDir.sqrMagnitude > 0.01f ? pushZombieDir.normalized : forwardFromBot;
                    pc.ApplyKnockback(pushZombieDir * 10.5f, 6.5f);
                }
                applyDamageToLocal(moonflowerBurstDamage, 0f);
                return;
            }

            if (activePlant == PlantType.BambooCannon)
            {
                bambooShotCounter++;
                BambooCannonUnitAnimator bambooAnim = remoteAvatar.GetComponentInChildren<BambooCannonUnitAnimator>(true);
                if (bambooShotCounter % 3 == 0)
                {
                    bambooMortarCharging = true;
                    bambooMortarChargeTimer = 0.42f;
                    bambooAnim?.TriggerMortarAttack(0f);
                    return;
                }

                actionTimer = 2.5f;
                bambooAnim?.TriggerSlugAttack();
                Vector3 forwardFallback = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 bStart = bambooAnim != null
                    ? bambooAnim.GetMuzzleWorldPosition()
                    : (remoteAvatar.transform.position + new Vector3(0f, 0.55f, 0f) + forwardFallback * 0.9f);
                Vector3 bTarget = pc.transform.position + new Vector3(0f, localBunnySliding ? 0.35f : 0.45f, 0f);

                float dist = Vector3.Distance(bStart, bTarget);
                float gravity = 19.0f;
                float flightTime = Mathf.Clamp(dist / 29.0f, 0.22f, 1.35f);
                Vector3 delta = bTarget - bStart;
                Vector3 launchVel = new Vector3(
                    delta.x / flightTime,
                    (delta.y + 0.5f * gravity * flightTime * flightTime) / flightTime,
                    delta.z / flightTime);

                ArenaVfxFactory.SpawnBambooSkillshot(
                    arenaRoot,
                    bStart,
                    launchVel,
                    gravity: gravity,
                    hitRadius: 0.30f,
                    maxLifetime: 2.8f,
                    blastScale: 2.4f,
                    ignoreCollider: c => c.transform == remoteAvatar.transform || c.transform.IsChildOf(remoteAvatar.transform),
                    isTargetHitbox: c => c.GetComponent<PlayerController>() != null || c.GetComponentInParent<PlayerController>() != null,
                    onImpact: (impactPos, directHit) =>
                    {
                        if (pc == null) return;
                        if (directHit)
                        {
                            if (localBunnySliding)
                            {
                                showDodgedLabel("💨 DODGED BOMB WITH BUNNY SLIDE! 💨");
                            }
                            else
                            {
                                applyDamageToLocal(36, 0f);
                            }
                            return;
                        }

                        float splashDist = Vector3.Distance(impactPos, pc.transform.position);
                        if (splashDist <= 2.25f)
                        {
                            if (localBunnySliding)
                            {
                                showDodgedLabel("💨 DODGED BOMB WITH BUNNY SLIDE! 💨");
                            }
                            else
                            {
                                applyDamageToLocal(Mathf.RoundToInt(Mathf.Lerp(22f, 12f, splashDist / 2.25f)), 0f);
                            }
                        }
                    });
                return;
            }

            if (activePlant == PlantType.FungalHive)
            {
                if (distToZombie <= 5.5f)
                {
                    actionTimer = 3.6f;
                    ArenaSfxPlayer.PlayFungalSporeCloud();
                    Vector3 cloudCenter = remoteAvatar.transform.position + new Vector3(0f, -0.95f, 0f);
                    FungalSporeCloudFx.Spawn(
                        arenaRoot,
                        cloudCenter,
                        pc.transform,
                        tickDmg =>
                        {
                            if (!localBucketParrying) applyDamageToLocal(tickDmg, 0f);
                        },
                        radius: 4.2f,
                        duration: 4.2f,
                        tickInterval: 0.75f,
                        tickDamage: 7);
                    if (distToZombie <= 4.3f && !localBucketParrying)
                    {
                        applyDamageToLocal(10, 0f);
                    }
                }
                else
                {
                    actionTimer = 0.45f;
                }
                return;
            }

            if (activePlant == PlantType.FungalAssassin)
            {
                FungalAssassinUnitAnimator faAnim = remoteAvatar.GetComponentInChildren<FungalAssassinUnitAnimator>(true);
                Vector3 fwd = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                if (assassinBotBurrowed)
                {
                    assassinBotBurrowTimer -= Time.deltaTime;
                    Vector3 dashPos = remoteAvatar.transform.position + fwd * (8.5f * Time.deltaTime);
                    dashPos.x = Mathf.Clamp(dashPos.x, -20.5f, 20.5f);
                    dashPos.z = Mathf.Clamp(dashPos.z, -46.5f, -5.5f);
                    remoteAvatar.transform.position = dashPos;
                    if (distToZombie <= 3.0f || assassinBotBurrowTimer <= 0f)
                    {
                        assassinBotBurrowed = false;
                        faAnim?.TriggerAmbushErupt();
                        ArenaSfxPlayer.PlayFungalAmbushErupt();
                        ArenaVfxFactory.SpawnMoonExplosion(arenaRoot, remoteAvatar.transform.position);
                        if (distToZombie <= 4.4f && !localBucketParrying)
                        {
                            applyDamageToLocal(28, 0.4f);
                        }
                        actionTimer = 1.25f;
                    }
                    return;
                }

                if (distToZombie > 3.6f)
                {
                    if ((zombieBotActionCounter++ % 3) == 0)
                    {
                        assassinBotBurrowed = true;
                        assassinBotBurrowTimer = 1.6f;
                        faAnim?.SetBurrowed(true);
                        ArenaSfxPlayer.PlayFungalBurrowDive();
                        return;
                    }
                    Vector3 step = fwd * (6.2f * Time.deltaTime);
                    Vector3 nextP = remoteAvatar.transform.position + step;
                    nextP.x = Mathf.Clamp(nextP.x, -20.5f, 20.5f);
                    nextP.z = Mathf.Clamp(nextP.z, -46.5f, -5.5f);
                    remoteAvatar.transform.position = nextP;
                    actionTimer = 0.12f;
                    return;
                }

                assassinBotCombo = (assassinBotCombo % 4) + 1;
                faAnim?.TriggerSlash();
                ArenaSfxPlayer.PlayFungalSlash();
                ArenaVfxFactory.SpawnSlashEffect(
                    arenaRoot,
                    remoteAvatar.transform.position + new Vector3(0f, 0.45f, 0f) + fwd * 1.15f,
                    Quaternion.LookRotation(fwd, Vector3.up),
                    followTarget: remoteAvatar.transform,
                    localOffset: new Vector3(0f, 0.45f, 1.15f),
                    comboStep: Mathf.Min(3, assassinBotCombo),
                    lifetimeScale: 0.65f);
                if (!localBunnySliding && distToZombie <= 3.4f)
                {
                    applyDamageToLocal(assassinBotCombo >= 3 ? 22 : 16, 0f);
                }
                actionTimer = assassinBotCombo == 4 ? 1.1f : 0.44f;
                return;
            }

            int dmg = (activePlant == PlantType.Moonflower) ? 18 : ((activePlant == PlantType.Durian) ? 35 : 25);
            actionTimer = (activePlant == PlantType.Moonflower) ? 2.4f : 2.3f;

            Vector3 start = remoteAvatar.transform.position + new Vector3(0f, 0.6f, 0f);
            Vector3 target = pc.transform.position + new Vector3(0f, localBunnySliding ? 0.45f : 0.1f, 0f);

            var (hasLos, beamEnd) = raycastLos(start, target);
            if (activePlant == PlantType.Moonflower)
            {
                ArenaSfxPlayer.PlayMoonflowerLaser();
            }
            HitscanAttackConfig botConfig = (activePlant == PlantType.Moonflower) ? moonflowerSolarBoltHitscan : roseThornHitscan;
            dispatchVisuals(botConfig, start, beamEnd, hasLos && !localBunnySliding);

            if (hasLos)
            {
                if (localBunnySliding)
                {
                    showDodgedLabel("💨 DODGED SHOT WITH BUNNY SLIDE! 💨");
                }
                else
                {
                    applyDamageToLocal(dmg, 0f);
                }
            }
        }
        else
        {
            zombieBotActionCounter++;
            Vector3 jumpDir = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
            float distToPlant = Vector3.Distance(pc.transform.position, remoteAvatar.transform.position);

            if (activeZombie == ZombieType.Buckethead)
            {
                BucketheadUnitAnimator bhAnim = remoteAvatar.GetComponentInChildren<BucketheadUnitAnimator>(true);
                if (remoteIsBucketParrying)
                {
                    remoteIsBucketParrying = false;
                    actionTimer = 1.4f;
                }
                else if (distToPlant <= 3.7f && (zombieBotActionCounter % 3 != 0))
                {
                    zombieBotSlashCombo = (zombieBotSlashCombo % 3) + 1;
                    int comboStep = zombieBotSlashCombo;
                    bhAnim?.TriggerSlash(comboStep);
                    Vector3 slashCenter = remoteAvatar.transform.position + new Vector3(0f, 0.55f, 0f) + jumpDir * 1.15f;
                    ArenaVfxFactory.SpawnSlashEffect(
                        arenaRoot,
                        slashCenter,
                        Quaternion.LookRotation(jumpDir, Vector3.up),
                        followTarget: remoteAvatar.transform,
                        localOffset: new Vector3(0f, 0.55f, 1.15f),
                        comboStep: comboStep);
                    if (distToPlant <= 3.3f && !localBunnySliding)
                    {
                        applyDamageToLocal(comboStep == 3 ? 28 : 20, 0f);
                    }
                    actionTimer = (comboStep == 3) ? 1.85f : 0.85f;
                }
                else
                {
                    remoteIsBucketParrying = true;
                    actionTimer = 2.5f;
                }
            }
            else if (activeZombie == ZombieType.Bunny)
            {
                BunnyUnitAnimator bzAnim = remoteAvatar.GetComponentInChildren<BunnyUnitAnimator>(true);
                if (!remoteIsBunnySliding && distToPlant <= 3.7f && (zombieBotActionCounter % 4 != 0))
                {
                    zombieBotSlashCombo = (zombieBotSlashCombo % 3) + 1;
                    int comboStep = zombieBotSlashCombo;
                    bzAnim?.TriggerSlash(comboStep);
                    Vector3 slashCenter = remoteAvatar.transform.position + new Vector3(0f, 0.55f, 0f) + jumpDir * 1.15f;
                    ArenaVfxFactory.SpawnSlashEffect(
                        arenaRoot,
                        slashCenter,
                        Quaternion.LookRotation(jumpDir, Vector3.up),
                        followTarget: remoteAvatar.transform,
                        localOffset: new Vector3(0f, 0.55f, 1.15f),
                        comboStep: comboStep,
                        lifetimeScale: 0.62f);
                    if (distToPlant <= 3.3f && !localBunnySliding)
                    {
                        applyDamageToLocal(comboStep == 3 ? 24 : 16, 0f);
                    }
                    actionTimer = (comboStep == 3) ? 1.15f : 0.48f;
                }
                else
                {
                    remoteIsBunnySliding = !remoteIsBunnySliding;
                    actionTimer = remoteIsBunnySliding ? 0.9f : 1.8f;
                }
            }
            else if (activeZombie == ZombieType.Hazmat)
            {
                zombieBotActionCounter++;
                HazmatUnitAnimator hzAnim = remoteAvatar.GetComponentInChildren<HazmatUnitAnimator>(true);
                bool shouldDisrupt = localDurianRolling || localChargingRose || (zombieBotActionCounter % 3 == 0);
                if (shouldDisrupt)
                {
                    hazmatBioCharging = true;
                    hazmatBioChargeTimer = 0.55f;
                    hzAnim?.SetBioCharging(true);
                    return;
                }

                actionTimer = 2.1f;
                hzAnim?.TriggerAcidShot();
                Vector3 forwardFallback = toPlayer.sqrMagnitude > 0.01f ? toPlayer.normalized : remoteAvatar.transform.forward;
                Vector3 hStart = hzAnim != null
                    ? hzAnim.GetMuzzleWorldPosition()
                    : (remoteAvatar.transform.position + new Vector3(0f, 0.35f, 0f) + forwardFallback * 0.85f);
                Vector3 hTarget = pc.transform.position + new Vector3(0f, 0.35f, 0f);

                float dist = Vector3.Distance(hStart, hTarget);
                float gravity = 19.0f;
                float flightTime = Mathf.Clamp(dist / 29.0f, 0.22f, 1.35f);
                Vector3 delta = hTarget - hStart;
                Vector3 launchVel = new Vector3(
                    delta.x / flightTime,
                    (delta.y + 0.5f * gravity * flightTime * flightTime) / flightTime,
                    delta.z / flightTime);

                ArenaVfxFactory.SpawnHazmatAcidSkillshot(
                    arenaRoot,
                    hStart,
                    launchVel,
                    gravity: gravity,
                    hitRadius: 0.26f,
                    maxLifetime: 3.0f,
                    ignoreCollider: c => remoteAvatar != null && (c.transform == remoteAvatar.transform || c.transform.IsChildOf(remoteAvatar.transform)),
                    isTargetHitbox: c => c.GetComponent<PlayerController>() != null || c.GetComponentInParent<PlayerController>() != null,
                    onImpact: (impactPos, directHit) =>
                    {
                        if (pc == null) return;
                        int dmg2 = 20 + Mathf.RoundToInt(localArenaMaxHP * 0.04f);
                        if (directHit)
                        {
                            applyDamageToLocal(dmg2, 0f);
                            return;
                        }
                        float splashDist = Vector3.Distance(impactPos, pc.transform.position);
                        if (splashDist <= 1.50f)
                        {
                            applyDamageToLocal(Mathf.Max(8, Mathf.RoundToInt(dmg2 * 0.5f)), 0f);
                        }
                    });
            }
            else
            {
                NormalZombieUnitAnimator nzAnim = remoteAvatar.GetComponentInChildren<NormalZombieUnitAnimator>(true);
                if (distToPlant <= 3.7f)
                {
                    zombieBotSlashCombo = (zombieBotSlashCombo % 3) + 1;
                    int comboStep = zombieBotSlashCombo;
                    nzAnim?.TriggerSlash(comboStep);
                    Vector3 slashCenter = remoteAvatar.transform.position + new Vector3(0f, 0.55f, 0f) + jumpDir * 1.15f;
                    ArenaVfxFactory.SpawnSlashEffect(
                        arenaRoot,
                        slashCenter,
                        Quaternion.LookRotation(jumpDir, Vector3.up),
                        followTarget: remoteAvatar.transform,
                        localOffset: new Vector3(0f, 0.55f, 1.15f),
                        comboStep: comboStep);
                    if (distToPlant <= 3.3f && !localBunnySliding)
                    {
                        applyDamageToLocal(comboStep == 3 ? 26 : 18, 0f);
                    }
                    actionTimer = (comboStep == 3) ? 1.65f : 0.72f;
                }
                else
                {
                    normalZombieLunging = true;
                    normalZombieLungeTimer = 0.62f;
                    knockbackVelocity = (jumpDir * 9.5f) + (Vector3.up * 4.0f);
                    nzAnim?.SetFeralLunging(true);
                    ArenaSfxPlayer.PlayZombieFlyLunge();
                }
            }
        }
    }
}
