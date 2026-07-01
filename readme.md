# AutoDock Vina Batch Docking Pipeline

A beginner-friendly Python script that automates virtual screening of a ligand library against a single receptor using AutoDock Vina. It docks every ligand in your library, extracts binding affinity and torsion data from the best pose, and compiles everything into a ranked CSV table and a combined SDF file ready for visualization.

---

## Where This Fits

Most docking tutorials cover structure preparation (protonation, PDB cleanup, grid box setup) using GUI tools like AutoDockTools or PyRx. These are useful for learning the concepts but are built around docking one ligand at a time by hand. That does not scale to a real screening library.

This script picks up once your receptor and ligands are already in .pdbqt format with a grid box defined, and handles what GUI tutorials do not cover: running dozens or hundreds of dockings in batch from the command line, tracking progress, handling failures gracefully, and compiling everything into one ranked analysis-ready output.

---

## Quick Start

If you already have Vina and OpenBabel installed and just want to run it:

```bash
# 1. Set up folders: Target/receptor.pdbqt, Ligands/*.pdbqt, grid_box.txt
# 2. Run
python batch_docking.py
```

Outputs: `results.csv` (ranked by affinity) and `docked_ligands.sdf`. New to this? Keep reading below.

---

## What You Need Before Starting

### 1. Check Your CPU Cores

The script runs Vina in parallel across CPU cores. More cores = faster docking.

```bash
nproc
```

Open `batch_docking.py` and set `CPU_CORES` to a number at or below what `nproc` reports, leaving one core free for your OS:
```python
CPU_CORES = 4  # change this to match your machine
```

### 2. Understand Exhaustiveness

`EXHAUSTIVENESS` controls how thoroughly Vina searches the binding site. Higher = more accurate but slower.

| Value | Use case |
|-------|----------|
| 8     | Quick test run |
| 16    | Reasonable for large libraries |
| 32    | Default here, good balance |
| 64+   | High-accuracy, small libraries |

```python
EXHAUSTIVENESS = 32  # change this based on your needs
```

**Rough timing:** at exhaustiveness 32 with 4 CPU cores, expect roughly 1-3 minutes per ligand depending on molecule size and your hardware. A 50-ligand library typically takes 1-2 hours; a 500-ligand library can take most of a day. Lower exhaustiveness for a faster first pass if you're just testing the pipeline.

---

## Installing Dependencies

You need two external tools: **AutoDock Vina** and **OpenBabel**.

### Option A: Conda (Recommended)

If you don't have Conda, install [Miniconda](https://docs.conda.io/en/latest/miniconda.html) first.

```bash
conda create -n docking python=3.10
conda activate docking
conda install -c conda-forge autodock-vina openbabel
```

Verify both are found:
```bash
vina --version
obabel -V
```

### Option B: Manual Install (apt + pip)

**AutoDock Vina:**
```bash
# Download the Linux binary from the official releases page
# https://github.com/ccsb-scripps/AutoDock-Vina/releases
chmod +x vina_linux
sudo mv vina_linux /usr/local/bin/vina
```

**OpenBabel:**
```bash
sudo apt-get install openbabel
```

`apt` is built into Ubuntu/WSL with no extra setup needed. `sudo` just asks for your password.

No `sudo` access? `pip install vina openbabel-wheel` works too, but you'll need to set `VINA_PATH`/`OBABEL_PATH` to the full install paths since they won't be on your terminal's PATH.

---

## Folder Structure

Set up your working directory exactly like this before running:

```
your_project/
├── batch_docking.py
├── grid_box.txt
├── Target/
│   └── receptor.pdbqt        ← your receptor file (one .pdbqt file)
└── Ligands/
    ├── ligand_001.pdbqt
    ├── ligand_002.pdbqt
    └── ...                   ← all your ligand files (.pdbqt format)
```

`Out/` and `Logs/` are created automatically. You do not need to create them yourself.

### Preparing Your Inputs

**Receptor**: convert your protein PDB file to .pdbqt format.

**Ligands**: convert from SDF or MOL2 into individual files. The `-m` flag splits a multi-molecule file into one `.pdbqt` per ligand (e.g. a 50-molecule `ligands.sdf` becomes `ligand_1.pdbqt` through `ligand_50.pdbqt`):
```bash
obabel ligands.sdf -O ligand_.pdbqt -m
```

**grid_box.txt**: defines the docking search box. Example format:
```
center  -12.5  8.3  22.1
npts    25     25   25
```
`center` is the x/y/z coordinate of your binding site. `npts` is the grid size in each direction. Generate this using AutoDockTools or similar.

---

## Running the Script

```bash
conda activate docking   # if using Conda
python batch_docking.py
```

Live progress is shown for every ligand:
```
  [1/50] ligand_001 ... Done  |  -8.3 kcal/mol
  [2/50] ligand_002 ... Done  |  -7.1 kcal/mol
  [3/50] ligand_003 ... FAILED (see Logs/ for details)
```

If you stop the run halfway, just run it again. Already-docked ligands are detected and skipped automatically and still included in your final results.

---

## Output Files

| File | Description |
|------|-------------|
| `docked_ligands.sdf` | Best pose for every successfully docked ligand, with affinity and torsion count embedded. Open in PyMOL, BIOVIA DS, or Chimera. |
| `results.csv` | Table of all ligands ranked by binding affinity (most negative = best binder first). Open in Excel or any spreadsheet tool. |
| `failed.txt` | List of ligands that failed to dock, with names. Only created if failures occurred. |
| `Out/` | Raw Vina output (.pdbqt) for every ligand, all poses not just the best. |
| `Logs/` | Full Vina log for each ligand. Read this first if a ligand fails. |

### Reading the Results

Binding affinity is reported in **kcal/mol**. More negative = stronger predicted binding.

| Affinity | Interpretation |
|----------|----------------|
| > -5     | Weak or no binding |
| -5 to -7 | Moderate |
| -7 to -9 | Good |
| < -9     | Strong, worth investigating |

These are rough guidelines only. Always validate top hits experimentally.

---

## Troubleshooting

**Script exits immediately with `[ERROR]`**: read the message, it tells you exactly which file or folder is missing and what to do.

**`AutoDock Vina was not found or is not working correctly`**: Vina exists but failed its version check. This can happen with custom or modified Vina builds. Run `vina --version` manually to see the raw error.

**All ligands show FAILED**: usually means the grid box coordinates do not match your receptor, or you are using a non-standard Vina build. Check the corresponding file in `Logs/` for the exact error from Vina.

**`vina: command not found`**: Vina is not on your PATH. Re-check the install step, or run `which vina` to find where it lives and update `VINA_PATH` in the script.

**`obabel: command not found`**: same as above, for OpenBabel.

**WSL users**: run the script from inside your WSL terminal, not Windows Command Prompt or PowerShell. Navigate to your project with `cd /mnt/d/your_project/` and adjust the drive letter as needed.

**Custom/modified Vina builds**: if `vina --version` returns something like `AutoDock Vina <hash>-mod`, it is a non-official build. Some of these do not support all command-line flags. If you hit unexplained failures with no log output, that is usually the cause. Open an issue or check your build's documentation for supported flags.

---

## Example Output

The repository includes the real output from a test run on 5 ligands so you can see what to expect before running on your own data:

- `results.csv` — ranked affinity table
- `docked_ligands.sdf` — combined poses ready for visualization
- `Logs/` — Vina logs for each ligand
- `Out/` — raw pdbqt output and converted sdf files

---

## Citation

If you use this pipeline in your work, please cite AutoDock Vina:

> Eberhardt, J., Santos-Martins, D., Tillack, A.F., Forli, S. (2021). AutoDock Vina 1.2.0: New Docking Methods, Expanded Force Field, and Python Bindings. *Journal of Chemical Information and Modeling*, 61(8), 3891–3898.
