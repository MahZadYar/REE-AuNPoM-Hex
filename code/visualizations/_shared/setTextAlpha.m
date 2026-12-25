function setTextAlpha(hTxt, alpha01)
%setTextAlpha Apply true RGBA transparency to a MATLAB HG2 Text object.
%   setTextAlpha(hTxt, alpha01) sets the 4th (alpha) byte of the underlying
%   matlab.graphics.primitive.world.Text ColorData to uint8(255 * alpha01)
%   and installs a MarkedClean listener so drawnow/exportgraphics preserves
%   transparency in both raster PNG and vector PDF exports.
%
%   Note: MATLAB's TeX interpreter forces opaque alpha (255) on glyphs; set
%   Interpreter="none" (using native Unicode glyphs for Greek/math symbols)
%   on any Text object passed to setTextAlpha.

    arguments
        hTxt (1,1) matlab.graphics.primitive.Text
        alpha01 (1,1) double {mustBeInRange(alpha01, 0, 1)}
    end

    aByte = uint8(round(255 * alpha01));
    localApply(hTxt, aByte);
    addlistener(hTxt, "MarkedClean", @(src, ~) localApply(src, aByte));
end

function localApply(src, val)
    if ~isvalid(src)
        return;
    end
    nc = src.NodeChildren;
    for ii = 1:numel(nc)
        if isa(nc(ii), "matlab.graphics.primitive.world.Text")
            cd = nc(ii).ColorData;
            if numel(cd) == 4 && cd(4) ~= val
                cd(4) = val;
                nc(ii).ColorData = cd;
            end
        end
    end
end
