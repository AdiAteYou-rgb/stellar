#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Configures HazmatZombie.fbx, rubberized suit normal map, HDR glowing green visor/tank/blaster
/// & additive strong-attack Gun Aura materials, 5-state HazmatAnimator.controller, and rebuilds
/// Arena3D_Zombie_Hazmat.prefab in place preserving GUID eee01d8f89562a44bbca1662c0787585.
/// </summary>
public static class HazmatZombieAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/HazmatZombie";
    private const string TexturesDir = "Assets/Resources/Models/HazmatZombie/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/HazmatZombie/Materials";
    private const string AnimationsDir = "Assets/Resources/Animations";

    private const string FbxPath = "Assets/Resources/Models/HazmatZombie/HazmatZombie.fbx";
    private const string ControllerPath = "Assets/Resources/Animations/HazmatAnimator.controller";
    private const string HazmatPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Zombie_Hazmat.prefab";

    [MenuItem("Tools/Setup Hazmat Zombie 3D Model")]
    public static void SetupHazmatZombie()
    {
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Models");
        ZombieAssetSetupUtil.EnsureFolder(ModelDir);
        ZombieAssetSetupUtil.EnsureFolder(TexturesDir);
        ZombieAssetSetupUtil.EnsureFolder(MaterialsDir);
        ZombieAssetSetupUtil.EnsureFolder(AnimationsDir);
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Prefabs/Arena3D");

        // 1. Textures & Suit Normal Map
        Texture2D suitTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/HazmatZombie_Suit_BaseColor.png", 1024);
        Texture2D suitNormal = ZombieAssetSetupUtil.ConfigureNormalMap($"{TexturesDir}/HazmatZombie_Suit_Normal.png", 1024);
        Texture2D gearTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/HazmatZombie_Gear_BaseColor.png", 512);
        Texture2D glowTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/HazmatZombie_Glow_BaseColor.png", 512);

        // 2. Materials (URP Lit + HDR Emissive Green + Additive Gun Aura)
        Shader urpLit = ZombieAssetSetupUtil.FindUrpLitShader();
        Shader urpUnlit = ZombieAssetSetupUtil.FindUrpUnlitShader();

        Material suitMat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(
            $"{MaterialsDir}/HZ_Suit_Mat.mat", urpLit, Color.white, 0.58f, suitTex, suitNormal, 0.78f, metallic: 0.05f);
        Material gearMat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(
            $"{MaterialsDir}/HZ_Gear_Mat.mat", urpLit, Color.white, 0.45f, gearTex);
        Material glowMat = ConfigureEmissiveLitMaterial(
            $"{MaterialsDir}/HZ_Glow_Mat.mat", urpLit, Color.white, 0.85f, glowTex, new Color(0.28f, 1.0f, 0.24f) * 2.2f);
        Material whiteGlowMat = ConfigureEmissiveLitMaterial(
            $"{MaterialsDir}/HZ_WhiteGlow_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#E2FFDC"), 0.90f, null, new Color(0.75f, 1.0f, 0.72f) * 2.5f);
        Material metalMat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(
            $"{MaterialsDir}/HZ_Metal_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#9AA8B5"), 0.72f, null, null, 0.85f, metallic: 0.84f);

        Material auraCoreMat = ConfigureAdditiveAuraMaterial(
            $"{MaterialsDir}/HZ_AuraCore_Mat.mat", urpUnlit, new Color(0.32f, 1.0f, 0.34f, 0.46f), 3100);
        Material auraRingMat = ConfigureAdditiveAuraMaterial(
            $"{MaterialsDir}/HZ_AuraRing_Mat.mat", urpUnlit, new Color(0.65f, 1.0f, 0.22f, 0.78f), 3105);

        var mats = new Dictionary<string, Material>
        {
            ["HZ_Suit_Mat"] = suitMat,
            ["HZ_Gear_Mat"] = gearMat,
            ["HZ_Glow_Mat"] = glowMat,
            ["HZ_WhiteGlow_Mat"] = whiteGlowMat,
            ["HZ_Metal_Mat"] = metalMat,
            ["HZ_AuraCore_Mat"] = auraCoreMat,
            ["HZ_AuraRing_Mat"] = auraRingMat,
        };
        AssetDatabase.SaveAssets();

        // 3. Configure FBX Generic Avatar + 5 Animation Clips
        ModelImporter importer = AssetImporter.GetAtPath(FbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"HAZMAT_SETUP_ERROR: ModelImporter missing at {FbxPath}");
            return;
        }
        importer.animationType = ModelImporterAnimationType.Generic;
        importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        importer.importAnimation = true;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        ZombieAssetSetupUtil.RemapMaterials(importer, mats);
        importer.SaveAndReimport();

        ModelImporterClipAnimation[] defaults = importer.defaultClipAnimations;
        var discoveredNames = new List<string>();
        var configuredClips = new List<ModelImporterClipAnimation>();
        for (int i = 0; i < defaults.Length; i++)
        {
            ModelImporterClipAnimation c = defaults[i];
            discoveredNames.Add(c.name);
            bool isLoop = c.name.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0
                       || c.name.IndexOf("Walk", StringComparison.OrdinalIgnoreCase) >= 0
                       || c.name.IndexOf("BioCharge", StringComparison.OrdinalIgnoreCase) >= 0;
            c.loopTime = isLoop;
            c.loopPose = isLoop;
            configuredClips.Add(c);
        }
        importer.clipAnimations = configuredClips.ToArray();
        importer.SaveAndReimport();

        AnimationClip idleClip = null, walkClip = null, acidShotClip = null, bioChargeClip = null, bioFireClip = null;
        foreach (UnityEngine.Object asset in AssetDatabase.LoadAllAssetsAtPath(FbxPath))
        {
            if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "WalkShuffle", StringComparison.OrdinalIgnoreCase)) walkClip = clip;
                else if (string.Equals(clip.name, "AttackAcidShot", StringComparison.OrdinalIgnoreCase)) acidShotClip = clip;
                else if (string.Equals(clip.name, "AttackBioCharge", StringComparison.OrdinalIgnoreCase)) bioChargeClip = clip;
                else if (string.Equals(clip.name, "AttackBioFire", StringComparison.OrdinalIgnoreCase)) bioFireClip = clip;
            }
        }

        if (idleClip == null || walkClip == null || acidShotClip == null || bioChargeClip == null || bioFireClip == null)
        {
            Debug.LogError($"HAZMAT_SETUP_ERROR: Missing clips. Discovered=[{string.Join(", ", discoveredNames)}]");
            return;
        }

        // 4. Build HazmatAnimator.controller
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null)
        {
            AssetDatabase.DeleteAsset(ControllerPath);
        }
        AnimatorController ctrl = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        ctrl.AddParameter("IsWalking", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("IsChargingBio", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("AcidShot", AnimatorControllerParameterType.Trigger);
        ctrl.AddParameter("BioFire", AnimatorControllerParameterType.Trigger);

        AnimatorStateMachine sm = ctrl.layers[0].stateMachine;
        AnimatorState sIdle = sm.AddState("Idle", new Vector3(240f, 60f, 0f)); sIdle.motion = idleClip; sm.defaultState = sIdle;
        AnimatorState sWalk = sm.AddState("WalkShuffle", new Vector3(240f, 160f, 0f)); sWalk.motion = walkClip;
        AnimatorState sAcidShot = sm.AddState("AttackAcidShot", new Vector3(540f, 40f, 0f)); sAcidShot.motion = acidShotClip;
        AnimatorState sBioCharge = sm.AddState("AttackBioCharge", new Vector3(540f, 150f, 0f)); sBioCharge.motion = bioChargeClip;
        AnimatorState sBioFire = sm.AddState("AttackBioFire", new Vector3(540f, 260f, 0f)); sBioFire.motion = bioFireClip;

        var tToWalk = sIdle.AddTransition(sWalk); tToWalk.hasExitTime = false; tToWalk.duration = 0.10f; tToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");
        var tToIdle = sWalk.AddTransition(sIdle); tToIdle.hasExitTime = false; tToIdle.duration = 0.12f; tToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        foreach (AnimatorState src in new[] { sIdle, sWalk, sAcidShot })
        {
            var tToCharge = src.AddTransition(sBioCharge);
            tToCharge.hasExitTime = false;
            tToCharge.duration = 0.06f;
            tToCharge.AddCondition(AnimatorConditionMode.If, 0f, "IsChargingBio");
        }

        var tChargeToFire = sBioCharge.AddTransition(sBioFire);
        tChargeToFire.hasExitTime = false;
        tChargeToFire.duration = 0.04f;
        tChargeToFire.AddCondition(AnimatorConditionMode.If, 0f, "BioFire");

        var tChargeCancelIdle = sBioCharge.AddTransition(sIdle);
        tChargeCancelIdle.hasExitTime = false; tChargeCancelIdle.duration = 0.10f;
        tChargeCancelIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsChargingBio");
        tChargeCancelIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        var tChargeCancelWalk = sBioCharge.AddTransition(sWalk);
        tChargeCancelWalk.hasExitTime = false; tChargeCancelWalk.duration = 0.10f;
        tChargeCancelWalk.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsChargingBio");
        tChargeCancelWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        foreach (var pair in new[] { (sAcidShot, "AcidShot"), (sBioFire, "BioFire") })
        {
            var anyTr = sm.AddAnyStateTransition(pair.Item1);
            anyTr.hasExitTime = false; anyTr.duration = 0.04f; anyTr.canTransitionToSelf = true;
            anyTr.AddCondition(AnimatorConditionMode.If, 0f, pair.Item2);

            var backIdle = pair.Item1.AddTransition(sIdle);
            backIdle.hasExitTime = true; backIdle.exitTime = 0.90f; backIdle.duration = 0.08f;
            backIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

            var backWalk = pair.Item1.AddTransition(sWalk);
            backWalk.hasExitTime = true; backWalk.exitTime = 0.90f; backWalk.duration = 0.08f;
            backWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");
        }

        EditorUtility.SetDirty(ctrl);
        AssetDatabase.SaveAssets();

        // 5. Rebuild Arena3D_Zombie_Hazmat.prefab IN PLACE preserving GUID eee01d8f89562a44bbca1662c0787585
        GameObject hzFbx = AssetDatabase.LoadAssetAtPath<GameObject>(FbxPath);
        GameObject hzRoot = new GameObject("Arena3D_Zombie_Hazmat");
        try
        {
            HazmatUnitAnimator hzAnim = hzRoot.AddComponent<HazmatUnitAnimator>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(hzRoot.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -0.95f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(hzFbx);
            modelObj.name = "HazmatZombieModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            Quaternion baseRot = modelObj.transform.localRotation;
            int tris = ApplyMaterials(modelObj, mats);

            float visorZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "HZ_VisorGlass");
            float backZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "HZ_BackpackFrame");
            bool rotated180 = false;
            if (!float.IsNaN(visorZ) && !float.IsNaN(backZ) && visorZ < backZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
                rotated180 = true;
            }

            Avatar hzAvatar = AssetDatabase.LoadAssetAtPath<Avatar>(FbxPath);
            Animator anim = modelObj.GetComponent<Animator>() ?? modelObj.AddComponent<Animator>();
            anim.avatar = hzAvatar;
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            hzAnim.targetAnimator = anim;

            PrefabUtility.SaveAsPrefabAsset(hzRoot, HazmatPrefabPath);
            string guid = AssetDatabase.AssetPathToGUID(HazmatPrefabPath);

            Debug.Log(
                $"HAZMAT_UNITY_SETUP_OK | guid={guid} | tris={tris} | " +
                $"avatarValid={(hzAvatar != null && hzAvatar.isValid)} | rotated180={rotated180} | " +
                $"clips=[{string.Join(", ", discoveredNames)}]");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(hzRoot);
        }

        AssetDatabase.SaveAssets();
    }

    private static Material ConfigureEmissiveLitMaterial(
        string path, Shader sh, Color baseColor, float smoothness, Texture2D map, Color hdrEmission)
    {
        Material mat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(path, sh, baseColor, smoothness, map);
        if (mat.HasProperty("_EmissionColor"))
        {
            mat.SetColor("_EmissionColor", hdrEmission);
            mat.EnableKeyword("_EMISSION");
        }
        if (map != null && mat.HasProperty("_EmissionMap"))
        {
            mat.SetTexture("_EmissionMap", map);
        }
        mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
        EditorUtility.SetDirty(mat);
        return mat;
    }

    private static Material ConfigureAdditiveAuraMaterial(string path, Shader sh, Color rgba, int renderQueue)
    {
        Material mat = ZombieAssetSetupUtil.CreateOrUpdateUnlitMaterial(path, sh, rgba, transparent: true);
        if (mat.HasProperty("_Blend")) mat.SetFloat("_Blend", 2f); // Additive mode in URP Unlit
        if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
        if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)BlendMode.One);
        if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
        mat.renderQueue = renderQueue;
        EditorUtility.SetDirty(mat);
        return mat;
    }

    private static int ApplyMaterials(GameObject obj, Dictionary<string, Material> mats)
    {
        int tris = 0;
        foreach (Renderer r in obj.GetComponentsInChildren<Renderer>(true))
        {
            Material[] shared = r.sharedMaterials;
            bool changed = false;
            for (int i = 0; i < shared.Length; i++)
            {
                if (shared[i] != null && mats.TryGetValue(shared[i].name, out Material mapped))
                {
                    shared[i] = mapped;
                    changed = true;
                }
                else if (shared[i] == null)
                {
                    shared[i] = ResolveFallbackMaterial(r.name, mats);
                    changed = true;
                }
            }
            if (changed) r.sharedMaterials = shared;

            if (r.name.StartsWith("HZ_GunAura_", StringComparison.Ordinal))
            {
                r.enabled = false;
                continue;
            }

            if (r is SkinnedMeshRenderer smr && smr.sharedMesh != null)
            {
                tris += smr.sharedMesh.triangles.Length / 3;
            }
            else if (r.TryGetComponent<MeshFilter>(out var mf) && mf.sharedMesh != null)
            {
                tris += mf.sharedMesh.triangles.Length / 3;
            }
        }
        return tris;
    }

    private static Material ResolveFallbackMaterial(string name, Dictionary<string, Material> mats)
    {
        if (name.Contains("GunAura_Core")) return mats["HZ_AuraCore_Mat"];
        if (name.Contains("GunAura_Ring")) return mats["HZ_AuraRing_Mat"];
        if (name.Contains("VisorSpots")) return mats["HZ_WhiteGlow_Mat"];
        if (name.Contains("VisorGlass") || name.Contains("FilterCore") || name.Contains("GaugeCore") ||
            name.Contains("TankLiquid") || name.Contains("BootGlow") || name.Contains("BlasterVial") ||
            name.Contains("BlasterNozzle"))
        {
            return mats["HZ_Glow_Mat"];
        }
        if (name.Contains("Manifold") || name.Contains("BlasterTrim")) return mats["HZ_Metal_Mat"];
        if (name.Contains("VisorBezel") || name.Contains("Respirator") || name.Contains("Collar") ||
            name.Contains("Belt") && !name.Contains("Buckle") || name.Contains("Harness") ||
            name.Contains("Gauge") || name.Contains("Backpack") || name.Contains("Kneepad") ||
            name.Contains("Boot") || name.Contains("Glove") || name.Contains("BlasterBody"))
        {
            return mats["HZ_Gear_Mat"];
        }
        return mats["HZ_Suit_Mat"];
    }
}
#endif
