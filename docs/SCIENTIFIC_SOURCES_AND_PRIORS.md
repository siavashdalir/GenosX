# Scientific Sources and Priors

This file is the human-readable index. Numeric priors belong in Module 0's versioned planetary-science dataset with source IDs, units, uncertainty and applicability metadata.

## Solar-system formation and accretion
- NASA, How did our Solar System form? https://science.nasa.gov/astrobiology/learning-resources/alp/how-did-our-solar-system-form/
- NASA, Solar System Facts: https://science.nasa.gov/solar-system/solar-system-facts/
- NASA, Planetary Systems: https://science.nasa.gov/universe/stars/planetary-system/
- Marchi & Korenaga (2025), The shaping of terrestrial planets by late accretions, Nature 641, 1111–1120. DOI: 10.1038/s41586-025-08970-8
- Halliday & Canup (2023), The accretion of planet Earth, Nature Reviews Earth & Environment 4, 19–35. DOI: 10.1038/s43017-022-00370-0
- Connelly et al. (2012), The absolute chronology and thermal processing of solids in the solar protoplanetary disk, Science 338, 651–655. DOI: 10.1126/science.1226919
- National Academies (2023), Origins, Worlds, and Life, Chapter 8: https://www.nationalacademies.org/read/26522/chapter/8

## Planetary interiors and thermal evolution
- National Academies (2023), Origins, Worlds, and Life, Chapter 10: https://www.nationalacademies.org/read/26522/chapter/10
- Elkins-Tanton (2012), magma ocean evolution and terrestrial planet differentiation (reference cited by the National Academies).
- AGU/Wiley (2025), Evolution of Terrestrial Planetary Bodies and Implications for Habitability. DOI: 10.1029/2025RG000902
- Earth thermal evolution and mantle convection review: https://www.sciencedirect.com/science/article/pii/S1367912017302936

## Impact flux and atmospheric entry
- National Academies (2019), Finding Hazardous Asteroids Using Infrared and Visible Wavelength Telescopes, Chapter 1 and Table 1.1: https://www.nationalacademies.org/read/25476/chapter/3
- NASA, Asteroid Day and Impact Craters: https://www.nasa.gov/solar-system/asteroid-day-and-impact-craters/
- Daubar et al. (2013), The current martian cratering rate, Icarus 225, 506–516. DOI: 10.1016/j.icarus.2013.04.009
- Mars impact-rate estimate from InSight seismic events (2024): https://pmc.ncbi.nlm.nih.gov/articles/PMC11410648/
- Atmospheric entry and fragmentation model: https://onlinelibrary.wiley.com/doi/full/10.1111/maps.13832
- NASA Technical Reports Server, Asteroid Fragmentation Approaches for Modeling Atmospheric Energy Deposition: https://ntrs.nasa.gov/citations/20180003387

## Geological transitions and timescale boundaries
- US National Park Service, Geologic Time Scale: https://www.nps.gov/subjects/geology/time-scale.htm
- AGU/Wiley, Secular Evolution of Continents and the Earth System (2022): https://agupubs.onlinelibrary.wiley.com/doi/10.1029/2022RG000789
- Bond & Grasby (2017), On the causes of mass extinctions, Palaeogeography, Palaeoclimatology, Palaeoecology 478, 3–29. DOI: 10.1016/j.palaeo.2016.11.005


## Gravity and hydrostatic atmospheric structure
- NIST, 2022 CODATA recommended values of the fundamental physical constants: Newtonian constant of gravitation G = 6.67430(15) × 10^-11 m^3 kg^-1 s^-2: https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=958143
- Penn State, METEO 300, The Atmosphere's Pressure Structure: Hydrostatic Equilibrium. Derives dp/dz = -rho*g, the ideal-gas barometric law and scale height: https://courses.ems.psu.edu/meteo300/node/7
- NASA Technical Reports Server, Planets and Their Satellites (1965), section on hydrostatic atmospheric pressure and scale height: https://ntrs.nasa.gov/api/citations/19650024643/downloads/19650024643.pdf

The Module 1 gravity proof uses these relationships only within a declared spherical/non-rotating gravity approximation and a fixed-column, isothermal, ideal-gas atmosphere. The atmospheric pressure profile is not a substitute for a radiative-convective, escape, condensation or volatile-evolution model.

## Quantitative examples (Earth/Solar-System calibration only)
- Solar-system age is approximately 4.6 Ga; oldest CAIs are dated at 4567.30 ± 0.16 Ma (Connelly et al. 2012).
- NASA describes planetesimal/embryo growth over the first several million years and gas-disk dispersal after a few million years.
- Terrestrial Earth reached approximately 99% of final mass within ~60–100 Myr after first solids (Marchi & Korenaga 2025 review).
- Terrestrial magma oceans plausibly persisted from a few to tens of Myr; duration is composition- and body-dependent (National Academies 2023; AGU/Wiley 2025 review).
- National Academies (2019) Table 1.1 gives Earth NEO mean impact intervals: ~80–180 years for 25–30 m, ~1,500 years for 50 m, ~20,000 years for 140 m, ~64,000–130,000 years for 300–500 m, ~520,000 years for 1 km, and ~120 million years for 10 km. These are Earth NEO population estimates, not rates to copy unchanged to other planets. The same source cautions about probability/interval interpretation.
- NASA gives ~50–100 Myr as a rough recurrence range for Chicxulub-scale impacts on Earth, while the National Academies table estimates ~120 Myr for a 10 km object; differences reflect size/population/model definitions.
- Mars current cratering observations and modeled rates differ by method and size range. Daubar et al. (2013) reports 1.65×10^-6 craters ≥3.9 m per km² per year; newer InSight analysis estimates 280–360 craters >8 m globally per year. Preserve method and target epoch with each datum.
- Atmospheric entry depends on mass, speed, angle, density profile, strength, porosity and composition; fragmentation/ablation/airburst can dominate for smaller bodies. Diameter alone is not sufficient to predict surface damage.

## Use restrictions
These are starting references, not a complete literature review. Do not use a number as a universal constant without checking the original paper's definitions and applicability. Before finalizing a scientific prior, read the source in context and store the exact source metadata and uncertainty in the Module 0 dataset.


## Population synthesis and observational calibration
- National Academies of Sciences, Engineering, and Medicine (2018), *Exoplanet Science Strategy*, DOI: 10.17226/25187. The report discusses disk initial conditions, the need to connect disk populations to observed exoplanet demographics, and uncertainties in disk masses, sizes and lifetimes.
- Mulders et al. (2019), *The Exoplanet Population Observation Simulator. II. Population Synthesis in the Era of Kepler*, ApJ 887, 157. DOI: 10.3847/1538-4357/ab5187. Population-synthesis comparisons require accounting for survey selection effects and use occurrence-rate and multi-planet architecture diagnostics.
- Mulders et al. (2021), *The Mass Budgets and Spatial Scales of Exoplanet Systems and Protoplanetary Disks*, ApJ 920, 66. DOI: 10.3847/1538-4357/ac178e. Discusses disk/planet mass budgets, spatial distributions and the importance of observational biases.
- van der Marel & Mulders (2021), *A Stellar Mass Dependence of Structured Disks: A Possible Link with Exoplanet Demographics*, AJ 162, 28. DOI: 10.3847/1538-3881/ac0255. Relevant to stellar-mass-dependent disk structure and population constraints.
- NASA Exoplanet Archive, *Kepler Completeness and Reliability Products*: https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_completeness_reliability.html. DR25 products provide target-specific completeness and reliability information; use the relevant product definitions and release documentation when constructing a forward observation model.

## Planetary interior and thermal evolution
- Breuer et al. (2021), *Interiors of Earth-Like Planets and Satellites of the Solar System*, Surveys in Geophysics. DOI: 10.1007/s10712-021-09677-x. Review of interior structure, heat transport, melting/volcanism, magnetic-field generation and the diversity of planetary interiors.
- Patočka, V., Šrámek, O. & Tosi, N. (2020), *Minimum heat flow from the core and thermal evolution of the Earth*, Physics of the Earth and Planetary Interiors 305, 106457. DOI: 10.1016/j.pepi.2020.106457. Reports preferred convecting-mantle heat flow of 38 TW (35–41 TW), present-day mantle potential temperature of 1680 K, convecting-mantle radiogenic heating of 11 TW (9–17 TW), and a preferred present Urey ratio of 0.29 (0.12–0.49).
- McDonough, W.F., Šrámek, O. & Wipperfurth, S.A. (2020), *Radiogenic Power and Geoneutrino Luminosity of the Earth and Other Terrestrial Bodies Through Time*, Geochemistry, Geophysics, Geosystems 21, e2019GC008865. DOI: 10.1029/2019GC008865. Estimates present-day whole-Earth radiogenic power at 19.9 ± 3.0 TW from U-238, U-235, Th-232, K-40, Rb-87 and Sm-147; follows isotope-specific power through 4.57 Ga and identifies a dominant early contribution from Al-26.
- *Thermal history of Earth's mantle: Implications for Earth system evolution and lessons from recent studies* (2026), Earth and Planetary Science Letters 683, 119958. DOI: 10.1016/j.epsl.2026.119958. Reviews joint consistency of petrological mantle-potential-temperature estimates, whole-Earth energy balance and geological observations; its abstract highlights a present Urey ratio near 0.25 from the preferred petrological synthesis.

- The existing National Academies (2023), *Origins, Worlds, and Life*, Chapter 10 and the existing Earth thermal-evolution review remain useful entry points; consult the original work and its cited datasets before adopting numerical priors.


## Formation-model calibration and dynamical validation
- Andrews (2020), *Observations of Protoplanetary Disk Structures*, Annual Review of Astronomy and Astrophysics 58, 483–528. DOI: 10.1146/annurev-astro-031220-010302. Review of ALMA disk structures, host-star/environment dependence, dust growth and migration, and observed substructures.
- Pfalzner et al. (2026), *Disk Lifetime Distribution as a Function of the Mass of Host Star*, ApJ 1003, 119. DOI: 10.3847/1538-4357/ae63c8. A mass-dependent phenomenological disk-lifetime distribution; the authors emphasize remaining sample limitations and should be treated as a benchmark, not a universal prior.
- NASA Exoplanet Archive, Kepler Completeness and Reliability Products: https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_completeness_reliability.html. DR25 target-specific detection completeness and reliability products for forward-observation modeling.
- Pu & Wu (2015), *Spacing of Kepler Planets: Sculpting by Dynamical Instability*, ApJ 807, 44. DOI: 10.1088/0004-637X/807/1/44. N-body stability analysis and observed mutual-Hill spacing; instability spacing is not a direct collision/merger criterion.
- Gladman (1993), *Dynamics of Systems of Two Close Planets*, Icarus 106, 247–263. DOI: 10.1006/icar.1993.1169. Analytic Hill-stability criterion for initially circular two-planet systems; do not reinterpret a stability boundary as a physical collision radius.
- Emsenhuber et al. (2021), *The New Generation Planetary Population Synthesis (NGPPS)*, A&A 656, A69. DOI: 10.1051/0004-6361/202038863. Population synthesis benchmark incorporating solid growth, migration and gas accretion processes.
- Zeng et al. (2016), *Mass-Radius Relation for Rocky Planets Based on PREM*, ApJ 819, 127. DOI: 10.3847/0004-637X/819/2/127. Composition-dependent interior models for rocky-planet mass-radius comparisons.

## Thermal-model calibration and energy-budget validation

McDonough et al. (2020), Table 3, reports central present-day BSE isotope powers and the decay half-lives used by the calibration-only reference function. Table 4 separately reports short-lived radionuclides; in particular, ²⁶Al has a 0.717 Myr half-life and initial ²⁶Al/²⁷Al = (5.25 ± 0.02) × 10⁻⁵. Its contribution requires reservoir aluminium abundance and must not be inferred from the long-lived isotope curve. The reference initial specific heating is 1.777 × 10⁴ nW per kg Al at that ratio; a calibration-only helper scales this coefficient by an explicit aluminium reservoir mass and caller-supplied initial ratio before applying the decay law.

These constraints have different system boundaries and must not be pooled into one target. Whole-Earth radiogenic power, radiogenic heating in the convecting mantle, convecting-mantle heat loss, core heat flow and total surface heat loss are distinct quantities. Use their reported ranges and definitions in any calibration likelihood.
- Dye, S.T. (2012), *Geoneutrinos and the radioactive power of the Earth*, Reviews of Geophysics 50, RG3007. DOI: 10.1029/2012RG000400. Summarizes a 43–49 TW whole-Earth surface heat-loss range and substantial uncertainty in separating radiogenic from primordial heat.
- Patočka, Šrámek & Tosi (2020), *Minimum heat flow from the core and thermal evolution of the Earth*, Physics of the Earth and Planetary Interiors 305, 106457. DOI: 10.1016/j.pepi.2020.106457. Demonstrates the importance of core heat flow and non-monotonic preferred mantle-temperature/core-heat-flow histories.
- Driscoll & Bercovici (2014), *A Model for the Thermal and Magnetic Evolution of Terrestrial Planets*, Physics of the Earth and Planetary Interiors 236, 36–51. DOI: 10.1016/j.pepi.2014.08.004. Coupled parameterized thermal/magnetic evolution framework; use as a model-structure benchmark, not an unexamined parameter source.
- McDonough & Watanabe (2023), *Neutrino Geoscience: Review, Survey, Future Prospects*, AGU Geophysical Monograph. DOI: 10.1002/9781119526919.ch1. Reviews uncertainty in terrestrial radiogenic heating estimates and geoneutrino constraints.


## ALMA disk-survey datasets for the first formation-calibration pass

The first empirical calibration pass should use published disk-survey measurements and their selection/measurement models. The sources below have different purposes; they are not interchangeable and must not be pooled as though they were one complete, homogeneous census.

### Population-level mass and age constraints
- Ansdell et al. (2016), *ALMA Survey of Lupus Protoplanetary Disks. I. Dust and Gas Masses*, ApJ 828, 46. DOI: 10.3847/0004-637X/828/1/46. The machine-readable stellar, continuum and gas tables are catalogued as CDS/VizieR J/ApJ/828/46. The survey observed 89 Lupus disks at 890 μm continuum and in 13CO/C18O J=3–2; it reports continuum detections for 62 sources, 13CO detections for 36 and C18O detections for 11. Dust continuum-derived masses and CO-isotopologue gas masses are different inferred quantities. The gas-mass inference depends on the adopted CO abundance; preserve nondetections and stacking constraints rather than treating detections as the whole sample.
- Zhang et al. (2025), *The ALMA Survey of Gas Evolution of PROtoplanetary Disks (AGE-PRO). I. Program Overview and Summary of First Results*, ApJ 989, 1. DOI: 10.3847/1538-4357/addebe. A selected 30-disk sample spanning Ophiuchus, Lupus and Upper Sco, designed to compare gas-disk mass and size across evolutionary stages. Use as an age-evolution cross-check, not an automatically unbiased population census: region ages, selection and the assumption of comparable initial conditions must remain explicit.

For Kepler comparisons, use only Q1-Q17 Data Release 25 (DR25) products generated by the SOC 9.3 pipeline version that produced the catalog. The numerical completeness model produces a per-target contour over planet radius and orbital period. Its ingredients are two target-specific FITS files (window function and one-sigma depth) plus the DR25 pipeline detection-efficiency model. The official KSCI-19111 per-target contour procedure constructs the pipeline completeness from those inputs; the result is the recovery probability conditional on a transiting signal. The operator then applies geometric transit probability separately: p_total = p_pipeline_completeness × p_transit. NASA documents the target-specific FITS products as two files per target; the complete bulk set is about 670 GB, or about 1.6 MB per target, so GenosX should acquire selected targets or a deliberately scoped sample rather than blindly downloading the entire archive. The shared detection-efficiency model data and the exact target FITS files must be recorded in an input manifest and hashed. DR25 reliability products are a separate family (e.g. astrophysical false-positive probabilities, positional probabilities, certified false positives and vetting reliability products); they are not a multiplier on completeness. Any candidate-level reliability weight must identify its own product/source. References: NASA Exoplanet Archive [Kepler Data Products Overview](https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_Data_Products_Overview.html), [Kepler Completeness and Reliability](https://exoplanetarchive.ipac.caltech.edu/docs/Kepler_completeness_reliability.html), Burke & Catanzarite (2017), KSCI-19101-002 and KSCI-19111-002, and the [NASA KeplerPORTs implementation](https://github.com/nasa/KeplerPORTs). The current GenosX operator requires a per-target contour value, model identifier and source-manifest SHA-256; it does not fetch or calculate the contour from the source products yet. The official KeplerPORTs procedure interpolates each target's window-function and one-sigma-depth data at orbital period and neighboring searched transit-duration bins; calculates the Multiple Event Statistic from planet radius, stellar properties and one-sigma depth; evaluates the target-specific pipeline detection-efficiency model (including stellar-radius, CDPP-slope, period and MES-smearing terms); and multiplies detection efficiency by the window function. The resulting `probdet` is pipeline completeness conditional on a transit; the separately calculated `probtot` additionally multiplies by geometric transit probability. One-sigma-depth FITS can contain nonfinite values where the window function is zero; the published tool substitutes a sufficiently large depth for those entries. Any source-data importer must preserve and explicitly test this behavior rather than silently treating missing values as zero.

### Survey-space forward modelling

For millimetre/sub-millimetre continuum, the conventional optically thin, isothermal relation is
`F_nu = kappa_nu * B_nu(T_dust) * M_dust / d^2`.
For Lupus 890 micrometre comparisons, the frequently used reference assumptions are a characteristic dust temperature of 20 K and opacity of 3.37 cm^2/g per gram of dust. These are nuisance assumptions, not universal grain properties. See Ansdell et al. (2016), DOI 10.3847/0004-637X/828/1/46, and Tazzari et al. (2017), DOI 10.1051/0004-6361/201630334. The EV-05 first-order code records these assumptions explicitly and separates a shared absolute flux-calibration draw from per-target statistical noise. It does not model optical-depth structure, beam convolution, spatial filtering, free-free contamination, gas-line emission or survey target selection. Its output is synthetic survey-space data, not a recovered observational catalog or calibration likelihood.

### Size and radial-structure constraints
- Ansdell et al. (2018), *ALMA Survey of Lupus Protoplanetary Disks. II. Gas Disk Radii*, ApJ 859, 21. DOI: 10.3847/1538-4357/aab890. The machine-readable tables are catalogued as CDS/VizieR J/ApJ/859/21. Gas radii are measured for 22 Lupus disks selected for resolved continuum and clear CO emission. Dust and gas radii are not equivalent; the reported gas disks are larger on average. Use this sample to constrain conditional gas-to-dust size relationships, not the unconditional radius distribution of all disks.
- Andrews et al. (2018), *The Disk Substructures at High Angular Resolution Project (DSHARP). I. Motivation, Sample, Calibration, and Overview*, ApJL 869, L41. DOI: 10.3847/2041-8213/aaf741. The 20 nearby, bright, large disks were observed at approximately 35 mas resolution in 240 GHz continuum and CO. Public products include calibrated measurement sets, images, radial intensity profiles and SED data. This is a high-resolution morphology/radial-profile benchmark, not a representative population prior.
- Dasgupta et al. (2025), *The Ophiuchus DIsk Survey Employing ALMA (ODISEA): Complete Size Distributions for the 100 Brightest Disks across Multiplicity and Spectral Energy Distribution Classes*, ApJL 981, L4. DOI: 10.3847/2041-8213/adb03c. The reported continuum-size distribution is for the 105 brightest Ophiuchus disks (dust masses approximately above 2 Earth masses), so brightness/mass selection must be retained when using it.
- Long et al. (2019), *Compact Disks in a High-resolution ALMA Survey of Dust Structures in the Taurus Molecular Cloud*, ApJ 882, 49. DOI: 10.3847/1538-4357/ab2d2d. The 32-target sample excludes close binaries and highly extincted objects; use its resolved-size and compact-disk findings with the stated sample restrictions, not as an unqualified complete Taurus census.

### Measurement and selection rules for ingestion
- Preserve per-target stellar mass, stellar age/age uncertainty, region, distance, multiplicity, evolutionary class, continuum flux and uncertainty, observing frequency, angular resolution, sensitivity, detection flag, and any published upper limit.
- Keep observed continuum flux separate from inferred dust mass. Record the adopted dust temperature, opacity, optical-depth assumption, distance, and conversion method for every derived dust-mass value; do not treat optically thin conversion as exact.
- Keep CO line measurements and CO-inferred gas masses separate from dust measurements. Record isotopologue, transition, excitation/temperature assumptions, abundance/depletion assumptions, optical-depth treatment, and whether a mass is detected, stacked, or an upper/lower constraint.
- Preserve the definition of every radius. Continuum effective radii, Gaussian-fit radii, visibility-model characteristic radii, CO gas radii and threshold-defined radii are not interchangeable. Do not fit the model's characteristic radius to an observed radius until a common profile/measurement mapping is defined.
- Model nondetections and sample selection explicitly. Do not discard upper limits, treat detection-only subsamples as complete, or combine region samples without their stellar-mass, age, multiplicity and environment selection functions.
- These publications establish a prioritized source list, not a calibrated numeric prior. No catalog values or fitted prior parameters should be added to Module 0 until the source tables/data products are ingested, definitions reconciled, uncertainty metadata captured and a reproducible fit/holdout split established.
