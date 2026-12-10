using UnityEngine;

/// <summary>
/// Always-visible first-person left & right Shadowcap Assassin vine-wrapped hands + glowing
/// cyan spore-sickle mantis blades in the 3D Arena FOV.
/// Supports a 4-hit combo (1: Left slash, 2: Right slash, 3 & 4: Top-Down dual overhead slashes),
/// stealth burrow hide tuck, and explosive ambush eruption lunge.
/// </summary>
public sealed class FungalAssassinHandsPovController : MonoBehaviour
{
    private static readonly Vector3 LeftRestPos = new Vector3(-0.32f, -0.19f, 0.48f);
    private static readonly Vector3 LeftRestEuler = Vector3.zero;
    private static readonly Vector3 RightRestPos = new Vector3(0.32f, -0.19f, 0.48f);
    private static readonly Vector3 RightRestEuler = Vector3.zero;

    [SerializeField] public Transform leftHandPivot;
    [SerializeField] public Transform rightHandPivot;
    private Transform boundCamera;

    private int activeComboStep = 0; // 1=Left, 2=Right, 3=TopDown1, 4=TopDown2, 5=AmbushBurst
    private float comboElapsed = 0f;
    private float comboDuration = 0.28f;
    private bool isBurrowed = false;
    private float burrowBlend = 0f;
    private Vector3 lastWorldPos;
    private bool hasLastPos;
    private float walkAmount = 0f;
    private float bobPhase = 0f;

    public static GameObject CreateVisual(Transform parent)
    {
        GameObject prefab = Resources.Load<GameObject>("Prefabs/Arena3D/Arena3D_FungalAssassinHands_POV");
        if (prefab != null)
        {
            GameObject instance = Instantiate(prefab, parent, false);
            instance.name = "LocalFungalAssassinHandsPOV";
            return instance;
        }

        GameObject root = new GameObject("LocalFungalAssassinHandsPOV");
        if (parent != null) root.transform.SetParent(parent, false);
        FungalAssassinHandsPovController ctrl = root.AddComponent<FungalAssassinHandsPovController>();
        ctrl.BuildHandsGeometry();
        return root;
    }

    private void Awake()
    {
        ResolvePivots();
    }

    private void ResolvePivots()
    {
        if (leftHandPivot == null) leftHandPivot = transform.Find("FA_LeftHandPivot");
        if (rightHandPivot == null) rightHandPivot = transform.Find("FA_RightHandPivot");
    }

    public void BindCamera(Transform cameraTransform)
    {
        boundCamera = cameraTransform;
        if (boundCamera != null)
        {
            transform.SetPositionAndRotation(boundCamera.position, boundCamera.rotation);
        }
    }

    public void SetBurrowed(bool burrowed)
    {
        isBurrowed = burrowed;
    }

    public void TriggerSlash(int comboStep)
    {
        ResolvePivots();
        if (leftHandPivot == null || rightHandPivot == null) BuildHandsGeometry();
        activeComboStep = Mathf.Clamp(comboStep, 1, 4);
        comboElapsed = 0f;
        comboDuration = (activeComboStep >= 3) ? 0.34f : 0.24f;
    }

    public void TriggerAmbushLunge()
    {
        ResolvePivots();
        if (leftHandPivot == null || rightHandPivot == null) BuildHandsGeometry();
        isBurrowed = false;
        activeComboStep = 5;
        comboElapsed = 0f;
        comboDuration = 0.42f;
    }

    private void BuildHandsGeometry()
    {
        if (leftHandPivot != null && rightHandPivot != null) return;

        Material stemMat = MaterialCache.GetColoredMaterial(new Color(0.84f, 0.78f, 0.72f));
        Material vineMat = MaterialCache.GetColoredMaterial(new Color(0.30f, 0.20f, 0.45f));
        Material bladeMat = MaterialCache.GetColoredMaterial(new Color(0.24f, 0.96f, 1.0f));
        Material coreMat = MaterialCache.GetColoredMaterial(new Color(0.84f, 1.0f, 1.0f));

        leftHandPivot = BuildSingleHand("FA_LeftHandPivot", -1f, stemMat, vineMat, bladeMat, coreMat);
        rightHandPivot = BuildSingleHand("FA_RightHandPivot", 1f, stemMat, vineMat, bladeMat, coreMat);

        leftHandPivot.localPosition = LeftRestPos;
        leftHandPivot.localRotation = Quaternion.Euler(LeftRestEuler);
        rightHandPivot.localPosition = RightRestPos;
        rightHandPivot.localRotation = Quaternion.Euler(RightRestEuler);
    }

    private Transform BuildSingleHand(string name, float sideSign, Material stemMat, Material vineMat, Material bladeMat, Material coreMat)
    {
        GameObject pivot = new GameObject(name);
        pivot.transform.SetParent(transform, false);

        // Pale fungal forearm emerging cleanly into camera view
        CreatePart(PrimitiveType.Capsule, "Forearm", pivot.transform, new Vector3(0f, -0.02f, -0.14f), Quaternion.Euler(84f, 0f, 0f), new Vector3(0.068f, 0.16f, 0.068f), stemMat);

        // Spiral mycelium vine cuffs wrapped cleanly around forearm
        for (int i = 0; i < 3; i++)
        {
            float zOff = -0.20f + i * 0.075f;
            CreatePart(PrimitiveType.Cylinder, $"VineBand_{i}", pivot.transform, new Vector3(0f, -0.01f, zOff), Quaternion.Euler(82f, 0f, sideSign * (18f - i * 10f)), new Vector3(0.082f, 0.018f, 0.082f), vineMat);
        }

        // Wrist socket & curved mantis cyan spore-sickle blade (multi-segment crescent!)
        CreatePart(PrimitiveType.Sphere, "WristSocket", pivot.transform, Vector3.zero, Quaternion.identity, new Vector3(0.066f, 0.060f, 0.072f), vineMat);

        GameObject bladeRoot = new GameObject("SickleBlade");
        bladeRoot.transform.SetParent(pivot.transform, false);
        bladeRoot.transform.localPosition = new Vector3(0f, 0.01f, 0.03f);
        bladeRoot.transform.localRotation = Quaternion.Euler(-12f, -sideSign * 14f, sideSign * 8f);

        CreatePart(PrimitiveType.Cube, "BladeSeg1", bladeRoot.transform, new Vector3(0f, 0.01f, 0.08f), Quaternion.Euler(8f, -sideSign * 8f, 0f), new Vector3(0.018f, 0.042f, 0.15f), bladeMat);
        CreatePart(PrimitiveType.Cube, "BladeSeg2", bladeRoot.transform, new Vector3(-sideSign * 0.018f, 0.00f, 0.21f), Quaternion.Euler(20f, -sideSign * 18f, 0f), new Vector3(0.014f, 0.036f, 0.14f), coreMat);
        CreatePart(PrimitiveType.Cube, "BladeTip", bladeRoot.transform, new Vector3(-sideSign * 0.052f, -0.025f, 0.31f), Quaternion.Euler(34f, -sideSign * 30f, 0f), new Vector3(0.010f, 0.020f, 0.10f), coreMat);

        return pivot.transform;
    }

    private static void CreatePart(PrimitiveType prim, string name, Transform parent, Vector3 pos, Quaternion rot, Vector3 scale, Material mat)
    {
        GameObject obj = GameObject.CreatePrimitive(prim);
        obj.name = name;
        MaterialCache.DestroyCollider(obj);
        obj.transform.SetParent(parent, false);
        obj.transform.localPosition = pos;
        obj.transform.localRotation = rot;
        obj.transform.localScale = scale;
        Renderer r = obj.GetComponent<Renderer>();
        if (r != null && mat != null) r.sharedMaterial = mat;
    }

    private void LateUpdate()
    {
        ResolvePivots();
        if (leftHandPivot == null || rightHandPivot == null) BuildHandsGeometry();

        if (boundCamera != null)
        {
            transform.SetPositionAndRotation(boundCamera.position, boundCamera.rotation);
        }

        float dt = Mathf.Min(Time.deltaTime, 0.05f);
        if (hasLastPos && dt > 0.0001f)
        {
            float spd = new Vector2(transform.position.x - lastWorldPos.x, transform.position.z - lastWorldPos.z).magnitude / dt;
            float targetWalk = Mathf.Clamp01(spd / 7.5f);
            walkAmount = Mathf.Lerp(walkAmount, targetWalk, 1f - Mathf.Exp(-8f * dt));
        }
        lastWorldPos = transform.position;
        hasLastPos = true;

        burrowBlend = Mathf.MoveTowards(burrowBlend, isBurrowed ? 1f : 0f, dt * 10f);

        float bobRate = Mathf.Lerp(2.8f, 8.2f, walkAmount);
        bobPhase = Mathf.Repeat(bobPhase + dt * bobRate, Mathf.PI * 2f);
        float bobAmp = Mathf.Lerp(0.006f, 0.018f, walkAmount) * (1f - burrowBlend * 0.65f);
        float swayY = Mathf.Sin(bobPhase) * bobAmp;
        float swayX = Mathf.Cos(bobPhase * 0.5f) * bobAmp * 0.6f;

        Vector3 lPos = LeftRestPos + new Vector3(swayX, swayY, 0f);
        Vector3 lEuler = LeftRestEuler + new Vector3(swayY * 110f, 0f, 0f);
        Vector3 rPos = RightRestPos + new Vector3(-swayX, -swayY * 0.85f, 0f);
        Vector3 rEuler = RightRestEuler + new Vector3(-swayY * 110f, 0f, 0f);

        if (burrowBlend > 0.001f)
        {
            // Tuck low across front silhouette like crouched subterranean shark-fin stealth
            lPos = Vector3.Lerp(lPos, new Vector3(-0.22f, -0.38f, 0.36f), burrowBlend);
            lEuler = Vector3.Lerp(lEuler, new Vector3(38f, 36f, -34f), burrowBlend);
            rPos = Vector3.Lerp(rPos, new Vector3(0.22f, -0.38f, 0.36f), burrowBlend);
            rEuler = Vector3.Lerp(rEuler, new Vector3(38f, -36f, 34f), burrowBlend);
        }

        if (activeComboStep > 0)
        {
            comboElapsed += dt;
            float t = Mathf.Clamp01(comboElapsed / Mathf.Max(0.01f, comboDuration));
            if (activeComboStep == 1)
            {
                ComputeSingleHandArc(t, sideSign: -1f, ref lPos, ref lEuler); // 1: Left Slash
            }
            else if (activeComboStep == 2)
            {
                ComputeSingleHandArc(t, sideSign: 1f, ref rPos, ref rEuler);  // 2: Right Slash
            }
            else if (activeComboStep == 3 || activeComboStep == 4)
            {
                ComputeTopDownArc(t, isHeavyFinisher: activeComboStep == 4, ref lPos, ref lEuler, ref rPos, ref rEuler);
            }
            else
            {
                ComputeAmbushLungeArc(t, ref lPos, ref lEuler, ref rPos, ref rEuler);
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
        Vector3 restPos = pos;
        Vector3 restEuler = euler;
        Vector3 windPos = new Vector3(sideSign * 0.56f, -0.06f, 0.42f);
        Vector3 windEuler = new Vector3(-16f, -sideSign * 42f, -sideSign * 42f);
        Vector3 slashPos = new Vector3(-sideSign * 0.18f, -0.24f, 0.78f);
        Vector3 slashEuler = new Vector3(26f, sideSign * 68f, sideSign * 46f);

        if (t < 0.24f)
        {
            float p = Smooth(t / 0.24f);
            pos = Vector3.Lerp(restPos, windPos, p);
            euler = Vector3.Lerp(restEuler, windEuler, p);
        }
        else if (t < 0.58f)
        {
            float p = Smooth((t - 0.24f) / 0.34f);
            pos = Vector3.Lerp(windPos, slashPos, p);
            euler = Vector3.Lerp(windEuler, slashEuler, p);
        }
        else
        {
            float p = Smooth((t - 0.58f) / 0.42f);
            pos = Vector3.Lerp(slashPos, restPos, p);
            euler = Vector3.Lerp(slashEuler, restEuler, p);
        }
    }

    private static void ComputeTopDownArc(float t, bool isHeavyFinisher, ref Vector3 lPos, ref Vector3 lEuler, ref Vector3 rPos, ref Vector3 rEuler)
    {
        Vector3 lRestP = lPos; Vector3 lRestE = lEuler;
        Vector3 rRestP = rPos; Vector3 rRestE = rEuler;

        float extraLift = isHeavyFinisher ? 0.06f : 0f;
        Vector3 lHighP = new Vector3(-0.24f, 0.16f + extraLift, 0.50f);
        Vector3 rHighP = new Vector3(0.24f, 0.16f + extraLift, 0.50f);
        Vector3 lHighE = new Vector3(-62f, 14f, 18f);
        Vector3 rHighE = new Vector3(-62f, -14f, -18f);

        Vector3 lSlamP = new Vector3(-0.15f, -0.44f, 0.78f);
        Vector3 rSlamP = new Vector3(0.15f, -0.44f, 0.78f);
        Vector3 lSlamE = new Vector3(62f, 18f, -16f);
        Vector3 rSlamE = new Vector3(62f, -18f, 16f);

        if (t < 0.30f)
        {
            float p = Smooth(t / 0.30f);
            lPos = Vector3.Lerp(lRestP, lHighP, p);
            rPos = Vector3.Lerp(rRestP, rHighP, p);
            lEuler = Vector3.Lerp(lRestE, lHighE, p);
            rEuler = Vector3.Lerp(rRestE, rHighE, p);
        }
        else if (t < 0.60f)
        {
            float p = Smooth((t - 0.30f) / 0.30f);
            lPos = Vector3.Lerp(lHighP, lSlamP, p);
            rPos = Vector3.Lerp(rHighP, rSlamP, p);
            lEuler = Vector3.Lerp(lHighE, lSlamE, p);
            rEuler = Vector3.Lerp(rHighE, rSlamE, p);
        }
        else
        {
            float p = Smooth((t - 0.60f) / 0.40f);
            lPos = Vector3.Lerp(lSlamP, lRestP, p);
            rPos = Vector3.Lerp(rSlamP, rRestP, p);
            lEuler = Vector3.Lerp(lSlamE, lRestE, p);
            rEuler = Vector3.Lerp(rSlamE, rRestE, p);
        }
    }

    private static void ComputeAmbushLungeArc(float t, ref Vector3 lPos, ref Vector3 lEuler, ref Vector3 rPos, ref Vector3 rEuler)
    {
        Vector3 lRestP = lPos; Vector3 lRestE = lEuler;
        Vector3 rRestP = rPos; Vector3 rRestE = rEuler;

        Vector3 lStrikeP = new Vector3(-0.46f, -0.06f, 0.84f);
        Vector3 rStrikeP = new Vector3(0.46f, -0.06f, 0.84f);
        Vector3 lStrikeE = new Vector3(-12f, -34f, -32f);
        Vector3 rStrikeE = new Vector3(-12f, 34f, 32f);

        if (t < 0.36f)
        {
            float p = Smooth(t / 0.36f);
            lPos = Vector3.Lerp(new Vector3(-0.14f, -0.34f, 0.42f), lStrikeP, p);
            rPos = Vector3.Lerp(new Vector3(0.14f, -0.34f, 0.42f), rStrikeP, p);
            lEuler = Vector3.Lerp(new Vector3(32f, 30f, -24f), lStrikeE, p);
            rEuler = Vector3.Lerp(new Vector3(32f, -30f, 24f), rStrikeE, p);
        }
        else
        {
            float p = Smooth((t - 0.36f) / 0.64f);
            lPos = Vector3.Lerp(lStrikeP, lRestP, p);
            rPos = Vector3.Lerp(rStrikeP, rRestP, p);
            lEuler = Vector3.Lerp(lStrikeE, lRestE, p);
            rEuler = Vector3.Lerp(rStrikeE, rRestE, p);
        }
    }

    private static float Smooth(float x)
    {
        x = Mathf.Clamp01(x);
        return x * x * (3f - 2f * x);
    }
}
