function outPaths = generate_adaptive_sampling_vs_surrogate(options)
%generate_adaptive_sampling_vs_surrogate Side-by-side comparison of ~6k adaptively
%   sampled full-wave 3D FEM points (Voronoi tessellation) vs. smooth 400,000-point
%   dual-frame neural surrogate prediction for EE_V^broad ([100, 4200] cm^-1).

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.WidthCm (1,1) double {mustBePositive} = 16.2
        options.HeightCm (1,1) double {mustBePositive} = 7.4
        options.NumContourLevels (1,1) double {mustBePositive, mustBeInteger} = 25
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

    fprintf("[adaptive-sampling-vs-surrogate] Loading %s...\n", options.DatabaseFile);
    S  = load(options.DatabaseFile, "db");
    db = S.db;

    lamL = 785.0;

    %% 1. Extract adaptive FEM samples (db.Sim)
    sim  = db.Sim;
    pSim = double(sim.period(:));
    dSim = 2.0 * double(sim.radius(:));
    uSim = pSim / lamL;
    fSim = dSim ./ pSim;
    vSim = double(sim.EE_V_broad(:));
    okSim = isfinite(uSim) & isfinite(fSim) & isfinite(vSim) & (vSim > 0);
    uSim = uSim(okSim);
    fSim = fSim(okSim);
    vSim = vSim(okSim);
    nSim = numel(vSim);

    %% 2. Extract dense 400,000-point surrogate grid (db.Pred) over [100, 4200] cm^-1
    pred  = db.Pred;
    rsAll = double(pred.RamanShift(:)');
    bwIdx = find((rsAll >= 100) & (rsAll <= 4200));
    rsBw  = rsAll(bwIdx);
    eevBw = double(SpectralStorage.readColumns(pred.EE_V, bwIdx));
    vPred = trapz(rsBw, eevBw, 2) ./ (rsBw(end) - rsBw(1));

    uPred  = round(double(pred.period(:)) / lamL, 9);
    fPred  = round((2.0 * double(pred.radius(:))) ./ double(pred.period(:)), 9);
    uPredU = unique(uPred);
    fPredU = unique(fPred);
    [~, iu]  = ismember(uPred, uPredU);
    [~, ifp] = ismember(fPred, fPredU);
    Zpred = nan(numel(fPredU), numel(uPredU));
    Zpred(sub2ind(size(Zpred), ifp, iu)) = log10(max(vPred, 1e-6));

    %% 3. Build shared display grid [0.70, 1.80] x [0.10, 0.98]
    uPlot = linspace(0.70, 1.80, 600);
    fPlot = linspace(0.10, 0.98, 460);
    [Ug, Fg] = meshgrid(uPlot, fPlot);

    % Voronoi (nearest-neighbor) tessellation of adaptive FEM points in (u, f)
    Fnn = scatteredInterpolant(uSim, fSim, log10(max(vSim, 1e-6)), "nearest", "nearest");
    Zvor = Fnn(Ug, Fg);
    % Mask strictly outside physical FEM sweep bounds (P <= 1400 nm, D >= 100 nm)
    Pg = Ug * lamL;
    Dg = Fg .* Pg;
    inFemBox = (Pg >= 400) & (Pg <= 1400) & (Dg >= 100) & (Fg <= 0.98);
    Zvor(~inFemBox) = NaN;

    % Smooth surrogate surface on same window
    Zsurr = interp2(uPredU, fPredU, Zpred, Ug, Fg, "linear");

    % Shared log10 color limits across both panels
    validAll = [Zvor(isfinite(Zvor)); Zsurr(isfinite(Zsurr))];
    cLim = [prctile(validAll, 0.2), max(validAll)];
    cLim(1) = max(0.0, floor(cLim(1) * 10) / 10);

    %% 4. Typography & Unicode tokens
    lamUni   = string(char(955));
    phiUni   = string(char(966));
    tildeUni = string(char(771));
    pTilL    = "P" + tildeUni + "_{\itL}";
    dTilL    = "D" + tildeUni + "_{\itL}";

    %% 5. Build figure (16.2 cm x 8.4 cm)
    fig = figure("Visible", "off", "Color", "w", ...
        "Units", "centimeters", "Position", [2, 2, options.WidthCm, options.HeightCm]);
    cmap = getAssteroidColormap(256);

    leftM  = 0.072;
    rightM = 0.125;
    gapX   = 0.026;
    wPanel = (1.0 - leftM - rightM - gapX) / 2.0;
    botM   = 0.145;
    topM   = 0.085;
    hPanel = 1.0 - botM - topM;

    % --- Panel (a): Adaptive FEM Voronoi Tessellation ---
    axA = axes(fig, "Units", "normalized", "Position", [leftM, botM, wPanel, hPanel]);
    hold(axA, "on");
    hImg = imagesc(axA, uPlot, fPlot, Zvor);
    set(hImg, "AlphaData", double(isfinite(Zvor)));
    set(axA, "YDir", "normal", "Color", [0.933 0.933 0.933]); % OKHSL G95 (#eeeeee)
    colormap(axA, cmap);
    clim(axA, cLim);

    % 0.2pt 50% transparent black dots at the adaptive FEM sampling points
    inPlot = (uSim >= 0.70) & (uSim <= 1.80) & (fSim >= 0.10) & (fSim <= 0.98);
    scatter(axA, uSim(inPlot), fSim(inPlot), 0.25, [0 0 0], "filled", ...
        "MarkerFaceAlpha", 0.50, "MarkerEdgeColor", "none");

    % Subtle dashed boundary of FEM sampling domain (D = 100 nm & P = 1400 nm)
    uD100 = linspace(0.70, 1400 / lamL, 200);
    fD100 = (100 / lamL) ./ uD100;
    plot(axA, uD100, fD100, "--", "Color", [1 1 1 0.55], "LineWidth", 0.5);
    plot(axA, [1400/lamL, 1400/lamL], [100/1400, 0.98], "--", "Color", [1 1 1 0.55], "LineWidth", 0.5);

    localStyleLandscapeAxes(axA, pal, false, true, false, pTilL, dTilL, lamUni, phiUni);
    title(axA, sprintf("Adaptive FEM Sampling (Voronoi, N = %s)", localFmtInt(nSim)), ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "bold", "Color", pal.K);
    text(axA, 0.0, 1.025, "(a)", "Units", "normalized", ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "bold", ...
        "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Color", pal.K);

    % --- Panel (b): Smooth 400,000-Point Neural Surrogate (continuous colormap) ---
    axB = axes(fig, "Units", "normalized", "Position", [leftM + wPanel + gapX, botM, wPanel, hPanel]);
    hold(axB, "on");
    imagesc(axB, uPlot, fPlot, Zsurr);
    set(axB, "YDir", "normal");
    colormap(axB, cmap);
    clim(axB, cLim);

    localStyleLandscapeAxes(axB, pal, true, false, true, pTilL, dTilL, lamUni, phiUni);
    title(axB, "Dual-Frame Neural Surrogate (400,000 Grid)", ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "bold", "Color", pal.K);
    text(axB, 0.0, 1.025, "(b)", "Units", "normalized", ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "bold", ...
        "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Color", pal.K);

    % Shared x-axis label centered across both panels
    annotation(fig, "textbox", [leftM, 0.015, 2*wPanel + gapX, 0.055], ...
        "String", "Laser-Scaled Period " + pTilL + " (" + lamUni + "_{\itL} = 785 nm)", ...
        "EdgeColor", "none", "HorizontalAlignment", "center", "VerticalAlignment", "middle", ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "normal", "Color", pal.K, ...
        "Interpreter", "tex");

    % --- Shared Vertical Colorbar to the right of Panel (b), height-aligned ---
    cbW = 0.020;
    cbX = leftM + 2*wPanel + gapX + 0.014;
    cbAx = axes(fig, "Units", "normalized", "Position", [cbX, botM, cbW, hPanel], ...
        "Tag", "colorbar_axes");
    cbImg = linspace(cLim(1), cLim(2), 256)';
    imagesc(cbAx, [0 1], cbImg, cbImg);
    colormap(cbAx, cmap);
    clim(cbAx, cLim);
    set(cbAx, "XTick", [], "YDir", "normal", "YAxisLocation", "right", ...
        "Box", "on", "LineWidth", 0.5, ...
        "XColor", pal.K, "YColor", pal.K, "TickDir", "in", "TickLength", [0.015 0.015], ...
        "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal");
    [tVals, tLbls] = getLogColorbarTicks(cLim(1), cLim(2), MaxTicks=6);
    set(cbAx, "YTick", tVals, "YTickLabel", tLbls);
    ylabel(cbAx, "Broadband EE_{\itV}^{broad} ([100, 4200] cm^{-1})", ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "normal", "Color", pal.K);

    % Apply publication style & re-lock vertical colorbar height to Panel (b)
    applyPubStyle(fig, style);
    drawnow;
    pB = axB.Position;
    cbAx.Position = [pB(1) + pB(3) + 0.014, pB(2), cbW, pB(4)];

    % Export PDF + 300 DPI PNG
    outPaths = exportPubFigure(fig, options.OutputDir, "adaptive-sampling-vs-surrogate");
    close(fig);
    fprintf("[adaptive-sampling-vs-surrogate] Exported:\n  PDF: %s\n  PNG: %s\n", outPaths.pdf, outPaths.png);
end

function localStyleLandscapeAxes(ax, pal, showDLabels, showYLabel, showRALabel, ~, dTilL, ~, phiUni)
    xlim(ax, [0.70, 1.80]);
    ylim(ax, [0.10, 0.98]);
    xticks(ax, 0.8:0.2:1.6);
    yticks(ax, 0.2:0.2:0.8);

    set(ax, "Box", "on", "Layer", "top", "LineWidth", 0.5, ...
        "XColor", pal.K, "YColor", pal.K, ...
        "XGrid", "on", "YGrid", "on", ...
        "GridColor", pal.K, "GridAlpha", 0.10, "GridLineStyle", "-", ...
        "TickDir", "in", "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal");

    if showYLabel
        ylabel(ax, "Packing Factor " + phiUni, ...
            "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "normal", "Color", pal.K);
        set(ax, "TickLength", [0.015 0.015]);
    else
        yticklabels(ax, []);
        set(ax, "TickLength", [0.015 0.015]);
    end

    % Rayleigh anomaly guide RA_L at 2/sqrt(3)
    raX = 2.0 / sqrt(3.0);
    xline(ax, raX, "--", "Color", pal.D70, "Alpha", 0.75, "LineWidth", 0.5);
    if showRALabel
        text(ax, raX + 0.018, 0.135, "RA_{\itL}", ...
            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
            "Color", pal.D70, "HorizontalAlignment", "left", "VerticalAlignment", "bottom");
    end

    % Constant D_tilde_L hyperbolas (0.25 .. 1.50)
    dLevels = [0.25, 0.50, 0.75, 1.00, 1.25, 1.50];
    uLine = linspace(0.70, 1.80, 200);
    for k = 1:numel(dLevels)
        dVal = dLevels(k);
        fLine = dVal ./ uLine;
        vis = (fLine >= 0.10) & (fLine <= 0.98);
        if any(vis)
            plot(ax, uLine(vis), fLine(vis), "-", "Color", [1 1 1 0.25], "LineWidth", 0.5);
            if showDLabels
                fAtRight = dVal / 1.80;
                if fAtRight >= 0.11 && fAtRight <= 0.96
                    if k == 1
                        hEq = text(ax, 1.785, fAtRight + 0.012, " = 0.25", ...
                            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
                            "Color", [1 1 1], "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                            "Interpreter", "none");
                        extEq = hEq.Extent;
                        hSub = text(ax, extEq(1) + 0.002, fAtRight + 0.006, "L", ...
                            "FontName", "Fira Sans", "FontSize", 6.0, "FontWeight", "normal", "FontAngle", "italic", ...
                            "Color", [1 1 1], "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                            "Interpreter", "none");
                        extSub = hSub.Extent;
                        hPre = text(ax, extSub(1) + 0.002, fAtRight + 0.012, "D" + char(771), ...
                            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
                            "Color", [1 1 1], "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                            "Interpreter", "none");
                        setTextAlpha(hEq,  0.50);
                        setTextAlpha(hSub, 0.50);
                        setTextAlpha(hPre, 0.50);
                    else
                        hT = text(ax, 1.785, fAtRight + 0.012, sprintf("%g", dVal), ...
                            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", ...
                            "Color", [1 1 1], "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                            "Interpreter", "none");
                        setTextAlpha(hT, 0.50);
                    end
                end
            end
        end
    end
end

function s = localFmtInt(n)
    str = sprintf("%d", round(n));
    s = regexprep(str, "(\d)(?=(\d{3})+$)", "$1,");
end
