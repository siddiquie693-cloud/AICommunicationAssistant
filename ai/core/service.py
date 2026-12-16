
import logging

from ai.brain.types import BrainPipelineResult, BrainRequest
from ai.core.exceptions import (
    NIRACoreProcessingError,
    NIRACoreValidationError,
)

logger = logging.getLogger(__name__)


class NIRACore:
    """
    Application-level entry point for NIRA AI.
    """

    def __init__(self, brain):
        if brain is None:
            raise NIRACoreValidationError(
                "brain must be provided."
            )

        if not callable(getattr(brain, "process", None)):
            raise NIRACoreValidationError(
                "brain must provide a callable process() method."
            )

        self.brain = brain

    def process(
        self,
        request: BrainRequest,
        *,
        user=None,
    ) -> BrainPipelineResult:
        """
        Process a user request through the NIRA Brain.
        """

        if not isinstance(request, BrainRequest):
            raise NIRACoreValidationError(
                "request must be a BrainRequest."
            )

        logger.info(
            "NIRA Core processing request from source=%s",
            request.source,
        )

        try:
            if user is None:
                result = self.brain.process(request)
            else:

                result = self.brain.process(
                    request,
                    user=user,
                )

        except NIRACoreProcessingError:
            logger.exception(
                "NIRA Core processing failed with a Core processing error."
            )
            raise

        except Exception:
            logger.exception(
                "NIRA Core processing failed with an unexpected error."
            )
            raise

        if not isinstance(result, BrainPipelineResult):
            raise NIRACoreProcessingError(
                "brain.process() must return a BrainPipelineResult."
            )

        logger.info(
            "NIRA Core processing completed successfully.",
        )

        return result

    def approve_action(self, *, user, confirmation_id):
        """
        Delegate confirmation approval to the NIRA Brain.
        """

        if not callable(getattr(self.brain, "approve_action", None)):
            raise NIRACoreValidationError(
                "brain must provide a callable approve_action() method."
            )

        try:
            return self.brain.approve_action(
                user=user,
                confirmation_id=confirmation_id,
            )
        except Exception:
            logger.exception(
                "NIRA Core action approval failed."
            )
            raise