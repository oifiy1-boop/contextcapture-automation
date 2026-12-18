---
name: contextcapture-automation
description: Automate Bentley ContextCapture Center 10.19 on Windows for 航拍照片检查、实景三维建模、空三、控制点、分块重建、OSGB/OBJ/LAS/正射影像导出、任务查询 and matched-grid earthwork estimates. Use for CC MasterKernel or .ccm projects. Excludes generic context capture and unverified iTwin versions.
---

# ContextCapture Center 10.19

Run PowerShell from this skill folder or use absolute script paths. Use the local licensed SDK only. For scan and volume a current Python 3 works.

```powershell
$py = "$env:LOCALAPPDATA\ContextCaptureSkill\py368\python.exe"
if (!(Test-Path $py)) { $py = "$env:LOCALAPPDATA\Bentley\ContextCaptureSDK_CCCenter\10.19.0.122\Scripts\python.exe" }
& $py scripts\cc.py doctor
python scripts\cc.py scan D:\Flight\Photos
```

If neither exists, locate a configured SDK interpreter or follow the installed Bentley SDK instructions for Python 3.6 x64 and the matching local wheel. Check CC_CENTER, license and driver list. Do not replace system Python. Treat project inputs as trusted local data. Commands emit JSON lines. Check exit code, even if some lines indicate success.

## Prepare and review

Scan recurses into JPG/JPEG/TIF/TIFF. Review repeated names, exclude derived imagery, verify flight coverage. Scan checks file names and sizes only. Prepare creates a new directory outside the photos tree. It may leave a partial project after failure. Preserve existing work and use a fresh destination for retries.

```powershell
& $py scripts\cc.py prepare D:\Flight\Photos D:\Models\Site01
$p = 'D:\Models\Site01\Site01.ccm'
& $py scripts\cc.py status $p
```

Append `--surveys D:\Flight\Surveys.xml` to prepare for Bentley Surveys XML with control/check points and image observations. Verify IDs, matching photos, datum, units, point roles and measurements. Resolve under-observed points in Master. Never infer coordinates or substitute unmeasured checks. Examine calibration, location count, license limits and AT readiness. Missing GPS can be valid for relative modeling. Readiness alone says nothing about accuracy. If Master locks the project, preserve unsaved edits and avoid concurrent writes.

## Submit only requested work

Check the Engine and the reported job queue. Use a working copy for existing projects. Both commands modify that project and queue real jobs. Use the zero-based index from status. Run each stage separately.

```powershell
& $py scripts\cc.py at $p --block 0 --submit --wait 600
& $py scripts\cc.py status $p
```

After completed AT, verify the adjusted block index, reconstruction readiness, camera alignment, components and control/check residuals in the AT report. The script requires all photos in component 1. For failures inspect job messages, queue access, camera metadata, Engine logs and disk space. A null AT is normal for a source block.

```powershell
& $py scripts\cc.py produce $p --block 1 --formats OSGB OBJ LAS --submit
& $py scripts\cc.py produce $p --block 1 --formats 'Orthophoto/DSM' --srs $verifiedMetricSrs --tile 200 --gsd 0.05 --submit
```

Select requested formats only. Each creates a separate reconstruction using SDK defaults unless overridden. Set $verifiedMetricSrs to the confirmed projected metric EPSG string before using tile width or orthophoto pixel size in metres. Validate vertical reference separately. No wait means submission only. Wait is in seconds per job. Timeout leaves jobs active. Inspect status before retrying any submission, including partial batches. Verify output files, extent, units, texture or raster coverage before reporting delivery.

## Earthwork

For non-overlapping cells with matched boundaries, datum and mean ground/design elevations, run `python scripts\volume.py cells.csv`. UTF-8 headers are `cell,area_m2,ground_m,design_m`. Remove NoData and document exclusions. Use bare ground, exclude structures and vegetation, split mixed cut/fill cells for separate quantities. Report covered area, cut, fill and net cut as estimates. This helper does not derive terrain from a mesh or DSM.
