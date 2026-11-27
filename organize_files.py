import os
import shutil
import glob

# Configuration
SOURCE_DIR = "./model_files/v2.2.0"
DEST_BASE = "./print_jobs"

# User BOM (parsed from text)
bom = [
    ("ArmFL.stl", "PLA+/PETG/PCTG"),
    ("ArmFR.stl", "PLA+/PETG/PCTG"),
    ("ArmRL.stl", "PLA+/PETG/PCTG"),
    ("ArmRR.stl", "PLA+/PETG/PCTG"),
    ("BatteryMount_1.stl", "PLA+/PETG/PCTG"),
    ("BatteryMount_2.stl", "PLA+/PETG/PCTG"),
    ("BatteryMount_3.stl", "PLA+/PETG/PCTG"),
    ("BellCrankL.stl", "PA12/PA12+GF/PA12+CF"),
    ("BellCrankR.stl", "PA12/PA12+GF/PA12+CF"),
    ("BodyFront.stl", "PETG/PCTG"),
    ("BodyRear.stl", "PETG/PCTG"),
    ("Brace.stl", "PLA+/PETG/PCTG"),
    ("CarrierHubF.stl", "PA12/PA12+GF/PA12+CF"),
    ("CarrierHubR.stl", "PA12/PA12+GF/PA12+CF"),
    ("CentralSupport.stl", "PLA+/PETG/PCTG"),
    ("ChassisFront.stl", "PLA+/PETG/PCTG"),
    ("ChassisRear.stl", "PLA+/PETG/PCTG"),
    ("DiffCaseHeadSide.stl", "PLA+/PETG/PCTG"),
    ("DiffCaseMiddlePart.stl", "PLA+/PETG/PCTG"),
    ("DiffCaseNutSide.stl", "PLA+/PETG/PCTG"),
    ("LEDMount.stl", "PLA+/PETG/PCTG"),
    ("Link.stl", "PA12/PA12+GF/PA12+CF"),
    ("MotorPlate.stl", "Heat Resistant"),
    ("ServoMount.stl", "PLA+/PETG/PCTG"),
    ("SteeringBlockFL.stl", "PA12"),
    ("SteeringBlockFR.stl", "PA12"),
    ("Stem.stl", "PA12"),
    ("TopDeckF.stl", "PLA+/PETG/PCTG"),
    ("TopDeckR.stl", "PLA+/PETG/PCTG"),
    ("Tower.stl", "PLA+/PA12+GF/PA12+CF"),
    ("UpperArmFL.stl", "PLA+/PETG/PCTG"),
    ("UpperArmFR.stl", "PLA+/PETG/PCTG"),
    ("UpperArmRL.stl", "PLA+/PETG/PCTG"),
    ("UpperArmRR.stl", "PLA+/PETG/PCTG"),
]

# Get actual files
local_files = [os.path.basename(f) for f in glob.glob(os.path.join(SOURCE_DIR, "*.stl"))]
# Lowercase map for easy lookup
local_files_lower = {f.lower(): f for f in local_files}

mapping = {
    "BatteryMount": "batteryholder",
    "CarrierHub": "hubcarrier",
    "DiffCaseMiddlePart": "diffcasecentralpart",
    "DiffCaseHeadSide": "diffcaseheadside_h1.stl", # Default to h1
    "DiffCaseNutSide": "diffcasenutside_n1.stl",   # Default to n1
    "BodyFront": "bodyf",
    "BodyRear": "bodyr",
    "ChassisFront": "chassisf",
    "ChassisRear": "chassisr",
    "LEDMount": "ledclip_knog",
    "Link": "steeringlink",
    "Stem": "steeringpost",
    "TopDeckF": "topdeckf",
    "TopDeckR": "topdeckr",
    "SteeringBlockFL.stl": "steeringblockl.stl",
    "SteeringBlockFR.stl": "steeringblockr.stl",
}

def resolve_filename(bom_name):
    # 1. Explicit mapping
    if bom_name in mapping:
        target = mapping[bom_name]
        # logic for if target is a full filename or prefix
        if target.endswith(".stl"):
            if target.lower() in local_files_lower:
                return local_files_lower[target.lower()]
        
    # 2. Prefix mapping
    base = bom_name.replace(".stl", "")
    for key, val in mapping.items():
        if base.startswith(key):
            # Replace prefix, keep suffix
            # e.g. BatteryMount_1 -> batteryholder_1
            # But wait, mappings like "BatteryMount" -> "batteryholder"
            new_base = base.replace(key, val)
            candidate = new_base.lower() + ".stl"
            if candidate in local_files_lower:
                return local_files_lower[candidate]
    
    # 3. Direct lowercase match
    if bom_name.lower() in local_files_lower:
        return local_files_lower[bom_name.lower()]

    return None

def get_target_info(bom_name, rec_mat):
    rec_mat_lower = rec_mat.lower()
    filename = resolve_filename(bom_name)
    
    if not filename:
        return None, None, None

    # Logic from before
    material = "PLA-CF"
    printer = "Bambu_A1_Mini"

    if "pa12" in rec_mat_lower or "heat" in rec_mat_lower:
        material = "PA6-CF"
        printer = "Bambu_2hd"
    elif "body" in filename or "battery" in filename or "led" in filename:
        material = "PETG"
        printer = "Bambu_A1_Mini"
    # Chassis parts override to PLA-CF
    elif "chassis" in filename or "arm" in filename or "brace" in filename or "diff" in filename or "topdeck" in filename or "servo" in filename:
        material = "PLA-CF"
        printer = "Bambu_A1_Mini"
    
    return filename, material, printer

def organize():
    count = 0
    print(f"Organizing files from {SOURCE_DIR} to {DEST_BASE}...\n")
    
    # Prepare sets to avoid duplicate copies if multiple BOM items point to same file
    # actually BOM has qty, we might just copy once.
    processed_files = set()

    for bom_name, rec_mat in bom:
        filename, material, printer = get_target_info(bom_name, rec_mat)
        
        if not filename:
            print(f"[WARNING] Could not find file for {bom_name}")
            continue
            
        # Target Path
        # print_jobs/Bambu_A1_Mini/PLA-CF/armfl.stl
        target_dir = os.path.join(DEST_BASE, printer, material)
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
            
        src_path = os.path.join(SOURCE_DIR, filename)
        dst_path = os.path.join(target_dir, filename)
        
        if not os.path.exists(src_path):
             print(f"[ERROR] Source file missing: {src_path}")
             continue

        if dst_path not in processed_files:
            shutil.copy2(src_path, dst_path)
            print(f"Copied {filename} -> {printer}/{material}/")
            processed_files.add(dst_path)
            count += 1
            
    print(f"\nDone. {count} files organized.")

if __name__ == "__main__":
    organize()
