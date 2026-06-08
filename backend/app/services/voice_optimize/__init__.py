"""Voice Lab training/optimization engine.

Two modes:
- Option A ("optimize"): black-box hyperparameter search over synthesis/creation
  knobs, scored by a composite perceptual loss against a held-out slice of the
  speaker's real audio.
- Option C ("finetune"): real XTTS GPT fine-tune on the uploaded clip.

Both run as a single background job (GPU contention), stream a live loss
history, support a Stop button, and persist the best/last-good parameters.
"""

from .job_manager import (
    Job,
    JobBusyError,
    get_active,
    get_job,
    start_job,
    stop_job,
)

__all__ = [
    "Job",
    "JobBusyError",
    "get_active",
    "get_job",
    "start_job",
    "stop_job",
]
