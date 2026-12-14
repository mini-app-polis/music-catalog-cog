"""The deejay-library function's handler, under the name infra gives it.

Keeps infra's handler ``deejay_cog.library_worker.lambda_handler`` working until
infra points the function at ``music_catalog_cog.library_worker.lambda_handler``;
then this module (and the ``deejay_cog`` package) must be deleted.
"""

from music_catalog_cog.library_worker import lambda_handler

__all__ = ["lambda_handler"]
