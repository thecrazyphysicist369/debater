"""Shared CUDA vs CPU resolution for TTS stacks."""
import torch

from .runtime_log import log_event


def resolve_torch_device() -> str:
    """Return 'cuda' only if PyTorch can execute a trivial kernel on device 0; else 'cpu'."""
    if not torch.cuda.is_available():
        return "cpu"

    diag = ""
    try:
        name = torch.cuda.get_device_name(0)
        cap = torch.cuda.get_device_capability(0)
        diag = f" device={name!r} compute_capability={cap}"
    except Exception:
        pass

    try:
        x = torch.tensor([1.0], device="cuda")
        _ = x * 2
        return "cuda"
    except Exception as e:
        err = str(e).strip()
        if len(err) > 280:
            err = err[:280] + "…"

        # Missing kernels for this GPU build (e.g. RTX 50 / sm_120 vs older cu121 wheels).
        fix = (
            " Fix: from project root run scripts\\install_torch_cu128.bat (backend venv). "
            "If it still fails, run scripts\\install_torch_nightly_cu128.bat — "
            "nightly cu128 wheels often add Blackwell support before stable."
        )
        if "no kernel image" in err.lower():
            fix = (
                " PyTorch build has no CUDA kernels for this GPU architecture." + fix
            )

        log_event(
            "torch.cuda.incompatible",
            f"CUDA kernel test failed{diag}. {err} Falling back to CPU.{fix}",
            level="warning",
        )
        return "cpu"
