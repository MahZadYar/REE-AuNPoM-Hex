function outPaths = generate_metric_metrology_distributions(options)
%generate_metric_metrology_distributions Plot upright symmetric violin + candlestick metrology distributions.
%   outPaths = generate_metric_metrology_distributions() loads the uniform 400,000-point
%   laser-scaled surrogate prediction grid from Database/database.mat (+ HDF5 sidecar) and
%   renders a 16.2 cm upright violin + candlestick publication figure comparing log10
%   distributions, IQR candlesticks, medians, and ^ global #1 optima of EF_max^L, EE_S^*,
%   and EE_V^* against canonical experimental SERS metrology bands.

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.WidthCm (1,1) double {mustBePositive} = 16.2
        options.HeightCm (1,1) double {mustBePositive} = 10.2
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

    assteroidRoot = fullfile(rootDir, "Codebase", "ASSTEROID");
    if ~exist("SpectralStorage", "class")
        addpath(assteroidRoot);
        setup_project;
    end

    style = getPubStyle(WidthPreset="double");
    pal   = style.palette;

    %% 1. Load uniform 400,000-point surrogate grid & optima
    fprintf("[metric-metrology-distributions] Loading %s...\n", options.DatabaseFile);
    S  = load(options.DatabaseFile, "db");
    db = S.db;
    pred = db.Pred;
    opt  = db.Optima;

    % Compute canonical [100, 4200] cm^-1 broadband averages directly from HDF5 spectral cube
    rsAll = double(pred.RamanShift(:)');
    bwIdx = find((rsAll >= 100) & (rsAll <= 4200));
    rsBw  = rsAll(bwIdx);

    h5Path = fullfile(rootDir, "Database", "database_Pred_spectral.h5");
    eevRaw = h5read(h5Path, "/Pred/EE_V", [1, bwIdx(1)], [Inf, numel(bwIdx)]);
    eesRaw = h5read(h5Path, "/Pred/EE_S", [1, bwIdx(1)], [Inf, numel(bwIdx)]);
    eevBw  = SpectralStorage.decodeSidecarBlock(eevRaw, pred.EE_V);
    eesBw  = SpectralStorage.decodeSidecarBlock(eesRaw, pred.EE_S);

    eevBroad = trapz(rsBw, eevBw, 2) ./ (rsBw(end) - rsBw(1));
    eesBroad = trapz(rsBw, eesBw, 2) ./ (rsBw(end) - rsBw(1));

    gases   = ["SF6", "SO2", "CO2", "C2H2", "H2S", "CH4", "C2H4", "NH3", "H2O"];
    gasChem = ["SF_6", "SO_2", "CO_2", "C_2H_2", "H_2S", "CH_4", "C_2H_4", "NH_3", "H_2O"];

    % Evaluate surrogate on 1 cm^-1 grid for all 165 stored optima so #1 peaks match Tables/Fig. 4
    rsOpt     = double(pred.RamanShift(:)');
    stokesOpt = (rsOpt >= 100) & (rsOpt <= 4200);
    shiftOpt  = rsOpt(stokesOpt);
    [~, iLasOpt] = min(abs(rsOpt));
    lamOptUm  = double(pred.lambda(:)) * 1e-3;
    ri        = resolveRefractiveIndexStruct(db.RI);
    Yopt = predictSurrogateSpectrum(db.Model.Model, double(opt.period(:))*1e-3, double(opt.radius(:))*1e-3, lamOptUm, ri);
    tNames = string(db.Model.Model.targetNames(:)');
    iE4Opt = find(tNames == "EF_max", 1);
    iEVOpt = find(tNames == "EE_V", 1);
    iESOpt = find(tNames == "EE_S", 1);

    nGrid = numel(pred.EF_max_laser);
    eesPool   = zeros(nGrid * numel(gases), 1);
    eevPool   = zeros(nGrid * numel(gases), 1);
    eesGasMax = zeros(numel(gases), 1);
    eevGasMax = zeros(numel(gases), 1);

    for g = 1:numel(gases)
        i0 = (g - 1) * nGrid + 1;
        i1 = g * nGrid;
        vs = double(pred.("EE_S_" + gases(g))(:));
        vv = double(pred.("EE_V_" + gases(g))(:));
        eesPool(i0:i1) = vs;
        eevPool(i0:i1) = vv;

        anSpec = getDefaultAnalyteSpectrum(gases(g));
        wShift = computeAnalyteGridWeights(shiftOpt, anSpec, "makima");
        eesGasMax(g) = max(max(vs), max(Yopt(:, stokesOpt, iESOpt) * wShift(:)));
        eevGasMax(g) = max(max(vv), max(Yopt(:, stokesOpt, iEVOpt) * wShift(:)));
    end

    efMaxOpt    = max(max(double(pred.EF_max_laser(:))), max(Yopt(:, iLasOpt, iE4Opt)));
    eesLaserOpt = max(max(double(pred.EE_S_laser(:))),   max(Yopt(:, iLasOpt, iESOpt)));
    eesBroadOpt = max(max(eesBroad),                     max(trapz(shiftOpt, Yopt(:, stokesOpt, iESOpt), 2) ./ (shiftOpt(end) - shiftOpt(1))));
    eevLaserOpt = max(max(double(pred.EE_V_laser(:))),   max(Yopt(:, iLasOpt, iEVOpt)));
    eevBroadOpt = max(max(eevBroad),                     max(trapz(shiftOpt, Yopt(:, stokesOpt, iEVOpt), 2) ./ (shiftOpt(end) - shiftOpt(1))));

    %% 2. Assemble 7 upright tracks (left-to-right)
    stE4  = getMetricStyle("EF_max_laser");
    stESL = getMetricStyle("EE_S_laser");
    stESB = getMetricStyle("EE_S_broad");
    stESA = getMetricStyle("EE_S_analyte");
    stEVL = getMetricStyle("EE_V_laser");
    stEVB = getMetricStyle("EE_V_broad");
    stEVA = getMetricStyle("EE_V_analyte");

    tracks = [ ...
        struct("data", {double(pred.EF_max_laser(:))}, "spec", stE4,  "colMain", pal.C.C60, "colLight", pal.C.C80, "colTxt", pal.C.C40, "xLabel", "{}EF_{max}^{\itL}",      "optMax", efMaxOpt,       "gasMax", []), ...
        struct("data", {double(pred.EE_S_laser(:))},   "spec", stESL, "colMain", pal.A.A60, "colLight", pal.A.A80, "colTxt", pal.A.A40, "xLabel", "{}EE_{\itS}^{\itL}",     "optMax", eesLaserOpt,    "gasMax", []), ...
        struct("data", {eesBroad},                     "spec", stESB, "colMain", pal.A.A60, "colLight", pal.A.A80, "colTxt", pal.A.A40, "xLabel", "{}EE_{\itS}^{broad}",    "optMax", eesBroadOpt,    "gasMax", []), ...
        struct("data", {eesPool},                      "spec", stESA, "colMain", pal.A.A60, "colLight", pal.A.A80, "colTxt", pal.A.A40, "xLabel", "{}EE_{\itS}^{analyte}",  "optMax", max(eesGasMax), "gasMax", eesGasMax), ...
        struct("data", {double(pred.EE_V_laser(:))},   "spec", stEVL, "colMain", pal.B.B60, "colLight", pal.B.B80, "colTxt", pal.B.B40, "xLabel", "{}EE_{\itV}^{\itL}",     "optMax", eevLaserOpt,    "gasMax", []), ...
        struct("data", {eevBroad},                     "spec", stEVB, "colMain", pal.B.B60, "colLight", pal.B.B80, "colTxt", pal.B.B40, "xLabel", "{}EE_{\itV}^{broad}",    "optMax", eevBroadOpt,    "gasMax", []), ...
        struct("data", {eevPool},                      "spec", stEVA, "colMain", pal.B.B60, "colLight", pal.B.B80, "colTxt", pal.B.B40, "xLabel", "{}EE_{\itV}^{analyte}",  "optMax", max(eevGasMax), "gasMax", eevGasMax) ...
    ];
    nT   = numel(tracks);
    xPos = [4.05, 5.45, 6.45, 7.45, 8.85, 9.85, 10.85];

    %% 3. Create figure canvas (16.2 cm x 10.2 cm)
    fig = figure("Units", "centimeters", "Position", [2, 2, options.WidthCm, options.HeightCm], ...
        "Color", pal.W, "Renderer", "painters");

    ax = axes(fig, "Units", "normalized", "Position", [0.080, 0.125, 0.855, 0.775], "Tag", "violin_distribution_axes");
    hold(ax, "on");

    xMin = 0.25;
    xMax = 11.55; % leftmost x=0.25..3.35 for literature-reported metric ovals
    yMin = 0.0;
    yMax = 10.45;
    xlim(ax, [xMin, xMax]);
    ylim(ax, [yMin, yMax]);

    % Plot interior background (90% transparent white Light / black Dark)
    patch(ax, [xMin, xMax, xMax, xMin], [yMin, yMin, yMax, yMax], pal.W, ...
        "FaceAlpha", 0.10, "EdgeColor", "none", "Tag", "plot_interior_bg");

    %% 4. Literature-reported SERS metrology ranges (leftmost column, ovals with vanishing uncertainty halos)
    % Unbound non-adsorbing gas AEF ~ 1 horizontal reference line
    plot(ax, [xMin, xMax], [0, 0], "--", "Color", [pal.K, 0.65], "LineWidth", 0.75);

    litSpecs = [ ...
        struct("xc", 0.90, "y0", 4.0, "y1", 6.0,  "col", pal.B.B60, "txtCol", pal.B.B30, "haloY", 0.35, ...
               "l1", "AEF",  "l2", "Adsorbed",    "l3", "probe assay"), ...
        struct("xc", 1.80, "y0", 5.0, "y1", 8.0,  "col", pal.A.A60, "txtCol", pal.A.A30, "haloY", 0.55, ...
               "l1", "SSEF", "l2", "2D surface",  "l3", "substrate"), ...
        struct("xc", 2.70, "y0", 8.0, "y1", 10.0, "col", pal.C.C60, "txtCol", pal.C.C30, "haloY", 0.70, ...
               "l1", "SMEF", "l2", "Single-mol.", "l3", "hotspot") ...
    ];
    ovalHalfW = 0.38;
    thetaOval = linspace(0, 2*pi, 180);
    nHalo = 16;
    for b = 1:numel(litSpecs)
        ls = litSpecs(b);
        ym = 0.5 * (ls.y0 + ls.y1);
        ry = 0.5 * (ls.y1 - ls.y0);

        % Vanishing uncertainty halo: annulus rings from 50% transparent at oval border to 100% transparent at outer edge
        for h = 1:nHalo
            f0 = (h - 1) / nHalo;
            f1 = h / nHalo;
            fm = 0.5 * (f0 + f1);
            alpH = 0.50 * (1 - fm);
            rx0 = ovalHalfW + 0.14 * f0;
            ry0 = ry + ls.haloY * f0;
            rx1 = ovalHalfW + 0.14 * f1;
            ry1 = ry + ls.haloY * f1;
            xoRing = [ls.xc + rx0 * cos(thetaOval), fliplr(ls.xc + rx1 * cos(thetaOval))];
            yoRing = [min(yMax - 0.05, max(0.08, ym + ry0 * sin(thetaOval))), ...
                      fliplr(min(yMax - 0.05, max(0.08, ym + ry1 * sin(thetaOval))))];
            patch(ax, xoRing, yoRing, ls.col, "FaceAlpha", alpH, "EdgeColor", "none");
        end

        % Core oval (50% transparent)
        xo = ls.xc + ovalHalfW * cos(thetaOval);
        yo = ym + ry * sin(thetaOval);
        patch(ax, xo, yo, ls.col, "FaceAlpha", 0.50, "EdgeColor", "none");

        text(ax, ls.xc, ym + 0.42, ls.l1, "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
            "FontWeight", "bold", "Color", ls.txtCol, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(ax, ls.xc, ym - 0.02, ls.l2, "FontName", style.fontText, "FontSize", 6.5, ...
            "FontWeight", "normal", "Color", ls.txtCol, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
        text(ax, ls.xc, ym - 0.44, ls.l3, "FontName", style.fontText, "FontSize", 6.5, ...
            "FontWeight", "normal", "Color", ls.txtCol, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    end
    text(ax, 1.80, 0.22, "Unbound Gas AEF ≈ 1", "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
        "FontWeight", "normal", "Color", pal.G.G40, "HorizontalAlignment", "center", "VerticalAlignment", "bottom", "Interpreter", "tex");

    % Subtle vertical group separators
    plot(ax, [3.35, 3.35], [yMin, yMax], "-", "Color", [pal.K, 0.12], "LineWidth", 0.5);
    plot(ax, [4.75, 4.75], [yMin, yMax], "-", "Color", [pal.K, 0.14], "LineWidth", 0.5);
    plot(ax, [8.15, 8.15], [yMin, yMax], "-", "Color", [pal.K, 0.14], "LineWidth", 0.5);

    %% 5. Plot each upright symmetric violin (50% transparent, no outline) + candlestick + ^ optima
    violinHalfW = 0.38;
    boxHalfW    = 0.085;

    for k = 1:nT
        tr = tracks(k);
        xc = xPos(k);
        xLin = tr.data(isfinite(tr.data) & tr.data > 0);
        lx = log10(xLin);

        q = prctile(xLin, [10, 25, 50, 75, 90]);
        lq = log10(q);
        lMin = min(lx);
        lMax = max(lx);
        lOpt = log10(tr.optMax);

        % Smooth log10 density estimate bounded strictly to [lMin, lMax]
        nGridKde = 240;
        yi = linspace(lMin, lMax, nGridKde);
        if numel(lx) > 400000
            lxKde = lx(1:9:end);
        else
            lxKde = lx;
        end
        [fKde, ~] = ksdensity(lxKde, yi, "Bandwidth", 0.14);
        fKde = fKde ./ max(fKde);
        fKde([1, end]) = 0;

        colMain = tr.colMain;
        colTxt  = tr.colTxt;

        % Symmetric violin PDF: 50% transparent fill, zero outline
        xv = [xc - violinHalfW * fKde, fliplr(xc + violinHalfW * fKde)];
        yv = [yi, fliplr(yi)];
        patch(ax, xv, yv, colMain, "FaceAlpha", 0.50, "EdgeColor", "none");

        % Upright candlestick: 10-90% 1.0pt black solid whisker, opaque borderless 25-75% IQR box, 0.5pt dashed median line across PDF width
        plot(ax, [xc, xc], [lq(1), lq(5)], "-", "Color", pal.K, "LineWidth", 1.0);
        patch(ax, [xc - boxHalfW, xc + boxHalfW, xc + boxHalfW, xc - boxHalfW], ...
            [lq(2), lq(2), lq(4), lq(4)], ...
            colMain, "FaceAlpha", 1.0, "EdgeColor", "none");
        fMed = interp1(yi, fKde, lq(3), "linear", 0.25);
        wMed = max(boxHalfW, violinHalfW * fMed);
        plot(ax, [xc - wMed, xc + wMed], [lq(3), lq(3)], "--", "Color", pal.K, "LineWidth", 0.5);

        % Individual 9-gas #1 optima on analyte tracks (all ^ triangle markers)
        if ~isempty(tr.gasMax)
            lgMax = log10(tr.gasMax);
            plot(ax, repmat(xc, size(lgMax)), lgMax, "^", "MarkerSize", 4.3, ...
                "MarkerFaceColor", pal.W, "MarkerEdgeColor", colTxt, "LineWidth", 0.85);
            [gMinV, iGMin] = min(tr.gasMax);
            [gMaxV, iGMax] = max(tr.gasMax);
            text(ax, xc + 0.14, log10(gMinV), gasChem(iGMin), ...
                "FontName", style.fontText, "FontSize", 6.5, "FontWeight", "normal", "Color", colTxt, ...
                "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
            text(ax, xc + 0.14, log10(gMaxV) + 0.05, gasChem(iGMax), ...
                "FontName", style.fontText, "FontSize", 6.5, "FontWeight", "normal", "Color", colTxt, ...
                "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
        end

        % Global #1 optimum marker (^ triangle) + value + bold metric name above
        plot(ax, xc, lOpt, "^", "MarkerSize", 5.6, ...
            "MarkerFaceColor", tr.colLight, "MarkerEdgeColor", colTxt, "LineWidth", 0.85);
        text(ax, xc, lOpt + 0.22, localFormatSI(tr.optMax), ...
            "FontName", style.fontText, "FontSize", 6.8, "FontWeight", "normal", "Color", colTxt, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", "Interpreter", "tex");
        text(ax, xc, lOpt + 0.62, tr.xLabel, ...
            "FontName", style.fontText, "FontSize", 8.0, "FontWeight", "bold", "Color", colTxt, ...
            "HorizontalAlignment", "center", "VerticalAlignment", "bottom", "Interpreter", "tex");
    end

    %% 6. Axes styling & major decade gridlines
    yticks(ax, 0:1:10);
    yticklabels(ax, arrayfun(@(p) sprintf("10^{%d}", p), 0:1:10, "UniformOutput", false));
    xticks(ax, []);
    xticklabels(ax, []);

    ax.YGrid = "on";
    ax.XGrid = "off";
    ax.GridColor = pal.K;
    ax.GridAlpha = 0.10;
    ax.GridLineStyle = "-";
    ax.TickLength = [0, 0];
    ax.Box = "on";
    ax.Layer = "top";
    ax.XAxis.TickLabelInterpreter = "tex";
    ax.YAxis.TickLabelInterpreter = "tex";

    ylabel(ax, "Enhancement Magnitude (Log_{10} Scale)", "Interpreter", "tex");

    % Right y-axis decade tick numbers
    axR = axes(fig, "Units", "normalized", "Position", ax.Position, ...
        "Color", "none", "YAxisLocation", "right", ...
        "XLim", [xMin, xMax], "YLim", [yMin, yMax], ...
        "XTick", [], "YTick", 0:1:10, ...
        "YTickLabel", arrayfun(@(p) sprintf("10^{%d}", p), 0:1:10, "UniformOutput", false), ...
        "TickLength", [0, 0], "Box", "off");
    axR.XAxis.Visible = "off";
    axR.YAxis.TickLabelInterpreter = "tex";
    axR.YAxis.Color = pal.K;

    % Super-title
    title(ax, "Full-Manifold Enhancement Distributions vs. Experimental SERS Metrology", ...
        "FontName", style.fontText, "FontSize", style.fontSize.title, ...
        "FontWeight", "bold", "Color", pal.K, "Interpreter", "none");

    %% 7. Family group labels directly below x-axis
    axGrp = axes(fig, "Units", "normalized", "Position", [0.080, 0.068, 0.855, 0.048], ...
        "Color", "none", "XLim", [xMin, xMax], "YLim", [0, 1], "Visible", "off");
    hold(axGrp, "on");

    text(axGrp, 1.80, 0.45, "Literature-Reported Metrics", "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
        "FontWeight", "normal", "Color", pal.G.G30, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    text(axGrp, 4.05, 0.45, "NPoM Hotspot", "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
        "FontWeight", "normal", "Color", pal.C.C40, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    text(axGrp, 6.45, 0.45, "NPoM 2D Surface (EE_{\itS})", "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
        "FontWeight", "normal", "Color", pal.A.A40, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    text(axGrp, 9.85, 0.45, "NPoM 3D Volume (EE_{\itV})", "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
        "FontWeight", "normal", "Color", pal.B.B40, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

    %% 8. Bottom horizontal legend (8 pt Regular via TeX interpreter)
    axLeg = axes(fig, "Units", "normalized", "Position", [0.080, 0.008, 0.895, 0.052], ...
        "Color", "none", "XLim", [0, 1], "YLim", [0, 1], "Visible", "off");
    hold(axLeg, "on");

    % 1. Symmetric PDF (50% transparent fill, no outline)
    patch(axLeg, [0.00, 0.024, 0.024, 0.00], [0.22, 0.22, 0.78, 0.78], pal.G.G60, ...
        "FaceAlpha", 0.50, "EdgeColor", "none");
    text(axLeg, 0.032, 0.50, "400k Surrogate PDF", "FontName", style.fontText, ...
        "FontSize", style.fontSize.legend, "FontWeight", "normal", "Color", pal.G.G20, ...
        "VerticalAlignment", "middle", "Interpreter", "tex");

    % 2. Upright IQR Box (opaque borderless) + 1.0pt Black Whisker + 0.5pt Dashed Median line
    plot(axLeg, [0.275, 0.275], [0.12, 0.88], "-", "Color", pal.K, "LineWidth", 1.0);
    patch(axLeg, [0.266, 0.284, 0.284, 0.266], [0.30, 0.30, 0.70, 0.70], pal.G.G60, ...
        "FaceAlpha", 1.0, "EdgeColor", "none");
    plot(axLeg, [0.261, 0.289], [0.50, 0.50], "--", "Color", pal.K, "LineWidth", 0.5);
    text(axLeg, 0.296, 0.50, "10–90%, IQR, Median", "FontName", style.fontText, ...
        "FontSize", style.fontSize.legend, "FontWeight", "normal", "Color", pal.G.G20, ...
        "VerticalAlignment", "middle", "Interpreter", "tex");

    % 3. Global Max (^ triangle)
    plot(axLeg, 0.610, 0.50, "^", "MarkerSize", 5.6, "MarkerFaceColor", pal.G.G80, "MarkerEdgeColor", pal.G.G30, "LineWidth", 0.85);
    text(axLeg, 0.622, 0.50, "Global Max", "FontName", style.fontText, ...
        "FontSize", style.fontSize.legend, "FontWeight", "normal", "Color", pal.G.G20, ...
        "VerticalAlignment", "middle", "Interpreter", "tex");

    % 4. 9-Gas Analyte Max (hollow ^ triangle)
    plot(axLeg, 0.745, 0.50, "^", "MarkerSize", 4.6, "MarkerFaceColor", pal.W, "MarkerEdgeColor", pal.G.G30, "LineWidth", 0.85);
    text(axLeg, 0.757, 0.50, "9-Gas Analyte Max", "FontName", style.fontText, ...
        "FontSize", style.fontSize.legend, "FontWeight", "normal", "Color", pal.G.G20, ...
        "VerticalAlignment", "middle", "Interpreter", "tex");

    %% 9. Apply style & export
    applyPubStyle(fig, style);
    ax.TickDir = "in";
    ax.TickLength = [0.008, 0.008];
    axR.TickDir = "in";
    axR.TickLength = [0.008, 0.008];
    drawnow;

    outPaths = exportPubFigure(fig, options.OutputDir, "metric-metrology-distributions", ...
        Resolution=style.dpi, ExportPdf=true, ExportPng=true);
    close(fig);
    fprintf("[metric-metrology-distributions] Exported to %s\n", options.OutputDir);
end

function s = localFormatSI(val)
    if val >= 1e8
        s = sprintf("%.0fM", val / 1e6);
    elseif val >= 1e7
        s = sprintf("%.1fM", val / 1e6);
    elseif val >= 1e6
        s = sprintf("%.2fM", val / 1e6);
    elseif val >= 1e5
        s = sprintf("%.0fK", val / 1e3);
    elseif val >= 1e4
        s = sprintf("%.1fK", val / 1e3);
    elseif val >= 1e3
        s = sprintf("%.2fK", val / 1e3);
    elseif val >= 100
        s = sprintf("%.0f", val);
    else
        s = sprintf("%.1f", val);
    end
end
