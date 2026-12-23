# Contributing to ImpactGraph

Thank you for your interest in contributing to **ImpactGraph**! We welcome contributions from materials scientists, mechanical engineers, experimentalists, and software developers.

## How to Contribute
1. Fork the repository and create a feature branch (`git checkout -b feat/my-improvement`).
2. Run the verification suite locally before opening a Pull Request:
   ```bash
   python tests/test_impactgraph.py
   ```
3. Keep physical calculations transparent and reproducible — never silently alter raw experimental sensor channels without documenting the transformation.
4. Open a Pull Request describing the scientific motivation, validation method, and any new test cases.

## Reporting Bugs or Requesting Features
Please open a GitHub Issue with:
- A minimal anonymized sample of your force–time data (if applicable)
- Expected vs. observed physical outputs or plots
- Your Python, NumPy, and Matplotlib versions
