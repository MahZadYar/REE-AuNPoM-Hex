function out = generate_metric_ranking_matrix(options)
%generate_metric_ranking_matrix Generate Blueprint A 11x12 + 12x12 ranking & cross-metric regret figure.
%   out = generate_metric_ranking_matrix() loads Database/database.mat via the shared
%   computeOptimaRankingAndRegret() engine and generates:
%     1. Deliverables/Visualizations/metric-ranking-matrix/out/metric-ranking-matrix.{pdf,png}
%          - Panel (a): 11 Modal Zones (0|1 .. 2|5) x 12 Design Metrics self-optimized
%            ranking (#1..#11), inter-zone percentage regret, and physical metric values.
%          - Panel (b): 12 Global #1 Winning Designs (m) x 12 Evaluated Metrics (k)
%            cross-metric optimization regret when fabricating proxy m's global winner.
%          - Both matrices share exact column alignment across the 12 objectives and a
%            unified log-scale global regret colormap log10(V / V_max) in [-2, 0].
%     2. Twin Markdown (.md) and LaTeX (.tex) tables via generate_optima_tables()
%        when options.ExportTables is true (default).

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.ExportTables (1,1) logical = true
        options.SaveFig (1,1) logical = false
    end

    %% 1. Resolve paths & load canonical ranking/regret data
    scriptDir  = string(fileparts(mfilename("fullpath")));
    visRoot    = fileparts(scriptDir);
    sharedVis  = fullfile(fileparts(visRoot), "_shared");
    wsRoot     = findWorkspaceRootFromScript(scriptDir);
    sharedTbl  = fullfile(wsRoot, "Deliverables", "Tables", "_shared");
    tblSrcDir  = fullfile(wsRoot, "Deliverables", "Tables", "basin-optima-summary", "src");

    addpath(sharedVis);
    addpath(sharedTbl);
    addpath(tblSrcDir);

    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(visRoot, "out");
    end
    if ~isfolder(options.OutputDir)
        mkdir(options.OutputDir);
    end

    fprintf("[metric-ranking-matrix] Computing 11x12 and 12x12 ranking & regret matrices...\n");
    data = computeOptimaRankingAndRegret(DatabaseFile=options.DatabaseFile);

    if options.ExportTables
        tableOut = generate_optima_tables(data, WriteKnowledgebaseTwin=false);
    else
        tableOut = struct();
    end

    pal     = getAssteroidPalette();
    style   = getPubStyle(WidthPreset="double");
    cmap    = getAssteroidColormap(256);

    zones    = data.zones;
    metrics  = data.metrics;
    nZones   = numel(zones);
    nMetrics = numel(metrics);
    cLimReg  = [-100.0, 0.0]; % Linear regret (% loss from global best: -100% to 0%)

    %% 2. Build Figure (16.2 cm ACS 2-column width x 16.95 cm tall)
    figW = style.widthsCm.double; % 16.2 cm
    figH = 16.95;
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 0.8, figW, figH]);

    % Shared horizontal matrix geometry (12 aligned objective columns + 3 aligned synthesis columns)
    xMain = 0.114;
    wMain = 0.674;
    xSum  = 0.800;
    wSum  = 0.188;

    % Vertical geometry (matched 0.0430 normalized row height = 0.729 cm across both panels)
    nProxy = 4; % Abs_laser, EF_max_laser, EE_V_laser, EE_V_broad
    yBotB = 0.136;
    hB    = 0.172; % 4 rows -> 0.0430 / row
    yBotA = 0.402;
    hA    = 0.473; % 11 rows -> 0.0430 / row

    % Panel (a) Tag & Title (8 pt bold)
    annotation(fig, "textbox", [0.012, 0.954, 0.035, 0.034], ...
        "String", "a", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xMain, 0.954, wMain + wSum + 0.01, 0.034], ...
        "String", "Self-Optimized Modal Basin Ranking & 9-Gas Basin Synthesis", ...
        "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    %% 3. Panel (a): 11 Modal Zones x 12 Design Metrics
    axA = axes(fig, "Position", [xMain, yBotA, wMain, hA]);
    hold(axA, "on");
    set(axA, "YDir", "reverse");
    xlim(axA, [0.5, nMetrics + 0.5]);
    ylim(axA, [0.5, nZones + 0.5]);

    zRegA = min(max(data.selfRegPct, cLimReg(1)), cLimReg(2));
    imagesc(axA, 1:nMetrics, 1:nZones, zRegA);
    colormap(axA, cmap);
    clim(axA, cLimReg);

    localDrawMatrixGrid(axA, nMetrics, nZones, pal);

    for z = 1:nZones
        for m = 1:nMetrics
            val    = data.selfMat(z, m);
            rnk    = data.selfRank(z, m);
            reg    = data.selfRegPct(z, m);
            cVal   = zRegA(z, m);

            [txtColor, subColor] = localCellInk(cVal, cLimReg, cmap, pal);

            if rnk == 1
                rectangle(axA, "Position", [m - 0.46, z - 0.45, 0.92, 0.90], ...
                    "EdgeColor", pal.K, "LineWidth", 1.35);
            elseif abs(reg) <= 5.0
                rectangle(axA, "Position", [m - 0.46, z - 0.45, 0.92, 0.90], ...
                    "EdgeColor", pal.K, "LineStyle", ":", "LineWidth", 1.10);
            end

            rnkStr = sprintf("#%d", rnk);
            regStr = localFmtRegShort(reg);
            valStr = localFmtCellVal(val, metrics(m).field);

            if rnk <= 3
                rnkWt = "bold";
            else
                rnkWt = "normal";
            end

            % Top line inside cell: #Rank (left) and Regret% (right)
            text(axA, m - 0.05, z - 0.17, "{}" + rnkStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", rnkWt, "Color", txtColor, ...
                "HorizontalAlignment", "right", "VerticalAlignment", "middle", "Interpreter", "tex");
            text(axA, m + 0.03, z - 0.17, "{}" + regStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", txtColor, ...
                "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
            % Bottom line inside cell: physical metric value
            text(axA, m, z + 0.21, "{}" + valStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColor, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

            % Spectral resonance corner markers across all 12 columns:
            %   Bottom-left  "<" = Laser-tuned (785 nm)
            %   Bottom-right ">" = Raman-tuned (Stokes peak)
            if isfield(data, "mech")
                starEdge = localStarEdgeColor(cVal, cLimReg, cmap, pal);
                starLW   = 0.72;
                if data.mech.isLaserLocked(z, m)
                    plot(axA, m - 0.365, z + 0.23, "<", ...
                        "MarkerSize", 3.8, "MarkerFaceColor", "none", ...
                        "MarkerEdgeColor", starEdge, "LineWidth", starLW);
                end
                if data.mech.isRamanLocked(z, m)
                    plot(axA, m + 0.365, z + 0.23, ">", ...
                        "MarkerSize", 3.8, "MarkerFaceColor", "none", ...
                        "MarkerEdgeColor", starEdge, "LineWidth", starLW);
                end
            end
        end
    end

    % Panel (a) Y-axis labels (zones 0|1..2|5)
    axA.YTick = 1:nZones;
    axA.YTickLabel = arrayfun(@(s) "{}" + s, zones);
    axA.YAxis.FontName = style.fontText;
    axA.YAxis.FontSize = style.fontSize.tick;
    axA.YAxis.FontWeight = "normal";
    axA.XTick = [];
    axA.XColor = pal.K;
    axA.YColor = pal.K;
    axA.Box = "on";
    axA.LineWidth = style.axisLineWidth;
    axA.Clipping = "off";

    % Panel (a) column headers + regime group brackets
    for m = 1:nMetrics
        text(axA, m, 0.36, metrics(m).texBold, "FontName", style.fontText, ...
            "FontSize", 6.8, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", ...
            "Interpreter", "tex", "Clipping", "off");
    end
    lamUni = string(char(955)); % λ
    arrUni = string(char(8594)); % →
    localDrawGroupBracket(axA, 0.62, 2.38, -0.45, "Single-" + lamUni + "_{\itL}", style, pal);
    localDrawGroupBracket(axA, 2.62, 3.38, -0.45, "Broadband", style, pal);
    localDrawGroupBracket(axA, 3.62, 12.38, -0.45, ...
        "Analyte-Weighted EE_{\itV}^{analyte} (774 " + arrUni + " 3657 cm^{-1})", ...
        style, pal);

    % Unified far-left vertical axis title aligned cleanly with Panel (b)
    axA_lbl = axes(fig, "Position", [0.002, yBotA, 0.022, hA], "Visible", "off");
    text(axA_lbl, 0.5, 0.5, "{Modal Basin}", "Rotation", 90, "FontName", style.fontText, ...
        "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

    %% 3B. Panel (a) Right 3-Column Synthesis Block: Avg Loss | Wins / Top-3 | Drift (nm)
    bs = data.basinSummary;
    axA_sum = axes(fig, "Position", [xSum, yBotA, wSum, hA]);
    hold(axA_sum, "on");
    set(axA_sum, "YDir", "reverse");
    xlim(axA_sum, [0.5, 3.5]);
    ylim(axA_sum, [0.5, nZones + 0.5]);

    nCmap = size(cmap, 1);
    cardNeutral = pal.G.G95;
    cardWinTeal = 0.86 * pal.W + 0.14 * pal.C.C70;

    for z = 1:nZones
        % Col 1 (x = 1): Avg Loss (heatmap colored identically to main matrix)
        cValLoss = min(max(bs.meanRegPct(z), cLimReg(1)), cLimReg(2));
        tCol     = (cValLoss - cLimReg(1)) / diff(cLimReg);
        rgbCol   = cmap(max(1, min(nCmap, round(1 + tCol * (nCmap - 1)))), :);
        patch(axA_sum, [0.5, 1.5, 1.5, 0.5], [z - 0.5, z - 0.5, z + 0.5, z + 0.5], rgbCol, "EdgeColor", "none");
        [txtColor, subColor] = localCellInk(cValLoss, cLimReg, cmap, pal);
        if abs(bs.meanRegPct(z)) < 10
            mStr = sprintf("%.1f%%", bs.meanRegPct(z));
        else
            mStr = sprintf("%.0f%%", bs.meanRegPct(z));
        end
        gStr = sprintf("G:%.0f%%", bs.geoRegPct(z));
        text(axA_sum, 1, z - 0.17, "{}" + mStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", txtColor, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axA_sum, 1, z + 0.21, "{}" + gStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColor, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

        % Col 2 (x = 2): Wins / Top-3 (neutral card with soft teal highlight on winning basins)
        if bs.winCount(z) > 0
            cBg2 = cardWinTeal;
            wt2Top = "bold";
            clr2Top = pal.K;
        else
            cBg2 = cardNeutral;
            wt2Top = "normal";
            clr2Top = pal.G.G40;
        end
        if bs.top3Count(z) >= 3
            wt2Bot = "bold";
            clr2Bot = pal.G.G20;
        else
            wt2Bot = "normal";
            clr2Bot = pal.G.G40;
        end
        patch(axA_sum, [1.5, 2.5, 2.5, 1.5], [z - 0.5, z - 0.5, z + 0.5, z + 0.5], cBg2, "EdgeColor", "none");
        text(axA_sum, 2, z - 0.17, sprintf("{}#1: %d/9", bs.winCount(z)), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", wt2Top, "Color", clr2Top, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axA_sum, 2, z + 0.21, sprintf("{}Top3: %d/9", bs.top3Count(z)), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", wt2Bot, "Color", clr2Bot, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

        % Col 3 (x = 3): Drift (nm) (neutral card highlighting geometrically pinned < 5 nm hubs)
        patch(axA_sum, [2.5, 3.5, 3.5, 2.5], [z - 0.5, z - 0.5, z + 0.5, z + 0.5], cardNeutral, "EdgeColor", "none");
        if bs.meanRadialDriftNm(z) < 5.0
            wt3 = "bold";
        else
            wt3 = "normal";
        end
        if bs.maxSpanNm(z) < 10.0
            spanStr = sprintf("max %.1f", bs.maxSpanNm(z));
        else
            spanStr = sprintf("max %.0f", bs.maxSpanNm(z));
        end
        text(axA_sum, 3, z - 0.17, sprintf("{}%.1f", bs.meanRadialDriftNm(z)), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", wt3, "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axA_sum, 3, z + 0.21, "{}" + spanStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G30, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    end

    % Crisp grid dividers (white on heatmap Col 1, neutral gray between cards, black separating heatmap & cards)
    for y = 0.5:1:(nZones + 0.5)
        plot(axA_sum, [0.5, 1.5], [y, y], "-", "Color", pal.W, "LineWidth", 0.65);
        plot(axA_sum, [1.5, 3.5], [y, y], "-", "Color", pal.G.G80, "LineWidth", 0.55);
    end
    plot(axA_sum, [2.5, 2.5], [0.5, nZones + 0.5], "-", "Color", pal.G.G80, "LineWidth", 0.55);
    plot(axA_sum, [1.5, 1.5], [0.5, nZones + 0.5], "-", "Color", pal.K, "LineWidth", 1.20);

    sumHdrA = ["Avg Loss", "#1 / Top3", "Drift (nm)"];
    for c = 1:3
        text(axA_sum, c, 0.36, "{}" + sumHdrA(c), "FontName", style.fontText, ...
            "FontSize", 6.2, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", ...
            "Interpreter", "tex", "Clipping", "off");
    end
    localDrawGroupBracket(axA_sum, 0.58, 3.42, -0.45, "9-Gas Basin Synthesis", style, pal);
    axA_sum.YTick = [];
    axA_sum.XTick = [];
    axA_sum.XColor = pal.K;
    axA_sum.YColor = pal.K;
    axA_sum.Box = "on";
    axA_sum.LineWidth = style.axisLineWidth;
    axA_sum.Clipping = "off";

    %% 4. Panel (b) Header & Column Alignment Labels (in clean gap between a & b)
    annotation(fig, "textbox", [0.012, 0.348, 0.035, 0.030], ...
        "String", "b", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xMain, 0.348, wMain + wSum + 0.01, 0.030], ...
        "String", "Global Cross-Metric Proxy Regret & Multi-Analyte Proxy Scorecard", ...
        "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    %% 5. Panel (b): 4 General Proxy Designs (Abs_L, EF_max_L, EE_V_L, EE_V_broad) x 12 Evaluated Metrics (k)
    axB = axes(fig, "Position", [xMain, yBotB, wMain, hB]);
    hold(axB, "on");
    set(axB, "YDir", "reverse");
    xlim(axB, [0.5, nMetrics + 0.5]);
    ylim(axB, [0.5, nProxy + 0.5]);

    ep = data.efMaxProxy;
    ov = data.overall;
    crossValB = [data.crossMat(1, :); ep.crossMat; data.crossMat(2, :); data.crossMat(3, :)];
    crossRegB = [data.crossRegPct(1, :); ep.crossRegPct; data.crossRegPct(2, :); data.crossRegPct(3, :)];
    proxyLblB = [ ...
        metrics(1).tex + " [" + char(data.globalWinZ(1)) + "]"; ...
        ep.tex + " [" + char(ep.winBasin) + "]"; ...
        metrics(2).tex + " [" + char(data.globalWinZ(2)) + "]"; ...
        metrics(3).tex + " [" + char(data.globalWinZ(3)) + "]" ...
    ];
    selfMatchColB = [1, 0, 2, 3];
    scMeanLoss  = [ov.globalMeanLossPct(1); ep.globalMeanLossPct; ov.globalMeanLossPct(2); ov.globalMeanLossPct(3)];
    scMedLoss   = [ov.globalMedLossPct(1); ep.globalMedLossPct; ov.globalMedLossPct(2); ov.globalMedLossPct(3)];
    scTieCnt    = [ov.tieCount5Pct(1); ep.tieCount5Pct; ov.tieCount5Pct(2); ov.tieCount5Pct(3)];
    scTieExp    = [ov.tieExpGlobalLossPct(1); ep.tieExpGlobalLossPct; ov.tieExpGlobalLossPct(2); ov.tieExpGlobalLossPct(3)];
    scMeanRho   = [ov.meanSpearmanRho(1); ep.meanSpearmanRho; ov.meanSpearmanRho(2); ov.meanSpearmanRho(3)];
    scGeoGain   = [ov.analyteFoldGainGeo(1); ep.analyteFoldGainGeo; ov.analyteFoldGainGeo(2); ov.analyteFoldGainGeo(3)];
    scArithGain = [ov.analyteFoldGainMean(1); ep.analyteFoldGainMean; ov.analyteFoldGainMean(2); ov.analyteFoldGainMean(3)];

    zRegB = min(max(crossRegB, cLimReg(1)), cLimReg(2));
    imagesc(axB, 1:nMetrics, 1:nProxy, zRegB);
    colormap(axB, cmap);
    clim(axB, cLimReg);

    localDrawMatrixGrid(axB, nMetrics, nProxy, pal);

    for m = 1:nProxy
        for k = 1:nMetrics
            val    = crossValB(m, k);
            reg    = crossRegB(m, k);
            cVal   = zRegB(m, k);

            [txtColor, subColor] = localCellInk(cVal, cLimReg, cmap, pal);

            isSelf = (selfMatchColB(m) == k);
            if isSelf
                rectangle(axB, "Position", [k - 0.46, m - 0.45, 0.92, 0.90], ...
                    "EdgeColor", pal.K, "LineWidth", 1.35);
            elseif abs(reg) <= 5.0
                rectangle(axB, "Position", [k - 0.46, m - 0.45, 0.92, 0.90], ...
                    "EdgeColor", pal.K, "LineStyle", ":", "LineWidth", 1.10);
            end

            regStr = localFmtRegShort(reg);
            valStr = localFmtCellVal(val, metrics(k).field);

            if isSelf || abs(reg) <= 5.0
                regWt = "bold";
            else
                regWt = "normal";
            end

            text(axB, k, m - 0.17, "{}" + regStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", regWt, "Color", txtColor, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
            text(axB, k, m + 0.21, "{}" + valStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColor, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        end
    end

    % Panel (b) custom left row labels: Proxy m [Winning Basin]
    for m = 1:nProxy
        text(axB, 0.42, m, proxyLblB(m), "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", "normal", "Color", pal.K, ...
            "HorizontalAlignment", "right", "VerticalAlignment", "middle", ...
            "Interpreter", "tex", "Clipping", "off");
    end

    % Panel (b) repeated compact column headers cleanly aligned directly above Panel (b)
    for k = 1:nMetrics
        text(axB, k, 0.36, metrics(k).texBold, "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", ...
            "Interpreter", "tex", "Clipping", "off");
    end

    axB.YTick = [];
    axB.XTick = [];
    axB.XColor = pal.K;
    axB.YColor = pal.K;
    axB.Box = "on";
    axB.LineWidth = style.axisLineWidth;
    axB.Clipping = "off";

    axB_lbl = axes(fig, "Position", [0.002, yBotB, 0.022, hB], "Visible", "off");
    text(axB_lbl, 0.5, 0.5, "{Proxy}", "Rotation", 90, "FontName", style.fontText, ...
        "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

    %% 5B. Aligned 3-Column Proxy Scorecard on Panel (b): #1 Loss | Ties / rho_S | Target Gain
    axB_sum = axes(fig, "Position", [xSum, yBotB, wSum, hB]);
    hold(axB_sum, "on");
    set(axB_sum, "YDir", "reverse");
    xlim(axB_sum, [0.5, 3.5]);
    ylim(axB_sum, [0.5, nProxy + 0.5]);

    cardGainBlue = 0.88 * pal.W + 0.12 * pal.A.A80;

    for m = 1:nProxy
        % Col 1 (x = 1): #1 Global Mean (Median) Loss across 9 analytes (heatmap colored)
        cValB = min(max(-scMeanLoss(m), cLimReg(1)), cLimReg(2));
        tColB = (cValB - cLimReg(1)) / diff(cLimReg);
        rgbB  = cmap(max(1, min(nCmap, round(1 + tColB * (nCmap - 1)))), :);
        patch(axB_sum, [0.5, 1.5, 1.5, 0.5], [m - 0.5, m - 0.5, m + 0.5, m + 0.5], rgbB, "EdgeColor", "none");
        [txtColor, subColor] = localCellInk(cValB, cLimReg, cmap, pal);
        mLossStr   = sprintf("-%.1f%%", scMeanLoss(m));
        medLossStr = sprintf("Med -%.0f%%", scMedLoss(m));
        text(axB_sum, 1, m - 0.17, "{}" + mLossStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", txtColor, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axB_sum, 1, m + 0.21, "{}" + medLossStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColor, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

        % Col 2 (x = 2): Ties (<=5%) & Tie-Expected Loss / Mean Spearman rho_S
        patch(axB_sum, [1.5, 2.5, 2.5, 1.5], [m - 0.5, m - 0.5, m + 0.5, m + 0.5], cardNeutral, "EdgeColor", "none");
        tieStr = sprintf("%d (-%.0f%%)", scTieCnt(m), scTieExp(m));
        rhoUni = string(char(961)); % ρ
        rhoStr = rhoUni + "_{\itS}" + sprintf(" = %.2f", scMeanRho(m));
        if scMeanRho(m) >= 0.5
            wtRho = "bold";
        else
            wtRho = "normal";
        end
        text(axB_sum, 2, m - 0.17, "{}" + tieStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axB_sum, 2, m + 0.21, "{}" + rhoStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", wtRho, "Color", pal.G.G20, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

        % Col 3 (x = 3): Target-Specific EE_V^analyte Fold Gain (Geo-Mean / Arithmetic Mean)
        patch(axB_sum, [2.5, 3.5, 3.5, 2.5], [m - 0.5, m - 0.5, m + 0.5, m + 0.5], cardGainBlue, "EdgeColor", "none");
        gGainStr = sprintf("%.2f%s", scGeoGain(m), char(215));
        aGainStr = sprintf("avg %.2f%s", scArithGain(m), char(215));
        text(axB_sum, 3, m - 0.17, "{}" + gGainStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.A.A40, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axB_sum, 3, m + 0.21, "{}" + aGainStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    end

    for y = 0.5:1:(nProxy + 0.5)
        plot(axB_sum, [0.5, 1.5], [y, y], "-", "Color", pal.W, "LineWidth", 0.65);
        plot(axB_sum, [1.5, 3.5], [y, y], "-", "Color", pal.G.G80, "LineWidth", 0.55);
    end
    plot(axB_sum, [2.5, 2.5], [0.5, nProxy + 0.5], "-", "Color", pal.G.G80, "LineWidth", 0.55);
    plot(axB_sum, [1.5, 1.5], [0.5, nProxy + 0.5], "-", "Color", pal.K, "LineWidth", 1.20);

    rhoUni = string(char(961)); % ρ
    sumHdrB = ["#1 Loss", "Ties / {\bf" + rhoUni + "}_{\bf\itS}", "Gain"];
    for c = 1:3
        text(axB_sum, c, 0.36, "{}" + sumHdrB(c), "FontName", style.fontText, ...
            "FontSize", 6.2, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", ...
            "Interpreter", "tex", "Clipping", "off");
    end
    axB_sum.YTick = [];
    axB_sum.XTick = [];
    axB_sum.XColor = pal.K;
    axB_sum.YColor = pal.K;
    axB_sum.Box = "on";
    axB_sum.LineWidth = style.axisLineWidth;
    axB_sum.Clipping = "off";

    %% 6. Bottom Cell Keys (Left) & Shared Linear Regret Colorbar (Right)
    legY = 0.010;
    legH = 0.105;
    axLeg = axes(fig, "Position", [0.010, legY, 0.485, legH], "Visible", "off");
    hold(axLeg, "on");
    xlim(axLeg, [0, 10.9]);
    ylim(axLeg, [0, 2.4]);

    text(axLeg, 0.0, 1.20, "Cell Keys:", "FontName", style.fontText, ...
        "FontSize", style.fontSize.annot, "FontWeight", "bold", "Color", pal.K, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");

    % Key A (Panel a cell anatomy + bottom-corner C/B mechanism stars)
    rectangle(axLeg, "Position", [1.72, 0.45, 2.25, 1.50], ...
        "FaceColor", cmap(end-3, :), "EdgeColor", pal.K, "LineWidth", 1.35);
    text(axLeg, 2.78, 1.50, "#Rank", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.K, ...
        "HorizontalAlignment", "right", "VerticalAlignment", "middle");
    text(axLeg, 2.86, 1.50, "{}(Loss%)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.K, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    text(axLeg, 2.845, 0.86, "{}Value (a)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle");
    plot(axLeg, 1.98, 0.82, "<", "MarkerSize", 4.1, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.75);
    plot(axLeg, 3.71, 0.82, ">", "MarkerSize", 4.1, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.75);

    % Key B (Panel b cell anatomy)
    rectangle(axLeg, "Position", [4.16, 0.45, 2.15, 1.50], ...
        "FaceColor", cmap(round(0.68 * size(cmap, 1)), :), "EdgeColor", pal.K, "LineStyle", ":", "LineWidth", 1.10);
    text(axLeg, 5.235, 1.50, "Cross-Loss%", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.K, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle");
    text(axLeg, 5.235, 0.86, "{}Value (b)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle");

    % Box & tuning marker legend stack (4 compact lines)
    text(axLeg, 6.54, 1.96, "{}Solid box: #1 / m=k", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    text(axLeg, 6.54, 1.46, "{}Dotted box: " + char(8804) + "5% tie", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    plot(axLeg, 6.70, 0.94, "<", "MarkerSize", 4.5, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.80);
    text(axLeg, 6.96, 0.94, "{}Laser-tuned (785 nm)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    plot(axLeg, 6.70, 0.44, ">", "MarkerSize", 4.5, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.80);
    text(axLeg, 6.96, 0.44, "{}Raman-tuned", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");

    % Unified horizontal linear regret colorbar on right
    cbarPos = [0.515, legY + 0.038, 0.458, 0.024];
    axCb = axes(fig, "Position", cbarPos, "Tag", "colorbar_axes");
    hold(axCb, "on");
    xRamp = linspace(cLimReg(1), cLimReg(2), size(cmap, 1));
    imagesc(axCb, xRamp, [0, 1], xRamp);
    colormap(axCb, cmap);
    clim(axCb, cLimReg);
    xlim(axCb, cLimReg);
    ylim(axCb, [0, 1]);
    axCb.YTick = [];
    axCb.YColor = "none";
    axCb.XColor = pal.K;
    axCb.Box = "off";
    axCb.LineWidth = style.axisLineWidth;
    axCb.TickDir = "out";
    axCb.TickLength = [0.022, 0.022];
    cbTicks = [-100, -75, -50, -25, 0];
    cbLbls  = ["-100%", "-75%", "-50%", "-25%", "0%"];
    xticks(axCb, cbTicks);
    xticklabels(axCb, arrayfun(@(s) "{}" + s, cbLbls));
    axCb.XTickLabelRotation = 0;
    axCb.FontName = style.fontText;
    axCb.FontSize = style.fontSize.cbarTick;
    axCb.FontWeight = "normal";
    rectangle(axCb, "Position", [cLimReg(1), 0, diff(cLimReg), 1], ...
        "EdgeColor", pal.K, "LineWidth", style.axisLineWidth);
    title(axCb, "{Global Regret (% Loss from Global Best)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.cbarLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");

    %% 7. Enforce global publication style & restore crisp grid-only matrix ticks
    applyPubStyle(fig, style);
    axA.TickLength = [0, 0];
    axA_sum.TickLength = [0, 0];
    axB.TickLength = [0, 0];
    axB_sum.TickLength = [0, 0];

    %% 8. Export PDF + 300 DPI PNG (+ optional .fig)
    figPath = "";
    if options.SaveFig
        figPath = fullfile(scriptDir, "metric-ranking-matrix.fig");
    end
    outFig = exportPubFigure(fig, options.OutputDir, "metric-ranking-matrix", ...
        Resolution=style.dpi, FigFilePath=figPath, ContentType="vector");
    close(fig);

    out = struct("figure", outFig, "tables", tableOut, "data", data);
    fprintf("[metric-ranking-matrix] Exported %s and %s\n", outFig.pdf, outFig.png);
end

%% ========================================================================
function localDrawMatrixGrid(ax, nCols, nRows, pal)
    for x = 0.5:1:(nCols + 0.5)
        lw = 0.65;
        if abs(x - 2.5) < 1e-6 || abs(x - 3.5) < 1e-6
            lw = 1.9; % Regime dividers: Single-lambda | Broadband | Analyte
        end
        plot(ax, [x, x], [0.5, nRows + 0.5], "-", "Color", pal.W, "LineWidth", lw);
    end
    for y = 0.5:1:(nRows + 0.5)
        plot(ax, [0.5, nCols + 0.5], [y, y], "-", "Color", pal.W, "LineWidth", 0.65);
    end
end

function [txtColor, subColor] = localCellInk(val, cLim, cmap, pal)
    nC = size(cmap, 1);
    t  = min(max((val - cLim(1)) / max(1e-12, diff(cLim)), 0), 1);
    rgb = cmap(max(1, min(nC, round(1 + t * (nC - 1)))), :);
    lum = 0.2126 * rgb(1) + 0.7152 * rgb(2) + 0.0722 * rgb(3);
    if lum >= 0.46
        txtColor = pal.K;
        subColor = pal.G.G20;
    else
        txtColor = pal.W;
        subColor = pal.G.G90;
    end
end

function edgeCol = localStarEdgeColor(val, cLim, cmap, pal)
    nC  = size(cmap, 1);
    t   = min(max((val - cLim(1)) / max(1e-12, diff(cLim)), 0), 1);
    rgb = cmap(max(1, min(nC, round(1 + t * (nC - 1)))), :);
    lum = 0.2126 * rgb(1) + 0.7152 * rgb(2) + 0.0722 * rgb(3);
    if lum >= 0.72
        edgeCol = pal.K;
    else
        edgeCol = pal.W;
    end
end

function s = localFmtRegShort(reg)
    if abs(reg) < 0.5
        s = "0%";
    elseif reg >= 0.5
        s = sprintf("+%.0f%%", reg);
    else
        s = sprintf("%.0f%%", reg);
    end
end

function s = localFmtCellVal(val, fieldName)
    if fieldName == "Abs_laser"
        s = sprintf("%.1f%%", val);
    elseif val >= 100
        s = sprintf("%.0f", val);
    else
        s = sprintf("%.1f", val);
    end
end

function localDrawGroupBracket(ax, x1, x2, yB, labelStr, style, pal)
    plot(ax, [x1, x2], [yB, yB], "-", "Color", pal.G.G40, "LineWidth", 0.85, "Clipping", "off");
    plot(ax, [x1, x1], [yB, yB + 0.16], "-", "Color", pal.G.G40, "LineWidth", 0.85, "Clipping", "off");
    plot(ax, [x2, x2], [yB, yB + 0.16], "-", "Color", pal.G.G40, "LineWidth", 0.85, "Clipping", "off");
    text(ax, 0.5 * (x1 + x2), yB - 0.10, labelStr, "FontName", style.fontText, ...
        "FontSize", style.fontSize.annot, "FontWeight", "bold", "Color", pal.G.G30, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "bottom", ...
        "Interpreter", "tex", "Clipping", "off");
end

function rootDir = findWorkspaceRootFromScript(startDir)
    cur = char(startDir);
    for k = 1:8
        if isfolder(fullfile(cur, "Database")) && isfolder(fullfile(cur, "Deliverables"))
            rootDir = string(cur);
            return;
        end
        parent = fileparts(cur);
        if strcmp(parent, cur)
            break;
        end
        cur = parent;
    end
    error("generate_metric_ranking_matrix:RootNotFound", "Could not locate workspace root from %s.", startDir);
end
