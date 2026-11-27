import os

# User BOM (parsed from text)
bom = [
    ("ArmFL.stl", 1, "PLA+/PETG/PCTG"),
    ("ArmFR.stl", 1, "PLA+/PETG/PCTG"),
    ("ArmRL.stl", 1, "PLA+/PETG/PCTG"),
    ("ArmRR.stl", 1, "PLA+/PETG/PCTG"),
    ("BatteryMount_1.stl", 1, "PLA+/PETG/PCTG"),
    ("BatteryMount_2.stl", 1, "PLA+/PETG/PCTG"),
    ("BatteryMount_3.stl", 2, "PLA+/PETG/PCTG"),
    ("BellCrankL.stl", 1, "PA12/PA12+GF/PA12+CF"),
    ("BellCrankR.stl", 1, "PA12/PA12+GF/PA12+CF"),
    ("BodyFront.stl", 1, "PETG/PCTG"),
    ("BodyRear.stl", 1, "PETG/PCTG"),
    ("Brace.stl", 2, "PLA+/PETG/PCTG"),
    ("CarrierHubF.stl", 2, "PA12/PA12+GF/PA12+CF"),
    ("CarrierHubR.stl", 2, "PA12/PA12+GF/PA12+CF"),
    ("CentralSupport.stl", 1, "PLA+/PETG/PCTG"),
    ("ChassisFront.stl", 1, "PLA+/PETG/PCTG"),
    ("ChassisRear.stl", 1, "PLA+/PETG/PCTG"),
    ("DiffCaseHeadSide.stl", 2, "PLA+/PETG/PCTG"),
    ("DiffCaseMiddlePart.stl", 2, "PLA+/PETG/PCTG"), # mapped to diffcasecentralpart
    ("DiffCaseNutSide.stl", 2, "PLA+/PETG/PCTG"),
    ("LEDMount.stl", 2, "PLA+/PETG/PCTG"),
    ("Link.stl", 1, "PA12/PA12+GF/PA12+CF"),
    ("MotorPlate.stl", 1, "Heat Resistant"),
    ("ServoMount.stl", 1, "PLA+/PETG/PCTG"),
    ("SteeringBlockFL.stl", 1, "PA12"),
    ("SteeringBlockFR.stl", 1, "PA12"),
    ("Stem.stl", 2, "PA12"),
    ("TopDeckF.stl", 1, "PLA+/PETG/PCTG"),
    ("TopDeckR.stl", 1, "PLA+/PETG/PCTG"),
    ("Tower.stl", 2, "PLA+/PA12+GF/PA12+CF"),
    ("UpperArmFL.stl", 1, "PLA+/PETG/PCTG"),
    ("UpperArmFR.stl", 1, "PLA+/PETG/PCTG"),
    ("UpperArmRL.stl", 1, "PLA+/PETG/PCTG"),
    ("UpperArmRR.stl", 1, "PLA+/PETG/PCTG"),
]

# Available files (lowercase)
local_files = [
    "1_calibration.stl", "2_calibration.stl", "armfl.stl", "armfr.stl", "armrl.stl", "armrr.stl",
    "batteryholder_1.stl", "batteryholder_2.stl", "batteryholder_3.stl",
    "bellcrankl.stl", "bellcrankr.stl", "bodyclip.stl", "bodyclip_2.stl", "bodyf.stl", "bodygroove.stl",
    "bodyonepiece.stl", "bodyr.stl", "brace.stl", "brace_knog.stl", "centralsupport.stl",
    "chassisf.stl", "chassisr.stl", "diffcasecentralpart.stl",
    "diffcaseheadside_h1.stl", "diffcaseheadside_h2.stl", "diffcaseheadside_h3.stl",
    "diffcasenutside_n1.stl", "diffcasenutside_n2.stl", "diffcasenutside_n3.stl",
    "hingepinwasher.stl", "hubcarrierf.stl", "hubcarrierr.stl", "ledclip_knog.stl",
    "motorplate.stl", "servomount.stl", "steeringblockl.stl", "steeringblockr.stl",
    "steeringlink.stl", "steeringpost.stl", "topdeckf.stl", "topdeckr.stl", "tower.stl",
    "upperarmfl.stl", "upperarmfr.stl", "upperarmrl.stl", "upperarmrr.stl"
]

# Mapping Logic
mapping = {
    "BatteryMount": "batteryholder",
    "CarrierHub": "hubcarrier",
    "DiffCaseMiddlePart": "diffcasecentralpart",
    "DiffCaseHeadSide": "diffcaseheadside", # partial
    "DiffCaseNutSide": "diffcasenutside", # partial
    "BodyFront": "bodyf",
    "BodyRear": "bodyr",
    "ChassisFront": "chassisf",
    "ChassisRear": "chassisr",
    "LEDMount": "ledclip_knog",
    "Link": "steeringlink",
    "Stem": "steeringpost",
    "TopDeckF": "topdeckf",
    "TopDeckR": "topdeckr",
    # Direct matches (lowercase) will be handled automatically
}

def find_match(bom_name):
    # 1. Exact match (lowercase)
    lower = bom_name.lower()
    if lower in local_files:
        return lower
        
    # 2. Known mapping
    base = bom_name.replace(".stl", "")
    for key, val in mapping.items():
        if base.startswith(key):
            # Check if this maps to a specific file or a prefix
            # e.g. BatteryMount_1 -> batteryholder_1
            new_name = base.replace(key, val).lower() + ".stl"
            if new_name in local_files:
                return new_name
            # Fuzzy check for DiffCase variants (h1, h2, etc)
            # If mapping is "diffcaseheadside", we might have "diffcaseheadside_h1.stl"
            matches = [f for f in local_files if f.startswith(new_name.replace(".stl", ""))]
            if matches:
                return matches[0] # Return first match (usually h1/n1) with a note
    
    return None

def assign_job(bom_entry):
    name, qty, rec_mat = bom_entry
    filename = find_match(name)
    
    if not filename:
        return None
    
    # Material Logic
    material = "UNKNOWN"
    printer = "UNKNOWN"
    
    rec_mat_lower = rec_mat.lower()
    
    # Priority: PA6-CF for High Performance/Heat/Impact
    if "pa12" in rec_mat_lower or "heat" in rec_mat_lower:
        material = "PA6-CF"
        printer = "Bambu 2hd (X1/P1)" # Enclosed/Hardened
    
    # Structural but not PA12 critical
    elif "plaplus" in rec_mat_lower or "pla+" in rec_mat_lower or "pla" in rec_mat_lower:
        # Check if it's a "Chassis" or "Arm" -> Prefer PLA-CF for stiffness
        if "chassis" in filename or "arm" in filename or "brace" in filename or "diff" in filename or "topdeck" in filename:
             material = "PLA-CF"
             printer = "Bambu A1 Mini"
        else:
             # General parts
             material = "PLA-CF" # User only listed PETG, PLA-CF, PA6-CF. No normal PLA.
             printer = "Bambu A1 Mini"
    
    # Override for Body/Impact/Flexible
    if "body" in filename or "battery" in filename or "clip" in filename or "bumper" in filename:
        material = "PETG"
        printer = "Bambu A1 Mini"

    # Arms exception: User list allows PLA+/PETG. 
    # Robak community often debates. PETG can be too flex. PLA-CF is stiff.
    # I will stick to PLA-CF (stiff) for arms unless user wants PETG. 
    # Given the choice, PLA-CF looks cooler and is stiff.
    # But wait, Arms can break.
    # I'll stick to PLA-CF for Arms for now. Body is PETG.
    
    return {
        "Part": name,
        "File": filename,
        "Qty": qty,
        "Material": material,
        "Printer": printer,
        "Comment": rec_mat
    }

print("| Bauteil (User) | Datei (System) | Anzahl | Material (Empfehlung) | Drucker |")
print("|---|---|---|---|---|")
for item in bom:
    job = assign_job(item)
    if job:
        print(f"| {job['Part']} | {job['File']} | {job['Qty']} | **{job['Material']}** | {job['Printer']} |")
    else:
        print(f"| {item[0]} | *Nicht gefunden* | {item[1]} | - | - |")

