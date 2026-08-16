"""Public exception hierarchy used by the command line interface."""


class StardewSaveError(Exception):
    """Base class for expected, user-facing save errors."""


class SaveNotFoundError(StardewSaveError):
    """No plausible full save could be found at the supplied path."""


class SaveFormatError(StardewSaveError):
    """The input is not a supported Stardew Valley save."""


class SaveTooLargeError(StardewSaveError):
    """The compressed or expanded save exceeds the configured safety limit."""

