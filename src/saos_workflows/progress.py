"""Immediate workflow progress in the launching terminal, outside notebook capture."""

from datetime import datetime
import sys


def log_progress(stage, message):
    """Write one flushed progress line to the original process error stream.

    args:
        stage: Producing pipeline or runner name.
        message: Progress or outcome description, without source document contents.
    returns:
        None.
    """
    stream = sys.__stderr__ if sys.__stderr__ is not None else sys.stderr
    print(f"{datetime.now().isoformat(timespec='seconds')} [{stage}] {message}", file=stream, flush=True)
