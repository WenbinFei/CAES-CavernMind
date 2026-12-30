# Modeling and validation cases

C denotes general references; B denotes benchmarks with defined comparisons and limits. General `verified` values are historical, not current results. B01–B05 include no historical solutions. The two B05 reference tables are postprocessing inputs. See [case guide](../docs/case_guide.md).

Start with the [DSH exercise](../docs/quickstart.md), then a single B02 model. Only after explicit `批量处理` (batch processing) and baseline qualification, see the [wall thickness example](benchmarks/b02_lame_lined_cavern/parametric/README.md).

| ID | Case | Former ID | Purpose |
|---|---|---|---|
| C01 | [3D solid cantilever under top pressure and self-weight, static](general/c01_solid_cantilever_pressure_gravity/case.json) | C01 | Modeling reference |
| C02 | [Stiff punch on a soft base, frictional surface contact in two plane-strain steps](general/c02_punch_on_block_frictional_contact/case.json) | C02 | Modeling reference |
| C03 | [Analytical rigid cylinder with reference point on an elastic block, plane strain and Hertz line contact](general/c03_rigid_cylinder_on_block_plane_strain/case.json) | C03 | Modeling reference |
| C04 | [Axisymmetric thick ring under external pressure, restrained axial extension and biased mesh](general/c04_axisym_ring_external_pressure/case.json) | C04 | Modeling reference |
| C05 | [Beam portal frame under uniform line load and simply supported shell plate under uniform pressure](general/c05_portal_frame_and_ss_plate/case.json) | C05 | Modeling reference |
| C06 | [Cantilever beam elements under a tip force: section dimensions and bending direction](general/c06_cantilever_beam_elements_orientation/case.json) | C06 | Modeling reference |
| C07 | [Modes and explicit quasi-static compression of one block with elastoplasticity and smooth amplitude](general/c07_block_modes_and_explicit_push/case.json) | C07 | Modeling reference |
| B01 | [Circular tunnel: Kirsch solution and nodal reaction release](benchmarks/b01_kirsch_tunnel/README.md) | U01 | Reproduction and comparison |
| B02 | [Thick cylinder: Lamé solution and mesh comparison](benchmarks/b02_lame_lined_cavern/README.md) | U03 | Reproduction and comparison |
| B03 | [Uniform heating under three restraint conditions](benchmarks/b03_thermal_bar/README.md) | U02 | Reproduction and comparison |
| B04 | [Excavation unloading and lining activation sequence](benchmarks/b04_release_sequence/README.md) | U04 | Reproduction and comparison |
| B05 | [Three-layer cavern: internal pressure, steady conduction and sequential transfer](benchmarks/b05_caes_lined_cavern/README.md) | U05 | Reproduction and comparison |

Full legacy U01–U05 IDs still work with `abq cases --show`. Each benchmark `README.md` describes reproduction. `validation.md` explains comparison conditions and limits.
