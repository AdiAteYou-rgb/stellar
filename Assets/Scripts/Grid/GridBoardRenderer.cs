using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Renders the screen-scaled 2D hand-drawn background, aligns the 5x8 invisible tile overlays
/// and defense line directly over the background squares, and manages hover highlights and preview ghosts.
/// </summary>
public class GridBoardRenderer : MonoBehaviour
{
    private GridManager grid;
    private GameObject tilesContainer;
    private SpriteRenderer[,] tileSprites;
    private SpriteRenderer backgroundRenderer;
    private SpriteRenderer defenseLineRenderer;
    private readonly GameObject[] previewGhosts = new GameObject[PlaceholderPlant.PlantTypeCount];
    private readonly GameObject[] zombiePreviewGhosts = new GameObject[4];
    private readonly List<Vector2Int> highlightedTiles = new List<Vector2Int>();

    private int hoveredRow = -1;
    private int hoveredCol = -1;
    private int prevHoveredRow = -1;
    private int prevHoveredCol = -1;
    private bool prevIsPlantSelected = false;
    private PlantType prevSelectedPlantType = PlantType.Moonflower;
    private bool prevIsZombieSelected = false;
    private bool prevCanPlaceOrOccupied = false;

    private float lastViewWidth = -1f;
    private float lastViewHeight = -1f;

    public GameObject TilesContainer => tilesContainer;
    public int HoveredRow => hoveredRow;
    public int HoveredCol => hoveredCol;

    public void InitializeBoard(GridManager manager)
    {
        grid = manager;
        int rows = grid.rows;
        int columns = grid.columns;

        tileSprites = new SpriteRenderer[rows, columns];

        DisableWallMeshRenderer();
        DestroyLegacyWallVisuals();

        if (tilesContainer != null)
        {
            Destroy(tilesContainer);
            tilesContainer = null;
        }

        Transform existingChild = transform.Find("TileSpotsContainer");
        if (existingChild != null)
        {
            Destroy(existingChild.gameObject);
        }

        GameObject existingRoot = GameObject.Find("TileSpotsContainer");
        if (existingRoot != null)
        {
            Destroy(existingRoot);
        }

        tilesContainer = new GameObject("TileSpotsContainer");
        tilesContainer.transform.SetPositionAndRotation(transform.position, Quaternion.identity);
        tilesContainer.transform.localScale = Vector3.one;

        BuildGameplayBackground();
        BuildTileOverlays(rows, columns);
        BuildDefenseLineMarker();
        CreatePreviewGhosts();

        prevHoveredRow = -1;
        prevHoveredCol = -1;
        highlightedTiles.Clear();
        lastViewWidth = grid.CurrentViewWidth;
        lastViewHeight = grid.CurrentViewHeight;
    }

    public void EnsureEditModeBackground(GridManager manager)
    {
        if (Application.isPlaying || manager == null) return;
        grid = manager;

        DisableWallMeshRenderer();

        Sprite bgSprite = ResolveBackgroundSprite();
        if (bgSprite == null) return;

        Transform bgTf = transform.Find("EditModeGameplayBackground");
        GameObject bgObj;
        if (bgTf == null)
        {
            bgObj = new GameObject("EditModeGameplayBackground");
            bgObj.transform.SetParent(transform, false);
        }
        else
        {
            bgObj = bgTf.gameObject;
        }

        SpriteRenderer sr = bgObj.GetComponent<SpriteRenderer>();
        if (sr == null) sr = bgObj.AddComponent<SpriteRenderer>();
        if (sr.sprite != bgSprite) sr.sprite = bgSprite;
        if (sr.sortingOrder != -20) sr.sortingOrder = -20;

        float sprW = Mathf.Max(0.01f, bgSprite.rect.width / bgSprite.pixelsPerUnit);
        float sprH = Mathf.Max(0.01f, bgSprite.rect.height / bgSprite.pixelsPerUnit);
        float wallThick = Mathf.Max(0.01f, grid.wallThickness);
        Vector3 desiredLocalPos = new Vector3(0f, 0f, -0.5f + (0.02f / wallThick));
        Vector3 desiredLocalScale = new Vector3(1f / sprW, 1f / sprH, 1f);

        if (Vector3.Distance(bgObj.transform.localPosition, desiredLocalPos) > 0.0005f)
        {
            bgObj.transform.localPosition = desiredLocalPos;
        }
        if (bgObj.transform.localRotation != Quaternion.identity)
        {
            bgObj.transform.localRotation = Quaternion.identity;
        }
        if (Vector3.Distance(bgObj.transform.localScale, desiredLocalScale) > 0.0005f)
        {
            bgObj.transform.localScale = desiredLocalScale;
        }
    }

    public void SyncScreenLayoutIfNeeded(PlaceholderPlant[,] placedPlants)
    {
        if (grid == null || tilesContainer == null) return;

        float viewW = grid.CurrentViewWidth;
        float viewH = grid.CurrentViewHeight;
        if (Mathf.Abs(viewW - lastViewWidth) <= 0.002f && Mathf.Abs(viewH - lastViewHeight) <= 0.002f)
        {
            return;
        }

        lastViewWidth = viewW;
        lastViewHeight = viewH;

        UpdateBackgroundTransform();
        UpdateDefenseLineTransform();

        int rows = grid.rows;
        int columns = grid.columns;
        if (tileSprites != null)
        {
            Vector3 tileScale = GetTileOverlayScale();
            for (int r = 0; r < rows && r < tileSprites.GetLength(0); r++)
            {
                for (int c = 0; c < columns && c < tileSprites.GetLength(1); c++)
                {
                    SpriteRenderer sr = tileSprites[r, c];
                    if (sr == null) continue;
                    sr.transform.position = GetTileWorldPosition(r, c, -0.01f);
                    sr.transform.localScale = tileScale;
                }
            }
        }

        for (int i = 0; i < previewGhosts.Length; i++)
        {
            if (previewGhosts[i] != null)
            {
                grid.FitPlantToCurrentTile(previewGhosts[i], (PlantType)i);
            }
        }
        for (int i = 0; i < zombiePreviewGhosts.Length; i++)
        {
            if (zombiePreviewGhosts[i] != null)
            {
                grid.FitZombieToCurrentTile(zombiePreviewGhosts[i], (ZombieType)i);
            }
        }

        if (placedPlants != null)
        {
            for (int r = 0; r < rows && r < placedPlants.GetLength(0); r++)
            {
                for (int c = 0; c < columns && c < placedPlants.GetLength(1); c++)
                {
                    PlaceholderPlant plant = placedPlants[r, c];
                    if (plant == null || plant.column != c) continue;

                    plant.transform.position = grid.GetPlantVisualWorldPosition(r, c, plant.plantType, -0.25f);
                    grid.FitPlantToCurrentTile(plant.gameObject, plant.plantType);
                    plant.GetComponent<PlantBobber>()?.SetBasePosition(plant.transform.localPosition);
                }
            }
        }
    }

    private void DisableWallMeshRenderer()
    {
        Renderer wallRend = GetComponent<Renderer>();
        if (wallRend != null && wallRend.enabled)
        {
            wallRend.enabled = false;
        }
    }

    private void DestroyLegacyWallVisuals()
    {
        DestroyChildIfExists("GardenFrame");
        DestroyChildIfExists("DefenseLineMarker");
        DestroyChildIfExists("EditModeGameplayBackground");
    }

    private void DestroyChildIfExists(string childName)
    {
        Transform child = transform.Find(childName);
        if (child == null) return;
        if (Application.isPlaying) Destroy(child.gameObject);
        else DestroyImmediate(child.gameObject);
    }

    private Sprite ResolveBackgroundSprite()
    {
        if (grid != null && grid.GameConfig != null && grid.GameConfig.gameplayBackgroundSprite != null)
        {
            return grid.GameConfig.gameplayBackgroundSprite;
        }
        return GameVisuals.GetGameplayBackgroundSprite();
    }

    private void BuildGameplayBackground()
    {
        GameObject bgObj = new GameObject("GameplayBackground");
        bgObj.transform.SetParent(tilesContainer.transform, false);
        backgroundRenderer = bgObj.AddComponent<SpriteRenderer>();
        backgroundRenderer.sprite = ResolveBackgroundSprite();
        backgroundRenderer.sortingOrder = -20;
        UpdateBackgroundTransform();
    }

    private void UpdateBackgroundTransform()
    {
        if (backgroundRenderer == null || grid == null) return;

        if (backgroundRenderer.sprite == null)
        {
            backgroundRenderer.sprite = ResolveBackgroundSprite();
        }
        Sprite spr = backgroundRenderer.sprite;
        if (spr == null) return;

        float sprW = Mathf.Max(0.01f, spr.rect.width / spr.pixelsPerUnit);
        float sprH = Mathf.Max(0.01f, spr.rect.height / spr.pixelsPerUnit);

        backgroundRenderer.transform.position = new Vector3(
            transform.position.x,
            transform.position.y,
            transform.position.z - (grid.wallThickness * 0.5f) + 0.02f
        );
        backgroundRenderer.transform.rotation = Quaternion.identity;
        backgroundRenderer.transform.localScale = new Vector3(
            grid.CurrentViewWidth / sprW,
            grid.CurrentViewHeight / sprH,
            1f
        );
    }

    private void BuildTileOverlays(int rows, int columns)
    {
        Sprite tileSprite = GameVisuals.GetSolidWhiteTileSprite();
        Vector3 tileScale = GetTileOverlayScale();

        for (int r = 0; r < rows; r++)
        {
            for (int c = 0; c < columns; c++)
            {
                GameObject tileObj = new GameObject($"Tile_{r}_{c}");
                tileObj.transform.SetParent(tilesContainer.transform, true);
                tileObj.transform.position = GetTileWorldPosition(r, c, -0.01f);
                tileObj.transform.rotation = Quaternion.identity;
                tileObj.transform.localScale = tileScale;

                SpriteRenderer sr = tileObj.AddComponent<SpriteRenderer>();
                sr.sprite = tileSprite;
                sr.sortingOrder = 2;
                sr.color = GetBaseTileColor(r, c);
                tileSprites[r, c] = sr;
            }
        }
    }

    private Vector3 GetTileOverlayScale()
    {
        return new Vector3(
            Mathf.Max(0.1f, grid.TileWidth - grid.tilePadding),
            Mathf.Max(0.1f, grid.TileHeight - grid.tilePadding),
            1.0f
        );
    }

    private void BuildDefenseLineMarker()
    {
        GameObject defenseLineObj = new GameObject("DefenseLineMarker");
        defenseLineObj.transform.SetParent(tilesContainer.transform, false);
        defenseLineRenderer = defenseLineObj.AddComponent<SpriteRenderer>();
        defenseLineRenderer.sprite = GameVisuals.GetSolidWhiteTileSprite();
        defenseLineRenderer.sortingOrder = 3;
        defenseLineRenderer.color = new Color(1.0f, 0.22f, 0.26f, 0.58f);
        UpdateDefenseLineTransform();
    }

    private void UpdateDefenseLineTransform()
    {
        if (defenseLineRenderer == null || grid == null) return;

        float centerY = (grid.GridBottomY + grid.GridTopY) * 0.5f;
        defenseLineRenderer.transform.position = new Vector3(
            grid.DefenseLineX,
            centerY,
            transform.position.z - (grid.wallThickness * 0.5f) - 0.02f
        );
        defenseLineRenderer.transform.rotation = Quaternion.identity;
        defenseLineRenderer.transform.localScale = new Vector3(0.06f, grid.GridWorldHeight, 1.0f);
    }

    private void CreatePreviewGhosts()
    {
        for (int i = 0; i < previewGhosts.Length; i++)
        {
            if (previewGhosts[i] != null)
            {
                Destroy(previewGhosts[i]);
            }
            PlantType pType = (PlantType)i;
            previewGhosts[i] = GameVisuals.CreatePlant(pType, $"PreviewGhost_{pType}", isGhost: true, grid.TileWidth, grid.TileHeight);
            grid.FitPlantToCurrentTile(previewGhosts[i], pType);
            if (tilesContainer != null)
            {
                previewGhosts[i].transform.SetParent(tilesContainer.transform, true);
            }
            previewGhosts[i].SetActive(false);
        }

        for (int i = 0; i < zombiePreviewGhosts.Length; i++)
        {
            if (zombiePreviewGhosts[i] != null)
            {
                Destroy(zombiePreviewGhosts[i]);
            }
            ZombieType zType = (ZombieType)i;
            zombiePreviewGhosts[i] = GameVisuals.CreateZombie(zType, $"ZombiePreviewGhost_{zType}", isGhost: true, grid.TileWidth, grid.TileHeight);
            grid.FitZombieToCurrentTile(zombiePreviewGhosts[i], zType);
            if (tilesContainer != null)
            {
                zombiePreviewGhosts[i].transform.SetParent(tilesContainer.transform, true);
            }
            zombiePreviewGhosts[i].SetActive(false);
        }
    }

    public void UpdateHoveredTile(Camera targetCamera)
    {
        hoveredRow = -1;
        hoveredCol = -1;

        if (targetCamera == null || grid == null)
        {
            return;
        }

        Ray ray = targetCamera.ScreenPointToRay(Input.mousePosition);
        Vector3 wallFrontCenter = transform.position - transform.forward * (grid.wallThickness * 0.5f);
        Plane wallPlane = new Plane(-transform.forward, wallFrontCenter);

        if (wallPlane.Raycast(ray, out float enter))
        {
            Vector3 hitPoint = ray.GetPoint(enter);
            float localX = hitPoint.x - grid.GridLeftX;
            float localY = hitPoint.y - grid.GridBottomY;
            float gridW = grid.GridWorldWidth;
            float gridH = grid.GridWorldHeight;

            if (localY >= 0f && localY < gridH)
            {
                if (localX >= 0f && localX < gridW)
                {
                    hoveredCol = Mathf.Clamp(Mathf.FloorToInt(localX / grid.TileWidth), 0, grid.columns - 1);
                    hoveredRow = Mathf.Clamp(Mathf.FloorToInt(localY / grid.TileHeight), 0, grid.rows - 1);
                }
                else if (grid.isZombieSelected && hitPoint.x >= grid.GridRightX && hitPoint.x <= grid.ScreenRightX)
                {
                    hoveredCol = grid.columns - 1;
                    hoveredRow = Mathf.Clamp(Mathf.FloorToInt(localY / grid.TileHeight), 0, grid.rows - 1);
                }
            }
        }
    }

    public void HideAllPreviewGhosts()
    {
        for (int i = 0; i < previewGhosts.Length; i++)
        {
            if (previewGhosts[i] != null && previewGhosts[i].activeSelf)
            {
                previewGhosts[i].SetActive(false);
            }
        }
        for (int i = 0; i < zombiePreviewGhosts.Length; i++)
        {
            if (zombiePreviewGhosts[i] != null && zombiePreviewGhosts[i].activeSelf)
            {
                zombiePreviewGhosts[i].SetActive(false);
            }
        }
    }

    public void UpdateTileHighlightsAndGhost(
        PlaceholderPlant[,] placedPlants,
        bool isPlantSelected,
        PlantType selectedPlantType,
        bool isZombieSelected,
        ZombieType selectedZombieType,
        bool canAffordPlant,
        bool canAffordZombie)
    {
        if (tileSprites == null || grid == null)
        {
            return;
        }

        int rows = grid.rows;
        int columns = grid.columns;

        bool canPlacePlant = false;
        int plantSpanX = 1;
        int plantAnchorCol = hoveredCol;
        if (isPlantSelected && hoveredRow >= 0 && hoveredCol >= 0)
        {
            plantSpanX = grid.GetPlantTileSpanX(selectedPlantType);
            plantAnchorCol = grid.GetPlacementAnchorCol(hoveredCol, selectedPlantType);
            canPlacePlant = grid.CanPlacePlantAt(hoveredRow, plantAnchorCol, selectedPlantType);
        }

        bool hoveredOccupied = hoveredRow >= 0 && hoveredRow < rows && hoveredCol >= 0 && hoveredCol < columns && placedPlants[hoveredRow, hoveredCol] != null;
        bool stateFlag = isPlantSelected ? canPlacePlant : hoveredOccupied;

        if (hoveredRow != prevHoveredRow
            || hoveredCol != prevHoveredCol
            || isPlantSelected != prevIsPlantSelected
            || selectedPlantType != prevSelectedPlantType
            || isZombieSelected != prevIsZombieSelected
            || stateFlag != prevCanPlaceOrOccupied)
        {
            for (int i = 0; i < highlightedTiles.Count; i++)
            {
                Vector2Int cell = highlightedTiles[i];
                if (cell.x >= 0 && cell.x < rows && cell.y >= 0 && cell.y < columns)
                {
                    SpriteRenderer prevSr = tileSprites[cell.x, cell.y];
                    if (prevSr != null)
                    {
                        prevSr.color = GetBaseTileColor(cell.x, cell.y);
                    }
                }
            }
            highlightedTiles.Clear();

            if (hoveredRow >= 0 && hoveredRow < rows && hoveredCol >= 0 && hoveredCol < columns)
            {
                if (isZombieSelected)
                {
                    SpriteRenderer curSr = tileSprites[hoveredRow, hoveredCol];
                    if (curSr != null)
                    {
                        bool allowed = grid.IsColumnAllowedForZombie(hoveredCol);
                        curSr.color = allowed
                            ? new Color(0.82f, 0.38f, 0.98f, 0.38f)
                            : new Color(1.0f, 0.25f, 0.25f, 0.42f);
                        highlightedTiles.Add(new Vector2Int(hoveredRow, hoveredCol));
                    }
                }
                else if (isPlantSelected)
                {
                    Color col = canPlacePlant
                        ? new Color(0.45f, 1.0f, 0.45f, 0.36f)
                        : new Color(1.0f, 0.25f, 0.25f, 0.42f);

                    int highlightCount = canPlacePlant ? plantSpanX : 1;
                    int highlightStartCol = canPlacePlant ? plantAnchorCol : hoveredCol;
                    for (int i = 0; i < highlightCount; i++)
                    {
                        int c = highlightStartCol + i;
                        if (c < 0 || c >= columns) continue;
                        SpriteRenderer curSr = tileSprites[hoveredRow, c];
                        if (curSr != null)
                        {
                            curSr.color = col;
                            highlightedTiles.Add(new Vector2Int(hoveredRow, c));
                        }
                    }
                }
                else
                {
                    SpriteRenderer curSr = tileSprites[hoveredRow, hoveredCol];
                    if (curSr != null)
                    {
                        curSr.color = hoveredOccupied
                            ? new Color(1.0f, 1.0f, 1.0f, 0.16f)
                            : new Color(1.0f, 1.0f, 1.0f, 0.10f);
                        highlightedTiles.Add(new Vector2Int(hoveredRow, hoveredCol));
                    }
                }
            }

            prevHoveredRow = hoveredRow;
            prevHoveredCol = hoveredCol;
            prevIsPlantSelected = isPlantSelected;
            prevSelectedPlantType = selectedPlantType;
            prevIsZombieSelected = isZombieSelected;
            prevCanPlaceOrOccupied = stateFlag;
        }

        bool showPlantGhost = isPlantSelected
                              && canAffordPlant
                              && hoveredRow >= 0
                              && hoveredCol >= 0
                              && canPlacePlant;

        for (int i = 0; i < previewGhosts.Length; i++)
        {
            GameObject ghost = previewGhosts[i];
            if (ghost == null) continue;

            bool active = showPlantGhost && ((int)selectedPlantType == i);
            ghost.SetActive(active);
            if (active)
            {
                ghost.transform.position = grid.GetPlantVisualWorldPosition(hoveredRow, plantAnchorCol, selectedPlantType, -0.25f);
            }
        }

        bool showZombieGhost = isZombieSelected
                               && canAffordZombie
                               && hoveredRow >= 0
                               && hoveredCol >= 0
                               && grid.IsColumnAllowedForZombie(hoveredCol);

        for (int i = 0; i < zombiePreviewGhosts.Length; i++)
        {
            GameObject ghost = zombiePreviewGhosts[i];
            if (ghost == null) continue;

            bool active = showZombieGhost && ((int)selectedZombieType == i);
            ghost.SetActive(active);
            if (active)
            {
                ghost.transform.position = grid.GetZombieVisualWorldPosition(hoveredRow, hoveredCol, selectedZombieType, -0.3f);
            }
        }
    }

    public Vector3 GetTileWorldPosition(int row, int column, float surfaceZOffset = -0.05f)
    {
        float leftEdge = grid.GridLeftX;
        float bottomEdge = grid.GridBottomY;

        float x = leftEdge + (column + 0.5f) * grid.TileWidth;
        float y = bottomEdge + (row + 0.5f) * grid.TileHeight;
        float z = transform.position.z - (grid.wallThickness * 0.5f) + surfaceZOffset;

        return new Vector3(x, y, z);
    }

    public Color GetBaseTileColor(int row, int col)
    {
        return Color.clear;
    }
}
