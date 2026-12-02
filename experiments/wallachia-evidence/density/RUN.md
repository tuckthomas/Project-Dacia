# Run the paired density experiment

Use a private scratch directory and an external Python environment containing AlphaPeel 1.4.0. Paths below are operator supplied. A repository checkout must contain the exact three source files pinned in prepare.py. The study reads the assigned 18 relatives' public array masks, pedigree and public marker coordinates. It does not read the public target report.

```sh
work=$(mktemp -d)
python3 prepare.py "$DACIA_FIXTURE_DIR" "$work"
"$ALPHAPEEL_PYTHON" fit.py "$work/inputs" "$work/fits"
python3 score.py "$work" "$work/results"
```

`prepare.py` simulates data and writes engine inputs and target truth to separate subdirectories. It checks all 24,192 observer/anchor entries for exact equality between arms. The fitting process receives only the input directory and prediction destination. The scorer validates input, truth and output hashes before reporting metrics. The read-back of the original untyped target from the engine output names its **prediction** only.

Run the three commands in order. The installed environment used CPython 3.12.14, AlphaPeel 1.4.0, NumPy 2.2.6, Numba 0.61.2 and llvmlite 0.44.0. Corresponding upstream wheel SHA-256 identifiers were:

```text
84e6d3a56622bbf1ed96acaeff08a8ced0c88faef2fda15175d35b7c45e96699  alphapeel-1.4.0-py3-none-any.whl
fd83c01228a688733f1ded5201c678f0c53ecc1006ffbc404db9f7a899ac6249  numpy-2.2.6-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
5b1bb509d01f23d70325d3a5a0e237cbc9544dd50e50588bc581ba860c213546  numba-0.61.2-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
c0143a5ef336da14deaa8ec26c5449ad5b6a2b564df82fcef4be040b9cacfea9  llvmlite-0.44.0-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
```

AlphaPeel ran via its installed console entry point's Python function in a single process, one arm at a time, to amortize Numba compilation. Its argument parser rejects the internal `-seed` option, detected before computing predictions. The wrapper resets Python, NumPy and upstream Numba RNGs to 100 before each fit. The protocol's fixed inference seed, map, method and genotypes were unchanged.

The generated inputs, scorer truth and full engine output belong to the temporary workspace. Compact per-seed results and hashes can be compared to this directory. No wheel, executable or upstream code is included.
