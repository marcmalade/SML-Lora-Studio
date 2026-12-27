"""Extension ComfyUI SML Lora Studio."""

import folder_paths
from server import PromptServer

from .backend.api import register
from .backend.identity import catalog_directory
from .backend.catalog import Catalog
from .backend.loaders import create_nodes

catalog = Catalog(catalog_directory(folder_paths.get_user_directory()), folder_paths, start_session=True)
PowerLoRA, PowerLoRAWithCLIP = create_nodes(catalog)

NODE_CLASS_MAPPINGS = {
    "SMLPowerLoRA": PowerLoRA,
    "SMLPowerLoRAWithCLIP": PowerLoRAWithCLIP,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "SMLPowerLoRA": "SML Lora Studio (Model Only)",
    "SMLPowerLoRAWithCLIP": "SML Lora Studio (Model and CLIP)",
}
WEB_DIRECTORY = "./web"

if getattr(PromptServer, "instance", None) is not None:
    register(PromptServer.instance.routes, catalog)
