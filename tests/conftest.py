import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["VOCALIS_ENGINES"] = "mock"          # tests never need a real model
os.environ["VOCALIS_HOME_DIR"] = tempfile.mkdtemp(prefix="vocalis_test_")
os.environ["VOCALIS_OPEN_BROWSER"] = "off"
