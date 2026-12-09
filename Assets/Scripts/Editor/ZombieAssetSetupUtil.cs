#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// Shared URP/Lit/NormalMap configuration, FBX material remapping, and prefab helpers
/// for stylized 3D Zombie Editor setup scripts.
/// </summary>
public static class ZombieAssetSetupUtil
{
    public static Texture2D ConfigureTexture(string path, int maxSize)
    {
        TextureImporter ti = AssetImporter.GetAtPath(path) as TextureImporter;
        if (ti != null)
        {
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.maxTextureSize = maxSize;
            ti.wrapMode = TextureWrapMode.Repeat;
            ti.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    public static Texture2D ConfigureNormalMap(string path, int maxSize)
    {
        TextureImporter ti = AssetImporter.GetAtPath(path) as TextureImporter;
        if (ti != null)
        {
            ti.textureType = TextureImporterType.NormalMap;
            ti.sRGBTexture = false;
            ti.maxTextureSize = maxSize;
            ti.wrapMode = TextureWrapMode.Repeat;
            ti.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    public static Shader FindUrpLitShader()
    {
        return Shader.Find("Universal Render Pipeline/Lit")
            ?? GraphicsSettings.defaultRenderPipeline?.defaultShader
            ?? Shader.Find("Standard");
    }

    public static Shader FindUrpUnlitShader()
    {
        return Shader.Find("Universal Render Pipeline/Unlit")
            ?? Shader.Find("Unlit/Color")
            ?? Shader.Find("Sprites/Default")
            ?? FindUrpLitShader();
    }

    public static Material CreateOrUpdateLitMaterial(
        string path,
        Shader sh,
        Color baseColor,
        float smoothness,
        Texture2D baseMap = null,
        Texture2D normalMap = null,
        float normalScale = 0.85f,
        float metallic = 0f)
    {
        Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (mat == null)
        {
            mat = new Material(sh);
            AssetDatabase.CreateAsset(mat, path);
        }
        else if (mat.shader != sh)
        {
            mat.shader = sh;
        }

        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", baseColor);
        if (mat.HasProperty("_BaseMap")) mat.SetTexture("_BaseMap", baseMap);
        if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smoothness);
        if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);

        if (normalMap != null && mat.HasProperty("_BumpMap"))
        {
            mat.SetTexture("_BumpMap", normalMap);
            if (mat.HasProperty("_BumpScale")) mat.SetFloat("_BumpScale", normalScale);
            mat.EnableKeyword("_NORMALMAP");
        }
        else if (mat.HasProperty("_BumpMap"))
        {
            mat.SetTexture("_BumpMap", null);
            mat.DisableKeyword("_NORMALMAP");
        }

        EditorUtility.SetDirty(mat);
        return mat;
    }

    public static Material CreateOrUpdateUnlitMaterial(string path, Shader sh, Color rgba, bool transparent)
    {
        Material mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (mat == null)
        {
            mat = new Material(sh);
            AssetDatabase.CreateAsset(mat, path);
        }
        else if (mat.shader != sh)
        {
            mat.shader = sh;
        }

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

    public static void RemapMaterials(ModelImporter importer, Dictionary<string, Material> mats)
    {
        foreach (var kvp in mats)
        {
            var id = new AssetImporter.SourceAssetIdentifier(typeof(Material), kvp.Key);
            importer.RemoveRemap(id);
            importer.AddRemap(id, kvp.Value);
        }
    }

    public static Color ParseHex(string hex)
    {
        return ColorUtility.TryParseHtmlString(hex, out Color c) ? c : Color.white;
    }

    public static void EnsureFolder(string folderPath)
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

    public static float GetPartCenterZ(GameObject root, string partName)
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

    public static void EnsureOrientedForward(GameObject obj, string frontPart, string backPart)
    {
        float fz = GetPartCenterZ(obj, frontPart);
        float bz = GetPartCenterZ(obj, backPart);
        if (!float.IsNaN(fz) && !float.IsNaN(bz) && fz < bz)
        {
            obj.transform.localRotation = Quaternion.Euler(0f, 180f, 0f) * obj.transform.localRotation;
        }
    }
}
#endif
