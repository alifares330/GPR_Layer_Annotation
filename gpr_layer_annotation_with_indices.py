import os
import re
import numpy as np
import pandas as pd

# =============================================================================
# --- User-defined paths and settings ---
# =============================================================================

# Folder with YOLO segmentation annotation .txt files
ANNOTATION_DIR = r"C:\Users\Ali Fares\OneDrive\Pavement\Manuscripts\Paper 3 - Layer Thickness Fuzzy\Data\Full_Data_Analysis\revised_segmentation_annotation"

# Structural thickness/dielectric file
STRUCT_PATH = r"C:\Users\Ali Fares\OneDrive\Pavement\Manuscripts\Paper 3 - Layer Thickness Fuzzy\Data\Full_Data_Analysis\Updated_Pavement_Structure_1_4.xlsx"

# Final output Excel (with AC + AR sheets, including thickness)
OUT_PATH = r"C:\Users\Ali Fares\OneDrive\Pavement\Manuscripts\Paper 3 - Layer Thickness Fuzzy\Data\Full_Data_Analysis\Updated_Pavement_Structure_1_4_with_GPR_AC_AR_thk.xlsx"

# (Optional) path to also save the intermediate layer-location report
GPR_REPORT_PATH = r"C:\Users\Ali Fares\OneDrive\Pavement\Manuscripts\Paper 3 - Layer Thickness Fuzzy\Data\Full_Data_Analysis\report_results_updated02\layer_location_report.xlsx"

TOT_COL = "Total Thickness"  # name as in your Excel

POSSIBLE_INDICES = [1, 2, 3, 4]   # subfile indices: _1.txt, _2.txt, etc.
THRESHOLD = 25.0                  # max allowed difference between Cumulative_Samples and GPR depth

# GPR depth columns
LOC_COLS = ["File_1", "File_2", "File_3", "File_4"]
# Depth columns in structural table
OUT_COLS = ["GPR_File_1", "GPR_File_2", "GPR_File_3", "GPR_File_4"]
FILE_TO_OUTCOL = dict(zip(LOC_COLS, OUT_COLS))
# Thickness columns we will add
THK_COLS = ["GPR_Thk_File_1", "GPR_Thk_File_2", "GPR_Thk_File_3", "GPR_Thk_File_4"]

# GPR acquisition parameters
TIME_RANGE_NS = 20.0  # total twtt window in ns
N_SAMPLES = 256
DT_NS = TIME_RANGE_NS / N_SAMPLES      # ns per sample
C0_M_PER_NS = 0.299792458              # speed of light ~ 0.3 m/ns


# =============================================================================
# --- Fuzzy Logic Functions (PLACEHOLDER - YOU MUST IMPORT YOUR ACTUAL FUNCTIONS) ---
# =============================================================================

def fuzzy_thickness_index(input_value1, input_value2, show_results=False):
    """
    PLACEHOLDER: Replace this with your actual fuzzy_thickness_index function.

    Parameters:
    - input_value1: Percentage below 0.95 * design thickness
    - input_value2: Severity considering first quartile
    - show_results: whether to display intermediate results

    Returns:
    - Fuzzy index value (0-100 scale typically)
    """
    # Temporary simple implementation - REPLACE WITH YOUR ACTUAL FUNCTION
    # This is just a weighted average as a placeholder
    return (input_value1 + input_value2) / 2


def fuzzy_thickness_kishor_index(input_value1, input_value2, mean, stdv, show_results=False):
    """
    PLACEHOLDER: Replace this with your actual fuzzy_thickness_kishor_index function.

    Parameters:
    - input_value1: Mean thickness of segment
    - input_value2: Percentage within 1 standard deviation
    - mean: Overall mean thickness
    - stdv: Overall standard deviation
    - show_results: whether to display intermediate results

    Returns:
    - Fuzzy index value (0-100 scale typically)
    """
    # Temporary simple implementation - REPLACE WITH YOUR ACTUAL FUNCTION
    # This is just a weighted average as a placeholder
    deviation_pct = abs(input_value1 - mean) / mean * 100 if mean > 0 else 0
    return (input_value2 - deviation_pct) / 2


# =============================================================================
# --- Helper functions: parse YOLO → GPR table ---
# =============================================================================

def find_unique_base_names(directory, possible_indices):
    """
    Scans a directory to find unique base names from files ending in _[index].txt.
    E.g. 010101AC_1.txt → base name "010101AC".
    """
    base_names = set()
    indices_pattern = "|".join(map(str, possible_indices))
    pattern = re.compile(rf"(.+)_({indices_pattern})\.txt$")
    for filename in os.listdir(directory):
        match = pattern.match(filename)
        if match:
            base_names.add(match.group(1))
    print(f"Found {len(base_names)} unique base names to process.")
    return sorted(list(base_names))


def get_sorted_layer_locations(file_path):
    """
    Parses a YOLO polygon file to get the average vertical location of each layer.
    Returns a sorted list of locations (0–255 sample index), from top to bottom.
    """
    locations = []
    with open(file_path, "r") as f:
        for line in f:
            parts = [float(p) for p in line.strip().split()]
            if len(parts) < 3:
                continue
            # y-coordinates: every second value after class id: x1, y1, x2, y2, ...
            y_coords = parts[2::2]
            avg_y_norm = float(np.mean(y_coords))   # normalized 0–1
            locations.append(avg_y_norm * N_SAMPLES)  # convert to 0–256 sample index

    return sorted(locations)


def build_gpr_dataframe(annotation_dir, possible_indices):
    """
    From YOLO annotation .txt files, build a long GPR table:
      Base Name, Layers, File_1..File_4
    Values are numeric depths (sample index).
    """
    report_rows = []

    base_names = find_unique_base_names(annotation_dir, possible_indices)

    for base_name in base_names:
        print(f"Processing base name: {base_name}")
        file_locations = {}
        max_layers_found = 0

        for idx in possible_indices:
            file_path = os.path.join(annotation_dir, f"{base_name}_{idx}.txt")
            if os.path.exists(file_path):
                locs = get_sorted_layer_locations(file_path)
                file_locations[idx] = locs
                max_layers_found = max(max_layers_found, len(locs))

        if max_layers_found == 0:
            print("  - No layers found in any subfiles. Skipping.")
            continue

        # one row per layer index
        for layer_idx in range(max_layers_found):
            row = {
                "Base Name": base_name,
                "Layers": f"Layer {layer_idx + 1}",
            }
            for idx in possible_indices:
                col_name = f"File_{idx}"
                if idx in file_locations and layer_idx < len(file_locations[idx]):
                    row[col_name] = float(file_locations[idx][layer_idx])
                else:
                    row[col_name] = np.nan
            report_rows.append(row)

    if not report_rows:
        raise RuntimeError("No GPR data found in annotation directory.")

    df_gpr = pd.DataFrame(report_rows)
    df_gpr = df_gpr.sort_values(["Base Name", "Layers"]).reset_index(drop=True)

    # forward-fill Base Name (Layer 2, 3, etc.)
    df_gpr["Base Name"] = df_gpr["Base Name"].ffill()

    return df_gpr


# =============================================================================
# --- Helper: attach GPR depths to structural table ---
# =============================================================================

def attach_gpr(struct_df: pd.DataFrame, gpr_df: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """
    For a given structural dataframe and a subset of GPR rows (AC or AR),
    match each interface (I, U, M) to closest GPR depth per file, within threshold.
    Returns a new dataframe with GPR_File_1..4 columns filled.
    """
    df = struct_df.copy()

    # reset output columns
    for col in OUT_COLS:
        df[col] = np.nan

    # Build candidates: (UNIQUE_ID, File_n) -> list of depths
    candidates = {}

    for _, row in gpr_df.iterrows():
        uid = int(row["UNIQUE_ID"])
        for file_col in LOC_COLS:
            if file_col not in gpr_df.columns:
                continue
            v = row[file_col]
            if pd.notna(v):
                key = (uid, file_col)
                candidates.setdefault(key, []).append(float(v))

    for key in candidates:
        candidates[key].sort()

    # Match by section
    valid_struct = df.dropna(subset=["UNIQUE_ID"])
    for uid, df_sec in valid_struct.groupby("UNIQUE_ID"):
        uid_int = int(uid)
        df_sec_sorted = df_sec.sort_values("Cumulative_Samples")

        I_depth = df_sec_sorted.loc[df_sec_sorted["Layer Category"] == "I", "Cumulative_Samples"].min()
        U_depth = df_sec_sorted.loc[df_sec_sorted["Layer Category"] == "U", "Cumulative_Samples"].min()

        for idx, row in df_sec_sorted.iterrows():
            cs_val = row["Cumulative_Samples"]
            cat = str(row.get("Layer Category", "")).strip().upper()

            if pd.isna(cs_val):
                continue

            for file_col in LOC_COLS:
                pool_key = (uid_int, file_col)
                pool = candidates.get(pool_key, [])
                if not pool:
                    continue

                # filter pool by layer category
                if cat == "I":
                    candidate_vals = pool[:]
                elif cat == "U":
                    if pd.notna(I_depth):
                        candidate_vals = [v for v in pool if v > I_depth]
                    else:
                        candidate_vals = pool[:]
                elif cat == "M":
                    if pd.notna(U_depth):
                        candidate_vals = [v for v in pool if v > U_depth]
                    elif pd.notna(I_depth):
                        candidate_vals = [v for v in pool if v > I_depth]
                    else:
                        candidate_vals = pool[:]
                else:
                    # ignore 'L' / others
                    continue

                if not candidate_vals:
                    continue

                best_val = min(candidate_vals, key=lambda v: abs(v - cs_val))
                best_diff = abs(best_val - cs_val)

                if best_diff <= threshold:
                    out_col = FILE_TO_OUTCOL[file_col]
                    df.at[idx, out_col] = best_val
                    pool.remove(best_val)
                    candidates[pool_key] = pool

    return df


# =============================================================================
# --- Helper: infill missing interface depths across files (scenario 1) ---
# =============================================================================

def infill_interface_depths(df: pd.DataFrame) -> pd.DataFrame:
    """
    For each row (same UNIQUE_ID & layer), if some GPR_File_k are missing but
    at least one file has a value, fill NaNs with the mean of available values.
    """
    df = df.copy()
    for idx, row in df.iterrows():
        vals = row[OUT_COLS]
        non_nan = vals[vals.notna()]
        if len(non_nan) == 0:
            continue
        fill_val = non_nan.mean()
        for col in OUT_COLS:
            if pd.isna(row[col]):
                df.at[idx, col] = fill_val
    return df


# =============================================================================
# --- Helper: add thickness columns using GPR depths & dielectric ---
# =============================================================================

def add_thickness_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds GPR_Thk_File_1..4 columns:
      - For 'U' layers: thickness between I and U using epsilon_U
      - For 'M' layers: thickness between U and M using epsilon_M
      - Scenario 2: if U is missing in ALL files but I and M exist, for that file:
          compute combined (AC + base) thickness between I and M using
          an effective dielectric: eps_eff weighted by REPR_THICKNESS of AC and base.
        This combined thickness is stored in the M row.
    """
    df = df.copy()

    # Initialize thickness columns
    for col in THK_COLS:
        df[col] = np.nan

    # Work per section
    valid = df.dropna(subset=["UNIQUE_ID"])
    for uid, g in valid.groupby("UNIQUE_ID"):
        g = g.sort_values("Cumulative_Samples")
        # indices of layer categories
        I_rows = g[g["Layer Category"] == "I"]
        U_rows = g[g["Layer Category"] == "U"]
        M_rows = g[g["Layer Category"] == "M"]

        if I_rows.empty:
            continue

        I_row = I_rows.iloc[0]
        I_idx = I_row.name

        U_row = U_rows.iloc[0] if not U_rows.empty else None
        M_row = M_rows.iloc[0] if not M_rows.empty else None

        # layer dielectrics & design thicknesses (from structural table)
        eps_U = None
        eps_M = None
        t_U_design = None
        t_M_design = None

        if U_row is not None:
            eps_U = U_row.get("Comprehensive_Dielectric_Constant", np.nan)
            t_U_design = U_row.get("REPR_THICKNESS", np.nan)
        if M_row is not None:
            eps_M = M_row.get("Comprehensive_Dielectric_Constant", np.nan)
            t_M_design = M_row.get("REPR_THICKNESS", np.nan)

        # For each file (1–4)
        for file_idx, (depth_col, thk_col) in enumerate(zip(OUT_COLS, THK_COLS), start=1):
            depth_I = I_row.get(depth_col, np.nan)
            depth_U = U_row.get(depth_col, np.nan) if U_row is not None else np.nan
            depth_M = M_row.get(depth_col, np.nan) if M_row is not None else np.nan

            # --- U layer thickness: between I and U ---
            if (
                U_row is not None
                and pd.notna(depth_I)
                and pd.notna(depth_U)
                and pd.notna(eps_U)
            ):
                d_samples = depth_U - depth_I
                twtt_ns = d_samples * DT_NS
                thk_m = C0_M_PER_NS * twtt_ns / (2.0 * np.sqrt(eps_U))
                thk_mm = thk_m * 1000
                df.at[U_row.name, thk_col] = thk_mm

            # --- M layer thickness ---
            if M_row is None:
                continue

            # Case A: we have U for this file → normal thickness between U and M
            if (
                pd.notna(depth_U)
                and pd.notna(depth_M)
                and pd.notna(eps_M)
            ):
                d_samples = depth_M - depth_U
                twtt_ns = d_samples * DT_NS
                thk_m = C0_M_PER_NS * twtt_ns / (2.0 * np.sqrt(eps_M))
                thk_mm = thk_m*1000
                df.at[M_row.name, thk_col] = thk_mm

            # Case B (scenario 2):
            # U is missing in ALL files AND for this file depth_I & depth_M exist,
            # and we have design thickness + dielectrics for U & M.
            if (
                (U_row is not None)
                and np.all(pd.isna(U_row[OUT_COLS]))     # U missing in all files
                and pd.isna(depth_U)                     # still missing in this file
                and pd.notna(depth_I)
                and pd.notna(depth_M)
                and pd.notna(eps_U)
                and pd.notna(eps_M)
                and pd.notna(t_U_design)
                and pd.notna(t_M_design)
            ):
                # effective dielectric (thickness-weighted)
                eps_eff = (eps_U * t_U_design + eps_M * t_M_design) / (t_U_design + t_M_design)

                d_samples = depth_M - depth_I
                twtt_ns = d_samples * DT_NS
                thk_m = C0_M_PER_NS * twtt_ns / (2.0 * np.sqrt(eps_eff))
                thk_mm = thk_m*1000

                # store combined (AC+base) thickness in M row for this file
                df.at[M_row.name, thk_col] = thk_mm

    return df


def add_comparison_thickness_column(df: pd.DataFrame,
                                    tot_col: str = TOT_COL,
                                    thk_cols=THK_COLS,
                                    new_col_name: str = "Total_Thickness_for_Comp"
                                    ) -> pd.DataFrame:
    """
    Create a new column with design thickness to compare 'apple to apple' with GPR thickness.

    Logic per UNIQUE_ID (sorted by Cumulative_Samples):
      - Start an accumulator = 0.
      - For each row:
          * If Layer Category in {I, L}: new_col = 0, and reset accumulator on I.
          * Else (U, M, etc.):
              - has_gpr = any non-NaN in thk_cols.
              - If has_gpr:
                  - If accumulator > 0:
                        new_col = accumulator + this row's Total Thickness
                        accumulator = 0
                  - Else:
                        new_col = this row's Total Thickness
              - If not has_gpr:
                  - If Total Thickness > 0: accumulator += Total Thickness; new_col = 0
                  - Else: new_col = 0
      - Any leftover accumulator at the end of the group is dropped (no GPR to anchor it).
    """
    df = df.copy()
    df[new_col_name] = 0.0  # initialise with zeros

    if "UNIQUE_ID" not in df.columns:
        # nothing to group by, just return zeros
        return df

    # Work per section
    valid = df.dropna(subset=["UNIQUE_ID"])
    for uid, g in valid.groupby("UNIQUE_ID"):
        # sort in depth order
        g_sorted = g.sort_values("Cumulative_Samples")
        acc = 0.0

        for idx, row in g_sorted.iterrows():
            cat = str(row.get("Layer Category", "")).strip().upper()
            tot_val = row.get(tot_col, np.nan)
            has_gpr = row[thk_cols].notna().any()

            # Interfaces/boundaries: follow your example -> always 0
            if cat in ["I", "L"]:
                df.at[idx, new_col_name] = 0.0
                if cat == "I":
                    acc = 0.0  # reset accumulator at the top of a structure
                continue

            # U / M / other structural layers
            if has_gpr:
                # If there is some unassigned thickness from previous layers,
                # combine it with the current one.
                base_thk = tot_val if pd.notna(tot_val) else 0.0
                if acc > 0:
                    df.at[idx, new_col_name] = acc + base_thk
                    acc = 0.0
                else:
                    df.at[idx, new_col_name] = base_thk
            else:
                # No GPR thickness for this layer
                if pd.notna(tot_val) and tot_val > 0:
                    # store to accumulate with next layer that has GPR thickness
                    acc += float(tot_val)
                    df.at[idx, new_col_name] = 0.0
                else:
                    df.at[idx, new_col_name] = 0.0

        # Any remaining acc at the end of this UNIQUE_ID is ignored
        # (no GPR thickness to attach it to)

    return df


# =============================================================================
# --- NEW: Calculate thickness quality indices ---
# =============================================================================

def calculate_thickness_indices(df: pd.DataFrame,
                                thk_cols=THK_COLS,
                                comp_thk_col="Total_Thickness_for_Comp") -> pd.DataFrame:
    """
    Calculate thickness quality indices for layers with GPR measurements.

    Treats the 4 file columns (File_1 through File_4) as measurements of the same layer.
    For each row with GPR thickness data, calculates:
    - Severity_Q10: severity considering first quartile (median deficiency of worst 10%)
    - Pct_below_0.95_design: percentage of measurements below 95% of design thickness
    - Fuzzy_Index_1: output from fuzzy_thickness_index function
    - Mean_thickness_seg: mean of GPR thickness measurements
    - Pct_within_1std: percentage of measurements within 1 std dev of mean
    - Fuzzy_Index_2: output from fuzzy_thickness_kishor_index function

    NOTE: With only 4 measurements per layer (one from each file), statistics will be
    less robust than with hundreds of measurements. Consider extracting more granular
    data from YOLO annotations if more statistical power is needed.
    """
    df = df.copy()

    # Initialize new columns
    new_cols = ['Severity_Q10', 'Pct_below_0.95_design', 'Fuzzy_Index_1',
                'Mean_thickness_seg', 'Pct_within_1std', 'Fuzzy_Index_2']
    for col in new_cols:
        df[col] = np.nan

    # Process each row that has GPR thickness data
    for idx, row in df.iterrows():
        # Collect non-NaN thickness values from the 4 files
        thickness_values = row[thk_cols].dropna().values

        if len(thickness_values) == 0:
            continue

        # Get design thickness for comparison
        design_thickness = row.get(comp_thk_col, np.nan)
        if pd.isna(design_thickness) or design_thickness == 0:
            continue

        # Calculate basic statistics
        mean_thickness = np.mean(thickness_values)
        std_thickness = np.std(thickness_values) if len(thickness_values) > 1 else 0.0

        # --- Fuzzy Model 1 calculations ---
        # Percentage below 95% of design
        thickness_threshold = 0.95 * design_thickness
        n_below_threshold = np.sum(thickness_values < thickness_threshold)
        pct_below_threshold = 100.0 * n_below_threshold / len(thickness_values)

        # Severity considering worst 10% (first quartile)
        # With 4 measurements, 10% = at least 1 measurement
        n_worst = max(1, int(len(thickness_values) * 0.10))
        worst_values = np.sort(thickness_values)[:n_worst]
        deficiencies = 100.0 * (design_thickness - worst_values) / design_thickness
        severity_q10 = max(np.median(deficiencies), 0.0)

        # Store values
        df.at[idx, 'Severity_Q10'] = severity_q10
        df.at[idx, 'Pct_below_0.95_design'] = pct_below_threshold
        df.at[idx, 'Mean_thickness_seg'] = mean_thickness

        # Calculate fuzzy index 1
        try:
            fuzzy_1 = fuzzy_thickness_index(
                input_value1=pct_below_threshold,
                input_value2=severity_q10,
                show_results=False
            )
            df.at[idx, 'Fuzzy_Index_1'] = fuzzy_1
        except Exception as e:
            # If fuzzy function fails or not properly defined, skip
            print(f"Warning: fuzzy_thickness_index failed for row {idx}: {e}")
            pass

        # --- Fuzzy Model 2 calculations ---
        if std_thickness > 0:
            # Percentage within 1 standard deviation
            lower_bound = mean_thickness - std_thickness
            upper_bound = mean_thickness + std_thickness
            within_1std = np.sum((thickness_values >= lower_bound) & (thickness_values <= upper_bound))
            pct_within_1std = 100.0 * within_1std / len(thickness_values)
        else:
            # All values are the same (or only 1 value)
            pct_within_1std = 100.0

        df.at[idx, 'Pct_within_1std'] = pct_within_1std

        # Calculate fuzzy index 2
        try:
            fuzzy_2 = fuzzy_thickness_kishor_index(
                input_value1=mean_thickness,
                input_value2=pct_within_1std,
                mean=mean_thickness,  # in this context, segment mean = overall mean
                stdv=std_thickness,
                show_results=False
            )
            df.at[idx, 'Fuzzy_Index_2'] = fuzzy_2
        except Exception as e:
            # If fuzzy function fails or not properly defined, skip
            print(f"Warning: fuzzy_thickness_kishor_index failed for row {idx}: {e}")
            pass

    return df


# =============================================================================
# --- Main pipeline: YOLO → GPR → attach to structural (AC & AR) ---
# =============================================================================

def main():
    # 1) Build GPR table in memory from YOLO annotations
    df_gpr = build_gpr_dataframe(ANNOTATION_DIR, POSSIBLE_INDICES)

    # (optional) save intermediate report
    if GPR_REPORT_PATH:
        os.makedirs(os.path.dirname(GPR_REPORT_PATH), exist_ok=True)
        df_gpr.set_index(["Base Name", "Layers"]).to_excel(GPR_REPORT_PATH)
        print(f"Intermediate GPR report saved to: {GPR_REPORT_PATH}")

    # 2) Extract numeric UNIQUE_ID and suffix (AC / AR)
    code_series = df_gpr["Base Name"].astype(str).str.extract(r"(\d+)")[0]
    df_gpr["UNIQUE_ID"] = pd.to_numeric(code_series, errors="coerce")
    df_gpr = df_gpr.dropna(subset=["UNIQUE_ID"]).copy()
    df_gpr["UNIQUE_ID"] = df_gpr["UNIQUE_ID"].astype(int)

    df_gpr["Suffix"] = df_gpr["Base Name"].astype(str).str.extract(r"([A-Za-z]+)$")[0].str.upper()

    # ensure numeric depths
    for c in LOC_COLS:
        if c in df_gpr.columns:
            df_gpr[c] = pd.to_numeric(df_gpr[c], errors="coerce")

    df_gpr_ac = df_gpr[df_gpr["Suffix"] == "AC"].copy()
    df_gpr_ar = df_gpr[df_gpr["Suffix"] == "AR"].copy()

    print(f"GPR rows: total={len(df_gpr)}, AC={len(df_gpr_ac)}, AR={len(df_gpr_ar)}")

    # 3) Load structural table
    df_struct = pd.read_excel(STRUCT_PATH)

    id_cols = ["STATE_CODE", "STATE_CODE_EXP", "SHRP_ID", "UNIQUE_ID", "CONSTRUCTION_NO"]
    for col in id_cols:
        if col in df_struct.columns:
            df_struct[col] = df_struct[col].ffill()

    df_struct["UNIQUE_ID"] = pd.to_numeric(df_struct["UNIQUE_ID"], errors="coerce")
    df_struct["Cumulative_Samples"] = pd.to_numeric(df_struct["Cumulative_Samples"], errors="coerce")

    # 4) Attach AC and AR depths
    df_struct_ac = attach_gpr(df_struct, df_gpr_ac, THRESHOLD)
    df_struct_ar = attach_gpr(df_struct, df_gpr_ar, THRESHOLD)

    # 5) Infill missing interface depths across files (scenario 1)
    df_struct_ac = infill_interface_depths(df_struct_ac)
    df_struct_ar = infill_interface_depths(df_struct_ar)

    # 6a) Add thickness columns using GPR + dielectrics (including scenario 2)
    df_struct_ac = add_thickness_columns(df_struct_ac)
    df_struct_ar = add_thickness_columns(df_struct_ar)

    # 6b) Add comparison-thickness column ("apple to apple" with GPR)
    df_struct_ac = add_comparison_thickness_column(df_struct_ac)
    df_struct_ar = add_comparison_thickness_column(df_struct_ar)

    # 6c) NEW: Calculate thickness quality indices
    print("\nCalculating thickness quality indices...")
    df_struct_ac = calculate_thickness_indices(df_struct_ac)
    df_struct_ar = calculate_thickness_indices(df_struct_ar)

    # 7) Save to Excel with two sheets
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with pd.ExcelWriter(OUT_PATH) as writer:
        df_struct_ac.to_excel(writer, sheet_name="AC", index=False)
        df_struct_ar.to_excel(writer, sheet_name="AR", index=False)

    print(f"Saved AC + AR workbook to: {OUT_PATH}")

    # quick check for your example UID
    uid_check = 10101
    if (df_struct_ac["UNIQUE_ID"] == uid_check).any():
        print("\nAC view for UID", uid_check)
        print(
            df_struct_ac[df_struct_ac["UNIQUE_ID"] == uid_check][
                ["UNIQUE_ID", "Cumulative_Samples", "Layer Category"]
                + OUT_COLS
                + THK_COLS
                + ['Severity_Q10', 'Pct_below_0.95_design', 'Fuzzy_Index_1',
                   'Mean_thickness_seg', 'Pct_within_1std', 'Fuzzy_Index_2']
            ]
        )
    if (df_struct_ar["UNIQUE_ID"] == uid_check).any():
        print("\nAR view for UID", uid_check)
        print(
            df_struct_ar[df_struct_ar["UNIQUE_ID"] == uid_check][
                ["UNIQUE_ID", "Cumulative_Samples", "Layer Category"]
                + OUT_COLS
                + THK_COLS
                + ['Severity_Q10', 'Pct_below_0.95_design', 'Fuzzy_Index_1',
                   'Mean_thickness_seg', 'Pct_within_1std', 'Fuzzy_Index_2']
            ]
        )


if __name__ == "__main__":
    main()
