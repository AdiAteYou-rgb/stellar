using UnityEngine;

/// <summary>
/// Tracks percentage-based low-HP vignette severity, hit flashes, and heartbeat SFX playback
/// during 3D Arena combat.
/// </summary>
public class ArenaLowHealthEffect
{
    public float VignetteSeverity { get; private set; }
    public float HeartbeatPulse { get; private set; }
    public float DamageFlash { get; private set; }

    private AudioSource audioSource;
    private AudioClip cachedDefaultClip;
    private float heartbeatTimer = 0.08f;

    public void Update(
        Transform audioHost,
        bool isActive,
        float hpPercent,
        float dt,
        float vignetteStartPct,
        float sfxStartPct,
        float maxVolume,
        AudioClip clipOverride)
    {
        float safeDt = Mathf.Max(0f, dt);
        HeartbeatPulse = Mathf.MoveTowards(HeartbeatPulse, 0f, safeDt / 0.36f);
        DamageFlash = Mathf.MoveTowards(DamageFlash, 0f, safeDt / 0.45f);

        if (!isActive || hpPercent <= 0f)
        {
            VignetteSeverity = Mathf.MoveTowards(VignetteSeverity, 0f, safeDt * 3.5f);
            heartbeatTimer = 0.08f;
            StopAudio();
            return;
        }

        float clampedHp = Mathf.Clamp01(hpPercent);
        float vigStart = Mathf.Clamp(vignetteStartPct, 0.05f, 0.95f);
        float targetVig = Mathf.Clamp01((vigStart - clampedHp) / vigStart);
        VignetteSeverity = Mathf.Lerp(VignetteSeverity, targetVig, 1f - Mathf.Exp(-7f * safeDt));

        float sfxStart = Mathf.Clamp(sfxStartPct, 0.05f, 0.95f);
        float sfxSev = Mathf.Clamp01((sfxStart - clampedHp) / sfxStart);

        if (sfxSev > 0.001f)
        {
            float interval = Mathf.Lerp(1.15f, 0.50f, sfxSev);
            heartbeatTimer = Mathf.Min(heartbeatTimer, interval);
            heartbeatTimer -= safeDt;

            if (heartbeatTimer <= 0f)
            {
                heartbeatTimer = interval;
                HeartbeatPulse = Mathf.Lerp(0.45f, 1.0f, sfxSev);
                PlayHeartbeatBeat(audioHost, sfxSev, maxVolume, clipOverride);
            }
        }
        else
        {
            heartbeatTimer = 0.08f;
        }
    }

    public void TriggerDamageHit(float damagePercentOfMaxHp)
    {
        float intensity = Mathf.Lerp(0.28f, 0.70f, Mathf.Clamp01(damagePercentOfMaxHp * 2.5f));
        DamageFlash = Mathf.Clamp01(Mathf.Max(DamageFlash, intensity));
    }

    public void StopAudio()
    {
        if (audioSource != null && audioSource.isPlaying)
        {
            audioSource.Stop();
        }
    }

    public void Reset()
    {
        VignetteSeverity = 0f;
        HeartbeatPulse = 0f;
        DamageFlash = 0f;
        heartbeatTimer = 0.08f;
        StopAudio();
    }

    private void PlayHeartbeatBeat(Transform audioHost, float sfxSeverity, float maxVolume, AudioClip clipOverride)
    {
        if (audioHost == null || maxVolume <= 0.001f) return;

        EnsureAudioSource(audioHost);
        AudioClip clip = clipOverride != null ? clipOverride : EnsureDefaultClip();
        if (audioSource == null || clip == null) return;

        audioSource.clip = clip;
        audioSource.volume = Mathf.Clamp01(maxVolume) * Mathf.Lerp(0.22f, 1.0f, Mathf.Pow(sfxSeverity, 0.85f));
        audioSource.pitch = Mathf.Lerp(0.96f, 1.12f, sfxSeverity);
        audioSource.Play();
    }

    private void EnsureAudioSource(Transform audioHost)
    {
        if (audioSource != null || audioHost == null) return;

        Transform existing = audioHost.Find("ArenaLowHpAudioSource");
        GameObject audioObj = existing != null ? existing.gameObject : new GameObject("ArenaLowHpAudioSource");
        if (existing == null)
        {
            audioObj.transform.SetParent(audioHost, false);
        }

        audioSource = audioObj.GetComponent<AudioSource>();
        if (audioSource == null)
        {
            audioSource = audioObj.AddComponent<AudioSource>();
        }

        audioSource.playOnAwake = false;
        audioSource.loop = false;
        audioSource.spatialBlend = 0f;
        audioSource.priority = 32;
    }

    private AudioClip EnsureDefaultClip()
    {
        if (cachedDefaultClip != null) return cachedDefaultClip;

        cachedDefaultClip = Resources.Load<AudioClip>("Audio/LowHpHeartbeat");
        if (cachedDefaultClip != null) return cachedDefaultClip;

        // Procedural fallback in case LowHpHeartbeat.wav has not been imported yet
        const int sampleRate = 44100;
        const float duration = 0.48f;
        int sampleCount = Mathf.RoundToInt(sampleRate * duration);
        float[] samples = new float[sampleCount];

        for (int i = 0; i < sampleCount; i++)
        {
            float t = i / (float)sampleRate;
            float lub = EvalProceduralThump(t, 0.0f, 0.18f, 76f, 40f, 23f);
            float dub = 0.68f * EvalProceduralThump(t, 0.185f, 0.195f, 92f, 50f, 28f);
            samples[i] = Mathf.Clamp((lub + dub) * 0.85f, -1f, 1f);
        }

        cachedDefaultClip = AudioClip.Create("LowHpHeartbeatFallback", sampleCount, 1, sampleRate, false);
        cachedDefaultClip.SetData(samples, 0);
        return cachedDefaultClip;
    }

    private static float EvalProceduralThump(float t, float start, float dur, float fStart, float fEnd, float decayRate)
    {
        float rel = t - start;
        if (rel < 0f || rel > dur) return 0f;

        float attack = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(rel / 0.008f));
        float decay = Mathf.Exp(-decayRate * rel);
        float u = rel / dur;
        float freq = Mathf.Lerp(fStart, fEnd, 0.5f * u);
        return Mathf.Sin(2f * Mathf.PI * freq * rel) * attack * decay;
    }
}
