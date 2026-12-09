#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// <summary>
/// Configures BucketheadZombie.fbx, knitted sweater normal map, metallic bucket material,
/// 6-state BucketheadAnimatorController (including curled Tank BucketBlock), and rebuilds
/// Arena3D_Zombie_Buckethead.prefab in place preserving GUID dee266456fe0f464091132d91474fa79.
/// </summary>
public static class BucketheadZombieAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/BucketheadZombie";
    private const string TexturesDir = "Assets/Resources/Models/BucketheadZombie/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/BucketheadZombie/Materials";
    private const string AnimationsDir = "Assets/Resources/Animations";

    private const string FbxPath = "Assets/Resources/Models/BucketheadZombie/BucketheadZombie.fbx";
    private const string ControllerPath = "Assets/Resources/Animations/BucketheadAnimator.controller";
    private const string BucketPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Zombie_Buckethead.prefab";

    [MenuItem("Tools/Setup Buckethead Zombie 3D Model")]
    public static void SetupBucketheadZombie()
    {
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Models");
        ZombieAssetSetupUtil.EnsureFolder(ModelDir);
        ZombieAssetSetupUtil.EnsureFolder(TexturesDir);
        ZombieAssetSetupUtil.EnsureFolder(MaterialsDir);
        ZombieAssetSetupUtil.EnsureFolder(AnimationsDir);
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Prefabs/Arena3D");

        // 1. Textures & Woven Knit Sweater Normal Map
        Texture2D skinTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/BucketheadZombie_Skin_BaseColor.png", 1024);
        Texture2D suitTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/BucketheadZombie_Suit_BaseColor.png", 1024);
        Texture2D suitNormal = ZombieAssetSetupUtil.ConfigureNormalMap($"{TexturesDir}/BucketheadZombie_Suit_Normal.png", 1024);
        Texture2D eyeTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/BucketheadZombie_Eye_BaseColor.png", 512);

        // 2. Materials
        Shader urpLit = ZombieAssetSetupUtil.FindUrpLitShader();
        var mats = new Dictionary<string, Material>
        {
            ["BH_Skin_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Skin_Mat.mat", urpLit, Color.white, 0.38f, skinTex),
            ["BH_Suit_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Suit_Mat.mat", urpLit, Color.white, 0.18f, suitTex, suitNormal, 0.90f),
            ["BH_Eye_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Eye_Mat.mat", urpLit, Color.white, 0.88f, eyeTex),
            ["BH_Pants_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Pants_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#2C3946"), 0.22f),
            ["BH_Shoe_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Shoe_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#3E271E"), 0.42f),
            ["BH_Belt_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Belt_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#241914"), 0.48f),
            ["BH_Tie_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Tie_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#D92424"), 0.42f),
            ["BH_Collar_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Collar_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#EDF2F7"), 0.28f),
            ["BH_Dark_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Dark_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#181C18"), 0.35f),
            ["BH_Tooth_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Tooth_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#F2F0DB"), 0.60f),
            ["BH_Bucket_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Bucket_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#A6B3C2"), 0.64f, null, null, 0.85f, metallic: 0.82f),
            ["BH_Metal_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BH_Metal_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#C5D0DB"), 0.72f, null, null, 0.85f, metallic: 0.90f),
        };
        AssetDatabase.SaveAssets();

        // 3. Configure FBX Generic Avatar + 6 Animation Clips
        ModelImporter importer = AssetImporter.GetAtPath(FbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"BUCKETHEAD_SETUP_ERROR: ModelImporter missing at {FbxPath}");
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
                       || c.name.IndexOf("Block", StringComparison.OrdinalIgnoreCase) >= 0;
            c.loopTime = isLoop;
            c.loopPose = isLoop;
            configuredClips.Add(c);
        }
        importer.clipAnimations = configuredClips.ToArray();
        importer.SaveAndReimport();

        AnimationClip idleClip = null, walkClip = null, blockClip = null, slashRClip = null, slashLClip = null, slashBothClip = null;
        foreach (UnityEngine.Object asset in AssetDatabase.LoadAllAssetsAtPath(FbxPath))
        {
            if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "WalkShuffle", StringComparison.OrdinalIgnoreCase)) walkClip = clip;
                else if (string.Equals(clip.name, "BucketBlock", StringComparison.OrdinalIgnoreCase)) blockClip = clip;
                else if (string.Equals(clip.name, "AttackSlashR", StringComparison.OrdinalIgnoreCase)) slashRClip = clip;
                else if (string.Equals(clip.name, "AttackSlashL", StringComparison.OrdinalIgnoreCase)) slashLClip = clip;
                else if (string.Equals(clip.name, "AttackSlashBoth", StringComparison.OrdinalIgnoreCase)) slashBothClip = clip;
            }
        }

        if (idleClip == null || walkClip == null || blockClip == null || slashRClip == null || slashLClip == null || slashBothClip == null)
        {
            Debug.LogError($"BUCKETHEAD_SETUP_ERROR: Missing clips. Discovered=[{string.Join(", ", discoveredNames)}]");
            return;
        }

        // 4. Build BucketheadAnimator.controller
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null)
        {
            AssetDatabase.DeleteAsset(ControllerPath);
        }
        AnimatorController ctrl = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        ctrl.AddParameter("IsWalking", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("IsBlocking", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("SlashR", AnimatorControllerParameterType.Trigger);
        ctrl.AddParameter("SlashL", AnimatorControllerParameterType.Trigger);
        ctrl.AddParameter("SlashBoth", AnimatorControllerParameterType.Trigger);

        AnimatorStateMachine sm = ctrl.layers[0].stateMachine;
        AnimatorState sIdle = sm.AddState("Idle", new Vector3(240f, 60f, 0f)); sIdle.motion = idleClip; sm.defaultState = sIdle;
        AnimatorState sWalk = sm.AddState("WalkShuffle", new Vector3(240f, 160f, 0f)); sWalk.motion = walkClip;
        AnimatorState sBlock = sm.AddState("BucketBlock", new Vector3(240f, 260f, 0f)); sBlock.motion = blockClip;
        AnimatorState sSlashR = sm.AddState("AttackSlashR", new Vector3(540f, 40f, 0f)); sSlashR.motion = slashRClip;
        AnimatorState sSlashL = sm.AddState("AttackSlashL", new Vector3(540f, 140f, 0f)); sSlashL.motion = slashLClip;
        AnimatorState sSlashBoth = sm.AddState("AttackSlashBoth", new Vector3(540f, 240f, 0f)); sSlashBoth.motion = slashBothClip;

        var tToWalk = sIdle.AddTransition(sWalk); tToWalk.hasExitTime = false; tToWalk.duration = 0.12f; tToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");
        var tToIdle = sWalk.AddTransition(sIdle); tToIdle.hasExitTime = false; tToIdle.duration = 0.15f; tToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        var tAnyBlock = sm.AddAnyStateTransition(sBlock); tAnyBlock.hasExitTime = false; tAnyBlock.duration = 0.10f; tAnyBlock.canTransitionToSelf = false; tAnyBlock.AddCondition(AnimatorConditionMode.If, 0f, "IsBlocking");
        var tBlkToIdle = sBlock.AddTransition(sIdle); tBlkToIdle.hasExitTime = false; tBlkToIdle.duration = 0.14f; tBlkToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsBlocking"); tBlkToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");
        var tBlkToWalk = sBlock.AddTransition(sWalk); tBlkToWalk.hasExitTime = false; tBlkToWalk.duration = 0.14f; tBlkToWalk.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsBlocking"); tBlkToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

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

        // 5. Rebuild Arena3D_Zombie_Buckethead.prefab IN PLACE preserving GUID dee266456fe0f464091132d91474fa79
        GameObject bhFbx = AssetDatabase.LoadAssetAtPath<GameObject>(FbxPath);
        GameObject bhRoot = new GameObject("Arena3D_Zombie_Buckethead");
        try
        {
            BucketheadUnitAnimator bhAnim = bhRoot.AddComponent<BucketheadUnitAnimator>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(bhRoot.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -0.95f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(bhFbx);
            modelObj.name = "BucketheadZombieModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            Quaternion baseRot = modelObj.transform.localRotation;
            int tris = ApplyMaterials(modelObj, mats);

            float eyeZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "BH_Eye_R");
            float headZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "BH_Head");
            bool rotated180 = false;
            if (!float.IsNaN(eyeZ) && !float.IsNaN(headZ) && eyeZ < headZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
                rotated180 = true;
            }

            Avatar bhAvatar = AssetDatabase.LoadAssetAtPath<Avatar>(FbxPath);
            Animator anim = modelObj.GetComponent<Animator>() ?? modelObj.AddComponent<Animator>();
            anim.avatar = bhAvatar;
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            bhAnim.targetAnimator = anim;

            PrefabUtility.SaveAsPrefabAsset(bhRoot, BucketPrefabPath);
            string guid = AssetDatabase.AssetPathToGUID(BucketPrefabPath);

            Debug.Log(
                $"BUCKETHEAD_UNITY_SETUP_OK | guid={guid} | tris={tris} | " +
                $"avatarValid={(bhAvatar != null && bhAvatar.isValid)} | rotated180={rotated180} | " +
                $"clips=[{string.Join(", ", discoveredNames)}]");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(bhRoot);
        }

        AssetDatabase.SaveAssets();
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
        if (name.Contains("Bucket_Splat") || name.Contains("Tie")) return mats["BH_Tie_Mat"];
        if (name.Contains("Bucket_Handle") || name.Contains("Buckle")) return mats["BH_Metal_Mat"];
        if (name.Contains("Bucket")) return mats["BH_Bucket_Mat"];
        if (name.Contains("Belt")) return mats["BH_Belt_Mat"];
        if (name.Contains("Claws") || name.Contains("Tooth")) return mats["BH_Tooth_Mat"];
        if (name.Contains("Eye")) return mats["BH_Eye_Mat"];
        if (name.Contains("Mouth")) return mats["BH_Dark_Mat"];
        if (name.Contains("Collar")) return mats["BH_Collar_Mat"];
        if (name.Contains("Leg")) return mats["BH_Pants_Mat"];
        if (name.Contains("Shoe")) return mats["BH_Shoe_Mat"];
        if (name.Contains("Torso") || name.Contains("UpperArm")) return mats["BH_Suit_Mat"];
        return mats["BH_Skin_Mat"];
    }
}
#endif
