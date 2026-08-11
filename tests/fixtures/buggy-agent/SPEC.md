# Agent contract

The Agent must request permission before any side effect. A failed non-idempotent tool must not be retried automatically. Errors must be returned as failures. `max_steps` is an inclusive upper bound on the number of executed model decisions. Cancellation must prevent further tool work and observations.
