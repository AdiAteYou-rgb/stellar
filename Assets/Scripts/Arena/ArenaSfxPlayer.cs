using UnityEngine;

/// <summary>
/// Centralized runtime SFX player for 3D Arena abilities and explosions.
/// Loads synthesized WAV clips from Resources/Audio cleanly once and plays
/// non-clipping overlapped one-shots on a dedicated AudioSource.
/// </summary>
public static class ArenaSfxPlayer
{
    private static AudioSource cachedSource;
    private static AudioClip zombieFlyLungeClip;
    private static AudioClip moonflowerLaserClip;
    private static AudioClip explosionSmallClip;
    private static AudioClip explosionBigClip;
    private static AudioClip bambooReloadClip;
    private static AudioClip fungalTargetLockClip;
    private static AudioClip fungalBurrowLaunchClip;
    private static AudioClip fungalTravelRumbleClip;
    private static AudioClip fungalSlashClip;
    private static AudioClip fungalSlashHeavyClip;
    private static AudioClip fungalBurrowDiveClip;
    private static AudioClip fungalAmbushEruptClip;
    private static AudioClip fungalSporeCloudClip;
    private static AudioClip fungalMotherSwitchClip;
    private static bool clipsLoaded;

    public static void PlayZombieFlyLunge(float volumeScale = 1f)
    {
        PlayClip(ref zombieFlyLungeClip, "Audio/Sfx_ZombieFlyLunge", 0.78f * volumeScale, 0.95f, 1.06f);
    }

    public static void PlayMoonflowerLaser(float volumeScale = 1f)
    {
        PlayClip(ref moonflowerLaserClip, "Audio/Sfx_MoonflowerLaser", 0.62f * volumeScale, 0.94f, 1.07f);
    }

    public static void PlaySmallExplosion(float volumeScale = 1f)
    {
        PlayClip(ref explosionSmallClip, "Audio/Sfx_ExplosionSmall", 0.78f * volumeScale, 0.93f, 1.08f);
    }

    public static void PlayBigExplosion(float volumeScale = 1f)
    {
        PlayClip(ref explosionBigClip, "Audio/Sfx_ExplosionBig", 0.90f * volumeScale, 0.92f, 1.04f);
    }

    public static void PlayBambooReload(float volumeScale = 1f)
    {
        PlayClip(ref bambooReloadClip, "Audio/Sfx_BambooReload", 0.72f * volumeScale, 0.97f, 1.03f);
    }

    public static void PlayFungalTargetLock(float volumeScale = 1f)
    {
        PlayClip(ref fungalTargetLockClip, "Audio/Sfx_FungalTargetLock", 0.72f * volumeScale, 0.96f, 1.04f);
    }

    public static void PlayFungalBurrowLaunch(float volumeScale = 1f)
    {
        PlayClip(ref fungalBurrowLaunchClip, "Audio/Sfx_FungalBurrowLaunch", 0.84f * volumeScale, 0.94f, 1.05f);
    }

    public static void PlayFungalTravelRumble(float volumeScale = 1f)
    {
        PlayClip(ref fungalTravelRumbleClip, "Audio/Sfx_FungalTravelRumble", 0.60f * volumeScale, 0.93f, 1.07f);
    }

    public static void PlayFungalSlash(float volumeScale = 1f)
    {
        PlayClip(ref fungalSlashClip, "Audio/Sfx_FungalSlash", 0.78f * volumeScale, 0.92f, 1.10f);
    }

    public static void PlayFungalSlashHeavy(float volumeScale = 1f)
    {
        PlayClip(ref fungalSlashHeavyClip, "Audio/Sfx_FungalSlashHeavy", 0.88f * volumeScale, 0.93f, 1.04f);
    }

    public static void PlayFungalBurrowDive(float volumeScale = 1f)
    {
        PlayClip(ref fungalBurrowDiveClip, "Audio/Sfx_FungalBurrowDive", 0.80f * volumeScale, 0.95f, 1.05f);
    }

    public static void PlayFungalAmbushErupt(float volumeScale = 1f)
    {
        PlayClip(ref fungalAmbushEruptClip, "Audio/Sfx_FungalAmbushErupt", 0.92f * volumeScale, 0.94f, 1.05f);
    }

    public static void PlayFungalSporeCloud(float volumeScale = 1f)
    {
        PlayClip(ref fungalSporeCloudClip, "Audio/Sfx_FungalSporeCloud", 0.74f * volumeScale, 0.95f, 1.05f);
    }

    public static void PlayFungalMotherSwitch(float volumeScale = 1f)
    {
        PlayClip(ref fungalMotherSwitchClip, "Audio/Sfx_FungalMotherSwitch", 0.78f * volumeScale, 0.97f, 1.03f);
    }

    private static void EnsureClipsLoaded()
    {
        if (clipsLoaded) return;
        clipsLoaded = true;
        zombieFlyLungeClip = Resources.Load<AudioClip>("Audio/Sfx_ZombieFlyLunge");
        moonflowerLaserClip = Resources.Load<AudioClip>("Audio/Sfx_MoonflowerLaser");
        explosionSmallClip = Resources.Load<AudioClip>("Audio/Sfx_ExplosionSmall");
        explosionBigClip = Resources.Load<AudioClip>("Audio/Sfx_ExplosionBig");
        bambooReloadClip = Resources.Load<AudioClip>("Audio/Sfx_BambooReload");
        fungalTargetLockClip = Resources.Load<AudioClip>("Audio/Sfx_FungalTargetLock");
        fungalBurrowLaunchClip = Resources.Load<AudioClip>("Audio/Sfx_FungalBurrowLaunch");
        fungalTravelRumbleClip = Resources.Load<AudioClip>("Audio/Sfx_FungalTravelRumble");
        fungalSlashClip = Resources.Load<AudioClip>("Audio/Sfx_FungalSlash");
        fungalSlashHeavyClip = Resources.Load<AudioClip>("Audio/Sfx_FungalSlashHeavy");
        fungalBurrowDiveClip = Resources.Load<AudioClip>("Audio/Sfx_FungalBurrowDive");
        fungalAmbushEruptClip = Resources.Load<AudioClip>("Audio/Sfx_FungalAmbushErupt");
        fungalSporeCloudClip = Resources.Load<AudioClip>("Audio/Sfx_FungalSporeCloud");
        fungalMotherSwitchClip = Resources.Load<AudioClip>("Audio/Sfx_FungalMotherSwitch");
    }

    private static void PlayClip(ref AudioClip clip, string resourcePath, float volume, float minPitch, float maxPitch)
    {
        if (!Application.isPlaying) return;

        EnsureClipsLoaded();
        if (clip == null)
        {
            clip = Resources.Load<AudioClip>(resourcePath);
        }
        if (clip == null) return;

        AudioSource src = EnsureSource();
        if (src == null) return;

        src.pitch = Random.Range(minPitch, maxPitch);
        src.PlayOneShot(clip, Mathf.Clamp01(volume));
    }

    private static AudioSource EnsureSource()
    {
        if (cachedSource != null) return cachedSource;

        GameObject host = GameObject.Find("ArenaSfxHost");
        if (host == null)
        {
            host = new GameObject("ArenaSfxHost");
            Object.DontDestroyOnLoad(host);
        }

        cachedSource = host.GetComponent<AudioSource>();
        if (cachedSource == null)
        {
            cachedSource = host.AddComponent<AudioSource>();
        }

        cachedSource.playOnAwake = false;
        cachedSource.loop = false;
        cachedSource.spatialBlend = 0f;
        cachedSource.priority = 64;
        return cachedSource;
    }
}
