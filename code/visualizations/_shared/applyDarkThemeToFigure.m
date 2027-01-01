function applyDarkThemeToFigure(fig, pal)
%applyDarkThemeToFigure Systematically remap a styled publication figure to dark theme.
%   Targets neutral dark backgrounds (K #000000, G10 #030303, G15 #0b0b0b, G20 #161616).
%   - Protects sequential/diverging colormaps, contour/surface/image data,
%     and interior annotations/halos/cell labels inside heatmap axes.
%   - Remaps outer axes, ticks, labels, titles, gridlines, legends, and
%     line/scatter/patch traces using the canonical OKHSL lightness ladder.

    arguments
        fig (1,1) matlab.ui.Figure
        pal struct = getAssteroidPalette()
    end

    cmapTable = localBuildSwatchMap(pal);
    inkCol = pal.G.G95;
    titleCol = pal.W;

    % Keep figure transparent for K / G10 / G15 / G20 web/slide canvases
    try
        fig.Color = "none";
    catch
    end

    % 1. TiledChartLayout titles & shared labels
    tlos = findall(fig, "Type", "tiledlayout");
    for k = 1:numel(tlos)
        tl = tlos(k);
        if isprop(tl, "Title") && ~isempty(tl.Title) && isgraphics(tl.Title)
            tl.Title.Color = localRemapColor(tl.Title.Color, cmapTable, "title", pal);
        end
        if isprop(tl, "Subtitle") && ~isempty(tl.Subtitle) && isgraphics(tl.Subtitle)
            tl.Subtitle.Color = localRemapColor(tl.Subtitle.Color, cmapTable, "ink", pal);
        end
        if isprop(tl, "XLabel") && ~isempty(tl.XLabel) && isgraphics(tl.XLabel)
            tl.XLabel.Color = localRemapColor(tl.XLabel.Color, cmapTable, "ink", pal);
        end
        if isprop(tl, "YLabel") && ~isempty(tl.YLabel) && isgraphics(tl.YLabel)
            tl.YLabel.Color = localRemapColor(tl.YLabel.Color, cmapTable, "ink", pal);
        end
    end

    % 2. Axes (protect interior of colormapped / colored-cell / ribbon axes)
    axs = findall(fig, "Type", "axes");
    for k = 1:numel(axs)
        ax = axs(k);
        isCbarAx = isprop(ax, "Tag") && string(ax.Tag) == "colorbar_axes";
        isVisible = ~isprop(ax, "Visible") || strcmpi(string(ax.Visible), "on");

        hasHeatmap = ~isCbarAx && ~isempty(findall(ax, ...
            "Type", "contour", "-or", "Type", "surface", "-or", "Type", "image"));

        % Detect patch-driven heatmaps, spectral ribbons, cell grids, and colorbar strips
        patches = findall(ax, "Type", "patch");
        hasCDataPatch = false;
        if ~isCbarAx && ~isempty(patches)
            for pi = 1:numel(patches)
                pt = patches(pi);
                if isprop(pt, "FaceColor") && (ischar(pt.FaceColor) || isstring(pt.FaceColor)) && ...
                        any(strcmpi(string(pt.FaceColor), ["flat", "interp"]))
                    hasCDataPatch = true;
                    break;
                end
            end
        end
        hasColorGridOrStrip = ~isCbarAx && (numel(patches) >= 6);
        isViolinAx = isprop(ax, "Tag") && string(ax.Tag) == "violin_distribution_axes";
        isProtectedColorAxes = (hasHeatmap || hasCDataPatch || hasColorGridOrStrip) && ~isViolinAx;

        % Keep non-heatmap axes transparent (leave custom dark axes untouched)
        if ~isCbarAx && ~isProtectedColorAxes && ~localIsNoneColor(ax.Color)
            if isnumeric(ax.Color) && numel(ax.Color) == 3 && mean(ax.Color) > 0.85
                ax.Color = "none";
            end
        end

        % Outer axis box, ticks, rulers, and grid
        % NOTE: Do NOT remap ax.XColor separately from ax.XAxis(xi).Color,
        % because ax.XAxis(1).Color IS ax.XColor and would double-remap K -> G95 -> G30!
        if isVisible
            for yi = 1:numel(ax.YAxis)
                if ~localIsNoneColor(ax.YAxis(yi).Color)
                    ax.YAxis(yi).Color = localRemapColor(ax.YAxis(yi).Color, cmapTable, "ink", pal);
                end
                if isprop(ax.YAxis(yi), "Label") && ~isempty(ax.YAxis(yi).Label)
                    if ~isprop(ax.YAxis(yi).Label, "ColorMode") || string(ax.YAxis(yi).Label.ColorMode) == "manual"
                        ax.YAxis(yi).Label.Color = localRemapColor(ax.YAxis(yi).Label.Color, cmapTable, "ink", pal);
                    end
                end
            end
            for xi = 1:numel(ax.XAxis)
                if ~localIsNoneColor(ax.XAxis(xi).Color)
                    ax.XAxis(xi).Color = localRemapColor(ax.XAxis(xi).Color, cmapTable, "ink", pal);
                end
                if isprop(ax.XAxis(xi), "Label") && ~isempty(ax.XAxis(xi).Label)
                    if ~isprop(ax.XAxis(xi).Label, "ColorMode") || string(ax.XAxis(xi).Label.ColorMode) == "manual"
                        ax.XAxis(xi).Label.Color = localRemapColor(ax.XAxis(xi).Label.Color, cmapTable, "ink", pal);
                    end
                end
            end
            if isprop(ax, "ZColor") && ~localIsNoneColor(ax.ZColor)
                ax.ZColor = localRemapColor(ax.ZColor, cmapTable, "ink", pal);
            end
            if isprop(ax, "ZLabel") && ~isempty(ax.ZLabel)
                if ~isprop(ax.ZLabel, "ColorMode") || string(ax.ZLabel.ColorMode) == "manual"
                    ax.ZLabel.Color = localRemapColor(ax.ZLabel.Color, cmapTable, "ink", pal);
                end
            end
            if ~isProtectedColorAxes
                ax.GridColor = pal.W;
                if isprop(ax, "GridAlpha") && ax.GridAlpha < 0.25
                    ax.GridAlpha = 0.15;
                end
                if isprop(ax, "MinorGridColor")
                    ax.MinorGridColor = pal.W;
                end
            end
        end

        % Title & Subtitle
        if isprop(ax, "Title") && ~isempty(ax.Title)
            role = "title";
            if isCbarAx
                role = "ink";
            end
            ax.Title.Color = localRemapColor(ax.Title.Color, cmapTable, role, pal);
        end
        if isprop(ax, "Subtitle") && ~isempty(ax.Subtitle)
            ax.Subtitle.Color = localRemapColor(ax.Subtitle.Color, cmapTable, "ink", pal);
        end

        % Colorbar axes: keep border-only frame rectangles visible on G20
        if isCbarAx
            cbRects = findall(ax, "Type", "rectangle");
            for ri = 1:numel(cbRects)
                rc = cbRects(ri);
                if isprop(rc, "FaceColor") && localIsNoneColor(rc.FaceColor) && ...
                        isprop(rc, "EdgeColor") && isnumeric(rc.EdgeColor)
                    rc.EdgeColor = inkCol;
                end
            end
            continue;
        end

        % Remap interior elements ONLY on non-protected axes (with geometric cell protection)
        if ~isProtectedColorAxes
            % Collect bounding boxes of filled rectangles / cell swatches so
            % text & markers sitting ON colored cells stay untouched.
            coloredBoxes = zeros(0, 4);
            rects = findall(ax, "Type", "rectangle");
            for ri = 1:numel(rects)
                rc = rects(ri);
                if isprop(rc, "FaceColor") && isnumeric(rc.FaceColor) && ...
                        numel(rc.FaceColor) >= 3 && ~localIsNoneColor(rc.FaceColor)
                    pos = rc.Position;
                    if numel(pos) == 4 && pos(3) > 0 && pos(4) > 0
                        coloredBoxes(end+1, :) = [pos(1), pos(2), pos(1) + pos(3), pos(2) + pos(4)]; %#ok<AGROW>
                    end
                end
            end

            % Lines & constant lines (skip lines lying completely inside colored boxes)
            lines = findall(ax, "Type", "line");
            for li = 1:numel(lines)
                ln = lines(li);
                if ~isempty(coloredBoxes) && localAllVertsInBoxes(ln.XData, ln.YData, coloredBoxes)
                    continue;
                end
                if isprop(ln, "Color") && ~localIsNoneColor(ln.Color)
                    ln.Color = localRemapColor(ln.Color, cmapTable, "trace", pal);
                end
                if isprop(ln, "MarkerEdgeColor") && isnumeric(ln.MarkerEdgeColor)
                    ln.MarkerEdgeColor = localRemapColor(ln.MarkerEdgeColor, cmapTable, "trace", pal);
                end
                if isprop(ln, "MarkerFaceColor") && isnumeric(ln.MarkerFaceColor)
                    hasMec = isprop(ln, "MarkerEdgeColor") && ~localIsNoneColor(ln.MarkerEdgeColor);
                    if hasMec
                        mfcRole = "fill";
                    else
                        mfcRole = "trace";
                    end
                    ln.MarkerFaceColor = localRemapColor(ln.MarkerFaceColor, cmapTable, mfcRole, pal);
                end
            end

            clines = findall(ax, "Type", "constantline");
            for ci = 1:numel(clines)
                cl = clines(ci);
                if isprop(cl, "Color") && ~localIsNoneColor(cl.Color)
                    cl.Color = localRemapColor(cl.Color, cmapTable, "trace", pal);
                end
            end

            scats = findall(ax, "Type", "scatter");
            for si = 1:numel(scats)
                sc = scats(si);
                if ~isempty(coloredBoxes) && localAllVertsInBoxes(sc.XData, sc.YData, coloredBoxes)
                    continue;
                end
                if isprop(sc, "MarkerEdgeColor") && isnumeric(sc.MarkerEdgeColor)
                    sc.MarkerEdgeColor = localRemapColor(sc.MarkerEdgeColor, cmapTable, "trace", pal);
                end
                if isprop(sc, "MarkerFaceColor") && isnumeric(sc.MarkerFaceColor)
                    sc.MarkerFaceColor = localRemapColor(sc.MarkerFaceColor, cmapTable, "trace", pal);
                end
            end

            bars = findall(ax, "Type", "bar");
            for bi = 1:numel(bars)
                br = bars(bi);
                if isprop(br, "FaceColor") && isnumeric(br.FaceColor)
                    br.FaceColor = localRemapColor(br.FaceColor, cmapTable, "trace", pal);
                end
                if isprop(br, "EdgeColor") && isnumeric(br.EdgeColor)
                    br.EdgeColor = localRemapColor(br.EdgeColor, cmapTable, "edge", pal);
                end
            end

            stems = findall(ax, "Type", "stem");
            for sti = 1:numel(stems)
                st = stems(sti);
                if isprop(st, "Color") && ~localIsNoneColor(st.Color)
                    st.Color = localRemapColor(st.Color, cmapTable, "trace", pal);
                end
                if isprop(st, "MarkerEdgeColor") && isnumeric(st.MarkerEdgeColor)
                    st.MarkerEdgeColor = localRemapColor(st.MarkerEdgeColor, cmapTable, "trace", pal);
                end
                if isprop(st, "MarkerFaceColor") && isnumeric(st.MarkerFaceColor)
                    st.MarkerFaceColor = localRemapColor(st.MarkerFaceColor, cmapTable, "fill", pal);
                end
            end

            areas = findall(ax, "Type", "area");
            for ai = 1:numel(areas)
                ar = areas(ai);
                if isprop(ar, "FaceColor") && isnumeric(ar.FaceColor)
                    ar.FaceColor = localRemapColor(ar.FaceColor, cmapTable, "fill", pal);
                end
                if isprop(ar, "EdgeColor") && isnumeric(ar.EdgeColor)
                    ar.EdgeColor = localRemapColor(ar.EdgeColor, cmapTable, "trace", pal);
                end
            end

            for pi = 1:numel(patches)
                pt = patches(pi);
                if isprop(pt, "Tag") && any(string(pt.Tag) == ["plot_interior_bg", "text_bg_patch"])
                    pt.FaceColor = [0, 0, 0];
                    continue;
                end
                if isViolinAx
                    % Keep translucent violin/oval/halo fills untouched; only lift dark box outlines
                    if isprop(pt, "EdgeColor") && isnumeric(pt.EdgeColor)
                        pt.EdgeColor = localRemapColor(pt.EdgeColor, cmapTable, "trace", pal);
                    end
                    continue;
                end
                if isprop(pt, "FaceColor") && isnumeric(pt.FaceColor) && numel(pt.FaceColor) >= 3
                    fcRole = "trace";
                    if mean(double(pt.FaceColor(1:3))) > 0.82
                        fcRole = "fill";
                    end
                    pt.FaceColor = localRemapColor(pt.FaceColor, cmapTable, fcRole, pal);
                end
                if isprop(pt, "EdgeColor") && isnumeric(pt.EdgeColor)
                    pt.EdgeColor = localRemapColor(pt.EdgeColor, cmapTable, "edge", pal);
                end
            end

            % Child text inside non-protected axes (skip text inside colored boxes)
            txts = findall(ax, "Type", "text");
            for ti = 1:numel(txts)
                tx = txts(ti);
                pos = tx.Position;
                if isViolinAx
                    if numel(pos) >= 2 && pos(1) < 3.35 && pos(2) > 1.0
                        % Literature blob labels (AEF, SSEF, SMEF): ultra-bright white on dark canvas
                        tx.Color = pal.W;
                    else
                        % Track metric names, optima values & gas tags: lift one notch brighter than trace
                        cOrig = tx.Color;
                        if isnumeric(cOrig) && numel(cOrig) >= 3
                            rgb = double(cOrig(1:3));
                            if norm(rgb - pal.C.C40) < 0.12
                                tx.Color = pal.C.C80;
                            elseif norm(rgb - pal.A.A40) < 0.12
                                tx.Color = pal.A.A80;
                            elseif norm(rgb - pal.B.B40) < 0.12
                                tx.Color = pal.B.B80;
                            elseif norm(rgb - pal.G.G40) < 0.12
                                tx.Color = pal.G.G90;
                            else
                                tx.Color = localRemapColor(cOrig, cmapTable, "ink", pal);
                            end
                        else
                            tx.Color = localRemapColor(cOrig, cmapTable, "ink", pal);
                        end
                    end
                    continue;
                end
                if ~isempty(coloredBoxes) && numel(pos) >= 2 && ...
                        isprop(tx, "Units") && string(tx.Units) == "data" && ...
                        localPointInBoxes(pos(1), pos(2), coloredBoxes)
                    continue;
                end
                tx.Color = localRemapColor(tx.Color, cmapTable, "ink", pal);
                if isprop(tx, "BackgroundColor") && isnumeric(tx.BackgroundColor) && numel(tx.BackgroundColor) == 3
                    if mean(tx.BackgroundColor) > 0.85
                        tx.BackgroundColor = pal.G.G10;
                    else
                        tx.BackgroundColor = localRemapColor(tx.BackgroundColor, cmapTable, "fill", pal);
                    end
                end
                if isprop(tx, "EdgeColor") && isnumeric(tx.EdgeColor)
                    tx.EdgeColor = localRemapColor(tx.EdgeColor, cmapTable, "edge", pal);
                end
            end
        else
            % Protected colormapped / cell-grid / strip axes:
            % Remap ONLY text and lines strictly OUTSIDE [min(xl), max(xl)] x [min(yl), max(yl)]
            xl = [min(ax.XLim), max(ax.XLim)];
            yl = [min(ax.YLim), max(ax.YLim)];

            txts = findall(ax, "Type", "text");
            for ti = 1:numel(txts)
                tx = txts(ti);
                pos = tx.Position;
                if numel(pos) >= 2 && isprop(tx, "Units") && string(tx.Units) == "data"
                    outside = (pos(1) < xl(1) - 1e-6) || (pos(1) > xl(2) + 1e-6) || ...
                              (pos(2) < yl(1) - 1e-6) || (pos(2) > yl(2) + 1e-6);
                    if outside
                        tx.Color = localRemapColor(tx.Color, cmapTable, "ink", pal);
                    end
                elseif numel(pos) >= 2 && isprop(tx, "Units") && string(tx.Units) == "normalized"
                    if pos(1) < 0 || pos(1) > 1 || pos(2) < 0 || pos(2) > 1
                        tx.Color = localRemapColor(tx.Color, cmapTable, "ink", pal);
                    end
                end
            end

            lines = findall(ax, "Type", "line");
            for li = 1:numel(lines)
                ln = lines(li);
                xd = double(ln.XData(:));
                yd = double(ln.YData(:));
                valid = isfinite(xd) & isfinite(yd);
                if any(valid)
                    xv = xd(valid); yv = yd(valid);
                    allOutside = all(xv < xl(1) - 1e-6 | xv > xl(2) + 1e-6 | ...
                                     yv < yl(1) - 1e-6 | yv > yl(2) + 1e-6);
                    if allOutside
                        if isprop(ln, "Color") && ~localIsNoneColor(ln.Color)
                            ln.Color = localRemapColor(ln.Color, cmapTable, "trace", pal);
                        end
                        if isprop(ln, "MarkerEdgeColor") && isnumeric(ln.MarkerEdgeColor)
                            ln.MarkerEdgeColor = localRemapColor(ln.MarkerEdgeColor, cmapTable, "trace", pal);
                        end
                        if isprop(ln, "MarkerFaceColor") && isnumeric(ln.MarkerFaceColor)
                            ln.MarkerFaceColor = localRemapColor(ln.MarkerFaceColor, cmapTable, "trace", pal);
                        end
                    end
                end
            end

            for pi = 1:numel(patches)
                pt = patches(pi);
                if isprop(pt, "Tag") && any(string(pt.Tag) == ["plot_interior_bg", "text_bg_patch"])
                    pt.FaceColor = [0, 0, 0];
                end
            end
        end
    end

    % 3. Colorbars
    cbars = findall(fig, "Type", "colorbar");
    for k = 1:numel(cbars)
        cb = cbars(k);
        if isprop(cb, "Tag") && string(cb.Tag) == "placeholder"
            continue;
        end
        cb.Color = inkCol;
        if isprop(cb, "Label") && ~isempty(cb.Label)
            cb.Label.Color = inkCol;
        end
    end

    % 4. Legends (50% transparent pure black if borderless, else 25% transparent G10 card with G30 border)
    legs = findall(fig, "Type", "legend");
    for k = 1:numel(legs)
        lg = legs(k);
        lg.TextColor = inkCol;
        if isprop(lg, "Box") && string(lg.Box) == "on"
            isBorderless = isprop(lg, "EdgeColor") && localIsNoneColor(lg.EdgeColor);
            if isBorderless
                lg.Color = pal.K;
                lg.EdgeColor = "none";
                try
                    drawnow;
                    bf = lg.BoxFace;
                    if ~isempty(bf)
                        bf.ColorType = "truecoloralpha";
                        bf.ColorData = uint8([0; 0; 0; 128]); % 50% transparent pure black
                    end
                catch
                end
            else
                lg.Color = pal.G.G10;
                lg.EdgeColor = pal.G.G30;
                try
                    drawnow;
                    bf = lg.BoxFace;
                    if ~isempty(bf)
                        rgb255 = uint8(round(double(pal.G.G10(:)) * 255));
                        bf.ColorType = "truecoloralpha";
                        bf.ColorData = [rgb255; uint8(191)]; % 25% transparent G10
                    end
                catch
                end
            end
        else
            lg.Color = "none";
            lg.EdgeColor = "none";
        end
    end

    % 5. Figure-level annotations (textbox / lines)
    annots = findall(fig, "Type", "textboxshape");
    for k = 1:numel(annots)
        an = annots(k);
        if isprop(an, "Color")
            anRole = "ink";
            if isprop(an, "FontWeight") && strcmpi(string(an.FontWeight), "bold")
                anRole = "title";
            end
            an.Color = localRemapColor(an.Color, cmapTable, anRole, pal);
        end
        if isprop(an, "BackgroundColor") && isnumeric(an.BackgroundColor) && numel(an.BackgroundColor) == 3
            if mean(an.BackgroundColor) > 0.85
                an.BackgroundColor = pal.G.G10;
            else
                an.BackgroundColor = localRemapColor(an.BackgroundColor, cmapTable, "fill", pal);
            end
        end
        if isprop(an, "EdgeColor") && isnumeric(an.EdgeColor)
            an.EdgeColor = localRemapColor(an.EdgeColor, cmapTable, "edge", pal);
        end
    end
end

function tbl = localBuildSwatchMap(pal)
    % Build [srcRGB, dstTraceRGB, dstFillRGB, dstEdgeRGB] lookup across OKHSL swatches
    entries = { ...
        % Neutrals
        pal.K,       pal.G.G95, pal.G.G10, pal.G.G30; ...
        pal.G.G10,   pal.G.G95, pal.G.G10, pal.G.G30; ...
        pal.G.G12,   pal.G.G95, pal.G.G10, pal.G.G30; ...
        pal.G.G15,   pal.G.G95, pal.G.G10, pal.G.G30; ...
        pal.G.G20,   pal.G.G90, pal.G.G20, pal.G.G30; ...
        pal.G.G30,   pal.G.G80, pal.G.G20, pal.G.G40; ...
        pal.G.G40,   pal.G.G70, pal.G.G20, pal.G.G40; ...
        pal.G.G50,   pal.G.G60, pal.G.G20, pal.G.G50; ...
        pal.G.G60,   pal.G.G60, pal.G.G20, pal.G.G50; ...
        pal.G.G70,   pal.G.G50, pal.G.G20, pal.G.G40; ...
        pal.G.G80,   pal.G.G40, pal.G.G20, pal.G.G30; ...
        pal.G.G90,   pal.G.G30, pal.G.G10, pal.G.G30; ...
        pal.G.G95,   pal.G.G30, pal.G.G10, pal.G.G30; ...
        pal.G.G98,   pal.G.G30, pal.G.G10, pal.G.G30; ...
        pal.W,       pal.W,     pal.G.G10, pal.G.G30; ...
        % Series A (Blue)
        pal.A.A10,   pal.A.A60, pal.A.A30, pal.A.A60; ...
        pal.A.A15,   pal.A.A60, pal.A.A30, pal.A.A60; ...
        pal.A.A20,   pal.A.A60, pal.A.A30, pal.A.A60; ...
        pal.A.A30,   pal.A.A60, pal.A.A30, pal.A.A60; ...
        pal.A.A40,   pal.A.A70, pal.A.A30, pal.A.A60; ...
        pal.A.A50,   pal.A.A70, pal.A.A30, pal.A.A60; ...
        pal.A.A60,   pal.A.A70, pal.A.A30, pal.A.A70; ...
        pal.A.A70,   pal.A.A80, pal.A.A30, pal.A.A70; ...
        pal.A.A80,   pal.A.A80, pal.A.A30, pal.A.A70; ...
        pal.A.A90,   pal.A.A90, pal.A.A30, pal.A.A60; ...
        % Series B (Purple)
        pal.B.B10,   pal.B.B60, pal.B.B30, pal.B.B60; ...
        pal.B.B15,   pal.B.B60, pal.B.B30, pal.B.B60; ...
        pal.B.B20,   pal.B.B60, pal.B.B30, pal.B.B60; ...
        pal.B.B30,   pal.B.B60, pal.B.B30, pal.B.B60; ...
        pal.B.B40,   pal.B.B70, pal.B.B30, pal.B.B60; ...
        pal.B.B50,   pal.B.B70, pal.B.B30, pal.B.B60; ...
        pal.B.B60,   pal.B.B70, pal.B.B30, pal.B.B70; ...
        pal.B.B70,   pal.B.B80, pal.B.B30, pal.B.B70; ...
        pal.B.B80,   pal.B.B80, pal.B.B30, pal.B.B70; ...
        pal.B.B90,   pal.B.B90, pal.B.B30, pal.B.B60; ...
        pal.B.B95,   pal.B.B95, pal.B.B30, pal.B.B60; ...
        % Series C (Teal)
        pal.C.C12,   pal.C.C60, pal.C.C30, pal.C.C60; ...
        pal.C.C15,   pal.C.C60, pal.C.C30, pal.C.C60; ...
        pal.C.C20,   pal.C.C60, pal.C.C30, pal.C.C60; ...
        pal.C.C30,   pal.C.C60, pal.C.C30, pal.C.C60; ...
        pal.C.C40,   pal.C.C70, pal.C.C30, pal.C.C60; ...
        pal.C.C50,   pal.C.C70, pal.C.C30, pal.C.C60; ...
        pal.C.C60,   pal.C.C70, pal.C.C30, pal.C.C70; ...
        pal.C.C70,   pal.C.C70, pal.C.C30, pal.C.C70; ...
        pal.C.C80,   pal.C.C80, pal.C.C30, pal.C.C70; ...
        pal.C.C90,   pal.C.C90, pal.C.C30, pal.C.C60; ...
        pal.C.C95,   pal.C.C95, pal.C.C30, pal.C.C60; ...
        pal.C.C98,   pal.C.C98, pal.C.C30, pal.C.C60; ...
        % Series D (Gold)
        pal.D.D15,   pal.D.D70, pal.D.D30, pal.D.D70; ...
        pal.D.D20,   pal.D.D70, pal.D.D30, pal.D.D70; ...
        pal.D.D30,   pal.D.D70, pal.D.D30, pal.D.D70; ...
        pal.D.D40,   pal.D.D70, pal.D.D30, pal.D.D70; ...
        pal.D.D50,   pal.D.D80, pal.D.D30, pal.D.D70; ...
        pal.D.D60,   pal.D.D80, pal.D.D30, pal.D.D70; ...
        pal.D.D70,   pal.D.D70, pal.D.D30, pal.D.D70; ...
        pal.D.D80,   pal.D.D80, pal.D.D30, pal.D.D70; ...
        pal.D.D90,   pal.D.D90, pal.D.D30, pal.D.D70; ...
        pal.D.D95,   pal.D.D95, pal.D.D30, pal.D.D70; ...
        pal.D.D98,   pal.D.D98, pal.D.D30, pal.D.D70 ...
    };
    n = size(entries, 1);
    tbl.src = zeros(n, 3);
    tbl.trace = zeros(n, 3);
    tbl.fill = zeros(n, 3);
    tbl.edge = zeros(n, 3);
    for i = 1:n
        tbl.src(i, :) = entries{i, 1};
        tbl.trace(i, :) = entries{i, 2};
        tbl.fill(i, :) = entries{i, 3};
        tbl.edge(i, :) = entries{i, 4};
    end
end

function out = localRemapColor(c, tbl, role, pal)
    out = c;
    if localIsNoneColor(c) || ~isnumeric(c) || numel(c) < 3
        return;
    end
    rgb = double(c(1:3));
    rgb = rgb(:)';
    alphaTail = [];
    if numel(c) > 3
        alphaTail = c(4:end);
    end

    % Default neutral dark ink check (including MATLAB default #262626)
    isAchromatic = (max(rgb) - min(rgb)) < 0.05;
    % Never invert already-light neutral ink/titles downward to G30/G40
    if (role == "ink" || role == "title") && isAchromatic && mean(rgb) > 0.72
        return;
    end
    if isAchromatic && mean(rgb) < 0.25
        if role == "title"
            out = [pal.W, alphaTail];
        elseif role == "edge"
            out = [pal.G.G30, alphaTail];
        elseif role == "fill"
            out = [pal.G.G10, alphaTail];
        else
            out = [pal.G.G95, alphaTail];
        end
        return;
    end

    dists = sqrt(sum((tbl.src - rgb).^2, 2));
    [minD, idx] = min(dists);
    if minD <= 0.10
        if role == "fill"
            mapped = tbl.fill(idx, :);
        elseif role == "edge"
            mapped = tbl.edge(idx, :);
        elseif role == "title"
            mapped = tbl.trace(idx, :);
            if isAchromatic && mean(rgb) < 0.35
                mapped = pal.W;
            end
        else
            mapped = tbl.trace(idx, :);
        end
        out = [mapped, alphaTail];
    elseif isAchromatic
        if mean(rgb) < 0.55
            out = [pal.G.G80, alphaTail];
        elseif role == "fill" && mean(rgb) > 0.85
            out = [pal.G.G10, alphaTail];
        end
    end
end

function tf = localPointInBoxes(x, y, boxes)
    tf = any(x >= boxes(:,1) - 1e-6 & x <= boxes(:,3) + 1e-6 & ...
             y >= boxes(:,2) - 1e-6 & y <= boxes(:,4) + 1e-6);
end

function tf = localAllVertsInBoxes(xd, yd, boxes)
    xv = double(xd(:));
    yv = double(yd(:));
    valid = isfinite(xv) & isfinite(yv);
    if ~any(valid)
        tf = false;
        return;
    end
    xv = xv(valid);
    yv = yv(valid);
    inAny = false(size(xv));
    for i = 1:size(boxes, 1)
        b = boxes(i, :);
        inAny = inAny | (xv >= b(1) - 1e-6 & xv <= b(3) + 1e-6 & ...
                         yv >= b(2) - 1e-6 & yv <= b(4) + 1e-6);
    end
    tf = all(inAny);
end

function tf = localIsNoneColor(c)
    tf = (ischar(c) || isstring(c)) && strcmpi(string(c), "none");
end
