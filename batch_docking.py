import os
import sys
import csv
import subprocess

# Configuration

VINA_PATH = "vina"
OBABEL_PATH = "obabel"
LIGANDS_DIR = "Ligands"
TARGET_DIR = "Target"
OUT_DIR = "Out"
LOG_DIR = "Logs"
GRID_FILE = "grid_box.txt"
OUTPUT_SDF = "docked_ligands.sdf"
OUTPUT_CSV = "results.csv"
EXHAUSTIVENESS = 32
CPU_CORES = 4

# Create output folders

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# Check dependencies

try:
    subprocess.run([VINA_PATH, "--version"], capture_output=True)
except FileNotFoundError:
    print("[ERROR] AutoDock Vina was not found.")
    print("        Check that VINA_PATH is correct, or that vina is installed and on your PATH.")
    sys.exit(1)

try:
    subprocess.run([OBABEL_PATH, "-V"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
except FileNotFoundError:
    print("[ERROR] Open Babel was not found.")
    print("        Check that OBABEL_PATH is correct, or that obabel is installed and on your PATH.")
    sys.exit(1)

# Check input files and folders

if not os.path.exists(GRID_FILE):
    print(f"[ERROR] Grid box file '{GRID_FILE}' was not found.")
    print("        Make sure grid_box.txt is in the same folder as this script.")
    sys.exit(1)

if not os.path.isdir(TARGET_DIR):
    print(f"[ERROR] Target folder '{TARGET_DIR}' was not found.")
    print("        Create a 'Target' folder and place your receptor .pdbqt file inside it.")
    sys.exit(1)

if not os.path.isdir(LIGANDS_DIR):
    print(f"[ERROR] Ligands folder '{LIGANDS_DIR}' was not found.")
    print("        Create a 'Ligands' folder and place your ligand .pdbqt files inside it.")
    sys.exit(1)

# Read receptor

targets = [f for f in os.listdir(TARGET_DIR) if f.lower().endswith(".pdbqt")]

if len(targets) == 0:
    print(f"[ERROR] No receptor .pdbqt file found in '{TARGET_DIR}/'.")
    print("        Add your prepared receptor file and run again.")
    sys.exit(1)

receptor = os.path.join(TARGET_DIR, targets[0])

# Read ligands

ligands = sorted([f for f in os.listdir(LIGANDS_DIR) if f.lower().endswith(".pdbqt")])

if len(ligands) == 0:
    print(f"[ERROR] No ligand .pdbqt files found in '{LIGANDS_DIR}/'.")
    print("        Add your prepared ligand files and run again.")
    sys.exit(1)

# Read grid box parameters

def parse_grid(grid_file):
    grid = {}
    with open(grid_file) as file:
        for line in file:
            values = line.split()
            if not values:
                continue
            if values[0] == "npts":
                grid["sx"] = str(float(values[1]) - 1)
                grid["sy"] = str(float(values[2]) - 1)
                grid["sz"] = str(float(values[3]) - 1)
            elif values[0] == "center":
                grid["cx"] = values[1]
                grid["cy"] = values[2]
                grid["cz"] = values[3]
    return grid

# Extract binding affinity and torsion count from Pose 1

def extract_metadata(pdbqt_file):
    metadata = {"Affinity": "N/A", "Torsions": "N/A"}
    if not os.path.exists(pdbqt_file):
        return metadata
    with open(pdbqt_file) as file:
        for line in file:
            if "REMARK VINA RESULT:" in line:
                metadata["Affinity"] = line.split()[3]
            elif "active torsions:" in line:
                digits = [v for v in line.split() if v.isdigit()]
                metadata["Torsions"] = digits[0] if digits else "0"
            if line.startswith("ATOM") or line.startswith("HETATM"):
                break
    return metadata

grid = parse_grid(GRID_FILE)
total = len(ligands)

print()
print(f"  Receptor : {receptor}")
print(f"  Ligands  : {total} found in '{LIGANDS_DIR}/'")
print()

summary = []
failed_names = []
successful = 0
failed = 0

# Docking loop

for index, ligand in enumerate(ligands, start=1):
    ligand_path = os.path.join(LIGANDS_DIR, ligand)
    ligand_name = os.path.splitext(ligand)[0]
    output_file = os.path.join(OUT_DIR, f"{ligand_name}_out.pdbqt")
    log_file = os.path.join(LOG_DIR, f"{ligand_name}.log")

    print(f"  [{index}/{total}] {ligand_name}", end=" ... ", flush=True)

    # Skip already docked ligands and include them in summary
    if os.path.exists(output_file):
        print("Already docked, skipping.")
        metadata = extract_metadata(output_file)
        summary.append([ligand_name, metadata["Affinity"], metadata["Torsions"]])
        successful += 1
        continue

    command = [
        VINA_PATH,
        "--receptor", receptor,
        "--ligand", ligand_path,
        "--center_x", grid["cx"], "--center_y", grid["cy"], "--center_z", grid["cz"],
        "--size_x", grid["sx"], "--size_y", grid["sy"], "--size_z", grid["sz"],
        "--cpu", str(CPU_CORES),
        "--exhaustiveness", str(EXHAUSTIVENESS),
        "--out", output_file
    ]

    process = subprocess.run(command, capture_output=True, text=True)

    # Write log manually (--log flag not supported in this Vina build)
    with open(log_file, "w") as f:
        f.write(process.stdout + process.stderr)

    if process.returncode != 0:
        print("FAILED (see Logs/ for details)")
        failed += 1
        failed_names.append(ligand_name)
        continue

    metadata = extract_metadata(output_file)
    summary.append([ligand_name, metadata["Affinity"], metadata["Torsions"]])
    successful += 1
    print(f"Done  |  {metadata['Affinity']} kcal/mol")

print()
print(f"  Docking finished: {successful} succeeded, {failed} failed.")
print()

# Write failed.txt if any ligands failed

if failed_names:
    with open("failed.txt", "w") as f:
        f.write(f"Failed ligands ({failed}/{total}):\n\n")
        for name in failed_names:
            f.write(f"  - {name}\n")
    print(f"  Failed ligand list saved to failed.txt")
    print()

# Convert docked ligands to SDF

print("  Compiling results into SDF ...")
print()

combined_sdf = []

for ligand_name, affinity, torsions in summary:
    pdbqt_file = os.path.join(OUT_DIR, f"{ligand_name}_out.pdbqt")
    sdf_file = os.path.join(OUT_DIR, f"{ligand_name}.sdf")

    command = [OBABEL_PATH, "-ipdbqt", pdbqt_file, "-osdf", "-O", sdf_file, "-f", "1", "-l", "1"]
    subprocess.run(command, capture_output=True, text=True)

    if not os.path.exists(sdf_file):
        continue

    with open(sdf_file) as file:
        lines = file.readlines()

    molecule = []
    for line in lines:
        if line.strip() == "$$$$":
            molecule.append(f"> <Affinity>\n{affinity}\n\n")
            molecule.append(f"> <Torsions>\n{torsions}\n\n")
            molecule.append("$$$$\n")
        else:
            molecule.append(line)

    combined_sdf.extend(molecule)

# Save combined SDF

with open(OUTPUT_SDF, "w") as file:
    file.writelines(combined_sdf)

# Sort summary by affinity, best first, then save CSV

summary.sort(key=lambda row: float(row[1]) if row[1] != "N/A" else float("inf"))

with open(OUTPUT_CSV, "w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["Ligand", "Affinity (kcal/mol)", "Active Torsions"])
    writer.writerows(summary)

# Final report

print("----------------------------------")
print(f"  Successful : {successful}/{total}")
print(f"  Failed     : {failed}/{total}")
print()
print(f"  SDF file   : {OUTPUT_SDF}")
print(f"  CSV file   : {OUTPUT_CSV}")
if failed_names:
    print(f"  Failed log : failed.txt")
print("----------------------------------")
print()
