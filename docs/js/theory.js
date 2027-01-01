/**
 * Interactive Formulas & Formal Theory Atlas for REE-AuNPoM-Hex (theory.html).
 * Strict adherence to NOTATION.md (EF pointwise, EE integrated, dual-frame symbols).
 */

const MODULES = [
  {
    id: "grammar",
    short: "1. Positional Grammar",
    previewEq: "$$\\mathrm{Symbol}_{\\text{spatial domain}}^{\\text{spectral regime}}$$",
    title: "Positional Subscript / Superscript Grammar & EF vs. EE Boundary",
    lean: "NOTATION.md SSoT",
    studioLink: { label: "Explore Fig. 1 Unit Cell", href: "studio.html#entry=fig-1" },
    html: `
      <div class="eq-box">$$\\mathrm{Symbol}_{\\text{spatial domain}}^{\\text{spectral regime}}$$</div>
      <p class="theory-prose">Every electromagnetic and Raman metric obeys a strict two-slot grammar separating <em>where</em> the field is sampled (subscript) from <em>which frequencies</em> are evaluated (superscript). Pointwise local quantities use <strong>Enhancement Factor</strong> ($\\mathrm{EF}$); unit-cell spatially integrated quantities onward strictly use <strong>Raman Enhancement Efficacy</strong> ($\\mathrm{EE}$).</p>
      <div class="grammar-grid">
        <div class="grammar-col">
          <h3>Subscript &mdash; Spatial Domain</h3>
          <ul>
            <li>$\\max$: single-point hotspot peak over $\\Omega_{\\text{acc}}$</li>
            <li>$S$: 2D analyte-accessible metallic surface $A_{\\text{acc}}$ ($\\Omega_S$)</li>
            <li>$V$: 3D analyte-accessible open superstrate/gap volume $V_{\\text{acc}}$ ($\\Omega_V$)</li>
            <li>$\\mathcal{D} \\in \\{S, V\\}$: generic dimensionality placeholder</li>
            <li>$\\rho$: arbitrary 3D equilibrium analyte / confocal profile $\\rho(\\mathbf{r})$</li>
            <li>$\\mathcal{W}$: general spatial&ndash;statistical weight $\\mathcal{W}_{\\text{spat}}$ (specializes here to $\\rho(\\mathbf{r})/\\rho_0$)</li>
          </ul>
        </div>
        <div class="grammar-col">
          <h3>Superscript &mdash; Spectral Regime</h3>
          <ul>
            <li>$L$: monochromatic zero-Stokes evaluation at $\\lambda_L = 785\\,\\mathrm{nm}$ ($\\Delta\\widetilde{\\nu} = 0$)</li>
            <li>$\\Delta\\widetilde{\\nu}_0$: targeted single Raman vibrational band</li>
            <li>$\\text{broad}$: uniform average across $[100, 4200]\\,\\mathrm{cm}^{-1}$</li>
            <li>$\\text{analyte}$: spontaneous Raman cross-section weighting ($\\mathrm{SF_6} \\dots \\mathrm{H_2O}$)</li>
            <li>$\\mathcal{W}$: general unit-area-normalized spectral weight $\\mathcal{W}_{\\text{spec}}(\\Delta\\widetilde{\\nu})$</li>
          </ul>
        </div>
      </div>
    `,
    symbols: [
      { sym: "EF", name: "Local Enhancement Factor", units: "dimensionless", matlab: "EF_max / local EF", lean: "pointwiseEF", role: "Strictly pointwise quantity before unit-cell spatial integration." },
      { sym: "EE", name: "Raman Enhancement Efficacy", units: "dimensionless", matlab: "EE_V, EE_S", lean: "spectralEEVolume / Surface", role: "Unit-cell integrated metric including geometric loading capacity factor κ_S, κ_V." },
    ],
  },
  {
    id: "reciprocal-ef",
    short: "2. Reciprocal Local EF",
    previewEq: "$$\\mathrm{EF} = \\frac{|\\widetilde{\\mathbf{E}}_L \\cdot \\widetilde{\\mathbf{E}}_R^{\\mathrm{rec}}|^2}{|E_{0,L}|^2|E_{0,R}|^2}$$",
    title: "Lorentz-Reciprocal Two-Frequency Local Enhancement Factor",
    lean: "Reciprocity.lean · PointwiseEF.lean · OrientationAveraging.lean",
    studioLink: { label: "Basin 2|3 Reciprocity Audit", href: "studio.html#entry=series-nearfield-2d&var=nearfield-2d-23-reciprocity" },
    html: `
      <div class="eq-box">$$\\mathrm{EF}(\\mathbf{r}; \\omega_L, \\omega_R) = \\frac{\\left|\\widetilde{\\mathbf{E}}_L(\\mathbf{r}) \\cdot \\widetilde{\\mathbf{E}}_R^{\\mathrm{rec}}(\\mathbf{r})\\right|^2}{|E_{0,L}|^2\\,|E_{0,R}|^2}, \\qquad M(\\mathbf{r}, \\omega) = \\frac{\\|\\widetilde{\\mathbf{E}}(\\mathbf{r}, \\omega)\\|^2}{|E_0|^2}$$</div>
      <div class="eq-box">$$\\mathrm{EF}^L(\\mathbf{r}) \\equiv \\mathrm{EF}(\\mathbf{r}; \\omega_L, \\omega_L) \\le M(\\mathbf{r}, \\omega_L)^2, \\qquad \\mathrm{EF}_{\\max}^L \\equiv E^4_{\\max}(\\omega_L) = \\max_{\\mathbf{r} \\in \\Omega_{\\text{acc}}} M(\\mathbf{r}, \\omega_L)^2$$</div>
      <p class="theory-prose">The core isotropic two-frequency $\\mathrm{EF}$ ($\\rho = 0$ benchmark) preserves the <em>unconjugated</em> Lorentz-reciprocal inner product and relative phase coherence between the pump excitation phasor $\\widetilde{\\mathbf{E}}_L$ and reciprocal Stokes emission phasor $\\widetilde{\\mathbf{E}}_R^{\\mathrm{rec}}$. For freely tumbling molecules with depolarization ratio $\\rho \\in [0, 3/4]$, orientation averaging produces the 3-invariant form $\\langle \\mathrm{EF}(\\mathbf{r}; \\omega_L, \\omega_R)\\rangle_\\Omega$ (Lean&nbsp;4: <code>three_invariant_contraction</code>, <code>depolRatio_bounds</code>).</p>
    `,
    symbols: [
      { sym: "Ẽ_L(r)", name: "Pump Excitation Phasor", units: "V/m", matlab: "E_L", lean: "unconjDot (Reciprocity)", role: "Complex electric field phasor at pump λ_L = 785 nm." },
      { sym: "Ẽ_R^rec(r)", name: "Reciprocal Stokes Phasor", units: "V/m", matlab: "E_R", lean: "unconjDot (Reciprocity)", role: "Reciprocal emission field phasor at Stokes λ_R." },
      { sym: "M(r, ω)", name: "Intensity Enhancement", units: "dimensionless", matlab: "|E|^2/|E0|^2", lean: "localIntensityM", role: "Single-frequency electric-field intensity enhancement." },
      { sym: "EF_max^L", name: "Laser-Line Hotspot Peak", units: "dimensionless", matlab: "EF_max_laser", lean: "pointwiseFourthPower", role: "Conventional 0D single-point proxy evaluated at λ_L." },
    ],
  },
  {
    id: "spatial-kappa",
    short: "3. Spatial Integration & κ",
    previewEq: "$$\\kappa_S = 1 + \\frac{2\\pi}{\\sqrt{3}}\\left(\\frac{D}{P}\\right)^2$$",
    title: "Unit-Cell Spatial Integration, Loading Factors & Non-Factorizability",
    lean: "SpatialContinuum.lean (14 theorems)",
    studioLink: { label: "Fig. S34 Non-Factorizability Audit", href: "studio.html#entry=series-numerical&var=pointwise-nonfactorizability-audit" },
    html: `
      <div class="eq-box">$$A_{\\text{cell}} = \\frac{\\sqrt{3}}{2} P^2, \\qquad V_{\\text{cell}} = h_{\\text{sup}}\\, A_{\\text{cell}} \\quad (h_{\\text{sup}} = 3000\\,\\mathrm{nm})$$</div>
      <div class="eq-box">$$\\kappa_V = \\frac{V_{\\text{acc}}}{V_{\\text{cell}}} = 1 - \\frac{\\pi D^3}{3\\sqrt{3}\\, h_{\\text{sup}} P^2}, \\qquad \\kappa_S = \\frac{A_{\\text{acc}}}{A_{\\text{cell}}} = 1 + \\frac{2\\pi}{\\sqrt{3}}\\left(\\frac{D}{P}\\right)^2$$</div>
      <div class="eq-box">$$\\langle \\mathrm{EF}(\\mathbf{r}; \\omega_L, \\omega_R) \\rangle_{\\mathcal{D}} \\;\\neq\\; \\langle M(\\mathbf{r}, \\omega_L) \\rangle_{\\mathcal{D}} \\langle M(\\mathbf{r}, \\omega_R) \\rangle_{\\mathcal{D}}$$</div>
      <p class="theory-prose">The geometric loading factors $\\kappa_V$ and $\\kappa_S$ account for how much analyte-accessible volume or metallic surface area fits inside one hexagonal unit cell. Across $3{,}854$ adaptive 3D FEM solves, exact pointwise integration diverges strongly from the factored product of separate spatial averages (median non-factorizability ratio $\\eta_{\\text{NF},V} = 9.84\\times$, $\\eta_{\\text{NF},S} = 13.05\\times$). Lean&nbsp;4 proves both disjoint-hotspot sub-unity deficits and co-localized hotspot amplification (<code>spatial_avg_ef_ne_prod_avg_M_disjoint</code>, <code>spatial_avg_ef_gt_prod_avg_M_hotspot</code>).</p>
    `,
    symbols: [
      { sym: "κ_V", name: "Volumetric Loading Factor", units: "dimensionless", matlab: "kappa_V (corr_calc.m)", lean: "kappaVolume", role: "Fraction of reference slab volume accessible to gas molecules." },
      { sym: "κ_S", name: "Surface Loading Factor", units: "dimensionless", matlab: "kappa_S (corr_calc.m)", lean: "kappaSurface", role: "Ratio of metallic nanoparticle+mirror area to hexagonal footprint." },
      { sym: "P, D", name: "Period & Diameter", units: "nm", matlab: "period, 2*radius", lean: "P, D", role: "Hexagonal lattice pitch P and Au nanosphere diameter D = 2r." },
      { sym: "h_sup", name: "Reference Sensing Height", units: "nm", matlab: "3000", lean: "h_sup", role: "Fixed open-superstrate reference slab height (3000 nm)." },
    ],
  },
  {
    id: "ee-hierarchy",
    short: "4. Spectral & Integrated EE",
    previewEq: "$$\\mathrm{EE}_{\\mathcal{D}}^{\\mathcal{W}} = \\int \\mathcal{W}_{\\text{spec}}\\,\\mathrm{EE}_{\\mathcal{D}}\\,\\mathrm{d}\\Delta\\widetilde{\\nu}$$",
    title: "Spectral, Broadband & Analyte-Weighted Raman Enhancement Efficacy",
    lean: "GeneralizedEE.lean (10 theorems)",
    studioLink: { label: "All 9 Gas Portraits (S20–S28)", href: "studio.html#entry=series-landscapes&var=metric-landscapes-ee-v-sf6" },
    html: `
      <div class="eq-box">$$\\mathrm{EE}_{\\mathcal{W}}(\\Delta\\widetilde{\\nu}) = \\frac{1}{V_{\\text{ref}}} \\int_{V_{\\text{acc}}} \\mathcal{W}_{\\text{spat}}\\, \\mathrm{EF}(\\mathbf{r}; \\omega_L, \\omega_R)\\,\\mathrm{d}V, \\qquad \\mathrm{EE}_\\rho(\\Delta\\widetilde{\\nu}) \\equiv \\mathrm{EE}_{\\mathcal{W}}(\\Delta\\widetilde{\\nu})\\Big|_{\\mathcal{W}_{\\text{spat}} = \\rho(\\mathbf{r})/\\rho_0}$$</div>
      <div class="eq-box">$$\\mathrm{EE}_{\\mathcal{D}}(\\Delta\\widetilde{\\nu}) = \\kappa_{\\mathcal{D}} \\langle \\mathrm{EF} \\rangle_{\\mathcal{D}} \\;\\; (\\mathcal{D} \\in \\{S, V\\}), \\qquad \\mathrm{EE}_{\\mathcal{D}}^L \\equiv \\mathrm{EE}_{\\mathcal{D}}(0) = \\kappa_{\\mathcal{D}} \\langle \\mathrm{EF}^L(\\mathbf{r}) \\rangle_{\\mathcal{D}}$$</div>
      <div class="eq-box">$$\\mathrm{EE}_{\\mathcal{D}}^{\\mathcal{W}} = \\int_{\\Delta\\widetilde{\\nu}_1}^{\\Delta\\widetilde{\\nu}_2} \\mathcal{W}_{\\text{spec}}(\\Delta\\widetilde{\\nu})\\, \\mathrm{EE}_{\\mathcal{D}}(\\Delta\\widetilde{\\nu})\\,\\mathrm{d}\\Delta\\widetilde{\\nu}, \\qquad \\mathrm{EE}_{\\mathcal{D}}^{\\text{broad}} = \\frac{1}{\\Delta\\widetilde{\\nu}_2 - \\Delta\\widetilde{\\nu}_1} \\int_{\\Delta\\widetilde{\\nu}_1}^{\\Delta\\widetilde{\\nu}_2} \\mathrm{EE}_{\\mathcal{D}}(\\Delta\\widetilde{\\nu})\\,\\mathrm{d}\\Delta\\widetilde{\\nu}$$</div>
      <div class="eq-box">$$\\mathrm{EE}_{\\mathcal{D}}^{\\text{analyte}} = \\frac{\\int_{\\Delta\\widetilde{\\nu}_1}^{\\Delta\\widetilde{\\nu}_2} \\mathrm{EE}_{\\mathcal{D}}(\\Delta\\widetilde{\\nu})\\, I_{\\text{analyte}}(\\Delta\\widetilde{\\nu})\\,\\mathrm{d}\\Delta\\widetilde{\\nu}}{\\int_{\\Delta\\widetilde{\\nu}_1}^{\\Delta\\widetilde{\\nu}_2} I_{\\text{analyte}}(\\Delta\\widetilde{\\nu})\\,\\mathrm{d}\\Delta\\widetilde{\\nu}} = \\frac{\\Phi_{\\text{SERS}}^{\\text{total}}}{\\Phi_{\\text{RS}}^{\\text{total}}}$$</div>
      <p class="theory-prose">$\\mathcal{W}_{\\text{spat}}$ provides a single extensible interface bridging the pure-EM ergodic continuum baseline ($\\mathcal{W}_{\\text{spat}} = \\rho(\\mathbf{r})/\\rho_0$) to equilibrium partitioning, interfacial chemical perturbations ($\\mathrm{EF}_{\\mathrm{CM}}$), and non-ergodic trace-concentration sampling or saturation. Spectrally, $\\mathrm{EE}_{\\mathcal{D}}^L$ serves as the controlled zero-Stokes spatial-averaging ablation bridging pointwise $\\mathrm{EF}_{\\max}^L$ to two-frequency $\\mathrm{EE}_{\\mathcal{D}}^{\\text{broad}}$ ($[100, 4200]\\,\\mathrm{cm}^{-1}$) and spontaneous-Raman-weighted $\\mathrm{EE}_{\\mathcal{D}}^{\\text{analyte}}$ across the 9-gas library ($\\mathrm{SF_6}$ at $774\\,\\mathrm{cm}^{-1}$ through $\\mathrm{H_2O}$ at $3657\\,\\mathrm{cm}^{-1}$).</p>
    `,
    symbols: [
      { sym: "𝒲_spat / 𝒲_spec", name: "Spatial & Spectral Weights", units: "dimensionless / cm", matlab: "rho/rho0; analyteRamanSpectrum", lean: "μ_spat, μ_spec (GeneralizedEE)", role: "Master spatial–statistical sampling weight (eq. 7) and unit-area-normalized spectral weight (eq. 11)." },
      { sym: "EE_V(Δν̃)", name: "Volumetric Spectral EE", units: "dimensionless", matlab: "EE_V", lean: "spectralEEVolume", role: "Continuous two-frequency volumetric Raman Enhancement Efficacy." },
      { sym: "EE_S(Δν̃)", name: "Surface Spectral EE", units: "dimensionless", matlab: "EE_S", lean: "spectralEESurface", role: "Continuous two-frequency surface Raman Enhancement Efficacy." },
      { sym: "EE_S,V^broad", name: "Broadband Integrated EE", units: "dimensionless", matlab: "EE_V_broad / EE_S_broad", lean: "broadbandEE", role: "Uniform spectral average over Δν̃ ∈ [100, 4200] cm⁻¹." },
      { sym: "EE_S,V^analyte", name: "Analyte-Weighted EE", units: "dimensionless", matlab: "EE_V_<KEY>", lean: "analyteWeightedEE", role: "Total SERS-to-RS flux ratio weighted by molecular Raman spectrum." },
    ],
  },
  {
    id: "metrology-bridge",
    short: "5. Metrology Bridge",
    previewEq: "$$\\mathrm{EE}_S = \\kappa_S \\cdot \\mathrm{SSEF}, \\quad \\mathrm{EE}_V = \\mathrm{AEF}$$",
    title: "Exact Experimental SERS Metrology Bridge (SSEF & AEF)",
    lean: "SpatialContinuum.lean · GeneralizedEE.lean",
    studioLink: { label: "Fig. 2 Metrology Distributions", href: "studio.html#entry=fig-2" },
    html: `
      <div class="eq-box">$$\\mathrm{EE}_S(\\Delta\\widetilde{\\nu}) = \\kappa_S \\cdot \\mathrm{SSEF}, \\qquad \\mathrm{EE}_V(\\Delta\\widetilde{\\nu}) = \\mathrm{AEF}\\Big|_{H_{\\text{eff}} = h_{\\text{sup}}}$$</div>
      <p class="theory-prose">Following standard SERS metrology (Le&nbsp;Ru et&nbsp;al. / Bell et&nbsp;al.), $\\mathrm{EE}_S$ directly converts the per-molecule SERS substrate enhancement factor ($\\mathrm{SSEF}$) into per-footprint-area signal output via the surface loading factor $\\kappa_S$, while $\\mathrm{EE}_V$ equals the analytical enhancement factor ($\\mathrm{AEF}$) evaluated inside the fixed open sensing volume height $H_{\\text{eff}} = h_{\\text{sup}} = 3000\\,\\mathrm{nm}$.</p>
    `,
    symbols: [
      { sym: "SSEF", name: "SERS Substrate EF", units: "dimensionless", matlab: "mean(EF_S)", lean: "surfaceAvgEF", role: "Average enhancement factor per surface-adsorbed molecule." },
      { sym: "AEF", name: "Analytical EF", units: "dimensionless", matlab: "EE_V", lean: "spectralEEVolume", role: "Experimentally observable bulk concentration signal ratio at fixed H_eff." },
    ],
  },
  {
    id: "dual-frame",
    short: "6. Dual-Frame Kinematics",
    previewEq: "$$\\tilde{P}_R = \\tilde{P}_L - 10^{-7} P^*\\Delta\\widetilde{\\nu}$$",
    title: "Static Laser Frame vs. Co-Moving Scattering Frame",
    lean: "DualFrameAndAPML.lean (11 theorems)",
    studioLink: { label: "Watch Movie S3 (Dual-Frame)", href: "studio.html#entry=series-movies&var=Movie_S3" },
    html: `
      <div class="eq-box">$$\\phi \\equiv \\frac{D}{P}, \\qquad \\tilde{P}_L \\equiv \\frac{P}{\\lambda_L}, \\qquad \\tilde{P}_R \\equiv \\frac{P}{\\lambda_R}, \\qquad \\tilde{D}_{L,R} \\equiv \\frac{D}{\\lambda_{L,R}}$$</div>
      <div class="eq-box">$$\\mathrm{RA}_{L,R}:\\; \\tilde{P}_{L,R} = \\frac{2}{\\sqrt{3}} \\approx 1.155, \\qquad \\tilde{P}_R = \\tilde{P}_L - 10^{-7} P^*\\,\\Delta\\widetilde{\\nu}$$</div>
      <p class="theory-prose">Every fixed metasurface $(P^*, D^*)$ retains constant Packing Factor $\\phi^* = D^*/P^*$ across both frames and glides strictly horizontally leftward in the Co-Moving Scattering Frame $\\mathcal{F}_R$ as Raman shift $\\Delta\\widetilde{\nu}$ increases (for $P, \\lambda$ in $\\mathrm{nm}$ and $\\Delta\\widetilde{\nu}$ in $\\mathrm{cm}^{-1}$). Single-frequency observables ($\\mathrm{Abs}$, $E^4_{\\max}$) collapse onto nearly stationary ridges in $\\mathcal{F}_R$ ($R^2_{\\text{inv},\\log} = 0.917\\text{--}0.945$), whereas two-frequency $\\mathrm{EE}_V$ and $\\mathrm{EE}_S$ shapeshift in both frames.</p>
    `,
    symbols: [
      { sym: "φ", name: "Packing Factor", units: "dimensionless", matlab: "2*radius./period", lean: "phi", role: "Frame-invariant nanoparticle diameter-to-period ratio (D/P ≤ 0.98)." },
      { sym: "P̃_L", name: "Laser-Scaled Period", units: "dimensionless", matlab: "period/LaserWl", lean: "staticLaserFrame", role: "Horizontal coordinate of Static Laser Frame F_L (λ_L = 785 nm)." },
      { sym: "P̃_R", name: "Scattering-Scaled Period", units: "dimensionless", matlab: "period./lambda", lean: "coMovingScatteringFrame", role: "Horizontal coordinate of Co-Moving Scattering Frame F_R." },
      { sym: "RA_L / RA_R", name: "Rayleigh Anomaly Threshold", units: "dimensionless", matlab: "2/sqrt(3)", lean: "k_sup_at_lam_RA1", role: "First-shell hexagonal grazing diffraction cutoff (≈ 1.155)." },
    ],
  },
  {
    id: "regret-surrogate",
    short: "7. Surrogate & Regret",
    previewEq: "$$\\mathrm{Regret}_{m \\to k} = \\frac{\\mathrm{Val}_k(\\mathbf{x}^*_m) - \\mathrm{Val}_k(\\mathbf{x}^*_k)}{\\mathrm{Val}_k(\\mathbf{x}^*_k)} \\times 100\\%$$",
    title: "Physics-Guided Surrogate Bounds, Regret & Symbol Dictionary",
    lean: "SurrogateAndRegret.lean (9 theorems)",
    studioLink: { label: "Global Proxy Regret Table", href: "tables.html#table=global-cross-metric-regret" },
    html: `
      <div class="eq-box">$$\\mathrm{Regret}_{m \\to k} = \\frac{\\mathrm{Val}_k(\\mathbf{x}^*_m) - \\mathrm{Val}_k(\\mathbf{x}^*_k)}{\\mathrm{Val}_k(\\mathbf{x}^*_k)} \\times 100\\% \\le 0\\%$$</div>
      <p class="theory-prose">The dual-frame neural surrogate (<code>ray_tensor</code>) enforces exact passivity bounds on absorptance and positivity bounds on $\\mathrm{EE}$ while reducing cleanly at zero Stokes shift ($\\Delta\\widetilde{\\nu} = 0$). Deployment regret quantifies the relative loss on target metric $k$ when fabricating proxy $m$'s fixed #1 geometry $\\mathbf{x}^*_m$. Every reported optimum in <code>db.Optima</code> is backed by independent refined-mesh 3D FEM verification.</p>
      <div class="data-table-scroll" style="margin-top: 0.4rem;">
        <table class="booktabs">
          <thead>
            <tr>
              <th>LaTeX Symbol</th>
              <th>ASSTEROID MATLAB</th>
              <th>Lean 4 Formal Identifier</th>
              <th>Physical Meaning</th>
            </tr>
          </thead>
          <tbody>
            <tr><td>$P, D, h_{\\text{sup}}$</td><td><code>period, 2*radius, 3000</code></td><td><code>P, D, h_sup</code></td><td>Hexagonal unit-cell geometry (nm)</td></tr>
            <tr><td>$\\tilde{P}_L, \\tilde{P}_R, \\phi$</td><td><code>period/LaserWl, period./lambda</code></td><td><code>staticLaserFrame, coMovingScatteringFrame</code></td><td>Dual-frame dimensionless coordinates</td></tr>
            <tr><td>$\\mathrm{Abs}^L, \\mathrm{Abs}(\\lambda_R)$</td><td><code>Abs_laser, Abs</code></td><td><code>surrogate_abs_passivity_bound</code></td><td>Far-field absorptance (%)</td></tr>
            <tr><td>$\\mathrm{EF}_{\\max}^L, E^4_{\\max}(\\lambda_R)$</td><td><code>EF_max_laser, EF_max</code></td><td><code>pointwiseFourthPower</code></td><td>0D hotspot fourth-power peak</td></tr>
            <tr><td>$\\kappa_S, \\kappa_V$</td><td><code>kappa_S, kappa_V</code></td><td><code>kappaSurface, kappaVolume</code></td><td>Unit-cell geometric loading factors</td></tr>
            <tr><td>$\\mathrm{EE}_S(\\Delta\\widetilde{\\nu}), \\mathrm{EE}_V(\\Delta\\widetilde{\\nu})$</td><td><code>EE_S, EE_V</code></td><td><code>spectralEESurface, spectralEEVolume</code></td><td>Spectral Enhancement Efficacy curves</td></tr>
            <tr><td>$\\mathrm{EE}_{\\mathcal{D}}^{\\text{broad}}$</td><td><code>EE_S_broad, EE_V_broad</code></td><td><code>broadbandEE</code></td><td>Uniform $[100, 4200]\\,\\mathrm{cm}^{-1}$ average</td></tr>
            <tr><td>$\\mathrm{EE}_{\\mathcal{D}}^{\\text{analyte}}$</td><td><code>EE_V_&lt;KEY&gt;</code></td><td><code>analyteWeightedEE, spectrumAreaRatio</code></td><td>Gas cross-section weighted $\\mathrm{EE}$</td></tr>
          </tbody>
        </table>
      </div>
    `,
    symbols: [
      { sym: "Regret", name: "Deployment Regret", units: "%", matlab: "computeOptimaRankingAndRegret.m", lean: "SurrogateAndRegret.lean", role: "Percentage loss relative to target metric k's own global #1 optimum (≤ 0%)." },
      { sym: "ray_tensor", name: "Dual-Frame Neural Surrogate", units: "model", matlab: "Database/DNNCheckpoints/", lean: "ray_tensor_param_budget_exact", role: "Physics-guided surrogate powering 400,650-point cartography." },
    ],
  },
  {
    id: "nonfactorizability",
    short: "8. Non-Factorizability",
    previewEq: "$$\\eta_{\\text{NF},\\mathcal{D}} = \\bar{\\alpha}_{\\mathcal{D}}\\bigl[1 + \\rho_{\\text{sp},\\mathcal{D}}\\,\\mathrm{CV}_L\\,\\mathrm{CV}_R\\bigr]$$",
    title: "Pointwise Non-Factorizability, Covariance Law & Cauchy–Schwarz Bounds",
    lean: "SpatialContinuum.lean · Note S5.7",
    studioLink: { label: "Fig. S34 Non-Factorizability Audit", href: "studio.html#entry=series-numerical&var=pointwise-nonfactorizability-audit" },
    html: `
      <div class="eq-box">$$\\eta_{\\text{NF},\\mathcal{D}}(\\omega_L, \\omega_R) \\equiv \\frac{\\langle \\mathrm{EF}(\\mathbf{r}; \\omega_L, \\omega_R) \\rangle_{\\mathcal{D}}}{\\langle M(\\mathbf{r}, \\omega_L) \\rangle_{\\mathcal{D}} \\langle M(\\mathbf{r}, \\omega_R) \\rangle_{\\mathcal{D}}} = \\bar{\\alpha}_{\\mathcal{D}}\\Bigl[1 + \\rho_{\\text{sp},\\mathcal{D}}\\,\\mathrm{CV}_{\\mathcal{D}}(M_L)\\,\\mathrm{CV}_{\\mathcal{D}}(M_R)\\Bigr]$$</div>
      <div class="eq-box">$$0 \\le \\eta_{\\text{NF},\\mathcal{D}} \\le \\eta_{\\text{CS},\\mathcal{D}} \\equiv \\sqrt{\\bigl(1 + \\mathrm{CV}_{\\mathcal{D}}(M_L)^2\\bigr)\\bigl(1 + \\mathrm{CV}_{\\mathcal{D}}(M_R)^2\\bigr)}, \\qquad \\mathrm{CS}_{\\mathcal{D}} \\equiv \\frac{\\eta_{\\text{NF},\\mathcal{D}}}{\\eta_{\\text{CS},\\mathcal{D}}} \\in [0, 1]$$</div>
      <p class="theory-prose">Evaluating $\\mathrm{EF}(\\mathbf{r}; \\omega_L, \\omega_R)$ pointwise prior to spatial integration is mandatory: across all $165$ verified refined-mesh optima ($3{,}854$ solves), $\\eta_{\\text{NF},V}$ spans $0.287\\times\\text{--}225.0\\times$ (Stokes median $9.40\\times$, laser median $26.8\\times$) and $\\eta_{\\text{NF},S}$ spans $0.066\\times\\text{--}54.1\\times$ (Stokes median $13.0\\times$). Every solve satisfies the Cauchy&ndash;Schwarz ceiling, and skipping pointwise evaluation flips $9/9$ gas-phase #1 winners with up to $-89.7\\%$ regret.</p>
    `,
    symbols: [
      { sym: "η_NF,𝒟", name: "Non-Factorizability Ratio", units: "dimensionless", matlab: "EE_D / (kappa_D*M_L*M_R)", lean: "spatial_avg_ef_ne_prod_avg_M", role: "Measures bidirectional departure from factored pump × Stokes spatial averages." },
      { sym: "ρ_sp,𝒟", name: "Pump–Stokes Spatial Correlation", units: "[-1, 1]", matlab: "corr(M_L, M_R)", lean: "SpatialContinuum.lean", role: "Pearson correlation between local excitation and reciprocal emission intensity maps." },
      { sym: "ᾱ_𝒟", name: "Intensity-Weighted Alignment", units: "[0, 1]", matlab: "mean(EF) / mean(M_L*M_R)", lean: "unconjDot", role: "Domain-averaged polarization and phase alignment factor (0.960–1.000 across 24 3D meshes)." },
      { sym: "CS_𝒟", name: "Cauchy–Schwarz Saturation", units: "[0, 1]", matlab: "eta_NF / eta_CS", lean: "SpatialContinuum.lean", role: "Fraction of universal Cauchy–Schwarz upper bound attained." },
    ],
  },
  {
    id: "spin-confocal-path",
    short: "9. Spin, Confocal & L_eff",
    previewEq: "$$L_{\\text{eff}} = h_{\\text{sup}}(\\mathrm{EE}_V - \\mathrm{EE}_V^{\\text{bare Au}})$$",
    title: "Polarization-Ellipse Spin, Confocal Dilution & Effective Path Length",
    lean: "OrientationAveraging.lean · Note S5.11–12",
    studioLink: { label: "Fig. S38–S39 Realism Audits", href: "studio.html#entry=series-realism&var=mirrorless-and-axial-confocal-audit" },
    html: `
      <div class="eq-box">$$\\left\\|\\widetilde{\\mathbf{E}}_L(\\mathbf{r})\\right\\|^4 - \\left|\\widetilde{\\mathbf{E}}_L(\\mathbf{r}) \\cdot \\widetilde{\\mathbf{E}}_L(\\mathbf{r})\\right|^2 = 4\\left\\|\\operatorname{Re}\\!\\left(\\widetilde{\\mathbf{E}}_L(\\mathbf{r})\\right) \\times \\operatorname{Im}\\!\\left(\\widetilde{\\mathbf{E}}_L(\\mathbf{r})\\right)\\right\\|^2 \\ge 0$$</div>
      <div class="eq-box">$$\\mathrm{EE}_V^{\\text{conf}} = \\frac{h_{\\text{sup}}}{H_{\\text{conf}}}\\,\\mathrm{EE}_V + \\left(1 - \\frac{h_{\\text{sup}}}{H_{\\text{conf}}}\\right)\\mathrm{EE}_V^{\\text{bg}}, \\qquad L_{\\text{eff}} = h_{\\text{sup}}\\!\\left(\\mathrm{EE}_V - \\mathrm{EE}_V^{\\text{bare Au}}\\right)$$</div>
      <p class="theory-prose">The exact 3D complex Lagrange identity quantifies why circularly/elliptically polarized local near fields depress unconjugated reciprocal $\\mathrm{EF}^L$ strictly below $M^2$. Deeper confocal focal heights $H_{\\text{conf}} > h_{\\text{sup}} = 3000\\,\\mathrm{nm}$ dilute the near-field slab linearly while subtracting the analytical bare-Au Fresnel standing-wave baseline ($\\mathrm{EE}_V^{\\text{bare Au}}(\\lambda_L) = 6.09$, broadband $4.19$) yields the slab-height-independent effective sensing path length $L_{\\text{eff}}$.</p>
    `,
    symbols: [
      { sym: "Re(Ẽ) × Im(Ẽ)", name: "Polarization-Ellipse Spin", units: "V²/m²", matlab: "cross(real(E), imag(E))", lean: "OrientationAveraging.lean", role: "Local field ellipticity causing zero-Stokes EF^L < M^2." },
      { sym: "H_conf", name: "Confocal Focal Height", units: "nm", matlab: "H_conf", lean: "slabDilution", role: "Experimental axial detection height governing exact linear slab dilution." },
      { sym: "L_eff", name: "Effective Sensing Path Length", units: "nm / μm", matlab: "h_sup*(EE_V - EE_V_bare)", lean: "SpatialContinuum.lean", role: "Free-space gas column yielding identical excess Raman signal above bare Au." },
    ],
  },
];

let activeModId = null;

const dirEl = document.getElementById("theory-directory");
const dirStats = document.getElementById("theory-dir-stats");
const dirSearch = document.getElementById("theory-dir-search");
const dirGrid = document.getElementById("theory-dir-grid");
const showAllBtn = document.getElementById("theory-show-all-btn");
const detailView = document.getElementById("theory-detail-view");
const barEl = document.getElementById("theory-module-bar");
const contentEl = document.getElementById("theory-content");
let dirQuery = "";

function renderMath(el) {
  const run = () => {
    if (typeof window.renderMathInElement === "function") {
      try {
        window.renderMathInElement(el, {
          delimiters: [
            { left: "$$", right: "$$", display: true },
            { left: "$", right: "$", display: false },
          ],
          throwOnError: false,
          strict: false,
        });
      } catch (e) {
        console.warn("KaTeX warning:", e);
      }
    }
  };
  if (typeof window.renderMathInElement === "function") run();
  else {
    window.addEventListener("load", run, { once: true });
    setTimeout(run, 350);
  }
}

function showDirectory({ updateUrl = true } = {}) {
  activeModId = null;
  dirEl.style.display = "flex";
  detailView.style.display = "none";
  if (updateUrl && window.location.hash) {
    window.history.replaceState({}, "", window.location.pathname + window.location.search);
  }
  renderDirectory();
  window.scrollTo({ top: 0, behavior: "auto" });
}

function openModule(modId) {
  activeModId = modId;
  dirEl.style.display = "none";
  detailView.style.display = "flex";
  window.history.replaceState({}, "", `#mod=${modId}`);
  renderBar();
  renderCards();
  window.scrollTo({ top: 0, behavior: "auto" });
}

function renderDirectory() {
  const totalSyms = MODULES.reduce((s, m) => s + (m.symbols?.length || 0), 0);
  dirStats.innerHTML = `
    <span class="badge badge-b">${MODULES.length} modules</span>
    <span class="badge badge-c">84 Lean 4 theorems</span>
    <span class="badge badge-a">${totalSyms} symbols indexed</span>
  `;
  dirGrid.innerHTML = "";
  const q = dirQuery.trim().toLowerCase();
  const filtered = MODULES.filter((m) => {
    if (!q) return true;
    const hay = [m.short, m.title, m.lean, ...(m.symbols || []).map((s) => `${s.sym} ${s.name} ${s.matlab} ${s.lean}`)].join(" ").toLowerCase();
    return hay.includes(q);
  });

  if (!filtered.length) {
    const empty = document.createElement("div");
    empty.className = "hub-empty";
    empty.style.gridColumn = "1 / -1";
    empty.textContent = `No formula modules match "${dirQuery}".`;
    dirGrid.appendChild(empty);
    return;
  }

  for (const m of filtered) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "hub-card accent-b";
    card.innerHTML = `
      <div class="hub-card-top">
        <span class="badge badge-b">${m.short}</span>
        <span class="hub-section-count">Open →</span>
      </div>
      <h3 class="hub-card-title">${m.title}</h3>
      ${m.previewEq ? `<div class="hub-card-eq">${m.previewEq}</div>` : ""}
      <div class="hub-card-chips">
        <span class="hub-chip">✓ ${m.lean.split("·")[0].trim()}</span>
        <span class="hub-chip">${(m.symbols || []).length} symbol${(m.symbols || []).length === 1 ? "" : "s"}</span>
      </div>
    `;
    card.addEventListener("click", () => openModule(m.id));
    dirGrid.appendChild(card);
  }
  renderMath(dirGrid);
}

function renderBar() {
  barEl.innerHTML = "";
  const backBtn = document.createElement("button");
  backBtn.type = "button";
  backBtn.className = "hub-back-btn";
  backBtn.textContent = "← All Modules";
  backBtn.addEventListener("click", () => showDirectory({ updateUrl: true }));
  barEl.appendChild(backBtn);

  for (const m of MODULES) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `pill${activeModId === m.id ? " active" : ""}`;
    btn.textContent = m.short;
    btn.addEventListener("click", () => openModule(m.id));
    barEl.appendChild(btn);
  }
  const allBtn = document.createElement("button");
  allBtn.type = "button";
  allBtn.className = `pill${activeModId === "all" ? " active" : ""}`;
  allBtn.textContent = `Show All (${MODULES.length})`;
  allBtn.addEventListener("click", () => openModule("all"));
  barEl.appendChild(allBtn);
}

let lastTrackedModuleId = "";

function trackTheoryView(modId, modTitle) {
  if (!modId || modId === lastTrackedModuleId) return;
  lastTrackedModuleId = modId;
  if (typeof window.gtag === "function") {
    window.gtag("event", "theory_view", {
      module_id: modId,
      module_title: modTitle,
    });
  }
}

function renderCards() {
  contentEl.innerHTML = "";
  const list = activeModId === "all" ? MODULES : MODULES.filter((m) => m.id === activeModId);
  const trackedTitle = activeModId === "all" ? `Show All (${MODULES.length})` : (list[0]?.short || activeModId);
  trackTheoryView(activeModId, trackedTitle);

  for (const m of list) {
    const card = document.createElement("section");
    card.className = "theory-card";
    card.innerHTML = `
      <div class="theory-card-head">
        <h2>${m.title}</h2>
        <span class="lean-badge">✓ ${m.lean}</span>
      </div>
      ${m.html}
    `;

    if (m.symbols?.length) {
      const chipsWrap = document.createElement("div");
      chipsWrap.className = "sym-chips";
      const detail = document.createElement("div");
      detail.className = "sym-detail-box";
      detail.style.display = "none";

      m.symbols.forEach((s) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "sym-chip";
        chip.textContent = `Inspect: ${s.sym}`;
        chip.addEventListener("click", () => {
          const already = chip.classList.contains("active");
          chipsWrap.querySelectorAll(".sym-chip").forEach((x) => x.classList.remove("active"));
          if (already) {
            detail.style.display = "none";
            return;
          }
          chip.classList.add("active");
          detail.style.display = "grid";
          detail.innerHTML = `
            <div class="sym-detail-item"><strong>Quantity</strong>${s.name}</div>
            <div class="sym-detail-item"><strong>Units</strong><code>${s.units}</code></div>
            <div class="sym-detail-item"><strong>MATLAB</strong><code>${s.matlab}</code></div>
            <div class="sym-detail-item"><strong>Lean 4</strong><code>${s.lean}</code></div>
            <div class="sym-detail-item" style="grid-column: 1 / -1;"><strong>Physical Role</strong>${s.role}</div>
          `;
        });
        chipsWrap.appendChild(chip);
      });

      card.appendChild(chipsWrap);
      card.appendChild(detail);
    }

    if (m.studioLink) {
      const foot = document.createElement("div");
      foot.className = "cap-links-row";
      foot.innerHTML = `<span class="cap-links-label">See It Visually</span><a class="jump-chip" href="${m.studioLink.href}">${m.studioLink.label} →</a>`;
      card.appendChild(foot);
    }

    contentEl.appendChild(card);
  }

  renderMath(contentEl);
}

function init() {
  dirSearch?.addEventListener("input", () => {
    dirQuery = dirSearch.value;
    renderDirectory();
  });

  showAllBtn?.addEventListener("click", () => openModule("all"));

  document.querySelectorAll('.nav-links a[href="theory.html"]').forEach((a) => {
    a.addEventListener("click", (e) => {
      if (window.location.pathname.endsWith("theory.html")) {
        e.preventDefault();
        showDirectory({ updateUrl: true });
      }
    });
  });

  window.addEventListener("hashchange", () => {
    const h = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    const mod = h.get("mod");
    if (mod === "all" || MODULES.some((m) => m.id === mod)) openModule(mod);
    else showDirectory({ updateUrl: false });
  });

  const hash = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const mod = hash.get("mod");
  if (mod === "all" || MODULES.some((m) => m.id === mod)) {
    openModule(mod);
  } else {
    showDirectory({ updateUrl: false });
  }
}

init();
