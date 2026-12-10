using UnityEngine;

/// <summary>
/// Renders all 2D gameplay HUD elements inside the left sidebar margin (Defense Timer,
/// Moon/Brain banks, and plant/zombie seed packet buttons), plus clash banner and Game Over modal.
/// </summary>
public class GridHudRenderer : MonoBehaviour
{
    private GridManager grid;

    private readonly struct SidebarLayout
    {
        public readonly float sx;
        public readonly float sy;
        public readonly float uiScale;
        public readonly float sidebarW;
        public readonly float padX;
        public readonly float innerW;
        public readonly bool dualMode;
        public readonly Rect timerRect;
        public readonly Rect moonBankRect;
        public readonly Rect brainBankRect;

        public SidebarLayout(GridManager grid)
        {
            float sw = Mathf.Max(1f, Screen.width);
            float sh = Mathf.Max(1f, Screen.height);
            sx = sw / 1280f;
            sy = sh / 720f;
            uiScale = Mathf.Clamp(Mathf.Min(sx, sy), 0.50f, 2.2f);

            float normLeft = (grid != null && grid.gridNormalizedLeft > 0.05f)
                ? grid.gridNormalizedLeft
                : (250f / 1280f);
            sidebarW = sw * normLeft;
            padX = 10f * sx;
            innerW = Mathf.Max(70f, sidebarW - padX * 2f);

            bool plants = grid == null || grid.canPlacePlants;
            bool zombies = grid != null && grid.canPlaceZombies;
            dualMode = plants && zombies;

            if (dualMode)
            {
                timerRect = new Rect(padX, 10f * sy, innerW, 54f * sy);
                float halfW = (innerW - 6f * sx) * 0.5f;
                moonBankRect = new Rect(padX, 70f * sy, halfW, 48f * sy);
                brainBankRect = new Rect(padX + halfW + 6f * sx, 70f * sy, halfW, 48f * sy);
            }
            else
            {
                timerRect = new Rect(padX, 14f * sy, innerW, 68f * sy);
                moonBankRect = new Rect(padX, 92f * sy, innerW, 60f * sy);
                brainBankRect = moonBankRect;
            }
        }

        public Rect GetPlantButtonRect(int index)
        {
            if (dualMode)
            {
                return new Rect(padX, (122f + index * 54f) * sy, innerW, 49f * sy);
            }
            return new Rect(padX, (160f + index * 72f) * sy, innerW, 64f * sy);
        }

        public Rect GetZombieButtonRect(int index)
        {
            if (dualMode)
            {
                return new Rect(padX, (402f + index * 54f) * sy, innerW, 49f * sy);
            }
            return new Rect(padX, (160f + index * 72f) * sy, innerW, 64f * sy);
        }
    }

    private static float s_LastUiScale = -1f;
    private static GUIStyle s_ClashStyle;
    private static GUIStyle s_TimerStyle;
    private static GUIStyle s_BankStyle;
    private static GUIStyle s_BankLabelStyle;
    private static GUIStyle s_BankValueStyle;
    private static GUIStyle s_PlantBtnStyle;
    private static GUIStyle s_ZombieBtnStyle;
    private static GUIStyle s_GameOverTitleStyle;
    private static GUIStyle s_GameOverDescStyle;
    private static GUIStyle s_GameOverBtnStyle;

    public void Initialize(GridManager manager)
    {
        grid = manager;
    }

    public Rect GetZombieButtonRect(int index)
    {
        return new SidebarLayout(grid).GetZombieButtonRect(index);
    }

    public bool IsPointOverTopHud(Vector2 guiMousePos)
    {
        if (grid == null) return false;

        SidebarLayout layout = new SidebarLayout(grid);
        if (guiMousePos.x <= layout.sidebarW) return true;
        if (layout.timerRect.Contains(guiMousePos)) return true;

        if (grid.canPlacePlants)
        {
            if (layout.moonBankRect.Contains(guiMousePos)) return true;
            for (int i = 0; i < PlaceholderPlant.PlantTypeCount; i++)
            {
                if (layout.GetPlantButtonRect(i).Contains(guiMousePos)) return true;
            }
        }

        if (grid.canPlaceZombies)
        {
            if (layout.brainBankRect.Contains(guiMousePos)) return true;
            for (int i = 0; i < 4; i++)
            {
                if (layout.GetZombieButtonRect(i).Contains(guiMousePos)) return true;
            }
        }

        return false;
    }

    public Vector3 GetMoonBankWorldPosition(Camera targetCamera)
    {
        if (targetCamera == null) targetCamera = Camera.main;

        SidebarLayout layout = new SidebarLayout(grid);
        if (targetCamera != null && grid != null)
        {
            Vector2 bankCenterGui = layout.moonBankRect.center;
            Vector3 screenPt = new Vector3(bankCenterGui.x, Screen.height - bankCenterGui.y, 0f);
            Ray ray = targetCamera.ScreenPointToRay(screenPt);
            Vector3 wallFrontCenter = transform.position - transform.forward * (grid.wallThickness * 0.5f + 0.4f);
            Plane plane = new Plane(-transform.forward, wallFrontCenter);
            if (plane.Raycast(ray, out float enter))
            {
                return ray.GetPoint(enter);
            }
        }

        float left = grid != null ? grid.ScreenLeftX : (transform.position.x - 8f);
        float top = grid != null ? grid.ScreenTopY : (transform.position.y + 4.5f);
        return new Vector3(left + 1.5f, top - 1.5f, transform.position.z - 0.5f);
    }

    public void DrawClashZoomBanner()
    {
        SidebarLayout layout = new SidebarLayout(grid);
        EnsureStyles(layout.uiScale);
        Color prevBg = GUI.backgroundColor;
        GUI.backgroundColor = new Color(0.15f, 0.05f, 0.05f, 0.92f);
        float bw = 520f * layout.uiScale;
        float bh = 90f * layout.uiScale;
        GUI.Box(new Rect(Screen.width * 0.5f - bw * 0.5f, Screen.height * 0.5f - bh * 0.5f, bw, bh),
            "ZOMBIE TOUCHED PLANT!\n2D World Paused - Entering 3D 1v1 Arena...", s_ClashStyle);
        GUI.backgroundColor = prevBg;
    }

    public void Draw2DGameplayHUD()
    {
        if (grid == null) return;
        SidebarLayout layout = new SidebarLayout(grid);
        EnsureStyles(layout.uiScale);

        if (grid.matchResult != GridManager.MatchResult.InProgress)
        {
            DrawGameOverModal(layout.uiScale);
            return;
        }

        Color prevBg = GUI.backgroundColor;

        int mins = Mathf.FloorToInt(grid.matchTimeRemaining / 60f);
        int secs = Mathf.FloorToInt(grid.matchTimeRemaining % 60f);
        string timeStr = $"{mins:D2}:{secs:D2}";

        if (grid.matchTimeRemaining <= 30f)
        {
            s_TimerStyle.normal.textColor = new Color(1.0f, 0.35f, 0.35f);
            GUI.backgroundColor = new Color(0.35f, 0.08f, 0.08f, 0.95f);
        }
        else if (grid.matchTimeRemaining <= 60f)
        {
            s_TimerStyle.normal.textColor = new Color(1.0f, 0.95f, 0.35f);
            GUI.backgroundColor = new Color(0.28f, 0.22f, 0.08f, 0.95f);
        }
        else
        {
            s_TimerStyle.normal.textColor = new Color(0.92f, 0.96f, 1.0f);
            GUI.backgroundColor = new Color(0.08f, 0.14f, 0.22f, 0.94f);
        }

        s_TimerStyle.fontSize = Mathf.Max(9, Mathf.RoundToInt((layout.dualMode ? 12f : 14f) * layout.uiScale));
        GUI.Box(layout.timerRect, $"DEFENSE TIMER\n{timeStr}\nPlants Win at 00:00", s_TimerStyle);
        GUI.backgroundColor = prevBg;

        if (grid.canPlacePlants)
        {
            DrawMoonBank(layout);

            DrawPlantSeedButton(layout, 0, PlantType.Moonflower, "Moonflower [1]", grid.moonflowerCost, new Color(0.38f, 0.85f, 1.0f));
            DrawPlantSeedButton(layout, 1, PlantType.Rose, "Rose [2]", grid.roseCost, new Color(1.0f, 0.4f, 0.5f));
            DrawPlantSeedButton(layout, 2, PlantType.Durian, "Durian [3]", grid.durianCost, new Color(0.9f, 0.78f, 0.3f));
            DrawPlantSeedButton(layout, 3, PlantType.BambooCannon, "Bamboo [4] (2x1)", grid.bambooCannonCost, new Color(0.45f, 0.92f, 0.35f));
            DrawPlantSeedButton(layout, 4, PlantType.FungalHive, "Nightcap [5]", grid.fungalHiveCost, new Color(0.28f, 0.92f, 0.96f));
        }

        if (grid.canPlaceZombies)
        {
            s_BankStyle.normal.textColor = new Color(0.95f, 0.55f, 1.0f);
            s_BankStyle.fontSize = Mathf.Max(10, Mathf.RoundToInt((layout.dualMode ? 13f : 16f) * layout.uiScale));
            GUI.backgroundColor = new Color(0.24f, 0.10f, 0.28f, 0.95f);
            GUI.Box(layout.brainBankRect, $"BRAINS\n{grid.currentBrains}", s_BankStyle);

            DrawZombieSeedButton(layout, 0, ZombieType.Normal, "Zombie [6]", grid.zombieCost, new Color(0.68f, 0.42f, 0.88f));
            DrawZombieSeedButton(layout, 1, ZombieType.Buckethead, "Buckethead [7]", grid.bucketheadCost, new Color(0.62f, 0.72f, 0.84f));
            DrawZombieSeedButton(layout, 2, ZombieType.Bunny, "Bunny Speed [8]", grid.bunnyCost, new Color(0.22f, 0.86f, 0.84f));
            DrawZombieSeedButton(layout, 3, ZombieType.Hazmat, "Hazmat [9]", grid.hazmatCost, new Color(0.55f, 0.95f, 0.25f));
        }

        if (grid.ActiveTargetingHive != null)
        {
            float bw = 540f * layout.uiScale;
            float bh = 44f * layout.uiScale;
            GUI.backgroundColor = new Color(0.06f, 0.16f, 0.24f, 0.94f);
            s_TimerStyle.normal.textColor = new Color(0.25f, 0.96f, 1.0f);
            s_TimerStyle.fontSize = Mathf.Max(11, Mathf.RoundToInt(14f * layout.uiScale));
            GUI.Box(new Rect((Screen.width - bw) * 0.5f, 14f * layout.sy, bw, bh),
                "NIGHTCAP HIVE LOCKED — CLICK ANY ZOMBIE ON BOARD TO AMBUSH!  [Right-Click / ESC Cancel]",
                s_TimerStyle);
        }

        GUI.backgroundColor = prevBg;
    }

    private void DrawMoonBank(in SidebarLayout layout)
    {
        Color prevBg = GUI.backgroundColor;
        Color prevColor = GUI.color;
        Rect bankRect = layout.moonBankRect;
        bool compact = layout.dualMode;

        GUI.backgroundColor = new Color(0.10f, 0.17f, 0.30f, 0.95f);
        GUI.Box(bankRect, GUIContent.none);

        Sprite moonCounterSprite = GetMoonCounterSprite();
        if (moonCounterSprite != null && moonCounterSprite.texture != null)
        {
            Texture2D tex = moonCounterSprite.texture;
            Rect tr = moonCounterSprite.textureRect;
            Rect texCoords = new Rect(
                tr.x / tex.width,
                tr.y / tex.height,
                tr.width / tex.width,
                tr.height / tex.height);

            float padX = (compact ? 4f : 12f) * layout.sx;
            float padY = (compact ? 6f : 8f) * layout.sy;
            float slotW = (compact ? 30f : 44f) * layout.sx;
            Rect slot = new Rect(bankRect.x + padX, bankRect.y + padY, slotW, Mathf.Max(10f, bankRect.height - padY * 2f));
            float aspect = tr.width / Mathf.Max(1f, tr.height);
            float drawW = slot.width;
            float drawH = drawW / Mathf.Max(0.01f, aspect);
            if (drawH > slot.height)
            {
                drawH = slot.height;
                drawW = drawH * aspect;
            }
            Rect iconRect = new Rect(
                slot.x + (slot.width - drawW) * 0.5f,
                slot.y + (slot.height - drawH) * 0.5f,
                drawW,
                drawH);

            GUI.color = Color.white;
            GUI.DrawTextureWithTexCoords(iconRect, tex, texCoords, true);

            float textLeft = slot.xMax + (compact ? 3f : 8f) * layout.sx;
            float textW = Mathf.Max(20f, bankRect.xMax - textLeft - 4f * layout.sx);
            float textTop = bankRect.y + (compact ? 4f : 7f) * layout.sy;
            float labelH = (compact ? 15f : 18f) * layout.sy;
            float valueH = Mathf.Max(14f, bankRect.yMax - textTop - labelH - 4f * layout.sy);

            s_BankLabelStyle.fontSize = Mathf.Max(8, Mathf.RoundToInt((compact ? 9.5f : 11f) * layout.uiScale));
            s_BankValueStyle.fontSize = Mathf.Max(10, Mathf.RoundToInt((compact ? 15f : 19f) * layout.uiScale));
            GUI.Label(new Rect(textLeft, textTop, textW, labelH), "MOONS", s_BankLabelStyle);
            GUI.Label(new Rect(textLeft, textTop + labelH, textW, valueH), grid.currentMoons.ToString(), s_BankValueStyle);
        }
        else
        {
            s_BankStyle.normal.textColor = new Color(1.0f, 0.95f, 0.4f);
            s_BankStyle.fontSize = Mathf.Max(10, Mathf.RoundToInt((compact ? 13f : 16f) * layout.uiScale));
            GUI.Label(bankRect, $"MOONS\n{grid.currentMoons}", s_BankStyle);
        }

        GUI.color = prevColor;
        GUI.backgroundColor = prevBg;
    }

    private Sprite GetMoonCounterSprite()
    {
        Sprite diskSprite = GameVisuals.GetMoonSprite();
        if (diskSprite != null) return diskSprite;

        if (grid != null && grid.gameConfig != null && grid.gameConfig.collectibleMoonPrefab != null)
        {
            SpriteRenderer sr = grid.gameConfig.collectibleMoonPrefab.GetComponent<SpriteRenderer>();
            if (sr != null && sr.sprite != null)
            {
                return sr.sprite;
            }
        }
        return null;
    }

    private void DrawPlantSeedButton(in SidebarLayout layout, int index, PlantType type, string title, int cost, Color readyTint)
    {
        Rect rect = layout.GetPlantButtonRect(index);
        float cd = grid.GetPlantCooldownRemaining(type);
        float maxCd = grid.GetPlantMaxCooldown(type);
        bool enoughMoons = grid.currentMoons >= cost;
        bool isReady = cd <= 0.001f && enoughMoons;
        bool isSelected = grid.isPlantSelected && grid.selectedPlantType == type;

        GUI.backgroundColor = isSelected
            ? new Color(0.25f, 1.0f, 0.35f)
            : (isReady ? readyTint : new Color(0.45f, 0.45f, 0.45f));

        string statusLine = cd > 0.001f
            ? $"RECHARGING {cd:F1}s"
            : (!enoughMoons ? $"Need {cost} 🌙" : (isSelected ? "SELECTED ✓" : "READY"));

        s_PlantBtnStyle.fontSize = Mathf.Max(8, Mathf.RoundToInt((layout.dualMode ? 11f : 12.5f) * layout.uiScale));
        if (GUI.Button(rect, $"{title}\n{cost} 🌙 • {statusLine}", s_PlantBtnStyle))
        {
            grid.TrySelectPlant(type);
        }

        DrawCooldownCurtain(rect, cd, maxCd);
    }

    private void DrawZombieSeedButton(in SidebarLayout layout, int index, ZombieType type, string title, int cost, Color readyTint)
    {
        Rect targetRect = layout.GetZombieButtonRect(index);
        float cd = grid.GetZombieCooldownRemaining(type);
        float maxCd = grid.GetZombieMaxCooldown(type);
        bool enoughBrains = grid.currentBrains >= cost;
        bool isReady = cd <= 0.001f && enoughBrains;
        bool isSelected = grid.isZombieSelected && grid.selectedZombieType == type;

        GUI.backgroundColor = isSelected
            ? new Color(0.85f, 0.3f, 1.0f)
            : (isReady ? readyTint : new Color(0.45f, 0.45f, 0.45f));

        string statusLine = cd > 0.001f
            ? $"RECHARGING {cd:F1}s"
            : (!enoughBrains ? $"Need {cost} 🧠" : (isSelected ? "SELECTED ✓" : "READY"));

        s_ZombieBtnStyle.fontSize = Mathf.Max(8, Mathf.RoundToInt((layout.dualMode ? 11f : 12.5f) * layout.uiScale));
        if (GUI.Button(targetRect, $"{title}\n{cost} 🧠 • {statusLine}", s_ZombieBtnStyle))
        {
            grid.TrySelectZombie(type);
        }

        DrawCooldownCurtain(targetRect, cd, maxCd);
    }

    private static void DrawCooldownCurtain(Rect rect, float cd, float maxCd)
    {
        if (cd > 0.001f && maxCd > 0.01f)
        {
            Color prevCol = GUI.color;
            float cdRatio = Mathf.Clamp01(cd / maxCd);
            GUI.color = new Color(0.02f, 0.02f, 0.05f, 0.62f);
            GUI.DrawTexture(new Rect(rect.x, rect.y, rect.width, rect.height * cdRatio), Texture2D.whiteTexture);
            GUI.color = prevCol;
        }
    }

    private void DrawGameOverModal(float uiScale)
    {
        float sw = Screen.width;
        float sh = Screen.height;
        Color prevBg = GUI.backgroundColor;

        GUI.backgroundColor = new Color(0.02f, 0.02f, 0.04f, 0.78f);
        GUI.Box(new Rect(0f, 0f, sw, sh), GUIContent.none);

        float boxW = 580f * uiScale;
        float boxH = 280f * uiScale;
        Rect boxRect = new Rect((sw - boxW) * 0.5f, (sh - boxH) * 0.5f, boxW, boxH);
        bool plantsWon = (grid.matchResult == GridManager.MatchResult.PlantsWin);

        GUI.backgroundColor = plantsWon
            ? new Color(0.06f, 0.22f, 0.10f, 0.96f)
            : new Color(0.26f, 0.06f, 0.12f, 0.96f);
        GUI.Box(boxRect, GUIContent.none);

        string title;
        if (plantsWon)
        {
            title = (grid.localRole == MultiplayerMenuManager.PlayerRole.Plant)
                ? "VICTORY! (PLANTS WIN)"
                : (grid.localRole == MultiplayerMenuManager.PlayerRole.Zombie ? "DEFEAT! (PLANTS WIN)" : "PLANTS WIN!");
        }
        else
        {
            title = (grid.localRole == MultiplayerMenuManager.PlayerRole.Zombie)
                ? "VICTORY! (ZOMBIES WIN)"
                : (grid.localRole == MultiplayerMenuManager.PlayerRole.Plant ? "DEFEAT! (ZOMBIES WIN)" : "ZOMBIES WIN!");
        }

        s_GameOverTitleStyle.normal.textColor = plantsWon ? new Color(0.35f, 1.0f, 0.45f) : new Color(1.0f, 0.35f, 0.35f);
        GUI.Label(new Rect(boxRect.x, boxRect.y + 22f * uiScale, boxRect.width, 42f * uiScale), title, s_GameOverTitleStyle);

        s_GameOverDescStyle.normal.textColor = plantsWon ? new Color(0.9f, 0.98f, 0.9f) : new Color(1.0f, 0.9f, 0.9f);
        string description = plantsWon
            ? "The 5-minute defense timer reached 00:00!\nThe Plants stood strong and successfully defended the garden wall against the zombie assault!"
            : "A Zombie crossed the defense line of the board!\nThe zombies breached your perimeter and ate your brains!";
        GUI.Label(new Rect(boxRect.x + 30f * uiScale, boxRect.y + 75f * uiScale, boxRect.width - 60f * uiScale, 70f * uiScale), description, s_GameOverDescStyle);

        float btnWidth = 220f * uiScale;
        float btnHeight = 55f * uiScale;
        float btnGap = 24f * uiScale;
        float buttonsStartX = boxRect.x + (boxRect.width - (btnWidth * 2f + btnGap)) * 0.5f;
        float btnY = boxRect.y + 185f * uiScale;

        GUI.backgroundColor = new Color(0.24f, 0.68f, 0.95f);
        if (GUI.Button(new Rect(buttonsStartX, btnY, btnWidth, btnHeight), "MAIN MENU", s_GameOverBtnStyle))
        {
            grid.GoToMainMenuFromGameOver();
        }

        GUI.backgroundColor = new Color(0.85f, 0.28f, 0.32f);
        if (GUI.Button(new Rect(buttonsStartX + btnWidth + btnGap, btnY, btnWidth, btnHeight), "EXIT GAME", s_GameOverBtnStyle))
        {
            grid.ExitGameFromGameOver();
        }

        GUI.backgroundColor = prevBg;
    }

    private static void EnsureStyles(float uiScale)
    {
        if (s_ClashStyle == null)
        {
            s_ClashStyle = new GUIStyle(GUI.skin.box) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_ClashStyle.normal.textColor = new Color(1f, 0.9f, 0.3f);

            s_TimerStyle = new GUIStyle(GUI.skin.box) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_BankStyle = new GUIStyle(GUI.skin.box) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_BankLabelStyle = new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_BankLabelStyle.normal.textColor = new Color(0.82f, 0.92f, 1.0f);
            s_BankValueStyle = new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_BankValueStyle.normal.textColor = new Color(1.0f, 0.95f, 0.4f);
            s_PlantBtnStyle = new GUIStyle(GUI.skin.button) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_ZombieBtnStyle = new GUIStyle(GUI.skin.button) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_GameOverTitleStyle = new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_GameOverDescStyle = new GUIStyle(GUI.skin.label) { alignment = TextAnchor.MiddleCenter, wordWrap = true };
            s_GameOverBtnStyle = new GUIStyle(GUI.skin.button) { fontStyle = FontStyle.Bold, alignment = TextAnchor.MiddleCenter };
            s_LastUiScale = -1f;
        }

        if (Mathf.Abs(uiScale - s_LastUiScale) > 0.02f)
        {
            s_LastUiScale = uiScale;
            s_ClashStyle.fontSize = Mathf.Max(14, Mathf.RoundToInt(26f * uiScale));
            s_TimerStyle.fontSize = Mathf.Max(9, Mathf.RoundToInt(14f * uiScale));
            s_BankStyle.fontSize = Mathf.Max(10, Mathf.RoundToInt(16f * uiScale));
            s_BankLabelStyle.fontSize = Mathf.Max(8, Mathf.RoundToInt(11f * uiScale));
            s_BankValueStyle.fontSize = Mathf.Max(10, Mathf.RoundToInt(18f * uiScale));
            s_PlantBtnStyle.fontSize = Mathf.Max(8, Mathf.RoundToInt(12f * uiScale));
            s_ZombieBtnStyle.fontSize = Mathf.Max(8, Mathf.RoundToInt(12f * uiScale));
            s_GameOverTitleStyle.fontSize = Mathf.Max(16, Mathf.RoundToInt(30f * uiScale));
            s_GameOverDescStyle.fontSize = Mathf.Max(10, Mathf.RoundToInt(15f * uiScale));
            s_GameOverBtnStyle.fontSize = Mathf.Max(11, Mathf.RoundToInt(16f * uiScale));
        }
    }
}
