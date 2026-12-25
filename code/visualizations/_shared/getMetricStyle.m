function specs = getMetricStyle(metricName)
%getMetricStyle Return canonical 8-metric visual encoding (Color x Marker x LineStyle).
%   specs = getMetricStyle() returns an 8-element struct array defining the
%   project-wide visual grammar for all 8 benchmark/design metrics:
%     - Hue (Uniform 60% OKHSL Lightness across Series A-D for equal visual weight):
%         D60 (Gold)   -> Abs^L
%         C60 (Teal)   -> EF_max^L
%         B60 (Purple) -> EE_V^* (Volumetric Enhancement Efficacy family)
%         A60 (Blue)   -> EE_S^* (Surface Enhancement Efficacy family)
%     - Marker & Line Style (Spectral Evaluation Regime):
%         Laser / Proxy (^, 1.0 pt solid)                     -> Abs^L, EF_max^L, EE_V^L, EE_S^L
%         Broadband     (o, 2.0 pt solid)                     -> EE_V^broad, EE_S^broad
%         Analyte       (s, 2.0 pt A40/B40 + 1.0 pt A80/B80)  -> EE_V^analyte, EE_S^analyte
%
    %   Each spec provides:
    %     texLabel      - Fira Sans regular expression for regular 8 pt legends/labels
    %     texLabelBold  - Fira Sans bold expression for bold 8-9 pt titles/headers
    %     latexLabel    - Canonical LaTeX formula string

    arguments
        metricName (1,1) string = ""
    end

    pal = getAssteroidPalette();

    specs = [ ...
        struct("field", "Abs_laser",     "family", "Abs",   "regime", "laser",   "color", pal.D.D60, "outerColor", pal.D.D60, "innerColor", [],        "anchor", "D60", "marker", "^", "lineStyle", "-", "lineWidth", 1.0, "innerWidth", 0.0, "isTwoTone", false, "rawExpr", "Abs^{\itL}",          "texLabel", "{}Abs^{\itL}",          "texLabelBold", "{\bfAbs}^{\bf\itL}",          "latexLabel", "\mathrm{Abs}^L"), ...
        struct("field", "EF_max_laser",  "family", "EFmax", "regime", "laser",   "color", pal.C.C60, "outerColor", pal.C.C60, "innerColor", [],        "anchor", "C60", "marker", "^", "lineStyle", "-", "lineWidth", 1.0, "innerWidth", 0.0, "isTwoTone", false, "rawExpr", "EF_{max}^{\itL}",     "texLabel", "{}EF_{max}^{\itL}",     "texLabelBold", "{\bfEF}_{\bfmax}^{\bf\itL}",   "latexLabel", "\mathrm{EF}_{\max}^L"), ...
        struct("field", "EE_V_laser",    "family", "EE_V",  "regime", "laser",   "color", pal.B.B60, "outerColor", pal.B.B60, "innerColor", [],        "anchor", "B60", "marker", "^", "lineStyle", "-", "lineWidth", 1.0, "innerWidth", 0.0, "isTwoTone", false, "rawExpr", "EE_{\itV}^{\itL}",    "texLabel", "{}EE_{\itV}^{\itL}",    "texLabelBold", "{\bfEE}_{\bf\itV}^{\bf\itL}",  "latexLabel", "\mathrm{EE}_V^L"), ...
        struct("field", "EE_S_laser",    "family", "EE_S",  "regime", "laser",   "color", pal.A.A60, "outerColor", pal.A.A60, "innerColor", [],        "anchor", "A60", "marker", "^", "lineStyle", "-", "lineWidth", 1.0, "innerWidth", 0.0, "isTwoTone", false, "rawExpr", "EE_{\itS}^{\itL}",    "texLabel", "{}EE_{\itS}^{\itL}",    "texLabelBold", "{\bfEE}_{\bf\itS}^{\bf\itL}",  "latexLabel", "\mathrm{EE}_S^L"), ...
        struct("field", "EE_V_broad",    "family", "EE_V",  "regime", "broad",   "color", pal.B.B60, "outerColor", pal.B.B60, "innerColor", [],        "anchor", "B60", "marker", "o", "lineStyle", "-", "lineWidth", 2.0, "innerWidth", 0.0, "isTwoTone", false, "rawExpr", "EE_{\itV}^{broad}",   "texLabel", "{}EE_{\itV}^{broad}",   "texLabelBold", "{\bfEE}_{\bf\itV}^{\bfbroad}", "latexLabel", "\mathrm{EE}_V^{\text{broad}}"), ...
        struct("field", "EE_S_broad",    "family", "EE_S",  "regime", "broad",   "color", pal.A.A60, "outerColor", pal.A.A60, "innerColor", [],        "anchor", "A60", "marker", "o", "lineStyle", "-", "lineWidth", 2.0, "innerWidth", 0.0, "isTwoTone", false, "rawExpr", "EE_{\itS}^{broad}",   "texLabel", "{}EE_{\itS}^{broad}",   "texLabelBold", "{\bfEE}_{\bf\itS}^{\bfbroad}", "latexLabel", "\mathrm{EE}_S^{\text{broad}}"), ...
        struct("field", "EE_V_analyte",  "family", "EE_V",  "regime", "analyte", "color", pal.B.B60, "outerColor", pal.B.B40, "innerColor", pal.B.B80, "anchor", "B60", "marker", "s", "lineStyle", "-", "lineWidth", 2.0, "innerWidth", 1.0, "isTwoTone", true,  "rawExpr", "EE_{\itV}^{analyte}", "texLabel", "{}EE_{\itV}^{analyte}", "texLabelBold", "{\bfEE}_{\bf\itV}^{\bfanalyte}","latexLabel", "\mathrm{EE}_V^{\text{analyte}}"), ...
        struct("field", "EE_S_analyte",  "family", "EE_S",  "regime", "analyte", "color", pal.A.A60, "outerColor", pal.A.A40, "innerColor", pal.A.A80, "anchor", "A60", "marker", "s", "lineStyle", "-", "lineWidth", 2.0, "innerWidth", 1.0, "isTwoTone", true,  "rawExpr", "EE_{\itS}^{analyte}", "texLabel", "{}EE_{\itS}^{analyte}", "texLabelBold", "{\bfEE}_{\bf\itS}^{\bfanalyte}","latexLabel", "\mathrm{EE}_S^{\text{analyte}}") ...
    ];

    if strlength(metricName) > 0
        idx = find(string({specs.field}) == metricName, 1);
        if isempty(idx)
            error("getMetricStyle:UnknownMetric", "Unknown metric '%s'.", metricName);
        end
        specs = specs(idx);
    end
end
