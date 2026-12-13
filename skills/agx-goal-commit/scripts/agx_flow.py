#!/usr/bin/env python3
"""Entry point for the agx-goal skills that do not hold the engine.

Every skill in the family documents the same command, ``python3 scripts/agx_flow.py``.
This file forwards it to the engine inside agx-goal-flow, so the rules live in one place.
"""

import runpy
import sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent.parent / "agx-goal-flow" / "scripts" / "agx_flow.py"

if not ENGINE.is_file():
    sys.exit("找不到流程引擎：%s。agx-goal-flow 要和本技能安装在同一个技能目录下。" % ENGINE)

sys.argv[0] = str(ENGINE)
runpy.run_path(str(ENGINE), run_name="__main__")
