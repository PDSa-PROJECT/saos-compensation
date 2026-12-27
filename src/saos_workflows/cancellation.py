"""Cooperative stop requests for one local notebook run."""

from contextlib import contextmanager
from contextvars import ContextVar
from threading import Event


class RunStop:
    """Share a stop request with the worker without interrupting writes."""

    def __init__(self):
        """Initialize an unset stop flag for one run.

        args:
            None.
        returns:
            None.
        """
        self.requested = Event()
        self.observed = False


_STOP = ContextVar("saos_workflow_stop", default=None)


@contextmanager
def stop_scope(stop):
    """Make the notebook's stop flag visible to one local pipeline invocation.

    args:
        stop: Flag owned by the active notebook run.
    returns:
        Context for the local ZenML call and its async extraction tasks.
    """
    token = _STOP.set(stop)
    try:
        yield
    finally:
        _STOP.reset(token)


def check_stop():
    """Stop before new work if the user requested it; do nothing outside a notebook run.

    args:
        None.
    returns:
        None.
    """
    stop = _STOP.get()
    if stop is not None and stop.requested.is_set():
        stop.observed = True
        raise RuntimeError("Stopped by user before continuing the stage.")
