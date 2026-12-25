function outPaths = plot_nearfield_2d_laser(options)
%plot_nearfield_2d_laser Generate pure-vector Gouraud 2D near-field figure (PDF + PNG).
%   outPaths = plot_nearfield_2d_laser() delegates rendering to
%   plot_nearfield_2d_laser.py (Matplotlib tripcolor shading="gouraud") so the
%   exported PDF uses native PDF /ShadingType 4 (Gouraud-shaded triangle mesh)
%   without MATLAB's interpolated-patch rasterization.

    arguments
        options.VtuFile (1,1) string = ""
        options.OutputDir (1,1) string = ""
        options.WavelengthNm (1,1) double {mustBePositive, mustBeInteger} = 785
        options.ModeName (1,1) string = "1|1"
        options.CLim (1,2) double {mustBePositive} = [0.3, 75]
        options.StreamDensity (1,1) double {mustBePositive} = 2.0
        options.PythonExe (1,1) string = "python"
    end

    thisDir   = string(fileparts(mfilename("fullpath")));
    visDir    = fileparts(thisDir);
    sharedDir = fullfile(fileparts(visDir), "_shared");
    addpath(sharedDir);

    rootDir = findWorkspaceRoot(thisDir);
    if strlength(options.VtuFile) == 0
        options.VtuFile = fullfile(rootDir, "Database", "Raw", "Simulation", "nearfield-2d-test.vtu");
    end
    if strlength(options.OutputDir) == 0
        options.OutputDir = fullfile(visDir, "out");
    end

    pyScript = fullfile(thisDir, "plot_nearfield_2d_laser.py");
    cmd = sprintf('"%s" "%s" --vtu "%s" --out-dir "%s" --wl %d --mode "%s" --cmin %.6g --cmax %.6g --density %.6g', ...
        options.PythonExe, pyScript, options.VtuFile, options.OutputDir, ...
        options.WavelengthNm, options.ModeName, options.CLim(1), options.CLim(2), options.StreamDensity);

    [status, cmdOut] = system(cmd);
    if status ~= 0
        error("plot_nearfield_2d_laser:PythonFailed", ...
            "Vector Gouraud renderer failed (exit %d):\n%s", status, cmdOut);
    end
    fprintf("%s", cmdOut);

    outPaths = struct( ...
        "pdf", fullfile(options.OutputDir, "nearfield-2d-laser.pdf"), ...
        "png", fullfile(options.OutputDir, "nearfield-2d-laser.png"));
end
