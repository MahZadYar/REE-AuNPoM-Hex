function outPaths = plot_nearfield_2d_all(options)
%plot_nearfield_2d_all Export all 11 modal near-field 2D figures + combined 3x4 grid.
%   Delegates rendering to plot_nearfield_2d_all.py for pure-vector PDF /ShadingType 4.

    arguments
        options.PythonExe (1,1) string = "python"
    end

    thisDir   = string(fileparts(mfilename("fullpath")));
    visDir    = fileparts(thisDir);
    sharedDir = fullfile(fileparts(visDir), "_shared");
    addpath(sharedDir);

    pyScript = fullfile(thisDir, "plot_nearfield_2d_all.py");
    cmd = sprintf('"%s" "%s"', options.PythonExe, pyScript);
    [status, cmdOut] = system(cmd);
    if status ~= 0
        error("plot_nearfield_2d_all:PythonFailed", ...
            "Batch nearfield-2d renderer failed (exit %d):\n%s", status, cmdOut);
    end
    fprintf("%s", cmdOut);

    outDir = fullfile(visDir, "out");
    outPaths = struct( ...
        "combinedPdf", fullfile(outDir, "nearfield-2d-combined.pdf"), ...
        "combinedPng", fullfile(outDir, "nearfield-2d-combined.png"));
end
