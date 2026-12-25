function outPaths = plot_nearfield_normE_preview()
%plot_nearfield_normE_preview Quick preview of |E| (NormE) from nearfield-2d-test.vtu
%   Uses the official OKHSL sequential colormap on a logarithmic color scale.

    thisDir   = string(fileparts(mfilename("fullpath")));
    visDir    = fileparts(thisDir);
    sharedDir = fullfile(fileparts(visDir), "_shared");
    addpath(thisDir);
    addpath(sharedDir);

    rootDir = findWorkspaceRoot(thisDir);
    vtuPath = fullfile(rootDir, "Database", "Raw", "Simulation", "nearfield-2d-test.vtu");
    outDir  = fullfile(visDir, "out");

    mesh = readComsolVtu2d(vtuPath);
    y = mesh.y;
    z = mesh.z;
    tris = mesh.tris;

    norm785  = mesh.getField("Electric_field_norm_@_lambda0=785_real");
    norm1100 = mesh.getField("Electric_field_norm_@_lambda0=1100_real");

    style = getPubStyle(WidthPreset="double");
    cmap  = getAssteroidColormap(256);

    fig = figure(Units="centimeters", Position=[2, 2, 16.0, 11.5], Color=style.backgroundColor);
    tl = tiledlayout(fig, 1, 2, TileSpacing="compact", Padding="compact");

    panels = {
        struct("data", norm785,  "wl", 785,  "clim", [0.1, 85], "ticks", [0.1 0.2 0.5 1 2 5 10 20 50 80], "tag", "(a)"), ...
        struct("data", norm1100, "wl", 1100, "clim", [0.02, 6], "ticks", [0.02 0.05 0.1 0.2 0.5 1 2 5],   "tag", "(b)")
    };

    for k = 1:numel(panels)
        p = panels{k};
        ax = nexttile(tl, k);
        vals = max(p.data, p.clim(1));
        patch(ax, "Faces", tris, "Vertices", [y, z], ...
            "FaceVertexCData", log10(vals), ...
            "FaceColor", "interp", "EdgeColor", "none");

        colormap(ax, cmap);
        clim(ax, log10(p.clim));
        axis(ax, "equal");
        xlim(ax, [min(y), max(y)]);
        ylim(ax, [min(z), max(z)]);

        xlabel(ax, pubMath("y", Weight="bold") + " (nm)");
        if k == 1
            ylabel(ax, pubMath("z", Weight="bold") + " (nm)");
        end
        title(ax, p.tag + " " + pubMath("\lambda_0", Weight="bold") + sprintf(" = %d nm", p.wl));

        cb = colorbar(ax);
        cb.Ticks = log10(p.ticks);
        cb.TickLabels = arrayfun(@(v) sprintf("%g", v), p.ticks, UniformOutput=false);
        cb.Label.String = pubMath("|E| / |E_0|", Weight="bold");
    end

    applyPubStyle(fig, style);
    outPaths = exportPubFigure(fig, outDir, "normE_quick_preview", ExportPdf=false, ExportPng=true, Resolution=300);
    close(fig);
    fprintf("[nearfield-2d] Saved quick preview: %s\n", outPaths.png);
end
