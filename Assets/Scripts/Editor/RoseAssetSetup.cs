#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Configures the imported Rose FBX, PNG textures, URP Lit/Unlit materials,
/// Generic Avatar, 4-state RoseAnimatorController, and rebuilds Arena3D_Plant_Rose.prefab in place.
/// </summary>
public static class RoseAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/Rose";
    private const string TexturesDir = "Assets/Resources/Models/Rose/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/Rose/Materials";
    private const string AnimationsDir = "Assets/Resources/Animations";
    private const string FbxPath = "Assets/Resources/Models/Rose/Rose.fbx";
    private const string ControllerPath = "Assets/Resources/Animations/RoseAnimator.controller";
    private const string PrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Plant_Rose.prefab";

    [MenuItem("Tools/Setup Rose 3D Model & Animations")]
    public static void SetupRose()
    {
        EnsureFolder("Assets/Resources/Models");
        EnsureFolder(ModelDir);
        EnsureFolder(TexturesDir);
        EnsureFolder(MaterialsDir);
        EnsureFolder(AnimationsDir);
        EnsureFolder("Assets/Resources/Prefabs/Arena3D");

        // 1. Configure Textures
        Texture2D petalTex = ConfigureTexture($"{TexturesDir}/Rose_Petal_BaseColor.png", maxSize: 1024);
        Texture2D faceTex = ConfigureTexture($"{TexturesDir}/Rose_Face_BaseColor.png", maxSize: 1024);
        Texture2D foliageTex = ConfigureTexture($"{TexturesDir}/Rose_Foliage_BaseColor.png", maxSize: 1024);

        // 2. Create/Update URP Lit & Unlit Materials
        Shader urpLit = FindUrpLitShader();
        Shader urpUnlit = FindUrpUnlitShader();

        var mats = new Dictionary<string, Material>
        {
            ["RS_Petal_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Petal_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.42f,
                baseMap: petalTex),

            ["RS_Face_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Face_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.26f,
                baseMap: faceTex),

            ["RS_Foliage_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Foliage_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.44f,
                baseMap: foliageTex),

            ["RS_Eye_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Eye_Mat.mat",
                urpLit,
                ParseHex("#1D071B"),
                smoothness: 0.90f),

            ["RS_Iris_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Iris_Mat.mat",
                urpLit,
                ParseHex("#FFB82E"),
                smoothness: 0.85f,
                emissionColor: ParseHex("#FFA822") * 0.55f),

            ["RS_Highlight_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Highlight_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.95f,
                emissionColor: Color.white * 0.45f),

            ["RS_Eyelid_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Eyelid_Mat.mat",
                urpLit,
                ParseHex("#B8143B"),
                smoothness: 0.50f),

            ["RS_DarkAccent_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_DarkAccent_Mat.mat",
                urpLit,
                ParseHex("#380616"),
                smoothness: 0.78f),

            ["RS_Crystal_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/RS_Crystal_Mat.mat",
                urpLit,
                ParseHex("#FF3B8A"),
                smoothness: 0.86f,
                emissionColor: ParseHex("#FF3B8A") * 1.4f),

            ["RS_LaserCore_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/RS_LaserCore_Mat.mat",
                urpUnlit,
                ParseHex("#FFF4CC"),
                transparent: false),

            ["RS_LaserInner_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/RS_LaserInner_Mat.mat",
                urpUnlit,
                ParseHex("#FFF7E4"),
                transparent: false),

            ["RS_LaserFlare_Mat"] = CreateOrUpdateUnlitMaterial(
                $"{MaterialsDir}/RS_LaserFlare_Mat.mat",
                urpUnlit,
                new Color(1.0f, 0.26f, 0.66f, 0.55f),
                transparent: true),
        };

        AssetDatabase.SaveAssets();

        // 3. Configure FBX Importer (Generic rig, avatar, material remaps, 4 animation clips)
        ModelImporter importer = AssetImporter.GetAtPath(FbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"ROSE_SETUP_ERROR: ModelImporter not found at {FbxPath}");
            return;
        }

        importer.animationType = ModelImporterAnimationType.Generic;
        importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        importer.importAnimation = true;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;

        foreach (var kvp in mats)
        {
            var id = new AssetImporter.SourceAssetIdentifier(typeof(Material), kvp.Key);
            importer.RemoveRemap(id);
            importer.AddRemap(id, kvp.Value);
        }

        importer.SaveAndReimport();

        ModelImporterClipAnimation[] defaults = importer.defaultClipAnimations;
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
            else if (clip.name.IndexOf("WalkWobble", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "WalkWobble";
                clip.loopTime = true;
                clip.loopPose = true;
            }
            else if (clip.name.IndexOf("AttackNormal", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "AttackNormal";
                clip.loopTime = false;
                clip.loopPose = false;
            }
            else if (clip.name.IndexOf("AttackLaser", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "AttackLaser";
                clip.loopTime = false;
                clip.loopPose = false;
            }

            configuredClips.Add(clip);
        }

        importer.clipAnimations = configuredClips.ToArray();
        importer.SaveAndReimport();

        // 4. Load all 4 AnimationClips
        AnimationClip idleClip = null;
        AnimationClip walkClip = null;
        AnimationClip normClip = null;
        AnimationClip laserClip = null;
        UnityEngine.Object[] fbxAssets = AssetDatabase.LoadAllAssetsAtPath(FbxPath);
        for (int i = 0; i < fbxAssets.Length; i++)
        {
            if (fbxAssets[i] is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase)) idleClip = clip;
                else if (string.Equals(clip.name, "WalkWobble", StringComparison.OrdinalIgnoreCase)) walkClip = clip;
                else if (string.Equals(clip.name, "AttackNormal", StringComparison.OrdinalIgnoreCase)) normClip = clip;
                else if (string.Equals(clip.name, "AttackLaser", StringComparison.OrdinalIgnoreCase)) laserClip = clip;
            }
        }

        if (idleClip == null || walkClip == null || normClip == null || laserClip == null)
        {
            Debug.LogError(
                $"ROSE_SETUP_ERROR: Missing animation clip(s). Discovered=[{string.Join(", ", discoveredNames)}] | " +
                $"Idle={(idleClip != null)} | Walk={(walkClip != null)} | Norm={(normClip != null)} | Laser={(laserClip != null)}");
            return;
        }

        // 5. Build RoseAnimator.controller (Idle, WalkWobble, AttackNormal, AttackLaser)
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null)
        {
            AssetDatabase.DeleteAsset(ControllerPath);
        }

        AnimatorController controller = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        controller.AddParameter("IsWalking", AnimatorControllerParameterType.Bool);
        controller.AddParameter("AttackNormal", AnimatorControllerParameterType.Trigger);
        controller.AddParameter("AttackLaser", AnimatorControllerParameterType.Trigger);

        AnimatorStateMachine sm = controller.layers[0].stateMachine;

        AnimatorState idleState = sm.AddState("Idle", new Vector3(260f, 80f, 0f));
        idleState.motion = idleClip;
        sm.defaultState = idleState;

        AnimatorState walkState = sm.AddState("WalkWobble", new Vector3(260f, 190f, 0f));
        walkState.motion = walkClip;

        AnimatorState normState = sm.AddState("AttackNormal", new Vector3(540f, 80f, 0f));
        normState.motion = normClip;

        AnimatorState laserState = sm.AddState("AttackLaser", new Vector3(540f, 190f, 0f));
        laserState.motion = laserClip;

        AnimatorStateTransition toWalk = idleState.AddTransition(walkState);
        toWalk.hasExitTime = false;
        toWalk.duration = 0.12f;
        toWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        AnimatorStateTransition toIdle = walkState.AddTransition(idleState);
        toIdle.hasExitTime = false;
        toIdle.duration = 0.18f;
        toIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        AnimatorStateTransition anyToNorm = sm.AddAnyStateTransition(normState);
        anyToNorm.hasExitTime = false;
        anyToNorm.duration = 0.08f;
        anyToNorm.canTransitionToSelf = true;
        anyToNorm.AddCondition(AnimatorConditionMode.If, 0f, "AttackNormal");

        AnimatorStateTransition anyToLaser = sm.AddAnyStateTransition(laserState);
        anyToLaser.hasExitTime = false;
        anyToLaser.duration = 0.08f;
        anyToLaser.canTransitionToSelf = true;
        anyToLaser.AddCondition(AnimatorConditionMode.If, 0f, "AttackLaser");

        AnimatorStateTransition normToIdle = normState.AddTransition(idleState);
        normToIdle.hasExitTime = true;
        normToIdle.exitTime = 0.94f;
        normToIdle.duration = 0.12f;
        normToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        AnimatorStateTransition normToWalk = normState.AddTransition(walkState);
        normToWalk.hasExitTime = true;
        normToWalk.exitTime = 0.94f;
        normToWalk.duration = 0.12f;
        normToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        AnimatorStateTransition laserToIdle = laserState.AddTransition(idleState);
        laserToIdle.hasExitTime = true;
        laserToIdle.exitTime = 0.95f;
        laserToIdle.duration = 0.15f;
        laserToIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        AnimatorStateTransition laserToWalk = laserState.AddTransition(walkState);
        laserToWalk.hasExitTime = true;
        laserToWalk.exitTime = 0.95f;
        laserToWalk.duration = 0.15f;
        laserToWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        EditorUtility.SetDirty(controller);
        AssetDatabase.SaveAssets();

        // 6. Rebuild Arena3D_Plant_Rose.prefab IN PLACE (preserves GUID b3b6baeb9522b934aaa666cc813675eb)
        GameObject fbxPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(FbxPath);
        if (fbxPrefab == null)
        {
            Debug.LogError($"ROSE_SETUP_ERROR: Could not load FBX GameObject at {FbxPath}");
            return;
        }

        GameObject root = new GameObject("Arena3D_Plant_Rose");
        try
        {
            RoseUnitAnimator roseAnim = root.AddComponent<RoseUnitAnimator>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(root.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -0.95f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(fbxPrefab);
            modelObj.name = "RoseModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            // Preserve the FBX importer's axis-conversion rotation (-90 deg X from Blender Z-up)
            Quaternion baseRot = modelObj.transform.localRotation;
            modelObj.transform.localScale = Vector3.one;

            Renderer[] renderers = modelObj.GetComponentsInChildren<Renderer>(true);
            int totalTris = 0;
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

            // Guarantee Rose faces +Z forward (Arena convention)
            float eyeZ = GetPartCenterZ(modelObj, "RS_Eye_L");
            float calyxZ = GetPartCenterZ(modelObj, "RS_BackCalyx");
            bool rotated180 = false;
            if (!float.IsNaN(eyeZ) && !float.IsNaN(calyxZ) && eyeZ < calyxZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
                rotated180 = true;
                eyeZ = GetPartCenterZ(modelObj, "RS_Eye_L");
                calyxZ = GetPartCenterZ(modelObj, "RS_BackCalyx");
            }

            Avatar fbxAvatar = AssetDatabase.LoadAssetAtPath<Avatar>(FbxPath);
            Animator anim = modelObj.GetComponent<Animator>();
            if (anim == null) anim = modelObj.AddComponent<Animator>();
            anim.avatar = fbxAvatar;
            anim.runtimeAnimatorController = controller;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;

            roseAnim.targetAnimator = anim;
            roseAnim.armMuzzlePoint = FindChildRecursive(modelObj.transform, "RS_WristCrystal");
            roseAnim.laserMuzzlePoint = FindChildRecursive(modelObj.transform, "RS_LaserCore");
            roseAnim.laserCoreRenderer = roseAnim.laserMuzzlePoint != null ? roseAnim.laserMuzzlePoint.GetComponent<Renderer>() : null;

            Transform flareTf = FindChildRecursive(modelObj.transform, "RS_LaserFlare");
            Transform innerTf = FindChildRecursive(modelObj.transform, "RS_LaserInnerBeam");
            roseAnim.laserFlareRenderer = flareTf != null ? flareTf.GetComponent<Renderer>() : null;
            roseAnim.laserInnerBeamRenderer = innerTf != null ? innerTf.GetComponent<Renderer>() : null;

            if (roseAnim.laserCoreRenderer != null) roseAnim.laserCoreRenderer.enabled = false;
            if (roseAnim.laserFlareRenderer != null) roseAnim.laserFlareRenderer.enabled = false;
            if (roseAnim.laserInnerBeamRenderer != null) roseAnim.laserInnerBeamRenderer.enabled = false;

            PrefabUtility.SaveAsPrefabAsset(root, PrefabPath);
            AssetDatabase.SaveAssets();

            string prefabGuid = AssetDatabase.AssetPathToGUID(PrefabPath);
            var matShaders = new List<string>();
            foreach (var kvp in mats)
            {
                matShaders.Add($"{kvp.Key}:{kvp.Value.shader.name}");
            }

            Debug.Log(
                $"ROSE_UNITY_SETUP_OK | guid={prefabGuid} | renderers={renderers.Length} | tris={totalTris} | " +
                $"avatar={(fbxAvatar != null ? fbxAvatar.name : "null")} | avatarValid={(fbxAvatar != null && fbxAvatar.isValid)} | " +
                $"rotated180={rotated180} | eyeZ={eyeZ:F3} | calyxZ={calyxZ:F3} | " +
                $"muzzleArm={(roseAnim.armMuzzlePoint != null)} | muzzleLaser={(roseAnim.laserMuzzlePoint != null)} | " +
                $"clips=[{string.Join(", ", discoveredNames)}] | mats=[{string.Join(", ", matShaders)}]");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
        }
    }

    private static Material ResolveFallbackMaterial(string objectName, Dictionary<string, Material> mats)
    {
        if (objectName.Contains("Petal") || objectName.Contains("WaistSash") || objectName.Contains("ThornCuff")) return mats["RS_Petal_Mat"];
        if (objectName.Contains("FaceHead")) return mats["RS_Face_Mat"];
        if (objectName.Contains("Crystal")) return mats["RS_Crystal_Mat"];
        if (objectName.Contains("LaserCore")) return mats["RS_LaserCore_Mat"];
        if (objectName.Contains("LaserInner")) return mats["RS_LaserInner_Mat"];
        if (objectName.Contains("LaserFlare")) return mats["RS_LaserFlare_Mat"];
        if (objectName.Contains("Iris")) return mats["RS_Iris_Mat"];
        if (objectName.Contains("Highlight")) return mats["RS_Highlight_Mat"];
        if (objectName.Contains("Eyelid")) return mats["RS_Eyelid_Mat"];
        if (objectName.Contains("Eye")) return mats["RS_Eye_Mat"];
        if (objectName.Contains("Lash") || objectName.Contains("Brow") || objectName.Contains("Smirk")) return mats["RS_DarkAccent_Mat"];
        return mats["RS_Foliage_Mat"];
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
        if (shader == null)
        {
            shader = Shader.Find("Standard");
        }
        return shader;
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
        if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", 0f);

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

    private static Material CreateOrUpdateUnlitMaterial(
        string assetPath,
        Shader shader,
        Color baseColor,
        bool transparent)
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
        else
        {
            if (mat.HasProperty("_Surface")) mat.SetFloat("_Surface", 0f);
            if (mat.HasProperty("_ZWrite")) mat.SetFloat("_ZWrite", 1f);
            mat.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
            mat.renderQueue = (int)RenderQueue.Geometry;
        }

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
