"""Tiny scenes for the examples that every check carries."""

from .scene import Scene

BOX = '<Shape><Appearance><Material diffuseColor="0.5 0.5 0.5"/></Appearance><Box size="1 1 1"/></Shape>'


def snippet(body: str) -> Scene:
    return Scene(f'<X3D profile="Immersive" version="4.0"><Scene>{body}</Scene></X3D>')
