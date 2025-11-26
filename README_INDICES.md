# GPR Layer Annotation with Thickness Indices

## Summary of Changes

I've added the thickness quality index calculations to your code. The new version includes all 6 indices from your manual analysis:

1. **Severity_Q10**: Median deficiency of worst 10% of measurements
2. **Pct_below_0.95_design**: Percentage below 95% of design thickness
3. **Fuzzy_Index_1**: Output from fuzzy model 1
4. **Mean_thickness_seg**: Mean thickness from GPR measurements
5. **Pct_within_1std**: Percentage within 1 standard deviation
6. **Fuzzy_Index_2**: Output from fuzzy model 2

## Key Changes

### 1. New Function: `calculate_thickness_indices()`

This function:
- Processes each row that has GPR thickness data
- Collects thickness values from all 4 files (GPR_Thk_File_1 through GPR_Thk_File_4)
- Treats these 4 measurements as samples of the same layer
- Calculates all 6 indices
- Adds them as new columns to the dataframe

### 2. Integration into Main Pipeline

The function is called in step 6c of the main pipeline, after:
- GPR depths are attached
- Thickness columns are calculated
- Comparison thickness column is added

### 3. Fuzzy Function Placeholders

**IMPORTANT**: You must replace the placeholder fuzzy functions with your actual implementations.

The placeholders are at the top of the file:
- `fuzzy_thickness_index(input_value1, input_value2, show_results=False)`
- `fuzzy_thickness_kishor_index(input_value1, input_value2, mean, stdv, show_results=False)`

## Important Considerations

### Statistical Power

**Your old approach** had many measurements per section (potentially hundreds or 1200+):
- Each A-scan trace gave a measurement
- Rich statistical analysis was possible

**Your new approach** has only 4 measurements per layer:
- One from each GPR file (_1.txt, _2.txt, _3.txt, _4.txt)
- Limited statistical power
- Indices may be less reliable

### Recommendations

If you need more robust statistics, consider:

1. **Extract more granular data**: Modify the YOLO parsing to preserve multiple measurements per file
   - Currently, if a YOLO file has multiple polygons at different horizontal positions, they're treated as different layers
   - You could group polygons by depth range to identify the same layer at different positions
   - This would give you many more measurements per layer

2. **Aggregate at section level**: Instead of per-layer indices, calculate indices across all layers in a section
   - Combine all thickness measurements from U and M layers
   - Would give you more data points for statistics

3. **Use weighted statistics**: Since you have design thickness, weight measurements by their reliability

## How to Use

1. **Install dependencies**:
```python
pip install pandas numpy openpyxl
```

2. **Add your fuzzy functions**: Replace the placeholder functions at the top of the file with your actual fuzzy logic implementations.

3. **Update paths**: Verify that the paths at the top match your system:
   - `ANNOTATION_DIR`
   - `STRUCT_PATH`
   - `OUT_PATH`
   - `GPR_REPORT_PATH`

4. **Run the script**:
```python
python gpr_layer_annotation_with_indices.py
```

## Output

The Excel file will now have additional columns for each layer with GPR measurements:
- `Severity_Q10`
- `Pct_below_0.95_design`
- `Fuzzy_Index_1`
- `Mean_thickness_seg`
- `Pct_within_1std`
- `Fuzzy_Index_2`

## Example Interpretation

For a U layer (AC) with measurements [28.5, 27.2, 29.1, 28.8] mm and design = 28.7 mm:
- **Mean_thickness_seg** = 28.4 mm
- **Pct_below_0.95_design** = 50% (2 out of 4 below 27.3 mm threshold)
- **Severity_Q10** = deficiency of worst value (27.2 mm)
- **Pct_within_1std** = percentage within ±1 std dev of mean

## Next Steps

If you want to extract more measurements per layer for better statistics, I can help modify the `get_sorted_layer_locations()` and `build_gpr_dataframe()` functions to:
1. Preserve individual polygon measurements instead of averaging
2. Group polygons into layers based on depth clustering
3. Store all measurements for statistical analysis

Let me know if you need this enhancement!
