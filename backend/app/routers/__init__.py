from .scripts import router as scripts_router
from .chapters import router as chapters_router
from .episodes import router as episodes_router
from .scenes import router as scenes_router
from .prompt_generators import router as prompt_generators_router
from .characters import router as characters_router
from .llm import router as llm_router
from .audio import router as audio_router

__all__ = [
    "scripts_router", 
    "chapters_router",
    "episodes_router",
    "scenes_router", 
    "prompt_generators_router", 
    "characters_router", 
    "llm_router",
    "audio_router"
]

