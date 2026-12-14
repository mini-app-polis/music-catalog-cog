"""Infra's handler names for the three functions, kept working.

mini-app-polis/infra declares the deejay-library, deejay-intake and
deejay-fingerprint functions with the handlers
``deejay_cog.library_worker.lambda_handler``,
``deejay_cog.intake_worker.lambda_handler`` and
``deejay_cog.fingerprint.lambda_handler``. This package keeps those names
working from music-catalog-cog's build until infra points the functions at
``music_catalog_cog``; then it must be deleted. Each module only re-exports
the handler of the module of the same name in :mod:`music_catalog_cog`.
"""
