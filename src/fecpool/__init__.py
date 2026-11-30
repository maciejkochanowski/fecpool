"""Pooled faecal samples: how many pools, of how many animals, to find parasite eggs."""

__version__ = "1.1.0"

from .core import (ceiling, compare_pool_sizes, detection, excluded_prevalence, plan_detection,
                   pool_detection, pools_needed)
from .method import method_profile
from .pigs import farm_sheet, target_group

__all__ = ["ceiling", "compare_pool_sizes", "detection", "excluded_prevalence", "plan_detection",
           "pool_detection", "pools_needed", "method_profile", "farm_sheet", "target_group", "__version__"]
