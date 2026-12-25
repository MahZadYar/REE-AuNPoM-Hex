function T = export_comsol_laser_optima()
%export_comsol_laser_optima Extract 4x11 laser-line optima (AbsL, EF_maxL, EE_VL, EE_SL)
%   from Database/database.mat and write a COMSOL Parametric Sweep parameter file
%   to Database/Params/ComsolSweep_LaserOptima_4x11.txt.

    thisDir = string(fileparts(mfilename("fullpath")));
    rootDir = fileparts(fileparts(fileparts(fileparts(thisDir))));
    dbPath  = fullfile(rootDir, "Database", "database.mat");
    outPath = fullfile(rootDir, "Database", "Params", "ComsolSweep_LaserOptima_4x11.txt");

    S = load(dbPath, "db");
    O = S.db.Optima;

    metrics = ["Abs_laser", "EF_max_laser", "EE_V_laser", "EE_S_laser"];
    basins  = ["0|1", "1|0", "1|1", "1|2-", "1|2+", "1|3-", "1|3+", "2|2", "2|3", "2|4", "2|5"];

    metricCol = strings(0, 1);
    basinCol  = strings(0, 1);
    pCol      = zeros(0, 1);
    rCol      = zeros(0, 1);
    dCol      = zeros(0, 1);
    ffCol     = zeros(0, 1);
    valCol    = zeros(0, 1);

    oMetrics = string(O.optimizedMetric);
    oBasins  = string(O.basinTag);

    for m = metrics
        for b = basins
            idx = find(oMetrics == m & oBasins == b, 1);
            if isempty(idx)
                fprintf("MISSING: %s | %s\n", m, b);
            else
                P = double(O.period(idx));
                r = double(O.radius(idx));
                metricCol(end+1, 1) = m;
                basinCol(end+1, 1)  = b;
                pCol(end+1, 1)      = P;
                rCol(end+1, 1)      = r;
                dCol(end+1, 1)      = 2 * r;
                ffCol(end+1, 1)     = (2 * r) / P;
                if numel(O.metricValue) >= idx
                    valCol(end+1, 1) = double(O.metricValue(idx));
                else
                    valCol(end+1, 1) = NaN;
                end
            end
        end
    end

    T = table(metricCol, basinCol, pCol, dCol, rCol, ffCol, valCol, ...
        VariableNames=["Metric", "Basin", "P_nm", "D_nm", "r_nm", "D_over_P", "Value"]);
    disp(T);

    fid = fopen(outPath, "w");
    fprintf(fid, "%% COMSOL Parametric Sweep: 4 laser-line metrics x 11 basins (%d runs)\n", height(T));
    fprintf(fid, "%% Metrics: Abs_laser, EF_max_laser, EE_V_laser, EE_S_laser\n");
    fprintf(fid, "%% Basins : 0|1, 1|0, 1|1, 1|2-, 1|2+, 1|3-, 1|3+, 2|2, 2|3, 2|4, 2|5\n");
    fprintf(fid, "period %s\n", strjoin(compose("%.4f[nm]", T.P_nm), " "));
    fprintf(fid, "particle_r %s\n", strjoin(compose("%.4f[nm]", T.r_nm), " "));
    fclose(fid);

    fprintf("[COMSOL Export] Saved %d geometries -> %s\n", height(T), outPath);
end
