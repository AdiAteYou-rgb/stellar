#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Configures imported Bamboo Cannon Titan + Attack FBXs, PNG textures, URP Lit/Unlit materials,
/// Generic Avatar, 4-state BambooCannonAnimatorController, and builds Arena3D + FX prefabs.
/// </summary>
public static class BambooCannonAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/BambooCannon";
    private const string TexturesDir = "Assets/Resources/Models/BambooCannon/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/BambooCannon/Materials";
    private const string AnimationsDir = "Assets/Resources/Animations";

    private const string TitanFbxPath = "Assets/Resources/Models/BambooCannon/BambooCannon.fbx";
    private const string PovFbxPath = "Assets/Resources/Models/BambooCannon/BambooCannon_Pov.fbx";
    private const string SlugFbxPath = "Assets/Resources/Models/BambooCannon/BambooSlug.fbx";
    private const string MortarFbxPath = "Assets/Resources/Models/BambooCannon/BambooMortarShell.fbx";
    private const string BlastFbxPath = "Assets/Resources/Models/BambooCannon/BambooBlastModel.fbx";

    private const string ControllerPath = "Assets/Resources/Animations/BambooCannonAnimator.controller";
    private const string TitanPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Plant_BambooCannon.prefab";
    private const string PovPrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_BambooCannon_POV.prefab";
    private const string SlugPrefabPath = "Assets/Resources/Prefabs/Arena3D/FX/ArenaFX_BambooSlug.prefab";
    private const string MortarPrefabPath = "Assets/Resources/Prefabs/Arena3D/FX/ArenaFX_BambooMortarShell.prefab";
    private const string BlastPrefabPath = "Assets/Resources/Prefabs/Arena3D/FX/ArenaFX_BambooBlast.prefab";

    [MenuItem("Tools/Setup Bamboo Cannon 3D Model & Attacks")]
    public static void SetupBambooCannon()
    {
        EnsureFolder("Assets/Resources/Models");
        EnsureFolder(ModelDir);
        EnsureFolder(TexturesDir);
        EnsureFolder(MaterialsDir);
        EnsureFolder(AnimationsDir);
        EnsureFolder("Assets/Resources/Prefabs/Arena3D");
        EnsureFolder("Assets/Resources/Prefabs/Arena3D/FX");

        // 1. Configure Textures
        Texture2D barrelTex = ConfigureTexture($"{TexturesDir}/BambooCannon_Barrel_BaseColor.png", maxSize: 1024);
        Texture2D woodTex = ConfigureTexture($"{TexturesDir}/BambooCannon_Wood_BaseColor.png", maxSize: 512);
        Texture2D brassTex = ConfigureTexture($"{TexturesDir}/BambooCannon_Metal_BaseColor.png", maxSize: 512);
        Texture2D foliageTex = ConfigureTexture($"{TexturesDir}/BambooCannon_Foliage_BaseColor.png", maxSize: 512);
        Texture2D eyeTex = ConfigureTexture($"{TexturesDir}/BambooCannon_Eye_BaseColor.png", maxSize: 512);

        // 2. Create/Update URP Lit & Unlit Materials
        Shader urpLit = FindUrpLitShader();
        Shader urpUnlit = FindUrpUnlitShader();

        var mats = new Dictionary<string, Material>
        {
            ["BC_Barrel_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_Barrel_Mat.mat", urpLit, Color.white, smoothness: 0.45f, metallic: 0f, baseMap: barrelTex),

            ["BC_Wood_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_Wood_Mat.mat", urpLit, Color.white, smoothness: 0.28f, metallic: 0f, baseMap: woodTex),

            ["BC_Brass_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_Brass_Mat.mat", urpLit, Color.white, smoothness: 0.72f, metallic: 0.78f, baseMap: brassTex),

            ["BC_Foliage_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_Foliage_Mat.mat", urpLit, Color.white, smoothness: 0.45f, metallic: 0f, baseMap: foliageTex),

            ["BC_Eye_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_Eye_Mat.mat", urpLit, Color.white, smoothness: 0.90f, metallic: 0f, baseMap: eyeTex),

            ["BC_Brow_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_Brow_Mat.mat", urpLit, ParseHex("#12421B"), smoothness: 0.55f, metallic: 0f),

            ["BC_Bore_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_Bore_Mat.mat", urpLit, ParseHex("#090B08"), smoothness: 0.10f, metallic: 0f),

            ["BC_FlameOuter_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/BC_FlameOuter_Mat.mat", urpUnlit, ParseHex("#FF7814")),

            ["BC_FlameCore_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/BC_FlameCore_Mat.mat", urpUnlit, ParseHex("#FFF2A6")),

            ["BC_MuzzleFlash_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/BC_MuzzleFlash_Mat.mat", urpUnlit, ParseHex("#FFB020")),

            ["BC_AmberTip_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/BC_AmberTip_Mat.mat", urpLit, ParseHex("#FF8C14"), smoothness: 0.80f, metallic: 0f, baseMap: null, emissionColor: ParseHex("#FF7808") * 1.4f),

            ["BC_BlastCore_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/BC_BlastCore_Mat.mat", urpUnlit, ParseHex("#FFF8B8")),

            ["BC_BlastFire_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/BC_BlastFire_Mat.mat", urpUnlit, ParseHex("#FF4C0E")),

            ["BC_BlastRing_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/BC_BlastRing_Mat.mat", urpUnlit, ParseHex("#72F52C")),
        };

        AssetDatabase.SaveAssets();

        // 3. Configure Titan FBX Importer (Generic rig, avatar, material remaps, 4 clips)
        ModelImporter titanImporter = AssetImporter.GetAtPath(TitanFbxPath) as ModelImporter;
        if (titanImporter == null)
        {
            Debug.LogError($"BAMBOO_SETUP_ERROR: ModelImporter not found at {TitanFbxPath}");
            return;
        }

        titanImporter.animationType = ModelImporterAnimationType.Generic;
        titanImporter.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        titanImporter.importAnimation = true;
        titanImporter.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;
        RemapMaterials(titanImporter, mats);
        titanImporter.SaveAndReimport();

        ModelImporterClipAnimation[] defaults = titanImporter.defaultClipAnimations;
        var discoveredNames = new List<string>();
        var configuredClips = new List<ModelImporterClipAnimation>();
        for (int i = 0; i < defaults.Length; i++)
        {
            ModelImporterClipAnimation clip = defaults[i];
            discoveredNames.Add(clip.name);

            if (clip.name.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "Idle";
                clip.loopTime = true;
                clip.loopPose = true;
            }
            else if (clip.name.IndexOf("WalkStomp", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "WalkStomp";
                clip.loopTime = true;
                clip.loopPose = true;
            }
            else if (clip.name.IndexOf("AttackSlug", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "AttackSlug";
                clip.loopTime = false;
                clip.loopPose = false;
            }
            else if (clip.name.IndexOf("AttackMortar", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "AttackMortar";
                clip.loopTime = false;
                clip.loopPose = false;
            }

            configuredClips.Add(clip);
        }

        titanImporter.clipAnimations = configuredClips.ToArray();
        titanImporter.SaveAndReimport();

        AnimationClip idleClip = null, walkClip = null, slugClip = null, mortarClip = null;
        UnityEngine.Object[] fbxAssets = AssetDatabase.LoadAllAssetsAtPath(TitanFbxPath);
        for (int i = 0; i < fbxAssets.Length; i++)
        {
            if (fbxAssets[i] is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "WalkStomp", StringComparison.OrdinalIgnoreCase)) walkClip = clip;
                else if (string.Equals(clip.name, "AttackSlug", StringComparison.OrdinalIgnoreCase)) slugClip = clip;
                else if (string.Equals(clip.name, "AttackMortar", StringComparison.OrdinalIgnoreCase)) mortarClip = clip;
            }
        }

        if (idleClip == null || walkClip == null || slugClip == null || mortarClip == null)
        {
            Debug.LogError(
                $"BAMBOO_SETUP_ERROR: Missing clip(s). Discovered=[{string.Join(", ", discoveredNames)}] | " +
                $"Idle={(idleClip != null)} | Walk={(walkClip != null)} | Slug={(slugClip != null)} | Mortar={(mortarClip != null)}");
            return;
        }

        // 4. Build BambooCannonAnimator.controller
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null)
        {
            AssetDatabase.DeleteAsset(ControllerPath);
        }

        AnimatorController controller = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        controller.AddParameter("IsWalking", AnimatorControllerParameterType.Bool);
        controller.AddParameter("AttackSlug", AnimatorControllerParameterType.Trigger);
        controller.AddParameter("AttackMortar", AnimatorControllerParameterType.Trigger);

        AnimatorStateMachine sm = controller.layers[0].stateMachine;
        AnimatorState idleState = sm.AddState("Idle", new Vector3(260f, 80f, 0f));
        idleState.motion = idleClip;
        sm.defaultState = idleState;

        AnimatorState walkState = sm.AddState("WalkStomp", new Vector3(260f, 190f, 0f));
        walkState.motion = walkClip;

        AnimatorState slugState = sm.AddState("AttackSlug", new Vector3(540f, 80f, 0f));
        slugState.motion = slugClip;

        AnimatorState mortarState = sm.AddState("AttackMortar", new Vector3(540f, 190f, 0f));
        mortarState.motion = mortarClip;

        AnimatorStateTransition toWalk = idleState.AddTransition(walkState);
        toWalk.hasExitTime = false;
        toWalk.duration = 0.12f;
        toWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        AnimatorStateTransition toIdle = walkState.AddTransition(idleState);
        toIdle.hasExitTime = false;
        toIdle.duration = 0.16f;
        toIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        AnimatorStateTransition anyToSlug = sm.AddAnyStateTransition(slugState);
        anyToSlug.hasExitTime = false;
        anyToSlug.duration = 0.06f;
        anyToSlug.canTransitionToSelf = true;
        anyToSlug.AddCondition(AnimatorConditionMode.If, 0f, "AttackSlug");

        AnimatorStateTransition anyToMortar = sm.AddAnyStateTransition(mortarState);
        anyToMortar.hasExitTime = false;
        anyToMortar.duration = 0.06f;
        anyToMortar.canTransitionToSelf = true;
        anyToMortar.AddCondition(AnimatorConditionMode.If, 0f, "AttackMortar");

        AnimatorStateTransition slugToIdle = slugState.AddTransition(idleState);
        slugToIdle.hasExitTime = true;
        slugToIdle.exitTime = 0.94f;
        slugToIdle.duration = 0.12f;
        slugToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        AnimatorStateTransition slugToWalk = slugState.AddTransition(walkState);
        slugToWalk.hasExitTime = true;
        slugToWalk.exitTime = 0.94f;
        slugToWalk.duration = 0.12f;
        slugToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        AnimatorStateTransition mortarToIdle = mortarState.AddTransition(idleState);
        mortarToIdle.hasExitTime = true;
        mortarToIdle.exitTime = 0.95f;
        mortarToIdle.duration = 0.15f;
        mortarToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        AnimatorStateTransition mortarToWalk = mortarState.AddTransition(walkState);
        mortarToWalk.hasExitTime = true;
        mortarToWalk.exitTime = 0.95f;
        mortarToWalk.duration = 0.15f;
        mortarToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        EditorUtility.SetDirty(controller);
        AssetDatabase.SaveAssets();

        // 5. Rebuild Arena3D_Plant_BambooCannon.prefab IN PLACE (preserves GUID 7287acca91e360145a1f9b053fe66bf5)
        GameObject titanFbxPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(TitanFbxPath);
        if (titanFbxPrefab == null)
        {
            Debug.LogError($"BAMBOO_SETUP_ERROR: Could not load Titan FBX at {TitanFbxPath}");
            return;
        }

        string titanInfo;
        GameObject root = new GameObject("Arena3D_Plant_BambooCannon");
        try
        {
            BambooCannonUnitAnimator bcAnim = root.AddComponent<BambooCannonUnitAnimator>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(root.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -0.95f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(titanFbxPrefab);
            modelObj.name = "BambooCannonModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            Quaternion baseRot = modelObj.transform.localRotation;
            modelObj.transform.localScale = Vector3.one;

            int totalTris = ApplyMaterialsAndCountTris(modelObj, mats);

            // Guarantee muzzle faces +Z forward (Arena convention)
            float muzzleZ = GetPartCenterZ(modelObj, "BC_MuzzleFlash");
            float rearZ = GetPartCenterZ(modelObj, "BC_Roots");
            bool rotated180 = false;
            if (!float.IsNaN(muzzleZ) && !float.IsNaN(rearZ) && muzzleZ < rearZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
                rotated180 = true;
                muzzleZ = GetPartCenterZ(modelObj, "BC_MuzzleFlash");
                rearZ = GetPartCenterZ(modelObj, "BC_Roots");
            }

            Avatar fbxAvatar = AssetDatabase.LoadAssetAtPath<Avatar>(TitanFbxPath);
            Animator anim = modelObj.GetComponent<Animator>();
            if (anim == null) anim = modelObj.AddComponent<Animator>();
            anim.avatar = fbxAvatar;
            anim.runtimeAnimatorController = controller;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;

            bcAnim.targetAnimator = anim;
            bcAnim.muzzlePoint = FindChildRecursive(modelObj.transform, "BC_MuzzleFlash");
            bcAnim.muzzleFlashRenderer = bcAnim.muzzlePoint != null ? bcAnim.muzzlePoint.GetComponent<Renderer>() : null;
            bcAnim.fuseFlameOuter = FindChildRecursive(modelObj.transform, "BC_FuseFlame_Outer");
            bcAnim.fuseFlameCore = FindChildRecursive(modelObj.transform, "BC_FuseFlame_Core");

            if (bcAnim.muzzleFlashRenderer != null)
            {
                bcAnim.muzzleFlashRenderer.enabled = false;
            }

            PrefabUtility.SaveAsPrefabAsset(root, TitanPrefabPath);
            string titanGuid = AssetDatabase.AssetPathToGUID(TitanPrefabPath);
            titanInfo =
                $"guid={titanGuid} | tris={totalTris} | avatarValid={(fbxAvatar != null && fbxAvatar.isValid)} | " +
                $"rotated180={rotated180} | muzzleZ={muzzleZ:F3} | rearZ={rearZ:F3} | clips=[{string.Join(", ", discoveredNames)}]";
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
        }

        // 6. Configure 4 Static Companion FBXs & Build Attack / POV Prefabs
        string povInfo = BuildStaticOrientedPrefab(
            PovFbxPath, PovPrefabPath, "Arena3D_BambooCannon_POV", mats,
            frontPart: "BC_PovBore", backPart: "BC_PovFuseStem",
            targetLengthZ: 0.76f, hideChildSubstr: "MuzzleFlash", centerOrigin: true);

        string slugInfo = BuildStaticOrientedPrefab(
            SlugFbxPath, SlugPrefabPath, "ArenaFX_BambooSlug", mats,
            frontPart: "Slug_NoseWarhead", backPart: "Slug_TailLeaves",
            targetLengthZ: 0.75f, hideChildSubstr: null, centerOrigin: true);

        string mortarInfo = BuildStaticOrientedPrefab(
            MortarFbxPath, MortarPrefabPath, "ArenaFX_BambooMortarShell", mats,
            frontPart: "MortarShell_NoseWarhead", backPart: "MortarShell_TailLeaves",
            targetLengthZ: 1.05f, hideChildSubstr: null, centerOrigin: true);

        string blastInfo = BuildBlastPrefab(BlastFbxPath, BlastPrefabPath, mats);

        AssetDatabase.SaveAssets();
        Debug.Log($"BAMBOO_UNITY_SETUP_OK | TITAN=({titanInfo}) | POV=({povInfo}) | SLUG=({slugInfo}) | MORTAR=({mortarInfo}) | BLAST=({blastInfo})");
    }

    private static string BuildStaticOrientedPrefab(
        string fbxPath,
        string prefabPath,
        string rootName,
        Dictionary<string, Material> mats,
        string frontPart,
        string backPart,
        float targetLengthZ,
        string hideChildSubstr,
        bool centerOrigin)
    {
        ConfigureStaticFbx(fbxPath, mats);
        GameObject fbx = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
        if (fbx == null)
        {
            throw new InvalidOperationException($"Static FBX not found at {fbxPath}");
        }

        GameObject root = new GameObject(rootName);
        try
        {
            GameObject visual = (GameObject)PrefabUtility.InstantiatePrefab(fbx);
            visual.name = "VisualPivot";
            visual.transform.SetParent(root.transform, false);
            Quaternion baseRot = visual.transform.localRotation;

            int tris = ApplyMaterialsAndCountTris(visual, mats);

            float fz = GetPartCenterZ(visual, frontPart);
            float bz = GetPartCenterZ(visual, backPart);
            bool rot180 = false;
            if (!float.IsNaN(fz) && !float.IsNaN(bz) && fz < bz)
            {
                visual.transform.localRotation = Quaternion.Euler(0f, 180f, 0f) * baseRot;
                rot180 = true;
            }

            Bounds b = ComputeRendererBounds(visual);
            float scale = b.size.z > 0.001f ? (targetLengthZ / b.size.z) : 1f;
            visual.transform.localScale = Vector3.one * scale;

            if (centerOrigin)
            {
                Bounds sb = ComputeRendererBounds(visual);
                visual.transform.localPosition = -sb.center;
            }

            if (!string.IsNullOrEmpty(hideChildSubstr))
            {
                foreach (Renderer r in visual.GetComponentsInChildren<Renderer>(true))
                {
                    if (r.name.Contains(hideChildSubstr, StringComparison.OrdinalIgnoreCase))
                    {
                        r.enabled = false;
                    }
                }
            }

            PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            Bounds finalB = ComputeRendererBounds(root);
            return $"tris={tris},rot180={rot180},size={finalB.size.x:F2}x{finalB.size.y:F2}x{finalB.size.z:F2}";
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
        }
    }

    private static string BuildBlastPrefab(string fbxPath, string prefabPath, Dictionary<string, Material> mats)
    {
        ConfigureStaticFbx(fbxPath, mats);
        GameObject fbx = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
        if (fbx == null)
        {
            throw new InvalidOperationException($"Blast FBX not found at {fbxPath}");
        }

        GameObject root = new GameObject("ArenaFX_BambooBlast");
        try
        {
            GameObject visual = (GameObject)PrefabUtility.InstantiatePrefab(fbx);
            visual.name = "BlastPivot";
            visual.transform.SetParent(root.transform, false);
            int tris = ApplyMaterialsAndCountTris(visual, mats);

            Bounds b = ComputeRendererBounds(visual);
            float maxHoriz = Mathf.Max(b.size.x, b.size.z, 0.001f);
            float scale = 1.0f / maxHoriz;
            visual.transform.localScale = Vector3.one * scale;

            Bounds sb = ComputeRendererBounds(visual);
            visual.transform.localPosition = -sb.center;

            PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
            Bounds finalB = ComputeRendererBounds(root);
            return $"tris={tris},size={finalB.size.x:F2}x{finalB.size.y:F2}x{finalB.size.z:F2}";
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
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

    private static int ApplyMaterialsAndCountTris(GameObject modelObj, Dictionary<string, Material> mats)
    {
        int totalTris = 0;
        Renderer[] renderers = modelObj.GetComponentsInChildren<Renderer>(true);
        for (int i = 0; i < renderers.Length; i++)
        {
            Renderer r = renderers[i];
            Material[] sharedMats = r.sharedMaterials;
            bool changed = false;
            for (int m = 0; m < sharedMats.Length; m++)
            {
                if (sharedMats[m] != null && mats.TryGetValue(sharedMats[m].name, out Material mapped))
                {
                    sharedMats[m] = mapped;
                    changed = true;
                }
                else if (sharedMats[m] == null)
                {
                    sharedMats[m] = ResolveFallbackMaterial(r.name, mats);
                    changed = true;
                }
            }
            if (changed) r.sharedMaterials = sharedMats;

            if (r.TryGetComponent<MeshFilter>(out var mf) && mf.sharedMesh != null)
            {
                totalTris += mf.sharedMesh.triangles.Length / 3;
            }
        }
        return totalTris;
    }

    private static Material ResolveFallbackMaterial(string objectName, Dictionary<string, Material> mats)
    {
        if (objectName.Contains("Blast_Core")) return mats["BC_BlastCore_Mat"];
        if (objectName.Contains("Blast_Spikes")) return mats["BC_BlastFire_Mat"];
        if (objectName.Contains("Blast_Ring")) return mats["BC_BlastRing_Mat"];
        if (objectName.Contains("NoseWarhead")) return objectName.Contains("Mortar") ? mats["BC_BlastFire_Mat"] : mats["BC_AmberTip_Mat"];
        if (objectName.Contains("Brass") || objectName.Contains("Trunnion")) return mats["BC_Brass_Mat"];
        if (objectName.Contains("Bore")) return mats["BC_Bore_Mat"];
        if (objectName.Contains("Eye")) return mats["BC_Eye_Mat"];
        if (objectName.Contains("Brow")) return mats["BC_Brow_Mat"];
        if (objectName.Contains("Leaves") || objectName.Contains("Vine") || objectName.Contains("TailLeaves")) return mats["BC_Foliage_Mat"];
        if (objectName.Contains("FlameCore")) return mats["BC_FlameCore_Mat"];
        if (objectName.Contains("Flame") || objectName.Contains("TailFuse")) return mats["BC_FlameOuter_Mat"];
        if (objectName.Contains("MuzzleFlash")) return mats["BC_MuzzleFlash_Mat"];
        if (objectName.Contains("Leg") || objectName.Contains("Carriage") || objectName.Contains("Roots") || objectName.Contains("FuseStem")) return mats["BC_Wood_Mat"];
        return mats["BC_Barrel_Mat"];
    }

    private static Bounds ComputeRendererBounds(GameObject root)
    {
        Renderer[] renderers = root.GetComponentsInChildren<Renderer>(true);
        bool hasAny = false;
        Bounds b = default;
        for (int i = 0; i < renderers.Length; i++)
        {
            if (renderers[i].name.Contains("MuzzleFlash", StringComparison.OrdinalIgnoreCase)) continue;
            if (!hasAny)
            {
                b = renderers[i].bounds;
                hasAny = true;
            }
            else
            {
                b.Encapsulate(renderers[i].bounds);
            }
        }
        return b;
    }

    private static Transform FindChildRecursive(Transform root, string targetName)
    {
        if (root == null) return null;
        if (string.Equals(root.name, targetName, StringComparison.Ordinal)) return root;
        for (int i = 0; i < root.childCount; i++)
        {
            Transform hit = FindChildRecursive(root.GetChild(i), targetName);
            if (hit != null) return hit;
        }
        return null;
    }

    private static float GetPartCenterZ(GameObject root, string partName)
    {
        Transform[] children = root.GetComponentsInChildren<Transform>(true);
        for (int i = 0; i < children.Length; i++)
        {
            if (string.Equals(children[i].name, partName, StringComparison.Ordinal))
            {
                if (children[i].TryGetComponent<Renderer>(out var rend))
                {
                    return rend.bounds.center.z;
                }
                return children[i].position.z;
            }
        }
        return float.NaN;
    }

    private static Texture2D ConfigureTexture(string assetPath, int maxSize)
    {
        TextureImporter ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
        if (ti != null)
        {
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.maxTextureSize = maxSize;
            ti.wrapMode = TextureWrapMode.Clamp;
            ti.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Texture2D>(assetPath);
    }

    private static Shader FindUrpLitShader()
    {
        Shader shader = Shader.Find("Universal Render Pipeline/Lit");
        if (shader == null && GraphicsSettings.defaultRenderPipeline != null)
        {
            shader = GraphicsSettings.defaultRenderPipeline.defaultShader;
        }
        return shader ?? Shader.Find("Standard");
    }

    private static Shader FindUrpUnlitShader()
    {
        return Shader.Find("Universal Render Pipeline/Unlit")
            ?? Shader.Find("Unlit/Color")
            ?? Shader.Find("Sprites/Default")
            ?? FindUrpLitShader();
    }

    private static Material CreateOrUpdateLitMaterial(
        string assetPath,
        Shader shader,
        Color baseColor,
        float smoothness,
        float metallic,
        Texture2D baseMap = null,
        Color? emissionColor = null)
    {
        Material mat = AssetDatabase.LoadAssetAtPath<Material>(assetPath);
        if (mat == null)
        {
            mat = new Material(shader);
            AssetDatabase.CreateAsset(mat, assetPath);
        }
        else if (mat.shader != shader)
        {
            mat.shader = shader;
        }

        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", baseColor);
        if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", baseMap);
        if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
        if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);

        if (emissionColor.HasValue)
        {
            mat.EnableKeyword("_EMISSION");
            mat.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", emissionColor.Value);
        }
        else
        {
            mat.DisableKeyword("_EMISSION");
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", Color.black);
        }

        EditorUtility.SetDirty(mat);
        return mat;
    }

    private static Material CreateOrUpdateUnlitMaterial(string assetPath, Shader shader, Color baseColor)
    {
        Material mat = AssetDatabase.LoadAssetAtPath<Material>(assetPath);
        if (mat == null)
        {
            mat = new Material(shader);
            AssetDatabase.CreateAsset(mat, assetPath);
        }
        else if (mat.shader != shader)
        {
            mat.shader = shader;
        }

        mat.color = baseColor;
        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", baseColor);
        if (mat.HasProperty("_Surface")) mat.SetFloat("_Surface", 0f);
        if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 1f);
        mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
        mat.renderQueue = (int)RenderQueue.Geometry;

        EditorUtility.SetDirty(mat);
        return mat;
    }

    private static Color ParseHex(string hex)
    {
        if (ColorUtility.TryParseHtmlString(hex, out Color c)) return c;
        return Color.white;
    }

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
