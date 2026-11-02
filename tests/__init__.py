# Test package root. This __init__.py exists so pytest imports test modules as
# "tests.m3llm_tools.*" (basedir = repo root) instead of "m3llm_tools.*",
# which would shadow the real m3llm_tools package on sys.path.
