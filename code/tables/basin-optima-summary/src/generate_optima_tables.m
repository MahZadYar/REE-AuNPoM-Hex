function out = generate_optima_tables(data, options)
%generate_optima_tables Export twin Markdown and LaTeX tables from computeOptimaRankingAndRegret().
%   out = generate_optima_tables() computes ranking & regret data from Database/database.mat
%   and exports twin Markdown (.md) and LaTeX (.tex) deliverables to:
%     - Deliverables/Tables/basin-optima-summary/out/
%     - Deliverables/Tables/intra-basin-regret/out/
%     - Deliverables/Tables/optima-master-88/out/
%     - Knowledgebase/Narrative/tables/optima-ranking-and-cross-regret.md (Graphify-indexed twin)

    arguments
        data = []
        options.DatabaseFile (1,1) string = ""
        options.WriteKnowledgebaseTwin (1,1) logical = true
    end

    thisDir = string(fileparts(mfilename("fullpath")));
    rootDir = findRootFromHere(thisDir);
    addpath(fullfile(rootDir, "Deliverables", "Tables", "_shared"));

    if isempty(data)
        data = computeOptimaRankingAndRegret(DatabaseFile=options.DatabaseFile);
    end

    % Output directories
    dirSummary = fullfile(rootDir, "Deliverables", "Tables", "basin-optima-summary", "out");
    dirRegret  = fullfile(rootDir, "Deliverables", "Tables", "intra-basin-regret", "out");
    dirMaster  = fullfile(rootDir, "Deliverables", "Tables", "optima-master-88", "out");
    dirKbTbl   = fullfile(rootDir, "Knowledgebase", "Narrative", "tables");
    for d = [dirSummary, dirRegret, dirMaster, dirKbTbl]
        if ~isfolder(d), mkdir(d); end
    end

    out = struct();

    %% 1. Master Twin Markdown Document (written to Deliverables/Tables & Knowledgebase/Narrative/tables)
    mdText = localBuildMasterMarkdown(data);
    out.summaryMd = fullfile(dirSummary, "basin-optima-summary.md");
    localWriteTextFile(out.summaryMd, mdText);

    if options.WriteKnowledgebaseTwin
        out.kbTwinMd = fullfile(dirKbTbl, "optima-ranking-and-cross-regret.md");
        localWriteTextFile(out.kbTwinMd, mdText);
    end

    %% 2. Twin LaTeX Tables (pure booktabs + graphicx \resizebox, compatible with main.tex & si.tex)
    out.summaryTex = fullfile(dirSummary, "basin-optima-summary.tex");
    localWriteTextFile(out.summaryTex, localBuildSelfOptimaLatex(data));

    out.crossRegretTex = fullfile(dirRegret, "global-cross-metric-regret.tex");
    localWriteTextFile(out.crossRegretTex, localBuildGlobalCrossRegretLatex(data));

    out.intraRegretTex = fullfile(dirRegret, "intra-basin-regret.tex");
    localWriteTextFile(out.intraRegretTex, localBuildIntraZoneSummaryLatex(data));

    out.intraRegretMd = fullfile(dirRegret, "intra-basin-regret.md");
    localWriteTextFile(out.intraRegretMd, localBuildIntraZoneMarkdown(data));

    out.geomMatrixTex = fullfile(dirMaster, "optima-geometries-132.tex");
    localWriteTextFile(out.geomMatrixTex, localBuildGeometriesMatrixLatex(data));

    out.masterLongTex = fullfile(dirMaster, "optima-master-132.tex");
    localWriteTextFile(out.masterLongTex, localBuildMasterLongtableLatex(data));

    out.masterMd = fullfile(dirMaster, "optima-master-132.md");
    localWriteTextFile(out.masterMd, localBuildMasterCatalogMarkdown(data));

    out.overallTex = fullfile(dirRegret, "proxy-overall-regret.tex");
    localWriteTextFile(out.overallTex, localBuildOverallRegretLatex(data));

    out.overallMd = fullfile(dirRegret, "proxy-overall-regret.md");
    localWriteTextFile(out.overallMd, localBuildOverallRegretMarkdown(data));

    fprintf("[generate_optima_tables] Exported twin MD & LaTeX tables cleanly.\n");
end

%% ========================================================================
function md = localBuildMasterMarkdown(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ = numel(zones);
    nM = numel(metrics);

    lines = strings(0, 1);
    lines(end+1) = "---";
    lines(end+1) = 'okf_version: "0.2"';
    lines(end+1) = "type: DataTwinTable";
    lines(end+1) = "status: verified";
    lines(end+1) = "source_database: Database/database.mat";
    lines(end+1) = "linked_figure: Deliverables/Visualizations/metric-ranking-matrix/out/metric-ranking-matrix.pdf";
    lines(end+1) = "linked_tables:";
    lines(end+1) = "  - Deliverables/Tables/basin-optima-summary/out/basin-optima-summary.tex";
    lines(end+1) = "  - Deliverables/Tables/intra-basin-regret/out/global-cross-metric-regret.tex";
    lines(end+1) = "  - Deliverables/Tables/intra-basin-regret/out/intra-basin-regret.tex";
    lines(end+1) = "  - Deliverables/Tables/optima-master-88/out/optima-geometries-132.tex";
    lines(end+1) = "  - Deliverables/Tables/optima-master-88/out/optima-master-132.tex";
    lines(end+1) = "---";
    lines(end+1) = "";
    lines(end+1) = "# Twin Data Reference: Modal Zone Ranking & Global Cross-Metric Regret";
    lines(end+1) = "";
    lines(end+1) = sprintf("> **Provenance**: Generated automatically by `generate_optima_tables.m` from `Database/database.mat` (`db.Optima`, 132 surrogate-refined core optima across 11 modal zones $\\times$ 12 metrics) evaluated via the `ray_tensor` surrogate on the canonical $1\\text{ cm}^{-1}$ Stokes grid ($\\Delta\\widetilde{\\nu} \\in \\{0\\} \\cup [100, 4200]\\text{ cm}^{-1}$, $\\lambda_L = 785\\text{ nm}$) at `%s`.", data.timestamp);
    lines(end+1) = ">";
    lines(end+1) = "> **Color Metric Definition**: Figure heatmaps use linear percentage regret $\\mathcal{R}(V; k) = 100(V - V_{\\max}(k))/V_{\\max}(k) \\in [-100\\%, 0\\%]$; Tables 2B and 3B additionally provide the log-scale performance ratio $\\log_{10}(V / V_{\\max}(k))$.";
    lines(end+1) = "";

    % Section 1: 12 Global Winners
    lines(end+1) = "## 1. Global #1 Optimum Summary Across All 12 Objectives";
    lines(end+1) = "";
    lines(end+1) = "| Design Objective | Dominant Band | Winning Zone | $\tilde{P}_L^*$ | $\phi^*$ | $P^*$ (nm) | $D^*$ (nm) | Global Best $V_{\max}$ |";
    lines(end+1) = "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |";
    for m = 1:nM
        lines(end+1) = sprintf("| %s | `%s` | **%s** | %.3f | %.3f | %.2f | %.2f | %s |", ...
            metrics(m).md, metrics(m).band, localZoneMd(data.globalWinZ(m)), ...
            data.globalWinP(m)/785.0, data.globalWinD(m)/data.globalWinP(m), ...
            data.globalWinP(m), data.globalWinD(m), localFmtValExact(data.selfMax(m), metrics(m).field));
    end
    lines(end+1) = "";

    % Section 2: Panel (a) 11x12 Self-Optimized Ranking & Inter-Zone Regret
    lines(end+1) = "## 2. Panel (a) Twin — Self-Optimized Zone Ranking & Inter-Zone Regret ($11 \times 12$)";
    lines(end+1) = "";
    lines(end+1) = "Each cell reports `Value (#Rank, Regret%)` when $(P, D)$ is optimized specifically for that column metric within that row's modal zone.";
    lines(end+1) = "";
    hdr = "| Zone |" + join(arrayfun(@(s) " " + s.md + " |", metrics), "");
    sep = "| :---: |" + join(repmat(" :---: |", 1, nM), "");
    lines(end+1) = hdr;
    lines(end+1) = sep;
    for z = 1:nZ
        rowStr = "| **" + localZoneMd(zones(z)) + "** |";
        for m = 1:nM
            valStr = localFmtValCompact(data.selfMat(z, m), metrics(m).field);
            rnk    = data.selfRank(z, m);
            reg    = data.selfRegPct(z, m);
            regStr = localFmtRegPct(reg);
            if rnk == 1
                cellTxt = sprintf(" **%s (#%d, %s)** |", valStr, rnk, regStr);
            else
                cellTxt = sprintf(" %s (#%d, %s) |", valStr, rnk, regStr);
            end
            rowStr = rowStr + cellTxt;
        end
        lines(end+1) = rowStr;
    end
    lines(end+1) = "";

    % Section 2B: Log10 Relative Values (Panel a color scale)
    lines(end+1) = "### 2B. Panel (a) Log-Scale Relative Performance $\log_{10}(V / V_{\max})$";
    lines(end+1) = "";
    lines(end+1) = hdr;
    lines(end+1) = sep;
    for z = 1:nZ
        rowStr = "| **" + localZoneMd(zones(z)) + "** |";
        for m = 1:nM
            rowStr = rowStr + sprintf(" %.3f |", data.selfLogRel(z, m));
        end
        lines(end+1) = rowStr;
    end
    lines(end+1) = "";

    % Section 3: Panel (b) 12x12 Global Cross-Metric Regret
    lines(end+1) = "## 3. Panel (b) Twin — Global Cross-Metric Regret ($12 \times 12$)";
    lines(end+1) = "";
    lines(end+1) = "Row $m$ selects the global `#1` winning geometry $\mathbf{g}_m^*$ of metric $m$; Column $k$ evaluates metric $k$ at $\mathbf{g}_m^*$. Cells report `Evaluated Value (Cross-Regret%)`.";
    lines(end+1) = "";
    hdrB = "| Designed Proxy $m$ `[Win Zone]` |" + join(arrayfun(@(s) " " + s.md + " |", metrics), "");
    sepB = "| :--- |" + join(repmat(" :---: |", 1, nM), "");
    lines(end+1) = hdrB;
    lines(end+1) = sepB;
    for m = 1:nM
        rowStr = sprintf("| %s [%s] |", metrics(m).md, localZoneMd(data.globalWinZ(m)));
        for k = 1:nM
            valStr = localFmtValCompact(data.crossMat(m, k), metrics(k).field);
            regStr = localFmtRegPct(data.crossRegPct(m, k));
            if m == k
                rowStr = rowStr + sprintf(" **%s (%s)** |", valStr, regStr);
            else
                rowStr = rowStr + sprintf(" %s (%s) |", valStr, regStr);
            end
        end
        lines(end+1) = rowStr;
    end
    lines(end+1) = "";

    % Section 3B: Cross Log10 values
    lines(end+1) = "### 3B. Panel (b) Log-Scale Cross-Metric Performance $\log_{10}(M_k(\mathbf{g}_m^*) / V_{\max}(k))$";
    lines(end+1) = "";
    lines(end+1) = hdrB;
    lines(end+1) = sepB;
    for m = 1:nM
        rowStr = sprintf("| %s [%s] |", metrics(m).md, localZoneMd(data.globalWinZ(m)));
        for k = 1:nM
            rowStr = rowStr + sprintf(" %.3f |", data.crossLogRel(m, k));
        end
        lines(end+1) = rowStr;
    end
    lines(end+1) = "";

    % Section 4: Optimal Geometries (P, D)
    lines(end+1) = "## 4. Optimal Geometries $(P^* / D^*\text{ nm})$ Across All $11 \times 12 = 132$ Basin-Metric Pairs";
    lines(end+1) = "";
    lines(end+1) = hdr;
    lines(end+1) = sep;
    for z = 1:nZ
        rowStr = "| **" + localZoneMd(zones(z)) + "** |";
        for m = 1:nM
            rowStr = rowStr + sprintf(" %.1f / %.1f |", data.selfP(z, m), data.selfD(z, m));
        end
        lines(end+1) = rowStr;
    end
    lines(end+1) = "";

    % Section 5: Overall Cross-Analyte Proxy Performance Summary
    lines(end+1) = localBuildOverallRegretBody(data, "## 5. Overall Multi-Analyte Proxy Regret & Hierarchy Summary (9 Analytes)");

    % Section 6: Spectral Resonance Mechanism Classification (L vs R vs L+R)
    lines(end+1) = localBuildMechanismTableMarkdown(data);

    md = strjoin(lines, newline) + newline;
end

function sec = localBuildMechanismTableMarkdown(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ      = numel(zones);
    aIdx    = 4:numel(metrics);

    lines = strings(0, 1);
    lines(end+1) = "## 6. Spectral Resonance Mechanism Classification (All $11 \times 9 = 99$ Analyte Optima)";
    lines(end+1) = "";
    lines(end+1) = "- **`L` (Teal `C60` square)**: Laser-tuned ($0\text{ cm}^{-1}$; intra-zone $\mathrm{EE}_V^L$ retention $\ge 80\%$ with $\mathrm{EE}_V(0) \ge 0.35 \max\mathrm{EE}_V$, OR spectrum anchored near the laser line $\mathrm{EE}_V(0) \ge 0.78 \max\mathrm{EE}_V$ with $\Delta\widetilde{\nu}_{\max} \le 380\text{ cm}^{-1}$, OR dual-resonance with $\mathrm{EE}_V^L$ retention $\ge 60\%$ and $\mathrm{EE}_V(0) \ge 0.65 \max\mathrm{EE}_V$).";
    lines(end+1) = "- **`R (shifts)` (Purple `B50` diamond)**: Raman-tuned (exact $\mathrm{EE}_V(\Delta\widetilde{\nu})$ local maximum $\Delta\widetilde{\nu}_{\mathrm{EE}}$ in $\text{cm}^{-1}$ aligned with an analyte Raman band within half-prominence bandwidth tolerance, including subtle optical shoulders down to $\Delta\log_{10}\mathrm{EE}_V \ge 0.012$).";
    lines(end+1) = "- **`L+R`**: Dual-tuned cavity simultaneously amplifying both the laser pump ($0\text{ cm}^{-1}$) and Stokes vibrational band(s).";
    lines(end+1) = "- **`-`**: Broad/wing detuned shift without sharp peak tuning.";
    lines(end+1) = "";

    hdr = "| Zone |" + join(arrayfun(@(m) " " + metrics(m).md + " |", aIdx), "");
    sep = "| :---: |" + join(repmat(" :---: |", 1, numel(aIdx)), "");
    lines(end+1) = hdr;
    lines(end+1) = sep;
    for z = 1:nZ
        rowStr = "| **" + localZoneMd(zones(z)) + "** |";
        for m = aIdx
            lbl = data.mech.labels(z, m);
            if startsWith(lbl, "L+R")
                rowStr = rowStr + " **" + lbl + "** |";
            else
                rowStr = rowStr + " " + lbl + " |";
            end
        end
        lines(end+1) = rowStr;
    end
    lines(end+1) = "";
    sec = strjoin(lines, newline);
end

function body = localBuildOverallRegretBody(data, headingStr)
    ov      = data.overall;
    metrics = data.metrics;
    zones   = data.zones;
    nM      = numel(metrics);
    nZ      = numel(zones);

    lines = strings(0, 1);
    lines(end+1) = headingStr;
    lines(end+1) = "";
    lines(end+1) = "Summarizes how well each design proxy performs across the 9 gas analytes ($\mathrm{SF}_6$--$\mathrm{H}_2\mathrm{O}$) under **Global #1 vs. #1** ($\overline{\mathcal{R}}_{\text{global}}$), **Tie-Expected Global Regret** (averaging across all $\le 5\%$ near-tied zones), **Mean Zone-Ranking Spearman $\bar{\rho}_S$**, **Intra-Zone Same-Zone** ($\overline{\mathcal{R}}_{\text{intra}}$), and the **Analyte-Specific Gain Factor** ($M_a(\mathbf{g}_a^*)/M_a(\mathbf{g}_m^*)$).";
    lines(end+1) = "";
    lines(end+1) = "| Design Proxy | Win Zone | Ties ($\le 5\%$) | Tie-Exp. Loss | Mean Spearman $\bar{\rho}_S$ | #1 Mean (Med) Loss | #1 Geo Loss | Intra-Zone Mean (Med) | Analyte Gain Mean (Geo) |";
    lines(end+1) = "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |";
    for m = 1:nM
        lines(end+1) = sprintf("| %s | **%s** | %d | %.1f%% | %.3f | %.1f%% (%.1f%%) | %.1f%% | %.1f%% (%.1f%%) | %.2f× (%.2f×) |", ...
            metrics(m).md, localZoneMd(data.globalWinZ(m)), ...
            ov.tieCount5Pct(m), ov.tieExpGlobalLossPct(m), ov.meanSpearmanRho(m), ...
            ov.globalMeanLossPct(m), ov.globalMedLossPct(m), ov.globalGeoLossPct(m), ...
            ov.intraGrandMeanLossPct(m), ov.intraGrandMedLossPct(m), ...
            ov.analyteFoldGainMean(m), ov.analyteFoldGainGeo(m));
        if m == 1 && isfield(data, "efMaxProxy")
            ep = data.efMaxProxy;
            lines(end+1) = sprintf("| %s | **%s** | %d | %.1f%% | %.3f | %.1f%% (%.1f%%) | %.1f%% | %.1f%% (%.1f%%) | %.2f× (%.2f×) |", ...
                ep.md, localZoneMd(ep.winBasin), ...
                ep.tieCount5Pct, ep.tieExpGlobalLossPct, ep.meanSpearmanRho, ...
                ep.globalMeanLossPct, ep.globalMedLossPct, ep.globalGeoLossPct, ...
                ep.intraGrandMeanLossPct, ep.intraGrandMedLossPct, ...
                ep.analyteFoldGainMean, ep.analyteFoldGainGeo);
        end
    end
    lines(end+1) = "";
    lines(end+1) = "### Per-Zone 9-Analyte Average Loss for Core Proxies ($\mathrm{Abs}^L$, $\mathrm{EE}_V^L$, $\mathrm{EE}_V^{\text{broad}}$)";
    lines(end+1) = "";
    lines(end+1) = "| Modal Zone | $\mathrm{Abs}^L$ Mean (Geo) | $\mathrm{EE}_V^L$ Mean (Geo) | $\mathrm{EE}_V^{\text{broad}}$ Mean (Geo) |";
    lines(end+1) = "| :---: | :---: | :---: | :---: |";
    for z = 1:nZ
        lines(end+1) = sprintf("| **%s** | %.2f%% (%.2f%%) | %.2f%% (%.2f%%) | %.2f%% (%.2f%%) |", ...
            localZoneMd(zones(z)), ...
            ov.intraZoneMeanLossPct(z, 1), ov.intraZoneGeoLossPct(z, 1), ...
            ov.intraZoneMeanLossPct(z, 2), ov.intraZoneGeoLossPct(z, 2), ...
            ov.intraZoneMeanLossPct(z, 3), ov.intraZoneGeoLossPct(z, 3));
    end
    lines(end+1) = "";
    body = strjoin(lines, newline);
end

function md = localBuildOverallRegretMarkdown(data)
    md = localBuildOverallRegretBody(data, "# Overall Multi-Analyte Proxy Regret & Hierarchy Summary (9 Analytes)");
end

function tex = localBuildOverallRegretLatex(data)
    ov      = data.overall;
    metrics = data.metrics;
    nM      = numel(metrics);

    L = strings(0, 1);
    L(end+1) = "% Auto-generated by generate_optima_tables.m";
    L(end+1) = "% Overall multi-analyte proxy regret & hierarchy across all 9 gas analytes.";
    L(end+1) = "\begingroup";
    L(end+1) = "\setlength{\tabcolsep}{2.5pt}";
    L(end+1) = "\renewcommand{\arraystretch}{1.12}";
    L(end+1) = "\rowcolors{3}{astTableRow}{astTableBand}";
    L(end+1) = "\begin{tabularx}{\textwidth}{lCCCCCCCCC}";
    L(end+1) = "\toprule";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = " & & \multicolumn{3}{c}{\thdr{Ranking Fidelity}} & \multicolumn{3}{c}{\thdr{Global \#1 Loss (9 Analytes)}} & \thdr{Intra-Basin} & \thdr{Analyte Gain} \\";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = "\thdr{Proxy $m$} & \thdr{\tstack{Win}{Basin}} & \thdr{\tstack{Ties}{($\le 5\%$)}} & \thdr{\tstack{Tie-Exp.}{Loss}} & \thdr{$\bar{\rho}_S$} & \thdr{Mean} & \thdr{Median} & \thdr{Geo-Mean} & \thdr{\tstack{Mean}{(Med)}} & \thdr{\tstack{Mean}{(Geo)}} \\";
    L(end+1) = "\midrule";
    for m = 1:nM
        row = sprintf("$%s$ & %s & %d & %.1f\\%% & %.3f & %.1f\\%% & %.1f\\%% & %.1f\\%% & %.1f\\%% (%.1f\\%%) & %.2f$\\times$ (%.2f$\\times$) \\\\", ...
            metrics(m).latex, localZoneLatex(data.globalWinZ(m)), ...
            ov.tieCount5Pct(m), ov.tieExpGlobalLossPct(m), ov.meanSpearmanRho(m), ...
            ov.globalMeanLossPct(m), ov.globalMedLossPct(m), ov.globalGeoLossPct(m), ...
            ov.intraGrandMeanLossPct(m), ov.intraGrandMedLossPct(m), ...
            ov.analyteFoldGainMean(m), ov.analyteFoldGainGeo(m));
        L(end+1) = row;
        if m == 1 && isfield(data, "efMaxProxy")
            ep = data.efMaxProxy;
            L(end+1) = sprintf("$%s$ & %s & %d & %.1f\\%% & %.3f & %.1f\\%% & %.1f\\%% & %.1f\\%% & %.1f\\%% (%.1f\\%%) & %.2f$\\times$ (%.2f$\\times$) \\\\", ...
                ep.latex, localZoneLatex(ep.winBasin), ...
                ep.tieCount5Pct, ep.tieExpGlobalLossPct, ep.meanSpearmanRho, ...
                ep.globalMeanLossPct, ep.globalMedLossPct, ep.globalGeoLossPct, ...
                ep.intraGrandMeanLossPct, ep.intraGrandMedLossPct, ...
                ep.analyteFoldGainMean, ep.analyteFoldGainGeo);
        end
        if m == 3
            L(end+1) = "\midrule";
        end
    end
    L(end+1) = "\bottomrule";
    L(end+1) = "\end{tabularx}";
    L(end+1) = "\endgroup";
    tex = strjoin(L, newline) + newline;
end

%% ========================================================================
function md = localBuildIntraZoneMarkdown(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ = numel(zones);

    % Key proxy -> target pairs (indices into metrics 1..12)
    % 1:Abs_laser, 2:EE_V_laser, 3:EE_V_broad, 9:EE_V_CH4, 11:EE_V_NH3, 12:EE_V_H2O
    pairs = [ ...
        1, 3;   % Abs^L -> EE_V^broad
        2, 3;   % EE_V^L -> EE_V^broad
        1, 9;   % Abs^L -> EE_V^CH4
        2, 9;   % EE_V^L -> EE_V^CH4
        3, 9;   % EE_V^broad -> EE_V^CH4
        2, 11;  % EE_V^L -> EE_V^NH3
        3, 11;  % EE_V^broad -> EE_V^NH3
        2, 12;  % EE_V^L -> EE_V^H2O
        3, 12   % EE_V^broad -> EE_V^H2O
    ];

    lines = strings(0, 1);
    lines(end+1) = "# Intra-Zone Cross-Metric Regret Summary (All 11 Modal Zones)";
    lines(end+1) = "";
    lines(end+1) = sprintf("Evaluated inside each modal zone $z$ using the stored `db.Optima` coordinates (computed `%s`). Each entry reports relative change $\\Delta = (M_k(\\mathbf{g}_{z,m}^*) - M_k(\\mathbf{g}_{z,k}^*)) / M_k(\\mathbf{g}_{z,k}^*)$.", data.timestamp);
    lines(end+1) = "";

    hdr = "| Zone |";
    sep = "| :---: |";
    for p = 1:size(pairs, 1)
        m = pairs(p, 1); k = pairs(p, 2);
        hdr = hdr + " " + metrics(m).md + " $\to$ " + metrics(k).md + " |";
        sep = sep + " :---: |";
    end
    hdr = hdr + " Worst Proxy $\to$ Target Loss |";
    sep = sep + " :--- |";
    lines(end+1) = hdr;
    lines(end+1) = sep;

    for z = 1:nZ
        rowStr = "| **" + localZoneMd(zones(z)) + "** |";
        for p = 1:size(pairs, 1)
            m = pairs(p, 1); k = pairs(p, 2);
            reg = data.intraRegPct(z, m, k);
            rowStr = rowStr + " " + localFmtRegPct(reg) + " |";
        end
        subMat = squeeze(data.intraRegPct(z, :, :));
        [minReg, lin] = min(subMat(:));
        [wm, wk] = ind2sub(size(subMat), lin);
        rowStr = rowStr + sprintf(" %s (%s $\\to$ %s) |", localFmtRegPct(minReg), metrics(wm).md, metrics(wk).md);
        lines(end+1) = rowStr;
    end

    md = strjoin(lines, newline) + newline;
end

%% ========================================================================
function md = localBuildMasterCatalogMarkdown(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ = numel(zones);
    nM = numel(metrics);

    lines = strings(0, 1);
    lines(end+1) = "# Master 132-Optimum Catalog (11 Modal Zones $\times$ 12 Objectives)";
    lines(end+1) = "";
    lines(end+1) = "| Zone | Objective | $P^*$ (nm) | $D^*$ (nm) | $D^*/P^*$ | Value | Inter-Zone Rank | Inter-Zone Regret | $\log_{10}(V/V_{\max})$ | Resonance Tuning |";
    lines(end+1) = "| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |";
    for m = 1:nM
        for z = 1:nZ
            mLbl = data.mech.labels(z, m);
            if strlength(mLbl) == 0, mLbl = "-"; end
            lines(end+1) = sprintf("| **%s** | %s | %.2f | %.2f | %.3f | %s | #%d | %s | %.3f | %s |", ...
                localZoneMd(zones(z)), metrics(m).md, data.selfP(z, m), data.selfD(z, m), ...
                data.selfD(z, m)/data.selfP(z, m), localFmtValExact(data.selfMat(z, m), metrics(m).field), ...
                data.selfRank(z, m), localFmtRegPct(data.selfRegPct(z, m)), data.selfLogRel(z, m), mLbl);
        end
    end

    md = strjoin(lines, newline) + newline;
end

%% ========================================================================
function tex = localBuildSelfOptimaLatex(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ = numel(zones);
    nM = numel(metrics);

    L = strings(0, 1);
    L(end+1) = "% Auto-generated by generate_optima_tables.m (Twin of Main Text Figure 6a)";
    L(end+1) = "\begingroup";
    L(end+1) = "\setlength{\tabcolsep}{1.2pt}";
    L(end+1) = "\renewcommand{\arraystretch}{1.12}";
    L(end+1) = "\rowcolors{3}{astTableRow}{astTableBand}";
    L(end+1) = "\begin{tabularx}{\textwidth}{l" + string(repmat('C', 1, nM)) + "}";
    L(end+1) = "\toprule";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = " & \multicolumn{2}{c}{\thdr{Single-$\lambda_L$}} & \multicolumn{1}{c}{\thdr{Broadband}} & \multicolumn{9}{c}{\thdr{Analyte-Weighted Volumetric $\mathrm{EE}_V^{\text{analyte}}$ ($\Delta\widetilde{\nu}_0 = 774\text{--}3657\,\text{cm}^{-1}$)}} \\";
    L(end+1) = "\rowcolor{astTableHead}";

    hdr = "\thdr{Basin}";
    for m = 1:nM
        if m >= 4
            hdr = hdr + " & \thdr{$" + localShortGasLatex(metrics(m).latex) + "$}";
        else
            hdr = hdr + " & \thdr{$" + metrics(m).latex + "$}";
        end
    end
    L(end+1) = hdr + " \\";
    L(end+1) = "\midrule";

    for z = 1:nZ
        row = localZoneLatex(zones(z));
        for m = 1:nM
            vStr = localFmtValCompactLatex(data.selfMat(z, m), metrics(m).field);
            rnk  = data.selfRank(z, m);
            reg  = data.selfRegPct(z, m);
            rStr = localFmtRegLatex(reg);
            supStr = "";
            if m >= 1
                isL = data.mech.isLaserLocked(z, m);
                isR = data.mech.isRamanLocked(z, m);
                if isL && isR
                    supStr = "\textsuperscript{LR}";
                elseif isR
                    supStr = "\textsuperscript{R}";
                elseif isL
                    supStr = "\textsuperscript{L}";
                end
            end
            if rnk == 1
                cell = sprintf("\\tstack{\\textbf{%s}%s}{\\astTableSub{\\textbf{\\#%d}}}", vStr, supStr, rnk);
            else
                cell = sprintf("\\tstack{%s%s}{\\astTableSub{\\#%d, %s}}", vStr, supStr, rnk, rStr);
            end
            row = row + " & " + cell;
        end
        L(end+1) = row + " \\";
    end

    L(end+1) = "\bottomrule";
    L(end+1) = "\end{tabularx}";
    L(end+1) = "\endgroup";
    tex = strjoin(L, newline) + newline;
end

%% ========================================================================
function tex = localBuildGlobalCrossRegretLatex(data)
    metrics = data.metrics;
    ov      = data.overall;
    nM = numel(metrics);
    nProxy = 3;

    L = strings(0, 1);
    L(end+1) = "% Auto-generated by generate_optima_tables.m (Twin of Main Text Figure 6b: 4 general proxies)";
    L(end+1) = "\begingroup";
    L(end+1) = "\setlength{\tabcolsep}{1.2pt}";
    L(end+1) = "\renewcommand{\arraystretch}{1.12}";
    L(end+1) = "\rowcolors{3}{astTableRow}{astTableBand}";
    L(end+1) = "\begin{tabularx}{\textwidth}{l" + string(repmat('C', 1, nM)) + "C}";
    L(end+1) = "\toprule";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = " & \multicolumn{2}{c}{\thdr{Single-$\lambda_L$}} & \multicolumn{1}{c}{\thdr{Broadband}} & \multicolumn{9}{c}{\thdr{Analyte-Weighted Volumetric $\mathrm{EE}_V^{\text{analyte}}$ ($\Delta\widetilde{\nu}_0 = 774\text{--}3657\,\text{cm}^{-1}$)}} & \thdr{Summary} \\";
    L(end+1) = "\rowcolor{astTableHead}";

    hdr = "\thdr{\tstackl{Proxy $m$}{[Basin]}}";
    for k = 1:nM
        if k >= 4
            hdr = hdr + " & \thdr{$" + localShortGasLatex(metrics(k).latex) + "$}";
        else
            hdr = hdr + " & \thdr{$" + metrics(k).latex + "$}";
        end
    end
    hdr = hdr + " & \thdr{\tstack{9-Gas}{Avg (Geo)}}";
    L(end+1) = hdr + " \\";
    L(end+1) = "\midrule";

    for m = 1:nProxy
        row = "\tstackl{$" + metrics(m).latex + "$}{\astTableSub{[" + localZoneLatex(data.globalWinZ(m)) + "]}}";
        for k = 1:nM
            vStr = localFmtValCompactLatex(data.crossMat(m, k), metrics(k).field);
            reg  = data.crossRegPct(m, k);
            rStr = localFmtRegLatex(reg);
            if m == k
                cell = sprintf("\\tstack{\\textbf{%s}}{\\astTableSub{\\textbf{0\\%%}}}", vStr);
            else
                cell = sprintf("\\tstack{%s}{\\astTableSub{%s}}", vStr, rStr);
            end
            row = row + " & " + cell;
        end
        row = row + sprintf(" & \\tstack{$-%.0f\\%%$}{\\astTableSub{G: $-%.0f\\%%$}}", ov.globalMeanLossPct(m), ov.globalGeoLossPct(m));
        L(end+1) = row + " \\";
        if m == 1 && isfield(data, "efMaxProxy")
            ep = data.efMaxProxy;
            efRow = "\tstackl{$" + ep.latex + "$}{\astTableSub{[" + localZoneLatex(ep.winBasin) + "]}}";
            for k = 1:nM
                vStr = localFmtValCompactLatex(ep.crossMat(k), metrics(k).field);
                reg  = ep.crossRegPct(k);
                rStr = localFmtRegLatex(reg);
                efRow = efRow + " & " + sprintf("\\tstack{%s}{\\astTableSub{%s}}", vStr, rStr);
            end
            efRow = efRow + sprintf(" & \\tstack{$-%.0f\\%%$}{\\astTableSub{G: $-%.0f\\%%$}}", ep.globalMeanLossPct, ep.globalGeoLossPct);
            L(end+1) = efRow + " \\";
        end
    end

    L(end+1) = "\bottomrule";
    L(end+1) = "\end{tabularx}";
    L(end+1) = "\endgroup";
    tex = strjoin(L, newline) + newline;
end

%% ========================================================================
function tex = localBuildIntraZoneSummaryLatex(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ = numel(zones);

    pairs = [1, 3; 2, 3; 1, 9; 2, 9; 3, 9; 2, 11; 3, 11; 2, 12; 3, 12];

    L = strings(0, 1);
    L(end+1) = "% Auto-generated by generate_optima_tables.m";
    L(end+1) = "% Intra-basin cross-metric regret across all 11 modal basins.";
    L(end+1) = "\begingroup";
    L(end+1) = "\setlength{\tabcolsep}{2.5pt}";
    L(end+1) = "\renewcommand{\arraystretch}{1.12}";
    L(end+1) = "\rowcolors{3}{astTableRow}{astTableBand}";
    L(end+1) = "\begin{tabularx}{\textwidth}{l" + string(repmat('C', 1, size(pairs, 1))) + "l}";
    L(end+1) = "\toprule";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = " & \multicolumn{2}{c}{\thdr{Target: $\mathrm{EE}_V^{\text{broad}}$}} & \multicolumn{3}{c}{\thdr{Target: $\mathrm{EE}_V^{\ce{CH4}}$}} & \multicolumn{2}{c}{\thdr{Target: $\mathrm{EE}_V^{\ce{NH3}}$}} & \multicolumn{2}{c}{\thdr{Target: $\mathrm{EE}_V^{\ce{H2O}}$}} & \thdr{Worst} \\";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = "\thdr{Basin} & \thdr{$\mathrm{Abs}^L$} & \thdr{$\mathrm{EE}_V^L$} & \thdr{$\mathrm{Abs}^L$} & \thdr{$\mathrm{EE}_V^L$} & \thdr{$\mathrm{EE}_V^{\text{broad}}$} & \thdr{$\mathrm{EE}_V^L$} & \thdr{$\mathrm{EE}_V^{\text{broad}}$} & \thdr{$\mathrm{EE}_V^L$} & \thdr{$\mathrm{EE}_V^{\text{broad}}$} & \thdr{Intra-Basin Loss} \\";
    L(end+1) = "\midrule";

    for z = 1:nZ
        row = localZoneLatex(zones(z));
        for p = 1:size(pairs, 1)
            m = pairs(p, 1); k = pairs(p, 2);
            row = row + " & " + localFmtRegLatex(data.intraRegPct(z, m, k));
        end
        subMat = squeeze(data.intraRegPct(z, :, :));
        [minReg, lin] = min(subMat(:));
        [wm, wk] = ind2sub(size(subMat), lin);
        row = row + sprintf(" & %s ($%s \\to %s$)", localFmtRegLatex(minReg), metrics(wm).latex, metrics(wk).latex);
        L(end+1) = row + " \\";
    end

    L(end+1) = "\bottomrule";
    L(end+1) = "\end{tabularx}";
    L(end+1) = "\endgroup";
    tex = strjoin(L, newline) + newline;
end

%% ========================================================================
function tex = localBuildGeometriesMatrixLatex(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ = numel(zones);
    nM = numel(metrics);
    lamL = 785.0;

    L = strings(0, 1);
    L(end+1) = "% Auto-generated by generate_optima_tables.m";
    L(end+1) = "% Optimal dimensionless (P_tilde_L* / phi*) coordinates across all 11 basins x 12 metrics (132 optima).";
    L(end+1) = "\begingroup";
    L(end+1) = "\setlength{\tabcolsep}{1.8pt}";
    L(end+1) = "\renewcommand{\arraystretch}{1.12}";
    L(end+1) = "\rowcolors{3}{astTableRow}{astTableBand}";
    L(end+1) = "\begin{tabularx}{\textwidth}{l" + string(repmat('C', 1, nM)) + "}";
    L(end+1) = "\toprule";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = " & \multicolumn{2}{c}{\thdr{Single-$\lambda_L$}} & \multicolumn{1}{c}{\thdr{Broadband}} & \multicolumn{9}{c}{\thdr{Analyte-Weighted Volumetric $\mathrm{EE}_V^{\text{analyte}}$ ($\Delta\widetilde{\nu}_0 = 774\text{--}3657\,\text{cm}^{-1}$)}} \\";
    L(end+1) = "\rowcolor{astTableHead}";

    hdr = "\thdr{\tstackl{Basin}{($\tilde{P}_L^{\text{*}}/\phi^{\text{*}}$)}}";
    for m = 1:nM
        if m >= 4
            hdr = hdr + " & \thdr{$" + localShortGasLatex(metrics(m).latex) + "$}";
        else
            hdr = hdr + " & \thdr{$" + metrics(m).latex + "$}";
        end
    end
    L(end+1) = hdr + " \\";
    L(end+1) = "\midrule";

    for z = 1:nZ
        row = localZoneLatex(zones(z));
        for m = 1:nM
            pL_val  = data.selfP(z, m) / lamL;
            phi_val = data.selfD(z, m) / data.selfP(z, m);
            if data.selfRank(z, m) == 1
                cell = sprintf("\\tstack{\\textbf{%.3f}}{\\textbf{%.3f}}", pL_val, phi_val);
            else
                cell = sprintf("\\tstack{%.3f}{%.3f}", pL_val, phi_val);
            end
            row = row + " & " + cell;
        end
        L(end+1) = row + " \\";
    end

    L(end+1) = "\bottomrule";
    L(end+1) = "\end{tabularx}";
    L(end+1) = "\endgroup";
    tex = strjoin(L, newline) + newline;
end

%% ========================================================================
function tex = localBuildMasterLongtableLatex(data)
    zones   = data.zones;
    metrics = data.metrics;
    nZ = numel(zones);
    nM = numel(metrics);
    lamL = 785.0;

    L = strings(0, 1);
    L(end+1) = "% Auto-generated by generate_optima_tables.m (Requires longtable + booktabs in si.tex)";
    L(end+1) = "\begingroup";
    L(end+1) = "\setlength{\LTleft}{0pt}";
    L(end+1) = "\setlength{\LTright}{0pt}";
    L(end+1) = "\setlength{\tabcolsep}{3.0pt}";
    L(end+1) = "\renewcommand{\arraystretch}{0.95}";
    L(end+1) = "\rowcolors{2}{astTableRow}{astTableBand}";
    L(end+1) = "\begin{longtable}{>{\raggedright\arraybackslash}p{\dimexpr 0.11\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.07\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.075\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.075\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.09\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.09\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.095\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.065\textwidth-2\tabcolsep\relax}>{\centering\arraybackslash}p{\dimexpr 0.07\textwidth-2\tabcolsep\relax}>{\raggedright\arraybackslash}p{\dimexpr 0.26\textwidth-2\tabcolsep\relax}}";
    L(end+1) = "\caption{Complete 132-optimum catalog across 11 modal basins and 12 optimization objectives reporting both dimensionless laser-scaled coordinates $(\tilde{P}_L^*, \phi^*)$ and physical dimensions $(P^*, D^*)$ (Tune: L = laser-tuned, R = Raman-tuned, L+R = dual-tuned).}\label{tab:optima-master-132}\\";
    L(end+1) = "\toprule";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = "\thdr{Objective} & \thdr{Basin} & \thdr{$\tilde{P}_L^{\text{*}}$} & \thdr{$\phi^{\text{*}}$} & \thdr{$P^{\text{*}}$ (nm)} & \thdr{$D^{\text{*}}$ (nm)} & \thdr{Value} & \thdr{Rank} & \thdr{Loss} & \thdr{Tune} \\";
    L(end+1) = "\midrule";
    L(end+1) = "\endfirsthead";
    L(end+1) = "\caption[]{\textit{(continued from previous page)}}\\";
    L(end+1) = "\toprule";
    L(end+1) = "\rowcolor{astTableHead}";
    L(end+1) = "\thdr{Objective} & \thdr{Basin} & \thdr{$\tilde{P}_L^{\text{*}}$} & \thdr{$\phi^{\text{*}}$} & \thdr{$P^{\text{*}}$ (nm)} & \thdr{$D^{\text{*}}$ (nm)} & \thdr{Value} & \thdr{Rank} & \thdr{Loss} & \thdr{Tune} \\";
    L(end+1) = "\midrule";
    L(end+1) = "\endhead";
    L(end+1) = "\midrule";
    L(end+1) = "\multicolumn{10}{r}{\textit{Continued on next page}}\\";
    L(end+1) = "\bottomrule";
    L(end+1) = "\endfoot";
    L(end+1) = "\bottomrule";
    L(end+1) = "\endlastfoot";

    for m = 1:nM
        for z = 1:nZ
            vStr = localFmtValExactLatex(data.selfMat(z, m), metrics(m).field);
            rnk  = data.selfRank(z, m);
            rStr = localFmtRegLatex(data.selfRegPct(z, m));
            mLbl = data.mech.labels(z, m);
            if strlength(mLbl) == 0 || mLbl == "-", mLbl = "---"; end
            pNm  = data.selfP(z, m);
            dNm  = data.selfD(z, m);
            line = sprintf("$%s$ & %s & %.3f & %.3f & %.1f & %.1f & %s & \\#%d & %s & %s \\\\", ...
                metrics(m).latex, localZoneLatex(zones(z)), ...
                pNm/lamL, dNm/pNm, pNm, dNm, ...
                vStr, rnk, rStr, mLbl);
            L(end+1) = line;
        end
        if m < nM
            L(end+1) = "\midrule";
        end
    end
    L(end+1) = "\end{longtable}";
    L(end+1) = "\endgroup";
    tex = strjoin(L, newline) + newline;
end

%% ========================================================================
function s = localFmtValCompact(val, fieldName)
    if fieldName == "Abs_laser"
        s = sprintf("%.1f%%", val);
    elseif val >= 100
        s = sprintf("%.0f", val);
    else
        s = sprintf("%.1f", val);
    end
end

function s = localFmtValCompactLatex(val, fieldName)
    if fieldName == "Abs_laser"
        s = sprintf("%.1f\\%%", val);
    elseif val >= 100
        s = sprintf("%.0f", val);
    else
        s = sprintf("%.1f", val);
    end
end

function s = localFmtValExact(val, fieldName)
    if fieldName == "Abs_laser"
        s = sprintf("%.2f%%", val);
    elseif val >= 1000
        s = sprintf("%.1f", val);
    else
        s = sprintf("%.2f", val);
    end
end

function s = localFmtValExactLatex(val, fieldName)
    if fieldName == "Abs_laser"
        s = sprintf("%.2f\\%%", val);
    elseif val >= 1000
        s = sprintf("%.1f", val);
    else
        s = sprintf("%.2f", val);
    end
end

function s = localFmtRegPct(reg)
    if abs(reg) < 0.5
        s = "0%";
    elseif reg >= 0.5
        s = sprintf("+%.0f%%", reg);
    else
        s = sprintf("%.0f%%", reg);
    end
end

function s = localFmtRegLatex(reg)
    if abs(reg) < 0.5
        s = "$0\%$";
    elseif reg >= 0.5
        s = sprintf("$+%.0f\\%%$", reg);
    else
        s = sprintf("$%.0f\\%%$", reg);
    end
end

function s = localShortGasLatex(latexStr)
    % Extract \ce{...} from \mathrm{EE}_V^{\ce{SF6}} for compact grouped headers
    tok = regexp(char(latexStr), '(\\ce\{[^}]+\})', 'tokens', 'once');
    if ~isempty(tok)
        s = string(tok{1});
    else
        s = string(latexStr);
    end
end

function s = localZoneMd(tag)
    s = replace(string(tag), "|", "\|");
end

function s = localZoneLatex(tag)
    tagStr = string(tag);
    if endsWith(tagStr, "+")
        core = extractBefore(tagStr, strlength(tagStr));
        s = "$\text{" + core + "}^+$";
    elseif endsWith(tagStr, "-")
        core = extractBefore(tagStr, strlength(tagStr));
        s = "$\text{" + core + "}^-$";
    else
        s = "$\text{" + tagStr + "}$";
    end
end

function localWriteTextFile(filePath, content)
    fid = fopen(filePath, "w", "n", "UTF-8");
    if fid < 0
        error("generate_optima_tables:WriteFailed", "Cannot open %s for writing.", filePath);
    end
    cleaner = onCleanup(@() fclose(fid));
    fwrite(fid, unicode2native(char(content), "UTF-8"), "uint8");
end

function rootDir = findRootFromHere(startDir)
    cur = char(startDir);
    for k = 1:8
        if isfolder(fullfile(cur, "Database")) && isfolder(fullfile(cur, "Deliverables"))
            rootDir = string(cur);
            return;
        end
        parent = fileparts(cur);
        if strcmp(parent, cur)
            break;
        end
        cur = parent;
    end
    error("generate_optima_tables:RootNotFound", "Could not locate workspace root from %s.", startDir);
end
