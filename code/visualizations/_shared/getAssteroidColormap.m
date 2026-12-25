function cmap = getAssteroidColormap(nColors)
%getAssteroidColormap Load and interpolate the 13-node OKHSL sequential colormap.
%   cmap = getAssteroidColormap() returns a 256x3 RGB colormap transitioning
%   monotonically from A10 (#000117) through B50 (#7f00e0), BC55 (#725ec1),
%   and C60 (#27928d) to D98 (#fff8eb).
%
%   cmap = getAssteroidColormap(nColors) interpolates to nColors rows (e.g., 25
%   for discrete 25-level contours or 256 for smooth colormaps).

    arguments
        nColors (1,1) double {mustBePositive, mustBeInteger} = 256
    end

    sharedDir = string(fileparts(mfilename("fullpath")));
    cmapPath = fullfile(sharedDir, "AssteroidColormap.txt");
    if ~isfile(cmapPath)
        rootDir = findWorkspaceRoot(sharedDir);
        cmapPath = fullfile(rootDir, "Codebase", "ASSTEROID", "src", "vis", "AssteroidColormap.txt");
    end
    if ~isfile(cmapPath)
        error("getAssteroidColormap:FileNotFound", ...
            "Cannot locate AssteroidColormap.txt in _shared or Codebase/ASSTEROID/src/vis.");
    end

    baseRgb = readmatrix(cmapPath, CommentStyle="%");
    if size(baseRgb, 2) >= 3
        baseRgb = baseRgb(:, 1:3);
    else
        error("getAssteroidColormap:InvalidFormat", ...
            "Colormap file must contain three RGB columns.");
    end

    samplePos = linspace(0, 1, size(baseRgb, 1));
    queryPos = linspace(0, 1, nColors);
    cmap = interp1(samplePos, baseRgb, queryPos, "linear", "extrap");
    cmap = min(max(cmap, 0), 1);
end
