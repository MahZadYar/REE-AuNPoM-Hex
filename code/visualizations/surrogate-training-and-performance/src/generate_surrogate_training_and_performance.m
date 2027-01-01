function outPaths = generate_surrogate_training_and_performance(options)
%generate_surrogate_training_and_performance Combined 2-row training progress & generalization audit figure.
%
%   Row 1 (Panel a, spanning full width):
%     Log-log optimization convergence from db.Model.TrainingHistory:
%       - Left Y-axis: Training loss (1 pt A40 Blue MA + opaque +/-1 SD band)
%         and Validation loss (1 pt C50 Teal narrow MA + opaque C70 +/-1 SD band).
%       - Right Y-axis: Subsampled polynomial-decay Learning Rate (B50 Purple dashed).
%
%   Row 2 (Panels b & c, side-by-side):
%     Three-tier generalization audit from db.Model.PerformanceReport
%     (Tier 1 Holdout Split, Tier 2 IDW Unbiased, Tier 3 Optima RoI):
%       - Panel (b): NRMSE (%) on log scale with 1% reference threshold.
%       - Panel (c): Coefficient of Determination (R^2) on [0, 1] scale.
%
%   Outputs:
%     Deliverables/Visualizations/surrogate-training-and-performance/out/surrogate-training-and-performance.{pdf,png}
%
%   See also: generate_surrogate_training_progress, getAssteroidPalette, getPubStyle, exportPubFigure

    arguments
        options.HalfLogWindow    (1,1) double {mustBePositive} = 0.045
        options.ValHalfLogWindow (1,1) double {mustBePositive} = 0.020
        options.NumLogSamples    (1,1) double {mustBePositive, mustBeInteger} = 500
    end

    %% 1. Resolve paths and load Database/database.mat
    scriptDir = fileparts(mfilename("fullpath"));
    visRoot   = fileparts(scriptDir);
    sharedDir = fullfile(fileparts(visRoot), "_shared");
    outDir    = fullfile(visRoot, "out");
    if ~isfolder(outDir), mkdir(outDir); end
    addpath(sharedDir);

    wsRoot = findWorkspaceRoot(scriptDir);
    dbPath = fullfile(wsRoot, "Database", "database.mat");
    fprintf("[surrogate-training-and-performance] Loading %s...\n", dbPath);
    S  = load(dbPath, "db");
    db = S.db;

    %% 2. Extract TrainingHistory & compute log-window statistics
    h = db.Model.TrainingHistory;
    itRaw   = double(h.iteration(:));
    lossRaw = double(h.trainingLoss(:));
    lrRaw   = double(h.learningRate(:));
    validT  = isfinite(itRaw) & isfinite(lossRaw) & isfinite(lrRaw) & itRaw >= 1 & lossRaw > 0 & lrRaw > 0;
    itRaw   = itRaw(validT);
    lossRaw = lossRaw(validT);
    lrRaw   = lrRaw(validT);

    valItRaw   = double(h.validationIteration(:));
    valLossRaw = double(h.validationLoss(:));
    validV     = isfinite(valItRaw) & isfinite(valLossRaw) & valLossRaw > 0;
    valItRaw   = valItRaw(validV);
    valLossRaw = valLossRaw(validV);

    maxIter = max(itRaw);
    sampleGrid = localBuildLogGrid(1, maxIter, options.NumLogSamples, itRaw);
    [trMean, ~, trLo, trHi] = localComputeLogWindowStats(itRaw, lossRaw, sampleGrid, options.HalfLogWindow);

    [~, lrIdx] = ismember(sampleGrid, itRaw);
    lrSub = nan(size(sampleGrid));
    hasLr = lrIdx > 0;
    lrSub(hasLr) = lrRaw(lrIdx(hasLr));
    if any(~hasLr)
        lrSub(~hasLr) = interp1(itRaw, lrRaw, sampleGrid(~hasLr), "nearest", "extrap");
    end

    valPos = valItRaw >= 1;
    valItPos = valItRaw(valPos);
    valLossPos = valLossRaw(valPos);
    valSampleGrid = localBuildLogGrid(min(valItPos), max(valItPos), options.NumLogSamples, valItPos);
    [valMean, ~, valLo, valHi] = localComputeLogWindowStats(valItPos, valLossPos, valSampleGrid, options.ValHalfLogWindow);

    %% 3. Extract PerformanceReport (Tier 1, Tier 2, Tier 3)
    pr = db.Model.PerformanceReport;
    tblB = pr.globalBiased;
    tblU = pr.globalUnbiased;
    targetsRaw = string(tblB.Target(:));
    nT = numel(targetsRaw);

    hasRoi = isfield(pr, "roiCombined") && istable(pr.roiCombined) && ~isempty(pr.roiCombined);
    if hasRoi
        tblR = pr.roiCombined;
        nrmseMat = nan(nT, 3);
        r2Mat    = nan(nT, 3);
    else
        nrmseMat = nan(nT, 2);
        r2Mat    = nan(nT, 2);
    end

    for k = 1:nT
        tName = targetsRaw(k);
        nrmseMat(k, 1) = double(tblB.NRMSE_Pct(k));
        r2Mat(k, 1)    = double(tblB.R2(k));

        uIdx = find(string(tblU.Target) == tName, 1);
        if ~isempty(uIdx)
            nrmseMat(k, 2) = double(tblU.IDW_NRMSE_Pct(uIdx));
            r2Mat(k, 2)    = double(tblU.IDW_R2(uIdx));
        end

        if hasRoi
            rIdx = find(string(tblR.Target) == tName, 1);
            if ~isempty(rIdx)
                nrmseMat(k, 3) = double(tblR.RoI_NRMSE_Pct(rIdx));
                r2Mat(k, 3)    = double(tblR.RoI_R2(rIdx));
            end
        end
    end
    catsDisplay = arrayfun(@(s) localFormatTargetTex(s), targetsRaw, "UniformOutput", false);
    xPos = 1:nT;

    %% 4. Palette & Figure Layout (2 rows x 2 cols, 16.2 cm SI width)
    pal   = getAssteroidPalette();
    style = getPubStyle(WidthPreset="si");

    colTrainLine = pal.A.A40; % Blue A40
    colValLine   = pal.D.D60; % Gold D60
    colLrLine    = pal.B.B50; % Purple B50

    tierColors = {pal.C.C60, pal.B.B50, pal.A.A40};
    tierNames  = { ...
        sprintf("Tier 1: Holdout (%s)", localFormatComma(double(pr.numTestSamples))), ...
        "Tier 2: IDW unbiased", ...
        sprintf("Tier 3: Optima (%d nm)", round(double(pr.roiRadiusNm)))};

    figWidthCm  = style.widthsCm.si; % 16.2 cm
    figHeightCm = 15.4;
    fig = figure("Name", "Surrogate Training & Generalization", ...
        "Units", "centimeters", ...
        "Position", [2, 1, figWidthCm, figHeightCm], ...
        "Color", style.backgroundColor, ...
        "Visible", "off", ...
        "InvertHardcopy", "off");
    if isprop(fig, "Theme")
        try fig.Theme = "light"; catch; end
    end

    tLayout = tiledlayout(fig, 2, 2, "TileSpacing", "compact", "Padding", "compact");

    %% --- Panel (a): Row 1 spanning 2 columns (Training Progress + LR) ---
    ax1 = nexttile(tLayout, 1, [1, 2]);
    ax1.Color = style.backgroundColor;
    yyaxis(ax1, "left");
    hold(ax1, "on");

    pmStr = char(177);
    pTrainBand = fill(ax1, [sampleGrid; flipud(sampleGrid)], [trLo; flipud(trHi)], colTrainLine, ...
        "FaceAlpha", 0.22, "EdgeColor", "none", ...
        "DisplayName", "Training fluctuation (" + pmStr + "1 SD)");

    pValBand = fill(ax1, [valSampleGrid; flipud(valSampleGrid)], [valLo; flipud(valHi)], colValLine, ...
        "FaceAlpha", 0.28, "EdgeColor", "none", ...
        "DisplayName", "Validation fluctuation (" + pmStr + "1 SD)");

    pTrain = plot(ax1, sampleGrid, trMean, "-", ...
        "Color", colTrainLine, "LineWidth", style.plotLineWidth, ...
        "DisplayName", "Training loss (log-window MA)");

    pVal = plot(ax1, valSampleGrid, valMean, "-", ...
        "Color", colValLine, "LineWidth", style.plotLineWidth, ...
        "DisplayName", "Validation loss (narrow MA)");

    yMinPlot = min([trLo; valLo]) * 0.78;
    yMaxPlot = max([trHi; valHi; lossRaw(1); valLossPos(1)]) * 1.35;

    set(ax1, ...
        "XScale", "log", "YScale", "log", ...
        "XLim", [1, maxIter * 1.15], "YLim", [yMinPlot, yMaxPlot], ...
        "XTick", 10.^(0:6), ...
        "XGrid", "on", "YGrid", "on", "XMinorGrid", "on", "YMinorGrid", "on", ...
        "GridColor", pal.K, "GridAlpha", 0.10, ...
        "MinorGridColor", pal.K, "MinorGridAlpha", 0.05, "MinorGridLineStyle", ":");
    ax1.YAxis(1).Color = pal.K;

    pBg1 = patch(ax1, [1, maxIter * 1.15, maxIter * 1.15, 1], [yMinPlot, yMinPlot, yMaxPlot, yMaxPlot], pal.W, ...
        "FaceAlpha", 0.10, "EdgeColor", "none", "Tag", "plot_interior_bg", "HandleVisibility", "off");
    uistack(pBg1, "bottom");

    xlabel(ax1, "{Training Iteration (log scale)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal");
    ylabel(ax1, "{Standardized Multi-Task MSE Loss (log scale)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", ...
        "Color", pal.K);
    title(ax1, sprintf("(a)  Optimization Convergence & Learning Rate (%s Iterations, %s Epochs)", ...
        localFormatComma(maxIter), localFormatComma(double(h.maxEpochs))), ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, "FontWeight", "bold");

    %% --- Panel (b): Row 2 Left (NRMSE %) ---
    ax2 = nexttile(tLayout, 3);
    ax2.Color = style.backgroundColor;
    hold(ax2, "on");

    nTiers = size(nrmseMat, 2);
    wBar   = 0.24;
    b1     = gobjects(nTiers, 1);
    yMinBar = 0;
    for i = 1:nTiers
        xOff = xPos + (i - (nTiers + 1) / 2) * wBar;
        b1(i) = bar(ax2, xOff, nrmseMat(:, i), wBar, ...
            "FaceColor", tierColors{i}, "EdgeColor", "none", ...
            "BaseValue", yMinBar, "DisplayName", tierNames{i});
    end

    pRef1 = yline(ax2, 1.0, "--", "Color", pal.K, "LineWidth", 0.65, ...
        "DisplayName", "1% NRMSE threshold");

    yMaxBar  = 1.05;
    yTickBar = 0:0.2:1.0;
    set(ax2, ...
        "YScale", "linear", ...
        "XLim", [0.4, nT + 0.6], "YLim", [yMinBar, yMaxBar], ...
        "YTick", yTickBar, ...
        "XTick", xPos, "XTickLabel", catsDisplay, "TickLabelInterpreter", "tex", ...
        "XGrid", "off", "YGrid", "on", "YMinorGrid", "off", ...
        "GridColor", pal.K, "GridAlpha", 0.10);

    pBg2 = patch(ax2, [0.4, nT + 0.6, nT + 0.6, 0.4], [yMinBar, yMinBar, yMaxBar, yMaxBar], pal.W, ...
        "FaceAlpha", 0.10, "EdgeColor", "none", "Tag", "plot_interior_bg", "HandleVisibility", "off");
    uistack(pBg2, "bottom");

    yLabelOff = 0.015 * yMaxBar;
    for i = 1:nTiers
        xOff = xPos + (i - (nTiers + 1) / 2) * wBar;
        ye   = nrmseMat(:, i);
        for j = 1:numel(xOff)
            if isfinite(ye(j))
                text(ax2, xOff(j), ye(j) + yLabelOff, sprintf("{}%.2f%%", ye(j)), ...
                    "HorizontalAlignment", "left", "VerticalAlignment", "middle", ...
                    "Rotation", 90, ...
                    "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
                    "FontWeight", "normal", "Color", pal.K, "Interpreter", "tex");
            end
        end
    end

    ylabel(ax2, "{Normalized RMSE (%)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal");
    xlabel(ax2, "{Target Observable}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal");
    title(ax2, "(b)  Generalization Error: NRMSE (%)", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, "FontWeight", "bold");

    %% --- Panel (c): Row 2 Right (R^2 Score) ---
    ax3 = nexttile(tLayout, 4);
    ax3.Color = style.backgroundColor;
    hold(ax3, "on");

    minR2 = min(r2Mat(:), [], "omitnan");
    if minR2 >= 0.982
        yMinR2  = 0.98;
        yTickR2 = 0.98:0.005:1.00;
    elseif minR2 >= 0.972
        yMinR2  = 0.97;
        yTickR2 = 0.97:0.01:1.00;
    else
        yMinR2  = max(0, floor((minR2 - 0.005) * 100) / 100);
        stepR2  = max(0.005, round((1.0 - yMinR2) / 4, 3));
        yTickR2 = unique([yMinR2:stepR2:1.00, 1.00]);
    end

    b2 = gobjects(nTiers, 1);
    for i = 1:nTiers
        xOff = xPos + (i - (nTiers + 1) / 2) * wBar;
        b2(i) = bar(ax3, xOff, r2Mat(:, i), wBar, ...
            "FaceColor", tierColors{i}, "EdgeColor", "none", ...
            "BaseValue", yMinR2, "DisplayName", tierNames{i});
    end

    set(ax3, ...
        "YScale", "linear", ...
        "XLim", [0.4, nT + 0.6], "YLim", [yMinR2, 1.0], ...
        "YTick", yTickR2, ...
        "XTick", xPos, "XTickLabel", catsDisplay, "TickLabelInterpreter", "tex", ...
        "XGrid", "off", "YGrid", "on", ...
        "GridColor", pal.K, "GridAlpha", 0.10);

    pBg3 = patch(ax3, [0.4, nT + 0.6, nT + 0.6, 0.4], [yMinR2, yMinR2, 1.0, 1.0], pal.W, ...
        "FaceAlpha", 0.10, "EdgeColor", "none", "Tag", "plot_interior_bg", "HandleVisibility", "off");
    uistack(pBg3, "bottom");

    r2Off = 0.02 * (1.0 - yMinR2);
    for i = 1:nTiers
        xOff = xPos + (i - (nTiers + 1) / 2) * wBar;
        ye   = r2Mat(:, i);
        for j = 1:numel(xOff)
            if isfinite(ye(j))
                text(ax3, xOff(j), ye(j) - r2Off, sprintf("{}%.4f", ye(j)), ...
                    "HorizontalAlignment", "right", "VerticalAlignment", "middle", ...
                    "Rotation", 90, ...
                    "FontName", style.fontText, "FontSize", style.fontSize.annot, ...
                    "FontWeight", "normal", "Color", pal.W, "Interpreter", "tex");
            end
        end
    end

    ylabel(ax3, "{Coefficient of Determination (R^2)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal", "Interpreter", "tex");
    xlabel(ax3, "{Target Observable}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, "FontWeight", "normal");
    title(ax3, "(c)  Predictive Fidelity: R² Score", ...
        "FontName", style.fontText, "FontSize", style.fontSize.subplotTitle, "FontWeight", "bold", "Interpreter", "none");

    %% 5. Configure Right Axis on Panel (a), Legends, & Enforce Global Style
    yyaxis(ax1, "right");
    hold(ax1, "on");
    pLr = plot(ax1, sampleGrid, lrSub, "-", ...
        "Color", colLrLine, "LineWidth", style.plotLineWidth, ...
        "DisplayName", "Learning rate (piecewise decay)");
    yLrLim = [min(lrSub) * 0.5, max(lrSub) * 2.2];
    decSpan = log10(max(lrSub) / min(lrSub));
    if decSpan >= 1.2
        lrTicks = 10.^(floor(log10(yLrLim(1))):ceil(log10(yLrLim(2))));
        lrTickLbls = arrayfun(@(v) sprintf("10^{%d}", round(log10(v))), lrTicks);
    else
        decs = (floor(log10(yLrLim(1))) - 1):(ceil(log10(yLrLim(2))) + 1);
        cand = reshape([2; 5; 10] * (10.^decs), 1, []);
        lrTicks = unique(cand(cand >= yLrLim(1) * 1.02 & cand <= yLrLim(2) * 0.98));
        if numel(lrTicks) < 2
            lrTicks = 10.^(-9:-4);
        end
        lrTickLbls = arrayfun(@(v) localFormatSciTex(v), lrTicks);
    end
    set(ax1, ...
        "YScale", "log", ...
        "YLim", yLrLim, ...
        "YTick", lrTicks, ...
        "YTickLabel", lrTickLbls, ...
        "YColor", colLrLine);
    ax1.YAxis(2).TickLabelInterpreter = "tex";
    ylabel(ax1, "{Learning Rate (log scale)}", ...
        "FontName", style.fontText, "FontSize", style.fontSize.axisLabel, ...
        "FontWeight", "normal", "Color", colLrLine);

    yyaxis(ax1, "left");
    leg1 = legend(ax1, [pTrain, pTrainBand, pVal, pValBand, pLr], ...
        "Location", "southwest", ...
        "FontName", style.fontText, "FontSize", style.fontSize.legend, ...
        "FontWeight", "normal", ...
        "Box", "on", "Color", pal.W, ...
        "TextColor", style.axisColor, "EdgeColor", "none");
    leg1.ItemTokenSize = [16, 9];

    legBottom = legend(ax2, [b1(:)', pRef1], ...
        "NumColumns", 4, ...
        "FontName", style.fontText, "FontSize", style.fontSize.legend, ...
        "FontWeight", "normal", ...
        "Box", "off", "TextColor", style.axisColor);
    legBottom.Layout.Tile = "south";
    legBottom.ItemTokenSize = [12, 7];

    applyPubStyle(fig, style);

    %% 6. Export PDF & PNG
    outPaths = exportPubFigure(fig, outDir, "surrogate-training-and-performance", ...
        Resolution=300, ExportPdf=true, ExportPng=true, ContentType="vector");
    close(fig);
    fprintf("[surrogate-training-and-performance] Exported:\n  PDF: %s\n  PNG: %s\n", ...
        outPaths.pdf, outPaths.png);
end

function grid = localBuildLogGrid(xMin, xMax, numSamples, xAvail)
    rawGrid = logspace(log10(xMin), log10(xMax), numSamples)';
    idx = interp1(xAvail, 1:numel(xAvail), rawGrid, "nearest", "extrap");
    grid = xAvail(unique(round(idx), "sorted"));
    if grid(1) ~= xMin && any(xAvail == xMin)
        grid = [xMin; grid];
    end
    if grid(end) ~= xMax && any(xAvail == xMax)
        grid(end+1, 1) = xMax;
    end
    grid = unique(grid(:), "sorted");
end

function [muVec, sdVec, loVec, hiVec] = localComputeLogWindowStats(xRaw, yRaw, sampleGrid, halfW)
    nS = numel(sampleGrid);
    logX = log10(xRaw);
    muVec = zeros(nS, 1);
    sdVec = zeros(nS, 1);
    loVec = zeros(nS, 1);
    hiVec = zeros(nS, 1);

    for k = 1:nS
        c = log10(sampleGrid(k));
        inWin = (logX >= c - halfW) & (logX <= c + halfW);
        if ~any(inWin)
            [~, nearestIdx] = min(abs(logX - c));
            inWin(nearestIdx) = true;
        end
        vals = yRaw(inWin);
        mu = mean(vals);
        sd = std(vals);
        muVec(k) = mu;
        sdVec(k) = sd;
        loVec(k) = max(mu - sd, 0.5 * min(vals));
        hiVec(k) = mu + sd;
    end
end

function lbl = localFormatTargetTex(rawName)
    switch upper(char(rawName))
        case "ABS"
            lbl = "{}Abs";
        case {"EF_MAX", "E4_MAX"}
            lbl = "{}{\itE}^4_{max}";
        case "EE_V"
            lbl = "{}EE_{\itV}";
        case "EE_S"
            lbl = "{}EE_{\itS}";
        otherwise
            lbl = "{}" + strrep(char(rawName), "_", "\_");
    end
end

function s = localFormatComma(n)
    str = sprintf("%d", round(n));
    s = regexprep(str, "(\d)(?=(\d{3})+$)", "$1,");
end

function lbl = localFormatSciTex(v)
    e = floor(log10(v));
    m = v / (10^e);
    if abs(m - 1.0) < 1e-6
        lbl = sprintf("10^{%d}", e);
    else
        lbl = sprintf("%g\\times10^{%d}", round(m, 2), e);
    end
end
