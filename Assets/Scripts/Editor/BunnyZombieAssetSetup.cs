#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// <summary>
/// Configures BunnyZombie.fbx, fleece hoodie normal map, BunnyAnimator.controller
/// (Idle, WalkShuffle, BunnySlide, AttackSlashR/L/Both), and rebuilds
/// Arena3D_Zombie_Bunny.prefab in place preserving GUID 6c530a493ec71de4cb702599a94b9e11.
/// </summary>
public static class BunnyZombieAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/BunnyZombie";
    private const string TexturesDir = "Assets/Resources/Models/BunnyZombie/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/BunnyZombie/Materials";
    private const string AnimationsDir = "Assets/Resources/Animations";

    private const string FbxPath = "Assets/Resources/Models/BunnyZombie/BunnyZombie.fbx";
    private const string ControllerPath = "Assets/Resources/Animations/BunnyAnimator.controller";
    private const string BunnyPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Zombie_Bunny.prefab";

    [MenuItem("Tools/Setup Bunny Zombie 3D Model")]
    public static void SetupBunnyZombie()
    {
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Models");
        ZombieAssetSetupUtil.EnsureFolder(ModelDir);
        ZombieAssetSetupUtil.EnsureFolder(TexturesDir);
        ZombieAssetSetupUtil.EnsureFolder(MaterialsDir);
        ZombieAssetSetupUtil.EnsureFolder(AnimationsDir);
        ZombieAssetSetupUtil.EnsureFolder("Assets/Resources/Prefabs/Arena3D");

        // 1. Textures & Fleece Normal Map
        Texture2D skinTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/BunnyZombie_Skin_BaseColor.png", 1024);
        Texture2D suitTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/BunnyZombie_Suit_BaseColor.png", 1024);
        Texture2D suitNormal = ZombieAssetSetupUtil.ConfigureNormalMap($"{TexturesDir}/BunnyZombie_Suit_Normal.png", 1024);
        Texture2D eyeTex = ZombieAssetSetupUtil.ConfigureTexture($"{TexturesDir}/BunnyZombie_Eye_BaseColor.png", 512);

        // 2. Materials
        Shader urpLit = ZombieAssetSetupUtil.FindUrpLitShader();
        var mats = new Dictionary<string, Material>
        {
            ["BZ_Skin_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Skin_Mat.mat", urpLit, Color.white, 0.38f, skinTex),
            ["BZ_Suit_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Suit_Mat.mat", urpLit, Color.white, 0.18f, suitTex, suitNormal, 0.85f),
            ["BZ_Eye_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Eye_Mat.mat", urpLit, Color.white, 0.88f, eyeTex),
            ["BZ_Pants_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Pants_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#1C2434"), 0.24f),
            ["BZ_Orange_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Orange_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#EE5A18"), 0.42f),
            ["BZ_White_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_White_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#F0F4F8"), 0.28f),
            ["BZ_Pink_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Pink_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#FF78B8"), 0.36f),
            ["BZ_Dark_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Dark_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#181C18"), 0.35f),
            ["BZ_Tooth_Mat"] = ZombieAssetSetupUtil.CreateOrUpdateLitMaterial($"{MaterialsDir}/BZ_Tooth_Mat.mat", urpLit, ZombieAssetSetupUtil.ParseHex("#F2F0DB"), 0.60f),
        };
        AssetDatabase.SaveAssets();

        // 3. Configure FBX Generic Avatar + 6 Animation Clips
        ModelImporter importer = AssetImporter.GetAtPath(FbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"BUNNY_SETUP_ERROR: ModelImporter missing at {FbxPath}");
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
            bool isSlideEntry = string.Equals(c.name, "BunnySlideEntry", StringComparison.OrdinalIgnoreCase);
            bool isLoop = !isSlideEntry && (
                          c.name.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0
                       || c.name.IndexOf("Walk", StringComparison.OrdinalIgnoreCase) >= 0
                       || string.Equals(c.name, "BunnySlide", StringComparison.OrdinalIgnoreCase));
            c.loopTime = isLoop;
            c.loopPose = isLoop;
            configuredClips.Add(c);
        }
        importer.clipAnimations = configuredClips.ToArray();
        importer.SaveAndReimport();

        AnimationClip idleClip = null, walkClip = null, slideEntryClip = null, slideClip = null, slashRClip = null, slashLClip = null, slashBothClip = null;
        foreach (UnityEngine.Object asset in AssetDatabase.LoadAllAssetsAtPath(FbxPath))
        {
            if (asset is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "WalkShuffle", StringComparison.OrdinalIgnoreCase)) walkClip = clip;
                else if (string.Equals(clip.name, "BunnySlideEntry", StringComparison.OrdinalIgnoreCase)) slideEntryClip = clip;
                else if (string.Equals(clip.name, "BunnySlide", StringComparison.OrdinalIgnoreCase)) slideClip = clip;
                else if (string.Equals(clip.name, "AttackSlashR", StringComparison.OrdinalIgnoreCase)) slashRClip = clip;
                else if (string.Equals(clip.name, "AttackSlashL", StringComparison.OrdinalIgnoreCase)) slashLClip = clip;
                else if (string.Equals(clip.name, "AttackSlashBoth", StringComparison.OrdinalIgnoreCase)) slashBothClip = clip;
            }
        }

        if (idleClip == null || walkClip == null || slideClip == null || slashRClip == null || slashLClip == null || slashBothClip == null)
        {
            Debug.LogError($"BUNNY_SETUP_ERROR: Missing clips. Discovered=[{string.Join(", ", discoveredNames)}]");
            return;
        }

        // 4. Build BunnyAnimator.controller
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null)
        {
            AssetDatabase.DeleteAsset(ControllerPath);
        }
        AnimatorController ctrl = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        ctrl.AddParameter("IsWalking", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("IsSliding", AnimatorControllerParameterType.Bool);
        ctrl.AddParameter("SlashR", AnimatorControllerParameterType.Trigger);
        ctrl.AddParameter("SlashL", AnimatorControllerParameterType.Trigger);
        ctrl.AddParameter("SlashBoth", AnimatorControllerParameterType.Trigger);

        AnimatorStateMachine sm = ctrl.layers[0].stateMachine;
        AnimatorState sIdle = sm.AddState("Idle", new Vector3(240f, 60f, 0f)); sIdle.motion = idleClip; sm.defaultState = sIdle;
        AnimatorState sWalk = sm.AddState("WalkShuffle", new Vector3(240f, 160f, 0f)); sWalk.motion = walkClip;
        AnimatorState sSlideEntry = sm.AddState("BunnySlideEntry", new Vector3(240f, 250f, 0f)); sSlideEntry.motion = slideEntryClip != null ? slideEntryClip : slideClip;
        AnimatorState sSlide = sm.AddState("BunnySlide", new Vector3(240f, 340f, 0f)); sSlide.motion = slideClip;
        AnimatorState sSlashR = sm.AddState("AttackSlashR", new Vector3(540f, 40f, 0f)); sSlashR.motion = slashRClip;
        AnimatorState sSlashL = sm.AddState("AttackSlashL", new Vector3(540f, 140f, 0f)); sSlashL.motion = slashLClip;
        AnimatorState sSlashBoth = sm.AddState("AttackSlashBoth", new Vector3(540f, 240f, 0f)); sSlashBoth.motion = slashBothClip;

        var tToWalk = sIdle.AddTransition(sWalk); tToWalk.hasExitTime = false; tToWalk.duration = 0.08f; tToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");
        var tToIdle = sWalk.AddTransition(sIdle); tToIdle.hasExitTime = false; tToIdle.duration = 0.12f; tToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        foreach (AnimatorState src in new[] { sIdle, sWalk, sSlashR, sSlashL, sSlashBoth })
        {
            var tToEntry = src.AddTransition(sSlideEntry);
            tToEntry.hasExitTime = false;
            tToEntry.duration = 0.05f;
            tToEntry.AddCondition(AnimatorConditionMode.If, 0f, "IsSliding");
        }
        var tEntryToSlide = sSlideEntry.AddTransition(sSlide);
        tEntryToSlide.hasExitTime = true;
        tEntryToSlide.exitTime = 0.85f;
        tEntryToSlide.duration = 0.08f;
        tEntryToSlide.AddCondition(AnimatorConditionMode.If, 0f, "IsSliding");

        foreach (AnimatorState slideState in new[] { sSlideEntry, sSlide })
        {
            var tOutIdle = slideState.AddTransition(sIdle);
            tOutIdle.hasExitTime = false;
            tOutIdle.duration = 0.12f;
            tOutIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsSliding");
            tOutIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

            var tOutWalk = slideState.AddTransition(sWalk);
            tOutWalk.hasExitTime = false;
            tOutWalk.duration = 0.12f;
            tOutWalk.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsSliding");
            tOutWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");
        }

        foreach (var pair in new[] { (sSlashR, "SlashR"), (sSlashL, "SlashL"), (sSlashBoth, "SlashBoth") })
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

        // 5. Rebuild Arena3D_Zombie_Bunny.prefab IN PLACE preserving GUID 6c530a493ec71de4cb702599a94b9e11
        GameObject bzFbx = AssetDatabase.LoadAssetAtPath<GameObject>(FbxPath);
        GameObject bzRoot = new GameObject("Arena3D_Zombie_Bunny");
        try
        {
            BunnyUnitAnimator bzAnim = bzRoot.AddComponent<BunnyUnitAnimator>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(bzRoot.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -0.95f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(bzFbx);
            modelObj.name = "BunnyZombieModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            Quaternion baseRot = modelObj.transform.localRotation;
            int tris = ApplyMaterials(modelObj, mats);

            float eyeZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "BZ_Eye_R");
            float headZ = ZombieAssetSetupUtil.GetPartCenterZ(modelObj, "BZ_Head");
            bool rotated180 = false;
            if (!float.IsNaN(eyeZ) && !float.IsNaN(headZ) && eyeZ < headZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
                rotated180 = true;
            }

            Avatar bzAvatar = AssetDatabase.LoadAssetAtPath<Avatar>(FbxPath);
            Animator anim = modelObj.GetComponent<Animator>() ?? modelObj.AddComponent<Animator>();
            anim.avatar = bzAvatar;
            anim.runtimeAnimatorController = ctrl;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            bzAnim.targetAnimator = anim;

            PrefabUtility.SaveAsPrefabAsset(bzRoot, BunnyPrefabPath);
            string guid = AssetDatabase.AssetPathToGUID(BunnyPrefabPath);

            Debug.Log(
                $"BUNNY_UNITY_SETUP_OK | guid={guid} | tris={tris} | " +
                $"avatarValid={(bzAvatar != null && bzAvatar.isValid)} | rotated180={rotated180} | " +
                $"clips=[{string.Join(", ", discoveredNames)}]");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(bzRoot);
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
        if (name.Contains("EarInner")) return mats["BZ_Pink_Mat"];
        if (name.Contains("EarOuter") || name.Contains("Drawstrings") || name.Contains("Tail") || name.Contains("PantStripe") || name.Contains("ShoeSole")) return mats["BZ_White_Mat"];
        if (name.Contains("BrowBand") || name.Contains("ChestBib") || name.Contains("WristCuff") || name.Contains("Shoe_")) return mats["BZ_Orange_Mat"];
        if (name.Contains("Claws") || name.Contains("Tooth")) return mats["BZ_Tooth_Mat"];
        if (name.Contains("Eye")) return mats["BZ_Eye_Mat"];
        if (name.Contains("Mouth")) return mats["BZ_Dark_Mat"];
        if (name.Contains("Leg")) return mats["BZ_Pants_Mat"];
        if (name.Contains("Torso") || name.Contains("UpperArm") || name.Contains("Hood")) return mats["BZ_Suit_Mat"];
        return mats["BZ_Skin_Mat"];
    }
}
#endif
