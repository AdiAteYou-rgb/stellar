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

    private static void EnsureClipsLoaded()
    {
        if (clipsLoaded) return;
        clipsLoaded = true;
        zombieFlyLungeClip = Resources.Load<AudioClip>("Audio/Sfx_ZombieFlyLunge");
        moonflowerLaserClip = Resources.Load<AudioClip>("Audio/Sfx_MoonflowerLaser");
        explosionSmallClip = Resources.Load<AudioClip>("Audio/Sfx_ExplosionSmall");
        explosionBigClip = Resources.Load<AudioClip>("Audio/Sfx_ExplosionBig");
        bambooReloadClip = Resources.Load<AudioClip>("Audio/Sfx_BambooReload");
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
