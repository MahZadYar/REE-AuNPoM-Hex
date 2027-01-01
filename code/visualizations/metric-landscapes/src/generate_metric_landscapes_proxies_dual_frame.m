function outPaths = generate_metric_landscapes_proxies_dual_frame(options)
%generate_metric_landscapes_proxies_dual_frame Generate main-manuscript 3x2 dual-frame proxy landscape figure.
%   outPaths = generate_metric_landscapes_proxies_dual_frame() creates:
%     Deliverables/Visualizations/metric-landscapes/out/metric-landscapes-proxies-dual-frame.{pdf,png}
%
%   Layout (ACS 2-column width = 16.2 cm):
%     Col 1 = Absorptance (Abs) | Col 2 = Volumetric Enhancement Efficacy (EE_V)
%     Row 1 (Laser-line, 785 nm):
%       (a) Abs^L (785 nm) + Abs^L optima
%       (b) EE_V^L (785 nm) + EE_V^L optima + watershed basin borders
%     Row 2 (Wavelength-averaged in Static Laser Frame F_L):
%       (c) <Abs>_lambda (%) F_L + bottom-left r_log, rho_S
%       (d) EE_V^{broad} F_L + EE_V^{broad} optima + bottom-left r_log, rho_S
%     Row 3 (Wavelength-averaged in Co-Moving Scattering Frame F_R):
%       (e) <Abs>_lambda (%) F_R + bottom-left r_log, rho_S
%       (f) <EE_V>_lambda F_R + 11 horizontal trajectories from EE_V^{broad} optima + r_log, rho_S
%     Bottom margin:
%       Col 1: Abs (%) horizontal colorbar + optima marker legend
%       Col 2: EE_V horizontal colorbar + horizontal Series-A trajectory colorbar

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.WidthCm (1,1) double {mustBeNonnegative} = 0
        options.HeightCm (1,1) double {mustBePositive} = 17.2
        options.NumContourLevels (1,1) double {mustBePositive, mustBeInteger} = 25
        options.NumComovingSlices (1,1) double {mustBePositive, mustBeInteger} = 48
        options.SaveFig (1,1) logical = false
    end

    %% 1. Paths, Helpers & Database
    thisDir   = string(fileparts(mfilename("fullpath")));
    visRoot   = fileparts(thisDir);
    sharedDir = fullfile(fileparts(visRoot), "_shared");
    addpath(sharedDir);

    rootDir = findWorkspaceRoot(thisDir);
    if strlength(options.DatabaseFile) == 0
        options.DatabaseFile = fullfile(rootDir, "Database", "database.mat");
    end
    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(visRoot, "out");
    end
    if ~isfolder(options.OutputDir)
        mkdir(options.OutputDir);
    end

    style = getPubStyle(WidthPreset="double");
    if options.WidthCm <= 0
        options.WidthCm = style.widthsCm.double;
    end
    pal = style.palette;

    fprintf("[metric-landscapes-proxies-dual-frame] Loading %s...\n", options.DatabaseFile);
    S  = load(options.DatabaseFile, "db");
    db = S.db;

    setupPath = fullfile(rootDir, "Codebase", "ASSTEROID", "setup_project.m");
    if isfile(setupPath)
        run(setupPath);
    else
        addpath(genpath(fullfile(rootDir, "Codebase", "ASSTEROID", "src")));
    end

    pred   = db.Pred;
    rsAllP = double(pred.RamanShift(:)');
    bwIdxP = find((rsAllP >= 100) & (rsAllP <= 4200));
    if numel(bwIdxP) >= 2
        rsBwP = rsAllP(bwIdxP);
        eevBwP = double(SpectralStorage.readColumns(pred.EE_V, bwIdxP));
        pred.EE_V_broad = trapz(rsBwP, eevBwP, 2) ./ (rsBwP(end) - rsBwP(1));
    end
    optima = db.Optima;
    lamL   = 785.0;
    lamMax = 1171.12; % 4200 cm^-1 Stokes shift from 785 nm
    pNm    = double(pred.period(:));
    dNm    = 2 * double(pred.radius(:));
    uPred  = round(pNm / lamL, 9);
    fPred  = round(dNm ./ pNm, 9);
    uPredU = unique(uPred);
    fPredU = unique(fPred);
    [~, iu]  = ismember(uPred, uPredU);
    [~, ifp] = ismember(fPred, fPredU);
    linIdx   = sub2ind([numel(fPredU), numel(uPredU)], ifp, iu);

    uPlot   = linspace(0.70, 1.80, 280);
    phiPlot = linspace(0.10, 0.98, 220);
    [Ug, Phig] = meshgrid(uPlot, phiPlot);
    uTicks   = 0.8:0.2:1.6;
    phiTicks = 0.2:0.2:0.8;

    discreteCmap = getAssteroidColormap(options.NumContourLevels);

    %% 2. Shared Color Limits
    lamUni   = string(char(955));
    delUni   = string(char(916));
    nuUni    = string(char(957));
    phiUni   = string(char(966));
    tildeUni = string(char(771));
    rhoUni   = string(char(961));

    eevFields = ["EE_V_laser", "EE_V_broad", "EE_V_SF6", "EE_V_SO2", "EE_V_CO2", ...
                 "EE_V_C2H2", "EE_V_H2S", "EE_V_CH4", "EE_V_C2H4", "EE_V_NH3", "EE_V_H2O"];
    cLimEEV = [Inf, -Inf];
    for idxP = 1:numel(eevFields)
        pf = eevFields(idxP);
        if isfield(pred, pf) && ~isempty(pred.(pf))
            rv = double(pred.(pf)(:)); rv(rv <= 0) = NaN;
            cLimEEV(1) = min(cLimEEV(1), min(log10(rv), [], "omitnan"));
            cLimEEV(2) = max(cLimEEV(2), max(log10(rv), [], "omitnan"));
        end
    end
    cLimAbs = log10([1, 100]);

    %% 3. Build Landscapes in F_L and F_R
    inBoundsFL = (Ug >= uPredU(1)) & (Ug <= uPredU(end)) & (Phig >= fPredU(1)) & (Phig <= fPredU(end));

    % Row 1: Laser-line Abs^L and EE_V^L
    absLaserLog = localInterpLogField(pred.Abs_laser, linIdx, fPredU, uPredU, Phig, Ug, inBoundsFL, 1.0);
    eevLaserLog = localInterpLogField(pred.EE_V_laser, linIdx, fPredU, uPredU, Phig, Ug, inBoundsFL, 1e-12);

    % Row 2 & Row 3: 48-slice wavelength averages in F_L and F_R
    fprintf("[metric-landscapes-proxies-dual-frame] Computing %d-slice F_L and F_R atlases for Abs and EE_V...\n", ...
        options.NumComovingSlices);
    lamAllPred = double(pred.lambda(:));
    lamTargets = linspace(lamL, max(lamAllPred), options.NumComovingSlices);
    sliceIdxs  = zeros(1, options.NumComovingSlices);
    for k = 1:options.NumComovingSlices
        [~, sliceIdxs(k)] = min(abs(lamAllPred - lamTargets(k)));
    end
    absSlices = double(SpectralStorage.readColumns(pred.Abs, sliceIdxs));
    eevSlices = double(SpectralStorage.readColumns(pred.EE_V, sliceIdxs));

    absAtlasFLLog = localInterpLogField(mean(absSlices, 2, "omitnan"), linIdx, fPredU, uPredU, Phig, Ug, inBoundsFL, 1.0);
    eevBroadFLLog = localInterpLogField(pred.EE_V_broad, linIdx, fPredU, uPredU, Phig, Ug, inBoundsFL, 1e-12);

    absSumFR = zeros(size(Ug)); absCntFR = zeros(size(Ug));
    eevSumFR = zeros(size(Ug)); eevCntFR = zeros(size(Ug));
    for k = 1:options.NumComovingSlices
        lk = lamAllPred(sliceIdxs(k));
        uQ = Ug * (lk / lamL);
        validBase = (uQ >= uPredU(1)) & (uQ <= uPredU(end)) & (Phig >= fPredU(1)) & (Phig <= fPredU(end));

        ZsliceA = NaN(numel(fPredU), numel(uPredU));
        ZsliceA(linIdx) = absSlices(:, k);
        FabsFR = griddedInterpolant({fPredU, uPredU}, ZsliceA, "linear", "none");
        VqA = FabsFR(Phig, uQ);
        mA = validBase & isfinite(VqA);
        absSumFR(mA) = absSumFR(mA) + VqA(mA);
        absCntFR(mA) = absCntFR(mA) + 1;

        ZsliceE = NaN(numel(fPredU), numel(uPredU));
        ZsliceE(linIdx) = eevSlices(:, k);
        FeevFR = griddedInterpolant({fPredU, uPredU}, ZsliceE, "linear", "none");
        VqE = FeevFR(Phig, uQ);
        mE = validBase & isfinite(VqE) & (VqE > 0);
        eevSumFR(mE) = eevSumFR(mE) + VqE(mE);
        eevCntFR(mE) = eevCntFR(mE) + 1;
    end
    hasCovA = absCntFR > 0;
    absAtlasFRLin = NaN(size(Ug));
    absAtlasFRLin(hasCovA) = absSumFR(hasCovA) ./ absCntFR(hasCovA);
    absAtlasFRLog = log10(max(absAtlasFRLin, 1.0));
    absAtlasFRLog(~hasCovA) = NaN;

    hasCovE = eevCntFR > 0;
    eevAtlasFRLin = NaN(size(Ug));
    eevAtlasFRLin(hasCovE) = eevSumFR(hasCovE) ./ eevCntFR(hasCovE);
    eevAtlasFRLog = log10(max(eevAtlasFRLin, 1e-12));
    eevAtlasFRLog(~hasCovE) = NaN;

    cLimEEV(1) = min(cLimEEV(1), min(eevAtlasFRLog(:), [], "omitnan"));
    cLimEEV(2) = max(cLimEEV(2), max(eevAtlasFRLog(:), [], "omitnan"));

    allBasins = ["0|1", "1|0", "1|1", "1|2-", "1|2+", "1|3-", "1|3+", "2|2", "2|3", "2|4", "2|5"];
    sharedTblDir = fullfile(rootDir, "Deliverables", "Tables", "_shared");
    addpath(sharedTblDir);
    rankData = computeOptimaRankingAndRegret(DatabaseFile=options.DatabaseFile);
    metIdxAbsL   = find(arrayfun(@(m) string(m.field) == "Abs_laser",  rankData.metrics), 1);
    metIdxEEVL   = find(arrayfun(@(m) string(m.field) == "EE_V_laser", rankData.metrics), 1);
    metIdxBroad  = find(arrayfun(@(m) string(m.field) == "EE_V_broad", rankData.metrics), 1);

    %% 4. Figure Layout (3x2 Grid, 16.2 cm Width)
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 0.8, options.WidthCm, options.HeightCm]);

    xLeft  = 0.064;
    wMap   = 0.426;
    xRight = 0.544;
    hMap   = 0.232;
    yRow1  = 0.736;
    yRow2  = 0.458;
    yRow3  = 0.180;

    trajCmap = localBuildSeriesAColormap(pal, options.NumContourLevels);

    %% 5. Row 1: Laser-Line Metrics (a) EE_V^L + Basin Borders, (b) Abs^L
    axA = axes(fig, "Position", [xLeft, yRow1, wMap, hMap]);
    hold(axA, "on");
    localPlotMap(axA, uPlot, phiPlot, eevLaserLog, cLimEEV, discreteCmap, options.NumContourLevels, ...
        uTicks, phiTicks, false, true, style, pal);
    localDrawConstDlamAndRayleigh(axA, uPlot, "L", false, pal);
    if isfield(db, "Basins") && isstruct(db.Basins) && isfield(db.Basins, "polygons") && ~isempty(db.Basins.polygons)
        for kPoly = 1:numel(db.Basins.polygons)
            [pSm, dSm] = localSmoothClosedPoly( ...
                double(db.Basins.polygons(kPoly).P_nm(:)), ...
                2 * double(db.Basins.polygons(kPoly).R_nm(:)), 19);
            dSm = min(dSm, 0.98 * pSm);
            plot(axA, pSm / lamL, dSm ./ pSm, "-", ...
                "Color", [pal.W, 0.55], "LineWidth", 0.50, "HandleVisibility", "off");
        end
    end
    localOverlayOptima(axA, optima, "EE_V_laser", lamL, style, pal, rankData, metIdxEEVL);
    text(axA, 0.0, 1.028, "(a)", "Units", "normalized", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", "VerticalAlignment", "bottom");
    title(axA, "EE_{\itV}^{\itL} (785 nm)", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    hold(axA, "off");

    axB = axes(fig, "Position", [xRight, yRow1, wMap, hMap]);
    hold(axB, "on");
    localPlotMap(axB, uPlot, phiPlot, absLaserLog, cLimAbs, discreteCmap, options.NumContourLevels, ...
        uTicks, phiTicks, false, false, style, pal);
    localDrawConstDlamAndRayleigh(axB, uPlot, "L", true, pal);
    localOverlayOptima(axB, optima, "Abs_laser", lamL, style, pal, rankData, metIdxAbsL);
    text(axB, 0.0, 1.028, "(b)", "Units", "normalized", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", "VerticalAlignment", "bottom");
    title(axB, "Abs^{\itL} (785 nm)", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    hold(axB, "off");

    %% 6. Row 2: Wavelength-Averaged in Static Laser Frame F_L
    axC = axes(fig, "Position", [xLeft, yRow2, wMap, hMap]);
    hold(axC, "on");
    localPlotMap(axC, uPlot, phiPlot, eevBroadFLLog, cLimEEV, discreteCmap, options.NumContourLevels, ...
        uTicks, phiTicks, false, true, style, pal);
    localDrawConstDlamAndRayleigh(axC, uPlot, "L", false, pal);
    localOverlayOptima(axC, optima, "EE_V_broad", lamL, style, pal, rankData, metIdxBroad);
    text(axC, 0.74, 0.135, "{}{\itr}_{log} = 0.762, " + rhoUni + "_{\itS} = 0.796", ...
        "FontName", style.fontText, "FontSize", 6.2, "FontWeight", "normal", ...
        "Color", pal.W, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Interpreter", "tex");
    ylabel(axC, "{Packing Factor }" + phiUni, ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    text(axC, 0.0, 1.028, "(c)", "Units", "normalized", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", "VerticalAlignment", "bottom");
    title(axC, "EE_{\itV}^{broad} Static Laser Frame", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    hold(axC, "off");

    axD = axes(fig, "Position", [xRight, yRow2, wMap, hMap]);
    hold(axD, "on");
    localPlotMap(axD, uPlot, phiPlot, absAtlasFLLog, cLimAbs, discreteCmap, options.NumContourLevels, ...
        uTicks, phiTicks, false, false, style, pal);
    localDrawConstDlamAndRayleigh(axD, uPlot, "L", true, pal);
    text(axD, 0.74, 0.135, "{}{\itr}_{log} = 0.607, " + rhoUni + "_{\itS} = 0.609", ...
        "FontName", style.fontText, "FontSize", 6.2, "FontWeight", "normal", ...
        "Color", pal.W, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Interpreter", "tex");
    text(axD, 0.0, 1.028, "(d)", "Units", "normalized", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", "VerticalAlignment", "bottom");
    title(axD, "{<Abs>}_" + lamUni + " (%) Static Laser Frame", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    hold(axD, "off");

    %% 7. Row 3: Wavelength-Averaged in Co-Moving Scattering Frame F_R
    axE = axes(fig, "Position", [xLeft, yRow3, wMap, hMap]);
    hold(axE, "on");
    localPlotMap(axE, uPlot, phiPlot, eevAtlasFRLog, cLimEEV, discreteCmap, options.NumContourLevels, ...
        uTicks, phiTicks, true, true, style, pal);
    localDrawConstDlamAndRayleigh(axE, uPlot, "R", false, pal);
    localOverlayBasinTrajectories(axE, optima, allBasins, "EE_V_broad", lamL, lamMax, trajCmap, style, pal);
    text(axE, 0.74, 0.135, "{}{\itr}_{log} = 0.661, " + rhoUni + "_{\itS} = 0.691", ...
        "FontName", style.fontText, "FontSize", 6.2, "FontWeight", "normal", ...
        "Color", pal.W, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Interpreter", "tex");
    xlabel(axE, "{Scaled Period }P" + tildeUni + "_{\itL,\itR}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    text(axE, 0.0, 1.028, "(e)", "Units", "normalized", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", "VerticalAlignment", "bottom");
    title(axE, "{<EE_{\itV}>}_" + lamUni + " Co-Moving Scattering Frame", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    hold(axE, "off");

    axF = axes(fig, "Position", [xRight, yRow3, wMap, hMap]);
    hold(axF, "on");
    localPlotMap(axF, uPlot, phiPlot, absAtlasFRLog, cLimAbs, discreteCmap, options.NumContourLevels, ...
        uTicks, phiTicks, true, false, style, pal);
    localDrawConstDlamAndRayleigh(axF, uPlot, "R", true, pal);
    text(axF, 0.74, 0.135, "{}{\itr}_{log} = 0.943, " + rhoUni + "_{\itS} = 0.946", ...
        "FontName", style.fontText, "FontSize", 6.2, "FontWeight", "normal", ...
        "Color", pal.W, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Interpreter", "tex");
    xlabel(axF, "{Scaled Period }P" + tildeUni + "_{\itL,\itR}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    text(axF, 0.0, 1.028, "(f)", "Units", "normalized", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", "VerticalAlignment", "bottom");
    title(axF, "{<Abs>}_" + lamUni + " (%) Co-Moving Scattering Frame", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    hold(axF, "off");

    %% 8. Bottom Horizontal Colorbars & Legends
    yCbMetric = 0.092;
    hCbMetric = 0.015;
    axCbEEV = localDrawBottomColorbar(fig, [xLeft,  yCbMetric, wMap, hCbMetric], cLimEEV, discreteCmap, ...
        "EE_{\itV}", style, pal);
    axCbAbs = localDrawBottomColorbar(fig, [xRight, yCbMetric, wMap, hCbMetric], cLimAbs, discreteCmap, ...
        "Abs (%)", style, pal);

    % Bottom-right: Optima marker legend under Col 2
    axLegBot = axes(fig, "Position", [xRight, 0.026, wMap, 0.026], "Visible", "off");
    hold(axLegBot, "on");
    xlim(axLegBot, [0, 10]);
    ylim(axLegBot, [0, 1]);
    plot(axLegBot, 0.45, 0.50, "^", "MarkerSize", 5.2, "LineWidth", 0.90, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
    text(axLegBot, 0.72, 0.50, "{}= #1 Global opt.", "FontName", style.fontText, "FontSize", 6.8, ...
        "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    plot(axLegBot, 4.10, 0.50, "v", "MarkerSize", 4.8, "LineWidth", 0.85, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
    text(axLegBot, 4.37, 0.50, "{}= " + char(8804) + "5% tie", "FontName", style.fontText, "FontSize", 6.8, ...
        "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    plot(axLegBot, 6.80, 0.50, "o", "MarkerSize", 4.0, "LineWidth", 0.80, "MarkerEdgeColor", pal.K, "MarkerFaceColor", "none");
    text(axLegBot, 7.07, 0.50, "{}= Basin opt.", "FontName", style.fontText, "FontSize", 6.8, ...
        "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    hold(axLegBot, "off");

    % Bottom-left: Horizontal Series-A trajectory colorbar under Col 1
    yCbTraj = 0.036;
    hCbTraj = 0.014;
    axCbTraj = axes(fig, "Position", [xLeft, yCbTraj, wMap, hCbTraj]);
    hold(axCbTraj, "on");
    nC = size(trajCmap, 1);
    xEdges = linspace(0, 4200, nC + 1);
    for ic = 1:nC
        patch(axCbTraj, [xEdges(ic), xEdges(ic+1), xEdges(ic+1), xEdges(ic)], [0, 0, 1, 1], ...
            trajCmap(ic, :), "EdgeColor", trajCmap(ic, :), "LineWidth", 0.25);
    end
    xlim(axCbTraj, [0, 4200]);
    ylim(axCbTraj, [0, 1]);
    axCbTraj.YTick = [];
    axCbTraj.XTick = 0:1000:4000;
    axCbTraj.XTickLabel = ["{}0", "{}1k", "{}2k", "{}3k", "{}4k"];
    axCbTraj.XAxisLocation = "bottom";
    axCbTraj.TickDir = "in";
    axCbTraj.FontName = style.fontText;
    axCbTraj.FontSize = 6.5;
    axCbTraj.FontWeight = "normal";
    axCbTraj.LineWidth = style.axisLineWidth;
    axCbTraj.Box = "on";
    axCbTraj.XColor = pal.K;
    axCbTraj.YColor = pal.K;
    xlabel(axCbTraj, "{Trajectory Shift }" + delUni + nuUni + tildeUni + "{ (cm^{-1}) / }" + lamUni + "_{\itR}{ (nm)}", ...
        "FontName", style.fontText, "FontSize", 6.8, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");

    axCbTrajT = axes(fig, "Position", [xLeft, yCbTraj, wMap, hCbTraj], ...
        "Color", "none", "YTick", [], "XAxisLocation", "top", ...
        "YColor", "none", "XColor", pal.A.A40, "Box", "off");
    xlim(axCbTrajT, [0, 4200]);
    lamCbTicks = [785, 850, 950, 1050, 1150];
    nuCbTicks  = 1e7 * (1/lamL - 1 ./ lamCbTicks);
    axCbTrajT.XTick = nuCbTicks;
    axCbTrajT.XTickLabel = arrayfun(@(w) "{}" + string(w), lamCbTicks);
    axCbTrajT.TickDir = "in";
    axCbTrajT.FontName = style.fontText;
    axCbTrajT.FontSize = 6.5;
    axCbTrajT.FontWeight = "normal";
    axCbTrajT.LineWidth = style.axisLineWidth;

    applyPubStyle(fig, style);

    % Re-enforce explicit positions & transparent top rulers after applyPubStyle
    axCbTrajT.Color = "none"; axCbTrajT.YColor = "none"; axCbTrajT.XColor = pal.A.A40; axCbTrajT.Box = "off";
    axA.Position       = [xLeft,  yRow1, wMap, hMap];
    axB.Position       = [xRight, yRow1, wMap, hMap];
    axB.TickLength     = [0, 0];
    axC.Position       = [xLeft,  yRow2, wMap, hMap];
    axD.Position       = [xRight, yRow2, wMap, hMap];
    axD.TickLength     = [0, 0];
    axE.Position       = [xLeft,  yRow3, wMap, hMap];
    axF.Position       = [xRight, yRow3, wMap, hMap];
    axCbEEV.Position   = [xLeft,  yCbMetric, wMap, hCbMetric];
    axCbAbs.Position   = [xRight, yCbMetric, wMap, hCbMetric];
    axCbTraj.Position  = [xLeft,  yCbTraj,   wMap, hCbTraj];
    axCbTrajT.Position = [xLeft,  yCbTraj,   wMap, hCbTraj];
    axCbTraj.FontSize  = 6.5;
    axCbTrajT.FontSize = 6.5;

    figPath = "";
    if options.SaveFig
        figPath = fullfile(thisDir, "metric-landscapes-proxies-dual-frame.fig");
    end
    outPaths = exportPubFigure(fig, options.OutputDir, "metric-landscapes-proxies-dual-frame", ...
        Resolution=style.dpi, FigFilePath=figPath, ContentType="vector");
    close(fig);
    fprintf("[metric-landscapes-proxies-dual-frame] Exported -> %s\n", outPaths.pdf);
    fprintf("[metric-landscapes-proxies-dual-frame] Exported -> %s\n", outPaths.png);
end

%% ========================================================================
function Zlog = localInterpLogField(rawVec, linIdx, fPredU, uPredU, Phig, Ug, inBounds, minFloor)
    rv = double(rawVec(:));
    rv(rv <= 0) = NaN;
    Zfull = NaN(numel(fPredU), numel(uPredU));
    Zfull(linIdx) = log10(max(rv, minFloor));
    Finterp = griddedInterpolant({fPredU, uPredU}, Zfull, "linear", "none");
    Zlog = Finterp(Phig, Ug);
    Zlog(~inBounds) = NaN;
end

function localPlotMap(ax, uPlot, phiPlot, Zlog, cLimVal, cmap, nLevels, uTicks, phiTicks, showX, showY, style, pal)
    nanMask = ~isfinite(Zlog);
    Zclip = min(max(Zlog, cLimVal(1), "includenan"), cLimVal(2), "includenan");
    Zclip(nanMask) = NaN;
    levels = linspace(cLimVal(1), cLimVal(2), nLevels + 1);
    contourf(ax, uPlot, phiPlot, Zclip, levels, "EdgeColor", "flat", "LineWidth", 0.2);
    colormap(ax, cmap);
    clim(ax, cLimVal);

    xlim(ax, [0.70, 1.80]);
    ylim(ax, [0.10, 0.98]);
    xticks(ax, uTicks);
    yticks(ax, phiTicks);
    if ~showX, xticklabels(ax, []); end
    if ~showY, yticklabels(ax, []); end
    grid(ax, "on");
    ax.GridLineStyle = "-";
    ax.GridColor = pal.K;
    ax.GridAlpha = 0.10;
    ax.Layer = "top";
    if showX || showY
        ax.TickLength = style.tickLength;
    else
        ax.TickLength = [0, 0];
    end
end

function axCb = localDrawBottomColorbar(fig, pos, cLim, cmap, titleStr, style, pal)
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
    axCb.TickDir = "in";
    axCb.TickLength = [0.025, 0.025];
    [tickVals, tickLbls] = getLogColorbarTicks(cLim(1), cLim(2));
    xticks(axCb, tickVals);
    xticklabels(axCb, tickLbls);
    axCb.TickLabelInterpreter = "none";
    axCb.FontName = style.fontText;
    axCb.FontSize = style.fontSize.cbarTick;
    axCb.FontWeight = "normal";
    rectangle(axCb, "Position", [cLim(1), 0, cLim(2) - cLim(1), 1], ...
        "EdgeColor", pal.K, "LineWidth", style.axisLineWidth);
    title(axCb, titleStr, "FontName", style.fontText, ...
        "FontSize", style.fontSize.cbarLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
end

function localDrawConstDlamAndRayleigh(ax, uVec, subTag, showDLabels, pal)
    uRA1 = 2 / sqrt(3);
    xline(ax, uRA1, "--", "Color", [pal.D.D70, 0.75], "LineWidth", 0.50, "HandleVisibility", "off");
    text(ax, uRA1 + 0.012, 0.125, "{RA_" + subTag + "}", ...
        "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
        "Color", pal.D.D70, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", ...
        "Clipping", "on", "Interpreter", "tex");

    for dLam = [0.25, 0.50, 0.75, 1.00, 1.25, 1.50]
        fCurve = dLam ./ uVec;
        ok = (fCurve >= 0.10) & (fCurve <= 0.98) & (uVec >= 0.70) & (uVec <= 1.80);
        if ~any(ok), continue; end
        plot(ax, uVec(ok), fCurve(ok), "-", "Color", [pal.W, 0.25], "LineWidth", 0.50, "HandleVisibility", "off");
        if ~showDLabels, continue; end
        idxLast = find(ok, 1, "last");
        xPos = uVec(idxLast) - 0.014;
        yPos = fCurve(idxLast) + 0.012;
        if abs(dLam - 0.25) < 1e-6
            hEq = text(ax, xPos, yPos, " = 0.25", ...
                "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
                "Color", pal.W, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                "Interpreter", "none");
            extEq = hEq.Extent;
            hSub = text(ax, extEq(1) + 0.002, yPos - 0.004, subTag, ...
                "FontName", "Fira Sans", "FontSize", 6.0, "FontWeight", "normal", ...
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

function localOverlayOptima(ax, optima, metricField, lamL, style, pal, rankData, metIdx)
    idx = (string(optima.optimizedMetric(:)) == string(metricField));
    if ~any(idx), return; end
    tags = string(optima.basinTag(idx));
    us   = double(optima.period(idx)) / lamL;
    fs   = (2 * double(optima.radius(idx))) ./ double(optima.period(idx));

    for k = 1:numel(tags)
        uk = us(k); fk = fs(k);
        tagStr = char(tags(k));
        if ~isfinite(uk) || ~isfinite(fk), continue; end
        mShape = "o"; mSz = 4.2; mLW = 0.85;
        zR = find(rankData.zones == string(tagStr), 1);
        if ~isempty(zR)
            if rankData.selfRank(zR, metIdx) == 1
                mShape = "^"; mSz = 6.0; mLW = 1.00;
            elseif abs(rankData.selfRegPct(zR, metIdx)) <= 5.0
                mShape = "v"; mSz = 5.4; mLW = 0.95;
            end
        end
        scatter(ax, uk, fk, mSz^2, "Marker", mShape, "LineWidth", mLW + 1.1, ...
            "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "MarkerFaceColor", "none", ...
            "Clipping", "off", "HandleVisibility", "off");
        scatter(ax, uk, fk, mSz^2, "Marker", mShape, "LineWidth", mLW, ...
            "MarkerEdgeColor", pal.W, "MarkerEdgeAlpha", 0.75, "MarkerFaceColor", "none", ...
            "Clipping", "off", "HandleVisibility", "off");

        ukTxt = uk - 0.014;
        fkTxt = fk - 0.014;
        for dOff = [-0.0028, 0; 0.0028, 0; 0, -0.0024; 0, 0.0024]'
            hH = text(ax, ukTxt + dOff(1), fkTxt + dOff(2), tagStr, ...
                "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "normal", ...
                "Color", pal.K, "HorizontalAlignment", "right", "VerticalAlignment", "top", ...
                "Interpreter", "none");
            setTextAlpha(hH, 0.45);
        end
        hT = text(ax, ukTxt, fkTxt, tagStr, ...
            "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "normal", ...
            "Color", pal.W, "HorizontalAlignment", "right", "VerticalAlignment", "top", ...
            "Interpreter", "none");
        setTextAlpha(hT, 0.75);
    end
end

function cmapA = localBuildSeriesAColormap(pal, nSteps)
    nodesL = [100, 90, 80, 70, 60, 50, 40, 30, 20, 15, 12, 10, 0];
    nodesRGB = [pal.W; pal.A.A90; pal.A.A80; pal.A.A70; pal.A.A60; pal.A.A50; pal.A.A40; ...
                pal.A.A30; pal.A.A20; pal.A.A15; pal.A.A12; pal.A.A10; pal.K];
    qL = linspace(100, 0, nSteps)';
    cmapA = min(max(interp1(nodesL, nodesRGB, qL, "linear"), 0), 1);
end

function localOverlayBasinTrajectories(ax, optima, allBasins, metricField, lamL, lamMax, trajCmap, style, pal)
    xMinVis = 0.70;
    nC      = size(trajCmap, 1);
    nSeg    = 48;

    lblCfg = containers.Map("KeyType", "char", "ValueType", "any");
    lblCfg('0|1')  = struct("dx",  0.015, "dy", -0.032, "ha", "left",  "va", "top");
    lblCfg('1|0')  = struct("dx",  0.032, "dy",  0.000, "ha", "left",  "va", "middle");
    lblCfg('1|1')  = struct("dx",  0.032, "dy",  0.000, "ha", "left",  "va", "middle");
    lblCfg('1|2-') = struct("dx", -0.012, "dy", -0.022, "ha", "right", "va", "top");
    lblCfg('1|2+') = struct("dx",  0.020, "dy",  0.022, "ha", "left",  "va", "bottom");
    lblCfg('1|3-') = struct("dx",  0.028, "dy",  0.005, "ha", "left",  "va", "middle");
    lblCfg('1|3+') = struct("dx",  0.022, "dy",  0.018, "ha", "left",  "va", "bottom");
    lblCfg('2|2')  = struct("dx",  0.025, "dy",  0.000, "ha", "left",  "va", "middle");
    lblCfg('2|3')  = struct("dx",  0.025, "dy",  0.000, "ha", "left",  "va", "middle");
    lblCfg('2|4')  = struct("dx",  0.025, "dy",  0.000, "ha", "left",  "va", "middle");
    lblCfg('2|5')  = struct("dx",  0.025, "dy", -0.012, "ha", "left",  "va", "top");

    for k = 1:numel(allBasins)
        bTag = allBasins(k);
        hit = find(string(optima.basinTag(:)) == bTag & string(optima.optimizedMetric(:)) == metricField, 1);
        if isempty(hit), continue; end
        Pk     = double(optima.period(hit));
        Dk     = 2 * double(optima.radius(hit));
        phik   = Dk / Pk;
        x0     = Pk / lamL;
        x1True = Pk / lamMax;
        x1Vis  = max(xMinVis + 0.006, x1True);

        plot(ax, [x0, x1Vis], [phik, phik], "-", "Color", [pal.K, 0.50], "LineWidth", 1.65, ...
            "Clipping", "off", "HandleVisibility", "off");
        xSeg = linspace(x0, x1Vis, nSeg + 1);
        for isg = 1:nSeg
            xm = 0.5 * (xSeg(isg) + xSeg(isg + 1));
            tVal = min(max((x0 - xm) / max(x0 - x1True, 1e-12), 0), 1);
            cIdx = max(1, min(nC, round(1 + tVal * (nC - 1))));
            plot(ax, xSeg(isg:isg+1), [phik, phik], "-", "Color", [trajCmap(cIdx, :), 0.75], "LineWidth", 1.15, ...
                "Clipping", "off", "HandleVisibility", "off");
        end
        tEnd = min(max((x0 - x1Vis) / max(x0 - x1True, 1e-12), 0), 1);
        cEnd = trajCmap(max(1, min(nC, round(1 + tEnd * (nC - 1)))), :);
        scatter(ax, x1Vis, phik, 4.2^2, "Marker", "<", "LineWidth", 0.75, ...
            "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "MarkerFaceColor", cEnd, "MarkerFaceAlpha", 0.75, ...
            "Clipping", "off", "HandleVisibility", "off");
        scatter(ax, x0, phik, 4.2^2, "Marker", "<", "LineWidth", 0.75, ...
            "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "MarkerFaceColor", pal.W, "MarkerFaceAlpha", 0.75, ...
            "Clipping", "off", "HandleVisibility", "off");

        cfg = lblCfg(char(bTag));
        tx = x0 + cfg.dx;
        ty = phik + cfg.dy;
        for dOff = [-0.0030, 0; 0.0030, 0; 0, -0.0028; 0, 0.0028]'
            hH = text(ax, tx + dOff(1), ty + dOff(2), bTag, ...
                "FontName", style.fontText, "FontSize", 6.0, "FontWeight", "normal", ...
                "Color", pal.K, "HorizontalAlignment", cfg.ha, "VerticalAlignment", cfg.va, ...
                "Clipping", "off", "Interpreter", "none");
            setTextAlpha(hH, 0.45);
        end
        hT = text(ax, tx, ty, bTag, ...
            "FontName", style.fontText, "FontSize", 6.0, "FontWeight", "normal", ...
            "Color", pal.W, "HorizontalAlignment", cfg.ha, "VerticalAlignment", cfg.va, ...
            "Clipping", "off", "Interpreter", "none");
        setTextAlpha(hT, 0.75);
    end
end

function [xSm, ySm] = localSmoothClosedPoly(x, y, win)
    n = numel(x);
    if n < 5, xSm = x; ySm = y; return; end
    if x(1) == x(end) && y(1) == y(end)
        x = x(1:end-1); y = y(1:end-1); n = numel(x);
    end
    pad = min(win, n - 1);
    xPad = [x(end-pad+1:end); x; x(1:pad)];
    yPad = [y(end-pad+1:end); y; y(1:pad)];
    xSm = smoothdata(xPad, "gaussian", win);
    ySm = smoothdata(yPad, "gaussian", win);
    xSm = xSm(pad+1:pad+n); ySm = ySm(pad+1:pad+n);
    xSm(end+1) = xSm(1); ySm(end+1) = ySm(1);
end
