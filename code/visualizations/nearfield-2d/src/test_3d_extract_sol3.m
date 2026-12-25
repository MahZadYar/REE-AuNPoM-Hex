function test_3d_extract_sol3()
    mphPath = "D:\~Projects\COMSOL\SERS\Hexagonal Lattice\Hexagonal Lattice SERS Sphere.mph";
    [port, ~] = mphstartcomsolmphserver('hide', 'on', 'timeout', 60);
    mphstart(port);
    import com.comsol.model.*;
    import com.comsol.model.util.*;
    cleanupConn = onCleanup(@() ModelUtil.disconnect());

    model = mphload(mphPath, 'Model');
    model.hist.disable;

    dsetTmp = model.result.dataset.create('dset_tmp', 'Solution');
    dsetTmp.set('solution', 'sol3');

    for sel = ["sel7", "sel9"]
        t0 = tic;
        pd = mpheval(model, {'ewfd.Ex', 'ewfd.Ey', 'ewfd.Ez', 'ewfd.normE'}, ...
            'dataset', 'dset_tmp', 'selection', char(sel), ...
            'edim', 'domain', 'refine', 1, 'smooth', 'material', 'complexout', 'on');
        fprintf("%s: %.2fs | Npts=%d, Nelem=%d | x=[%.1f,%.1f] y=[%.1f,%.1f] z=[%.1f,%.1f] nm | max|E|=%.2f\n", ...
            sel, toc(t0), size(pd.p, 2), size(pd.t, 2), ...
            min(pd.p(1,:))*1e9, max(pd.p(1,:))*1e9, ...
            min(pd.p(2,:))*1e9, max(pd.p(2,:))*1e9, ...
            min(pd.p(3,:))*1e9, max(pd.p(3,:))*1e9, ...
            max(real(pd.d4(:))));
    end

    ModelUtil.remove('Model');
end
