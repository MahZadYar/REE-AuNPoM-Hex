function inspect_mph_sweep()
%inspect_mph_sweep Inspect solution structure, datasets, selections, and physics tags.
    mphPath = "D:\~Projects\COMSOL\SERS\Hexagonal Lattice\Hexagonal Lattice SERS Sphere.mph";
    [port, ~] = mphstartcomsolmphserver('hide', 'on', 'timeout', 60);
    mphstart(port);
    import com.comsol.model.*;
    import com.comsol.model.util.*;
    cleanupConn = onCleanup(@() ModelUtil.disconnect());

    fprintf("[LiveLink] Loading %s...\n", mphPath);
    model = mphload(mphPath, 'Model');
    model.hist.disable;

    fprintf("--- Datasets ---\n");
    dsets = cellstr(string(model.result.dataset.tags()));
    disp(dsets);
    for k = 1:numel(dsets)
        dt = dsets{k};
        try
            di = mphsolinfo(model, 'dataset', dt, 'nu', 'on');
            fprintf("Dataset %s -> sol=%s, size=%s, nsol=%d\n", dt, di.soltag, mat2str(di.size), numel(di.solvals));
        catch
        end
    end

    fprintf("--- Solutions ---\n");
    sols = cellstr(string(model.sol.tags()));
    disp(sols);

    fprintf("--- mphsolutioninfo ---\n");
    try
        sinfo = mphsolutioninfo(model, 'parameters', {'period', 'particle_r', 'wl'});
        disp(fieldnames(sinfo));
        for f = fieldnames(sinfo)'
            fn = f{1};
            v = sinfo.(fn);
            if isstruct(v)
                fprintf("Field %s:\n", fn);
                disp(v);
            end
        end
    catch ME
        fprintf("mphsolutioninfo err: %s\n", ME.message);
    end

    fprintf("--- Selections ---\n");
    sels = cellstr(string(model.selection.tags()));
    for k = 1:numel(sels)
        st = sels{k};
        try
            lbl = char(model.selection(st).label());
        catch
            lbl = "";
        end
        fprintf("  %s : %s\n", st, lbl);
    end

    fprintf("--- Physics ---\n");
    disp(cellstr(string(model.physics.tags())));

    ModelUtil.remove('Model');
end
