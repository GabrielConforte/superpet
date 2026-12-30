import os

# Los tests de interfaz corren sin pantalla.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
