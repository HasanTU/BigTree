"""Spatial helpers that are packaged with the Lambda application.

Keep this initializer deliberately small. The old absolute ``spatial.*``
imports referred to a repository-root package that is not included in the
Lambda ZIP, so merely importing ``bigtree.spatial.river_proximity`` failed.
"""

from .river_proximity import calculate_chao_phraya_distance

__all__ = ["calculate_chao_phraya_distance"]
