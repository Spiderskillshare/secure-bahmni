# Platform distribution

- Windows 10/11 x64: `SecureBahmniStudent.exe`, built on Windows by the included GitHub Actions workflow.
- Linux x64: `secure-bahmni-student`, built on Linux by the same workflow. Other CPU architectures need native builds.
- Android: Termux bundle (not an APK). Install Termux from its official source, copy/extract this bundle, run `bash termux_install.sh` (installs the Termux `python-cryptography` package and `requests`; do not `pip install cryptography` or upgrade pip on Termux), then use `./termux-launcher.sh fetch ...`. This matches the project's Android-Termux terminal workflow.

PyInstaller does not make a Windows executable from Linux or vice versa. Each desktop binary is built on its target operating system. The workflow creates downloadable artifacts when manually dispatched or when a `v*` tag is pushed. The current working environment cannot produce a genuine Windows executable or Android APK. Android's Termux Python package is the supported Android deliverable here.

Before first use, copy the administrator's `public_key.pem` into `secure_bahmni/keys/`. Configure unique student credentials as environment variables. Do not embed tokens or private keys in the executable.

The collector is bundled inside the executable via `--hidden-import bahmni_v3z_auto25` (the runner imports it; it is never launched through `sys.executable`). If the collector file is renamed, update `COLLECTOR_MODULE`/the import in `secure_student.py` and the `--hidden-import` flag in the build scripts and workflow.
