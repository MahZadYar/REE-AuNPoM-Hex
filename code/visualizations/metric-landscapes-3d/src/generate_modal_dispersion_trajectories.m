function out = generate_modal_dispersion_trajectories(options)
%generate_modal_dispersion_trajectories Generate 2D publication vector figure of 3D modal dispersion & inter-basin hand-offs.
%   out = generate_modal_dispersion_trajectories() loads Database/database.mat and the
%   3D single-wavelength absorptance grid Abs(P, D, lambda) from
%   spectral_grid_pr2_lam22_matlab.mat (decoupled from any stationary 785 nm pump pillar)
%   to track each eigenmode across lambda in [785, 1152] nm (Delta_nu in [0, 4050] cm^-1)
%   and exports:
%     Deliverables/Visualizations/metric-landscapes-3d/out/modal-dispersion-trajectories.{pdf,png}
%
%   Layout (ACS 2-column width = 17.8 cm x 10.6 cm):
%     Panel (a) Left: Stationary 785 nm watershed basins (ghost pump backdrop) overlaid
%       with Stokes-shift-colored 3D dispersion trajectories & directional arrowheads
%       demonstrating 0|1 -> 1|2*, 1|0 -> 1|1, 1|1 -> 2|2, 1|2* -> 2|3, and 1|3* -> 2|4, 2|5.
%     Panel (b) Right: Inter-basin proximity profiles d_min(Delta_nu) across the 5 modal
%       hand-off pathways aligned against the 9 target gas Raman vibrational bands.

    arguments
        options.DatabaseFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.TrackMetric (1,1) string {mustBeMember(options.TrackMetric, ["EF_max", "Abs"])} = "EF_max"
        options.BackdropMetric (1,1) string {mustBeMember(options.BackdropMetric, ["EE_V_broad", "EE_V_laser"])} = "EE_V_broad"
        options.SaveFig (1,1) logical = false
    end

    thisDir   = string(fileparts(mfilename("fullpath")));
    visDir    = fileparts(thisDir);
    sharedDir = fullfile(fileparts(visDir), "_shared");
    addpath(sharedDir);

    rootDir = findWorkspaceRoot(thisDir);
    sharedTblDir = fullfile(rootDir, "Deliverables", "Tables", "_shared");
    addpath(sharedTblDir);

    if strlength(options.DatabaseFile) == 0
        options.DatabaseFile = fullfile(rootDir, "Database", "database.mat");
    end
    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(visDir, "out");
    end
    if ~isfolder(options.OutputDir)
        mkdir(options.OutputDir);
    end

    style = getPubStyle(WidthPreset="double");
    pal   = style.palette;
    cmap  = getAssteroidColormap(256);

    %% 1. Load Database, Stationary 785 nm Optima, and 3D Spectral Volume
    fprintf("[modal-dispersion-trajectories] Loading stationary optima & 3D volume...\n");
    S  = load(options.DatabaseFile, "db");
    db = S.db;
    rankData = computeOptimaRankingAndRegret(DatabaseFile=options.DatabaseFile);

    cachePath = fullfile(thisDir, ".cache", "spectral_grid_pr2_lam22_matlab.mat");
    if ~isfile(cachePath)
        altCache = fullfile(fileparts(visDir), "metric-landscapes-3d", "src", ".cache", "spectral_grid_pr2_lam22_matlab.mat");
        if isfile(altCache)
            cachePath = altCache;
        else
            buildMetricLandscapes3D(Metrics=["Abs", "EE_V"], Modes="iso_points");
            if isfile(altCache), cachePath = altCache; end
        end
    end
    V = load(cachePath);
    if ~isfield(V, options.TrackMetric)
        V = localAppendH5MetricToCache(V, cachePath, fullfile(rootDir, "Database", "database_Pred_spectral.h5"), options.TrackMetric);
    end
    Pvec = double(V.P(:));
    Dvec = double(V.D(:));
    Lvec = double(V.lambda(:));
    if max(Lvec) < 20, Lvec = Lvec * 1e3; end
    keepLam = (Lvec <= 1152);
    Lvec = Lvec(keepLam);
    nuVec = 1e7 * (1/785 - 1./Lvec);

    % Single-wavelength 3D volume (EF_max or Abs) decoupled from stationary 785 nm pump pillar
    trackVol = double(V.(options.TrackMetric)(:, :, keepLam));

    zones = rankData.zones;
    p0    = rankData.selfP(:, 2); % EE_V^L stationary optima
    d0    = rankData.selfD(:, 2);

    %% 2. Track Smooth Stokes Ridge Trajectories for Source Modes (0|1, 1|0, 1|1, 1|2-, 1|2+, 1|3-, 1|3+)
    [PP, DD] = ndgrid(Pvec, Dvec);
    nL = numel(Lvec);
    srcZones = 1:7; % 0|1, 1|0, 1|1, 1|2-, 1|2+, 1|3-, 1|3+
    trajP = nan(11, nL);
    trajD = nan(11, nL);

    for z = srcZones
        trajP(z, 1) = p0(z);
        trajD(z, 1) = d0(z);
        for k = 2:nL
            predP = trajP(z, k - 1) * (Lvec(k) / Lvec(k - 1));
            predD = trajD(z, k - 1) * (Lvec(k) / Lvec(k - 1));
            prP   = p0(z) * (Lvec(k) / 785.0);
            prD   = d0(z) * (Lvec(k) / 785.0);
            if prP > 1355 || prD > 1335 || predP > 1355 || predD > 1335
                break; % Stop cleanly before P=1400 / D=P boundary clipping hooks
            end
            m = (hypot(PP - predP, DD - predD) <= 16) & ...
                (hypot(PP - prP, DD - prD) <= 55) & ...
                (DD <= 0.980 * PP);
            sl = trackVol(:, :, k);
            vs = sl(m);
            if isempty(vs) || all(~isfinite(vs))
                break;
            end
            [~, im] = max(vs);
            pc = PP(m); dc = DD(m);
            if (prP > 1300 || prD > 1220) && hypot(pc(im), dc(im)) < hypot(trajP(z, k-1), trajD(z, k-1)) - 4
                break;
            end
            trajP(z, k) = pc(im);
            trajD(z, k) = dc(im);
        end
        % Smooth discretized 2 nm grid steps into C^1 dispersion curves
        valid = isfinite(trajP(z, :)) & isfinite(trajD(z, :));
        if nnz(valid) >= 7
            trajP(z, valid) = smoothdata(trajP(z, valid), "gaussian", 9);
            trajD(z, valid) = smoothdata(trajD(z, valid), "gaussian", 9);
            trajP(z, 1) = p0(z);
            trajD(z, 1) = d0(z);
        end
    end

    %% 3. Build 2-Panel Figure (17.8 cm x 11.4 cm)
    figW = style.widthsCm.double;
    figH = 11.4;
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 1.5, figW, figH]);

    % Panel positions (generous gutter for Panel b Y-labels and clean top margin for dual X-axis + title)
    xA = 0.066; wA = 0.440; yBot = 0.175; hMain = 0.675;
    xB = 0.622; wB = 0.358;

    %% Panel (a): 2D Map of Stationary Pump Basins + Outward-Sliding Stokes Trajectories
    axA = axes(fig, "Position", [xA, yBot, wA, hMain]);
    hold(axA, "on");

    % Soft desaturated ghost backdrop (EE_V_broad or EE_V_laser)
    predP = unique(double(db.Pred.period(:)));
    predD = unique(2 * double(db.Pred.radius(:)));
    [~, ip] = ismember(double(db.Pred.period(:)), predP);
    [~, id] = ismember(2 * double(db.Pred.radius(:)), predD);
    Zpump = nan(numel(predD), numel(predP));
    rv = double(db.Pred.(options.BackdropMetric)(:)); rv(rv <= 0) = NaN;
    Zpump(sub2ind(size(Zpump), id, ip)) = log10(rv);
    if options.BackdropMetric == "EE_V_broad"
        cLimPump = [0.6, 2.75];
    else
        cLimPump = [0.5, 3.7];
    end
    Zc = min(max(Zpump, cLimPump(1), "includenan"), cLimPump(2), "includenan");
    Zc(~isfinite(Zpump)) = NaN;
    ghostCmap = 0.24 * getAssteroidColormap(20) + 0.76 * repmat(pal.G.G98, 20, 1);
    contourf(axA, predP, predD, Zc, linspace(cLimPump(1), cLimPump(2), 21), "EdgeColor", "flat", "LineWidth", 0.2);
    colormap(axA, ghostCmap);
    clim(axA, cLimPump);

    % Stationary watershed boundaries
    if isstruct(db.Basins) && isfield(db.Basins, "polygons")
        for kp = 1:numel(db.Basins.polygons)
            [pSm, dSm] = localSmoothClosedPoly( ...
                double(db.Basins.polygons(kp).P_nm(:)), ...
                2 * double(db.Basins.polygons(kp).R_nm(:)), 19);
            dSm = min(dSm, pSm);
            plot(axA, pSm, dSm, "-", "Color", [pal.G.G50, 0.55], "LineWidth", 0.50);
        end
    end

    % Constant D/P scale-invariance guide rays
    for raySlope = [0.302, 0.588, 0.850]
        pRay = [420, 1400];
        dRay = raySlope * pRay;
        keepR = dRay <= 1400 & dRay >= 100;
        plot(axA, pRay(keepR), dRay(keepR), "--", "Color", [pal.G.G50, 0.55], "LineWidth", 0.55);
    end

    % Mask unphysical D > P upper-left triangle
    patch(axA, [400, 400, 1400], [400, 1400, 1400], pal.W, "EdgeColor", "none");
    plot(axA, [400, 1400], [400, 1400], "-", "Color", pal.G.G40, "LineWidth", 0.65);

    % Plot colored Stokes dispersion trajectories (dark casing + colormap ribbon segments + arrowheads)
    nuMaxScale = 4000.0;
    nC = size(cmap, 1);
    colorAtNu = @(nu) cmap(max(1, min(nC, round(1 + min(max(nu / nuMaxScale, 0), 1) * (nC - 1)))), :);

    for z = srcZones
        valid = find(isfinite(trajP(z, :)) & isfinite(trajD(z, :)));
        if numel(valid) < 4, continue; end
        px = trajP(z, valid);
        dy = trajD(z, valid);
        nu = nuVec(valid);

        % Crisp dark outer casing for universal contrast
        plot(axA, px, dy, "-", "Color", pal.K, "LineWidth", 2.35);
        for seg = 1:(numel(valid) - 1)
            segCol = colorAtNu(0.5 * (nu(seg) + nu(seg+1)));
            plot(axA, px(seg:seg+1), dy(seg:seg+1), "-", "Color", segCol, "LineWidth", 1.45);
        end

        % Directional arrowhead near trajectory tip (or mid-trajectory for long rays)
        iTip = numel(valid);
        iPrev = max(1, iTip - 4);
        localDrawArrowHead(axA, [px(iPrev), dy(iPrev)], [px(iTip), dy(iTip)], colorAtNu(nu(iTip)), pal.K, 18);
        if numel(valid) > 45
            iMid = round(0.52 * numel(valid));
            iMidPrev = max(1, iMid - 4);
            localDrawArrowHead(axA, [px(iMidPrev), dy(iMidPrev)], [px(iMid), dy(iMid)], colorAtNu(nu(iMid)), pal.K, 16);
        end
    end

    % Stationary 785 nm EE_V^L basin anchors + non-overlapping labels
    for z = 1:11
        if rankData.selfRank(z, 2) == 1
            mShp = "^"; mSz = 6.2;
        else
            mShp = "o"; mSz = 4.6;
        end
        plot(axA, p0(z), d0(z), mShp, "MarkerSize", mSz, "LineWidth", 1.0, ...
            "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K);
        [dpLbl, ddLbl, ha, va] = localLabelOffsetDisp(zones(z));
        localHaloText(axA, p0(z) + dpLbl, d0(z) + ddLbl, zones(z), ha, va, style.fontText, 6.4, pal.K, pal.W);
    end

    % Header & legend inside Panel (a) unphysical D > P triangle
    text(axA, 430, 1350, "a", "FontName", style.fontText, "FontSize", style.fontSize.title, ...
        "FontWeight", "bold", "Color", pal.K, "HorizontalAlignment", "left", "VerticalAlignment", "top");
    if options.TrackMetric == "EF_max"
        trackLblTex = "\itE\rm^4_{max}";
    else
        trackLblTex = "Abs";
    end
    if options.BackdropMetric == "EE_V_broad"
        bgDescTex = "Backdrop: EE_{V}^{broad} + 785 nm basins";
    else
        bgDescTex = "Backdrop: EE_{V}^{L} + 785 nm basins";
    end
    text(axA, 895, 1350, "3D Single-\lambda Modal Dispersion Rays (" + trackLblTex + ")", "FontName", style.fontText, ...
        "FontSize", style.fontSize.title, "FontWeight", "bold", "Color", pal.K, ...
        "HorizontalAlignment", "center", "VerticalAlignment", "top", "Interpreter", "tex");
    plot(axA, 445, 1205, "^", "MarkerSize", 5.8, "LineWidth", 0.95, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K);
    plot(axA, 472, 1205, "o", "MarkerSize", 4.4, "LineWidth", 0.90, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.K);
    text(axA, 492, 1205, "{}Stationary 785 nm basins (#1 / opt.)", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "Color", pal.G.G20, "HorizontalAlignment", "left", "VerticalAlignment", "middle");
    text(axA, 438, 1128, "{}" + bgDescTex, "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "Color", pal.G.G30, "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    text(axA, 438, 1058, "{}Dashed: constant {\itD}/{\itP} scale rays", "FontName", style.fontText, ...
        "FontSize", style.fontSize.min, "Color", pal.G.G30, "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");

    xlim(axA, [400, 1400]);
    ylim(axA, [100, 1400]);
    xticks(axA, 400:200:1400);
    yticks(axA, 200:200:1400);
    xlabel(axA, "Lattice Period " + pubMath("\itP", Weight="bold") + " (nm)", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "bold", "Color", pal.K);
    ylabel(axA, "Particle Diameter " + pubMath("\itD", Weight="bold") + " (nm)", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "bold", "Color", pal.K);
    axA.Box = "on";
    axA.LineWidth = style.axisLineWidth;

    % Horizontal Stokes Shift colorbar beneath Panel (a)
    axCb = axes(fig, "Position", [xA, 0.040, wA, 0.020]);
    hold(axCb, "on");
    nuRamp = linspace(0, nuMaxScale, nC);
    imagesc(axCb, nuRamp, [0, 1], nuRamp);
    colormap(axCb, cmap);
    clim(axCb, [0, nuMaxScale]);
    xlim(axCb, [0, nuMaxScale]);
    ylim(axCb, [0, 1]);
    axCb.YTick = []; axCb.YColor = "none"; axCb.XColor = pal.K;
    axCb.TickDir = "out"; axCb.TickLength = [0.02, 0.02];
    xticks(axCb, 0:1000:4000);
    xticklabels(axCb, ["0 (785 nm)", "1000", "2000", "3000", "4000"]);
    axCb.TickLabelInterpreter = "tex";
    axCb.FontName = style.fontText; axCb.FontSize = style.fontSize.cbarTick;
    rectangle(axCb, "Position", [0, 0, nuMaxScale, 1], "EdgeColor", pal.K, "LineWidth", style.axisLineWidth);
    title(axCb, "Trajectory Stokes Shift " + pubMath("\Delta\nu", Weight="bold") + " (cm^{-1})", ...
        "FontName", style.fontText, "FontSize", style.fontSize.cbarLabel, "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");

    %% Panel (b): Inter-Basin Hand-Off Proximity vs. Stokes Shift & Gas Vibrational Bands
    axB = axes(fig, "Position", [xB, yBot, wB, hMain]);
    hold(axB, "on");
    set(axB, "YDir", "reverse");
    xlim(axB, [0, 4200]);
    ylim(axB, [0.45, 5.55]);

    % 5 canonical hand-off pathways
    handoffs = [
        struct("src", [2],    "dst", [3],     "lbl", "1|0 \rightarrow 1|1",       "note", "1|1 shoulder (SF_6, C_2H_2, NH_3)")
        struct("src", [1],    "dst", [4, 5],  "lbl", "0|1 \rightarrow 1|2^{\pm}", "note", "Passive L+R (C_2H_2–C_2H_4)")
        struct("src", [6, 7], "dst", [10,11], "lbl", "1|3^{\pm} \rightarrow 2|4,5","note", "Mode-escape R (H_2S–H_2O)")
        struct("src", [4, 5], "dst", [9],     "lbl", "1|2^{\pm} \rightarrow 2|3", "note", "Bull's-eye L+R (NH_3, H_2O #1)")
        struct("src", [3],    "dst", [8],     "lbl", "1|1 \rightarrow 2|2",       "note", "Vaults 2|2 to #2 (H_2O)")
    ];

    % Vertical reference lines for key analyte Raman bands
    gasRefs = [
        struct("nu", 774,  "lbl", "SF_6")
        struct("nu", 1974, "lbl", "C_2H_2")
        struct("nu", 2617, "lbl", "H_2S")
        struct("nu", 2917, "lbl", "CH_4")
        struct("nu", 3337, "lbl", "NH_3")
        struct("nu", 3657, "lbl", "H_2O")
    ];
    for g = 1:numel(gasRefs)
        xline(axB, gasRefs(g).nu, ":", "Color", [pal.B.B50, 0.42], "LineWidth", 0.70);
        text(axB, gasRefs(g).nu, 5.48, pubMath(gasRefs(g).lbl), ...
            "FontName", style.fontText, "FontSize", 5.8, "Color", pal.B.B40, ...
            "Rotation", 90, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Interpreter", "tex");
    end

    % Plot proximity ribbon + collision diamond for each hand-off row
    for r = 1:5
        ho = handoffs(r);
        dCurve = inf(1, nL);
        for zs = ho.src
            for zd = ho.dst
                dPair = hypot(trajP(zs, :) - p0(zd), trajD(zs, :) - d0(zd));
                dCurve = min(dCurve, dPair);
            end
        end
        % Proximity score in [0, 1]: 1 when dist=0 nm, 0 when dist >= 180 nm
        prox = max(0, 1 - dCurve / 180.0);
        valid = isfinite(dCurve);
        nuV = nuVec(valid);
        prV = prox(valid);

        % Baseline track + filled proximity envelope
        plot(axB, [0, 4200], [r, r], "-", "Color", pal.G.G80, "LineWidth", 0.55);
        yBase = r + 0.30;
        yEnv  = yBase - 0.62 * prV;
        patch(axB, [nuV(:)', fliplr(nuV(:)')], [yEnv(:)', repmat(yBase, 1, numel(nuV))], ...
            pal.C.C70, "FaceAlpha", 0.35, "EdgeColor", pal.C.C50, "LineWidth", 0.95);

        % Mark exact closest collision point
        [minD, ik] = min(dCurve);
        nuCol = nuVec(ik);
        fprintf("  Handoff %-22s: dnu = %4.0f cm^-1 (lam = %6.1f nm), d_min = %5.1f nm\n", ...
            ho.lbl, nuCol, Lvec(ik), minD);
        yCol  = yBase - 0.62 * max(0, 1 - minD / 180.0);
        plot(axB, nuCol, yCol, "d", "MarkerSize", 5.4, ...
            "MarkerFaceColor", pal.B.B50, "MarkerEdgeColor", pal.K, "LineWidth", 0.55);
        text(axB, min(max(nuCol, 640), 3480), r - 0.35, ...
            sprintf("{}\\Delta\\nu=%.0f cm^{-1} (%.0f nm)", nuCol, minD), ...
            "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "bold", ...
            "Color", pal.K, "HorizontalAlignment", "center", "VerticalAlignment", "bottom", "Interpreter", "tex");
    end

    yticks(axB, 1:5);
    yticklabels(axB, arrayfun(@(h) pubMath(h.lbl, Weight="bold"), handoffs));
    axB.YAxis.TickLabelInterpreter = "tex";
    xticks(axB, 0:1000:4000);
    xticklabels(axB, arrayfun(@(v) "{}" + string(v), 0:1000:4000));
    xlabel(axB, "Stokes Raman Shift " + pubMath("\Delta\nu", Weight="bold") + " (" + pubMath("cm^{-1}", Weight="bold") + ")", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
    axB.Box = "on";
    axB.LineWidth = style.axisLineWidth;
    axB.TickDir = "out";

    % Top Wavelength axis on Panel (b)
    wlTicks = [800, 850, 900, 950, 1000, 1050, 1100, 1150];
    nuTicks = 1e7 * (1/785 - 1./wlTicks);
    axTopB = axes(fig, "Position", axB.Position, "XAxisLocation", "top", "YAxisLocation", "right", ...
        "Color", "none", "YTick", [], "XColor", pal.C.C50, "YColor", "none", "Box", "off");
    xlim(axTopB, [0, 4200]);
    xticks(axTopB, nuTicks);
    xticklabels(axTopB, arrayfun(@(w) "{}" + string(w), wlTicks));
    axTopB.TickDir = "out";
    xlabel(axTopB, "Stokes Wavelength " + pubMath("\lambda_{\itR}", Weight="bold") + " (nm)", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "bold", "Color", pal.C.C50, "Interpreter", "tex");

    annotation(fig, "textbox", [xB - 0.088, yBot + hMain + 0.095, 0.03, 0.04], ...
        "String", "b", "EdgeColor", "none", "FontName", style.fontText, ...
        "FontSize", style.fontSize.title, "FontWeight", "bold", "Color", pal.K);
    annotation(fig, "textbox", [xB, yBot + hMain + 0.095, wB, 0.04], ...
        "String", "Inter-Basin Hand-Off Collisions", "EdgeColor", "none", ...
        "HorizontalAlignment", "center", "FontName", style.fontText, ...
        "FontSize", style.fontSize.title, "FontWeight", "bold", "Color", pal.K);

    applyPubStyle(fig, style);
    axTopB.Color = "none"; axTopB.YColor = "none"; axTopB.XColor = pal.C.C50; axTopB.Box = "off";
    axA.Position = [xA, yBot, wA, hMain];
    axB.Position = [xB, yBot, wB, hMain];
    axTopB.Position = [xB, yBot, wB, hMain];

    figPath = "";
    if options.SaveFig
        figPath = fullfile(thisDir, "modal-dispersion-trajectories.fig");
    end
    out = exportPubFigure(fig, options.OutputDir, "modal-dispersion-trajectories", ...
        Resolution=style.dpi, FigFilePath=figPath, ContentType="vector");
    close(fig);
    fprintf("[modal-dispersion-trajectories] Exported -> %s\n", out.png);
end

%% ========================================================================
function localDrawArrowHead(ax, p1, p2, faceCol, edgeCol, headLenNm)
    v = p2 - p1;
    L = hypot(v(1), v(2));
    if L < 1e-6, return; end
    u = v / L;
    n = [-u(2), u(1)];
    w = 0.44 * headLenNm;
    tip  = p2;
    base = p2 - headLenNm * u;
    pts  = [tip; base + w * n; base - w * n];
    patch(ax, pts(:, 1), pts(:, 2), faceCol, "EdgeColor", edgeCol, "LineWidth", 0.55);
end

function [dp, dd, ha, va] = localLabelOffsetDisp(tag)
    switch string(tag)
        case "0|1",  dp = -14; dd = -32; ha = "center"; va = "top";
        case "1|0",  dp = -16; dd = -24; ha = "right";  va = "top";
        case "1|1",  dp =  22; dd = -14; ha = "left";   va = "middle";
        case "1|2-", dp =  22; dd = -16; ha = "left";   va = "top";
        case "1|2+", dp = -18; dd =  26; ha = "right";  va = "bottom";
        case "1|3-", dp =  24; dd = -12; ha = "left";   va = "middle";
        case "1|3+", dp = -16; dd =  28; ha = "right";  va = "bottom";
        case "2|2",  dp = -16; dd = -28; ha = "right";  va = "top";
        case "2|3",  dp =  22; dd = -22; ha = "left";   va = "top";
        case "2|4",  dp = -18; dd = -26; ha = "right";  va = "top";
        case "2|5",  dp = -20; dd =  22; ha = "right";  va = "bottom";
        otherwise,   dp =  18; dd =   0; ha = "left";   va = "middle";
    end
end

function localHaloText(ax, x, y, strVal, ha, va, fName, fSize, fgCol, bgCol)
    for off = [-2.2, 0; 2.2, 0; 0, -2.6; 0, 2.6]'
        text(ax, x + off(1), y + off(2), char(strVal), "FontName", fName, ...
            "FontSize", fSize, "FontWeight", "bold", "Color", bgCol, ...
            "HorizontalAlignment", ha, "VerticalAlignment", va, "Interpreter", "none");
    end
    text(ax, x, y, char(strVal), "FontName", fName, ...
        "FontSize", fSize, "FontWeight", "bold", "Color", fgCol, ...
        "HorizontalAlignment", ha, "VerticalAlignment", va, "Interpreter", "none");
end

function [xSm, ySm] = localSmoothClosedPoly(x, y, win)
    n = numel(x);
    if n < 5, xSm = x; ySm = y; return; end
    if x(1) == x(end) && y(1) == y(end)
        x = x(1:end-1); y = y(1:end-1); n = numel(x);
    end
    pad = min(win, n - 1);
    xSm = smoothdata([x(end-pad+1:end); x; x(1:pad)], "gaussian", win);
    ySm = smoothdata([y(end-pad+1:end); y; y(1:pad)], "gaussian", win);
    xSm = xSm(pad+1:pad+n); ySm = ySm(pad+1:pad+n);
    xSm(end+1) = xSm(1); ySm(end+1) = ySm(1);
end

function V = localAppendH5MetricToCache(V, cachePath, h5Path, metricName)
    pSub = double(V.P(:));
    rSub = double(V.D(:)) / 2.0;
    lamSub = double(V.lambda(:));
    pAll = double(h5read(h5Path, "/Pred/period")); pAll = pAll(:);
    rAll = double(h5read(h5Path, "/Pred/radius")); rAll = rAll(:);
    lamAll = double(h5read(h5Path, "/Pred/lambda")); lamAll = lamAll(:);
    [~, lamIdx] = ismember(round(lamSub, 4), round(lamAll, 4));
    [tfP, ip] = ismember(round(pAll, 6), round(pSub, 6));
    [tfR, ir] = ismember(round(rAll, 6), round(rSub, 6));
    keepCol = find(tfP & tfR);
    linPR = sub2ind([numel(pSub), numel(rSub)], ip(keepCol), ir(keepCol));
    dsPath = "/Pred/" + metricName;
    info = h5info(h5Path, dsPath);
    minVal = NaN; maxVal = NaN; domain = "linear"; stType = "raw";
    for a = 1:numel(info.Attributes)
        switch string(info.Attributes(a).Name)
            case "storageType", stType = lower(strtrim(string(info.Attributes(a).Value)));
            case "domain",      domain = lower(strtrim(string(info.Attributes(a).Value)));
            case "minVal",      minVal = double(info.Attributes(a).Value);
            case "maxVal",      maxVal = double(info.Attributes(a).Value);
        end
    end
    vol = nan(numel(pSub), numel(rSub), numel(lamSub), "single");
    nColsAll = numel(pAll);
    for k = 1:numel(lamIdx)
        raw = h5read(h5Path, dsPath, [1, lamIdx(k)], [nColsAll, 1]);
        if stType == "log_uint16" && isfinite(minVal) && isfinite(maxVal)
            q = uint16(raw); nanM = (q == uint16(65535));
            Y = minVal + double(q) * ((maxVal - minVal) / 65534.0);
            if domain == "log10", colVec = single(10 .^ Y); else, colVec = single(Y); end
            colVec(nanM) = NaN;
        else
            colVec = single(raw);
        end
        sl = nan(numel(pSub), numel(rSub), "single");
        sl(linPR) = colVec(keepCol);
        vol(:, :, k) = sl;
    end
    V.(metricName) = vol;
    save(cachePath, "-struct", "V", "-v7.3");
end
