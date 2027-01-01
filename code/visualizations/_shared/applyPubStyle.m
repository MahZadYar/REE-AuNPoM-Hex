function applyPubStyle(fig, style, options)
%applyPubStyle Enforce global OKHSL swatches, Fira Sans / Fira Math fonts, and 6-9 pt typography.
%   applyPubStyle(fig) applies getPubStyle() defaults across every axes,
%   tiledlayout, colorbar, legend, text callout, and annotation in fig:
%     - Fonts       : All text Fira Sans; math expressions in Fira Math
%     - Font range  : Strictly clamped to [6, 9] pt
%     - Ticks       : 7 pt Regular (with TeX {} guard so PNG matches PDF weight)
%     - Axes labels : 8 pt Regular (including colorbar & tiledlayout labels)
%     - Titles      : 8 pt Bold subplot titles; 9 pt Bold super/figure titles
%     - Legends     : 8 pt Regular (with TeX {} guard so PNG matches PDF weight)
%     - Notes/Tags  : 7 pt Regular (existing text objects clamped to [6, 9] pt)
%
%   Callers using auto ticks or legends created later can re-invoke
%   applyPubStyle(fig, style) as the final step before exportPubFigure().

    arguments
        fig (1,1) matlab.ui.Figure
        style struct = getPubStyle()
        options.PreserveAxisInk (1,1) logical = false
        options.TransparentBackground (1,1) logical = true
    end

    useTransparentBg = options.TransparentBackground && localIsWhiteOrNoneBg(style.backgroundColor);

    % 1. Print-ready canvas (transparent when white paper mode, opaque for dark video frames)
    if isprop(fig, "Theme")
        try
            fig.Theme = "light";
        catch
        end
    end
    if useTransparentBg
        try
            fig.Color = "none";
        catch
            fig.Color = style.backgroundColor;
        end
    else
        fig.Color = style.backgroundColor;
    end
    if isprop(fig, "InvertHardcopy")
        fig.InvertHardcopy = "off";
    end

    minFs = style.fontSize.min;
    maxFs = style.fontSize.max;
    clampFs = @(fs) min(max(double(fs), minFs), maxFs);

    % 2. TiledChartLayout super titles & shared labels
    tlos = findall(fig, "Type", "tiledlayout");
    for k = 1:numel(tlos)
        tl = tlos(k);
        if isprop(tl, "Title") && ~isempty(tl.Title)
            localStyleTextObj(tl.Title, style.fontText, style.fontSize.title, "bold", style.axisColor);
        end
        if isprop(tl, "Subtitle") && ~isempty(tl.Subtitle) && strlength(string(tl.Subtitle.String)) > 0
            localStyleTextObj(tl.Subtitle, style.fontText, style.fontSize.axisLabel, "normal", style.axisColor);
        end
        if isprop(tl, "XLabel") && ~isempty(tl.XLabel)
            localStyleTextObj(tl.XLabel, style.fontText, style.fontSize.axisLabel, "normal", style.axisColor);
        end
        if isprop(tl, "YLabel") && ~isempty(tl.YLabel)
            localStyleTextObj(tl.YLabel, style.fontText, style.fontSize.axisLabel, "normal", style.axisColor);
        end
    end

    % Ensure auto tick labels are materialized before wrapping plain ticks
    drawnow;

    % 3. Axes (handles regular axes, transparent overlays, yyaxis dual-y, and hidden helpers)
    axs = findall(fig, "Type", "axes");
    for k = 1:numel(axs)
        ax = axs(k);
        isVisibleAx = ~isprop(ax, "Visible") || strcmpi(string(ax.Visible), "on");
        isOverlayAx = isprop(ax, "Color") && ischar(ax.Color) && strcmpi(ax.Color, "none");
        if ~isOverlayAx && isprop(ax, "Color") && isstring(ax.Color) && ax.Color == "none"
            isOverlayAx = true;
        end

        if isVisibleAx && ~isOverlayAx
            if useTransparentBg
                ax.Color = "none";
            else
                ax.Color = style.backgroundColor;
            end
            ax.Box = style.box;
            ax.TickDir = style.tickDir;
            if any(ax.TickLength > 0)
                ax.TickLength = style.tickLength;
            end
        end
        if isVisibleAx
            ax.Layer = style.layer;
            ax.LineWidth = style.axisLineWidth;
        end

        ax.FontName = style.fontText;
        ax.FontSize = style.fontSize.tick;
        ax.FontWeight = "normal";
        if isprop(ax, "TitleFontWeight")
            ax.TitleFontWeight = "bold";
        end
        if isprop(ax, "TickLabelInterpreter") && string(ax.TickLabelInterpreter) == "none"
            ax.TickLabelInterpreter = "tex";
        end

        if isVisibleAx && ~options.PreserveAxisInk && ~isOverlayAx
            if ~localIsNoneColor(ax.XColor)
                ax.XColor = style.axisColor;
            end
            for yi = 1:numel(ax.YAxis)
                if ~localIsNoneColor(ax.YAxis(yi).Color) && localIsDefaultNeutralInk(ax.YAxis(yi).Color)
                    ax.YAxis(yi).Color = style.axisColor;
                end
            end
            if isprop(ax, "ZColor") && ~localIsNoneColor(ax.ZColor)
                ax.ZColor = style.axisColor;
            end
        end

        % Materialize numeric ticks on all active axes rulers & fix Qt PNG bold bug with {}
        for yi = 1:numel(ax.YAxis)
            ax.YAxis(yi).FontName = style.fontText;
            ax.YAxis(yi).FontSize = style.fontSize.tick;
            ax.YAxis(yi).FontWeight = "normal";
            if isprop(ax.YAxis(yi), "Label") && ~isempty(ax.YAxis(yi).Label)
                lblCol = ax.YAxis(yi).Label.Color;
                if localIsDefaultNeutralInk(lblCol)
                    lblCol = style.axisColor;
                end
                localStyleTextObj(ax.YAxis(yi).Label, style.fontText, style.fontSize.axisLabel, "normal", lblCol);
            end
            if ~isempty(ax.YAxis(yi).TickLabels) && string(ax.TickLabelInterpreter) == "tex"
                ax.YAxis(yi).TickLabels = localWrapPlainTeXCell(ax.YAxis(yi).TickLabels);
            end
        end

        for xi = 1:numel(ax.XAxis)
            ax.XAxis(xi).FontName = style.fontText;
            ax.XAxis(xi).FontSize = style.fontSize.tick;
            ax.XAxis(xi).FontWeight = "normal";
            if isprop(ax.XAxis(xi), "Label") && ~isempty(ax.XAxis(xi).Label)
                lblCol = ax.XAxis(xi).Label.Color;
                if localIsDefaultNeutralInk(lblCol)
                    lblCol = style.axisColor;
                end
                localStyleTextObj(ax.XAxis(xi).Label, style.fontText, style.fontSize.axisLabel, "normal", lblCol);
            end
            if ~isempty(ax.XAxis(xi).TickLabels) && string(ax.TickLabelInterpreter) == "tex"
                ax.XAxis(xi).TickLabels = localWrapPlainTeXCell(ax.XAxis(xi).TickLabels);
            end
        end

        if isprop(ax, "ZAxis") && ~isempty(ax.ZAxis)
            ax.ZAxis.FontName = style.fontText;
            ax.ZAxis.FontSize = style.fontSize.tick;
            ax.ZAxis.FontWeight = "normal";
            if isprop(ax, "ZLabel") && ~isempty(ax.ZLabel)
                localStyleTextObj(ax.ZLabel, style.fontText, style.fontSize.axisLabel, "normal", style.axisColor);
            end
            if ~isempty(ax.ZAxis.TickLabels) && string(ax.TickLabelInterpreter) == "tex"
                ax.ZAxis.TickLabels = localWrapPlainTeXCell(ax.ZAxis.TickLabels);
            end
        end

        if isprop(ax, "Title") && ~isempty(ax.Title)
            titleCol = ax.Title.Color;
            if localIsDefaultNeutralInk(titleCol)
                titleCol = style.axisColor;
            end
            if isprop(ax, "Tag") && string(ax.Tag) == "colorbar_axes"
                localStyleTextObj(ax.Title, style.fontText, style.fontSize.cbarLabel, "normal", titleCol);
            else
                subTitleFs = style.fontSize.title;
                if isfield(style.fontSize, "subplotTitle")
                    subTitleFs = style.fontSize.subplotTitle;
                end
                localStyleTextObj(ax.Title, style.fontText, subTitleFs, "bold", titleCol);
            end
        end
        if isprop(ax, "Subtitle") && ~isempty(ax.Subtitle) && strlength(string(ax.Subtitle.String)) > 0
            localStyleTextObj(ax.Subtitle, style.fontText, style.fontSize.axisLabel, "normal", style.axisColor);
        end
    end

    % 4. Colorbars (7 pt regular ticks, 8 pt regular label)
    cbars = findall(fig, "Type", "colorbar");
    for k = 1:numel(cbars)
        cb = cbars(k);
        if isprop(cb, "Tag") && string(cb.Tag) == "placeholder"
            continue;
        end
        cb.Box = "on";
        cb.TickDirection = style.tickDir;
        cb.LineWidth = style.axisLineWidth;
        cb.Color = style.axisColor;
        cb.FontName = style.fontText;
        cb.FontSize = style.fontSize.cbarTick;
        if isprop(cb, "FontWeight")
            cb.FontWeight = "normal";
        end
        if isprop(cb, "TickLabelInterpreter") && string(cb.TickLabelInterpreter) == "none"
            cb.TickLabelInterpreter = "tex";
        end
        drawnow;
        if ~isempty(cb.TickLabels) && string(cb.TickLabelInterpreter) == "tex"
            cb.TickLabels = localWrapPlainTeXCell(cb.TickLabels);
        end
        if isprop(cb, "Label") && ~isempty(cb.Label)
            localStyleTextObj(cb.Label, style.fontText, style.fontSize.cbarLabel, "normal", style.axisColor);
        end
    end

    % 5. Legends (8 pt regular Fira Sans + TeX {} guard for PNG/PDF parity)
    legs = findall(fig, "Type", "legend");
    for k = 1:numel(legs)
        lg = legs(k);
        lg.FontName = style.fontText;
        lg.FontSize = style.fontSize.legend;
        lg.FontWeight = "normal";
        if isprop(lg, "TextColor") && localIsDefaultNeutralInk(lg.TextColor)
            lg.TextColor = style.axisColor;
        end
        if isprop(lg, "Interpreter") && string(lg.Interpreter) == "tex"
            lg.String = localWrapPlainTeXCell(lg.String);
        end
        if isprop(lg, "Box") && string(lg.Box) == "on" && useTransparentBg
            try
                drawnow;
                bf = lg.BoxFace;
                if ~isempty(bf)
                    isBorderless = isprop(lg, "EdgeColor") && localIsNoneColor(lg.EdgeColor);
                    alphaByte = uint8(191);
                    if isBorderless
                        alphaByte = uint8(128); % 50% transparent white
                    end
                    bf.ColorType = "truecoloralpha";
                    bf.ColorData = uint8([255; 255; 255; alphaByte]);
                end
            catch
            end
        end
    end

    % 6. Child text objects (notes, callouts, panel tags -> Fira Sans, clamped 6-9 pt)
    txts = findall(fig, "Type", "text");
    for k = 1:numel(txts)
        tx = txts(k);
        if isprop(tx, "FontName")
            fn = string(tx.FontName);
            if ~startsWith(fn, "Fira Math")
                tx.FontName = style.fontText;
            end
        end
        if isprop(tx, "FontSize")
            tx.FontSize = clampFs(tx.FontSize);
        end
        if isprop(tx, "FontWeight") && strcmpi(string(tx.FontWeight), "normal") ...
                && isprop(tx, "Interpreter") && strcmpi(string(tx.Interpreter), "tex")
            tx.String = localWrapPlainTeXString(tx.String);
        end
    end

    % 7. Figure-level textbox annotations -> Fira Sans, clamped 6-9 pt
    annots = findall(fig, "Type", "textboxshape");
    for k = 1:numel(annots)
        an = annots(k);
        if isprop(an, "FontName")
            fn = string(an.FontName);
            if ~startsWith(fn, "Fira Math")
                an.FontName = style.fontText;
            end
        end
        if isprop(an, "FontSize")
            an.FontSize = clampFs(an.FontSize);
        end
    end
end

function localStyleTextObj(txtObj, fontName, fontSize, fontWeight, colorVal)
    txtObj.FontName = fontName;
    txtObj.FontSize = fontSize;
    txtObj.FontWeight = fontWeight;
    txtObj.Color = colorVal;
    if strcmpi(string(fontWeight), "normal") && isprop(txtObj, "Interpreter") && strcmpi(string(txtObj.Interpreter), "tex")
        txtObj.String = localWrapPlainTeXString(txtObj.String);
    end
end

function out = localWrapPlainTeXCell(inVal)
    if ischar(inVal)
        out = localWrapPlainTeXSingle(string(inVal));
        out = char(out);
        return;
    end
    if isstring(inVal)
        out = strings(size(inVal));
        for i = 1:numel(inVal)
            out(i) = localWrapPlainTeXSingle(inVal(i));
        end
        return;
    end
    if iscell(inVal)
        out = cell(size(inVal));
        for i = 1:numel(inVal)
            out{i} = char(localWrapPlainTeXSingle(string(inVal{i})));
        end
        return;
    end
    out = inVal;
end

function out = localWrapPlainTeXString(val)
    if iscell(val)
        out = cellfun(@(c) char(localWrapPlainTeXSingle(string(c))), val, "UniformOutput", false);
    elseif isstring(val) && numel(val) > 1
        out = arrayfun(@(s) localWrapPlainTeXSingle(s), val);
    else
        s = localWrapPlainTeXSingle(string(val));
        if ischar(val)
            out = char(s);
        else
            out = s;
        end
    end
end

function sOut = localWrapPlainTeXSingle(s)
    if strlength(strtrim(s)) == 0
        sOut = s;
        return;
    end
    if contains(s, "{") || contains(s, "}") || contains(s, "\") || contains(s, "^") || contains(s, "_")
        sOut = s;
    else
        % Prefixing {} forces MATLAB's TeX parser instead of the Qt direct-font path,
        % preventing Fira Sans Regular strings from rasterizing bold in PNG exports.
        sOut = "{}" + s;
    end
end

function tf = localIsNoneColor(c)
    tf = (ischar(c) || isstring(c)) && strcmpi(string(c), "none");
end

function tf = localIsWhiteOrNoneBg(c)
    if ischar(c) || isstring(c)
        s = lower(string(c));
        tf = ismember(s, ["w", "white", "none"]);
        return;
    end
    if isnumeric(c) && numel(c) == 3
        tf = all(c >= 0.99);
    else
        tf = false;
    end
end

function tf = localIsDefaultNeutralInk(c)
    if ischar(c) || isstring(c)
        s = lower(string(c));
        tf = ismember(s, ["k", "black", "w", "white", "auto"]);
        return;
    end
    if isnumeric(c) && numel(c) == 3
        % Nearly achromatic dark/default gray (MATLAB default #262626 or pure K/W)
        tf = (max(c) - min(c)) < 0.05;
    else
        tf = false;
    end
end
