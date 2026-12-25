function paths = exportPubFigure(fig, outDir, baseName, options)
%exportPubFigure Export a styled MATLAB figure to transparent vector PDF, RGBA PNG, and optional .fig.
%   paths = exportPubFigure(fig, outDir, baseName) saves:
%     - outDir/<baseName>.pdf (vector graphics, transparent background by default)
%     - outDir/<baseName>.png (32-bit RGBA transparent raster rendered from the PDF via PyMuPDF)
%
%   Optional Name-Value arguments:
%     Resolution      - PNG export DPI (default: 300)
%     ExportPdf       - Export PDF (default: true)
%     ExportPng       - Export PNG (default: true)
%     FigFilePath     - Optional path to save editable MATLAB .fig in src/
%     ContentType     - "vector" (default) or "auto" or "image" for PDF
%     BackgroundColor - "none" (default, transparent) or "white" / hex / RGB
%     ExportDark      - Also export transparent dark-theme outDir/dark/<baseName>.{pdf,png}
%                       (also enabled automatically when env var PUB_EXPORT_DARK=1)

    arguments
        fig (1,1) matlab.ui.Figure
        outDir (1,1) string
        baseName (1,1) string
        options.Resolution (1,1) double {mustBePositive} = 300
        options.ExportPdf (1,1) logical = true
        options.ExportPng (1,1) logical = true
        options.FigFilePath (1,1) string = ""
        options.ContentType (1,1) string {mustBeMember(options.ContentType, ["vector", "auto", "image"])} = "vector"
        options.BackgroundColor (1,1) string = "none"
        options.ExportDark (1,1) logical = false
    end

    if ~isfolder(outDir)
        mkdir(outDir);
    end

    paths = struct("pdf", "", "png", "", "fig", "", "darkPdf", "", "darkPng", "");

    drawnow;

    if strlength(options.FigFilePath) > 0
        figDir = fileparts(options.FigFilePath);
        if ~isfolder(figDir)
            mkdir(figDir);
        end
        savefig(fig, options.FigFilePath);
        paths.fig = options.FigFilePath;
    end

    pdfPath = "";
    if options.ExportPdf
        pdfPath = fullfile(outDir, baseName + ".pdf");
        localRetryExport(@() exportgraphics(fig, pdfPath, ...
            ContentType=options.ContentType, ...
            BackgroundColor=options.BackgroundColor));
        paths.pdf = pdfPath;
    end

    if options.ExportPng
        pngPath = fullfile(outDir, baseName + ".png");
        useTransparentPng = strcmpi(options.BackgroundColor, "none") && strlength(pdfPath) > 0 && isfile(pdfPath);
        renderedRgba = false;
        if useTransparentPng
            renderedRgba = localRenderTransparentPngFromPdf(pdfPath, pngPath, options.Resolution);
        end
        if ~renderedRgba
            fallbackBg = options.BackgroundColor;
            if strcmpi(fallbackBg, "none")
                fallbackBg = "white";
            end
            localRetryExport(@() exportgraphics(fig, pngPath, ...
                Resolution=options.Resolution, ...
                BackgroundColor=fallbackBg));
        end
        paths.png = pngPath;
    end

    doDark = options.ExportDark || strcmp(strtrim(getenv("PUB_EXPORT_DARK")), "1");
    if doDark
        darkDir = fullfile(outDir, "dark");
        if ~isfolder(darkDir)
            mkdir(darkDir);
        end
        applyDarkThemeToFigure(fig);
        drawnow;

        if options.ExportPdf
            darkPdf = fullfile(darkDir, baseName + ".pdf");
            localRetryExport(@() exportgraphics(fig, darkPdf, ...
                ContentType=options.ContentType, ...
                BackgroundColor="none"));
            paths.darkPdf = darkPdf;
        end
        if options.ExportPng && strlength(paths.darkPdf) > 0 && isfile(paths.darkPdf)
            darkPng = fullfile(darkDir, baseName + ".png");
            okRgba = localRenderTransparentPngFromPdf(paths.darkPdf, darkPng, options.Resolution);
            if okRgba
                paths.darkPng = darkPng;
            end
        end
    end
end

function ok = localRenderTransparentPngFromPdf(pdfPath, pngPath, dpi)
    ok = false;
    try
        pyPdf = strrep(char(pdfPath), '\', '/');
        pyPng = strrep(char(pngPath), '\', '/');
        pyCmd = sprintf('python -c "import pymupdf; d=pymupdf.open(r''%s''); p=d[0].get_pixmap(dpi=%d, alpha=True); p.save(r''%s''); d.close()"', ...
            pyPdf, round(dpi), pyPng);
        [status, ~] = system(pyCmd);
        ok = (status == 0) && isfile(pngPath);
    catch
        ok = false;
    end
end

function localRetryExport(fn)
    maxTries = 6;
    for kTry = 1:maxTries
        try
            fn();
            return;
        catch ME
            if kTry == maxTries
                rethrow(ME);
            end
            pause(0.5 * kTry);
        end
    end
end
