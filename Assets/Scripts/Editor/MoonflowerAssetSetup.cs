#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Configures the imported Moonflower FBX, PNG textures, URP Lit materials,
/// Idle <-> WalkWobble AnimatorController, and updates Arena3D_Plant_Moonflower.prefab in place.
/// </summary>
public static class MoonflowerAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/Moonflower";
    private const string TexturesDir = "Assets/Resources/Models/Moonflower/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/Moonflower/Materials";
    private const string AnimationsDir = "Assets/Resources/Animations";
    private const string FbxPath = "Assets/Resources/Models/Moonflower/Moonflower.fbx";
    private const string ControllerPath = "Assets/Resources/Animations/MoonflowerAnimator.controller";
    private const string PrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Plant_Moonflower.prefab";

    [MenuItem("Tools/Setup Moonflower 3D Model & Walk Animation")]
    public static void SetupMoonflower()
    {
        EnsureFolder("Assets/Resources/Models");
        EnsureFolder(ModelDir);
        EnsureFolder(TexturesDir);
        EnsureFolder(MaterialsDir);
        EnsureFolder("Assets/Resources/Animations");
        EnsureFolder("Assets/Resources/Prefabs/Arena3D");

        // 1. Configure Textures
        Texture2D flowerBaseTex = ConfigureTexture(
            $"{TexturesDir}/Moonflower_Flower_BaseColor.png",
            maxSize: 2048);
        Texture2D flowerEmTex = ConfigureTexture(
            $"{TexturesDir}/Moonflower_Flower_Emission.png",
            maxSize: 2048);
        Texture2D foliageBaseTex = ConfigureTexture(
            $"{TexturesDir}/Moonflower_Foliage_BaseColor.png",
            maxSize: 1024);

        // 2. Create/Update URP Lit Materials
        Shader urpLit = FindUrpLitShader();
        var mats = new Dictionary<string, Material>
        {
            ["MF_Petal_Mat"] = CreateOrUpdateMaterial(
                $"{MaterialsDir}/MF_Petal_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.42f,
                baseMap: flowerBaseTex,
                emissionColor: new Color(0.50f, 0.88f, 1.0f) * 0.42f,
                emissionMap: flowerEmTex),

            ["MF_Foliage_Mat"] = CreateOrUpdateMaterial(
                $"{MaterialsDir}/MF_Foliage_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.40f,
                baseMap: foliageBaseTex),

            ["MF_Eye_Mat"] = CreateOrUpdateMaterial(
                $"{MaterialsDir}/MF_Eye_Mat.mat",
                urpLit,
                ParseHex("#0B3247"),
                smoothness: 0.86f),

            ["MF_EyeHighlight_Mat"] = CreateOrUpdateMaterial(
                $"{MaterialsDir}/MF_EyeHighlight_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.94f,
                emissionColor: Color.white * 0.35f),

            ["MF_Nose_Mat"] = CreateOrUpdateMaterial(
                $"{MaterialsDir}/MF_Nose_Mat.mat",
                urpLit,
                ParseHex("#EBF574"),
                smoothness: 0.68f,
                emissionColor: ParseHex("#EBF574") * 0.42f),

            ["MF_Smile_Mat"] = CreateOrUpdateMaterial(
                $"{MaterialsDir}/MF_Smile_Mat.mat",
                urpLit,
                ParseHex("#0D384F"),
                smoothness: 0.72f),
        };

        AssetDatabase.SaveAssets();

        // 3. Configure FBX Importer (Generic rig, animation clips, material remaps)
        ModelImporter importer = AssetImporter.GetAtPath(FbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"MOONFLOWER_SETUP_ERROR: ModelImporter not found at {FbxPath}");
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

        // Configure looping clip names from defaultClipAnimations
        ModelImporterClipAnimation[] defaults = importer.defaultClipAnimations;
        var discoveredNames = new List<string>();
        var configuredClips = new List<ModelImporterClipAnimation>();
        for (int i = 0; i < defaults.Length; i++)
        {
            ModelImporterClipAnimation clip = defaults[i];
            discoveredNames.Add(clip.name);

            if (clip.name.IndexOf("WalkWobble", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "WalkWobble";
                clip.loopTime = true;
                clip.loopPose = true;
            }
            else if (clip.name.IndexOf("Idle", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                clip.name = "Idle";
                clip.loopTime = true;
                clip.loopPose = true;
            }

            configuredClips.Add(clip);
        }

        importer.clipAnimations = configuredClips.ToArray();
        importer.SaveAndReimport();

        // 4. Load Idle and WalkWobble AnimationClips
        AnimationClip idleClip = null;
        AnimationClip walkClip = null;
        UnityEngine.Object[] fbxAssets = AssetDatabase.LoadAllAssetsAtPath(FbxPath);
        for (int i = 0; i < fbxAssets.Length; i++)
        {
            if (fbxAssets[i] is AnimationClip clip && !clip.name.StartsWith("__preview__", StringComparison.Ordinal))
            {
                if (string.Equals(clip.name, "Idle", StringComparison.OrdinalIgnoreCase))
                {
                    idleClip = clip;
                }
                else if (string.Equals(clip.name, "WalkWobble", StringComparison.OrdinalIgnoreCase))
                {
                    walkClip = clip;
                }
            }
        }

        if (idleClip == null || walkClip == null)
        {
            Debug.LogError(
                $"MOONFLOWER_SETUP_ERROR: Missing animation clip(s). Discovered default clips: [{string.Join(", ", discoveredNames)}], " +
                $"idleClip={(idleClip != null ? idleClip.name : "null")}, walkClip={(walkClip != null ? walkClip.name : "null")}");
            return;
        }

        // 5. Build AnimatorController (Idle <-> WalkWobble controlled by bool "IsWalking")
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(ControllerPath) != null)
        {
            AssetDatabase.DeleteAsset(ControllerPath);
        }

        AnimatorController controller = AnimatorController.CreateAnimatorControllerAtPath(ControllerPath);
        controller.AddParameter("IsWalking", AnimatorControllerParameterType.Bool);
        AnimatorStateMachine sm = controller.layers[0].stateMachine;

        AnimatorState idleState = sm.AddState("Idle", new Vector3(260f, 80f, 0f));
        idleState.motion = idleClip;
        sm.defaultState = idleState;

        AnimatorState walkState = sm.AddState("WalkWobble", new Vector3(260f, 190f, 0f));
        walkState.motion = walkClip;

        AnimatorStateTransition toWalk = idleState.AddTransition(walkState);
        toWalk.hasExitTime = false;
        toWalk.duration = 0.12f;
        toWalk.AddCondition(AnimatorConditionMode.If, 0f, "IsWalking");

        AnimatorStateTransition toIdle = walkState.AddTransition(idleState);
        toIdle.hasExitTime = false;
        toIdle.duration = 0.18f;
        toIdle.AddCondition(AnimatorConditionMode.IfNot, 0f, "IsWalking");

        EditorUtility.SetDirty(controller);
        AssetDatabase.SaveAssets();

        // 6. Rebuild Arena3D_Plant_Moonflower.prefab IN PLACE (preserves existing .meta GUID!)
        GameObject fbxPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(FbxPath);
        if (fbxPrefab == null)
        {
            Debug.LogError($"MOONFLOWER_SETUP_ERROR: Could not load FBX GameObject at {FbxPath}");
            return;
        }

        GameObject root = new GameObject("Arena3D_Plant_Moonflower");
        try
        {
            MoonflowerWalkAnimator walkAnim = root.AddComponent<MoonflowerWalkAnimator>();

            GameObject offsetPivot = new GameObject("ModelOffsetPivot");
            offsetPivot.transform.SetParent(root.transform, false);
            offsetPivot.transform.localPosition = new Vector3(0f, -0.95f, 0f);
            offsetPivot.transform.localRotation = Quaternion.identity;

            GameObject modelObj = (GameObject)PrefabUtility.InstantiatePrefab(fbxPrefab);
            modelObj.name = "MoonflowerModel";
            modelObj.transform.SetParent(offsetPivot.transform, false);
            modelObj.transform.localPosition = Vector3.zero;
            // Preserve the FBX importer's axis-conversion rotation (-90 deg X from Blender Z-up)
            Quaternion baseRot = modelObj.transform.localRotation;
            modelObj.transform.localScale = Vector3.one;

            // Assign materials explicitly as belt-and-suspenders alongside ModelImporter remap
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
                        sharedMats[m] = mats[r.name.Contains("Petal") ? "MF_Petal_Mat" : "MF_Foliage_Mat"];
                        changed = true;
                    }
                }
                if (changed) r.sharedMaterials = sharedMats;

                if (r.TryGetComponent<MeshFilter>(out var mf) && mf.sharedMesh != null)
                {
                    totalTris += mf.sharedMesh.triangles.Length / 3;
                }
            }

            // Guarantee Moonflower faces +Z forward (Arena convention)
            float eyeZ = GetPartCenterZ(modelObj, "MF_Eye_L");
            float calyxZ = GetPartCenterZ(modelObj, "MF_Calyx");
            bool rotated180 = false;
            if (!float.IsNaN(eyeZ) && !float.IsNaN(calyxZ) && eyeZ < calyxZ)
            {
                offsetPivot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f);
                modelObj.transform.localRotation = baseRot;
                rotated180 = true;
                eyeZ = GetPartCenterZ(modelObj, "MF_Eye_L");
                calyxZ = GetPartCenterZ(modelObj, "MF_Calyx");
            }

            Avatar fbxAvatar = AssetDatabase.LoadAssetAtPath<Avatar>(FbxPath);
            Animator anim = modelObj.GetComponent<Animator>();
            if (anim == null) anim = modelObj.AddComponent<Animator>();
            anim.avatar = fbxAvatar;
            anim.runtimeAnimatorController = controller;
            anim.applyRootMotion = false;
            anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
            walkAnim.targetAnimator = anim;

            PrefabUtility.SaveAsPrefabAsset(root, PrefabPath);
            AssetDatabase.SaveAssets();

            string prefabGuid = AssetDatabase.AssetPathToGUID(PrefabPath);
            var matShaders = new List<string>();
            foreach (var kvp in mats)
            {
                matShaders.Add($"{kvp.Key}:{kvp.Value.shader.name}");
            }

            Debug.Log(
                $"MOONFLOWER_UNITY_SETUP_OK | guid={prefabGuid} | renderers={renderers.Length} | tris={totalTris} | " +
                $"avatar={(fbxAvatar != null ? fbxAvatar.name : "null")} | avatarValid={(fbxAvatar != null && fbxAvatar.isValid)} | " +
                $"rotated180={rotated180} | eyeZ={eyeZ:F3} | calyxZ={calyxZ:F3} | " +
                $"idleLoop={idleClip.isLooping} | walkLoop={walkClip.isLooping} | " +
                $"clips=[{string.Join(", ", discoveredNames)}] | mats=[{string.Join(", ", matShaders)}]");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
        }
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

    private static Material CreateOrUpdateMaterial(
        string assetPath,
        Shader shader,
        Color baseColor,
        float smoothness,
        Texture2D baseMap = null,
        Color? emissionColor = null,
        Texture2D emissionMap = null)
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
            if (mat.HasProperty("_EmissionMap")) mat.SetTexture("_EmissionMap", emissionMap);
        }
        else
        {
            mat.DisableKeyword("_EMISSION");
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", Color.black);
            if (mat.HasProperty("_EmissionMap")) mat.SetTexture("_EmissionMap", null);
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
