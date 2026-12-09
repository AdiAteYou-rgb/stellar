#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Configures the imported 3D Normal Zombie, POV Arm, and Wind Trail FBXs, PNG textures,
/// URP Lit/Transparent Unlit materials, Generic Avatar, 6-state NormalZombieAnimatorController,
/// and builds Arena3D_Zombie_Normal, Arena3D_ZombieHands_POV, and ArenaFX_FeralLungeWind prefabs.
/// </summary>
public static class NormalZombieAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/NormalZombie";
    private const string TexturesDir = "Assets/Resources/Models/NormalZombie/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/NormalZombie/Materials";
    private const string AnimationsDir = "Assets/Resources/Animations";

    private const string ZombieFbxPath = "Assets/Resources/Models/NormalZombie/NormalZombie.fbx";
    private const string PovArmFbxPath = "Assets/Resources/Models/NormalZombie/ZombieArm_Pov.fbx";
    private const string WindTrailFbxPath = "Assets/Resources/Models/NormalZombie/ZombieWindTrail.fbx";

    private const string ControllerPath = "Assets/Resources/Animations/NormalZombieAnimator.controller";
    private const string ZombiePrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Zombie_Normal.prefab";
    private const string HandsPovPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_ZombieHands_POV.prefab";
    private const string WindPrefabPath = "Assets/Resources/Prefabs/Arena3D/FX/ArenaFX_FeralLungeWind.prefab";

    [MenuItem("Tools/Setup Normal Zombie 3D Model & FX")]
    public static void SetupNormalZombie()
    {
        EnsureFolder("Assets/Resources/Models");
        EnsureFolder(ModelDir);
        EnsureFolder(TexturesDir);
        EnsureFolder(MaterialsDir);
        EnsureFolder(AnimationsDir);
        EnsureFolder("Assets/Resources/Prefabs/Arena3D");
        EnsureFolder("Assets/Resources/Prefabs/Arena3D/FX");

        // 1. Configure Textures (including Woven Knit Sweater Normal Map!)
        Texture2D skinTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/NormalZombie_Skin_BaseColor.png", maxSize: 1024);
        Texture2D suitTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/NormalZombie_Suit_BaseColor.png", maxSize: 1024);
        Texture2D suitNormal = ZombieAssetSetupUtil.ConfigureNormalMap($"{TexturesDir}/NormalZombie_Suit_Normal.png", maxSize: 1024);
        Texture2D eyeTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/NormalZombie_Eye_BaseColor.png", maxSize: 512);

        // 2. Create/Update URP Materials
        Shader urpLit = ZombieAssetSetupUtil.FindUrpLitShader();
        Shader urpUnlit = ZombieAssetSetupUtil.FindUrpUnlitShader();

        var mats = new Dictionary<string, Material>
        {
            ["NZ_Skin_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Skin_Mat.mat", urpLit, Color.white, 0.38f, skinTex),
            ["NZ_Suit_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Suit_Mat.mat", urpLit, Color.white, 0.18f, suitTex, suitNormal, 0.90f),
            ["NZ_Cuff_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Cuff_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#591A80"), 0.20f, suitTex, suitNormal, 0.90f),
            ["NZ_Eye_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Eye_Mat.mat", urpLit, Color.white, 0.88f, eyeTex),
            ["NZ_Pants_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Pants_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#2C3B4E"), 0.22f),
            ["NZ_Shoe_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Shoe_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#452A1F"), 0.42f),
            ["NZ_Tie_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Tie_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#D92424"), 0.42f),
            ["NZ_Collar_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Collar_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#EDF2F7"), 0.28f),
            ["NZ_Dark_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Dark_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#181C18"), 0.35f),
            ["NZ_Tooth_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/NZ_Tooth_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#F2F0DB"), 0.60f),
            ["NZ_WindRibbon_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateUnlitMaterial($"{MaterialsDir}/NZ_WindRibbon_Mat.mat", urpUnlit, new Color(0.81f, 0.97f, 1.0f, 0.56f), transparent: true),
            ["NZ_WindCone_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateUnlitMaterial($"{MaterialsDir}/NZ_WindCone_Mat.mat", urpUnlit, new Color(0.88f, 0.98f, 1.0f, 0.34f), transparent: true),
        };
        AssetDatabase.SaveAssets();

        // 3. Import Wind Trail & Build ArenaFX_FeralLungeWind.prefab
        ConfigureStaticFbx(WindTrailFbxPath, mats);
        GameObject windFbx = AssetDatabase.LoadAssetAtPath<GameObject>(WindTrailFbxPath);
        GameObject windRoot = new GameObject("ArenaFX_FeralLungeWind");
        try
        {
            GameObject windPivot = (GameObject)PrefabUtility.InstantiatePrefab(windFbx);
            windPivot.name = "WindPivot";
            windPivot.transform.SetParent(windRoot.transform, false);
            ApplyMaterials(windPivot, mats);
            // In Blender, ribbons trail toward +Y, which exports to -Z in Unity; guarantee trailing -Z
            Quaternion wBaseRot = windPivot.transform.localRotation;
            float rZ = GetPartCenterZ(windPivot, "Wind_Cones");
            if (!float.IsNaN(rZ) && rZ > 0.1f)
            {
                windPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f) * wBaseRot;
            }
            windRoot.AddComponent<FeralLungeWindFx>();
            PrefabUtility.SaveAsPrefabAsset(windRoot, WindPrefabPath);
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(windRoot);
        }

        // 4. Configure NormalZombie.fbx (Generic rig + 6 clips)
        ModelImporter nzImporter = AssetImporter.GetAtPath(ZombieFbxPath) as ModelImporter;
        if (nzImporter == null)
        {
            Debug.LogError($"ZOMBIE_SETUP_ERROR: ModelImporter missing at {ZombieFbxPath}");
            return;
        }
        nzImporter.animationType = ModelImporterAnimationType.Generic;
        nzImporter.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        nzImporter.importAnimation = true;
        nzImporter.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        RemapMaterials(nzImporter, mats);
        nzImporter.SaveAndReimport();

        ModelImporterClipAnimation[] defaults = nzImporter.defaultClipAnimations;
        var discoveredNames = new List<string>();
        var configuredClips = new List<ModelImporterClipAnimation>();
        for (int i = 0; i < defaults.Length; i++)
        {
            ModelImporterClipAnimation c = defaults[i];
            discoveredNames.Add(c.name);
            bool isLoop = c.name.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0
                       || c.name.IndexOf("Walk", StringComparison.OrdinalIgnoreCase) >= 0;
            c.loopTime = isLoop;
            c.loopPose = isLoop;
            configuredClips.Add(c);
        }
        nzImporter.clipAnimations = configuredClips.ToArray();
        nzImporter.SaveAndReimport();

        AnimationClip idleClip = null, walkClip = null, lungeClip = null, slashRClip = null, slashLClip = null, slashBothClip = null;
        foreach (UnityEngine.Object asset in AssetDatabase.LoadAllAssetsAtPath(ZombieFbxPath))
        {
            if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "WalkShuffle", StringComparison.OrdinalIgnoreCase)) walkClip = clip;
                else if (string.Equals(clip.name, "FeralLunge", StringComparison.OrdinalIgnoreCase)) lungeClip = clip;
                else if (string.Equals(clip.name, "AttackSlashR", StringComparison.OrdinalIgnoreCase)) slashRClip = clip;
                else if (string.Equals(clip.name, "AttackSlashL", StringComparison.OrdinalIgnoreCase)) slashLClip = clip;
                else if (string.Equals(clip.name, "AttackSlashBoth", StringComparison.OrdinalIgnoreCase)) slashBothClip = clip;
            }
        }

        if (idleClip == null || walkClip == null || lungeClip == null || slashRClip == null || slashLClip == null || slashBothClip == null)
        {
            Debug.LogError($"ZOMBIE_SETUP_ERROR: Missing clips. Discovered=[{string.Join(", ", discoveredNames)}]");
            return;
        }

        // 5. Build NormalZombieAnimator.controller
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null)
        {
            AssetDatabase.DeleteAsset(ControllerPath);
        }
        AnimatorController ctrl = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        ctrl.AddParameter("IsWalking", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("IsLunging", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("SlashR", AnimatorControllerParameterType.Trigger);
        ctrl.AddParameter("SlashL", AnimatorControllerParameterType.Trigger);
        ctrl.AddParameter("SlashBoth", AnimatorControllerParameterType.Trigger);

        AnimatorStateMachine sm = ctrl.layers[0].stateMachine;
        AnimatorState sIdle = sm.AddState("Idle", new Vector3(240f, 60f, 0f)); sIdle.motion = idleClip; sm.defaultState = sIdle;
        AnimatorState sWalk = sm.AddState("WalkShuffle", new Vector3(240f, 160f, 0f)); sWalk.motion = walkClip;
        AnimatorState sLunge = sm.AddState("FeralLunge", new Vector3(240f, 260f, 0f)); sLunge.motion = lungeClip;
        AnimatorState sSlashR = sm.AddState("AttackSlashR", new Vector3(540f, 40f, 0f)); sSlashR.motion = slashRClip;
        AnimatorState sSlashL = sm.AddState("AttackSlashL", new Vector3(540f, 140f, 0f)); sSlashL.motion = slashLClip;
        AnimatorState sSlashBoth = sm.AddState("AttackSlashBoth", new Vector3(540f, 240f, 0f)); sSlashBoth.motion = slashBothClip;

        var tToWalk = sIdle.AddTransition(sWalk); tToWalk.hasExitTime = false; tToWalk.duration = 0.12f; tToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");
        var tToIdle = sWalk.AddTransition(sIdle); tToIdle.hasExitTime = false; tToIdle.duration = 0.15f; tToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        var tAnyLunge = sm.AddAnyStateTransition(sLunge); tAnyLunge.hasExitTime = false; tAnyLunge.duration = 0.06f; tAnyLunge.canTransitionToSelf = false; tAnyLunge.AddCondition(AnimatorConditionMode.If, 0f, "IsLunging");
        var tLungeToIdle = sLunge.AddTransition(sIdle); tLungeToIdle.hasExitTime = false; tLungeToIdle.duration = 0.14f; tLungeToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsLunging"); tLungeToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");
        var tLungeToWalk = sLunge.AddTransition(sWalk); tLungeToWalk.hasExitTime = false; tLungeToWalk.duration = 0.14f; tLungeToWalk.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsLunging"); tLungeToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        foreach (var pair in new[] { (sSlashR, "SlashR"), (sSlashL, "SlashL"), (sSlashBoth, "SlashBoth") })
        {
            var anyTr = sm.AddAnyStateTransition(pair.Item1);
            anyTr.hasExitTime = false; anyTr.duration = 0.05f; anyTr.canTransitionToSelf = true;
            anyTr.AddCondition(AnimatorConditionMode.If, 0f, pair.Item2);

            var backIdle = pair.Item1.AddTransition(sIdle);
            backIdle.hasExitTime = true; backIdle.exitTime = 0.92f; backIdle.duration = 0.10f;
            backIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

            var backWalk = pair.Item1.AddTransition(sWalk);
            backWalk.hasExitTime = true; backWalk.exitTime = 0.92f; backWalk.duration = 0.10f;
            backWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");
        }
        EditorUtility.SetDirty(ctrl);
        AssetDatabase.SaveAssets();

        // 6. Rebuild Arena3D_Zombie_Normal.prefab IN PLACE (preserving GUID 7242a45c2eae08a42996b210e19b8f69)
        GameObject nzFbx = AssetDatabase.LoadAssetAtPath<GameObject>(ZombieFbxPath);
        GameObject windPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(WindPrefabPath);
        GameObject nzRoot = new GameObject("Arena3D_Zombie_Normal");
        string nzGuid;
        int nzTris;
        bool rotated180 = false;
        try
        {
            NormalZombieUnitAnimator nzAnim = nzRoot.AddComponent<NormalZombieUnitAnimator>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(nzRoot.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -0.95f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(nzFbx);
            modelObj.name = "NormalZombieModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            Quaternion baseRot = modelObj.transform.localRotation;
            nzTris = ApplyMaterials(modelObj, mats);

            float eyeZ = GetPartCenterZ(modelObj, "NZ_Eye_R");
            float headZ = GetPartCenterZ(modelObj, "NZ_Head");
            if (!float.IsNaN(eyeZ) && !float.IsNaN(headZ) && eyeZ < headZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
                rotated180 = true;
            }

            Avatar nzAvatar = AssetDatabase.LoadAssetAtPath<Avatar>(ZombieFbxPath);
            Animator anim = modelObj.GetComponent<Animator>() ?? modelObj.AddComponent<Animator>();
            anim.avatar = nzAvatar;
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            nzAnim.targetAnimator = anim;

            if (windPrefab != null)
            {
                GameObject windInst = (GameObject)PrefabUtility.InstantiatePrefab(windPrefab);
                windInst.name = "FeralLungeWindTrail";
                windInst.transform.SetParent(nzRoot.transform, false);
                windInst.transform.localPosition = new Vector3(0f, 0.05f, -0.35f);
                windInst.transform.localRotation = Quaternion.identity;
                windInst.SetActive(false);
                nzAnim.windTrailObject = windInst;
            }

            PrefabUtility.SaveAsPrefabAsset(nzRoot, ZombiePrefabPath);
            nzGuid = AssetDatabase.AssetPathToGUID(ZombiePrefabPath);

            Debug.Log(
                $"ZOMBIE_UNITY_SETUP_OK | guid={nzGuid} | tris={nzTris} | " +
                $"avatarValid={(nzAvatar != null && nzAvatar.isValid)} | rotated180={rotated180} | " +
                $"clips=[{string.Join(", ", discoveredNames)}]");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(nzRoot);
        }

        // 7. Build Dual-Hand Arena3D_ZombieHands_POV.prefab
        ConfigureStaticFbx(PovArmFbxPath, mats);
        GameObject povFbx = AssetDatabase.LoadAssetAtPath<GameObject>(PovArmFbxPath);
        GameObject handsRoot = new GameObject("Arena3D_ZombieHands_POV");
        try
        {
            ZombieHandsPovController handsCtrl = handsRoot.AddComponent<ZombieHandsPovController>();

            GameObject rightPivot = new GameObject("RightHandPivot");
            rightPivot.transform.SetParent(handsRoot.transform, false);
            rightPivot.transform.localPosition = new Vector3(0.39f, -0.27f, 0.52f);
            rightPivot.transform.localRotation = Quaternion.Euler(8f, -14f, 10f);
            GameObject rArm = (GameObject)PrefabUtility.InstantiatePrefab(povFbx);
            rArm.name = "RightArmMesh";
            rArm.transform.SetParent(rightPivot.transform, false);
            ApplyMaterials(rArm, mats);
            EnsureOrientedForward(rArm, "PovArm_Claws", "PovArm_Sleeve");

            GameObject leftPivot = new GameObject("LeftHandPivot");
            leftPivot.transform.SetParent(handsRoot.transform, false);
            leftPivot.transform.localPosition = new Vector3(-0.39f, -0.27f, 0.52f);
            leftPivot.transform.localRotation = Quaternion.Euler(8f, 14f, -10f);
            leftPivot.transform.localScale = new Vector3(-1f, 1f, 1f);
            GameObject lArm = (GameObject)PrefabUtility.InstantiatePrefab(povFbx);
            lArm.name = "LeftArmMesh";
            lArm.transform.SetParent(leftPivot.transform, false);
            ApplyMaterials(lArm, mats);
            EnsureOrientedForward(lArm, "PovArm_Claws", "PovArm_Sleeve");

            handsCtrl.leftHandPivot = leftPivot.transform;
            handsCtrl.rightHandPivot = rightPivot.transform;

            PrefabUtility.SaveAsPrefabAsset(handsRoot, HandsPovPrefabPath);
            Debug.Log("ZOMBIE_HANDS_POV_OK | saved=" + HandsPovPrefabPath);
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(handsRoot);
        }

        AssetDatabase.SaveAssets();
    }

    private static void EnsureOrientedForward(GameObject obj, string frontPart, string backPart)
    {
        float fz = GetPartCenterZ(obj, frontPart);
        float bz = GetPartCenterZ(obj, backPart);
        if (!float.IsNaN(fz) && !float.IsNaN(bz) && fz < bz)
        {
            obj.transform.localRotation = Quaternion.Euler(0f, 180f, 0f) * obj.transform.localRotation;
        }
    }

    private static void ConfigureStaticFbx(string fbxPath, Dictionary<string, Material> mats)
    {
        ModelImporter importer = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
        if (importer == null) return;
        importer.animationType = ModelImporterAnimationType.None;
        importer.importAnimation = false;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        RemapMaterials(importer, mats);
        importer.SaveAndReimport();
    }

    private static void RemapMaterials(ModelImporter importer, Dictionary<string, Material> mats)
    {
        foreach (var kvp in mats)
        {
            var id = new AssetImporter.SourceAssetIdentifier(typeof(Material), kvp.Key);
            importer.RemoveRemap(id);
            importer.AddRemap(id, kvp.Value);
        }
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
        if (name.Contains("Wind_Ribbon")) return mats["NZ_WindRibbon_Mat"];
        if (name.Contains("Wind_Cone")) return mats["NZ_WindCone_Mat"];
        if (name.Contains("Claws") || name.Contains("Tooth")) return mats["NZ_Tooth_Mat"];
        if (name.Contains("Eye")) return mats["NZ_Eye_Mat"];
        if (name.Contains("Hair") || name.Contains("Mouth")) return mats["NZ_Dark_Mat"];
        if (name.Contains("Tie")) return mats["NZ_Tie_Mat"];
        if (name.Contains("Collar")) return mats["NZ_Collar_Mat"];
        if (name.Contains("Leg")) return mats["NZ_Pants_Mat"];
        if (name.Contains("Shoe")) return mats["NZ_Shoe_Mat"];
        if (name.Contains("Cuff")) return mats["NZ_Cuff_Mat"];
        if (name.Contains("Torso") || name.Contains("UpperArm") || name.Contains("Sleeve")) return mats["NZ_Suit_Mat"];
        return mats["NZ_Skin_Mat"];
    }

    private static float GetPartCenterZ(GameObject root, string partName)
    {
        foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
        {
            if (string.Equals(t.name, partName, StringComparison.Ordinal))
            {
                return t.TryGetComponent<Renderer>(out var r) ? r.bounds.center.z : t.position.z;
            }
        }
        return float.NaN;
    }

    private static Texture2D ConfigureTexture(string path, int maxSize)
    {
        TextureImporter ti = AssetImporter.GetAtPath(path) as TextureImporter;
        if (ti != null)
        {
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.maxTextureSize = maxSize;
            ti.wrapMode = TextureWrapMode.Clamp;
            ti.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    private static Shader FindUrpLitShader()
    {
        return Shader.Find("Universal Render Pipeline/Lit")
            ?? GraphicsSettings.defaultRenderPipeline?.defaultShader
            ?? Shader.Find("Standard");
    }

    private static Shader FindUrpUnlitShader()
    {
        return Shader.Find("Universal Render Pipeline/Unlit")
            ?? Shader.Find("Unlit/Color")
            ?? Shader.Find("Sprites/Default")
            ?? FindUrpLitShader();
    }

    private static Material CreateOrUpdateLitMaterial(string path, Shader sh, Color baseColor, float smoothness, Texture2D baseMap = null)
    {
        Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (mat == null) { mat = new Material(sh); AssetDatabase.CreateAsset(mat, path); }
        else if (mat.shader != sh) mat.shader = sh;

        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", baseColor);
        if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", baseMap);
        if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
        if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0f);
        EditorUtility.SetDirty(mat);
        return mat;
    }

    private static Material CreateOrUpdateUnlitMaterial(string path, Shader sh, Color rgba, bool transparent)
    {
        Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (mat == null) { mat = new Material(sh); AssetDatabase.CreateAsset(mat, path); }
        else if (mat.shader != sh) mat.shader = sh;

        mat.color = rgba;
        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", rgba);
        if (transparent)
        {
            if (mat.HasProperty("_Surface")) mat.SetFloat("_Surface", 1f);
            if (mat.HasProperty("_Blend")) mat.SetFloat("_Blend", 0f);
            if (mat.HasProperty("_SrcBlend")) mat.SetFloat("_SrcBlend", (float)BlendMode.SrcAlpha);
            if (mat.HasProperty("_DstBlend")) mat.SetFloat("_DstBlend", (float)BlendMode.OneMinusSrcAlpha);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 0f);
            mat.DisableKeyword("_ALPHATEST_ON");
            mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = 3000;
        }
        EditorUtility.SetDirty(mat);
        return mat;
    }

    private static Color ParseHex(string hex) => ColorUtility.TryParseHtmlString(hex, out Color c) ? c : Color.white;

    private static void EnsureFolder(string folderPath)
    {
        if (AssetDatabase.IsValidFolder(folderPath)) return;
        string parent = Path.GetDirectoryName(folderPath)?.Replace('\\', '/');
        string leaf = Path.GetFileName(folderPath);
        if (!string.IsNullOrEmpty(parent) && !string.IsNullOrEmpty(leaf))
        {
            if (!AssetDatabase.IsValidFolder(parent)) EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, leaf);
        }
    }
}
#endif
