"""M0 skeleton test for leapsim.measure: module imports and SPEC section 4 functions exist."""

SIGNATURES = {
    "voxel_size_mm": ["scan_dir"],
    "load_landmarks": ["path"],
    "segment_lengths_m": ["landmarks"],
}


def test_measure_imports_and_signatures(check):
    check("measure", SIGNATURES)
