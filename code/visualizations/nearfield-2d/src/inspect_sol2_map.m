function inspect_sol2_map()
    mphPath = "D:\~Projects\COMSOL\SERS\Hexagonal Lattice\Hexagonal Lattice SERS Sphere.mph";
    [port, ~] = mphstartcomsolmphserver('hide', 'on', 'timeout', 60);
    mphstart(port);
    import com.comsol.model.*;
    import com.comsol.model.util.*;
    cleanupConn = onCleanup(@() ModelUtil.disconnect());

    model = mphload(mphPath, 'Model');
    model.hist.disable;

    for dt = {'dset1', 'dset2', 'dset3'}
        di = mphsolinfo(model, 'dataset', dt{1}, 'nu', 'on');
        fprintf("Dataset %s: soltag=%s, sweepnames=%s, size(sweepvals)=%s\n", ...
            dt{1}, di.soltag, strjoin(string(di.paramsweepnames), ','), mat2str(size(di.paramsweepvals)));
        disp(di.paramsweepvals);
    end

    for k = [3, 4, 45, 46]
        st = sprintf('sol%d', k);
        si = mphsolinfo(model, 'soltag', st, 'nu', 'on');
        fprintf("%s: study=%s, sweepnames=%s, sweepvals=%s, nInner=%d\n", ...
            st, si.study, strjoin(string(si.paramsweepnames), ','), mat2str(si.paramsweepvals'), numel(si.solvals));
    end

    ModelUtil.remove('Model');
end
