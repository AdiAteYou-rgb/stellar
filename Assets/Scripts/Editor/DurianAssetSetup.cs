#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Configures the imported goofy low-poly Durian FBX, PNG textures, URP Lit materials,
/// and rebuilds Arena3D_Plant_Durian.prefab in place preserving its GUID and DurianModel roll pivot.
/// </summary>
public static class DurianAssetSetup
{
    private const string ModelDir = "Assets/Resources/Models/Durian";
    private const string TexturesDir = "Assets/Resources/Models/Durian/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/Durian/Materials";
    private const string FbxPath = "Assets/Resources/Models/Durian/Durian.fbx";
    private const string PrefabPath = "Assets/Resources/Prefabs/Arena3D/Arena3D_Plant_Durian.prefab";

    [MenuItem("Tools/Setup Durian 3D Model")]
    public static void SetupDurian()
    {
        EnsureFolder("Assets/Resources/Models");
        EnsureFolder(ModelDir);
        EnsureFolder(TexturesDir);
        EnsureFolder(MaterialsDir);
        EnsureFolder("Assets/Resources/Prefabs/Arena3D");

        // 1. Configure Textures
        Texture2D bodyTex = ConfigureTexture($"{TexturesDir}/Durian_Body_BaseColor.png", maxSize: 1024);
        Texture2D spikeTex = ConfigureTexture($"{TexturesDir}/Durian_Spike_BaseColor.png", maxSize: 512);
        Texture2D eyeLTex = ConfigureTexture($"{TexturesDir}/Durian_Eye_L_BaseColor.png", maxSize: 512);
        Texture2D eyeRTex = ConfigureTexture($"{TexturesDir}/Durian_Eye_R_BaseColor.png", maxSize: 512);
        Texture2D foliageTex = ConfigureTexture($"{TexturesDir}/Durian_Foliage_BaseColor.png", maxSize: 512);

        // 2. Create/Update 7 URP Lit Materials
        Shader urpLit = FindUrpLitShader();
        var mats = new Dictionary<string, Material>
        {
            ["DR_Body_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/DR_Body_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.34f,
                baseMap: bodyTex),

            ["DR_Spike_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/DR_Spike_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.50f,
                baseMap: spikeTex),

            ["DR_Eye_L_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/DR_Eye_L_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.90f,
                baseMap: eyeLTex),

            ["DR_Eye_R_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/DR_Eye_R_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.90f,
                baseMap: eyeRTex),

            ["DR_Foliage_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/DR_Foliage_Mat.mat",
                urpLit,
                Color.white,
                smoothness: 0.44f,
                baseMap: foliageTex),

            ["DR_Stem_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/DR_Stem_Mat.mat",
                urpLit,
                ParseHex("#4F3C18"),
                smoothness: 0.26f),

            ["DR_Brow_Mat"] = CreateOrUpdateLitMaterial(
                $"{MaterialsDir}/DR_Brow_Mat.mat",
                urpLit,
                ParseHex("#3B2208"),
                smoothness: 0.42f),
        };

        AssetDatabase.SaveAssets();

        // 3. Configure FBX Importer (static mesh, material remaps)
        ModelImporter importer = AssetImporter.GetAtPath(FbxPath) as ModelImporter;
        if (importer == null)
        {
            Debug.LogError($"DURIAN_SETUP_ERROR: ModelImporter not found at {FbxPath}");
            return;
        }

        importer.animationType = ModelImporterAnimationType.None;
        importer.importAnimation = false;
        importer.materialImportMode = ModelImporterMaterialImportMode.ImportViaMaterialDescription;

        foreach (var kvp in mats)
        {
            var id = new AssetImporter.SourceAssetIdentifier(typeof(Material), kvp.Key);
            importer.RemoveRemap(id);
            importer.AddRemap(id, kvp.Value);
        }

        importer.SaveAndReimport();

        // 4. Rebuild Arena3D_Plant_Durian.prefab IN PLACE (preserves GUID 06833bb240a630c48a43fb3c562514d0)
        GameObject fbxPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(FbxPath);
        if (fbxPrefab == null)
        {
            Debug.LogError($"DURIAN_SETUP_ERROR: Could not load FBX GameObject at {FbxPath}");
            return;
        }

        GameObject root = new GameObject("Arena3D_Plant_Durian");
        try
        {
            // Keep DurianModel pivot at (0, -0.15, 0) so ArenaCombatController Durian Roll spins smoothly around fruit center
            GameObject pivotObj = new GameObject("DurianModel");
            pivotObj.transform.SetParent(root.transform, false);
            pivotObj.transform.localPosition = new Vector3(0f, -0.15f, 0f);
            pivotObj.transform.localRotation = Quaternion.identity;
            pivotObj.transform.localScale = Vector3.one;

            GameObject meshRoot = (GameObject)PrefabUtility.InstantiatePrefab(fbxPrefab);
            meshRoot.name = "DurianMeshRoot";
            meshRoot.transform.SetParent(pivotObj.transform, false);
            meshRoot.transform.localPosition = new Vector3(0f, -0.80f, 0f);
            // Preserve the FBX importer's axis-conversion rotation (-90 deg X from Blender Z-up)
            Quaternion baseRot = meshRoot.transform.localRotation;
            meshRoot.transform.localScale = Vector3.one;

            // Strip any stray colliders on mesh parts
            Collider[] colliders = meshRoot.GetComponentsInChildren<Collider>(true);
            for (int c = 0; c < colliders.Length; c++)
            {
                UnityEngine.Object.DestroyImmediate(colliders[c]);
            }

            // Explicit material assignment belt-and-suspenders alongside ModelImporter remap
            Renderer[] renderers = meshRoot.GetComponentsInChildren<Renderer>(true);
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

            // Guarantee Durian faces +Z forward (Arena convention)
            float eyeZ = GetPartCenterZ(meshRoot, "DR_Eye_L");
            float bodyCenterZ = GetPartCenterZ(meshRoot, "DR_Body");
            bool rotated180 = false;
            if (!float.IsNaN(eyeZ) && !float.IsNaN(bodyCenterZ) && eyeZ < bodyCenterZ)
            {
                meshRoot.transform.localRotation = Quaternion.Euler(0f, 180f, 0f) * baseRot;
                rotated180 = true;
                eyeZ = GetPartCenterZ(meshRoot, "DR_Eye_L");
                bodyCenterZ = GetPartCenterZ(meshRoot, "DR_Body");
            }

            PrefabUtility.SaveAsPrefabAsset(root, PrefabPath);
            AssetDatabase.SaveAssets();

            string prefabGuid = AssetDatabase.AssetPathToGUID(PrefabPath);
            var matShaders = new List<string>();
            foreach (var kvp in mats)
            {
                matShaders.Add($"{kvp.Key}:{kvp.Value.shader.name}");
            }

            Debug.Log(
                $"DURIAN_UNITY_SETUP_OK | guid={prefabGuid} | renderers={renderers.Length} | tris={totalTris} | " +
                $"rotated180={rotated180} | eyeZ={eyeZ:F3} | bodyCenterZ={bodyCenterZ:F3} | " +
                $"mats=[{string.Join(", ", matShaders)}]");
        }
        finally
        {
            UnityEngine.Object.DestroyImmediate(root);
        }
    }

    private static Material ResolveFallbackMaterial(string objectName, Dictionary<string, Material> mats)
    {
        if (objectName.Contains("Eye_L")) return mats["DR_Eye_L_Mat"];
        if (objectName.Contains("Eye_R")) return mats["DR_Eye_R_Mat"];
        if (objectName.Contains("Brow")) return mats["DR_Brow_Mat"];
        if (objectName.Contains("Spike")) return mats["DR_Spike_Mat"];
        if (objectName.Contains("CrownLeaves")) return mats["DR_Foliage_Mat"];
        if (objectName.Contains("CrownStem")) return mats["DR_Stem_Mat"];
        return mats["DR_Body_Mat"];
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

    private static Material CreateOrUpdateLitMaterial(
        string assetPath,
        Shader shader,
        Color baseColor,
        float smoothness,
        Texture2D baseMap = null)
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
        mat.DisableKeyword("_EMISSION");
        if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", Color.black);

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
