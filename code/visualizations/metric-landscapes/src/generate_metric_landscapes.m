function outPaths = generate_metric_landscapes(options)
%generate_metric_landscapes Generate selected 3x2 main, 3x3 analyte SI, 3x2 surface SI, and 12 individual portrait figures.
%   outPaths = generate_metric_landscapes() loads Database/database.mat and exports:
%     1. metric-landscapes-analytes-selected.{pdf,png} — 3x2 analyte comparison grid for Main Text:
%          Row 1: (a) EE_V^{SF6}     | (b) EE_V^{C2H2}
%          Row 2: (c) EE_V^{H2S}     | (d) EE_V^{CH4}
%          Row 3: (e) EE_V^{C2H4}    | (f) EE_V^{H2O}
%        highlighting Global #1 ("^") and <=5% near-tie ("v") optima.
%     2. metric-landscapes-combined.{pdf,png} — 3x3 nine-gas analyte atlas (a-i: SF6-H2O) for SI (16.2 x 14.4 cm)
%        on a single unified EE_V^{analyte} scale, highlighting Global #1 ("^") and <=5% near-tie ("v") optima.
%     3. metric-landscapes-<slug>.{pdf,png} — 12 individual portrait figures (16.2 cm wide).

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.WidthCm (1,1) double {mustBeNonnegative} = 0
        options.HeightCm (1,1) double {mustBePositive} = 18.2
        options.NumContourLevels (1,1) double {mustBePositive, mustBeInteger} = 25
        options.ShowContourLines (1,1) logical = false
        options.ShowOptimaLabels (1,1) logical = true
        options.ShowCombinedOptima (1,1) logical = true
        options.Stride (1,1) double {mustBePositive, mustBeInteger} = 1
        options.SaveFig (1,1) logical = false
        options.GenerateSelected (1,1) logical = true
        options.GenerateCombined (1,1) logical = true
        options.GenerateSurface (1,1) logical = true
        options.GenerateIndividual (1,1) logical = true
        options.MetricFilter string = "all"
    end

    thisDir   = string(fileparts(mfilename("fullpath")));
    sharedDir = fullfile(fileparts(fileparts(thisDir)), "_shared");
    addpath(sharedDir);

    rootDir = findWorkspaceRoot(thisDir);
    if strlength(options.DatabaseFile) == 0
        options.DatabaseFile = fullfile(rootDir, "Database", "database.mat");
    end
    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(fileparts(thisDir), "out");
    end
    if ~isfolder(options.OutputDir)
        mkdir(options.OutputDir);
    end

    % Ensure ASSTEROID surrogate & physics helpers are on path
    assteroidRoot = fullfile(rootDir, "Codebase", "ASSTEROID");
    if ~exist("predictSurrogateSpectrum", "file")
        addpath(assteroidRoot);
        setup_project;
    end

    style = getPubStyle(WidthPreset="double");
    pal   = style.palette;
    if options.WidthCm <= 0
        options.WidthCm = style.widthsCm.double; % 17.8 cm (ACS 2-column)
    end

    %% 1. Load database predictions, optima, model, and RI
    fprintf("[metric-landscapes] Loading %s...\n", options.DatabaseFile);
    S  = load(options.DatabaseFile, "db");
    db = S.db;

    pred = db.Pred;
    % Recompute EE_V_broad and EE_S_broad in-memory over canonical [100, 4200] cm^-1 Stokes window
    rsAll = double(pred.RamanShift(:)');
    bwIdx = find((rsAll >= 100) & (rsAll <= 4200));
    if numel(bwIdx) >= 2
        rsBw = rsAll(bwIdx);
        eevBw = double(SpectralStorage.readColumns(pred.EE_V, bwIdx));
        pred.EE_V_broad = trapz(rsBw, eevBw, 2) ./ (rsBw(end) - rsBw(1));
        eesBw = double(SpectralStorage.readColumns(pred.EE_S, bwIdx));
        pred.EE_S_broad = trapz(rsBw, eesBw, 2) ./ (rsBw(end) - rsBw(1));
    end
    pU = unique(double(pred.period(:)));
    rU = unique(double(pred.radius(:)));
    dU = 2 * rU; % Nanoparticle diameter D = 2r (nm)

    [~, ip] = ismember(double(pred.period(:)), pU);
    [~, ir] = ismember(double(pred.radius(:)), rU);
    linIdx  = sub2ind([numel(dU), numel(pU)], ir, ip);

    % Dimensionless coordinate grid for all landscapes: u_L = P/lambda_L, f = D/P
    lamL = 785.0; % Laser wavelength (nm)
    uPred = round(double(pred.period(:)) / lamL, 9);
    fPred = round((2 * double(pred.radius(:))) ./ double(pred.period(:)), 9);
    uPredU = unique(uPred);
    fPredU = unique(fPred);
    [~, iu]  = ismember(uPred, uPredU);
    [~, ifp] = ismember(fPred, fPredU);
    linIdx   = sub2ind([numel(fPredU), numel(uPredU)], ifp, iu);

    nU = max(80, round(240 / options.Stride));
    nF = max(64, round(180 / options.Stride));
    uPlot = linspace(0.70, 1.80, nU);
    fPlot = linspace(0.10, 0.98, nF);
    [Ug, Fg] = meshgrid(uPlot, fPlot);
    PgGrid = Ug * lamL;
    DgGrid = Fg .* PgGrid;
    gridCtx = struct("lamL", lamL, "uPlot", uPlot, "fPlot", fPlot, ...
                     "Ug", Ug, "Fg", Fg, "Pg", PgGrid, "Dg", DgGrid, ...
                     "uPredU", uPredU, "fPredU", fPredU, "pU", pU, "dU", dU, "linIdx", linIdx);

    %% 2. Canonical 12-metric specification (4 rows x 3 columns, row-major)
    lamUni   = string(char(955)); % λ
    delUni   = string(char(916)); % Δ
    nuUni    = string(char(957)); % ν
    phiUni   = string(char(966)); % φ
    tildeUni = string(char(771)); % combining tilde ̃
    pTilL    = "P" + tildeUni + "_{\itL}";
    pTilR    = "P" + tildeUni + "_{\itR}"; %#ok<NASGU>
    panels = [ ...
        struct("tag", "a", "field", "Abs_laser",  "slug", "metric-landscapes-abs-laser",  "title", "Abs^{\itL}",      "header", "Abs^{\itL}",      "band", "785 nm",                         "isLog", true, "cLim", [], "specField", "Abs",  "analyteKey", "",     "analyteTex", ""), ...
        struct("tag", "b", "field", "EE_V_laser", "slug", "metric-landscapes-ee-v-laser", "title", "EE_{\itV}^{\itL}","header", "EE_{\itV}^{\itL}","band", "785 nm",                         "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "",     "analyteTex", ""), ...
        struct("tag", "c", "field", "EE_V_broad", "slug", "metric-landscapes-ee-v-broad", "title", "EE_{\itV}^{broad}","header","EE_{\itV}^{broad}","band","[100, 4200] cm^{-1}",             "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "",     "analyteTex", ""), ...
        struct("tag", "d", "field", "EE_V_SF6",   "slug", "metric-landscapes-ee-v-sf6",   "title", "EE_{\itV}^{SF_6}", "header", "EE_{\itV}^{SF_6}", "band", delUni + nuUni + tildeUni + "_0 = 774 cm^{-1}",  "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "SF6",  "analyteTex", "{}^{32}SF_6"), ...
        struct("tag", "e", "field", "EE_V_SO2",   "slug", "metric-landscapes-ee-v-so2",   "title", "EE_{\itV}^{SO_2}", "header", "EE_{\itV}^{SO_2}", "band", delUni + nuUni + tildeUni + "_0 = 1151 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "SO2",  "analyteTex", "SO_2"), ...
        struct("tag", "f", "field", "EE_V_CO2",   "slug", "metric-landscapes-ee-v-co2",   "title", "EE_{\itV}^{CO_2}", "header", "EE_{\itV}^{CO_2}", "band", delUni + nuUni + tildeUni + "_0 = 1388 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "CO2",  "analyteTex", "CO_2"), ...
        struct("tag", "g", "field", "EE_V_C2H2",  "slug", "metric-landscapes-ee-v-c2h2",  "title", "EE_{\itV}^{C_2H_2}","header","EE_{\itV}^{C_2H_2}","band",delUni + nuUni + tildeUni + "_0 = 1974 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "C2H2", "analyteTex", "C_2H_2"), ...
        struct("tag", "h", "field", "EE_V_H2S",   "slug", "metric-landscapes-ee-v-h2s",   "title", "EE_{\itV}^{H_2S}", "header", "EE_{\itV}^{H_2S}", "band", delUni + nuUni + tildeUni + "_0 = 2617 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "H2S",  "analyteTex", "H_2S"), ...
        struct("tag", "i", "field", "EE_V_CH4",   "slug", "metric-landscapes-ee-v-ch4",   "title", "EE_{\itV}^{CH_4}", "header", "EE_{\itV}^{CH_4}", "band", delUni + nuUni + tildeUni + "_0 = 2917 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "CH4",  "analyteTex", "{}^{12}CH_4"), ...
        struct("tag", "j", "field", "EE_V_C2H4",  "slug", "metric-landscapes-ee-v-c2h4",  "title", "EE_{\itV}^{C_2H_4}","header","EE_{\itV}^{C_2H_4}","band",delUni + nuUni + tildeUni + "_0 = 3021 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "C2H4", "analyteTex", "{}^{12}C_2H_4"), ...
        struct("tag", "k", "field", "EE_V_NH3",   "slug", "metric-landscapes-ee-v-nh3",   "title", "EE_{\itV}^{NH_3}", "header", "EE_{\itV}^{NH_3}", "band", delUni + nuUni + tildeUni + "_0 = 3337 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "NH3",  "analyteTex", "NH_3"), ...
        struct("tag", "l", "field", "EE_V_H2O",   "slug", "metric-landscapes-ee-v-h2o",   "title", "EE_{\itV}^{H_2O}", "header", "EE_{\itV}^{H_2O}", "band", delUni + nuUni + tildeUni + "_0 = 3657 cm^{-1}", "isLog", true, "cLim", [], "specField", "EE_V", "analyteKey", "H2O",  "analyteTex", "H_2O") ...
    ];

    discreteCmap   = getAssteroidColormap(options.NumContourLevels);
    continuousCmap = getAssteroidColormap(256);

    % Canonical 1 cm^-1 metric ranking & <=5% tie table (SSoT for all grids & portraits)
    sharedTblDir = fullfile(rootDir, "Deliverables", "Tables", "_shared");
    addpath(sharedTblDir);
    rankData = computeOptimaRankingAndRegret(DatabaseFile=options.DatabaseFile);

    outPaths = struct();

    % Global unified clim for Abs_laser [1, 100] and all 11 EE_V* panels
    cLimAbs = log10([1, 100]);
    cLimEEV = [Inf, -Inf];
    for idx = 1:numel(panels)
        pf = panels(idx).field;
        if pf ~= "Abs_laser" && isfield(pred, pf) && ~isempty(pred.(pf))
            rv = double(pred.(pf)(:));
            rv(rv <= 0) = NaN;
            lv = log10(rv);
            mn = min(lv, [], "omitnan");
            mx = max(lv, [], "omitnan");
            cLimEEV = [min(cLimEEV(1), mn), max(cLimEEV(2), mx)];
        end
    end

    %% 3. Generate Selected 3x2 Main-Text Grid (metric-landscapes-selected.{pdf,png})
    if options.GenerateSelected
        selIdx  = [4, 7, 8, 9, 10, 12]; % SF6, C2H2 | H2S, CH4 | C2H4, H2O
        selTags = ["a", "b", "c", "d", "e", "f"];
        figH3x2 = 16.6;

        fig = figure( ...
            "Visible", "off", ...
            "Theme", "light", ...
            "Color", pal.W, ...
            "Units", "centimeters", ...
            "Position", [1.5, 1.5, options.WidthCm, figH3x2]);

        tlo = tiledlayout(fig, 3, 2, "TileSpacing", "compact", "Padding", "compact");
        tlo.OuterPosition = [0.01, 0.095, 0.98, 0.875];
        uTicks = 0.8:0.2:1.6;
        fTicks = 0.2:0.2:0.8;

        for k = 1:numel(selIdx)
            idxOrig = selIdx(k);
            pSpec = panels(idxOrig);
            pSpec.tag = selTags(k);
            if pSpec.field == "Abs_laser"
                pSpec.cLim = cLimAbs;
            else
                pSpec.cLim = cLimEEV;
            end
            ax = nexttile(tlo, k);
            hold(ax, "on");

            colIdx = mod(k - 1, 2) + 1;
            rowIdx = floor((k - 1) / 2) + 1;
            isLeftCol   = (colIdx == 1);
            isBottomRow = (rowIdx == 3);

            [~, ~, ~, hasData] = localRenderMetricLandscape( ...
                ax, pred, db.Optima, pSpec, gridCtx, ...
                discreteCmap, options, style, pal, true, false, false);

            xlim(ax, [0.70, 1.80]);
            ylim(ax, [0.10, 0.98]);
            xticks(ax, uTicks);
            yticks(ax, fTicks);
            grid(ax, "on");
            ax.GridLineStyle = "-";
            ax.GridColor = pal.K;
            ax.GridAlpha = 0.10;
            ax.Layer = "top";
            if isLeftCol || isBottomRow
                ax.TickLength = style.tickLength;
            else
                ax.TickLength = [0, 0];
            end
            if ~isBottomRow, xticklabels(ax, []); end
            if ~isLeftCol,   yticklabels(ax, []); end

            localDrawConstDlamAndRayleigh(ax, uPlot, lamL, ~isLeftCol, isBottomRow, isBottomRow, 0.176, pal);

            % Overlay Global #1 ("^") and <=5% near-ties ("v") with basin labels (no watershed polygons)
            metIdx = find(arrayfun(@(m) string(m.field) == pSpec.field, rankData.metrics), 1);
            rawVals = double(pred.(pSpec.field)(:));
            rawVals(rawVals <= 0) = NaN;
            Ztmp = NaN(numel(fPredU), numel(uPredU));
            Ztmp(linIdx) = log10(rawVals);
            Flog = griddedInterpolant({fPredU, uPredU}, Ztmp, "linear", "none");
            lv = Flog(Fg, Ug);
            localOverlayOptima(ax, db.Optima, pSpec.field, uPlot, fPlot, lamL, lv, pSpec.cLim(1), pSpec.cLim(2), ...
                discreteCmap, style, pal, true, true, rankData, metIdx, false);

            text(ax, 0.0, 1.025, "(" + pSpec.tag + ")", "Units", "normalized", ...
                "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
                "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", ...
                "VerticalAlignment", "bottom", "Interpreter", "tex");
            title(ax, pSpec.title + " (" + pSpec.band + ")", ...
                "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
                "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

            if ~hasData
                plot(ax, [0.70, 1.80], [0.10, 0.98], "-", ...
                    "Color", pal.G.G70, "LineWidth", 0.5, "HandleVisibility", "off");
            end
            hold(ax, "off");
        end

        xlabel(tlo, "{Laser-Scaled Period }" + pTilL + "{ (" + lamUni + "_{\itL} = 785 nm)}", ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
            "FontWeight", "normal", "Interpreter", "tex", "Color", pal.K);
        ylabel(tlo, "{Packing Factor }" + phiUni, ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
            "FontWeight", "normal", "Interpreter", "tex", "Color", pal.K);

        % Single unified EE_V colorbar centered across both plot columns
        axLeft  = nexttile(tlo, 1);
        axRight = nexttile(tlo, 2);
        posL = axLeft.Position;
        posR = axRight.Position;
        totalW = (posR(1) + posR(3)) - posL(1);
        localDrawBottomColorbar(fig, [posL(1) + 0.15 * totalW, 0.055, 0.70 * totalW, 0.016], cLimEEV, discreteCmap, ...
            "EE_{\itV}^{analyte}{ (Unified Scale)}", style, pal);

        % Bottom compact marker key strip
        localDrawTopMarkerLegend(fig, [posL(1), 0.010, totalW, 0.024], style, pal, true);

        applyPubStyle(fig, style);
        drawnow;

        % Align colorbar to final TiledChartLayout column extents
        posL = axLeft.Position;
        posR = axRight.Position;
        totalW = (posR(1) + posR(3)) - posL(1);
        axCb = findall(fig, "Type", "axes", "Tag", "colorbar_axes");
        if ~isempty(axCb)
            axCb(1).Position = [posL(1) + 0.15 * totalW, 0.055, 0.70 * totalW, 0.016];
        end

        figPath = "";
        if options.SaveFig
            figPath = fullfile(thisDir, "metric-landscapes-analytes-selected.fig");
        end
        outPaths.selected = exportPubFigure(fig, options.OutputDir, "metric-landscapes-analytes-selected", ...
            Resolution=style.dpi, FigFilePath=figPath, ContentType="vector");
        close(fig);
        fprintf("[metric-landscapes] Exported selected 3x2 PDF -> %s\n", outPaths.selected.pdf);
        fprintf("[metric-landscapes] Exported selected 3x2 PNG -> %s\n", outPaths.selected.png);
    end

    %% 4. Generate 3x3 Nine-Gas Analyte Landscape Atlas (metric-landscapes-combined.{pdf,png})
    if options.GenerateCombined
        combIdx  = 4:12; % SF6, SO2, CO2 | C2H2, H2S, CH4 | C2H4, NH3, H2O
        combTags = ["a", "b", "c", "d", "e", "f", "g", "h", "i"];

        % Exact unclipped unified log10 clim across the 9 displayed EE_V^{analyte} panels
        cLimComb = [Inf, -Inf];
        for k = 1:numel(combIdx)
            pf = panels(combIdx(k)).field;
            if isfield(pred, pf) && ~isempty(pred.(pf))
                rv = double(pred.(pf)(:));
                rv(rv <= 0) = NaN;
                lv = log10(rv);
                cLimComb = [min(cLimComb(1), min(lv, [], "omitnan")), ...
                            max(cLimComb(2), max(lv, [], "omitnan"))];
            end
        end
        fprintf("[metric-landscapes] 3x3 analyte cLimComb = [%.4f, %.4f] (vs 11-metric cLimEEV = [%.4f, %.4f])\n", ...
            cLimComb(1), cLimComb(2), cLimEEV(1), cLimEEV(2));

        fig = figure( ...
            "Visible", "off", ...
            "Theme", "light", ...
            "Color", pal.W, ...
            "Units", "centimeters", ...
            "Position", [1.5, 1.5, options.WidthCm, 14.4]);

        tlo = tiledlayout(fig, 3, 3, "TileSpacing", "compact", "Padding", "compact");
        tlo.OuterPosition = [0.01, 0.115, 0.98, 0.875];
        uTicks = 0.8:0.2:1.6;
        fTicks = 0.2:0.2:0.8;

        for k = 1:numel(combIdx)
            pSpec = panels(combIdx(k));
            pSpec.tag  = combTags(k);
            pSpec.cLim = cLimComb;
            ax = nexttile(tlo, k);
            hold(ax, "on");

            colIdx = mod(k - 1, 3) + 1;
            rowIdx = floor((k - 1) / 3) + 1;
            isLeftCol   = (colIdx == 1);
            isBottomRow = (rowIdx == 3);

            metIdx = find(arrayfun(@(m) string(m.field) == pSpec.field, rankData.metrics), 1);
            [Zcomb, cMinComb, cMaxComb, hasData] = localRenderMetricLandscape( ...
                ax, pred, db.Optima, pSpec, gridCtx, ...
                discreteCmap, options, style, pal, true, false, false);
            xlim(ax, [0.70, 1.80]);
            ylim(ax, [0.10, 0.98]);
            xticks(ax, uTicks);
            yticks(ax, fTicks);
            grid(ax, "on");
            ax.GridLineStyle = "-";
            ax.GridColor = pal.K;
            ax.GridAlpha = 0.10;
            ax.Layer = "top";
            if isLeftCol || isBottomRow
                ax.TickLength = style.tickLength;
            else
                ax.TickLength = [0, 0];
            end
            if ~isBottomRow, xticklabels(ax, []); end
            if ~isLeftCol,   yticklabels(ax, []); end

            localDrawConstDlamAndRayleigh(ax, uPlot, lamL, colIdx == 3, isBottomRow, isBottomRow, 0.172, pal);
            if options.ShowCombinedOptima && hasData
                localOverlayOptima(ax, db.Optima, pSpec.field, uPlot, fPlot, lamL, Zcomb, cMinComb, cMaxComb, ...
                    discreteCmap, style, pal, true, false, rankData, metIdx, true);
            end

            text(ax, 0.0, 1.025, "(" + pSpec.tag + ")", "Units", "normalized", ...
                "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
                "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", ...
                "VerticalAlignment", "bottom", "Interpreter", "tex");
            title(ax, pSpec.title + " (" + pSpec.band + ")", ...
                "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
                "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

            if ~hasData
                plot(ax, [0.70, 1.80], [0.10, 0.98], "-", ...
                    "Color", pal.G.G70, "LineWidth", 0.5, "HandleVisibility", "off");
            end
            hold(ax, "off");
        end

        xlabel(tlo, "{Laser-Scaled Period }" + pTilL + "{ (" + lamUni + "_{\itL} = 785 nm)}", ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
            "FontWeight", "normal", "Interpreter", "tex", "Color", pal.K);
        ylabel(tlo, "{Packing Factor }" + phiUni, ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
            "FontWeight", "normal", "Interpreter", "tex", "Color", pal.K);

        % Single unified EE_V^{analyte} colorbar centered across all 3 columns
        axCol1 = nexttile(tlo, 1);
        axCol3 = nexttile(tlo, 3);
        pos1 = axCol1.Position;
        pos3 = axCol3.Position;
        fullSpan = (pos3(1) + pos3(3)) - pos1(1);
        localDrawBottomColorbar(fig, [pos1(1) + 0.15 * fullSpan, 0.062, 0.70 * fullSpan, 0.018], ...
            cLimComb, discreteCmap, "EE_{\itV}^{analyte}{ (Unified Scale)}", style, pal);

        if options.ShowCombinedOptima
            localDrawTopMarkerLegend(fig, [pos1(1), 0.012, fullSpan, 0.025], style, pal, false);
        end

        applyPubStyle(fig, style);
        drawnow;

        % Align colorbar to final TiledChartLayout 3-column extent
        pos1 = axCol1.Position;
        pos3 = axCol3.Position;
        fullSpan = (pos3(1) + pos3(3)) - pos1(1);
        axCbL = findall(fig, "Type", "axes", "Tag", "colorbar_axes");
        if ~isempty(axCbL)
            axCbL(1).Position = [pos1(1) + 0.15 * fullSpan, 0.062, 0.70 * fullSpan, 0.018];
        end

        cbars = findall(fig, "Type", "colorbar");
        for k = 1:numel(cbars)
            if string(cbars(k).Tag) == "placeholder"
                cbars(k).Color = pal.W;
                cbars(k).Box = "off";
                cbars(k).Ticks = [];
            end
        end

        figPath = "";
        if options.SaveFig
            figPath = fullfile(thisDir, "metric-landscapes-combined.fig");
        end
        outPaths.combined = exportPubFigure(fig, options.OutputDir, "metric-landscapes-combined", ...
            Resolution=style.dpi, FigFilePath=figPath, ContentType="vector");
        close(fig);
        fprintf("[metric-landscapes] Exported combined 3x3 PDF -> %s\n", outPaths.combined.pdf);
        fprintf("[metric-landscapes] Exported combined 3x3 PNG -> %s\n", outPaths.combined.png);
    end

    %% 3B. Generate 3x2 Surface & Hotspot Benchmark Comparison (metric-landscapes-surface.{pdf,png})
    if options.GenerateSurface
        % Unified family log10 colorbars for EE_S (c,e) and EE_V (d,f) so laser -> broadband shift is directly comparable
        cLimEES = [Inf, -Inf];
        for fS = ["EE_S_laser", "EE_S_broad"]
            if isfield(pred, fS) && ~isempty(pred.(fS))
                rvS = double(pred.(fS)(:)); rvS(rvS <= 0) = NaN;
                cLimEES = [min(cLimEES(1), min(log10(rvS), [], "omitnan")), max(cLimEES(2), max(log10(rvS), [], "omitnan"))];
            end
        end
        if ~all(isfinite(cLimEES)), cLimEES = []; end
        surfSpecs = [ ...
            struct("tag", "a", "field", "Abs_laser",    "title", "Abs^{\itL} (%)",     "band", "785 nm",              "isLog", true, "cLim", cLimAbs), ...
            struct("tag", "b", "field", "EF_max_laser", "title", "EF_{max}^{\itL}",   "band", "785 nm",              "isLog", true, "cLim", []), ...
            struct("tag", "c", "field", "EE_S_laser",   "title", "EE_{\itS}^{\itL}",  "band", "785 nm",              "isLog", true, "cLim", cLimEES), ...
            struct("tag", "d", "field", "EE_V_laser",   "title", "EE_{\itV}^{\itL}",  "band", "785 nm",              "isLog", true, "cLim", cLimEEV), ...
            struct("tag", "e", "field", "EE_S_broad",   "title", "EE_{\itS}^{broad}", "band", "[100, 4200] cm^{-1}", "isLog", true, "cLim", cLimEES), ...
            struct("tag", "f", "field", "EE_V_broad",   "title", "EE_{\itV}^{broad}", "band", "[100, 4200] cm^{-1}", "isLog", true, "cLim", cLimEEV) ...
        ];

        % Compute 11-zone surrogate rank/regret for EF_max_laser, EE_S_laser, EE_S_broad cleanly
        surfRankData = rankData;
        surfFieldMap = containers.Map();
        for ii = 1:numel(rankData.metrics)
            surfFieldMap(string(rankData.metrics(ii).field)) = ii;
        end
        extraNames = ["EF_max_laser", "EE_S_laser", "EE_S_broad"];
        shiftSurf = double(pred.RamanShift(:)');
        lamSurfUm = double(pred.lambda(:)') * 1e-3;
        riSurf    = resolveRefractiveIndexStruct(db.RI);
        [~, lIdxS] = min(abs(shiftSurf));
        sMaskS    = (shiftSurf >= 100) & (shiftSurf <= 4200);
        sWinS     = shiftSurf(sMaskS);
        tNamesS   = string(db.Model.Model.targetNames(:)');
        iEFS      = find(tNamesS == "EF_max", 1);
        iEESS     = find(tNamesS == "EE_S", 1);
        nBaseM    = size(surfRankData.selfRank, 2);
        nZ        = numel(surfRankData.zones);
        for ex = 1:numel(extraNames)
            exName = extraNames(ex);
            exVals = nan(nZ, 1);
            exRows = nan(nZ, 1);
            for z = 1:nZ
                hit = find(string(db.Optima.optimizedMetric(:)) == exName & string(db.Optima.basinTag(:)) == surfRankData.zones(z), 1);
                if ~isempty(hit), exRows(z) = hit; end
            end
            validZ = ~isnan(exRows);
            if any(validZ)
                Yex = predictSurrogateSpectrum(db.Model.Model, double(db.Optima.period(exRows(validZ))) * 1e-3, double(db.Optima.radius(exRows(validZ))) * 1e-3, lamSurfUm(:), riSurf);
                if exName == "EF_max_laser"
                    exVals(validZ) = Yex(:, lIdxS, iEFS);
                elseif exName == "EE_S_laser"
                    exVals(validZ) = Yex(:, lIdxS, iEESS);
                else
                    exVals(validZ) = trapz(sWinS, Yex(:, sMaskS, iEESS), 2) ./ (sWinS(end) - sWinS(1));
                end
            end
            [~, ordEx] = sort(exVals, "descend", "MissingPlacement", "last");
            rnkEx = nan(nZ, 1);
            for r = 1:nZ, rnkEx(ordEx(r)) = r; end
            regEx = 100 * (exVals - max(exVals, [], "omitnan")) / max(exVals, [], "omitnan");
            colEx = nBaseM + ex;
            surfRankData.selfRank(:, colEx)   = rnkEx;
            surfRankData.selfRegPct(:, colEx) = regEx;
            surfFieldMap(exName) = colEx;
        end

        siStyleS = getPubStyle(WidthPreset="si");
        fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
            "Units", "centimeters", "Position", [1.5, 1.5, siStyleS.widthsCm.si, 16.8]);
        tlo = tiledlayout(fig, 3, 2, "TileSpacing", "compact", "Padding", "compact");
        tlo.OuterPosition = [0.01, 0.045, 0.98, 0.945];
        uTicks = 0.8:0.2:1.6;
        fTicks = 0.2:0.2:0.8;

        for k = 1:numel(surfSpecs)
            pSpec = surfSpecs(k);
            ax = nexttile(tlo, k);
            hold(ax, "on");

            colIdx = mod(k - 1, 2) + 1;
            rowIdx = floor((k - 1) / 2) + 1;
            isLeftCol   = (colIdx == 1);
            isBottomRow = (rowIdx == 3);

            [Zsurf, cMinS, cMaxS, hasData] = localRenderMetricLandscape( ...
                ax, pred, db.Optima, pSpec, gridCtx, ...
                discreteCmap, options, siStyleS, pal, true, true, false);

            xlim(ax, [0.70, 1.80]);
            ylim(ax, [0.10, 0.98]);
            xticks(ax, uTicks);
            yticks(ax, fTicks);
            grid(ax, "on");
            ax.GridLineStyle = "-";
            ax.GridColor = pal.K;
            ax.GridAlpha = 0.10;
            ax.Layer = "top";
            if isLeftCol || isBottomRow
                ax.TickLength = siStyleS.tickLength;
            else
                ax.TickLength = [0, 0];
            end
            if ~isBottomRow, xticklabels(ax, []); end
            if ~isLeftCol,   yticklabels(ax, []); end

            localDrawConstDlamAndRayleigh(ax, uPlot, lamL, ~isLeftCol, isBottomRow, isBottomRow, 0.176, pal);

            if hasData && isKey(surfFieldMap, pSpec.field)
                mIdxS = surfFieldMap(pSpec.field);
                localOverlayOptima(ax, db.Optima, pSpec.field, uPlot, fPlot, lamL, Zsurf, cMinS, cMaxS, ...
                    discreteCmap, siStyleS, pal, true, true, surfRankData, mIdxS, false);
            end

            text(ax, 0.0, 1.025, "(" + pSpec.tag + ")", "Units", "normalized", ...
                "FontName", siStyleS.fontText, "FontSize", siStyleS.fontSize.subplotTitle, ...
                "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", ...
                "VerticalAlignment", "bottom", "Interpreter", "tex");
            title(ax, pSpec.title + " (" + pSpec.band + ")", ...
                "FontName", siStyleS.fontText, "FontSize", siStyleS.fontSize.subplotTitle, ...
                "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
            hold(ax, "off");
        end

        xlabel(tlo, "{Laser-Scaled Period }" + pTilL + "{ (" + lamUni + "_{\itL} = 785 nm)}", ...
            "FontName", siStyleS.fontText, "FontSize", siStyleS.fontSize.axisLabel, ...
            "FontWeight", "normal", "Interpreter", "tex", "Color", pal.K);
        ylabel(tlo, "{Packing Factor }" + phiUni, ...
            "FontName", siStyleS.fontText, "FontSize", siStyleS.fontSize.axisLabel, ...
            "FontWeight", "normal", "Interpreter", "tex", "Color", pal.K);

        localDrawTopMarkerLegend(fig, [0.06, 0.010, 0.88, 0.025], siStyleS, pal, true);

        applyPubStyle(fig, siStyleS);

        figPathS = "";
        if options.SaveFig
            figPathS = fullfile(thisDir, "metric-landscapes-surface.fig");
        end
        outPaths.surface = exportPubFigure(fig, options.OutputDir, "metric-landscapes-surface", ...
            Resolution=siStyleS.dpi, FigFilePath=figPathS, ContentType="vector");
        close(fig);
        fprintf("[metric-landscapes] Exported surface 3x2 PDF -> %s\n", outPaths.surface.pdf);
        fprintf("[metric-landscapes] Exported surface 3x2 PNG -> %s\n", outPaths.surface.png);
    end

    %% 4. Generate 12 Individual Metric Landscape + Spectra + Rank/Regret Figures
    if options.GenerateIndividual
        if numel(options.MetricFilter) == 1 && lower(options.MetricFilter) == "all"
            selectedMask = true(1, numel(panels));
        else
            filt = string(options.MetricFilter(:)');
            selectedMask = arrayfun(@(p) any(strcmpi(p.field, filt) | strcmpi(p.slug, filt) | strcmpi(p.analyteKey, filt)), panels);
        end

        targetPanels = panels(selectedMask);
        if ~isempty(targetPanels)
            % Compute global unified log10 clim for Abs ([1, 100]) and all EE_V* panels
            cLimAbsUnified = log10([1, 100]);
            cLimEEVUnified = [0.4, 3.7];
            for idxP = 1:numel(panels)
                pf = panels(idxP).field;
                if pf ~= "Abs_laser" && isfield(pred, pf) && ~isempty(pred.(pf))
                    rv = double(pred.(pf)(:)); rv(rv <= 0) = NaN;
                    cLimEEVUnified(1) = min(cLimEEVUnified(1), min(log10(rv), [], "omitnan"));
                    cLimEEVUnified(2) = max(cLimEEVUnified(2), max(log10(rv), [], "omitnan"));
                end
            end

            % Pre-evaluate surrogate spectra at all exact refined optima in db.Optima once
            shiftGrid = 0:5:4200;  % [1 x 841], 5 cm^-1 uniform Stokes grid
            lamUm     = (1 ./ (1/0.785 - shiftGrid * 1e-4))';
            optModel  = db.Model.Model;
            ri        = resolveRefractiveIndexStruct(db.RI);
            pOptUm    = double(db.Optima.period(:)) * 1e-3;
            rOptUm    = double(db.Optima.radius(:)) * 1e-3;
            fprintf("[metric-landscapes] Evaluating surrogate spectra at %d refined optima...\n", numel(pOptUm));
            optSpectraAll = predictSurrogateSpectrum(optModel, pOptUm, rOptUm, lamUm, ri); % [N_opt x 841 x 2]
            tNames = string(optModel.targetNames(:)');

            % Ensure unified EE_V clim also spans all evaluated optima spectra
            idxEEVT = find(tNames == "EE_V", 1);
            if ~isempty(idxEEVT)
                vE = optSpectraAll(:, :, idxEEVT); vE(vE <= 0) = NaN;
                cLimEEVUnified(1) = min(cLimEEVUnified(1), min(log10(vE(:)), [], "omitnan"));
                cLimEEVUnified(2) = max(cLimEEVUnified(2), max(log10(vE(:)), [], "omitnan"));
            end

            allBasins = ["0|1", "1|0", "1|1", "1|2-", "1|2+", "1|3-", "1|3+", "2|2", "2|3", "2|4", "2|5"];
            siStyle   = getPubStyle(WidthPreset="si");

            for idx = 1:numel(targetPanels)
                pSpec = targetPanels(idx);
                if pSpec.field == "Abs_laser"
                    pSpec.cLim = cLimAbsUnified;
                else
                    % Per-metric own color limits (spanning this metric's landscape + its 11 optima spectra)
                    cLimOwn = [Inf, -Inf];
                    if isfield(pred, pSpec.field) && ~isempty(pred.(pSpec.field))
                        rv = double(pred.(pSpec.field)(:)); rv(rv <= 0) = NaN;
                        cLimOwn(1) = min(cLimOwn(1), min(log10(rv), [], "omitnan"));
                        cLimOwn(2) = max(cLimOwn(2), max(log10(rv), [], "omitnan"));
                    end
                    if ~isempty(idxEEVT)
                        hitM = (string(db.Optima.optimizedMetric(:)) == pSpec.field);
                        if any(hitM)
                            vM = optSpectraAll(hitM, :, idxEEVT); vM(vM <= 0) = NaN;
                            cLimOwn(1) = min(cLimOwn(1), min(log10(vM(:)), [], "omitnan"));
                            cLimOwn(2) = max(cLimOwn(2), max(log10(vM(:)), [], "omitnan"));
                        end
                    end
                    pSpec.cLim = cLimOwn;
                end
                metIdx = find(arrayfun(@(m) string(m.field) == pSpec.field, rankData.metrics), 1);
                res = localGenerateIndividualFigure( ...
                    pSpec, pred, db.Optima, db.Basins, optSpectraAll, tNames, shiftGrid, allBasins, ...
                    gridCtx, discreteCmap, continuousCmap, ...
                    options, siStyle, pal, thisDir, rankData, metIdx);
                outPaths.(matlab.lang.makeValidName(pSpec.slug)) = res;
            end
        end
    end
end

%% ========================================================================
function [Z, cMin, cMax, hasData, cb] = localRenderMetricLandscape( ...
    ax, pred, optima, pSpec, gridCtx, discreteCmap, options, style, pal, compactTags, showColorbar, showOptima, rankData, metIdx)
    if nargin < 11, showColorbar = true; end
    if nargin < 12, showOptima = true; end
    if nargin < 13, rankData = []; end
    if nargin < 14, metIdx = []; end

    hasData = isfield(pred, pSpec.field) && ~isempty(pred.(pSpec.field));
    Z = []; cMin = NaN; cMax = NaN;

    if hasData
        rawVals = double(pred.(pSpec.field)(:));
        Zfull = NaN(numel(gridCtx.fPredU), numel(gridCtx.uPredU));
        if pSpec.isLog
            rawVals(rawVals <= 0) = NaN;
            Zfull(gridCtx.linIdx) = log10(rawVals);
        else
            Zfull(gridCtx.linIdx) = rawVals;
        end
        Finterp = griddedInterpolant({gridCtx.fPredU, gridCtx.uPredU}, Zfull, "linear", "none");
        Z = Finterp(gridCtx.Fg, gridCtx.Ug);

        if isempty(pSpec.cLim)
            cMin = min(Z(:), [], "omitnan");
            cMax = max(Z(:), [], "omitnan");
        else
            cMin = pSpec.cLim(1);
            cMax = pSpec.cLim(2);
        end

        levelBounds = linspace(cMin, cMax, options.NumContourLevels + 1);
        nanMask = ~isfinite(Z);
        Zclipped = min(max(Z, cMin, "includenan"), cMax, "includenan");
        Zclipped(nanMask) = NaN;
        if options.ShowContourLines
            [~, hC] = contourf(ax, gridCtx.uPlot, gridCtx.fPlot, Zclipped, levelBounds, ...
                "LineColor", pal.G.G30, "LineWidth", 0.12);
        else
            [~, hC] = contourf(ax, gridCtx.uPlot, gridCtx.fPlot, Zclipped, levelBounds, ...
                "EdgeColor", "flat", "LineWidth", 0.2);
        end
        hC.HandleVisibility = "off";

        colormap(ax, discreteCmap);
        clim(ax, [cMin, cMax]);

        if showColorbar
            cb = colorbar(ax);
            if pSpec.isLog
                [tickVals, tickLbls] = localLogColorbarTicks(cMin, cMax);
                cb.Ticks = tickVals;
                cb.TickLabels = tickLbls;
                cb.TickLabelInterpreter = "tex";
            else
                cb.Ticks = [0, 25, 50, 75, 100];
                cb.TickLabels = ["0", "25", "50", "75", "100"];
            end
            cb.TickDirection = "in";
            cb.FontName = style.fontText;
            cb.FontSize = style.fontSize.cbarTick;
            cb.LineWidth = style.axisLineWidth;
        else
            cb = [];
        end

        if showOptima
            localOverlayOptima(ax, optima, pSpec.field, gridCtx.uPlot, gridCtx.fPlot, gridCtx.lamL, ...
                Zclipped, cMin, cMax, discreteCmap, style, pal, compactTags, options.ShowOptimaLabels, rankData, metIdx);
        end
    else
        cb = [];
        colormap(ax, [pal.W; pal.W]);
        if showColorbar
            cb = colorbar(ax);
            cb.Ticks = [];
            cb.TickLabels = {};
            cb.Color = pal.W;
            cb.Box = "off";
            cb.Tag = "placeholder";
        end
    end
end

function localDrawBottomColorbar(fig, pos, cLim, cmap, titleStr, style, pal)
%localDrawBottomColorbar Render a crisp horizontal log10 colorbar at the bottom of the figure.
    axCb = axes(fig, "Position", pos, "Tag", "colorbar_axes");
    hold(axCb, "on");
    nC = size(cmap, 1);
    xVec = linspace(cLim(1), cLim(2), nC);
    imagesc(axCb, xVec, [0, 1], xVec);
    colormap(axCb, cmap);
    clim(axCb, cLim);
    xlim(axCb, cLim);
    ylim(axCb, [0, 1]);
    axCb.YTick = [];
    axCb.YColor = "none";
    axCb.XColor = pal.K;
    axCb.Box = "off";
    axCb.LineWidth = style.axisLineWidth;
    axCb.TickDir = "out";
    axCb.TickLength = [0.025, 0.025];
    [tickVals, tickLbls] = localLogColorbarTicks(cLim(1), cLim(2));
    xticks(axCb, tickVals);
    xticklabels(axCb, tickLbls);
    axCb.TickLabelInterpreter = "tex";
    axCb.FontName = style.fontText;
    axCb.FontSize = style.fontSize.cbarTick;
    axCb.FontWeight = "normal";
    rectangle(axCb, "Position", [cLim(1), 0, cLim(2) - cLim(1), 1], ...
        "EdgeColor", pal.K, "LineWidth", style.axisLineWidth);
    title(axCb, titleStr, "FontName", style.fontText, ...
        "FontSize", style.fontSize.cbarLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
end

%% ========================================================================
function out = localGenerateIndividualFigure( ...
    pSpec, pred, optima, dbBasins, optSpectraAll, tNames, shiftGrid, allBasins, ...
    gridCtx, discreteCmap, continuousCmap, options, style, pal, thisDir, rankData, metIdx)

    nBasins = numel(allBasins);
    hasAnalyteStrip = strlength(pSpec.analyteKey) > 0;
    hasRankData     = nargin >= 17 && isstruct(rankData) && ~isempty(metIdx);

    % Resolve 11 optima rows in canonical basin order and extract spectra + metric values
    rowIdx = nan(1, nBasins);
    optVals = nan(nBasins, 1);
    specTargetIdx = find(tNames == string(pSpec.specField), 1);
    zSpec = nan(nBasins, numel(shiftGrid));
    stokesMask = (shiftGrid >= 100) & (shiftGrid <= 4200);
    shiftWin   = shiftGrid(stokesMask);

    if hasAnalyteStrip
        anSpec = getDefaultAnalyteSpectrum(pSpec.analyteKey);
        anW    = computeAnalyteGridWeights(shiftWin, anSpec, "makima");
        anW    = anW(:);
    end

    hasStoredVal = isfield(optima, "metricValue") && numel(optima.metricValue) == numel(optima.period);
    for b = 1:nBasins
        hit = find(string(optima.basinTag(:)) == allBasins(b) & string(optima.optimizedMetric(:)) == pSpec.field, 1);
        if ~isempty(hit)
            rowIdx(b) = hit;
            if ~isempty(specTargetIdx)
                rowSpec = squeeze(optSpectraAll(hit, :, specTargetIdx));
                zSpec(b, :) = rowSpec(:)';
                if hasRankData
                    zRankIdx = find(rankData.zones == allBasins(b), 1);
                    if ~isempty(zRankIdx) && isfinite(rankData.selfMat(zRankIdx, metIdx))
                        optVals(b) = rankData.selfMat(zRankIdx, metIdx);
                    end
                end
                if ~isfinite(optVals(b))
                    if hasStoredVal && isfinite(optima.metricValue(hit))
                        optVals(b) = double(optima.metricValue(hit));
                    elseif pSpec.field == "Abs_laser" || pSpec.field == "EE_V_laser"
                        optVals(b) = rowSpec(1);
                    elseif pSpec.field == "EE_V_broad"
                        optVals(b) = trapz(shiftWin, rowSpec(stokesMask)) / (shiftWin(end) - shiftWin(1));
                    elseif hasAnalyteStrip
                        optVals(b) = rowSpec(stokesMask) * anW;
                    end
                end
            elseif hasStoredVal
                optVals(b) = double(optima.metricValue(hit));
            end
        end
    end

    colMax = max(optVals, [], "omitnan");
    retVec = 100 * optVals / colMax;
    negRegVec = -(100 - retVec);
    rankVec = nan(nBasins, 1);
    [~, order] = sort(optVals, "descend");
    for rnk = 1:nBasins
        if isfinite(optVals(order(rnk)))
            rankVec(order(rnk)) = rnk;
        end
    end

    % Unified color scale shared by landscape heatmap, metric table cells, and spectrogram
    lamUni   = string(char(955)); % λ
    delUni   = string(char(916)); % Δ
    nuUni    = string(char(957)); % ν
    tildeUni = string(char(771)); % combining tilde ̃
    unifiedClim = pSpec.cLim;
    if pSpec.specField == "Abs"
        specTitle = "Abs(" + delUni + nuUni + tildeUni + ") (%)";
    else
        specTitle = "EE_{\itV}(" + delUni + nuUni + tildeUni + ")";
    end

    % Figure dimensions: 16.2 cm SI width x 18.8 cm (analyte) or 18.0 cm (proxy)
    figH = 18.0 + 0.8 * double(hasAnalyteStrip);
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 1.0, style.widthsCm.si, figH]);

    %% Panel (a) Top: Full-Width Metric Landscape Heatmap in (P/lambda_L, f = D/P)
    xTopLeft = 0.095;
    wTopMap  = 0.810;
    yTopBot  = 0.600;
    hTopMap  = 0.345;

    axTop = axes(fig, "Position", [xTopLeft, yTopBot, wTopMap, hTopMap]);
    hold(axTop, "on");
    [~, ~, ~, ~, cbTop] = localRenderMetricLandscape(axTop, pred, optima, pSpec, gridCtx, ...
        discreteCmap, options, style, pal, false, true, true, rankData, metIdx);
    xlim(axTop, [0.70, 1.80]);
    ylim(axTop, [0.10, 0.98]);
    xticks(axTop, 0.8:0.2:1.6);
    yticks(axTop, 0.2:0.2:0.8);
    grid(axTop, "on");
    axTop.GridLineStyle = "-";
    axTop.GridColor = pal.K;
    axTop.GridAlpha = 0.10;
    axTop.Layer = "top";
    axTop.TickLength = style.tickLength;
    localDrawConstDlamAndRayleigh(axTop, gridCtx.uPlot, gridCtx.lamL, true, true, true, 0.181, pal);
    if pSpec.field == "EE_V_laser" && isstruct(dbBasins) && isfield(dbBasins, "polygons") && ~isempty(dbBasins.polygons)
        for kPoly = 1:numel(dbBasins.polygons)
            [pSm, dSm] = localSmoothClosedPoly( ...
                double(dbBasins.polygons(kPoly).P_nm(:)), ...
                2 * double(dbBasins.polygons(kPoly).R_nm(:)), 19);
            dSm = min(dSm, 0.98 * pSm);
            plot(axTop, pSm / gridCtx.lamL, dSm ./ pSm, "-", ...
                "Color", [pal.W, 0.55], "LineWidth", 0.50, "HandleVisibility", "off");
        end
    end
    xlabel(axTop, "{Laser-Scaled Period }P" + char(771) + "_{\itL}{ (" + lamUni + "_{\itL} = 785 nm)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    ylabel(axTop, "{Packing Factor }" + char(966), ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    text(axTop, 0.0, 1.022, "(a)", "Units", "normalized", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", ...
        "VerticalAlignment", "bottom", "Interpreter", "tex");
    title(axTop, pSpec.title + " Design Landscape", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    localDrawTopMarkerLegend(fig, [xTopLeft + 0.05, 0.536, wTopMap - 0.10, 0.022], style, pal, true);
    axTop.Position = [xTopLeft, yTopBot, wTopMap, hTopMap];
    if ~isempty(cbTop) && isvalid(cbTop)
        cbTop.Position = [xTopLeft + wTopMap + 0.012, yTopBot, 0.018, hTopMap];
    end
    hold(axTop, "off");

    %% Panel (b) Ranking Table (left) & Panel (c) Spectral Response (right)
    xTable = 0.002;
    wTable = 0.186;   % 0.002 + 0.5*0.186 = 0.095 == xTopLeft (aligns Col 3 left border with Panel a)
    xSpec  = 0.206;
    wSpec  = (xTopLeft + wTopMap) - xSpec;  % Align right edge of (c) with right edge of (a)

    ySpecBot = 0.135 + 0.036 * double(hasAnalyteStrip);
    hSpec    = 0.275;
    gStrip   = 0.008;
    hStrip   = 0.024;
    yStrip   = ySpecBot - gStrip - hStrip;
    yTitleBC = ySpecBot + hSpec + 0.044;

    % Subplot letters (left-aligned) & titles (centered) for (b) and (c)
    annotation(fig, "textbox", [xTable, yTitleBC, 0.032, 0.032], ...
        "String", "(b)", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xTable + 0.026, yTitleBC, wTable - 0.026, 0.032], ...
        "String", "Optima Ranking", ...
        "EdgeColor", "none", "HorizontalAlignment", "center", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    annotation(fig, "textbox", [xSpec - 0.018, yTitleBC, 0.035, 0.032], ...
        "String", "(c)", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xSpec, yTitleBC, wSpec, 0.032], ...
        "String", specTitle + " Optima Spectral Response", ...
        "EdgeColor", "none", "HorizontalAlignment", "center", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    % Left 4-Column Borderless Table: Basin | Rank | Metric | Regret (Cols 3 & 4 colored!)
    axC = axes(fig, "Position", [xTable, ySpecBot, wTable, hSpec]);
    hold(axC, "on");
    set(axC, "YDir", "reverse");
    xlim(axC, [0.5, 4.5]);
    ylim(axC, [0.5, nBasins + 0.5]);

    optLogVals = log10(max(optVals, 1e-12));
    nCmap = size(continuousCmap, 1);
    evalColor = @(lv) continuousCmap(max(1, min(nCmap, ...
        round(1 + min(max((lv - unifiedClim(1)) / max(1e-12, unifiedClim(2) - unifiedClim(1)), 0), 1) * (nCmap - 1)))), :);
    evalLum = @(rgb) ([0.2126, 0.7152, 0.0722] * rgb(:));

    for b = 1:nBasins
        val = optVals(b);
        pct = retVec(b);
        reg = 100 - pct;
        rnk = rankVec(b);
        if ~isfinite(val), continue; end

        % Color Col 3 (Metric) and Col 4 (Regret) using the unified heatmap colormap
        colBg = evalColor(optLogVals(b));
        rectangle(axC, "Position", [2.5, b - 0.5, 2.0, 1.0], ...
            "FaceColor", colBg, "EdgeColor", "none");
        if evalLum(colBg) >= 0.50
            cellTxt = pal.K;
        else
            cellTxt = pal.W;
        end

        if rnk == 1
            rectangle(axC, "Position", [0.52, b - 0.44, 3.96, 0.88], ...
                "EdgeColor", pal.K, "LineWidth", 1.1);
        elseif reg <= 5.0
            rectangle(axC, "Position", [0.52, b - 0.44, 3.96, 0.88], ...
                "EdgeColor", pal.K, "LineStyle", ":", "LineWidth", 1.1);
        end

        valStr = localFormatCellVal(val, pSpec.field);
        rnkStr = sprintf("#%d", rnk);
        if reg < 0.5
            regStr = "0%";
        else
            regStr = sprintf("-%.0f%%", reg);
        end

        if rnk <= 3
            rnkWeight = "bold";
        else
            rnkWeight = "normal";
        end
        if reg < 10.0
            regWeight = "bold";
        else
            regWeight = "normal";
        end

        text(axC, 1, b, "{}" + allBasins(b), "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle");
        text(axC, 2, b, "{}" + rnkStr, "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", rnkWeight, "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle");
        text(axC, 3, b, "{}" + valStr, "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", "normal", "Color", cellTxt, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle");
        text(axC, 4, b, "{}" + regStr, "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", regWeight, "Color", cellTxt, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle");
    end

    % Clean header rule only (no table border lines); baseline-align headers across text & math
    plot(axC, [0.5, 4.5], [0.5, 0.5], "-", "Color", pal.G.G50, "LineWidth", 0.6);
    axC.XTick = [];
    axC.YTick = [];
    axC.XColor = "none";
    axC.YColor = "none";
    axC.Color  = "none";
    axC.Box    = "off";
    axC.TickLength = [0, 0];

    colHeaders = ["Basin", "Rank", pSpec.header, "Regret"];
    for cIdx = 1:4
        text(axC, cIdx, 0.05, colHeaders(cIdx), "FontName", style.fontText, ...
            "FontSize", style.fontSize.annot, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", ...
            "Interpreter", "tex", "Clipping", "off");
    end
    hold(axC, "off");

    % Right 11-Row Spectrogram (Panel c — pure vector 5 cm^-1 flat-colored patch rectangles, zero raster/pattern fills)
    axS = axes(fig, "Position", [xSpec, ySpecBot, wSpec, hSpec]);
    hold(axS, "on");
    set(axS, "YDir", "reverse");
    xlim(axS, [0, 4200]);
    ylim(axS, [0.5, nBasins + 0.5]);
    zLog = log10(max(zSpec, 1e-12));
    xL = shiftGrid(1:end-1);
    xR = min(shiftGrid(2:end) + 0.25, shiftGrid(end));  % Tiny overlap prevents PDF hairline seams
    Xv = [xL; xR; xR; xL];
    for b = 1:nBasins
        rowVals = zLog(b, :);
        if any(isfinite(rowVals))
            cMid = 0.5 * (rowVals(1:end-1) + rowVals(2:end));
            Yv = repmat([b - 0.5; b - 0.5; b + 0.5; b + 0.5], 1, numel(xL));
            patch(axS, Xv, Yv, repmat(cMid, 4, 1), "EdgeColor", "flat", "LineWidth", 0.25, "FaceColor", "flat");
        end
    end
    colormap(axS, continuousCmap);
    clim(axS, unifiedClim);

    wlTicks = 800:50:1150;
    nuTicks = 1e7 * (1/785 - 1./wlTicks);
    xline(axS, 100, ":", "Color", pal.W, "LineWidth", 0.8, "Alpha", 0.75);
    for kNu = 500:500:4000
        xline(axS, kNu, "-", "Color", pal.K, "Alpha", 0.40, "LineWidth", 0.55);
    end
    for kWl = 1:numel(nuTicks)
        xline(axS, nuTicks(kWl), "-", "Color", pal.C.C70, "Alpha", 0.45, "LineWidth", 0.6);
    end

    % Overlay verified adaptive 3D FEM knot positions as subtle grid-like translucent inner ticks along the bottom edge of each band
    if isfield(optima, "Sim") && isstruct(optima.Sim) && isfield(optima.Sim, "lambda") && isfield(optima.Sim, "isVerified")
        oSim = optima.Sim;
        simB = string(oSim.basinTag(:));
        simM = string(oSim.optimizedMetric(:));
        simV = double(oSim.isVerified(:));
        for b = 1:nBasins
            kf = find(simM == string(pSpec.field) & simB == allBasins(b) & simV > 0, 1);
            if isempty(kf), continue; end
            lamF = double(oSim.lambda(kf, :));
            shF  = (1.0 / 785.0 - 1.0 ./ lamF) * 1e7;
            mSt  = isfinite(shF) & shF >= 100.0 & shF <= 4200.0;
            shKnots = shF(mSt);
            yTickBot = b + 0.5;
            yTickTop = yTickBot - 0.28;
            for jn = 1:numel(shKnots)
                if any(isfinite(zSpec(b, :)))
                    vLocal = interp1(shiftGrid, zSpec(b, :), shKnots(jn), "linear", "extrap");
                else
                    vLocal = 10 ^ unifiedClim(1);
                end
                bgRGB = evalColor(log10(max(vLocal, 1e-12)));
                if evalLum(bgRGB) >= 0.50
                    tickCol = [pal.K, 0.38];
                else
                    tickCol = [pal.W, 0.45];
                end
                plot(axS, [shKnots(jn), shKnots(jn)], [yTickBot, yTickTop], "-", ...
                    "Color", tickCol, "LineWidth", 0.45);
            end
        end
    end

    % Spectral resonance tuning markers on spectrograms:
    %   "<" at 0..100 cm^-1 (x=50) = Laser-tuned (785 nm pump channel)
    %   ">" at matched Stokes shift(s) / broadband EE peak = Raman-tuned
    isProxyMetric = ismember(string(pSpec.field), ["Abs_laser", "EF_max_laser", "EE_V_laser", "EE_S_laser"]);
    isBroadMetric = ismember(string(pSpec.field), ["EE_V_broad", "EE_S_broad"]);
    if hasAnalyteStrip && hasRankData && isfield(rankData, "mech")
        for b = 1:nBasins
            zRankIdx = find(rankData.zones == allBasins(b), 1);
            if isempty(zRankIdx), continue; end
            if rankData.mech.isLaserLocked(zRankIdx, metIdx)
                plot(axS, 50, b, "<", "MarkerSize", 5.0, ...
                    "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
            end
            if rankData.mech.isRamanLocked(zRankIdx, metIdx)
                mShifts = rankData.mech.matchedShifts{zRankIdx, metIdx};
                for ks = 1:numel(mShifts)
                    rNu = mShifts(ks);
                    plot(axS, rNu, b, ">", "MarkerSize", 5.0, ...
                        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
                end
            end
        end
    elseif isProxyMetric
        for b = 1:nBasins
            plot(axS, 50, b, "<", "MarkerSize", 5.0, ...
                "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
        end
    elseif isBroadMetric
        stokesMask = (shiftGrid > 600);
        for b = 1:nBasins
            plot(axS, 50, b, "<", "MarkerSize", 5.0, ...
                "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
            if ~ismember(allBasins(b), ["0|1", "1|0"])
                subSpec = zSpec(b, stokesMask);
                subShift = shiftGrid(stokesMask);
                locMax = islocalmax(subSpec, "MinProminence", 0.002 * (max(subSpec) - min(subSpec)));
                if any(locMax)
                    candIdx = find(locMax);
                    [~, bestLocal] = max(subSpec(candIdx));
                    iPk = candIdx(bestLocal);
                    if iPk > 1 && iPk < numel(subShift)
                        plot(axS, subShift(iPk), b, ">", "MarkerSize", 5.0, ...
                            "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
                    end
                end
            end
        end
    end

    axS.YTick     = [];
    axS.YColor    = pal.K;
    axS.XColor    = pal.K;
    axS.Box       = "on";
    axS.LineWidth = style.axisLineWidth;
    axS.TickDir   = "out";
    xticks(axS, 0:500:4000);
    axS.FontName   = style.fontText;
    axS.FontSize   = style.fontSize.tick;
    axS.FontWeight = "normal";
    if hasAnalyteStrip
        set(axS, "XTickLabel", []);
    else
        xticklabels(axS, arrayfun(@(v) "{}" + string(v), 0:500:4000));
        xlabel(axS, "{Raman Shift }" + delUni + nuUni + tildeUni + "{ (cm^{-1})}", ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    end

    % Color-C top Wavelength (nm) axis above spectrogram (separate from Panel b title!)
    axTopLam = axes(fig, "Position", axS.Position, ...
        "XAxisLocation", "top", "YAxisLocation", "right", ...
        "Color", "none", "YTick", [], "XColor", pal.C.C50, ...
        "YColor", "none", "Box", "off");
    xlim(axTopLam, [0, 4200]);
    xticks(axTopLam, nuTicks);
    xticklabels(axTopLam, arrayfun(@(w) "{}" + string(w), wlTicks));
    axTopLam.FontName   = style.fontText;
    axTopLam.FontSize   = style.fontSize.tick;
    axTopLam.FontWeight = "normal";
    axTopLam.TickDir    = "out";
    xlabel(axTopLam, "{Wavelength }" + lamUni + "_{\itR}{ (nm)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
        "FontWeight", "normal", "Color", pal.C.C50, "Interpreter", "tex");

    % Horizontal bottom colorbars below Panel (c) / analyte strip + bottom-left tuning legend
    yCbBot = 0.058;
    hCbH   = 0.016;
    anCmap = flipud(localBuildSeriesAColormap(pal, 256));
    nAnCmap = size(anCmap, 1);

    if hasAnalyteStrip
        wCbL = 0.310; xCbL = xSpec;
        wCbR = 0.310; xCbR = xSpec + wSpec - wCbR;
    else
        wCbL = 0.360; xCbL = xSpec + 0.5 * (wSpec - 0.360);
    end

    axCbS = axes(fig, "Position", [xCbL, yCbBot, wCbL, hCbH]);
    hold(axCbS, "on");
    nCmapS = size(continuousCmap, 1);
    xEdgesS = linspace(unifiedClim(1), unifiedClim(2), nCmapS + 1);
    for ic = 1:nCmapS
        patch(axCbS, [xEdgesS(ic), xEdgesS(ic+1), xEdgesS(ic+1), xEdgesS(ic)], [0, 0, 1, 1], ...
            continuousCmap(ic, :), "EdgeColor", continuousCmap(ic, :), "LineWidth", 0.25);
    end
    xlim(axCbS, unifiedClim);
    ylim(axCbS, [0, 1]);
    [tickValsS, tickLblsS] = localLogColorbarTicks(unifiedClim(1), unifiedClim(2));
    axCbS.XTick = tickValsS;
    axCbS.XTickLabel = arrayfun(@(s) "{}" + s, tickLblsS);
    axCbS.YTick = [];
    axCbS.TickDir = "in";
    axCbS.FontName = style.fontText;
    axCbS.FontSize = style.fontSize.tick;
    axCbS.FontWeight = "normal";
    axCbS.LineWidth = style.axisLineWidth;
    axCbS.Box = "on";
    axCbS.XColor = pal.K;
    axCbS.YColor = pal.K;
    xlabel(axCbS, specTitle, "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
        "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    hold(axCbS, "off");

    % Bottom-left tuning legend under Panel (b)
    if (hasAnalyteStrip && hasRankData && isfield(rankData, "mech")) || isProxyMetric || isBroadMetric
        axStarLeg = axes(fig, "Position", [xTable, yCbBot - 0.022, wTable, 0.062], "Visible", "off");
        hold(axStarLeg, "on");
        xlim(axStarLeg, [0, 10]);
        ylim(axStarLeg, [0, 1]);
        plot(axStarLeg, 0.65, 0.84, "<", "MarkerSize", 5.0, ...
            "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
        text(axStarLeg, 1.35, 0.84, "{}Laser-tuned (0 cm^{-1})", "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", "normal", "Color", pal.G.G20, ...
            "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
        if ~isProxyMetric
            plot(axStarLeg, 0.65, 0.50, ">", "MarkerSize", 5.0, ...
                "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
            text(axStarLeg, 1.35, 0.50, "{}Raman-tuned", "FontName", style.fontText, ...
                "FontSize", 6.5, "FontWeight", "normal", "Color", pal.G.G20, ...
                "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
            yTickLeg = 0.16;
        else
            yTickLeg = 0.50;
        end
        plot(axStarLeg, [0.65, 0.65], [yTickLeg - 0.10, yTickLeg + 0.10], "-", "Color", [pal.K, 0.42], "LineWidth", 0.60);
        text(axStarLeg, 1.35, yTickLeg, "{}Adaptive FEM knots", "FontName", style.fontText, ...
            "FontSize", 6.5, "FontWeight", "normal", "Color", pal.G.G20, ...
            "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
        hold(axStarLeg, "off");
    end

    % Analyte Raman Reference Strip (log10 scale, Series A Black->Blue->White) + right horizontal colorbar
    if hasAnalyteStrip
        anSpec     = getDefaultAnalyteSpectrum(pSpec.analyteKey);
        anShifts   = double(anSpec.shift_cm(:)');
        anSpecNorm = double(anSpec.intensity(:)') / max(double(anSpec.intensity(:)'));
        shiftFine  = 0:5:4200;
        anFine     = interp1(anShifts, anSpecNorm, shiftFine, "linear", 0);
        anLog      = log10(max(anFine, 1e-4));

        axRef = axes(fig, "Position", [xSpec, yStrip, wSpec, hStrip]);
        hold(axRef, "on");
        xRefL = shiftFine(1:end-1);
        xRefR = min(shiftFine(2:end) + 0.25, shiftFine(end));
        XvRef = [xRefL; xRefR; xRefR; xRefL];
        YvRef = repmat([0; 0; 1; 1], 1, numel(xRefL));
        cRef  = 0.5 * (anLog(1:end-1) + anLog(2:end));
        patch(axRef, XvRef, YvRef, repmat(cRef, 4, 1), "EdgeColor", "flat", "LineWidth", 0.25, "FaceColor", "flat");
        colormap(axRef, anCmap);
        clim(axRef, [-4, 0]);
        xlim(axRef, [0, 4200]);
        ylim(axRef, [0, 1]);
        xline(axRef, 100, ":", "Color", pal.W, "LineWidth", 0.8, "Alpha", 0.75);
        for kNu = 500:500:4000
            xline(axRef, kNu, "-", "Color", pal.G.G80, "Alpha", 0.40, "LineWidth", 0.55);
        end
        for kWl = 1:numel(nuTicks)
            xline(axRef, nuTicks(kWl), "-", "Color", pal.C.C70, "Alpha", 0.55, "LineWidth", 0.6);
        end
        axRef.YTick     = [];
        axRef.YColor    = pal.K;
        axRef.XColor    = pal.K;
        axRef.Box       = "on";
        axRef.LineWidth = style.axisLineWidth;
        axRef.TickDir   = "out";
        xticks(axRef, 0:500:4000);
        xticklabels(axRef, arrayfun(@(v) "{}" + string(v), 0:500:4000));
        axRef.FontName   = style.fontText;
        axRef.FontSize   = style.fontSize.tick;
        axRef.FontWeight = "normal";
        xlabel(axRef, "{Raman Shift }" + delUni + nuUni + tildeUni + "{ (cm^{-1})}", ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");

        axCbRam = axes(fig, "Position", [xCbR, yCbBot, wCbR, hCbH]);
        hold(axCbRam, "on");
        xEdgesR = linspace(-4, 0, nAnCmap + 1);
        for ic = 1:nAnCmap
            patch(axCbRam, [xEdgesR(ic), xEdgesR(ic+1), xEdgesR(ic+1), xEdgesR(ic)], [0, 0, 1, 1], ...
                anCmap(ic, :), "EdgeColor", anCmap(ic, :), "LineWidth", 0.25);
        end
        xlim(axCbRam, [-4, 0]);
        ylim(axCbRam, [0, 1]);
        axCbRam.XTick = [-4, -3, -2, -1, 0];
        axCbRam.XTickLabel = ["10^{-4}", "10^{-3}", "10^{-2}", "10^{-1}", "1"];
        axCbRam.YTick = [];
        axCbRam.TickDir = "in";
        axCbRam.FontName = style.fontText;
        axCbRam.FontSize = style.fontSize.tick;
        axCbRam.FontWeight = "normal";
        axCbRam.LineWidth = style.axisLineWidth;
        axCbRam.Box = "on";
        axCbRam.XColor = pal.K;
        axCbRam.YColor = pal.K;
        xlabel(axCbRam, "{\itI}_{Raman} / {\itI}_{max}", "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
            "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
        hold(axCbRam, "off");
    end

    applyPubStyle(fig, style);

    % Re-enforce explicit positions after applyPubStyle
    axC.XColor = "none"; axC.YColor = "none"; axC.Color = "none"; axC.Box = "off";
    axTopLam.Color = "none"; axTopLam.YColor = "none"; axTopLam.XColor = pal.C.C50; axTopLam.Box = "off";
    axS.Position      = [xSpec, ySpecBot, wSpec, hSpec];
    axTopLam.Position = [xSpec, ySpecBot, wSpec, hSpec];
    axCbS.Position    = [xCbL, yCbBot, wCbL, hCbH];
    if hasAnalyteStrip
        axRef.Position   = [xSpec, yStrip, wSpec, hStrip];
        axCbRam.Position = [xCbR, yCbBot, wCbR, hCbH];
    end

    % Export figure
    figPath = "";
    if options.SaveFig
        figPath = fullfile(thisDir, pSpec.slug + ".fig");
    end
    out = exportPubFigure(fig, options.OutputDir, pSpec.slug, ...
        Resolution=style.dpi, FigFilePath=figPath, ContentType="vector");
    close(fig);
    fprintf("[metric-landscapes] Exported %s -> %s\n", pSpec.field, out.png);
end

%% ========================================================================
function s = localFormatCellVal(val, fieldName)
    if fieldName == "Abs_laser"
        s = sprintf("%.1f%%", val);
    elseif val >= 1e5
        s = sprintf("%.2e", val);
    elseif val >= 100
        s = sprintf("%.0f", val);
    else
        s = sprintf("%.1f", val);
    end
end

function [xSm, ySm] = localSmoothClosedPoly(x, y, win)
%localSmoothClosedPoly Circularly smooth a closed polygon to remove pixel-staircase jaggies.
    n = numel(x);
    if n < 5
        xSm = x; ySm = y; return;
    end
    % Drop duplicate closing vertex before circular padding
    if x(1) == x(end) && y(1) == y(end)
        x = x(1:end-1);
        y = y(1:end-1);
        n = numel(x);
    end
    pad = min(win, n - 1);
    xPad = [x(end-pad+1:end); x; x(1:pad)];
    yPad = [y(end-pad+1:end); y; y(1:pad)];
    xSm = smoothdata(xPad, "gaussian", win);
    ySm = smoothdata(yPad, "gaussian", win);
    xSm = xSm(pad+1:pad+n);
    ySm = ySm(pad+1:pad+n);
    xSm(end+1) = xSm(1);
    ySm(end+1) = ySm(1);
end

function [ticks, labels] = localLogColorbarTicks(cMin, cMax)
%localLogColorbarTicks Delegate to shared <=6 clean interior tick helper (STYLE.md §4.5).
    [ticks, labels] = getLogColorbarTicks(cMin, cMax);
end

function lbl = localFormatCbarBound(val)
%localFormatCbarBound Format an exact colorbar min/max bound cleanly.
    logV = log10(val);
    if abs(logV - round(logV)) < 1e-6
        k = round(logV);
        if k == 0
            lbl = "1";
        else
            lbl = sprintf("10^{%d}", k);
        end
    elseif val >= 1e4
        e = floor(logV);
        m = val / (10^e);
        if m >= 9.95
            lbl = sprintf("10^{%d}", e + 1);
        elseif abs(m - 1.0) < 0.05
            lbl = sprintf("10^{%d}", e);
        else
            lbl = sprintf("%.1f\\times10^{%d}", m, e);
        end
    elseif val < 1
        lbl = string(sprintf("%.2g", val));
    elseif val < 100
        lbl = string(sprintf("%.1f", val));
    else
        lbl = string(sprintf("%.0f", val));
    end
end

function localDrawConstDlamAndRayleigh(ax, uVec, lamL, showRightDlam, showBottomDlam, showRaLabel, raY, pal)
%localDrawConstDlamAndRayleigh Draw vertical RA_L = 2/sqrt(3) line and constant D/lambda_L curves.
    uRA1 = 2 / sqrt(3);
    xline(ax, uRA1, "--", "Color", [pal.D.D70, 0.75], "LineWidth", 0.50, "HandleVisibility", "off");
    if showRaLabel
        text(ax, uRA1 + 0.012, 0.125, "{RA_L}", ...
            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
            "Color", pal.D.D70, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", ...
            "Clipping", "on", "Interpreter", "tex");
    end
    for dLam = [0.25, 0.50, 0.75, 1.00, 1.25, 1.50]
        fCurve = dLam ./ uVec;
        ok = (fCurve >= 0.10) & (fCurve <= 0.98) & (uVec >= 0.70) & (uVec <= 1.80);
        if ~any(ok), continue; end
        plot(ax, uVec(ok), fCurve(ok), "-", "Color", [pal.W, 0.25], "LineWidth", 0.50, "HandleVisibility", "off");
        idxLast = find(ok, 1, "last");
        if showRightDlam
            xPos = uVec(idxLast) - 0.014;
            yPos = fCurve(idxLast) + 0.012;
            if abs(dLam - 0.25) < 1e-6
                hEq = text(ax, xPos, yPos, " = 0.25", ...
                    "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
                    "Color", pal.W, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                    "Interpreter", "none");
                extEq = hEq.Extent;
                hSub = text(ax, extEq(1) + 0.002, yPos - 0.004, "L", ...
                    "FontName", "Fira Sans", "FontSize", 5.0, "FontWeight", "normal", ...
                    "Color", pal.W, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                    "Interpreter", "none");
                extSub = hSub.Extent;
                hPre = text(ax, extSub(1) + 0.002, yPos, "D" + char(771), ...
                    "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
                    "Color", pal.W, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                    "Interpreter", "none");
                setTextAlpha(hEq,  0.50);
                setTextAlpha(hSub, 0.50);
                setTextAlpha(hPre, 0.50);
            else
                hLbl = text(ax, xPos, yPos, sprintf("%.3g", dLam), ...
                    "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
                    "Color", pal.W, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                    "Interpreter", "none");
                setTextAlpha(hLbl, 0.50);
            end
        end
    end
end

function localDrawTopMarkerLegend(fig, pos, style, pal, showCircle)
%localDrawTopMarkerLegend Render compact horizontal optima legend in top margin.
    axL = axes(fig, "Position", pos, "Visible", "off");
    hold(axL, "on");
    xlim(axL, [0, 10]);
    ylim(axL, [0, 1]);
    if showCircle
        plot(axL, 2.50, 0.50, "^", "MarkerSize", 5.4, "LineWidth", 0.90, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
        text(axL, 2.66, 0.50, "{}= #1 Global opt.", "FontName", style.fontText, "FontSize", style.fontSize.min + 0.3, ...
            "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
        plot(axL, 4.75, 0.50, "v", "MarkerSize", 5.0, "LineWidth", 0.85, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
        text(axL, 4.91, 0.50, "{}= " + char(8804) + "5% tie", "FontName", style.fontText, "FontSize", style.fontSize.min + 0.3, ...
            "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
        plot(axL, 6.40, 0.50, "o", "MarkerSize", 4.0, "LineWidth", 0.80, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
        text(axL, 6.56, 0.50, "{}= Basin opt.", "FontName", style.fontText, "FontSize", style.fontSize.min + 0.3, ...
            "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    else
        plot(axL, 3.30, 0.50, "^", "MarkerSize", 5.2, "LineWidth", 0.88, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
        text(axL, 3.46, 0.50, "{}= #1 Global opt.", "FontName", style.fontText, "FontSize", style.fontSize.min + 0.3, ...
            "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
        plot(axL, 5.55, 0.50, "v", "MarkerSize", 4.8, "LineWidth", 0.85, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
        text(axL, 5.71, 0.50, "{}= " + char(8804) + "5% tie", "FontName", style.fontText, "FontSize", style.fontSize.min + 0.3, ...
            "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    end
    hold(axL, "off");
end

function localOverlayOptima(ax, optima, metricField, uGrid, fGrid, lamL, Zgrid, cMin, cMax, cmap, style, pal, compactTags, showLabels, rankData, metIdx, onlyTopAndTies)
%localOverlayOptima Plot optima markers ("^" for #1, "v" for <=5% ties, "o" otherwise) in (P/lamL, f=D/P).
    if nargin < 13, compactTags = false; end
    if nargin < 14, showLabels = true; end
    if nargin < 15, rankData = []; end
    if nargin < 16, metIdx = []; end
    if nargin < 17, onlyTopAndTies = false; end
    hasRankInfo = isstruct(rankData) && ~isempty(metIdx);
    if ~isstruct(optima) || ~isfield(optima, "optimizedMetric")
        return;
    end
    idx = (string(optima.optimizedMetric(:)) == string(metricField));
    if ~any(idx)
        return;
    end

    tags = string(optima.basinTag(idx));
    us   = double(optima.period(idx)) / lamL;
    fs   = (2 * double(optima.radius(idx))) ./ double(optima.period(idx));

    [Ug, Fg] = ndgrid(uGrid, fGrid);
    Znorm = (Zgrid.' - cMin) / max(1e-12, cMax - cMin);
    Fnorm = griddedInterpolant(Ug, Fg, Znorm, "nearest", "nearest");
    nMap  = size(cmap, 1);

    if compactTags
        tagFs = style.fontSize.min;
    else
        tagFs = 6.5;
    end

    for k = 1:numel(tags)
        uk = us(k);
        fk = fs(k);
        tagStr = char(tags(k));
        if ~isfinite(uk) || ~isfinite(fk)
            continue;
        end

        fgClr = pal.W; haloClr = pal.K;

        mShape = "o"; mSz = 4.2; mLW = 0.85; isSpecial = false;
        if hasRankInfo
            zR = find(rankData.zones == string(tagStr), 1);
            if ~isempty(zR)
                if rankData.selfRank(zR, metIdx) == 1
                    mShape = "^"; mSz = 6.0; mLW = 1.00; isSpecial = true;
                elseif abs(rankData.selfRegPct(zR, metIdx)) <= 5.0
                    mShape = "v"; mSz = 5.4; mLW = 0.95; isSpecial = true;
                end
            end
        end
        if onlyTopAndTies && ~isSpecial
            continue;
        end
        if ~compactTags && isSpecial
            mSz = mSz + 0.6;
        end
        scatter(ax, uk, fk, mSz^2, "Marker", mShape, "LineWidth", mLW + 1.1, ...
            "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "MarkerFaceColor", "none", ...
            "Clipping", "off", "HandleVisibility", "off");
        scatter(ax, uk, fk, mSz^2, "Marker", mShape, "LineWidth", mLW, ...
            "MarkerEdgeColor", fgClr, "MarkerEdgeAlpha", 0.75, "MarkerFaceColor", "none", ...
            "Clipping", "off", "HandleVisibility", "off");

        if ~showLabels
            continue;
        end

        ukTxt = uk - 0.014;
        fkTxt = fk - 0.014;
        txtColor = pal.W; txtHalo = haloClr;

        % Isotropic 8-point ring halo in true point units (0.50 pt radius)
        oldUnits = ax.Units;
        ax.Units = "points";
        axPosPts = ax.Position;
        ax.Units = oldUnits;
        rPts = 0.50;
        duPerPt = diff(xlim(ax)) / max(1, axPosPts(3));
        dfPerPt = diff(ylim(ax)) / max(1, axPosPts(4));
        thetas = (0:7) * (pi / 4);
        for th = thetas
            hHalo = text(ax, ukTxt + rPts * cos(th) * duPerPt, fkTxt + rPts * sin(th) * dfPerPt, tagStr, ...
                "FontName", style.fontText, "FontSize", tagFs, ...
                "FontWeight", "normal", "Color", txtHalo, ...
                "HorizontalAlignment", "right", "VerticalAlignment", "top", ...
                "Interpreter", "none");
            setTextAlpha(hHalo, 0.45);
        end
        hTag = text(ax, ukTxt, fkTxt, tagStr, ...
            "FontName", style.fontText, "FontSize", tagFs, ...
            "FontWeight", "normal", "Color", txtColor, ...
            "HorizontalAlignment", "right", "VerticalAlignment", "top", ...
            "Interpreter", "none");
        setTextAlpha(hTag, 0.75);
    end
end

function cfgOff = localBasinLabelOffset(tagStr)
%localBasinLabelOffset Fixed-distance directional label placement in (P/lamL, f=D/P).
    switch string(tagStr)
        case "0|1",  dirStr = "s";
        case "1|0",  dirStr = "w";
        case "1|1",  dirStr = "e";
        case "1|2-", dirStr = "sw";
        case "1|2+", dirStr = "nw";
        case "1|3-", dirStr = "se";
        case "1|3+", dirStr = "nw";
        case "2|2",  dirStr = "sw";
        case "2|3",  dirStr = "w";
        case "2|4",  dirStr = "w";
        case "2|5",  dirStr = "w";
        otherwise,   dirStr = "e";
    end

    duCard = 0.025;  dfCard = 0.028;
    duDiag = 0.019;  dfDiag = 0.022;
    switch dirStr
        case "n",  cfgOff = struct("du",  0,       "df",  dfCard, "ha", "center", "va", "bottom");
        case "s",  cfgOff = struct("du",  0,       "df", -dfCard, "ha", "center", "va", "top");
        case "e",  cfgOff = struct("du",  duCard,  "df",  0,      "ha", "left",   "va", "middle");
        case "w",  cfgOff = struct("du", -duCard,  "df",  0,      "ha", "right",  "va", "middle");
        case "ne", cfgOff = struct("du",  duDiag,  "df",  dfDiag, "ha", "left",   "va", "bottom");
        case "nw", cfgOff = struct("du", -duDiag,  "df",  dfDiag, "ha", "right",  "va", "bottom");
        case "se", cfgOff = struct("du",  duDiag,  "df", -dfDiag, "ha", "left",   "va", "top");
        case "sw", cfgOff = struct("du", -duDiag,  "df", -dfDiag, "ha", "right",  "va", "top");
    end
end

function cmapA = localBuildSeriesAColormap(pal, nSteps)
    nodesL = [100, 90, 80, 70, 60, 50, 40, 30, 20, 15, 12, 10, 0];
    nodesRGB = [pal.W; pal.A.A90; pal.A.A80; pal.A.A70; pal.A.A60; pal.A.A50; pal.A.A40; ...
                pal.A.A30; pal.A.A20; pal.A.A15; pal.A.A12; pal.A.A10; pal.K];
    qL = linspace(100, 0, nSteps)';
    cmapA = min(max(interp1(nodesL, nodesRGB, qL, "linear"), 0), 1);
end
