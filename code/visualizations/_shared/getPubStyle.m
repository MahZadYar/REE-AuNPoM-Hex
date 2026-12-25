function style = getPubStyle(options)
%getPubStyle Return canonical OKHSL publication styling, typography (6-9 pt), and widths.
%   style = getPubStyle() returns the project-wide typography specification
%   (all text Fira Sans; math expressions in Fira Math regular/bold),
%   strictly bounded to 6-9 pt:
%     - Axes & colorbar tick numbers : 7 pt, regular
%     - Notes, callouts & guides     : 7 pt, regular
%     - Legends                      : 8 pt, regular
%     - Axes & colorbar labels       : 8 pt, regular
%     - Subplot titles & panel tags  : 8 pt, bold
%     - Figure / super-titles        : 9 pt, bold
%
%   Standard ACS column / page widths (cm):
%     single: 8.4 cm, oneHalf: 14.0 cm, double: 16.2 cm, si: 16.2 cm.

    arguments
        options.WidthPreset (1,1) string {mustBeMember(options.WidthPreset, ["single", "oneHalf", "double", "si"])} = "double"
    end

    pal = getAssteroidPalette();

    style = struct();
    style.palette = pal;

    % Standard ACS / A4 publication figure widths (cm)
    style.widthsCm = struct( ...
        "single",  8.4, ...   % ACS 1-column (3.3 in)
        "oneHalf", 14.0, ...  % ACS 1.5-column (5.5 in)
        "double",  16.2, ...  % Manuscript \textwidth (A4 - 2x24 mm margins)
        "si",      16.2);     % si.tex A4 with 24 mm margins
    style.defaultWidthCm = style.widthsCm.(options.WidthPreset);

    % Typography: Fira Sans everywhere; Fira Math (regular via \rm, bold via \bf) for math
    style.fontText        = "Fira Sans";
    style.fontMath        = "Fira Math";
    style.fontMathRegular = "Fira Math";
    style.fontMathBold    = "Fira Math";

    style.fontSize = struct( ...
        "min",       6.0, ...
        "max",       9.0, ...
        "tick",      7.0, ...   % Axes numbers: 7 pt regular
        "cbarTick",  7.0, ...   % Colorbar numbers: 7 pt regular
        "annot",        7.0, ...   % Notes, callouts, guides: 7 pt regular
        "panelTag",     8.0, ...   % Panel tags (a, b, ...): 8 pt bold (matches subplotTitle)
        "legend",    8.0, ...   % Legends: 8 pt regular
        "axisLabel",    8.0, ...   % Axes labels: 8 pt regular
        "cbarLabel",    8.0, ...   % Colorbar labels: 8 pt regular
        "subplotTitle", 8.0, ...   % Subplot titles: 8 pt bold
        "title",        9.0);      % Figure/super titles: 9 pt bold

    % Boxed axes with inward ticks on top of plot layers
    style.box = "on";
    style.tickDir = "in";
    style.tickLength = [0.015, 0.015];
    style.layer = "top";
    style.axisLineWidth = 0.5;
    style.plotLineWidth = 1.0;
    style.backgroundColor = pal.W;
    style.axisColor = pal.K;
    style.mutedTextColor = pal.G.G50;
    style.gridColor = pal.G.G80;

    % Export settings
    style.dpi = 300;
end
