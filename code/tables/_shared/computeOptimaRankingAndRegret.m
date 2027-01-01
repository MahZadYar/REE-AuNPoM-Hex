function data = computeOptimaRankingAndRegret(options)
%computeOptimaRankingAndRegret Compute 11x12 self-optima, 12x12 global cross-regret, and 11x12x12 intra-zone regret.
%   data = computeOptimaRankingAndRegret() loads Database/database.mat, evaluates the
%   trained surrogate across all 132 stored optima (11 modal zones x 12 metrics) on
%   the canonical 1 cm^-1 Stokes grid (db.Pred.RamanShift = [0, 100:1:4200] cm^-1),
%   and returns exact self-optimized matrices, global cross-metric regret matrices,
%   intra-zone cross-metric regret tensors, and optimal (P, D) geometry coordinates.

    arguments
        options.DatabaseFile (1,1) string = ""
    end

    thisDir = string(fileparts(mfilename("fullpath")));
    rootDir = findRootDir(thisDir);
    if strlength(options.DatabaseFile) == 0
        options.DatabaseFile = fullfile(rootDir, "Database", "database.mat");
    end

    % Ensure ASSTEROID physics & surrogate helpers are available
    assteroidRoot = fullfile(rootDir, "Codebase", "ASSTEROID");
    if ~exist("predictSurrogateSpectrum", "file")
        addpath(assteroidRoot);
        setup_project;
    end

    visSharedDir = fullfile(rootDir, "Deliverables", "Visualizations", "_shared");
    addpath(visSharedDir);

    S = load(options.DatabaseFile, "db");
    db = S.db;
    opt = db.Optima;
    pred = db.Pred;

    %% 1. Canonical 11 modal zones and 12 design metrics (matching metric-landscapes)
    zones = ["0|1", "1|0", "1|1", "1|2-", "1|2+", "1|3-", "1|3+", "2|2", "2|3", "2|4", "2|5"];
    metrics = [ ...
        struct("field", "Abs_laser",  "key", "",     "band", "785 nm",          "group", "Single-lambda", "tex", "{}Abs^{\itL}",          "texBold", "{\bfAbs}^{\bf\itL}",          "latex", "\mathrm{Abs}^L",                   "md", "$\mathrm{Abs}^L$"), ...
        struct("field", "EE_V_laser", "key", "",     "band", "785 nm",          "group", "Single-lambda", "tex", "{}EE_{\itV}^{\itL}",     "texBold", "{\bfEE}_{\bf\itV}^{\bf\itL}", "latex", "\mathrm{EE}_V^L",                  "md", "$\mathrm{EE}_V^L$"), ...
        struct("field", "EE_V_broad", "key", "",     "band", "100-4200 cm^-1",  "group", "Broadband",     "tex", "{}EE_{\itV}^{broad}",    "texBold", "{\bfEE}_{\bf\itV}^{\bfbroad}","latex", "\mathrm{EE}_V^{\text{broad}}",     "md", "$\mathrm{EE}_V^{\text{broad}}$"), ...
        struct("field", "EE_V_SF6",   "key", "SF6",  "band", "774 cm^-1",       "group", "Analyte",       "tex", "{}EE_{\itV}^{SF_6}",     "texBold", "{\bfEE}_{\bf\itV}^{\bfSF_6}", "latex", "\mathrm{EE}_V^{\ce{SF6}}",         "md", "$\mathrm{EE}_V^{\mathrm{SF_6}}$"), ...
        struct("field", "EE_V_SO2",   "key", "SO2",  "band", "1151 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{SO_2}",     "texBold", "{\bfEE}_{\bf\itV}^{\bfSO_2}", "latex", "\mathrm{EE}_V^{\ce{SO2}}",         "md", "$\mathrm{EE}_V^{\mathrm{SO_2}}$"), ...
        struct("field", "EE_V_CO2",   "key", "CO2",  "band", "1388 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{CO_2}",     "texBold", "{\bfEE}_{\bf\itV}^{\bfCO_2}", "latex", "\mathrm{EE}_V^{\ce{CO2}}",         "md", "$\mathrm{EE}_V^{\mathrm{CO_2}}$"), ...
        struct("field", "EE_V_C2H2",  "key", "C2H2", "band", "1974 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{C_2H_2}",   "texBold", "{\bfEE}_{\bf\itV}^{\bfC_2H_2}","latex", "\mathrm{EE}_V^{\ce{C2H2}}",       "md", "$\mathrm{EE}_V^{\mathrm{C_2H_2}}$"), ...
        struct("field", "EE_V_H2S",   "key", "H2S",  "band", "2617 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{H_2S}",     "texBold", "{\bfEE}_{\bf\itV}^{\bfH_2S}", "latex", "\mathrm{EE}_V^{\ce{H2S}}",         "md", "$\mathrm{EE}_V^{\mathrm{H_2S}}$"), ...
        struct("field", "EE_V_CH4",   "key", "CH4",  "band", "2917 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{CH_4}",     "texBold", "{\bfEE}_{\bf\itV}^{\bfCH_4}", "latex", "\mathrm{EE}_V^{\ce{CH4}}",         "md", "$\mathrm{EE}_V^{\mathrm{CH_4}}$"), ...
        struct("field", "EE_V_C2H4",  "key", "C2H4", "band", "3021 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{C_2H_4}",   "texBold", "{\bfEE}_{\bf\itV}^{\bfC_2H_4}","latex", "\mathrm{EE}_V^{\ce{C2H4}}",       "md", "$\mathrm{EE}_V^{\mathrm{C_2H_4}}$"), ...
        struct("field", "EE_V_NH3",   "key", "NH3",  "band", "3337 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{NH_3}",     "texBold", "{\bfEE}_{\bf\itV}^{\bfNH_3}", "latex", "\mathrm{EE}_V^{\ce{NH3}}",         "md", "$\mathrm{EE}_V^{\mathrm{NH_3}}$"), ...
        struct("field", "EE_V_H2O",   "key", "H2O",  "band", "3657 cm^-1",      "group", "Analyte",       "tex", "{}EE_{\itV}^{H_2O}",     "texBold", "{\bfEE}_{\bf\itV}^{\bfH_2O}", "latex", "\mathrm{EE}_V^{\ce{H2O}}",         "md", "$\mathrm{EE}_V^{\mathrm{H_2O}}$") ...
    ];

    nZones   = numel(zones);
    nMetrics = numel(metrics);
    nOpt     = numel(opt.period);

    %% 2. Evaluate surrogate spectra for all 132 optima on canonical 1 cm^-1 grid
    rs    = double(pred.RamanShift(:)');
    lamUm = double(pred.lambda(:)') * 1e-3;
    ri    = resolveRefractiveIndexStruct(db.RI);
    pUm   = double(opt.period(:)) * 1e-3;
    rUm   = double(opt.radius(:)) * 1e-3;

    Y = predictSurrogateSpectrum(db.Model.Model, pUm, rUm, lamUm(:), ri);
    tNames = string(db.Model.Model.targetNames(:)');
    idxAbs   = find(tNames == "Abs", 1);
    idxEEV   = find(tNames == "EE_V", 1);
    idxEFmax = find(tNames == "EF_max", 1);
    if isempty(idxAbs) || isempty(idxEEV) || isempty(idxEFmax)
        error("computeOptimaRankingAndRegret:MissingTarget", ...
            "Required targets (Abs, EE_V, EF_max) missing in surrogate model.");
    end

    [~, laserIdx] = min(abs(rs));
    stokesMask    = (rs >= 100) & (rs <= 4200);
    shiftWin      = rs(stokesMask);

    valsAll = nan(nOpt, nMetrics);
    valsAll(:, 1) = Y(:, laserIdx, idxAbs);
    valsAll(:, 2) = Y(:, laserIdx, idxEEV);
    valsAll(:, 3) = trapz(shiftWin, Y(:, stokesMask, idxEEV), 2) ./ (shiftWin(end) - shiftWin(1));

    for m = 4:nMetrics
        anSpec = getDefaultAnalyteSpectrum(metrics(m).key);
        wShift = computeAnalyteGridWeights(shiftWin, anSpec, "makima");
        valsAll(:, m) = Y(:, stokesMask, idxEEV) * wShift(:);
    end

    %% 3. Assemble 11x12 Self-Optimized Matrix, Geometry Coordinates & Intra-Zone Tensor
    optIdxMat    = nan(nZones, nMetrics);
    selfP        = nan(nZones, nMetrics);
    selfD        = nan(nZones, nMetrics);
    selfMat      = nan(nZones, nMetrics);
    selfRank     = nan(nZones, nMetrics);
    selfRetPct   = nan(nZones, nMetrics);
    selfRegPct   = nan(nZones, nMetrics);
    selfLogRel   = nan(nZones, nMetrics);
    intraCross   = nan(nZones, nMetrics, nMetrics); % (zone, proxy m, evaluated k)
    intraRegPct  = nan(nZones, nMetrics, nMetrics); % relative change vs zone's own optimum for k

    optBasin = string(opt.basinTag(:));
    optMet   = string(opt.optimizedMetric(:));
    optP_nm  = double(opt.period(:));
    optD_nm  = 2 * double(opt.radius(:));

    for z = 1:nZones
        for m = 1:nMetrics
            hit = find(optBasin == zones(z) & optMet == metrics(m).field, 1);
            if isempty(hit)
                error("computeOptimaRankingAndRegret:MissingOptimum", ...
                    "Missing optimum in db.Optima for zone '%s' and metric '%s'.", zones(z), metrics(m).field);
            end
            optIdxMat(z, m)   = hit;
            selfP(z, m)       = optP_nm(hit);
            selfD(z, m)       = optD_nm(hit);
            selfMat(z, m)     = valsAll(hit, m);
            intraCross(z, m, :) = valsAll(hit, :);
        end
        for k = 1:nMetrics
            baseZone = selfMat(z, k);
            intraRegPct(z, :, k) = 100 * (squeeze(intraCross(z, :, k)) - baseZone) ./ baseZone;
        end
    end

    selfMax     = max(selfMat, [], 1);
    globalWinZ  = strings(nMetrics, 1);
    globalWinIdx = nan(nMetrics, 1);
    globalWinP  = nan(nMetrics, 1);
    globalWinD  = nan(nMetrics, 1);

    for m = 1:nMetrics
        [~, bestZ] = max(selfMat(:, m));
        globalWinZ(m)   = zones(bestZ);
        globalWinIdx(m) = optIdxMat(bestZ, m);
        globalWinP(m)   = selfP(bestZ, m);
        globalWinD(m)   = selfD(bestZ, m);

        selfRetPct(:, m) = 100 * selfMat(:, m) ./ selfMax(m);
        selfRegPct(:, m) = 100 * (selfMat(:, m) - selfMax(m)) ./ selfMax(m); % <= 0%
        selfLogRel(:, m) = log10(max(selfMat(:, m), 1e-12) ./ selfMax(m));

        [~, order] = sort(selfMat(:, m), "descend");
        for rnk = 1:nZones
            selfRank(order(rnk), m) = rnk;
        end
    end

    %% 4. Assemble 12x12 Global Cross-Metric Matrix (Designed for m -> Evaluated on k)
    crossMat    = valsAll(globalWinIdx, :);
    crossRetPct = 100 * crossMat ./ selfMax;
    crossRegPct = 100 * (crossMat - selfMax) ./ selfMax; % negative = loss, 0 = match, >0 = outperforms stored opt
    crossLogRel = log10(max(crossMat, 1e-12) ./ selfMax);

    %% 5. Overall Cross-Analyte Proxy Performance Summary (Averaged over 9 analytes cols 4..12)
    aIdx = 4:nMetrics;
    overall = struct();
    overall.analyteIndices       = aIdx;
    overall.globalMeanLossPct    = nan(nMetrics, 1);
    overall.globalMedLossPct     = nan(nMetrics, 1);
    overall.globalGeoLossPct     = nan(nMetrics, 1);
    overall.globalMeanLogRel     = nan(nMetrics, 1);
    overall.globalWorstLossPct   = nan(nMetrics, 1);
    overall.globalWorstAnalyte   = strings(nMetrics, 1);
    overall.tieCount5Pct         = nan(nMetrics, 1);
    overall.tieExpGlobalLossPct  = nan(nMetrics, 1);
    overall.meanSpearmanRho      = nan(nMetrics, 1);
    overall.medSpearmanP         = nan(nMetrics, 1);
    overall.analyteFoldGainMean  = nan(nMetrics, 1);
    overall.analyteFoldGainMed   = nan(nMetrics, 1);
    overall.analyteFoldGainGeo   = nan(nMetrics, 1);

    for m = 1:nMetrics
        retVec  = max(crossRetPct(m, aIdx) / 100, 1e-12);
        lossVec = 100 * (1 - retVec);
        logVec  = crossLogRel(m, aIdx);
        overall.globalMeanLossPct(m)   = mean(lossVec);
        overall.globalMedLossPct(m)    = median(lossVec);
        overall.globalMeanLogRel(m)    = mean(logVec);
        overall.globalGeoLossPct(m)    = 100 * (1 - 10^overall.globalMeanLogRel(m));
        [wLoss, wi] = max(lossVec);
        overall.globalWorstLossPct(m)  = wLoss;
        overall.globalWorstAnalyte(m)  = string(metrics(aIdx(wi)).key);
        overall.analyteFoldGainMean(m) = mean(1 ./ retVec);
        overall.analyteFoldGainMed(m)  = median(1 ./ retVec);
        overall.analyteFoldGainGeo(m)  = 1 / (10^overall.globalMeanLogRel(m));

        % Mean Spearman rank correlation & median p-value across the 11 zones vs. each of the 9 analytes
        rhos  = nan(1, numel(aIdx));
        pvals = nan(1, numel(aIdx));
        for j = 1:numel(aIdx)
            [rhos(j), pvals(j)] = corr(selfMat(:, m), selfMat(:, aIdx(j)), "Type", "Spearman");
        end
        overall.meanSpearmanRho(m) = mean(rhos);
        overall.medSpearmanP(m)    = median(pvals);

        % Tie-expected global regret: expected loss if choosing uniformly among <=5% near-optimal zones
        tiedZ = find(selfRegPct(:, m) >= -5.0);
        overall.tieCount5Pct(m) = numel(tiedZ);
        tieLoss = nan(numel(tiedZ), numel(aIdx));
        for ti = 1:numel(tiedZ)
            zt = tiedZ(ti);
            for j = 1:numel(aIdx)
                v = intraCross(zt, m, aIdx(j));
                tieLoss(ti, j) = 100 * (1 - v / selfMax(aIdx(j)));
            end
        end
        overall.tieExpGlobalLossPct(m) = mean(tieLoss(:));
    end

    % Intra-zone same-zone analyte-averaged regret (11 zones x 12 proxies)
    overall.intraZoneMeanLossPct = nan(nZones, nMetrics);
    overall.intraZoneGeoLossPct  = nan(nZones, nMetrics);
    for z = 1:nZones
        for m = 1:nMetrics
            retZ = min(max(squeeze(intraCross(z, m, aIdx)) ./ selfMat(z, aIdx)', 1e-12), 1.0);
            overall.intraZoneMeanLossPct(z, m) = 100 * mean(1 - retZ);
            overall.intraZoneGeoLossPct(z, m)  = 100 * (1 - 10^mean(log10(retZ)));
        end
    end
    overall.intraGrandMeanLossPct = mean(overall.intraZoneMeanLossPct, 1)';
    overall.intraGrandMedLossPct  = median(overall.intraZoneMeanLossPct, 1)';
    overall.intraGrandGeoLossPct  = mean(overall.intraZoneGeoLossPct, 1)';
    overall.intraMaxZoneLossPct   = max(overall.intraZoneMeanLossPct, [], 1)';

    % Per-basin 9-gas synthesis metrics (wins, Top-3 counts, mean/geo regret, radial drift)
    basinSummary = struct();
    basinSummary.winCount          = nan(nZones, 1);
    basinSummary.top3Count         = nan(nZones, 1);
    basinSummary.medRank           = nan(nZones, 1);
    basinSummary.meanRegPct        = nan(nZones, 1);
    basinSummary.geoRegPct         = nan(nZones, 1);
    basinSummary.meanRadialDriftNm = nan(nZones, 1);
    basinSummary.maxSpanNm         = nan(nZones, 1);
    basinSummary.meanDriftScaled   = nan(nZones, 1);
    basinSummary.maxSpanScaled     = nan(nZones, 1);
    lamL_nm = 785.0;
    for z = 1:nZones
        rnkZ = selfRank(z, aIdx);
        regZ = selfRegPct(z, aIdx);
        pZ   = selfP(z, aIdx);
        dZ   = selfD(z, aIdx);
        uZ   = pZ / lamL_nm;
        phiZ = dZ ./ pZ;
        basinSummary.winCount(z)          = sum(rnkZ == 1);
        basinSummary.top3Count(z)         = sum(rnkZ <= 3);
        basinSummary.medRank(z)           = median(rnkZ);
        basinSummary.meanRegPct(z)        = mean(regZ);
        basinSummary.geoRegPct(z)         = 100 * (10^mean(selfLogRel(z, aIdx)) - 1);
        basinSummary.meanRadialDriftNm(z) = mean(hypot(pZ - mean(pZ), dZ - mean(dZ)));
        basinSummary.maxSpanNm(z)         = max(hypot(pZ(:) - pZ(:)', dZ(:) - dZ(:)'), [], "all");
        basinSummary.meanDriftScaled(z)   = mean(hypot(uZ - mean(uZ), phiZ - mean(phiZ)));
        basinSummary.maxSpanScaled(z)     = max(hypot(uZ(:) - uZ(:)', phiZ(:) - phiZ(:)'), [], "all");
    end

    %% 6. Spectral Resonance Mechanism Classifier (Laser-Locked C-star vs. Raman-Peak Locked B-star)
    mech = struct();
    mech.isLaserLocked = false(nZones, nMetrics);
    mech.isRamanLocked = false(nZones, nMetrics);
    mech.laserRetPct   = nan(nZones, nMetrics);
    mech.matchedShifts = cell(nZones, nMetrics);
    mech.labels        = strings(nZones, nMetrics);
    mech.analytePeaks  = cell(1, nMetrics);

    % Proxy metrics (m = 1..2: Abs_laser, EE_V_laser): all 11 basins are laser-tuned at 785 nm
    for m = 1:2
        mech.isLaserLocked(:, m) = true;
        mech.isRamanLocked(:, m) = false;
        mech.laserRetPct(:, m)   = 100 * (intraCross(:, m, 2) ./ selfMat(:, 2));
        mech.labels(:, m)        = "L";
    end

    % Broadband metric (m = 3: EE_V_broad): laser-tuned + interior Stokes peak (except 0|1, 1|0)
    mech.isLaserLocked(:, 3) = true;
    mech.laserRetPct(:, 3)   = 100 * (intraCross(:, 3, 2) ./ selfMat(:, 2));
    broadMask = (rs > 600) & (rs <= 4200);
    swBroad   = rs(broadMask);
    for z = 1:nZones
        if ~ismember(zones(z), ["0|1", "1|0"])
            spB    = squeeze(Y(optIdxMat(z, 3), broadMask, idxEEV));
            locMax = islocalmax(spB, "MinProminence", 0.002 * (max(spB) - min(spB)));
            if any(locMax)
                candIdx = find(locMax);
                [~, bestL] = max(spB(candIdx));
                iPk = candIdx(bestL);
                if iPk > 1 && iPk < numel(swBroad)
                    nuPk = round(swBroad(iPk));
                    mech.isRamanLocked(z, 3) = true;
                    mech.matchedShifts{z, 3} = nuPk;
                    mech.labels(z, 3)        = "L+R (" + string(nuPk) + ")";
                else
                    mech.labels(z, 3) = "L";
                end
            else
                mech.labels(z, 3) = "L";
            end
        else
            mech.labels(z, 3) = "L";
        end
    end

    for m = aIdx
        anSpec = getDefaultAnalyteSpectrum(metrics(m).key);
        ai     = max(0, interp1(double(anSpec.shift_cm(:)), double(anSpec.intensity(:)), shiftWin, "makima", 0));
        aiNorm = ai / max(ai);
        [~, rLocs] = findpeaks(aiNorm, shiftWin, "MinPeakHeight", 0.02, "MinPeakProminence", 0.01, "MinPeakDistance", 40);
        mech.analytePeaks{m} = rLocs(:)';

        for z = 1:nZones
            hit   = optIdxMat(z, m);
            sp    = squeeze(Y(hit, stokesMask, idxEEV));
            spLog = log10(max(sp, 1e-6));
            spSm  = smoothdata(spLog, "gaussian", 41); % Removes fine DNN jitter while preserving true subtle optical shoulders
            [spMax, iSpMax] = max(sp);
            nuSpMax = shiftWin(iSpMax);
            ee0     = Y(hit, laserIdx, idxEEV);
            specPeakMax = max(ee0, spMax);
            lRet    = intraCross(z, m, 2) / selfMat(z, 2);
            mech.laserRetPct(z, m) = 100 * lRet;

            % Detect EE_V optical peaks (including subtle ~0.012 log-prominence shoulders like 1|1 at ~800-960 cm^-1)
            % and place one marker per matching EE_V maximum (rather than per Raman line).
            [~, elSm, ewSm] = findpeaks(spSm, shiftWin, ...
                "MinPeakProminence", 0.012, "MinPeakDistance", 60, "WidthReference", "halfprom");
            mBands = [];
            for j = 1:numel(elSm)
                wMask = abs(shiftWin - elSm(j)) <= 40;
                swLoc = shiftWin(wMask);
                spLoc = sp(wMask);
                [eePk, iLoc] = max(spLoc);
                nuPk = swLoc(iLoc);

                if eePk < 0.25 * specPeakMax
                    continue; % Reject weak dark-valley / Fano-trough ripples
                end

                tol = min(360, max(65, 0.50 * ewSm(j)));
                matchedThisPeak = false;
                for r = 1:numel(rLocs)
                    rNu = rLocs(r);
                    [~, iNu] = min(abs(shiftWin - rNu));
                    eeAtR = sp(iNu);
                    if abs(rNu - nuPk) <= tol && eeAtR >= 0.55 * eePk
                        matchedThisPeak = true;
                        break;
                    end
                end
                if matchedThisPeak
                    mBands(end+1) = round(nuPk); %#ok<AGROW>
                end
            end
            mBands = unique(mBands);
            isR = ~isempty(mBands);

            % Laser-locked (0 cm^-1):
            %  (a) Zone stays laser-anchored (>=80% intra-zone EE_V^L retention with >=35% relative pump amplitude), OR
            %  (b) Spectrum itself peaks/plateaus at or next to the laser line (ee0 >= 78% of max EE_V & Stokes peak <= 380 cm^-1), OR
            %  (c) Strong dual-resonance pump channel (isR with >=60% Lret & ee0 >= 65% of Stokes max)
            isL = (lRet >= 0.80 && ee0 >= 0.35 * spMax) || ...
                  (ee0 >= 0.78 * specPeakMax && nuSpMax <= 380) || ...
                  (isR && lRet >= 0.60 && ee0 >= 0.65 * spMax);

            mech.isRamanLocked(z, m) = isR;
            mech.isLaserLocked(z, m) = isL;
            mech.matchedShifts{z, m} = mBands;
            if isL && isR
                mech.labels(z, m) = "L+R (" + join(string(mBands), ",") + ")";
            elseif isR
                mech.labels(z, m) = "R (" + join(string(mBands), ",") + ")";
            elseif isL
                mech.labels(z, m) = "L";
            else
                mech.labels(z, m) = "-";
            end
        end
    end

    %% 6B. Competitive Hotspot Proxy Ablation (EF_max^L at lambda_L = 785 nm)
    efMaxProxy = struct();
    efHit      = nan(nZones, 1);
    efSelf     = nan(nZones, 1);
    efAllVals  = nan(nZones, nMetrics);
    for z = 1:nZones
        hitEf = find(optBasin == zones(z) & optMet == "EF_max_laser", 1);
        if isempty(hitEf)
            error("computeOptimaRankingAndRegret:MissingEFmaxOptimum", ...
                "Missing EF_max_laser optimum in db.Optima for zone '%s'.", zones(z));
        end
        efHit(z)        = hitEf;
        efSelf(z)       = Y(hitEf, laserIdx, idxEFmax);
        efAllVals(z, :) = valsAll(hitEf, :);
    end
    efSelfMax = max(efSelf);
    efSelfReg = 100 * (efSelf - efSelfMax) ./ efSelfMax;
    efSelfRank = nan(nZones, 1);
    [~, efOrd] = sort(efSelf, "descend");
    for rnk = 1:nZones
        efSelfRank(efOrd(rnk)) = rnk;
    end
    [~, efBestZ] = max(efSelf);

    efCrossMat    = valsAll(efHit(efBestZ), :);
    efCrossRetPct = 100 * efCrossMat ./ selfMax;
    efCrossRegPct = 100 * (efCrossMat - selfMax) ./ selfMax;
    efCrossLogRel = log10(max(efCrossMat, 1e-12) ./ selfMax);

    efRetVec  = max(efCrossRetPct(aIdx) / 100, 1e-12);
    efLossVec = 100 * (1 - efRetVec);
    efLogVec  = efCrossLogRel(aIdx);

    efRhos  = nan(1, numel(aIdx));
    efPvals = nan(1, numel(aIdx));
    for j = 1:numel(aIdx)
        [efRhos(j), efPvals(j)] = corr(efSelf(:), selfMat(:, aIdx(j)), "Type", "Spearman");
    end

    efTiedZ   = find(efSelfReg >= -5.0);
    efTieLoss = nan(numel(efTiedZ), numel(aIdx));
    for ti = 1:numel(efTiedZ)
        zt = efTiedZ(ti);
        for j = 1:numel(aIdx)
            efTieLoss(ti, j) = 100 * (1 - efAllVals(zt, aIdx(j)) / selfMax(aIdx(j)));
        end
    end

    efIntraZoneMean = nan(nZones, 1);
    for z = 1:nZones
        retZ = min(max(efAllVals(z, aIdx)' ./ selfMat(z, aIdx)', 1e-12), 1.0);
        efIntraZoneMean(z) = 100 * mean(1 - retZ);
    end

    efMaxProxy.field                 = "EF_max_laser";
    efMaxProxy.tex                   = "{}EF_{max}^{\itL}";
    efMaxProxy.latex                 = "\mathrm{EF}_{\max}^L";
    efMaxProxy.md                    = "$\mathrm{EF}_{\max}^L$";
    efMaxProxy.winBasin              = zones(efBestZ);
    efMaxProxy.winIdx                = efHit(efBestZ);
    efMaxProxy.winP                  = optP_nm(efHit(efBestZ));
    efMaxProxy.winD                  = optD_nm(efHit(efBestZ));
    efMaxProxy.selfMax               = efSelfMax;
    efMaxProxy.selfVals              = efSelf;
    efMaxProxy.selfRank              = efSelfRank;
    efMaxProxy.selfRegPct            = efSelfReg;
    efMaxProxy.allVals               = efAllVals;
    efMaxProxy.crossMat              = efCrossMat;
    efMaxProxy.crossRetPct           = efCrossRetPct;
    efMaxProxy.crossRegPct           = efCrossRegPct;
    efMaxProxy.crossLogRel           = efCrossLogRel;
    efMaxProxy.globalMeanLossPct     = mean(efLossVec);
    efMaxProxy.globalMedLossPct      = median(efLossVec);
    efMaxProxy.globalMeanLogRel      = mean(efLogVec);
    efMaxProxy.globalGeoLossPct      = 100 * (1 - 10^efMaxProxy.globalMeanLogRel);
    [efWLoss, efWi] = max(efLossVec);
    efMaxProxy.globalWorstLossPct    = efWLoss;
    efMaxProxy.globalWorstAnalyte    = string(metrics(aIdx(efWi)).key);
    efMaxProxy.tieCount5Pct          = numel(efTiedZ);
    efMaxProxy.tieExpGlobalLossPct   = mean(efTieLoss(:));
    efMaxProxy.meanSpearmanRho       = mean(efRhos);
    efMaxProxy.medSpearmanP          = median(efPvals);
    efMaxProxy.analyteFoldGainMean   = mean(1 ./ efRetVec);
    efMaxProxy.analyteFoldGainMed    = median(1 ./ efRetVec);
    efMaxProxy.analyteFoldGainGeo    = 1 / (10^efMaxProxy.globalMeanLogRel);
    efMaxProxy.intraGrandMeanLossPct = mean(efIntraZoneMean);
    efMaxProxy.intraGrandMedLossPct  = median(efIntraZoneMean);

    %% 6C. Fixed-Chip 4x11 Cross-Metric Proxy Regret (9-Gas Global Average per Basin)
    nProxyRows = 4; % Abs_laser, EF_max_laser, EE_V_laser, EE_V_broad
    proxyBasin9Gas = struct();
    proxyBasin9Gas.proxyFields     = ["Abs_laser", "EF_max_laser", "EE_V_laser", "EE_V_broad"];
    proxyBasin9Gas.meanRegPct      = nan(nProxyRows, nZones);
    proxyBasin9Gas.geoRegPct       = nan(nProxyRows, nZones);
    proxyBasin9Gas.medRegPct       = nan(nProxyRows, nZones);
    proxyBasin9Gas.worstRegPct     = nan(nProxyRows, nZones);
    proxyBasin9Gas.intraMeanRegPct = nan(nProxyRows, nZones);
    proxyBasin9Gas.intraGeoRegPct  = nan(nProxyRows, nZones);
    proxyBasin9Gas.proxySelfRank   = [selfRank(:, 1)'; efSelfRank(:)'; selfRank(:, 2)'; selfRank(:, 3)'];
    proxyBasin9Gas.proxySelfRegPct = [selfRegPct(:, 1)'; efSelfReg(:)'; selfRegPct(:, 2)'; selfRegPct(:, 3)'];

    gMax = selfMax(aIdx);
    for p = 1:nProxyRows
        for z = 1:nZones
            switch p
                case 1
                    v9 = squeeze(intraCross(z, 1, aIdx))';
                case 2
                    v9 = efAllVals(z, aIdx);
                case 3
                    v9 = squeeze(intraCross(z, 2, aIdx))';
                otherwise
                    v9 = squeeze(intraCross(z, 3, aIdx))';
            end
            ret9 = min(max(v9 ./ gMax, 1e-12), 1.0);
            proxyBasin9Gas.meanRegPct(p, z)  = 100 * (mean(ret9) - 1);
            proxyBasin9Gas.geoRegPct(p, z)   = 100 * (10^mean(log10(ret9)) - 1);
            proxyBasin9Gas.medRegPct(p, z)   = 100 * (median(ret9) - 1);
            proxyBasin9Gas.worstRegPct(p, z) = 100 * (min(ret9) - 1);
            retIntra9 = min(max(v9 ./ selfMat(z, aIdx), 1e-12), 1.0);
            proxyBasin9Gas.intraMeanRegPct(p, z) = 100 * (mean(retIntra9) - 1);
            proxyBasin9Gas.intraGeoRegPct(p, z)  = 100 * (10^mean(log10(retIntra9)) - 1);
        end
    end

    %% 7. Package output struct
    data = struct();
    data.databaseFile   = options.DatabaseFile;
    data.timestamp      = string(datetime("now", "Format", "yyyy-MM-dd HH:mm:ss"));
    data.zones          = zones;
    data.metrics        = metrics;
    data.shiftGrid_cm   = rs;
    data.stokesRange    = [min(shiftWin), max(shiftWin)];
    data.optIdxMat      = optIdxMat;
    data.selfP          = selfP;
    data.selfD          = selfD;
    data.selfPL         = selfP / 785.0;
    data.selfPhi        = selfD ./ selfP;
    data.selfMat        = selfMat;
    data.selfMax        = selfMax;
    data.selfRank       = selfRank;
    data.selfRetPct     = selfRetPct;
    data.selfRegPct     = selfRegPct;
    data.selfLogRel     = selfLogRel;
    data.globalWinZ     = globalWinZ;
    data.globalWinIdx   = globalWinIdx;
    data.globalWinP     = globalWinP;
    data.globalWinD     = globalWinD;
    data.globalWinPL    = globalWinP / 785.0;
    data.globalWinPhi   = globalWinD ./ globalWinP;
    data.crossMat       = crossMat;
    data.crossRetPct    = crossRetPct;
    data.crossRegPct    = crossRegPct;
    data.crossLogRel    = crossLogRel;
    data.intraCross     = intraCross;
    data.intraRegPct    = intraRegPct;
    data.overall        = overall;
    data.basinSummary   = basinSummary;
    data.mech           = mech;
    data.efMaxProxy     = efMaxProxy;
    data.proxyBasin9Gas = proxyBasin9Gas;
end

function rootDir = findRootDir(startDir)
    cur = char(startDir);
    for k = 1:8
        if isfolder(fullfile(cur, "Database")) && isfolder(fullfile(cur, "Deliverables"))
            rootDir = string(cur);
            return;
        end
        parent = fileparts(cur);
        if strcmp(parent, cur)
            break;
        end
        cur = parent;
    end
    error("computeOptimaRankingAndRegret:RootNotFound", "Could not locate workspace root from %s.", startDir);
end
