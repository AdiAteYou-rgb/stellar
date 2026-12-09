#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Configures the 8 stylized 3D Arena obstacle FBX imports, shared textures, URP Lit materials,
/// and creates unit-normalized prefabs in Assets/Resources/Prefabs/Arena3D/Obstacles/.
/// </summary>
public static class ArenaObstaclesAssetSetup
{
    private const string ModelsDir = "Assets/Resources/Models/ArenaObstacles";
    private const string TexturesDir = "Assets/Resources/Models/ArenaObstacles/Textures";
    private const string MaterialsDir = "Assets/Resources/Models/ArenaObstacles/Materials";
    private const string PrefabsDir = "Assets/Resources/Prefabs/Arena3D/Obstacles";

    private static readonly string[] ObstacleNames =
    {
        "Rock",
        "Tree",
        "StonePillar",
        "FallenLog",
        "Crate",
        "Bush",
        "StoneWall",
        "HedgeWall"
    };

    [MenuItem("Tools/Setup Arena 3D Obstacles")]
    public static void SetupArenaObstacles()
    {
        EnsureFolder("Assets/Resources/Models");
        EnsureFolder(ModelsDir);
        EnsureFolder(TexturesDir);
        EnsureFolder(MaterialsDir);
        EnsureFolder("Assets/Resources/Prefabs/Arena3D");
        EnsureFolder(PrefabsDir);

        // 1. Configure Shared Obstacle Textures (Repeat wrap for seamless tiling)
        Texture2D stoneTex = ConfigureTexture($"{TexturesDir}/Obs_Stone_BaseColor.png", 512);
        Texture2D barkTex = ConfigureTexture($"{TexturesDir}/Obs_Bark_BaseColor.png", 512);
        Texture2D woodTex = ConfigureTexture($"{TexturesDir}/Obs_Wood_BaseColor.png", 512);
        Texture2D foliageTex = ConfigureTexture($"{TexturesDir}/Obs_Foliage_BaseColor.png", 512);
        Texture2D mossTex = ConfigureTexture($"{TexturesDir}/Obs_Moss_BaseColor.png", 512);

        // 2. Create/Update 8 Shared URP Lit Materials
        Shader urpLit = FindUrpLitShader();
        var mats = new Dictionary<string, Material>
        {
            ["OBS_Stone_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_Stone_Mat.mat", urpLit, Color.white, 0.22f, 0f, stoneTex),
            ["OBS_Bark_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_Bark_Mat.mat", urpLit, Color.white, 0.18f, 0f, barkTex),
            ["OBS_Wood_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_Wood_Mat.mat", urpLit, Color.white, 0.32f, 0f, woodTex),
            ["OBS_Foliage_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_Foliage_Mat.mat", urpLit, Color.white, 0.42f, 0f, foliageTex),
            ["OBS_Moss_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_Moss_Mat.mat", urpLit, Color.white, 0.28f, 0f, mossTex),
            ["OBS_Metal_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_Metal_Mat.mat", urpLit, ParseHex("#30353D"), 0.65f, 0.70f),
            ["OBS_Berry_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_Berry_Mat.mat", urpLit, ParseHex("#E8354E"), 0.75f, 0f),
            ["OBS_WoodCut_Mat"] = CreateOrUpdateLitMaterial($"{MaterialsDir}/OBS_WoodCut_Mat.mat", urpLit, ParseHex("#D8B178"), 0.30f, 0f),
        };

        AssetDatabase.SaveAssets();

        // 3. Configure FBX importers and build unit-normalized prefabs (1x1x1 grounded at y in [0,1])
        var summaryParts = new List<string>();
        for (int i = 0; i < ObstacleNames.Length; i++)
        {
            string obsName = ObstacleNames[i];
            string fbxPath = $"{ModelsDir}/Obstacle_{obsName}.fbx";
            string prefabPath = $"{PrefabsDir}/ArenaObstacle_{obsName}.prefab";

            ModelImporter importer = AssetImporter.GetAtPath(fbxPath) as ModelImporter;
            if (importer == null)
            {
                Debug.LogError($"ARENA_OBSTACLES_SETUP_ERROR: ModelImporter not found at {fbxPath}");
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

            GameObject fbxPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);
            if (fbxPrefab == null)
            {
                Debug.LogError($"ARENA_OBSTACLES_SETUP_ERROR: Could not load FBX GameObject at {fbxPath}");
                return;
            }

            GameObject root = new GameObject($"ArenaObstacle_{obsName}");
            try
            {
                // VisualPivot has identity rotation so normalizing bounds scales cleanly along prefab X/Y/Z
                GameObject pivot = new GameObject("VisualPivot");
                pivot.transform.SetParent(root.transform, false);
                pivot.transform.localPosition = Vector3.zero;
                pivot.transform.localRotation = Quaternion.identity;
                pivot.transform.localScale = Vector3.one;

                GameObject visual = (GameObject)PrefabUtility.InstantiatePrefab(fbxPrefab);
                visual.name = "Visual";
                visual.transform.SetParent(pivot.transform, false);
                visual.transform.localPosition = Vector3.zero;
                visual.transform.localScale = Vector3.one;

                Collider[] childCols = visual.GetComponentsInChildren<Collider>(true);
                for (int c = 0; c < childCols.Length; c++)
                {
                    UnityEngine.Object.DestroyImmediate(childCols[c]);
                }

                Renderer[] renderers = visual.GetComponentsInChildren<Renderer>(true);
                int tris = 0;
                for (int rIdx = 0; rIdx < renderers.Length; rIdx++)
                {
                    Renderer r = renderers[rIdx];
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
                            sharedMats[m] = mats["OBS_Stone_Mat"];
                            changed = true;
                        }
                    }
                    if (changed) r.sharedMaterials = sharedMats;

                    if (r.TryGetComponent<MeshFilter>(out var mf) && mf.sharedMesh != null)
                    {
                        tris += mf.sharedMesh.triangles.Length / 3;
                    }
                }

                Bounds rawBounds = MeasureMeshBoundsInSpace(root.transform);
                Vector3 rawSize = rawBounds.size;
                Vector3 normScale = new Vector3(
                    1f / Mathf.Max(0.001f, rawSize.x),
                    1f / Mathf.Max(0.001f, rawSize.y),
                    1f / Mathf.Max(0.001f, rawSize.z));

                pivot.transform.localScale = normScale;
                Vector3 scaledCenter = Vector3.Scale(rawBounds.center, normScale);
                float scaledMinY = rawBounds.min.y * normScale.y;
                pivot.transform.localPosition = new Vector3(-scaledCenter.x, -scaledMinY, -scaledCenter.z);

                Bounds finalBounds = MeasureMeshBoundsInSpace(root.transform);

                BoxCollider boxCol = root.AddComponent<BoxCollider>();
                boxCol.center = new Vector3(0f, 0.5f, 0f);
                boxCol.size = Vector3.one;

                PrefabUtility.SaveAsPrefabAsset(root, prefabPath);
                summaryParts.Add(
                    $"{obsName}(tris={tris},size={finalBounds.size.x:F2}x{finalBounds.size.y:F2}x{finalBounds.size.z:F2},minY={finalBounds.min.y:F3})");
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(root);
            }
        }

        AssetDatabase.SaveAssets();

        Debug.Log($"ARENA_OBSTACLES_SETUP_OK | count={ObstacleNames.Length} | [{string.Join(", ", summaryParts)}]");
    }

    private static Bounds MeasureMeshBoundsInSpace(Transform targetSpace)
    {
        MeshFilter[] filters = targetSpace.GetComponentsInChildren<MeshFilter>(true);
        bool hasAny = false;
        Bounds bounds = new Bounds(Vector3.zero, Vector3.zero);
        Matrix4x4 worldToTarget = targetSpace.worldToLocalMatrix;

        for (int i = 0; i < filters.Length; i++)
        {
            Mesh mesh = filters[i].sharedMesh;
            if (mesh == null) continue;

            Matrix4x4 toTarget = worldToTarget * filters[i].transform.localToWorldMatrix;
            Vector3[] verts = mesh.vertices;
            for (int v = 0; v < verts.Length; v++)
            {
                Vector3 p = toTarget.MultiplyPoint3x4(verts[v]);
                if (!hasAny)
                {
                    bounds = new Bounds(p, Vector3.zero);
                    hasAny = true;
                }
                else
                {
                    bounds.Encapsulate(p);
                }
            }
        }

        return bounds;
    }

    private static Texture2D ConfigureTexture(string assetPath, int maxSize)
    {
        TextureImporter ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
        if (ti != null)
        {
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.maxTextureSize = maxSize;
            ti.wrapMode = TextureWrapMode.Repeat;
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
        float metallic,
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
        if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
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
