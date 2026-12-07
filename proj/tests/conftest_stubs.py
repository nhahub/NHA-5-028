"""Stub the Databricks driver / dotenv so tests run without them installed."""
import sys, types

if "databricks" not in sys.modules:
    try:
        import databricks.sql  # noqa
    except ImportError:
        pkg = types.ModuleType("databricks"); sql = types.ModuleType("databricks.sql")
        sql.connect = lambda **kw: (_ for _ in ()).throw(RuntimeError("no DB in tests"))
        pkg.sql = sql
        sys.modules["databricks"], sys.modules["databricks.sql"] = pkg, sql
try:
    import dotenv  # noqa
except ImportError:
    m = types.ModuleType("dotenv"); m.load_dotenv = lambda *a, **k: None
    sys.modules["dotenv"] = m

try:
    import streamlit  # noqa
except ImportError:
    st_stub = types.ModuleType("streamlit")
    st_stub.cache_resource = lambda f: f
    st_stub.session_state = {}
    sys.modules["streamlit"] = st_stub
