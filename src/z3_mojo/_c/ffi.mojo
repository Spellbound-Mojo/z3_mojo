"""Runtime support for generated Z3 bindings: library discovery, C strings,
NULL pointers, checked integer conversions, and optional call tracing.

The raw layer (`raw.mojo`, generated) loads `libz3` once per process,
resolves every Z3 C API symbol once, and converts Z3 context error codes
into Mojo `Error`s.
"""

from std.os import getenv
from std.os.path import dirname, exists
from std.sys import CompilationTarget, get_defined_string, is_defined

comptime Ptr = Pointer[NoneType, MutUntrackedOrigin]
"""Opaque Z3 C handle (`Z3_context`, `Z3_ast`, `Z3_solver`, ...)."""

comptime CChars = Pointer[Int8, MutUntrackedOrigin]
"""A `const char*` passed to or returned by Z3."""

comptime TRACE_DEFINE = "Z3_MOJO_TRACE"
"""Build with `-D Z3_MOJO_TRACE=<file>` to record every Z3 C function called."""

comptime LIBRARY_ENV = "Z3_MOJO_LIBRARY"


def library_path() raises -> String:
    """Locate `libz3` in deterministic order.

    1. `$Z3_MOJO_LIBRARY` (explicit path override)
    2. `$CONDA_PREFIX/lib/z3_mojo/lib/libz3.{so,dylib}` (packaged conda layout)
    3. `third_party/z3/bin/libz3.{so,dylib}` (development checkout from `pixi run fetch`)
    4. `$CONDA_PREFIX/lib/libz3.{so,dylib}` (installed conda-forge `libz3` fallback)
    """
    comptime file = "libz3.dylib" if CompilationTarget.is_macos() else "libz3.so"
    var explicit = getenv(LIBRARY_ENV)
    if explicit.byte_length() > 0:
        if not exists(explicit):
            raise Error("z3_mojo: " + LIBRARY_ENV + " points to missing file: " + explicit)
        return explicit
    var prefix = getenv("CONDA_PREFIX")
    if prefix.byte_length() > 0:
        var packaged = prefix + "/lib/z3_mojo/lib/" + file
        if exists(packaged):
            return packaged
    var dev = "third_party/z3/bin/" + file
    if exists(dev):
        return dev
    if prefix.byte_length() > 0:
        var conda_lib = prefix + "/lib/" + file
        if exists(conda_lib):
            return conda_lib
    raise Error(
        "z3_mojo: " + file + " not found; set " + LIBRARY_ENV + " or run `pixi run fetch`"
    )


def c_bytes(s: String) raises -> List[Int8]:
    """Return a NUL-terminated byte buffer for passing as `const char*`.

    Rejects embedded NUL bytes instead of letting C silently truncate the string.
    """
    var bytes = s.as_bytes()
    if UInt8(0) in bytes:
        raise Error("z3_mojo: embedded NUL in a C string argument")
    var out = List[Int8](capacity=len(bytes) + 1)
    out.extend(Span(unsafe_ptr=bytes.unsafe_ptr().unsafe_bitcast[Int8](), length=len(bytes)))
    out.append(0)
    return out^


def to_string(p: CChars) raises -> String:
    """Copy a NUL-terminated C string into an owned Mojo `String`.

    Z3 strings are only valid until the next Z3 API call on the same context,
    so every returned string is copied immediately. Returns `""` for NULL.
    """
    if is_null(p):
        return String("")
    var i = 0
    while p[unsafe_offset=i] != 0:
        i += 1
    return String(from_utf8=Span(unsafe_ptr=p.unsafe_bitcast[UInt8](), length=i))


def null[T: AnyType]() -> Pointer[T, MutUntrackedOrigin]:
    """Construct a NULL pointer for C parameters that Z3 accepts as NULL."""
    var none = Optional[Pointer[T, MutUntrackedOrigin]](None)
    return Pointer(to=none).unsafe_bitcast[Pointer[T, MutUntrackedOrigin]]()[]


def is_null[T: AnyType](p: Pointer[T, MutUntrackedOrigin]) -> Bool:
    """Return True iff `p` is NULL."""
    return p == null[T]()


def to_c_int32(value: Int) raises -> Int32:
    """Convert to C `int` (`Int32`), raising if out of range."""
    if value < -2147483648 or value > 2147483647:
        raise Error("z3_mojo: " + String(value) + " is out of range for int32")
    return Int32(value)


def to_c_uint32(value: Int) raises -> UInt32:
    """Convert to C `unsigned` (`UInt32`), raising if out of range."""
    if value < 0 or value > 4294967295:
        raise Error("z3_mojo: " + String(value) + " is out of range for uint32")
    return UInt32(value)


@always_inline
def trace(function: StaticString):
    """Optionally append called Z3 C API function name when compiled with `-D Z3_MOJO_TRACE=<file>`."""
    comptime if is_defined[TRACE_DEFINE]():
        try:
            with open(get_defined_string[TRACE_DEFINE](), "a") as file:
                file.write(function, "\n")
        except:
            pass
