function outPaths = generate_optima_spectra_summary(options)
%generate_optima_spectra_summary Generate main-manuscript optima spectra summary figure.
%   outPaths = generate_optima_spectra_summary() creates:
%     Deliverables/Visualizations/optima-spectra-summary/out/optima-spectra-summary.{pdf,png}
%
%   Layout (ACS 2-column width = 16.2 cm):
%     Panel (a) Left: Borderless 5-column ranking table
%       (Metric | Basin | Rank | Value | Regret) for every #1 and <=5% tie
%       across all 12 scalar metrics, aligned row-for-row with Panel (b).
%     Panel (b) Right: Pure-vector linear-lambda_R EE_V(lambda_R)
%       spectral ribbons for all #1 / <=5% optima (bottom axis: scattering
%       wavelength lambda_R in nm; top Teal axis: Raman shift Delta_nu in cm^-1),
%       paired directly with log-scale analyte I_Raman strips and EE_V colorbar.

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.WidthCm (1,1) double {mustBeNonnegative} = 0
        options.HeightCm (1,1) double {mustBePositive} = 16.85
        options.RegretThresholdPct (1,1) double {mustBeNonnegative} = 5.0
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

    fprintf("[optima-spectra-summary] Loading %s...\n", options.DatabaseFile);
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

    continuousCmap = getAssteroidColormap(256);

    %% 2. Canonical 12-Metric Specification & Unified Color Limits
    lamUni   = string(char(955));
    delUni   = string(char(916));
    nuUni    = string(char(957));
    tildeUni = string(char(771));

    metrics = [ ...
        struct("field", "Abs_laser",  "shortLbl", "Abs^{\itL}",       "analyteKey", "",     "analyteTex", ""), ...
        struct("field", "EE_V_laser", "shortLbl", "EE_{\itV}^{\itL}", "analyteKey", "",     "analyteTex", ""), ...
        struct("field", "EE_V_broad", "shortLbl", "EE_{\itV}^{broad}","analyteKey", "",     "analyteTex", ""), ...
        struct("field", "EE_V_SF6",   "shortLbl", "EE_{\itV}^{SF_6}", "analyteKey", "SF6",  "analyteTex", "{}^{32}SF_6"), ...
        struct("field", "EE_V_SO2",   "shortLbl", "EE_{\itV}^{SO_2}", "analyteKey", "SO2",  "analyteTex", "SO_2"), ...
        struct("field", "EE_V_CO2",   "shortLbl", "EE_{\itV}^{CO_2}", "analyteKey", "CO2",  "analyteTex", "CO_2"), ...
        struct("field", "EE_V_C2H2",  "shortLbl", "EE_{\itV}^{C_2H_2}","analyteKey","C2H2", "analyteTex", "C_2H_2"), ...
        struct("field", "EE_V_H2S",   "shortLbl", "EE_{\itV}^{H_2S}", "analyteKey", "H2S",  "analyteTex", "H_2S"), ...
        struct("field", "EE_V_CH4",   "shortLbl", "EE_{\itV}^{CH_4}", "analyteKey", "CH4",  "analyteTex", "{}^{12}CH_4"), ...
        struct("field", "EE_V_C2H4",  "shortLbl", "EE_{\itV}^{C_2H_4}","analyteKey","C2H4", "analyteTex", "{}^{12}C_2H_4"), ...
        struct("field", "EE_V_NH3",   "shortLbl", "EE_{\itV}^{NH_3}", "analyteKey", "NH3",  "analyteTex", "NH_3"), ...
        struct("field", "EE_V_H2O",   "shortLbl", "EE_{\itV}^{H_2O}", "analyteKey", "H2O",  "analyteTex", "H_2O") ...
    ];

    cLimEEV = [Inf, -Inf];
    for idxP = 1:numel(metrics)
        pf = metrics(idxP).field;
        if pf ~= "Abs_laser" && isfield(pred, pf) && ~isempty(pred.(pf))
            rv = double(pred.(pf)(:)); rv(rv <= 0) = NaN;
            cLimEEV(1) = min(cLimEEV(1), min(log10(rv), [], "omitnan"));
            cLimEEV(2) = max(cLimEEV(2), max(log10(rv), [], "omitnan"));
        end
    end
    cLimAbs = log10([1, 100]);

    %% 3. Evaluate Surrogate Spectra on Linear-Shift Grid (0..4200 cm^-1) at All Refined Optima
    shiftGrid = 0:5:4200;
    lamUm     = (1 ./ (1/0.785 - shiftGrid * 1e-4))';

    optModel = db.Model.Model;
    ri       = resolveRefractiveIndexStruct(db.RI);
    pOptUm   = double(optima.period(:)) * 1e-3;
    rOptUm   = double(optima.radius(:)) * 1e-3;
    fprintf("[optima-spectra-summary] Evaluating surrogate spectra on linear-lambda_R grid at %d optima...\n", numel(pOptUm));
    optSpectraAll = predictSurrogateSpectrum(optModel, pOptUm, rOptUm, lamUm, ri);
    tNames   = string(optModel.targetNames(:)');
    idxAbsT  = find(tNames == "Abs", 1);
    idxEEVT  = find(tNames == "EE_V", 1);

    vE = optSpectraAll(:, :, idxEEVT); vE(vE <= 0) = NaN;
    cLimEEV(1) = min(cLimEEV(1), min(log10(vE(:)), [], "omitnan"));
    cLimEEV(2) = max(cLimEEV(2), max(log10(vE(:)), [], "omitnan"));

    allBasins = ["0|1", "1|0", "1|1", "1|2-", "1|2+", "1|3-", "1|3+", "2|2", "2|3", "2|4", "2|5"];
    sharedTblDir = fullfile(rootDir, "Deliverables", "Tables", "_shared");
    addpath(sharedTblDir);
    rankData = computeOptimaRankingAndRegret(DatabaseFile=options.DatabaseFile);

    %% 4. Gather Top #1 and <=5% Regret Ties per Metric + Build Row Layout
    nM = numel(metrics);
    blocks = repmat(struct(), nM, 1);

    hOptRow    = 1.0;
    hStripRow  = 0.56;
    gapToStrip = 0.08;
    gapMetric  = 0.34;
    yCursor    = 0.5;

    for m = 1:nM
        ms = metrics(m);
        optVals = nan(numel(allBasins), 1);
        hitRows = nan(numel(allBasins), 1);

        anLog = [];
        hasAn = strlength(ms.analyteKey) > 0;
        if hasAn
            anSpec   = getDefaultAnalyteSpectrum(ms.analyteKey);
            anShifts = double(anSpec.shift_cm(:)');
            anInt    = double(anSpec.intensity(:)');
            anNorm   = anInt / max(anInt);
            anFine   = interp1(anShifts, anNorm, shiftGrid, "linear", 0);
            anLog    = log10(max(anFine, 1e-4));
        end

        for b = 1:numel(allBasins)
            hit = find(string(optima.basinTag(:)) == allBasins(b) & string(optima.optimizedMetric(:)) == ms.field, 1);
            if isempty(hit), continue; end
            hitRows(b) = hit;
            zRankIdx = find(rankData.zones == allBasins(b), 1);
            if ~isempty(zRankIdx) && isfinite(rankData.selfMat(zRankIdx, m))
                optVals(b) = rankData.selfMat(zRankIdx, m);
            elseif ms.field == "Abs_laser" && ~isempty(idxAbsT)
                optVals(b) = double(optSpectraAll(hit, 1, idxAbsT));
            else
                optVals(b) = double(optima.metricValue(hit));
            end
        end

        colMax = max(optVals, [], "omitnan");
        regVec = 100 - (100 * optVals / colMax);
        [sortedVals, order] = sort(optVals, "descend", "MissingPlacement", "last");

        selRows = struct("basin", {}, "rank", {}, "val", {}, "reg", {}, "specEEV", {}, "yCenter", {});
        for rnk = 1:numel(order)
            bIdx = order(rnk);
            if ~isfinite(sortedVals(rnk)), continue; end
            reg = regVec(bIdx);
            if rnk == 1 || reg <= options.RegretThresholdPct + 1e-6
                hit = hitRows(bIdx);
                specRow = squeeze(optSpectraAll(hit, :, idxEEVT));
                selRows(end+1) = struct( ... %#ok<AGROW>
                    "basin",   allBasins(bIdx), ...
                    "rank",    rnk, ...
                    "val",     sortedVals(rnk), ...
                    "reg",     reg, ...
                    "specEEV", specRow(:)', ...
                    "yCenter", NaN);
            end
        end

        yBlockTop = yCursor;
        for s = 1:numel(selRows)
            selRows(s).yCenter = yCursor + 0.5 * hOptRow;
            yCursor = yCursor + hOptRow;
        end

        yStripCenter = NaN;
        if hasAn
            yCursor      = yCursor + gapToStrip;
            yStripCenter = yCursor + 0.5 * hStripRow;
            yCursor      = yCursor + hStripRow;
        end
        yBlockBot = yCursor;

        blocks(m).spec         = ms;
        blocks(m).rows         = selRows;
        blocks(m).hasAn        = hasAn;
        blocks(m).anLog        = anLog;
        blocks(m).yBlockTop    = yBlockTop;
        blocks(m).yBlockBot    = yBlockBot;
        blocks(m).yOptCenter   = 0.5 * (yBlockTop + selRows(end).yCenter + 0.5 * hOptRow);
        blocks(m).yStripCenter = yStripCenter;

        if m < nM
            yCursor = yCursor + gapMetric;
        end
    end
    yTotalMax = yCursor;

    %% 4b. Load Adaptive 3D FEM Verification Knots for ALL Displayed Rows (from db.Optima.Sim)
    femOverlays = struct("field", {}, "basin", {}, "shiftCm1", {}, "eev", {});
    if isfield(optima, "Sim") && isstruct(optima.Sim) && isfield(optima.Sim, "lambda") && isfield(optima.Sim, "EE_V")
        oSim = optima.Sim;
        simB = string(oSim.basinTag(:));
        simM = string(oSim.optimizedMetric(:));
        simV = double(oSim.isVerified(:));
        for kf = 1:numel(simB)
            if simV(kf) <= 0, continue; end
            lamF = double(oSim.lambda(kf, :));
            vF   = double(oSim.EE_V(kf, :));
            shF  = (1.0 / lamL - 1.0 ./ lamF) * 1e7;
            mSt  = isfinite(shF) & isfinite(vF) & shF >= 100.0 & shF <= 4200.0 & vF > 0;
            if ~any(mSt), continue; end
            femOverlays(end+1) = struct( ... %#ok<AGROW>
                "field",    simM(kf), ...
                "basin",    simB(kf), ...
                "shiftCm1", shF(mSt), ...
                "eev",      vF(mSt));
        end
        fprintf("[optima-spectra-summary] Loaded %d verified FEM knot rows from db.Optima.Sim.\n", numel(femOverlays));
    end

    %% 5. Create Figure (16.2 cm Width)
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 0.8, options.WidthCm, options.HeightCm]);

    xTable   = 0.012;
    wTable   = 0.270;
    xSpec    = 0.298;
    wSpec    = 0.982 - xSpec;
    ySpecBot = 0.172;
    hSpec    = 0.682;
    yTitleAB = ySpecBot + hSpec + 0.068;

    annotation(fig, "textbox", [xTable, yTitleAB, 0.032, 0.036], ...
        "String", "(a)", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xTable + 0.030, yTitleAB, wTable - 0.030, 0.036], ...
        "String", "Optimal Basins & Regrets", ...
        "EdgeColor", "none", "HorizontalAlignment", "center", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    annotation(fig, "textbox", [xSpec - 0.016, yTitleAB, 0.035, 0.036], ...
        "String", "(b)", "EdgeColor", "none", "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    annotation(fig, "textbox", [xSpec, yTitleAB, wSpec, 0.036], ...
        "String", "EE_{\itV}(" + lamUni + "_{\itR}) & Analyte Raman Spectra", ...
        "EdgeColor", "none", "HorizontalAlignment", "center", "VerticalAlignment", "middle", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    %% 6. Panel (a) 5-Column Ranking Table
    colEdges   = [0.00, 1.10, 1.78, 2.36, 3.30, 4.20];
    colCenters = 0.5 * (colEdges(1:end-1) + colEdges(2:end));

    axA = axes(fig, "Position", [xTable, ySpecBot, wTable, hSpec]);
    hold(axA, "on");
    set(axA, "YDir", "reverse");
    xlim(axA, [0, 4.20]);
    ylim(axA, [0.5, yTotalMax]);

    nCmap = size(continuousCmap, 1);
    evalColorClim = @(lv, cl) continuousCmap(max(1, min(nCmap, ...
        round(1 + min(max((lv - cl(1)) / max(1e-12, cl(2) - cl(1)), 0), 1) * (nCmap - 1)))), :);
    evalLum = @(rgb) ([0.2126, 0.7152, 0.0722] * rgb(:));

    for m = 1:nM
        blk = blocks(m);
        isAbs = (blk.spec.field == "Abs_laser");
        if isAbs
            rowClim = cLimAbs;
        else
            rowClim = cLimEEV;
        end

        text(axA, colCenters(1), blk.yOptCenter, blk.spec.shortLbl, ...
            "FontName", style.fontText, "FontSize", 6.8, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

        for s = 1:numel(blk.rows)
            r = blk.rows(s);
            yc = r.yCenter;
            lv = log10(max(r.val, 1e-12));
            colBg = evalColorClim(lv, rowClim);

            rectangle(axA, "Position", [colEdges(4), yc - 0.5 * hOptRow, colEdges(6) - colEdges(4), hOptRow], ...
                "FaceColor", colBg, "EdgeColor", "none");
            if evalLum(colBg) >= 0.50
                cellTxt = pal.K;
            else
                cellTxt = pal.W;
            end

            valStr = localFormatCellVal(r.val, blk.spec.field);
            rnkStr = sprintf("#%d", r.rank);
            if r.reg < 0.5
                regStr = "0%";
            else
                regStr = sprintf("-%.0f%%", r.reg);
            end
            rnkW = ternary(r.rank <= 3, "bold", "normal");
            regW = ternary(r.reg < 10.0, "bold", "normal");

            text(axA, colCenters(2), yc, "{}" + r.basin, "FontName", style.fontText, ...
                "FontSize", 6.6, "FontWeight", "bold", "Color", pal.K, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle");
            text(axA, colCenters(3), yc, "{}" + rnkStr, "FontName", style.fontText, ...
                "FontSize", 6.6, "FontWeight", rnkW, "Color", pal.K, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle");
            text(axA, colCenters(4), yc, "{}" + valStr, "FontName", style.fontText, ...
                "FontSize", 6.6, "FontWeight", "normal", "Color", cellTxt, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle");
            text(axA, colCenters(5), yc, "{}" + regStr, "FontName", style.fontText, ...
                "FontSize", 6.6, "FontWeight", regW, "Color", cellTxt, ...
                "HorizontalAlignment", "center", "VerticalAlignment", "middle");
        end

        if m < nM
            yMidGap = 0.5 * (blk.yBlockBot + blocks(m+1).yBlockTop);
            plot(axA, [0, 4.20], [yMidGap, yMidGap], "-", "Color", pal.G.G90, "LineWidth", 0.45);
        end
    end

    plot(axA, [0, 4.20], [0.5, 0.5], "-", "Color", pal.G.G50, "LineWidth", 0.6);
    colHeaders = ["Metric", "Basin", "Rank", "Value", "Regret"];
    yHead = 0.5 - 0.015 * (yTotalMax - 0.5) / hSpec;
    for cIdx = 1:5
        text(axA, colCenters(cIdx), yHead, colHeaders(cIdx), "FontName", style.fontText, ...
            "FontSize", style.fontSize.annot, "FontWeight", "bold", "Color", pal.K, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", ...
            "Interpreter", "tex", "Clipping", "off");
    end
    axA.XTick = []; axA.YTick = [];
    axA.XColor = "none"; axA.YColor = "none";
    axA.Color = "none"; axA.Box = "off";
    axA.TickLength = [0, 0];
    hold(axA, "off");

    %% 7. Panel (b) Pure-Vector Linear-Shift Spectral Ribbons + Top Wavelength Axis
    axB = axes(fig, "Position", [xSpec, ySpecBot, wSpec, hSpec]);
    hold(axB, "on");
    set(axB, "YDir", "reverse");
    xlim(axB, [0, 4200]);
    ylim(axB, [0.5, yTotalMax]);

    xL = shiftGrid(1:end-1);
    xR = min(shiftGrid(2:end) + 0.25, shiftGrid(end));
    Xv = [xL; xR; xR; xL];

    wlTicks = 800:50:1150;
    nuTicks = 1e7 * (1/lamL - 1 ./ wlTicks);

    anCmap = flipud(localBuildSeriesAColormap(pal, 256)); % Black (10^-4) -> Series A -> White (10^0)
    nAnCmap = size(anCmap, 1);

    for m = 1:nM
        blk = blocks(m);
        for s = 1:numel(blk.rows)
            r = blk.rows(s);
            yc = r.yCenter;
            zRow = log10(max(r.specEEV, 1e-12));
            cMid = 0.5 * (zRow(1:end-1) + zRow(2:end));
            Yv = repmat([yc - 0.5 * hOptRow; yc - 0.5 * hOptRow; yc + 0.5 * hOptRow; yc + 0.5 * hOptRow], 1, numel(xL));
            patch(axB, Xv, Yv, repmat(cMid, 4, 1), "EdgeColor", "flat", "LineWidth", 0.25, "FaceColor", "flat");
        end
        if numel(blk.rows) > 1
            for s = 1:numel(blk.rows)-1
                ySep = blk.rows(s).yCenter + 0.5 * hOptRow;
                plot(axB, [0, 4200], [ySep, ySep], "-", "Color", [pal.W, 0.55], "LineWidth", 0.35);
            end
        end

        if blk.hasAn
            ys = blk.yStripCenter;
            cAn = 0.5 * (blk.anLog(1:end-1) + blk.anLog(2:end));
            idxAn = max(1, min(nAnCmap, round(1 + ((cAn - (-4)) / 4.0) * (nAnCmap - 1))));
            cAnRGB = reshape(anCmap(idxAn, :), 1, numel(xL), 3);
            YvAn = repmat([ys - 0.5 * hStripRow; ys - 0.5 * hStripRow; ys + 0.5 * hStripRow; ys + 0.5 * hStripRow], 1, numel(xL));
            patch(axB, Xv, YvAn, repmat(cAnRGB, 4, 1, 1), "EdgeColor", "flat", "LineWidth", 0.25, "FaceColor", "flat");
        end

        yTopBlk = blk.yBlockTop;
        yBotBlk = blk.yBlockBot;
        plot(axB, [100, 100], [yTopBlk, yBotBlk], ":", "Color", [pal.W, 0.75], "LineWidth", 0.7);
        for kNu = 500:500:4000
            plot(axB, [kNu, kNu], [yTopBlk, yBotBlk], "-", "Color", [pal.K, 0.38], "LineWidth", 0.5);
        end
        for kWl = 1:numel(nuTicks)
            plot(axB, [nuTicks(kWl), nuTicks(kWl)], [yTopBlk, yBotBlk], "-", "Color", [pal.C.C70, 0.45], "LineWidth", 0.5);
        end

        rectangle(axB, "Position", [0, yTopBlk, 4200, yBotBlk - yTopBlk], ...
            "EdgeColor", pal.G.G50, "FaceColor", "none", "LineWidth", 0.45);

        % Overlay verified adaptive 3D FEM knot positions as subtle grid-like translucent inner ticks along the bottom edge
        for s = 1:numel(blk.rows)
            r = blk.rows(s);
            for kf = 1:numel(femOverlays)
                fo = femOverlays(kf);
                if fo.field == blk.spec.field && fo.basin == r.basin
                    yTickBot = r.yCenter + 0.5 * hOptRow;
                    yTickTop = yTickBot - 0.28 * hOptRow;
                    for jn = 1:numel(fo.shiftCm1)
                        bgRGB = evalColorClim(log10(max(fo.eev(jn), 1e-12)), cLimEEV);
                        tickCol = ternary(evalLum(bgRGB) >= 0.50, [pal.K, 0.38], [pal.W, 0.45]);
                        plot(axB, [fo.shiftCm1(jn), fo.shiftCm1(jn)], [yTickBot, yTickTop], "-", ...
                            "Color", tickCol, "LineWidth", 0.45);
                    end
                end
            end
        end

        if isfield(rankData, "mech")
            for s = 1:numel(blk.rows)
                r = blk.rows(s);
                zR = find(rankData.zones == r.basin, 1);
                if isempty(zR), continue; end
                yc = r.yCenter;
                if rankData.mech.isLaserLocked(zR, m)
                    plot(axB, 50, yc, "<", "MarkerSize", 4.6, ...
                        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
                end
                if rankData.mech.isRamanLocked(zR, m)
                    mShifts = rankData.mech.matchedShifts{zR, m};
                    for ks = 1:numel(mShifts)
                        plot(axB, mShifts(ks), yc, ">", "MarkerSize", 4.6, ...
                            "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
                    end
                end
            end
        end
    end

    colormap(axB, continuousCmap);
    clim(axB, cLimEEV);
    axB.YTick      = [];
    axB.YColor     = pal.K;
    axB.XColor     = pal.K;
    axB.Box        = "on";
    axB.LineWidth  = style.axisLineWidth;
    axB.TickDir    = "out";
    xticks(axB, 0:500:4000);
    xticklabels(axB, arrayfun(@(v) "{}" + string(v), 0:500:4000));
    axB.FontName   = style.fontText;
    axB.FontSize   = style.fontSize.tick;
    axB.FontWeight = "normal";
    xlabel(axB, "{Raman Shift }" + delUni + nuUni + tildeUni + "{ (cm^{-1})}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");

    axTopNu = axes(fig, "Position", axB.Position, ...
        "XAxisLocation", "top", "YAxisLocation", "right", ...
        "Color", "none", "YTick", [], "XColor", pal.C.C50, ...
        "YColor", "none", "Box", "off");
    xlim(axTopNu, [0, 4200]);
    xticks(axTopNu, nuTicks);
    xticklabels(axTopNu, arrayfun(@(w) "{}" + string(w), wlTicks));
    axTopNu.FontName   = style.fontText;
    axTopNu.FontSize   = style.fontSize.tick;
    axTopNu.FontWeight = "normal";
    axTopNu.TickDir    = "out";
    xlabel(axTopNu, "{Wavelength }" + lamUni + "_{\itR}{ (nm)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
        "FontWeight", "normal", "Color", pal.C.C50, "Interpreter", "tex");

    %% 8. Horizontal Colorbars Below Panel (b): EE_V (left) & I_Raman (right) + Legend
    yCbBot = 0.068;
    hCbH   = 0.018;
    wCbL   = 0.315;
    xCbL   = xSpec;
    wCbR   = 0.315;
    xCbR   = xSpec + wSpec - wCbR;

    % Left horizontal colorbar: EE_V
    axCbEEV = axes(fig, "Position", [xCbL, yCbBot, wCbL, hCbH]);
    hold(axCbEEV, "on");
    nCmapS = size(continuousCmap, 1);
    xEdgesS = linspace(cLimEEV(1), cLimEEV(2), nCmapS + 1);
    for ic = 1:nCmapS
        patch(axCbEEV, [xEdgesS(ic), xEdgesS(ic+1), xEdgesS(ic+1), xEdgesS(ic)], [0, 0, 1, 1], ...
            continuousCmap(ic, :), "EdgeColor", continuousCmap(ic, :), "LineWidth", 0.25);
    end
    xlim(axCbEEV, cLimEEV);
    ylim(axCbEEV, [0, 1]);
    [tickValsS, tickLblsS] = getLogColorbarTicks(cLimEEV(1), cLimEEV(2));
    axCbEEV.XTick = tickValsS;
    axCbEEV.XTickLabel = arrayfun(@(s) "{}" + s, tickLblsS);
    axCbEEV.YTick = [];
    axCbEEV.TickDir = "in";
    axCbEEV.FontName = style.fontText;
    axCbEEV.FontSize = style.fontSize.tick;
    axCbEEV.FontWeight = "normal";
    axCbEEV.LineWidth = style.axisLineWidth;
    axCbEEV.Box = "on";
    axCbEEV.XColor = pal.K;
    axCbEEV.YColor = pal.K;
    xlabel(axCbEEV, "EE_{\itV}(\lambda_{\itR})", "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
        "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
    hold(axCbEEV, "off");

    % Right horizontal colorbar: I_Raman (Black -> Series A -> White)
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

    % Bottom-left legend strip under Panel (a)
    axLegBot = axes(fig, "Position", [xTable, yCbBot - 0.024, wTable, 0.068], "Visible", "off");
    hold(axLegBot, "on");
    xlim(axLegBot, [0, 10]);
    ylim(axLegBot, [0, 1]);
    plot(axLegBot, 0.5, 0.84, "<", "MarkerSize", 4.8, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
    text(axLegBot, 1.1, 0.84, "{}Laser-tuned (785 nm)", "FontName", style.fontText, ...
        "FontSize", 6.8, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    plot(axLegBot, 0.5, 0.50, ">", "MarkerSize", 4.8, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "LineWidth", 0.85);
    text(axLegBot, 1.1, 0.50, "{}Raman-tuned (band-matched)", "FontName", style.fontText, ...
        "FontSize", 6.8, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    plot(axLegBot, [0.5, 0.5], [0.06, 0.27], "-", "Color", [pal.K, 0.42], "LineWidth", 0.60);
    text(axLegBot, 1.1, 0.16, "{}Adaptive 3D FEM knots (inner ticks)", "FontName", style.fontText, ...
        "FontSize", 6.8, "FontWeight", "normal", "Color", pal.G.G20, ...
        "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    hold(axLegBot, "off");

    applyPubStyle(fig, style);

    % Re-enforce explicit geometry & secondary ruler styling after applyPubStyle
    axA.XColor = "none"; axA.YColor = "none"; axA.Color = "none"; axA.Box = "off";
    axTopNu.Color = "none"; axTopNu.YColor = "none"; axTopNu.XColor = pal.C.C50; axTopNu.Box = "off";
    axA.Position     = [xTable, ySpecBot, wTable, hSpec];
    axB.Position     = [xSpec,  ySpecBot, wSpec,  hSpec];
    axTopNu.Position = [xSpec,  ySpecBot, wSpec,  hSpec];
    axCbEEV.Position = [xCbL,   yCbBot,   wCbL,   hCbH];
    axCbRam.Position = [xCbR,   yCbBot,   wCbR,   hCbH];

    figPath = "";
    if options.SaveFig
        figPath = fullfile(thisDir, "optima-spectra-summary.fig");
    end
    outPaths = exportPubFigure(fig, options.OutputDir, "optima-spectra-summary", ...
        Resolution=style.dpi, FigFilePath=figPath, ContentType="vector");
    close(fig);
    fprintf("[optima-spectra-summary] Exported -> %s\n", outPaths.pdf);
    fprintf("[optima-spectra-summary] Exported -> %s\n", outPaths.png);
end

function s = localFormatCellVal(val, fieldName)
    if ~isfinite(val), s = "--"; return; end
    if fieldName == "Abs_laser"
        s = sprintf("%.1f%%", val);
    elseif val >= 100
        s = sprintf("%.0f", val);
    elseif val >= 10
        s = sprintf("%.1f", val);
    else
        s = sprintf("%.2f", val);
    end
end

function out = ternary(cond, a, b)
    if cond, out = a; else, out = b; end
end

function cmapA = localBuildSeriesAColormap(pal, nSteps)
    nodesL = [100, 90, 80, 70, 60, 50, 40, 30, 20, 15, 12, 10, 0];
    nodesRGB = [pal.W; pal.A.A90; pal.A.A80; pal.A.A70; pal.A.A60; pal.A.A50; pal.A.A40; ...
                pal.A.A30; pal.A.A20; pal.A.A15; pal.A.A12; pal.A.A10; pal.K];
    qL = linspace(100, 0, nSteps)';
    cmapA = min(max(interp1(nodesL, nodesRGB, qL, "linear"), 0), 1);
end
