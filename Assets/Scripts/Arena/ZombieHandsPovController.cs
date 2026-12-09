using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Controls always-visible left and right first-person Zombie clawed hands in the 3D Arena:
/// variant-specific sleeve/cuff tinting, idle/walk sway, feral lunge pounce pose,
/// and 3-hit melee combo animation (1: Right Claw, 2: Left Claw, 3: Both Top-Down).
/// </summary>
public sealed class ZombieHandsPovController : MonoBehaviour
{
    private static readonly Vector3 LeftRestPos = new Vector3(-0.39f, -0.27f, 0.52f);
    private static readonly Vector3 LeftRestEuler = new Vector3(8f, 14f, -10f);
    private static readonly Vector3 RightRestPos = new Vector3(0.39f, -0.27f, 0.52f);
    private static readonly Vector3 RightRestEuler = new Vector3(8f, -14f, 10f);

    [SerializeField] public Transform leftHandPivot;
    [SerializeField] public Transform rightHandPivot;

    private readonly List<Material> runtimeVariantMaterials = new List<Material>();
    private int activeComboStep = 0;
    private float comboElapsed = 0f;
    private float comboDuration = 0.28f;
    private bool isLunging = false;
    private float lungeBlend = 0f;
    private Vector3 lastWorldPos;
    private bool hasLastPos;
    private float walkAmount = 0f;
    private float swingSpeedMultiplier = 1f;
    private float bobPhase = 0f;
    private Transform boundCamera;

    public void BindCamera(Transform cameraTransform)
    {
        boundCamera = cameraTransform;
        if (boundCamera != null)
        {
            transform.SetPositionAndRotation(boundCamera.position, boundCamera.rotation);
        }
    }

    private void Awake()
    {
        ResolvePivots();
    }

    private void OnDestroy()
    {
        for (int i = 0; i < runtimeVariantMaterials.Count; i++)
        {
            if (runtimeVariantMaterials[i] != null)
            {
                Destroy(runtimeVariantMaterials[i]);
            }
        }
        runtimeVariantMaterials.Clear();
    }

    public void ConfigureVariant(ZombieType zType)
    {
        ResolvePivots();

        Color sleeveColor;
        Color cuffColor;
        if (zType == ZombieType.Buckethead)
        {
            sleeveColor = new Color(0.28f, 0.21f, 0.17f);
            cuffColor = new Color(0.20f, 0.14f, 0.11f);
            swingSpeedMultiplier = 0.90f;
        }
        else if (zType == ZombieType.Bunny)
        {
            sleeveColor = new Color(0.14f, 0.74f, 0.78f);
            cuffColor = new Color(0.98f, 0.38f, 0.56f);
            swingSpeedMultiplier = 1.60f;
        }
        else
        {
            sleeveColor = new Color(0.42f, 0.16f, 0.58f);
            cuffColor = new Color(0.35f, 0.12f, 0.50f);
            swingSpeedMultiplier = 1.0f;
        }

        ApplyHandVariantMaterial(leftHandPivot, sleeveColor, cuffColor);
        ApplyHandVariantMaterial(rightHandPivot, sleeveColor, cuffColor);
    }

    public void SetLunging(bool active)
    {
        isLunging = active;
    }

    public void TriggerSlash(int comboStep)
    {
        ResolvePivots();
        activeComboStep = Mathf.Clamp(comboStep, 1, 3);
        comboElapsed = 0f;
        float baseDur = (activeComboStep == 3) ? 0.38f : 0.26f;
        comboDuration = baseDur / Mathf.Max(0.5f, swingSpeedMultiplier);
    }

    private void LateUpdate()
    {
        ResolvePivots();
        if (leftHandPivot == null || rightHandPivot == null) return;

        if (boundCamera != null)
        {
            transform.SetPositionAndRotation(boundCamera.position, boundCamera.rotation);
        }

        float dt = Mathf.Min(Time.deltaTime, 0.05f);
        if (hasLastPos && dt > 0.0001f)
        {
            float spd = new Vector2(transform.position.x - lastWorldPos.x, transform.position.z - lastWorldPos.z).magnitude / dt;
            float targetWalk = Mathf.Clamp01(spd / 7.5f);
            walkAmount = Mathf.Lerp(walkAmount, targetWalk, 1f - Mathf.Exp(-7f * dt));
        }
        lastWorldPos = transform.position;
        hasLastPos = true;

        lungeBlend = Mathf.MoveTowards(lungeBlend, isLunging ? 1f : 0f, dt * 10f);

        float bobRate = Mathf.Lerp(2.2f, 6.2f, walkAmount);
        bobPhase = Mathf.Repeat(bobPhase + dt * bobRate, Mathf.PI * 2f);
        float bobAmp = Mathf.Lerp(0.006f, 0.015f, walkAmount) * (1f - lungeBlend * 0.7f);
        float swayY = Mathf.Sin(bobPhase) * bobAmp;
        float swayX = Mathf.Cos(bobPhase * 0.5f) * bobAmp * 0.55f;

        Vector3 lPos = LeftRestPos + new Vector3(swayX, swayY, 0f);
        Vector3 lEuler = LeftRestEuler + new Vector3(swayY * 90f, 0f, 0f);
        Vector3 rPos = RightRestPos + new Vector3(-swayX, -swayY * 0.8f, 0f);
        Vector3 rEuler = RightRestEuler + new Vector3(-swayY * 90f, 0f, 0f);

        if (lungeBlend > 0.001f)
        {
            lPos = Vector3.Lerp(lPos, new Vector3(-0.24f, -0.14f, 0.72f), lungeBlend);
            lEuler = Vector3.Lerp(lEuler, new Vector3(-12f, 22f, -20f), lungeBlend);
            rPos = Vector3.Lerp(rPos, new Vector3(0.24f, -0.14f, 0.72f), lungeBlend);
            rEuler = Vector3.Lerp(rEuler, new Vector3(-12f, -22f, 20f), lungeBlend);
        }

        if (activeComboStep > 0)
        {
            comboElapsed += dt;
            float t = Mathf.Clamp01(comboElapsed / Mathf.Max(0.01f, comboDuration));
            if (activeComboStep == 1)
            {
                ComputeSingleHandArc(t, sideSign: 1f, ref rPos, ref rEuler);
            }
            else if (activeComboStep == 2)
            {
                ComputeSingleHandArc(t, sideSign: -1f, ref lPos, ref lEuler);
            }
            else
            {
                ComputeBothTopDownArc(t, ref lPos, ref lEuler, ref rPos, ref rEuler);
            }

            if (comboElapsed >= comboDuration)
            {
                activeComboStep = 0;
            }
        }

        leftHandPivot.localPosition = lPos;
        leftHandPivot.localRotation = Quaternion.Euler(lEuler);
        rightHandPivot.localPosition = rPos;
        rightHandPivot.localRotation = Quaternion.Euler(rEuler);
    }

    private static void ComputeSingleHandArc(float t, float sideSign, ref Vector3 pos, ref Vector3 euler)
    {
        // sideSign: +1 = Right hand slashing R->L, -1 = Left hand slashing L->R
        Vector3 restPos = pos;
        Vector3 restEuler = euler;
        Vector3 windPos = new Vector3(sideSign * 0.56f, -0.08f, 0.44f);
        Vector3 windEuler = new Vector3(-18f, -sideSign * 34f, -sideSign * 38f);
        Vector3 slashPos = new Vector3(-sideSign * 0.16f, -0.26f, 0.76f);
        Vector3 slashEuler = new Vector3(24f, sideSign * 64f, sideSign * 42f);

        if (t < 0.25f)
        {
            float p = SmoothStep(t / 0.25f);
            pos = Vector3.Lerp(restPos, windPos, p);
            euler = Vector3.Lerp(restEuler, windEuler, p);
        }
        else if (t < 0.58f)
        {
            float p = SmoothStep((t - 0.25f) / 0.33f);
            pos = Vector3.Lerp(windPos, slashPos, p);
            euler = Vector3.Lerp(windEuler, slashEuler, p);
        }
        else
        {
            float p = SmoothStep((t - 0.58f) / 0.42f);
            pos = Vector3.Lerp(slashPos, restPos, p);
            euler = Vector3.Lerp(slashEuler, restEuler, p);
        }
    }

    private static void ComputeBothTopDownArc(float t, ref Vector3 lPos, ref Vector3 lEuler, ref Vector3 rPos, ref Vector3 rEuler)
    {
        Vector3 lRestPos = lPos;
        Vector3 lRestEuler = lEuler;
        Vector3 rRestPos = rPos;
        Vector3 rRestEuler = rEuler;

        Vector3 lHighPos = new Vector3(-0.26f, 0.14f, 0.52f);
        Vector3 rHighPos = new Vector3(0.26f, 0.14f, 0.52f);
        Vector3 lHighEuler = new Vector3(-54f, 10f, 16f);
        Vector3 rHighEuler = new Vector3(-54f, -10f, -16f);

        Vector3 lSlamPos = new Vector3(-0.18f, -0.44f, 0.76f);
        Vector3 rSlamPos = new Vector3(0.18f, -0.44f, 0.76f);
        Vector3 lSlamEuler = new Vector3(56f, 16f, -12f);
        Vector3 rSlamEuler = new Vector3(56f, -16f, 12f);

        if (t < 0.34f)
        {
            float p = SmoothStep(t / 0.34f);
            lPos = Vector3.Lerp(lRestPos, lHighPos, p);
            rPos = Vector3.Lerp(rRestPos, rHighPos, p);
            lEuler = Vector3.Lerp(lRestEuler, lHighEuler, p);
            rEuler = Vector3.Lerp(rRestEuler, rHighEuler, p);
        }
        else if (t < 0.64f)
        {
            float p = SmoothStep((t - 0.34f) / 0.30f);
            lPos = Vector3.Lerp(lHighPos, lSlamPos, p);
            rPos = Vector3.Lerp(rHighPos, rSlamPos, p);
            lEuler = Vector3.Lerp(lHighEuler, lSlamEuler, p);
            rEuler = Vector3.Lerp(rHighEuler, rSlamEuler, p);
        }
        else
        {
            float p = SmoothStep((t - 0.64f) / 0.36f);
            lPos = Vector3.Lerp(lSlamPos, lRestPos, p);
            rPos = Vector3.Lerp(rSlamPos, rRestPos, p);
            lEuler = Vector3.Lerp(lSlamEuler, lRestEuler, p);
            rEuler = Vector3.Lerp(rSlamEuler, rRestEuler, p);
        }
    }

    private static float SmoothStep(float x)
    {
        x = Mathf.Clamp01(x);
        return x * x * (3f - 2f * x);
    }

    private void ApplyHandVariantMaterial(Transform pivot, Color sleeveColor, Color cuffColor)
    {
        if (pivot == null) return;
        foreach (Renderer r in pivot.GetComponentsInChildren<Renderer>(true))
        {
            if (r.name.Contains("Sleeve"))
            {
                Material m = new Material(r.sharedMaterial);
                m.color = sleeveColor;
                if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", sleeveColor);
                if (m.HasProperty("_BaseMap")) m.SetTexture("_BaseMap", null);
                r.sharedMaterial = m;
                runtimeVariantMaterials.Add(m);
            }
            else if (r.name.Contains("Cuff"))
            {
                Material m = new Material(r.sharedMaterial);
                m.color = cuffColor;
                if (m.HasProperty("_BaseColor")) m.SetColor("_BaseColor", cuffColor);
                r.sharedMaterial = m;
                runtimeVariantMaterials.Add(m);
            }
        }
    }

    private void ResolvePivots()
    {
        if (leftHandPivot == null) leftHandPivot = transform.Find("LeftHandPivot");
        if (rightHandPivot == null) rightHandPivot = transform.Find("RightHandPivot");
    }
}
