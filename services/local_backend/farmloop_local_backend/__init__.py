"""Farm Loop H0 local Supabase-compatible backend.

A small stdlib ``http.server`` service that speaks the subset of the
Supabase Auth (GoTrue) and PostgREST HTTP APIs used by the Flutter app,
executing every table/RPC request against local PostgreSQL as the
``authenticated`` role with a JWT ``sub`` claim so real RLS applies.
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
