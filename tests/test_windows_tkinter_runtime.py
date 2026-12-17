"""Windows smoke coverage for the Tcl/Tk runtime required by VICE's UI."""
import os
import unittest

@unittest.skipUnless(os.name == "nt", "Windows Tcl/Tk runtime check")
class WindowsTkinterRuntimeTests(unittest.TestCase):
    def test_tkinter_extension_and_tcl_runtime_load(self):
        # Importing tkinter alone is lazy on some builds. Constructing a Tcl
        # interpreter forces _tkinter and its native Tcl DLL dependencies to
        # load, which catches the DLL-load failure seen on the target PC.
        import tkinter

        interpreter = tkinter.Tcl()
        patchlevel = interpreter.eval("info patchlevel")
        self.assertRegex(patchlevel, r"^\d+\.\d+(?:\.\d+)?$")


if __name__ == "__main__":
    unittest.main()
