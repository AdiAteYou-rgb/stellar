#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// <summary>
/// Configures FungalHive.fbx & FungalAssassin.fbx, normal/emission textures, URP Lit materials,
/// Generic Avatars, AnimatorControllers, 2D sprites, and builds Arena3D_Plant_FungalHive.prefab
/// and Arena3D_Plant_FungalAssassin.prefab.
/// </summary>
public static class FungalAssetSetup
{
    private const string HiveDir = "Assets/Resources/Models/FungalHive";
    private const string HiveTexDir = "Assets/Resources/Models/FungalHive/Textures";
    private const string HiveMatDir = "Assets/Resources/Models/FungalHive/Materials";
    private const string HiveFbxPath = "Assets/Resources/Models/FungalHive/FungalHive.fbx";
    private const string HiveCtrlPath = "Assets/Resources/Animations/FungalHiveAnimator.controller";
    private const string HivePrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Plant_FungalHive.prefab";

    private const string AssassinDir = "Assets/Resources/Models/FungalAssassin";
    private const string AssassinTexDir = "Assets/Resources/Models/FungalAssassin/Textures";
    private const string AssassinMatDir = "Assets/Resources/Models/FungalAssassin/Materials";
    private const string AssassinFbxPath = "Assets/Resources/Models/FungalAssassin/FungalAssassin.fbx";
    private const string PovHandRightFbxPath = "Assets/Resources/Models/FungalAssassin/FungalAssassin_PovHand_R.fbx";
    private const string PovHandLeftFbxPath = "Assets/Resources/Models/FungalAssassin/FungalAssassin_PovHand_L.fbx";
    private const string AssassinCtrlPath = "Assets/Resources/Animations/FungalAssassinAnimator.controller";
    private const string AssassinPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Plant_FungalAssassin.prefab";
    private const string HandsPovPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_FungalAssassinHands_POV.prefab";

    private const string ArenaEnvDir = "Assets/Resources/Models/ArenaEnvironment";
    private const string ArenaEnvTexDir = "Assets/Resources/Models/ArenaEnvironment/Textures";
    private const string ArenaEnvMatDir = "Assets/Resources/Models/ArenaEnvironment/Materials";

    [MenuItem("Tools/Setup Fungal Plant 3D Models")]
    public static void SetupFungalModels()
    {
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Models");
        ZombieAssetSetupUtil.EnsureFolder(HiveDir);
        ZombieAssetSetupUtil.EnsureFolder(HiveTexDir);
        ZombieAssetSetupUtil.EnsureFolder(HiveMatDir);
        ZombieAssetSetupUtil.EnsureFolder(AssassinDir);
        ZombieAssetSetupUtil.EnsureFolder(AssassinTexDir);
        ZombieAssetSetupUtil.EnsureFolder(AssassinMatDir);
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Animations");
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Prefabs/Arena3D");

        Shader urpLit = ZombieAssetSetupUtil.FindUrpLitShader();

        ConfigureHiveAssets(urpLit);
        ConfigureAssassinAssets(urpLit);
        Configure2DSprites();
        SetupArena3DEnvironmentTexturesInternal(urpLit);

        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh();
    }

    [MenuItem("Tools/Setup 3D Arena Textures")]
    public static void SetupArena3DEnvironmentTextures()
    {
        Shader urpLit = ZombieAssetSetupUtil.FindUrpLitShader();
        SetupArena3DEnvironmentTexturesInternal(urpLit);
        AssetDatabase.SaveAssets();
        AssetDatabase.Refresh();
    }

    private static void SetupArena3DEnvironmentTexturesInternal(Shader urpLit)
    {
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Models");
        ZombieAssetSetupUtil.EnsureFolder(ArenaEnvDir);
        ZombieAssetSetupUtil.EnsureFolder(ArenaEnvTexDir);
        ZombieAssetSetupUtil.EnsureFolder(ArenaEnvMatDir);

        Texture2D floorTex = ZombieAssetSetupUtil.ConfigureTexture($"{ArenaEnvTexDir}/Arena_Floor_BaseColor.png", 1024);
        Texture2D floorNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{ArenaEnvTexDir}/Arena_Floor_Normal.png", 1024);
        Texture2D wallTex = ZombieAssetSetupUtil.ConfigureTexture($"{ArenaEnvTexDir}/Arena_Wall_BaseColor.png", 1024);
        Texture2D wallNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{ArenaEnvTexDir}/Arena_Wall_Normal.png", 1024);
        Texture2D blockTex = ZombieAssetSetupUtil.ConfigureTexture($"{ArenaEnvTexDir}/Arena_StoneBlock_BaseColor.png", 1024);
        Texture2D blockNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{ArenaEnvTexDir}/Arena_StoneBlock_Normal.png", 1024);

        Material floorMat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(
            $"{ArenaEnvMatDir}/Arena_Floor_Mat.mat", urpLit, Color.white, 0.18f, floorTex, floorNorm, 0.65f);
        SetLitTiling(floorMat, new Vector2(12f, 12f));

        Material wallMat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(
            $"{ArenaEnvMatDir}/Arena_Wall_Mat.mat", urpLit, Color.white, 0.16f, wallTex, wallNorm, 0.85f);
        SetLitTiling(wallMat, new Vector2(12f, 1.25f));

        Material blockMat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(
            $"{ArenaEnvMatDir}/Arena_StoneBlock_Mat.mat", urpLit, Color.white, 0.22f, blockTex, blockNorm, 0.72f);
        SetLitTiling(blockMat, new Vector2(1.5f, 1.5f));

        Debug.Log($"ARENA_3D_TEXTURES_OK | floor={floorTex != null} wall={wallTex != null} block={blockTex != null}");
    }

    private static void SetLitTiling(Material mat, Vector2 tiling)
    {
        if (mat == null) return;
        mat.mainTextureScale = tiling;
        if (mat.HasProperty("_BaseMap")) mat.SetTextureScale("_BaseMap", tiling);
        if (mat.HasProperty("_BumpMap")) mat.SetTextureScale("_BumpMap", tiling);
        EditorUtility.SetDirty(mat);
    }

    private static void ConfigureHiveAssets(Shader urpLit)
    {
        Texture2D capTex = ZombieAssetSetupUtil.ConfigureTexture($"{HiveTexDir}/FungalHive_Cap_BaseColor.png", 1024);
        Texture2D capEm = ZombieAssetSetupUtil.ConfigureTexture($"{HiveTexDir}/FungalHive_Cap_Emission.png", 1024);
        Texture2D capNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{HiveTexDir}/FungalHive_Cap_Normal.png", 1024);
        Texture2D bodyTex = ZombieAssetSetupUtil.ConfigureTexture($"{HiveTexDir}/FungalHive_Body_BaseColor.png", 1024);
        Texture2D bodyNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{HiveTexDir}/FungalHive_Body_Normal.png", 1024);
        Texture2D gillsTex = ZombieAssetSetupUtil.ConfigureTexture($"{HiveTexDir}/FungalHive_Gills_BaseColor.png", 512);
        Texture2D soilTex = ZombieAssetSetupUtil.ConfigureTexture($"{HiveTexDir}/FungalHive_Soil_BaseColor.png", 1024);
        Texture2D soilNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{HiveTexDir}/FungalHive_Soil_Normal.png", 1024);

        var mats = new Dictionary<string, Material>
        {
            ["FH_Cap_Mat"] = ConfigureEmissiveLit($"{HiveMatDir}/FH_Cap_Mat.mat", urpLit, Color.white, 0.42f, capTex, capNorm, 0.72f, capEm, new Color(0.20f, 0.96f, 1.0f) * 2.4f),
            ["FH_Body_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{HiveMatDir}/FH_Body_Mat.mat", urpLit, Color.white, 0.36f, bodyTex, bodyNorm, 0.65f),
            ["FH_Gills_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{HiveMatDir}/FH_Gills_Mat.mat", urpLit, Color.white, 0.40f, gillsTex),
            ["FH_Soil_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{HiveMatDir}/FH_Soil_Mat.mat", urpLit, Color.white, 0.16f, soilTex, soilNorm, 0.85f),
            ["FH_Arch_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{HiveMatDir}/FH_Arch_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#573C6B"), 0.34f),
            ["FH_CyanGlow_Mat"] = ConfigureEmissiveLit($"{HiveMatDir}/FH_CyanGlow_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#28FFE4"), 0.86f, null, null, 0f, null, new Color(0.16f, 0.96f, 1.0f) * 2.8f),
            ["FH_DarkInterior_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{HiveMatDir}/FH_DarkInterior_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#120B1F"), 0.18f),
            ["FH_Pupil_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{HiveMatDir}/FH_Pupil_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#0D1520"), 0.88f),
            ["FH_Grass_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{HiveMatDir}/FH_Grass_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#4C7D2C"), 0.32f),
        };
        AssetDatabase.SaveAssets();

        ModelImporter importer = AssetImporter.GetAtPath(HiveFbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"FUNGAL_HIVE_SETUP_ERROR: Missing FBX at {HiveFbxPath}");
            return;
        }
        importer.animationType = ModelImporterAnimationType.Generic;
        importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        importer.importAnimation = true;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        ZombieAssetSetupUtil.RemapMaterials(importer, mats);
        importer.SaveAndReimport();

        ModelImporterClipAnimation[] defaults = importer.defaultClipAnimations;
        var configuredClips = new List<ModelImporterClipAnimation>();
        for (int i = 0; i < defaults.Length; i++)
        {
            ModelImporterClipAnimation c = defaults[i];
            bool loop = c.name.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0
                     || c.name.IndexOf("Recharging", StringComparison.OrdinalIgnoreCase) >= 0;
            c.loopTime = loop;
            c.loopPose = loop;
            configuredClips.Add(c);
        }
        importer.clipAnimations = configuredClips.ToArray();
        importer.SaveAndReimport();

        AnimationClip idleClip = null, launchClip = null, rechClip = null;
        foreach (UnityEngine.Object asset in AssetDatabase.LoadAllAssetsAtPath(HiveFbxPath))
        {
            if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "Launch", StringComparison.OrdinalIgnoreCase)) launchClip = clip;
                else if (string.Equals(clip.name, "Recharging", StringComparison.OrdinalIgnoreCase)) rechClip = clip;
            }
        }

        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(HiveCtrlPath) != null) AssetDatabase.DeleteAsset(HiveCtrlPath);
        AnimatorController ctrl = AnimatorController.CreateAnimatorControllerAtPath(HiveCtrlPath);
        ctrl.AddParameter("IsRecharging", AnimatorControllerParameterType.Bool);
        AnimatorStateMachine sm = ctrl.layers[0].stateMachine;

        AnimatorState sIdle = sm.AddState("Idle", new Vector3(240f, 60f, 0f)); sIdle.motion = idleClip; sm.defaultState = sIdle;
        AnimatorState sLaunch = sm.AddState("Launch", new Vector3(480f, 60f, 0f)); sLaunch.motion = launchClip;
        AnimatorState sRech = sm.AddState("Recharging", new Vector3(240f, 170f, 0f)); sRech.motion = rechClip;

        var tIdleToRech = sIdle.AddTransition(sRech);
        tIdleToRech.hasExitTime = false; tIdleToRech.duration = 0.12f;
        tIdleToRech.AddCondition(AnimatorConditionMode.If, 0f, "IsRecharging");

        var tRechToIdle = sRech.AddTransition(sIdle);
        tRechToIdle.hasExitTime = false; tRechToIdle.duration = 0.14f;
        tRechToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsRecharging");

        var tLaunchDone = sLaunch.AddTransition(sRech);
        tLaunchDone.hasExitTime = true; tLaunchDone.exitTime = 0.92f; tLaunchDone.duration = 0.08f;

        EditorUtility.SetDirty(ctrl);
        AssetDatabase.SaveAssets();

        GameObject fbx = AssetDatabase.LoadAssetAtPath<GameObject>(HiveFbxPath);
        GameObject root = new GameObject("Arena3D_Plant_FungalHive");
        try
        {
            FungalHiveUnitAnimator unitAnim = root.AddComponent<FungalHiveUnitAnimator>();
            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(root.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -1.0f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(fbx);
            modelObj.name = "FungalHiveModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            Quaternion baseRot = modelObj.transform.localRotation;

            ApplyMaterials(modelObj, mats, mats["FH_Body_Mat"]);
            float eyesZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "FH_HiveEyes");
            float archZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "FH_BurrowArch");
            if (!float.IsNaN(eyesZ) && !float.IsNaN(archZ) && (eyesZ < 0f || archZ < 0f))
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
            }

            Avatar av = AssetDatabase.LoadAssetAtPath<Avatar>(HiveFbxPath);
            Animator anim = modelObj.GetComponent<Animator>() ?? modelObj.AddComponent<Animator>();
            anim.avatar = av;
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            unitAnim.targetAnimator = anim;

            PrefabUtility.SaveAsPrefabAsset(root, HivePrefabPath);
            Debug.Log($"FUNGAL_HIVE_UNITY_SETUP_OK | path={HivePrefabPath} | avatarValid={(av != null && av.isValid)}");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
        }
    }

    private static void ConfigureAssassinAssets(Shader urpLit)
    {
        Texture2D capTex = ZombieAssetSetupUtil.ConfigureTexture($"{AssassinTexDir}/FungalAssassin_Cap_BaseColor.png", 1024);
        Texture2D capEm = ZombieAssetSetupUtil.ConfigureTexture($"{AssassinTexDir}/FungalAssassin_Cap_Emission.png", 1024);
        Texture2D capNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{AssassinTexDir}/FungalAssassin_Cap_Normal.png", 1024);
        Texture2D stemTex = ZombieAssetSetupUtil.ConfigureTexture($"{AssassinTexDir}/FungalAssassin_Stem_BaseColor.png", 1024);
        Texture2D stemNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{AssassinTexDir}/FungalAssassin_Stem_Normal.png", 1024);
        Texture2D scarfTex = ZombieAssetSetupUtil.ConfigureTexture($"{AssassinTexDir}/FungalAssassin_Scarf_BaseColor.png", 512);
        Texture2D scarfNorm = ZombieAssetSetupUtil.ConfigureNormalMap($"{AssassinTexDir}/FungalAssassin_Scarf_Normal.png", 512);
        Texture2D bladeTex = ZombieAssetSetupUtil.ConfigureTexture($"{AssassinTexDir}/FungalAssassin_Blade_BaseColor.png", 512);
        Texture2D bladeEm = ZombieAssetSetupUtil.ConfigureTexture($"{AssassinTexDir}/FungalAssassin_Blade_Emission.png", 512);

        var mats = new Dictionary<string, Material>
        {
            ["FA_Cap_Mat"] = ConfigureEmissiveLit($"{AssassinMatDir}/FA_Cap_Mat.mat", urpLit, Color.white, 0.42f, capTex, capNorm, 0.68f, capEm, new Color(0.20f, 0.96f, 1.0f) * 2.5f),
            ["FA_Stem_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{AssassinMatDir}/FA_Stem_Mat.mat", urpLit, Color.white, 0.36f, stemTex, stemNorm, 0.55f),
            ["FA_Scarf_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{AssassinMatDir}/FA_Scarf_Mat.mat", urpLit, Color.white, 0.25f, scarfTex, scarfNorm, 0.75f),
            ["FA_Blade_Mat"] = ConfigureEmissiveLit($"{AssassinMatDir}/FA_Blade_Mat.mat", urpLit, Color.white, 0.85f, bladeTex, null, 0f, bladeEm, new Color(0.28f, 0.98f, 1.0f) * 3.0f),
            ["FA_CyanGills_Mat"] = ConfigureEmissiveLit($"{AssassinMatDir}/FA_CyanGills_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#2CF7FF"), 0.72f, null, null, 0f, null, new Color(0.15f, 0.92f, 1.0f) * 2.2f),
            ["FA_EyeGlow_Mat"] = ConfigureEmissiveLit($"{AssassinMatDir}/FA_EyeGlow_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#B8FFFF"), 0.92f, null, null, 0f, null, new Color(0.32f, 0.98f, 1.0f) * 3.4f),
            ["FA_ShadowFace_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{AssassinMatDir}/FA_ShadowFace_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#141022"), 0.22f),
            ["FA_Roots_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{AssassinMatDir}/FA_Roots_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#6B4F3B"), 0.20f),
        };
        AssetDatabase.SaveAssets();

        ModelImporter importer = AssetImporter.GetAtPath(AssassinFbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"FUNGAL_ASSASSIN_SETUP_ERROR: Missing FBX at {AssassinFbxPath}");
            return;
        }
        importer.animationType = ModelImporterAnimationType.Generic;
        importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        importer.importAnimation = true;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        ZombieAssetSetupUtil.RemapMaterials(importer, mats);
        importer.SaveAndReimport();

        ModelImporterClipAnimation[] defaults = importer.defaultClipAnimations;
        var configuredClips = new List<ModelImporterClipAnimation>();
        for (int i = 0; i < defaults.Length; i++)
        {
            ModelImporterClipAnimation c = defaults[i];
            bool loop = c.name.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0
                     || c.name.IndexOf("Sprint", StringComparison.OrdinalIgnoreCase) >= 0;
            c.loopTime = loop;
            c.loopPose = loop;
            configuredClips.Add(c);
        }
        importer.clipAnimations = configuredClips.ToArray();
        importer.SaveAndReimport();

        AnimationClip idleClip = null, runClip = null, slashClip = null, burrowClip = null;
        foreach (UnityEngine.Object asset in AssetDatabase.LoadAllAssetsAtPath(AssassinFbxPath))
        {
            if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "RunSprint", StringComparison.OrdinalIgnoreCase)) runClip = clip;
                else if (string.Equals(clip.name, "AttackSlashCombo", StringComparison.OrdinalIgnoreCase)) slashClip = clip;
                else if (string.Equals(clip.name, "ShadowBurrowAmbush", StringComparison.OrdinalIgnoreCase)) burrowClip = clip;
            }
        }

        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(AssassinCtrlPath) != null) AssetDatabase.DeleteAsset(AssassinCtrlPath);
        AnimatorController ctrl = AnimatorController.CreateAnimatorControllerAtPath(AssassinCtrlPath);
        ctrl.AddParameter("IsSprinting", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("IsBurrowed", AnimatorControllerParameterType.Bool);
        AnimatorStateMachine sm = ctrl.layers[0].stateMachine;

        AnimatorState sIdle = sm.AddState("Idle", new Vector3(240f, 60f, 0f)); sIdle.motion = idleClip; sm.defaultState = sIdle;
        AnimatorState sRun = sm.AddState("RunSprint", new Vector3(240f, 170f, 0f)); sRun.motion = runClip;
        AnimatorState sSlash = sm.AddState("AttackSlashCombo", new Vector3(520f, 60f, 0f)); sSlash.motion = slashClip;
        AnimatorState sBurrow = sm.AddState("ShadowBurrowAmbush", new Vector3(520f, 170f, 0f)); sBurrow.motion = burrowClip;

        var tToRun = sIdle.AddTransition(sRun);
        tToRun.hasExitTime = false; tToRun.duration = 0.08f;
        tToRun.AddCondition(AnimatorConditionMode.If, 0f, "IsSprinting");

        var tToIdle = sRun.AddTransition(sIdle);
        tToIdle.hasExitTime = false; tToIdle.duration = 0.10f;
        tToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsSprinting");

        foreach (AnimatorState src in new[] { sSlash, sBurrow })
        {
            var backIdle = src.AddTransition(sIdle);
            backIdle.hasExitTime = true; backIdle.exitTime = 0.90f; backIdle.duration = 0.08f;
            backIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsSprinting");
            backIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsBurrowed");

            var backRun = src.AddTransition(sRun);
            backRun.hasExitTime = true; backRun.exitTime = 0.90f; backRun.duration = 0.08f;
            backRun.AddCondition(AnimatorConditionMode.If, 0f, "IsSprinting");
            backRun.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsBurrowed");
        }

        EditorUtility.SetDirty(ctrl);
        AssetDatabase.SaveAssets();

        GameObject fbx = AssetDatabase.LoadAssetAtPath<GameObject>(AssassinFbxPath);
        GameObject root = new GameObject("Arena3D_Plant_FungalAssassin");
        try
        {
            FungalAssassinUnitAnimator unitAnim = root.AddComponent<FungalAssassinUnitAnimator>();
            root.AddComponent<FungalScarfRagdoll>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(root.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -1.0f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(fbx);
            modelObj.name = "FungalAssassinModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            Quaternion baseRot = modelObj.transform.localRotation;

            ApplyMaterials(modelObj, mats, mats["FA_Stem_Mat"]);
            float eyesZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "FA_Eyes");
            float scarfZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "FA_ScarfTails");
            if (!float.IsNaN(eyesZ) && !float.IsNaN(scarfZ) && eyesZ < scarfZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
            }

            Avatar av = AssetDatabase.LoadAssetAtPath<Avatar>(AssassinFbxPath);
            Animator anim = modelObj.GetComponent<Animator>() ?? modelObj.AddComponent<Animator>();
            anim.avatar = av;
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            unitAnim.targetAnimator = anim;

            PrefabUtility.SaveAsPrefabAsset(root, AssassinPrefabPath);
            Debug.Log($"FUNGAL_ASSASSIN_UNITY_SETUP_OK | path={AssassinPrefabPath} | avatarValid={(av != null && av.isValid)}");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
        }

        ConfigureAssassinPovHands(mats);
    }

    private static void ConfigureAssassinPovHands(Dictionary<string, Material> mats)
    {
        GameObject rFbx = ConfigureSinglePovFbx(PovHandRightFbxPath, mats);
        GameObject lFbx = ConfigureSinglePovFbx(PovHandLeftFbxPath, mats);
        if (rFbx == null || lFbx == null) return;

        GameObject handsRoot = new GameObject("Arena3D_FungalAssassinHands_POV");
        try
        {
            FungalAssassinHandsPovController ctrl = handsRoot.AddComponent<FungalAssassinHandsPovController>();

            GameObject rightPivot = new GameObject("FA_RightHandPivot");
            rightPivot.transform.SetParent(handsRoot.transform, false);
            rightPivot.transform.localPosition = new Vector3(0.32f, -0.19f, 0.48f);
            rightPivot.transform.localRotation = Quaternion.identity;
            rightPivot.transform.localScale = Vector3.one;

            GameObject rArm = (GameObject)PrefabUtility.InstantiatePrefab(rFbx);
            rArm.name = "FA_RightHandMesh";
            rArm.transform.SetParent(rightPivot.transform, false);
            rArm.transform.localPosition = Vector3.zero;
            rArm.transform.localRotation = Quaternion.identity;
            ApplyMaterials(rArm, mats, mats["FA_Stem_Mat"]);
            EnsurePartInFront(rArm, "FA_PovBlade_R", "FA_PovArm_R");

            GameObject leftPivot = new GameObject("FA_LeftHandPivot");
            leftPivot.transform.SetParent(handsRoot.transform, false);
            leftPivot.transform.localPosition = new Vector3(-0.32f, -0.19f, 0.48f);
            leftPivot.transform.localRotation = Quaternion.identity;
            leftPivot.transform.localScale = Vector3.one;

            GameObject lArm = (GameObject)PrefabUtility.InstantiatePrefab(lFbx);
            lArm.name = "FA_LeftHandMesh";
            lArm.transform.SetParent(leftPivot.transform, false);
            lArm.transform.localPosition = Vector3.zero;
            lArm.transform.localRotation = Quaternion.identity;
            ApplyMaterials(lArm, mats, mats["FA_Stem_Mat"]);
            EnsurePartInFront(lArm, "FA_PovBlade_L", "FA_PovArm_L");

            ctrl.leftHandPivot = leftPivot.transform;
            ctrl.rightHandPivot = rightPivot.transform;

            float rBladeZ = ZombieAssetSetupUtil.GetPartCenterZ(rArm, "FA_PovBlade_R");
            float rArmZ = ZombieAssetSetupUtil.GetPartCenterZ(rArm, "FA_PovArm_R");
            float lBladeZ = ZombieAssetSetupUtil.GetPartCenterZ(lArm, "FA_PovBlade_L");
            float lArmZ = ZombieAssetSetupUtil.GetPartCenterZ(lArm, "FA_PovArm_L");
            PrefabUtility.SaveAsPrefabAsset(handsRoot, HandsPovPrefabPath);
            Debug.Log($"FUNGAL_HANDS_POV_OK | path={HandsPovPrefabPath} | rBladeZ={rBladeZ:F3} rArmZ={rArmZ:F3} lBladeZ={lBladeZ:F3} lArmZ={lArmZ:F3}");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(handsRoot);
        }
    }

    private static GameObject ConfigureSinglePovFbx(string fbxPath, Dictionary<string, Material> mats)
    {
        ModelImporter povImporter = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
        if (povImporter == null)
        {
            Debug.LogWarning($"FUNGAL_POV_SETUP_SKIP: Missing FBX at {fbxPath}");
            return null;
        }

        povImporter.animationType = ModelImporterAnimationType.None;
        povImporter.importAnimation = false;
        povImporter.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        ZombieAssetSetupUtil.RemapMaterials(povImporter, mats);
        povImporter.SaveAndReimport();

        return AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
    }

    private static void EnsurePartInFront(GameObject root, string frontPart, string backPart)
    {
        float fz = ZombieAssetSetupUtil.GetPartCenterZ(root, frontPart);
        float bz = ZombieAssetSetupUtil.GetPartCenterZ(root, backPart);
        if (!float.IsNaN(fz) && !float.IsNaN(bz) && fz < bz)
        {
            root.transform.localRotation = Quaternion.Euler(0f, 180f, 0f) * root.transform.localRotation;
        }
    }

    private static void Configure2DSprites()
    {
        foreach (string path in new[] { "Assets/Sprites/FungalHive.png", "Assets/Sprites/FungalAssassin.png" })
        {
            TextureImporter ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) continue;
            ti.textureType = TextureImporterType.Sprite;
            ti.spriteImportMode = SpriteImportMode.Single;
            ti.spritePixelsPerUnit = 256f;
            var settings = new TextureImporterSettings();
            ti.ReadTextureSettings(settings);
            settings.spriteAlignment = (int)SpriteAlignment.Custom;
            settings.spritePivot = new Vector2(0.5f, 0.14f);
            ti.SetTextureSettings(settings);
            ti.mipmapEnabled = false;
            ti.SaveAndReimport();
        }
    }

    private static Material ConfigureEmissiveLit(
        string path,
        Shader sh,
        Color baseColor,
        float smoothness,
        Texture2D map,
        Texture2D normalMap,
        float normalStrength,
        Texture2D emMap,
        Color hdrEmission)
    {
        Material mat = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial(path, sh, baseColor, smoothness, map, normalMap, normalStrength);
        if (mat.HasProperty("_EmissionColor"))
        {
            mat.SetColor("_EmissionColor", hdrEmission);
            mat.EnableKeyword("_EMISSION");
        }
        if (emMap != null && mat.HasProperty("_EmissionMap"))
        {
            mat.SetTexture("_EmissionMap", emMap);
        }
        else if (map != null && emMap == null && mat.HasProperty("_EmissionMap"))
        {
            mat.SetTexture("_EmissionMap", map);
        }
        mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
        EditorUtility.SetDirty(mat);
        return mat;
    }

    private static void ApplyMaterials(GameObject obj, Dictionary<string, Material> mats, Material fallback)
    {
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
                    shared[i] = fallback;
                    changed = true;
                }
            }
            if (changed) r.sharedMaterials = shared;
        }
    }
}
#endif
