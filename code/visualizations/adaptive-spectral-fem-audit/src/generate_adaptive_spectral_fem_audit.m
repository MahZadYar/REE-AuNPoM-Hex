function outPaths = generate_adaptive_spectral_fem_audit(options)
%generate_adaptive_spectral_fem_audit Generate SI Figure S30: 4-flagship
%   dense adaptive 3D FEM spectral verification audit & export H2O 2|3
%   spectrum cache JSON for SI Figure S13 (nearfield-2d-twowl-23).
%
%   Outputs:
%     Deliverables/Visualizations/adaptive-spectral-fem-audit/out/adaptive-spectral-fem-audit.{pdf,png}
%     Deliverables/Visualizations/nearfield-2d/src/.cache/h2o_23_spectrum.json

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.WidthCm (1,1) double {mustBeNonnegative} = 0
        options.HeightCm (1,1) double {mustBePositive} = 18.0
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

    setupPath = fullfile(rootDir, "Codebase", "ASSTEROID", "setup_project.m");
    if isfile(setupPath)
        run(setupPath);
    end

    style = getPubStyle(WidthPreset="double");
    if options.WidthCm <= 0
        options.WidthCm = style.widthsCm.double;
    end
    pal = style.palette;

    fprintf("[adaptive-spectral-fem-audit] Loading %s...\n", options.DatabaseFile);
    Sdb = load(options.DatabaseFile, "db");
    db  = Sdb.db;
    mdl = db.Model.Model;
    ri  = resolveRefractiveIndexStruct(db.RI);
    tN  = string(mdl.targetNames(:));
    iV  = find(tN == "EE_V", 1);

    h2oSpec   = getDefaultAnalyteSpectrum("H2O");
    h2oShifts = double(h2oSpec.shift_cm(:));
    h2oInt    = double(h2oSpec.intensity(:));
    h2oNorm   = h2oInt ./ max(h2oInt);

    femDir = fullfile(rootDir, "Database", "Raw", "Simulation", "adaptive-spectral-fem");
    delUni   = string(char(916));
    nuUni    = string(char(957));
    tildeUni = string(char(771));
    minUni   = string(char(8722));
    shiftLbl = "{Raman Shift }" + delUni + nuUni + tildeUni + "{ (cm^{-1})}";

    %% 2. Load All 4 Flagship Sweeps & Evaluate CPU Surrogate Spectra
    specs = [ ...
        struct("slug", "10_abs_laser",  "titleL", "1|0 (Abs^{\itL}, {\itN} = %d)",           "titleR", "1|0 Surrogate Residual",              "mode", "ape"), ...
        struct("slug", "13m_eev_broad", "titleL", "1|3" + minUni + " (EE_{\itV}^{broad}, {\itN} = %d)", "titleR", "1|3" + minUni + " Trough & Step-Halving", "mode", "zoom13m"), ...
        struct("slug", "13p_eev_broad", "titleL", "1|3+ (EE_{\itV}^{broad}, {\itN} = %d)",  "titleR", "1|3+ Surrogate Residual",             "mode", "ape"), ...
        struct("slug", "23_eev_h2o",    "titleL", "2|3 (EE_{\itV}^{H_2O}, {\itN} = %d)",    "titleR", "2|3 Fano Dip & H_2O Peak",            "mode", "zoom23") ...
    ];

    shFull = (0:1:4200)';
    lamFullUm = 1 ./ (1/0.785 - shFull * 1e-4);
    shSt = (100:1:4200)';
    mStFull = shFull >= 100;
    midShifts13m = [108, 128, 165, 229, 344];

    data = cell(numel(specs), 1);
    for k = 1:numel(specs)
        Sf = load(fullfile(femDir, specs(k).slug + "_fem_sweep.mat"), "sweep");
        sw = Sf.sweep;
        specs(k).titleL = strrep(specs(k).titleL, "%d", string(numel(sw.lambdaNm)));
        if specs(k).slug == "13m_eev_broad" && isfield(sw, "stepHalvingMidShifts") && ~isempty(sw.stepHalvingMidShifts)
            midShifts13m = double(sw.stepHalvingMidShifts(:)');
        end

        Yfull = squeeze(predictSurrogateSpectrum(mdl, sw.periodNm*1e-3, sw.radiusNm*1e-3, lamFullUm, ri, ExecutionEnvironment="cpu"));
        if size(Yfull, 2) ~= numel(tN), Yfull = Yfull'; end
        eevSurrFull = double(Yfull(:, iV));

        Yknot = squeeze(predictSurrogateSpectrum(mdl, sw.periodNm*1e-3, sw.radiusNm*1e-3, sw.lambdaNm(:)*1e-3, ri, ExecutionEnvironment="cpu"));
        if size(Yknot, 2) ~= numel(tN), Yknot = Yknot'; end
        eevSurrKnot = double(Yknot(:, iV));

        shK  = double(sw.shiftCm1(:));
        eevK = double(sw.EE_V(:));
        mK   = shK >= 99.5;
        [shKS, ordK] = sort(shK(mK));
        eevKS = eevK(mK); eevKS = eevKS(ordK);
        sSurrKS = eevSurrKnot(mK); sSurrKS = sSurrKS(ordK);

        eevFemSp = 10 .^ spline(shKS, log10(max(eevKS, 1e-12)), shSt);
        relErrPct = (sSurrKS - eevKS) ./ eevKS * 100;

        % Legacy v1.0 30-pt simulation match (prefer frozen snapshot so Fig. S29 stays valid after db.Optima.Sim upgrade)
        snapPath = fullfile(rootDir, "Database", "Raw", "Simulation", "optima-v1-legacy-30pt-snapshot.mat");
        if isfile(snapPath)
            if k == 1
                LsSnap = load(snapPath, "optSimLegacy");
                legacySim = LsSnap.optSimLegacy;
            end
        else
            legacySim = db.Optima.Sim;
        end
        dG = hypot(double(legacySim.period(:)) - sw.periodNm, double(legacySim.radius(:)) - sw.radiusNm);
        [dMin, iOld] = min(dG);
        assert(dMin < 0.1, "Legacy 30-pt geometry match missing for %s", specs(k).slug);
        oLam = double(legacySim.lambda(iOld,:))';
        oSh  = (1/785 - 1./oLam) * 1e7;
        oV   = double(legacySim.EE_V(iOld,:))';
        oM   = isfinite(oSh) & oSh >= 99.5 & oSh <= 4205;
        [oShS, oo] = sort(oSh(oM)); oVS = oV(oM); oVS = oVS(oo);
        oVdLinMak = makima(oShS, oVS, shSt);

        rec = struct( ...
            "sw", sw, ...
            "eevSurrFull", eevSurrFull, ...
            "eevSurrSt", eevSurrFull(mStFull), ...
            "shKS", shKS, ...
            "eevKS", eevKS, ...
            "sSurrKS", sSurrKS, ...
            "relErrPct", relErrPct, ...
            "eevFemSp", eevFemSp, ...
            "oShS", oShS, ...
            "oVS", oVS, ...
            "oVdLinMak", oVdLinMak, ...
            "intFem", trapz(shSt, eevFemSp) / 4100, ...
            "intSurr", trapz(shSt, eevSurrFull(mStFull)) / 4100, ...
            "h2oFem", computeAnalyteWeightedMetric(shSt, eevFemSp, h2oSpec), ...
            "h2oSurr", computeAnalyteWeightedMetric(shSt, eevSurrFull(mStFull), h2oSpec), ...
            "h2oLegacy", computeAnalyteWeightedMetric(shSt, oVdLinMak, h2oSpec));

        if specs(k).slug == "13m_eev_broad"
            isMid = false(size(shKS));
            for jm = 1:numel(midShifts13m)
                isMid = isMid | (abs(shKS - midShifts13m(jm)) < 0.75);
            end
            rec.isMid = isMid;
            rec.eevBaseSp = 10 .^ spline(shKS(~isMid), log10(max(eevKS(~isMid), 1e-12)), shSt);
            predAtMid = 10 .^ spline(shKS(~isMid), log10(max(eevKS(~isMid), 1e-12)), shKS(isMid));
            rec.maxMidErr = max(abs(predAtMid - eevKS(isMid)) ./ eevKS(isMid) * 100);
            intBase = trapz(shSt, rec.eevBaseSp) / 4100;
            rec.intMidDiff = (rec.intFem - intBase) / rec.intFem * 100;
        else
            rec.isMid = false(size(shKS));
        end

        data{k} = rec;
    end

    %% 3. Export H2O 2|3 Spectrum Cache JSON for SI Figure S13
    cacheDir = fullfile(rootDir, "Deliverables", "Visualizations", "nearfield-2d", "src", ".cache");
    if ~isfolder(cacheDir), mkdir(cacheDir); end
    rec23 = data{4};
    h2oJson = struct( ...
        "P_nm",          double(rec23.sw.periodNm), ...
        "D_nm",          double(rec23.sw.diameterNm), ...
        "r_nm",          double(rec23.sw.radiusNm), ...
        "shifts_pred",   shFull', ...
        "eev_pred",      rec23.eevSurrFull', ...
        "shifts_sim30",  [0; rec23.oShS]', ...
        "eev_sim30",     [double(rec23.sw.EE_V(1)); rec23.oVS]', ...
        "shifts_adapt",  double(rec23.sw.shiftCm1(:))', ...
        "eev_adapt",     double(rec23.sw.EE_V(:))', ...
        "eev_h2o_fem",   double(rec23.h2oFem), ...
        "eev_h2o_surr",  double(rec23.h2oSurr), ...
        "eev_broad_fem", double(rec23.intFem), ...
        "eev_laser_fem", double(rec23.sw.EE_V(1)), ...
        "h2o_shifts",    h2oShifts', ...
        "h2o_norm",      h2oNorm');
    fid = fopen(fullfile(cacheDir, "h2o_23_spectrum.json"), "w");
    assert(fid > 0, "Failed to open h2o_23_spectrum.json for writing");
    fprintf(fid, "%s", jsonencode(h2oJson));
    fclose(fid);
    fprintf("[adaptive-spectral-fem-audit] Wrote %s\n", fullfile(cacheDir, "h2o_23_spectrum.json"));

    %% 4. Build 4x2 Publication Figure (16.2 cm x 18.0 cm)
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 0.8, options.WidthCm, options.HeightCm]);

    tl = tiledlayout(fig, 4, 2, "TileSpacing", "compact", "Padding", "compact");
    title(tl, "Surrogate-Guided Adaptive 3D FEM Spectral Verification (4 Flagship Optima)", ...
        "FontName", style.fontText, "FontSize", style.fontSize.title, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    tagsL = ["a", "c", "e", "g"];
    tagsR = ["b", "d", "f", "h"];
    axFirst = [];
    legHandles = gobjects(0);

    for k = 1:4
        rec = data{k};
        sp  = specs(k);

        % --- Left column: full [100, 4200] log EE_V ---
        axL = nexttile(tl, 2*k - 1);
        hold(axL, "on");
        if k == 1
            axFirst = axL;
            legHandles = [ ...
                plot(axL, NaN, NaN, "-",  "Color", pal.A.A40, "LineWidth", 1.0, "DisplayName", "Surrogate prediction"), ...
                plot(axL, NaN, NaN, "--", "Color", pal.C.C60, "LineWidth", 1.0, "DisplayName", "Adaptive FEM spline(log_{10})"), ...
                scatter(axL, NaN, NaN, 16, "o", "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "LineWidth", 0.85, "DisplayName", "Adaptive FEM knots"), ...
                scatter(axL, NaN, NaN, 4.5, "o", "MarkerFaceColor", pal.K, "MarkerFaceAlpha", 0.50, "MarkerEdgeColor", "none", "DisplayName", "1|3" + minUni + " step-halving midpoints") ...
            ];
        end

        % Optional subtle H2O band shading on 2|3 (contiguous bands with I_norm > 0.05)
        if sp.slug == "23_eev_h2o"
            mBand = h2oShifts >= 100 & h2oShifts <= 4200 & h2oNorm > 0.05;
            bIdx = find(mBand);
            if ~isempty(bIdx)
                aI = bIdx(1);
                for jb = 1:numel(bIdx)
                    if jb == numel(bIdx) || bIdx(jb+1) > bIdx(jb) + 1
                        patch(axL, [h2oShifts(aI), h2oShifts(bIdx(jb)), h2oShifts(bIdx(jb)), h2oShifts(aI)], ...
                            [1e-1, 1e-1, 1e5, 1e5], pal.C.C60, "FaceAlpha", 0.18, "EdgeColor", "none", "HandleVisibility", "off");
                        if jb < numel(bIdx), aI = bIdx(jb+1); end
                    end
                end
            end
        end

        plot(axL, shSt, rec.eevSurrSt, "-",  "Color", pal.A.A40, "LineWidth", 1.0, "HandleVisibility", "off");
        plot(axL, shSt, rec.eevFemSp,  "--", "Color", pal.C.C60, "LineWidth", 1.0, "HandleVisibility", "off");
        isBase = ~rec.isMid;
        scatter(axL, rec.shKS(isBase), rec.eevKS(isBase), 16, "o", ...
            "MarkerFaceColor", "none", ...
            "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "LineWidth", 0.85, "HandleVisibility", "off");
        if any(rec.isMid)
            scatter(axL, rec.shKS(rec.isMid), rec.eevKS(rec.isMid), 4.5, "o", ...
                "MarkerFaceColor", pal.K, "MarkerFaceAlpha", 0.50, ...
                "MarkerEdgeColor", "none", "HandleVisibility", "off");
        end

        set(axL, "YScale", "log");
        xlim(axL, [100, 4200]);
        yAll = [rec.eevSurrSt; rec.eevFemSp; rec.eevKS; rec.oVS];
        yAll = yAll(yAll > 0 & isfinite(yAll));
        yLo = 10 ^ floor(log10(min(yAll) * 0.72));
        yHi = 10 ^ ceil(log10(max(yAll) * 1.45));
        if sp.slug == "10_abs_laser", yLo = 10; yHi = 2000; end
        if sp.slug == "13m_eev_broad", yLo = 40; yHi = 3000; end
        if sp.slug == "13p_eev_broad", yLo = 100; yHi = 2500; end
        if sp.slug == "23_eev_h2o",    yLo = 4;   yHi = 6000; end
        ylim(axL, [yLo, yHi]);

        xticks(axL, [100, 1000, 2000, 3000, 4000]);
        if k < 4
            xticklabels(axL, []);
        else
            xticklabels(axL, ["{}100", "{}1000", "{}2000", "{}3000", "{}4000"]);
            xlabel(axL, shiftLbl, "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
        end
        ylabel(axL, "EE_{\itV}(" + delUni + nuUni + tildeUni + ")", ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
        title(axL, "(" + tagsL(k) + ")  " + sp.titleL, ...
            "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
        axL.TitleHorizontalAlignment = "left";
        grid(axL, "on"); axL.GridAlpha = 0.10; axL.GridColor = pal.K; axL.LineWidth = style.axisLineWidth;
        axL.Box = "on"; axL.TickDir = "in"; axL.FontName = style.fontText; axL.FontSize = style.fontSize.tick;

        % Geometry & integral badge
        nrmseLog = sqrt(mean((log10(rec.sSurrKS) - log10(rec.eevKS)).^2)) / (max(log10(rec.eevKS)) - min(log10(rec.eevKS))) * 100;
        if sp.slug == "23_eev_h2o"
            intErr = (rec.h2oSurr - rec.h2oFem) / rec.h2oFem * 100;
            badgeStr = sprintf("{}P=%.1f, D=%.1f nm\nNRMSE_{log}=%.2f%%  |  ΔEE_{\\itV}^{H_2O}=%+.2f%%", ...
                rec.sw.periodNm, rec.sw.diameterNm, nrmseLog, intErr);
            badgePos = [0.03, 0.08]; badgeVA = "bottom"; badgeHA = "left";
        else
            intErr = (rec.intSurr - rec.intFem) / rec.intFem * 100;
            badgeStr = sprintf("{}P=%.1f, D=%.1f nm\nNRMSE_{log}=%.2f%%  |  ΔEE_{\\itV}^{broad}=%+.2f%%", ...
                rec.sw.periodNm, rec.sw.diameterNm, nrmseLog, intErr);
            if sp.slug == "10_abs_laser"
                badgePos = [0.97, 0.94]; badgeVA = "top"; badgeHA = "right";
            else
                badgePos = [0.97, 0.08]; badgeVA = "bottom"; badgeHA = "right";
            end
        end
        badgeStr = strrep(badgeStr, "Δ", delUni);
        txL = text(axL, badgePos(1), badgePos(2), badgeStr, "Units", "normalized", ...
            "HorizontalAlignment", badgeHA, "VerticalAlignment", badgeVA, ...
            "FontName", style.fontText, "FontSize", 6.4, "FontWeight", "normal", "Color", pal.G.G15, ...
            "BackgroundColor", "none", "Margin", 1.5, "Interpreter", "tex", "Tag", "callout_label");
        bgL = patch(axL, [100, 4200, 4200, 100], [yLo, yLo, yHi, yHi], [1, 1, 1], ...
            "FaceAlpha", 0.10, "EdgeColor", "none", "HandleVisibility", "off", "Tag", "plot_interior_bg");
        uistack(bgL, "bottom");

        % --- Right column: residual or focused zoom ---
        axR = nexttile(tl, 2*k);
        hold(axR, "on");

        if sp.mode == "ape"
            yline(axR, 0, "-", "Color", pal.G.G40, "LineWidth", 0.55, "HandleVisibility", "off");
            yline(axR, 5, "--", "Color", pal.D.D70, "LineWidth", 0.50, "HandleVisibility", "off");
            yline(axR, -5, "--", "Color", pal.D.D70, "LineWidth", 0.50, "HandleVisibility", "off");
            stem(axR, rec.shKS, rec.relErrPct, "Color", pal.A.A40, "LineWidth", 0.75, "Marker", "none", "HandleVisibility", "off");
            scatter(axR, rec.shKS, rec.relErrPct, 16, "o", ...
                "MarkerFaceColor", "none", ...
                "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "LineWidth", 0.85, "HandleVisibility", "off");
            xlim(axR, [100, 4200]);
            ylim(axR, [-6, 6]);
            yticks(axR, [-5, -2.5, 0, 2.5, 5]);
            xticks(axR, [100, 1000, 2000, 3000, 4000]);
            xticklabels(axR, []);
            ylabel(axR, "{(Surr " + minUni + " FEM) / FEM (%)}", ...
                "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
            maxApe = max(abs(rec.relErrPct));
            medApe = median(abs(rec.relErrPct));
            text(axR, 0.97, 0.92, sprintf("{}med APE = %.2f%%\nmax APE = %.2f%%", medApe, maxApe), ...
                "Units", "normalized", "HorizontalAlignment", "right", "VerticalAlignment", "top", ...
                "FontName", style.fontText, "FontSize", 6.4, "FontWeight", "normal", "Color", pal.G.G15, ...
                "BackgroundColor", "none", "Margin", 1.5, "Interpreter", "tex", "Tag", "callout_label");
            bgR = patch(axR, [100, 4200, 4200, 100], [-6, -6, 6, 6], [1, 1, 1], ...
                "FaceAlpha", 0.10, "EdgeColor", "none", "HandleVisibility", "off", "Tag", "plot_interior_bg");
            uistack(bgR, "bottom");

        elseif sp.mode == "zoom13m"
            mZ = shSt >= 100 & shSt <= 420;
            plot(axR, shSt(mZ), rec.eevSurrSt(mZ), "-", "Color", pal.A.A40, "LineWidth", 1.0, "HandleVisibility", "off");
            plot(axR, shSt(mZ), rec.eevBaseSp(mZ), "--", "Color", pal.C.C60, "LineWidth", 1.0, "HandleVisibility", "off");
            mBZ = (~rec.isMid) & rec.shKS >= 95 & rec.shKS <= 425;
            mMZ = rec.isMid & rec.shKS >= 95 & rec.shKS <= 425;
            scatter(axR, rec.shKS(mBZ), rec.eevKS(mBZ), 18, "o", ...
                "MarkerFaceColor", "none", ...
                "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "LineWidth", 0.85, "HandleVisibility", "off");
            scatter(axR, rec.shKS(mMZ), rec.eevKS(mMZ), 5.0, "o", ...
                "MarkerFaceColor", pal.K, "MarkerFaceAlpha", 0.50, ...
                "MarkerEdgeColor", "none", "HandleVisibility", "off");
            xlim(axR, [95, 420]);
            ylim(axR, [48, 155]);
            xticks(axR, [100, 150, 200, 250, 300, 350, 400]);
            xticklabels(axR, ["{}100", "{}150", "{}200", "{}250", "{}300", "{}350", "{}400"]);
            ylabel(axR, "EE_{\itV}(" + delUni + nuUni + tildeUni + ")", ...
                "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
            text(axR, 0.97, 0.94, sprintf("{}Step-halving (%d midpts):\nmax err = %.3f%%  |  %sint = %+.4f%%", ...
                nnz(rec.isMid), rec.maxMidErr, delUni, rec.intMidDiff), ...
                "Units", "normalized", "HorizontalAlignment", "right", "VerticalAlignment", "top", ...
                "FontName", style.fontText, "FontSize", 6.3, "FontWeight", "normal", "Color", pal.G.G15, ...
                "BackgroundColor", "none", "Margin", 1.5, "Interpreter", "tex", "Tag", "callout_label");
            relZ = (rec.eevSurrSt(mZ) - rec.eevFemSp(mZ)) ./ rec.eevFemSp(mZ) * 100;
            shZ  = shSt(mZ);
            [~, iMaxZ] = max(abs(relZ));
            pctLasZ = 100 * max(rec.eevFemSp(mZ)) / max(rec.sw.EE_V(1), 1);
            text(axR, 0.97, 0.04, sprintf("{}Max surr. offset %+.1f%% (%.0f cm^{-1}, <%.0f%% of laser peak)", ...
                relZ(iMaxZ), shZ(iMaxZ), ceil(pctLasZ)), ...
                "Units", "normalized", "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                "FontName", style.fontText, "FontSize", 6.0, "FontWeight", "normal", "Color", pal.A.A40, ...
                "BackgroundColor", "none", "Margin", 1.2, "Interpreter", "tex", "Tag", "callout_label");
            bgR = patch(axR, [95, 420, 420, 95], [48, 48, 155, 155], [1, 1, 1], ...
                "FaceAlpha", 0.10, "EdgeColor", "none", "HandleVisibility", "off", "Tag", "plot_interior_bg");
            uistack(bgR, "bottom");

        elseif sp.mode == "zoom23"
            mBand = h2oShifts >= 3500 & h2oShifts <= 3760 & h2oNorm > 0.05;
            bIdx = find(mBand);
            if ~isempty(bIdx)
                aI = bIdx(1);
                for jb = 1:numel(bIdx)
                    if jb == numel(bIdx) || bIdx(jb+1) > bIdx(jb) + 1
                        patch(axR, [h2oShifts(aI), h2oShifts(bIdx(jb)), h2oShifts(bIdx(jb)), h2oShifts(aI)], ...
                            [4, 4, 6000, 6000], pal.C.C60, "FaceAlpha", 0.18, "EdgeColor", "none", "HandleVisibility", "off");
                        if jb < numel(bIdx), aI = bIdx(jb+1); end
                    end
                end
            end
            mZ = shSt >= 3500 & shSt <= 3760;
            plot(axR, shSt(mZ), rec.eevSurrSt(mZ), "-", "Color", pal.A.A40, "LineWidth", 1.0, "HandleVisibility", "off");
            plot(axR, shSt(mZ), rec.eevFemSp(mZ), "--", "Color", pal.C.C60, "LineWidth", 1.0, "HandleVisibility", "off");
            mKZ = rec.shKS >= 3500 & rec.shKS <= 3760;
            scatter(axR, rec.shKS(mKZ), rec.eevKS(mKZ), 16, "o", ...
                "MarkerFaceColor", "none", ...
                "MarkerEdgeColor", pal.K, "MarkerEdgeAlpha", 0.50, "LineWidth", 0.85, "HandleVisibility", "off");
            set(axR, "YScale", "log");
            xlim(axR, [3500, 3760]);
            ylim(axR, [4, 6000]);
            xticks(axR, [3500, 3550, 3600, 3650, 3700, 3750]);
            xticklabels(axR, ["{}3500", "{}3550", "{}3600", "{}3650", "{}3700", "{}3750"]);
            xlabel(axR, shiftLbl, "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
            ylabel(axR, "EE_{\itV}(" + delUni + nuUni + tildeUni + ")", ...
                "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
            surrErr   = (rec.h2oSurr - rec.h2oFem) / rec.h2oFem * 100;
            shZ23 = shSt(mZ);
            eevZ23 = rec.eevFemSp(mZ);
            [dipVal, iDip] = min(eevZ23);
            [pkVal, iPk]   = max(eevZ23);
            fwhmFem  = sum(eevZ23 >= pkVal / 2);
            fwhmSurr = sum(rec.eevSurrSt(mZ) >= max(rec.eevSurrSt(mZ)) / 2);
            text(axR, 0.025, 0.96, sprintf("{}Fano dip: %.2f @ %.0f cm^{-1}\nPeak: %.0f @ %.0f cm^{-1} (%.0f×)", ...
                dipVal, shZ23(iDip), pkVal, shZ23(iPk), pkVal / max(dipVal, eps)), ...
                "Units", "normalized", "HorizontalAlignment", "left", "VerticalAlignment", "top", ...
                "FontName", style.fontText, "FontSize", 6.0, "FontWeight", "normal", "Color", pal.G.G15, ...
                "BackgroundColor", "none", "Margin", 1.2, "Interpreter", "tex", "Tag", "callout_label");
            text(axR, 0.97, 0.07, sprintf("{}H_2O err: %+.2f%%  |  FWHM: %d vs %d cm^{-1}", surrErr, fwhmSurr, fwhmFem), ...
                "Units", "normalized", "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                "FontName", style.fontText, "FontSize", 6.0, "FontWeight", "normal", "Color", pal.G.G15, ...
                "BackgroundColor", "none", "Margin", 1.3, "Interpreter", "tex", "Tag", "callout_label");
            bgR = patch(axR, [3500, 3760, 3760, 3500], [4, 4, 6000, 6000], [1, 1, 1], ...
                "FaceAlpha", 0.10, "EdgeColor", "none", "HandleVisibility", "off", "Tag", "plot_interior_bg");
            uistack(bgR, "bottom");
        end

        title(axR, "(" + tagsR(k) + ")  " + sp.titleR, ...
            "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
        axR.TitleHorizontalAlignment = "left";
        grid(axR, "on"); axR.GridAlpha = 0.10; axR.GridColor = pal.K; axR.LineWidth = style.axisLineWidth;
        axR.Box = "on"; axR.TickDir = "in"; axR.FontName = style.fontText; axR.FontSize = style.fontSize.tick;
    end

    lg = legend(axFirst, legHandles, "Orientation", "horizontal", "NumColumns", 2, ...
        "FontName", style.fontText, "FontSize", 7.0, "Box", "off", "Interpreter", "tex");
    lg.Layout.Tile = "south";

    applyPubStyle(fig, style);
    drawnow;

    % Add 50% transparent pure white (dark->black) borderless background behind callout labels
    callouts = findall(fig, "Type", "text", "Tag", "callout_label");
    for ci = 1:numel(callouts)
        tx = callouts(ci);
        axC = ancestor(tx, "axes");
        ext = tx.Extent;
        xlC = xlim(axC); ylC = ylim(axC);
        padX = 0.012; padY = 0.016;
        nx0 = max(0.003, ext(1) - padX);
        nx1 = min(0.997, ext(1) + ext(3) + padX);
        ny0 = max(0.005, ext(2) - padY);
        ny1 = min(0.995, ext(2) + ext(4) + padY);
        px0 = xlC(1) + nx0 * (xlC(2) - xlC(1));
        px1 = xlC(1) + nx1 * (xlC(2) - xlC(1));
        if strcmpi(string(axC.YScale), "log")
            ly0 = log10(ylC(1)); ly1 = log10(ylC(2));
            py0 = 10 ^ (ly0 + ny0 * (ly1 - ly0));
            py1 = 10 ^ (ly0 + ny1 * (ly1 - ly0));
        else
            py0 = ylC(1) + ny0 * (ylC(2) - ylC(1));
            py1 = ylC(1) + ny1 * (ylC(2) - ylC(1));
        end
        pBg = patch(axC, [px0, px1, px1, px0], [py0, py0, py1, py1], [1, 1, 1], ...
            "FaceAlpha", 0.50, "EdgeColor", "none", "HandleVisibility", "off", "Tag", "text_bg_patch");
        uistack(pBg, "down", 1);
    end
    drawnow;

    outPaths = exportPubFigure(fig, options.OutputDir, "adaptive-spectral-fem-audit", ...
        Resolution=style.dpi, ContentType="vector");
    close(fig);
    fprintf("[adaptive-spectral-fem-audit] Exported -> %s\n", outPaths.pdf);
    fprintf("[adaptive-spectral-fem-audit] Exported -> %s\n", outPaths.png);
end
