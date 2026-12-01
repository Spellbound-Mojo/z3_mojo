"""Low-level dynamic loader and C FFI bindings to `libz3` (`z3_api.h`)."""

from std.ffi import OwnedDLHandle, c_char, c_int, c_uint
from std.os import getenv
from std.pathlib import Path


comptime Z3_L_FALSE: c_int = -1
comptime Z3_L_UNDEF: c_int = 0
comptime Z3_L_TRUE: c_int = 1


def _open_libz3() raises -> OwnedDLHandle:
    """Locate and dynamically load `libz3` from `Z3_MOJO_LIBRARY`, `$CONDA_PREFIX/lib`, or system paths."""
    var env_path = getenv("Z3_MOJO_LIBRARY", "")
    if env_path != "":
        return OwnedDLHandle(env_path)

    var conda_prefix = getenv("CONDA_PREFIX", "")
    if conda_prefix != "":
        var candidates: List[String] = [
            conda_prefix + "/lib/libz3.so",
            conda_prefix + "/lib/libz3.dylib",
            conda_prefix + "/lib/libz3.so.5",
            conda_prefix + "/lib/libz3.so.4",
        ]
        for i in range(len(candidates)):
            if Path(candidates[i]).exists():
                return OwnedDLHandle(candidates[i])

    var sys_names: List[String] = ["libz3.so", "libz3.so.5", "libz3.so.4", "libz3.dylib"]
    for i in range(len(sys_names)):
        try:
            return OwnedDLHandle(sys_names[i])
        except:
            pass
    raise Error("Failed to locate libz3 shared library; set Z3_MOJO_LIBRARY or install libz3 via Pixi")


struct _Z3ContextState(Movable):
    """Reference-counted owner of both `OwnedDLHandle` and `Z3_context` so `Z3_del_context`
    always runs strictly before unloading `libz3` and strictly after all Solvers/Models drop.
    """

    var lib: OwnedDLHandle
    var ctx: Int

    def __init__(out self, var lib: OwnedDLHandle, ctx: Int):
        self.lib = lib^
        self.ctx = ctx

    def __deinit__(deinit self):
        if self.ctx != 0:
            self.lib.call["Z3_del_context", NoneType](self.ctx)


def _cstr_to_string(ptr: Optional[Pointer[c_char, ImmutAnyOrigin]]) -> String:
    if not ptr:
        return String("")
    return String(unsafe_from_utf8_ptr=ptr.value())
