function outPaths = generate_dimensionless_dispersion(options)
%generate_dimensionless_dispersion Two-panel dimensionless (P/lambda, D/P) master dispersion figure.
%   Reads Database/database_Pred_spectral.h5 and Database/database.mat and exports
%   dimensionless-dispersion-prototype.{pdf,png} showing:
%     (a) Wavelength-averaged <Abs>(P/lambda, D/P) with 11 Abs_laser optima & white->black Stokes sweeps (0..4200 cm^-1)
%     (b) Wavelength-averaged <EF_max>(P/lambda, D/P) with 11 EF_max_laser optima & white->black Stokes sweeps (0..4200 cm^-1)

    arguments
        options.DatabaseFile (1,1) string = ""
        options.H5File (1,1) string = ""
        options.OutputDir (1,1) string = ""
    end

    thisDir   = string(fileparts(mfilename("fullpath")));
    sharedDir = fullfile(fileparts(fileparts(thisDir)), "_shared");
    addpath(sharedDir);
    rootDir = findWorkspaceRoot(thisDir);

    if strlength(options.DatabaseFile) == 0
        options.DatabaseFile = fullfile(rootDir, "Database", "database.mat");
    end
    if strlength(options.H5File) == 0
        options.H5File = fullfile(rootDir, "Database", "database_Pred_spectral.h5");
    end
    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(fileparts(thisDir), "out");
    end
    if ~isfolder(options.OutputDir)
        mkdir(options.OutputDir);
    end

    assteroidRoot = fullfile(rootDir, "Codebase", "ASSTEROID");
    if ~exist("computeOptimaRankingAndRegret", "file")
        addpath(assteroidRoot);
        setup_project;
    end
    addpath(fullfile(rootDir, "Deliverables", "Tables", "_shared"));

    style = getPubStyle(WidthPreset="double");
    pal   = style.palette;
    discreteCmap = getAssteroidColormap(25);

    fprintf("[dimensionless-dispersion] Loading database & H5 metadata...\n");
    S = load(options.DatabaseFile, "db");
    db = S.db;
    rankData = computeOptimaRankingAndRegret(DatabaseFile=options.DatabaseFile);

    pAll   = double(h5read(options.H5File, "/Pred/period")); pAll = pAll(:);
    rAll   = double(h5read(options.H5File, "/Pred/radius")); rAll = rAll(:);
    lamAll = double(h5read(options.H5File, "/Pred/lambda")); lamAll = lamAll(:);
    dAll   = 2.0 * rAll;

    pU = unique(pAll);
    dU = unique(dAll);
    [~, ip] = ismember(pAll, pU);
    [~, id] = ismember(dAll, dU);
    linIdx = sub2ind([numel(dU), numel(pU)], id, ip);
    nColsAll = numel(pAll);

    % Sample 20 wavelengths across [785, 1166.3] nm (0 to 4200 cm^-1)
    lamL = 785.0;
    lam4200 = 1e7 / (1e7 / lamL - 4200.0); % 1166.33 nm
    lamTargets = linspace(lamL, lam4200, 20);
    lamIdx = zeros(size(lamTargets));
    lamActual = zeros(size(lamTargets));
    for k = 1:numel(lamTargets)
        [~, idx] = min(abs(lamAll - lamTargets(k)));
        lamIdx(k) = idx;
        lamActual(k) = lamAll(idx);
    end

    % Dimensionless grid: u = P/lam in [0.40, 1.78], v = D/P in [0.10, 0.98]
    uVec = linspace(0.40, 1.78, 220);
    vVec = linspace(0.10, 0.98, 177);
    [Ug, Vg] = meshgrid(uVec, vVec);

    [Amean, Asd, AallValid] = localComputeDimlessMean(options.H5File, "/Pred/Abs",    lamIdx, lamActual, pU, dU, linIdx, nColsAll, Ug, Vg);
    [Emean, Esd, EallValid] = localComputeDimlessMean(options.H5File, "/Pred/EF_max", lamIdx, lamActual, pU, dU, linIdx, nColsAll, Ug, Vg);
    fprintf("[dimensionless-dispersion] Abs median SD = %.2f%% | log10(EF_max) median SD = %.3f dex\n", ...
        median(Asd(AallValid), "omitnan"), median(log10(max(Emean(EallValid)+Esd(EallValid),1)) - log10(max(Emean(EallValid),1)), "omitnan"));

    %% Build 2-Panel Figure (17.8 cm x 10.2 cm)
    fig = figure("Visible", "off", "Theme", "light", "Color", pal.W, ...
        "Units", "centimeters", "Position", [1.5, 1.5, style.widthsCm.double, 10.4]);

    % Two side-by-side panels + bottom colorbars
    axPosA = [0.062, 0.21, 0.415, 0.69];
    axPosB = [0.558, 0.21, 0.415, 0.69];

    panelsMeta = { ...
        struct("pos", axPosA, "tag", "a", "data", Amean, "cLim", log10([1, 100]), ...
               "cTicks", log10([1, 3, 10, 30, 100]), "cLbls", ["1", "3", "10^{1}", "30", "10^{2}"], ...
               "optMetric", "Abs_laser", "title", "Universal " + pubMath("\langleAbs\rangle_\lambda(\itP/\lambda, \itD/\itP)", Weight="bold") + " (%)"), ...
        struct("pos", axPosB, "tag", "b", "data", Emean, "cLim", [2.5, 8.2], ...
               "cTicks", [3, 4, 5, 6, 7, 8], "cLbls", ["10^{3}", "10^{4}", "10^{5}", "10^{6}", "10^{7}", "10^{8}"], ...
               "optMetric", "EF_max_laser", "title", "Universal " + pubMath("\langle\itE\rm^4_{max}\rangle_\lambda(\itP/\lambda, \itD/\itP)", Weight="bold")) ...
    };

    % Smooth white->black colormap for Stokes trajectories (0 -> 4200 cm^-1)
    nTraj = 60;
    nuTraj = linspace(0, 4200, nTraj);
    lamTraj = 1e7 ./ (1e7 / lamL - nuTraj);
    grayRamp = linspace(1, 0, nTraj)'; % 1 = white (0 cm^-1), 0 = black (4200 cm^-1)
    grayRGB  = [grayRamp, grayRamp, grayRamp];

    zones = string(rankData.zones(:));
    archMap = containers.Map(["0|1","1|0","1|1","1|2-","1|2+","1|3-","1|3+","2|2","2|3","2|4","2|5"], ...
                             ["A",  "B",  "C",  "E",   "F",   "I",   "H",   "D",  "G",  "J",  "K"]);
    axs = gobjects(1, 2);

    for pIdx = 1:2
        pm = panelsMeta{pIdx};
        ax = axes(fig, "Position", pm.pos);
        axs(pIdx) = ax;
        hold(ax, "on");

        Zlog = log10(max(pm.data, 1.0));
        Zlog(~isfinite(pm.data)) = NaN;
        Zclip = min(max(Zlog, pm.cLim(1), "includenan"), pm.cLim(2), "includenan");
        levels = linspace(pm.cLim(1), pm.cLim(2), 26);
        contourf(ax, uVec, vVec, Zclip, levels, "EdgeColor", "flat", "LineWidth", 0.2);
        colormap(ax, discreteCmap);
        clim(ax, pm.cLim);

        % Subtle 785 nm watershed borders mapped into (P/785, D/P)
        if isstruct(db.Basins) && isfield(db.Basins, "polygons") && ~isempty(db.Basins.polygons)
            for kPoly = 1:numel(db.Basins.polygons)
                pPoly = double(db.Basins.polygons(kPoly).P_nm(:));
                dPoly = 2 * double(db.Basins.polygons(kPoly).R_nm(:));
                [pSm, dSm] = localSmoothClosedPoly(pPoly, dPoly, 19);
                dSm = min(dSm, 0.98 * pSm);
                plot(ax, pSm / lamL, dSm ./ pSm, "-", ...
                    "Color", [pal.W, 0.35], "LineWidth", 0.45, "HandleVisibility", "off");
            end
        end

        % Extract the 11 optima for this panel's own metric from db.Optima.Sim
        optS = db.Optima.Sim;
        p0 = nan(11, 1); d0 = nan(11, 1); vOpt = nan(11, 1);
        for z = 1:11
            hit = (string(optS.optimizedMetric(:)) == pm.optMetric) & (string(optS.basinTag(:)) == archMap(zones(z)));
            idxH = find(hit, 1);
            if ~isempty(idxH)
                p0(z) = double(optS.period(idxH));
                d0(z) = 2 * double(optS.radius(idxH));
                vOpt(z) = double(optS.(pm.optMetric)(idxH));
            end
        end
        maxV = max(vOpt, [], "omitnan");
        [~, rnkOrder] = sort(vOpt, "descend", "MissingPlacement", "last");
        rnkVec = nan(11, 1);
        rnkVec(rnkOrder) = 1:11;

        u0 = p0 / lamL;
        v0 = d0 ./ p0;

        % Draw white->black Stokes shift trajectory (0 -> 4200 cm^-1) from EVERY optimum
        for z = 1:11
            if ~isfinite(u0(z)), continue; end
            uTraj = p0(z) ./ lamTraj;
            % Thin mid-gray casing so both white start and black tip stay visible
            plot(ax, [uTraj(1), uTraj(end)], [v0(z), v0(z)], "-", "Color", pal.G.G50, "LineWidth", 2.0);
            for s = 1:(nTraj - 1)
                plot(ax, uTraj(s:s+1), [v0(z), v0(z)], "-", "Color", grayRGB(s, :), "LineWidth", 1.25);
            end
            % Black arrowhead tip at 4200 cm^-1
            plot(ax, uTraj(end), v0(z), "<", "MarkerSize", 3.6, "MarkerFaceColor", pal.K, ...
                "MarkerEdgeColor", pal.G.G60, "LineWidth", 0.45);
        end

        % Plot hollow white markers (^ = #1, v = <=5% tie, o = basin opt) + labels
        for z = 1:11
            if ~isfinite(u0(z)), continue; end
            relDrop = (maxV - vOpt(z)) / maxV * 100.0;
            if rnkVec(z) == 1
                mShp = "^"; mSz = 6.2;
            elseif relDrop <= 5.0
                mShp = "v"; mSz = 5.6;
            else
                mShp = "o"; mSz = 4.3;
            end
            plot(ax, u0(z), v0(z), mShp, "MarkerSize", mSz, "LineWidth", 0.95, ...
                "MarkerFaceColor", "none", "MarkerEdgeColor", pal.W);
            [duLbl, dvLbl, ha, va] = localLabelOffsetDimless(zones(z));
            localHaloText(ax, u0(z) + duLbl, v0(z) + dvLbl, zones(z), ha, va, style.fontText, 6.0, pal.W, pal.K);
        end

        xlim(ax, [0.40, 1.78]);
        ylim(ax, [0.10, 0.98]);
        xticks(ax, 0.5:0.25:1.75);
        yticks(ax, 0.2:0.2:0.8);
        if pIdx == 2
            yticklabels(ax, []);
        else
            ylabel(ax, "Aspect Ratio " + pubMath("\itD/\itP", Weight="bold"), ...
                "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "bold", "Color", pal.K);
        end
        xlabel(ax, "Normalized Period " + pubMath("\itP/\lambda", Weight="bold"), ...
            "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "bold", "Color", pal.K);
        text(ax, 0.43, 0.955, pm.tag, "FontName", style.fontText, "FontSize", style.fontSize.title, ...
            "FontWeight", "bold", "Color", pal.W, "HorizontalAlignment", "left", "VerticalAlignment", "top");
        title(ax, pm.title, "FontName", style.fontText, "FontSize", style.fontSize.title, ...
            "FontWeight", "bold", "Color", pal.K);
    end

    % Bottom colorbars: (left) <Abs>, (center) Stokes shift white->black, (right) <EF_max>
    localDrawHBar(fig, [0.062, 0.055, 0.25, 0.022], panelsMeta{1}.cLim, discreteCmap, ...
        panelsMeta{1}.cTicks, panelsMeta{1}.cLbls, pubMath("\langleAbs\rangle_\lambda", Weight="bold") + " (%)", style, pal);
    localDrawHBar(fig, [0.380, 0.055, 0.24, 0.022], [0, 4200], grayRGB, ...
        [0, 1000, 2000, 3000, 4200], ["0", "1000", "2000", "3000", "4200"], ...
        "Stokes Shift " + pubMath("\Delta\nu", Weight="bold") + " (" + pubMath("cm^{-1}", Weight="bold") + ")", style, pal);
    localDrawHBar(fig, [0.695, 0.055, 0.275, 0.022], panelsMeta{2}.cLim, discreteCmap, ...
        panelsMeta{2}.cTicks, panelsMeta{2}.cLbls, pubMath("\langle\itE\rm^4_{max}\rangle_\lambda", Weight="bold"), style, pal);

    applyPubStyle(fig, style);
    axs(1).Position = axPosA;
    axs(2).Position = axPosB;

    outPaths = exportPubFigure(fig, options.OutputDir, "dimensionless-dispersion-prototype", ...
        Resolution=style.dpi, ContentType="vector");
    close(fig);
    fprintf("[dimensionless-dispersion] Exported -> %s\n", outPaths.png);
end

function [meanMap, sdMap, allValid] = localComputeDimlessMean(h5File, dsPath, lamIdx, lamActual, pU, dU, linIdx, nColsAll, Ug, Vg)
    info = h5info(h5File, dsPath);
    minVal = NaN; maxVal = NaN; domain = "linear"; stType = "raw";
    for a = 1:numel(info.Attributes)
        switch string(info.Attributes(a).Name)
            case "storageType", stType = lower(strtrim(string(info.Attributes(a).Value)));
            case "domain",      domain = lower(strtrim(string(info.Attributes(a).Value)));
            case "minVal",      minVal = double(info.Attributes(a).Value);
            case "maxVal",      maxVal = double(info.Attributes(a).Value);
        end
    end

    stack = NaN(size(Ug, 1), size(Ug, 2), numel(lamIdx));
    for k = 1:numel(lamIdx)
        rawCol = h5read(h5File, dsPath, [1, lamIdx(k)], [nColsAll, 1]);
        if stType == "log_uint16" && isfinite(minVal) && isfinite(maxVal)
            q = uint16(rawCol); nanM = (q == uint16(65535));
            Y = minVal + double(q) * ((maxVal - minVal) / 65534.0);
            if domain == "log10", colVec = 10 .^ Y; else, colVec = Y; end
            colVec(nanM) = NaN;
        else
            colVec = double(rawCol);
        end
        Zgrid = NaN(numel(dU), numel(pU));
        Zgrid(linIdx) = colVec;
        F = griddedInterpolant({dU, pU}, Zgrid, "linear", "none");

        lamNm = lamActual(k);
        Pnm = Ug * lamNm;
        Dnm = Vg .* Pnm;
        valid = (Pnm >= pU(1)) & (Pnm <= pU(end)) & (Dnm >= dU(1)) & (Dnm <= min(dU(end), 0.98 * Pnm));
        tmp = NaN(size(Ug));
        tmp(valid) = F(Dnm(valid), Pnm(valid));
        stack(:, :, k) = tmp;
    end
    meanMap  = mean(stack, 3, "omitnan");
    sdMap    = std(stack, 0, 3, "omitnan");
    allValid = all(isfinite(stack), 3);
end

function localDrawHBar(fig, pos, cLim, cmap, ticks, tickLbls, titleStr, style, pal)
    axCb = axes(fig, "Position", pos);
    hold(axCb, "on");
    xVec = linspace(cLim(1), cLim(2), size(cmap, 1));
    imagesc(axCb, xVec, [0, 1], xVec);
    colormap(axCb, cmap);
    clim(axCb, cLim);
    xlim(axCb, cLim);
    ylim(axCb, [0, 1]);
    axCb.YTick = []; axCb.YColor = "none";
    axCb.XColor = pal.K; axCb.Box = "off";
    axCb.LineWidth = style.axisLineWidth;
    axCb.TickDir = "out"; axCb.TickLength = [0.025, 0.025];
    xticks(axCb, ticks);
    xticklabels(axCb, tickLbls);
    axCb.TickLabelInterpreter = "tex";
    axCb.FontName = style.fontText;
    axCb.FontSize = style.fontSize.cbarTick;
    rectangle(axCb, "Position", [cLim(1), 0, cLim(2) - cLim(1), 1], ...
        "EdgeColor", pal.K, "LineWidth", style.axisLineWidth);
    title(axCb, titleStr, "FontName", style.fontText, ...
        "FontSize", style.fontSize.cbarLabel, "FontWeight", "bold", "Color", pal.K, "Interpreter", "tex");
end

function [du, dv, ha, va] = localLabelOffsetDimless(z)
    switch string(z)
        case "0|1",  du =  0.00; dv = -0.04; ha = "center"; va = "top";
        case "1|0",  du =  0.03; dv =  0.00; ha = "left";   va = "middle";
        case "1|1",  du =  0.03; dv =  0.00; ha = "left";   va = "middle";
        case "1|2-", du =  0.03; dv = -0.01; ha = "left";   va = "top";
        case "1|2+", du = -0.03; dv =  0.02; ha = "right";  va = "bottom";
        case "1|3-", du =  0.03; dv =  0.00; ha = "left";   va = "middle";
        case "1|3+", du = -0.03; dv =  0.02; ha = "right";  va = "bottom";
        case "2|2",  du =  0.03; dv =  0.00; ha = "left";   va = "middle";
        case "2|3",  du =  0.03; dv = -0.02; ha = "left";   va = "top";
        case "2|4",  du = -0.03; dv =  0.00; ha = "right";  va = "middle";
        case "2|5",  du = -0.03; dv = -0.01; ha = "right";  va = "top";
        otherwise,   du =  0.03; dv =  0.00; ha = "left";   va = "middle";
    end
end

function localHaloText(ax, x, y, strVal, ha, va, fontName, fontSize, txtClr, haloClr)
    dx = 0.0035; dy = 0.0035;
    for d = [-dx, 0; dx, 0; 0, -dy; 0, dy]'
        text(ax, x + d(1), y + d(2), strVal, "FontName", fontName, "FontSize", fontSize, ...
            "FontWeight", "bold", "Color", haloClr, "HorizontalAlignment", ha, "VerticalAlignment", va);
    end
    text(ax, x, y, strVal, "FontName", fontName, "FontSize", fontSize, ...
        "FontWeight", "bold", "Color", txtClr, "HorizontalAlignment", ha, "VerticalAlignment", va);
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
