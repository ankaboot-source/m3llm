"""engineer - OpenWebUI plugin for patent exploration & schematics.

Search open patents via EPO OPS, retrieve patent drawings (TIFF -> PNG),
browse the CPC classification tree, and generate Mermaid schematics of
machine architectures. v1 scope: patent search + drawings + CPC + Mermaid.
2D dimensioned CAD drawings (ezdxf) are deferred to v2.
"""

from .engineer import Tools

__all__ = ["Tools"]