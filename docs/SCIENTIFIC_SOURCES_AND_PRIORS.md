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
- Patočka, Šrámek & Tosi (2020), *Minimum heat flow from the core and thermal evolution of the Earth*, Physics of the Earth and Planetary Interiors. DOI: 10.1016/j.pepi.2020.106457. Shows the importance of core heat flow and non-monotonic thermal histories in Earth evolution models.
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
- Dye (2012), *Geoneutrinos and the radioactive power of the Earth*, Reviews of Geophysics 50. DOI: 10.1029/2012RG000400. Reviews uncertainty in Earth's radiogenic power, total surface heat loss and core-to-mantle heat flow.
- Patočka, Šrámek & Tosi (2020), *Minimum heat flow from the core and thermal evolution of the Earth*, Physics of the Earth and Planetary Interiors 305, 106457. DOI: 10.1016/j.pepi.2020.106457. Demonstrates the importance of core heat flow and non-monotonic preferred mantle-temperature/core-heat-flow histories.
- Driscoll & Bercovici (2014), *A Model for the Thermal and Magnetic Evolution of Terrestrial Planets*, Physics of the Earth and Planetary Interiors 236, 36–51. DOI: 10.1016/j.pepi.2014.08.004. Coupled parameterized thermal/magnetic evolution framework; use as a model-structure benchmark, not an unexamined parameter source.
- McDonough & Watanabe (2023), *Neutrino Geoscience: Review, Survey, Future Prospects*, AGU Geophysical Monograph. DOI: 10.1002/9781119526919.ch1. Reviews uncertainty in terrestrial radiogenic heating estimates and geoneutrino constraints.

