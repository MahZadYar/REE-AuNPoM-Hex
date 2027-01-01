function out = generate_metric_ranking_matrix(options)
%generate_metric_ranking_matrix Transposed 13x11 self-optima & 4x11 fixed-chip 9-gas regret figure.
%   out = generate_metric_ranking_matrix() loads Database/database.mat via the shared
%   computeOptimaRankingAndRegret() engine and generates:
%     1. Deliverables/Visualizations/metric-ranking-matrix/out/metric-ranking-matrix.{pdf,png}
%          - Panel (a): 13 Objectives (Abs^L, EF_max^L, EE_V^L, EE_V^broad, SF6..H2O)
%            x 11 Modal Basins (0|1 .. 2|5) self-optimized ranking (#1..#11), percentage
%            regret, physical values, and spectral tuning badges, paired with 2 aligned
%            Target Summary columns (Row Avg. | #1 Geom.).
%          - Panel (b): 4 General Proxies (Abs^L, EF_max^L, EE_V^L, EE_V^broad) x 11 Modal
%            Basins fixed-chip cross-metric regret (9-gas global mean & geometric-mean loss),
%            solid/dotted borders marking each proxy's #1 and <=5% tied basins, paired with
%            2 aligned Proxy Scorecard columns (Ties / rho_S | Gain).
%          - Both matrices share exact alignment across all 13 columns (11 + 2) and a
%            unified linear Global Regret colormap [-100%, 0%].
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

    fprintf("[metric-ranking-matrix] Computing 13x11 self-optima & 4x11 fixed-chip 9-gas regret...\n");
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
    ep       = data.efMaxProxy;
    ov       = data.overall;
    pb       = data.proxyBasin9Gas;
    nZones   = numel(zones);   % 11
    nRowsA   = 13;             % Abs^L, EF_max^L, EE_V^L, EE_V^broad, 9 gases
    nProxy   = 4;              % Abs^L, EF_max^L, EE_V^L, EE_V^broad
    cLimReg      = [-100.0, 0.0];  % Linear regret (% loss from reference: -100% to 0%)
    tieThreshPct = 10.0;           % Qualitative near-tie threshold (<=10%)

    % Proper superscripted basin labels (Unicode minus/plus in Fira Sans)
    zoneLbls = arrayfun(@(z) "{}" + strrep(strrep(char(z), "-", char(8315)), "+", char(8314)), zones);

    %% 2. Assemble Panel (a) 13x11 Matrices (row 1 = Abs^L, row 2 = EF_max^L, row 3..13 = EE_V^L .. H2O)
    selfValA    = [data.selfMat(:, 1)';     ep.selfVals(:)';     data.selfMat(:, 2:12)'];
    selfRankA   = [data.selfRank(:, 1)';    ep.selfRank(:)';     data.selfRank(:, 2:12)'];
    selfRegA    = [data.selfRegPct(:, 1)';  ep.selfRegPct(:)';   data.selfRegPct(:, 2:12)'];
    fieldA      = [metrics(1).field,        "EF_max_laser",      metrics(2:12).field];
    rowLblA     = ["{\bfAbs}_{}^{\bf\itL}", "{\bfEF}_{\bfmax}^{\bf\itL}", metrics(2:12).texBold];

    isLaserA = false(nRowsA, nZones);
    isRamanA = false(nRowsA, nZones);
    if isfield(data, "mech")
        isLaserA(1, :)    = true;
        isLaserA(2, :)    = true;
        isLaserA(3:13, :) = data.mech.isLaserLocked(:, 2:12)';
        isRamanA(3:13, :) = data.mech.isRamanLocked(:, 2:12)';
    end

    %% 3. Build Figure (16.2 cm ACS 2-column width x 17.8 cm tall)
    figW = style.widthsCm.double; % 16.2 cm
    figH = 17.80;
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 0.8, figW, figH]);

    % Shared horizontal matrix geometry (11 aligned basin columns + 2 aligned summary columns = 13 total)
    xMain = 0.106;
    wMain = 0.716;
    xSum  = 0.834;
    wSum  = 0.158;

    % Vertical geometry (uniform 0.0385 normalized row height = 0.685 cm / row across both panels)
    rowH  = 0.0385;
    hB    = nProxy * rowH; % 0.1540
    yBotB = 0.132;
    hA    = nRowsA * rowH; % 0.5005
    yBotA = 0.386;

    % Panel (a) Tag & Title (8 pt bold, parenthesized)
    annotation(fig, "textbox", [0.012, 0.955, 0.048, 0.032], ...
        "String", "(a)", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xMain, 0.955, wMain + wSum + 0.01, 0.032], ...
        "String", "Self-Optimized Modal Basin Ranking Across All 13 Objectives", ...
        "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    %% 4. Panel (a): 13 Objectives x 11 Modal Basins
    axA = axes(fig, "Position", [xMain, yBotA, wMain, hA]);
    hold(axA, "on");
    set(axA, "YDir", "reverse");
    xlim(axA, [0.5, nZones + 0.5]);
    ylim(axA, [0.5, nRowsA + 0.5]);

    zRegA = min(max(selfRegA, cLimReg(1)), cLimReg(2));
    imagesc(axA, 1:nZones, 1:nRowsA, zRegA);
    colormap(axA, cmap);
    clim(axA, cLimReg);

    localDrawMatrixGrid(axA, nZones, nRowsA, [1.5, 7.5], [3.5, 4.5], pal);

    for r = 1:nRowsA
        for z = 1:nZones
            val  = selfValA(r, z);
            rnk  = selfRankA(r, z);
            reg  = selfRegA(r, z);
            cVal = zRegA(r, z);

            [txtColor, subColor] = localCellInk(cVal, cLimReg, cmap, pal);

            if rnk == 1
                rectangle(axA, "Position", [z - 0.46, r - 0.45, 0.92, 0.90], ...
                    "EdgeColor", txtColor, "LineWidth", 1.35);
            elseif reg >= -tieThreshPct
                rectangle(axA, "Position", [z - 0.46, r - 0.45, 0.92, 0.90], ...
                    "EdgeColor", txtColor, "LineStyle", ":", "LineWidth", 1.10);
            end

            rnkStr = sprintf("#%d", rnk);
            regStr = localFmtRegShort(reg);
            valStr = localFmtCellVal(val, fieldA(r));

            if rnk <= 3
                rnkWt = "bold";
            else
                rnkWt = "normal";
            end

            % Top line: #Rank (left) and Regret% (right)
            text(axA, z - 0.05, r - 0.17, "{}" + rnkStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", rnkWt, "Color", txtColor, ...
                "HorizontalAlignment", "right", "VerticalAlignment", "middle", "Interpreter", "tex");
            text(axA, z + 0.03, r - 0.17, "{}" + regStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", txtColor, ...
                "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
            % Bottom line: physical metric value (left-aligned to leave south-east room for < >)
            text(axA, z - 0.42, r + 0.21, "{}" + valStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColor, ...
                "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");

            % Spectral resonance south-east markers (side-by-side): "<" Laser-tuned, ">" Raman-tuned
            starEdge = localStarEdgeColor(cVal, cLimReg, cmap, pal);
            starLW   = 0.72;
            if isLaserA(r, z)
                plot(axA, z + 0.245, r + 0.225, "<", ...
                    "MarkerSize", 3.4, "MarkerFaceColor", "none", ...
                    "MarkerEdgeColor", starEdge, "LineWidth", starLW);
            end
            if isRamanA(r, z)
                plot(axA, z + 0.375, r + 0.225, ">", ...
                    "MarkerSize", 3.4, "MarkerFaceColor", "none", ...
                    "MarkerEdgeColor", starEdge, "LineWidth", starLW);
            end
        end
    end

    % Panel (a) left row labels (left-aligned in gutter; compensate MATLAB 0.8x sub+super TeX scaling)
    xLblA = 0.5 + (0.032 - xMain) / wMain * nZones;
    for r = 1:nRowsA
        lblFs = 7.5;
        if r == 1
            lblFs = 6.0;
        end
        text(axA, xLblA, r, rowLblA(r), "FontName", style.fontText, ...
            "FontSize", lblFs, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
            "Interpreter", "tex", "Clipping", "off");
    end

    % Panel (a) top column headers (11 modal basins) + lattice-order brackets
    for z = 1:nZones
        text(axA, z, 0.34, zoneLbls(z), "FontName", style.fontText, ...
            "FontSize", 7.0, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", ...
            "Interpreter", "tex", "Clipping", "off");
    end
    localDrawGroupBracket(axA, 0.62, 1.38, -0.46, "{\it m}=0", style, pal);
    localDrawGroupBracket(axA, 1.62, 7.38, -0.46, "{\it m}=1 (Near-Rayleigh)", style, pal);
    localDrawGroupBracket(axA, 7.62, 11.38, -0.46, "{\it m}=2 (Super-Rayleigh)", style, pal);

    axA.YTick = [];
    axA.XTick = [];
    axA.XColor = pal.K;
    axA.YColor = pal.K;
    axA.Box = "on";
    axA.LineWidth = style.axisLineWidth;
    axA.Clipping = "off";

    axA_lbl = axes(fig, "Position", [0.002, yBotA, 0.022, hA], "Visible", "off");
    text(axA_lbl, 0.5, 0.5, "{Objective}", "Rotation", 90, "FontName", style.fontText, ...
        "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

    %% 4B. Panel (a) Right 2-Column Aligned Summary: Row Avg. | #1 Geom.
    axA_sum = axes(fig, "Position", [xSum, yBotA, wSum, hA]);
    hold(axA_sum, "on");
    set(axA_sum, "YDir", "reverse");
    xlim(axA_sum, [0.5, 2.5]);
    ylim(axA_sum, [0.5, nRowsA + 0.5]);

    nCmap = size(cmap, 1);
    cardNeutral = pal.G.G95;
    winP_A = [data.globalWinP(1); ep.winP; data.globalWinP(2:12)];
    winD_A = [data.globalWinD(1); ep.winD; data.globalWinD(2:12)];

    for r = 1:nRowsA
        regRow = selfRegA(r, :);
        meanR  = mean(regRow);
        medR   = median(regRow);
        pNm    = winP_A(r);
        dNm    = winD_A(r);
        uL     = pNm / 785.0;
        phiL   = dNm / pNm;

        % Col 1 (x = 1): Row Avg. (linear-heatmap colored by 11-basin mean inter-basin regret; median on line 2)
        cValS = min(max(meanR, cLimReg(1)), cLimReg(2));
        tCol  = (cValS - cLimReg(1)) / diff(cLimReg);
        rgbS  = cmap(max(1, min(nCmap, round(1 + tCol * (nCmap - 1)))), :);
        patch(axA_sum, [0.5, 1.5, 1.5, 0.5], [r - 0.5, r - 0.5, r + 0.5, r + 0.5], rgbS, "EdgeColor", "none");
        [txtColor, subColor] = localCellInk(cValS, cLimReg, cmap, pal);
        text(axA_sum, 1, r - 0.17, "{}" + sprintf("%.0f%%", meanR), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", txtColor, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axA_sum, 1, r + 0.21, "{}" + sprintf("med %.0f%%", medR), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColor, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

        % Col 2 (x = 2): #1 Geom. (neutral card: (P~_L, phi) above physical (P, D) in nm)
        patch(axA_sum, [1.5, 2.5, 2.5, 1.5], [r - 0.5, r - 0.5, r + 0.5, r + 0.5], cardNeutral, "EdgeColor", "none");
        text(axA_sum, 2, r - 0.17, "{}" + sprintf("(%.2f, %.2f)", uL, phiL), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axA_sum, 2, r + 0.21, "{}" + sprintf("(%.0f, %.0f)", pNm, dNm), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G30, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    end

    for y = 0.5:1:(nRowsA + 0.5)
        lwH = 0.55;
        cH2 = pal.G.G80;
        if abs(y - 3.5) < 1e-6 || abs(y - 4.5) < 1e-6
            lwH = 1.9;
            cH2 = pal.W;
        end
        plot(axA_sum, [0.5, 1.5], [y, y], "-", "Color", pal.W, "LineWidth", lwH);
        plot(axA_sum, [1.5, 2.5], [y, y], "-", "Color", cH2, "LineWidth", lwH);
    end
    plot(axA_sum, [1.5, 1.5], [0.5, nRowsA + 0.5], "-", "Color", pal.K, "LineWidth", 1.20);

    sumHdrA = ["Row Avg.", "#1 Geom."];
    for c = 1:2
        text(axA_sum, c, 0.34, "{}" + sumHdrA(c), "FontName", style.fontText, ...
            "FontSize", 6.2, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", ...
            "Interpreter", "tex", "Clipping", "off");
    end
    localDrawGroupBracket(axA_sum, 0.58, 2.42, -0.46, "Summary", style, pal);
    phiUni   = string(char(966));
    tildeUni = string(char(771));
    text(axA_sum, 2.5, nRowsA + 0.68, ...
        "{#1 Geom.: }(P" + tildeUni + "_{\itL}, " + phiUni + "{) above }({\itP}, {\itD}){ in nm}", ...
        "FontName", style.fontText, "FontSize", 6.5, "FontWeight", "normal", ...
        "Color", pal.G.G30, "HorizontalAlignment", "right", "VerticalAlignment", "top", ...
        "Interpreter", "tex", "Clipping", "off");
    axA_sum.YTick = [];
    axA_sum.XTick = [];
    axA_sum.XColor = pal.K;
    axA_sum.YColor = pal.K;
    axA_sum.Box = "on";
    axA_sum.LineWidth = style.axisLineWidth;
    axA_sum.Clipping = "off";

    %% 5. Panel (b) Tag & Title
    annotation(fig, "textbox", [0.012, 0.336, 0.048, 0.030], ...
        "String", "(b)", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xMain, 0.336, wMain + wSum + 0.01, 0.030], ...
        "String", "Fixed-Chip Cross-Metric Proxy Regret (9-Gas Intra-Basin & Global)", ...
        "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    %% 6. Panel (b): 4 Proxy Rows x 11 Modal Basins (Fixed-Chip 9-Gas Global Average)
    axB = axes(fig, "Position", [xMain, yBotB, wMain, hB]);
    hold(axB, "on");
    set(axB, "YDir", "reverse");
    xlim(axB, [0.5, nZones + 0.5]);
    ylim(axB, [0.5, nProxy + 0.5]);

    proxyLblB = [ ...
        "{\bfAbs}_{}^{\bf\itL}"; ...
        "{\bfEF}_{\bfmax}^{\bf\itL}"; ...
        metrics(2).texBold; ...
        metrics(3).texBold ...
    ];
    scMeanRho   = [ov.meanSpearmanRho(1); ep.meanSpearmanRho; ov.meanSpearmanRho(2); ov.meanSpearmanRho(3)];
    scMedP      = [ov.medSpearmanP(1);    ep.medSpearmanP;    ov.medSpearmanP(2);    ov.medSpearmanP(3)];

    zRegB = min(max(pb.intraMeanRegPct, cLimReg(1)), cLimReg(2));
    imagesc(axB, 1:nZones, 1:nProxy, zRegB);
    colormap(axB, cmap);
    clim(axB, cLimReg);

    localDrawMatrixGrid(axB, nZones, nProxy, [1.5, 7.5], [], pal);

    for p = 1:nProxy
        for z = 1:nZones
            meanReg  = pb.meanRegPct(p, z);
            intraReg = pb.intraMeanRegPct(p, z);
            if abs(intraReg) < 10
                topStr = sprintf("%.1f%%", intraReg);
            else
                topStr = sprintf("%.0f%%", intraReg);
            end
            globStr  = sprintf("G:%.0f%%", meanReg);
            pRnk     = pb.proxySelfRank(p, z);
            pSelfR  = pb.proxySelfRegPct(p, z);
            cVal    = zRegB(p, z);

            [txtColor, subColor] = localCellInk(cVal, cLimReg, cmap, pal);

            isSelfWin = (pRnk == 1);
            isSelfTie = (~isSelfWin) && (pSelfR >= -tieThreshPct);
            if isSelfWin
                rectangle(axB, "Position", [z - 0.44, p - 0.43, 0.88, 0.86], ...
                    "EdgeColor", txtColor, "LineWidth", 1.35);
            elseif isSelfTie
                rectangle(axB, "Position", [z - 0.44, p - 0.43, 0.88, 0.86], ...
                    "EdgeColor", txtColor, "LineStyle", ":", "LineWidth", 1.15);
            end

            if isSelfWin || isSelfTie || intraReg >= -10.0
                topWt = "bold";
            else
                topWt = "normal";
            end

            text(axB, z, p - 0.17, "{}" + topStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", topWt, "Color", txtColor, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
            text(axB, z, p + 0.21, "{}" + globStr, "FontName", style.fontText, ...
                "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColor, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        end
    end

    % Panel (b) left row labels (left-aligned in gutter; compensate MATLAB 0.8x sub+super TeX scaling)
    xLblB = 0.5 + (0.032 - xMain) / wMain * nZones;
    for p = 1:nProxy
        lblFs = 7.5;
        if p == 1
            lblFs = 6.0;
        end
        text(axB, xLblB, p, proxyLblB(p), "FontName", style.fontText, ...
            "FontSize", lblFs, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
            "Interpreter", "tex", "Clipping", "off");
    end

    % Panel (b) repeated compact basin headers aligned cleanly with Panel (a)
    for z = 1:nZones
        text(axB, z, 0.34, zoneLbls(z), "FontName", style.fontText, ...
            "FontSize", 6.8, "FontWeight", "bold", "Color", pal.K, ...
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

    %% 6B. Panel (b) Right 2-Column Aligned Proxy Summary: Row Avg. | Rank rho_S
    axB_sum = axes(fig, "Position", [xSum, yBotB, wSum, hB]);
    hold(axB_sum, "on");
    set(axB_sum, "YDir", "reverse");
    xlim(axB_sum, [0.5, 2.5]);
    ylim(axB_sum, [0.5, nProxy + 0.5]);

    rhoUni = string(char(961)); % ρ

    for p = 1:nProxy
        % Col 1 (x = 1): Row Avg. (linear-heatmap colored by intra-basin regret; global mean on line 2)
        rowIntraAvg = mean(pb.intraMeanRegPct(p, :));
        rowGlobAvg  = mean(pb.meanRegPct(p, :));
        cValB = min(max(rowIntraAvg, cLimReg(1)), cLimReg(2));
        tColB = (cValB - cLimReg(1)) / diff(cLimReg);
        rgbB  = cmap(max(1, min(nCmap, round(1 + tColB * (nCmap - 1)))), :);
        patch(axB_sum, [0.5, 1.5, 1.5, 0.5], [p - 0.5, p - 0.5, p + 0.5, p + 0.5], rgbB, "EdgeColor", "none");
        [txtColorB, subColorB] = localCellInk(cValB, cLimReg, cmap, pal);
        text(axB_sum, 1, p - 0.17, "{}" + sprintf("%.0f%%", rowIntraAvg), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", txtColorB, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axB_sum, 1, p + 0.21, "{}" + sprintf("G:%.0f%%", rowGlobAvg), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", subColorB, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

        % Col 2 (x = 2): Neutral card — Mean Spearman rho_S / Median permutation p-value
        patch(axB_sum, [1.5, 2.5, 2.5, 1.5], [p - 0.5, p - 0.5, p + 0.5, p + 0.5], cardNeutral, "EdgeColor", "none");
        pv = scMedP(p);
        isSig = (pv < 0.05);
        if pv < 0.01
            pStr = sprintf("%.3f", pv);
        else
            pStr = sprintf("%.2f", pv);
        end
        if isSig
            wtRho = "bold";
            clrP  = pal.K;
        else
            wtRho = "normal";
            clrP  = pal.G.G30;
        end
        text(axB_sum, 2, p - 0.17, "{}" + sprintf("%.2f", scMeanRho(p)), "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", wtRho, "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(axB_sum, 2, p + 0.21, "{}{\itp} = " + pStr, "FontName", style.fontText, ...
            "FontSize", style.fontSize.min, "FontWeight", wtRho, "Color", clrP, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    end

    for y = 0.5:1:(nProxy + 0.5)
        plot(axB_sum, [0.5, 1.5], [y, y], "-", "Color", pal.W, "LineWidth", 0.55);
        plot(axB_sum, [1.5, 2.5], [y, y], "-", "Color", pal.G.G80, "LineWidth", 0.55);
    end
    plot(axB_sum, [1.5, 1.5], [0.5, nProxy + 0.5], "-", "Color", pal.K, "LineWidth", 1.20);

    sumHdrB = ["Row Avg.", "Rank {\bf" + rhoUni + "}_{\bf\itS}"];
    for c = 1:2
        text(axB_sum, c, 0.34, "{}" + sumHdrB(c), "FontName", style.fontText, ...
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

    %% 7. Bottom Cell Keys (Left) & Shared Linear Regret Colorbar (Right)
    legY = 0.010;
    legH = 0.104;
    axLeg = axes(fig, "Position", [0.010, legY, 0.490, legH], "Visible", "off");
    hold(axLeg, "on");
    xlim(axLeg, [0, 11.0]);
    ylim(axLeg, [0, 2.4]);

    text(axLeg, 0.0, 1.20, "Cell Keys:", "FontName", style.fontText, ...
        "FontSize", style.fontSize.annot, "FontWeight", "bold", "Color", pal.K, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");

    % Key A (Panel a cell anatomy + south-east tuning triangles side-by-side)
    rectangle(axLeg, "Position", [1.68, 0.45, 2.25, 1.50], ...
        "FaceColor", cmap(end-3, :), "EdgeColor", pal.K, "LineWidth", 1.35);
    text(axLeg, 2.74, 1.50, "#Rank", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.K, ...
        "HorizontalAlignment", "right", "VerticalAlignment", "middle");
    text(axLeg, 2.82, 1.50, "{}(Reg.%)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.K, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    text(axLeg, 1.83, 0.86, "{}Value (a)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    plot(axLeg, 3.38, 0.86, "<", "MarkerSize", 3.9, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.75);
    plot(axLeg, 3.70, 0.86, ">", "MarkerSize", 3.9, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.75);

    % Key B (Panel b cell anatomy: Mean% + G:Geo% (b))
    rectangle(axLeg, "Position", [4.12, 0.45, 2.25, 1.50], ...
        "FaceColor", cmap(round(0.68 * size(cmap, 1)), :), "EdgeColor", pal.K, "LineStyle", ":", "LineWidth", 1.10);
    text(axLeg, 5.245, 1.50, "Intra%", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.K, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle");
    text(axLeg, 5.245, 0.86, "{}G:Global% (b)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle");

    % Box & tuning marker legend stack (4 compact lines)
    text(axLeg, 6.58, 1.96, "{}Solid: #1 (proxy pick in b)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    text(axLeg, 6.58, 1.46, "{}Dotted: " + char(8804) + "10% tie (proxy in b)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    plot(axLeg, 6.74, 0.94, "<", "MarkerSize", 4.5, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.80);
    text(axLeg, 7.00, 0.94, "{}Laser-tuned (785 nm)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    plot(axLeg, 6.74, 0.44, ">", "MarkerSize", 4.5, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.80);
    text(axLeg, 7.00, 0.44, "{}Raman-tuned", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle");

    % Unified horizontal linear regret colorbar on right
    cbarPos = [0.520, legY + 0.038, 0.456, 0.024];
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
    title(axCb, "{Optimization Regret (%, Linear Scale: Inter-Basin in (a), Intra-Basin in (b))}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.cbarLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");

    %% 8. Enforce global publication style & restore crisp grid-only matrix ticks
    applyPubStyle(fig, style);
    axA.TickLength = [0, 0];
    axA_sum.TickLength = [0, 0];
    axB.TickLength = [0, 0];
    axB_sum.TickLength = [0, 0];

    %% 9. Export PDF + 300 DPI PNG (+ optional .fig)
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
function localDrawMatrixGrid(ax, nCols, nRows, vDivs, hDivs, pal)
    for x = 0.5:1:(nCols + 0.5)
        lw = 0.65;
        if ~isempty(vDivs) && any(abs(x - vDivs) < 1e-6)
            lw = 1.9;
        end
        plot(ax, [x, x], [0.5, nRows + 0.5], "-", "Color", pal.W, "LineWidth", lw);
    end
    for y = 0.5:1:(nRows + 0.5)
        lw = 0.65;
        if ~isempty(hDivs) && any(abs(y - hDivs) < 1e-6)
            lw = 1.9;
        end
        plot(ax, [0.5, nCols + 0.5], [y, y], "-", "Color", pal.W, "LineWidth", lw);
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
    elseif fieldName == "EF_max_laser"
        if val >= 1e8
            s = sprintf("%.0fM", val / 1e6);
        elseif val >= 1e7
            s = sprintf("%.1fM", val / 1e6);
        elseif val >= 1e6
            s = sprintf("%.2fM", val / 1e6);
        elseif val >= 1e5
            s = sprintf("%.0fK", val / 1e3);
        else
            s = sprintf("%.1fK", val / 1e3);
        end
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
