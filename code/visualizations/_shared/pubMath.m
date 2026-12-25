function out = pubMath(expr, options)
%pubMath Format a mathematical expression in Fira Math inside a MATLAB TeX string.
%   out = pubMath(expr) wraps expr in {\rm\fontname{Fira Math}...} for regular
%   contexts (legends, ticks, plain body notes) matching Fira Sans Regular, and
%   translates common TeX symbol macros (\Delta, \nu, \lambda, \pm, \times,
%   etc.) to native Unicode glyphs so MATLAB never substitutes Computer Modern
%   or Times New Roman serif fonts.
%
%   out = pubMath(expr, Weight="bold") uses {\rm\fontname{Fira Math SemiBold}...}
%   to match bold Fira Sans subplot titles (8 pt bold) and super titles (9 pt bold)
%   in both vector PDFs and 300 DPI Qt PNGs.

    arguments
        expr (1,1) string
        options.Weight (1,1) string {mustBeMember(options.Weight, ["regular", "bold"])} = "regular"
    end

    clean = pubSanitizeTeX(expr);
    if options.Weight == "bold"
        % Use \rm with the weight-specific family name so MATLAB's PDF exporter
        % embeds FiraMath-SemiBold cleanly without synthetic-bold double-striking.
        out = "{\rm\fontname{Fira Math SemiBold}" + clean + "}";
    else
        out = "{\rm\fontname{Fira Math}" + clean + "}";
    end
end

function s = pubSanitizeTeX(s)
%pubSanitizeTeX Replace TeX macros that trigger Computer Modern fallback with native Unicode.
    replacements = [ ...
        "\Delta",      string(char(916)); ...   % Δ
        "\nu",         string(char(957)); ...   % ν
        "\lambda",     string(char(955)); ...   % λ
        "\alpha",      string(char(945)); ...   % α
        "\beta",       string(char(946)); ...   % β
        "\gamma",      string(char(947)); ...   % γ
        "\Gamma",      string(char(915)); ...   % Γ
        "\mu",         string(char(956)); ...   % μ
        "\pi",         string(char(960)); ...   % π
        "\rho",        string(char(961)); ...   % ρ
        "\kappa",      string(char(954)); ...   % κ
        "\omega",      string(char(969)); ...   % ω
        "\Omega",      string(char(937)); ...   % Ω
        "\pm",         string(char(177)); ...   % ±
        "\times",      string(char(215)); ...   % ×
        "\rightarrow", string(char(8594)); ...  % →
        "\leq",        string(char(8804)); ...  % ≤
        "\le",         string(char(8804)); ...  % ≤
        "\geq",        string(char(8805)); ...  % ≥
        "\ge",         string(char(8805))  ...  % ≥
    ];

    for i = 1:size(replacements, 1)
        macro = replacements(i, 1);
        uni   = replacements(i, 2);
        % Replace macro only at word boundary so \lambda doesn't clip longer tokens
        s = regexprep(s, regexptranslate("escape", macro) + "(?![A-Za-z])", uni);
    end
end
