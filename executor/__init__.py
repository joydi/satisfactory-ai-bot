# Lazy imports - pynput braucht X11 Display
# Imports passieren erst wenn die Klassen verwendet werden

__all__ = [
    "KeyboardController",
    "MouseController",
    "SafetyController",
    "EmergencyStop",
    "ActionExecutor"
]

def __getattr__(name):
    """Lazy loading für Module die X11 brauchen."""
    if name == "KeyboardController":
        from .keyboard import KeyboardController
        return KeyboardController
    elif name == "MouseController":
        from .mouse import MouseController
        return MouseController
    elif name == "SafetyController":
        from .safety import SafetyController
        return SafetyController
    elif name == "EmergencyStop":
        from .safety import EmergencyStop
        return EmergencyStop
    elif name == "ActionExecutor":
        from .executor import ActionExecutor
        return ActionExecutor
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
