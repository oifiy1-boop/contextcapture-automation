"""Local ContextCapture Center 10.19 adapter. Run under the matching SDK Python."""
import argparse
import json
import math
import sys
import time
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(result):
    require(result.isNone(), str(result.message))


def emit(**data):
    print(json.dumps(data, ensure_ascii=True), flush=True)


def inventory(folder):
    require(folder.is_dir(), 'Input directory missing')
    files = sorted(f for f in folder.rglob('*') if f.is_file()
                   and f.suffix.lower() in ('.jpg', '.jpeg', '.tif', '.tiff'))
    seen, repeats, empty = set(), [], []
    for f in files:
        key = f.name.lower()
        if key in seen:
            repeats.append(str(f))
        seen.add(key)
        if not f.stat().st_size:
            empty.append(str(f))
    emit(images=len(files), repeated_names=repeats, empty=empty)
    require(len(files) >= 3 and not empty, 'Need at least three nonempty images and no empty files')
    return files


def drivers():
    m = cc.ProductionDriverManager
    return [m.getDriver(i).getShortName() for i in range(m.getNumDrivers())]


def prepare(a, files):
    target = a.output.resolve()
    require(not target.exists(), 'Use a new project folder')
    require(a.photos.resolve() not in target.parents, 'Keep output outside image tree')
    if a.surveys:
        require(a.surveys.is_file() and a.surveys.suffix.lower() == '.xml',
                'Expected ContextCapture Surveys XML')
    target.mkdir(parents=True)
    p = cc.Project()
    p.setName(target.name)
    p.setProjectFilePath(str(target / target.name))
    check(p.writeToFile())
    b = cc.Block(p)
    p.addBlock(b)
    b.setName('Source')
    g = b.getPhotogroups()
    located = 0
    for f in files:
        image = g.addPhotoInAutoMode(str(f))
        require(image is not None, 'SDK rejected ' + str(f))
        located += int(image.pose.center is not None)
    require(g.getNumPhotos() == len(files), 'Image count mismatch')
    if located == len(files):
        b.setPositioningLevel(cc.PositioningLevel.PositioningLevel_georeferenced)
    if a.surveys:
        opts = cc.SurveyDataImportOptions()
        opts.includeCP = True
        opts.includeUTP = opts.includePositioningConstraints = False
        check(b.importSurveyData(str(a.surveys.resolve()), opts))
        require(b.getControlPoints().getNumControlPoints(), 'No survey points imported')
    check(p.writeToFile())
    emit(project=str(target / (target.name + '.ccm')), located=located,
         invalid_calibration=[i for i in range(g.getNumPhotogroups())
                              if not g.getPhotogroup(i).hasValidFocalLengthData()],
         license_limit=b.reachedLicenseLimit())
    describe(b)


def job_info(job):
    if job is None:
        return None
    job.updateJobStatus()
    return dict(status=cc.jobStatusAsString(job.getJobStatus()),
                progress=job.getJobProgress(), message=job.getJobMessage())


def describe(b):
    g = b.getPhotogroups()
    points = b.getControlPoints()
    survey = [points.getControlPoint(i) for i in range(points.getNumControlPoints())]
    emit(block=b.getName(), photos=g.getNumPhotos(), groups=g.getNumPhotogroups(),
         controls=sum(not x.checkPoint for x in survey), checks=sum(bool(x.checkPoint) for x in survey),
         under_two_measurements=[x.name for x in survey if x.getNumMeasurements() < 2],
         ready_at=b.isReadyForAT(), ready_reconstruction=b.isReadyForReconstruction(),
         at=job_info(b.getAT()))
    for i in range(b.getNumReconstructions()):
        r = b.getReconstruction(i)
        for j in range(r.getNumProductions()):
            prod = r.getProduction(j)
            emit(reconstruction=r.getName(), tiles=r.getNumInternalTiles(),
                 destination=prod.getDestination(), production=job_info(prod))


def submit(p, job, wait):
    check(p.writeToFile())
    check(job.submitProcessing())
    emit(submitted=True, queue=p.getJobQueuePath())
    deadline = time.monotonic() + wait
    while True:
        emit(job=job_info(job))
        state = job.getJobStatus()
        if state == cc.JobStatus.Job_completed:
            return
        require(state not in (cc.JobStatus.Job_failed, cc.JobStatus.Job_cancelled),
                'Job failed or cancelled. Inspect engine log.')
        if not wait:
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('Monitoring ended. Job may still be active. Check status.')
        time.sleep(min(10, remaining))


def produce(p, b, a):
    require(b.isReadyForReconstruction(), 'Block is not ready for reconstruction')
    g = b.getPhotogroups()
    used = g.getNumPhotosWithCompletePose_byComponent(1)
    emit(component_one=used, total=g.getNumPhotos())
    require(used == g.getNumPhotos() and used > 0, 'Review incomplete or disconnected photos in Master')
    require(all(x in drivers() for x in a.formats), 'Driver unavailable')
    require(len(a.formats) == len(set(a.formats)), 'Duplicate format')
    require(not (a.tile or a.gsd) or a.srs, 'Specify a projected metric SRS for tile size or GSD')
    require(not a.gsd or 'Orthophoto/DSM' in a.formats, 'GSD requires Orthophoto/DSM')
    for fmt in a.formats:
        r = cc.Reconstruction(b)
        if fmt == 'Orthophoto/DSM':
            settings = cc.ReconstructionSettings()
            settings.type = cc.ReconstructionType.Type_25d
            r.setSettings(settings)
        b.addReconstruction(r)
        if a.srs:
            require(r.setSRS(a.srs), 'Invalid SRS')
        if a.tile:
            grid = r.getTiling()
            grid.tilingMode = cc.TilingMode.TilingMode_regularPlanarGrid
            grid.tileSize = a.tile
            r.setTiling(grid)
        require(r.getNumInternalTiles() > 0, 'Empty reconstruction layout')
        prod = cc.Production(r)
        r.addProduction(prod)
        prod.setDriverName(fmt)
        dest = Path(p.getProductionsDirPath()) / (fmt.replace('/', '-') + '-' + str(b.getNumReconstructions()))
        require(not dest.exists(), 'Output exists ' + str(dest))
        prod.setDestination(str(dest))
        if fmt == 'Orthophoto/DSM':
            opts = prod.getDriverOptions()
            if a.srs:
                opts.put_string('SRS', a.srs)
            if a.gsd:
                opts.put_double('SamplingDistance', a.gsd)
            prod.setDriverOptions(opts)
        emit(driver=fmt, tiles=r.getNumInternalTiles(), srs=r.getSRS(), destination=str(dest))
        submit(p, prod, a.wait)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='cmd')
    sub.add_parser('doctor')
    sub.add_parser('scan').add_argument('photos', type=Path)
    prep = sub.add_parser('prepare')
    prep.add_argument('photos', type=Path)
    prep.add_argument('output', type=Path)
    prep.add_argument('--surveys', type=Path)
    for cmd in ('status', 'at', 'produce'):
        arg = sub.add_parser(cmd)
        arg.add_argument('project', type=Path)
        if cmd != 'status':
            arg.add_argument('--block', type=int, required=True)
            arg.add_argument('--submit', action='store_true', required=True)
            arg.add_argument('--wait', type=int, default=0)
    arg.add_argument('--formats', nargs='+', choices=['OBJ', 'OSGB', 'LAS', 'Orthophoto/DSM'], required=True)
    arg.add_argument('--srs')
    arg.add_argument('--tile', type=float)
    arg.add_argument('--gsd', type=float)
    a = parser.parse_args()
    if not a.cmd:
        parser.error('Choose a command')
    if a.cmd in ('scan', 'prepare'):
        files = inventory(a.photos.resolve())
        if a.cmd == 'scan':
            return
    global cc
    import ccmasterkernel as cc
    valid = cc.isLicenseValid()
    emit(version=cc.version(), license=valid)
    require(valid, cc.lastLicenseErrorMsg())
    require(str(cc.version()).startswith('10.19.'), 'Expected 10.19 SDK')
    if a.cmd == 'doctor':
        return emit(drivers=drivers())
    if a.cmd == 'prepare':
        return prepare(a, files)
    require(a.project.is_file() and a.project.suffix.lower() == '.ccm', 'Expected .ccm file')
    p = cc.Project()
    check(p.readFromFile(str(a.project.resolve())))
    emit(project=p.getName(), blocks=p.getNumBlocks(), queue=p.getJobQueuePath())
    if a.cmd == 'status':
        for i in range(p.getNumBlocks()):
            emit(index=i)
            b = p.getBlock(i)
            if not b.isLoaded():
                check(b.load())
            describe(b)
        return
    require(0 <= a.block < p.getNumBlocks() and a.wait >= 0, 'Invalid block or wait')
    b = p.getBlock(a.block)
    if not b.isLoaded():
        check(b.load())
    if a.cmd == 'at':
        require(b.isReadyForAT(), 'Block not ready for AT')
        name = 'Adjusted-' + str(a.block)
        require(all(p.getBlock(i).getName() != name for i in range(p.getNumBlocks())),
                'Adjusted block already exists. Check status.')
        adjusted = cc.Block(p)
        p.addBlock(adjusted)
        require(adjusted.setBlockTemplate(cc.BlockTemplate.Template_adjusted, b),
                'Failed to create adjusted block')
        adjusted.setName(name)
        submit(p, adjusted.getAT(), a.wait)
    else:
        for v in (a.tile, a.gsd):
            require(v is None or (math.isfinite(v) and v > 0), 'Invalid tile size or GSD')
        produce(p, b, a)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        emit(error=str(exc))
        sys.exit(1)
