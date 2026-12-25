function [ticks, labels] = getLogColorbarTicks(cMin, cMax, options)
%getLogColorbarTicks Compute <=6 clean interior log10 colorbar ticks (STYLE.md §4.5).
%   [ticks, labels] = getLogColorbarTicks(cMin, cMax) returns log10 tick
%   positions and TeX-formatted tick label strings strictly inside [cMin, cMax]
%   with NO cramped fractional min/max endpoint bound labels and at most
%   options.MaxTicks (default 6) ticks:
%     - Span <= 3.6 decades : tries 1-3-10 ladder (0.3, 1, 3, 10^1, 30, 10^2, ...)
%                             if <= MaxTicks fit inside [cMin, cMax].
%     - Larger spans (or > MaxTicks in 1-3-10): pure integer decades 10^k,
%                             strided evenly if needed so numel(ticks) <= MaxTicks.

    arguments
        cMin (1,1) double
        cMax (1,1) double
        options.MaxTicks (1,1) double {mustBePositive, mustBeInteger} = 6
    end

    if ~isfinite(cMin) || ~isfinite(cMax) || cMax <= cMin
        ticks = [];
        labels = strings(1, 0);
        return;
    end

    tol = 1e-6;
    span = cMax - cMin;

    % 1. Try 1-3-10 sequence for compact spans (<= 3.6 decades)
    if span <= 3.6
        exps = floor(cMin) - 1 : ceil(cMax) + 1;
        candVals = [];
        for e = exps
            candVals = [candVals, 10^e, 3 * 10^e]; %#ok<AGROW>
        end
        candVals = sort(unique(candVals));
        candLog  = log10(candVals);
        keep     = (candLog >= cMin - tol) & (candLog <= cMax + tol);
        if sum(keep) >= 2 && sum(keep) <= options.MaxTicks
            vals   = candVals(keep);
            ticks  = candLog(keep);
            labels = arrayfun(@localFormatCleanVal, vals);
            return;
        end
    end

    % 2. Pure integer decades 10^k inside [cMin, cMax]
    kVec = ceil(cMin - tol) : floor(cMax + tol);
    if numel(kVec) > options.MaxTicks
        step = ceil(numel(kVec) / options.MaxTicks);
        kVec = kVec(1:step:end);
    end
    if numel(kVec) >= 2
        ticks  = double(kVec);
        labels = arrayfun(@(k) localFormatDecade(k), kVec);
        return;
    end

    % 3. Narrow-span fallback (< 2 integer decades): 1-2-5-10 ladder
    exps = floor(cMin) - 1 : ceil(cMax) + 1;
    candVals = [];
    for e = exps
        candVals = [candVals, 10^e, 2 * 10^e, 5 * 10^e]; %#ok<AGROW>
    end
    candVals = sort(unique(candVals));
    candLog  = log10(candVals);
    keep     = (candLog >= cMin - tol) & (candLog <= cMax + tol);
    vals     = candVals(keep);
    ticks    = candLog(keep);
    if numel(ticks) > options.MaxTicks
        step  = ceil(numel(ticks) / options.MaxTicks);
        vals  = vals(1:step:end);
        ticks = ticks(1:step:end);
    end
    labels = arrayfun(@localFormatCleanVal, vals);
end

function s = localFormatDecade(k)
    if k >= 0 && k < 3
        s = string(sprintf("%d", 10^k));
    elseif k >= 3 && k < 6
        s = string(sprintf("%dK", 10^(k - 3)));
    elseif k >= 6 && k < 9
        s = string(sprintf("%dM", 10^(k - 6)));
    elseif k >= 9 && k < 12
        s = string(sprintf("%dG", 10^(k - 9)));
    else
        s = sprintf("10^{%d}", k);
    end
end

function s = localFormatCleanVal(v)
    lv = log10(v);
    if abs(lv - round(lv)) < 1e-6
        s = localFormatDecade(round(lv));
        return;
    end
    if v >= 0.1 && v < 1000
        if v < 1
            s = string(sprintf("%.2g", v));
        else
            s = string(sprintf("%.0f", v));
        end
    elseif v >= 1e3 && v < 1e6
        s = string(sprintf("%.0fK", v / 1e3));
    elseif v >= 1e6 && v < 1e9
        s = string(sprintf("%.0fM", v / 1e6));
    elseif v >= 1e9 && v < 1e12
        s = string(sprintf("%.0fG", v / 1e9));
    else
        e = floor(lv + 1e-9);
        m = round(v / (10^e));
        s = string(sprintf("%d\\times10^{%d}", m, e));
    end
end
