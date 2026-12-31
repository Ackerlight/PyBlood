# Security

PyBlood is for trusted code. Parsing, compiling or running code from an
unknown source can expose local files or consume arbitrary resources.
The interpreter step limit is not an isolation boundary. A compiled
program can use native libraries and access host files. The Blender
adapters can import assets or create files. Test with disposable data.

For a potential vulnerability, use the repository's private vulnerability
reporting channel if enabled, or contact the maintainer privately. Avoid
posting sensitive material or exploit details in public issues. Include
the PyBlood and Blood versions and a minimal, non-sensitive reproduction.

Use a dedicated working directory with trusted tools on PATH. Benchmark
drivers execute Python reference code. Review inputs and dependencies
before using them. Keep database files, scene assets and output directories
under your control.

The native bridge caps requests and responses at 64 MiB. The standard
Blender adapter uses a separate socket with 8 MiB frames. Regular expression
operations allow up to 100,000 matches, with additional engine and output
limits. Binary layouts allow up to 1,000,000 fields and 8 MiB. Array fill
operations allow 64 dimensions and 8,388,608 total entries including nested
rows. Resizing allows 8,388,608 output channel values. These checks cover
individual operations. They provide no process-wide memory or time guarantee.
