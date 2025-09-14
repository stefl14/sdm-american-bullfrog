"""SDM (Species Distribution Modeling) package for NatureMetrics."""

# Make key functions available at package level for convenience
from sdm.data import (
    filter_records,
    grid_block_ids,
    kmeans_block_ids,
    load_data,
    spatial_thin_grid_fast,
    summarize_counts,
)
from sdm.earth_engine import (
    assemble_tri_source,
    raster_to_feature_vector,
    save_tri_source_csv,
)
from sdm.features import add_worldcover_onehots, worldcover_value_counts
from sdm.modeling import (
    ColumnGate,
    DynamicPreprocessor,
    KSSelector,
    VIFSelector,
    drop_low_ks_features,
    ks_feature_screen,
    make_numeric_only_pipeline,
)
from sdm.visualization import (
    filter_variables_by_vif,
    plot_correlation_heatmap,
    plot_presence_hexbin,
    plot_uncertainty_histogram,
    plot_year_histogram,
)

__all__ = [
    # Data functions
    "load_data",
    "filter_records",
    "summarize_counts",
    "spatial_thin_grid_fast",
    "grid_block_ids",
    "kmeans_block_ids",
    # Earth Engine functions
    "assemble_tri_source",
    "save_tri_source_csv",
    "raster_to_feature_vector",
    # Feature engineering
    "add_worldcover_onehots",
    "worldcover_value_counts",
    # Modeling
    "ks_feature_screen",
    "drop_low_ks_features",
    "ColumnGate",
    "KSSelector",
    "VIFSelector",
    "DynamicPreprocessor",
    "make_numeric_only_pipeline",
    # Visualization
    "plot_year_histogram",
    "plot_uncertainty_histogram",
    "plot_presence_hexbin",
    "plot_correlation_heatmap",
    "filter_variables_by_vif",
]
