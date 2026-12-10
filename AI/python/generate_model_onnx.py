"""
QUARANTINED SCRIPT: Stub generation moved to tools/dev_stub/generate_stub_onnx.py
Direct overwriting of models/FS-SEG-1.0.0 is prohibited.
"""
import sys
from pathlib import Path

# Add project root to path and delegate to quarantined stub generator
stub_generator = Path(__file__).resolve().parent.parent / "tools" / "dev_stub" / "generate_stub_onnx.py"

if __name__ == "__main__":
    print("⚠️  [NOTICE] generate_model_onnx.py has been quarantined to tools/dev_stub/generate_stub_onnx.py.")
    print("    It only outputs to models/_stub/ and will never overwrite models/FS-SEG-1.0.0.")
    import subprocess
    sys.exit(subprocess.call([sys.executable, str(stub_generator)]))

