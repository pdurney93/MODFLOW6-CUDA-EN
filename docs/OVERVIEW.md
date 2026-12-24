# MODFLOW 6 CUDA for groundwater simulation and calibration

[Installation](../README.md) · [Small test cases](VALIDATION.md)

MODFLOW 6 CUDA lets you run the same groundwater model in two ways. Stock MODFLOW 6 solves the equations on the CPU. A hybrid build sends selected calculations to an NVIDIA GPU. The application saves each run in a separate folder so you can compare heads, flows and water budgets before committing to a series of runs.

In one synthetic 480,000-cell test, simulation time fell **from 473.44 s to 25.05 s**. On a 1,600-cell grid, the CPU was faster. For calibration, we separately timed the full set of simulations needed to estimate parameter sensitivities.

## What you can run

This experimental Windows application is distributed as source code with build instructions and small tests. To run your own model, install stock MODFLOW 6 and build the CUDA-enabled library. Calibration also requires PEST_HP.

| Task | Inputs and capabilities |
| --- | --- |
| Groundwater flow | Select `mfsim.nam` or a simulation folder. The groundwater flow model (GWF) can use a structured grid (DIS6) or a vertex-based grid with polygonal cells (DISV). Model settings determine which outputs are saved. |
| Calibration | Select a PEST control file (`.pst`), adjustable parameters and an iteration limit. PEST_HP runs model variants and compares simulated values with observations. DIS6 supports batched solves. For DISV, you can limit the number of concurrent GPU jobs. |
| Solute transport | A groundwater transport model (GWT) computes concentrations and mass budgets. You can couple one GWT model to one GWF model. GPU runs require DIS6 for both models, a separate IMS solution for each and no BUY, VSC or FMI packages. The application checks additional restrictions at launch. |
| Particle tracking | Use saved flows across cell faces, grid geometry, effective porosity and release points to compute pathlines and travel times. Compare the experimental CUDA kernel with the stock particle tracking model (PRT) on the CPU. This workflow supports a single steady step in a confined DIS6 model. |

Auto-tuning tests several configurations on a synthetic example or a small sample of runs from your model. The calibration monitor shows progress, CPU and GPU utilization and free video memory. You can save run summaries as XLSX and CSV. Exporting calibrated inputs requires the original PST, a matching parameter file (PAR) and the model input templates.

## How the CPU and GPU share the work

MODFLOW reads the model, advances time, manages outer iterations and writes output on the CPU. In hybrid mode a modified library passes sparse linear systems to the CUDA solver. For supported DISV cases, the GPU also assembles contributions from intercell flow and storage changes to the matrix and right-hand side.

The solver uses double precision. For suitable systems it uses conjugate gradients with a multigrid preconditioner. At each coarser level it groups hydraulically connected cells. BiCGSTAB is available for nonsymmetric systems. After a solve, the application checks the residual against the original equations. For coupled runs, it identifies the model behind each linear system and logs which GWF and GWT systems the GPU solved.

During calibration, PEST_HP manages workers called agents on the CPU. Each agent prepares and runs a model variant. In DIS6 batch mode a shared CUDA process takes linear systems from multiple agents. A setting of **10 × 3** allows up to ten concurrent batches of three systems each. A single model run can require many linear solves.

## Preliminary results

Tests ran on a workstation with an AMD Ryzen 9 9950X and an NVIDIA GeForce RTX 3070 Ti with 8 GiB of VRAM. Different tests used different software builds. Each row identifies the part of the workflow that was timed.

| Timed workload | CPU | CPU + GPU | Comparison |
| --- | ---: | ---: | --- |
| Five-year DISV simulation, 480,000 cells | 473.44 s | 25.05 s | 18.9× speedup |
| Single-step DISV simulation, 1,600 cells | 0.039 s | 1.373 s | CPU faster |
| Sensitivities for 1,692 parameters on a separate DIS6 model | 861.48 s | 620.07 s | 1.39× speedup across configurations |
| Tracking 10,000 particles on a previously computed flow field | 3.416 s | 2.222 s | 1.54× speedup including file handling |

### Five model years on a Voronoi grid

The eight-layer DISV grid had 480,000 cells, of which 475,056 were active. A steady-state initialization preceded 60 steps of 30 days each. A model year here is 360 days. Across 61 saved states we compared **28,978,416 head values**. The largest absolute difference was **1.56 × 10⁻⁷ m**. The water budget discrepancy rounded to 0.00% in both listings.

All 11 inputs matched byte for byte. Timing covered the simulation process and excluded copying input files. Stock MODFLOW 6.8.2 and a separate experimental build of the same version used different compilers and solvers. The GPU solved 61 linear systems. The log recorded 122 assembly calls for intercell flow (NPF) and 120 for changes in storage. The solver built a six-level hierarchy once.

The 18.9× speedup comes from a single pair of runs. The source archive includes a [small DISV test](VALIDATION.md). The [original five-year model and comparison script](../benchmarks/README.md) are also available. On a small problem, interpreter startup, CUDA initialization and data transfers can cost more time than the GPU saves on the solve.

### Time to compute one Jacobian

This test used **a different model**, with a structured DIS6 grid and one time step. The Jacobian records how simulated observations respond to changes in model parameters. PEST_HP 18.46 ran the baseline once, then ran 1,692 variants, changing one parameter at a time. The table reports elapsed time from dispatch of the first variant to acceptance of the last result. This interval excludes the baseline.

The standalone benchmark used `NOPTMAX = -1`. PEST_HP stopped after computing the Jacobian without updating any parameters. The regular calibration dialog requires at least one optimization iteration.

- The CPU configuration used 45 agents and stock IMS in MODFLOW 6.6.2. The hybrid configuration used 60 agents, MODFLOW 6.8.2 and 10 × 3 batching. Output settings also differed. Each configuration was timed once, so the 28.02% time saving cannot be attributed to the GPU alone.
- Two GPU configurations used 60 PEST agents each. Batches of 2 × 15 took 700.69 s and 10 × 3 took 620.07 s. Both configurations allowed up to 30 simultaneous systems. The second used 11.51% less time. On another, longer workload the same configurations took 5,713.58 s and 4,500.28 s respectively.
- In the single-step 10 × 3 test the GPU solved 23,702 linear systems. Seven observations and 1,692 parameters give 11,844 derivatives. For this block, the L2 norm of the difference divided by the L2 norm of the CPU result was 0.184%. This measures agreement between sensitivities. The test did not assess the quality of a final calibration.

### Solute transport and particle paths

**Transport.** The 120-cell test compared 12 concentration fields and 12 head fields. Maximum absolute differences were 2.81 × 10⁻⁸ for concentration and 1.14 × 10⁻¹¹ for head, in model units. Logs confirmed a CUDA solve for the transport system at each of the 12 steps. The CPU completed this small case faster.

**Pathlines.** With the same steady flow field, the sequences of all 375,064 events matched across 10,000 particles. The largest coordinate difference from PRT was 3.12 × 10⁻¹⁴ m. The table gives the mean of two runs per backend including CSV input and output. The CPU workflow also converted the native PRT output. With 100 particles the CPU took 0.233 s and the GPU took 1.679 s. Pathlines alone do not describe dispersion or chemical reactions.

### A case that failed the accuracy check

A separate research build tested DISV with six transport models, ghost-node corrections (GNC) and concentration-dependent density (BUY). Both runs completed 430 time steps. MODFLOW took 1,360.277 s on the CPU and 706.909 s in hybrid mode, a time ratio of 1.92. **The results exceeded the preliminary tolerances.**

The preliminary threshold for head differences was 0.001 m. Across the full head fields saved on 13 dates, the largest absolute difference was **0.00144 m**. At 103 observation points, heads were recorded at all 430 steps. The largest difference in these time series was **0.00939 m** at the first step. For each of the six solutes, the maximum concentration difference exceeded 0.1% of the peak value in the corresponding CPU field. This configuration is unavailable in the standard application.

## How to test your model

Set acceptable differences for heads, flows and observations in advance. Save a stock MODFLOW reference run and repeat it on the GPU with the same inputs and output intervals. Check convergence, budgets and CUDA logs. For PEST, repeat the same parameter changes with several configurations. Measure the total time from preparing inputs to obtaining results that meet your tolerances. High GPU utilization alone does not guarantee a speedup.
