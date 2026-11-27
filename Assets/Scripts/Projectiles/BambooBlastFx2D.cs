using UnityEngine;

/// <summary>
/// Expanding and fading 2D starburst explosion visual spawned when a Bamboo Mortar Shell lands.
/// </summary>
public class BambooBlastFx2D : MonoBehaviour
{
    public GridManager gridManager;
    public float duration = 0.36f;

    private float elapsed = 0f;
    private float targetScale = 2.6f;
    private SpriteRenderer sr;

    public void Initialize(GridManager manager, float splashRadius)
    {
        gridManager = manager;
        sr = GetComponent<SpriteRenderer>();

        float spriteWorldWidth = (sr != null && sr.sprite != null)
            ? (sr.sprite.rect.width / sr.sprite.pixelsPerUnit)
            : 2.0f;
        targetScale = Mathf.Max(1.2f, (splashRadius * 1.85f) / Mathf.Max(0.1f, spriteWorldWidth));
        elapsed = 0f;
        transform.localScale = Vector3.one * (0.30f * targetScale);
    }

    private void Update()
    {
        if (gridManager != null && gridManager.is2DWorldPaused)
        {
            return;
        }

        elapsed += Time.deltaTime;
        float t = Mathf.Clamp01(elapsed / Mathf.Max(0.05f, duration));
        float eased = 1f - Mathf.Pow(1f - t, 3f);

        float curScale = Mathf.Lerp(0.30f * targetScale, targetScale, eased);
        transform.localScale = new Vector3(curScale, curScale, 1f);
        transform.Rotate(0f, 0f, 90f * Time.deltaTime, Space.Self);

        if (sr != null)
        {
            Color c = sr.color;
            c.a = Mathf.Lerp(1f, 0f, t * t);
            sr.color = c;
        }

        if (elapsed >= duration)
        {
            Destroy(gameObject);
        }
    }
}
