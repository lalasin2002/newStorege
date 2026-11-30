from setuptools import Extension, setup
from Cython.Build import cythonize

extension = Extension(
    name="pingo_proxy_maya2024",
    sources=["pingo_proxy_maya2024.py"],
)

setup(
    name="pingo_proxy_maya2024",
    ext_modules=cythonize(
        [extension],
        compiler_directives={
            "language_level": "3",
        },
    ),
)

