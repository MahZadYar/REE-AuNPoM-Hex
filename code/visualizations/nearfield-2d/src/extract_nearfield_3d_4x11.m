function extract_nearfield_3d_4x11()
%extract_nearfield_3d_4x11 Extract 3D electric-field data (sel9: SERS Volume Accessible)
%   for all 44 laser-line optima (4 metrics x 11 basins) from
%   Hexagonal Lattice SERS Sphere.mph into Database/Raw/Simulation/nearfield-3d/*.mat.

    thisDir = string(fileparts(mfilename("fullpath")));
    rootDir = fileparts(fileparts(fileparts(fileparts(thisDir))));
    outDir  = fullfile(rootDir, "Database", "Raw", "Simulation", "nearfield-3d");
    if ~isfolder(outDir)
        mkdir(outDir);
    end

    % Load canonical 4x11 table for exact (Metric, Basin) labeling
    T = export_comsol_laser_optima();

    mphPath = "D:\~Projects\COMSOL\SERS\Hexagonal Lattice\Hexagonal Lattice SERS Sphere.mph";
    [port, ~] = mphstartcomsolmphserver('hide', 'on', 'timeout', 60);
    mphstart(port);
    import com.comsol.model.*;
    import com.comsol.model.util.*;
    cleanupConn = onCleanup(@() ModelUtil.disconnect());

    fprintf("[LiveLink] Loading %s...\n", mphPath);
    model = mphload(mphPath, 'Model');
    model.hist.disable;

    dsetTmp = model.result.dataset.create('dset_tmp', 'Solution');

    metricMap = containers.Map( ...
        {'Abs_laser', 'EF_max_laser', 'EE_V_laser', 'EE_S_laser'}, ...
        {'AbsL', 'E4L', 'EEvL', 'EEsL'});

    manifestRows = cell(0, 8);
    solTags = cellstr(string(model.sol.tags()));
    sweepSols = solTags(startsWith(string(solTags), "sol"));

    % Map each sol3..sol46 to its (period_nm, r_nm)
    nExtracted = 0;
    for k = 3:46
        st = sprintf('sol%d', k);
        if ~ismember(st, sweepSols)
            warning("Solution %s not found, skipping.", st);
            continue;
        end
        si = mphsolinfo(model, 'soltag', st, 'nu', 'on');
        p_nm = si.paramsweepvals(1, 1) * 1e9;
        r_nm = si.paramsweepvals(2, 1) * 1e9;
        wl_nm = si.solvals(1);

        % Match to canonical 4x11 table row (nearest within 0.05 nm)
        dist = hypot(T.P_nm - p_nm, T.r_nm - r_nm);
        [minD, rowIdx] = min(dist);
        if minD > 0.1
            warning("%s (P=%.3f, r=%.3f) did not match table cleanly (minD=%.3f nm).", st, p_nm, r_nm, minD);
        end

        metricName = char(T.Metric(rowIdx));
        basinName  = char(T.Basin(rowIdx));
        mSlug = metricMap(metricName);
        bSlug = strrep(strrep(strrep(basinName, '|', ''), '-', 'm'), '+', 'p');
        baseName = sprintf("nearfield-3d-%s-%s", mSlug, bSlug);
        matPath  = fullfile(outDir, baseName + ".mat");

        dsetTmp.set('solution', st);
        pd = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE', 'dom'}, ...
            'dataset', 'dset_tmp', ...
            'edim', 'domain', 'refine', 1, 'smooth', 'material', 'complexout', 'on');

        pdSurf = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE'}, ...
            'dataset', 'dset_tmp', 'selection', 'sel2', ...
            'edim', 'boundary', 'refine', 1, 'smooth', 'material', 'complexout', 'on');

        domIds = struct();
        domIds.SERS_Volume = uint16(mphgetselection(model.selection('sel3')).entities);
        domIds.Particle    = uint16(mphgetselection(model.selection('geom1_sph1_dom')).entities);
        domIds.Gap_Region  = uint16(mphgetselection(model.selection('geom1_cyl1_dom')).entities);
        domIds.Superstrate = uint16(mphgetselection(model.selection('geom1_ext1_dom')).entities);

        nf = struct();
        nf.soltag     = string(st);
        nf.metric     = string(metricName);
        nf.metricSlug = string(mSlug);
        nf.basin      = string(basinName);
        nf.basinSlug  = string(bSlug);
        nf.P_nm       = p_nm;
        nf.r_nm       = r_nm;
        nf.D_nm       = 2 * r_nm;
        nf.wl_nm      = wl_nm;
        nf.selection  = "all domains + sel2 (SERS Surface)";
        nf.p_nm       = pd.p;                 % [3 x Npts] in nm
        nf.t          = uint32(pd.t) + 1;     % 1-based [4 x Nelem]
        nf.dom        = uint16(real(pd.d5(:))); % COMSOL domain ID per vertex
        nf.domIds     = domIds;
        nf.Ex         = complex(pd.d1(:));    % [Npts x 1] complex V/m
        nf.Ey         = complex(pd.d2(:));    % [Npts x 1] complex V/m
        nf.Ez         = complex(pd.d3(:));    % [Npts x 1] complex V/m
        nf.normE      = real(pd.d4(:));       % [Npts x 1] V/m
        nf.surf_p_nm  = pdSurf.p;             % [3 x Nsurf] in nm
        nf.surf_t     = uint32(pdSurf.t) + 1; % 1-based [3 x Ntri]
        nf.surf_Ex    = complex(pdSurf.d1(:));
        nf.surf_Ey    = complex(pdSurf.d2(:));
        nf.surf_Ez    = complex(pdSurf.d3(:));
        nf.surf_normE = real(pdSurf.d4(:));

        save(matPath, '-struct', 'nf', '-v7.3');
        nExtracted = nExtracted + 1;
        manifestRows(end+1, :) = {baseName + ".mat", st, metricName, basinName, p_nm, 2*r_nm, size(pd.p, 2), size(pd.t, 2)};
        fprintf("[%2d/44] %s | %s (%s) | P=%.2f D=%.2f | Npts=%d Nelem=%d max|E|=%.2f\n", ...
            nExtracted, st, baseName, basinName, p_nm, 2*r_nm, size(pd.p, 2), size(pd.t, 2), max(nf.normE));
    end

    manifestTbl = cell2table(manifestRows, ...
        VariableNames=["File", "SolTag", "Metric", "Basin", "P_nm", "D_nm", "Npts", "Nelem"]);
    writetable(manifestTbl, fullfile(outDir, "manifest.csv"));
    fprintf("[nearfield-3d] Done: %d files + manifest.csv saved to %s\n", nExtracted, outDir);

    ModelUtil.remove('Model');
    ModelUtil.clear;
end
