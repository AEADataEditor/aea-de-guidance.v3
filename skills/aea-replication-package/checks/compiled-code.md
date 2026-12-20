# Check: compiled code (Fortran, C, C++, CUDA)

Load with: `references/code-completeness.md` (section "Compiled code").

Author-written compiled code often comes without build files. The survey lists every folder with compiled source code and the `Makefile` or build script that covers it ("NONE" when there is none), and any executables or object files.

- Every folder with source code needs a `Makefile` or build script (in it or above it) that compiles everything in the right order, with the compiler and version, flags, and libraries (LAPACK, BLAS, OpenMP, MPI). Compiling by hand from README instructions is error-prone, and Fortran module order matters. Missing build files are "must fix".
- The README names the compiler, its version, the libraries, and how to run the build.
- No compiled executables, object files (`.o`, `.mod`), or libraries in the package: they work on one platform only ("must fix"; the authors' own executables are rebuilt from source).
- Source code from others (numerical libraries, toolboxes) is included, with its origin and license.
