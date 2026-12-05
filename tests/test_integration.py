"""Opt-in; ordinary pytest runs never instantiate a real Gemini model."""
import os

import pytest


@pytest.mark.integration
@pytest.mark.skipif(os.getenv("RUN_GEMINI_INTEGRATION") != "1", reason="Set RUN_GEMINI_INTEGRATION=1 to use Gemini API quota")
def test_genuine_gemini_tool_calling():
    from scripts.verify_gemini import verify
    verify()
