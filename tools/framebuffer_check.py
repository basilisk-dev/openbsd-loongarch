"""Verify the GPU fixture's complete host-visible color-bar scanout."""
from PIL import Image


def check_color_bars(capture, output):
    with Image.open(capture) as frame:
        if frame.size != (1280, 800):
            raise RuntimeError(f'unexpected GPU geometry: {frame.size}')
        row = b''.join(bytes(rgb) * 320 for rgb in
                      ((255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)))
        if frame.convert('RGB').tobytes() != row * 800:
            raise RuntimeError('GPU pixel mismatch')
        frame.save(output)
