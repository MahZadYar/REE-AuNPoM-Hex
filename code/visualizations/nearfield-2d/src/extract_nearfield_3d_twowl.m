function matPath = extract_nearfield_3d_twowl(basinName, solTag, mphPath)
%extract_nearfield_3d_twowl Extract paired two-wavelength 3D electric-field data
%   (laser lambda_L and Raman-tuned peak lambda_R on identical mesh) from COMSOL
%   into Database/Raw/Simulation/nearfield-3d/nearfield-3d-EEvBroad-<slug>.mat.

    arguments
        basinName (1,1) string
        solTag    (1,1) string = "sol3"
        mphPath   (1,1) string = "D:\~Projects\COMSOL\SERS\Hexagonal Lattice\Hexagonal Lattice SERS Sphere.mph"
    end

    thisDir = string(fileparts(mfilename("fullpath")));
    rootDir = fileparts(fileparts(fileparts(fileparts(thisDir))));
    outDir  = fullfile(rootDir, "Database", "Raw", "Simulation", "nearfield-3d");
    if ~isfolder(outDir)
        mkdir(outDir);
    end

    bSlug = strrep(strrep(strrep(basinName, '|', ''), '-', 'm'), '+', 'p');
    matPath = fullfile(outDir, sprintf("nearfield-3d-EEvBroad-%s.mat", bSlug));

    [port, ~] = mphstartcomsolmphserver('hide', 'on', 'timeout', 60);
    mphstart(port);
    import com.comsol.model.*;
    import com.comsol.model.util.*;
    cleanupConn = onCleanup(@() ModelUtil.disconnect());

    fprintf("[LiveLink] Loading %s...\n", mphPath);
    model = mphload(mphPath, 'Model');
    model.hist.disable;

    dsetTmp = model.result.dataset.create('dset_tmp', 'Solution');
    dsetTmp.set('solution', char(solTag));

    si = mphsolinfo(model, 'soltag', char(solTag), 'nu', 'on');
    p_nm = si.paramsweepvals(1, 1) * 1e9;
    r_nm = si.paramsweepvals(2, 1) * 1e9;
    wls_nm = si.solvals(:)' * 1e9;
    if numel(wls_nm) < 2
        error("Expected >= 2 wavelengths in %s, got %d.", solTag, numel(wls_nm));
    end

    pdL = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE', 'dom'}, ...
        'dataset', 'dset_tmp', 'solnum', 1, ...
        'edim', 'domain', 'refine', 1, 'smooth', 'material', 'complexout', 'on');
    pdR = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE', 'dom'}, ...
        'dataset', 'dset_tmp', 'solnum', 2, ...
        'edim', 'domain', 'refine', 1, 'smooth', 'material', 'complexout', 'on');

    if ~isequal(pdL.p, pdR.p) || ~isequal(pdL.t, pdR.t)
        error("Mesh mismatch between solnum 1 and solnum 2!");
    end

    pdSurfL = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE'}, ...
        'dataset', 'dset_tmp', 'solnum', 1, 'selection', 'sel2', ...
        'edim', 'boundary', 'refine', 1, 'smooth', 'material', 'complexout', 'on');
    pdSurfR = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE'}, ...
        'dataset', 'dset_tmp', 'solnum', 2, 'selection', 'sel2', ...
        'edim', 'boundary', 'refine', 1, 'smooth', 'material', 'complexout', 'on');

    domIds = struct();
    domIds.SERS_Volume = uint16(mphgetselection(model.selection('sel3')).entities);
    domIds.Particle    = uint16(mphgetselection(model.selection('geom1_sph1_dom')).entities);
    domIds.Gap_Region  = uint16(mphgetselection(model.selection('geom1_cyl1_dom')).entities);
    domIds.Superstrate = uint16(mphgetselection(model.selection('geom1_ext1_dom')).entities);

    nf = struct();
    nf.soltag      = solTag;
    nf.metric      = "EE_V_broad";
    nf.metricSlug  = "EEvBroad";
    nf.basin       = basinName;
    nf.basinSlug   = bSlug;
    nf.P_nm        = p_nm;
    nf.r_nm        = r_nm;
    nf.D_nm        = 2 * r_nm;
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

    nf.surf_p_nm   = pdSurfL.p;
    nf.surf_t      = uint32(pdSurfL.t) + 1;
    nf.surf_Ex_L   = complex(pdSurfL.d1(:));
    nf.surf_Ey_L   = complex(pdSurfL.d2(:));
    nf.surf_Ez_L   = complex(pdSurfL.d3(:));
    nf.surf_normE_L = real(pdSurfL.d4(:));
    nf.surf_Ex_R   = complex(pdSurfR.d1(:));
    nf.surf_Ey_R   = complex(pdSurfR.d2(:));
    nf.surf_Ez_R   = complex(pdSurfR.d3(:));
    nf.surf_normE_R = real(pdSurfR.d4(:));

    save(matPath, '-struct', 'nf', '-v7.3');
    fprintf("[nearfield-3d-twowl] Saved %s | %s (P=%.2f, D=%.2f nm) | wl=[%.2f, %.2f] nm | Npts=%d Nelem=%d | max|E_L|=%.2f max|E_R|=%.2f\n", ...
        matPath, basinName, p_nm, 2*r_nm, wls_nm(1), wls_nm(2), size(pdL.p, 2), size(pdL.t, 2), max(nf.normE_L), max(nf.normE_R));

    ModelUtil.remove('Model');
    ModelUtil.clear;
end
