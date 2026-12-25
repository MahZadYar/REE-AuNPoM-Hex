function outFiles = buildMetricLandscapes3D(options)
%buildMetricLandscapes3D Generate 3D metric landscape GLBs in pure MATLAB.
%
%   outFiles = buildMetricLandscapes3D() exports the 4 flagship GLBs
%   (Abs_density_points_1nm.glb, EE_V_density_points_1nm.glb,
%    Abs_iso_points_2nm.glb, EE_V_iso_points_2nm.glb) into
%   Deliverables/Visualizations/metric-landscapes-3d/out/.
%
%   outFiles = buildMetricLandscapes3D(Name=Value) customizes source data
%   (HDF5 file or an in-memory ASSTEROID SoA struct like db.Pred), modes,
%   grid strides, ASSTEROID alphamap curve, iso-shell count, or output dir.
%
%   Requires: Deliverables/Visualizations/_shared/writeGlb.m
%   Reuses:   getAssteroidColormap, findWorkspaceRoot, computeVolumeAlphaMap
%
%   Example:
%       % Default run (generates 1nm density_points + 2nm iso_points):
%       buildMetricLandscapes3D();
%
%       % Directly from an in-memory ASSTEROID db.Pred struct:
%       buildMetricLandscapes3D(SourceStruct=db.Pred, Metrics="EE_V", Modes="iso_points");

    arguments
        options.H5Path (1,1) string = ""
        options.SourceStruct = []
        options.OutputDir (1,1) string = ""
        options.Metrics string {mustBeMember(options.Metrics, ["Abs", "EF_max", "EE_V", "EE_S", "EE_S_over_EE_V", "EF_max_over_EE_V", "Abs_over_EE_V"])} = ["Abs", "EF_max", "EE_V", "EE_S"]
        options.Modes string {mustBeMember(options.Modes, ["density_points", "iso_points", "iso_mesh", "iso_voxels"])} = ["density_points", "iso_points"]
        options.Frame (1,1) string {mustBeMember(options.Frame, ["physical", "static_laser", "comoving_scattering"])} = "physical"
        options.StepPR (1,1) double {mustBeNonnegative, mustBeInteger} = 1
        options.StepLam (1,1) double {mustBeNonnegative, mustBeInteger} = 1
        options.IsoCount (1,1) double {mustBePositive, mustBeInteger} = 25
        options.IsoRange (1,2) double = [0.05, 0.98]
        options.RelaxIters (1,1) double {mustBeNonnegative, mustBeInteger} = 0
        options.Simplify (1,1) double {mustBeInRange(options.Simplify, 0, 0.99)} = 0
        options.MeshKeepRatio (1,1) double {mustBeInRange(options.MeshKeepRatio, 0.005, 1.0)} = 0.25
        options.MaxFacesPerShell (1,1) double {mustBePositive, mustBeInteger} = 120000
        options.MeshAlphaMax (1,1) double {mustBeInRange(options.MeshAlphaMax, 0, 1)} = 0.55
        options.AblateByAlpha (1,1) logical = true
        options.DensityCount (1,1) double {mustBePositive, mustBeInteger} = 2500000
        options.DensityGamma (1,1) double {mustBePositive} = 1.5
        options.AlphaCurve (1,1) string {mustBeMember(options.AlphaCurve, ["power", "log", "linear", "sigmoid", "exponential"])} = "power"
        options.AlphaGamma (1,1) double {mustBePositive} = 2.2
        options.AlphaMax (1,1) double {mustBeInRange(options.AlphaMax, 0, 1)} = 1.0
        options.LinearAbs (1,1) logical = false
        options.IncludeLabels (1,1) logical = true
        options.IncludeFrontSlice (1,1) logical = true
        options.IncludeOptima (1,1) logical = true
        options.OptimaAlpha (1,1) double {mustBeInRange(options.OptimaAlpha, 0, 1)} = 0.50
        options.Quantize (1,1) logical = false
        options.Suffix (1,1) string = ""
        options.RefetchData (1,1) logical = false
        options.ReprocessData (1,1) logical = false
    end

    srcDir = string(fileparts(mfilename("fullpath")));
    visDir = fileparts(srcDir);
    sharedDir = fullfile(fileparts(visDir), "_shared");
    addpath(sharedDir);

    rootDir = findWorkspaceRoot(srcDir);
    assteroidVisDir = fullfile(rootDir, "Codebase", "ASSTEROID", "src", "vis");
    if isfolder(assteroidVisDir)
        addpath(assteroidVisDir);
    end

    if strlength(options.H5Path) == 0
        if options.Frame == "physical"
            options.H5Path = fullfile(rootDir, "Database", "database_Pred_spectral.h5");
        else
            options.H5Path = fullfile(rootDir, "Database", "database_Vis_dualframe.h5");
        end
    end
    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(visDir, "out");
    end
    cacheDir = fullfile(srcDir, ".cache");

    optimaAll = [];
    if options.IncludeOptima && options.Frame == "physical"
        dbMatPath = fullfile(rootDir, "Database", "database.mat");
        if isfile(dbMatPath)
            Sopt = load(dbMatPath, "db");
            if isfield(Sopt, "db") && isfield(Sopt.db, "Optima")
                optimaAll = Sopt.db.Optima;
            end
        end
    end

    rgbRamp = getAssteroidColormap(1024);
    outFiles = string.empty(0, 1);

    % If called with defaults (StepPR==0, StepLam==0), run flagship presets:
    %   density_points at 1nm (stepPR=1, stepLam=11, suffix="_1nm")
    %   iso_points     at 2nm (stepPR=2, stepLam=22, suffix="_2nm")
    if options.StepPR == 0 && options.StepLam == 0 && isempty(options.SourceStruct)
        if any(options.Modes == "density_points")
            outFiles = [outFiles; runSingleResolution( ...
                options, 1, 11, "density_points", "_1nm", srcDir, cacheDir, rgbRamp, optimaAll)];
        end
        if any(options.Modes == "iso_points")
            outFiles = [outFiles; runSingleResolution( ...
                options, 2, 22, "iso_points", "_2nm", srcDir, cacheDir, rgbRamp, optimaAll)];
        end
    else
        spr = max(1, options.StepPR);
        slam = max(1, options.StepLam);
        if options.StepPR == 0, spr = 2; end
        if options.StepLam == 0, slam = 22; end
        outFiles = runSingleResolution( ...
            options, spr, slam, options.Modes, options.Suffix, srcDir, cacheDir, rgbRamp, optimaAll);
    end
end

%% ========================================================================
function outFiles = runSingleResolution(options, stepPR, stepLam, modes, suffix, srcDir, cacheDir, rgbRamp, optimaAll)
    outFiles = string.empty(0, 1);
    vols = [];

    function ensureVolumesLoaded()
        if ~isempty(vols), return; end
        if ~isempty(options.SourceStruct)
            vols = extractFromSoAStruct(options.SourceStruct, stepPR, stepLam, options.Metrics);
        elseif options.Frame ~= "physical"
            cacheFile = fullfile(cacheDir, sprintf("dualframe_%s_pr%d_lam%d.mat", options.Frame, stepPR, stepLam));
            vols = extractOrLoadDualFrameH5(options.H5Path, cacheFile, options.Frame, stepPR, stepLam, options.Metrics, options.RefetchData);
        else
            cacheFile = fullfile(cacheDir, sprintf("spectral_grid_pr%d_lam%d_matlab.mat", stepPR, stepLam));
            vols = extractOrLoadH5(options.H5Path, cacheFile, stepPR, stepLam, options.Metrics, options.RefetchData);
        end
    end

    for mIdx = 1:numel(options.Metrics)
        metric = options.Metrics(mIdx);
        for modeIdx = 1:numel(modes)
            mode = modes(modeIdx);
            fileSlug = metric;
            if metric == "EF_max"
                fileSlug = "E4_max";
            elseif metric == "EF_max_over_EE_V"
                fileSlug = "E4_max_over_EE_V";
            end
            if options.Frame == "static_laser"
                frameTag = "_static";
            elseif options.Frame == "comoving_scattering"
                frameTag = "_comoving";
            else
                frameTag = "";
            end
            plotDataFile = fullfile(srcDir, sprintf("plot_data_%s%s_%s%s.mat", metric, frameTag, mode, suffix));
            dst = fullfile(options.OutputDir, sprintf("%s%s_%s%s.glb", fileSlug, frameTag, mode, suffix));

            needProcess = options.RefetchData || options.ReprocessData || ~isfile(plotDataFile);
            if needProcess
                ensureVolumesLoaded();
                pPhys = double(vols.P(:));
                dPhys = double(vols.D(:));
                lamPhys = double(vols.lambda(:));
                if options.Frame == "physical"
                    [xVec, yVec, zVec] = worldCoords(pPhys, dPhys, lamPhys);
                else
                    xSpan = numel(pPhys) / max(numel(dPhys), 1); % e.g. 800/500 = 1.6
                    xVec = single(((pPhys - pPhys(1)) / max(pPhys(end) - pPhys(1), 1e-9) - 0.5) * xSpan);
                    yVec = single((dPhys - dPhys(1)) / max(dPhys(end) - dPhys(1), 1e-9) - 0.5);
                    zVec = single(0.5 - (lamPhys - lamPhys(1)) / max(lamPhys(end) - lamPhys(1), 1e-9));
                end

                rawVals = double(vols.(metric));
                logScale = ~(metric == "Abs" && options.LinearAbs);
                if metric == "Abs"
                    validAbs = isfinite(rawVals);
                    rawVals(validAbs) = min(max(rawVals(validAbs), 0.1), 100.0);
                    rawMin = min(rawVals(:), [], "omitnan");
                    fixedMax = 100.0;
                    rawMax = 100.0;
                elseif metric == "EE_S_over_EE_V"
                    rawVals = min(max(rawVals, 10.0), 10.0 ^ 2.5);
                    rawMin = 10.0;
                    fixedMax = 10.0 ^ 2.5;
                    rawMax = 10.0 ^ 2.5;
                elseif metric == "EF_max_over_EE_V"
                    rawVals = min(max(rawVals, 10.0), 1e6);
                    rawMin = 10.0;
                    fixedMax = 1e6;
                    rawMax = 1e6;
                elseif metric == "Abs_over_EE_V"
                    rawVals = min(max(rawVals, 10.0 ^ (-1.75)), 10.0 ^ 0.5);
                    rawMin = 10.0 ^ (-1.75);
                    fixedMax = 10.0 ^ 0.5;
                    rawMax = 10.0 ^ 0.5;
                else
                    rawMin = min(rawVals(:), [], "omitnan");
                    fixedMax = NaN;
                    rawMax = max(rawVals(:), [], "omitnan");
                end
                [normVol, vMin, vMax] = normalizeMetric(rawVals, logScale, fixedMax);
                if logScale, scaleLbl = "log10"; else, scaleLbl = "linear"; end
                if options.Frame == "static_laser"
                    coordLbl = "\itP/\lambda_L\bf, \itD/P\bf, \lambda_R";
                elseif options.Frame == "comoving_scattering"
                    coordLbl = "\itP/\lambda_R\bf, \itD/P\bf, \lambda_R";
                else
                    coordLbl = "\itP\bf, \itD\bf, \lambda";
                end
                switch metric
                    case "Abs"
                        metricLabel = "\bfAbs(" + coordLbl + ") (%)";
                    case "EF_max"
                        metricLabel = "\bf\itE\rm\bf^{4}_{max}(" + coordLbl + ")";
                    case "EE_V"
                        metricLabel = "\bfEE_V(" + coordLbl + ")";
                    case "EE_S"
                        metricLabel = "\bfEE_S(" + coordLbl + ")";
                    case "EE_S_over_EE_V"
                        metricLabel = "\bf\langleEF\rangle_S / \langleEF\rangle_V(" + coordLbl + ")";
                    case "EF_max_over_EE_V"
                        metricLabel = "\bf\itE\rm\bf^{4}_{max} / \langleEF\rangle_V(" + coordLbl + ")";
                    case "Abs_over_EE_V"
                        metricLabel = "\bfAbs / \langleEF\rangle_V(" + coordLbl + ")";
                end
                fprintf("Metric %s (%s): raw [%.3g, %.3g], norm [%.3f, %.3f]\n", ...
                    metric, scaleLbl, rawMin, rawMax, vMin, vMax);

                if mode == "density_points"
                    pd = computeDensityPlotData(metric, normVol, xVec, yVec, zVec, ...
                        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options);
                elseif mode == "iso_mesh"
                    pd = computeIsoMeshData(metric, normVol, xVec, yVec, zVec, ...
                        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options);
                elseif mode == "iso_voxels"
                    pd = computeIsoVoxelsData(metric, normVol, xVec, yVec, zVec, ...
                        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options);
                else
                    pd = computeIsoPlotData(metric, normVol, xVec, yVec, zVec, ...
                        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options);
                end
                if ismember(metric, ["EE_S_over_EE_V", "EF_max_over_EE_V", "Abs_over_EE_V"]) && isfield(vols, "EF_V")
                    [efvNorm, ~, ~] = normalizeMetric(vols.EF_V(:, :, 1), true, NaN);
                    pd.normSlice0 = efvNorm;
                end
                save(plotDataFile, "-struct", "pd", "-v7.3");
                fprintf("Saved plot data to %s\n", plotDataFile);
            else
                fprintf("Reusing cached plot data %s\n", plotDataFile);
                pd = load(plotDataFile);
            end

            if mode == "iso_mesh"
                assembleMeshGlb(dst, pd.shells, pd.frontSlice, pd.xVec, pd.yVec, pd.zVec, ...
                    pd.pPhys, pd.dPhys, pd.lamPhys, pd.metricLabel, rgbRamp, pd.rawMin, pd.rawMax, ...
                    pd.logScale, pd.bands, pd.bandRange, metric, optimaAll, options);
                info = dir(dst);
                nVertsTot = sum(arrayfun(@(s) size(s.verts, 1), pd.shells));
                nTrisTot  = sum(arrayfun(@(s) numel(s.indices) / 3, pd.shells));
                fprintf("Wrote %s: %d shells, %d verts, %d tris, %.2f MB\n", ...
                    dst, numel(pd.shells), nVertsTot, nTrisTot, info.bytes / (1024^2));
            else
                assemblePointCloudGlb(dst, pd.meshName, pd.pos, pd.rgbaU8, ...
                    pd.frontSlice, pd.xVec, pd.yVec, pd.zVec, pd.pPhys, pd.dPhys, pd.lamPhys, ...
                    pd.metricLabel, rgbRamp, pd.rawMin, pd.rawMax, pd.logScale, pd.bands, pd.bandRange, ...
                    metric, optimaAll, options);
                info = dir(dst);
                fprintf("Wrote %s: %d points, %.2f MB\n", dst, size(pd.pos, 1), info.bytes / (1024^2));
            end
            outFiles(end+1, 1) = dst; %#ok<AGROW>
        end
    end
end

%% ========================================================================
function vols = extractOrLoadDualFrameH5(h5Path, cacheFile, frameMode, stepPR, stepLam, metrics, refresh)
    if ~refresh && isfile(cacheFile)
        S = load(cacheFile);
        if ismember(metrics(1), ["EE_S_over_EE_V", "EF_max_over_EE_V", "Abs_over_EE_V"])
            [UG, PhiG] = ndgrid(S.P, S.D);
            Pnm = 785.0 * double(UG);
            kappaS = single(1.0 + (2.0 * pi / sqrt(3.0)) * (double(PhiG) .^ 2));
            kappaV = single(max(1.0 - (pi * (double(PhiG) .^ 3) .* Pnm) / (3.0 * sqrt(3.0) * 3000.0), 1e-6));
            if ~isfield(S, "EF_V") && isfield(S, "EE_V")
                S.EF_V = S.EE_V ./ kappaV;
            end
            if ~isfield(S, "EE_S_over_EE_V") && ismember("EE_S_over_EE_V", metrics) && isfield(S, "EE_S") && isfield(S, "EF_V")
                S.EE_S_over_EE_V = (S.EE_S ./ kappaS) ./ max(S.EF_V, single(1e-12));
            end
            if ~isfield(S, "EF_max_over_EE_V") && ismember("EF_max_over_EE_V", metrics) && isfield(S, "EF_max") && isfield(S, "EF_V")
                S.EF_max_over_EE_V = S.EF_max ./ max(S.EF_V, single(1e-12));
            end
            if ~isfield(S, "Abs_over_EE_V") && ismember("Abs_over_EE_V", metrics) && isfield(S, "Abs") && isfield(S, "EF_V")
                S.Abs_over_EE_V = S.Abs ./ max(S.EF_V, single(1e-12));
            end
        end
        if isfield(S, "P") && isfield(S, "D") && isfield(S, "lambda") && all(isfield(S, cellstr(metrics)))
            vols = S;
            return;
        end
    end
    if frameMode == "static_laser"
        grp = "/StaticLaser";
    else
        grp = "/ComovingScattering";
    end
    uAll   = double(h5read(h5Path, grp + "/u")); uAll = uAll(:);
    phiAll = double(h5read(h5Path, grp + "/phi")); phiAll = phiAll(:);
    lamAll = double(h5read(h5Path, grp + "/lambda")); lamAll = lamAll(:);

    uIdx   = 1:stepPR:numel(uAll);
    phiIdx = 1:stepPR:numel(phiAll);
    lamIdx = 1:stepLam:numel(lamAll);
    if lamIdx(end) ~= numel(lamAll), lamIdx(end+1) = numel(lamAll); end

    vols = struct("P", single(uAll(uIdx)), "D", single(phiAll(phiIdx)), "lambda", single(lamAll(lamIdx)));
    nU = numel(uAll); nPhi = numel(phiAll); nG = nU * nPhi;

    for mIdx = 1:numel(metrics)
        mName = metrics(mIdx);
        if mName == "EE_S_over_EE_V"
            if ~isfield(vols, "EE_S")
                vols.EE_S = localReadH5Vol(h5Path, grp + "/EE_S", uIdx, phiIdx, lamIdx, nU, nPhi, nG);
            end
            if ~isfield(vols, "EE_V")
                vols.EE_V = localReadH5Vol(h5Path, grp + "/EE_V", uIdx, phiIdx, lamIdx, nU, nPhi, nG);
            end
            vols.EE_S_over_EE_V = vols.EE_S ./ max(vols.EE_V, single(1e-12));
            continue;
        end
        dsPath = grp + "/" + mName;
        enc = localReadH5StorageEncoding(h5Path, dsPath);
        vol = nan(numel(uIdx), numel(phiIdx), numel(lamIdx), "single");
        for k = 1:numel(lamIdx)
            rawCol = h5read(h5Path, dsPath, [1, lamIdx(k)], [nG, 1]);
            colVec = localDecodeH5Slice(rawCol, enc);
            mat = reshape(colVec, nPhi, nU); % [nPhi x nU]
            sub = mat(phiIdx, uIdx).';       % [nU_sub x nPhi_sub]
            vol(:, :, k) = single(sub);
        end
        vols.(mName) = vol;
    end
    cacheDir = fileparts(cacheFile);
    if strlength(cacheDir) > 0 && ~isfolder(cacheDir), mkdir(cacheDir); end
    save(cacheFile, "-struct", "vols", "-v7.3");
end

function vols = extractOrLoadH5(h5Path, cacheFile, stepPR, stepLam, metrics, refresh)
    vols = struct();
    missingMetrics = metrics;
    if isfile(cacheFile) && ~refresh
        S = load(cacheFile);
        if isfield(S, "DecodedFromStorage") && isequal(S.DecodedFromStorage, true)
            if all(isfield(S, cellstr(metrics)))
                vols = S;
                return;
            end
            vols = S;
            keepMask = ~cellfun(@(m) isfield(S, m), cellstr(metrics));
            missingMetrics = metrics(keepMask);
        end
    end

    fprintf("Extracting subsampled grids from %s (stepPR=%d, stepLam=%d) for [%s]...\n", ...
        h5Path, stepPR, stepLam, strjoin(missingMetrics, ", "));
    lamAll = double(h5read(h5Path, "/Pred/lambda"));
    lamAll = lamAll(:);
    pAll = double(h5read(h5Path, "/Pred/period"));
    pAll = pAll(:);
    rAll = double(h5read(h5Path, "/Pred/radius"));
    rAll = rAll(:);

    pU = unique(pAll);
    rU = unique(rAll);
    pSub = pU(1:stepPR:end);
    rSub = rU(1:stepPR:end);
    dSub = 2.0 * rSub;

    lamIdx = 1:stepLam:numel(lamAll);
    if lamIdx(end) ~= numel(lamAll)
        lamIdx(end+1) = numel(lamAll);
    end
    lamSub = lamAll(lamIdx);

    [tfP, ip] = ismember(round(pAll, 6), round(pSub, 6));
    [tfR, ir] = ismember(round(rAll, 6), round(rSub, 6));
    keepCol = find(tfP & tfR);
    ipSel = ip(keepCol);
    irSel = ir(keepCol);

    nP = numel(pSub);
    nD = numel(dSub);
    nL = numel(lamSub);
    nColsAll = numel(pAll);

    if ~isfield(vols, "P"), vols.P = single(pSub); end
    if ~isfield(vols, "D"), vols.D = single(dSub); end
    if ~isfield(vols, "lambda"), vols.lambda = single(lamSub); end
    vols.DecodedFromStorage = true;

    linPR = sub2ind([nP, nD], ipSel, irSel);
    for mIdx = 1:numel(missingMetrics)
        metric = missingMetrics(mIdx);
        dsPath = "/Pred/" + metric;
        enc = localReadH5StorageEncoding(h5Path, dsPath);
        vol = nan(nP, nD, nL, "single");
        for k = 1:numel(lamIdx)
            rawCol = h5read(h5Path, dsPath, [1, lamIdx(k)], [nColsAll, 1]);
            colVec = localDecodeH5Slice(rawCol, enc);
            sliceMat = nan(nP, nD, "single");
            sliceMat(linPR) = colVec(keepCol);
            vol(:, :, k) = sliceMat;
        end
        vols.(metric) = vol;
        fprintf("  %s (%s/%s): grid [%d x %d x %d], valid=%d/%d, range=[%.3g, %.3g]\n", ...
            metric, enc.storageType, enc.domain, nP, nD, nL, nnz(isfinite(vol)), numel(vol), ...
            min(vol(:), [], "omitnan"), max(vol(:), [], "omitnan"));
    end

    cacheDir = fileparts(cacheFile);
    if strlength(cacheDir) > 0 && ~isfolder(cacheDir)
        mkdir(cacheDir);
    end
    save(cacheFile, "-struct", "vols", "-v7.3");
    fprintf("Cached MATLAB grids to %s\n", cacheFile);
end

function enc = localReadH5StorageEncoding(h5Path, dsPath)
    enc = struct("storageType", "raw", "domain", "linear", "minVal", NaN, "maxVal", NaN);
    try
        info = h5info(h5Path, dsPath);
        if isfield(info, "Attributes") && ~isempty(info.Attributes)
            for a = 1:numel(info.Attributes)
                nm = string(info.Attributes(a).Name);
                val = info.Attributes(a).Value;
                switch nm
                    case "storageType"
                        enc.storageType = lower(strtrim(string(val)));
                    case "domain"
                        enc.domain = lower(strtrim(string(val)));
                    case "minVal"
                        enc.minVal = double(val);
                    case "maxVal"
                        enc.maxVal = double(val);
                end
            end
        end
    catch
    end
end

function col = localDecodeH5Slice(rawCol, enc)
    if enc.storageType == "log_uint16" && isfinite(enc.minVal) && isfinite(enc.maxVal)
        q = uint16(rawCol);
        nanMask = (q == uint16(65535));
        yMin = enc.minVal;
        yMax = enc.maxVal;
        if yMax <= yMin
            Y = repmat(yMin, size(q));
        else
            Y = yMin + double(q) * ((yMax - yMin) / 65534.0);
        end
        if enc.domain == "log10"
            vals = 10 .^ Y;
        else
            vals = Y;
        end
        vals(nanMask) = NaN;
        col = single(vals);
    else
        col = single(rawCol);
    end
end

function vols = extractFromSoAStruct(S, stepPR, stepLam, metrics)
    pAll = double(S.period(:));
    rAll = double(S.radius(:));
    lamAll = double(S.lambda(1, :)).';
    if max(lamAll, [], "omitnan") < 10
        lamAll = lamAll * 1e3;
    end
    pU = unique(pAll);
    rU = unique(rAll);
    pSub = pU(1:stepPR:end);
    rSub = rU(1:stepPR:end);
    dSub = 2.0 * rSub;

    lamIdx = 1:stepLam:numel(lamAll);
    if lamIdx(end) ~= numel(lamAll), lamIdx(end+1) = numel(lamAll); end
    lamSub = lamAll(lamIdx);

    [tfP, ip] = ismember(round(pAll, 6), round(pSub, 6));
    [tfR, ir] = ismember(round(rAll, 6), round(rSub, 6));
    keepCol = find(tfP & tfR);
    linPR = sub2ind([numel(pSub), numel(rSub)], ip(keepCol), ir(keepCol));

    vols = struct("P", single(pSub), "D", single(dSub), "lambda", single(lamSub));
    for mIdx = 1:numel(metrics)
        metric = metrics(mIdx);
        M = S.(metric);
        vol = nan(numel(pSub), numel(rSub), numel(lamSub), "single");
        for k = 1:numel(lamIdx)
            sliceMat = nan(numel(pSub), numel(rSub), "single");
            sliceMat(linPR) = single(M(keepCol, lamIdx(k)));
            vol(:, :, k) = sliceMat;
        end
        vols.(metric) = vol;
    end
end

%% ========================================================================
function [normVol, vMin, vMax] = normalizeMetric(vol, logScale, fixedMax)
    vals = double(vol);
    if logScale
        vals(vals <= 0) = NaN;
        vals = log10(vals);
    end
    vMin = min(vals(:), [], "omitnan");
    if ~isnan(fixedMax)
        if logScale
            vMax = log10(fixedMax);
        else
            vMax = fixedMax;
        end
    else
        vMax = max(vals(:), [], "omitnan");
    end
    normVol = single(min(max((vals - vMin) / max(vMax - vMin, 1e-12), 0.0), 1.0));
    normVol(~isfinite(vals)) = NaN;
end

function [xVec, yVec, zVec] = worldCoords(p, d, lam)
    xVec = single((p - p(1)) / max(p(end) - p(1), 1e-9) - 0.5);
    dMax = max(d(end), 1400.0);
    yVec = single((d - d(1)) / max(dMax - d(1), 1e-9) - 0.5);
    zVec = single(0.5 - (lam - lam(1)) / max(lam(end) - lam(1), 1e-9));
end

function rgbLin = srgbToLinear(c)
    c = min(max(c, 0.0), 1.0);
    rgbLin = c / 12.92;
    hi = c > 0.04045;
    rgbLin(hi) = ((c(hi) + 0.055) / 1.055) .^ 2.4;
end

function a = safeAlphaMap(u, curveType, gammaVal, maxAlpha)
    u = min(max(double(u), 0.0), 1.0);
    if exist("computeVolumeAlphaMap", "file") == 2
        lut = computeVolumeAlphaMap(curveType, gammaVal, maxAlpha, 4096);
        idx = min(max(round(u * 4095) + 1, 1), 4096);
        a = lut(idx);
    else
        a = min(max((u .^ gammaVal) * maxAlpha, 0.0), 1.0);
    end
end

%% ========================================================================
function pd = computeDensityPlotData(metric, normVol, xVec, yVec, zVec, ...
        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options)

    mask = isfinite(normVol) & (normVol > 0.0);
    linIdx = find(mask);
    [ip, id_, il] = ind2sub(size(normVol), linIdx);
    vals = double(normVol(linIdx));

    dxVec = abs(gradient(double(xVec(:))));
    dyVec = abs(gradient(double(yVec(:))));
    dzVec = abs(gradient(double(zVec(:))));
    voxelVol = dxVec(ip) .* dyVec(id_) .* dzVec(il);

    weights = (vals .^ options.DensityGamma) .* voxelVol;
    probs = weights / sum(weights);

    rng(42, "twister");
    edges = [0; cumsum(probs)];
    edges(end) = 1.0;
    chosen = discretize(rand(options.DensityCount, 1), edges);

    ipC = ip(chosen);
    idC = id_(chosen);
    ilC = il(chosen);

    jitter = rand(numel(chosen), 3) - 0.5;
    px = min(max(double(xVec(ipC)) + jitter(:, 1) .* dxVec(ipC), min(xVec)), max(xVec));
    py = min(max(double(yVec(idC)) + jitter(:, 2) .* dyVec(idC), min(yVec)), max(yVec));
    pz = min(max(double(zVec(ilC)) + jitter(:, 3) .* dzVec(ilC), min(zVec)), max(zVec));
    pos = single([px, py, pz]);

    cVals = vals(chosen);
    cIdx = min(max(round(cVals * (size(rgbRamp, 1) - 1)) + 1, 1), size(rgbRamp, 1));
    rgbLin = srgbToLinear(rgbRamp(cIdx, :));
    alphaVals = safeAlphaMap(cVals, options.AlphaCurve, options.AlphaGamma, options.AlphaMax);
    rgbaU8 = uint8([round(rgbLin * 255), round(alphaVals * 255)]);

    pd = struct( ...
        "meshName", metric + "_density_points", ...
        "pos", pos, ...
        "rgbaU8", rgbaU8, ...
        "frontSlice", normVol(:, :, 1), ...
        "xVec", xVec, "yVec", yVec, "zVec", zVec, ...
        "pPhys", pPhys, "dPhys", dPhys, "lamPhys", lamPhys, ...
        "metricLabel", metricLabel, "rawMin", rawMin, "rawMax", rawMax, ...
        "logScale", logScale, "bands", [], "bandRange", [0.05, 0.98]);
end

function pd = computeIsoPlotData(metric, normVol, xVec, yVec, zVec, ...
        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options)
%computeIsoPlotData Fast vectorized sub-voxel edge-crossing iso-surface point extraction.
%   Replaces marching-cubes face construction with direct sub-voxel linear
%   interpolation along X, Y, and Z grid edges, yielding the exact same smooth
%   surface coordinates ~50-100x faster.

    smoothed = maskedGaussian3D(single(normVol), 0.85);
    [nP, nD, nL] = size(smoothed);

    isoLevels = linspace(options.IsoRange(1), options.IsoRange(2), options.IsoCount);
    isoAlphas = safeAlphaMap(isoLevels, options.AlphaCurve, options.AlphaGamma, options.AlphaMax);

    posCell  = cell(1, numel(isoLevels));
    rgbaCell = cell(1, numel(isoLevels));

    xCol = double(xVec(:));
    yCol = double(yVec(:));
    zCol = double(zVec(:));

    validMask = smoothed > single(-0.20);
    vMin = min(smoothed(validMask));
    vMax = max(smoothed(validMask));

    validX = validMask(1:nP-1, :, :) & validMask(2:nP, :, :);
    validY = validMask(:, 1:nD-1, :) & validMask(:, 2:nD, :);
    validZ = validMask(:, :, 1:nL-1) & validMask(:, :, 2:nL);

    for k = 1:numel(isoLevels)
        lvl = single(isoLevels(k));
        if isempty(vMax) || vMax <= lvl || vMin >= lvl
            continue;
        end

        Va = smoothed(1:nP-1, :, :); Vb = smoothed(2:nP, :, :);
        mX = validX & (((Va < lvl) & (Vb >= lvl)) | ((Va >= lvl) & (Vb < lvl)));
        idxX = find(mX);
        if ~isempty(idxX)
            [ix, iy, iz] = ind2sub([nP-1, nD, nL], idxX);
            tX = double(lvl - Va(idxX)) ./ double(Vb(idxX) - Va(idxX));
            pX = [xCol(ix) + tX .* (xCol(ix + 1) - xCol(ix)), yCol(iy), zCol(iz)];
        else
            pX = zeros(0, 3);
        end

        Va = smoothed(:, 1:nD-1, :); Vb = smoothed(:, 2:nD, :);
        mY = validY & (((Va < lvl) & (Vb >= lvl)) | ((Va >= lvl) & (Vb < lvl)));
        idxY = find(mY);
        if ~isempty(idxY)
            [ix, iy, iz] = ind2sub([nP, nD-1, nL], idxY);
            tY = double(lvl - Va(idxY)) ./ double(Vb(idxY) - Va(idxY));
            pY = [xCol(ix), yCol(iy) + tY .* (yCol(iy + 1) - yCol(iy)), zCol(iz)];
        else
            pY = zeros(0, 3);
        end

        Va = smoothed(:, :, 1:nL-1); Vb = smoothed(:, :, 2:nL);
        mZ = validZ & (((Va < lvl) & (Vb >= lvl)) | ((Va >= lvl) & (Vb < lvl)));
        idxZ = find(mZ);
        if ~isempty(idxZ)
            [ix, iy, iz] = ind2sub([nP, nD, nL-1], idxZ);
            tZ = double(lvl - Va(idxZ)) ./ double(Vb(idxZ) - Va(idxZ));
            pZ = [xCol(ix), yCol(iy), zCol(iz) + tZ .* (zCol(iz + 1) - zCol(iz))];
        else
            pZ = zeros(0, 3);
        end

        pos = [pX; pY; pZ];
        if isempty(pos)
            continue;
        end

        if options.AblateByAlpha
            keepRatio = max(0.05, (1.0 - options.Simplify) * isoAlphas(k));
            if size(pos, 1) > 200 && keepRatio < 1.0
                nKeep = max(1, round(size(pos, 1) * keepRatio));
                pos = pos(randperm(size(pos, 1), nKeep), :);
            end
            aU8 = uint8(255);
        else
            if options.Simplify > 0 && size(pos, 1) > 200
                pos = uniformSpatialThin(pos, max(0.01, 1.0 - options.Simplify));
            end
            aU8 = uint8(round(isoAlphas(k) * 255));
        end

        cIdx = min(max(round(double(lvl) * (size(rgbRamp, 1) - 1)) + 1, 1), size(rgbRamp, 1));
        rgbLin = srgbToLinear(rgbRamp(cIdx, :));
        rgbU8 = uint8(round(rgbLin * 255));

        nPts = size(pos, 1);
        dx = abs(xCol(2) - xCol(1));
        dy = abs(yCol(2) - yCol(1));
        dz = abs(zCol(2) - zCol(1));
        pos = pos + (rand(nPts, 3) - 0.5) .* [dx, dy, dz];
        pos(:, 1) = min(max(pos(:, 1), min(xCol)), max(xCol));
        pos(:, 2) = min(max(pos(:, 2), min(yCol)), max(yCol));
        pos(:, 3) = min(max(pos(:, 3), min(zCol)), max(zCol));

        posCell{k} = single(pos);
        rgbaCell{k} = [repmat(rgbU8, nPts, 1), repmat(aU8, nPts, 1)];
        fprintf("    Shell %2d/%d (lvl=%.2f): %d pts\n", k, numel(isoLevels), double(lvl), nPts);
    end

    catPos = vertcat(posCell{:});
    catRgba = vertcat(rgbaCell{:});

    frontSlice = double(smoothed(:, :, 1));
    frontSlice(~isfinite(normVol(:, :, 1))) = NaN;

    pd = struct( ...
        "meshName", metric + "_iso_points", ...
        "pos", catPos, ...
        "rgbaU8", catRgba, ...
        "frontSlice", frontSlice, ...
        "xVec", xVec, "yVec", yVec, "zVec", zVec, ...
        "pPhys", pPhys, "dPhys", dPhys, "lamPhys", lamPhys, ...
        "metricLabel", metricLabel, "rawMin", rawMin, "rawMax", rawMax, ...
        "logScale", logScale, "bands", options.IsoCount, "bandRange", options.IsoRange);
end

function pd = computeIsoVoxelsData(metric, normVol, xVec, yVec, zVec, ...
        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options)
%computeIsoVoxelsData Fast direct-voxel iso-band extraction (no isosurface/ablation/alpha).
    isoLevels = linspace(options.IsoRange(1), options.IsoRange(2), options.IsoCount);
    tol = 0.0025;
    posCell  = cell(1, numel(isoLevels));
    rgbaCell = cell(1, numel(isoLevels));

    for k = 1:numel(isoLevels)
        lvl = isoLevels(k);
        linIdx = find(abs(normVol - lvl) <= tol);
        if isempty(linIdx), continue; end
        [iu, iphi, ilam] = ind2sub(size(normVol), linIdx);
        posCell{k} = single([xVec(iu), yVec(iphi), zVec(ilam)]);
        cIdx = min(max(round(lvl * (size(rgbRamp, 1) - 1)) + 1, 1), size(rgbRamp, 1));
        rgbLin = srgbToLinear(rgbRamp(cIdx, :));
        rgbU8 = uint8(round(rgbLin * 255));
        nPts = numel(linIdx);
        rgbaCell{k} = [repmat(rgbU8, nPts, 1), repmat(uint8(255), nPts, 1)];
    end

    catPos  = vertcat(posCell{:});
    catRgba = vertcat(rgbaCell{:});
    frontSlice = double(normVol(:, :, 1));

    pd = struct( ...
        "meshName", metric + "_iso_voxels", ...
        "pos", catPos, ...
        "rgbaU8", catRgba, ...
        "frontSlice", frontSlice, ...
        "xVec", xVec, "yVec", yVec, "zVec", zVec, ...
        "pPhys", pPhys, "dPhys", dPhys, "lamPhys", lamPhys, ...
        "metricLabel", metricLabel, "rawMin", rawMin, "rawMax", rawMax, ...
        "logScale", logScale, "bands", options.IsoCount, "bandRange", options.IsoRange);
end

function pd = computeIsoMeshData(metric, normVol, xVec, yVec, zVec, ...
        pPhys, dPhys, lamPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, options)
%computeIsoMeshData Curvature-adaptive decimated 3D iso-surface triangle shells.
%   Uses reducepatch quadric decimation to relax flat areas while preserving
%   high-curvature plasmonic modal ridges and saddles.

    smoothed = maskedGaussian3D(double(normVol), 0.85);
    [nP, nD, nL] = size(smoothed);
    padded = repmat(-0.25, nP + 2, nD + 2, nL + 2);
    padded(2:end-1, 2:end-1, 2:end-1) = smoothed;
    volIso = permute(padded, [2, 1, 3]);

    isoLevels = linspace(options.IsoRange(1), options.IsoRange(2), options.IsoCount);
    isoAlphas = safeAlphaMap(isoLevels, options.AlphaCurve, options.AlphaGamma, options.MeshAlphaMax);

    ixGrid = (1:numel(xVec)).';
    iyGrid = (1:numel(yVec)).';
    izGrid = (1:numel(zVec)).';
    vMinPad = min(volIso(:));
    vMaxPad = max(volIso(:));

    relaxIters = options.RelaxIters;
    if relaxIters == 0
        relaxIters = 3; % smooth marching-cubes staircase noise on thin features
    end

    shells = struct("name", {}, "verts", {}, "normals", {}, "indices", {}, "rgba", {});
    for k = 1:numel(isoLevels)
        lvl = isoLevels(k);
        if vMaxPad <= lvl || vMinPad >= lvl
            continue;
        end
        fprintf("    Shell %2d/%d (lvl=%.2f): isosurface...", k, numel(isoLevels), lvl);
        fv = isosurface(volIso, lvl);
        if isempty(fv.vertices) || isempty(fv.faces)
            fprintf(" empty.\n");
            continue;
        end
        verts = fv.vertices;
        faces = fv.faces;
        fprintf(" %d tris", size(faces, 1));

        vx = interp1(ixGrid, double(xVec), min(max(verts(:, 1) - 1.0, 1.0), ixGrid(end)), "linear");
        vy = interp1(iyGrid, double(yVec), min(max(verts(:, 2) - 1.0, 1.0), iyGrid(end)), "linear");
        vz = interp1(izGrid, double(zVec), min(max(verts(:, 3) - 1.0, 1.0), izGrid(end)), "linear");
        pos = [vx, vy, vz];

        if relaxIters > 0
            pos = taubinSmooth(pos, faces, relaxIters, 0.5, -0.53);
        end

        nFacesIn = size(faces, 1);
        targetFaces = min(round(nFacesIn * options.MeshKeepRatio), options.MaxFacesPerShell);
        if targetFaces >= 200 && targetFaces < nFacesIn
            fprintf(" -> reducepatch(%d)...", targetFaces);
            [facesDec, posDec] = reducepatch(faces, pos, targetFaces);
        else
            facesDec = faces;
            posDec   = pos;
        end
        if isempty(facesDec) || isempty(posDec)
            fprintf(" empty after dec.\n");
            continue;
        end

        nrm = computeVertexNormals(posDec, facesDec);
        cIdx = min(max(round(lvl * (size(rgbRamp, 1) - 1)) + 1, 1), size(rgbRamp, 1));
        rgbLin = srgbToLinear(rgbRamp(cIdx, :));

        shells(end+1) = struct( ... %#ok<AGROW>
            "name", sprintf("%s_iso_shell_%02d", metric, k), ...
            "verts", single(posDec), ...
            "normals", single(nrm), ...
            "indices", uint32(reshape((facesDec - 1).', [], 1)), ...
            "rgba", [rgbLin, isoAlphas(k)]);

        fprintf(" -> %d tris (%.1f%%)\n", ...
            size(facesDec, 1), 100 * size(facesDec, 1) / max(nFacesIn, 1));
    end

    frontSlice = smoothed(:, :, 1);
    frontSlice(~isfinite(normVol(:, :, 1))) = NaN;

    pd = struct( ...
        "meshName", metric + "_iso_mesh", ...
        "shells", shells, ...
        "frontSlice", frontSlice, ...
        "xVec", xVec, "yVec", yVec, "zVec", zVec, ...
        "pPhys", pPhys, "dPhys", dPhys, "lamPhys", lamPhys, ...
        "metricLabel", metricLabel, "rawMin", rawMin, "rawMax", rawMax, ...
        "logScale", logScale, "bands", options.IsoCount, "bandRange", options.IsoRange);
end

function nrm = computeVertexNormals(verts, faces)
    nV = size(verts, 1);
    v1 = double(verts(faces(:, 1), :));
    v2 = double(verts(faces(:, 2), :));
    v3 = double(verts(faces(:, 3), :));
    fn = cross(v2 - v1, v3 - v1, 2); % area-weighted face normals
    nx = accumarray(faces(:), repmat(fn(:, 1), 3, 1), [nV, 1]);
    ny = accumarray(faces(:), repmat(fn(:, 2), 3, 1), [nV, 1]);
    nz = accumarray(faces(:), repmat(fn(:, 3), 3, 1), [nV, 1]);
    nrm = [nx, ny, nz];
    lens = sqrt(sum(nrm.^2, 2));
    good = lens > 1e-12;
    nrm(good, :)  = nrm(good, :) ./ lens(good);
    nrm(~good, :) = repmat([0, 0, 1], nnz(~good), 1);
end

function out = maskedGaussian3D(vol, sigma)
    r = ceil(2.5 * sigma);
    k1 = single(exp(-((-r:r).^2) / (2 * sigma^2)));
    k1 = k1 / sum(k1);
    volS = single(vol);
    valid = single(isfinite(volS));
    val0 = volS;
    val0(~isfinite(volS)) = single(0.0);

    useGpu = false;
    try
        useGpu = canUseGPU() && gpuDeviceCount() > 0;
    catch
    end

    if useGpu
        val0G  = gpuArray(val0);
        validG = gpuArray(valid);
        num = gather(convn(convn(convn(val0G, reshape(k1, [], 1, 1), "same"), reshape(k1, 1, [], 1), "same"), reshape(k1, 1, 1, []), "same"));
        den = gather(convn(convn(convn(validG, reshape(k1, [], 1, 1), "same"), reshape(k1, 1, [], 1), "same"), reshape(k1, 1, 1, []), "same"));
    else
        num = convn(convn(convn(val0, reshape(k1, [], 1, 1), "same"), reshape(k1, 1, [], 1), "same"), reshape(k1, 1, 1, []), "same");
        den = convn(convn(convn(valid, reshape(k1, [], 1, 1), "same"), reshape(k1, 1, [], 1), "same"), reshape(k1, 1, 1, []), "same");
    end

    out = repmat(single(-0.25), size(volS));
    keep = valid > single(0.5);
    out(keep) = num(keep) ./ max(den(keep), single(1e-6));
end

function posOut = uniformSpatialThin(pos, keepRatio)
%uniformSpatialThin Fast spatially uniform point thinning on a 3D surface shell.
%   Packs quantized 3D cell coordinates into a single int64 key for fast O(N log N)
%   1D sorting instead of multi-column unique(...,'rows').
    targetCount = max(1, round(size(pos, 1) * keepRatio));
    if targetCount >= size(pos, 1)
        posOut = pos;
        return;
    end
    pMin = min(pos, [], 1);
    span = max(max(pos, [], 1) - pMin, 1e-4);
    areaEst = prod(sort(span, "descend")) ^ (2/3);
    step = sqrt(max(areaEst, 1e-6) / targetCount);
    for iter = 1:3
        q = int64(round((pos - pMin) / step));
        keys = q(:, 1) + bitshift(q(:, 2), 20) + bitshift(q(:, 3), 40);
        [~, ~, ic] = unique(keys);
        nCells = max(ic);
        if abs(nCells - targetCount) / targetCount < 0.25 || iter == 3
            cnt = accumarray(ic, 1, [nCells, 1]);
            cx = accumarray(ic, pos(:, 1), [nCells, 1]) ./ cnt;
            cy = accumarray(ic, pos(:, 2), [nCells, 1]) ./ cnt;
            cz = accumarray(ic, pos(:, 3), [nCells, 1]) ./ cnt;
            posOut = [cx, cy, cz];
            return;
        end
        step = step * sqrt(nCells / targetCount);
    end
    posOut = pos;
end


function v = taubinSmooth(verts, faces, iters, lam, mu)
    nV = size(verts, 1);
    if nV == 0 || iters <= 0
        v = verts;
        return;
    end
    i0 = faces(:, 1); i1 = faces(:, 2); i2 = faces(:, 3);
    rows = [i0; i1; i1; i2; i2; i0];
    cols = [i1; i0; i2; i1; i0; i2];
    adj = spones(sparse(rows, cols, 1, nV, nV));
    deg = full(sum(adj, 2));
    invDeg = zeros(nV, 1);
    nz = deg > 0;
    invDeg(nz) = 1.0 ./ deg(nz);
    normAdj = spdiags(invDeg, 0, nV, nV) * adj;

    v = double(verts);
    for k = 1:iters
        v = v + lam * (normAdj * v - v);
        v = v + mu * (normAdj * v - v);
    end
end

%% ========================================================================
function assembleMeshGlb(dst, shells, normSlice0, ...
        xVec, yVec, zVec, pPhys, dPhys, lamPhys, metricLabel, rgbRamp, ...
        rawMin, rawMax, logScale, bands, bandRange, metric, optimaAll, options)

    meshes = {};
    materials = {};
    imagesPng = {};

    for k = 1:numel(shells)
        sh = shells(k);
        matIdx = numel(materials);
        materials{end+1} = struct( ... %#ok<AGROW>
            "name", sh.name + "_mat", ...
            "doubleSided", true, ...
            "alphaMode", "BLEND", ...
            "pbrMetallicRoughness", struct( ...
                "baseColorFactor", double(sh.rgba), ...
                "metallicFactor", 0, ...
                "roughnessFactor", 1), ...
            "extensions", struct("KHR_materials_unlit", struct()));
        meshes{end+1} = struct( ... %#ok<AGROW>
            "name", sh.name, ...
            "position", sh.verts, ...
            "normal", sh.normals, ...
            "indices", sh.indices, ...
            "material", matIdx, ...
            "mode", 4, ...
            "quantize", options.Quantize);
    end

    % Front panel + axes
    useFrontPanel = options.IncludeLabels && options.IncludeFrontSlice;
    if useFrontPanel
        [fpBytes, bounds] = renderFrontPanelPng( ...
            normSlice0, pPhys, dPhys, metricLabel, rgbRamp, ...
            rawMin, rawMax, logScale, options.AlphaCurve, options.AlphaGamma, options.AlphaMax, ...
            bands, bandRange);
        texIdx = numel(imagesPng);
        matIdx = numel(materials);
        imagesPng{end+1} = fpBytes;
        materials{end+1} = struct( ...
            "name", "front_panel", ...
            "doubleSided", true, ...
            "alphaMode", "BLEND", ...
            "pbrMetallicRoughness", struct( ...
                "baseColorFactor", [1, 1, 1, 1], ...
                "baseColorTexture", struct("index", texIdx, "texCoord", 0), ...
                "metallicFactor", 0, ...
                "roughnessFactor", 1), ...
            "extensions", struct("KHR_materials_unlit", struct()));
        zf = double(zVec(1)) + 0.002;
        x0 = bounds(1); x1 = bounds(2); y0 = bounds(3); y1 = bounds(4);
        meshes{end+1} = struct( ...
            "name", "front_panel", ...
            "position", single([x0 y0 zf; x1 y0 zf; x1 y1 zf; x0 y1 zf]), ...
            "texcoord0", single([0 1; 1 1; 1 0; 0 0]), ...
            "indices", uint32([0; 1; 2; 0; 2; 3]), ...
            "material", matIdx, ...
            "mode", 4);
    end

    [axMeshes, axMats, axImgs] = buildAssteroidAxes( ...
        xVec, yVec, zVec, pPhys, dPhys, lamPhys, ...
        options.IncludeLabels, ~useFrontPanel, numel(materials), numel(imagesPng));
    meshes = [meshes, axMeshes];
    materials = [materials, axMats];
    imagesPng = [imagesPng, axImgs];

    extsUsed = "KHR_materials_unlit";
    if options.Quantize
        extsUsed = [extsUsed, "KHR_mesh_quantization"];
    end
    writeGlb(dst, meshes, materials, imagesPng, ExtensionsUsed=extsUsed);
end

function assemblePointCloudGlb(dst, meshName, pos, rgbaU8, normSlice0, ...
        xVec, yVec, zVec, pPhys, dPhys, lamPhys, metricLabel, rgbRamp, ...
        rawMin, rawMax, logScale, bands, bandRange, metric, optimaAll, options)

    meshes = {};
    materials = {};
    imagesPng = {};

    % Material 0: Point Cloud
    materials{end+1} = struct( ...
        "name", meshName, ...
        "alphaMode", "BLEND", ...
        "pbrMetallicRoughness", struct( ...
            "baseColorFactor", [1, 1, 1, 1], ...
            "metallicFactor", 0, ...
            "roughnessFactor", 1), ...
        "extensions", struct("KHR_materials_unlit", struct()));
    meshes{end+1} = struct( ...
        "name", meshName, ...
        "position", pos, ...
        "color0", rgbaU8, ...
        "material", 0, ...
        "mode", 0, ...
        "quantize", options.Quantize);

    % Material 1 (optional): Unified front-panel PNG (785nm slice + P/D ticks/labels + title + colorbar)
    useFrontPanel = options.IncludeLabels && options.IncludeFrontSlice;
    if useFrontPanel
        [fpBytes, bounds] = renderFrontPanelPng( ...
            normSlice0, pPhys, dPhys, metricLabel, rgbRamp, ...
            rawMin, rawMax, logScale, options.AlphaCurve, options.AlphaGamma, options.AlphaMax, ...
            bands, bandRange);
        texIdx = numel(imagesPng);
        matIdx = numel(materials);
        imagesPng{end+1} = fpBytes;
        materials{end+1} = struct( ...
            "name", "front_panel", ...
            "doubleSided", true, ...
            "alphaMode", "BLEND", ...
            "pbrMetallicRoughness", struct( ...
                "baseColorFactor", [1, 1, 1, 1], ...
                "baseColorTexture", struct("index", texIdx, "texCoord", 0), ...
                "metallicFactor", 0, ...
                "roughnessFactor", 1), ...
            "extensions", struct("KHR_materials_unlit", struct()));
        zf = double(zVec(1)) + 0.002;
        x0 = bounds(1); x1 = bounds(2); y0 = bounds(3); y1 = bounds(4);
        meshes{end+1} = struct( ...
            "name", "front_panel", ...
            "position", single([x0 y0 zf; x1 y0 zf; x1 y1 zf; x0 y1 zf]), ...
            "texcoord0", single([0 1; 1 1; 1 0; 0 0]), ...
            "indices", uint32([0; 1; 2; 0; 2; 3]), ...
            "material", matIdx, ...
            "mode", 4);
    end

    % Material 1b (optional): Perpendicular white callout ticks + 50% transparent white labels at z0 + tickLen
    if useFrontPanel && options.IncludeOptima && ~isempty(optimaAll)
        tickLen = 0.022;
        [optBytes, optBounds, optTickPts, optTickIdx] = renderOptimaPanelPng( ...
            optimaAll, metric, pPhys, dPhys, double(zVec(1)), tickLen, options.OptimaAlpha);
        if ~isempty(optTickPts)
            matIdx = numel(materials);
            materials{end+1} = struct( ...
                "name", "optima_ticks", ...
                "alphaMode", "BLEND", ...
                "pbrMetallicRoughness", struct( ...
                    "baseColorFactor", [1, 1, 1, options.OptimaAlpha], ...
                    "metallicFactor", 0, ...
                    "roughnessFactor", 1), ...
                "extensions", struct("KHR_materials_unlit", struct()));
            meshes{end+1} = struct( ...
                "name", "optima_ticks", ...
                "position", single(optTickPts), ...
                "indices", uint32(optTickIdx), ...
                "material", matIdx, ...
                "mode", 1);
        end
        if ~isempty(optBytes)
            texIdx = numel(imagesPng);
            matIdx = numel(materials);
            imagesPng{end+1} = optBytes;
            materials{end+1} = struct( ...
                "name", "optima_panel", ...
                "doubleSided", true, ...
                "alphaMode", "BLEND", ...
                "pbrMetallicRoughness", struct( ...
                    "baseColorFactor", [1, 1, 1, 1], ...
                    "baseColorTexture", struct("index", texIdx, "texCoord", 0), ...
                    "metallicFactor", 0, ...
                    "roughnessFactor", 1), ...
                "extensions", struct("KHR_materials_unlit", struct()));
            zOpt = double(zVec(1)) + tickLen + 0.002;
            ox0 = optBounds(1); ox1 = optBounds(2); oy0 = optBounds(3); oy1 = optBounds(4);
            meshes{end+1} = struct( ...
                "name", "optima_panel", ...
                "position", single([ox0 oy0 zOpt; ox1 oy0 zOpt; ox1 oy1 zOpt; ox0 oy1 zOpt]), ...
                "texcoord0", single([0 1; 1 1; 1 0; 0 0]), ...
                "indices", uint32([0; 1; 2; 0; 2; 3]), ...
                "material", matIdx, ...
                "mode", 4);
        end
    end

    % Axes, 6-face grid, ticks, and depth labels
    [axMeshes, axMats, axImgs] = buildAssteroidAxes( ...
        xVec, yVec, zVec, pPhys, dPhys, lamPhys, ...
        options.IncludeLabels, ~useFrontPanel, numel(materials), numel(imagesPng));
    meshes = [meshes, axMeshes];
    materials = [materials, axMats];
    imagesPng = [imagesPng, axImgs];

    extsUsed = "KHR_materials_unlit";
    if options.Quantize
        extsUsed = [extsUsed, "KHR_mesh_quantization"];
    end
    writeGlb(dst, meshes, materials, imagesPng, ExtensionsUsed=extsUsed);
end

%% ========================================================================
function [meshes, mats, imgs] = buildAssteroidAxes( ...
        xVec, yVec, zVec, pPhys, dPhys, lamPhys, ...
        includeLabels, includeFrontLabels, matStartIdx, texStartIdx)

    x0 = double(xVec(1)); x1 = double(xVec(end));
    y0 = double(yVec(1)); y1 = 0.5;
    z0 = double(zVec(1)); z1 = double(zVec(end));

    boxPts = [x0 y0 z0; x1 y0 z0; x1 y1 z0; x0 y1 z0; ...
              x0 y0 z1; x1 y0 z1; x1 y1 z1; x0 y1 z1];
    boxIdx = [1; 2; 2; 3; 4; 5; 5; 6; 6; 7; 7; 4; 2; 6; 3; 7];

    gridPts = zeros(0, 3);
    gridIdx = zeros(0, 1);

    function [pts, idxs] = addSeg(pts, idxs, a, b)
        i0 = size(pts, 1);
        pts = [pts; a; b];
        idxs = [idxs; i0; i0 + 1];
    end

    axisPts = [x0 y0 z0; x1 y0 z0; ...
               x0 y0 z0; x0 y1 z0; ...
               x0 y0 z0; x0 y0 z1; ...
               x1 y0 z0; x1 y0 z1];
    axisIdx = (0:7).';
    tickLen = 0.022;

    isDualFrame = (pPhys(end) < 10.0);
    if isDualFrame
        dMaxPhys = dPhys(end);
        uRA = 2.0 / sqrt(3.0);
        pTicks = [0.8, 1.0, uRA, 1.2, 1.4, 1.6, 1.8];
        pTickLbls = ["0.8", "1", "RA", "1.2", "1.4", "1.6", "1.8"];
        dTicks = [0.2, 0.4, 0.6, 0.8];
        dTickLbls = ["0.2", "0.4", "0.6", "0.8"];
        if isDualFrame
            xAxisLbl = "Period {\bf\fontname{Fira Math}\itP/\lambda\bf}";
        end
        yAxisLbl = "Packing Factor {\bf\fontname{Fira Math}\itD/P\bf}";
    else
        dMaxPhys = max(dPhys(end), 1400.0);
        pTicks = ceil(pPhys(1) / 200) * 200 : 200 : floor(pPhys(end));
        pTickLbls = arrayfun(@(v) sprintf("%d", v), pTicks);
        dTicks = ceil(dPhys(1) / 200) * 200 : 200 : floor(dMaxPhys);
        dTickLbls = arrayfun(@(v) sprintf("%d", v), dTicks);
        xAxisLbl = "Lattice Period {\bf\fontname{Fira Math}\itP} (nm)";
        yAxisLbl = "Particle Diameter {\bf\fontname{Fira Math}\itD} (nm)";
    end
    lamTicks = ceil(lamPhys(1) / 100) * 100 : 100 : floor(lamPhys(end));

    rsPhys = 1e7 * (1.0 / lamPhys(1) - 1.0 ./ lamPhys);
    rsTicks = 0 : 1000 : floor(rsPhys(end) / 1000) * 1000;

    pValsW = interp1(pPhys, double(xVec), pTicks, "linear");
    dValsW = interp1([dPhys(1), dMaxPhys], [y0, y1], dTicks, "linear");
    lValsW = interp1(lamPhys, double(zVec), lamTicks, "linear");
    rsValsW = interp1(rsPhys, double(zVec), rsTicks, "linear");

    for tx = pValsW
        [boxPts, boxIdx] = addSeg(boxPts, boxIdx, [tx, y0, z0], [tx, y0 - tickLen, z0]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [tx, y0, z0], [tx, y1, z0]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [tx, y0, z1], [tx, y1, z1]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [tx, y0, z0], [tx, y0, z1]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [tx, y1, z0], [tx, y1, z1]);
    end
    for ty = dValsW
        [boxPts, boxIdx] = addSeg(boxPts, boxIdx, [x0, ty, z0], [x0 - tickLen, ty, z0]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x0, ty, z0], [x1, ty, z0]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x0, ty, z1], [x1, ty, z1]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x0, ty, z0], [x0, ty, z1]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x1, ty, z0], [x1, ty, z1]);
    end
    for tz = lValsW
        [boxPts, boxIdx] = addSeg(boxPts, boxIdx, [x0, y0, tz], [x0, y0 - tickLen, tz]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x0, y0, tz], [x0, y1, tz]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x0, y1, tz], [x1, y1, tz]);
    end
    for tz = rsValsW
        [boxPts, boxIdx] = addSeg(boxPts, boxIdx, [x1, y0, tz], [x1, y0 - tickLen, tz]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x1, y0, tz], [x1, y1, tz]);
        [gridPts, gridIdx] = addSeg(gridPts, gridIdx, [x0, y0, tz], [x1, y0, tz]);
    end

    meshes = { ...
        struct("name", "domain_box_and_ticks", "position", single(boxPts), "indices", uint32(boxIdx), "material", matStartIdx, "mode", 1), ...
        struct("name", "major_gridlines", "position", single(gridPts), "indices", uint32(gridIdx), "material", matStartIdx + 1, "mode", 1), ...
        struct("name", "assteroid_primary_axes", "position", single(axisPts), "indices", uint32(axisIdx), "material", matStartIdx + 2, "mode", 1)};

    mats = { ...
        struct("name", "box_and_ticks_white_70pct_transp", "alphaMode", "BLEND", ...
            "pbrMetallicRoughness", struct("baseColorFactor", [1, 1, 1, 0.30], "metallicFactor", 0, "roughnessFactor", 1), ...
            "extensions", struct("KHR_materials_unlit", struct())), ...
        struct("name", "grid_white_90pct_transp", "alphaMode", "BLEND", ...
            "pbrMetallicRoughness", struct("baseColorFactor", [1, 1, 1, 0.10], "metallicFactor", 0, "roughnessFactor", 1), ...
            "extensions", struct("KHR_materials_unlit", struct())), ...
        struct("name", "assteroid_axes_opaque_white", ...
            "pbrMetallicRoughness", struct("baseColorFactor", [1, 1, 1, 1], "metallicFactor", 0, "roughnessFactor", 1), ...
            "extensions", struct("KHR_materials_unlit", struct()))};

    imgs = {};
    if ~includeLabels
        return;
    end

    xm = 0.5 * (x0 + x1); ym = 0.5 * (y0 + y1); zm = 0.5 * (z0 + z1);

    % Merged depth panels: 1 PNG for Wavelength (left, readable from -X) + 1 PNG for Raman Shift (right, readable from +X)
    depthPanels = { ...
        {"panel_lam", "Wavelength \lambda (nm)", lamTicks, lValsW, x0, z1, z0}, ...
        {"panel_rs",  "Raman Shift \Delta\nu (cm^{-1})", rsTicks, rsValsW, x1, z0, z1}};

    for k = 1:numel(depthPanels)
        dp = depthPanels{k};
        [pngBytes, pBounds] = renderDepthPanelPng(dp{2}, dp{3}, dp{4}, dp{6}, dp{7}, y0);
        zA = pBounds(1); zB = pBounds(2); yA = pBounds(3); yB = pBounds(4);
        xPlane = dp{5};
        posQ = single([xPlane, yA, zA; xPlane, yA, zB; xPlane, yB, zB; xPlane, yB, zA]);
        uvQ = single([0 1; 1 1; 1 0; 0 0]);
        idxQ = uint32([0; 1; 2; 0; 2; 3]);

        texIdx = texStartIdx + numel(imgs);
        matIdx = matStartIdx + numel(mats);
        imgs{end+1} = pngBytes; %#ok<AGROW>
        mats{end+1} = struct( ...
            "name", dp{1} + "_mat", ...
            "doubleSided", true, ...
            "alphaMode", "BLEND", ...
            "pbrMetallicRoughness", struct( ...
                "baseColorFactor", [1, 1, 1, 1], ...
                "baseColorTexture", struct("index", texIdx, "texCoord", 0), ...
                "metallicFactor", 0, ...
                "roughnessFactor", 1), ...
            "extensions", struct("KHR_materials_unlit", struct())); %#ok<AGROW>
        meshes{end+1} = struct( ...
            "name", dp{1}, ...
            "position", posQ, ...
            "texcoord0", uvQ, ...
            "indices", idxQ, ...
            "material", matIdx, ...
            "mode", 4); %#ok<AGROW>
    end

    if includeFrontLabels
        cards = { ...
            {"axis_P", "Lattice Period \itP\bf (nm)", [xm, y0 - 0.095, z0], [1 0 0], [0 1 0], 0.026, [1 1 1], 9.5}, ...
            {"axis_D", "Particle Diameter \itD\bf (nm)", [x0 - 0.105, ym, z0], [0 1 0], [-1 0 0], 0.026, [1 1 1], 9.5}};
        for k = 1:numel(cards)
            c = cards{k};
            [pngBytes, aspect] = renderLabelPng(c{2}, c{7}, c{8}, "bold");
            [posQ, uvQ, idxQ] = makeLabelQuad(c{3}, c{4}, c{5}, c{6}, aspect);
            texIdx = texStartIdx + numel(imgs);
            matIdx = matStartIdx + numel(mats);
            imgs{end+1} = pngBytes; %#ok<AGROW>
            mats{end+1} = struct( ...
                "name", c{1} + "_mat", ...
                "doubleSided", true, ...
                "alphaMode", "BLEND", ...
                "pbrMetallicRoughness", struct( ...
                    "baseColorFactor", [1, 1, 1, 1], ...
                    "baseColorTexture", struct("index", texIdx, "texCoord", 0), ...
                    "metallicFactor", 0, ...
                    "roughnessFactor", 1), ...
                "extensions", struct("KHR_materials_unlit", struct())); %#ok<AGROW>
            meshes{end+1} = struct( ...
                "name", c{1}, ...
                "position", posQ, ...
                "texcoord0", uvQ, ...
                "indices", idxQ, ...
                "material", matIdx, ...
                "mode", 4); %#ok<AGROW>
        end
    end
end

function [pos, uv, idx] = makeLabelQuad(ctr, rightV, upV, hWorld, aspect)
    r = rightV / max(norm(rightV), 1e-8);
    u = upV / max(norm(upV), 1e-8);
    hw = 0.5 * hWorld * aspect;
    hh = 0.5 * hWorld;
    pos = single([ctr - hw*r - hh*u; ctr + hw*r - hh*u; ctr + hw*r + hh*u; ctr - hw*r + hh*u]);
    uv = single([0 1; 1 1; 1 0; 0 0]);
    idx = uint32([0; 1; 2; 0; 2; 3]);
end

%% ========================================================================
function [pngBytes, aspect] = renderLabelPng(txt, fgRgb, fontSize, fontWeight)
    if nargin < 4, fontWeight = "normal"; end
    figW = 4.0; figH = 0.8; dpi = 260;
    fig = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
        "Units", "inches", "Position", [1, 1, figW, figH]);
    fig.PaperUnits = "inches";
    fig.PaperPosition = [0, 0, figW, figH];
    ax = axes(fig, "Position", [0, 0, 1, 1], "Color", "none");
    axis(ax, "off");
    text(ax, 0.5, 0.5, txt, "FontName", "Fira Sans", "FontSize", fontSize, ...
        "FontWeight", fontWeight, "Color", fgRgb, "HorizontalAlignment", "center", ...
        "VerticalAlignment", "middle", "Interpreter", "tex");

    [rgb, alpha] = differenceMatteFigure(fig, dpi);
    close(fig);

    [r0, r1, c0, c1] = alphaBoundingBox(alpha, 4);
    rgb = rgb(r0:r1, c0:c1, :);
    alpha = alpha(r0:r1, c0:c1);
    aspect = size(rgb, 2) / max(size(rgb, 1), 1);
    pngBytes = encodeRgbaPngBytes(rgb, alpha);
end

function [pngBytes, bounds] = renderDepthPanelPng(axisTitle, tickVals, tickZs, zLeft, zRight, yTop)
%renderDepthPanelPng Render depth axis title (bold white) + tick numbers (70% transparent white) into one PNG.
    yBot = yTop - 0.14;
    hWorld = yTop - yBot;
    % Add small Z margin beyond [zLeft, zRight] so end tick numbers aren't clipped
    zSpan = zRight - zLeft; % signed (+1 on left, -1 on right)
    zPad = 0.08 * zSpan;
    zA = zLeft - zPad;
    zB = zRight + zPad;
    wWorld = abs(zB - zA);
    bounds = [zA, zB, yBot, yTop];

    figW = 4.6;
    figH = figW * hWorld / wWorld;
    dpi = 280;

    % Pass 1: Bold white axis title (alpha = 1.0)
    fig1 = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
        "Units", "inches", "Position", [1, 1, figW, figH]);
    fig1.PaperUnits = "inches"; fig1.PaperPosition = [0, 0, figW, figH];
    ax1 = axes(fig1, "Position", [0, 0, 1, 1], "Color", "none");
    axis(ax1, "off"); xlim(ax1, [0, 1]); ylim(ax1, [0, 1]);
    text(ax1, 0.5, 0.28, axisTitle, "FontName", "Fira Sans", "FontSize", 8.0, ...
        "FontWeight", "bold", "Color", [1, 1, 1], "HorizontalAlignment", "center", ...
        "VerticalAlignment", "middle", "Interpreter", "tex");
    [rgb1, alpha1] = differenceMatteFigure(fig1, dpi);
    close(fig1);
    alpha1 = alpha1 * 0.30;

    % Pass 2: Regular white tick numbers (scaled to 70% transparent -> alpha * 0.30)
    fig2 = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
        "Units", "inches", "Position", [1, 1, figW, figH]);
    fig2.PaperUnits = "inches"; fig2.PaperPosition = [0, 0, figW, figH];
    ax2 = axes(fig2, "Position", [0, 0, 1, 1], "Color", "none");
    hold(ax2, "on");
    axis(ax2, "off"); xlim(ax2, [0, 1]); ylim(ax2, [0, 1]);
    for k = 1:numel(tickVals)
        uX = (tickZs(k) - zA) / (zB - zA);
        text(ax2, uX, 0.68, sprintf("{}%d", tickVals(k)), "FontName", "Fira Sans", ...
            "FontSize", 7.0, "FontWeight", "normal", "Color", [1, 1, 1], ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    end
    [rgb2, alpha2] = differenceMatteFigure(fig2, dpi);
    close(fig2);
    alpha2 = alpha2 * 0.30;

    [outRgb, outAlpha] = porterDuffOver(rgb1, alpha1, rgb2, alpha2);
    pngBytes = encodeRgbaPngBytes(outRgb, outAlpha);
end

function [pngBytes, bounds] = renderFrontPanelPng( ...
        normSlice0, pPhys, dPhys, metricLabel, rgbRamp, rawMin, rawMax, logScale, ...
        alphaCurve, alphaGamma, alphaMax, bands, bandRange)

    isDualFrame = (pPhys(end) < 10.0);
    if isDualFrame
        xSpan = numel(pPhys) / max(numel(dPhys), 1);
    else
        xSpan = 1.0;
    end
    xHalf = 0.5 * xSpan;
    xMin = -xHalf - 0.28; xMax = xHalf + 0.28;
    yMin = -0.72; yMax = 0.64;
    wWorld = xMax - xMin;
    hWorld = yMax - yMin;
    bounds = [xMin, xMax, yMin, yMax];

    figW = 6.2 * (wWorld / 1.56);
    figH = figW * hWorld / wWorld;
    dpi = 300;
    if isDualFrame
        dMaxPhys = dPhys(end);
        uRA = 2.0 / sqrt(3.0);
        pTicks = [0.8, 1.0, uRA, 1.2, 1.4, 1.6, 1.8];
        pTickLbls = ["0.8", "1", "RA", "1.2", "1.4", "1.6", "1.8"];
        dTicks = [0.2, 0.4, 0.6, 0.8];
        dTickLbls = ["0.2", "0.4", "0.6", "0.8"];
        if contains(metricLabel, "\lambda_L")
            xAxisLbl = "Scaled Period {\bf\fontname{Fira Math}\itP/\lambda_L\bf}";
        else
            xAxisLbl = "Scaled Period {\bf\fontname{Fira Math}\itP/\lambda_R\bf}";
        end
        yAxisLbl = "Packing Factor {\bf\fontname{Fira Math}\itD/P\bf}";
    else
        dMaxPhys = max(dPhys(end), 1400.0);
        pTicks = ceil(pPhys(1) / 200) * 200 : 200 : floor(pPhys(end));
        pTickLbls = arrayfun(@(v) sprintf("%d", v), pTicks);
        dTicks = ceil(dPhys(1) / 200) * 200 : 200 : floor(dMaxPhys);
        dTickLbls = arrayfun(@(v) sprintf("%d", v), dTicks);
        xAxisLbl = "Lattice Period {\bf\fontname{Fira Math}\itP} (nm)";
        yAxisLbl = "Particle Diameter {\bf\fontname{Fira Math}\itD} (nm)";
    end
    axPos = [(-xHalf - xMin) / wWorld, (-0.5 - yMin) / hWorld, xSpan / wWorld, 1.0 / hWorld];
    cbPos = [(xHalf + 0.06 - xMin) / wWorld, (-0.50 - yMin) / hWorld, 0.036 / wWorld, 0.42 / hWorld];

    if logScale
        vLo = log10(max(rawMin, 1e-6));
        vHi = log10(max(rawMax, rawMin * 1.01));
        if rawMax > 2e5
            decTicks = ceil(vLo - 0.05) : floor(vHi + 0.02);
            if numel(decTicks) > 6
                stepDec = ceil(numel(decTicks) / 5);
                decTicks = decTicks(1:stepDec:end);
            end
            keep = 10 .^ decTicks;
            cbTicks = (log10(keep) - vLo) / max(vHi - vLo, 1e-9);
            cbLabels = arrayfun(@(p) sprintf("10^{%d}", p), decTicks, "UniformOutput", false);
        else
            cands = [0.1, 0.3, 1, 3, 10, 30, 100, 300, 1000, 3000, 10000, 30000, 100000];
            keep = cands(cands >= rawMin * 0.95 & cands <= rawMax * 1.02);
            if numel(keep) < 2, keep = 10 .^ linspace(vLo, vHi, 4); end
            cbTicks = (log10(keep) - vLo) / max(vHi - vLo, 1e-9);
            cbLabels = arrayfun(@(v) sprintf("%g", v), keep, "UniformOutput", false);
        end
    else
        cbTicks = linspace(0, 1, 5);
        cbLabels = arrayfun(@(v) sprintf("%.3g", v), linspace(rawMin, rawMax, 5), "UniformOutput", false);
    end

    % --- Pass 1: Bold white metric title (9 pt bold, Fira Sans + Fira Math bold, alpha = 1.0) ---
    fig1 = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
        "Units", "inches", "Position", [1, 1, figW, figH]);
    fig1.PaperUnits = "inches"; fig1.PaperPosition = [0, 0, figW, figH];

    axOverlay = axes(fig1, "Position", [0, 0, 1, 1], "Color", "none", "HitTest", "off");
    axis(axOverlay, "off"); xlim(axOverlay, [0, 1]); ylim(axOverlay, [0, 1]);
    text(axOverlay, (0.0 - xMin) / wWorld, (0.545 - yMin) / hWorld, ...
        "{\bf\fontname{Fira Math}" + string(metricLabel) + "}", ...
        "FontName", "Fira Sans", "FontSize", 9.0, "FontWeight", "bold", "Color", [1, 1, 1], ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");

    [fgRgb1, fgAlpha1] = differenceMatteFigure(fig1, dpi);
    close(fig1);

    % --- Pass 1b: Colorbar gradient/banded-bars + outline (50% transparent -> alpha * 0.50) ---
    figCb = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
        "Units", "inches", "Position", [1, 1, figW, figH]);
    figCb.PaperUnits = "inches"; figCb.PaperPosition = [0, 0, figW, figH];
    cbAx1 = axes(figCb, "Position", cbPos, "PositionConstraint", "innerposition", "Color", "none");
    uCb = linspace(0, 1, size(rgbRamp, 1)).';
    if ~isempty(bands) && bands > 1
        levels = linspace(bandRange(1), bandRange(2), bands);
        binIdxCb = sum(uCb >= levels, 2);
        uCbQ = levels(max(binIdxCb, 1)).';
        cIdxCb = min(max(round(uCbQ * (size(rgbRamp, 1) - 1)) + 1, 1), size(rgbRamp, 1));
        cbRgbRamp = rgbRamp(cIdxCb, :);
        cbAlphaData = double(binIdxCb > 0);
        image(cbAx1, 1, uCb, reshape(cbRgbRamp, [], 1, 3), "AlphaData", cbAlphaData);
    else
        image(cbAx1, 1, uCb, reshape(rgbRamp, [], 1, 3));
    end
    cbAx1.YDir = "normal"; cbAx1.XTick = []; cbAx1.YTick = cbTicks; cbAx1.YTickLabel = {};
    cbAx1.YAxisLocation = "right"; cbAx1.Box = "on";
    cbAx1.XColor = [1, 1, 1]; cbAx1.YColor = [1, 1, 1];
    cbAx1.LineWidth = 0.75; cbAx1.TickDir = "out"; cbAx1.TickLength = [0.04, 0.04];

    [cbRgb, cbAlpha] = differenceMatteFigure(figCb, dpi);
    close(figCb);
    cbAlpha = cbAlpha * 0.50;
    [fgRgb1, fgAlpha1] = porterDuffOver(fgRgb1, fgAlpha1, cbRgb, cbAlpha);

    % --- Pass 2: Bold axis labels (8pt) + regular tick numbers (7pt), 70% transparent -> alpha * 0.30 ---
    fig2 = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
        "Units", "inches", "Position", [1, 1, figW, figH]);
    fig2.PaperUnits = "inches"; fig2.PaperPosition = [0, 0, figW, figH];
    ax2 = axes(fig2, "Position", [0, 0, 1, 1], "Color", "none");
    hold(ax2, "on");
    axis(ax2, "off"); xlim(ax2, [0, 1]); ylim(ax2, [0, 1]);
    text(ax2, (0.0 - xMin) / wWorld, (-0.615 - yMin) / hWorld, xAxisLbl, ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "bold", "Color", [1, 1, 1], ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    text(ax2, (-xHalf - 0.140 - xMin) / wWorld, (0.0 - yMin) / hWorld, yAxisLbl, ...
        "FontName", "Fira Sans", "FontSize", 8.0, "FontWeight", "bold", "Color", [1, 1, 1], ...
        "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Rotation", 90, "Interpreter", "tex");
    if isDualFrame
        xwRA = ((uRA - pPhys(1)) / max(pPhys(end) - pPhys(1), 1e-9) - 0.5) * xSpan;
        plot(ax2, [(xwRA - xMin) / wWorld, (xwRA - xMin) / wWorld], [(-0.5 - yMin) / hWorld, (0.5 - yMin) / hWorld], ...
            "--", "Color", [1, 1, 1, 0.72], "LineWidth", 0.85);
    end

    for k = 1:numel(pTicks)
        xw = ((pTicks(k) - pPhys(1)) / max(pPhys(end) - pPhys(1), 1e-9) - 0.5) * xSpan;
        text(ax2, (xw - xMin) / wWorld, (-0.548 - yMin) / hWorld, "{}" + pTickLbls(k), ...
            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", "Color", [1, 1, 1], ...
            "HorizontalAlignment", "center", "VerticalAlignment", "middle", "Interpreter", "tex");
    end
    for k = 1:numel(dTicks)
        yw = (dTicks(k) - dPhys(1)) / max(dMaxPhys - dPhys(1), 1e-9) - 0.5;
        text(ax2, (-xHalf - 0.042 - xMin) / wWorld, (yw - yMin) / hWorld, "{}" + dTickLbls(k), ...
            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", "Color", [1, 1, 1], ...
            "HorizontalAlignment", "right", "VerticalAlignment", "middle", "Interpreter", "tex");
    end
    for k = 1:numel(cbTicks)
        yw = -0.50 + cbTicks(k) * 0.42;
        text(ax2, (xHalf + 0.115 - xMin) / wWorld, (yw - yMin) / hWorld, "{}" + string(cbLabels{k}), ...
            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "normal", "Color", [1, 1, 1], ...
            "HorizontalAlignment", "left", "VerticalAlignment", "middle", "Interpreter", "tex");
    end

    [fgRgb2, fgAlpha2] = differenceMatteFigure(fig2, dpi);
    close(fig2);
    fgAlpha2 = fgAlpha2 * 0.30;

    [fgRgb, fgAlpha] = porterDuffOver(fgRgb1, fgAlpha1, fgRgb2, fgAlpha2);

    % Composite exact RGBA 785 nm front slice behind the foreground axes/ticks/colorbar
    [H, W, ~] = size(fgRgb);
    col0 = max(1, round(axPos(1) * W) + 1);
    col1 = min(W, round((axPos(1) + axPos(3)) * W));
    row1 = max(1, round((1.0 - axPos(2)) * H));
    row0 = max(1, round((1.0 - (axPos(2) + axPos(4))) * H) + 1);
    hSlicePx = row1 - row0 + 1;
    wSlicePx = col1 - col0 + 1;

    sl = double(normSlice0).'; % [nD x nP]
    valid = isfinite(sl);
    [pG, dG] = ndgrid(dPhys, pPhys); %#ok<ASGLU>
    % Resample slice onto exact pixel grid of [pPhys(1)..pPhys(end)] x [dPhys(1)..dMaxPhys]
    pQ = linspace(pPhys(1), pPhys(end), wSlicePx);
    dQ = linspace(dMaxPhys, dPhys(1), hSlicePx); % top row = dMaxPhys, bottom row = dPhys(1)
    [dGridQ, pGridQ] = ndgrid(dQ, pQ);
    slQ = interp2(pPhys, dPhys, sl, pGridQ, dGridQ, "linear", NaN);
    validQ = isfinite(slQ);
    uQ = min(max(slQ, 0.0), 1.0);
    uQ(~validQ) = 0.0;

    if contains(metricLabel, "/ \langleEF\rangle_V")
        figC = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
            "Units", "inches", "Position", [1, 1, figW, figH]);
        figC.PaperUnits = "inches"; figC.PaperPosition = [0, 0, figW, figH];
        axC = axes(figC, "Position", axPos, "PositionConstraint", "innerposition", "Color", "none");
        axis(axC, "off");
        cLevels = linspace(bandRange(1), bandRange(2), max(bands, 15));
        contour(axC, pPhys, dPhys, double(normSlice0).', cLevels, "LineColor", [1, 1, 1], "LineWidth", 0.6);
        set(axC, "YDir", "normal", "XLim", [pPhys(1), pPhys(end)], "YLim", [dPhys(1), dMaxPhys]);
        axis(axC, "off");
        [cRgb, cAlpha] = differenceMatteFigure(figC, dpi);
        close(figC);
        [outRgb, outAlpha] = porterDuffOver(fgRgb, fgAlpha, cRgb, cAlpha * 0.50);
    elseif ~isempty(bands) && bands > 1
        levels = linspace(bandRange(1), bandRange(2), bands);
        % Place contour band edges exactly at `levels` so they match 3D isosurface intersections
        binIdx = sum(uQ(:) >= levels, 2);
        belowMask = binIdx == 0;
        uQ = reshape(levels(max(binIdx, 1)), size(uQ));
        validQ(belowMask) = false;
    end

    cIdxQ = min(max(round(uQ * (size(rgbRamp, 1) - 1)) + 1, 1), size(rgbRamp, 1));
    slRgb = reshape(rgbRamp(cIdxQ(:), :), hSlicePx, wSlicePx, 3);
    slAlpha = zeros(hSlicePx, wSlicePx);
    slAlpha(validQ) = safeAlphaMap(uQ(validQ), alphaCurve, alphaGamma, alphaMax);

    [outRgb, outAlpha] = porterDuffOver(fgRgb(row0:row1, col0:col1, :), fgAlpha(row0:row1, col0:col1), slRgb, slAlpha);
    fgRgb(row0:row1, col0:col1, :) = outRgb;
    fgAlpha(row0:row1, col0:col1) = outAlpha;
    pngBytes = encodeRgbaPngBytes(fgRgb, fgAlpha);
end

function [outRgb, outAlpha] = porterDuffOver(fgRgb, fgAlpha, bgRgb, bgAlpha)
    fgPremul = fgRgb .* fgAlpha;
    bgPremul = bgRgb .* bgAlpha;
    outAlpha = min(max(fgAlpha + bgAlpha .* (1.0 - fgAlpha), 0.0), 1.0);
    outPremul = fgPremul + bgPremul .* (1.0 - fgAlpha);
    outRgb = zeros(size(outPremul));
    nz = outAlpha > 1e-5;
    for c = 1:3
        ch = zeros(size(outAlpha));
        pm = outPremul(:, :, c);
        ch(nz) = min(max(pm(nz) ./ outAlpha(nz), 0.0), 1.0);
        outRgb(:, :, c) = ch;
    end
end

function [rgb, alpha] = differenceMatteFigure(fig, dpi)
    tB = [tempname '.png'];
    tW = [tempname '.png'];
    cObj = onCleanup(@() safeDeleteFiles({tB, tW}));

    fig.Color = "k";
    print(fig, tB, "-dpng", sprintf("-r%d", dpi));
    fig.Color = "w";
    print(fig, tW, "-dpng", sprintf("-r%d", dpi));

    IB = im2double(imread(tB));
    IW = im2double(imread(tW));
    alpha = min(max(1.0 - mean(IW - IB, 3), 0.0), 1.0);
    rgb = zeros(size(IB));
    nz = alpha > 1e-4;
    for c = 1:3
        ch = zeros(size(alpha));
        ibC = IB(:, :, c);
        ch(nz) = min(max(ibC(nz) ./ alpha(nz), 0.0), 1.0);
        rgb(:, :, c) = ch;
    end
end

function [r0, r1, c0, c1] = alphaBoundingBox(alpha, pad)
    [rows, cols] = find(alpha > 0.01);
    if isempty(rows)
        r0 = 1; r1 = size(alpha, 1); c0 = 1; c1 = size(alpha, 2);
        return;
    end
    r0 = max(1, min(rows) - pad);
    r1 = min(size(alpha, 1), max(rows) + pad);
    c0 = max(1, min(cols) - pad);
    c1 = min(size(alpha, 2), max(cols) + pad);
end

function bytes = encodeRgbaPngBytes(rgb, alpha)
    tmp = [tempname '.png'];
    cObj = onCleanup(@() safeDeleteFiles({tmp}));
    imwrite(uint8(round(rgb * 255)), tmp, "Alpha", uint8(round(alpha * 255)));
    fid = fopen(tmp, "rb");
    bytes = fread(fid, Inf, "*uint8");
    fclose(fid);
end

function safeDeleteFiles(files)
    for k = 1:numel(files)
        if isfile(files{k})
            try delete(files{k}); catch; end
        end
    end
end

function [pngBytes, bounds, tickPts, tickIdx] = renderOptimaPanelPng( ...
        optima, metric, pPhys, dPhys, z0, tickLen, optimaAlpha)
%renderOptimaPanelPng Render perpendicular callout ticks + all-white 50% transparent labels at z0 + tickLen.
    pngBytes = uint8.empty(0, 1);
    bounds = [0, 0, 0, 0];
    tickPts = zeros(0, 3);
    tickIdx = zeros(0, 1);
    if ~isstruct(optima) || ~isfield(optima, "optimizedMetric")
        return;
    end
    switch metric
        case "Abs"
            metricField = "Abs_laser";
        case "EF_max"
            metricField = "EF_max_laser";
        case "EE_V"
            metricField = "EE_V_laser";
        case "EE_S"
            metricField = "EE_S_laser";
        otherwise
            metricField = metric + "_laser";
    end
    idx = (string(optima.optimizedMetric(:)) == metricField);
    if ~any(idx)
        return;
    end

    tags = string(optima.basinTag(idx));
    Ps = double(optima.period(idx));
    Ds = 2 * double(optima.radius(idx));

    xMin = -0.56; xMax = 0.56;
    yMin = -0.56; yMax = 0.56;
    wWorld = xMax - xMin;
    hWorld = yMax - yMin;
    bounds = [xMin, xMax, yMin, yMax];

    figW = 4.6;
    figH = figW * hWorld / wWorld;
    dpi = 300;
    dMaxPhys = max(dPhys(end), 1400.0);
    axPos = [(-0.5 - xMin) / wWorld, (-0.5 - yMin) / hWorld, 1.0 / wWorld, 1.0 / hWorld];

    fig = figure("Visible", "off", "Color", "k", "InvertHardcopy", "off", ...
        "Units", "inches", "Position", [1, 1, figW, figH]);
    fig.PaperUnits = "inches"; fig.PaperPosition = [0, 0, figW, figH];
    ax = axes(fig, "Position", axPos, "PositionConstraint", "innerposition", "Color", "none");
    hold(ax, "on");
    xlim(ax, [pPhys(1), pPhys(end)]);
    ylim(ax, [dPhys(1), dMaxPhys]);
    axis(ax, "off");

    for k = 1:numel(tags)
        pk = Ps(k);
        dk = Ds(k);
        tagStr = char(tags(k));
        if ~isfinite(pk) || ~isfinite(dk)
            continue;
        end

        xw = (pk - pPhys(1)) / max(pPhys(end) - pPhys(1), 1e-9) - 0.5;
        yw = (dk - dPhys(1)) / max(dMaxPhys - dPhys(1), 1e-9) - 0.5;
        i0 = size(tickPts, 1);
        tickPts = [tickPts; xw, yw, z0; xw, yw, z0 + tickLen]; %#ok<AGROW>
        tickIdx = [tickIdx; i0; i0 + 1]; %#ok<AGROW>

        text(ax, pk, dk, tagStr, ...
            "FontName", "Fira Sans", "FontSize", 7.0, "FontWeight", "bold", ...
            "Color", [1, 1, 1], "HorizontalAlignment", "center", ...
            "VerticalAlignment", "middle", "Interpreter", "none");
    end

    [rgb, alpha] = differenceMatteFigure(fig, dpi);
    close(fig);
    alpha = alpha * optimaAlpha;
    pngBytes = encodeRgbaPngBytes(rgb, alpha);
end
