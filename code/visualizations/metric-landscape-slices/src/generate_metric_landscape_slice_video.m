function outMp4 = generate_metric_landscape_slice_video(options)
%generate_metric_landscape_slice_video Render a Full-HD (1920x1080) MP4 sweep
%   across Raman shift [0, 4200] cm^-1 from Database/database_Vis_dualframe.h5
%   for a selected metric (EE_V, EE_S, EF_max, or Abs), plus 3s intro/outro holds
%   and an exported outro spectral-average PNG.

    arguments
        options.H5File (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.Metric (1,1) string {mustBeMember(options.Metric, ["Abs", "EF_max", "EE_V", "EE_S"])} = "EE_V"
        options.NumFrames (1,1) double {mustBePositive, mustBeInteger} = 500
        options.HoldFrames (1,1) double {mustBeNonnegative, mustBeInteger} = 200
        options.FrameRate (1,1) double {mustBePositive} = 60
        options.PreviewOutroOnly (1,1) logical = false
        options.PreviewFrameIdx (1,1) double {mustBeNonnegative, mustBeInteger} = 0
        options.Quality (1,1) double {mustBeInRange(options.Quality, 1, 100)} = 92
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

    %% 1. Load dual-frame H5 metadata & encodings
    lamL       = double(h5readatt(options.H5File, '/', 'lambdaLaserNm'));
    uVec       = double(h5read(options.H5File, "/StaticLaser/u"));
    phiVec     = double(h5read(options.H5File, "/StaticLaser/phi"));
    lambdaNm   = double(h5read(options.H5File, "/StaticLaser/lambda"));
    ramanShift = double(h5read(options.H5File, "/StaticLaser/RamanShift"));
    nU = numel(uVec);
    nPhi = numel(phiVec);
    nG = nU * nPhi;
    nL = numel(lambdaNm);

    dsS = "/StaticLaser/" + options.Metric;
    dsC = "/ComovingScattering/" + options.Metric;
    encS = localReadH5Encoding(options.H5File, dsS);
    encC = localReadH5Encoding(options.H5File, dsC);

    if options.Metric == "Abs"
        cLim = log10([1, 100]);
        metricName = pubMath("Abs", Weight="bold");
        cbarTitle  = pubMath("Abs", Weight="bold") + " (%)";
    else
        cLim = [min(encS.minVal, encC.minVal), max(encS.maxVal, encC.maxVal)];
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
    uRA = 2.0 / sqrt(3.0);
    ticksLR = [0.8, 1.0, 1.2, 1.4, 1.6, 1.8];
    lblsLR  = ["0.8", "1", "1.2", "1.4", "1.6", "1.8"];
    levelBounds = linspace(cLim(1), cLim(2), options.NumContourLevels + 1);

    widthCm  = options.FrameWidthPx  / options.Dpi * 2.54;
    heightCm = options.FrameHeightPx / options.Dpi * 2.54;

    outMp4 = fullfile(options.OutputDir, sprintf("metric-landscape-slices-%s.mp4", fileSlug));
    tmpPng = fullfile(options.OutputDir, sprintf("_tmp_slice_%s.png", fileSlug));

    if options.PreviewFrameIdx > 0
        fIdx = min(options.PreviewFrameIdx, nL);
        lamR = lambdaNm(fIdx);
        shiftActual = ramanShift(fIdx);
        colS = localDecodeH5Slice(options.H5File, dsS, fIdx, nG, encS);
        colC = localDecodeH5Slice(options.H5File, dsC, fIdx, nG, encC);
        ZL = localToLogGrid(colS, nPhi, nU, options.Metric);
        ZR = localToLogGrid(colC, nPhi, nU, options.Metric);
        if fIdx == 1
            topTitle = metricName + " Laser-Line Slice";
        else
            topTitle = metricName + " Spectral Slice";
        end
        img = localRenderFrameImage(ZL, ZR, uVec, phiVec, uLim, phiLim, ticksLR, lblsLR, uRA, ...
            cLim, levelBounds, discreteCmap, topTitle, cbarTitle, lamL, lamR, shiftActual, ramanShift(end), false, ...
            widthCm, heightCm, options.FrameHeightPx, options.FrameWidthPx, options.Dpi, ...
            bgCol, inkCol, subTitleCol, style, pal, tmpPng);
        outFramePng = fullfile(options.OutputDir, sprintf("metric-landscape-slices-%s-frame%d.png", fileSlug, fIdx));
        imwrite(img, outFramePng);
        if isfile(tmpPng), delete(tmpPng); end
        fprintf("[metric-landscape-slices] Saved preview frame %d PNG -> %s\n", fIdx, outFramePng);
        outMp4 = outFramePng;
        return;
    end

    if ~options.PreviewOutroOnly
        vw = VideoWriter(outMp4, "MPEG-4");
        vw.FrameRate = options.FrameRate;
        vw.Quality   = options.Quality;
        open(vw);
        cleanupObj = onCleanup(@() localCleanup(vw, tmpPng));

        frameIdxList = unique(round(linspace(1, nL, min(options.NumFrames, nL))));
        nSweep = numel(frameIdxList);
        fprintf("[metric-landscape-slices] Rendering %d sweep + %d intro + %d outro Full-HD frames for %s -> %s\n", ...
            nSweep, options.HoldFrames, options.HoldFrames, options.Metric, outMp4);

        tSweepStart = tic;
        for k = 1:nSweep
            fIdx = frameIdxList(k);
            lamR = lambdaNm(fIdx);
            shiftActual = ramanShift(fIdx);

            colS = localDecodeH5Slice(options.H5File, dsS, fIdx, nG, encS);
            colC = localDecodeH5Slice(options.H5File, dsC, fIdx, nG, encC);
            ZL = localToLogGrid(colS, nPhi, nU, options.Metric);
            ZR = localToLogGrid(colC, nPhi, nU, options.Metric);

            if k == 1
                topTitle = metricName + " Laser-Line Slice";
            else
                topTitle = metricName + " Spectral Slice";
            end

            img = localRenderFrameImage(ZL, ZR, uVec, phiVec, uLim, phiLim, ticksLR, lblsLR, uRA, ...
                cLim, levelBounds, discreteCmap, topTitle, cbarTitle, lamL, lamR, shiftActual, ramanShift(end), false, ...
                widthCm, heightCm, options.FrameHeightPx, options.FrameWidthPx, options.Dpi, ...
                bgCol, inkCol, subTitleCol, style, pal, tmpPng);

            if k == 1 && options.HoldFrames > 0
                for h = 1:options.HoldFrames, writeVideo(vw, img); end
            end
            writeVideo(vw, img);

            if mod(k, 10) == 0 || k == 1 || k == nSweep
                elap = toc(tSweepStart);
                eta = (elap / k) * (nSweep - k);
                fprintf("  [%s] Frame %3d/%d (lam_R=%.0f nm, shift=%.0f cm^-1) | elapsed %.1fs, ETA %.1fs\n", ...
                    options.Metric, k, nSweep, lamR, shiftActual, elap, eta);
            end
        end
    else
        cleanupObj = onCleanup(@() localCleanup([], tmpPng));
    end

    %% 2. Outro: Broadband (StaticLaser) + Spectral Average (ComovingScattering)
    broadS = double(h5read(options.H5File, "/StaticLaser/" + options.Metric + "_broad"));
    avgC   = double(h5read(options.H5File, "/ComovingScattering/" + options.Metric + "_spectral_avg"));
    ZLavg  = localToLogGrid(broadS, nPhi, nU, options.Metric);
    ZRavg  = localToLogGrid(avgC,   nPhi, nU, options.Metric);

    imgOutro = localRenderFrameImage(ZLavg, ZRavg, uVec, phiVec, uLim, phiLim, ticksLR, lblsLR, uRA, ...
        cLim, levelBounds, discreteCmap, metricName + " Spectral Average", cbarTitle, lamL, lambdaNm(end), ramanShift(end), ramanShift(end), true, ...
        widthCm, heightCm, options.FrameHeightPx, options.FrameWidthPx, options.Dpi, ...
        bgCol, inkCol, subTitleCol, style, pal, tmpPng);

    outAvgPng = fullfile(options.OutputDir, sprintf("metric-landscape-slices-%s-avg.png", fileSlug));
    imwrite(imgOutro, outAvgPng);
    if options.PreviewFrameIdx > 0
        fIdx = min(options.PreviewFrameIdx, nL);
        lamR = lambdaNm(fIdx);
        shiftActual = ramanShift(fIdx);
        colS = localDecodeH5Slice(options.H5File, dsS, fIdx, nG, encS);
        colC = localDecodeH5Slice(options.H5File, dsC, fIdx, nG, encC);
        ZL = localToLogGrid(colS, nPhi, nU, options.Metric);
        ZR = localToLogGrid(colC, nPhi, nU, options.Metric);
        if fIdx == 1
            topTitle = metricName + " Laser-Line Slice";
        else
            topTitle = metricName + " Spectral Slice";
        end
        img = localRenderFrameImage(ZL, ZR, uVec, phiVec, uLim, phiLim, ticksLR, lblsLR, uRA, ...
            cLim, levelBounds, discreteCmap, topTitle, cbarTitle, lamL, lamR, shiftActual, ramanShift(end), false, ...
            widthCm, heightCm, options.FrameHeightPx, options.FrameWidthPx, options.Dpi, ...
            bgCol, inkCol, subTitleCol, style, pal, tmpPng);
        outFramePng = fullfile(options.OutputDir, sprintf("metric-landscape-slices-%s-frame%d.png", fileSlug, fIdx));
        imwrite(img, outFramePng);
        if isfile(tmpPng), delete(tmpPng); end
        fprintf("[metric-landscape-slices] Saved preview frame %d PNG -> %s\n", fIdx, outFramePng);
        outMp4 = outFramePng;
        return;
    end

    if ~options.PreviewOutroOnly
        if options.HoldFrames > 0
            for h = 1:options.HoldFrames, writeVideo(vw, imgOutro); end
        end
        fprintf("[metric-landscape-slices] Finished MP4 -> %s\n", outMp4);
    else
        fprintf("[metric-landscape-slices] Saved preview outro PNG -> %s\n", outAvgPng);
        outMp4 = outAvgPng;
    end
end

%% ========================================================================
function Z = localToLogGrid(colVec, nPhi, nU, metric)
    M = reshape(double(colVec), nPhi, nU);
    if metric == "Abs"
        Z = log10(min(max(M, 1.0), 100.0));
    else
        M(M <= 0) = NaN;
        Z = log10(M);
    end
end

function img = localRenderFrameImage(ZL, ZR, uVec, phiVec, uLim, phiLim, ticksLR, lblsLR, uRA, ...
    cLim, levelBounds, discreteCmap, topTitle, cbarTitle, lamL, lamR, shiftActual, nuMax, isOutro, ...
    widthCm, heightCm, targetH, targetW, dpi, bgCol, inkCol, subTitleCol, style, pal, tmpPng)

    [~, idxMaxL] = max(ZL(:), [], "omitnan"); [rL, cL] = ind2sub(size(ZL), idxMaxL);
    [~, idxMaxR] = max(ZR(:), [], "omitnan"); [rR, cR] = ind2sub(size(ZR), idxMaxR);

    fig = figure("Visible", "off", "Theme", "dark", "Color", bgCol, ...
        "Units", "centimeters", "Position", [1.0, 1.0, widthCm, heightCm]);

    axTitle = axes(fig, "Position", [0.05, 0.915, 0.90, 0.065], "Visible", "off");
    xlim(axTitle, [0, 1]); ylim(axTitle, [0, 1]);
    text(axTitle, 0.5, 0.5, topTitle, "FontName", style.fontText, "FontSize", style.fontSize.title, ...
        "FontWeight", "bold", "Color", pal.W, "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

    axPosL = [0.068, 0.245, 0.408, 0.605];
    axPosR = [0.498, 0.245, 0.408, 0.605];

    axL = axes(fig, "Position", axPosL); hold(axL, "on");
    ZLc = min(max(ZL, cLim(1), "includenan"), cLim(2), "includenan");
    [~, hCL] = contourf(axL, uVec, phiVec, ZLc, levelBounds, "EdgeColor", "flat", "LineWidth", 0.2);
    hCL.HandleVisibility = "off"; colormap(axL, discreteCmap); clim(axL, cLim);
    localOverlayGuides(axL, uVec, phiLim, uRA, "L", lamL, lamR, isOutro, uLim, pal, style);
    scatter(axL, uVec(cL), phiVec(rL), 48, "^", "LineWidth", 1.25, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.W, "MarkerEdgeAlpha", 0.50);
    xlim(axL, uLim); ylim(axL, phiLim); xticks(axL, ticksLR); xticklabels(axL, lblsLR); yticks(axL, 0.2:0.2:0.8);
    xlabel(axL, "{Laser-Scaled Period }P" + char(771) + "_{\itL}", "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", inkCol, "Interpreter", "tex");
    ylabel(axL, "{Packing Factor }" + char(966), "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", inkCol, "Interpreter", "tex");
    text(axL, 0.0, 1.02, "a", "Units", "normalized", "FontName", style.fontText, "FontSize", style.fontSize.title, "FontWeight", "bold", "Color", subTitleCol, "VerticalAlignment", "bottom");
    title(axL, "Static Laser Frame", "FontName", style.fontText, "FontSize", style.fontSize.title - 0.5, "FontWeight", "normal", "Color", subTitleCol, "Interpreter", "tex");
    hold(axL, "off");

    axR = axes(fig, "Position", axPosR); hold(axR, "on");
    ZRc = min(max(ZR, cLim(1), "includenan"), cLim(2), "includenan");
    [~, hCR] = contourf(axR, uVec, phiVec, ZRc, levelBounds, "EdgeColor", "flat", "LineWidth", 0.2);
    hCR.HandleVisibility = "off"; colormap(axR, discreteCmap); clim(axR, cLim);
    localOverlayGuides(axR, uVec, phiLim, uRA, "R", lamL, lamR, isOutro, uLim, pal, style);
    scatter(axR, uVec(cR), phiVec(rR), 48, "^", "LineWidth", 1.25, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.W, "MarkerEdgeAlpha", 0.50);
    xlim(axR, uLim); ylim(axR, phiLim); xticks(axR, ticksLR); xticklabels(axR, lblsLR); yticks(axR, 0.2:0.2:0.8); yticklabels(axR, []);
    xlabel(axR, "{Scattering-Scaled Period }P" + char(771) + "_{\itR}", "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Color", inkCol, "Interpreter", "tex");
    text(axR, 0.0, 1.02, "b", "Units", "normalized", "FontName", style.fontText, "FontSize", style.fontSize.title, "FontWeight", "bold", "Color", subTitleCol, "VerticalAlignment", "bottom");
    title(axR, "Co-Moving Scattering Frame", "FontName", style.fontText, "FontSize", style.fontSize.title - 0.5, "FontWeight", "normal", "Color", subTitleCol, "Interpreter", "tex");
    hold(axR, "off");

    localDrawVerticalColorbar(fig, [0.918, 0.245, 0.018, 0.605], cLim, discreteCmap, cbarTitle, style, pal, inkCol);
    maxRawVal = 10 .^ max([max(ZL(:), [], "omitnan"), max(ZR(:), [], "omitnan")]);
    axLeg = axes(fig, "Position", [0.855, 0.915, 0.140, 0.055], "Visible", "off"); hold(axLeg, "on");
    xlim(axLeg, [0, 1]); ylim(axLeg, [0, 1]);
    scatter(axLeg, 0.08, 0.50, 40, "^", "LineWidth", 1.25, "MarkerFaceColor", "none", "MarkerEdgeColor", pal.W, "MarkerEdgeAlpha", 0.50);
    text(axLeg, 0.18, 0.50, sprintf("%s_{max} = %.0f", cbarTitle, maxRawVal), "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", pal.G.G70, "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    hold(axLeg, "off");
    localDrawBottomSlider(fig, [0.068, 0.012, 0.838, 0.145], lamL, lamR, shiftActual, nuMax, isOutro, style, pal);

    applyPubStyle(fig, style);
    if isprop(fig, "Theme"), try, fig.Theme = "dark"; catch, end, end
    fig.Color = bgCol; axL.Position = axPosL; axR.Position = axPosR; axL.Color = bgCol; axR.Color = bgCol;
    axL.XLabel.FontWeight = "normal"; axL.YLabel.FontWeight = "normal"; axR.XLabel.FontWeight = "normal";

    print(fig, tmpPng, "-dpng", sprintf("-r%d", round(dpi)));
    close(fig);
    img = localFitFrameExact(imread(tmpPng), targetH, targetW, uint8(round(bgCol * 255)));
end

function enc = localReadH5Encoding(h5File, dsPath)
    enc = struct("storageType", "raw", "domain", "linear", "minVal", NaN, "maxVal", NaN);
    info = h5info(h5File, dsPath);
    for a = 1:numel(info.Attributes)
        switch string(info.Attributes(a).Name)
            case "storageType", enc.storageType = lower(strtrim(string(info.Attributes(a).Value)));
            case "domain",      enc.domain      = lower(strtrim(string(info.Attributes(a).Value)));
            case "minVal",      enc.minVal      = double(info.Attributes(a).Value);
            case "maxVal",      enc.maxVal      = double(info.Attributes(a).Value);
        end
    end
end

function colVec = localDecodeH5Slice(h5File, dsPath, lamIdx, nColsAll, enc)
    rawCol = h5read(h5File, dsPath, [1, lamIdx], [nColsAll, 1]);
    if enc.storageType == "log_uint16" && isfinite(enc.minVal) && isfinite(enc.maxVal)
        q = uint16(rawCol);
        nanM = (q == uint16(65535));
        Y = enc.minVal + double(q) * ((enc.maxVal - enc.minVal) / 65534.0);
        if enc.domain == "log10", colVec = 10 .^ Y; else, colVec = Y; end
        colVec(nanM) = NaN;
    else
        colVec = double(rawCol);
    end
end

function imgOut = localFitFrameExact(imgIn, targetH, targetW, bgU8)
    [h, w, c] = size(imgIn);
    if h == targetH && w == targetW, imgOut = imgIn; return; end
    imgOut = repmat(reshape(bgU8, 1, 1, 3), targetH, targetW, 1);
    copyH = min(h, targetH); copyW = min(w, targetW);
    srcY = floor((h - copyH) / 2) + (1:copyH); srcX = floor((w - copyW) / 2) + (1:copyW);
    dstY = floor((targetH - copyH) / 2) + (1:copyH); dstX = floor((targetW - copyW) / 2) + (1:copyW);
    imgOut(dstY, dstX, 1:min(c,3)) = imgIn(srcY, srcX, 1:min(c,3));
end

function localCleanup(vw, tmpPng)
    try, if isvalid(vw), close(vw); end, catch, end
    if isfile(tmpPng), delete(tmpPng); end
end

function [ticksOut, lblsOut] = localTicksWithRA(baseTicks, uRA)
    [ticksOut, order] = sort([baseTicks, uRA]);
    baseLbls = arrayfun(@(v) sprintf("%.3g", v), baseTicks, "UniformOutput", true);
    allLbls  = [baseLbls, "\color[rgb]{0.745,0.745,0.745}RA"];
    lblsOut  = allLbls(order);
end

function localOverlayGuides(ax, uVec, phiLim, uRA, frameTag, lamL, lamR, isOutro, uLim, pal, style)
    if frameTag == "L"
        fixedCol = pal.D.D70;
        fixedLbl = "RA_L";
        otherCol = pal.C.C70;
        otherLbl = "RA_R";
        uOther   = uRA * (lamR / lamL);
    else
        fixedCol = pal.C.C70;
        fixedLbl = "RA_R";
        otherCol = pal.D.D70;
        otherLbl = "RA_L";
        uOther   = uRA * (lamL / lamR);
    end
    fixedTxtCol = 0.50 * fixedCol + 0.50 * pal.G.G20;
    otherTxtCol = 0.50 * otherCol + 0.50 * pal.G.G20;
    xline(ax, uRA, "--", "Color", [fixedCol, 0.80], "LineWidth", 0.65, "HandleVisibility", "off");
    text(ax, uRA + 0.012, phiLim(1) + 0.015, fixedLbl, "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", fixedTxtCol, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Interpreter", "tex");
    if ~isOutro && abs(lamR - lamL) > 1e-3 && uOther >= uLim(1) && uOther <= uLim(2)
        xline(ax, uOther, "--", "Color", [otherCol, 0.80], "LineWidth", 0.65, "HandleVisibility", "off");
        text(ax, uOther + 0.012, phiLim(1) + 0.015, otherLbl, "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", otherTxtCol, "HorizontalAlignment", "left", "VerticalAlignment", "bottom", "Interpreter", "tex");
    end
    txtCol = pal.G.G80;
    for dLam = [0.25, 0.50, 0.75, 1.00, 1.25, 1.50]
        fC = dLam ./ uVec;
        ok = (fC >= phiLim(1)) & (fC <= phiLim(2));
        if ~any(ok), continue; end
        plot(ax, uVec(ok), fC(ok), ":", "Color", [pal.W, 0.50], "LineWidth", 0.65, "HandleVisibility", "off");
        idxLast = find(ok, 1, "last");
        if abs(dLam - 0.25) < 1e-6
            lbl = sprintf("D/\\lambda_%s=0.25", frameTag);
            text(ax, uVec(idxLast) - 0.015, fC(idxLast) + 0.012, lbl, "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", txtCol, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", "Interpreter", "tex");
        else
            text(ax, uVec(idxLast) - 0.015, fC(idxLast) + 0.012, sprintf("%.3g", dLam), "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "normal", "Color", txtCol, "HorizontalAlignment", "right", "VerticalAlignment", "bottom", "Interpreter", "tex");
        end
    end
end

function localDrawVerticalColorbar(fig, pos, cLim, cmap, titleStr, style, pal, inkCol)
    axCb = axes(fig, "Position", pos); hold(axCb, "on");
    nC = size(cmap, 1); yVec = linspace(cLim(1), cLim(2), nC)';
    imagesc(axCb, [0, 1], yVec, yVec); set(axCb, "YDir", "normal");
    colormap(axCb, cmap); clim(axCb, cLim); xlim(axCb, [0, 1]); ylim(axCb, cLim);
    axCb.XTick = []; axCb.XColor = "none"; axCb.YAxisLocation = "right"; axCb.YColor = inkCol;
    axCb.Box = "off"; axCb.LineWidth = style.axisLineWidth; axCb.TickDir = "out"; axCb.TickLength = [0.020, 0.020];
    ticks = ceil(cLim(1)):1:floor(cLim(2));
    yticks(axCb, ticks); yticklabels(axCb, arrayfun(@(v) sprintf("10^{%d}", v), ticks, "UniformOutput", true));
    axCb.TickLabelInterpreter = "tex"; axCb.FontName = style.fontText; axCb.FontSize = style.fontSize.cbarTick;
    rectangle(axCb, "Position", [0, cLim(1), 1, cLim(2) - cLim(1)], "EdgeColor", inkCol, "LineWidth", style.axisLineWidth);
    title(axCb, titleStr, "FontName", style.fontText, "FontSize", style.fontSize.cbarLabel, "FontWeight", "bold", "Color", pal.W, "Interpreter", "tex");
end

function localDrawBottomSlider(fig, pos, lamL, lamR, shiftActual, nuMax, isOutro, style, pal)
    axS = axes(fig, "Position", pos, "Visible", "off"); hold(axS, "on");
    xlim(axS, [0, 1]); ylim(axS, [0, 1]);
    x0 = 0.00; x1 = 1.00; yS = 0.50;
    toX = @(nu) x0 + (x1 - x0) * (nu / nuMax);

    barH = 0.16;
    rectangle(axS, "Position", [x0, yS - barH/2, x1 - x0, barH], "FaceColor", pal.G.G30, "EdgeColor", "none");
    xCur = toX(shiftActual);
    if isOutro
        rectangle(axS, "Position", [x0, yS, x1 - x0, barH/2], "FaceColor", [pal.C.C60, 0.75], "EdgeColor", "none");
        rectangle(axS, "Position", [x0, yS - barH/2, x1 - x0, barH/2], "FaceColor", [pal.D.D70, 0.75], "EdgeColor", "none");
    elseif xCur > x0
        rectangle(axS, "Position", [x0, yS - barH/2, xCur - x0, barH], "FaceColor", pal.G.G60, "EdgeColor", "none");
    end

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
    for lamT = 800:50:1200
        xk = toX(1e7 * (1.0 / lamL - 1.0 / lamT));
        if xk <= x1 + 1e-6
            plot(axS, [xk, xk], [yS + barH/2, yS + barH/2 + 0.05], "-", "Color", pal.C.C50, "LineWidth", 0.70);
            text(axS, xk, yS + barH/2 + 0.07, sprintf("%d", lamT), "FontName", style.fontText, "FontSize", style.fontSize.min, "Color", pal.C.C50, "HorizontalAlignment", "center", "VerticalAlignment", "bottom");
        end
    end

    if ~isOutro
        plot(axS, [xCur, xCur], [yS - barH/2 - 0.03, yS + barH/2 + 0.03], "-", "Color", pal.W, "LineWidth", 1.8);
    end
    yLam = 0.90;
    xTxt = xCur;
    if isOutro
        xTxt = 0.50 * (x0 + x1);
        lamLbl   = sprintf("\\lambda_R \\in [%.0f, %.0f] nm", lamL, lamR);
        shiftLbl = sprintf("\\Delta\\nu \\in [0, %.0f] cm^{-1}", shiftActual);
        haTxt = "center";
    elseif abs(shiftActual) <= 1e-6
        lamLbl   = sprintf("\\lambda_L = %.0f nm", lamL);
        shiftLbl = sprintf("\\Delta\\nu = %.0f cm^{-1}", shiftActual);
        haTxt = "left";
    else
        lamLbl   = sprintf("\\lambda_R = %.0f nm", lamR);
        shiftLbl = sprintf("\\Delta\\nu = %.0f cm^{-1}", shiftActual);
        haTxt = "left";
    end
    text(axS, xTxt, yLam, lamLbl, "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.C.C70, "HorizontalAlignment", haTxt, "VerticalAlignment", "middle", "Clipping", "off", "Interpreter", "tex");
    text(axS, xTxt, 0.08, shiftLbl, "FontName", style.fontText, "FontSize", style.fontSize.min, "FontWeight", "bold", "Color", pal.D.D80, "HorizontalAlignment", haTxt, "VerticalAlignment", "middle", "Clipping", "off", "Interpreter", "tex");
    hold(axS, "off");
end
