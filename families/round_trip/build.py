"""Build Round Trip worlds + tasks: python families/round_trip/build.py [seed ...]"""
import runpy, sys, pathlib
sys.argv = [sys.argv[0]] + (sys.argv[1:] or ["0"])
runpy.run_path(str(pathlib.Path(__file__).with_name("gen.py")), run_name="__main__")
