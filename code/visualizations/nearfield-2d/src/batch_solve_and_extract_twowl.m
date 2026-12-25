function batch_solve_and_extract_twowl(mphPath)
%batch_solve_and_extract_twowl Solve and extract the remaining 7 dual-wavelength
%   EE_V_broad optima in a single COMSOL LiveLink session.

    arguments
        mphPath (1,1) string = "D:\~Projects\COMSOL\SERS\Hexagonal Lattice\Hexagonal Lattice SERS Sphere.mph"
    end

    thisDir = string(fileparts(mfilename("fullpath")));
    rootDir = fileparts(fileparts(fileparts(fileparts(thisDir))));
    outDir  = fullfile(rootDir, "Database", "Raw", "Simulation", "nearfield-3d");
    if ~isfolder(outDir)
        mkdir(outDir);
    end

    runs = {
        "1|2+", 860.6500, 267.1900,  979.80;
        "1|3-", 904.5100, 374.0000,  983.75;
        "1|3+", 883.0300, 389.3800, 1010.93;
        "2|2", 1252.5800, 265.3300, 1103.97;
        "2|3", 1219.8800, 403.6800, 1100.65;
        "2|4", 1170.5100, 473.0400,  955.49;
        "2|5", 1123.2200, 548.3200, 1044.11;
    };

    [port, ~] = mphstartcomsolmphserver('hide', 'on', 'timeout', 60);
    mphstart(port);
    import com.comsol.model.*;
    import com.comsol.model.util.*;
    cleanupConn = onCleanup(@() ModelUtil.disconnect());

    fprintf("[LiveLink] Loading %s...\n", mphPath);
    model = mphload(mphPath, 'Model');
    model.hist.disable;

    dsetTmp = model.result.dataset.create('dset_tmp', 'Solution');

    domIds = struct();
    domIds.SERS_Volume = uint16(mphgetselection(model.selection('sel3')).entities);
    domIds.Particle    = uint16(mphgetselection(model.selection('geom1_sph1_dom')).entities);
    domIds.Gap_Region  = uint16(mphgetselection(model.selection('geom1_cyl1_dom')).entities);
    domIds.Superstrate = uint16(mphgetselection(model.selection('geom1_ext1_dom')).entities);

    nRuns = size(runs, 1);
    for k = 1:nRuns
        basinName = runs{k, 1};
        p_nm      = runs{k, 2};
        r_nm      = runs{k, 3};
        wl_R_nm   = runs{k, 4};

        bSlug = strrep(strrep(strrep(basinName, '|', ''), '-', 'm'), '+', 'p');
        matPath = fullfile(outDir, sprintf("nearfield-3d-EEvBroad-%s.mat", bSlug));

        model.study('std2').feature('param').set('plistarr', ...
            {sprintf('%.4f', p_nm), sprintf('%.4f', r_nm)});
        model.study('std2').feature('wave').set('plist', ...
            sprintf('785 %.2f', wl_R_nm));

        fprintf("[%d/%d] Solving std2 for %s (P=%.4f, r=%.4f, wl=[785, %.2f])...\n", ...
            k, nRuns, basinName, p_nm, r_nm, wl_R_nm);
        t0 = tic;
        model.study('std2').run();
        fprintf("[%d/%d] Solved in %.1f s.\n", k, nRuns, toc(t0));

        tags = cellstr(string(model.sol.tags()));
        solTag = "sol3";
        if ~ismember(char(solTag), tags)
            solTag = string(tags{end});
        end
        dsetTmp.set('solution', char(solTag));

        si = mphsolinfo(model, 'soltag', char(solTag), 'nu', 'on');
        p_chk = si.paramsweepvals(1, 1) * 1e9;
        r_chk = si.paramsweepvals(2, 1) * 1e9;
        wls_nm = si.solvals(:)' * 1e9;

        pdL = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE', 'dom'}, ...
            'dataset', 'dset_tmp', 'solnum', 1, ...
            'edim', 'domain', 'refine', 1, 'smooth', 'material', 'complexout', 'on');
        pdR = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE', 'dom'}, ...
            'dataset', 'dset_tmp', 'solnum', 2, ...
            'edim', 'domain', 'refine', 1, 'smooth', 'material', 'complexout', 'on');

        if ~isequal(pdL.p, pdR.p) || ~isequal(pdL.t, pdR.t)
            error("Mesh mismatch for %s!", basinName);
        end

        pdSurfL = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE'}, ...
            'dataset', 'dset_tmp', 'solnum', 1, 'selection', 'sel2', ...
            'edim', 'boundary', 'refine', 1, 'smooth', 'material', 'complexout', 'on');
        pdSurfR = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE'}, ...
            'dataset', 'dset_tmp', 'solnum', 2, 'selection', 'sel2', ...
            'edim', 'boundary', 'refine', 1, 'smooth', 'material', 'complexout', 'on');

        nf = struct();
        nf.soltag      = solTag;
        nf.metric      = "EE_V_broad";
        nf.metricSlug  = "EEvBroad";
        nf.basin       = basinName;
        nf.basinSlug   = bSlug;
        nf.P_nm        = p_chk;
        nf.r_nm        = r_chk;
        nf.D_nm        = 2 * r_chk;
        nf.wl_L_nm     = wls_nm(1);
        nf.wl_R_nm     = wls_nm(2);
        nf.selection   = "all domains + sel2 (SERS Surface), identical mesh";
        nf.p_nm        = pdL.p;
        nf.t           = uint32(pdL.t) + 1;
        nf.dom         = uint16(real(pdL.d5(:)));
        nf.domIds      = domIds;

        nf.Ex_L        = complex(pdL.d1(:));
        nf.Ey_L        = complex(pdL.d2(:));
        nf.Ez_L        = complex(pdL.d3(:));
        nf.normE_L     = real(pdL.d4(:));

        nf.Ex_R        = complex(pdR.d1(:));
        nf.Ey_R        = complex(pdR.d2(:));
        nf.Ez_R        = complex(pdR.d3(:));
        nf.normE_R     = real(pdR.d4(:));

        nf.surf_p_nm    = pdSurfL.p;
        nf.surf_t       = uint32(pdSurfL.t) + 1;
        nf.surf_Ex_L    = complex(pdSurfL.d1(:));
        nf.surf_Ey_L    = complex(pdSurfL.d2(:));
        nf.surf_Ez_L    = complex(pdSurfL.d3(:));
        nf.surf_normE_L = real(pdSurfL.d4(:));
        nf.surf_Ex_R    = complex(pdSurfR.d1(:));
        nf.surf_Ey_R    = complex(pdSurfR.d2(:));
        nf.surf_Ez_R    = complex(pdSurfR.d3(:));
        nf.surf_normE_R = real(pdSurfR.d4(:));

        save(matPath, '-struct', 'nf', '-v7.3');
        fprintf("[%d/%d] Saved %s | wl=[%.2f, %.2f] nm | Npts=%d Nelem=%d | max|E_L|=%.2f max|E_R|=%.2f\n", ...
            k, nRuns, matPath, wls_nm(1), wls_nm(2), size(pdL.p, 2), size(pdL.t, 2), max(nf.normE_L), max(nf.normE_R));
    end

    ModelUtil.remove('Model');
    ModelUtil.clear;
    fprintf("[batch_solve_and_extract_twowl] All %d runs complete.\n", nRuns);
end
