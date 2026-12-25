function pal = getAssteroidPalette()
%getAssteroidPalette Load the canonical OKHSL scientific color palette.
%   pal = getAssteroidPalette() reads palette.json from _shared/ (falling back
%   to Codebase/ASSTEROID/docs/palette.json) and returns normalized [0, 1]
%   RGB vectors for primary anchors (A40, B50, C60, D70), base extremes
%   (W, K), full shade series (A, B, C, D, G), and colormap stops.

    sharedDir = string(fileparts(mfilename("fullpath")));
    jsonPath = fullfile(sharedDir, "palette.json");
    if ~isfile(jsonPath)
        rootDir = findWorkspaceRoot(sharedDir);
        jsonPath = fullfile(rootDir, "Codebase", "ASSTEROID", "docs", "palette.json");
    end
    if ~isfile(jsonPath)
        error("getAssteroidPalette:FileNotFound", ...
            "Cannot locate palette.json in _shared or Codebase/ASSTEROID/docs.");
    end

    raw = jsondecode(fileread(jsonPath));

    pal = struct();
    pal.system = string(raw.system);
    pal.sourcePath = string(jsonPath);

    % Primary anchors (staggered OKHSL lightness 40%..70%)
    pal.A40 = double(raw.anchors.A40.rgb(:)') / 255;
    pal.B50 = double(raw.anchors.B50.rgb(:)') / 255;
    pal.C60 = double(raw.anchors.C60.rgb(:)') / 255;
    pal.D70 = double(raw.anchors.D70.rgb(:)') / 255;

    pal.blue = pal.A40;
    pal.purple = pal.B50;
    pal.teal = pal.C60;
    pal.gold = pal.D70;
    pal.anchorOrder = [pal.A40; pal.B50; pal.C60; pal.D70];

    % Base extremes
    pal.W = double(raw.base.W.rgb(:)') / 255;
    pal.K = double(raw.base.K.rgb(:)') / 255;
    pal.white = pal.W;
    pal.black = pal.K;

    % Full series ramps
    seriesNames = fieldnames(raw.series);
    for i = 1:numel(seriesNames)
        sKey = seriesNames{i};
        shades = raw.series.(sKey).shades;
        shadeNames = fieldnames(shades);
        sStruct = struct();
        for j = 1:numel(shadeNames)
            shKey = shadeNames{j};
            sStruct.(shKey) = double(shades.(shKey).rgb(:)') / 255;
        end
        pal.(sKey) = sStruct;
    end

    % 13-node sequential colormap stops
    stops = raw.colormap.stops;
    nStops = numel(stops);
    pal.cmapOffsets = zeros(nStops, 1);
    pal.cmapNodes = zeros(nStops, 3);
    pal.cmapLabels = strings(nStops, 1);
    for k = 1:nStops
        if iscell(stops)
            st = stops{k};
        else
            st = stops(k);
        end
        pal.cmapOffsets(k) = double(st.offset);
        pal.cmapNodes(k, :) = double(st.normalized(:)');
        pal.cmapLabels(k) = string(st.node);
    end
end
