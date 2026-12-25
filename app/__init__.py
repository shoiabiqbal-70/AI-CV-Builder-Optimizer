"""AI CV Builder & Optimizer."""

import os

# Saved interview state may only be read back as plain data, never as code. LangGraph reads this
# setting when it loads, so it has to be set before any other module of the app is imported.
os.environ.setdefault("LANGGRAPH_STRICT_MSGPACK", "true")
