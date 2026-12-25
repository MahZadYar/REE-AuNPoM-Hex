function outPaths = generate_metric_landscape_slice_frame(options)
%generate_metric_landscape_slice_frame Render a Full-HD (1920x1080) dark-theme frame
%   from Database/database_Vis_dualframe.h5 for a single Raman shift slice.

    arguments
        options.DatabaseFile (1,1) string = "" %#ok<INUSA>
        options.H5File (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.ShiftCm1 (1,1) double {mustBeInRange(options.ShiftCm1, 0, 4200)} = 2000.0
        options.Metric (1,1) string {mustBeMember(options.Metric, ["Abs", "EF_max", "EE_V", "EE_S"])} = "EE_V"
        options.NumContourLevels (1,1) double {mustBePositive, mustBeInteger} = 25
        options.FrameWidthPx (1,1) double {mustBePositive, mustBeInteger} = 1920
        options.FrameHeightPx (1,1) double {mustBePositive, mustBeInteger} = 1080
        options.Dpi (1,1) double {mustBePositive} = 300
    end

    thisDir   = string(fileparts(mfilename("fullpath")));
    visDir    = fileparts(thisDir);
    sharedDir = fullfile(fileparts(visDir), "_shared");
    addpath(sharedDir);
    rootDir = findWorkspaceRoot(thisDir);

    if strlength(options.H5File) == 0
        options.H5File = fullfile(rootDir, "Database", "database_Vis_dualframe.h5");
    end
    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(visDir, "out");
    end
    if ~isfolder(options.OutputDir)
        mkdir(options.OutputDir);
    end

    style = getPubStyle(WidthPreset="double");
    pal   = style.palette;
    bgCol       = pal.G.G20;
    inkCol      = pal.G.G50;
    subTitleCol = pal.G.G80;
    style.backgroundColor = bgCol;
    style.axisColor       = inkCol;
    style.mutedTextColor  = pal.G.G70;
    style.gridColor       = pal.G.G40;

    discreteCmap = getAssteroidColormap(options.NumContourLevels);

    %% 1. Load metadata & single wavelength slice from dual-frame H5
    lamL     = double(h5readatt(options.H5File, '/', 'lambdaLaserNm'));
    uVec     = double(h5read(options.H5File, "/StaticLaser/u"));
    phiVec   = double(h5read(options.H5File, "/StaticLaser/phi"));
    lamAll   = double(h5read(options.H5File, "/StaticLaser/lambda"));
    shiftAll = double(h5read(options.H5File, "/StaticLaser/RamanShift"));
    nU = numel(uVec);
    nPhi = numel(phiVec);
    nG = nU * nPhi;

    [~, lamIdx] = min(abs(shiftAll - options.ShiftCm1));
    lamR = lamAll(lamIdx);
    shiftActual = shiftAll(lamIdx);

    dsS = "/StaticLaser/" + options.Metric;
    dsC = "/ComovingScattering/" + options.Metric;
    [colS, encMinS, encMaxS, ~] = localReadH5Slice(options.H5File, dsS, lamIdx, nG);
    [colC, encMinC, encMaxC, ~] = localReadH5Slice(options.H5File, dsC, lamIdx, nG);

    if options.Metric == "Abs"
        ZL = log10(min(max(reshape(colS, nPhi, nU), 1.0), 100.0));
        ZR = log10(min(max(reshape(colC, nPhi, nU), 1.0), 100.0));
        cLim = log10([1, 100]);
        metricName = pubMath("Abs", Weight="bold");
        cbarTitle  = pubMath("Abs", Weight="bold") + " (%)";
    else
        mS = reshape(colS, nPhi, nU); mS(mS <= 0) = NaN; ZL = log10(mS);
        mC = reshape(colC, nPhi, nU); mC(mC <= 0) = NaN; ZR = log10(mC);
        cLim = [min(encMinS, encMinC), max(encMaxS, encMaxC)];
        switch options.Metric
            case "EE_V"
                metricName = pubMath("EE_{\itV}", Weight="bold");
                cbarTitle  = pubMath("EE_{\itV}", Weight="bold");
            case "EE_S"
                metricName = pubMath("EE_{\itS}", Weight="bold");
                cbarTitle  = pubMath("EE_{\itS}", Weight="bold");
            case "EF_max"
                metricName = pubMath("\itE\rm^4_{max}", Weight="bold");
                cbarTitle  = pubMath("\itE\rm^4_{max}", Weight="bold");
        end
    end

    fileSlug = lower(options.Metric);
    if options.Metric == "EF_max"
        fileSlug = "e4_max";
    end

    uLim = [uVec(1), uVec(end)];
    phiLim = [phiVec(1), phiVec(end)];
    [~, idxMaxL] = max(ZL(:), [], "omitnan"); [rL, cL] = ind2sub(size(ZL), idxMaxL);
    [~, idxMaxR] = max(ZR(:), [], "omitnan"); [rR, cR] = ind2sub(size(ZR), idxMaxR);

    %% 2. Build Full-HD 16:9 Dark-Theme Figure (1920 x 1080 px at 300 DPI)
    widthCm  = options.FrameWidthPx  / options.Dpi * 2.54;
    heightCm = options.FrameHeightPx / options.Dpi * 2.54;

    fig = figure("Visible", "off", "Theme", "dark", "Color", bgCol, ...
        "Units", "centimeters", "Position", [1.0, 1.0, widthCm, heightCm]);

    if abs(shiftActual) <= 1e-6
        topTitle = metricName + " Laser-Line Slice";
    else
        topTitle = metricName + " Spectral Slice";
    end

    axTitle = axes(fig, "Position", [0.05, 0.915, 0.90, 0.065], "Visible", "off");
    xlim(axTitle, [0, 1]); ylim(axTitle, [0, 1]);
    text(axTitle, 0.5, 0.5, topTitle, ...
        "FontName", style.fontText, "FontSize", style.fontSize.title, "FontWeight", "bold", ...
        "Color", pal.W, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

    axPosL = [0.068, 0.245, 0.398, 0.605];
    axPosR = [0.488, 0.245, 0.418, 0.605];

    levelBounds = linspace(cLim(1), cLim(2), options.NumContourLevels + 1);
    uRA = 2.0 / sqrt(3.0);
    [ticksL, lblsL] = localTicksWithRA([0.6, 0.8, 1.0, 1.4, 1.6, 1.8], uRA);

    % --- Panel (a): Static Laser Frame ---
    axL = axes(fig, "Position", axPosL); hold(axL, "on");
    ZLclip = min(max(ZL, cLim(1), "includenan"), cLim(2), "includenan");
    [~, hCL] = contourf(axL, uVec, phiVec, ZLclip, levelBounds, "EdgeColor", "flat", "LineWidth", 0.2);
    hCL.HandleVisibility = "off"; colormap(axL, discreteCmap); clim(axL, cLim);
    localOverlayGuides(axL, uVec, phiLim, uRA, "L", pal, style);
    scatter(axL, uVec(cL), phiVec(rL), 48, "^", "LineWidth", 1.25, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.W, "MarkerEdgeAlpha", 0.50);
    xlim(axL, uLim); ylim(axL, phiLim); xticks(axL, ticksL); xticklabels(axL, lblsL); yticks(axL, 0.2:0.2:0.8);
    xlabel(axL, "{Laser-Scaled Period }P" + char(771) + "_{\itL}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", inkCol, "Interpreter", "tex");
    ylabel(axL, "{Packing Factor }" + char(966), ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", inkCol, "Interpreter", "tex");
    text(axL, 0.0, 1.02, "a", "Units", "normalized", "FontName", style.fontText, ...
        "FontSize", style.fontSize.title, "FontWeight", "bold", "Color", subTitleCol, "VerticalAlignment", "bottom");
    title(axL, "Static Laser Frame", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, "FontWeight", "bold", "Color", subTitleCol, "Interpreter", "tex");
    hold(axL, "off");

    % --- Panel (b): Co-Moving Scattering Frame ---
    axR = axes(fig, "Position", axPosR); hold(axR, "on");
    ZRclip = min(max(ZR, cLim(1), "includenan"), cLim(2), "includenan");
    [~, hCR] = contourf(axR, uVec, phiVec, ZRclip, levelBounds, "EdgeColor", "flat", "LineWidth", 0.2);
    hCR.HandleVisibility = "off"; colormap(axR, discreteCmap); clim(axR, cLim);
    localOverlayGuides(axR, uVec, phiLim, uRA, "R", pal, style);
    scatter(axR, uVec(cR), phiVec(rR), 48, "^", "LineWidth", 1.25, ...
        "MarkerFaceColor", "none", "MarkerEdgeColor", pal.W, "MarkerEdgeAlpha", 0.50);
    xlim(axR, uLim); ylim(axR, phiLim); xticks(axR, ticksL); xticklabels(axR, lblsL); yticks(axR, 0.2:0.2:0.8); yticklabels(axR, []);
    xlabel(axR, "{Scattering-Scaled Period }P" + char(771) + "_{\itR}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", inkCol, "Interpreter", "tex");
    text(axR, 0.0, 1.02, "b", "Units", "normalized", "FontName", style.fontText, ...
        "FontSize", style.fontSize.title, "FontWeight", "bold", "Color", subTitleCol, "VerticalAlignment", "bottom");
    title(axR, "Co-Moving Scattering Frame", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, "FontWeight", "bold", "Color", subTitleCol, "Interpreter", "tex");
    hold(axR, "off");

    % --- Right Vertical Colorbar & Full-Width Bottom Slider ---
    localDrawVerticalColorbar(fig, [0.918, 0.245, 0.018, 0.605], cLim, discreteCmap, cbarTitle, style, pal, inkCol);
    localDrawBottomSlider(fig, [0.068, 0.012, 0.838, 0.145], lamL, lamR, shiftActual, style, pal);

    applyPubStyle(fig, style);
    if isprop(fig, "Theme"), try, fig.Theme = "dark"; catch, end, end
    fig.Color = bgCol; axL.Position = axPosL; axR.Position = axPosR; axL.Color = bgCol; axR.Color = bgCol;
    axL.XLabel.FontWeight = "normal"; axL.YLabel.FontWeight = "normal"; axR.XLabel.FontWeight = "normal";

    baseName = sprintf("metric-landscape-slice-%s-%04d", fileSlug, round(shiftActual));
    outPng = fullfile(options.OutputDir, baseName + ".png");
    print(fig, outPng, "-dpng", sprintf("-r%d", round(options.Dpi)));
    close(fig);

    info = imfinfo(outPng);
    fprintf("[metric-landscape-slices] Exported %dx%d px -> %s\n", info.Width, info.Height, outPng);
    outPaths = struct("png", outPng, "width", info.Width, "height", info.Height, ...
        "lambdaR", lamR, "shiftCm1", shiftActual);
end

%% ========================================================================
function [colVec, minVal, maxVal, domain] = localReadH5Slice(h5File, dsPath, lamIdx, nColsAll)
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
    rawCol = h5read(h5File, dsPath, [1, lamIdx], [nColsAll, 1]);
    if stType == "log_uint16" && isfinite(minVal) && isfinite(maxVal)
        q = uint16(rawCol); nanM = (q == uint16(65535));
        Y = minVal + double(q) * ((maxVal - minVal) / 65534.0);
        if domain == "log10", colVec = 10 .^ Y; else, colVec = Y; end
        colVec(nanM) = NaN;
    else
        colVec = double(rawCol);
    end
end

function [ticksOut, lblsOut] = localTicksWithRA(baseTicks, uRA)
    [ticksOut, order] = sort([baseTicks, uRA]);
    baseLbls = arrayfun(@(v) sprintf("%.3g", v), baseTicks, "UniformOutput", true);
    allLbls  = [baseLbls, "RA"];
    lblsOut  = allLbls(order);
end

function localOverlayGuides(ax, uVec, phiLim, uRA, frameTag, pal, style)
    xline(ax, uRA, "--", "Color", [pal.W, 0.72], "LineWidth", 0.85, "HandleVisibility", "off");
    for dLam = [0.25, 0.50, 0.75, 1.00, 1.25, 1.50]
        fC = dLam ./ uVec;
        ok = (fC >= phiLim(1)) & (fC <= phiLim(2));
        if ~any(ok), continue; end
        plot(ax, uVec(ok), fC(ok), ":", "Color", [pal.W, 0.45], "LineWidth", 0.65, "HandleVisibility", "off");
        idxLast = find(ok, 1, "last");
        if abs(dLam - 0.25) < 1e-6
            lbl = "D" + char(771) + "_{" + frameTag + "} = 0.25";
            text(ax, uVec(idxLast) + 0.015, phiLim(1) + 0.010, lbl, ...
                "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "normal", ...
                "Color", pal.G.G50, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", ...
                "Interpreter", "tex");
        else
            text(ax, uVec(idxLast) - 0.015, fC(idxLast) + 0.012, sprintf("%.3g", dLam), ...
                "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "normal", ...
                "Color", pal.G.G50, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", ...
                "Interpreter", "tex");
        end
    end
end

function localDrawVerticalColorbar(fig, pos, cLim, cmap, titleStr, style, pal, inkCol)
    axCb = axes(fig, "Position", pos, "Tag", "colorbar_axes"); hold(axCb, "on");
    nC = size(cmap, 1); yVec = linspace(cLim(1), cLim(2), nC)';
    imagesc(axCb, [0, 1], yVec, yVec); set(axCb, "YDir", "normal");
    colormap(axCb, cmap); clim(axCb, cLim); xlim(axCb, [0, 1]); ylim(axCb, cLim);
    axCb.XTick = []; axCb.XColor = "none"; axCb.YAxisLocation = "right"; axCb.YColor = inkCol;
    axCb.Box = "off"; axCb.LineWidth = style.axisLineWidth; axCb.TickDir = "out"; axCb.TickLength = [0.020, 0.020];
    [ticks, tickLbls] = getLogColorbarTicks(cLim(1), cLim(2));
    yticks(axCb, ticks); yticklabels(axCb, tickLbls);
    axCb.TickLabelInterpreter = "tex"; axCb.FontName = style.fontText; axCb.FontSize = style.fontSize.cbarTick;
    rectangle(axCb, "Position", [0, cLim(1), 1, cLim(2) - cLim(1)], "EdgeColor", inkCol, "LineWidth", style.axisLineWidth);
    title(axCb, titleStr, "FontName", style.fontText, "FontSize", style.fontSize.cbarLabel, "FontWeight", "normal", "Color", pal.W, "Interpreter", "tex");
end

function localDrawBottomSlider(fig, pos, lamL, lamR, shiftActual, style, pal)
    axS = axes(fig, "Position", pos, "Visible", "off"); hold(axS, "on");
    xlim(axS, [0, 1]); ylim(axS, [0, 1]);
    x0 = 0.00; x1 = 1.00; yS = 0.50; nuMax = 4200.0;
    toX = @(nu) x0 + (x1 - x0) * (nu / nuMax);

    barH = 0.16;
    rectangle(axS, "Position", [x0, yS - barH/2, x1 - x0, barH], "FaceColor", pal.G.G30, "EdgeColor", "none");
    xCur = toX(shiftActual);
    if xCur > x0, rectangle(axS, "Position", [x0, yS - barH/2, xCur - x0, barH], "FaceColor", pal.G.G60, "EdgeColor", "none"); end

    analytes = {"SF_6", 774; "SO_2", 1151; "CO_2", 1388; "C_2H_2", 1974; "H_2S", 2617; "CH_4", 2917; "C_2H_4", 3021; "NH_3", 3337; "H_2O", 3657};
    for a = 1:size(analytes, 1)
        xa = toX(analytes{a, 2});
        plot(axS, [xa, xa], [yS - barH/2, yS + barH/2], "-", "Color", [pal.G.G20, 0.55], "LineWidth", 0.6);
        ha = "center"; xTxtA = xa;
        if analytes{a, 1} == "CH_4", ha = "right"; xTxtA = xa - 0.004;
        elseif analytes{a, 1} == "C_2H_4", ha = "left"; xTxtA = xa + 0.004; end
        text(axS, xTxtA, yS, analytes{a, 1}, "FontName", style.fontText, "FontSize", 5.5, "FontWeight", "bold", "Color", pal.G.G90, "HorizontalAlignment", ha, "VerticalAlignment", "middle", "Interpreter", "tex");
    end

    for nuT = 0:500:4000
        xk = toX(nuT);
        plot(axS, [xk, xk], [yS - barH/2 - 0.05, yS - barH/2], "-", "Color", pal.D.D60, "LineWidth", 0.70);
        text(axS, xk, yS - barH/2 - 0.07, sprintf("%d", nuT), "FontName", style.fontText, "FontSize", style.fontSize.min, "Color", pal.D.D60, "HorizontalAlignment", "center", "VerticalAlignment", "top");
    end
    for lamT = 800:50:1150
        xk = toX(1e7 * (1.0 / lamL - 1.0 / lamT));
        plot(axS, [xk, xk], [yS + barH/2, yS + barH/2 + 0.05], "-", "Color", pal.C.C50, "LineWidth", 0.70);
        text(axS, xk, yS + barH/2 + 0.07, sprintf("%d", lamT), "FontName", style.fontText, "FontSize", style.fontSize.min, "Color", pal.C.C50, "HorizontalAlignment", "center", "VerticalAlignment", "bottom");
    end

    plot(axS, xCur, yS, "o", "MarkerSize", 8.5, "LineWidth", 1.5, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.W);
    yLam = 0.90;
    xTxt = xCur;
    if abs(shiftActual) <= 1e-6
        lamLbl = sprintf("\\lambda_L = %.1f nm", lamL);
    else
        lamLbl = sprintf("\\lambda_R = %.1f nm", lamR);
    end
    text(axS, xTxt, yLam, lamLbl, "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.C.C70, "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Clipping", "off", "Interpreter", "tex");
    text(axS, xTxt, 0.08, sprintf("\\Delta\\nu = %.0f cm^{-1}", shiftActual), "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.D.D80, "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Clipping", "off", "Interpreter", "tex");
    hold(axS, "off");
end
