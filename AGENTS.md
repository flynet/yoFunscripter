# yoFunscripter — rules

## Release: GPU only, never CPU

- **Only the GPU (CUDA) build is released. A CPU build is never published as a release asset.**
- The release asset is the CUDA installer of the GPU machine, named
  `YoFunscripter-Setup-<version>.exe`:

  ```powershell
  powershell -ExecutionPolicy Bypass -File build.ps1 -Cuda
  powershell -ExecutionPolicy Bypass -File tools\publish_upload.ps1
  ```

  `publish_upload.ps1` throws when `dist` has no CUDA wheels, so a CPU build cannot reach the
  release.
- The CI runner has no CUDA. Its CPU build is a check of the tag: it is kept as the artifact
  `YoFunscripter-Setup-<tag>-cpu`, and the workflow never writes a release asset. The last CI
  step waits for the CUDA upload and fails the run when the release has no CUDA installer.
- The app updater installs `YoFunscripter-Setup-<version>.exe` from `releases/latest`, so the
  release keeps exactly one setup file, the CUDA build of about 1.7 GB. A 300 MB CPU installer
  in the release would make GPU users track on the CPU.
- The CPU build stays a local development option (`build.ps1` without `-Cuda`).
